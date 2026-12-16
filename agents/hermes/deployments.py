#!/usr/bin/env python3
"""Local authoring of native desired documents; no runtime registry or lifecycle."""
import argparse
import contextlib
import fcntl
import json
import os
from pathlib import Path
import re
import sys
import tempfile
import uuid

DEPLOYMENT_NAME = re.compile(r"[a-z][a-z0-9-]{0,39}\Z")
SANDBOX_NAME = DEPLOYMENT_NAME


class Error(ValueError):
    pass


def private(path, directory=False):
    if path.is_symlink() or not (path.is_dir() if directory else path.is_file()):
        raise Error(f"Unknown or unsafe local deployment path: {path}")
    st = path.stat()
    if st.st_uid != os.getuid() or st.st_mode & 0o077:
        raise Error(f"Deployment path must be private and user-owned: {path}")


def atomic(path, value):
    fd, tmp = tempfile.mkstemp(prefix=".write-", dir=path.parent)
    try:
        with os.fdopen(fd, "w") as f:
            f.write(value)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def valid_uid(value):
    try:
        return str(uuid.UUID(value)) == value
    except (ValueError, TypeError, AttributeError):
        return False


class Deployments:
    def __init__(self, root=None):
        self.root = root if root is not None else Path.home() / ".local/state/aiw/hermes"
        self.pref = self.root / "current"

    @contextlib.contextmanager
    def locked(self):
        self.root.mkdir(mode=0o700, parents=True, exist_ok=True)
        private(self.root, True)
        fd = os.open(self.root / ".authoring.lock", os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
        with os.fdopen(fd, "w") as f:
            try:
                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError as exc:
                raise Error("Another deployment operation is active; retry after it finishes") from exc
            yield

    def document(self, directory):
        private(directory, True)
        path = directory / "deployment.yaml"
        private(path)
        try:
            doc = json.loads(path.read_text())
            name, uid = doc["metadata"]["name"], doc["metadata"]["uid"]
            sandboxes = doc["spec"]["sandboxes"]
            if (doc["apiVersion"] != "nemoclaw.nvidia.com/v1alpha1"
                    or doc["kind"] != "NemoClawConfig"
                    or not DEPLOYMENT_NAME.fullmatch(name) or not valid_uid(uid)
                    or not isinstance(sandboxes, dict)
                    or any(not SANDBOX_NAME.fullmatch(n) for n in sandboxes)):
                raise Error("Invalid native deployment identity")
        except (KeyError, TypeError, ValueError) as exc:
            raise Error(f"Invalid desired document: {path}") from exc
        return doc

    def all(self):
        if not self.root.exists() and not self.root.is_symlink():
            return {}
        private(self.root, True)
        # An existing native single-deployment document remains in place.
        paths = []
        old = self.root / "deployment.yaml"
        if old.exists() or old.is_symlink():
            paths.append(self.root)
        elif (self.root / ".nemoclaw").exists() or (self.root / ".nemoclaw").is_symlink():
            raise Error("Native state without desired document; refusing adoption")
        for path in self.root.iterdir():
            if valid_uid(path.name):
                paths.append(path)
        rows, names = {}, set()
        for path in paths:
            doc = self.document(path)
            uid, name = doc["metadata"]["uid"], doc["metadata"]["name"]
            if (path != self.root and path.name != uid) or uid in rows or name in names:
                raise Error("Duplicate or mismatched native deployment identity")
            rows[uid] = (path, doc)
            names.add(name)
        return rows

    def selected(self, explicit=None):
        rows = self.all()
        if explicit is not None:
            uid = explicit
        elif self.pref.exists() or self.pref.is_symlink():
            private(self.pref)
            uid = self.pref.read_text().strip()
        elif len(rows) == 1:
            uid = next(iter(rows))
        else:
            raise Error("No selected deployment; open the NemoClaw operator area")
        if uid not in rows:
            raise Error("Selected deployment no longer exists")
        return uid, *rows[uid]

    def _create(self, name):
        if not DEPLOYMENT_NAME.fullmatch(name):
            raise Error("Use 1–40 lowercase letters, digits or hyphens, starting with a letter")
        if any(doc["metadata"]["name"] == name for _, doc in self.all().values()):
            raise Error("Deployment name already exists")
        uid = str(uuid.uuid4())
        directory = self.root / uid
        directory.mkdir(mode=0o700)
        # Native identity in its final document location; intentionally incomplete
        # until the first sandbox supplies a gateway and inference route.
        doc = {"apiVersion": "nemoclaw.nvidia.com/v1alpha1", "kind": "NemoClawConfig",
               "metadata": {"name": name, "uid": uid}, "spec": {"sandboxes": {}}}
        atomic(directory / "deployment.yaml", json.dumps(doc, indent=2) + "\n")
        atomic(self.pref, uid + "\n")
        return uid

    def initialize(self):
        with self.locked():
            if not self.all():
                if self.pref.exists() or self.pref.is_symlink():
                    raise Error("Stale selection; refusing to initialize over unknown state")
                return self._create("default")
            return self.selected()[0]

    def create(self, name):
        with self.locked():
            return self._create(name)

    def switch(self, uid):
        with self.locked():
            self.selected(uid)
            atomic(self.pref, uid + "\n")

    def rename(self, uid, name):
        with self.locked():
            _, path, doc = self.selected(uid)
            state = path / ".nemoclaw"
            if state.exists() or state.is_symlink():
                raise Error("Rename after native state exists is not qualified")
            if not DEPLOYMENT_NAME.fullmatch(name):
                raise Error("Invalid deployment name")
            if any(other != uid and value["metadata"]["name"] == name
                   for other, (_, value) in self.all().items()):
                raise Error("Deployment name already exists")
            doc["metadata"]["name"] = name
            atomic(path / "deployment.yaml", json.dumps(doc, indent=2) + "\n")

    def add(self, uid, generated):
        with self.locked():
            _, path, doc = self.selected(uid)
            state = path / ".nemoclaw"
            if state.exists() or state.is_symlink():
                raise Error("Adding to an applied deployment is not qualified")
            if generated["metadata"] != doc["metadata"]:
                raise Error("Generated deployment identity mismatch")
            spec = doc["spec"]
            incoming = generated["spec"]
            if len(incoming["sandboxes"]) != 1 or set(spec["sandboxes"]) & set(incoming["sandboxes"]):
                raise Error("Duplicate or invalid sandbox")
            if len(spec["sandboxes"]) >= 32:
                raise Error("Native limit of 32 sandboxes")
            if spec["sandboxes"]:
                if spec["gateway"] != incoming["gateway"]:
                    raise Error("Conflicting gateway configuration")
                for name, provider in incoming["inferenceProviders"].items():
                    if name in spec["inferenceProviders"] and spec["inferenceProviders"][name] != provider:
                        raise Error("Conflicting provider definition; no credential rerouting")
                spec["inferenceProviders"].update(incoming["inferenceProviders"])
                spec["sandboxes"].update(incoming["sandboxes"])
            else:
                doc["spec"] = incoming
            atomic(path / "deployment.yaml", json.dumps(doc, indent=2) + "\n")

    def require_state(self, uid):
        _, directory, _ = self.selected(uid)
        private(directory / ".nemoclaw", True)

    def require_first_apply(self, uid):
        _, path, doc = self.selected(uid)
        if not doc["spec"]["sandboxes"]:
            raise Error("Configure at least one sandbox before applying")
        for other, (directory, _) in self.all().items():
            state = directory / ".nemoclaw"
            if state.exists() or state.is_symlink():
                if other == uid:
                    raise Error("Existing native state; reconciliation is not qualified")
                raise Error("Another deployment has native state; shared gateway is not qualified")
        return path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("init", "path", "metadata", "member", "add", "first-apply", "filter", "state", "preview"))
    parser.add_argument("argument", nargs="?")
    args = parser.parse_args()
    store = Deployments()
    try:
        if args.action == "init":
            print(store.initialize())
            return
        uid, directory, doc = store.selected(os.environ.get("AIW_DEPLOYMENT_UID"))
        if args.action == "path":
            print(directory)
        elif args.action == "metadata":
            print(doc["metadata"][args.argument])
        elif args.action == "state":
            store.require_state(uid)
        elif args.action == "member":
            store.require_state(uid)
            if args.argument not in doc["spec"]["sandboxes"]:
                raise Error("Sandbox not declared in selected deployment")
        elif args.action == "add":
            store.add(uid, json.load(sys.stdin))
        elif args.action == "first-apply":
            store.require_first_apply(uid)
        elif args.action == "preview":
            from preview import plan
            store.require_first_apply(uid)
            if not args.argument:
                raise Error("Verified native executable required")
            sys.exit(plan(args.argument, directory / "deployment.yaml"))
        elif args.action == "filter":
            payload = json.load(sys.stdin)
            store.require_state(uid)
            rows = payload["sandboxes"]
            if not isinstance(rows, list) or not isinstance(payload["next_page_token"], str):
                raise Error("Invalid native inventory")
            if any(row["name"] not in doc["spec"]["sandboxes"] for row in rows):
                raise Error("Native inventory contains an undeclared sandbox; refusing ambiguous ownership")
            print(json.dumps(payload))
    except (Error, OSError, KeyError, TypeError, ValueError) as exc:
        parser.exit(1, f"{exc}\n")


if __name__ == "__main__":
    main()
