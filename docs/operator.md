# AI Workstation Linux operator guide

Use Ubuntu 26.04 on native Linux or the single dedicated WSL distribution
`AIW-Linux`. Never run the installer in Ubuntu-24.04 or a productive Windows
AI Workstation environment. No migration or legacy recovery is supported.
Keep the checkout on Linux storage. The Windows launcher is reviewed separately.

## Host setup

```sh
./install.sh install
export PATH="$HOME/.local/bin:$PATH"
./install.sh verify
aiw
```

Host install uses signed Ubuntu packages, rootless Podman 5+, systemd user
socket and lingering. It does not install or run an agent. Read-only status
and version do not create resources. Long host/setup operations report steps
and periodic progress, with private timestamped journals in
`~/.local/state/aiw/logs` containing fixed step names and exit codes only.
Before each privileged host operation, AIW checks sudo credentials and, if
needed, explicitly asks for the Linux password without a progress heartbeat.
Monitored privileged commands use non-interactive sudo and fail rather than
opening a hidden password prompt. Vendor output and interactive authentication
are not captured by AIW.
Codex package installation follows the same sudo boundary. Vendor setup and
Hermes apply own the foreground terminal without AIW heartbeats. Noninteractive
stages announce work and start periodic feedback after two seconds.
Rerun an interrupted explicit installation; unknown files or configurations
are not overwritten. Inspect the relevant user service journal on failure.
Never share credentials, device codes or unfiltered logs.

## Codex (ChatGPT subscription)

```sh
aiw codex install my-codex
aiw codex status my-codex
aiw codex shell my-codex
```

The official NVIDIA Codex image contains a Fabric SDK adapter, not the
standalone TUI and Git. That SDK image also returned registry authorization failure in CI. The native
Codex path extends the previously owner-tested, digest-pinned official
OpenShell Community base, adding the pinned standalone Codex and uv.
No custom gateway or inference provider is introduced. The Agent Configs v0.1.0 schema requires
an inference route and only declares API-key authentication; its SDK runtime
does not resume prior native threads. Therefore Codex uses the matching
official OpenShell 0.1.10 package directly, not a fabricated inference route
or API-key fallback. Its mTLS user gateway uses port 17670, separately from
Hermes's managed gateway (17681). Both run inside the same Linux distribution.
No host workspace, SSH agent, runtime socket or Windows filesystem is mounted.

Before login, inside the sandbox shell verify `codex --version`,
`git --version`, `uv --version`, `test ! -e /mnt/c`,
`test ! -S /run/podman/podman.sock`, and that
`curl -f https://example.com` is denied. Exit the shell normally.
Inspect effective policy using the upstream CLI:
`aiw codex policy my-codex`.
Do not approve unrelated domains. The policy uses explicit binary/host
allowlists and requires Landlock, and leaves application TLS verification
enabled (TLS inspection skipped for end-to-end HTTPS).

```sh
aiw codex login my-codex
aiw codex login-status my-codex
aiw codex chat my-codex
aiw codex resume my-codex
aiw codex stop my-codex
aiw codex start my-codex
aiw codex resume my-codex
```

Initial gateway setup waits for a successful authenticated native sandbox list,
not merely systemd active or certificate presence. It gives periodic feedback,
uses bounded probes, and fails after 30 seconds (plus the final bounded probe)
without writing the setup receipt or creating a sandbox. Retry the same named
install after diagnosis; do not reset or reinstall a healthy gateway.

Device login must be enabled in the owner's ChatGPT security settings if
required. Accept the stated boundary only after negative isolation tests:
in-sandbox agent processes can read Codex's own OAuth material. No host
credentials are copied. Codex runs with outer OpenShell enforcement and
on-request approvals because nested Bubblewrap failed in earlier experiments.
The main sandbox process is detached sleep; interactive access always uses
independent exec, never connect. Stop/start retains the managed workspace
volume including /sandbox/.codex and /sandbox/workspace; confirm on target
before relying on it. Destroy/replacement is not retention or recovery.
No automatic start/rebuild/delete on chat or resume. For an Error phase,
record sanitized diagnostics; do not patch the database.

Qualify scoped Git HTTPS authentication inside the sandbox, with a dedicated
repository token and branch, native clone, dependency downloads, tests,
commit and push. Keep token out of commands/logs; never mount host credentials.
Check the same files, Git commit and Codex session after stop/start, WSL
termination and Windows restart. Verify negative network/host access again.
Do not use a production ContextCanon workload before acceptance.

### Recovery shell and helper integrity

Use `aiw codex shell NAME` for recovery in a Ready sandbox. This launches
Bash directly without development helpers, uploads or shell startup files.
It retains sandbox-local, repository-scoped Git caching. If project
inventory is unavailable, retry or open this shell. Only a successful
empty inventory enables the normal empty-workspace view.

If an older launcher reports `command argument 7 exceeds 32768 byte limit`,
update the complete Linux host checkout referenced by `~/.local/bin/aiw`.
Check `aiw --version` and reopen the cockpit. Existing sandboxes need
no rebuild, restart, logout or migration. Once normal access works,
no further setup is required.

Each development operation verifies the host module against the SHA-256
pinned in `bin/aiw-codex`. OpenShell uploads that single regular file to
a unique name under `/sandbox` using a separate transport with closed
input. A fixed isolated Python loader checks the received bytes, removes
the temporary file and runs exactly the checked bytes in memory. It
never loads an existing helper as a fallback. A failed or interrupted
transfer can leave an unused file. Native exec owns the original terminal
and input. When editing the module, update the launcher digest from
`sha256sum agents/codex/development.py` in the same commit. CI checks it.

## Development in a named Codex sandbox

In all cockpit menus, use **0** to go back one level or exit at the top.
Actions leave the current menu open even on cancellation or failure.
When a state change removes the current menu, AIW refreshes the available
actions, for example after stopping the selected sandbox.

Use **OpenShell + Codex** and create a sandbox when you need it. Group only
mutually trusted repositories. Create a separate sandbox for unrelated tools.
Nothing scans your GitHub account or clones other repositories. The dev2
image uses the existing Codex and uv pins, Python 3.12 alongside the base
Python, build tools, jq, ShellCheck and SHA-256 pinned Node 24.11.1 with npm.
Ubuntu packages follow the signed distribution archive at build time.
Existing images, policies and sandboxes are never upgraded in place.

1. Review the [base policy](../agents/codex/policy.yaml). Only select npm
   when needed. The [Node variant](../agents/codex/policy-node.yaml) adds only
   `/opt/node/bin/node` to `registry.npmjs.org:443`. No wildcard or automatic
   approvals. For CLI creation append `--allow-npm` to the install command.
2. Open **Diagnostics and monitoring → Effective policy** and **Gateway monitoring**. The dashboard
   targets `aiw-codex/default` and shows the whole workspace. Check the
   requesting sandbox and binary before any manual decision. Live logs and
   policy are scoped to the selected sandbox. TLS skip leaves certificate
   verification to the application. Do not expect decrypted HTTP paths or
   payloads in the dashboard. An allowed host can receive data, even when
   only particular repositories were selected.
3. Under **Diagnostics and monitoring**, run **Check host exposure offline**
   and inspect mounts separately. Then choose **Probe example.com denial**.
   Reject any request for example.com. Compare the curl exit, HTTP status
   and proxy CONNECT result with the gateway logs. An HTTP 403 alone or
   exit 7 with HTTP 000 leaves the cause unproven. Choose device login
   under **Sandbox administration**, enable device codes in ChatGPT
   security settings if necessary and complete the native prompt in your
   browser. No callback port is opened. Keep codes out of logs and chat.
4. Open **Work on a project**. Each repository shows its own local GitHub
   status. **Sign-in cached** means a credential is present for that path.
   **Not signed in** means no matching entry was found. **Unknown** means
   AIW could not read the status. Returning to this list refreshes all rows
   in one sandbox call without contacting GitHub. Project, Git and settings
   menus show the selected checkout, branch and sign-in status together.

   To add a checkout, use **Clone public repository** with `OWNER/REPO`.
   Public clones require no token. For private projects choose **Clone private
   repository**. Checkouts live in `/sandbox/workspace/OWNER/REPO`.
   Choose **Workspace root conversations** for previous root sessions.
5. Open the project and choose **New Codex conversation**, **Continue last
   conversation** or **Select conversation**. If necessary, complete ChatGPT
   device sign-in first. AIW checks the selected repository's local GitHub
   cache again at launch. A matching entry adds no prompt or network check.
   If the entry is missing or the status is unknown, AIW offers three choices.
   - **Sign in and continue** to use the hidden prompt and start the chosen
     action once. If sign-in fails or you cancel, retry, work locally or go back.
   - **Continue without GitHub sign-in** for local work and public reads.
   - **Back** to return to the same project without starting Codex.

   For explicit renewal use **Repository settings → GitHub authentication**.
   No new clone is needed. Git author configuration remains separate.
   Other GitHub operations that require sign-in ask for confirmation before
   continuing a safe operation. If a change
   was submitted or its outcome is unclear, inspect GitHub before acting
   again. Public reads and public clones can run without signing in.
   Prepare a short-lived fine-grained PAT limited to the intended repositories.
   Use Contents read for cloning, Actions and Metadata read for visibility,
   Issues and Pull requests read/write for authorized maintenance and Contents
   read/write for authorized pushes. Check grants in GitHub yourself.
   Enter the token value only at the hidden sandbox prompt. Never put it in
   chat, URLs, shell commands or files. All sandbox processes share this trust
   boundary. Use **Set Git author** for the repository-local noreply identity.
6. The launcher keeps a dedicated OpenShell exec running the foreground Git
   cache daemon in the selected sandbox. A separate exec verifies retrieval
   after login. **Verify GitHub access** checks repository metadata, Git,
   Issues, Pull requests and Actions reads.
   The sandbox status indicates at least one cached sign-in. The project
   status only checks the selected repository path. Both are local snapshots.
   Expiry and clearing can look identical. No status proves write permission.
   Choose **Sandbox administration → Advanced administration** for 1, 8
   or 24 hours and more details. Git caches by HTTPS repository path
   with an eight-hour default timeout per store. Authenticate again after expiry, daemon loss or
   sandbox restart. **Sandbox administration → Clear sandbox GitHub cache**
   clears all entries in that sandbox. Revoke the PAT on GitHub when done.
   **Development environment** provides complete and individual checks
   plus a tool inventory. Offline programs use private temporary directories
   and a clean tool environment.
   The dev2 image makes the copied /opt toolchains root-owned. Older images
   keep their original ownership and still require read-only policy enforcement.
   Run project-specific installs and tests in **Open project shell** only
   after reviewing project instructions and trusting the code.
7. Select a project to start, resume or pick a conversation in that checkout.
   No checkout is updated on launch. **Git operations → Select branch**
   offers local branches and known origin branches. Update requires a clean,
   attached branch tracking its matching origin branch. Local commits ahead
   of origin, divergence, unexpected remotes, interrupted operations or
   untracked changes block integration. Fetch may update tracking refs.
   Nothing stashes, resets, rebases or deletes local work. Inspect interrupted
   clones in the sandbox shell.
8. Only on a separately approved disposable project, grant Contents write
   and authorize the exact generated test ref. This publishes the existing
   remote default HEAD under a new name with a create-only lease. It can
   trigger workflows. Review **GitHub Actions for HEAD** by branch and SHA.
   No automatic branch deletion, merge or release. Revoke the write token.

Use `aiw codex ACTION NAME OWNER/REPO` for `auth`, `access`, `clone`,
`public-clone`, `project-shell`, `author`, `repo-status`, `branch`, `switch`,
`update`, `test-push`, `actions`, `chat`, `resume` and `sessions`. Use just
the sandbox name with `repos`, `logout`, `isolation`, `denial`, `policy`, `logs`
and `follow`. Use `aiw codex monitor` for the dedicated gateway.

### Development preflight

Choose **Development environment → Run complete development preflight**
or use `aiw codex preflight NAME`. No repository or sign-in is needed.
AIW exercises Git, Python/uv and Node/npm, then checks the approved
network destinations, host exposure and negative egress. Reject any
request for example.com. Network checks look for explicit executable
and destination pairs on port 443 in the effective sandbox policy.
Missing optional grants result in SKIPPED. An unreadable policy blocks
positive network checks. Local checks still run.

**Show details** expands the results without rerunning anything.
**Repeat unsuccessful checks** refreshes only FAIL and BLOCKED rows
and retains all other results. Use **Run individual checks** to run one
row, including just Python or Node without Git. **Show installed
development tools** or `aiw codex installed NAME` lists installed
versions and paths, including discrepancies with PATH resolution.

The following CLI checks also work in an empty sandbox.

- `aiw codex tools NAME [git|python|node|all]` runs offline fixtures.
  The default is all. Each selection includes Git. Check the printed PATH
  resolution against the fixed paths used for the fixtures.
- `aiw codex network NAME github` checks public HTTPS without credentials.
- `aiw codex network NAME python` verifies the idna 3.10 wheel digest
  using protected Python. uv separately resolves the wheel with a dry run
  in a temporary virtual environment. No project or system install occurs.
- `aiw codex network NAME node` pings npm only on explicit selection.
  Use it only with the approved npm profile.

PASS records the indicated observation. FAIL indicates a failed check.
BLOCKED means evidence or a prerequisite is missing. SKIPPED means a
check was omitted by selection or because another check blocked it.
Review effective policy with `aiw codex policy NAME` before investigating
failures. No diagnostic changes policy or authorizes requests.

For the denial probe AIW records the curl PID and its execution interval.
It queries the dedicated gateway for the named sandbox's recent supervisor
logs and requires an exact OCSF transparent TCP policy denial for that
PID, /usr/bin/curl and example.com:443 inside the interval. It rechecks
sandbox identity and revision before reporting PASS. Connection errors,
a standalone 403, missing or delayed events, unmatched PIDs or changes
of identity cannot establish a denial. Check **Diagnostics and monitoring**
for the effective policy and logs. Do not infer full host isolation from
one matched denial. Raw log lines are excluded from the report.

Use `aiw codex lifetime NAME` to see the sandbox preference and
`aiw codex lifetime NAME 1`, `8` or `24` to set it in hours. Only the
duration is saved in `/sandbox/.aiw-github-hours`. It applies to future
credential stores and newly opened shell and Codex sessions. REST reads
share Git's memory cache. Git may store a credential again after a
successful authenticated operation. Changing the preference alone leaves
existing entries alone. Clear and sign in again for an immediate change.

For Issue and PR maintenance use
`aiw codex github NAME OWNER/REPO METHOD RESOURCE`. Examples include
`GET issues/20`, `GET pulls/21`, `POST issues/20/comments` and
`PATCH pulls/21`. POST and PATCH take a one-line JSON object at the
terminal and require confirmation. Use the project shell for an ordinary
fast-forward push only after showing branch, SHA, diff summary and exact
target ref and obtaining separate authorization. Verify remote SHA and CI
afterward. The disposable probe serves a different purpose. Only the
owner merges or releases.

## Hermes (native Agent Configs)

Before downloading the NemoClaw archive AIW probes the resolved GitHub CLI
and records its path and version. If attestation verification is missing,
AIW downloads a private, architecture-specific GitHub CLI 2.83.2 from the
official release, verifies its pinned SHA-256 and extracts only gh in the
private staging directory. The system installation stays untouched.
With no host login AIW downloads public Sigstore bundles from GitHub by
artifact digest and verifies both with gh against NVIDIA/NemoClaw. An
authenticated host can use native online verification directly. API limits,
missing signatures, digest mismatches or verifier failures stop installation.
Inspect the retained stage and retry explicitly. Never bypass verification.


```sh
aiw hermes configure my-hermes
aiw hermes apply
aiw hermes status my-hermes
aiw hermes chat my-hermes
```

Configure installs the verified v0.1.0 bundle (GitHub CLI attestation may
require interactive GitHub authentication) and creates private desired state
with stable UID, official Hermes image, rootless Podman and OpenRouter model
of your choice, or a user-approved private Dispatcher HTTPS OpenAI-compatible
base URL and model. The Dispatcher credential is referenced as
`AIW_DISPATCHER_API_KEY` and entered only at the native hidden prompt.
Do not disable certificate checks: both the host and the OpenShell supervisor
must trust the endpoint's certificate chain. Private DNS, reachability,
TLS, authentication and inference need actual qualification. It does not deploy. Apply pulls the pinned image, displays
the upstream plan and requires confirmation. Enter the selected provider's credential
only at the vendor's hidden prompt. The native CLI owns credentials and
runtime state. The terminal interface is experimental upstream; each attach
starts a new conversation, not a guaranteed resume of a previous one.
Initial apply is allowed only before any native state
directory exists. The first apply already includes a preview. `aiw hermes plan` and the pre-apply preview use a unique private scratch directory, never the authoritative `.nemoclaw` directory. Successful previews clean their own disposable scratch; failed or interrupted previews retain it for diagnosis and do not prevent retry. Only explicit initial apply receives the authoritative state directory. Existing or interrupted state is
inspection-only pending lifecycle qualification. Replacement can delete
unmounted state. Owner must qualify Hermes availability and retained history.

## Independent Open WebUI

`aiw open-webui install`, `start`, `open`, `status`, `stop`.
The inactive-service menu labels `open` explicitly as **Start and open in browser**.
See [Open WebUI](open-webui.md). Its image, unit, data volume, and update
workflow are independent of agent setup. It uses only loopback port 3000.

## Qualification boundary

Source and GitHub Actions verification are distinct from actual runtime
checks. CI builds and runs the native Codex image without OpenShell, pulls the
pinned Hermes image, verifies vendor artifacts and lints the policy.
Installation of the gateway package, gateway mTLS, actual sandbox policy
enforcement, interactive login, inference and reboot persistence must pass
on the target WSL host. No automatic merge or live production changes.

## Sandbox-first cockpit

The top-level menu separates OpenShell + Codex, Open WebUI and
NemoClaw + OpenShell. Choose a sandbox by number; the name comes
from the native gateway inventory, never a second AIW registry. Codex
creation requires a user-selected name. Direct actions take that explicit
name. Creating a second Codex sandbox does not replace an existing name.
Start and stop require the matching upstream phase, and verify the resulting
phase. Unknown state blocks mutations.

Transfers use native OpenShell upload/download, not a host mount. Select a
file or directory, an absolute Linux path and an absolute sandbox path
below /sandbox (normally /sandbox/workspace). Review source and destination
and explicitly authorize potential overwrites. Native upload respects
Git ignore rules; never upload unrelated private data or credentials.
Native download enforces its workspace boundary. Download places data into
the selected local destination according to vendor directory semantics.
No automatic sync or execution.

Hermes parity is not yet qualified. The current Fabric terminal starts a
new session. Retained native home/session data does not imply reattachment.
The operator must not infer Fabric readiness solely from OpenShell Ready,
or invoke an implicit apply to restart an agent. Additional live sandboxes, native resume and Dispatcher qualification
remain open in [#22](https://github.com/SomeSunlight/ai-workstation-linux/issues/22).

### Remaining Hermes architecture gate

Named local Hermes deployments support OpenRouter or an explicit Dispatcher
endpoint. Multiple live deployments and managed lifecycle are not yet exposed. The pinned Hermes v0.22.7 renderer implements native
`/sessions` and `/resume` through session RPC; see
[session commands](https://github.com/NousResearch/hermes-agent/blob/v0.22.7/ui-tui/src/app/slash/commands/session.ts).
This is a candidate for continuation within the managed Fabric terminal,
not evidence that the deployed Fabric backend supports same-session resume
across stop/start. Do not launch a second unmanaged Hermes process or copy
Fabric credentials to simulate parity.

A shared desired-state document supports up to 32 sandboxes but apply
recomputes a plan for the entire deployment and may replace an existing
sandbox. The published v0.1.0 CLI has no create-only or saved-plan apply
option. A separate native deployment per sandbox isolates reconciliation,
but changes the gateway/port topology unless an external shared gateway
can be qualified. The choice needs explicit architectural review before
multi-Hermes creation or restart is presented as non-destructive.

### Native deployment authoring

The owner chose native multi-deployment support, not a mandatory deployment per sandbox. Entering NemoClaw + OpenShell with no deployments initializes the first local deployment configuration (proposed name `default`); it must not implicitly start a gateway, create a sandbox or apply a deployment. Subsequent deployments are explicitly named. Display only `Current Deployment: <name>` and the numbered sandboxes of that deployment. `Switch / manage deployment` opens numbered deployment selection, creation, switching and renaming, following the same interaction pattern as sandbox selection. Remember the current selection across cockpit invocations as a preference, not a registry. Never display every deployment and sandbox simultaneously. A deployment can contain multiple named sandboxes and shared or individual policies. Native UUID and state remain stable when changing the visible name; safe native rename must be qualified. Scope every operation to the selected deployment and sandbox. No separate authoritative registry, automatic reconciliation or destructive recovery. The main menu separates `OpenShell + Codex`, `Open WebUI`, and `NemoClaw + OpenShell`, with independent host/diagnostic access. Only the NemoClaw area has a deployment selector. Both agent areas use consistent numbered sandbox interaction, but retain their separate native backends. Open WebUI and host actions remain independent.

Use **harness** for the agent framework/runtime (Hermes, Codex, future Goose); an agent is a configured instance of a harness, a sandbox is its isolation boundary, and a session is a conversation or work sequence. Direct OpenShell Codex subscription mode stays independent; native Agent Configs membership is not required. The pinned schema requires at least one sandbox and selected inference provider. A local default draft therefore has only native metadata and an empty sandbox map, and is never submitted to NemoClaw. The first configured sandbox completes the desired document. AIW stores each document and native state in a private UUID directory, with one current-selection preference. Multiple sandbox definitions can be authored before the first apply. Rename is allowed only before native state exists. All selected Hermes commands pin the deployment UUID and verify sandbox membership; bundled `nemoclaw osh` selects the saved native workspace. AIW allows only one deployment to acquire native state: the shared external gateway, safe applied-state rename, additional live sandboxes, native lifecycle and session continuity remain to be qualified. No second gateway is implicitly created. See the [current plan](../PLAN.md) for acceptance criteria.

The System administration area provides independent read-only status, installed version and host verification. The configured provider/model label describes desired state, not live inference. Native phase probes preserve machine-readable stdout, display delayed progress on stderr and reject duplicate target or cyclic continuation pages. Local authoring refuses a competing operation rather than waiting behind an interactive apply.

### Native runtime safety boundary

The approved shared-gateway deployment design remains the target. The pinned CLI has no documented atomic create-only/no-replacement apply: a reviewed plan and a later apply are different planning operations. The SDK can replace an exited sandbox; a preview alone is not a guarantee that other sandboxes remain untouched. Do not export a separate OpenTofu controller or edit vendor state to bypass that boundary. The current operator therefore continues to refuse reconciliation after native state exists. The pinned [retention guide](https://github.com/NVIDIA/NemoClaw/blob/7b93b56dfe019213106c6a9d231055b8dec0a718/docs/build-deploy/state.md#choosing-what-to-retain-for-each-harness) also documents that a replacement Hermes runtime begins a new session despite retained native session history. A managed-terminal attach, history availability and same-conversation resume are separate acceptance tests. See PLAN.md for the exact upstream gate and remaining verification.


### Fresh preview cancellation

The pinned SDK creates an intent record on a successful fresh `plan` even though it does not mutate runtime resources. AIW therefore uses a new `.preview-*` directory inside the verified private deployment directory for each preview. Scratch is not a deployment or registry entry. Declining the confirmation leaves the desired document editable; repeating a preview does not reserve or create the authoritative runtime state. Failed native apply is different: preserve its `.nemoclaw` and do not retry implicitly. The mock PTY regression exercises these boundaries; real native cancellation on WSL remains an acceptance check.

The upstream artifact CI also compiles (never applies) two external mTLS Podman documents with the same sandbox name and different UUIDs, plus a renamed document retaining the first UUID. The released compiler's workspace derivation and absence of managed gateway resources are checked. This is not a qualification of live shared-gateway ownership, persisted rename or credential isolation.
