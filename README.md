# AI Workstation Linux

A separate Ubuntu 26.04 agent workstation with rootless Podman. Native Linux
and the dedicated WSL distribution `AIW-Linux` use the same Linux code.
No operations on Windows AI Workstation services or Ubuntu-24.04.

**Issue #20 / draft PR #21: incomplete greenfield implementation checkpoint.** NemoClaw Agent Configs
v0.1.0 with OpenShell 0.1.10; standalone Codex 0.177.4, pinned official
artifacts. See [operator guide](docs/operator.md) for setup and qualification.

```bash
./install.sh --version
./install.sh install
export PATH="$HOME/.local/bin:$PATH"
aiw
```

Codex uses a native OpenShell sandbox, with ChatGPT subscription device
authentication. Hermes uses the native NemoClaw Agent Configs deployment.
Open WebUI stays an independent rootless Podman service.
No migration, v0 onboarding, recovery, automatic deletion or automatic merge.
The previous experiments remain historical evidence in Git and
[the qualification record](docs/codex-qualification.md).

The source-level cockpit and isolated initial deployment preview are implemented.
Native multi-deployment runtime, non-destructive reconciliation, applied-state
rename and Hermes session continuity remain open; see [PLAN.md](PLAN.md).
CI source checks are not WSL runtime evidence. This is not the final owner
acceptance candidate, and the Windows pin remains unchanged.
