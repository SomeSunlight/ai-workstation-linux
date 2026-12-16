#!/usr/bin/env python3
"""Thin interactive operator. Runtime identity is owned by the selected vendor."""
import contextlib
import importlib.util
import json
import os
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys
import threading
import time

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "bin/aiw-nemo"
ACTIVE_DEPLOYMENT = None
spec = importlib.util.spec_from_file_location("aiw_deployments", ROOT / "agents/hermes/deployments.py")
deployments = importlib.util.module_from_spec(spec)
spec.loader.exec_module(deployments)

NAME = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\Z")


@contextlib.contextmanager
def progress(label):
    done = threading.Event()
    started = time.monotonic()
    print(f"[..] {label}", file=sys.stderr, flush=True)

    def report():
        delay = 2
        while not done.wait(delay):
            print(f"[..] {label} — still waiting ({int(time.monotonic()-started)}s)",
                  file=sys.stderr, flush=True)
            delay = 5

    worker = threading.Thread(target=report, daemon=True)
    worker.start()
    try:
        yield
    finally:
        done.set()
        worker.join()


def invoke(*args, capture=False, env=None):
    """Foreground interaction or bounded noninteractive probe, never both."""
    if args and args[0] == "hermes" and ACTIVE_DEPLOYMENT is not None:
        env = {**(os.environ if env is None else env), "AIW_DEPLOYMENT_UID": ACTIVE_DEPLOYMENT}
    try:
        if capture:
            return subprocess.run([str(CLI), *args], text=True, capture_output=True,
                                  stdin=subprocess.DEVNULL, timeout=30, env=env, check=True).stdout
        if args[-1] == "logs" or len(args) > 1 and args[1] == "logs":
            print("[..] Reading logs — Ctrl+C returns to the menu.", flush=True)
        else:
            print("[..] " + " ".join(args[:2]) + " — follow terminal prompts or progress.", flush=True)
        # Only read-only, noninteractive host and sandbox status probes get a
        # separate heartbeat. Vendor prompts and log following own the terminal.
        if args[0] in ("status", "verify") or len(args) > 1 and args[0] in ("codex", "hermes") and args[1] == "status":
            with progress("Reading status"):
                rc = subprocess.run([str(CLI), *args], env=env, stdin=subprocess.DEVNULL).returncode
        else:
            rc = subprocess.run([str(CLI), *args], env=env).returncode
        print(f"[{'OK' if rc == 0 else 'XX'}] Command exit {rc}.", flush=True)
        return rc
    except KeyboardInterrupt:
        print("\nCancelled. No automatic recovery.", file=sys.stderr, flush=True)
        if capture:
            raise
        return 130
    except OSError:
        if capture:
            raise
        print("[XX] Could not invoke AIW; inspect the installation.", file=sys.stderr)
        return 1


def inventory(agent):
    rows, tokens, seen = [], set(), set()
    token = ""
    with progress(f"Reading {agent} sandbox inventory"):
        while True:
            payload = json.loads(invoke(agent, "list", capture=True,
                                       env={**os.environ, "AIW_PAGE_TOKEN": token}))
            if not isinstance(payload["sandboxes"], list):
                raise ValueError("Invalid native inventory")
            for row in payload["sandboxes"]:
                name, phase = row["name"], row["phase"]
                if not isinstance(name, str) or not NAME.fullmatch(name) or name in seen:
                    raise ValueError("Invalid or duplicate sandbox name")
                if not isinstance(phase, str) or not phase.isalpha():
                    raise ValueError("Invalid phase")
                seen.add(name)
                rows.append((name, phase))
            token = payload["next_page_token"]
            if not isinstance(token, str) or token in tokens:
                raise ValueError("Invalid inventory continuation")
            if not token:
                return sorted(rows)
            tokens.add(token)


def ask(prompt):
    try:
        return input(prompt).strip()
    except (EOFError, KeyboardInterrupt):
        print("\nCancelled.")
        return ""


def choose(title, entries):
    print("\n--- " + title + " ---")
    for i, (label, _) in enumerate(entries, 1):
        print(f" {i}) {label}")
    print(" 0) Back")
    answer = ask("Selection: ")
    if answer in ("", "0", "q", "Q"):
        return None
    if answer.isascii() and answer.isdecimal() and len(answer) < 7:
        index = int(answer) - 1
        if 0 <= index < len(entries):
            return entries[index][1]
    print("Choose a displayed number. No action taken.")
    return ""


def transfer(agent, name, direction):
    print(f"Selected {agent} sandbox: {name}")
    print("Files or directories. Use /sandbox/workspace/... for normal sandbox data.")
    if direction == "upload":
        print("Native upload respects Git ignore rules. Do not upload credentials or unrelated private files.")
    else:
        print("Native download enforces the sandbox workspace boundary.")
    local = ask("Linux path (Enter cancels): ")
    if not local:
        return
    remote = ask("Sandbox path (Enter cancels): ")
    if not remote:
        return
    local = str(Path(local).expanduser().absolute())
    path = PurePosixPath(remote)
    if not remote.startswith("/sandbox/") or ".." in path.parts:
        print("Use an absolute path below /sandbox, without parent traversal.")
        return
    source, dest = (local, remote) if direction == "upload" else (remote, local)
    print(f"{direction.capitalize()} {source} -> {dest}")
    print("The native transfer may overwrite files at the destination or within a directory.")
    if ask("Authorize this transfer and possible overwrites? [y/N] ").lower() != "y":
        print("Cancelled. No files transferred.")
        return
    invoke(agent, direction, name, source, dest)


def sandbox_actions(agent, phase, signed_in=True):
    entries = [("Full upstream status", "status"), ("Sandbox logs", "logs")]
    if phase.casefold() == "ready":
        if agent == "codex":
            entries = [("New Codex conversation", "chat"),
                       ("Continue most recent conversation", "resume"),
                       ("Select a conversation (native Codex picker)", "sessions"),
                        ] + entries if signed_in else [("Sign in with ChatGPT (device code)", "login")] + entries
            entries += [("Repositories and development checks", "development"),
                        ("Check isolation before login", "isolation"), ("Login status", "login-status"), ("Codex gateway dashboard", "monitor"),
                        ("Follow live sandbox logs", "follow"), ("Effective policy", "policy")]
        else:
            entries = [("Open Hermes terminal (native /sessions; resume unqualified)", "chat")] + entries
        entries += [("Open shell inside sandbox", "shell"),
                    ("Upload file/directory", "upload"),
                    ("Download file/directory", "download")]
        if agent == "codex":
            entries.append(("Stop selected sandbox", "stop"))
    elif agent == "codex" and phase.casefold() == "stopped":
        entries.insert(0, ("Start selected sandbox", "start"))
    return entries


def repositories(name):
    try:
        with progress("Reading sandbox repositories"):
            rows = invoke("codex", "repos", name, capture=True).splitlines()
        if all(re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,99}/[A-Za-z0-9_][A-Za-z0-9_.-]{0,99}", row)
               for row in rows):
            return [(row, row) for row in rows]
    except (OSError, subprocess.SubprocessError):
        pass
    print("Cannot read repositories. Check sandbox Shell.")
    return None


def development_menu(name):
    while True:
        rows = repositories(name)
        if rows is None:
            return
        repo = choose(f"Repositories in {name}", rows + [("Add GitHub repository", "+")])
        if repo is None:
            return
        if not repo:
            continue
        if repo == "+":
            repo = ask("GitHub OWNER/REPO (Enter cancels): ")
            if not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,99}/[A-Za-z0-9_][A-Za-z0-9_.-]{0,99}", repo):
                print("No valid repository selected.")
                continue
            if invoke("codex", "auth", name, repo) == 0 and ask(f"Clone {repo} into {name}? [y/N] ").lower() == "y":
                invoke("codex", "clone", name, repo)
            continue
        while True:
            action = choose(f"{name} / {repo}", [
                ("Status", "repo-status"), ("GitHub sign-in / renew", "auth"),
                ("Set Git author (repository only)", "author"), ("GitHub Actions for HEAD", "actions"),
                ("Update clean branch (fast-forward only)", "update"),
                ("Development preflight", "preflight"), ("Review and run project tests", "tests"),
                ("Authorize remote test branch", "test-push")])
            if action is None:
                break
            if action:
                invoke("codex", action, name, repo)


def sandbox_menu(agent, name):
    while True:
        try:
            phase = dict(inventory(agent)).get(name)
        except (ValueError, KeyError, TypeError, OSError, subprocess.SubprocessError, KeyboardInterrupt):
            print("Sandbox state unknown. No lifecycle action offered.")
            return
        if phase is None:
            print("Selected sandbox no longer appears in upstream inventory.")
            return
        signed_in = False
        if agent == "codex" and phase.casefold() == "ready":
            try:
                with progress("Checking ChatGPT login"):
                    invoke(agent, "signed-in", name, capture=True)
                signed_in = True
            except (OSError, subprocess.SubprocessError):
                print("ChatGPT login unconfirmed. Check login status or use device login.")
        action = choose(f"{agent.title()} sandbox: {name} [{phase}]", sandbox_actions(agent, phase, signed_in))
        if action is None:
            return
        if not action:
            continue
        if agent == "codex" and action == "development":
            development_menu(name)
        elif agent == "codex" and action in ("chat", "resume", "sessions"):
            rows = repositories(name)
            if rows is not None:
                repo = choose("Conversation directory", rows + [("Workspace root", ".")]) if rows else "."
                if repo:
                    invoke(agent, action, name, *([] if repo == "." else [repo]))
        elif action in ("upload", "download"):
            transfer(agent, name, action)
        else:
            invoke(agent, action, name)


def create_codex():
    name = ask("New Codex sandbox name (lowercase letters, digits, hyphens; Enter cancels): ")
    if not name:
        return
    if not NAME.fullmatch(name):
        print("Invalid sandbox name. No changes made.")
        return
    print("Default HTTPS policy: Codex subscription, GitHub and PyPI. See agents/codex/policy.yaml.")
    npm = ask("Also allow /opt/node/bin/node to registry.npmjs.org:443 for npm? [y/N] ").lower() == "y"
    if ask(f"Create {name} without replacing any existing sandbox? [y/N] ").lower() == "y":
        invoke("codex", "install", name, *(["--allow-npm"] if npm else []))


def agent_menu(agent):
    if agent != "codex":
        raise ValueError("Use the NemoClaw deployment area")
    while True:
        marker = Path.home() / ".local/state/aiw/codex-gateway"
        entries = []
        if not marker.exists() and not marker.is_symlink():
            print("Codex setup not registered.")
            entries = [("Set up Codex and create a named sandbox", "create")]
        else:
            try:
                entries = [(f"{name} [{phase}]", ("sandbox", name))
                           for name, phase in inventory(agent)]
                entries.append(("Create another Codex sandbox", "create"))
            except (ValueError, KeyError, TypeError, OSError, subprocess.SubprocessError, KeyboardInterrupt):
                print("Native inventory unavailable — state unknown, not empty.")
                entries.append(("System status", "status"))
        action = choose("OpenShell + Codex", entries)
        if action is None:
            return
        if isinstance(action, tuple):
            sandbox_menu(agent, action[1])
        elif action == "create":
            create_codex()
        elif action == "status":
            invoke("status")


def manage_deployment(store, uid):
    while True:
        entries = [(doc["metadata"]["name"] + (" (current)" if other == uid else ""),
                    ("switch", other)) for other, (_, doc) in
                   sorted(store.all().items(), key=lambda row: row[1][1]["metadata"]["name"])]
        entries.append(("Create deployment", ("create", None)))
        _, directory, _ = store.selected(uid)
        state = directory / ".nemoclaw"
        if not state.exists() and not state.is_symlink():
            entries.append(("Rename current deployment", ("rename", uid)))
        action = choose("Switch / manage deployment", entries)
        if action is None:
            return uid
        if not action:
            continue
        kind, target = action
        try:
            if kind == "switch":
                store.switch(target)
                return target
            name = ask("Deployment name (lowercase; Enter cancels): ")
            if not name:
                continue
            if kind == "create":
                return store.create(name)
            store.rename(target, name)
        except (deployments.Error, OSError) as exc:
            print(str(exc))


def declared_model(sandbox):
    """Describe authored intent, not observed runtime provider state."""
    try:
        route = sandbox["agent"]["inference"]["routes"][0]
        return f"{route['providerRef']} / {route['overrides']['model']} (configured)"
    except (KeyError, IndexError, TypeError):
        return "Provider/model unknown"


def hermes_menu():
    global ACTIVE_DEPLOYMENT
    store = deployments.Deployments()
    try:
        uid = store.initialize()
        while True:
            ACTIVE_DEPLOYMENT = uid
            _, directory, doc = store.selected(uid)
            print(f"\nCurrent Deployment: {doc['metadata']['name']}")
            state = directory / ".nemoclaw"
            declared = doc["spec"]["sandboxes"]
            entries = []
            if state.exists() or state.is_symlink():
                try:
                    rows = dict(inventory("hermes"))
                    entries.extend((f"{name} [{rows.get(name, 'Unknown')}] — {declared_model(declared[name])}", ("sandbox", name))
                                   for name in sorted(declared) if name in rows)
                    for name in sorted(set(declared) - set(rows)):
                        print(f"{name} [Unknown — not in native inventory]")
                except (ValueError, KeyError, TypeError, OSError, subprocess.SubprocessError, KeyboardInterrupt):
                    print("Native inventory unavailable — state unknown, not empty.")
            else:
                entries.extend((f"{name} [Configured, not applied] — {declared_model(declared[name])}",
                                ("draft", name)) for name in sorted(declared))
                entries.append(("Configure named Hermes sandbox", "configure"))
                if declared:
                    try:
                        store.require_first_apply(uid)
                        entries.append(("Preview configured deployment (no apply)", "plan"))
                        entries.append(("Preview and apply configured deployment", "apply"))
                    except deployments.Error as exc:
                        print(str(exc))
            entries += [("Switch / manage deployment", "manage"), ("System status", "status")]
            action = choose("NemoClaw + OpenShell", entries)
            if action is None:
                return
            if isinstance(action, tuple):
                if action[0] == "sandbox":
                    sandbox_menu("hermes", action[1])
                else:
                    print(f"{action[1]}: {declared_model(declared[action[1]])}. No native runtime created.")
            elif action == "manage":
                uid = manage_deployment(store, uid)
            elif action == "configure":
                name = ask("New Hermes sandbox name (Enter cancels): ")
                if name and deployments.SANDBOX_NAME.fullmatch(name):
                    invoke("hermes", "configure", name)
                elif name:
                    print("Invalid sandbox name.")
            elif action in ("plan", "apply"):
                invoke("hermes", action)
            elif action == "status":
                invoke("status")
    except (deployments.Error, OSError) as exc:
        print(f"Deployment state unknown: {exc}")
    finally:
        ACTIVE_DEPLOYMENT = None


def webui_actions(state):
    if state == "absent":
        return [("Install Open WebUI", "install")]
    if state == "unknown":
        return [("Inspect status", "status")]
    entries = [("Open in browser", "open"), ("Status", "status"), ("Logs", "logs"),
               ("Update (guided selection, backup and health check)", "update")]
    if state == "active":
        return entries + [("Stop", "stop"), ("Restart", "restart")]
    if state in ("inactive", "failed"):
        return [("Start and open in browser", "open"), *entries[1:], ("Start", "start")]
    return [("Inspect status", "status"), ("Logs", "logs")]


def webui_state():
    # Reuse the accepted implementation's exact Quadlet and data checks.
    spec = importlib.util.spec_from_file_location("aiw_webui", ROOT / "bin/aiw-open-webui.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    w = module.Workbench()
    try:
        with progress("Checking Open WebUI"):
            if w.selected() is None:
                return "absent"
            w.guard_runtime()
            w.require_data()
            w.require_service()
            return w.active()
    except (module.Error, OSError, ValueError, subprocess.SubprocessError):
        return "unknown"


def webui_menu():
    while True:
        state = webui_state()
        action = choose(f"Open WebUI — {state}", webui_actions(state))
        if action is None:
            return
        if action:
            invoke("open-webui", action)


def diagnostics_menu():
    while True:
        action = choose("Host / diagnostics (read-only)", [
            ("Host and gateway status", "status"),
            ("Verify host installation", "verify"),
            ("Installed version", "--version")])
        if action is None:
            return
        if action:
            invoke(action)


def main():
    while True:
        action = choose("AI Workstation Linux — Operator cockpit", [
            ("OpenShell + Codex", "codex"),
            ("Open WebUI", "webui"),
            ("NemoClaw + OpenShell", "hermes"),
            ("Host / diagnostics", "diagnostics")])
        if action is None:
            return
        if action == "codex":
            agent_menu(action)
        elif action == "hermes":
            hermes_menu()
        elif action == "webui":
            webui_menu()
        elif action == "diagnostics":
            diagnostics_menu()


if __name__ == "__main__":
    main()
