# OES Core Windows Launcher

The launcher controls the existing `python -m worker` process. It does not implement
inference, relay communication, or public chat policy.

## Development setup

1. Install `launcher-requirements.txt` into the repository virtual environment.
2. Copy `config.example.json` to `%LOCALAPPDATA%\OES\Core\config.json` and replace
   the model digest. This file contains non-secret configuration only.
3. Run `.venv\Scripts\python.exe -m oes_core_launcher.provision` once. Enter the
   rotated shared key in the masked provisioning window. It is stored as a Generic Credential
   named `OES Core/Outbound Worker` in Windows Credential Manager.
4. Run .\oes_core_launcher\install_service.ps1 as the signed-in owner. It registers
   **OES Eyeball Service** at user logon in Task Scheduler with limited privileges.
   Remove the legacy OES Core dashboard sign-in shortcut when migrating.
5. Run .\.venv\Scripts\python.exe -m oes_core_launcher.install_shortcut to set up
   the desktop console. Opening it attaches to the existing service.

## Windows lifecycle

The dashboard only observes the service. X closes the console without stopping
production.
Use the desktop shortcut to return. The Intelligence panel reads the same usage ledger.

**Stop Service** intentionally stops the production worker using the existing private
control pipe. This persists through sign-in until **Start Service** is selected.
The shared Ollama application stays available. **Restart Service** refreshes the worker.
The per-user task requires the owner to be signed in, including while locked. It
cannot serve while Windows is asleep or signed out. The existing heartbeat and
reconnect loop restore relay connectivity on wake. Task Scheduler restarts a failed
host after one minute. Independent file locks protect the host and worker. No
credentials, prompts or replies enter the service status file or task arguments.

## Operations console telemetry

OES Core stores content-free operational events in
`%LOCALAPPDATA%\OES\Core\telemetry.db`. The Overview, Eyeball, Activity, Health and
Audit tabs read that local database only while the window is visible. Prompts, responses,
public lookup queries/evidence, URLs, network addresses, credentials and protocol secrets
are excluded by the shared event schema.

The authenticated worker receives bounded at-least-once event batches in its existing
connect, heartbeat and idle-poll responses. It acknowledges event IDs only after a local
SQLite transaction succeeds. Telemetry failures do not stop worker polling, heartbeats or
inference. Detailed events expire after 30 days; small daily aggregate rows remain for
long-term totals. All-time means since the telemetry start date displayed in the console.
Visitor sessions, conversations and new/returning visitors are intentionally not measured.
