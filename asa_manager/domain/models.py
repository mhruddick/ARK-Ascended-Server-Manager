from __future__ import annotations

import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import List


DEFAULT_MAP = "TheIsland_WP"
DEFAULT_SERVER_NAME = "default"
DEFAULT_PORT = 7777
DEFAULT_QUERY_PORT = 27015
DEFAULT_MAX_PLAYERS = 70
DEFAULT_RCON_HOST = "127.0.0.1"
DEFAULT_RCON_PORT = 27020
DEFAULT_SCHEDULE_TIME = "03:00"
STEAMCMD_DIR_NAME = "SteamCMD"
SERVER_DIR_NAME = "Server"


def _app_base_dir() -> Path:
    try:
        if getattr(sys, "frozen", False):
            return Path(sys.executable).resolve().parent
        argv0 = getattr(sys, "argv", [""])[0]
        if argv0:
            candidate = Path(argv0)
            if candidate.exists():
                return candidate.resolve().parent
        return Path(__file__).resolve().parents[2]
    except Exception:
        return Path.cwd()


def default_steamcmd_dir() -> str:
    return str(_app_base_dir() / STEAMCMD_DIR_NAME)


def default_server_dir() -> str:
    return str(_app_base_dir() / SERVER_DIR_NAME)


@dataclass
class ServerRef:
    id: str
    display_name: str
    server_dir: str


@dataclass
class GlobalConfig:
    schema_version: int = 1
    steamcmd_dir: str = field(default_factory=default_steamcmd_dir)
    last_selected_server_id: str = ""
    start_on_startup: bool = False
    servers: List[ServerRef] = field(default_factory=list)


@dataclass
class AppConfig:
    schema_version: int = 12
    server_dir: str = field(default_factory=default_server_dir)

    map_name: str = DEFAULT_MAP
    server_name: str = DEFAULT_SERVER_NAME

    port: int = DEFAULT_PORT
    query_port: int = DEFAULT_QUERY_PORT
    max_players: int = DEFAULT_MAX_PLAYERS

    server_platform: str = ""

    join_password: str = ""
    admin_password: str = "AdminPassword"

    enable_battleye: bool = False

    enable_rcon: bool = True
    rcon_host: str = DEFAULT_RCON_HOST
    rcon_port: int = DEFAULT_RCON_PORT

    automanaged_mods: bool = True
    mods: str = ""

    validate_on_update: bool = False

    backup_on_stop: bool = True
    backup_dir: str = ""
    backup_retention: int = 20
    backup_include_configs: bool = True

    auto_update_restart: bool = False
    auto_update_time: str = DEFAULT_SCHEDULE_TIME
    update_on_startup: bool = False

    hide_gameanalytics_console_logs: bool = True

    rcon_saved_commands: List[str] = field(default_factory=lambda: [
        "SaveWorld",
        "DoExit",
        "ListPlayers",
        "DestroyWildDinos",
    ])

    cluster_enable: bool = False
    cluster_id: str = ""
    cluster_custom_path_enable: bool = False
    cluster_dir_override: str = ""
    no_transfer_from_filtering: bool = False
    alt_save_directory_name: str = ""

    dino_mode: str = ""

    log_servergamelog: bool = False
    log_servergamelogincludetribelogs: bool = False
    log_serverrconoutputtribelogs: bool = False

    mech_disablecustomcosmetics: bool = False
    mech_autodestroystructures: bool = False
    mech_forcerespawndinos: bool = False
    mech_nowildbabies: bool = False
    mech_forceallowcaveflyers: bool = False
    mech_disabledinonetrangescaling: bool = False
    mech_unstasisdinoobstructioncheck: bool = False
    mech_alwaystickdedicatedskeletalmeshes: bool = False
    mech_disablecharactertracker: bool = False
    mech_useservernetspeedcheck: bool = False
    mech_stasiskeepcontrollers: bool = False
    mech_ignoredupeditems: bool = False

    custom_start_args: str = ""

    discord_enable: bool = False
    discord_webhook_url: str = ""
    discord_webhook_url_enc: str = ""
    discord_poll_interval_sec: int = 300
    discord_notify_start: bool = True
    discord_notify_stop: bool = True
    discord_notify_join: bool = True
    discord_notify_leave: bool = False
    discord_notify_crash: bool = True
    discord_include_player_id: bool = False
    discord_mention_mode: str = "name"
    discord_mention_map_json: str = ""

    def normalized_mods(self) -> str:
        raw = (self.mods or "").strip()
        if not raw:
            return ""
        parts = [part.strip() for part in raw.split(",") if part.strip()]
        return ",".join(parts)


@dataclass
class ConfigLoadResult:
    cfg: AppConfig
    migrated: bool
    warnings: List[str]


@dataclass
class GlobalConfigLoadResult:
    cfg: GlobalConfig
    migrated: bool
    warnings: List[str]
