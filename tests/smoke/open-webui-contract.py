#!/usr/bin/env python3
import contextlib
import io
import time
import importlib.util
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch, Mock

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("webui", ROOT / "bin/aiw-open-webui.py")
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


class Contract(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.env = patch.dict(os.environ, {"XDG_CONFIG_HOME": self.tmp.name + "/config",
                                           "XDG_STATE_HOME": self.tmp.name + "/state"})
        self.env.start()
        self.addCleanup(self.env.stop)
        self.w = m.Workbench()

    def test_progress_immediate_and_periodic_then_stops(self):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            with m.progress("Starting test"):
                self.assertIn("[..] Starting test", output.getvalue())
                time.sleep(2.2)
                self.assertIn("still working", output.getvalue())
            snapshot = output.getvalue()
            time.sleep(0.1)
            self.assertEqual(output.getvalue(), snapshot)

    def test_progress_stops_on_error(self):
        with contextlib.redirect_stdout(io.StringIO()):
            with self.assertRaises(m.Error):
                with m.progress("Failing test"):
                    raise m.Error("test")

    def test_pin_and_isolation(self):
        tag = m.default_tag()
        self.assertEqual(tag, "v0.14.0")
        unit = self.w.render(tag)
        for value in ("Pull=never", "PublishPort=127.0.0.1:3000:8080",
                      "NoNewPrivileges=true", "Volume=aiw-open-webui-data:/app/backend/data",
                      "WEBUI_AUTH=True"):
            self.assertIn(value, unit)
        for value in ("docker.sock", "podman.sock", "Privileged=true", "[Install]", "Network=host"):
            self.assertNotIn(value, unit)

    def test_readonly_absent(self):
        with patch.object(m, "command") as cmd:
            self.w.status()
            cmd.assert_not_called()
        self.assertFalse(self.w.unit.parent.exists())

    def test_owned_unit_and_foreign_rejection(self):
        self.w.unit.parent.mkdir(parents=True)
        self.w.unit.write_text(self.w.render("v0.14.0"))
        self.assertEqual(self.w.selected(), "v0.14.0")
        self.w.unit.write_text("foreign")
        with self.assertRaises(m.Error):
            self.w.selected()

    def test_missing_data_blocks(self):
        with patch.object(self.w, "exists", return_value=False):
            with self.assertRaises(m.Error):
                self.w.require_data()

    def test_bad_tags(self):
        for tag in ("latest", "main", "v0.14.0-rc1", "../v0.14.0"):
            with self.assertRaises(m.Error):
                m.validate_tag(tag)

    def test_update_same_version_is_readonly(self):
        with patch.object(self.w, "require_installed", return_value="v0.14.0"), patch.object(m, "podman") as pod:
            self.w.update("v0.14.0", True)
            pod.assert_not_called()

    def test_failed_pull_does_not_stop(self):
        with patch.object(self.w, "require_installed", return_value="v0.14.0"), patch.object(self.w, "inspect", return_value=None), patch.object(m, "podman", side_effect=[Mock(stdout="sha256:old"), m.Error("pull failed")]), patch.object(m, "systemd") as sysd:
            with self.assertRaises(m.Error):
                self.w.update("v0.15.0", True)
            sysd.assert_not_called()

    def test_failed_backup_does_not_write_new_unit(self):
        with patch.object(self.w, "require_installed", return_value="v0.14.0"), patch.object(self.w, "inspect", return_value=None), patch.object(m, "podman", return_value=Mock(stdout="sha256:old")), patch.object(self.w, "active", return_value="active"), patch.object(m, "systemd") as sysd, patch.object(self.w, "backup", side_effect=m.Error("backup failed")), patch.object(self.w, "write_unit") as write:
            with self.assertRaises(m.Error):
                self.w.update("v0.15.0", True)
            write.assert_not_called()
            self.assertEqual([call.args for call in sysd.call_args_list], [("stop", m.SERVICE), ("start", m.SERVICE)])


if __name__ == "__main__":
    unittest.main()
