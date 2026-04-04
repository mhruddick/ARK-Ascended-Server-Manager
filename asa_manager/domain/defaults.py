from __future__ import annotations


DEFAULT_MAP = "TheIsland_WP"
DEFAULT_AUTO_BACKUP_INTERVAL_MIN = 30
DEFAULT_SERVER_NAME = "default"
DEFAULT_PORT = 7777
DEFAULT_QUERY_PORT = 27015
DEFAULT_MAX_PLAYERS = 70
DEFAULT_RCON_HOST = "127.0.0.1"
DEFAULT_RCON_PORT = 27020
DEFAULT_SCHEDULE_TIME = "03:00"

MAP_PRESETS: tuple[str, ...] = (
    "TheIsland_WP",
    "ScorchedEarth_WP",
    "TheCenter_WP",
    "Aberration_WP",
    "Extinction_WP",
    "Ragnarok_WP",
    "Valguero_WP",
    "LostColony_WP",
)
MAP_CUSTOM_SENTINEL = "Custom..."

DEFAULT_RCON_SAVED_COMMANDS: tuple[str, ...] = (
    "SaveWorld",
    "DoExit",
    "ListPlayers",
    "DestroyWildDinos",
)


__all__ = [
    "DEFAULT_AUTO_BACKUP_INTERVAL_MIN",
    "DEFAULT_MAP",
    "DEFAULT_MAX_PLAYERS",
    "DEFAULT_PORT",
    "DEFAULT_QUERY_PORT",
    "DEFAULT_RCON_HOST",
    "DEFAULT_RCON_PORT",
    "DEFAULT_RCON_SAVED_COMMANDS",
    "DEFAULT_SCHEDULE_TIME",
    "DEFAULT_SERVER_NAME",
    "MAP_CUSTOM_SENTINEL",
    "MAP_PRESETS",
]