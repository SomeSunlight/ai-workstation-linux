"""Exercise real Git and ephemeral cache in CI. No external repository or credentials."""
import contextlib
import importlib.util
import io
import json
import os
from pathlib import Path
import subprocess
import tempfile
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
        d.run("git", *d.AUTH, "credential", "approve", data=data)
        self.assertEqual(self.original(REPO), "github_pat_dummy")
        with self.assertRaises(ValueError):
            self.original("example/other")

    def test_cancel_push(self):
        d.clone(REPO)
        with patch("builtins.input", return_value="y"), self.assertRaises(ValueError):
            d.test_push(REPO)
        self.assertEqual(d.git(self.source, "branch", "--list"), "* main")

    def test_profiles_and_preflight_failure(self):
        d.clone(REPO)
        for name in ("pyproject.toml", "uv.lock", "package-lock.json", "package.json"):
            (self.path / name).write_text("{}")
        self.assertEqual(d.profiles(self.path), (True, True))
        self.assertEqual(d.tests(self.path)[0], ["uv", "sync", "--locked"])
        with patch.object(d, "isolation", side_effect=ValueError), patch.object(d, "login_status", return_value="ChatGPT"), \
             patch.object(d, "api", side_effect=ValueError), patch.object(d, "run", return_value="ok"), \
             patch.object(d, "checkout", return_value=self.path), self.assertRaisesRegex(ValueError, "GitHub REST"):
            d.preflight(REPO)

    def test_optional_network_delta(self):
        base, node = [json.loads((ROOT / "agents/codex" / p).read_text())
                      for p in ("policy.yaml", "policy-node.yaml")]
        npm = node["network_policies"].pop("npm")
        self.assertEqual(base, node)
        self.assertEqual(npm["endpoints"], [{"host": "registry.npmjs.org", "port": 443, "tls": "skip"}])
        self.assertEqual(npm["binaries"], [{"path": "/opt/node/bin/node"}])


if __name__ == "__main__":
    unittest.main(verbosity=2)
