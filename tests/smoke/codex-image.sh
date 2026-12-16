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
version="$(codex --version 2>&1)"
printf "%s\n" "$version"
case "$version" in *"PATH aliases"*|*"CODEX_HOME points"*) exit 1 ;; esac
git --version
jq --version
test "$(node --version)" = v24.11.1
npm --version
test "$(readlink -f "$(command -v node)")" = /opt/node/bin/node
python3.12 --version
uv python find 3.12 --no-python-downloads
shellcheck --version
uv --version
test -x /usr/lib/git-core/git-remote-http
test -x /opt/aiw-python/bin/python3.14
for tool in /opt/aiw-python/bin/python3.14 /opt/node/bin/node /usr/local/bin/uv; do
    test "$(stat -c %u "$tool")" = 0
    test ! -w "$tool"
done
test ! -e /mnt/c
test ! -S /run/podman/podman.sock
'
echo '[OK] Built and executed the exact reviewed Codex image (without OpenShell).'

# Execute the production session wrapper with an offline container in place
# of OpenShell transport. No credentials, account or host directory required.
# shellcheck disable=SC1090  # Extract only the two production wrappers under test.
source <(sed -n '/^sandbox_session() {/,/^}/p; /^development() {/,/^}/p' "$ROOT/bin/aiw-codex")
export NAME=offline
osh() {
    [[ "$1 $2 $3" == "sandbox upload offline" && "$6" == --no-git-ignore ]] || return 1
    upload_source="$4"
    upload_target="$5"
}
sandbox_exec() {
    [[ "$1" == --no-tty && "$2" == -- ]]
    shift 2
    local command="$1"
    shift
    local -a run=(podman run --rm --network=none --tmpfs "/sandbox:rw,mode=1777")
    if [[ -n "${upload_source:-}" ]]; then
        # Model native file delivery inside this disposable container.
        "${run[@]}" -i --entrypoint /bin/sh localhost/aiw-codex:ci -ec '
            cat > "$1"
            shift
            exec "$@"
        ' sh "$upload_target" "$command" "$@" < "$upload_source"
    else
        "${run[@]}" --entrypoint "$command" localhost/aiw-codex:ci "$@"
    fi
}
sandbox_session --no-tty /bin/sh -ec '
    test "$PWD" = /sandbox/workspace
    test "$CODEX_HOME" = /sandbox/.codex
    test "$(stat -c %a "$CODEX_HOME")" = 700
    test "$(stat -c %a "$TMPDIR")" = 700
    test "$TMPDIR" = "$SQLITE_TMPDIR"
    test -w "$CODEX_HOME"
    version="$(codex --version 2>&1)"
    printf "%s\n" "$version"
    case "$version" in *"PATH aliases"*|*"CODEX_HOME points"*) exit 1 ;; esac
'
development --no-tty repos
development --no-tty tools all
development --no-tty installed
development --no-tty probe git,python,node,host | python3 -c '
import json, sys
rows = json.load(sys.stdin)
assert set(rows) == {"git", "python", "node", "host"}
assert all(row["status"] == "PASS" for row in rows.values()), rows
'
echo '[OK] Private first invocation and empty sandbox repository inventory.'
