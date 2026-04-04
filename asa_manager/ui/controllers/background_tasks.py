from __future__ import annotations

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
    def __init__(self, app: BackgroundTaskApp, deps: BackgroundTaskDeps):
        self.app = app
        self.deps = deps
        self._auto_update_thread: Optional[threading.Thread] = None
        self._auto_update_stop = threading.Event()

    def ui(self, fn: Callable[[], None]) -> None:
        try:
            self.app.root.after(0, fn)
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