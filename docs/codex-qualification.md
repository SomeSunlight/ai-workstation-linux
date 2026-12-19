# Codex qualification — Issue #20

## Implementation baseline and observed results

The owner squash-merged PR #21 as [`cc53d0e`](https://github.com/SomeSunlight/ai-workstation-linux/commit/cc53d0e01ab56e02df284facbf6a8384f37c3826) on 2026-12-16. Use the
[current operator procedure](operator.md#development-in-a-named-codex-sandbox).

| Evidence | Scope |
| --- | --- |
| Owner on AIW-Linux | Device login and interactive inference in the earlier codex-test-a sandbox, repository session recall across stop/start and accepted cockpit navigation. Preserve existing sandboxes. |
| Owner at 88b0fba | Complete development preflight passed with 8 passed, 0 blocked and 0 failed. The earlier curl exit 7 and HTTP 000 alone remain inconclusive. |
| Owner at `12e00fe` ([#25](https://github.com/SomeSunlight/ai-workstation-linux/pull/25)) | After the host update, the owner returned to the existing Codex session through the normal AIW cockpit on AIW-Linux. |
| Project sign-in ([#28](https://github.com/SomeSunlight/ai-workstation-linux/pull/28)) | The owner accepted the workflow. A read-only check at `118ab7f` distinguished two repositories with different cache states. Automated tests cover all three conversation choices, including retry, cancellation and local continuation. |
| Development branch | Separate execs retrieved a live credential. Ordinary pushes, repository reads, PR maintenance and Actions checks worked with the existing launcher. |
| Automated verification | Push and PR CI passed at `eeb51c7`. All five jobs also passed on the identical tree at `cc53d0e`. Tests include real Git processes with synthetic credentials and simulated OpenShell transport, accelerated expiry, policy fixtures, image checks and terminal interaction. |

The live observations cover specific sessions. Credential lifecycle and fresh
image checks remain separate. CI cannot establish host isolation, live
gateway enforcement, token lifetime over a working day or restart durability.

### Outstanding live acceptance

Track [Codex qualification](https://github.com/SomeSunlight/ai-workstation-linux/issues/20#issuecomment-7786933095)
and [Hermes deployment safety](https://github.com/SomeSunlight/ai-workstation-linux/issues/22)
separately. Record versions and redacted results for each scenario.

- [ ] Test GitHub credential renewal, explicit clearing, cache loss, repository
  boundaries and the selected duration across menu exits and independent
  OpenShell sessions. See the procedure below.
- [ ] Check real transfer routing and overwrite consent (#15), progress and
  cancellation on the target terminal (#18) and independent Open WebUI.
- [ ] As the normal operator in AIW-Linux, create one new named sandbox on
  demand. Confirm the gateway readiness retry, private home without first-use
  warnings and the correct policy. Inspect dashboard, live logs and denial
  for example.com, host paths, sockets, forwarded secrets and another
  sandbox's nonsecret canary. Never approve an unrelated rule.
- [ ] Complete the native device login, verify subscription and Astra, then
  add an approved repository. Confirm Git and REST access, Git author, clone,
  status, clean fast-forward, blocked dirty update and locked project tests.
  Record tool versions, denied endpoints and redacted preflight results.
  Check real uv traffic, the optional npm profile if applicable and any
  project-specific Dulwich or Ansible cgroup requirements separately.
- [ ] Confirm repository-specific chat and resume with two related checkouts.
  Verify working files, uncommitted canary, HEAD, session and login after
  reconnect, supported stop/start and WSL restart. A volatile Git credential
  may require renewal. Verify a separate tool sandbox cannot access these.
- [ ] Only with separate owner permission on a disposable project, perform
  the create-only test push and verify the branch's actual CI result.
  Revoke write access. Do not merge, release or delete automatically.
- [ ] Retry the actual host bundle installation. Confirm both attestations
  and verify Codex continues to work. Preserve independent Hermes, Dispatcher
  and Open WebUI gates in PLAN. No live Hermes parity claim.

## Current preflight evidence and launcher test — OpenShell 0.1.10

The owner accepted the cockpit hierarchy and reported **8 passed, 0
blocked, 0 failed** for the complete development preflight on AIW-Linux
at 88b0fba. The earlier curl 7 with HTTP and CONNECT 000 remains
inconclusive on its own. The successful run does not establish results
for other sandbox profiles or lifecycle changes.

To qualify the updated authentication launcher on the host, sign in
through the hidden prompt, exit the cockpit, reopen it and check the
sandbox and project indicators. Verify access in a new session. Check
that an unrelated repository has no cached sign-in. Use a disposable
sandbox to test explicit clearing and renewal without interrupting work.
Keep tokens out of all evidence.

The pinned [sandbox detail and log formatter](https://github.com/ai-openshell/openshell/blob/v0.1.10/crates/openshell-cli/src/run.rs)
provide effective policy, identity and timestamped sandbox log text.
The [supervisor log transport](https://github.com/ai-openshell/openshell/blob/v0.1.10/crates/openshell-supervisor-process/src/log_push.rs)
is best-effort. The [transparent TCP denial event](https://github.com/ai-openshell/openshell/blob/v0.1.10/crates/openshell-supervisor-network/src/proxy.rs)
may lack a process identity. Only a positive match of the documented
shorthand qualifies. Missing, truncated, differently formatted or
ambiguous evidence must leave the result BLOCKED. CI uses deterministic
events and does not establish live WSL correlation.

## Historical experiment (superseded)

The following record covers the former NemoClaw v0.0.145 and OpenShell
0.0.116 experiment. Its instructions, permissions and pending items have
expired. Use the current checklist above for live qualification.

<details>
<summary>Archived procedures and owner observations</summary>

## 1. Read-only host preflight

In the existing Ubuntu/WSL instance, as the normal operator:

```sh
aiw gateway status
podman --version
nemohermes --version
openshell --version
openshell gateway --help
openshell sandbox create --help
openshell sandbox list
nemohermes list --json
```

Report versions, gateway readiness, sandbox names/phases and create help,
redacting private addresses or identifiers as needed. Do not dump environment,
provider credentials, auth files or unfiltered debug logs. Do not start a new
gateway or upgrade/rebuild existing sandboxes. If gateway readiness fails, use
the existing documented operator recovery process only with owner consent.

## 2. Authentication design and blocker

[OpenAI authentication](https://developers.openai.com/codex/auth) supports
native Codex CLI subscription sign-in separately from API-key billing.
[OpenShell 0.0.116 supported agents](https://docs.nvidia.com/openshell/v0.0.116/about/supported-agents)
documents a preinstalled Codex binary but no default policy coverage and
describes API-key authentication. The [upstream browser-login issue #440](https://github.com/ai-openshell/openshell/issues/440)
identifies callback and egress constraints. [Upstream #2740](https://github.com/ai-openshell/openshell/issues/2740)
addresses a distinct gateway-owned OAuth lifecycle. Do not infer that a feature
on upstream main is shipped in the installed release.

Prefer native CLI sign-in in a dedicated sandbox, using the official device
login option if the installed Codex supports it. This avoids browser callback
forwarding and any copying of a host OAuth grant. The sandbox owns its own
login, and OAuth material may be accessible to processes inside it: this is
a residual risk, not gateway-protected credential storage. Owner must accept
that boundary before signing in. Do not use an undocumented token exchange,
copy auth.json, attach an existing inference provider, or fall back to API keys.

After preflight confirms the actual gateway, inspect the matching release's
base image, policy and native sandbox CLI. Select an immutable trusted image
with Codex and Git; confirm separate persistent workspace, no host mounts,
no provider auto-discovery and a restrictive sandbox-specific policy before
creating a new sandbox named aiw-codex-qual. Do not launch an unreviewed
default policy or overwrite an existing sandbox with that name.
Allow only required HTTPS destinations for actual Codex executable paths
(auth.openai.com, chatgpt.com and any additional officially required endpoints
after review). Keep TLS verification enabled. Verify denial of unrelated
destinations before login. Exact image, executable paths and policy depend
on the installed release and are not yet verified.

Inside the newly qualified sandbox, inspect:

```sh
codex --version
codex login --help
codex login status
git --version
```

If supported, use `codex login --device-auth` interactively; the owner enables
device login in account security settings if required, and completes login
in their browser. Never share the device code or login URL containing secrets.
Use `codex login status` and one harmless interactive prompt to demonstrate
ChatGPT sign-in. Verify subscription usage with the account usage UI; no paid
API fallback. Test session reconnect and later ordinary token refresh without
reading credential files. If blocked, stop and record the sanitized error;
consider a separately approved side-by-side upstream upgrade, not a live
upgrade of the Hermes gateway.

## 3. Native development and isolation gates

Only after login succeeds, add narrowly scoped HTTPS GitHub/package access
to the new sandbox policy. Use a disposable owner-approved repository and
repository-scoped credential with minimal contents permissions; do not reuse
host-wide SSH agent, personal token or credential helper. Keep branch
protection and review authority with the owner. Verify clone/fetch, edit,
dependency installation, local tests, commit, push to a dedicated test branch
and CI visibility. Never merge or release. Record tool versions, image digest,
policy identity, test commands and redacted results.

Test reconnect and supported sandbox stop/start without destroying the
workspace; verify the commit, working files and Codex session persist. Test
denial of unrelated HTTPS destinations and absence of host sockets, Windows
home/mnt/c and unrelated personal data using benign existence checks or an
owner-created nonsecret canary. Verify existing Hermes sandbox list/phases
and normal session use; no intentional changes to Hermes or its credentials.

For IntelliJ, prefer an independent owner-side Git checkout of the test
branch rather than mounting the host IDE workspace into the sandbox.
The owner can fetch reviewed commits and run local acceptance tests.

## 4. Exit and recovery

If any gate fails, leave the new sandbox stopped using its supported upstream
lifecycle, preserving state for diagnosis; do not stop the shared gateway,
delete sandboxes or modify global configuration. Revoke only the dedicated
test credentials if needed. Document the smallest safe next step.
Menu integration is intentionally deferred until gates 1–3 pass live.
ContextCanon I6.7 is a separate workload after qualification; no changes
to its branch or PR are authorized by this issue.


## Live evidence — 2026-12-14

- Owner confirmed Podman 5.7.0, NemoClaw 0.0.145, OpenShell 0.0.116; existing gateway nemoclaw uses mTLS. No global policy revision found.
- Official base image: `ghcr.io/nvidia/openshell-community/sandboxes/base@sha256:c2a43bb0d765774e2790b3babfb20997bb2eac7b4bf4c6d7d8661e99817bf904`.
- First sandbox aiw-codex-qual: Codex 0.117.0, Git 2.43.0, home/workdir /sandbox. Unrelated curl request to example.com denied with HTTP 403. Device login progressed to server-side model rejection for gpt-5.4 and gpt-5.3-codex; successful inference remains unqualified.
- Official standalone installer downloaded and installed Codex 0.177.4 in /sandbox/.codex/packages/standalone/releases/0.177.4-x86_64-unknown-linux-musl/bin/codex, linked from /sandbox/.local/bin/codex. Decline removal of the old npm installation; /usr is read-only. No sudo required.
- Temporary curl access to chatgpt.com and releases.openai.com enabled installer download. Use distinct explicit rule names for installer and runtime rules; removing a rule with the same name as one just added removed the desired new ChatGPT permission in the first attempt.
- First sandbox entered Error after shell disconnect; main-process exit is the suspected cause, not proven. Native start refused Error (requires Stopped). Preserve this sandbox; no destructive repair.
- Second sandbox aiw-codex-qual02 created with the same image and initial policy, --detach -- sleep infinity. Owner confirmed independent `openshell sandbox exec -n aiw-codex-qual02 --tty -- /bin/bash -l` followed by exit leaves sandbox Ready. Hermes testhermes04 remains Stopped and testhermes05 Ready.
- Next: repeat standalone installation with distinct temporary rule names, grant the resolved standalone executable access to auth.openai.com and chatgpt.com, remove only installer rules, authenticate, and prove inference. Then qualify Git and persistence/isolation. Menu integration still deferred.


### Native development qualification — owner-reported results

- Standalone Codex 0.177.4 in aiw-codex-qual02 authenticated using ChatGPT and successfully used gpt-6.3-astra. SQLite migration 23 initially failed with SQLITE_CANTOPEN both with and without the daemon. Startup subsequently succeeded after the suggested explicit writable TMPDIR/SQLITE_TMPDIR workaround; exact successful invocation not independently captured.
- Nested Codex Bubblewrap failed to create a user namespace. Owner was advised to launch with --no-daemon --sandbox danger-full-access --ask-for-approval on-request, delegating isolation to OpenShell while retaining Codex approval prompts. This removes inner filesystem isolation, including protection of Codex's own credentials from agent-executed processes. No host kernel or global gateway security changes.
- Owner monitored OpenShell TUI and approved all explicit requests. Codex reported successful GitHub full clone, REST API, CI status for both jobs, package downloads, ContextCanon checks, and local edit/test/commit in a disposable repository. Native authenticated push not attempted. Dulwich fetch denied (403); standard Ansible lint blocked by /sys/fs/cgroup/cpu.max, workaround reportedly works.
- Negative network test regressed: example.com reachable after approvals. Actual effective policy must be audited and unnecessary grants revoked before real workload. Do not assume only the example.com rule changed.
- Pending: effective policy audit and negative network/host-access checks; repository-scoped GitHub write credentials and dedicated test-branch push; supported stop/start and workspace/session persistence; Hermes functionality and token renewal. No production branch changes reported. Menu integration deferred.


### Final experimental checkpoint and owner decision — 2026-12-14

- Effective policy revision 22 was reviewed: filesystem unchanged, Landlock hard requirement, specific HTTPS host/binary grants only. example.com curl grant was identified for removal; successful revocation and repeated negative test are not confirmed. Regional oaiusercontent hosts and other auxiliary permissions remain subject to necessity review.
- aiw-codex-qual02 was Ready before an accidental sandbox connect to its canonical sleep infinity process. Ctrl+C during connect was immediately followed by Error. Signal forwarding to the main process is the suspected mechanism, not independently verified. Both experimental Codex sandboxes are now Error. Start from Error was refused on the first sandbox; stop from Error was refused on the second. Hermes testhermes04 Stopped and testhermes05 Ready at last observed list.
- Do not repeat experimental creation on 0.0.116 or patch the registry/database. Do not use connect for detached agent sandboxes. Native exec with an independent shell and ordinary exit was qualified previously.
- Owner explicitly authorizes checking the latest compatible NemoClaw/OpenShell release pair and proceeding with an update, and implementing optional Codex integration in AI Workstation Linux. This supersedes the earlier no-upgrade/menu-deferred direction for the next development block, but does not authorize destructive migration or loss of existing Hermes data. Verify official supported upgrade path, backup and recovery first; if unsafe, use a separate environment. Exact target versions not established yet.
- Implement thin operator integration: native Codex installer/update, device login, resolved executable network rules with distinct installer/runtime names, writable TMPDIR and SQLITE_TMPDIR, independent exec sessions, external OpenShell isolation with Codex on-request approvals, native session resume, status and OpenShell monitor. Preserve vendor ownership and existing Hermes behavior. Keep scope minimal.
- Outstanding live gates on upgraded infrastructure: scoped GitHub push on dedicated test branch, controlled stop/start and session/workspace persistence, negative host/network access, Hermes regression, token renewal where feasible. ContextCanon I6.7 remains the first real workload after qualification; no automatic merge/release.

</details>
