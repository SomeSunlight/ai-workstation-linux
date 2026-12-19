# AI Workstation Linux — development and acceptance plan

## #26 — GitHub sign-in when entering a project conversation

Keep the selected sandbox, repository and conversation action while
handling sign-in. Preserve local work, the recovery shell and explicit
renewal. Keep network checks and write operations outside this decision.

- [x] Show local, scoped status and handle missing prerequisites for new,
  last and selected conversations without duplicate launches.
- [x] Test navigation, repository isolation, cancellation, retry and local
  continuation for all three actions. Document the operator flow. All 29
  cockpit tests passed locally, including cache loss while the menu is open.
- [x] Review the diff and run the 26 development tests covering the shared
  sign-in and cache implementation. All passed. The review PR linked from
  [#26](https://github.com/SomeSunlight/ai-workstation-linux/issues/26)
  records exact-head CI. Live acceptance of this flow remains separate.

### #26 — Show sign-in before project selection

- [x] Include each repository's local GitHub status with the inventory in
  one sandbox call. Keep unknown status distinct from a missing credential.
- [x] Put status inside relevant menu headers and refresh project rows on
  return. Preserve selection keys, explicit verification and local work.
- [x] Verify mixed credentials, unavailable cache and navigation after
  sign-in. Updated operator guidance for draft #28. Local checks passed
  with 31 cockpit and 27 development tests. A read-only inventory in
  the current sandbox returned one cached and one missing sign-in.
  This checks local cache scope only. No GitHub access has been inferred.

## #24 — Restored Codex access on existing sandboxes

Base d38a3b0 is the owner merge of #23 and matches the reviewed tree.
OpenShell rejected the 34,180-byte development module as a single
argument. Preserve existing workspaces, sessions, credentials and policy.

- [x] Separate the recovery shell from development code and report failed inventory.
- [x] Provision the exact host helper independently of terminal input and argv size.
- [x] Test oversized content, substitution, stdin, status propagation and
  failure handling. Document the host-only rollout. Local tests passed
  with a 5 MB fixture, 26 development tests and 26 cockpit tests.
- [x] Verify the implementation at f42b559. All jobs passed on
  [push](https://github.com/SomeSunlight/ai-workstation-linux/actions/runs/49920307568)
  and [PR](https://github.com/SomeSunlight/ai-workstation-linux/actions/runs/49920320220).
  CI ran 78 Python tests including real PTY recovery and interactive input.
  Image smoke used the actual pinned helper in an offline container.
- [x] Record live recovery at `12e00fe`. After updating the Linux host
  checkout, the owner re-entered the existing Codex session through the
  normal AIW cockpit. This confirms the original access path on AIW-Linux.
  Separate clone and credential lifecycle scenarios remain under #20.

[PR #25](https://github.com/SomeSunlight/ai-workstation-linux/pull/25)
was squash-merged by the owner on 2026-12-16 as
`421349304ec5bf75e0dbe24ab3e9d7985284f613` on `main`. The Git tree matches
the reviewed head `f891cb8`. The tested host revision above identifies the live test.

The recovery shell has no development module dependency. The native
single-file upload uses a new path per operation. A pinned host digest
and in-memory verification bind execution to the same reviewed bytes.
The cockpit requires a valid JSON inventory before offering clone actions.

## Implementation baseline — #20 / PR #21

On 2026-12-16 the owner squash-merged
[PR #21](https://github.com/SomeSunlight/ai-workstation-linux/pull/21)
into `main` as `cc53d0e01ab56e02df284facbf6a8384f37c3826`.
Fast Track CLOSED. Live qualification remains separate.

The implementation replaces the legacy v0 installer and recovery paths
with fresh Agent Configs setup, standalone Codex, deployment authoring
and guarded first apply for Hermes. Open WebUI remains independent.
The cockpit separates sandbox, development tools and project operations.
The owner accepted navigation and reported all eight preflight checks
passing on AIW-Linux at 88b0fba. Real GitHub pushes and REST maintenance
worked across independent sessions. The live checks below remain open.

### Outstanding qualification

- [#20](https://github.com/SomeSunlight/ai-workstation-linux/issues/20#issuecomment-7786933095)
  tracks credential lifecycle, fresh install, policy and isolation, persistence
  and restart scenarios. See the [live checklist](docs/codex-qualification.md).
- [#22](https://github.com/SomeSunlight/ai-workstation-linux/issues/22)
  tracks safe shared gateway operation, native lifecycle, rename,
  Dispatcher, channels, session continuity and service coexistence.
  Existing native state remains protected from reconciliation.
- [#15](https://github.com/SomeSunlight/ai-workstation-linux/issues/15)
  and [#18](https://github.com/SomeSunlight/ai-workstation-linux/issues/18)
  retain transfer usability and real-terminal progress checks.
  Full runtime acceptance and Windows pin changes are outside this baseline.

### Publication checkpoints

- [x] Reconcile implementation, evidence and remaining tests with GitHub issues.
- [x] Review the final diff and verify both [push](https://github.com/SomeSunlight/ai-workstation-linux/actions/runs/49913997503)
  and [PR](https://github.com/SomeSunlight/ai-workstation-linux/actions/runs/49914012926)
  checks at `eeb51c7e6c602abd4a06bbd7360f22f12564438b`, including zero
  generated ContextCanon drift.
- [x] Complete CCW-008. The squash and reviewed head share Git tree
  `d3fd4c2a76a1ae54ae5082299b1f59c1952360f1`. All five
  [main checks](https://github.com/SomeSunlight/ai-workstation-linux/actions/runs/49915235443)
  passed. Reconciled PR #21 and the qualification record. README already
  reflects the accepted scope. The open issues above retain runtime work.

---

## Historical work log

The dated sections below preserve decisions and evidence at each revision.
Earlier checklists, branch instructions and Fast Track labels are historical.
The baseline above controls current scope and outstanding work.

<details>
<summary>Previous milestones and development evidence</summary>


## 2026-12-14 — Codex integration and upstream transition (#20 / PR #21)

Fast Track was active at this checkpoint
Scope: greenfield Agent Configs v0.1.0 installation, optional Codex and Hermes deployment, operator integration, private installation logs and live acceptance. Preserve independent Open WebUI.
Deferred ceremony: final CI and review polish until coherent candidate.
Exit: owner acceptance candidate; no automatic merge.

- [x] Recover experimental evidence and verify open PR #21 head `0cc080c54fa8ccca74770d4be074bbdbc35cd912`.
- [x] Verify latest published releases: NemoClaw v0.1.0 (2026-12-04), OpenShell v0.1.12 (2026-12-08); NemoClaw v0.1.0 pins OpenShell 0.1.10. Its migration guide explicitly requires a separate deployment, not an in-place upgrade of v0.
- [x] Owner superseded migration requirement: greenfield deployment; no legacy state migration or v0 maintenance qualification required. Do not automatically delete existing host resources.
- [ ] Qualify the official v0.1.0 Codex image and subscription authentication in a separate deployment; prefer upstream-native workflows over custom installers.
- [ ] Implement optional AIW operator integration and focused offline tests based on the verified CLI contract.
- [ ] Owner-side live deployment and acceptance: scoped Git push, restart/session/workspace persistence, policy denial and host isolation, Hermes regression, token renewal where feasible.
- [ ] Exact-head CI and owner review; no merge.

No further Codex experiments or database patches on OpenShell 0.0.116. No compatibility or migration requirement for legacy NemoClaw state; fresh deployment only. No implicit deletion of existing resources. See [upstream migration guide](https://github.com/NVIDIA/NemoClaw/blob/v0.1.0/docs/get-started/migration.md) and [version pins](https://github.com/NVIDIA/NemoClaw/blob/v0.1.0/versions.json).

## 2026-12-09 — Open WebUI accepted (#16 / PR #17)

Owner-approved fresh install only; no Docker data migration. Official stable v0.14.0 (upstream release 2026-12-07). Rootless Podman user Quadlet, no OpenShell dependency; explicit lifecycle, no automatic start at boot. Preserve existing registered aiw and NemoClaw command behavior. Scope: CLI/menu, Open WebUI module, version pin, docs and focused tests/CI. Windows cleanup is a separate post-acceptance PR; native Windows WebUI is unaffected.

- [x] Recover accepted old implementation and review official runtime approach; owner narrowed scope to fresh install.
- [x] Implement optional rootless service and independent operator actions (owner reports working on WSL).
- [x] Implement guarded version update with stopped-volume backup and health verification (candidate).
- [x] Add focused offline checks and owner test instructions; first PR CI run 48096600774 passed before feedback refinement.
- [x] Owner reports Open WebUI works on WSL (2026-12-09); silent wait on Open in browser is the only reported defect.
- [x] Implement immediate operation-specific messages and periodic feedback after two seconds of waiting; existing data/Quadlet definition unchanged. Regression tests and both exact-head CI jobs passed ([run 48296985451](https://github.com/SomeSunlight/ai-workstation-linux/actions/runs/48296985451)).
- [x] Owner explicitly accepted PR #17; squash-merged into main as `356422e269ea428bea1b88d22e3abb4d7a3b7d5e` on 2026-12-09. No separate claim that each persistence/Dispatcher/update live scenario was exercised.
- [ ] Separate Windows cleanup [#89](https://github.com/SomeSunlight/ai-workstation/issues/89) authorized; Linux prerequisite now satisfied. Preserve native Windows WebUI and old runtime data.
- [ ] Broader operator progress audit [#18](https://github.com/SomeSunlight/ai-workstation-linux/issues/18) becomes real downstream adoption/remediation sample for [ContextCanon #157](https://github.com/SomeSunlight/context-canon/issues/157); do not duplicate the shared Rule locally.

## 2026-11-25 — temporary Error recovery (#11 / PR #12)

- [x] Confirm pinned OpenShell 0.0.116 and independent upstream phase-only precedent (#3440).
- [x] Implement explicit offline repair of a single sandbox phase; no automatic backups, policy edits or runtime replacement.
- [x] Owner live test: testhermes04 was already Stopped; native start, chat and stop passed without repair.
- [x] Owner live test: testhermes05 Error with MainProcessExited; repair -> Stopped -> native start -> Ready; Hermes chat and WhatsApp replies work, pairing retained.
- [x] Owner live test: subsequent normal stop/start and autonomous WhatsApp communication passed (2026-11-25).
- [x] Record premature NemoClaw startup probe and unknown WhatsApp diagnostics despite working service; do not rebuild on this evidence.
- [x] Final exact-head CI green; owner squash-merged PR #12 (`5d1cde5`).
- [x] Documentation-only baseline checkpoint merged as PR #14 (`e6144bf`, 2026-12-08).
- [ ] Remove emergency helper when NemoClaw pins a release with adequate native Error recovery. No new recovery infrastructure.
- [x] PRs #9 and #10 also squash-merged after green exact-head CI (`bcf47e4`, `3ae70cb`); live UX checks remain deferred to next onboarding.
- [ ] Share short confirmation on upstream OpenShell #3440; connector returned HTTP 403, owner can post manually.

## Live acceptance and merge handoff (2026-11-23)

**Fresh deployment: owner ACCEPTED.** Windows AIW Draft PR #85 installed
**only** `AIW-Nemo-New` with actual Ubuntu 26.04, rootless Podman,
official NVIDIA NemoClaw v0.0.145 and OpenShell 0.0.116.
The corrected Linux verifier passed, and `aiw` was registered.
After a first-run NVIDIA preflight was blocked by an omitted `--no-gpu`
in the *Windows* launcher, Windows now invokes this Linux project's
pre-existing CPU-only `aiw-nemo onboard` instead. NVIDIA resume needed
the explicit sandbox name because the original failed before creating
sandbox identity; owner successfully completed onboarding as
`testhermes04`, with working Hermes and OpenRouter inference.

**Full Windows reboot while `testhermes04` was running: PASS with
explicit manual network repair.** The same sandbox survived as `Stopped`
with its workspace preserved; user systemd OpenShell gateway remained
active and Podman socket available. The vendor-required
`169.254.2.2/32` loopback alias was missing after reboot *again*,
including with NemoClaw v0.0.145. AIW's guarded, consented host-address
preparation allowed the existing sandbox to start; owner confirmed Hermes
returned to service and produced a new model-based answer. This validates
the no-prior-stop Windows reboot case on this host, **not** abrupt WSL
power-loss/corruption recovery, automatic boot repair or the old
`Error` sandboxes' restoration.

**Completed release handoff:** Linux PR #7 squash-merged (`d4020aa`); Windows PR #85 squash-merged (`777a070`). Protect the existing distros; no cleanup or forced update is part of current changes. Native bare-metal Ubuntu remains untested.

**Separated follow-ups:** [Issue #3](https://github.com/SomeSunlight/ai-workstation-linux/issues/3)
is the evidence base for a short, factual NVIDIA NemoClaw upstream bug
report and focused regression, to be researched and drafted in a separate
conversation; do not publish without owner approval. [Issue #2](https://github.com/SomeSunlight/ai-workstation-linux/issues/2)
tracks improving actual agent capabilities, including controlled web
access and browser/HTML preview. Sandbox proxy blocking arbitrary
external sites while OpenRouter inference works is expected isolation,
not an outage to bypass.

## Current checkpoint (2026-11-22)

**Baseline:** Linux extraction [PR #1](https://github.com/SomeSunlight/ai-workstation-linux/pull/1)
and the Windows penguin launcher [PR #84](https://github.com/SomeSunlight/ai-workstation/pull/84)
have been merged. The operator uses the real Linux `aiw` command from
`AIW-Nemo`; vendor lifecycle and policy remain owned by NemoClaw/OpenShell.

**Operator release:** [PR #5](https://github.com/SomeSunlight/ai-workstation-linux/pull/5)
addresses [Issue #4](https://github.com/SomeSunlight/ai-workstation-linux/issues/4)
and was owner-accepted and squash-merged into `main`.
Its Windows-reboot host-alias preparation **passed** with a new
`testhermes03` sandbox after a full Windows restart; the **same Hermes
session was resumed**. The later *consent-to-start a Stopped sandbox
when continuing a chat* has now also **passed owner-reported live testing** (2026-11-22).
No automatic Windows-start address restoration or already-`Error`
sandbox rescue is claimed.

**Next gate — Issue #6:** pin NVIDIA v0.0.145 at the verified annotated-tag
commit, qualify offline CI, then test a **new** Ubuntu 26.04 WSL distribution
side by side. Keep the old `AIW-Nemo` (including its stuck `testhermes02`)
untouched until the replacement works. Deletion requires a separate
identity check and explicit owner approval. Existing `Ubuntu-26.04` WSL
was inspected on 2026-11-22 and reports **Ubuntu 24.04** internally,
with historical files; it is **not** a fresh 26.04 installation candidate.
The productive `Ubuntu-24.04` WSL is excluded from all cleanups.
See [fresh qualification](docs/fresh-nemoclaw-wsl.md).

**After PR #5:** Focus on practical agent tooling
([Issue #2](https://github.com/SomeSunlight/ai-workstation-linux/issues/2));
a separately approved NemoClaw v0.0.145 upgrade; independent Windows
pinned handoff ([Draft PR #85](https://github.com/SomeSunlight/ai-workstation/pull/85));
and a **separate** NVIDIA NemoClaw upstream issue/PR using the already
recorded [reproduction and successful workaround](https://github.com/SomeSunlight/ai-workstation-linux/issues/3).
The upstream work should verify the current vendor branch again before
editing, and keep OpenShell under NemoClaw version ownership.
Follow-up: Windows launcher revision warning and Hermes `tirith`
scanner not available (not to be hidden).

## WhatsApp onboarding reminder — PR #10 / Issue #13

- [x] Keep pairing manual in the sandbox shell and managed gateway lifecycle with NemoClaw.
- [x] Add success-only conditional-in-wording reminder to AIW's vendor onboarding call; no new menu/configuration.
- [x] Owner live test of existing pairing and end-to-end WhatsApp after recovery and normal stop/start passed on 2026-11-25 (PR #12).
- [ ] Confirm reminder display during next fresh onboarding or resume; no new sandbox solely for this reminder.
- [x] Exact-head CI green; owner squash-merged PR #10 (`3ae70cb`).

## Historical extraction milestones — Issue #78

- [x] Repository initialized; development proceeds in a draft PR, never in deployed WSL.
- [x] Linux-owned NemoClaw/Podman roles and vendor commit pins extracted.
- [x] Monolithic Windows/Goose CLI calls removed from Linux bootstrap.
- [x] Dedicated source-level Linux CI and safe read-only CLI added.
- [x] Exact-head Linux CI green (source/CLI, pinned uv lock, Ansible lint and playbook syntax; run #11 on da4c1cc).
- [x] Prepare ContextCanon upstream mapping and exact first-adoption instructions in `docs/contextcanon-setup.md` without fabricating generated artifacts.
- [x] Official ContextCanon 0.10.0 at `5a1f2bf`: `build → source adopt → build → check` passed on isolated GitHub Actions; immutable Development Workflow `0.3.9-draft` compiled into Linux context, generated files committed. CI now checks it read-only.
- [x] Correct uv 0.11.26 post-install pin check to parse the numeric version (uv may print extra build metadata); offline regression covers fresh install, repeat/no-redownload, and mismatch refusal. The owner then successfully resumed the installer on separate clean-room `Ubuntu-26.04` (2026-11-19).
- [x] Qualify actual `./install.sh install` on a **separate fresh WSL Ubuntu 26.04**: owner reports Ansible recap `ok=19 changed=0 unreachable=0 failed=0` and `[OK] Linux host installed; NemoClaw onboarding remains an explicit operator action.` (2026-11-19). Native bare-metal Ubuntu remains untested.
- [x] Owner final independent read-only `./install.sh verify` on the fresh `Ubuntu-26.04` WSL host **passed** (2026-11-19): `nemohermes v0.0.144` and `[OK] Independent Ubuntu/Podman/NemoClaw verification passed.` No Hermes sandbox onboarding in the test distro.
- [x] Owner read-only side-by-side AIW-Nemo test: `./install.sh --version`, `status`, `verify`; reported `[OK] Independent Ubuntu/Podman/NemoClaw verification passed.` (2026-11-18). Existing `testhermes01` was not intentionally changed.
- [x] Owner exercised Linux Hermes operator menu option 7 with numbered existing-sandbox selection and upstream status action on `AIW-Nemo`; reported `Hermes Agent: running` (2026-11-19). No stop/recover/rebuild was performed.
- [x] Review pinned NemoClaw native Hermes-state persistence/host registry and upstream manual download semantics; add `docs/hermes-data-safety.md` with non-mutating six-path inventory and explicit sensitive backup/restore gates (2026-11-19). No user data copied or lifecycle command executed.
- [x] Owner read-only on-sandbox inventory (2026-11-19): `SOUL.md`, `state.db`, `kanban.db` are files; `profiles/`, `platforms/`, `kanban/` directories; `testhermes01` connect succeeded after external Speedy services were restarted. No file contents copied or viewed.
- [x] Diagnose real Windows Update reboot of independent Speedy inference host: services absent → HTTPS HTTP 000, restarted → HTTP 401; NemoClaw in-sandbox route failed closed before host recovery, `connect` succeeded after. Recorded in `docs/nemoclaw-recovery.md` (HTTP 401 reachability ≠ authenticated inference success).
- [x] Owner ran pinned NemoClaw download of existing `testhermes01` `SOUL.md` and verified nonempty private file on AIW-Nemo host (2026-11-19). Sandbox was not stopped. This is **not** an off-distro copy or tested restore.
- [x] Owner verified Python SQLite 3.46.1, `sqlite3.Connection.backup` available and nonempty `state.db`/`kanban.db` inside existing `testhermes01`. Read-only capability check succeeded; no database content copied (2026-11-19).
- [x] Owner ran Python SQLite online backup of **both** `state.db` and `kanban.db` inside running `testhermes01`, with both `[OK] ... quick_check=ok` and no errors (2026-11-19). Each DB snapshot is independently consistent; snapshots still reside inside the sandbox.
- [x] Owner reports successful vendor download of the two verified SQLite snapshots to a private `AIW-Nemo` host directory after correcting a `SNAPSHOT_DIR` vs `BACKUP_DIR` substitution. Host-side verification script completed successfully (2026-11-19). No off-distro copy or actual restore yet.
- [x] Owner reports `gpg (GnuPG) 2.4.8`, `tar (GNU tar) 1.35`, and accessible `/mnt/c` from `AIW-Nemo`; encrypted off-distro prerequisites verified (2026-11-20).
- [x] Architecture corrected following owner review (2026-11-20): **NousResearch Hermes already provides `hermes backup` / `hermes import`** for full agent state; our SQLite snapshots were technically valid but should not become a parallel AIW backup system. Superseded custom GPG/tar three-file backup instructions and replaced the runbook with official Hermes workflow and explicit NemoClaw host-authority caveats.
- [x] Owner ran `hermes backup --help` inside the existing `testhermes01` (2026-11-20): the installed Hermes CLI explicitly supports **full** ZIP backup, `--output`, `--quick`, and `--keep N` (`0` preserves all earlier backups). No backups or import were performed by this help command.
- [x] Owner completed official **full** `hermes backup --keep 0` inside running `testhermes01`: Hermes reported **2,824 files** and the restore hint `hermes import hermes-backup-2026-11-19-232806.zip` (reported 2026-11-20). No import or runtime change; archive remains private in the sandbox.
- [x] Owner confirms official full Hermes ZIP was downloaded into a private `AIW-Nemo` host directory and all ZIP entries passed independent CRC/readability verification (`[OK] Official Hermes ZIP copied; CRC verified.`) on 2026-11-20. No import or other sandbox mutation.
- [x] Owner confirms full official Hermes ZIP encrypted with installed GnuPG AES-256, and the decrypted byte-for-byte equality test succeeded; encrypted file stored on another Windows drive outside WSL (2026-11-20). The password is kept privately. This is application-data preservation; **restore/import not tested** and physical disk independence not established. No parallel AIW backup engine.
- [x] Unexpected Windows/WSL reboot exposed a concrete Hermes restart failure: the stopped `testhermes01` sandbox's existing Podman `ExtraHosts` retained `169.254.2.2`, but a fresh disposable container resolved `169.254.1.2`; TCP to port 8080 succeeded only on the latter. Sandbox logs: `Policy fetch failed after 5 attempts`; exited 1, OOM=false. External Speedy inference host still resolved correctly and returned 401. Reproduction is recorded in Windows Issue #83 and `docs/restart-qualification.md`.
- [x] Added Linux-native `aiw network` IP/route/bridge/Podman host-alias inventory to existing status and selected Hermes menus, restricted one-time JSON snapshot and before/after comparison; **no container startup on normal status**. Optional `--probe` uses a disposable cached-image no-mount container only when explicitly requested. Offline CI checks both paths.
- [x] Added user-only, collision-protected `./install.sh register-cli` for `~/.local/bin/aiw`; Windows [PR #84](https://github.com/SomeSunlight/ai-workstation/pull/84) has since **merged** and the owner successfully used its project penguin on the laptop to open WSL and AIW after a full Windows reboot.
- [x] **Priority 1, bounded source-level recovery assessment:** the real ordinary `start` failed; inspected installed OpenShell 0.0.116's upstream sandbox CLI enum and found **no documented host-alias rebind** or guaranteed data-preserving in-place recovery command. `podman update` does not support rewriting persisted `HostConfig.ExtraHosts`. **Consciously stop** here without speculative repair; old `testhermes01` remains unchanged. A live in-place recovery has **not** succeeded. Revisit only when newer vendor versions expose supported correction or before a separately approved destructive migration.
- [x] **Priority 2, essential Linux operator acceptance:** the owner invoked `aiw` through the penguin Linux shell, selected a registered sandbox by number, inspected gateway/host-IP state and continued a Hermes session after Windows reboot. No additional WSL instance, supervisor or automatic service management was introduced. The separate Windows pinned handoff remains pending.
- [x] **Priority 3, independent new sandbox:** the owner created and used `testhermes03` through official onboarding and preserved the two older `Error` sandboxes. **Not done and not required for this PR:** Hermes ZIP import, rehabilitation or deletion of `testhermes01`/`testhermes02`.
- [x] **Priority 4, scoped reboot qualification:** sandbox, gateway and WSL termination/restart gates passed; the original full Windows restart exposed the missing Podman callback alias. A subsequent full Windows restart **passed** with explicit NVIDIA-equivalent host-IP repair *before* starting `testhermes03`; native Hermes conversation persisted. An automatic reboot-time vendor fix is still outstanding.
- [ ] **Primary product value** after basic agent access: [Linux Issue #2](https://github.com/SomeSunlight/ai-workstation-linux/issues/2) captures an actual local Strata/Hermes technical task, secure browser/HTML5 visual preview, and minimal trusted toolchain; prior offline Canvas harness worked, browser-based preview was unavailable (Chromium/Playwright download 403). Do not block it on full WSL/Windows reboot certification. See `docs/restart-qualification.md`.
- [x] Windows [PR #85](https://github.com/SomeSunlight/ai-workstation/pull/85) and PR #84 merged; pinned handoff completed.
- [x] Linux PR #7 and Windows PR #85 merged; independent pinned handoff completed.
- [ ] Owner-approved merges and retirement of the original monolithic Linux code.

## Post-Windows-restart operational UX — Issues #3 and #4

- [x] Capture four staged restart results: sandbox, gateway and WSL restarts passed; complete Windows reboot reproduced policy-fetch/host-IP failure.
- [x] Compare private read-only network snapshots: vendor Podman host aliases persisted at `169.254.2.2`; the loopback interface lost that address; gateway remained active.
- [x] Trace the exact pinned NVIDIA source: alias setup is part of effectful native-Podman host preparation but absent from the installed user-systemd gateway unit and normal existing-sandbox startup.
- [x] Save a sanitized, standalone evidence dossier in [Issue #3](https://github.com/SomeSunlight/ai-workstation-linux/issues/3), retaining uncertainty until a repaired Windows reboot succeeds.
- [x] Implement draft [Issue #4](https://github.com/SomeSunlight/ai-workstation-linux/issues/4) operator cockpit: multi-sandbox selection, conversation vs sandbox lifecycle, shared gateway status, fail-closed host-alias guard, consented NVIDIA-equivalent preparation and scoped Node warning suppression.
- [x] Owner's transparent smoke test returned `[OK] AIW cockpit` and exit code 0 after the hidden-input bug was corrected; source/CI validation has run successfully on the updated draft. The merge gate remains **final-head CI green**.
- [x] Owner live test (2026-11-21): new `testhermes03` sandbox, a persisted Hermes conversation, explicit sandbox stop, complete Windows reboot, missing host alias detected, approved sudo restoration, vendor start reached `Ready`, and the *same* Hermes session resumed. The log confirms a pre-restart agent answer; it does not independently show a newly generated post-restart answer.
- [x] Usability follow-up **accepted in live use (owner report, 2026-11-22)**: selecting `Continue most recent conversation` successfully resumes Hermes through the new menu. When the selected sandbox is `Stopped`, the code offers explicit consent to start it, reuses the preflight and verifies `Ready`. Smoke tests also cover approval/decline and unsafe phases; no silent startup.
- [ ] Separately approve and qualify NemoClaw v0.0.144 → v0.0.145 (or a re-verified newer release) upgrade. The Linux installer checks exact pins and is **not an in-place upgrade command**; review any vendor backup/cleanup impact on older Error-phase sandboxes. Do not silently change the pin.
- [ ] After live acceptance, prepare an NVIDIA **NemoClaw** (not OpenClaw) issue or PR and a narrow before/after regression test in a separate conversation.

## Squash-merge checklist — Draft PR #5

- [x] Vendor root-cause review and sanitized evidence captured in Issue #3.
- [x] Real `testhermes03` cold Windows-restart recovery and preserved Hermes conversation observed.
- [x] New menu/safety contracts covered by transparent offline smoke tests (including consent to start a Stopped sandbox).
- [x] Owner reports **successful live test of `Continue most recent conversation`** after the final UX improvement (2026-11-22); remaining operator acceptance gap closed.
- [x] Operator/README/restart instructions updated to distinguish old incident from successful manual recovery.
- [x] PR #5 **exact-head** CI green after documentation reconciliation (both Linux source/operator and Ansible-contract jobs; revalidate the very final commit in the PR checks).
- [x] Owner accepted PR #5 and squash-merged it into main (2026-11-22).
- [x] Windows pin handoff completed in merged PR #85.

## Explicit private inference host consent — Issue #8

- [x] Inspect current onboarding, operator menu and offline contracts.
- [x] Implement bounded per-user consent and onboarding-only environment.
- [x] Extend offline tests and operator documentation.
- [x] Owner UX correction: present the consent review directly in both interactive onboarding paths, with Enter to continue, edit and cancel; preserve unattended invocation semantics. Add regression tests.
- [x] Diagnose red offline cockpit test: Python buffered stdin consumed subsequent Bash menu selections; use bounded single-line reads on non-TTY streams, retaining ordinary terminal input.
- [x] Final exact-head CI green.
- [ ] Live consent review on next fresh onboarding/resume; no new sandbox solely for this test.
- [x] Owner squash-merged PR #9 (`bcf47e4`).


## Codex sandbox qualification — Issue #20

- [x] Read accepted Context and workflow; inspect repository baseline and upstream Codex support.
- [x] Document version-specific preflight and security boundary in [docs/codex-qualification.md](docs/codex-qualification.md). Exact sandbox image/policy and live commands remain pending host evidence.
- [ ] Owner: verify actual host versions, gateway and native subscription login in a separate sandbox.
- [ ] Owner: qualify native Git, tests, scoped push, persistence, isolation and unchanged Hermes.
- [ ] Only after live qualification: minimal optional AIW menu entry, offline tests and review.

No gateway upgrade, existing sandbox mutation, API-key fallback, or ContextCanon production changes under this block.


### Issue #20 continuation — owner decision 2026-12-14

- [x] Demonstrate ChatGPT subscription login, current Codex standalone update and successful GPT-6.3 Astra inference.
- [x] Demonstrate native clone, dependency downloads, tests and local commits with external isolation.
- [x] Document terminal lifecycle failure of both experimental sandboxes and recovery limitations in OpenShell 0.0.116.
- [ ] Verify current upstream compatible NemoClaw/OpenShell versions and official state-preserving upgrade route; proceed with owner-authorized upgrade only after safety preflight.
- [ ] Implement optional thin Codex operator integration using qualified mechanisms and offline regression tests.
- [ ] Requalify live authentication, native Git push, persistence, isolation and Hermes on target stack; owner handles interactive steps.
- [ ] Review exact-head CI and owner acceptance; no automatic merge.

The experimental phase is closed; full qualification is not complete. See docs/codex-qualification.md for evidence and residual risks. Earlier no-upgrade/menu-deferred constraints are superseded by the above explicit owner decision; preserve existing Hermes state and avoid destructive changes.


### Issue #20 — Greenfield Agent Configs Fast Track (2026-12-14)

**Fast Track status — IMPLEMENTED; owner practical acceptance pending.** Owner authorizes the complete coherent implementation without intermediate review. Supersedes earlier migration and experimental sandbox preservation requirements. Owner reports experimental distributions, sandboxes, shortcuts and Terminal profiles removed. Protect Ubuntu-24.04 and productive Windows AI Workstation.

- [x] Verify PR #21 head 6df7eb469622a74d16dc2dc9740c9b44a29c6d30 and accepted workflow; confirm documented Agent Configs v0.1.0 / OpenShell 0.1.10 pin and local rootless Podman 5+ option (https://docs.nvidia.com/nemoclaw/v1/prerequisites).
- [x] Verify release metadata: NemoClaw v0.1.0 commit `7b93b56dfe019213106c6a9d231055b8dec0a718`, OpenShell 0.1.10, Linux amd64/arm64 archive SHA-256 and official Codex/Hermes image digests; implement checked native bundle installer (no runtime verification yet).
- [x] Source-level architecture: Agent Configs v0.1.0 requires managed inference and its declared auth is API-key only; native Codex subscription/session path uses matching OpenShell package, official Codex base plus pinned standalone CLI and Git, explicitly isolated rootless gateway. No API-key fallback. Source implementation now committed; actual WSL lifecycle remains unqualified.
- [x] Public greenfield host/Codex/Hermes entrypoints, native Agent Configs plan/apply and terminal, independent Open WebUI preserved; documentation updated. Legacy source cleanup and focused CI follow.
- [x] Separate Windows source implementation and offline contracts in [PR #92](https://github.com/SomeSunlight/ai-workstation/pull/92), issue #91. Final pin and Windows CI tracked there.
- [x] Focused greenfield source/operator tests, real upstream artifact verification and policy lint, native Hermes configuration compile, actual Codex image build and offline container execution, Hermes image pull, ContextCanon check. All five jobs green on exact implementation head `67591d9abb7d37fa69770587e200085df7da6beb` ([CI 49327925806](https://github.com/SomeSunlight/ai-workstation-linux/actions/runs/49327925806)). Recheck CI on this documentation checkpoint.
- [ ] Owner practical acceptance on the fresh AIW-Linux WSL host: verify host/gateway/sandbox isolation before subscription login; Git HTTPS scoped push, dependency installation/tests, session/workspace persistence through sandbox/WSL/Windows restart; native Hermes apply/chat and independent Open WebUI; no ContextCanon I6.7 workload until acceptance.
  - CI 49327349404: actual pinned Hermes image pull succeeded; source/operator, ContextCanon and upstream artifacts green. Add native offline compile of the real Hermes desired state, annotate obsolete documentation, remove obsolete v0 runtime pin; requalify final head.
  - CI 49326821964 at exact head bbe63d9: actual Codex image build and offline container execution succeeded, including native Codex, Git, uv, Python and absence of host mounts. Source, upstream artifacts and ContextCanon green. Hermes registry probe failed before contacting registry because ROOT was unset; correct the probe.
  - CI 49325563798: source/operator, actual upstream bundle/package/policy, and ContextCanon green; official SDK Codex image pull unauthorized. Switch native CLI to the previously owner-tested official OpenShell Community base, retain SDK release reference for provenance, and explicitly test Hermes registry access.
  - CI 49325274644 verified actual OpenShell 0.1.10 package/hash, offline policy lint, Codex 0.177.4 package/hash and native CLI flags. CI failures were inherited runner XDG variables in temporary-HOME fixtures; correct fixture isolation, not product security checks.

Exit: implementation and automated qualification ready for owner practical acceptance; no automatic merge. Windows draft PR #92 initial full CI 49327226958 green; final Linux pin and Windows CI recorded in its own PR/PLAN. No live WSL resources were created by this connector development block. No migration, database patches, sandbox recovery, API-key fallback or ContextCanon workload changes.

Environment limitation: direct git ls-remote failed to resolve github.com; connector access works. Do not claim local checkout or executed runtime tests. All implementation commits were made via GitHub connector with guarded branch-head updates; CI is the execution evidence.


### Owner acceptance correction — sudo prompt (2026-12-15)

Owner reports WSL import and immutable checkout succeeded; host installation timed out waiting for sudo while package-update heartbeats were printed. No agent installation occurred.

- [x] Separate interactive sudo authentication from monitored host operations; prevent later hidden prompts even when cached credentials expire.
- [x] Add offline regression for authentication success, failure and expired credentials; update operator guide.
- [ ] Exact-head CI and owner retest; hand off immutable pin to Windows PR #92. No distro recreation or privilege-policy changes.


### Owner review — sandbox-first cockpit and functional parity (2026-12-15)

Owner confirms greenfield Windows/Linux host installation and UI launch succeeded after the sudo and WSL identity fixes. The flat command menu is rejected for daily use. Pause further owner agent testing until a coherent operator candidate. Scope within #20 / PR #21; #4, #15, #16/#17 and #18 are the actual baseline references. No migration, second registry, hidden lifecycle changes or automatic merge.

- [ ] Finish progress/prompt separation and verification at all interactive stage boundaries (initial Codex sudo, Hermes bundle/apply and two-second first-feedback correction implemented with focused foreground regression; CI and full cockpit audit pending); host/Codex sudo and Hermes vendor setup/apply; two-second first feedback for monitored noninteractive stages. Test success, failure, cancellation, cached/expired authorization and foreground vendor input.
- [ ] Inspect pinned native OpenShell/Agent Configs contracts and actual earlier cockpit. Design state discovery (absent vs unknown vs Ready/Stopped/Error), names, provider/model and backend scope; only expose actions whose prerequisites are verified. No unsupported session or lifecycle claims.
- [ ] Implement explicit user-named multiple Codex and Hermes sandboxes; preserve distinct gateway/workspace and upstream ownership; prove creating a second sandbox does not replace an existing one. Evaluate native multi-sandbox desired state vs independent deployments on a supported gateway; no implicit apply/replacement or custom registry.
- [ ] Restore accepted Hermes functional coverage where supported: numbered selection, new/continue/list/select conversations, explicit start/stop, shell, status/diagnostics, previous provider/model configuration including approved private Dispatcher, channel pairing and native backup guidance. Upstream Fabric terminal starts a new conversation and does not guarantee native resume; qualify native supported alternative, document/bring material parity blockers to owner instead of faking success. Verify data retention independently of session resume.
- [ ] Implement discoverable upload/download for selected sandbox (#15), files/directories, Linux source/destination paths, explicit overwrite consent, cancel, no extra mounts or bypass. Native OpenShell v0.1.10 conformance covers transfers and workspace restrictions; test round trips and no cross-sandbox routing.
- [ ] Restore Open WebUI menu access to install/start/open/stop/restart/status/logs/update and accepted update/backup/health checks. Preserve independent service and do not expose impossible operations.
- [ ] Focused mock/state/menu and vendor-native compilation tests; exact-head CI, owner practical acceptance of menu, named sandbox creation/isolation, transfers, persistence and prior functionality. Hand off one reviewed immutable Linux pin to Windows PR #92 with explicit clean checkout retest. No release/merge.

Upstream source evidence: [Agent Configs usage, multiple sandboxes and change path](https://github.com/NVIDIA/NemoClaw/blob/7b93b56dfe019213106c6a9d231055b8dec0a718/docs/build-deploy/usage.md), [Hermes terminal limits](https://github.com/NVIDIA/NemoClaw/blob/7b93b56dfe019213106c6a9d231055b8dec0a718/docs/agents-inference/interfaces.md), [retained data](https://github.com/NVIDIA/NemoClaw/blob/7b93b56dfe019213106c6a9d231055b8dec0a718/docs/build-deploy/state.md), [OpenShell file transfer contract](https://github.com/ai-openshell/openshell/blob/v0.1.10/tests/suites/conformance/src/file_transfer.rs). Existing prior implementation is on main: bin/aiw-operator-menu.sh, bin/aiw-nemo, docs/open-webui.md. Agent Configs supports up to 32 named sandboxes with Podman in one document; replacement/removal can lose files and conversation data, so a planned apply is not a start/recovery action.

### Sandbox-first implementation checkpoint — block A (2026-12-15)

- [x] Confirm exact prior head `6899619220079dae343b4c146ec4d26770c1b883`, successful PR CI, accepted workflow, previous cockpit and #4/#15/#16, ContextCanon PR #158 interaction contract.
- [x] Confirm native OpenShell v0.1.10 paginated JSON list (`sandboxes`, `next_page_token`, `name`, `phase`), native explicit-name lifecycle and transfer syntax from CLI and conformance source.
- [x] Qualify block A offline: numbered upstream inventory, explicit named Codex creation and phase gates, shared guided transfers, independent WebUI menu, ready Hermes shell/Fabric chat; see checkpoint B CI. Live acceptance remains open.
- [ ] Hermes parity architecture: the pinned upstream explicitly preserves the native home/session DB separately from conversation reattachment and does not provide a native reattach procedure. Fabric terminal opens a new conversation; restart can require explicit plan/apply of the agent runtime. Do not pretend OpenShell Ready means Fabric ready, or expose a false resume/stop/start workflow. Investigate native Hermes CLI + private Dispatcher credentials and runtime ownership or a supported upstream interface before named Hermes deployment/lifecycle and parity completion. No silent replacement, second registry or unsupported direct use of Fabric-owned credentials.
- [ ] Complete CCW-018 verification (including cancellation and noninteractive stdout), actual WSL acceptance, final exact-head CI and Windows immutable pin only after coherent candidate.

Block A is deliberately not an owner acceptance candidate; leave PR #21 draft and Windows PR #92 pin unchanged.

### Sandbox-first checkpoint B — Hermes configuration and architecture gate

- [x] Block A exact-head CI: all five jobs passed at `ed1b860e9b04b7b4fd85399f1940a50924e38b13` ([run 49566295878](https://github.com/SomeSunlight/ai-workstation-linux/actions/runs/49566295878)).
- [x] Existing Codex gateway verification instead of re-enabling the service during creation of another named sandbox; check absence before image build.
- [x] First named Hermes desired state and explicit approved HTTPS Dispatcher endpoint, using native provider credentials by environment reference; source tests and real offline native compile added. Live inference not verified.
- [ ] Native Hermes TUI session picker qualification: pinned Hermes v0.22.7 has `/sessions` and `/resume` in its renderer, invoking native session RPC. Fabric terminal attachment itself starts a new session and offers no resume selector. Verify same native session ID/history via the managed backend, then after stop/start and WSL restart. No second unmanaged runtime or credential extraction.
- [ ] Material architecture gate: Agent Configs v0.1.0 supports shared multi-sandbox YAML but apply always recomputes and reconciles the whole deployment; no saved-plan/create-only apply option documented. Separate native deployments constrain blast radius, but one managed gateway per deployment changes topology. A qualified shared external gateway is another possibility. Resolve safe ownership/lifecycle boundary before claiming non-destructive multiple Hermes creation and continuation. See docs/operator.md. No Windows pin update or owner acceptance yet.
- [ ] Exact-head CI for block B; remaining CCW-018 cancellation/TTY audit, provider/model/channel and backup coverage, actual transfers, session/persistence and reboot acceptance.

### Checkpoint C — fail closed at lifecycle and terminal boundaries

- [x] Restrict Hermes apply to a fresh native state directory until the multi-deployment lifecycle boundary is approved. Existing/interrupted native state is inspection-only; no recovery or implicit reconciliation. Initial apply includes a preview.
- [x] Fail closed on uncached sudo credentials without a TTY; keep journal and progress output on stderr, terminate the ticker's pending sleep, provide elapsed gateway startup feedback, test short/long/failure and unattended authorization paths.
- [ ] Full CCW-018 cancellation and real terminal qualification still required; no claim of complete cockpit or runtime acceptance. Record exact-head CI.

### Owner-approved deployment-first refinement (2026-12-15)

Supersedes the per-sandbox deployment proposal and the unresolved grouping decision above. Follow native NemoClaw Agent Configs: one deployment contains one or more named sandboxes, each with its selected harness and configured agent. Support multiple named deployments from the outset, including the simple single-sandbox case and project-specific groups. Do not constrain deployment-to-sandbox cardinality to 1:1.

- [x] Automatically initialize the first local deployment configuration (proposed name `default`) when entering NemoClaw + OpenShell with no deployments; no automatic gateway startup, sandbox creation, credential entry or apply. Qualify whether a zero-sandbox native document is valid; otherwise defer materializing native YAML until the first sandbox is configured. Read-only status remains read-only.
- [ ] Progressive disclosure: show only `Current Deployment: <name>` and the current deployment's numbered sandbox inventory in NemoClaw + OpenShell. A single `Switch / manage deployment` submenu exposes numbered deployment selection, create, switch and rename, using the sandbox interaction pattern. Retain the selected deployment between cockpit invocations (preference only, not a registry). Preserve stable deployment UUID and native state directory during rename; qualify native metadata.name changes before enabling rename. No recreation, state move, or hidden apply. Detect duplicate names and unknown/invalid state; no separate authoritative AIW registry.
- [ ] Keep native desired configuration and native state scoped to each deployment. Shared policy/provider definitions and sandbox-specific overrides are native features. Explicitly scope every action, transfer, session and inventory to the selected deployment and sandbox. No cross-deployment routing or credential leakage. Distinct deployments must have distinct UUIDs and state directories.
- [ ] Qualify shared external OpenShell gateway with independent native workspaces; use native ownership and explicit gateway/port/network configuration. Do not assume it works, or silently introduce an additional gateway. Preserve existing non-destructive lifecycle gates: preview and explicit consent, no automatic replacement, reconciliation or deletion; prove that adding another sandbox does not replace existing ones, and that switching/renaming does not change resources. Consider retained native storage for persistent agent files and session history.
- [x] Use terminology consistently: gateway = infrastructure; deployment = management unit; sandbox = isolation boundary; harness = agent framework/runtime (Hermes, Codex, future Goose); agent = configured instance; session = conversation/work sequence. Pinned native Codex subscription support remains direct OpenShell, not a qualified Agent Configs harness. Keep it in a separate OpenShell + Codex operator area, without deployment selection, fabricated membership, loss of subscription login or parallel orchestration/registry. No requirement to integrate Codex into Agent Configs in this scope.
- [ ] Top-level operator areas: `OpenShell + Codex`, `Open WebUI`, `NemoClaw + OpenShell`; retain independent host/diagnostic access. Deployments are exclusively a NemoClaw concern; do not show all deployments or their sandboxes simultaneously. Use the same numbered sandbox UX in both agent areas while keeping their real backends and lifecycle separate. Keep Open WebUI and host operations outside deployment selection. Preserve all earlier acceptance gates and functional parity requirements, including Hermes native session continuity, CCW-018 progress, transfers, tests and final Windows pin.

Sources: [native deployment state and UUID](https://github.com/NVIDIA/NemoClaw/blob/7b93b56dfe019213106c6a9d231055b8dec0a718/docs/build-deploy/state.md), [native policy references](https://github.com/NVIDIA/NemoClaw/blob/7b93b56dfe019213106c6a9d231055b8dec0a718/docs/security/sandbox-network.md), [multi-sandbox example](https://github.com/NVIDIA/NemoClaw/blob/7b93b56dfe019213106c6a9d231055b8dec0a718/examples/features/multiple-sandboxes.yaml). This is a design checkpoint, not implemented or runtime-qualified. Block C exact-head CI passed all five jobs ([49567657198](https://github.com/SomeSunlight/ai-workstation-linux/actions/runs/49567657198)).


### Checkpoint D — local native deployment authoring and cockpit separation

Fast Track was active at this checkpoint
Scope: owner-approved complete sandbox-first cockpit (#20); no intermediate owner review.
Exit: coherent qualified candidate with exact-head CI and Windows pin handoff.

- [x] Implement private local deployment selection and first default draft, numbered create/switch and safe pre-apply rename; preserve native metadata UUID and avoid a second registry. The pinned native schema requires at least one sandbox and selected inference provider; draft documents must never be passed to the vendor CLI.
- [x] Route Hermes configuration and actions to the selected native deployment, fail closed on unknown identity and prohibit a second managed gateway/apply until external gateway isolation is qualified. Keep Codex and WebUI independent.
- [x] Regression-test local authoring, selection, rename, UUID-scoped invocation and multi-sandbox compilation; exact-head CI passed all five jobs at `2521920a1f121e866ccd8a24a4fad4ef42cb462d` ([49587726073](https://github.com/SomeSunlight/ai-workstation-linux/actions/runs/49587726073)). Cancellation and real TTY qualification remain open.

Implementation checkpoint `037422a4d13fad91c0e73683fe7f7cabbca80c27`: local draft documents in UUID directories, native metadata, first default initialization, create/switch/pre-apply rename, three independent menus and explicit backend selection. Follow-up adds host guard before local mutation, pinned UUID, native state checks and authoring lock across apply, multi-sandbox/credential-conflict regressions and actual upstream multi-document compile in CI. Not runtime-qualified; keep shared gateway, live reconciliation, applied-state rename and session lifecycle gates closed.

### Checkpoint E — operator feedback and remaining upstream safety qualification

- [x] Keep the deployment authoring lock nonblocking, give explicit progress for read-only probes and preserve cancellation/structured output. Restore meaningful read-only host verification and show numbered configured sandbox entries with nonsecret provider/model status. Offline source tests passed; real TTY qualification remains open.
- [ ] Verify exact pinned upstream external gateway mTLS, independent UUID-derived workspaces, retention and whole-deployment apply safety. No enablement merely on schema validation or offline compile.
- [ ] Qualify Hermes native session/history, lifecycle, Dispatcher and channel parity against accepted #4/#10 functionality, without copying credentials or launching an unmanaged second runtime. Existing WebUI functions must remain reachable.
- [ ] Exact-head CI, actual owner WSL acceptance instructions and Windows pin only when the complete candidate is ready.


### Material upstream gate — native ownership, non-destructive apply and session continuity

- [x] Implement checkpoint E operator feedback, numbered configured sandbox entries, configured provider/model labels, read-only host diagnostics, cancellation and structured-output regression tests. [Run 49588431882](https://github.com/SomeSunlight/ai-workstation-linux/actions/runs/49588431882) at `b4a3767c4399502776845b2a975cf7f2ad5885a5`: passed upstream-artifacts, codex-image, context-contract, source-and-operator, hermes-image; pending none; non-success completed none at checkpoint.
- [ ] Qualify actual shared mTLS gateway with two UUID-derived native workspaces and scope/credential isolation. The pinned native schema and `nemoclaw osh` support this architecture, but the implementation still deliberately refuses a second applied deployment.
- [ ] Establish a native create-only/no-replacement guarantee for adding to an existing deployment. The CLI recomputes the whole-deployment plan during apply; its SDK explicitly permits sandbox replacement (including replacement of an exited sandbox). A separate successful preview is not an atomic constraint on that later apply. Do not implement a private state/plan mutation, use an exported OpenTofu project as a second controller, or turn a confirmation into permission for unrelated sandbox loss.
- [ ] Resolve native Hermes session continuity. The pinned retention documentation explicitly distinguishes keeping the session database from resuming an agent conversation: a new Hermes runtime opens a new session; older sessions remain discoverable. The Fabric adapter has SDK SessionRef support, but no qualified NemoClaw operator path to reattach the same native conversation after a runtime restart has been established. Retain the managed terminal and its own session commands; do not promise resume or run an unmanaged second process.
- [ ] Verify applied-state rename, native stop/start, actual transfer/persistence/Dispatcher/channel parity, full TTY behavior and target WSL acceptance before final pin handoff.

Evidence: [native CLI contract](https://github.com/NVIDIA/NemoClaw/blob/7b93b56dfe019213106c6a9d231055b8dec0a718/docs/reference/cli.md), [SDK plan replacement checks](https://github.com/NVIDIA/NemoClaw/blob/7b93b56dfe019213106c6a9d231055b8dec0a718/crates/nemoclaw-sdk/src/deployment/plan.rs), [Hermes retention and conversation behavior](https://github.com/NVIDIA/NemoClaw/blob/7b93b56dfe019213106c6a9d231055b8dec0a718/docs/build-deploy/state.md), [Fabric adapter](https://github.com/NVIDIA/NeMo-Fabric/blob/1b200fa125a43168538a234be079c8510d75ccfb/adapters/python/hermes/src/nemo_fabric_adapters/hermes/adapter.py).

The earlier Fast Track stopped at a material safety/functional boundary. No new release, merge, migration, database patch, destructive recovery or Windows PR #92 pin change. The owner-approved deployment architecture is retained, not reopened merely because these capabilities need a safe upstream operation. Next work: qualify native external gateway and safe add/rename/lifecycle, or identify an upstream-supported alternative that satisfies the same guarantees; explicitly review any material change to accepted requirements. Do not ask the owner to accept this partial checkpoint as the finished product.


### Checkpoint F — final safety and cancellation corrections (#20)

Fast Track was active for the previously approved scope. Prior exact head `8568cb98507001a8e1f990cfa652f5a8298fa48b`: [all five jobs green](https://github.com/SomeSunlight/ai-workstation-linux/actions/runs/49589033295).

- [x] Isolate fresh native planning from the authoritative deployment state. The pinned SDK saves intent on the first plan even without runtime changes. A cancelled/failed preview must not block a future first apply or permit recovery of an actual interrupted apply. Keep preview artifacts private, uniquely owned and disposable; never reuse or clean authoritative state.
- [x] Verify actual operator cancellation with a PTY and mocked vendor commands, including repeated preview, decline, failure, approved first apply and existing-state refusal. Restore explicit non-mutating deployment inspection and prevent progress/terminal regressions. [All five CI jobs green](https://github.com/SomeSunlight/ai-workstation-linux/actions/runs/49674241450) at `78abdcaeb66959c7b5e087c4fc9d5c7814739718`; follow-up adds a real process-group interrupt at the confirmation, an interrupted/native apply failure case, and a non-truncating authoring lock. Full native WSL TTY remains open.
- [x] Verify current upstream release availability and pinned native workspace/retention contracts; separate actual owner/runtime checks from offline evidence. Keep the approved safety gates closed when native support is missing. No Windows pin before complete candidate.

Implementation: separate native preview scratch and explicit first-apply confirmation, numbered read-only plan action, explicit WebUI start-and-open wording, PTY fixture covering repeat/decline/failure/approval/blocked existing native state, symlink-safe scratch cleanup. CI pending on this implementation head.

Release check: as of 2026-12-16 the latest published stable NemoClaw release is still v0.1.0, which pins OpenShell v0.1.10. OpenShell v0.1.12 is newer but is not a qualified replacement for the bundle's gateway. The current NemoClaw CLI reference still does not expose a supported create-only/no-replacement apply. No pin change.

Additional native compiler qualification: use the verified released CLI to compile two different UUIDs with the same sandbox name and one external mTLS Podman endpoint, and a third document with the first UUID but renamed metadata. Verify generated workspace derivation, TLS references, sandbox identity, and absence of managed gateway resources. This tests the native contract only; it cannot establish runtime access/credential isolation, safe applied-state rename, or a no-replacement apply. Those remain material gates. The released compiler qualification and the six-case PTY preview contract passed in CI.

Exact implementation head `8b6c931cd19144b82c3b3d32f27a562da638fe25`: [CI run 49674869381](https://github.com/SomeSunlight/ai-workstation-linux/actions/runs/49674869381), successful jobs: upstream-artifacts, context-contract, codex-image, source-and-operator, hermes-image; pending at this checkpoint: none. Earlier implementation head `78abdcaeb66959c7b5e087c4fc9d5c7814739718` passed all five jobs.

Fast Track status — PAUSED at the material upstream/runtime gate; full scope is not accepted or completed. The source/interaction corrections are complete, including declined/interrupt/failure separation, preservation of failed apply state, and actual released compiler evidence for external mTLS and UID-derived workspaces. No alternate gateway implementation or unsafe reconciliation has been enabled. In particular, a shared external gateway still needs actual native provisioning/ownership/credential isolation tests, and native whole-deployment apply cannot be called a guaranteed non-destructive add. The upstream retention guide explicitly distinguishes retained Hermes data from reattachment after a runtime restart. Native terminal session commands remain a candidate for live acceptance, not proof of parity.

Next implementation boundary: resolve supported non-destructive native lifecycle/add and same-session continuity before enabling those operations, and qualify external mTLS gateway, applied-state rename and actual target runtime. Do not convert this checkpoint to an owner acceptance candidate or update Windows PR #92 until those requirements are met. Existing Windows head `5deb8cd7605d4c28f6de4d99e336bda4f968b538` and its Linux pin remain unchanged. No release, merge, migration, database patch, or destructive recovery.


### Owner runtime retest — Codex gateway startup race (2026-12-16, #20)

Owner logs: certificates created 09:11:42.366 UTC, gateway listener bound 09:11:42.777 UTC; original immediate post-registration list failed with transport error. Later native list succeeded (empty), rootless Podman and mTLS healthy. No sandbox had been created. Scope: bounded authenticated readiness before registration receipt and image/sandbox work, without restarting or deleting existing resources.

- [x] Diagnose reported startup timing and successful later native probe.
- [x] Correct initial readiness wait with explicit progress, finite timeout and actionable failure, preserving retry and ownership checks.
- [x] Focused local mocked registration/readiness test: delayed readiness, already reachable retry, permanent failure and exited service. Bash syntax check passed.
- [ ] Exact-head CI and owner retest on WSL. No Windows pin change.

## 2026-12-16 — Final external development readiness (#20 / PR #21)

Fast Track was active at this checkpoint. Owner approved the complete development batch.
Exit at CI-qualified handoff for live WSL acceptance or a material blocker.
Keep the separate Hermes runtime gates above open. No Windows pin, merge or release.

- [x] Confirm base b070dad CI 49762509998 and owner-reported Astra device login/inference.
- [x] Verify native commands and provision an isolated checksum-pinned gh fallback before both mandatory attestations.
- [x] Initialize private Codex home, guide device login, expose dashboard, logs and effective policy.
- [x] Add sandbox-local repositories, scoped credentials, safe update and conversation selection.
- [x] Qualify development tools, explicit networks, diagnostics and opt-in tests/write gate.
- [x] Run regression CI and document the handoff.
- [ ] Live WSL acceptance including persistence, isolation, scoped push and CI visibility.

Checkpoint efb2abd: all five jobs green (49773751698). Legacy gh simulation
used pinned 2.83.2 to verify the actual checksums file and bundle. CLI help
confirmed term, logs --tail, policy get, sandbox exec --no-tty. Development
image dev1 and opt-in npm policy require fresh creation, never replace an
existing sandbox. Repository operations run inside the chosen sandbox only.

598e671 CI 49774252781 passed all five jobs, including native lint of both
policies and offline execution of Node, npm, Python 3.12, uv and Codex.
Runtime network, credentials and actual projects still need the live gate.

Fast Track status — CLOSED for this external implementation batch.
CI [49774670776](https://github.com/SomeSunlight/ai-workstation-linux/actions/runs/49774670776)
passed all five jobs at 9312e01, including the simulated incompatible gh,
real unauthenticated GitHub public bundle verification, real temporary Git
worktrees, cache scoping and policy delta. Final image wrapper smoke and
exact-head CI evidence belong in PR #21. See the
[live checklist](docs/codex-qualification.md#live-acceptance-checklist).
Owner-reported Astra inference predates dev1. The WSL, scoped push,
persistence, network enforcement and independent Hermes runtime gates
remain open. No actual project credential, sandbox or Windows pin changed.

### Image first-invocation follow-up (#20)

- [x] Inspect green 622fbcb run 49775066474. The session wrapper passed,
  but two direct image version checks still warned about missing CODEX_HOME.
- [x] Initialize the image home as sandbox user before the build version check.
  Reject alias warnings on direct execution and with a fresh empty home mount
  through the real session wrapper. Record final CI on #21.

### 2026-12-16 — Priority 1 correction block (#20 / PR #21)

Fast Track was active through the first tested local commit. Stop for separate
push authorization. Owner handoffs [architecture](https://github.com/SomeSunlight/ai-workstation-linux/pull/21#issuecomment-7772146916)
and [navigation](https://github.com/SomeSunlight/ai-workstation-linux/pull/21#issuecomment-7772302962)
supersede project test discovery. Owner confirmed session recall after sandbox restart.

- [x] Implement numbered state-aware navigation, project shell and Git routing, preserving workspace sessions and independent gateways.
- [x] Isolate the cache lifetime in a dedicated sandbox exec and check retrieval from another exec. Original live failure cause unproven.
- [x] Isolate WSL identity in the offline menu fixture. Preserve production guards.
- [x] Document and test navigation and credential boundaries offline.
- [x] After separate authorization verify live authentication, ordinary branch push, remote SHA and CI.
- [x] Deliver disposable fixtures, protected paths and separate diagnostics. Independent Hermes runtime gates remain open above.

Offline results — 13 cockpit, 11 development, 5 Agent Configs and 10 WebUI
tests passed, plus Linux and bundle smoke and ShellCheck warning checks.
Git accepted a synthetic credential in one process and returned it only
for the selected path in another. Logout removed access. The ordinary
cache also survived two local command calls, so these results do not
identify why the owner's OpenShell cache disappeared. Five Hermes preview
cases could not allocate a PTY in this sandbox. One passed.

Fast Track was paused at the local commit boundary. No authenticated write
or live OpenShell transport tested. Next verify the dedicated cache exec
on the target, check repository access and show the local SHA, summary
and refs/heads/issue/20-codex-qualification before a separately authorized
fast-forward push. No disposable branch probe for this milestone.

### 2026-12-16 — Authenticated continuation (#20 / PR #21)

Fast Track was active through correction batch CI and live handoff or material
runtime blocker. Ordinary fast-forward pushes to the existing development
branch and draft updates authorized. Owner alone merges and releases.
No policy, Windows, main or permission changes.

- [x] Retrieve the sandbox cache entry in another exec, verify GitHub identity,
  configure only local noreply author, push unchanged 885607e and verify
  remote ref and PR head. Owner used the sandbox checkout with the old host.
- [x] Both 885607e source-and-operator jobs passed (49829862900 and 49829879675). Local os.openpty raises EACCES before the harness starts. Preserve the CI PTY gate.
- [x] Implement and exercise disposable offline Git, Python/uv and Node/npm
  fixtures with protected executables and explicit toolchain selection.
- [x] Separate host exposure, denial, positive network and optional GitHub
  checks with safe status reporting, tests and operator instructions.
- [x] Verify implementation branch and push CI, update draft and record live boundaries.

Image scope — dev1 retained sandbox ownership of the copied Python tree
and archive IDs for Node. Keep the existing policy read-only boundary.
Use a fresh dev2 build tag for root-owned tools and test the actual offline
fixtures in image CI. No mutation of existing images or sandboxes.

885607e push CI 49829862900 passed all five jobs. PR CI 49829879675
failed upstream-artifacts only (exit 22, exact cause unavailable from
sandbox). Draft comment 7775661312 records evidence. All three local
fixtures passed directly in dev1, plus 12 development and 13 cockpit
tests. New image build and ownership checks run in CI.

Diagnostics scope — keep offline, allowlisted network, negative egress
and optional authenticated checks independently selectable. Include jq
in the new dev2 image, with no operator dependency on it. Never request
or grant a policy exception for a probe.

a19f4ae push 49830442055 and PR 49830459811 passed all five jobs,
including dev2 ownership and offline image fixtures. Local diagnostics
passed host visibility, GitHub HTTPS, authenticated Git, REST, Issues,
Pull requests, Actions, protected Python wheel verification and uv dry
resolution. Python now checks a concrete hashed wheel because the file
host root returns 404. uv uses a temporary venv because the base interpreter
is externally managed. Negative probe BLOCKED (curl 7, HTTP/CONNECT 000).
Do not infer a denial without gateway evidence. No npm network probe
without the selected policy. 46 local Python tests plus Linux and bundle
smoke passed. PTY coverage remains mandatory in CI.

### CI follow-up — #20 anonymous attestation HTTP 403

- [x] Investigate repeated exit 22. GitHub job logs 153534690502 and
  153539248105 show HTTP 403 during anonymous Sigstore bundle retrieval
  after the archive checksum passed. Rate limit cause remains unconfirmed.
- [x] Preserve public-first verification and retry only the affected
  attestation read once in CI with its existing workflow token. No new
  permissions, host credential changes, missing-bundle success or signature
  bypass. Test anonymous success, 403, other errors and failed retry.

767ec14 verified on the remote and draft. All five push jobs passed
(49831143897). PR run 49831169055 repeated the anonymous HTTP 403.
The bounded fallback keeps the existing CI credential out of ordinary
subprocesses and supplies it only to the pinned gh API read. Local
transport mocks, bundle smoke, 17 development tests and ShellCheck passed.

Fast Track CLOSED for the approved source corrections at live handoff.
Record the exact resulting CI runs on PR #21. Keep it open. Target
operator retest requires the new host checkout. Do not recreate the
owner's sandbox. Check integrated login across exec calls, full policy,
gateway attribution, isolation, WSL reboot and opted-in npm on the
appropriate target. Retain independent native Hermes safety gates.

### #20 / PR #21 — Owner UX refinement after e339f67

Fast Track was active through tested pushes and draft CI handoff. Owner accepted
the navigation hierarchy and project menu on the updated host. Preserve
those and all sandbox, project, policy and release boundaries.

- [x] Keep every action in its current menu until explicit 0 or invalidation.
  Refresh changed state and test success, failure and cancellation paths.
- [x] Inspect pinned native evidence for policy and denial attribution.
- [x] Add project-independent complete and individual checks, tool inventory,
  concise results, details and selective retries with deterministic tests.
- [x] Document observations, push branch, update the draft and monitor CI.

Navigation checkpoint — 19 cockpit tests passed locally. Explicit 0
returns one level. Cancellation, failure and invalid choices stay in
place. Branch changes refresh the label and a stopped sandbox leaves
its Ready actions. Hermes deployment management retains the selection.

Pinned OpenShell 0.1.10 findings (152c59d3178039e3fbb4a5595f9fff7216a6be92)
- [x] Confirm effective sandbox policy JSON and sandbox-scoped supervisor
  log transport. Match only native OCSF transparent TCP policy denials
  with the exact probe process, destination and lifetime. No raw logs in
  results. Missing PID, time, identity or policy context stays inconclusive.

### CI repair in the UX batch (#20)

Both bbfae2a runs passed source/operator, context, upstream and Hermes.
Ubuntu returned 404 for Python 3.12 packages at 3.12.3-1ubuntu0.19
in jobs 153576329044 and 153576271854. The failure preceded image tests.
- [x] Refresh signed APT indexes without stale HTTP cache and retry
  acquisition once before installation. Preserve dependencies and fail
  closed if the archive remains incomplete.

CI repair verified at 6ebbe1b. Push 49842043553 and PR 49842056369
both passed all five jobs. Local acquisition simulations covered success,
retry and persistent failure.

### Combined development checks and live handoff

- [x] Verify the empty-workspace path with real offline checks, HTTPS,
  PyPI and host visibility, a simulated base policy and no gateway logs.
  Six passed, npm was skipped and curl exit 7 remained BLOCKED. The
  temporary workspace stayed empty. 58 Python tests and Linux and bundle
  smoke passed locally. ShellCheck warning checks passed.
- [x] Document the menu, CLI, retry scope, pinned log contract and acceptance
  boundaries. The updated sandbox detail query supplies both identity and
  effective policy. Correlation is limited to a positive, time-bounded
  supervisor denial for the actual curl PID with stable sandbox identity.
- [ ] Live WSL retest on the new host checkout with zero repositories,
  effective npm and base profiles where available, and real gateway logs.
  The owner accepted the prior hierarchy, not the new evidence path.

Fast Track CLOSED for source work at the tested handoff. Record both
exact-head CI results on PR #21 after pushing. Preserve the unresolved
isolation, restart and independent Hermes runtime acceptance boundaries.

### Ubuntu mirror follow-up and UX verification

fc58ea0 PR 49842768020 passed all jobs, including the combined probe
in the empty image. In push 49842749290, job 153580475308 still received
404 for identical Python 3.12 packages twice from one security mirror.
The PR runner downloaded that same version. A fresh index alone cannot
address an inconsistent pool.
- [x] Offer the existing Ubuntu archive as an alternate source for the
  same signed security suite during image acquisition. Keep the original
  security source, trust roots, package list and runtime policy.

Verified the acquisition-time URI transformation and restoration on
security, archive and ports source fixtures. The older OpenShell/Agent
Configs design checklist remains separate and open. Final exact-head
evidence belongs on PR #21. No additional WSL acceptance inferred.

### #20 / PR #21 — GitHub authentication and daily use

Owner live evidence on AIW-Linux after 88b0fba — complete development
preflight passed with **8 passed, 0 blocked, 0 failed**. This establishes
the combined preflight on that target. Other restart and Hermes gates
remain independent.

Fast Track was active through verified branch pushes and CI handoff. Preserve
the accepted hierarchy, repository isolation and existing permissions.

- [x] Record the live result on the draft.
- [x] Centralize the sandbox-only lifetime preference (1h, default 8h,
  24h), keep the daemon independent of menu lifetime and verify retrieval,
  renewal, loss, clearing and path isolation.
- [x] Add local scope-aware status, advanced administration, simple sign-in,
  safe continuation and sanitized diagnostics. Preserve anonymous operations.
- [x] Run regression checks, document behavior, update the draft and verify CI.

Lifetime checkpoint — one non-secret sandbox home preference controls
new credential stores and new shell/Codex launches. A change never
rewrites a running entry or a project's Git config. 22 development tests
passed, including a detached launcher with mocked OpenShell transport,
independent Git processes, renewal and explicit clearing. The existing
live entry was retrievable from a later operator session. Live verification
of the new launcher still requires the updated host checkout.

### Image CI follow-up during authentication work

34d601d PR run 49848169189 passed. Push job 153599690990 first rejected
an inconsistent signed index, then failed on HTTP 404 for all five
Python 3.12 security packages. Listing both origins together did not
force APT to rotate after failure.
- [x] Force the existing alternate source on bounded acquisition retry,
  retaining the same security suite and signature checks. Keep runtime
  configuration and sandbox policy unchanged.

Both workflows passed at 1ae3070 (push 49848816465, PR 49848833329).
The authentication UI now uses local cache lookups and offers one
confirmed continuation only when safe. Local suites passed 25 development
and 25 cockpit tests, including real short expiry in a private test
cache, scope, renewal, cancellation and refusal to replay submitted writes.

Fast Track CLOSED for GitHub authentication source work. At eab011c
all five jobs passed on both push 49902535874 and PR 49902552097.
Source and operator CI ran 71 Python tests including the PTY suite.
Local Linux and bundle smoke, agent configuration and Open WebUI tests,
ShellCheck and whitespace checks also passed. PR #21 carries the live
preflight acceptance and the separate authentication evidence.

The existing live entry supported independent retrieval and ordinary
branch pushes. The detached launcher test substitutes the OpenShell
transport and uses synthetic credentials. Live menu exit and re-entry
with the updated WSL host remain to be checked as described in
[Codex qualification](docs/codex-qualification.md). No elapsed eight-
or 24-hour session was claimed. Owner retains merge and release control.

</details>
