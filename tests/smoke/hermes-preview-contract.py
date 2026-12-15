#!/usr/bin/env python3
"""Real PTY and native-command mock: first preview never owns runtime state."""
import os
from pathlib import Path
import pty
import select
import signal
import subprocess
import sys
import tempfile
import time
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "agents/hermes"))
from deployments import Deployments
from deployment import deployment
from preview import cleanup

MOCK = r'''#!/usr/bin/env python3
import os, pathlib, sys
args = sys.argv[1:]
assert args[0] == "--state-dir", args
state = pathlib.Path(args[1])
operation = args[2]
with open(os.environ["TRACE"], "a") as f:
    f.write(operation + " " + str(state) + "\n")
state.mkdir(mode=0o700, exist_ok=True)
(state / "intent.json").write_text(operation)
if operation == "plan":
    # A native plan writes state even though no runtime exists.
    assert state.name.startswith(".preview-")
    (state / "outside").symlink_to(os.environ["SENTINEL"])
    sys.exit(int(os.environ.get("PLAN_RC", "0")))
assert operation == "apply"
assert state.name == ".nemoclaw"
sys.exit(int(os.environ.get("APPLY_RC", "0")))
'''
HARNESS = r'''
set -Eeuo pipefail
ROOT="$TEST_ROOT"
CONFIG="$TEST_DIR/deployment.yaml"
STATE="$TEST_DIR/.nemoclaw"
source "$ROOT/agents/hermes/first-apply.sh"
fail() { printf '%s\n' "$*" >&2; exit 1; }
store() { python3 "$ROOT/agents/hermes/deployments.py" "$@"; }
bundle() { printf '%s\n' "$MOCK"; }
pin() { printf '%s\n' example-image; }
podman() { printf 'pull\n' >> "$TRACE"; }
step() { shift; "$@" </dev/null; }
interactive_step() { shift; "$@"; }
nemo() { "$MOCK" --state-dir "$STATE" "$@"; }
if [[ "$ACTION" == plan ]]; then
    preview_hermes
else
    first_hermes_apply
fi
'''


class PreviewContract(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.home = Path(self.temp.name)
        self.store = Deployments(self.home / ".local/state/aiw/hermes")
        self.uid = self.store.initialize()
        self.store.add(self.uid, deployment(self.uid, "1000", "image@sha256:" + "a"*64,
                                            "model", "first", deployment_name="default"))
        _, self.directory, _ = self.store.selected()
        self.mock = self.home / "native-mock"
        self.mock.write_text(MOCK)
        self.mock.chmod(0o700)
        self.trace = self.home / "trace"
        self.sentinel = self.home / "do-not-delete"
        self.sentinel.write_text("preserved")

    def run_action(self, action, answer=None, plan_rc=0, apply_rc=0):
        env = {**os.environ, "HOME": str(self.home), "TEST_ROOT": str(ROOT),
               "TEST_DIR": str(self.directory), "MOCK": str(self.mock),
               "TRACE": str(self.trace), "SENTINEL": str(self.sentinel),
               "ACTION": action, "AIW_DEPLOYMENT_UID": self.uid, "PLAN_RC": str(plan_rc),
               "APPLY_RC": str(apply_rc)}
        master, slave = pty.openpty()
        output = b""
        proc = subprocess.Popen(["bash", "-c", HARNESS], stdin=slave, stdout=slave,
                                stderr=slave, env=env, start_new_session=True)
        os.close(slave)
        sent = False
        deadline = time.monotonic() + 15
        try:
            while time.monotonic() < deadline:
                if select.select([master], [], [], .1)[0]:
                    try:
                        data = os.read(master, 4096)
                    except OSError:
                        break
                    if not data:
                        break
                    output += data
                    if answer is not None and not sent and b"Apply this initial deployment?" in output:
                        if answer == "SIGINT":
                            os.killpg(proc.pid, signal.SIGINT)
                        else:
                            os.write(master, answer.encode())
                        sent = True
                elif proc.poll() is not None:
                    break
            return proc.wait(timeout=2), output.decode(errors="replace")
        finally:
            if proc.poll() is None:
                os.killpg(proc.pid, signal.SIGKILL)
                proc.wait()
            os.close(master)

    def test_standalone_preview_and_decline_leave_draft_editable(self):
        self.assertEqual(self.run_action("plan")[0], 0)
        self.assertEqual(self.run_action("plan")[0], 0)
        rc, out = self.run_action("apply", "n\n")
        self.assertEqual(rc, 0, out)
        self.assertIn("Cancelled", out)
        self.assertFalse((self.directory / ".nemoclaw").exists())
        self.assertFalse(list(self.directory.glob(".preview-*")))
        self.assertEqual(self.sentinel.read_text(), "preserved")
        self.store.rename(self.uid, "renamed")
        self.assertNotIn("apply ", self.trace.read_text())

    def test_failed_preview_never_applies(self):
        rc, out = self.run_action("apply", plan_rc=17)
        self.assertEqual(rc, 17, out)
        self.assertIn("Private preview scratch retained", out)
        self.assertFalse((self.directory / ".nemoclaw").exists())
        self.assertEqual(len(list(self.directory.glob(".preview-*"))), 1)
        self.assertEqual(self.run_action("plan")[0], 0)
        self.assertNotIn("apply ", self.trace.read_text())

    def test_approval_only_then_native_state_and_refusal(self):
        rc, out = self.run_action("apply", "y\n")
        self.assertEqual(rc, 0, out)
        self.assertEqual((self.directory / ".nemoclaw/intent.json").read_text(), "apply")
        before = self.trace.read_text()
        self.assertNotEqual(self.run_action("apply")[0], 0)
        self.assertNotEqual(self.run_action("plan")[0], 0)
        self.assertEqual(self.trace.read_text(), before)

    def test_interrupt_at_confirmation_never_applies(self):
        rc, out = self.run_action("apply", "SIGINT")
        self.assertIn(rc, (-signal.SIGINT, 130), out)
        self.assertFalse((self.directory / ".nemoclaw").exists())
        self.assertNotIn("apply ", self.trace.read_text())
        self.assertEqual(self.run_action("plan")[0], 0)

    def test_failed_native_apply_preserves_state_and_blocks_retry(self):
        rc, out = self.run_action("apply", "y\n", apply_rc=17)
        self.assertEqual(rc, 17, out)
        self.assertEqual((self.directory / ".nemoclaw/intent.json").read_text(), "apply")
        before = self.trace.read_text()
        self.assertNotEqual(self.run_action("apply")[0], 0)
        self.assertEqual(self.trace.read_text(), before)

    def test_cleanup_refuses_replaced_stage(self):
        stage = self.directory / ".preview-test"
        stage.mkdir()
        st = stage.lstat()
        stage.rmdir()
        stage.symlink_to(self.sentinel)
        self.assertFalse(cleanup(stage, (st.st_dev, st.st_ino)))
        self.assertEqual(self.sentinel.read_text(), "preserved")


if __name__ == "__main__":
    unittest.main()
