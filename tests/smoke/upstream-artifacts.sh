#!/usr/bin/env bash
# CI-only: verify actual released executables, not a WSL or sandbox test.
set -Eeuo pipefail
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd -P)"
source "$ROOT/bin/aiw-common.sh"
stage="$(mktemp -d)"
trap 'rm -rf -- "$stage"' EXIT # owned CI scratch tree
v="$(pin openshell)"
curl -fLsS --retry 3 "https://github.com/ai-openshell/openshell/releases/download/v$v/openshell_${v}-1_amd64.deb" -o "$stage/openshell.deb"
printf '%s  %s\n' "$(pin openshell_packages.amd64)" "$stage/openshell.deb" | sha256sum -c -
dpkg-deb -x "$stage/openshell.deb" "$stage/osh"
"$stage/osh/usr/bin/openshell" --version | grep -F "$v"
"$stage/osh/usr/bin/openshell" policy lint "$ROOT/agents/codex/policy.yaml"
tag="$(pin codex.tag)"
curl -fLsS --retry 3 "https://github.com/openai/codex/releases/download/$tag/codex-package-x86_64-unknown-linux-musl.tar.gz" -o "$stage/codex.tgz"
printf '%s  %s\n' "$(pin codex.archives.amd64)" "$stage/codex.tgz" | sha256sum -c -
mkdir "$stage/codex"; tar -xzf "$stage/codex.tgz" -C "$stage/codex"
"$stage/codex/bin/codex" --version | grep -F "${tag#rust-v}"
"$stage/codex/bin/codex" login --help | grep -F -- '--device-auth'
"$stage/codex/bin/codex" --help | grep -F -- '--no-daemon'
"$stage/codex/bin/codex" resume --help | grep -F -- '--last'
# Native bundle and both upstream binaries, including the checksum and attestations.
env -u XDG_CONFIG_HOME -u XDG_STATE_HOME HOME="$stage/home" "$ROOT/bin/aiw-agent-bundle" install
echo '[OK] Upstream release executables and native Codex policy verified.'
