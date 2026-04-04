from __future__ import annotations

import ctypes
import logging
import os
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import List

from asa_manager.services.dependency_installer import install_asa_certificates
from asa_manager.ui.logging_support import build_console_logger


APP_NAME = "ARK: Survival Ascended Server Manager"

STEAMCMD_DIR_NAME = "SteamCMD"
SERVER_DIR_NAME = "Server"
DATA_DIR_NAME = "Data"


@dataclass(frozen=True)
class RuntimeCliOptions:
    no_admin_prompt: bool = False
    install_certs: bool = False


def parse_runtime_cli_options(argv: List[str]) -> RuntimeCliOptions:
    """
    Parses lightweight runtime flags before GUI/bootstrap starts.

    Supported flags:
      --no-admin-prompt
      -no-admin
      --install-certs
    """
    no_admin_prompt = False
    install_certs = False
    unknown_flags: List[str] = []

    for raw in argv:
        arg = (raw or "").strip().lower()
        if arg in {"--no-admin-prompt", "-no-admin"}:
            no_admin_prompt = True
            continue
        if arg == "--install-certs":
            install_certs = True
            continue
        if arg.startswith("-"):
            unknown_flags.append(raw)

    if unknown_flags:
        logging.getLogger(APP_NAME).warning(
            "Ignoring unknown CLI flags: %s",
            ", ".join(unknown_flags),
        )

    return RuntimeCliOptions(
        no_admin_prompt=no_admin_prompt,
        install_certs=install_certs,
    )


def _source_base_dir() -> Path:
    return Path(__file__).resolve().parent.parent


def resource_path(relative: str) -> str:
    base = getattr(sys, "_MEIPASS", None)  # type: ignore[name-defined]
    if base:
        return str(Path(base) / relative)
    return str(_source_base_dir() / relative)


def is_admin() -> bool:
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def relaunch_as_admin() -> bool:
    if os.name != "nt":
        return False
    if is_admin():
        return True
    try:
        exe = sys.executable  # type: ignore[name-defined]
        params = " ".join([f'"{a}"' for a in sys.argv[1:]])  # type: ignore[name-defined]
        rc = ctypes.windll.shell32.ShellExecuteW(None, "runas", exe, params, None, 1)
        return int(rc) > 32
    except Exception:
        return False


def _ensure_dir(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)


def _is_writable_dir(path: Path) -> bool:
    try:
        _ensure_dir(path)
        marker = path / f".write_test_{os.getpid()}_{int(time.time())}"
        marker.write_text("ok", encoding="utf-8")
        marker.unlink()
        return True
    except Exception:
        return False


def _app_base_dir() -> Path:
    """
    Gets the base directory for storage (EXE/script location) and ensures it's writable.
    """
    try:
        if getattr(sys, "frozen", False):  # type: ignore[name-defined]
            return Path(sys.executable).resolve().parent  # type: ignore[name-defined]
        return _source_base_dir()
    except Exception:
        return Path.cwd()


def default_steamcmd_dir() -> str:
    return str(_app_base_dir() / STEAMCMD_DIR_NAME)


def default_server_dir() -> str:
    return str(_app_base_dir() / SERVER_DIR_NAME)


def default_data_dir() -> Path:
    return _app_base_dir() / DATA_DIR_NAME


def resolve_data_root() -> Path:
    storage = default_data_dir()
    if _is_writable_dir(storage):
        return storage
    raise PermissionError(
        f"Storage at {storage} is not writable. Choose a writable folder for the EXE or script location."
    )


def run_install_certs_mode() -> int:
    logger = build_console_logger()
    logger.info("Running certificate installation mode.")
    elevated = is_admin()
    if not elevated:
        logger.info("Administrator rights not detected. Certificates will be imported into CurrentUser stores.")
    try:
        install_asa_certificates(logger, elevated=elevated)
    except Exception as exc:
        logger.error(f"Certificate installation failed: {exc}")
        return 1
    logger.info("Certificate installation completed.")
    return 0
