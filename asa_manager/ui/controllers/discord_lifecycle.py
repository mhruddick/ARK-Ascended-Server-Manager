from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Optional

from asa_manager.domain.models import AppConfig
from asa_manager.domain.paths import server_discord_state_path
from asa_manager.services.discord_notifications import DiscordNotificationCoordinator
from asa_manager.ui.controllers.protocols import DiscordLifecycleApp


@dataclass(frozen=True)
class DiscordLifecycleDeps:
    collect_vars_to_cfg: Callable[[], AppConfig]
    save_active_server_config: Callable[[AppConfig], None]
    open_in_explorer: Callable[[Path, bool], None]
    run_task: Callable[[str, Callable[[], None]], None]
    run_rcon: Callable[[str, float], str]


class DiscordLifecycleController:
    def __init__(self, app: DiscordLifecycleApp, deps: DiscordLifecycleDeps):
        self.app = app
        self.deps = deps
        self._coordinator: Optional[DiscordNotificationCoordinator] = None
        self._server_id: Optional[str] = None

    def get_coordinator(self) -> DiscordNotificationCoordinator:
        server_id = self.app.active_server_id
        if not self._coordinator or self._server_id != server_id:
            self._coordinator = DiscordNotificationCoordinator(
                server_discord_state_path(self.app.app_base, server_id),
                server_id,
                self.app.logger,
                self.deps.run_rcon,
            )
            self._server_id = server_id
        self._coordinator.update_config(self.app.cfg)
        return self._coordinator

    def update_config(self) -> None:
        if self._coordinator:
            self._coordinator.update_config(self.app.cfg)

    def start_notifications(self, pid: int) -> None:
        if not self.app.cfg.discord_enable:
            return
        coordinator = self.get_coordinator()
        coordinator.start_instance(self.app.cfg, pid)
        coordinator.start_polling(self.app.cfg)

    def request_stop(self) -> None:
        if not self.app.cfg.discord_enable:
            return
        coordinator = self.get_coordinator()
        coordinator.request_stop()

    def stop_notifications(self, requested: bool, exit_code: Optional[int] = None) -> None:
        if not self.app.cfg.discord_enable:
            return
        coordinator = self.get_coordinator()
        coordinator.notify_stop(self.app.cfg, requested=requested, exit_code=exit_code)
        coordinator.stop_polling()

    def send_test(self) -> None:
        def job() -> None:
            self.app.cfg = self.deps.collect_vars_to_cfg()
            self.deps.save_active_server_config(self.app.cfg)
            coordinator = self.get_coordinator()
            coordinator.send_test(self.app.cfg)

        self.deps.run_task("Discord Test", job)

    def open_state_folder(self) -> None:
        path = server_discord_state_path(self.app.app_base, self.app.active_server_id)
        self.deps.open_in_explorer(path, True)