#!/usr/bin/env python3
"""Mocked operator contracts: no host, gateway, network or sandbox mutation."""
import importlib.util
import json
from pathlib import Path
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("cockpit", ROOT / "bin/aiw-cockpit.py")
c = importlib.util.module_from_spec(spec)
spec.loader.exec_module(c)


class CockpitContract(unittest.TestCase):
    def test_native_inventory_pagination_and_unknown(self):
        pages = [
            {"sandboxes": [{"name": "b", "phase": "Stopped"}], "next_page_token": "next"},
            {"sandboxes": [{"name": "a", "phase": "Ready"}], "next_page_token": ""},
        ]
        with patch.object(c, "invoke", side_effect=[json.dumps(p) for p in pages]) as run:
            self.assertEqual(c.inventory("codex"), [("a", "Ready"), ("b", "Stopped")])
            self.assertEqual(run.call_args_list[1].kwargs["env"]["AIW_PAGE_TOKEN"], "next")
        with patch.object(c, "invoke", return_value='{"sandboxes": []}'):
            with self.assertRaises(KeyError):
                c.inventory("hermes")

    def test_phase_actions(self):
        def keys(agent, phase):
            return {action for _, action in c.sandbox_actions(agent, phase)}
        self.assertIn("resume", keys("codex", "Ready"))
        self.assertIn("sessions", keys("codex", "Ready"))
        self.assertIn("start", keys("codex", "Stopped"))
        self.assertNotIn("chat", keys("codex", "Stopped"))
        self.assertEqual(keys("codex", "Error"), {"status", "logs"})
        self.assertNotIn("resume", keys("hermes", "Ready"))
        self.assertNotIn("start", keys("hermes", "Stopped"))

    def test_transfer_routes_to_selected_sandbox_and_requires_consent(self):
        with patch.object(c, "ask", side_effect=["/tmp/a file", "/sandbox/workspace/a file", "n"]), patch.object(c, "invoke") as run:
            c.transfer("codex", "first", "upload")
            run.assert_not_called()
        with patch.object(c, "ask", side_effect=["/tmp/out", "/sandbox/workspace/data", "y"]), patch.object(c, "invoke") as run:
            c.transfer("hermes", "second", "download")
            run.assert_called_once_with("hermes", "download", "second", "/sandbox/workspace/data", "/tmp/out")

    def test_webui_actions(self):
        self.assertEqual(c.webui_actions("absent"), [("Install Open WebUI", "install")])
        keys = {action for _, action in c.webui_actions("active")}
        self.assertTrue({"open", "stop", "restart", "status", "logs", "update"} <= keys)
        self.assertNotIn("install", keys)
        self.assertNotIn("stop", {a for _, a in c.webui_actions("inactive")})


if __name__ == "__main__":
    unittest.main()
