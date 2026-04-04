from __future__ import annotations

from pathlib import Path


LOG_DIR_NAME = "logs"
GLOBAL_CONFIG_NAME = "global.json"
SERVERS_DIR_NAME = "servers"
LOCKS_DIR_NAME = "locks"
SERVER_CONFIG_NAME = "server.json"
DISCORD_STATE_FILE_NAME = "discord_state.json"
STAGING_DIR_NAME = "staging"
BASELINE_DIR_NAME = "baseline"
BACKUP_DIR_NAME = "backups"
GAMEUSERSETTINGS_REL = Path(r"ShooterGame\Saved\Config\WindowsServer\GameUserSettings.ini")
GAME_INI_REL = Path(r"ShooterGame\Saved\Config\WindowsServer\Game.ini")


def server_root(app_base: Path, server_id: str) -> Path:
    return app_base / SERVERS_DIR_NAME / server_id


def server_config_path(app_base: Path, server_id: str) -> Path:
    return server_root(app_base, server_id) / SERVER_CONFIG_NAME


def server_lock_path(app_base: Path, server_id: str) -> Path:
    return server_root(app_base, server_id) / LOCKS_DIR_NAME / "server.lock"


def global_lock_path(app_base: Path) -> Path:
    return app_base / LOCKS_DIR_NAME / "global.lock"


def server_discord_state_path(app_base: Path, server_id: str) -> Path:
    return server_root(app_base, server_id) / DISCORD_STATE_FILE_NAME


def ark_server_exe(server_dir: Path) -> Path:
    return server_dir / "ShooterGame" / "Binaries" / "Win64" / "ArkAscendedServer.exe"


def server_saved_dir(server_dir: Path) -> Path:
    return server_dir / "ShooterGame" / "Saved"


def server_config_dir(server_dir: Path) -> Path:
    return server_dir / "ShooterGame" / "Saved" / "Config" / "WindowsServer"
