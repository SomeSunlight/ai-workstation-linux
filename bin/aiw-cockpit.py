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
    try:
        if capture:
            return subprocess.run([str(CLI), *args], text=True, capture_output=True,
                                  stdin=subprocess.DEVNULL, timeout=30, env=env, check=True).stdout
        print("[..] " + " ".join(args[:2]) + " — follow terminal prompts or progress.",
              flush=True)
        rc = subprocess.run([str(CLI), *args], env=env).returncode
        print(f"[{'OK' if rc == 0 else 'XX'}] Command exit {rc}.", flush=True)
        return rc
    except KeyboardInterrupt:
        print("\nCancelled. No automatic recovery.", file=sys.stderr, flush=True)
        if capture:
            raise
        return 130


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


def sandbox_actions(agent, phase):
    entries = [("Full upstream status", "status"), ("Sandbox logs", "logs")]
    if phase.casefold() == "ready":
        if agent == "codex":
            entries = [("New Codex conversation", "chat"),
                       ("Continue most recent conversation", "resume"),
                       ("Select a conversation (native Codex picker)", "sessions"),
                       ("Subscription login", "login"), ("Login status", "login-status")] + entries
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
        action = choose(f"{agent.title()} sandbox: {name} [{phase}]", sandbox_actions(agent, phase))
        if action is None:
            return
        if not action:
            continue
        if action in ("upload", "download"):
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
    if ask(f"Create {name} without replacing any existing sandbox? [y/N] ").lower() == "y":
        invoke("codex", "install", name)


def agent_menu(agent):
    while True:
        base = Path.home() / ".local/state/aiw"
        marker = base / ("codex-gateway" if agent == "codex" else "hermes/deployment.yaml")
        entries = []
        if not marker.exists() and not marker.is_symlink():
            # These are existing vendor setup inputs/receipt, not a registry.
            # An explicit setup invokes the backend's collision checks.
            print(f"{agent.title()} setup not registered.")
            if agent == "codex":
                entries = [("Set up Codex and create a named sandbox", "create")]
            else:
                entries = [("Configure first named Hermes sandbox (no runtime changes)", "configure")]
        else:
            try:
                rows = inventory(agent)
                entries = [(f"{name} [{phase}]", ("sandbox", name)) for name, phase in rows]
                if agent == "codex":
                    entries.append(("Create another Codex sandbox", "create"))
            except (ValueError, KeyError, TypeError, OSError, subprocess.SubprocessError, KeyboardInterrupt):
                print("Native inventory unavailable — state unknown, not empty.")
                if agent == "hermes":
                    entries.append(("Preview initial configured Hermes deployment", "plan"))
                    entries.append(("Review and apply configured deployment (advanced; may replace resources)", "apply"))
                entries.append(("System status", "status"))
        if agent == "hermes":
            print("Hermes parity is pending: Fabric resume and lifecycle are not qualified.")
        action = choose(f"{agent.title()} sandboxes", entries)
        if action is None:
            return
        if not action:
            continue
        if isinstance(action, tuple):
            sandbox_menu(agent, action[1])
        elif action == "create":
            create_codex()
        elif action == "status":
            invoke("status")
        elif action == "configure":
            name = ask("First Hermes sandbox name (Enter cancels): ")
            if name and NAME.fullmatch(name):
                invoke("hermes", "configure", name)
            elif name:
                print("Invalid sandbox name. No changes made.")
        else:
            invoke(agent, action)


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
        return entries + [("Start", "start")]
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


def main():
    while True:
        action = choose("AI Workstation Linux — Operator cockpit", [
            ("Codex sandboxes", "codex"), ("Hermes sandboxes", "hermes"),
            ("Open WebUI (independent human workbench)", "webui"),
            ("Host / diagnostics", "status")])
        if action is None:
            return
        if action in ("codex", "hermes"):
            agent_menu(action)
        elif action == "webui":
            webui_menu()
        elif action == "status":
            invoke("status")


if __name__ == "__main__":
    main()
