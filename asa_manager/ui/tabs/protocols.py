from __future__ import annotations

import tkinter as tk
from typing import Protocol
from tkinter import ttk

from asa_manager.ui.window_support import HoverTooltip


class ServerTabApp(Protocol):
    var_server_profile: tk.StringVar
    var_steamcmd_dir: tk.StringVar
    var_server_dir: tk.StringVar
    var_map_preset: tk.StringVar
    var_map_custom: tk.StringVar
    var_server_name: tk.StringVar
    var_port: tk.StringVar
    var_query_port: tk.StringVar
    var_max_players: tk.StringVar
    var_join_password: tk.StringVar
    var_admin_password: tk.StringVar
    var_custom_start_args: tk.StringVar
    var_validate_on_update: tk.BooleanVar
    var_update_on_startup: tk.BooleanVar
    var_auto_update_restart: tk.BooleanVar
    var_auto_update_time: tk.StringVar
    var_backup_on_stop: tk.BooleanVar
    var_auto_backup_enabled: tk.BooleanVar
    var_auto_backup_interval_min: tk.StringVar
    var_backup_dir: tk.StringVar
    var_backup_retention: tk.StringVar
    var_auto_start_on_launch: tk.BooleanVar
    var_hide_gameanalytics_console_logs: tk.BooleanVar

    cmb_server_profile: ttk.Combobox
    cmb_map: ttk.Combobox
    ent_map_custom: ttk.Entry
    ent_custom_start_args: ttk.Entry
    txt_mods: tk.Text
    _custom_args_tooltip: HoverTooltip
    btn_first_install: ttk.Button
    btn_update_validate: ttk.Button
    btn_update_restart: ttk.Button
    btn_start: ttk.Button
    btn_stop: ttk.Button
    btn_backup_now: ttk.Button
    chk_auto_update_restart: ttk.Checkbutton
    btn_auto_update_test: ttk.Button
    chk_auto_backup: ttk.Checkbutton
    chk_backup_on_stop: ttk.Checkbutton
    ent_auto_backup_interval: ttk.Entry

    def _on_server_profile_selected(self) -> None: ...
    def _add_server_profile(self) -> None: ...
    def _rename_server_profile(self) -> None: ...
    def _remove_server_profile(self) -> None: ...
    def _browse_steamcmd(self) -> None: ...
    def _browse_server_dir(self) -> None: ...
    def _sync_map_mode(self) -> None: ...
    def first_install(self) -> None: ...
    def update_validate(self) -> None: ...
    def update_and_restart_safe(self) -> None: ...
    def start_server(self) -> None: ...
    def stop_server_safe(self) -> None: ...
    def backup_now(self) -> None: ...
    def _sync_auto_update_scheduler(self) -> None: ...
    def auto_update_test(self) -> None: ...
    def _browse_backup_dir(self) -> None: ...
    def _sync_auto_backup_input_state(self) -> None: ...
    def _sync_backup_label_texts(self) -> None: ...
    def _sync_console_log_filter_state(self) -> None: ...


class AdvancedTabApp(Protocol):
    var_cluster_enable: tk.BooleanVar
    var_cluster_id: tk.StringVar
    var_no_transfer_from_filtering: tk.BooleanVar
    var_cluster_custom_path_enable: tk.BooleanVar
    var_cluster_dir_override: tk.StringVar
    var_alt_save_directory_name: tk.StringVar
    var_server_platform_crossplay: tk.BooleanVar
    var_enable_battleye: tk.BooleanVar
    var_dino_mode: tk.StringVar
    var_log_servergamelog: tk.BooleanVar
    var_log_servergamelogincludetribelogs: tk.BooleanVar
    var_log_serverrconoutputtribelogs: tk.BooleanVar
    var_automanaged_mods: tk.BooleanVar
    var_enable_rcon: tk.BooleanVar
    var_rcon_host: tk.StringVar
    var_rcon_port: tk.StringVar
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

    btn_open_app: ttk.Button
    btn_open_server_cfg: ttk.Button

    def _browse_cluster_dir(self) -> None: ...
    def open_app_folder(self) -> None: ...
    def open_server_config_dir(self) -> None: ...


class RconTabApp(Protocol):
    var_rcon_saved: tk.StringVar
    var_rcon_cmd: tk.StringVar

    cmb_rcon_saved: ttk.Combobox
    ent_rcon_cmd: ttk.Entry
    btn_rcon_send: ttk.Button

    def send_rcon(self) -> None: ...
    def _rcon_save_current(self) -> None: ...
    def _rcon_remove_selected(self) -> None: ...


class DiscordTabApp(Protocol):
    var_discord_enable: tk.BooleanVar
    var_discord_webhook_url: tk.StringVar
    var_discord_poll_interval_min: tk.StringVar
    var_discord_notify_start: tk.BooleanVar
    var_discord_notify_stop: tk.BooleanVar
    var_discord_notify_crash: tk.BooleanVar
    var_discord_notify_join: tk.BooleanVar
    var_discord_notify_leave: tk.BooleanVar
    var_discord_include_player_id: tk.BooleanVar
    var_discord_mention_mode: tk.StringVar
    var_discord_mention_map_json: tk.StringVar

    cmb_discord_mention_mode: ttk.Combobox

    def _discord_send_test(self) -> None: ...
    def _discord_open_state_folder(self) -> None: ...


class IniTabApp(Protocol):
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

    def load_gameusersettings(self) -> None: ...
    def load_game_ini(self) -> None: ...
    def open_loaded_ini(self) -> None: ...
    def _ini_resync_from_upstream(self) -> None: ...
    def _ini_refresh_tree(self) -> None: ...
    def _ini_on_select(self) -> None: ...
    def _ini_scale_changed(self, _=None) -> None: ...
    def _ini_schedule_apply(self) -> None: ...
    def _ini_delete_selected(self) -> None: ...
    def _ini_append_line(self) -> None: ...
    def _ini_set_line(self) -> None: ...


class ConsolePanelApp(Protocol):
    txt_log: tk.Text