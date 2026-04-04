from __future__ import annotations

import sys
from pathlib import Path


STEAMCMD_DIR_NAME = "SteamCMD"
SERVER_DIR_NAME = "Server"
DATA_DIR_NAME = "Data"


def app_base_dir() -> Path:
    try:
        if getattr(sys, "frozen", False):
            return Path(sys.executable).resolve().parent
        return Path(__file__).resolve().parents[2]
    except Exception:
        return Path.cwd()


def default_steamcmd_dir() -> str:
    return str(app_base_dir() / STEAMCMD_DIR_NAME)


def default_server_dir() -> str:
    return str(app_base_dir() / SERVER_DIR_NAME)


def default_data_dir() -> Path:
    return app_base_dir() / DATA_DIR_NAME


__all__ = [
    "DATA_DIR_NAME",
    "SERVER_DIR_NAME",
    "STEAMCMD_DIR_NAME",
    "app_base_dir",
    "default_data_dir",
    "default_server_dir",
    "default_steamcmd_dir",
]