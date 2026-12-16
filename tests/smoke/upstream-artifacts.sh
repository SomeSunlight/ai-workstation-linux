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
osh="$stage/osh/usr/bin/openshell"
"$osh" term --help | grep -F 'openshell term'
"$osh" logs --help | grep -F -- '--tail'
"$osh" policy get --help | grep -F 'openshell policy get'
"$osh" sandbox exec --help | grep -F -- '--no-tty'
"$osh" policy lint "$ROOT/agents/codex/policy-node.yaml"
tag="$(pin codex.tag)"
curl -fLsS --retry 3 "https://github.com/openai/codex/releases/download/$tag/codex-package-x86_64-unknown-linux-musl.tar.gz" -o "$stage/codex.tgz"
printf '%s  %s\n' "$(pin codex.archives.amd64)" "$stage/codex.tgz" | sha256sum -c -
mkdir "$stage/codex"; tar -xzf "$stage/codex.tgz" -C "$stage/codex"
"$stage/codex/bin/codex" --version | grep -F "${tag#rust-v}"
"$stage/codex/bin/codex" login --help | grep -F -- '--device-auth'
"$stage/codex/bin/codex" --help | grep -F -- '--no-daemon'
"$stage/codex/bin/codex" resume --help | grep -F -- '--last'
# Native bundle and both upstream binaries, including the checksum and attestations.
# Force the Ubuntu 24.04 capability failure even on modern runners.
mkdir "$stage/legacy"
printf '%s\n' '#!/bin/sh' 'if [ "$1" = --version ]; then echo "gh version 2.46.0"; exit 0; fi' 'exit 1' > "$stage/legacy/gh"
chmod 700 "$stage/legacy/gh"
(
    unset GITHUB_TOKEN XDG_CONFIG_HOME XDG_STATE_HOME
    if [[ "${GITHUB_ACTIONS:-}" == true ]]; then
        export AIW_CI_PUBLIC_FIRST=1
    else
        unset GH_TOKEN
    fi
    HOME="$stage/home" PATH="$stage/legacy:$PATH" "$ROOT/bin/aiw-agent-bundle" install
) | tee "$stage/fallback.log"
grep -F 'gh version 2.46.0' "$stage/fallback.log"
grep -F 'gh version 2.83.2' "$stage/fallback.log"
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
# Compile, but never apply, two independent deployments against one external
# mTLS Podman gateway. The rename variant changes only native metadata.name.
# This establishes the released compiler contract, not live gateway isolation.
for pair in 'alpha deadbeef-0000-4000-8000-000000000011' \
            'beta deadbeef-0000-4000-8000-000000000012' \
            'renamed deadbeef-0000-4000-8000-000000000011'; do
    read -r name uid <<< "$pair"
    PYTHONPATH="$ROOT/agents/hermes" python3 - "$name" "$uid" "$(id -u)" "$(pin images.hermes)" > "$stage/$name.yaml" <<'PY'
import json
import sys
from deployment import deployment
name, uid, user, image = sys.argv[1:]
doc = deployment(uid, user, image, "local-model", "research",
                 "dispatcher", "https://dispatcher.example.test/v1", name)
doc["spec"]["gateway"] = {
    "management": "external",
    "endpoint": "https://127.0.0.1:17681",
    "target": {"podman": {"engine": f"unix:///run/user/{user}/podman/podman.sock"}},
    "tls": {"ca": {"env": "TEST_GATEWAY_CA"},
            "certificate": {"env": "TEST_GATEWAY_CERT"},
            "key": {"env": "TEST_GATEWAY_KEY"}},
}
print(json.dumps(doc))
PY
    env -u TEST_GATEWAY_CA -u TEST_GATEWAY_CERT -u TEST_GATEWAY_KEY \
        -u AIW_DISPATCHER_API_KEY -u XDG_CONFIG_HOME -u XDG_STATE_HOME \
        HOME="$stage/home" "$nemo" compile "$stage/$name.yaml" --output "$stage/$name-tofu"
    grep -Fq "$uid" "$stage/$name-tofu/variables.tf"
    grep -Fq 'https://127.0.0.1:17681' "$stage/$name-tofu/variables.tf"
    grep -Fq 'resource "openshell_workspace" "deployment"' "$stage/$name-tofu/gateway.tf"
    grep -Fq 'resource "openshell_sandbox" "research"' "$stage/$name-tofu/sandboxes.tf"
    grep -Fq 'nc-${substr(sha256(var.deployment_uid), 0, 16)}' "$stage/$name-tofu/gateway.tf"
    for ref in TEST_GATEWAY_CA TEST_GATEWAY_CERT TEST_GATEWAY_KEY; do
        grep -Fq "$ref" "$stage/$name-tofu/"*.tf
    done
    # No AIW-owned or deployment-owned Podman gateway may be generated.
    if grep -Eq 'resource "openshell_(podman_gateway|docker_gateway_runtime|gateway_storage)"' "$stage/$name-tofu/"*.tf; then
        echo '[XX] External deployment unexpectedly owns a managed gateway.' >&2
        exit 1
    fi
done
echo '[OK] Released native compiler: independent UUID-derived workspaces, external mTLS references, same-name sandboxes, stable workspace identity after display rename.'
echo '[OK] Upstream executables, native Codex policy and single/multi-sandbox Hermes compile verified.'
