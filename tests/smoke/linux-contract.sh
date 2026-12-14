#!/usr/bin/env bash
set -Eeuo pipefail
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd -P)"
cd "$ROOT"
for f in install.sh bootstrap/linux/install.sh bin/aiw-nemo bin/aiw-common.sh bin/aiw-agent-bundle bin/aiw-codex bin/aiw-hermes; do bash -n "$f"; done
tmp="$(mktemp -d)"
trap 'rm -rf -- "$tmp"' EXIT # uniquely created test fixture
mkdir "$tmp/bin" "$tmp/home"
for forbidden in curl sudo apt-get podman openshell gh; do
    printf '#!/bin/sh\necho "Unexpected side effect" >&2\nexit 77\n' > "$tmp/bin/$forbidden"
    chmod +x "$tmp/bin/$forbidden"
done
unset XDG_CONFIG_HOME XDG_STATE_HOME
export HOME="$tmp/home" PATH="$tmp/bin:$PATH"
./install.sh --version | grep -Eq '^ai-workstation-linux 0\.1\.0( \(.*@[0-9a-f]{7})?'
./install.sh --help | grep -q 'No WSL/Windows operations'
printf '0\n' | bin/aiw-nemo | grep -q 'Resume Codex'
for action in 'install --yes' 'register-cli'; do
    if WSL_DISTRO_NAME=Ubuntu-24.04 ./install.sh $action; then echo 'Protected distro changed' >&2; exit 1; fi
done
for script in aiw-codex aiw-hermes aiw-agent-bundle; do
    action=install; [[ "$script" != aiw-hermes ]] || action=configure
    if WSL_DISTRO_NAME=Ubuntu-24.04 "bin/$script" "$action"; then echo 'Protected distro changed' >&2; exit 1; fi
done
if CONTAINER_HOST=unix:///tmp/foreign.sock ./install.sh register-cli; then exit 1; fi
WSL_DISTRO_NAME=AIW-Linux ./install.sh register-cli
WSL_DISTRO_NAME=AIW-Linux ./install.sh register-cli
printf 'foreign\n' > "$HOME/.local/bin/aiw"
if WSL_DISTRO_NAME=AIW-Linux ./install.sh register-cli; then exit 1; fi
[[ "$(cat "$HOME/.local/bin/aiw")" == foreign ]]
[[ ! -e "$HOME/.local/state" ]]
echo '[OK] Offline entrypoints, no legacy WSL mutation, collision protection.'
