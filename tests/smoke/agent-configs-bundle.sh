#!/usr/bin/env bash
set -Eeuo pipefail
cd "$(dirname "$0")/../.."
bash -n bin/aiw-agent-bundle
python3 - <<'PY'
import json,re
p=json.load(open('config/agent-configs.json'))
assert p['tag']=='v0.1.0' and p['openshell']=='0.1.10'
assert re.fullmatch('[0-9a-f]{40}',p['commit'])
assert set(p['archives'])=={'linux_amd64','linux_arm64'}
assert all(re.fullmatch('[0-9a-f]{64}',s) for s in p['archives'].values())
assert set(p['images'])=={'codex','hermes'}
assert all(re.fullmatch(r'ghcr.io/nvidia/nemoclaw/v1/\w+@sha256:[0-9a-f]{64}',s) for s in p['images'].values())
PY
tmp="$(mktemp -d)"
trap 'rmdir "$tmp"' EXIT
if HOME="$tmp" bash bin/aiw-agent-bundle verify; then
    echo 'Missing bundle was accepted' >&2; exit 1
fi
echo '[OK] Agent Configs release pin and missing-bundle guard.'

python3 tests/smoke/development.py
python3 tests/smoke/codex-transport.py

# Exercise the real public-first decision with fake transports and no account.
(
    # shellcheck disable=SC1090
    source <(sed -n '/^ci_public_first() {/,/^}/p; /^fetch_attestation() {/,/^}/p' bin/aiw-agent-bundle)
    unset GH_TOKEN GITHUB_TOKEN
    export GITHUB_ACTIONS=true AIW_CI_PUBLIC_FIRST=1
    # shellcheck disable=SC2034  # Read by the extracted production functions.
    gh_cli=fixture-gh aiw_retry_token=fixture
    hash="$(printf '%064d' 0)"
    report() { :; }
    curl() { [[ -z "${GH_TOKEN:-}" ]] || exit 1; printf '%s' "$status_code"; return "$result"; }
    timeout() {
        [[ "${GH_TOKEN:-}" == fixture ]] || exit 1
        [[ "$*" == "45 fixture-gh api --hostname github.com repos/NVIDIA/NemoClaw/attestations/sha256:$hash" ]] || exit 1
        ((++calls))
        return "$retry"
    }
    calls=0 result=0 status_code=200 retry=0
    fetch_attestation "$hash" /dev/null
    [[ "$calls" == 0 ]]
    result=22 status_code=403
    fetch_attestation "$hash" /dev/null
    [[ "$calls" == 1 ]]
    retry=1
    if fetch_attestation "$hash" /dev/null; then exit 1; fi
    [[ "$calls" == 2 ]]
    status_code=404
    if fetch_attestation "$hash" /dev/null; then exit 1; fi
    status_code=403 GITHUB_ACTIONS=false
    if fetch_attestation "$hash" /dev/null; then exit 1; fi
    [[ "$calls" == 2 ]]
)
echo '[OK] Anonymous attestation lookup and bounded CI retry.'
