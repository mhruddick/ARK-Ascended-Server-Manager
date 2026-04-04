from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Callable, Optional

from tkinter import filedialog

from asa_manager.ui.controllers.protocols import ShellSupportApp


@dataclass(frozen=True)
class ShellSupportDeps:
    app_name: str
    is_admin: Callable[[], bool]
    log_file_name: str
    map_custom_sentinel: str
    open_folder: Callable[[Path], None]
    server_config_dir: Callable[[Path], Path]
    server_config_path: Callable[[Path, str], Path]


class ShellSupportController:
    def __init__(self, app: ShellSupportApp, deps: ShellSupportDeps):
        self.app = app
        self.deps = deps
        self._suppress_ga_console = True

    def sync_console_log_filter_state(self) -> None:
        try:
            self._suppress_ga_console = bool(self.app.var_hide_gameanalytics_console_logs.get())
        except Exception:
            self._suppress_ga_console = True

    def drop_console_message(self, message: str) -> bool:
        if not self._suppress_ga_console:
            return False

        s = (message or "").strip()
        if not s:
            return False

        if "GameAnalytics" in s:
            return True

        return False

    def set_status(self, text: str) -> None:
        self.app.var_status.set(text)

    def status_timestamp(self) -> str:
        return datetime.now().strftime("%H:%M:%S")

    def set_backup_status(self, backup_path: Optional[Path], label: str) -> None:
        if backup_path:
            self.set_status(f"{label}: {backup_path.name}")
        else:
            self.set_status(f"{label}: skipped (Saved folder missing)")

    def sync_backup_label_texts(self) -> None:
        backup_enabled = bool(self.app.var_backup_on_stop.get())
        auto_update_text = "Auto Update & Restart"
        if backup_enabled:
            auto_update_text += " (Backup on Stop)"
        update_restart_text = "Update / Restart (Safe)"
        if backup_enabled:
            update_restart_text += " + Backup"
        try:
            self.app.chk_auto_update_restart.configure(text=auto_update_text)
        except Exception:
            pass
        try:
            self.app.btn_update_restart.configure(text=update_restart_text)
        except Exception:
            pass

    def sync_auto_backup_input_state(self) -> None:
        enabled = bool(self.app.var_auto_backup_enabled.get())
        try:
            self.app.ent_auto_backup_interval.configure(state=("normal" if enabled else "disabled"))
        except Exception:
            pass

    def write_banner(self) -> None:
        server_cfg_path = self.deps.server_config_path(self.app.app_base, self.app.active_server_id)
        self.app.logger.info(
            f"{self.deps.app_name} started | Admin={self.deps.is_admin()} | GlobalConfig={self.app.global_config_path} | ServerConfig={server_cfg_path}"
        )
        self.app.logger.info(f"Logs: {self.app.log_dir / self.deps.log_file_name}")
        self.set_status("Ready")

    def sync_map_mode(self) -> None:
        choice = self.app.var_map_preset.get()
        if choice == self.deps.map_custom_sentinel:
            self.app.ent_map_custom.configure(state="normal")
        else:
            self.app.var_map_custom.set(choice)
            self.app.ent_map_custom.configure(state="disabled")

    def browse_steamcmd(self) -> None:
        path = filedialog.askdirectory(title="Select SteamCMD directory")
        if path:
            self.app.var_steamcmd_dir.set(path)

    def browse_server_dir(self) -> None:
        path = filedialog.askdirectory(title="Select ARK server install directory")
        if path:
            self.app.var_server_dir.set(path)

    def browse_backup_dir(self) -> None:
        path = filedialog.askdirectory(title="Select backup target directory")
        if path:
            self.app.var_backup_dir.set(path)

    def browse_cluster_dir(self) -> None:
        path = filedialog.askdirectory(title="Select ClusterDirOverride directory")
        if path:
            self.app.var_cluster_dir_override.set(path)

    def open_server_config_dir(self) -> None:
        self.deps.open_folder(self.deps.server_config_dir(Path(self.app.cfg.server_dir)))

    def open_app_folder(self) -> None:
        self.deps.open_folder(self.app.app_base)


__all__ = ["ShellSupportController", "ShellSupportDeps"]