#!/usr/bin/env python3
"""Mocked operator contracts: no host, gateway, network or sandbox mutation."""
import importlib.util
import io
import json
from pathlib import Path
import unittest
import tempfile
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("cockpit", ROOT / "bin/aiw-cockpit.py")
c = importlib.util.module_from_spec(spec)
spec.loader.exec_module(c)


class CockpitContract(unittest.TestCase):
    def test_local_auth_status_and_advanced_duration(self):
        with patch.object(c, "invoke", side_effect=["cached", "missing", OSError()]) as run:
            self.assertIn("one or more", c.github_label(c.github_status("box")))
            self.assertIn("Not signed in", c.github_label(c.github_status("box", "owner/project"), project=True))
            run.assert_called_with("codex", "github-status", "box", "owner/project", capture=True)
            self.assertEqual(c.github_status("box"), "unknown")
        with patch.object(c, "ask", side_effect=["3", "4", "0"]), \
             patch.object(c, "invoke", side_effect=["8", 0]) as run:
            c.advanced_admin("box")
            run.assert_called_with("codex", "lifetime", "box", "24")
            self.assertEqual(run.call_count, 2)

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

    @patch.object(c, "github_status", return_value="cached")
    def test_numbered_project_navigation(self, status):
        with patch.object(c, "inventory", return_value=[("one", "Ready")]), \
             patch.object(c, "invoke", side_effect=["", '{"org/example":"cached"}', "feature", 0, "feature", "{}"]), \
             patch.object(c, "ask", side_effect=["1", "1", "2", "0", "0", "0"]), \
             patch("builtins.print") as output:
            c.sandbox_menu("codex", "one")
            c.invoke.assert_any_call("codex", "resume", "one", "org/example")
            output.assert_any_call("\n--- one / org/example [feature] ---")

    @patch.object(c, "github_status", return_value="missing")
    def test_empty_workspace_and_login(self, status):
        with patch.object(c, "repositories", return_value={}), patch.object(c, "invoke") as run:
            for signed_in, action in [(False, "login"), (True, "chat")]:
                with patch.object(c, "ask", side_effect=["3", "1", "0", "0"]):
                    c.projects("one", signed_in)
                run.assert_any_call("codex", action, "one")
        with patch.object(c, "inventory", return_value=[("one", "Ready")]), \
             patch.object(c, "invoke", side_effect=[OSError(), 0, OSError()]) as run, \
             patch.object(c, "ask", side_effect=["6", "1", "0", "0"]):
            c.sandbox_menu("codex", "one")
            run.assert_any_call("codex", "login", "one")

    def test_project_list_and_headers_track_repository_sign_in(self):
        before = {"org/first": "cached", "org/second": "missing", "org/third": "unknown"}
        after = {**before, "org/second": "cached"}
        with patch.object(c, "invoke", side_effect=[json.dumps(before), "work", 0, "cached",
                                                  json.dumps(after)]) as run, \
             patch.object(c, "ask", side_effect=["2", "5", "0", "6", "1", "0", "0", "0"]), \
             patch("sys.stdout", new_callable=io.StringIO) as output:
            c.projects("box", True)
        first, second = output.getvalue().split("--- Projects in box ---\n")[1:]
        self.assertTrue(first.startswith("ChatGPT: Signed in\n 1) org/first   [GitHub: Sign-in cached]\n"
                                         " 2) org/second  [GitHub: Not signed in]\n"
                                         " 3) org/third   [GitHub: Unknown]\n"))
        for suffix in ("", " / Git", " / Settings"):
            self.assertIn(f"--- box / org/second [work]{suffix} ---\nChatGPT: Signed in\n"
                          "GitHub: Not signed in for this repository\n 1)", first)
        self.assertIn(" 2) org/second  [GitHub: Sign-in cached]", second)
        self.assertEqual([call.args[1] for call in run.call_args_list],
                         ["projects-json", "branch", "auth", "github-status", "projects-json"])
        run.assert_any_call("codex", "auth", "box", "org/second")

    def test_admin_header_refreshes_after_clear(self):
        with patch.object(c, "invoke", side_effect=[0, "missing"]), \
             patch.object(c, "ask", side_effect=["2", "0"]), \
             patch("sys.stdout", new_callable=io.StringIO) as output:
            c.codex_group("one", "admin", True, c.github_label("cached"))
        self.assertIn("--- one / admin ---\nChatGPT: Signed in\nGitHub: Not signed in\n", output.getvalue())

    def test_project_conversation_choices(self):
        for index, (label, action) in enumerate(c.CONVERSATIONS, 1):
            for scenario, answers, auth_codes, expected in (
                    ("cached", [], [], [action]),
                    ("missing", ["1"], [0], ["auth", action]),
                    ("other project", ["2"], [], [action]),
                    ("cache lost", ["0"], [], []),
                    ("unknown", ["2"], [], [action]),
                    ("failed", ["1", "0"], [1], ["auth"]),
                    ("retry", ["1", "1"], [1, 0], ["auth", "auth", action]),
                    ("cancelled", ["1", "2"], [130], ["auth", action])):
                with self.subTest(action=action, scenario=scenario):
                    auth = iter(auth_codes)
                    cache = {"other/repo"} if scenario == "other project" else set()
                    if scenario in ("cached", "cache lost"):
                        cache.add("org/project")
                    calls = []

                    def run(agent, command, name, repo, *, capture=False):
                        self.assertEqual((agent, name, repo), ("codex", "box", "org/project"))
                        if command == "branch":
                            return "work"
                        if command == "github-status":
                            self.assertTrue(capture)
                            if scenario == "unknown":
                                raise OSError()
                            state = "cached" if repo in cache else "missing"
                            if scenario == "cache lost":
                                cache.clear()
                            return state
                        self.assertFalse(capture)
                        calls.append(command)
                        if command == "auth":
                            rc = next(auth)
                            if rc == 0:
                                cache.add(repo)
                            return rc
                        return 1  # Even a failed launch must never be replayed.

                    with patch.object(c, "invoke", side_effect=run), \
                         patch.object(c, "ask", side_effect=[str(index), *answers, "0"]), \
                         patch("builtins.print") as output:
                        self.assertTrue(c.project_menu("box", "org/project", True))
                    self.assertEqual(calls, expected)
                    output.assert_any_call("ChatGPT:", "Signed in")
                    if scenario == "cached":
                        output.assert_any_call("GitHub:", "Sign-in cached for this repository (local check)")
                    else:
                        output.assert_any_call(f"\n--- box / org/project [work] / {label} ---")
                    if scenario == "unknown":
                        output.assert_any_call("GitHub:", "Unknown")

    def test_chatgpt_first_preserves_conversation_choice(self):
        for index, (_, action) in enumerate(c.CONVERSATIONS, 1):
            for rc in (0, 130):
                with self.subTest(action=action, rc=rc), \
                     patch.object(c, "ask", side_effect=[str(index), "1", "2", "0"] if not rc
                                  else [str(index), "1", "0"]), \
                     patch.object(c, "github_status", return_value="missing"), \
                     patch.object(c, "signed_in_now", return_value=not rc), \
                     patch.object(c, "invoke", side_effect=["work", rc, 0, "work"]) as run:
                    self.assertEqual(c.project_menu("box", "org/project", False), not rc)
                    self.assertEqual([call.args[1] for call in run.call_args_list],
                                     ["branch", "login"] + ([] if rc else [action, "branch"]))

    def test_explicit_renewal_stays_in_settings(self):
        with patch.object(c, "ask", side_effect=["6", "1", "0", "0"]), \
             patch.object(c, "github_status", return_value="cached"), \
             patch.object(c, "invoke", side_effect=["work", 0]) as run:
            c.project_menu("box", "org/project", True)
            run.assert_called_with("codex", "auth", "box", "org/project")

    def test_unavailable_inventory_never_becomes_empty(self):
        for result in (OSError(), c.subprocess.CalledProcessError(1, "projects-json"),
                       "", "null", "[]", "[1]", '{"invalid":"cached"}', '{"org/repo":"wrong"}',
                       '{"org/repo"'):
            with patch.object(c, "invoke", side_effect=[result]), \
                 patch.object(c, "choose", return_value=None) as choose:
                self.assertTrue(c.projects("one", True))
                self.assertEqual([key for _, key in choose.call_args.args[1]], ["retry", "shell"])
        with patch.object(c, "invoke", side_effect=[OSError(), 0, "", "{}"]) as run, \
             patch.object(c, "choose", side_effect=["shell", "retry", None]) as choose:
            c.projects("one", True)
            run.assert_any_call("codex", "shell", "one")
            self.assertEqual([key for _, key in choose.call_args.args[1]], ["+", "private", "."])

    def test_top_order_and_exit(self):
        with patch.object(c, "ask", return_value="0"), patch("builtins.print") as output:
            c.main()
        self.assertEqual([call.args[0] for call in output.call_args_list[1:]],
                         [" 1) OpenShell + Codex", " 2) Open WebUI", " 3) NemoClaw + OpenShell",
                          " 4) System administration", " 0) Exit"])

    def test_independent_diagnostics(self):
        with patch.object(c, "ask", side_effect=["5", "6", "0"]), patch.object(c, "invoke") as run:
            c.codex_group("one", "diagnostics", False)
            self.assertEqual([call.args[1] for call in run.call_args_list], ["isolation", "denial"])

    def test_development_disclosure(self):
        with patch.object(c, "ask", side_effect=["1", "2", "2", "6", "0", "3", "0"]), \
             patch.object(c, "results_menu") as results, patch.object(c, "invoke") as run:
            c.development_menu("one")
            self.assertEqual([call.args[1] for call in results.call_args_list],
                             [list(c.CHECKS), ["python"], ["npm"]])
            run.assert_called_once_with("codex", "installed", "one")

    def test_retry_and_details(self):
        first = {key: {"status": state, "detail": "technical detail"}
                 for key, state in zip(c.CHECKS, ["PASS", "FAIL", "BLOCKED", "SKIPPED"])}
        second = {key: {"status": "PASS", "detail": "fixed"} for key in ("python", "node")}
        with patch.object(c, "ask", side_effect=["1", "2", "0"]), patch("builtins.print") as output, \
             patch.object(c, "run_checks", side_effect=[dict(first), second]) as run:
            c.results_menu("one", list(first))
            self.assertEqual(run.call_count, 2)
            run.assert_called_with("one", ["python", "node"])
            output.assert_any_call("1 passed · 1 blocked · 1 failed · 1 skipped")
            output.assert_any_call("3 passed · 0 blocked · 0 failed · 1 skipped")
            output.assert_any_call("  technical detail")

    def snapshot_json(self, profile="policy-node.yaml", name="one", uid="id"):
        policy = json.loads((ROOT / "agents/codex" / profile).read_text())
        return json.dumps(dict(name=name, id=uid, workspace="default", phase="Ready", policy=policy))

    def test_full_run_follows_effective_policy(self):
        for snapshot, state in [(self.snapshot_json(), "PASS"), (self.snapshot_json("policy.yaml"), "SKIPPED"),
                                (self.snapshot_json(name="wrong"), "BLOCKED"), ("{}", "BLOCKED")]:
            def reply(agent, action, name, *args, **kwargs):
                self.assertEqual((agent, name), ("codex", "one"))
                self.assertIn(action, ("snapshot", "probe"))
                if action == "snapshot":
                    return snapshot
                self.assertEqual("npm" in args[0].split(","), state == "PASS")
                return json.dumps({key: {"status": "PASS", "detail": "ok"} for key in args[0].split(",")})
            with patch.object(c, "invoke", side_effect=reply) as run:
                result = c.run_checks("one", list(c.CHECKS))
                self.assertEqual(run.call_count, 2)
                self.assertEqual(result["npm"]["status"], state)
                self.assertEqual(result["git"]["status"], "PASS")
                self.assertEqual(result["denial"]["status"], "BLOCKED")
                self.assertEqual(list(result), list(c.CHECKS))

    def test_exact_native_denial_only(self):
        line = ("[1234.567] [sandbox] [OCSF ] [ocsf] NET:OPEN [MED] DENIED /usr/bin/curl(42)"
                " -> example.com:443 [reason:transparent_tcp_policy_denied]")
        evidence = dict(pid=42, start=1234560, end=1234570, eligible=True)
        self.assertTrue(c.matching_denial(line, evidence))
        for source, other in (("1234.567", "1234.559"), ("1234.567", "1234.571"),
                              ("sandbox", "gateway"), ("42", "43"), ("DENIED", "ALLOWED"),
                              ("example.com", "other.example.com"), ("443", "80"), ("curl", "other"),
                              ("policy_denied", "mapping_denied")):
            self.assertFalse(c.matching_denial(line.replace(source, other), evidence))
        for after, state in [(self.snapshot_json(), "PASS"), (self.snapshot_json(uid="new"), "BLOCKED")]:
            payload = json.dumps({"denial": {"status": "BLOCKED", "detail": "curl exit 7",
                                              "evidence": evidence}})
            with patch.object(c.time, "sleep"), patch.object(c, "invoke", side_effect=[
                    self.snapshot_json(), payload, "", line, after]) as run:
                result = c.run_checks("one", ["denial"])
                run.assert_any_call("codex", "denial-logs", "one", capture=True)
                self.assertEqual(result["denial"]["status"], state)

    def test_missing_logs_stay_blocked(self):
        row = dict(status="BLOCKED", detail="HTTP 000", evidence={"eligible": True})
        with patch.object(c.time, "sleep"), patch.object(c, "invoke", side_effect=OSError()):
            c.correlate("one", ("id", None, None), row)
        self.assertEqual(row["status"], "BLOCKED")

    def test_back_requires_zero(self):
        with patch("builtins.input", side_effect=["", "q", KeyboardInterrupt(), "0"]) as answer:
            self.assertIsNone(c.choose("Read only", [("Status", "status")]))
        self.assertEqual(answer.call_count, 4)

    def test_action_groups_persist(self):
        for group, key in (("diagnostics", "status"), ("admin", "logout")):
            number = "1" if group == "diagnostics" else "2"
            with patch.object(c, "ask", side_effect=[number] * 3 + ["0"]), \
                 patch.object(c, "invoke", side_effect=[0, 1, 130]) as run:
                c.codex_group("one", group, True)
                self.assertEqual(run.call_count, 3)
                run.assert_called_with("codex", key, "one")
        with patch.object(c, "ask", side_effect=["1", "", "2", "", "0"]), \
             patch.object(c, "invoke") as run:
            c.codex_group("one", "transfer", True)
            run.assert_not_called()
        with patch.object(c, "ask", side_effect=["3", "3"]), \
             patch.object(c, "invoke", side_effect=[1, 0]):
            self.assertIsNone(c.codex_group("one", "admin", True))

    @patch.object(c, "github_status", return_value="missing")
    def test_project_groups_refresh_after_switch(self, status):
        with patch.object(c, "ask", side_effect=["5", "1", "2", "1", "0", "6", "2", "2", "0", "0"]), \
             patch.object(c, "invoke", side_effect=["old", 0, 0, "new", 1, 130, 0]) as run, \
             patch("builtins.print") as output:
            c.project_menu("one", "org/repo", True)
            self.assertEqual([call.args[1] for call in run.call_args_list],
                             ["branch", "repo-status", "switch", "branch", "repo-status", "access", "access"])
            output.assert_any_call("\n--- one / org/repo [new] / Git ---")

    def test_deployment_management_stays_after_create_and_switch(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = c.deployments.Deployments(Path(tmp))
            original = store.initialize()
            with patch.object(c, "ask", side_effect=["2", "other", "1", "0"]) as answer:
                self.assertEqual(c.manage_deployment(store, original), original)
                self.assertEqual(answer.call_count, 4)

    def test_webui_and_system_stay(self):
        for menu in (c.webui_menu, c.diagnostics_menu):
            with patch.object(c, "webui_state", return_value="active"), \
                 patch.object(c, "ask", side_effect=["1", "1", "1", "0"]), \
                 patch.object(c, "invoke", side_effect=[1, 130, 0]) as run:
                menu()
                self.assertEqual(run.call_count, 3)

    def test_empty_gateway_and_error(self):
        with patch.object(Path, "exists", return_value=True), \
             patch.object(c, "inventory", side_effect=[[], ValueError()]), \
             patch.object(c, "invoke") as run, patch.object(c, "ask", side_effect=["2", "0"]):
            c.agent_menu("codex")
            run.assert_called_once_with("codex", "monitor")

    def test_phase_actions(self):
        def keys(agent, phase):
            return {action for _, action in c.sandbox_actions(agent, phase)}
        self.assertEqual([key for _, key in c.sandbox_actions("codex", "Ready")],
                         ["projects", "shell", "transfer", "development", "diagnostics", "admin"])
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

    def test_local_deployment_identity_and_isolation(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = c.deployments.Deployments(Path(tmp) / "hermes")
            default = store.initialize()
            self.assertEqual(store.initialize(), default)
            _, path, doc = store.selected()
            self.assertEqual(doc["metadata"]["name"], "default")
            self.assertEqual(doc["spec"]["sandboxes"], {})
            self.assertFalse((path / ".nemoclaw").exists())
            with self.assertRaises(c.deployments.Error):
                store.require_first_apply(default)
            other = store.create("project-a")
            self.assertNotEqual(default, other)
            store.rename(other, "project-b")
            self.assertEqual(store.selected()[0], other)
            self.assertEqual(store.selected()[2]["metadata"]["name"], "project-b")
            with self.assertRaises(c.deployments.Error):
                store.rename(other, "default")
            store.switch(default)
            self.assertEqual(store.selected()[0], default)
            self.assertEqual(store.selected(other)[2]["metadata"]["uid"], other)
            (path / ".nemoclaw").mkdir()
            with self.assertRaises(c.deployments.Error):
                store.rename(default, "blocked")
            self.assertEqual(store.selected(default)[2]["metadata"]["name"], "default")

    def test_native_multi_sandbox_draft_and_conflicting_provider(self):
        spec = importlib.util.spec_from_file_location(
            "native_generator", ROOT / "agents/hermes/deployment.py")
        generator = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(generator)
        with tempfile.TemporaryDirectory() as tmp:
            store = c.deployments.Deployments(Path(tmp) / "hermes")
            uid = store.initialize()
            def generate(name, provider="openrouter", endpoint=None):
                return generator.deployment(uid, "1000", "image@sha256:" + "a"*64,
                                            "model", name, provider, endpoint, "default")
            store.add(uid, generate("first"))
            store.add(uid, generate("second", "dispatcher", "https://dispatcher.example.test/v1"))
            self.assertEqual(set(store.selected()[2]["spec"]["sandboxes"]), {"first", "second"})
            with self.assertRaises(c.deployments.Error):
                store.add(uid, generate("first"))
            with self.assertRaises(c.deployments.Error):
                store.add(uid, generate("third", "dispatcher", "https://other.example.test/v1"))
            self.assertEqual(set(store.selected()[2]["spec"]["sandboxes"]), {"first", "second"})
            path = store.require_first_apply(uid)
            other = store.create("other")
            store.add(other, generator.deployment(other, "1000", "image@sha256:" + "a"*64,
                                                  "model", "first", deployment_name="other"))
            (path / ".nemoclaw").mkdir(mode=0o700)
            with self.assertRaises(c.deployments.Error):
                store.require_first_apply(other)
            with self.assertRaises(c.deployments.Error):
                store.add(uid, generate("third"))
            self.assertEqual(set(store.selected(other)[2]["spec"]["sandboxes"]), {"first"})

    def test_hermes_invocation_pins_selected_deployment(self):
        with patch.object(c, "ACTIVE_DEPLOYMENT", "selected"), patch.object(c.subprocess, "run") as run:
            run.return_value.stdout = "{}"
            c.invoke("hermes", "list", capture=True, env={"AIW_PAGE_TOKEN": "x"})
            self.assertEqual(run.call_args.kwargs["env"], {"AIW_PAGE_TOKEN": "x", "AIW_DEPLOYMENT_UID": "selected"})
            c.invoke("codex", "list", capture=True, env={"AIW_PAGE_TOKEN": "x"})
            self.assertEqual(run.call_args.kwargs["env"], {"AIW_PAGE_TOKEN": "x"})

    def test_authoring_lock_fails_without_waiting(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = c.deployments.Deployments(Path(tmp) / "hermes")
            store.initialize()
            with store.locked():
                with self.assertRaises(c.deployments.Error):
                    store.create("blocked")
            self.assertEqual(len(store.all()), 1)

    def test_progress_cleanup_and_cancellation(self):
        import contextlib
        import io
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            with self.assertRaises(KeyboardInterrupt):
                with c.progress("Read-only test"):
                    raise KeyboardInterrupt
        self.assertIn("Read-only test", err.getvalue())
        self.assertFalse(any(t.name.startswith("Thread-") and t.is_alive()
                             for t in c.threading.enumerate()))
        with patch.object(c.subprocess, "run", side_effect=KeyboardInterrupt):
            self.assertEqual(c.invoke("codex", "shell", "test"), 130)
        with patch.object(c.subprocess, "run", side_effect=OSError):
            self.assertEqual(c.invoke("codex", "shell", "test"), 1)

    def test_webui_actions(self):
        self.assertEqual(c.webui_actions("absent"), [("Install Open WebUI", "install")])
        keys = {action for _, action in c.webui_actions("active")}
        self.assertTrue({"open", "stop", "restart", "status", "logs", "update"} <= keys)
        self.assertNotIn("install", keys)
        self.assertNotIn("stop", {a for _, a in c.webui_actions("inactive")})
        self.assertIn(("Start and open in browser", "open"), c.webui_actions("inactive"))


if __name__ == "__main__":
    unittest.main()
