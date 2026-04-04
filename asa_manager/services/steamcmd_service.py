from __future__ import annotations

import logging
import os
import re
import shutil
import stat
import tempfile
import time
import zipfile
from pathlib import Path

from asa_manager.infrastructure.downloads import download_file
from asa_manager.infrastructure.process_utils import stream_process_output
from asa_manager.persistence.file_lock import exclusive_file_lock
from asa_manager.persistence.support import ensure_dir


STEAMCMD_ZIP_URL = "https://steamcdn-a.akamaihd.net/client/installer/steamcmd.zip"


def resolve_steamcmd_exe(steamcmd_root: str) -> Path:
    root = Path(steamcmd_root)
    candidates = [
        root / "steamcmd.exe",
        root / "SteamCMD" / "steamcmd.exe",
        root / "steamcmd" / "steamcmd.exe",
    ]
    for path in candidates:
        if path.is_file():
            return path
    return candidates[0]


def safe_extract_zip(zip_path: Path, dest_dir: Path) -> None:
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest_real = dest_dir.resolve()

    with zipfile.ZipFile(zip_path, "r") as archive:
        for item in archive.infolist():
            if item.is_dir():
                continue
            target = (dest_dir / item.filename).resolve()
            if not str(target).startswith(str(dest_real)):
                raise RuntimeError(f"Blocked unsafe zip path: {item.filename}")
            target.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(item, "r") as src, open(target, "wb") as dst:
                shutil.copyfileobj(src, dst)


def ensure_steamcmd(steamcmd_root: str, logger: logging.Logger) -> Path:
    exe = resolve_steamcmd_exe(steamcmd_root)
    root = exe.parent
    ensure_dir(root)

    if exe.is_file():
        code, _ = stream_process_output([str(exe), "+quit"], logger, cwd=root, log_prefix="[SteamCMD] ")
        if code in (0, 7, 8):
            if code != 0:
                logger.warning("[SteamCMD] boot returned exit=%s (bootstrap/self-update).", code)
            return exe
        logger.warning("[SteamCMD] steamcmd.exe exists but boot returned code=%s -> reinstalling", code)

    zip_path = root / "steamcmd.zip"
    try:
        if zip_path.exists():
            zip_path.unlink()
    except Exception:
        pass

    download_file(STEAMCMD_ZIP_URL, zip_path, logger)
    safe_extract_zip(zip_path, root)
    try:
        zip_path.unlink()
    except Exception:
        pass

    exe = resolve_steamcmd_exe(str(root))
    if not exe.is_file():
        raise FileNotFoundError(f"SteamCMD extraction failed: steamcmd.exe not found in {root}")

    code, _ = stream_process_output([str(exe), "+quit"], logger, cwd=root, log_prefix="[SteamCMD] ")
    if code != 0:
        logger.warning(f"[SteamCMD] boot returned exit={code} after fresh install (bootstrap/self-update). Continuing...")

    return exe


def unstick_install_dir(install_dir: Path, app_id: int, logger: logging.Logger) -> bool:
    steamapps = install_dir / "steamapps"
    manifest = steamapps / f"appmanifest_{app_id}.acf"
    downloading = steamapps / "downloading" / str(app_id)
    tempdir = steamapps / "temp"

    changed = False
    if manifest.exists():
        backup_dir = steamapps / "_repair_backup"
        backup_dir.mkdir(parents=True, exist_ok=True)
        ts = time.strftime("%Y%m%d-%H%M%S")
        target = backup_dir / f"appmanifest_{app_id}.acf.{ts}.bak"
        try:
            os.chmod(manifest, stat.S_IWRITE)
        except Exception:
            pass
        shutil.move(str(manifest), str(target))
        logger.warning("[SteamCMD] Moved stale manifest -> %s", target)
        changed = True

    for path in [downloading, tempdir]:
        if path.exists():
            try:
                shutil.rmtree(path, ignore_errors=True)
                logger.warning("[SteamCMD] Removed stale folder -> %s", path)
                changed = True
            except Exception:
                pass

    return changed


def steamcmd_output_has_fatal(out: str) -> bool:
    if not out:
        return False

    fatal_patterns = [
        r"\bERROR!\b",
        r"\bFAILED\b",
        r"Failed to install app",
        r"Invalid Password",
        r"No subscription",
        r"Login Failure",
        r"Timed out",
        r"Disk write failure",
        r"Missing file privileges",
    ]
    for pattern in fatal_patterns:
        if re.search(pattern, out, re.IGNORECASE):
            return True
    return False


def steamcmd_verify_install(install_dir: Path, app_id: int) -> bool:
    manifest = install_dir / "steamapps" / f"appmanifest_{app_id}.acf"
    exe = install_dir / "ShooterGame" / "Binaries" / "Win64" / "ArkAscendedServer.exe"
    return manifest.exists() or exe.exists()


def steamcmd_app_update(
    logger: logging.Logger,
    steamcmd_exe: Path,
    install_dir: Path,
    app_id: int,
    validate: bool,
    lock_root: Path,
    retries: int = 2,
) -> None:
    install_dir.mkdir(parents=True, exist_ok=True)
    lock_path = lock_root / "locks" / "steamcmd.lock"

    with exclusive_file_lock(lock_path):
        stream_process_output(
            [str(steamcmd_exe), "+quit"],
            logger,
            cwd=steamcmd_exe.parent,
            log_prefix="[SteamCMD] ",
        )

        for attempt in range(1, retries + 2):
            script_lines = [
                "@ShutdownOnFailedCommand 1",
                "@NoPromptForPassword 1",
                f'force_install_dir "{install_dir}"',
                "login anonymous",
                f"app_update {app_id}" + (" validate" if validate else ""),
                "quit",
                "",
            ]
            with tempfile.NamedTemporaryFile("w", delete=False, suffix=".txt", encoding="utf-8") as temp_file:
                temp_file.write("\n".join(script_lines))
                script_path = Path(temp_file.name)

            try:
                code, out = stream_process_output(
                    [str(steamcmd_exe), "+runscript", str(script_path)],
                    logger,
                    cwd=steamcmd_exe.parent,
                    log_prefix="[SteamCMD] ",
                )
            finally:
                try:
                    script_path.unlink()
                except Exception:
                    pass

            if code == 0:
                if steamcmd_output_has_fatal(out) and not steamcmd_verify_install(install_dir, app_id):
                    logger.warning("[SteamCMD] exit=0 but fatal markers found and install not verified -> retrying.")
                else:
                    if steamcmd_verify_install(install_dir, app_id):
                        logger.info("[SteamCMD] app_update successful (verified).")
                        return

                    logger.warning("[SteamCMD] exit=0 but install not yet verified -> short wait and re-check.")
                    time.sleep(2.0)
                    if steamcmd_verify_install(install_dir, app_id):
                        logger.info("[SteamCMD] app_update successful (verified after delay).")
                        return

                    if attempt < (retries + 1):
                        logger.warning("[SteamCMD] not verified yet -> retrying (attempt %s/%s).", attempt, retries + 1)
                        time.sleep(2.0 * attempt)
                        continue

                    raise RuntimeError("SteamCMD exit=0 but install could not be verified (no manifest/exe).")

            retryable = False
            if code in (7, 8) or re.search(r"state is 0x6 after update job", out or "", re.IGNORECASE):
                retryable = True
                changed = unstick_install_dir(install_dir, app_id, logger)
                logger.warning(
                    "[SteamCMD] Retryable failure (exit=%s), self-heal changed=%s, attempt %s/%s",
                    code,
                    changed,
                    attempt,
                    retries + 1,
                )

            if code == 3221225477:
                retryable = True
                logger.warning("[SteamCMD] Crash (3221225477) -> reinstall SteamCMD + retry.")
                _ = ensure_steamcmd(str(steamcmd_exe.parent), logger)

            if retryable and attempt <= retries:
                time.sleep(3.0 * attempt)
                continue

            tail = "\n".join((out or "").splitlines()[-35:])
            raise RuntimeError(f"SteamCMD failed (exit={code}). Last output:\n{tail}")
