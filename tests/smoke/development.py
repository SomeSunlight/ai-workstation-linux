"""Exercise real Git and ephemeral cache in CI. No external repository or credentials."""
import contextlib
import importlib.util
import io
import json
import os
from pathlib import Path
import subprocess
import tempfile
import time
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("dev", ROOT / "agents/codex/development.py")
d = importlib.util.module_from_spec(spec)
spec.loader.exec_module(d)
REPO = "example/sample"


class Development(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        home = Path(tmp.name)
        env = patch.dict(os.environ, HOME=str(home), XDG_CACHE_HOME=str(home / "cache"),
                         GIT_CONFIG_NOSYSTEM="1", GIT_TERMINAL_PROMPT="0",
                         GIT_AUTHOR_NAME="CI", GIT_COMMITTER_NAME="CI",
                         GIT_AUTHOR_EMAIL="ci@example.invalid", GIT_COMMITTER_EMAIL="ci@example.invalid")
        env.start()
        self.addCleanup(env.stop)
        root = patch.object(d, "ROOT", home / "workspace")
        root.start()
        self.addCleanup(root.stop)
        d.ROOT.mkdir()
        self.path = d.location(REPO)
        self.source = home / "source"
        d.git(home, "init", "-b", "main", str(self.source))
        self.commit("one")
        self.fake = patch.object(d, "url", lambda repo: self.source.as_uri())
        self.fake.start()
        self.addCleanup(self.fake.stop)
        auth = patch.object(d, "token_for", return_value="github_pat_dummy")
        self.original = d.token_for
        auth.start()
        self.addCleanup(auth.stop)

    def commit(self, value):
        (self.source / "file").write_text(value)
        d.git(self.source, "add", "file")
        d.git(self.source, "commit", "-m", value)

    def test_inventory_io_failure_is_not_partial_success(self):
        (self.path / ".git").mkdir(parents=True)
        missing = d.ROOT / "other" / "project" / ".git"
        missing.mkdir(parents=True)
        original = Path.lstat

        def denied(path):
            if path == missing:
                raise PermissionError
            return original(path)

        out = io.StringIO()
        with patch.object(Path, "lstat", denied), contextlib.redirect_stdout(out):
            with self.assertRaises(PermissionError):
                d.inventory(as_json=True)
        self.assertEqual(out.getvalue(), "")

    def test_clone_update(self):
        d.clone(REPO)
        with self.assertRaises(ValueError):
            d.clone(REPO)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            d.inventory()
        self.assertEqual(out.getvalue().strip(), REPO)
        self.commit("two")
        d.update(REPO)
        self.assertEqual((self.path / "file").read_text(), "two")
        for name in ("untracked", "file"):
            (self.path / name).write_text("local")
            with self.assertRaises(ValueError):
                d.update(REPO)
            self.assertEqual((self.path / name).read_text(), "local")
            if name == "untracked":
                (self.path / name).unlink()
        d.git(self.path, "commit", "-am", "local")
        self.commit("three")
        with self.assertRaises(ValueError):
            d.update(REPO)
        self.assertEqual((self.path / "file").read_text(), "local")

    def test_origin_and_detached(self):
        d.clone(REPO)
        d.git(self.path, "checkout", "--detach")
        with self.assertRaises(ValueError):
            d.update(REPO)
        d.git(self.path, "remote", "set-url", "origin", "https://example.invalid")
        with self.assertRaises(ValueError):
            d.checkout(REPO)

    def test_path_guards(self):
        for repo in ("../x", "A/..", "/tmp", "a/b.git", "-x/y", "a/b\n", "a/b/c", "x/;sh"):
            with self.assertRaises(ValueError):
                d.location(repo)
        self.path.parent.symlink_to(self.source)
        with self.assertRaises(ValueError):
            d.location(REPO)

    def test_path_scoped_cache(self):
        self.fake.stop()
        self.addCleanup(subprocess.run, ["git", "credential-cache", "exit"])
        data = b"url=https://github.com/example/sample.git\nusername=x-access-token\npassword=github_pat_dummy\n\n"
        d.run("git", *d.git_options(), "credential", "approve", data=data)
        self.assertEqual(self.original(REPO), "github_pat_dummy")
        with self.assertRaises(ValueError):
            self.original("example/other")

    def test_projects_inventory_scopes_cache_without_exposing_secrets(self):
        self.fake.stop()
        self.addCleanup(subprocess.run, ["git", "credential-cache", "exit"])
        for repo in [REPO, "example/other"]:
            (d.location(repo) / ".git").mkdir(parents=True)
        data = b"url=https://github.com/example/sample.git\nusername=x-access-token\npassword=github_pat_dummy\n\n"
        d.run("git", *d.git_options(), "credential", "approve", data=data)
        with contextlib.redirect_stdout(io.StringIO()) as out, patch.object(d, "api", side_effect=AssertionError):
            d.main("projects-json")
        self.assertEqual(json.loads(out.getvalue()), {REPO: "cached", "example/other": "missing"})
        with contextlib.redirect_stdout(io.StringIO()) as out, \
             patch.object(d, "signed_in", side_effect=[OSError("private"), True]):
            d.main("projects-json")
        self.assertEqual(json.loads(out.getvalue()), {REPO: "cached", "example/other": "unknown"})

    def test_cancel_push(self):
        d.clone(REPO)
        with patch("builtins.input", return_value="y"), self.assertRaises(ValueError):
            d.test_push(REPO)
        self.assertEqual(d.git(self.source, "branch", "--list"), "* main")

    def test_public_clone_and_branch_selection(self):
        d.git(self.source, "branch", "feature/one")
        with patch.object(d, "token_for", side_effect=AssertionError):
            d.clone(REPO, public=True)
        with patch("builtins.input", return_value="2"):
            d.switch(self.path)
        self.assertEqual(d.git(self.path, "branch", "--show-current"), "feature/one")
        with patch("builtins.input", return_value="2"):
            d.switch(self.path)
        self.assertEqual(d.git(self.path, "branch", "--show-current"), "main")
        (self.path / "file").write_text("changed")
        with self.assertRaises(ValueError):
            d.switch(self.path)

    def test_tools_without_projects(self):
        out = io.StringIO()
        with patch.dict(os.environ, VIRTUAL_ENV="/untrusted", UV_PYTHON="bad", NODE_OPTIONS="bad"), \
             patch.object(d, "checkout", side_effect=AssertionError), \
             patch.object(d, "python_fixture") as python, patch.object(d, "node_fixture") as node, \
             contextlib.redirect_stdout(out):
            d.tools("python")
        self.assertIn("[PASS] git", out.getvalue())
        self.assertIn("[SKIPPED] node", out.getvalue())
        node.assert_not_called()
        path, env = python.call_args.args
        self.assertFalse(path.exists())
        self.assertFalse({"VIRTUAL_ENV", "UV_PYTHON", "NODE_OPTIONS"} & env.keys())
        self.assertEqual(env["PATH"], d.TOOL_PATH)
        self.assertFalse(self.path.exists())
        with self.assertRaises(ValueError):
            d.tools(REPO)

    def test_fixture_cleanup(self):
        with d.fixture() as (path, env):
            (path / "link").symlink_to(self.source)
        self.assertTrue(self.source.is_dir())
        self.assertFalse(path.exists())
        self.assertTrue(d.cleanup_fixture(path, (0, 0)))
        with d.fixture() as (path, env):
            self.assertFalse(d.cleanup_fixture(path, (0, 0)))
            stat = path.stat()
            identity = (stat.st_dev, stat.st_ino)
            with patch.object(d.time, "sleep"), patch.object(d.shutil, "rmtree", side_effect=PermissionError) as remove:
                remove.avoids_symlink_attacks = True
                self.assertFalse(d.cleanup_fixture(path, identity))
                self.assertEqual(remove.call_count, 4)

    def test_lifetime_and_launch_configuration(self):
        self.assertEqual(d.cache_hours(), 8)
        for hours in ("1", "24", "8"):
            self.assertEqual(d.cache_hours(hours), int(hours))
            self.assertEqual((Path.home() / ".aiw-github-hours").read_text(), hours + "\n")
            helper = f"cache --timeout={int(hours) * 3600}"
            self.assertIn("credential.https://github.com.helper=" + helper, d.git_options())
            with patch.dict(os.environ), patch.object(d.os, "execvp") as launch:
                d.launch_session("", "codex", "resume")
                launch.assert_called_once_with("codex", ("codex", "resume"))
                self.assertEqual(os.environ["GIT_CONFIG_VALUE_1"], helper)
                self.assertEqual(os.environ["GIT_CONFIG_VALUE_2"], "true")
        for invalid in ("0", "2", "48", "8\n", "8;echo"):
            with self.assertRaises(ValueError):
                d.cache_hours(invalid)
        self.assertEqual(d.cache_hours(), 8)
        (Path.home() / ".aiw-github-hours").write_text("invalid")
        with self.assertRaises(ValueError):
            d.cache_hours()
        self.assertEqual(d.cache_hours("1"), 1)

    def test_linked_preference_refused(self):
        target = self.source / "file"
        (Path.home() / ".aiw-github-hours").symlink_to(target)
        with self.assertRaises(OSError):
            d.cache_hours()
        with self.assertRaises(ValueError):
            d.cache_hours("1")
        self.assertEqual(target.read_text(), "one")

    def test_detached_login_survives_menu_exit(self):
        self.fake.stop()
        # Isolate the real host login wrapper from OpenShell transport. Its
        # child and every retrieval still run in independent processes.
        script = (ROOT / "bin/aiw-codex").read_text()
        wrapper = script[script.index("github_login() {"):script.index("conversation() {")]
        home = Path.home()
        (home / "bin").mkdir()
        keeper = home / "bin/aiw-codex"
        keeper.write_text('#!/bin/sh\nexec /usr/bin/python3 -I "$FIXTURE" cache-serve\n')
        keeper.chmod(0o700)
        fixture = home / "fixture.py"
        fixture.write_text(Path(d.__file__).read_text().split('if __name__ ==')[0] + """
ROOT = Path.home() / "workspace"
identity = lambda repo, token: None
sys.stdin.isatty = lambda: True
getpass.getpass = lambda prompt: "github_pat_fixture" + str(cache_hours())
main(*sys.argv[1:])
""")
        env = dict(os.environ, ROOT=str(home), FIXTURE=str(fixture), NAME="fixture")
        login = wrapper + """
report() { :; }
fail() { exit 1; }
development() { shift; /usr/bin/python3 -I "$FIXTURE" "$@"; }
github_login example/sample
"""
        self.addCleanup(subprocess.run, ["git", "credential-cache", "exit"])
        for hours in ("8", "24"):
            d.cache_hours(hours)
            done = subprocess.run(["bash", "-eu", "-c", login], capture_output=True,
                                  start_new_session=True, timeout=20, env=env, check=True)
            self.assertNotIn(b"github_pat_fixture", done.stdout + done.stderr)
            self.assertEqual(self.original(REPO), "github_pat_fixture" + hours)
            with self.assertRaises(ValueError):
                self.original("example/other")
        d.main("logout")
        with self.assertRaises(ValueError):
            self.original(REPO)
        self.assertEqual(d.cache_hours(), 24)

    def test_foreground_cache_across_processes(self):
        self.fake.stop()
        source = Path(d.__file__).read_text().split('if __name__ ==')[0]
        command = ["/usr/bin/python3", "-I", "-c", source +
                   '\nROOT = Path.home() / "workspace"\nmain(*sys.argv[1:])']
        with subprocess.Popen([*command, "cache-serve"], stdout=subprocess.PIPE) as keeper:
            try:
                self.assertEqual(keeper.stdout.readline(), b"ok\n")
                subprocess.run([*command, "cache-warm"], check=True)
                self.assertFalse(d.signed_in())
                login = command[:-1] + [source + """
ROOT = Path.home() / "workspace"
identity = lambda repo, token: None
sys.stdin.isatty = lambda: True
getpass.getpass = lambda prompt: "github_pat_fixture"
main("auth", "example/sample")
"""]
                result = subprocess.run(login, capture_output=True, check=True)
                self.assertNotIn(b"github_pat_fixture", result.stdout + result.stderr)
                check = subprocess.run([*command, "cache-check", REPO], capture_output=True)
                self.assertEqual(check.returncode, 0)
                self.assertNotIn(b"github_pat_fixture", check.stdout + check.stderr)
                self.assertEqual(self.original(REPO), "github_pat_fixture")
                self.assertTrue(d.signed_in())
                self.assertTrue(d.signed_in(REPO))
                self.assertFalse(d.signed_in("example/other"))
                self.assertTrue(d.cache_socket().is_socket())
                self.assertEqual(list(d.cache_socket().parent.iterdir()), [d.cache_socket()])
                with self.assertRaises(ValueError):
                    self.original("example/other")
                d.run("git", "credential-cache", "--timeout=1", "store",
                      data=f"url={d.url(REPO)}\nusername=x-access-token\npassword=github_pat_short\n\n".encode())
                self.assertTrue(d.signed_in(REPO))
                deadline = time.monotonic() + 4
                while d.signed_in(REPO) and time.monotonic() < deadline:
                    time.sleep(0.1)
                self.assertFalse(d.signed_in())
                d.main("logout")
                keeper.wait(timeout=4)
                self.assertFalse(d.signed_in(REPO))
                with self.assertRaises(ValueError):
                    self.original(REPO)
            finally:
                if keeper.poll() is None:
                    keeper.terminate()

    def test_unsafe_cache(self):
        cache = Path(os.environ["XDG_CACHE_HOME"])
        cache.symlink_to(self.source)
        with self.assertRaises(ValueError):
            d.cache_socket()

    def test_workflow_endpoints(self):
        with patch.object(d, "api", return_value={}) as api:
            for method, path in [("GET", "issues/20"), ("POST", "issues/20/comments"),
                                 ("PATCH", "pulls/21"), ("POST", "pulls")]:
                with patch("builtins.input", side_effect=['{"body":"update"}', "y"]):
                    d.github(REPO, method, path)
                self.assertEqual(api.call_args.args[1:3], ("repos/" + REPO + "/" + path, method))
            for path in ("pulls/21/merge", "../other/issues", "releases", "issues/20?x"):
                with self.assertRaises(ValueError):
                    d.github(REPO, "POST", path)
            self.assertEqual(api.call_count, 4)

    def test_exposure_never_requests_network(self):
        with patch.object(d.sp, "run", side_effect=AssertionError), \
             patch.object(d.os.path, "lexists", return_value=False), \
             patch.dict(os.environ, SSH_AUTH_SOCK=""):
            d.main("isolation")
            os.environ["SSH_AUTH_SOCK"] = "/private"
            with self.assertRaises(ValueError):
                d.main("isolation")

    def test_standalone_probe_and_inventory(self):
        with patch.object(d, "checkout", side_effect=AssertionError), \
             patch.object(d, "inventory", side_effect=AssertionError), \
             patch.object(d, "token_for", side_effect=AssertionError):
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                d.main("probe", "git")
            self.assertEqual(json.loads(out.getvalue())["git"]["status"], "PASS")
            with patch.object(d, "run", return_value="version"), contextlib.redirect_stdout(out):
                d.main("installed")
            self.assertIn(d.PYTHON, out.getvalue())
            self.assertFalse(self.path.exists())

    def test_probe_captures_actual_pid_and_time(self):
        with patch.object(d.sp, "Popen") as popen, \
             patch.object(d.time, "time_ns", side_effect=[10000000, 12000000]):
            proc = popen.return_value.__enter__.return_value
            proc.pid, proc.returncode = 73, 7
            proc.communicate.return_value = (b"000 000", None)
            result = d.probe("denial")
        self.assertEqual(result["status"], "BLOCKED")
        self.assertEqual(result["evidence"], dict(pid=73, start=10, end=12, eligible=True))
        self.assertEqual(popen.call_args.args[0][-1], "https://example.com/")

    def test_network_evidence(self):
        for exit_code, reply, expected in [(56, b"000 403", "BLOCKED"), (0, b"403 000", "BLOCKED"),
                                           (7, b"000 000", "BLOCKED"), (0, b"200 000", "FAIL")]:
            probe = subprocess.CompletedProcess([], exit_code, reply, b"private detail")
            out = io.StringIO()
            with patch.object(d.sp, "run", return_value=probe), contextlib.redirect_stdout(out):
                ok = d.check("negative", lambda: d.http_probe("example.com", negative=True))
            self.assertEqual(ok, expected == "PASS")
            self.assertIn("[" + expected + "]", out.getvalue())
            self.assertIn("exit " + str(exit_code), out.getvalue())
            self.assertNotIn("private", out.getvalue())

    def test_separate_tool_network(self):
        with patch.object(d, "python_network", side_effect=ValueError("unavailable")), \
             patch.object(d, "uv_network") as uv, patch.object(d, "npm_network") as npm:
            with self.assertRaises(ValueError):
                d.network("python")
            uv.assert_called_once()
            npm.assert_not_called()
        with patch.object(d, "npm_network") as npm:
            d.network("node")
            npm.assert_called_once()
        with self.assertRaises(ValueError):
            d.network("all")

    def test_optional_authentication(self):
        out = io.StringIO()
        with patch.object(d, "token_for", side_effect=ValueError("missing")), \
             patch.object(d, "api", side_effect=AssertionError), \
             patch.object(d, "remote", side_effect=AssertionError), contextlib.redirect_stdout(out):
            with self.assertRaises(ValueError):
                d.access(REPO)
        self.assertIn("[BLOCKED]", out.getvalue())
        self.assertIn("[SKIPPED]", out.getvalue())
        self.assertNotIn("[FAIL]", out.getvalue())

    def test_inline_sign_in_and_continuation(self):
        source = (ROOT / "bin/aiw-codex").read_text()
        wrapper = source[source.index("github_with_login() {"):source.index("conversation() {")]
        script = wrapper + """
login_terminal() { return 0; }
report() { :; }
github_login() { echo login; return "$LOGIN"; }
github_operation() { echo "$*"; return "$RC"; }
github_with_login github example/sample PATCH issues/20
"""
        op = "github example/sample PATCH issues/20"
        for rc, answers, login, expected in (
                (77, "y\ny\n", 0, [op, "login", op]),
                (77, "n\n", 0, [op]), (77, "y\nn\n", 0, [op, "login"]),
                (77, "y\ny\n", 1, [op, "login"]), (78, "y\ny\n", 0, [op, "login"]),
                (1, "y\ny\n", 0, [op]), (130, "y\ny\n", 0, [op]), (0, "", 0, [op])):
            result = subprocess.run(["bash", "-eu", "-c", script], input=answers, text=True,
                                    env=dict(os.environ, RC=str(rc), LOGIN=str(login)), capture_output=True)
            self.assertEqual(result.stdout.splitlines(), expected)
            self.assertEqual(result.returncode, login or rc)

    def test_public_read_and_write_guards(self):
        with patch.object(d, "cached_token", return_value=None), patch.object(d, "api", return_value={}) as api:
            d.github(REPO, "GET", "issues")
            api.assert_called_once_with(None, "repos/example/sample/issues", "GET", None)
            with patch.object(d, "token_for", self.original), self.assertRaises(d.AuthenticationRequired) as error:
                d.github(REPO, "POST", "issues")
            self.assertTrue(error.exception.resumable)
            self.assertEqual(api.call_count, 1)
        with patch.object(d, "api", side_effect=d.RejectedCredential("rejected")) as api, \
             patch("builtins.input", side_effect=['{"title":"test"}', 'y']), \
             self.assertRaises(d.RejectedCredential) as error:
            d.github(REPO, "POST", "issues")
        self.assertFalse(error.exception.resumable)
        self.assertEqual(api.call_count, 1)

    def test_fixed_auth_diagnostics(self):
        for status, message, kind, expected in (
                (401, "token expired", d.RejectedCredential, "expired token"),
                (401, "Bad credentials", d.RejectedCredential, "rejected"),
                (403, "Resource not accessible by personal access token", d.AuthenticationRequired, "Insufficient"),
                (403, "rate limit exceeded", d.GitHubError, "rate limit"),
                (403, "denied", d.GitHubError, "access denied"),
                (404, "Not Found", d.GitHubError, "missing or inaccessible")):
            body = json.dumps({"message": message + " fixture-secret"}).encode()
            with self.assertRaisesRegex(kind, expected) as error:
                d.api_error(status, body, True)
            self.assertNotIn("fixture-secret", str(error.exception))

    def test_api_status_is_sanitized(self):
        result = subprocess.CompletedProcess([], 0, b"private response\n401", b"private error")
        with patch.object(d.sp, "run", return_value=result) as run:
            with self.assertRaisesRegex(ValueError, r"GitHub rejected the token .*401"):
                d.api("fixture-secret", "user")
        self.assertNotIn("fixture-secret", repr(run.call_args.args))
        self.assertIn(b"fixture-secret", run.call_args.kwargs["input"])

    def test_optional_network_delta(self):
        base, node = [json.loads((ROOT / "agents/codex" / p).read_text())
                      for p in ("policy.yaml", "policy-node.yaml")]
        npm = node["network_policies"].pop("npm")
        self.assertEqual(base, node)
        self.assertEqual(npm["endpoints"], [{"host": "registry.npmjs.org", "port": 443, "tls": "skip"}])
        self.assertEqual(npm["binaries"], [{"path": "/opt/node/bin/node"}])


if __name__ == "__main__":
    unittest.main(verbosity=2)
