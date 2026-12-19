# AI Workstation Linux

A separate Ubuntu 26.04 agent workstation with rootless Podman. Native Linux
and the dedicated WSL distribution `AIW-Linux` use the same Linux code.
No operations on Windows AI Workstation services or Ubuntu-24.04.

Fresh installations use pinned NemoClaw Agent Configs v0.1.0,
OpenShell 0.1.10 and standalone Codex 0.177.4. See [operator guide](docs/operator.md) for setup and qualification.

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

## Implementation and qualification

The numbered cockpit separates sandbox management, project-independent
development checks and individual repositories. GitHub credentials stay
in the selected sandbox's memory cache, with an eight-hour default per
store. **Work on a project** shows the GitHub sign-in for each checkout.
When you start or resume a Codex conversation without a cached sign-in,
you can sign in there or continue locally. Public clones need no token.

The owner accepted the implementation baseline and reported all eight
development checks passing on AIW-Linux. Full runtime qualification
remains open. See the [evidence and live checklist](docs/codex-qualification.md)
and [current plan](PLAN.md).

Hermes supports native configuration, isolated previews and initial apply
for one deployment. Existing native state blocks another apply. Shared
gateway operation, safe reconciliation and session continuity require
[further qualification](https://github.com/SomeSunlight/ai-workstation-linux/issues/22).
