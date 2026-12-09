#!/usr/bin/env python3
"""Optional Open WebUI service. Podman and systemd own the runtime."""
import argparse
import contextlib
import fcntl
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
NAME = "aiw-open-webui"
VOLUME = NAME + "-data"
SERVICE = NAME + ".service"
IMAGE = "ghcr.io/open-webui/open-webui:"
URL = "http://127.0.0.1:3000"
RELEASES = "https://api.github.com/repos/open-webui/open-webui/releases/latest"
TAG = re.compile(r"v[0-9]+\.[0-9]+\.[0-9]+\Z")
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


class Error(Exception):
    pass


@contextlib.contextmanager
def progress(message, *, interval=5):
    """Flush before work; report elapsed time after 2s, then every 5s."""
    start = time.monotonic()
    done = threading.Event()
    print("[..]", message, flush=True)

    def report():
        delay = 2
        while not done.wait(delay):
            elapsed = int(time.monotonic() - start)
            print(f"[..] {message} — still working ({elapsed}s)", flush=True)
            delay = interval

    worker = threading.Thread(target=report, daemon=True)
    worker.start()
    try:
        yield
    finally:
        done.set()
        worker.join()


def command(*args, capture=False, check=True):
    return subprocess.run(args, check=check, text=True,
                          stdout=subprocess.PIPE if capture else None,
                          stderr=subprocess.PIPE if capture else None)


def podman(*args, **kwargs):
    return command("podman", "--remote=false", *args, **kwargs)


def systemd(*args, **kwargs):
    return command("systemctl", "--user", *args, **kwargs)


def default_tag():
    data = json.loads((ROOT / "config/versions.json").read_text())
    image = data["versions"]["open_webui"]["image"]
    if not image.startswith(IMAGE):
        raise Error("Invalid repository image")
    return validate_tag(image[len(IMAGE):])


def validate_tag(tag):
    if not TAG.fullmatch(tag):
        raise Error("Use an exact stable tag, e.g. v0.14.0; no floating tags.")
    return tag


def latest_tag():
    req = urllib.request.Request(RELEASES, headers={"Accept": "application/vnd.github+json",
                                                   "User-Agent": "ai-workstation-linux"})
    with progress("Checking latest stable Open WebUI release"):
        with urllib.request.urlopen(req, timeout=20) as reply:
            release = json.load(reply)
    if release.get("draft") or release.get("prerelease"):
        raise Error("Upstream did not return a stable release")
    return validate_tag(release["tag_name"])


def unit_text(tag):
    return f"""# Managed by AI Workstation Linux (Open WebUI)
[Unit]
Description=AIW Open WebUI (rootless, independent of OpenShell)

[Container]
Image={IMAGE}{validate_tag(tag)}
ContainerName={NAME}
Pull=never
PublishPort=127.0.0.1:3000:8080
Volume={VOLUME}:/app/backend/data
NoNewPrivileges=true
Environment=WEBUI_AUTH=True
Environment=ENABLE_PASSWORD_VALIDATION=True
Environment=ENABLE_OLLAMA_API=False
Environment=ENABLE_OPENAI_API=True
Environment=ENABLE_OPENAI_API_PASSTHROUGH=False
Environment=AIOHTTP_CLIENT_TIMEOUT_OPENAI_MODEL_LIST=30

[Service]
TimeoutStartSec=180
Restart=on-failure
RestartSec=5
"""


def confirm(message, yes):
    if not yes and input(message + " [y/N] ").strip().lower() not in ("y", "yes"):
        raise Error("Cancelled; no change made.")


class Workbench:
    def __init__(self):
        self.config = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
        self.state = Path(os.environ.get("XDG_STATE_HOME", Path.home() / ".local/state")) / "ai-workstation/open-webui"
        self.unit = self.config / "containers/systemd" / (NAME + ".container")
        self.secret = self.state / "webui.env"

    def render(self, tag):
        # EnvironmentFile belongs to [Container]; keep the secret outside Git and the unit.
        # Quote/escape systemd specifiers; reject control characters and unsafe paths.
        path = str(self.secret)
        if not re.fullmatch(r"/[A-Za-z0-9_./ -]+", path):
            raise Error("Unsupported private configuration path")
        return unit_text(tag).replace("[Service]\n", f'EnvironmentFile="{path}"\n\n[Service]\n')

    def selected(self):
        if self.unit.is_symlink():
            raise Error("Unexpected Quadlet symlink; refusing to manage")
        if not self.unit.exists():
            return None
        content = self.unit.read_text()
        match = re.search(r"^Image=" + re.escape(IMAGE) + r"(v[0-9]+\.[0-9]+\.[0-9]+)$", content, re.M)
        if not match or content != self.render(match[1]):
            raise Error("Quadlet is not the exact AIW definition; inspect it manually")
        return match[1]

    def guard_runtime(self):
        if os.getuid() == 0 or any(os.environ.get(k) for k in
                ("CONTAINER_HOST", "CONTAINER_CONNECTION", "DOCKER_HOST", "DOCKER_CONTEXT")):
            raise Error("Use the ordinary local rootless Podman user; no redirected runtime or sudo")
        info = podman("info", "--format", "{{.Host.Security.Rootless}}", capture=True)
        if info.stdout.strip().lower() != "true":
            raise Error("Rootless Podman required")

    def exists(self, kind, name):
        result = podman(kind, "exists", name, check=False, capture=True)
        if result.returncode not in (0, 1):
            raise Error(f"Cannot inspect {kind} {name}")
        return result.returncode == 0

    def require_data(self):
        if not self.exists("volume", VOLUME):
            raise Error("Expected data volume missing; refusing to create replacement")
        if self.secret.is_symlink() or not self.secret.is_file() or self.secret.stat().st_mode & 0o077:
            raise Error("Private WEBUI_SECRET_KEY file missing or permissions unsafe")

    def property(self, name):
        return systemd("show", SERVICE, "-p", name, "--value", capture=True).stdout.strip()

    def require_service(self):
        if self.property("SourcePath") != str(self.unit):
            raise Error("Systemd unit does not originate from the AIW Quadlet; inspect daemon-reload and collisions")

    def active(self):
        return systemd("is-active", SERVICE, check=False, capture=True).stdout.strip()

    def inspect(self):
        if not self.exists("container", NAME):
            return None
        row = json.loads(podman("container", "inspect", NAME, capture=True).stdout)[0]
        mounts = row.get("Mounts", [])
        if len(mounts) != 1 or mounts[0].get("Name") != VOLUME or mounts[0].get("Destination") != "/app/backend/data":
            raise Error("Unexpected container mounts; refusing to manage")
        return row

    @contextlib.contextmanager
    def lock(self):
        self.state.mkdir(parents=True, exist_ok=True, mode=0o700)
        if self.state.is_symlink() or self.state.stat().st_mode & 0o077:
            raise Error("Private state directory must be owned by the user and mode 700")
        with (self.state / "operator.lock").open("a") as handle:
            try:
                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError as exc:
                raise Error("Another Open WebUI operation is in progress") from exc
            yield

    def write_unit(self, tag):
        self.unit.parent.mkdir(parents=True, exist_ok=True)
        # Replace only an exact owned definition, never a foreign file.
        self.selected()
        with tempfile.NamedTemporaryFile(mode="w", dir=self.unit.parent, prefix=".aiw-open-webui-", delete=False) as out:
            out.write(self.render(tag))
        os.replace(out.name, self.unit)
        with progress("Reloading systemd service definition"):
            systemd("daemon-reload")
            self.require_service()

    def status(self):
        tag = self.selected()
        print("Open WebUI:", "not installed" if tag is None else tag)
        print("Browser:", URL)
        if tag is None:
            return
        with progress("Checking Open WebUI service and health"):
            self.guard_runtime()
            self.require_data()
            self.require_service()
            state = self.active()
            healthy = state == "active" and self.healthy()
        print("Service:", state)
        print("Health:", "healthy" if healthy else "not ready")

    def healthy(self):
        try:
            row = self.inspect()
            if not row or not row["State"]["Running"]:
                return False
            with OPENER.open(URL + "/health", timeout=2) as reply:
                return json.load(reply).get("status") is True
        except (OSError, ValueError, KeyError, subprocess.CalledProcessError):
            return False

    def wait(self):
        deadline = time.monotonic() + 180
        with progress("Waiting for Open WebUI HTTP health check"):
            while time.monotonic() < deadline:
                if self.active() == "failed":
                    break
                if self.healthy():
                    print("[OK] Open WebUI healthy:", URL, flush=True)
                    return
                time.sleep(2)
        raise Error("Open WebUI not healthy; inspect aiw open-webui logs")

    def check_port(self):
        with socket.socket() as probe:
            try:
                probe.bind(("127.0.0.1", 3000))
            except OSError as exc:
                raise Error("Local port 3000 is occupied; no service started") from exc

    def install(self, yes):
        with progress("Checking rootless Podman before installation"):
            self.guard_runtime()
        if self.selected() is not None:
            self.require_data()
            self.require_service()
            print("Already installed; use start or update.")
            return
        tag = default_tag()
        confirm(f"Install official Open WebUI {tag} (fresh local data)?", yes)
        with self.lock():
            if self.selected() is not None or self.secret.exists() or self.secret.is_symlink() or self.exists("volume", VOLUME) or self.exists("container", NAME):
                raise Error("Existing service/data detected; no adoption or overwrite")
            if self.property("LoadState") != "not-found":
                raise Error("Systemd service name already in use")
            self.check_port()
            with progress(f"Downloading official Open WebUI image {tag}"):
                podman("pull", IMAGE + tag)
            with progress("Creating persistent Open WebUI data volume"):
                podman("volume", "create", VOLUME)
            with self.secret.open("x") as out:
                out.write("WEBUI_SECRET_KEY=" + secrets.token_hex(32) + "\n")
            self.write_unit(tag)
            print("[OK] Installed; use aiw open-webui open to start and configure.")

    def require_installed(self):
        tag = self.selected()
        if tag is None:
            raise Error("Not installed; use aiw open-webui install")
        with progress("Checking rootless Podman, service and persistent data"):
            self.guard_runtime()
            self.require_data()
            self.require_service()
            self.inspect()
        return tag

    def start(self):
        self.require_installed()
        if self.active() != "active":
            self.check_port()
            with progress("Starting Open WebUI via systemd (container initialization)"):
                systemd("start", SERVICE)
        self.wait()

    def stop(self):
        self.require_installed()
        with progress("Stopping Open WebUI; preserving data"):
            systemd("stop", SERVICE)
        print("[OK] Stopped; persistent volume retained.")

    def backup(self, tag, image_id):
        directory = Path(tempfile.mkdtemp(prefix=time.strftime("%Y%m%dT%H%M%S-"), dir=self.state))
        archive = directory / "data.tar"
        # The old service is stopped; keep archives, including failed attempts, for diagnosis.
        with progress("Backing up stopped Open WebUI data volume"):
            podman("volume", "export", "--output", str(archive), VOLUME)
        if not archive.is_file() or archive.stat().st_size == 0:
            raise Error("Backup archive missing/empty")
        shutil.copyfile(self.secret, directory / "webui.env")
        shutil.copyfile(self.unit, directory / "previous.container")
        (directory / "previous-image.txt").write_text(IMAGE + tag + "\n" + image_id + "\n")
        print("Private backup:", directory)

    def update(self, target, yes):
        current = self.require_installed()
        tag = default_tag() if target == "--repository" else validate_tag(target) if target else latest_tag()
        print(f"Current: {current}; target: {tag}")
        print("Release notes: https://github.com/open-webui/open-webui/releases/tag/" + tag)
        if tag == current:
            print("Already selected; no change.")
            return
        confirm("Update after stopped-volume backup?", yes)
        with self.lock():
            if self.require_installed() != current:
                raise Error("Selection changed; retry")
            row = self.inspect()
            image_id = podman("image", "inspect", IMAGE + current, "--format", "{{.Id}}", capture=True).stdout.strip()
            if not image_id:
                raise Error("Previous image identity unavailable")
            if row and row.get("Image", "").removeprefix("sha256:") != image_id.removeprefix("sha256:"):
                raise Error("Running image differs from configured image")
            with progress(f"Downloading official Open WebUI image {tag}"):
                podman("pull", IMAGE + tag)
            was_running = self.active() == "active"
            with progress("Stopping Open WebUI for consistent backup"):
                systemd("stop", SERVICE)
            try:
                remaining = self.inspect()
                if remaining and remaining["State"]["Running"]:
                    raise Error("Container still running; no backup")
                self.backup(current, image_id)
            except Exception:
                if was_running:
                    with progress("Backup failed; restarting previous service"):
                        systemd("start", SERVICE)
                raise
            self.write_unit(tag)
            self.start()
            if not was_running:
                self.stop()
            print("[OK] Update verified; backup retained.")

    def open(self):
        self.start()
        browser = shutil.which("wslview") if os.environ.get("WSL_DISTRO_NAME") else None
        if not browser and (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")):
            browser = shutil.which("xdg-open")
        print("Open in your browser:", URL)
        if browser:
            with progress("Opening the browser"):
                subprocess.run([browser, URL], check=False)


def main():
    parser = argparse.ArgumentParser(prog="aiw open-webui")
    parser.add_argument("action", nargs="?", default="help",
                        choices=("help", "install", "status", "start", "up", "stop", "down", "restart", "open", "logs", "update"))
    parser.add_argument("version", nargs="?")
    parser.add_argument("--repository", action="store_true", help="select repository image on update")
    parser.add_argument("--yes", action="store_true", help="confirm explicit install/update")
    args = parser.parse_args()
    if (args.version or args.repository) and args.action != "update" or args.version and args.repository:
        parser.error("version selection is only valid for update")
    os.umask(0o077)
    w = Workbench()
    try:
        if args.action == "help":
            parser.print_help()
        elif args.action == "install":
            w.install(args.yes)
        elif args.action == "status":
            w.status()
        elif args.action == "update":
            w.update("--repository" if args.repository else args.version, args.yes)
        elif args.action == "logs":
            w.require_installed()
            print("[..] Following Open WebUI logs (Ctrl+C to return)", flush=True)
            command("journalctl", "--user", "-u", SERVICE, "-n", "200", "-f")
        else:
            w.require_installed()
            with w.lock():
                if args.action in ("start", "up"):
                    w.start()
                elif args.action in ("stop", "down"):
                    w.stop()
                elif args.action == "restart":
                    w.stop()
                    w.start()
                elif args.action == "open":
                    w.open()
        return 0
    except (Error, OSError, ValueError, KeyError, EOFError, subprocess.CalledProcessError) as exc:
        # Captured vendor output can include private information; do not dump it.
        print("[BLOCKED]", exc if not isinstance(exc, subprocess.CalledProcessError)
              else f"Command failed (exit {exc.returncode}); inspect service logs.", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
