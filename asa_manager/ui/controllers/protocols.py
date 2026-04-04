from __future__ import annotations

from logging import Logger
from pathlib import Path
from typing import Dict, List, Optional, Protocol, Tuple

import tkinter as tk
from tkinter import ttk

from asa_manager.domain.models import AppConfig, GlobalConfig
from asa_manager.persistence.config_store import GlobalConfigStore, ServerConfigStore
from asa_manager.services.ini_staging import IniDocument, IniStagePaths


class ShellSupportApp(Protocol):
    app_base: Path
    active_server_id: str
    cfg: AppConfig
    logger: Logger
    global_config_path: Path
    log_dir: Path

    var_hide_gameanalytics_console_logs: tk.BooleanVar
    var_status: tk.StringVar
    var_backup_on_stop: tk.BooleanVar
    var_auto_backup_enabled: tk.BooleanVar
    var_map_preset: tk.StringVar
    var_map_custom: tk.StringVar
    var_steamcmd_dir: tk.StringVar
    var_server_dir: tk.StringVar
    var_backup_dir: tk.StringVar
    var_cluster_dir_override: tk.StringVar

    btn_update_restart: ttk.Button
    chk_auto_update_restart: ttk.Checkbutton
    ent_map_custom: ttk.Entry
    ent_auto_backup_interval: ttk.Entry


class BackgroundTaskApp(Protocol):
    root: tk.Tk
    logger: Logger
    cfg: AppConfig

    def _is_busy(self) -> bool: ...
    def _set_busy(self, busy: bool) -> None: ...
    def _is_server_running(self) -> bool: ...
    def _is_server_ready_for_players(self) -> bool: ...
    def _wait_for_server_ready_for_players(self, timeout: float) -> bool: ...
    def _get_online_player_count(self, timeout: float) -> int: ...
    def backup_now(self) -> None: ...
    def update_and_restart_safe(self) -> None: ...


class DiscordLifecycleApp(Protocol):
    app_base: Path
    active_server_id: str
    cfg: AppConfig
    logger: Logger


class ConfigStateApp(Protocol):
    root: tk.Tk
    app_base: Path
    global_store: GlobalConfigStore
    global_cfg: GlobalConfig
    active_server_id: str
    server_store: Optional[ServerConfigStore]
    cfg: AppConfig
    logger: Logger
    _global_migrated: bool
    _server_migrated: bool
    _server_warnings: List[str]
    _server_id_order: List[str]
    _autosave_after_id: Optional[str]
    _autosave_guard: bool

    var_server_profile: tk.StringVar
    var_steamcmd_dir: tk.StringVar
    var_server_dir: tk.StringVar
    var_map_preset: tk.StringVar
    var_map_custom: tk.StringVar
    var_server_name: tk.StringVar
    var_port: tk.StringVar
    var_query_port: tk.StringVar
    var_max_players: tk.StringVar
    var_server_platform_crossplay: tk.BooleanVar
    var_join_password: tk.StringVar
    var_admin_password: tk.StringVar
    var_enable_battleye: tk.BooleanVar
    var_automanaged_mods: tk.BooleanVar
    var_validate_on_update: tk.BooleanVar
    var_enable_rcon: tk.BooleanVar
    var_rcon_host: tk.StringVar
    var_rcon_port: tk.StringVar
    var_discord_enable: tk.BooleanVar
    var_discord_webhook_url: tk.StringVar
    var_discord_poll_interval_min: tk.StringVar
    var_discord_notify_start: tk.BooleanVar
    var_discord_notify_stop: tk.BooleanVar
    var_discord_notify_join: tk.BooleanVar
    var_discord_notify_leave: tk.BooleanVar
    var_discord_notify_crash: tk.BooleanVar
    var_discord_include_player_id: tk.BooleanVar
    var_discord_mention_mode: tk.StringVar
    var_discord_mention_map_json: tk.StringVar
    var_backup_on_stop: tk.BooleanVar
    var_auto_backup_enabled: tk.BooleanVar
    var_auto_backup_interval_min: tk.StringVar
    var_backup_dir: tk.StringVar
    var_backup_retention: tk.StringVar
    var_auto_update_restart: tk.BooleanVar
    var_auto_start_on_launch: tk.BooleanVar
    var_auto_update_time: tk.StringVar
    var_update_on_startup: tk.BooleanVar
    var_hide_gameanalytics_console_logs: tk.BooleanVar
    var_cluster_enable: tk.BooleanVar
    var_cluster_id: tk.StringVar
    var_cluster_custom_path_enable: tk.BooleanVar
    var_cluster_dir_override: tk.StringVar
    var_no_transfer_from_filtering: tk.BooleanVar
    var_alt_save_directory_name: tk.StringVar
    var_dino_mode: tk.StringVar
    var_log_servergamelog: tk.BooleanVar
    var_log_servergamelogincludetribelogs: tk.BooleanVar
    var_log_serverrconoutputtribelogs: tk.BooleanVar
    var_m_disablecustomcosmetics: tk.BooleanVar
    var_m_autodestroystructures: tk.BooleanVar
    var_m_forcerespawndinos: tk.BooleanVar
    var_m_nowildbabies: tk.BooleanVar
    var_m_forceallowcaveflyers: tk.BooleanVar
    var_m_disabledinonetrangescaling: tk.BooleanVar
    var_m_unstasisdinoobstructioncheck: tk.BooleanVar
    var_m_alwaystickdedicatedskeletalmeshes: tk.BooleanVar
    var_m_disablecharactertracker: tk.BooleanVar
    var_m_useservernetspeedcheck: tk.BooleanVar
    var_m_stasiskeepcontrollers: tk.BooleanVar
    var_m_ignoredupeditems: tk.BooleanVar
    var_custom_start_args: tk.StringVar

    cmb_server_profile: ttk.Combobox
    txt_mods: tk.Text

    def _is_server_running(self) -> bool: ...
    def _sync_map_mode(self) -> None: ...
    def _reset_ini_state(self) -> None: ...
    def _sync_console_log_filter_state(self) -> None: ...
    def _sync_backup_label_texts(self) -> None: ...
    def _sync_auto_backup_input_state(self) -> None: ...
    def _sync_auto_backup_scheduler(self) -> None: ...
    def _sync_auto_update_scheduler(self) -> None: ...
    def _discord_update_config(self) -> None: ...
    def _set_status(self, status: str) -> None: ...
    def _status_timestamp(self) -> str: ...
    def _rcon_refresh_saved(self, cfg: AppConfig) -> None: ...


class IniEditorApp(Protocol):
    root: tk.Tk
    app_base: Path
    active_server_id: str
    cfg: AppConfig
    logger: Logger
    _ini_loaded_target: Optional[str]
    _ini_paths_current: Optional[IniStagePaths]
    _ini_doc: Optional[IniDocument]
    _ini_items_index: Dict[str, int]
    _ini_apply_after_id: Optional[str]
    _ini_selected_line_idx: Optional[int]

    var_ini_filter: tk.StringVar
    var_ini_section: tk.StringVar
    var_ini_key: tk.StringVar
    var_ini_value: tk.StringVar
    var_ini_bool: tk.StringVar
    var_ini_scale: tk.DoubleVar
    var_ini_add_section: tk.StringVar
    var_ini_add_key: tk.StringVar
    var_ini_add_value: tk.StringVar

    lbl_ini_target: ttk.Label
    tree_ini: ttk.Treeview
    ent_ini_value: ttk.Entry
    cmb_ini_bool: ttk.Combobox
    scale_ini: ttk.Scale
    canvas_ticks: tk.Canvas

    def _collect_vars_to_cfg(self) -> AppConfig: ...
    def _save_active_server_config(self, cfg: AppConfig) -> None: ...
    def _is_server_running(self) -> bool: ...
    def _set_status(self, status: str) -> None: ...


__all__ = ["BackgroundTaskApp", "ConfigStateApp", "DiscordLifecycleApp", "IniEditorApp", "ShellSupportApp"]