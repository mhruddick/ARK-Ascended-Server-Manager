from __future__ import annotations

import json
import shutil
from dataclasses import asdict, fields
from pathlib import Path
from typing import Any, Dict, List

from asa_manager.domain.models import (
    AppConfig,
    ConfigLoadResult,
    GlobalConfig,
    GlobalConfigLoadResult,
    ServerRef,
)
from asa_manager.infrastructure.dpapi import dpapi_decrypt, dpapi_encrypt
from asa_manager.persistence.file_lock import exclusive_file_lock
from asa_manager.persistence.support import atomic_write_text, ensure_dir, now_ts, safe_bool, safe_int


class ServerConfigStore:
    def __init__(self, path: Path, lock_path: Path):
        self.path = path
        self.lock_path = lock_path
        self._extra: Dict[str, Any] = {}

    def load(self) -> ConfigLoadResult:
        cfg = AppConfig()
        migrated = False
        warnings: List[str] = []

        if not self.path.exists():
            migrated = True
            return ConfigLoadResult(cfg=cfg, migrated=migrated, warnings=warnings)

        try:
            raw = self.path.read_text(encoding="utf-8")
            data = json.loads(raw)
            if not isinstance(data, dict):
                raise ValueError("Config root is not a JSON object")
        except Exception:
            try:
                bad = self.path.with_name(f"config.corrupt.{now_ts()}.json")
                shutil.copy2(self.path, bad)
                warnings.append(f"Config was corrupt -> copied to: {bad}")
            except Exception:
                warnings.append("Config was corrupt -> could not copy quarantine file")
            migrated = True
            return ConfigLoadResult(cfg=cfg, migrated=migrated, warnings=warnings)

        known = {field_def.name: field_def for field_def in fields(AppConfig)}
        self._extra = {key: value for key, value in data.items() if key not in known}
        for deprecated in ("auto_start_schedule", "auto_start_time"):
            self._extra.pop(deprecated, None)

        for name in known:
            if name not in data:
                continue
            value = data.get(name)
            try:
                current = getattr(cfg, name)
                if isinstance(current, bool):
                    setattr(cfg, name, safe_bool(value, current))
                elif isinstance(current, int):
                    setattr(cfg, name, safe_int(value, current))
                elif isinstance(current, list):
                    setattr(cfg, name, value if isinstance(value, list) else current)
                else:
                    setattr(cfg, name, value if isinstance(value, type(current)) else str(value))
            except Exception:
                pass

        enc_webhook = (cfg.discord_webhook_url_enc or "").strip()
        if enc_webhook:
            try:
                cfg.discord_webhook_url = dpapi_decrypt(enc_webhook)
            except Exception:
                cfg.discord_webhook_url = ""
                warnings.append("Discord webhook could not be decrypted. Please re-enter the URL.")

        if not isinstance(cfg.rcon_saved_commands, list):
            cfg.rcon_saved_commands = ["SaveWorld", "DoExit", "ListPlayers", "DestroyWildDinos"]

        current_schema = AppConfig().schema_version
        if safe_int(getattr(cfg, "schema_version", 0), 0) != current_schema:
            cfg.schema_version = current_schema
            migrated = True

        for name in known:
            if name not in data:
                migrated = True
                break

        return ConfigLoadResult(cfg=cfg, migrated=migrated, warnings=warnings)

    def save(self, cfg: AppConfig) -> None:
        with exclusive_file_lock(self.lock_path):
            ensure_dir(self.path.parent)
            base = asdict(cfg)
            webhook_raw = (cfg.discord_webhook_url or "").strip()
            if webhook_raw:
                try:
                    base["discord_webhook_url_enc"] = dpapi_encrypt(webhook_raw)
                except Exception as exc:
                    raise RuntimeError(f"Failed to encrypt Discord webhook URL: {exc}") from exc
            else:
                base["discord_webhook_url_enc"] = ""
            base["discord_webhook_url"] = ""
            for key, value in self._extra.items():
                if key not in base:
                    base[key] = value
            if self.path.exists():
                try:
                    bak = self.path.with_name(f"server.bak.{now_ts()}.json")
                    shutil.copy2(self.path, bak)
                except Exception:
                    pass
            atomic_write_text(self.path, json.dumps(base, indent=2), encoding="utf-8")

    def save_new(self, cfg: AppConfig) -> None:
        with exclusive_file_lock(self.lock_path):
            if self.path.exists():
                raise FileExistsError(str(self.path))
            ensure_dir(self.path.parent)
            base = asdict(cfg)
            atomic_write_text(self.path, json.dumps(base, indent=2), encoding="utf-8")


class GlobalConfigStore:
    def __init__(self, path: Path, lock_path: Path):
        self.path = path
        self.lock_path = lock_path
        self._extra: Dict[str, Any] = {}

    def load(self) -> GlobalConfigLoadResult:
        cfg = GlobalConfig()
        migrated = False
        warnings: List[str] = []

        if not self.path.exists():
            migrated = True
            return GlobalConfigLoadResult(cfg=cfg, migrated=migrated, warnings=warnings)

        try:
            raw = self.path.read_text(encoding="utf-8")
            data = json.loads(raw)
            if not isinstance(data, dict):
                raise ValueError("Global config root is not a JSON object")
        except Exception:
            try:
                bad = self.path.with_name(f"global.corrupt.{now_ts()}.json")
                shutil.copy2(self.path, bad)
                warnings.append(f"Global config was corrupt -> copied to: {bad}")
            except Exception:
                warnings.append("Global config was corrupt -> could not copy quarantine file")
            migrated = True
            return GlobalConfigLoadResult(cfg=cfg, migrated=migrated, warnings=warnings)

        known = {"schema_version", "steamcmd_dir", "last_selected_server_id", "start_on_startup", "servers"}
        self._extra = {key: value for key, value in data.items() if key not in known}

        cfg.schema_version = safe_int(data.get("schema_version", cfg.schema_version), cfg.schema_version)
        cfg.steamcmd_dir = str(data.get("steamcmd_dir") or cfg.steamcmd_dir)
        cfg.last_selected_server_id = str(data.get("last_selected_server_id") or "")
        cfg.start_on_startup = safe_bool(data.get("start_on_startup"), cfg.start_on_startup)

        servers_raw = data.get("servers")
        if isinstance(servers_raw, list):
            for item in servers_raw:
                if not isinstance(item, dict):
                    continue
                server_id = str(item.get("id") or "").strip()
                server_dir = str(item.get("server_dir") or "").strip()
                if not server_id or not server_dir:
                    continue
                name = str(item.get("display_name") or server_id).strip()
                cfg.servers.append(ServerRef(id=server_id, display_name=name, server_dir=server_dir))
        else:
            migrated = True

        if cfg.schema_version != GlobalConfig().schema_version:
            cfg.schema_version = GlobalConfig().schema_version
            migrated = True

        return GlobalConfigLoadResult(cfg=cfg, migrated=migrated, warnings=warnings)

    def save(self, cfg: GlobalConfig) -> None:
        with exclusive_file_lock(self.lock_path):
            ensure_dir(self.path.parent)
            base = asdict(cfg)
            for key, value in self._extra.items():
                if key not in base:
                    base[key] = value
            if self.path.exists():
                try:
                    bak = self.path.with_name(f"global.bak.{now_ts()}.json")
                    shutil.copy2(self.path, bak)
                except Exception:
                    pass
            atomic_write_text(self.path, json.dumps(base, indent=2), encoding="utf-8")
