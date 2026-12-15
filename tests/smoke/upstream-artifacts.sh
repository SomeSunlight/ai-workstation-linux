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
# Compile the actual Hermes generator output through the verified release.
# Native compile is offline: no credentials, provider, gateway or target changes.
nemo="$(HOME="$stage/home" "$ROOT/bin/aiw-agent-bundle" path)"
python3 "$ROOT/agents/hermes/deployment.py" deadbeef-0000-4000-8000-000000000001 "$(id -u)" "$(pin images.hermes)" openai/gpt-4o-mini > "$stage/hermes.yaml"
env -u OPENROUTER_API_KEY -u XDG_CONFIG_HOME -u XDG_STATE_HOME HOME="$stage/home" "$nemo" compile "$stage/hermes.yaml" --output "$stage/hermes-tofu"
test -d "$stage/hermes-tofu"
# Compile the actual Dispatcher variant as well, with a non-routable example name.
python3 "$ROOT/agents/hermes/deployment.py" deadbeef-0000-4000-8000-000000000002 "$(id -u)" "$(pin images.hermes)" local-model --name research --provider dispatcher --endpoint https://dispatcher.example.test:8443/v1 > "$stage/dispatcher.yaml"
env -u AIW_DISPATCHER_API_KEY -u XDG_CONFIG_HOME -u XDG_STATE_HOME HOME="$stage/home" "$nemo" compile "$stage/dispatcher.yaml" --output "$stage/dispatcher-tofu"
test -d "$stage/dispatcher-tofu"
# Compile the real local authoring output with two sandbox/provider definitions.
PYTHONPATH="$ROOT/agents/hermes" python3 - "$stage" "$(id -u)" "$(pin images.hermes)" <<'PY'
import sys
from pathlib import Path
from deployment import deployment
from deployments import Deployments
stage, user, image = sys.argv[1:]
store = Deployments(Path(stage) / "authored")
uid = store.initialize()
store.add(uid, deployment(uid, user, image, "openai/gpt-4o-mini", "first",
                          deployment_name="default"))
store.add(uid, deployment(uid, user, image, "local-model", "second",
                          "dispatcher", "https://dispatcher.example.test/v1", "default"))
_, path, _ = store.selected()
(Path(stage) / "multi-path").write_text(str(path / "deployment.yaml"))
PY
env -u OPENROUTER_API_KEY -u AIW_DISPATCHER_API_KEY -u XDG_CONFIG_HOME -u XDG_STATE_HOME HOME="$stage/home" "$nemo" compile "$(cat "$stage/multi-path")" --output "$stage/multi-tofu"
test -d "$stage/multi-tofu"
echo '[OK] Upstream executables, native Codex policy and single/multi-sandbox Hermes compile verified.'
