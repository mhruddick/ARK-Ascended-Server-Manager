from __future__ import annotations

import json
import logging
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from asa_manager.domain.paths import (
    BASELINE_DIR_NAME,
    GAMEUSERSETTINGS_REL,
    GAME_INI_REL,
    STAGING_DIR_NAME,
    server_root,
)
from asa_manager.persistence.support import atomic_write_text, ensure_dir, file_sha256, now_ts


@dataclass
class IniLine:
    kind: str
    raw: str
    section: str = ""
    key: str = ""
    value: str = ""


class IniDocument:
    def __init__(self, lines: List[IniLine]):
        self.lines = lines

    @staticmethod
    def parse(text: str) -> "IniDocument":
        cur_section = ""
        out: List[IniLine] = []
        for raw in text.splitlines(True):
            stripped = raw.strip()
            if stripped.startswith("[") and stripped.endswith("]"):
                cur_section = stripped[1:-1].strip()
                out.append(IniLine(kind="section", raw=raw, section=cur_section))
                continue
            if not stripped or stripped.startswith(";") or stripped.startswith("#"):
                out.append(IniLine(kind="other", raw=raw, section=cur_section))
                continue
            if "=" in raw:
                key_raw, value_raw = raw.split("=", 1)
                key = key_raw.strip()
                value = value_raw.strip().rstrip("\r\n")
                out.append(IniLine(kind="kv", raw=raw, section=cur_section, key=key, value=value))
                continue
            out.append(IniLine(kind="other", raw=raw, section=cur_section))
        return IniDocument(out)

    def is_effectively_empty(self) -> bool:
        for line in self.lines:
            if line.kind == "kv":
                return False
            if line.kind == "section":
                continue
        return True

    def kv_entries_by_section(self) -> Dict[str, List[Tuple[int, str, str]]]:
        out: Dict[str, List[Tuple[int, str, str]]] = {}
        for idx, line in enumerate(self.lines):
            if line.kind == "kv":
                out.setdefault(line.section, []).append((idx, line.key, line.value))
        return out

    def get_last_value_map(self) -> Dict[str, Dict[str, str]]:
        data: Dict[str, Dict[str, str]] = {}
        for line in self.lines:
            if line.kind == "kv":
                data.setdefault(line.section, {})[line.key] = line.value
        return data

    def ensure_section(self, section: str) -> None:
        section = section.strip()
        if not section:
            return
        if any(line.kind == "section" and line.section == section for line in self.lines):
            return

        if self.lines and not self.lines[-1].raw.endswith("\n"):
            self.lines[-1].raw += "\n"
        self.lines.append(IniLine(kind="other", raw="\n"))
        self.lines.append(IniLine(kind="section", raw=f"[{section}]\n", section=section))

    def set(self, section: str, key: str, value: str) -> None:
        section = section.strip()
        key = key.strip()
        value = str(value)
        if not section or not key:
            return
        self.ensure_section(section)

        for line in self.lines:
            if line.kind == "kv" and line.section == section and line.key.lower() == key.lower():
                newline = "\r\n" if line.raw.endswith("\r\n") else ("\n" if line.raw.endswith("\n") else "\n")
                line.key = key
                line.value = value
                line.raw = f"{key}={value}{newline}"
                return

        self.append_kv(section, key, value)

    def append_kv(self, section: str, key: str, value: str) -> int:
        section = section.strip()
        key = key.strip()
        value = str(value)
        if not section or not key:
            return -1

        self.ensure_section(section)

        insert_at = None
        for idx, line in enumerate(self.lines):
            if line.kind == "section" and line.section == section:
                insert_at = idx + 1
                for next_idx in range(idx + 1, len(self.lines)):
                    if self.lines[next_idx].kind == "section":
                        insert_at = next_idx
                        break
                    insert_at = next_idx + 1
                break

        if insert_at is None:
            insert_at = len(self.lines)

        self.lines.insert(insert_at, IniLine(kind="kv", raw=f"{key}={value}\n", section=section, key=key, value=value))
        return insert_at

    def update_value_at(self, line_index: int, value: str) -> None:
        if not (0 <= line_index < len(self.lines)):
            return
        line = self.lines[line_index]
        if line.kind != "kv":
            return
        newline = "\r\n" if line.raw.endswith("\r\n") else ("\n" if line.raw.endswith("\n") else "\n")
        line.value = str(value)
        line.raw = f"{line.key}={line.value}{newline}"

    def delete_at(self, line_index: int) -> None:
        if not (0 <= line_index < len(self.lines)):
            return
        if self.lines[line_index].kind != "kv":
            return
        self.lines.pop(line_index)

    def to_text(self) -> str:
        return "".join(line.raw for line in self.lines)


def read_ini(path: Path) -> IniDocument:
    if not path.exists():
        return IniDocument.parse("")
    return IniDocument.parse(path.read_text(encoding="utf-8", errors="ignore"))


def write_ini(path: Path, doc: IniDocument) -> None:
    atomic_write_text(path, doc.to_text(), encoding="utf-8")


def three_way_merge_ini(base: IniDocument, staged: IniDocument, upstream: IniDocument) -> IniDocument:
    base_map = base.get_last_value_map()
    staged_map = staged.get_last_value_map()
    upstream_doc = upstream

    for section, kvs in staged_map.items():
        for key, staged_value in kvs.items():
            base_value = base_map.get(section, {}).get(key, None)
            if base_value is None or staged_value != base_value:
                upstream_doc.set(section, key, staged_value)

    return upstream_doc


@dataclass
class IniStagePaths:
    target_name: str
    live: Path
    baseline: Path
    stage: Path
    stage_base: Path
    stage_meta: Path


def staging_paths(app_base: Path, server_id: str) -> Tuple[Path, Path]:
    root = server_root(app_base, server_id) / STAGING_DIR_NAME
    ensure_dir(root)
    return root / "GameUserSettings.ini", root / "Game.ini"


def ini_stage_paths(app_base: Path, server_id: str, server_dir: Path, target: str) -> IniStagePaths:
    live_gus = server_dir / GAMEUSERSETTINGS_REL
    live_game = server_dir / GAME_INI_REL

    baseline_root = server_root(app_base, server_id) / BASELINE_DIR_NAME
    baseline_gus = baseline_root / "GameUserSettings.ini"
    baseline_game = baseline_root / "Game.ini"

    stage_gus, stage_game = staging_paths(app_base, server_id)

    if target == "gus":
        stage = stage_gus
        live = live_gus
        baseline = baseline_gus
        stage_base = stage_gus.with_suffix(".base.ini")
        stage_meta = stage_gus.with_suffix(".meta.json")
    else:
        stage = stage_game
        live = live_game
        baseline = baseline_game
        stage_base = stage_game.with_suffix(".base.ini")
        stage_meta = stage_game.with_suffix(".meta.json")

    return IniStagePaths(
        target_name=target,
        live=live,
        baseline=baseline,
        stage=stage,
        stage_base=stage_base,
        stage_meta=stage_meta,
    )


def ensure_ini_staging_synced(paths: IniStagePaths, server_running: bool, logger: Optional[logging.Logger] = None) -> None:
    ensure_dir(paths.stage.parent)

    def log(msg: str) -> None:
        if logger:
            logger.info(msg)

    if server_running:
        upstream = paths.baseline if paths.baseline.exists() else paths.live
    else:
        upstream = paths.live if paths.live.exists() else paths.baseline

    upstream_exists = upstream.exists() if upstream is not None else False

    if not paths.stage.exists():
        if upstream_exists:
            shutil.copy2(upstream, paths.stage)
            shutil.copy2(upstream, paths.stage_base)
            log(f"INI staging created from upstream: {paths.stage.name}")
        else:
            write_ini(paths.stage, IniDocument.parse(""))
            write_ini(paths.stage_base, IniDocument.parse(""))
            log(f"INI staging created empty: {paths.stage.name}")

        meta = {
            "created": now_ts(),
            "upstream_path": str(upstream) if upstream else "",
            "upstream_hash": file_sha256(upstream) if upstream else "",
        }
        try:
            atomic_write_text(paths.stage_meta, json.dumps(meta, indent=2), encoding="utf-8")
        except Exception:
            pass
        return

    try:
        stage_doc = read_ini(paths.stage)
        if paths.stage.stat().st_size == 0 or stage_doc.is_effectively_empty():
            if upstream_exists:
                shutil.copy2(upstream, paths.stage)
                shutil.copy2(upstream, paths.stage_base)
                log(f"INI staging repaired from upstream: {paths.stage.name}")
            else:
                write_ini(paths.stage, IniDocument.parse(""))
                write_ini(paths.stage_base, IniDocument.parse(""))
                log(f"INI staging repaired as empty: {paths.stage.name}")
            return
    except Exception:
        if upstream_exists:
            shutil.copy2(upstream, paths.stage)
            shutil.copy2(upstream, paths.stage_base)
            log(f"INI staging force-repaired from upstream: {paths.stage.name}")
        return

    if not paths.stage_base.exists():
        if upstream_exists:
            shutil.copy2(upstream, paths.stage_base)
            log(f"INI stage base created from upstream: {paths.stage_base.name}")
        else:
            shutil.copy2(paths.stage, paths.stage_base)
            log(f"INI stage base created from stage: {paths.stage_base.name}")

    if upstream_exists:
        upstream_hash = file_sha256(upstream)
        base_hash = file_sha256(paths.stage_base)
        if upstream_hash and base_hash and upstream_hash != base_hash:
            base_doc = read_ini(paths.stage_base)
            staged_doc = read_ini(paths.stage)
            upstream_doc = read_ini(upstream)
            merged = three_way_merge_ini(base_doc, staged_doc, upstream_doc)
            write_ini(paths.stage, merged)
            shutil.copy2(upstream, paths.stage_base)

            meta = {
                "last_merge": now_ts(),
                "upstream_path": str(upstream),
                "upstream_hash": upstream_hash,
                "base_hash_before": base_hash,
            }
            try:
                atomic_write_text(paths.stage_meta, json.dumps(meta, indent=2), encoding="utf-8")
            except Exception:
                pass

            log(f"INI staging merged with upstream changes: {paths.stage.name}")
