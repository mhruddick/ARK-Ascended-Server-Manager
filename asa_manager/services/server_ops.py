from __future__ import annotations

import logging
import shlex
import shutil
import zipfile
from pathlib import Path
from typing import List, Optional

from asa_manager.domain.defaults import DEFAULT_SERVER_NAME
from asa_manager.domain.models import AppConfig
from asa_manager.domain.paths import (
    BACKUP_DIR_NAME,
    BASELINE_DIR_NAME,
    GAMEUSERSETTINGS_REL,
    GAME_INI_REL,
    ark_server_exe,
    server_config_dir,
    server_root,
    server_saved_dir,
)
from asa_manager.persistence.support import ensure_dir, now_ts
from asa_manager.services.ini_staging import ensure_ini_staging_synced, ini_stage_paths, read_ini, staging_paths, write_ini


def split_custom_start_args(raw: str) -> List[str]:
    cleaned = (raw or "").strip()
    if not cleaned:
        return []
    try:
        parts = shlex.split(cleaned, posix=False)
    except ValueError:
        parts = cleaned.split()
    return [part for part in parts if part]


def build_server_command(cfg: AppConfig) -> List[str]:
    exe = ark_server_exe(Path(cfg.server_dir))
    map_name = (cfg.map_name or "").strip()
    if not map_name:
        raise ValueError("Map name is required")

    session = (cfg.server_name or "").replace('"', "").strip() or DEFAULT_SERVER_NAME

    url_args = [
        f"{map_name}?listen",
        f"SessionName={session}",
        f"Port={int(cfg.port)}",
        f"QueryPort={int(cfg.query_port)}",
    ]

    if cfg.server_platform.strip():
        url_args.append(f"ServerPlatform={cfg.server_platform.strip()}")

    if cfg.alt_save_directory_name.strip():
        url_args.append(f"AltSaveDirectoryName={cfg.alt_save_directory_name.strip()}")

    url = "?".join(url_args)

    flags: List[str] = []
    flags.append("-UseBattlEye" if cfg.enable_battleye else "-NoBattlEye")

    if cfg.automanaged_mods:
        flags.append("-automanagedmods")

    mods = cfg.normalized_mods()
    if mods:
        flags.append(f"-mods={mods}")

    flags.append(f"-WinLiveMaxPlayers={int(cfg.max_players)}")

    if cfg.cluster_enable:
        cluster_id = cfg.cluster_id.strip()
        if not cluster_id:
            raise ValueError("Enable Cluster requires Cluster ID.")
        flags.append(f"-clusterid={cluster_id}")

    if cfg.cluster_custom_path_enable:
        override_path = cfg.cluster_dir_override.strip()
        if not override_path:
            raise ValueError("Enable Cluster Custom Path requires a valid path.")
        flags.append(f"-ClusterDirOverride={override_path}")

    if cfg.no_transfer_from_filtering:
        flags.append("-NoTransferFromFiltering")

    if cfg.dino_mode.strip():
        flags.append(f"-{cfg.dino_mode.strip()}")

    if cfg.log_servergamelog:
        flags.append("-servergamelog")
    if cfg.log_servergamelogincludetribelogs:
        flags.append("-servergamelogincludetribelogs")
    if cfg.log_serverrconoutputtribelogs:
        flags.append("-ServerRCONOutputTribeLogs")

    if cfg.mech_disablecustomcosmetics:
        flags.append("-DisableCustomCosmetics")
    if cfg.mech_autodestroystructures:
        flags.append("-AutoDestroyStructures")
    if cfg.mech_forcerespawndinos:
        flags.append("-ForceRespawnDinos")
    if cfg.mech_nowildbabies:
        flags.append("-NoWildBabies")
    if cfg.mech_forceallowcaveflyers:
        flags.append("-ForceAllowCaveFlyers")
    if cfg.mech_disabledinonetrangescaling:
        flags.append("-disabledinonetrangescaling")
    if cfg.mech_unstasisdinoobstructioncheck:
        flags.append("-UnstasisDinoObstructionCheck")
    if cfg.mech_alwaystickdedicatedskeletalmeshes:
        flags.append("-AlwaysTickDedicatedSkeletalMeshes")
    if cfg.mech_disablecharactertracker:
        flags.append("-disableCharacterTracker")
    if cfg.mech_useservernetspeedcheck:
        flags.append("-UseServerNetSpeedCheck")
    if cfg.mech_stasiskeepcontrollers:
        flags.append("-StasisKeepControllers")
    if cfg.mech_ignoredupeditems:
        flags.append("-ignoredupeditems")

    flags.extend(split_custom_start_args(cfg.custom_start_args))

    return [str(exe), url, *flags]


def ensure_baseline(app_base: Path, server_id: str, server_dir: Path, logger: logging.Logger, refresh: bool = True) -> Path:
    base = server_root(app_base, server_id) / BASELINE_DIR_NAME
    ensure_dir(base)

    src_gus = server_dir / GAMEUSERSETTINGS_REL
    src_game = server_dir / GAME_INI_REL

    dst_gus = base / "GameUserSettings.ini"
    dst_game = base / "Game.ini"

    if src_gus.exists() and (refresh or not dst_gus.exists()):
        shutil.copy2(src_gus, dst_gus)
        logger.info("Baseline updated: GameUserSettings.ini")
    if src_game.exists() and (refresh or not dst_game.exists()):
        shutil.copy2(src_game, dst_game)
        logger.info("Baseline updated: Game.ini")

    return base


def apply_staging_to_server(app_base: Path, server_id: str, server_dir: Path, logger: logging.Logger) -> None:
    stage_gus, stage_game = staging_paths(app_base, server_id)
    dest_gus = server_dir / GAMEUSERSETTINGS_REL
    dest_game = server_dir / GAME_INI_REL

    if stage_gus.exists():
        ensure_dir(dest_gus.parent)
        shutil.copy2(stage_gus, dest_gus)
        logger.info("Applied staging: GameUserSettings.ini")

    if stage_game.exists():
        ensure_dir(dest_game.parent)
        shutil.copy2(stage_game, dest_game)
        logger.info("Applied staging: Game.ini")


def restore_baseline_to_server(app_base: Path, server_id: str, server_dir: Path, logger: logging.Logger) -> None:
    base_root = server_root(app_base, server_id) / BASELINE_DIR_NAME
    src_gus = base_root / "GameUserSettings.ini"
    src_game = base_root / "Game.ini"

    dest_gus = server_dir / GAMEUSERSETTINGS_REL
    dest_game = server_dir / GAME_INI_REL

    if src_gus.exists():
        ensure_dir(dest_gus.parent)
        shutil.copy2(src_gus, dest_gus)
        logger.info("Restored baseline: GameUserSettings.ini")

    if src_game.exists():
        ensure_dir(dest_game.parent)
        shutil.copy2(src_game, dest_game)
        logger.info("Restored baseline: Game.ini")


def ensure_required_server_settings(
    cfg: AppConfig,
    app_base: Path,
    server_id: str,
    server_dir: Path,
    logger: logging.Logger,
) -> None:
    ensure_dir((server_dir / GAMEUSERSETTINGS_REL).parent)

    paths_gus = ini_stage_paths(app_base, server_id, server_dir, "gus")
    ensure_ini_staging_synced(paths_gus, server_running=False, logger=logger)
    doc_gus = read_ini(paths_gus.stage)

    sec_server = "ServerSettings"
    doc_gus.set(sec_server, "ServerAdminPassword", (cfg.admin_password or "").strip())
    doc_gus.set(sec_server, "ServerPassword", (cfg.join_password or "").strip())

    if cfg.enable_rcon:
        doc_gus.set(sec_server, "RCONEnabled", "True")
        doc_gus.set(sec_server, "RCONPort", str(int(cfg.rcon_port)))
    else:
        doc_gus.set(sec_server, "RCONEnabled", "False")

    sec_session = "/Script/Engine.GameSession"
    doc_gus.set(sec_session, "SessionName", (cfg.server_name or DEFAULT_SERVER_NAME).strip())
    doc_gus.set(sec_session, "MaxPlayers", str(int(cfg.max_players)))

    write_ini(paths_gus.stage, doc_gus)
    logger.info("Staged GameUserSettings.ini (Admin/Join/RCON/SessionName/MaxPlayers).")

    paths_game = ini_stage_paths(app_base, server_id, server_dir, "game")
    ensure_ini_staging_synced(paths_game, server_running=False, logger=logger)
    doc_game = read_ini(paths_game.stage)

    doc_game.set("/Script/Engine.GameSession", "MaxPlayers", str(int(cfg.max_players)))
    write_ini(paths_game.stage, doc_game)
    logger.info("Staged Game.ini (/Script/Engine.GameSession MaxPlayers).")


def backup_server(cfg: AppConfig, app_base: Path, logger: logging.Logger) -> Optional[Path]:
    server_dir = Path(cfg.server_dir)
    saved = server_saved_dir(server_dir)
    if not saved.exists():
        logger.info("Backup skipped: Saved folder not found.")
        return None

    target_dir = Path(cfg.backup_dir.strip()) if cfg.backup_dir.strip() else (app_base / BACKUP_DIR_NAME)
    ensure_dir(target_dir)

    name = f"ASA_Backup_{now_ts()}.zip"
    out_zip = target_dir / name

    include_paths = [saved, server_config_dir(server_dir)]

    logger.info(f"Creating backup: {out_zip}")

    with zipfile.ZipFile(out_zip, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for root in include_paths:
            root = root.resolve()
            if not root.exists():
                continue
            for path in root.rglob("*"):
                if path.is_dir():
                    continue
                arc = path.relative_to(server_dir.resolve())
                archive.write(path, arcname=str(arc))

    logger.info("Backup completed.")

    try:
        keep = max(1, int(cfg.backup_retention))
        zips = sorted(target_dir.glob("ASA_Backup_*.zip"), key=lambda path: path.stat().st_mtime, reverse=True)
        for old in zips[keep:]:
            try:
                old.unlink()
                logger.info(f"Retention: deleted {old.name}")
            except Exception:
                pass
    except Exception:
        pass

    return out_zip
