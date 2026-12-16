#!/usr/bin/env bash
set -Eeuo pipefail
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd -P)"
cd "$ROOT"
for f in install.sh bootstrap/linux/install.sh bin/aiw-nemo bin/aiw-common.sh bin/aiw-agent-bundle bin/aiw-codex bin/aiw-hermes agents/hermes/first-apply.sh; do bash -n "$f"; done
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
printf '0\n' | WSL_DISTRO_NAME=AIW-Linux bin/aiw-nemo | grep -q 'OpenShell + Codex'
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

# Exercise the authentication/monitoring boundary without real sudo or packages.
(
    source bin/aiw-common.sh
    trace="$tmp/sudo-trace"
    auth=expired
    tty_auth_available() { return 0; }
    sudo() {
        printf 'sudo %s\n' "$*" >> "$trace"
        case "$*" in
            '-n -v') [[ "$auth" == cached ]] ;;
            '-v') [[ "$auth" != denied ]] || return 1; auth=cached ;;
            '-n -- apt-get update'|'-n -- loginctl enable-linger aiw') [[ "$auth" == cached ]] ;;
            *) return 77 ;;
        esac
    }
    step() {
        printf 'step %s\n' "$1" >> "$trace"
        shift
        "$@"
    }
    privileged_step 'Refresh' apt-get update
    privileged_step 'Linger' loginctl enable-linger aiw
    auth=expired
    privileged_step 'Refresh' apt-get update
    auth=denied
    if (privileged_step 'Must not start' apt-get update); then exit 1; fi
    diff -u - "$trace" <<'EXPECTED'
sudo -n -v
sudo -v
step Refresh
sudo -n -- apt-get update
sudo -n -v
step Linger
sudo -n -- loginctl enable-linger aiw
sudo -n -v
sudo -v
step Refresh
sudo -n -- apt-get update
sudo -n -v
sudo -v
EXPECTED
)
echo '[OK] Sudo authentication precedes heartbeat, cached and expired credentials, denied authentication.'
(
    source bin/aiw-common.sh
    tty_auth_available() { return 1; }
    sudo() { [[ "$*" == '-n -v' ]] || { echo 'Unexpected prompt or operation' >> "$tmp/tty-failure"; }; return 1; }
    if (privileged_step 'No terminal' apt-get update); then exit 1; fi
    [[ ! -e "$tmp/tty-failure" ]]
)
echo '[OK] Unattended sudo without cached authentication fails before prompting.'

# Real bounded heartbeat tests: stderr only, delayed progress, preserved
# exit status and no leaked ticker after a completed operation.
(
    source bin/aiw-common.sh
    AIW_LOG="$tmp/progress.log"
    step 'Short' printf 'structured-result\n' > "$tmp/structured" 2> "$tmp/short-progress"
    [[ "$(cat "$tmp/structured")" == structured-result ]]
    ! grep -q 'Still running' "$tmp/short-progress"
    step 'Long' sleep 3 > "$tmp/long-output" 2> "$tmp/long-progress"
    [[ ! -s "$tmp/long-output" ]]
    grep -Eq 'Still running: Long \([23]s\)' "$tmp/long-progress"
    grep -q 'Long — exit 0' "$tmp/long-progress"
    rc=0
    step 'Failure' bash -c 'exit 17' > "$tmp/fail-output" 2> "$tmp/fail-progress" || rc=$?
    [[ "$rc" == 17 ]]
    grep -q 'Failure — exit 17' "$tmp/fail-progress"
    [[ ! -s "$tmp/fail-output" ]]
)
echo '[OK] Two-second feedback, structured stdout and exit status.'

# The handoff must run the foreground operation directly, never through step.
(
    source bin/aiw-common.sh
    trace="$tmp/interactive-trace"
    report() { printf '%s\n' "$*" >> "$trace"; }
    step() { echo 'Unexpected heartbeat' >&2; return 77; }
    vendor() { printf 'vendor interaction\n' >> "$trace"; return "$1"; }
    interactive_step 'Apply' vendor 0
    rc=0
    interactive_step 'Apply' vendor 9 || rc=$?
    [[ "$rc" == 9 ]]
    diff -u - "$trace" <<'EXPECTED'
Apply — follow the foreground prompts or progress
vendor interaction
Apply — exit 0
Apply — follow the foreground prompts or progress
vendor interaction
Apply — exit 9
EXPECTED
)
grep -Fq "privileged_step 'Install official OpenShell package' apt-get" bin/aiw-codex
grep -Fq "interactive_step 'Install verified NemoClaw Agent Configs bundle' bundle install" bin/aiw-hermes
grep -Fq "interactive_step 'Apply reviewed Hermes deployment' nemo apply" agents/hermes/first-apply.sh
echo '[OK] Foreground handoff has no competing progress wrapper and preserves failure status.'


# Native phase probes preserve structured stdout and reject duplicate targets
# across pages, as well as continuation cycles.
(
    source bin/aiw-common.sh
    unset AIW_LOG
    osh() {
        case "$6" in
            '') printf '%s\n' '{"sandboxes":[{"name":"first","phase":"Ready"}],"next_page_token":"next"}' ;;
            next) printf '%s\n' '{"sandboxes":[{"name":"second","phase":"Stopped"}],"next_page_token":""}' ;;
            *) return 1 ;;
        esac
    }
    [[ "$(sandbox_phase first)" == Ready ]]
    [[ "$(sandbox_phase second)" == Stopped ]]
    [[ "$(sandbox_phase absent)" == Absent ]]
    osh() {
        printf '%s\n' '{"sandboxes":[{"name":"first","phase":"Ready"}],"next_page_token":"next"}'
    }
    if sandbox_phase first; then exit 1; fi
    if sandbox_phase absent; then exit 1; fi
)
echo '[OK] Native phase probes reject ambiguous or cyclic pagination.'

# Execute the actual registration/readiness functions with an already-present
# certificate, a mock RPC delayed behind local registration, and no real gateway.
(
    source bin/aiw-common.sh
    eval "$(sed -n '/^wait_gateway_ready() {$/,/^}$/p; /^register_gateway() {$/,/^}$/p' bin/aiw-codex)"
    GATEWAY=aiw-codex VERSION=0.1.10
    mkdir -p "$HOME/.local/state/openshell/tls/client" "$HOME/.local/state/aiw"
    touch "$HOME/.local/state/openshell/tls/client/tls.crt"
    RECEIPT="$HOME/.local/state/aiw/codex-gateway"
    trace="$tmp/gateway-trace"
    report() { :; }
    step() { shift; "$@"; }
    sleep() { SECONDS=$((SECONDS + 1)); }
    systemctl() { [[ "$*" == '--user is-active --quiet openshell-gateway' && "$service" == active ]]; }
    osh() {
        [[ "$*" == '--probe sandbox list --names' ]] || return 77
        printf 'probe\n' >> "$trace"
        (( ++probes >= ready_after ))
    }
    interactive_step() {
        [[ "$*" == 'Register local mTLS gateway /usr/bin/openshell gateway add https://127.0.0.1:17670 --local --name aiw-codex' ]] || return 77
        printf 'register\n' >> "$trace"
    }
    service=active probes=0 ready_after=4
    register_gateway
    [[ "$(cat "$RECEIPT")" == "$VERSION" ]]
    diff -u - "$trace" <<'EXPECTED'
probe
register
probe
probe
probe
EXPECTED
    # Retrying a partially registered, already-running gateway must not add it again.
    RECEIPT="$HOME/.local/state/aiw/retry-receipt"
    : > "$trace"; probes=0 ready_after=1
    register_gateway
    [[ "$(cat "$RECEIPT")" == "$VERSION" ]]
    [[ "$(cat "$trace")" == $'probe\nprobe' ]]
    # Registration success without authenticated readiness is NOT a success.
    RECEIPT="$HOME/.local/state/aiw/failure-receipt"
    : > "$trace"; probes=0 ready_after=1000
    if (register_gateway); then exit 1; fi
    [[ ! -e "$RECEIPT" ]]
    [[ "$(grep -c '^register$' "$trace")" == 1 ]]
    # An exited service also must not produce a receipt.
    service=failed probes=0 ready_after=1000
    if (register_gateway); then exit 1; fi
    [[ ! -e "$RECEIPT" ]]
)
echo '[OK] Codex registration waits for authenticated readiness; retry and failure preserve state.'
