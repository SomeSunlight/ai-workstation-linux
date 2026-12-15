#!/usr/bin/env bash
set -Eeuo pipefail
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd -P)"
source "$ROOT/bin/aiw-common.sh"
export PATH="$HOME/.local/bin:$PATH"
VERSIONS="$ROOT/config/versions.json"
json() { json_pin "$VERSIONS" "$1"; }
version() {
    local label revision ref state=''
    label="$(json versions.project)"
    if [[ -d "$ROOT/.git" ]] && command -v git >/dev/null 2>&1; then
        revision="$(git -C "$ROOT" rev-parse --short=7 HEAD 2>/dev/null || true)"
        if [[ -n "$revision" ]]; then
            ref="$(git -C "$ROOT" symbolic-ref --quiet --short HEAD 2>/dev/null || printf detached)"
            [[ -z "$(git -C "$ROOT" status --porcelain --untracked-files=normal 2>/dev/null)" ]] || state=', dirty'
            printf 'ai-workstation-linux %s (%s@%s%s)\n' "$label" "$ref" "$revision" "$state"
            return
        fi
    fi
    printf 'ai-workstation-linux %s\n' "$label"
}

usage() {
    printf '%s\n' 'Usage: ./install.sh [status|verify|install [--yes]|register-cli|--version]' 'Install host prerequisites and register aiw. Agents are installed separately.' 'No WSL/Windows operations, migration or sandbox recovery.'
}
register_cli() {
    host_guard
    local dir="$HOME/.local/bin" dest content
    mkdir -p "$dir"; dest="$dir/aiw"
    content="$(printf '#!/usr/bin/env bash\nexec %q "$@"\n' "$ROOT/bin/aiw-nemo")"
    if [[ -e "$dest" || -L "$dest" ]]; then
        [[ -f "$dest" && ! -L "$dest" && "$(cat "$dest")" == "$content" && -x "$dest" ]] || fail "Refusing to overwrite $dest."
    else
        (umask 077; set -o noclobber; printf '%s\n' "$content" > "$dest")
        chmod 700 "$dest"
    fi
    printf '[OK] %s (add ~/.local/bin to PATH if necessary)\n' "$dest"
}
preflight() {
    host_guard
    . /etc/os-release
    [[ "$ID" == ubuntu && "$VERSION_ID" == 26.04 ]] || fail 'Ubuntu 26.04 required.'
    [[ "$(ps -p 1 -o comm=)" == systemd ]] || fail 'systemd must be PID 1.'
    [[ ! -e "$HOME/.config/ai-workstation/nemoclaw-installer-ref" && ! -e "$HOME/.local/bin/nemohermes" ]] || fail 'Legacy installation detected. Greenfield only.'
}
install_host() {
    preflight
    if [[ "${1:-}" != --yes ]]; then
        read -r -p 'Install prerequisites in this dedicated Ubuntu host? [y/N] ' answer
        [[ "$answer" == y || "$answer" == Y ]] || return 0
    fi
    log_init host
    privileged_step 'Refresh signed Ubuntu package indexes' apt-get update
    privileged_step 'Install rootless Podman and prerequisites' apt-get install -y --no-install-recommends podman uidmap netavark aardvark-dns passt slirp4netns fuse-overlayfs dbus-user-session git curl ca-certificates python3 gh jq uuid-runtime
    grep -q "^$(id -un):" /etc/subuid && grep -q "^$(id -un):" /etc/subgid || fail 'Subordinate IDs missing; review host provisioning.'
    privileged_step 'Enable current-user systemd persistence' loginctl enable-linger "$(id -un)"
    step 'Enable rootless Podman socket' systemctl --user enable --now podman.socket
    runtime_check
    register_cli
    report 'Host ready. Run aiw to install or launch an agent.'
}
case "${1:-status}" in
    --version|version) [[ $# == 1 ]] || fail 'Unexpected arguments'; version ;;
    -h|--help) usage ;;
    register-cli) [[ $# == 1 ]] || fail 'Unexpected arguments'; register_cli ;;
    verify) [[ $# == 1 ]] || fail 'Unexpected arguments'; preflight; runtime_check; printf '[OK] Host prerequisites\n' ;;
    status) [[ $# -le 1 ]] || fail 'Unexpected arguments'; exec "$ROOT/bin/aiw-nemo" status ;;
    install) [[ $# -le 2 && ( $# == 1 || "$2" == --yes ) ]] || fail 'Usage: install [--yes]'; install_host "${2:-}" ;;
    *) usage; exit 1 ;;
esac
