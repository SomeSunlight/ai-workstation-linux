"""Exercise the host launcher with a local stand-in for OpenShell transport."""
import hashlib
import os
from pathlib import Path
import pty
import select
import subprocess
import tempfile
import time
import unittest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = (ROOT / "bin/aiw-codex").read_text()
HELPER = (ROOT / "agents/codex/development.py").read_bytes()
PIN = hashlib.sha256(HELPER).hexdigest()
WRAPPERS = SCRIPT[SCRIPT.index("sandbox_session() {"):SCRIPT.index("github_login() {")]
DISPATCH = SCRIPT[SCRIPT.index('case "$ACTION" in\n    list)'):]
MOCK = r'''
export PS1="recovery> "
fail() { echo "$*" >&2; exit 1; }
runtime_check() { :; }
verify_gateway() { :; }
require_phase() { [[ "$1 $2" == "box Ready" ]]; }
osh() {
    [[ "$1 $2 $3" == "sandbox upload box" && "$6" == --no-git-ignore ]] || return 11
    [[ "$5" == "$HOME"/.aiw-development-*.py ]] || return 12
    if read -r unused; then return 13; fi
    echo 'upload progress'
    case "$MODE" in
        fail) return 19 ;;
        link) ln -s "$4" "$5" ;;
        stale) echo 'print("SUBSTITUTED")' > "$5" ;;
        truncate) head -c 80 "$4" > "$5" ;;
        missing) : ;;
        *) cp "$4" "$5" ;;
    esac
}
sandbox_exec() {
    [[ "$1" == "$TTY" && "$2" == -- ]] || return 14
    for arg; do
        [[ ${#arg} -lt 32768 && "$arg" != *TRANSPORT_SENTINEL* ]] || return 15
    done
    shift 2
    "$@"
}
'''

class Transport(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.home = self.root / "box"
        self.home.mkdir()
        self.source = self.root / "agents/codex/development.py"
        self.source.parent.mkdir(parents=True)
        self.source.write_bytes(HELPER)
        self.assertIn("local expected=" + PIN, WRAPPERS)

    def command(self, action, mode="", tty="--no-tty", fixture=None):
        wrappers = WRAPPERS
        if fixture is not None:
            self.source.write_bytes(fixture)
            wrappers = wrappers.replace(PIN, hashlib.sha256(fixture).hexdigest())
        wrappers = wrappers.replace("/sandbox", str(self.home))
        # Run the actual dispatch for the recovery shell and inventory.
        script = MOCK + wrappers + (DISPATCH if action != "fixture" else
                                    'development "$TTY" auth org/repo')
        return dict(args=["bash", "-eu", "-c", script, "launcher", action, "box"],
                    env=dict(os.environ, HOME=str(self.home), ROOT=str(self.root),
                             NAME="box", MODE=mode, TTY=tty, ACTION=action))

    def test_large_helper_keeps_arguments_stdin_and_exit(self):
        fixture = (b'import sys\nassert sys.argv[1:] == ["auth","org/repo"]\n'
                   b'print(input())\nsys.exit(77)\n# TRANSPORT_SENTINEL' + b'x' * 5_000_000)
        result = subprocess.run(**self.command("fixture", tty="--tty", fixture=fixture),
                                input=b"original stdin\n", capture_output=True, timeout=15)
        self.assertEqual(result.returncode, 77, result.stderr)
        self.assertEqual(result.stdout, b"original stdin\n")
        self.assertEqual(list(self.home.glob(".aiw-development-*")), [])

    def test_current_module_and_repository_output(self):
        fixture = HELPER.replace(b'Path("/sandbox/workspace")', b'Path.home() / "workspace"')
        self.assertNotEqual(fixture, HELPER)
        (self.home / "workspace/org/repo/.git").mkdir(parents=True)
        for action, expected in (("repos", b"org/repo\n"), ("repos-json", b'["org/repo"]\n'),
                                 ("projects-json", b'{"org/repo": "missing"}\n')):
            result = subprocess.run(**self.command(action, fixture=fixture), capture_output=True, timeout=10)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout, expected)

    def test_refuse_substitution_and_upload_failures(self):
        for mode in ("fail", "link", "stale", "truncate", "missing"):
            with self.subTest(mode=mode):
                result = subprocess.run(**self.command("repos-json", mode), capture_output=True, timeout=10)
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(result.stdout, b"")
        self.source.write_bytes(b'print("substituted")')
        result = subprocess.run(**self.command("repos"), capture_output=True, timeout=10)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(b"Host helper mismatch", result.stderr)

    def terminal(self, command, prompt, response, code):
        master, slave = pty.openpty()
        self.addCleanup(os.close, master)
        with subprocess.Popen(**command, stdin=slave, stdout=slave, stderr=slave,
                              start_new_session=True) as proc:
            os.close(slave)
            data = b""
            try:
                deadline = time.monotonic() + 10
                while prompt not in data and time.monotonic() < deadline:
                    if select.select([master], [], [], 0.2)[0]:
                        data += os.read(master, 4096)
                self.assertIn(prompt, data)
                os.write(master, response + b"\n")
                self.assertEqual(proc.wait(timeout=5), code)
            finally:
                if proc.poll() is None:
                    proc.kill()

    def test_real_terminal_prompt(self):
        fixture = (b'import sys\nassert sys.stdin.isatty() and sys.stdout.isatty()\n'
                   b'assert input("Confirm: ") == "yes"\nsys.exit(78)\n#' + b'x' * 65536)
        self.terminal(self.command("fixture", tty="--tty", fixture=fixture), b"Confirm: ", b"yes", 78)

    def test_recovery_shell_with_no_helper_or_upload(self):
        self.source.unlink()
        (self.home / ".aiw-github-hours").write_text("24\n")
        (self.home / ".aiw-github-hours").chmod(0o600)
        command = self.command("shell", mode="fail", tty="--tty")
        self.terminal(command, b"recovery> ",
                      b'[[ "$GIT_CONFIG_VALUE_1" == "cache --timeout=86400" ]] && exit 42 || exit 1', 42)


if __name__ == "__main__":
    unittest.main()
