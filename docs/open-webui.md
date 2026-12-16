# Open WebUI — optional human workbench

Issue [#16](https://github.com/SomeSunlight/ai-workstation-linux/issues/16). Independent of the NemoClaw gateway, using the existing rootless Podman and user systemd manager. No Docker, custom image, agent sandbox, or GPU is needed. The official image is pinned in `config/versions.json` (v0.14.0, stable release of 2026-12-07). Fresh installation only; previous WSL data and native Windows WebUI are untouched.

From the existing Linux checkout (ordinary user, not sudo):

```bash
aiw open-webui status
aiw open-webui install
aiw open-webui open
```

Or choose **Open WebUI** in the independent operator area. Installation prepares the private rootless Quadlet and data volume; it does not start the service or enable automatic startup. `open` starts, waits for health, prints http://127.0.0.1:3000 and opens a browser if an appropriate Linux launcher exists. On WSL use the Windows browser at localhost:3000; on headless remote Linux use SSH local forwarding. Port collisions are errors, not permission to kill another process.

**Operator feedback contract:** Announce any potentially slow operation before starting it; flush the message immediately. If work is still pending after two seconds, show elapsed-time feedback, then repeat at reasonable intervals until completion or failure. Never report fake percentages or success before verification. Keep messages actionable and free of credentials. For open-ended log following, explicitly announce that Ctrl+C returns to the menu. Apply the same rule to new or changed AIW operator workflows; broader existing workflows are tracked separately.

Create the first local admin account with a strong password. Configure your existing protected Caddy / Dispatcher OpenAI-compatible endpoint manually in the Admin settings, using the dedicated WebUI client credential; verify TLS and both model aliases (`agent`, `sparringpartner`). No secrets in Git or AIW logs. No implicit cloud provider configuration. Only enable trusted tools/functions; the rootless container is not an agent sandbox.

```bash
aiw open-webui status
aiw open-webui stop
aiw open-webui start
aiw open-webui restart
aiw open-webui logs
aiw open-webui update
aiw open-webui update v0.14.0
aiw open-webui update --repository
```

The Quadlet is generated into the user's config directory; its selected exact image tag survives git updates. systemd and Podman own the service. Data is in `aiw-open-webui-data`. A stable secret file under the private XDG state directory is required and is backed up together with the stopped volume and prior unit/image identity. Update pulls before stopping, backs up before selecting the new version, checks health, and returns a previously stopped service to stopped. Do not downgrade against an already migrated database. A failed update leaves the backup available; recovery must use matching data, secret and previous image in a separately reviewed/manual recovery, not automatic reset or deletion. The legacy provider-reset action is not included. Logs can contain private data; review locally.

## Acceptance (owner)

On existing WSL checkout, pull the review branch, run the three commands above. Verify login, create a chat, configure Dispatcher, test both aliases, stop/start and confirm the chat persists. Verify Hermes remains unaffected; check existing gateway/sandbox via normal aiw actions. Test restart, status and update selection (cancel first; same-version selection is a no-op). Actual update/backup can be tested when a new stable release is available. After reboot, explicitly start the service again. Native bare-metal and live Quadlet compatibility are separate from offline tests. No old data migration or cleanup is part of this PR.

References: [Open WebUI](https://docs.openwebui.com/getting-started/quick-start/), [Quadlet](https://docs.podman.io/en/v5.7.1/markdown/podman-systemd.unit.5.html), [old accepted updater](https://github.com/SomeSunlight/ai-workstation/pull/22).
