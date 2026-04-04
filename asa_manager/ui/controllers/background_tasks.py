from __future__ import annotations

from queue import Empty, SimpleQueue
import threading
from dataclasses import dataclass
from datetime import datetime, time as dt_time
from typing import Callable, Optional

from tkinter import messagebox

from asa_manager.domain.models import AppConfig
from asa_manager.domain.schedule import next_scheduled_datetime, parse_time_hhmm
from asa_manager.ui.controllers.protocols import BackgroundTaskApp


@dataclass(frozen=True)
class BackgroundTaskDeps:
    collect_vars_to_cfg: Callable[[], AppConfig]
    save_active_server_config: Callable[[AppConfig], None]
    default_schedule_time: str


class BackgroundTaskController:
    UI_FLUSH_INTERVAL_MS = 25

    def __init__(self, app: BackgroundTaskApp, deps: BackgroundTaskDeps):
        self.app = app
        self.deps = deps
        self._auto_update_thread: Optional[threading.Thread] = None
        self._auto_update_stop = threading.Event()
        self._auto_backup_thread: Optional[threading.Thread] = None
        self._auto_backup_stop = threading.Event()
        self._auto_backup_signature: Optional[tuple[bool, int]] = None
        self._ui_queue: SimpleQueue[Callable[[], None]] = SimpleQueue()
        self._ui_flush_scheduled = False
        self._start_ui_dispatcher()

    def _start_ui_dispatcher(self) -> None:
        if self._ui_flush_scheduled:
            return
        self._ui_flush_scheduled = True
        try:
            self.app.root.after(self.UI_FLUSH_INTERVAL_MS, self._flush_ui_queue)
        except Exception:
            self._ui_flush_scheduled = False

    def _flush_ui_queue(self) -> None:
        try:
            while True:
                fn = self._ui_queue.get_nowait()
                fn()
        except Empty:
            pass
        except Exception:
            pass

        try:
            self.app.root.after(self.UI_FLUSH_INTERVAL_MS, self._flush_ui_queue)
        except Exception:
            self._ui_flush_scheduled = False

    def ui(self, fn: Callable[[], None]) -> None:
        try:
            self._ui_queue.put_nowait(fn)
        except Exception:
            pass

    def run_task(self, name: str, fn: Callable[[], None]) -> None:
        if self.app._is_busy():
            return

        self.app._set_busy(True)

        def worker() -> None:
            failed = False
            try:
                self.app.logger.info(f"=== {name} started ===")
                fn()
                self.app.logger.info(f"=== {name} completed ===")
            except Exception as e:
                failed = True
                err = str(e)
                self.app.logger.error(f"{name} failed: {err}")

                def show_error() -> None:
                    self.app._set_busy(False)
                    messagebox.showerror(name, err)

                self.ui(show_error)
            finally:
                if not failed:
                    self.ui(lambda: self.app._set_busy(False))

        threading.Thread(target=worker, daemon=True).start()

    def sync_auto_update_scheduler(self) -> None:
        try:
            self.app.cfg = self.deps.collect_vars_to_cfg()
            self.deps.save_active_server_config(self.app.cfg)
        except Exception:
            return

        enabled = bool(self.app.cfg.auto_update_restart)
        if enabled:
            if self._auto_update_thread is not None and self._auto_update_thread.is_alive():
                self._auto_update_stop.set()
            self._auto_update_stop.clear()
            self._auto_update_thread = threading.Thread(target=self.auto_update_loop, daemon=True)
            self._auto_update_thread.start()
            self.app.logger.info("Auto Update & Restart scheduler enabled.")
        elif not enabled and self._auto_update_thread is not None:
            self._auto_update_stop.set()
            self.app.logger.info("Auto Update & Restart scheduler disabled.")

    def sync_auto_backup_scheduler(self) -> None:
        cfg = self.app.cfg
        try:
            cfg = self.deps.collect_vars_to_cfg()
            self.deps.save_active_server_config(cfg)
            self.app.cfg = cfg
        except Exception as exc:
            self.app.logger.info(f"Automatic backup scheduler using last valid config: {exc}")

        enabled = bool(getattr(cfg, "auto_backup_enabled", False))
        interval_min = int(getattr(cfg, "auto_backup_interval_min", 0) or 0)
        running = self.app._is_server_running()
        if not enabled or not running:
            had_thread = self._auto_backup_thread is not None and self._auto_backup_thread.is_alive()
            self._auto_backup_stop.set()
            self._auto_backup_thread = None
            self._auto_backup_signature = None
            if had_thread:
                self.app.logger.info("Automatic backup scheduler disabled.")
            return

        if interval_min < 1:
            had_thread = self._auto_backup_thread is not None and self._auto_backup_thread.is_alive()
            self._auto_backup_stop.set()
            self._auto_backup_thread = None
            self._auto_backup_signature = None
            if had_thread:
                self.app.logger.info("Automatic backup scheduler disabled: invalid interval.")
            return

        signature = (enabled, interval_min)
        if (
            self._auto_backup_thread is not None
            and self._auto_backup_thread.is_alive()
            and self._auto_backup_signature == signature
        ):
            return

        if self._auto_backup_thread is not None and self._auto_backup_thread.is_alive():
            self._auto_backup_stop.set()

        stop_event = threading.Event()
        self._auto_backup_stop = stop_event
        self._auto_backup_signature = signature
        self.app.logger.info("Automatic backup interval applied: %s minutes.", interval_min)
        self._auto_backup_thread = threading.Thread(target=lambda: self.auto_backup_loop(stop_event), daemon=True)
        self._auto_backup_thread.start()

    def _wait_for_auto_backup_interval(self, stop_event: threading.Event, *, interval_seconds: float) -> bool:
        remaining = max(1.0, float(interval_seconds))
        while remaining > 0:
            step = min(1.0, remaining)
            if stop_event.wait(timeout=step):
                return False
            if not self.app._is_server_running():
                self.app.logger.info("Automatic backup scheduler stopping: server is not running.")
                return False
            if not self.app._is_server_ready_for_players():
                self.app.logger.info("Automatic backup scheduler stopping: server is no longer ready for players.")
                return False
            remaining -= step
        return True

    def auto_backup_loop(self, stop_event: Optional[threading.Event] = None) -> None:
        active_stop_event = stop_event or self._auto_backup_stop
        while not active_stop_event.is_set():
            if not self.app._is_server_running():
                self.app.logger.info("Automatic backup scheduler stopping: server is not running.")
                return

            if not self.app._is_server_ready_for_players():
                self.app.logger.info("Automatic backup scheduler pending server readiness.")
                while not active_stop_event.is_set():
                    if not self.app._is_server_running():
                        self.app.logger.info("Automatic backup scheduler stopping: server is not running.")
                        return
                    if self.app._wait_for_server_ready_for_players(timeout=1.0):
                        self.app.logger.info("Automatic backup scheduler detected server readiness.")
                        break
                if active_stop_event.is_set():
                    return

            interval_min = int(getattr(self.app.cfg, "auto_backup_interval_min", 0) or 0)
            if interval_min < 1:
                self.app.logger.info("Automatic backup scheduler disabled: invalid interval.")
                return

            self.app.logger.info(
                "Automatic backup countdown started: %s minutes.",
                interval_min,
            )

            if not self._wait_for_auto_backup_interval(active_stop_event, interval_seconds=interval_min * 60):
                return

            if active_stop_event.is_set():
                return

            if not self.app._is_server_running():
                self.app.logger.info("Automatic backup skipped: server is not running.")
                return

            if not self.app._is_server_ready_for_players():
                self.app.logger.info("Automatic backup skipped: server is not ready for players.")
                return

            if self.app._is_busy():
                self.app.logger.info("Automatic backup skipped: app is busy.")
                continue

            player_count: Optional[int] = None
            if bool(getattr(self.app.cfg, "enable_rcon", False)):
                try:
                    player_count = self.app._get_online_player_count(timeout=6.0)
                except Exception as exc:
                    self.app.logger.info(
                        "Automatic backup player query failed; proceeding with backup: %s",
                        exc,
                    )

            if player_count == 0:
                self.app.logger.info("Automatic backup skipped: zero players online.")
                continue

            self.app.logger.info("Automatic backup trigger reached -> Backup Now.")
            self.ui(self.app.backup_now)

    def auto_update_loop(self) -> None:
        while not self._auto_update_stop.is_set():
            schedule_time = parse_time_hhmm(self.app.cfg.auto_update_time or self.deps.default_schedule_time) or parse_time_hhmm(
                self.deps.default_schedule_time
            )
            if schedule_time is None:
                schedule_time = dt_time(hour=3, minute=0)
            now = datetime.now()
            next_run = next_scheduled_datetime(now, schedule_time)
            wait_sec = max(1.0, (next_run - now).total_seconds())
            if self._auto_update_stop.wait(timeout=wait_sec):
                return

            if self._auto_update_stop.is_set():
                return

            if self.app._is_busy():
                self.app.logger.info("Auto update skipped: app is busy.")
                continue

            self.app.logger.info("Auto update trigger reached -> Update & Restart (Safe).")
            self.ui(self.app.update_and_restart_safe)