# Automatic Backup Proposal

## Purpose

This proposal adds interval-based automatic backups to the `Server` tab so the manager can create backups while a server is running without requiring a manual click on `Backup Now`.

The feature is additive. It does not replace:

- manual backups via `Backup Now`
- stop-time backups via `Backup on Stop`
- update/restart behavior that may already include backup behavior through safe stop flows

## Goals

- Add a new backup mode that runs every `N` minutes.
- Keep the execution path aligned with the existing `Backup Now` behavior.
- Only run the interval scheduler while the active server is running.
- Start the interval countdown only after the server has finished booting and players can log in.
- Persist the setting per server profile.
- Apply updated settings without requiring an app restart.
- Optionally skip interval backups when no players are connected, using RCON if available.

## Non-Goals

- No change to backup archive format, backup retention rules, or backup destination rules.
- No change to the existing `Backup Now` button semantics.
- No new global scheduler that runs when the server is offline.
- No requirement to make player-aware gating mandatory for the feature to work.

## User Experience

Inside the existing `Backup` panel on the `Server` tab, add a new first row above `Backup on Stop`.

### New Controls

- `Automatic Backups`: checkbox/toggle.
- `Backup Interval (minutes)`: label and integer-only entry on the same row, to the right of the checkbox.

### Layout Intent

The `Backup` panel order should become:

1. `Automatic Backups` and `Backup Interval (minutes)`
2. `Backup on Stop`
3. `Backup Directory`
4. `Retention (zip count)`

### Interaction Rules

- If `Automatic Backups` is disabled, no interval backup scheduler is active.
- If `Automatic Backups` is enabled, the interval value is persisted even when the server is not running.
- The interval input should accept digits only, matching the style of `Retention (zip count)`.
- The interval entry should be disabled when `Automatic Backups` is off.
- The first automatic backup should occur after one full interval has elapsed from scheduler start or reschedule.

## Functional Behavior

### Backup Trigger Semantics

When the automatic backup timer fires, the app should behave exactly like the user clicked `Backup Now`.

That means the scheduled trigger should reuse the same app-level flow that currently powers the button, rather than calling lower-level backup functions directly from a separate code path.

Recommended rule:

- The scheduler should marshal onto the UI thread and invoke the same public backup action used by the button.
- If a small refactor is needed, both the button and the scheduler may delegate to a shared helper, but the resulting behavior must remain identical.

### Server Running Constraint

Automatic backups are only relevant while the server process is running.

Required behavior:

- Do not start the interval countdown merely because the process was spawned.
- Start the interval scheduler only after the server has reached a ready-for-players state.
- Stop the interval scheduler when the server stops, crashes, exits, or is intentionally shut down.
- Stop and restart the interval scheduler when the active profile config changes in a way that affects automatic backups while the server is running.

### Server Readiness Gate

This feature must distinguish between:

- process started
- server fully booted and accepting player logins

The automatic backup timer should begin only after the second state is reached.

The current app does not appear to have a first-class readiness state. It streams server stdout directly into the app log, so readiness will need to be detected explicitly.

Recommended behavior:

- When the server process starts, automatic backup scheduling enters a pending state.
- While pending, no interval countdown runs.
- When a known ready signal is detected in server output, the scheduler transitions from pending to active and starts the first full interval wait.
- If the process exits before readiness is detected, the pending scheduler is discarded.

### Initial Readiness Heuristic

The observed log line below appears to coincide with the server becoming ready:

- `src\clientdll\cminterface.cpp (2253) : !BLoggedOn()`

That line originates from the server process output, not from manager-authored log code.

For the first implementation, it is acceptable to use that marker as the readiness trigger if testing confirms it is reliable across normal launches.

However, the readiness check should be encapsulated in one place rather than hard-coded inside the automatic backup scheduler itself.

Recommended shape:

- runtime layer detects readiness
- scheduler layer consumes a ready/not-ready signal

This keeps the backup feature from owning server boot parsing logic.

### Busy-State Behavior

If the timer fires while the app is busy with another operation, the automatic backup should not start concurrently.

Recommended behavior:

- Log that the scheduled backup was skipped because the app was busy.
- Wait for the next normal interval instead of retrying immediately.

This keeps the behavior simple and avoids overlapping background operations.

## Optional Player-Aware Gating

### Requirement Level

This is a best-effort enhancement, not a hard dependency for the base feature.

The feature should still work when:

- RCON is disabled
- RCON credentials are invalid
- the server does not respond to `ListPlayers`

### Recommended Behavior

If player-aware gating is implemented:

- When RCON is available, issue `ListPlayers` before an interval backup runs.
- If at least one player is connected, continue with the backup.
- If zero players are connected, skip that interval and log the reason.
- If the player query fails, log the failure and proceed with the backup anyway.

This preserves the core value of automatic backups while still honoring the user's preference when the signal is available.

### Architecture Note

Current `ListPlayers` parsing logic already exists in `asa_manager/services/discord_notifications.py` inside `PlayerListProvider`.

If the automatic backup scheduler needs player-aware gating, that parsing logic should be extracted into a reusable service or helper instead of making backup scheduling depend directly on the Discord notification module.

Recommended extraction target:

- `asa_manager/services/player_presence.py`

Possible responsibilities:

- run `ListPlayers`
- parse the response
- return player count and optionally player details

## Data Model and Persistence

### `AppConfig`

Add two new per-profile fields:

- `auto_backup_enabled: bool = False`
- `auto_backup_interval_min: int = 30`

The interval should be stored as an integer minute count.

### Schema Version

Increment `AppConfig.schema_version` by one because the persisted per-profile configuration shape changes.

### Config Store Behavior

No special migration routine should be required beyond the existing defaulting behavior, but the following must happen:

- Missing fields should deserialize to the new defaults.
- Old configs should be marked migrated by the existing config load/save behavior.
- The new values should be written back on the next save/autosave.

## Validation Rules

### UI Validation

- The interval entry should use the existing digit-only validation pattern.

### Config Validation

Recommended rules:

- If `auto_backup_enabled` is true, `auto_backup_interval_min` must be at least `1`.
- A blank or invalid value should be treated as invalid config when the feature is enabled.
- When disabled, the stored interval may remain unchanged and should not block saving.

## UI Surface Changes

### `ServerManagerApp`

Add new Tk variables:

- `var_auto_backup_enabled: tk.BooleanVar`
- `var_auto_backup_interval_min: tk.StringVar`

Add any widget references needed for button/entry state control, such as:

- `chk_auto_backup: ttk.Checkbutton`
- `ent_auto_backup_interval: ttk.Entry`

### `ui/tabs/protocols.py`

Extend `ServerTabApp` with the new variables and widgets.

### `ui/controllers/protocols.py`

Extend the relevant controller-side protocols with the new variables and any new scheduler hook method required by the implementation.

### `ui/tabs/server_tab.py`

Update the `Backup` panel grid to include the new first row.

Recommended layout for the first row:

- column 0: `Automatic Backups` checkbutton
- column 1: `Backup Interval (minutes)` label
- column 2: interval entry

The existing `Backup on Stop`, `Backup Directory`, and `Retention (zip count)` rows should shift down accordingly.

## Controller and App Wiring

### `ConfigStateController`

Update the config-state mapping so the new values are fully wired into:

- apply config to vars
- collect vars to config
- validation
- autosave watch list

If the enabled state changes, the controller should also trigger a UI sync for the interval entry enabled/disabled state.

### `ServerManagerApp`

Add a thin delegating method for the automatic backup scheduler, similar to the existing auto-update delegation pattern.

Recommended app-surface additions:

- `_sync_auto_backup_scheduler()`
- optional UI helper to enable or disable the interval entry

## Scheduler Ownership

### Recommended Owner

`BackgroundTaskController` is the recommended home for the automatic backup scheduler because it already owns:

- worker execution
- UI thread marshaling
- the existing long-lived auto-update scheduler thread

### Recommended Internal State

Add a second scheduler state group parallel to the existing auto-update fields:

- `_auto_backup_thread`
- `_auto_backup_stop`

Also add a runtime-ready signal owned by the server runtime state, for example:

- `server_ready_for_players: threading.Event`

### Recommended Public Methods

- `sync_auto_backup_scheduler()`
- `auto_backup_loop()`
- optional lifecycle helpers if needed for clarity

### Scheduler Lifecycle

The scheduler should be synchronized at these times:

1. after a server process starts, in pending mode awaiting readiness
2. after a server stops or exits
3. after autosave applies a config change to automatic backup settings while the server is running
4. after profile switches if needed, though profile switching is already blocked while running

The actual interval countdown should begin only after readiness has been observed.

### Timing Model

This feature should use an interval-based loop, not the daily HH:MM scheduling model used by auto update.

Recommended loop behavior:

1. wait for the runtime ready signal unless stopped early
2. read the current interval from active config
3. wait `interval * 60` seconds unless stopped early
4. verify the server is still running and still considered ready
5. optionally evaluate player-aware gating
6. if allowed, dispatch the same backup flow used by `Backup Now`
7. repeat

Each successful run or skip should reset the next wait window from the time the decision completes.

If readiness is lost because the process exits, the loop should stop rather than continuing to count down.

## Runtime Integration Points

### Start Flow

After the server process is created, synchronize the automatic backup scheduler in pending mode.

After a ready-for-players signal is detected from server output, transition the scheduler into its active interval countdown.

This should apply both to:

- normal `Start Server`
- inline restarts used by safe update/restart or auto-restart flows

### Stop and Exit Flow

When the server stops, the automatic backup scheduler must be stopped.

This should happen for:

- manual safe stop
- update/restart safe stop
- unexpected process exit
- crash exit paths handled by log-stream completion

### Runtime Detection Placement

The readiness transition should be owned by the runtime layer, not by the tab/controller layer.

Recommended implementation seam:

- extend `ServerProcessState` with ready-state tracking
- update `ServerRuntimeService.stream_logs()` to inspect output lines and set the ready signal when the chosen marker appears
- keep `BackgroundTaskController` focused on waiting for that signal, not parsing raw log lines

## Logging

Add explicit log messages for the new workflow so behavior is diagnosable.

Recommended events to log:

- scheduler enabled
- scheduler disabled
- scheduler pending server readiness
- server ready signal detected
- interval countdown started after readiness
- interval value applied
- backup skipped because server is not running
- backup skipped because app is busy
- backup skipped because zero players are connected
- player-count check failed and backup proceeded
- automatic backup trigger fired

## Edge Cases

- If the interval changes while the server is running, the scheduler should restart with the new interval.
- If the active config is invalid while enabling automatic backups, autosave should surface the validation failure the same way it does for other invalid config.
- If a backup is already in progress when the server stops, no second automatic backup should be started.
- If the server auto-restarts after a crash, the automatic backup scheduler should restart only after the new server process is running and the readiness signal is seen again.
- If the chosen readiness marker never appears for a given launch, automatic backups should never begin for that session.

## Suggested Implementation Order

1. Add `AppConfig` fields and schema bump.
2. Wire persistence defaults and config-state mapping.
3. Add the new UI controls and protocol typing.
4. Add interval-entry enable or disable UI sync.
5. Add a runtime ready-state signal and log-line readiness detection.
6. Extend `BackgroundTaskController` with automatic backup scheduling that waits for readiness before starting the countdown.
7. Hook scheduler sync into server start, stop, exit, and autosave flows.
8. Optionally extract reusable player-count logic from the Discord service and add best-effort gating.

## Acceptance Criteria

- A user can enable automatic backups per server profile.
- A user can set a minute-based backup interval.
- The interval scheduler only runs while the server is running.
- The interval countdown does not begin until the server has reached a ready-for-players state.
- When the interval fires, the app follows the same backup path as `Backup Now`.
- Changing the setting while the server is running takes effect without restarting the app.
- The feature does not break existing manual backups, stop-time backups, or auto-update behavior.
- If player-aware gating is implemented, zero-player intervals are skipped when the player count can be determined, and backup behavior falls back safely when it cannot.