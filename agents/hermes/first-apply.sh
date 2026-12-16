# Sourced by aiw-hermes. Caller holds the existing operation/authoring locks.
# State is checked before and after planning; only the native apply receives it.
preview_hermes() {
    local cli
    cli="$(bundle path)"
    [[ -x "$cli" ]] || fail 'Install verified Agent Configs bundle first: aiw hermes configure.'
    step 'Preview Hermes deployment (isolated planning state)' store preview "$cli"
}

first_hermes_apply() {
    local choice
    [[ -t 0 && -t 1 ]] || fail 'Interactive deployment terminal required.'
    store first-apply || return
    step 'Pull official pinned Hermes image' podman pull "$(pin images.hermes)" || return
    preview_hermes || return
    printf '%s\n' 'Review the native preview, including any deferred prerequisites.' \
        'Apply computes a new plan; existing native deployment state is not eligible.'
    if ! read -r -p 'Apply this initial deployment? [y/N] ' choice ||
        [[ "$choice" != y && "$choice" != Y ]]; then
        printf 'Cancelled. No native apply attempted; configuration remains editable.\n'
        return 0
    fi
    store first-apply || return
    # Native CLI prompts for required credentials; no tee or shell tracing.
    interactive_step 'Apply reviewed Hermes deployment' nemo apply "$CONFIG"
}
