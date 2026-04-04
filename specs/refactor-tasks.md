# Refactor Tasks

This plan covers the remaining refactor work implied by the current branch state after the runtime service, tab builders, config-state controller, INI editor controller, and tab-builder protocol typing were completed.

Each task below is intended to be self-contained. A fresh subagent should be able to pick up any single task, complete it, validate it, update this checklist item from `[ ]` to `[x]`, and commit the work without needing extra branch history.

1. [x] Strongly type the controller app contracts
   - Add a controller-facing protocol module under `asa_manager/ui/controllers/` that defines the structural app contracts required by `ConfigStateController` and `IniEditorController`.
   - Replace the controllers' `app: Any` constructor parameters with the new protocol types.
   - Extend `ServerManagerApp`'s `TYPE_CHECKING` declarations and related imports so the concrete app shell satisfies the stronger controller contracts without circular imports.
   - Keep the public controller APIs unchanged; this task is a typing refactor, not a behavioral rewrite.
   - Validate with editor diagnostics and `python -m compileall ARK-Ascended-Server-Manager.py asa_manager`.
   - Commit the code plus this checklist update in one commit.

2. [x] Extract profile directory and port-allocation helpers out of the app shell
   - Move the remaining profile/path/port helpers out of `ARK-Ascended-Server-Manager.py` into a focused package module, preferably under `asa_manager/services/` or `asa_manager/ui/controllers/` if that produces the cleaner dependency direction.
   - The extracted unit should own the logic currently handled by `_server_ref_by_id`, `_server_dir_in_use`, `_udp_port_free`, `_tcp_port_free`, `_read_profile_ports`, `_collect_used_ports`, and `auto_assign_ports`, or an equivalent reshaping of that responsibility.
   - Update `ConfigStateController` and `ServerManagerApp` to use the new collaborator instead of keeping the low-level helpers in the root script.
   - Preserve existing behavior for duplicate install directory detection and automatic port assignment for new profiles.
   - Validate with diagnostics and `python -m compileall ARK-Ascended-Server-Manager.py asa_manager`.
   - Commit the code plus this checklist update in one commit.

3. [x] Extract Discord lifecycle orchestration into a dedicated controller or service
   - Create a new module for the Discord workflow that currently lives on `ServerManagerApp`.
   - The extracted collaborator should own coordinator creation/reuse, config refresh, start/stop/request-stop lifecycle hooks, test-send behavior, and opening the persisted Discord state folder.
   - `ServerManagerApp` should become a thin delegator for the Discord-specific methods instead of directly coordinating `DiscordNotificationCoordinator`.
   - Keep the existing runtime hook points intact so server start, stop, crash, and manual test behavior continue to flow through the same UI actions.
   - Add or update protocol typing as needed if the new controller depends on app-shell state.
   - Validate with diagnostics and `python -m compileall ARK-Ascended-Server-Manager.py asa_manager`.
   - Commit the code plus this checklist update in one commit.

4. [ ] Extract background task execution and auto-update scheduling out of the app shell
   - Move the generic background-task plumbing and scheduler behavior out of `ServerManagerApp` into a dedicated UI-side collaborator.
   - This extracted unit should own the logic currently handled by `_ui`, `_run_task`, `_sync_auto_update_scheduler`, and `_auto_update_loop`, plus any small helper state that naturally belongs with that workflow.
   - Keep Tk-thread marshaling behavior intact: background work must still schedule UI updates through `root.after()` and must not touch widgets directly from worker threads.
   - Preserve the current auto-update semantics, including stop-event handling, busy-state checks, schedule parsing, and the existing `Update & Restart (Safe)` trigger path.
   - Validate with diagnostics and `python -m compileall ARK-Ascended-Server-Manager.py asa_manager`.
   - Commit the code plus this checklist update in one commit.

5. [ ] Move remaining runtime/bootstrap helpers out of the root script
   - Extract the non-UI runtime/bootstrap helpers from `ARK-Ascended-Server-Manager.py` into package modules so the root file is closer to a composition root plus entrypoint.
   - This should include the lightweight CLI/bootstrap helpers such as `RuntimeCliOptions`, `parse_runtime_cli_options`, `resource_path`, storage-root resolution/default-path helpers, and certificate-install mode orchestration, grouped into modules that make dependency sense.
   - Keep Windows-specific behavior the same: admin detection/prompting, writable storage-root checks, and icon/resource resolution must still work for both script and packaged execution.
   - Update imports and call sites so the entrypoint remains small and readable.
   - Validate with diagnostics and `python -m compileall ARK-Ascended-Server-Manager.py asa_manager`.
   - Commit the code plus this checklist update in one commit.

6. [ ] Extract the remaining app-shell UI support helpers into a dedicated shell-support module
   - Move the remaining non-trivial UI helper methods out of `ServerManagerApp` where doing so reduces shell size without obscuring behavior.
   - Candidate responsibilities include status/banner helpers, backup-status label syncing, map-mode syncing, Explorer/folder-open helpers, and the console-log filter helpers.
   - The resulting module can be a UI controller or support module, but it should leave `ServerManagerApp` acting mainly as the composition root and event-surface instead of a container for generic helper logic.
   - Avoid changing widget layout or user-facing behavior beyond what is necessary for the extraction.
   - Validate with diagnostics and `python -m compileall ARK-Ascended-Server-Manager.py asa_manager`.
   - Commit the code plus this checklist update in one commit.
