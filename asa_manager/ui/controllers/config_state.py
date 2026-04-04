from __future__ import annotations

import copy
import os
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, FrozenSet, Optional

from tkinter import filedialog, messagebox, simpledialog

from asa_manager.domain.defaults import DEFAULT_RCON_SAVED_COMMANDS
from asa_manager.domain.models import AppConfig, GlobalConfig, ServerRef
from asa_manager.domain.paths import BACKUP_DIR_NAME, server_config_path, server_lock_path
from asa_manager.domain.schedule import normalize_time_hhmm, parse_time_hhmm
from asa_manager.persistence.config_store import ServerConfigStore
from asa_manager.services.profile_ports import ProfilePortService
from asa_manager.ui.controllers.protocols import ConfigStateApp


@dataclass(frozen=True)
class ConfigStateDeps:
    autosave_debounce_ms: int
    default_map: str
    default_max_players: int
    default_port: int
    default_query_port: int
    default_rcon_host: str
    default_rcon_port: int
    default_schedule_time: str
    default_server_name: str
    map_custom_sentinel: str
    map_presets: FrozenSet[str]
    default_server_dir: Callable[[], str]
    default_steamcmd_dir: Callable[[], str]
    safe_int: Callable[[Any, int], int]
    profile_ports: ProfilePortService
    default_rcon_saved_commands: tuple[str, ...] = DEFAULT_RCON_SAVED_COMMANDS


class ConfigStateController:
    def __init__(self, app: ConfigStateApp, deps: ConfigStateDeps):
        self.app = app
        self.deps = deps

    def initialize_profiles(self) -> None:
        if not self.app.global_cfg.servers:
            self.create_default_server_profile()
            return

        self.select_active_server_from_global()

    def create_default_server_profile(self) -> None:
        server_id = str(uuid.uuid4())
        cfg = AppConfig()
        server_ref = ServerRef(id=server_id, display_name="Server 1", server_dir=cfg.server_dir)
        self.app.global_cfg.servers.append(server_ref)
        self.app.global_cfg.last_selected_server_id = server_id
        self.app._global_migrated = True

        self.app.server_store = ServerConfigStore(
            server_config_path(self.app.app_base, server_id),
            server_lock_path(self.app.app_base, server_id),
        )
        try:
            self.app.server_store.save_new(cfg)
            self.app._server_migrated = True
        except FileExistsError:
            pass
        self.app.cfg = cfg
        self.app.active_server_id = server_id

    def select_active_server_from_global(self) -> None:
        server_ids = [ref.id for ref in self.app.global_cfg.servers]
        if not server_ids:
            self.create_default_server_profile()
            return

        selected = self.app.global_cfg.last_selected_server_id
        if selected not in server_ids:
            selected = server_ids[0]
            self.app.global_cfg.last_selected_server_id = selected
            self.app._global_migrated = True

        self.app.active_server_id = selected
        self.load_active_server_config(selected)

    def load_active_server_config(self, server_id: str) -> None:
        ref = self.deps.profile_ports.server_ref_by_id(self.app.global_cfg, server_id)
        if not ref:
            self.create_default_server_profile()
            return

        store = ServerConfigStore(
            server_config_path(self.app.app_base, server_id),
            server_lock_path(self.app.app_base, server_id),
        )
        res = store.load()
        cfg = res.cfg
        self.app._server_migrated = res.migrated
        self.app._server_warnings = res.warnings

        if ref.server_dir:
            cfg.server_dir = ref.server_dir
        elif cfg.server_dir:
            ref.server_dir = cfg.server_dir
            self.app._global_migrated = True

        self.app.server_store = store
        self.app.cfg = cfg

    def save_active_server_config(self, cfg: AppConfig) -> None:
        if not self.app.server_store:
            raise RuntimeError("Server config store not initialized.")

        ref = self.deps.profile_ports.server_ref_by_id(self.app.global_cfg, self.app.active_server_id)
        if not ref:
            raise RuntimeError("Active server profile is missing.")

        if self.deps.profile_ports.server_dir_in_use(
            self.app.global_cfg,
            cfg.server_dir,
            exclude_id=self.app.active_server_id,
        ):
            pass

        self.app.server_store.save(cfg)
        if ref and ref.server_dir != cfg.server_dir:
            ref.server_dir = cfg.server_dir
            self.app.global_store.save(self.app.global_cfg)

    def save_global_config(self, cfg: Optional[GlobalConfig] = None) -> None:
        self.app.global_cfg = cfg or self.app.global_cfg
        self.app.global_store.save(self.app.global_cfg)

    def refresh_server_selector(self, selected_id: Optional[str] = None) -> None:
        refs = self.app.global_cfg.servers
        self.app._server_id_order = [ref.id for ref in refs]
        labels = [ref.display_name or ref.id for ref in refs]
        try:
            self.app.cmb_server_profile.configure(values=labels)
        except Exception:
            pass

        if not refs:
            self.app.var_server_profile.set("")
            return

        target_id = selected_id or self.app.active_server_id or refs[0].id
        if target_id not in self.app._server_id_order:
            target_id = refs[0].id

        idx = self.app._server_id_order.index(target_id)
        try:
            self.app.cmb_server_profile.current(idx)
        except Exception:
            self.app.var_server_profile.set(labels[idx])

    def on_server_profile_selected(self) -> None:
        try:
            idx = self.app.cmb_server_profile.current()
        except Exception:
            return
        if idx < 0 or idx >= len(getattr(self.app, "_server_id_order", [])):
            return
        server_id = self.app._server_id_order[idx]
        self.switch_server_profile(server_id)

    def switch_server_profile(self, server_id: str) -> None:
        if server_id == self.app.active_server_id:
            return
        if self.app._is_server_running():
            messagebox.showwarning("Server running", "Stop the server before switching profiles.")
            self.refresh_server_selector(self.app.active_server_id)
            return

        try:
            self.app.cfg = self.collect_vars_to_cfg()
            self.save_active_server_config(self.app.cfg)
            self.app.global_cfg = self.collect_vars_to_global_cfg()
            self.save_global_config(self.app.global_cfg)
        except Exception as e:
            messagebox.showerror("Switch profile", str(e))
            self.refresh_server_selector(self.app.active_server_id)
            return

        self.app.active_server_id = server_id
        self.app.global_cfg.last_selected_server_id = server_id
        self.save_global_config(self.app.global_cfg)

        self.load_active_server_config(server_id)
        self.app._autosave_guard = True
        self.apply_cfg_to_vars(self.app.cfg)
        self.app._autosave_guard = False
        self.app._sync_map_mode()
        self.app._reset_ini_state()

    def add_server_profile(self) -> None:
        display_name = simpledialog.askstring("New Server Profile", "Display name:", initialvalue="New Server")
        if not display_name:
            return

        new_dir = filedialog.askdirectory(
            title="Select ARK server install directory for this NEW profile",
            mustexist=False,
        )
        if not new_dir:
            return

        new_dir = str(Path(new_dir).resolve())

        if self.deps.profile_ports.server_dir_in_use(self.app.global_cfg, new_dir):
            ok = messagebox.askyesno(
                "New Server Profile",
                "This server install directory is already used by another profile.\n"
                "Use the same install directory anyway?\n\n"
                "Note: Make sure each profile uses unique ports.",
            )
            if not ok:
                return

        try:
            cfg = self.collect_vars_to_cfg()
        except Exception:
            cfg = AppConfig()

        cfg.server_dir = new_dir
        cfg.server_name = display_name.strip() or cfg.server_name or self.deps.default_server_name

        try:
            self.deps.profile_ports.auto_assign_ports(self.app.global_cfg, cfg, stride=10, max_tries=300)
        except Exception as e:
            messagebox.showerror("New Server Profile", f"Port auto-detection failed: {e}")
            return

        server_id = str(uuid.uuid4())
        new_store = ServerConfigStore(
            server_config_path(self.app.app_base, server_id),
            server_lock_path(self.app.app_base, server_id),
        )
        try:
            new_store.save_new(cfg)
        except FileExistsError:
            messagebox.showerror("New Server Profile", "Refusing to overwrite an existing server config.")
            return

        self.app.global_cfg.servers.append(
            ServerRef(id=server_id, display_name=display_name.strip(), server_dir=cfg.server_dir)
        )
        self.app.global_cfg.last_selected_server_id = server_id
        self.save_global_config(self.app.global_cfg)

        self.app.active_server_id = server_id
        self.app.server_store = new_store
        self.app.cfg = cfg
        self.refresh_server_selector(server_id)
        self.app._autosave_guard = True
        self.apply_cfg_to_vars(self.app.cfg)
        self.app._autosave_guard = False
        self.app._reset_ini_state()

    def rename_server_profile(self) -> None:
        ref = self.deps.profile_ports.server_ref_by_id(self.app.global_cfg, self.app.active_server_id)
        if not ref:
            return
        new_name = simpledialog.askstring(
            "Rename Server Profile",
            "Display name:",
            initialvalue=ref.display_name,
        )
        if not new_name:
            return
        ref.display_name = new_name.strip()
        self.save_global_config(self.app.global_cfg)
        self.refresh_server_selector(self.app.active_server_id)

    def remove_server_profile(self) -> None:
        if self.app._is_server_running():
            messagebox.showwarning("Remove Profile", "Stop the server before removing a profile.")
            return
        if len(self.app.global_cfg.servers) <= 1:
            messagebox.showwarning("Remove Profile", "At least one server profile must exist.")
            return
        ref = self.deps.profile_ports.server_ref_by_id(self.app.global_cfg, self.app.active_server_id)
        if not ref:
            return
        if not messagebox.askyesno(
            "Remove Profile",
            f"Remove profile '{ref.display_name}'?\nFiles on disk will be kept.",
        ):
            return

        self.app.global_cfg.servers = [r for r in self.app.global_cfg.servers if r.id != ref.id]
        self.app.active_server_id = self.app.global_cfg.servers[0].id
        self.app.global_cfg.last_selected_server_id = self.app.active_server_id
        self.save_global_config(self.app.global_cfg)

        self.load_active_server_config(self.app.active_server_id)
        self.refresh_server_selector(self.app.active_server_id)
        self.app._autosave_guard = True
        self.apply_cfg_to_vars(self.app.cfg)
        self.app._autosave_guard = False
        self.app._reset_ini_state()

    def mods_text_set(self, csv: str) -> None:
        self.app.txt_mods.delete("1.0", "end")
        self.app.txt_mods.insert("end", (csv or "").strip())

    def mods_text_get(self) -> str:
        raw = self.app.txt_mods.get("1.0", "end").strip()
        if not raw:
            return ""
        items: list[str] = []
        for line in raw.replace("\r", "\n").split("\n"):
            for tok in line.split(","):
                t = tok.strip()
                if t:
                    items.append(t)
        return ",".join(items)

    def apply_global_cfg_to_vars(self, cfg: GlobalConfig) -> None:
        self.app.var_steamcmd_dir.set(cfg.steamcmd_dir)
        self.app.var_auto_start_on_launch.set(cfg.start_on_startup)

    def apply_cfg_to_vars(self, cfg: AppConfig) -> None:
        self.app.var_server_dir.set(cfg.server_dir)

        if cfg.map_name in self.deps.map_presets:
            self.app.var_map_preset.set(cfg.map_name)
            self.app.var_map_custom.set(cfg.map_name)
        else:
            self.app.var_map_preset.set(self.deps.map_custom_sentinel)
            self.app.var_map_custom.set(cfg.map_name)

        self.app.var_server_name.set(cfg.server_name)
        self.app.var_port.set(str(cfg.port))
        self.app.var_query_port.set(str(cfg.query_port))
        self.app.var_max_players.set(str(cfg.max_players))

        self.app.var_server_platform_crossplay.set(cfg.server_platform.strip() == "PC+XSX+WINGDK")

        self.app.var_join_password.set(cfg.join_password)
        self.app.var_admin_password.set(cfg.admin_password)

        self.app.var_enable_battleye.set(cfg.enable_battleye)
        self.app.var_automanaged_mods.set(cfg.automanaged_mods)
        self.app.var_validate_on_update.set(cfg.validate_on_update)

        self.mods_text_set(cfg.mods)

        self.app.var_enable_rcon.set(cfg.enable_rcon)
        self.app.var_rcon_host.set(cfg.rcon_host)
        self.app.var_rcon_port.set(str(cfg.rcon_port))

        self.app.var_discord_enable.set(cfg.discord_enable)
        self.app.var_discord_webhook_url.set(cfg.discord_webhook_url)
        poll_min = max(1, int(int(cfg.discord_poll_interval_sec) / 60)) if cfg.discord_poll_interval_sec else 5
        self.app.var_discord_poll_interval_min.set(str(poll_min))
        self.app.var_discord_notify_start.set(cfg.discord_notify_start)
        self.app.var_discord_notify_stop.set(cfg.discord_notify_stop)
        self.app.var_discord_notify_join.set(cfg.discord_notify_join)
        self.app.var_discord_notify_leave.set(cfg.discord_notify_leave)
        self.app.var_discord_notify_crash.set(cfg.discord_notify_crash)
        self.app.var_discord_include_player_id.set(cfg.discord_include_player_id)
        self.app.var_discord_mention_mode.set(cfg.discord_mention_mode or "name")
        self.app.var_discord_mention_map_json.set(cfg.discord_mention_map_json)

        self.app.var_backup_on_stop.set(cfg.backup_on_stop)
        self.app.var_auto_backup_enabled.set(bool(cfg.auto_backup_enabled))
        self.app.var_auto_backup_interval_min.set(str(max(1, int(cfg.auto_backup_interval_min or 0))))
        backup_dir = (cfg.backup_dir or "").strip()
        default_backup_dir = str(self.app.app_base / BACKUP_DIR_NAME)
        if backup_dir and os.path.normcase(os.path.normpath(backup_dir)) == os.path.normcase(os.path.normpath(default_backup_dir)):
            backup_dir = ""
        self.app.var_backup_dir.set(backup_dir)
        self.app.var_backup_retention.set(str(cfg.backup_retention))
        self.app._sync_auto_backup_input_state()

        self.app.var_auto_update_restart.set(cfg.auto_update_restart)
        self.app.var_auto_update_time.set(cfg.auto_update_time or self.deps.default_schedule_time)
        self.app.var_update_on_startup.set(cfg.update_on_startup)

        self.app.var_hide_gameanalytics_console_logs.set(bool(cfg.hide_gameanalytics_console_logs))
        self.app._sync_console_log_filter_state()

        self.app.var_cluster_enable.set(cfg.cluster_enable)
        self.app.var_cluster_id.set(cfg.cluster_id)
        self.app.var_cluster_custom_path_enable.set(cfg.cluster_custom_path_enable)
        self.app.var_cluster_dir_override.set(cfg.cluster_dir_override)
        self.app.var_no_transfer_from_filtering.set(cfg.no_transfer_from_filtering)
        self.app.var_alt_save_directory_name.set(cfg.alt_save_directory_name)

        self.app.var_dino_mode.set(cfg.dino_mode)

        self.app.var_log_servergamelog.set(cfg.log_servergamelog)
        self.app.var_log_servergamelogincludetribelogs.set(cfg.log_servergamelogincludetribelogs)
        self.app.var_log_serverrconoutputtribelogs.set(cfg.log_serverrconoutputtribelogs)

        self.app.var_m_disablecustomcosmetics.set(cfg.mech_disablecustomcosmetics)
        self.app.var_m_autodestroystructures.set(cfg.mech_autodestroystructures)
        self.app.var_m_forcerespawndinos.set(cfg.mech_forcerespawndinos)
        self.app.var_m_nowildbabies.set(cfg.mech_nowildbabies)
        self.app.var_m_forceallowcaveflyers.set(cfg.mech_forceallowcaveflyers)
        self.app.var_m_disabledinonetrangescaling.set(cfg.mech_disabledinonetrangescaling)
        self.app.var_m_unstasisdinoobstructioncheck.set(cfg.mech_unstasisdinoobstructioncheck)
        self.app.var_m_alwaystickdedicatedskeletalmeshes.set(cfg.mech_alwaystickdedicatedskeletalmeshes)
        self.app.var_m_disablecharactertracker.set(cfg.mech_disablecharactertracker)
        self.app.var_m_useservernetspeedcheck.set(cfg.mech_useservernetspeedcheck)
        self.app.var_m_stasiskeepcontrollers.set(cfg.mech_stasiskeepcontrollers)
        self.app.var_m_ignoredupeditems.set(cfg.mech_ignoredupeditems)

        self.app.var_custom_start_args.set(cfg.custom_start_args)

        self.app._rcon_refresh_saved(cfg)

    def collect_vars_to_cfg(self) -> AppConfig:
        cfg = copy.deepcopy(self.app.cfg) if isinstance(self.app.cfg, AppConfig) else AppConfig()
        cfg.schema_version = AppConfig().schema_version
        cfg.server_dir = self.app.var_server_dir.get().strip() or self.deps.default_server_dir()

        cfg.map_name = self.app.var_map_custom.get().strip() or self.deps.default_map
        cfg.server_name = self.app.var_server_name.get().strip() or self.deps.default_server_name

        cfg.port = self.deps.safe_int(self.app.var_port.get(), self.deps.default_port) or self.deps.default_port
        cfg.query_port = self.deps.safe_int(self.app.var_query_port.get(), self.deps.default_query_port) or self.deps.default_query_port
        cfg.max_players = self.deps.safe_int(self.app.var_max_players.get(), self.deps.default_max_players) or self.deps.default_max_players

        cfg.server_platform = "PC+XSX+WINGDK" if bool(self.app.var_server_platform_crossplay.get()) else ""

        cfg.join_password = (self.app.var_join_password.get() or "").strip()
        cfg.admin_password = (self.app.var_admin_password.get() or "").strip()

        cfg.enable_battleye = bool(self.app.var_enable_battleye.get())
        cfg.automanaged_mods = bool(self.app.var_automanaged_mods.get())
        cfg.validate_on_update = bool(self.app.var_validate_on_update.get())

        cfg.mods = self.mods_text_get()

        cfg.enable_rcon = bool(self.app.var_enable_rcon.get())
        cfg.rcon_host = self.app.var_rcon_host.get().strip() or self.deps.default_rcon_host
        cfg.rcon_port = self.deps.safe_int(self.app.var_rcon_port.get(), self.deps.default_rcon_port) or self.deps.default_rcon_port

        cfg.discord_enable = bool(self.app.var_discord_enable.get())
        cfg.discord_webhook_url = self.app.var_discord_webhook_url.get().strip()
        poll_min = self.deps.safe_int(self.app.var_discord_poll_interval_min.get(), 5) or 5
        cfg.discord_poll_interval_sec = max(60, int(poll_min) * 60)
        cfg.discord_notify_start = bool(self.app.var_discord_notify_start.get())
        cfg.discord_notify_stop = bool(self.app.var_discord_notify_stop.get())
        cfg.discord_notify_join = bool(self.app.var_discord_notify_join.get())
        cfg.discord_notify_leave = bool(self.app.var_discord_notify_leave.get())
        cfg.discord_notify_crash = bool(self.app.var_discord_notify_crash.get())
        cfg.discord_include_player_id = bool(self.app.var_discord_include_player_id.get())
        cfg.discord_mention_mode = (self.app.var_discord_mention_mode.get() or "name").strip().lower()
        cfg.discord_mention_map_json = self.app.var_discord_mention_map_json.get().strip()
        if cfg.discord_mention_mode not in ("name", "mapping", "none"):
            cfg.discord_mention_mode = "name"

        cfg.backup_on_stop = bool(self.app.var_backup_on_stop.get())
        cfg.auto_backup_enabled = bool(self.app.var_auto_backup_enabled.get())
        current_auto_backup_interval = max(1, int(getattr(self.app.cfg, "auto_backup_interval_min", 30) or 30))
        raw_auto_backup_interval = self.app.var_auto_backup_interval_min.get().strip()
        if raw_auto_backup_interval:
            parsed_auto_backup_interval = self.deps.safe_int(raw_auto_backup_interval, 0)
            if parsed_auto_backup_interval > 0:
                cfg.auto_backup_interval_min = parsed_auto_backup_interval
            else:
                cfg.auto_backup_interval_min = 0 if cfg.auto_backup_enabled else current_auto_backup_interval
        else:
            cfg.auto_backup_interval_min = 0 if cfg.auto_backup_enabled else current_auto_backup_interval
        cfg.backup_dir = self.app.var_backup_dir.get().strip()
        cfg.backup_retention = self.deps.safe_int(self.app.var_backup_retention.get(), 20) or 20
        cfg.backup_include_configs = True

        cfg.auto_update_restart = bool(self.app.var_auto_update_restart.get())
        cfg.auto_update_time = normalize_time_hhmm(self.app.var_auto_update_time.get(), self.deps.default_schedule_time)
        cfg.update_on_startup = bool(self.app.var_update_on_startup.get())

        cfg.hide_gameanalytics_console_logs = bool(self.app.var_hide_gameanalytics_console_logs.get())

        cfg.cluster_enable = bool(self.app.var_cluster_enable.get())
        cfg.cluster_id = self.app.var_cluster_id.get().strip()
        cfg.cluster_custom_path_enable = bool(self.app.var_cluster_custom_path_enable.get())
        cfg.cluster_dir_override = self.app.var_cluster_dir_override.get().strip()
        cfg.no_transfer_from_filtering = bool(self.app.var_no_transfer_from_filtering.get())
        cfg.alt_save_directory_name = self.app.var_alt_save_directory_name.get().strip()

        cfg.dino_mode = self.app.var_dino_mode.get().strip()

        cfg.log_servergamelog = bool(self.app.var_log_servergamelog.get())
        cfg.log_servergamelogincludetribelogs = bool(self.app.var_log_servergamelogincludetribelogs.get())
        cfg.log_serverrconoutputtribelogs = bool(self.app.var_log_serverrconoutputtribelogs.get())

        cfg.mech_disablecustomcosmetics = bool(self.app.var_m_disablecustomcosmetics.get())
        cfg.mech_autodestroystructures = bool(self.app.var_m_autodestroystructures.get())
        cfg.mech_forcerespawndinos = bool(self.app.var_m_forcerespawndinos.get())
        cfg.mech_nowildbabies = bool(self.app.var_m_nowildbabies.get())
        cfg.mech_forceallowcaveflyers = bool(self.app.var_m_forceallowcaveflyers.get())
        cfg.mech_disabledinonetrangescaling = bool(self.app.var_m_disabledinonetrangescaling.get())
        cfg.mech_unstasisdinoobstructioncheck = bool(self.app.var_m_unstasisdinoobstructioncheck.get())
        cfg.mech_alwaystickdedicatedskeletalmeshes = bool(self.app.var_m_alwaystickdedicatedskeletalmeshes.get())
        cfg.mech_disablecharactertracker = bool(self.app.var_m_disablecharactertracker.get())
        cfg.mech_useservernetspeedcheck = bool(self.app.var_m_useservernetspeedcheck.get())
        cfg.mech_stasiskeepcontrollers = bool(self.app.var_m_stasiskeepcontrollers.get())
        cfg.mech_ignoredupeditems = bool(self.app.var_m_ignoredupeditems.get())

        cfg.custom_start_args = self.app.var_custom_start_args.get().strip()

        if not isinstance(cfg.rcon_saved_commands, list) or not cfg.rcon_saved_commands:
            cfg.rcon_saved_commands = list(self.deps.default_rcon_saved_commands)

        self.validate_cfg(cfg)
        return cfg

    def collect_vars_to_global_cfg(self) -> GlobalConfig:
        cfg = copy.deepcopy(self.app.global_cfg) if isinstance(self.app.global_cfg, GlobalConfig) else GlobalConfig()
        cfg.schema_version = GlobalConfig().schema_version
        cfg.steamcmd_dir = self.app.var_steamcmd_dir.get().strip() or self.deps.default_steamcmd_dir()
        cfg.start_on_startup = bool(self.app.var_auto_start_on_launch.get())
        self.validate_global_cfg(cfg)
        return cfg

    def validate_cfg(self, cfg: AppConfig) -> None:
        if not cfg.server_dir.strip():
            raise ValueError("Server directory is required.")
        if not cfg.map_name.strip():
            raise ValueError("Map name is required.")

        for name, port in (("Port", cfg.port), ("QueryPort", cfg.query_port), ("RCONPort", cfg.rcon_port)):
            if not (1 <= int(port) <= 65535):
                raise ValueError(f"{name} out of range (1..65535).")

        if not (1 <= int(cfg.max_players) <= 255):
            raise ValueError("MaxPlayers out of range (1..255).")

        if cfg.auto_backup_enabled and int(cfg.auto_backup_interval_min) < 1:
            raise ValueError("Automatic backup interval must be at least 1 minute.")

        if cfg.auto_update_restart and parse_time_hhmm(cfg.auto_update_time) is None:
            raise ValueError("Auto update time must be in HH:MM (24h) format.")

    def validate_global_cfg(self, cfg: GlobalConfig) -> None:
        if not cfg.steamcmd_dir.strip():
            raise ValueError("SteamCMD directory is required.")

    def hook_autosave(self) -> None:
        def on_change(*_: Any) -> None:
            if self.app._autosave_guard:
                return
            self.schedule_autosave()

        vars_to_watch = [
            self.app.var_steamcmd_dir,
            self.app.var_auto_start_on_launch,
            self.app.var_server_dir,
            self.app.var_map_preset,
            self.app.var_map_custom,
            self.app.var_server_name,
            self.app.var_port,
            self.app.var_query_port,
            self.app.var_max_players,
            self.app.var_server_platform_crossplay,
            self.app.var_join_password,
            self.app.var_admin_password,
            self.app.var_enable_battleye,
            self.app.var_automanaged_mods,
            self.app.var_validate_on_update,
            self.app.var_enable_rcon,
            self.app.var_rcon_host,
            self.app.var_rcon_port,
            self.app.var_discord_enable,
            self.app.var_discord_webhook_url,
            self.app.var_discord_poll_interval_min,
            self.app.var_discord_notify_start,
            self.app.var_discord_notify_stop,
            self.app.var_discord_notify_join,
            self.app.var_discord_notify_leave,
            self.app.var_discord_notify_crash,
            self.app.var_discord_include_player_id,
            self.app.var_discord_mention_mode,
            self.app.var_discord_mention_map_json,
            self.app.var_backup_on_stop,
            self.app.var_auto_backup_enabled,
            self.app.var_auto_backup_interval_min,
            self.app.var_backup_dir,
            self.app.var_backup_retention,
            self.app.var_auto_update_restart,
            self.app.var_auto_update_time,
            self.app.var_update_on_startup,
            self.app.var_hide_gameanalytics_console_logs,
            self.app.var_cluster_enable,
            self.app.var_cluster_id,
            self.app.var_cluster_custom_path_enable,
            self.app.var_cluster_dir_override,
            self.app.var_no_transfer_from_filtering,
            self.app.var_alt_save_directory_name,
            self.app.var_dino_mode,
            self.app.var_log_servergamelog,
            self.app.var_log_servergamelogincludetribelogs,
            self.app.var_log_serverrconoutputtribelogs,
            self.app.var_m_disablecustomcosmetics,
            self.app.var_m_autodestroystructures,
            self.app.var_m_forcerespawndinos,
            self.app.var_m_nowildbabies,
            self.app.var_m_forceallowcaveflyers,
            self.app.var_m_disabledinonetrangescaling,
            self.app.var_m_unstasisdinoobstructioncheck,
            self.app.var_m_alwaystickdedicatedskeletalmeshes,
            self.app.var_m_disablecharactertracker,
            self.app.var_m_useservernetspeedcheck,
            self.app.var_m_stasiskeepcontrollers,
            self.app.var_m_ignoredupeditems,
            self.app.var_custom_start_args,
        ]
        for var in vars_to_watch:
            try:
                var.trace_add("write", on_change)
            except Exception:
                pass

        self.app.txt_mods.bind(
            "<KeyRelease>",
            lambda _event: (None if self.app._autosave_guard else self.schedule_autosave()),
        )

        try:
            self.app.var_hide_gameanalytics_console_logs.trace_add(
                "write",
                lambda *_: self.app._sync_console_log_filter_state(),
            )
        except Exception:
            pass
        try:
            self.app.var_backup_on_stop.trace_add(
                "write",
                lambda *_: self.app._sync_backup_label_texts(),
            )
        except Exception:
            pass
        try:
            self.app.var_auto_backup_enabled.trace_add(
                "write",
                lambda *_: self.app._sync_auto_backup_input_state(),
            )
        except Exception:
            pass

    def schedule_autosave(self) -> None:
        if self.app._autosave_after_id:
            try:
                self.app.root.after_cancel(self.app._autosave_after_id)
            except Exception:
                pass
        self.app._autosave_after_id = self.app.root.after(self.deps.autosave_debounce_ms, self.autosave)

    def autosave(self) -> None:
        self.app._autosave_after_id = None
        if self.app._autosave_guard:
            return
        try:
            self.app.cfg = self.collect_vars_to_cfg()
            self.save_active_server_config(self.app.cfg)
            self.app.global_cfg = self.collect_vars_to_global_cfg()
            self.app.global_store.save(self.app.global_cfg)
            self.app._set_status(f"Auto-saved at {self.app._status_timestamp()}")
        except Exception as e:
            self.app.logger.info(f"Autosave skipped: {e}")
            self.app._set_status(f"Config invalid: {e}")

        self.app._sync_auto_update_scheduler()
        self.app._sync_auto_backup_scheduler()
        self.app._discord_update_config()