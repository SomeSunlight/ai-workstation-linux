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
