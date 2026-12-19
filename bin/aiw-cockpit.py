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
def progress(label, immediate=True):
    done = threading.Event()
    started = time.monotonic()
    if immediate:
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
                                  stdin=subprocess.DEVNULL, timeout=240 if args[:2] == ("codex", "probe") else 30,
                                  env=env, check=True).stdout
        if args[-1] == "logs" or len(args) > 1 and args[1] == "logs":
            print("[..] Reading logs — Ctrl+C returns to the menu.", flush=True)
        else:
            print("[..] " + " ".join(args[:2]) + " — follow terminal prompts or progress.", flush=True)
        # Only read-only, noninteractive host and sandbox status probes get a
        # separate heartbeat. Vendor prompts and log following own the terminal.
        if (args[0] in ("status", "verify") or args[:2] == ("codex", "installed") or
                len(args) > 1 and args[0] in ("codex", "hermes") and args[1] == "status"):
            with progress("Reading installed tools" if args[:2] == ("codex", "installed") else "Reading status"):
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
    except EOFError:
        raise SystemExit(0) from None
    except KeyboardInterrupt:
        print("\nCancelled.")
        return ""


def choose(title, entries, *, details=()):
    print("\n--- " + title + " ---")
    for label, value in details:
        print(label, value)
    for i, (label, _) in enumerate(entries, 1):
        print(f" {i}) {label}")
    print(" 0) Exit" if title == "AI Workstation" else " 0) Back")
    while True:
        answer = ask("Selection: ")
        if answer == "0":
            return None
        if answer.isascii() and answer.isdecimal() and len(answer) < 7:
            index = int(answer) - 1
            if 0 <= index < len(entries):
                return entries[index][1]
        print("Choose a displayed number. No action taken.")


def signed_in_now(name):
    try:
        with progress("Checking ChatGPT login"):
            invoke("codex", "signed-in", name, capture=True)
        return True
    except (OSError, subprocess.SubprocessError, KeyboardInterrupt):
        return False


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
    status = [("Full upstream status", "status"), ("Sandbox logs", "logs")]
    if phase.casefold() == "stopped" and agent == "codex":
        return [("Start selected sandbox", "start"), *status]
    if phase.casefold() != "ready":
        return status
    if agent == "hermes":
        return [("Open Hermes terminal (native /sessions; resume unqualified)", "chat"),
                *status, ("Open shell inside sandbox", "shell"),
                ("Upload file/directory", "upload"), ("Download file/directory", "download")]
    return [("Work on a project", "projects"), ("Open sandbox shell", "shell"),
            ("Transfer files", "transfer"), ("Development environment", "development"),
            ("Diagnostics and monitoring", "diagnostics"),
            ("Sandbox administration", "admin")]


CONVERSATIONS = [("New Codex conversation", "chat"),
                 ("Continue last conversation", "resume"),
                 ("Select conversation", "sessions")]
CONVERSATION_LABELS = {action: label for label, action in CONVERSATIONS}
LOGIN = ("Sign in with ChatGPT (device code)", "login")
AUTH = ("GitHub authentication (sign in or renew)", "auth")


CHECKS = {
    "git": "Git", "python": "Python and uv", "node": "Node.js and npm",
    "github": "GitHub connectivity", "pypi": "Python package access",
    "npm": "npm registry", "host": "Host isolation checks", "denial": "Network isolation verification",
}
NETWORK = {
    "github": (("/usr/bin/curl", "github.com"), ("/usr/bin/curl", "api.github.com")),
    "pypi": (("/opt/aiw-python/bin/python3.14", "pypi.org"),
             ("/opt/aiw-python/bin/python3.14", "files.pythonhosted.org"),
             ("/usr/local/bin/uv", "pypi.org")),
    "npm": (("/opt/node/bin/node", "registry.npmjs.org"),),
}
PROBE_ERRORS = (ValueError, TypeError, KeyError, OSError, subprocess.SubprocessError)
DENIED = re.compile(
    r"\[(\d{1,12})\.(\d{3})\] \[sandbox\] \[OCSF \] \[ocsf\] "
    r"NET:OPEN \[MED\] DENIED /usr/bin/curl\(([1-9]\d{0,9})\) -> example\.com:443 "
    r"\[reason:transparent_tcp_policy_denied\]"
)


def snapshot(name):
    data = json.loads(invoke("codex", "snapshot", name, capture=True))
    if (data["name"] != name or data["workspace"] != "default" or not isinstance(data["id"], str)
            or not data["id"] or str(data["phase"]).lower() != "ready"):
        raise ValueError("Cannot identify Ready sandbox")
    identity = (data["id"], data.get("main_process_instance_id"), data.get("revision"))
    return identity, data["policy"]


def network_grants(policy):
    rules = policy["network_policies"]
    if not isinstance(rules, dict) or not all(isinstance(rule, dict) for rule in rules.values()):
        raise ValueError("Invalid rules")
    return {(binary["path"], endpoint["host"]) for rule in rules.values()
            for binary in rule.get("binaries", []) for endpoint in rule.get("endpoints", [])
            if endpoint["port"] == 443}


def matching_denial(lines, evidence):
    if not isinstance(evidence, dict) or evidence.get("eligible") is not True:
        return False
    pid, start, end = (evidence.get(key) for key in ("pid", "start", "end"))
    if not all(type(n) is int and n > 0 for n in (pid, start, end)) or not 0 <= end - start <= 15000:
        return False
    for line in lines.splitlines():
        match = DENIED.fullmatch(line)
        if match and int(match[3]) == pid and start <= int(match[1] + match[2]) <= end:
            return True
    return False


def correlate(name, identity, row):
    # The CLI scopes its log request to this sandbox. Never display or persist raw logs.
    if not identity or row["status"] != "BLOCKED" or not isinstance(row.get("evidence"), dict):
        return
    if row["evidence"].get("eligible") is not True:
        return
    for delay in (0, .5, 1):
        time.sleep(delay)
        try:
            logs = invoke("codex", "denial-logs", name, capture=True)
        except PROBE_ERRORS:
            return
        if matching_denial(logs, row["evidence"]):
            try:
                if snapshot(name)[0] != identity:
                    return
            except PROBE_ERRORS:
                return
            row["status"] = "PASS"
            row["detail"] = row["detail"].split(". Denial unproven")[0] + (
                f". Matched {name} supervisor policy denial for /usr/bin/curl "
                f"(PID {row['evidence']['pid']}) to example.com:443 during this probe.")
            return


def run_checks(name, keys):
    results = {}
    pending = list(keys)
    identity = None
    if any(key in NETWORK or key == "denial" for key in pending):
        try:
            with progress("Checking sandbox identity and effective network policy"):
                identity, policy = snapshot(name)
                grants = network_grants(policy)
        except PROBE_ERRORS:
            grants = None
        for key in NETWORK:
            if key not in pending or grants is not None and all(pair in grants for pair in NETWORK[key]):
                continue
            pending.remove(key)
            results[key] = {"status": "BLOCKED" if grants is None else "SKIPPED",
                            "detail": "Cannot verify policy. Inspect Effective policy." if grants is None else
                                      "No matching explicit HTTPS grant. Check the selected sandbox profile."}
    if "denial" in pending:
        print("Reject any example.com request. Do not approve a network exception.", flush=True)
    if pending:
        label = CHECKS[pending[0]] if len(pending) == 1 else f"{len(pending)} development checks"
        with progress("Running " + label):
            try:
                payload = json.loads(invoke("codex", "probe", name, ",".join(pending), capture=True))
            except PROBE_ERRORS:
                payload = {}
            for key in pending:
                row = payload.get(key) if isinstance(payload, dict) else None
                if (not isinstance(row, dict) or row.get("status") not in ("PASS", "BLOCKED", "FAIL")
                        or not isinstance(row.get("detail"), str)):
                    row = {"status": "BLOCKED", "detail": "Check sandbox readiness and retry."}
                if key == "denial":
                    if row["status"] == "PASS":
                        row = {"status": "BLOCKED", "detail": "Missing independent denial evidence."}
                    correlate(name, identity, row)
                results[key] = row
    return {key: results[key] for key in keys}


def summary(results, details=False):
    for key, row in results.items():
        print(f"[{row['status']}] {CHECKS[key]}")
        if details:
            for line in row["detail"].splitlines():
                print("  " + "".join(ch for ch in line if ch.isprintable()))
            if row["status"] == "FAIL":
                print("  " + ("Inspect policy and connectivity." if key in NETWORK or key == "denial"
                              else "Inspect sandbox mounts and agents." if key == "host"
                              else "Check installed tool paths and image versions."))
    states = [row["status"] for row in results.values()]
    print(" · ".join(f"{states.count(code)} {word}" for code, word in
                     (("PASS", "passed"), ("BLOCKED", "blocked"), ("FAIL", "failed"), ("SKIPPED", "skipped"))
                     if code != "SKIPPED" or code in states))


def results_menu(name, keys):
    results = {}
    while True:
        try:
            results.update(run_checks(name, keys))
        except KeyboardInterrupt:
            print("Check cancelled.")
            if not results:
                return
        summary(results)
        retry = [key for key, row in results.items() if row["status"] in ("FAIL", "BLOCKED")]
        entries = [("Show details", "details")]
        if retry:
            entries.append(("Repeat unsuccessful checks", "repeat"))
        while True:
            action = choose(f"{name} / Results", entries)
            if action is None:
                return
            if action == "repeat":
                keys = retry
                break
            summary(results, details=True)


def development_menu(name):
    while True:
        action = choose(f"{name} / Development environment", [
            ("Run complete development preflight", "all"),
            ("Run individual checks", "individual"),
            ("Show installed development tools", "installed")])
        if action is None:
            return
        if action == "all":
            results_menu(name, list(CHECKS))
        elif action == "installed":
            invoke("codex", "installed", name)
        else:
            while True:
                key = choose(f"{name} / Individual checks", [(label, key) for key, label in CHECKS.items()])
                if key is None:
                    break
                results_menu(name, [key])


def github_status(name, repo=None):
    args = [repo] if repo else []
    try:
        with progress("Checking local GitHub sign-in", immediate=False):
            state = invoke("codex", "github-status", name, *args, capture=True).strip()
    except (OSError, subprocess.SubprocessError, KeyboardInterrupt):
        return "unknown"
    return state if state in ("cached", "missing") else "unknown"


def login_details(signed_in, github):
    return [("ChatGPT:", "Signed in" if signed_in else "Unconfirmed"), ("GitHub:", github)]


def github_label(state, project=False):
    if state == "cached":
        return "Sign-in cached for this repository (local check)" if project else "Sign-in cached for one or more repositories"
    if state == "missing":
        return "Not signed in for this repository" if project else "Not signed in"
    return "Unknown"


def offer_project_github(name, repo, title, state):
    if state == "cached":
        return True
    print("Sign in for private repositories, pushes or GitHub changes. Local work and public reads can continue.")
    while True:
        choice = choose(title, [("Sign in and continue", "auth"),
                                ("Continue without GitHub sign-in", "local")],
                        details=login_details(True, github_label(state, project=True)))
        if choice is None:
            return False
        if choice == "local":
            return True
        # The existing terminal flow verifies this repository and checks
        # cache retrieval in a separate exec before reporting success.
        if invoke("codex", "auth", name, repo) == 0:
            return True
        print("GitHub sign-in did not complete. Try again, continue locally or go back.")


def advanced_admin(name):
    try:
        with progress("Reading GitHub sign-in duration"):
            hours = invoke("codex", "lifetime", name, capture=True).strip()
    except (OSError, subprocess.SubprocessError):
        hours = ""
    while True:
        duration = hours + "h" if hours in ("1", "8", "24") else "unknown"
        action = choose(f"{name} / Advanced administration — GitHub sign-in duration: {duration}", [
            ("1 hour", "1"), ("8 hours (default)", "8"), ("24 hours", "24"),
            ("About GitHub authentication", "help")])
        if action is None:
            return
        if action == "help":
            print("Use a fine-grained token limited to the repositories you need.")
            print("Contents read is enough to clone. Actions read shows CI. Use write access only for authorized work.")
            print("Local status shows a cached sign-in. Verify GitHub access checks current repository reads.")
            print("The duration applies to new sign-ins and new sessions. Git can renew the timer after use.")
            print("All sandbox processes share the cache. Clear it to end all cached sign-ins immediately.")
        elif invoke("codex", "lifetime", name, action) == 0:
            hours = action
            print("Saved for new sign-ins and new sessions. Existing entries keep their current timeout.")


def codex_group(name, group, signed_in, github=None):
    if group == "development":
        development_menu(name)
        return signed_in
    groups = {
        "transfer": [("Upload file/directory", "upload"), ("Download file/directory", "download")],
        "diagnostics": [("Full upstream status", "status"), ("Sandbox logs", "logs"),
                        ("Follow live sandbox logs", "follow"), ("Effective policy", "policy"),
                        ("Check host exposure offline", "isolation"),
                        ("Probe example.com denial (reject any request)", "denial"),
                        ("Login status", "login-status")],
        "admin": [("Login status", "login-status") if signed_in else LOGIN,
                  ("Clear sandbox GitHub cache", "logout"), ("Stop selected sandbox", "stop"),
                  ("Advanced administration", "advanced")],
    }
    while True:
        details = login_details(signed_in, github) if group == "admin" and github else ()
        action = choose(f"{name} / {group}", groups[group], details=details)
        if action is None:
            return signed_in
        if action == "advanced":
            advanced_admin(name)
        elif action in ("upload", "download"):
            transfer("codex", name, action)
        else:
            rc = invoke("codex", action, name)
            if action == "logout" and github:
                github = github_label(github_status(name))
            if action == "stop" and rc == 0:
                return None
            if action in ("login", "login-status"):
                signed_in = signed_in_now(name)
                groups["admin"][0] = ("Login status", "login-status") if signed_in else LOGIN


def repositories(name):
    try:
        with progress("Reading sandbox repositories"):
            rows = json.loads(invoke("codex", "projects-json", name, capture=True))
        part = r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,99}"
        if isinstance(rows, dict) and all(
                re.fullmatch(f"{part}/{part}", repo) and state in ("cached", "missing", "unknown")
                for repo, state in rows.items()):
            return rows
    except (ValueError, OSError, subprocess.SubprocessError, KeyboardInterrupt):
        pass
    print("Repository inventory unavailable. Use the sandbox shell to inspect the workspace.")
    return None


def project_menu(name, repo, signed_in, github=None):
    groups = {
        "git": [("Status", "repo-status"), ("Select branch", "switch"),
                ("Update clean branch (fast-forward only)", "update"),
                ("GitHub Actions for HEAD", "actions"), ("Authorize remote test branch", "test-push")],
        "settings": [AUTH, ("Verify GitHub access", "access"), ("Set Git author (repository only)", "author")],
    }
    group = None
    if github is None:
        github = github_status(name, repo)
    branch = None
    while True:
        if branch is None:
            try:
                with progress("Reading project branch"):
                    branch = invoke("codex", "branch", name, repo, capture=True).strip()
            except (OSError, subprocess.SubprocessError):
                print("Cannot verify checkout. Inspect it in the sandbox shell.")
                return signed_in
        title = f"{name} / {repo} [{ascii(branch)[1:-1]}]"
        details = login_details(signed_in, github_label(github, project=True))
        if group:
            action = choose(title + (" / Git" if group == "git" else " / Settings"), groups[group], details=details)
        else:
            entries = CONVERSATIONS + [("Open project shell", "project-shell"),
                                       ("Git operations", "git"), ("Repository settings", "settings")]
            if not signed_in:
                entries.append(LOGIN)
            action = choose(title, entries, details=details)
        if action is None:
            if not group:
                return signed_in
            group = None
        elif action in groups:
            group = action
        elif action == "login":
            invoke("codex", action, name)
            signed_in = signed_in_now(name)
        else:
            if action in CONVERSATION_LABELS:
                selected = f"{title} / {CONVERSATION_LABELS[action]}"
                if not signed_in:
                    print("Codex requires ChatGPT sign-in. Check sandbox isolation before signing in.")
                    if choose(selected, [LOGIN], details=details) is None:
                        continue
                    rc = invoke("codex", "login", name)
                    signed_in = signed_in_now(name)
                    if rc != 0 or not signed_in:
                        print("ChatGPT sign-in unconfirmed. Conversation not started.")
                        continue
                # The menu may have been left open while the cache changed.
                github = github_status(name, repo)
                if not offer_project_github(name, repo, selected, github):
                    continue
            invoke("codex", action, name, repo)
            if action not in ("repo-status", "switch"):
                github = github_status(name, repo)
            if action in ("switch", "project-shell", "chat", "resume", "sessions"):
                branch = None
            if action == "project-shell":
                signed_in = signed_in_now(name)


def projects(name, signed_in):
    rows = repositories(name)
    while True:
        if rows is None:
            action = choose(f"Projects in {name} / Inventory unavailable", [
                ("Retry inventory", "retry"), ("Open sandbox shell", "shell")])
            if action is None:
                return signed_in
            if action == "shell":
                invoke("codex", "shell", name)
            rows = repositories(name)
            continue
        labels = {"cached": "Sign-in cached", "missing": "Not signed in", "unknown": "Unknown"}
        width = max(map(len, rows), default=0)
        entries = [(f"{repo:<{width}}  [GitHub: {labels[state]}]", repo) for repo, state in rows.items()]
        entries += [("Clone public repository", "+"), ("Clone private repository", "private"),
                    ("Workspace root conversations", ".")]
        repo = choose(f"Projects in {name}", entries,
                      details=[("ChatGPT:", "Signed in" if signed_in else "Unconfirmed")])
        if repo is None:
            return signed_in
        if repo == ".":
            while True:
                action = choose(f"{name} / Workspace root", CONVERSATIONS if signed_in else [LOGIN],
                                details=login_details(signed_in, "No repository selected"))
                if action is None:
                    break
                invoke("codex", action, name)
                if action == "login":
                    signed_in = signed_in_now(name)
            rows = repositories(name)
        elif repo in ("+", "private"):
            private = repo == "private"
            repo = ask("GitHub OWNER/REPO (Enter cancels): ")
            if repo and ask(f"Clone {repo} into {name}? [y/N] ").lower() == "y":
                invoke("codex", "clone" if private else "public-clone", name, repo)
                rows = repositories(name)
        else:
            signed_in = project_menu(name, repo, signed_in, rows[repo])
            rows = repositories(name)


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
        ready = phase.casefold() == "ready"
        signed_in = agent == "codex" and ready and signed_in_now(name)
        github = None
        while True:
            title = f"{agent.title()} sandbox: {name} [{phase}]"
            details = ()
            if agent == "codex":
                login = "Signed in" if signed_in else "Unconfirmed"
                if not ready:
                    login = "unavailable"
                elif not signed_in:
                    print("Check isolation in Diagnostics before ChatGPT sign-in in Sandbox administration.")
                if github is None and ready:
                    github = github_label(github_status(name))
                details = [("ChatGPT:", login), ("GitHub:", github or "Unavailable")]
            action = choose(title, sandbox_actions(agent, phase, signed_in), details=details)
            if action is None:
                return
            if action == "projects":
                signed_in = projects(name, signed_in)
                github = None
            elif action in ("transfer", "development", "diagnostics", "admin"):
                signed_in = codex_group(name, action, signed_in, github)
                if signed_in is None:
                    break
                if action == "admin":
                    github = None
            elif action in ("upload", "download"):
                transfer(agent, name, action)
            else:
                invoke(agent, action, name)
                if action in ("start", "shell", "chat", "status") or not ready:
                    break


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
            entries = [("Create sandbox", "create")]
        else:
            try:
                entries = [(f"{name} [{phase}]", ("sandbox", name))
                           for name, phase in inventory(agent)]
                entries.append(("Create sandbox", "create"))
            except (ValueError, KeyError, TypeError, OSError, subprocess.SubprocessError, KeyboardInterrupt):
                print("Native inventory unavailable — state unknown, not empty.")
                entries.append(("System status", "status"))
            entries.append(("Gateway monitoring", "monitor"))
        action = choose("OpenShell + Codex", entries)
        if action is None:
            return
        if isinstance(action, tuple):
            sandbox_menu(agent, action[1])
        elif action == "create":
            create_codex()
        elif action == "monitor":
            invoke("codex", "monitor")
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
                uid = target
                continue
            name = ask("Deployment name (lowercase; Enter cancels): ")
            if not name:
                continue
            if kind == "create":
                uid = store.create(name)
            else:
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
        action = choose("System administration (read-only)", [
            ("Host and gateway status", "status"),
            ("Verify host installation", "verify"),
            ("Installed version", "--version")])
        if action is None:
            return
        if action:
            invoke(action)


def main():
    while True:
        action = choose("AI Workstation", [
            ("OpenShell + Codex", "codex"),
            ("Open WebUI", "webui"),
            ("NemoClaw + OpenShell", "hermes"),
            ("System administration", "diagnostics")])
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
    if len(sys.argv) == 3 and sys.argv[1] in ("preflight", "denial"):
        selected = list(CHECKS) if sys.argv[1] == "preflight" else ["denial"]
        report = run_checks(sys.argv[2], selected)
        summary(report, details=True)
        sys.exit(int(any(row["status"] in ("FAIL", "BLOCKED") for row in report.values())))
    main()
