# Shared host guards and credential-free progress journal (source only).
fail() { printf '[XX] %s\n' "$*" >&2; exit 1; }
json_pin() {
    python3 -c 'import json,sys
v=json.load(open(sys.argv[1],encoding="utf-8"))
for k in sys.argv[2].split("."): v=v[k]
print(v)' "$1" "$2"
}
pin() { json_pin "$ROOT/config/agent-configs.json" "$1"; }
host_guard() {
    [[ "$(id -u)" != 0 ]] || fail 'Run as a normal Linux user.'
    if [[ -n "${WSL_DISTRO_NAME:-}" ]] || grep -Eqi 'microsoft|wsl' /proc/sys/kernel/osrelease; then
        [[ "${WSL_DISTRO_NAME:-}" == AIW-Linux ]] || fail 'Only AIW-Linux may be changed.'
        [[ "$ROOT" != /mnt/* && "$HOME" != /mnt/* ]] || fail 'Use the Linux filesystem, not a Windows mount.'
    fi
    [[ -z "${DOCKER_HOST:-}${DOCKER_CONTEXT:-}${CONTAINER_HOST:-}${CONTAINER_CONNECTION:-}" ]] || fail 'Refusing redirected container runtime.'
    [[ "${XDG_CONFIG_HOME:-$HOME/.config}" == "$HOME/.config" && "${XDG_STATE_HOME:-$HOME/.local/state}" == "$HOME/.local/state" ]] || fail 'Use the standard user config and state paths.'
}
runtime_check() {
    host_guard
    local socket="/run/user/$(id -u)/podman/podman.sock"
    [[ -S "$socket" && -O "$socket" ]] || fail 'Current-user Podman socket unavailable. Run explicit host install.'
    systemctl --user is-active --quiet podman.socket || fail 'Podman socket inactive.'
    local version
    version="$(podman --version | awk '{print $3}')"
    [[ "$version" =~ ^([0-9]+)\. ]] && (( BASH_REMATCH[1] >= 5 )) || fail "Podman 5+ required."
    podman --remote --url "unix://$socket" info --format json | python3 -c 'import json,sys
d=json.load(sys.stdin); h=d["host"]
assert h["security"]["rootless"] is True, "Rootless Podman required"
assert h["cgroupVersion"]=="v2", "cgroups v2 required"
assert h["networkBackend"]=="netavark", "Netavark required"'
}
log_init() {
    umask 077
    local dir="$HOME/.local/state/aiw/logs"
    mkdir -p "$dir"
    [[ ! -L "$dir" && -O "$dir" ]] || fail 'Unsafe log directory.'
    AIW_LOG="$(mktemp "$dir/$1-$(date -u +%Y%m%dT%H%M%SZ)-XXXXXXXX.log")"
    printf 'Private progress journal: %s\n' "$AIW_LOG"
}
report() { printf '[%s] %s\n' "$(date -u +%FT%TZ)" "$*" | tee -a "$AIW_LOG"; }
# Vendor output stays on the terminal; log only fixed labels, times and exit codes.
step() {
    local label="$1" rc=0 ticker
    shift
    report "$label"
    (sleep 2; while true; do report "Still running: $label"; sleep 5; done) &
    ticker=$!
    "$@" || rc=$?
    kill "$ticker" 2>/dev/null || true
    wait "$ticker" 2>/dev/null || true
    report "$label — exit $rc"
    return "$rc"
}

# Authentication is an interactive phase, never a monitored background step.
# Recheck before each privileged operation: a long package step may expire sudo.
privileged_step() {
    local label="$1"
    shift
    if ! sudo -n -v >/dev/null 2>&1; then
        printf '[..] Waiting for sudo authentication (Linux password). Enter it at the prompt; input is hidden.\n' >&2
        sudo -v || fail 'sudo authentication failed or timed out. Rerun installation to retry.'
        printf '[OK] sudo authentication complete.\n'
    fi
    # Never allow a password prompt under the operation heartbeat. If the
    # credential expires between validation and invocation, fail closed.
    step "$label" sudo -n -- "$@"
}

# Announce a vendor handoff without emitting competing progress lines. The
# foreground program owns its terminal, prompts and any native progress.
interactive_step() {
    local label="$1" rc=0
    shift
    report "$label — follow the foreground prompts or progress"
    "$@" || rc=$?
    report "$label — exit $rc"
    return "$rc"
}
