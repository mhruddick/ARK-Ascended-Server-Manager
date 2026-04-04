# Automatic Backup Tasks

This plan breaks the automatic backup feature from `specs/auto-backup.md` into self-contained implementation tasks.

Each task below is intended to be independently completable. A fresh subagent should be able to pick up any single task, complete it, validate it, update this checklist item from `[ ]` to `[x]`, and commit the work without needing extra branch history.

1. [x] Extend per-profile config and persistence for automatic backup settings
   - Add `auto_backup_enabled` and `auto_backup_interval_min` to `AppConfig` with the defaults defined in `specs/auto-backup.md`.
   - Increment the `AppConfig.schema_version` so persisted profile configs are migrated through the existing load/save path.
   - Update config deserialization and save behavior so missing fields default correctly and are written back on the next save.
   - Wire the new settings through `ConfigStateController` apply-to-vars, collect-to-config, validation, and autosave watch lists.
   - Preserve existing backup settings and autosave behavior for `backup_on_stop`, `backup_dir`, and `backup_retention`.
   - Validate with editor diagnostics and `python -m compileall ARK-Ascended-Server-Manager.py asa_manager`.
   - Commit the code plus this checklist update in one commit.

2. [x] Add the `Server` tab UI and typing surface for automatic backups
   - Add `Automatic Backups` and `Backup Interval (minutes)` controls to the `Backup` panel in `asa_manager/ui/tabs/server_tab.py`, above `Backup on Stop`, matching the layout described in `specs/auto-backup.md`.
   - Reuse the existing integer-only validation pattern for the interval entry.
   - Add the required Tk variables and widget attributes to `ServerManagerApp` and its `TYPE_CHECKING` declarations.
   - Extend the relevant protocol contracts in `asa_manager/ui/tabs/protocols.py` and `asa_manager/ui/controllers/protocols.py` so the new controls are strongly typed.
   - Add the UI state sync needed to enable or disable the interval entry when `Automatic Backups` is toggled.
   - Avoid changing unrelated `Server` tab layout or existing button behavior.
   - Validate with editor diagnostics and `python -m compileall ARK-Ascended-Server-Manager.py asa_manager`.
   - Commit the code plus this checklist update in one commit.

3. [ ] Add runtime readiness tracking for the server process
   - Extend `ServerProcessState` with explicit ready-state tracking so the app can distinguish `process started` from `server ready for players`.
   - Clear that ready-state when a server starts, stops, crashes, or is replaced by an auto-restart or safe restart flow.
   - Update `ServerRuntimeService.stream_logs()` to inspect server stdout and set the ready signal when the chosen readiness marker is observed.
   - Use the heuristic documented in `specs/auto-backup.md` for the initial implementation, but keep the readiness detection encapsulated in the runtime layer rather than scattering log-line parsing in controllers.
   - Preserve existing log streaming semantics and avoid suppressing or reformatting server output.
   - Validate with editor diagnostics and `python -m compileall ARK-Ascended-Server-Manager.py asa_manager`.
   - Commit the code plus this checklist update in one commit.

4. [ ] Implement interval-based automatic backup scheduling in the background task controller
   - Extend `BackgroundTaskController` with dedicated automatic-backup scheduler state, including its own thread and stop event, parallel to the existing auto-update scheduler.
   - Implement a scheduler loop that waits for the runtime readiness signal before starting the first full interval countdown.
   - Ensure the loop only runs while the server is running, stops promptly when the process exits, and does not continue counting down after readiness is lost.
   - Make the timer trigger reuse the same app-level backup action used by `Backup Now`, rather than calling lower-level backup functions through a separate path.
   - Preserve the current busy-state safeguards by skipping interval triggers when the app is already busy and logging the reason.
   - Add clear log messages for pending, readiness detected, countdown started, skipped, and triggered states as described in the spec.
   - Validate with editor diagnostics and `python -m compileall ARK-Ascended-Server-Manager.py asa_manager`.
   - Commit the code plus this checklist update in one commit.

5. [ ] Integrate automatic backup scheduling into the app shell lifecycle
   - Add thin delegating methods on `ServerManagerApp` for the automatic-backup scheduler, following the same pattern used for the extracted auto-update scheduler.
   - Synchronize the automatic-backup scheduler when the server starts, when it reaches readiness, when it stops, when it exits unexpectedly, and when autosave applies relevant config changes while the server is running.
   - Keep the feature aligned with existing start, stop, safe update/restart, and auto-restart flows so the scheduler is neither orphaned nor duplicated.
   - Ensure the manual `Backup Now` button behavior remains unchanged from the user's perspective.
   - Update any backup-related UX helpers if needed so labels or control state continue to reflect the effective backup configuration accurately.
   - Validate with editor diagnostics and `python -m compileall ARK-Ascended-Server-Manager.py asa_manager`.
   - Commit the code plus this checklist update in one commit.

6. [ ] Extract player-presence detection and add best-effort player-aware gating for automatic backups
   - Move `ListPlayers` parsing out of `asa_manager/services/discord_notifications.py` into a reusable service module so both Discord notifications and automatic backups can consume the same logic.
   - Integrate that service into the automatic-backup scheduler as a best-effort gate.
   - If player presence can be determined and zero players are connected, skip that interval and log the reason.
   - If the player query fails, log the failure and proceed with the backup so automatic backups do not depend on RCON correctness.
   - Keep Discord notification behavior intact and avoid introducing a dependency from backup scheduling back into the Discord service.
   - Validate with editor diagnostics and `python -m compileall ARK-Ascended-Server-Manager.py asa_manager`.
   - Commit the code plus this checklist update in one commit.