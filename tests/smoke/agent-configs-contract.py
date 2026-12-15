#!/usr/bin/env python3
"""Source contracts, not a substitute for live OpenShell enforcement."""
import json
import pathlib
import re
import unittest
ROOT = pathlib.Path(__file__).resolve().parents[2]
def read(name):
    return (ROOT / name).read_text()
class AgentContract(unittest.TestCase):
    def test_policy(self):
        policy = json.loads(read("agents/codex/policy.yaml"))
        self.assertEqual(policy["landlock"]["compatibility"], "hard_requirement")
        self.assertEqual(policy["process"]["run_as_user"], "sandbox")
        self.assertFalse(policy["filesystem_policy"]["include_workdir"])
        self.assertEqual(set(policy["filesystem_policy"]["read_write"]), {"/sandbox", "/tmp", "/dev/null"})
        hosts = {e["host"] for rule in policy["network_policies"].values() for e in rule["endpoints"]}
        self.assertEqual(hosts, {"auth.openai.com","chatgpt.com","github.com","api.github.com","codeload.github.com","raw.githubusercontent.com","release-assets.githubusercontent.com","pypi.org","files.pythonhosted.org"})
        for rule in policy["network_policies"].values():
            for e in rule["endpoints"]:
                self.assertEqual(e["port"], 443)
                self.assertNotIn("*", e["host"])
            for binary in rule["binaries"]:
                self.assertTrue(binary["path"].startswith("/"))
                self.assertNotIn("*", binary["path"])
    def test_pins(self):
        p = json.loads(read("config/agent-configs.json"))
        self.assertEqual(p["codex"]["tag"], "rust-v0.177.4")
        self.assertRegex(p["codex"]["base_image"], r"^ghcr\.io/nvidia/openshell-community/sandboxes/base@sha256:[a-f0-9]{64}$")
        for hashes in (p["codex"]["archives"], p["openshell_packages"]):
            self.assertEqual(set(hashes), {"amd64", "arm64"})
            for value in hashes.values():
                self.assertRegex(value, r"^[a-f0-9]{64}$")
    def test_codex_native_boundary(self):
        script = read("bin/aiw-codex")
        for value in ("--no-auto-providers","--detach -- /usr/bin/sleep infinity","sandbox exec -n", "codex login --device-auth","resume --last","SQLITE_TMPDIR=/sandbox/.tmp","--ask-for-approval on-request","unset OPENAI_API_KEY CODEX_API_KEY"):
            self.assertIn(value, script)
        for value in ("sandbox connect","sandbox delete","--privileged","--env-from","--gateway-insecure","sudo podman"):
            self.assertNotIn(value, script)
        image = read("agents/codex/Containerfile")
        for value in ("USER sandbox","WORKDIR /sandbox","sha256sum -c -","git --version"):
            self.assertIn(value, image)
    def test_hermes_native_deployment(self):
        script = read("bin/aiw-hermes")
        apply = read("agents/hermes/first-apply.sh")
        self.assertIn('nemo apply "$CONFIG"', apply)
        self.assertIn('store preview "$cli"', apply)
        self.assertIn('source "$ROOT/agents/hermes/first-apply.sh"', script)
        self.assertIn('"OPENROUTER_API_KEY"', read("agents/hermes/deployment.py"))
        self.assertIn("nemo_fabric_adapters.hermes.terminal", script)
        # Execute the actual embedded configuration generator, independently of Podman.
        import subprocess, sys
        p = subprocess.run([sys.executable,str(ROOT / "agents/hermes/deployment.py"),"deadbeef-0000-4000-8000-000000000001","1000","example@sha256:"+"a"*64,"openai/gpt-4o-mini"],check=True,capture_output=True,text=True)
        cfg = json.loads(p.stdout)
        self.assertEqual(cfg["spec"]["gateway"]["target"]["podman"]["engine"],"unix:///run/user/1000/podman/podman.sock")
        self.assertEqual(cfg["spec"]["sandboxes"]["hermes"]["agent"]["inference"]["routes"][0]["overrides"]["model"],"openai/gpt-4o-mini")
    def test_named_dispatcher_configuration(self):
        import subprocess, sys
        args = [sys.executable,str(ROOT / "agents/hermes/deployment.py"),"deadbeef-0000-4000-8000-000000000001","1000","example@sha256:"+"a"*64,"local-model","--name","research","--provider","dispatcher","--endpoint"]
        out = subprocess.run(args+["https://dispatcher.example.test:8443/v1"],check=True,capture_output=True,text=True)
        cfg=json.loads(out.stdout)["spec"]
        self.assertEqual(list(cfg["sandboxes"]),["research"])
        provider=cfg["inferenceProviders"]["dispatcher"]
        self.assertEqual(provider["credential"],{"env":"AIW_DISPATCHER_API_KEY"})
        self.assertEqual(provider["endpoint"],"https://dispatcher.example.test:8443/v1")
        self.assertEqual(cfg["sandboxes"]["research"]["agent"]["inference"]["routes"][0]["providerRef"],"dispatcher")
        for invalid in ("http://dispatcher.example.test/v1","https://user:password@dispatcher.example.test/v1","https://dispatcher.example.test/v1?key=secret","https://dispatcher.example.test/v1#token"):
            result=subprocess.run(args+[invalid],capture_output=True,text=True)
            self.assertNotEqual(result.returncode,0)
            self.assertEqual(result.stdout,"")
if __name__ == "__main__":
    unittest.main()
