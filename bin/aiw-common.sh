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
    printf 'Private progress journal: %s\n' "$AIW_LOG" >&2
}
report() {
    if [[ -n "${AIW_LOG:-}" ]]; then
        printf '[%s] %s\n' "$(date -u +%FT%TZ)" "$*" | tee -a "$AIW_LOG" >&2
    else
        printf '[%s] %s\n' "$(date -u +%FT%TZ)" "$*" >&2
    fi
}
# Vendor output stays on the terminal; log only fixed labels, times and exit codes.
step() (
    local label="$1" rc=0 ticker started=$SECONDS
    shift
    report "$label"
    (
        nap=''
        trap 'if [[ -n "$nap" ]]; then kill "$nap" 2>/dev/null || true; wait "$nap" 2>/dev/null || true; fi; exit 0' TERM
        delay=2
        while true; do
            sleep "$delay" & nap=$!
            wait "$nap" || exit 0
            nap=''
            report "Still running: $label ($((SECONDS-started))s)"
            delay=5
        done
    ) >&2 &
    ticker=$!
    cleanup() {
        kill "$ticker" 2>/dev/null || true
        wait "$ticker" 2>/dev/null || true
    }
    trap cleanup EXIT
    trap 'report "$label — cancelled"; exit 130' INT
    trap 'report "$label — interrupted"; exit 143' TERM
    "$@" </dev/null || rc=$?
    cleanup
    trap - EXIT INT TERM
    report "$label — exit $rc"
    return "$rc"
)

# Authentication is an interactive phase, never a monitored background step.
# Recheck before each privileged operation: a long package step may expire sudo.
tty_auth_available() { [[ -t 0 && -t 2 ]]; }
privileged_step() {
    local label="$1"
    shift
    if ! sudo -n -v >/dev/null 2>&1; then
        tty_auth_available || fail 'Sudo authentication required; use an interactive terminal.'
        printf '[..] Waiting for sudo authentication (Linux password). Enter it at the prompt; input is hidden.\n' >&2
        sudo -v || fail 'sudo authentication failed or timed out. Rerun installation to retry.'
        printf '[OK] sudo authentication complete.\n' >&2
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

# Sandbox names are deliberately a portable subset of upstream names.
sandbox_name() {
    [[ "$1" =~ ^[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?$ ]] || fail 'Use a sandbox name of 1–63 lowercase letters, digits and internal hyphens.'
}

# Read the native inventory, including all continuation pages. A failed or
# malformed response is not proof of absence.
sandbox_phase() {
    local target="$1" token='' payload result phase='' seen
    local -a tokens=()
    sandbox_name "$target"
    while true; do
        payload="$(step 'Read native sandbox inventory' osh sandbox list -o json --page-token "$token")" || return 1
        result="$(python3 -c 'import json,sys
d=json.load(sys.stdin)
rows=d["sandboxes"]; token=d["next_page_token"]
assert isinstance(rows,list) and isinstance(token,str)
assert all(isinstance(r["name"],str) and isinstance(r["phase"],str) and r["phase"].isalpha() for r in rows)
matches=[r["phase"] for r in rows if r["name"]==sys.argv[1]]
assert len(matches)<=1
print(json.dumps({"phase": matches[0] if matches else "", "token": token}))
' "$target" <<< "$payload")" || return 1
        local found
        found="$(python3 -c 'import json,sys; print(json.load(sys.stdin)["phase"])' <<< "$result")" || return 1
        if [[ -n "$found" ]]; then
            [[ -z "$phase" ]] || return 1
            phase="$found"
        fi
        token="$(python3 -c 'import json,sys; print(json.load(sys.stdin)["token"])' <<< "$result")" || return 1
        if [[ -z "$token" ]]; then
            printf '%s\n' "${phase:-Absent}"
            return
        fi
        for seen in "${tokens[@]}"; do
            [[ "$seen" != "$token" ]] || return 1
        done
        tokens+=("$token")
    done
}

require_phase() {
    local name="$1" expected="$2" actual
    actual="$(sandbox_phase "$name")" || fail 'Cannot verify sandbox phase; no action taken.'
    [[ "${actual,,}" == "${expected,,}" ]] || fail "Sandbox $name is $actual; expected $expected. No action taken."
}

transfer_sandbox() {
    local direction="$1" name="$2" source="$3" destination="$4" remote localpath
    require_phase "$name" Ready
    case "$direction" in
        upload) localpath="$source"; remote="$destination" ;;
        download) remote="$source"; localpath="$destination" ;;
        *) fail 'Unknown transfer direction.' ;;
    esac
    [[ "$localpath" == /* && "$remote" == /sandbox/* && "$remote/" != *'/../'* ]] || fail 'Use an absolute Linux path and an absolute sandbox path below /sandbox, without parent traversal.'
    if [[ "$direction" == upload ]]; then
        [[ -f "$localpath" || -d "$localpath" ]] || fail 'Local source must be a file or directory.'
    else
        [[ ! -L "$localpath" ]] || fail 'Refusing a local destination symlink.'
    fi
    log_init transfer
    step "Transfer $direction in selected sandbox" osh sandbox "$direction" "$name" "$source" "$destination"
}
