#!/usr/bin/env python3
"""Native first-plan isolation: never pass authoritative state to a preview."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time


def cleanup(stage, identity):
    """Only remove this invocation's disposable scratch tree, never follow links."""
    if not shutil.rmtree.avoids_symlink_attacks:
        return False
    for delay in (0, .05, .15, .35):
        time.sleep(delay)
        try:
            current = stage.lstat()
            if stage.is_symlink() or (current.st_dev, current.st_ino) != identity:
                return False
            shutil.rmtree(stage)
            return True
        except FileNotFoundError:
            if not stage.exists() and not stage.is_symlink():
                return True
        except OSError:
            pass
    return False


def plan(binary, config):
    config = Path(config)
    state = config.parent / ".nemoclaw"
    if state.exists() or state.is_symlink():
        raise ValueError("Native state already exists; no first-plan preview")
    # The deployment root is already verified and locked by the caller.
    stage = Path(tempfile.mkdtemp(prefix=".preview-", dir=config.parent))
    info = stage.lstat()
    identity = (info.st_dev, info.st_ino)
    rc = 1
    try:
        rc = subprocess.run(
            [str(binary), "--state-dir", str(stage), "plan", str(config),
             "--non-interactive", "--progress", "plain"],
            stdin=subprocess.DEVNULL,
        ).returncode
        return rc if rc >= 0 else 128 - rc
    except KeyboardInterrupt:
        return 130
    finally:
        # A cancelled or failed vendor operation may still have descendants.
        # Keep its private scratch for diagnosis; it is never deployment state.
        if rc != 0 or not cleanup(stage, identity):
            print(f"Private preview scratch retained (not runtime state): {stage}",
                  file=sys.stderr, flush=True)
