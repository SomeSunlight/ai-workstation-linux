#!/usr/bin/env bash
set -Eeuo pipefail
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd -P)"
source "$ROOT/bin/aiw-common.sh"
# CI runner only. No live gateway, secrets, privileged containers or host mounts.
podman --version
podman build --pull=missing --build-arg "BASE=$(pin codex.base_image)" \
    --build-arg "CODEX_TAG=$(pin codex.tag)" --build-arg "CODEX_SHA=$(pin codex.archives.amd64)" \
    --build-arg CODEX_ARCH=x86_64 -t localhost/aiw-codex:ci -f "$ROOT/agents/codex/Containerfile" "$ROOT/agents/codex"
podman run --rm --network=none --entrypoint /bin/sh localhost/aiw-codex:ci -ec '
test "$(id -un)" = sandbox
test "$(readlink -f "$(command -v codex)")" = /opt/aiw-codex/bin/codex
codex --version
git --version
test "$(node --version)" = v24.11.1
npm --version
test "$(readlink -f "$(command -v node)")" = /opt/node/bin/node
python3.12 --version
uv python find 3.12 --no-python-downloads
shellcheck --version
uv --version
test -x /usr/lib/git-core/git-remote-http
test -x /opt/aiw-python/bin/python3.14
test ! -e /mnt/c
test ! -S /run/podman/podman.sock
'
echo '[OK] Built and executed the exact reviewed Codex image (without OpenShell).'
