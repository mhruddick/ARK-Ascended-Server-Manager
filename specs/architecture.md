# Architecture

## Purpose

This document describes the current application architecture after the refactoring work on this branch. The project started as a single large Tkinter script. It is now split into a composition root plus a set of domain, persistence, service, infrastructure, controller, and UI modules.

The app remains a Windows-first desktop application for managing ARK: Survival Ascended dedicated servers, but the internal structure is now organized around clearer responsibilities.

## High-Level Shape

The codebase is currently organized like this:

```text
ARK-Ascended-Server-Manager.py         # Composition root, Tk app shell, entrypoint
asa_manager/
  domain/                             # Core models, paths, scheduling rules
  infrastructure/                     # OS/process/download/RCON primitives
  persistence/                        # JSON config stores and file locking
  services/                           # Server runtime, SteamCMD, INI staging, Discord polling
  ui/
    controllers/                      # Non-trivial UI workflows and state orchestration
    tabs/                             # Tk widget construction for notebook tabs/panels
    logging_support.py                # GUI/file logging helpers
    window_support.py                 # DPI, theme, icon, window helpers
```

## Composition Root

`ARK-Ascended-Server-Manager.py` is still the executable entrypoint and the place where the application is composed. That file now primarily does these jobs:

- Defines global constants and a small set of low-level helpers still shared across the app.
- Owns `ServerManagerApp`, which is the Tkinter shell and central coordinator.
- Creates and wires the main collaborators:
  - `GlobalConfigStore`
  - `ServerConfigStore`
  - `ServerRuntimeService`
  - `ConfigStateController`
  - `IniEditorController`
  - `DiscordNotificationCoordinator`
- Builds the tab UI through dedicated builder functions in `asa_manager/ui/tabs`.
- Provides the process entrypoint through `launch_gui()` and `main()`.

`ServerManagerApp` is no longer responsible for implementing every workflow directly. It still holds the app-wide state and owns the collaborators, but much more behavior has been moved behind services and controllers.

## Domain Layer

The `asa_manager/domain` package contains application-level rules and data structures with minimal UI awareness.

### `models.py`

Defines the core configuration models, especially:

- `GlobalConfig`
- `AppConfig`
- `ServerRef`

These are the main data contracts passed between the UI shell, persistence layer, and services.

### `paths.py`

Centralizes path conventions such as:

- global config path
- per-server config path
- lock file locations
- server root layout
- Discord state path
- INI baseline/staging/live locations

This keeps storage layout rules out of the UI code.

### `schedule.py`

Contains scheduling/time helpers used by the auto update workflow, such as HH:MM parsing and next scheduled run calculation.

## Infrastructure Layer

The `asa_manager/infrastructure` package contains lower-level integrations and OS-facing helpers.

### `rcon.py`

Provides the RCON client factory and exception types used by the runtime service.

### `dpapi.py`

Handles DPAPI encryption/decryption for Windows-specific protected values.

### `downloads.py` and `process_utils.py`

Support download and process-level operations used by the service layer.

The infrastructure layer is intentionally narrower than the service layer. It exposes primitives, not end-user workflows.

## Persistence Layer

The `asa_manager/persistence` package owns config storage and locking.

### `config_store.py`

Defines the typed load/save behavior for:

- global configuration
- per-server configuration

This layer is responsible for reading JSON, handling migration metadata, and saving updated config state.

### `file_lock.py` and `support.py`

Provide locking and persistence support behavior used by the config stores.

## Service Layer

The `asa_manager/services` package contains business workflows that are not primarily UI concerns.

### `server_runtime.py`

This is the main runtime orchestration service for server process management. It currently owns:

- first install workflow
- update/validate workflow
- server process start
- stdout/stderr log streaming
- RCON command execution
- safe stop behavior
- backup invocation during stop/manual backup
- runtime RCON connection snapshot
- live process state through `ServerProcessState`

This service is the main seam between the Tk app shell and the long-running server process.

### `server_ops.py`

Holds lower-level server operational helpers used by `ServerRuntimeService`, including command building, baseline handling, staging application, and backups.

### `steamcmd_service.py`

Encapsulates SteamCMD acquisition and app update behavior.

### `dependency_installer.py`

Owns dependency/bootstrap tasks such as certificate and prerequisite setup.

### `ini_staging.py`

Implements the INI staging model. This is an important architectural seam:

- live server INI files are not edited directly as the main editing surface
- staged copies are edited in app-managed storage
- staging is copied into the live server folder when appropriate
- baselines can be restored on stop

This reduces direct mutation of live server config while the server is running.

### `discord_notifications.py`

Owns the polling and notification coordination for Discord webhooks and player/server events.

## UI Layer

The `asa_manager/ui` package is now split into three different concerns:

- window/logging support modules
- controllers for workflow logic
- tab builders for Tk widget construction

### UI Support Modules

`logging_support.py` contains the GUI/file logging setup.

`window_support.py` contains desktop/window concerns such as:

- theme colors
- tooltip support
- DPI configuration
- initial geometry and min size
- app icon handling

### UI Controllers

The controllers package holds non-trivial UI workflow logic that used to live directly on `ServerManagerApp`.

#### `config_state.py`

`ConfigStateController` currently owns:

- default profile creation
- active profile selection
- active server config load/save
- global config save
- profile switching/add/rename/remove
- UI variable to `AppConfig` mapping
- `AppConfig` to UI variable mapping
- global config to UI variable mapping
- validation of global/app config
- autosave wiring and debounced autosave behavior
- mod text normalization

This controller is the main owner of app configuration state transitions.

#### `ini_editor.py`

`IniEditorController` currently owns:

- INI editor state reset
- target file load for staged GameUserSettings/Game.ini
- resync from upstream live copies
- Treeview refresh/indexing
- selection handling
- value type detection
- numeric slider range heuristics
- staged apply debounce/apply behavior
- append/set/delete line behavior
- opening staged and live INI files in Explorer

This isolates the INI editor as a distinct workflow instead of leaving it embedded in the main app class.

### Tab Builders

The `ui/tabs` package is now responsible only for constructing widgets and wiring them to the app/controller methods.

Current builders:

- `server_tab.py`
- `advanced_tab.py`
- `rcon_tab.py`
- `discord_tab.py`
- `ini_tab.py`
- `console_panel.py`

These builders do not import `ServerManagerApp`. Instead they use structural contracts defined in `ui/tabs/protocols.py`.

#### `protocols.py`

This module defines protocol-based app contracts per builder. That allows:

- stronger typing than `Any`
- no direct import cycle back to `ServerManagerApp`
- clearer documentation of what each tab expects from the app shell

This is currently the preferred pattern for typing tab builder dependencies.

## Main Runtime Flows

### 1. Application Startup

Startup currently works like this:

1. `main()` parses lightweight runtime CLI flags.
2. `launch_gui()` configures Windows app identity, DPI, theme, icon, and storage root.
3. `ServerManagerApp` is created.
4. The app shell loads global config, initializes profile state, builds the UI, and wires controllers/services.
5. The shell applies config values into Tk variables.
6. Autosave hooks, scheduler state, and Discord/runtime helpers are activated.

### 2. Profile and Config Flow

Profile/config flow is now centered on `ConfigStateController`:

1. Load persisted `GlobalConfig` and selected `AppConfig`.
2. Reflect those values into Tk variables.
3. User edits trigger debounced autosave.
4. Autosave collects Tk state back into typed config models.
5. Stores save JSON using the persistence layer.

This is a two-way mapping system between Tk variables and typed config objects.

### 3. Server Lifecycle Flow

Runtime process flow is centered on `ServerRuntimeService`:

1. UI actions collect and save config state.
2. Runtime service validates runtime prerequisites.
3. INI/config staging is applied to the server install directory.
4. The server process is launched.
5. A background thread streams logs into the GUI logger.
6. Stop/update/restart flows use runtime state and RCON where possible.
7. Backup-on-stop and restart behaviors are handled around this service boundary.

### 4. INI Editing Flow

INI editing is now centered on `IniEditorController` plus `services/ini_staging.py`:

1. User selects a target INI file.
2. Controller resolves live/staged paths for the active server.
3. Staging is synced from the live source if needed.
4. User edits the staged representation through the Treeview/editor UI.
5. Changes are written back to the staged INI file.
6. Other workflows later apply staging into the live server directory.

This keeps the editor logic separate from generic app orchestration.

### 5. Discord Notification Flow

Discord integration remains coordinated from the app shell but uses `DiscordNotificationCoordinator` for the actual event/poll logic.

The app shell is still responsible for lifecycle hooks such as:

- when monitoring starts
- when stop is requested
- whether the exit was expected or crash-like

## Concurrency Model

The app still uses a simple thread-based concurrency model.

Key points:

- Tkinter UI work remains on the main thread.
- Long-running operations run on background threads.
- Runtime server log streaming has its own background thread.
- Auto update scheduling uses a background thread and stop event.
- `ServerProcessState` owns locks/events for process lifecycle coordination.
- UI updates from background work are marshaled back through `root.after()`.

This is intentionally pragmatic rather than framework-heavy.

## Storage Model

Persistent application data lives under the resolved app data root and includes:

- global config JSON
- per-server config JSON
- log files
- backup archives
- Discord state files
- per-server staging/baseline content

The domain path helpers are the source of truth for this layout.

## Current Design Strengths

The branch now has these architectural improvements compared to the original monolith:

- Clearer separation between UI construction, UI workflow logic, and service logic.
- Stronger typing around tab builder contracts.
- Dedicated runtime state/service boundary for server lifecycle operations.
- Dedicated controller boundary for config state workflows.
- Dedicated controller boundary for INI editing workflows.
- Reduced size and responsibility concentration inside `ServerManagerApp`.

## Current Design Limits

The codebase is still not fully decoupled from the app shell.

Important remaining constraints:

- `ServerManagerApp` is still the central object that owns almost all global state.
- Controllers still accept `app: Any` internally rather than protocol-typed app contracts.
- Some helper functions and constants remain in the root script instead of moving into package modules.
- Discord lifecycle orchestration is still partially coordinated directly from the app shell.

Those are reasonable next seams if the refactor continues.

## Refactoring Direction

If future refactoring continues, the most natural next steps are:

1. Strongly type the controller `app` contracts the same way the tab builders were typed.
2. Move more generic helpers/constants out of `ARK-Ascended-Server-Manager.py` into package modules.
3. Continue shrinking `ServerManagerApp` toward a thinner composition-and-coordination shell.
4. Potentially split Discord lifecycle orchestration into a dedicated controller/service boundary.

At this point, the architecture is no longer “single-script with helper functions.” It is a layered desktop application with a still-central app shell and several meaningful extracted seams.