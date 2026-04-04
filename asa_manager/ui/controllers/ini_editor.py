from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Dict, List, Tuple

from tkinter import messagebox

from asa_manager.domain.paths import BASELINE_DIR_NAME, server_root
from asa_manager.services.ini_staging import ensure_ini_staging_synced, ini_stage_paths, read_ini, write_ini
from asa_manager.ui.controllers.protocols import IniEditorApp


@dataclass(frozen=True)
class IniEditorDeps:
    ini_apply_debounce_ms: int
    open_in_explorer: Callable[[Path, bool], None]


class IniEditorController:
    def __init__(self, app: IniEditorApp, deps: IniEditorDeps):
        self.app = app
        self.deps = deps

    def reset_state(self) -> None:
        self.app._ini_loaded_target = None
        self.app._ini_paths_current = None
        self.app._ini_doc = None
        self.app._ini_items_index = {}
        try:
            self.app.lbl_ini_target.configure(text="(not loaded)")
        except Exception:
            pass

    def load_target(self, target: str) -> None:
        self.app.cfg = self.app._collect_vars_to_cfg()
        self.app._save_active_server_config(self.app.cfg)

        server_dir = Path(self.app.cfg.server_dir)
        (server_root(self.app.app_base, self.app.active_server_id) / BASELINE_DIR_NAME).mkdir(parents=True, exist_ok=True)

        paths = ini_stage_paths(self.app.app_base, self.app.active_server_id, server_dir, target)
        ensure_ini_staging_synced(paths, server_running=self.app._is_server_running(), logger=self.app.logger)

        self.app._ini_loaded_target = target
        self.app._ini_paths_current = paths
        self.app._ini_doc = read_ini(paths.stage)

        if target == "gus":
            self.app.lbl_ini_target.configure(text=f"Editing STAGED GameUserSettings.ini  |  {paths.stage}")
        else:
            self.app.lbl_ini_target.configure(text=f"Editing STAGED Game.ini  |  {paths.stage}")

        if not self.app.var_ini_add_section.get().strip():
            self.app.var_ini_add_section.set("ServerSettings")

        self.refresh_tree()

    def load_gameusersettings(self) -> None:
        self.load_target("gus")

    def load_game_ini(self) -> None:
        self.load_target("game")

    def open_loaded_ini(self) -> None:
        if not self.app._ini_paths_current:
            return
        paths = self.app._ini_paths_current
        self.deps.open_in_explorer(paths.stage, True)
        self.deps.open_in_explorer(paths.live, True)

    def resync_from_upstream(self) -> None:
        if not self.app._ini_paths_current:
            return
        ensure_ini_staging_synced(
            self.app._ini_paths_current,
            server_running=self.app._is_server_running(),
            logger=self.app.logger,
        )
        self.app._ini_doc = read_ini(self.app._ini_paths_current.stage)
        self.refresh_tree()
        self.app._set_status("INI resynced")

    def refresh_tree(self) -> None:
        self.app.tree_ini.delete(*self.app.tree_ini.get_children())
        self.app._ini_items_index.clear()

        if not self.app._ini_doc:
            return

        kv_by_section = self.app._ini_doc.kv_entries_by_section()
        filt = (self.app.var_ini_filter.get() or "").strip().lower()

        idx_to_iid: Dict[int, str] = {}
        selected_idx = self.app._ini_selected_line_idx

        for section, entries in kv_by_section.items():
            visible: List[Tuple[int, str, str]] = []
            for idx, key, val in entries:
                hay = f"{section}\n{key}\n{val}".lower()
                if filt and filt not in hay:
                    continue
                visible.append((idx, key, val))

            if not visible:
                continue

            sec_iid = self.app.tree_ini.insert("", "end", text=f"[{section}]", values=("",))
            self.app.tree_ini.item(sec_iid, open=True)

            counts: Dict[str, int] = {}
            totals: Dict[str, int] = {}
            for _, key, _ in entries:
                totals[key.lower()] = totals.get(key.lower(), 0) + 1

            for idx, key, val in visible:
                key_lower = key.lower()
                counts[key_lower] = counts.get(key_lower, 0) + 1
                label = key if totals.get(key_lower, 0) <= 1 else f"{key} [{counts[key_lower]}]"
                iid = self.app.tree_ini.insert(sec_iid, "end", text=label, values=(val,))
                self.app._ini_items_index[iid] = idx
                idx_to_iid[idx] = iid

        if selected_idx is not None and selected_idx in idx_to_iid:
            iid = idx_to_iid[selected_idx]
            try:
                self.app.tree_ini.selection_set(iid)
                self.app.tree_ini.see(iid)
            except Exception:
                pass

    def on_select(self) -> None:
        sel = self.app.tree_ini.selection()
        if not sel:
            return
        iid = sel[0]
        if iid not in self.app._ini_items_index:
            return
        idx = self.app._ini_items_index[iid]
        assert self.app._ini_doc is not None

        if not (0 <= idx < len(self.app._ini_doc.lines)):
            return
        line = self.app._ini_doc.lines[idx]
        if line.kind != "kv":
            return

        self.app._ini_selected_line_idx = idx
        self.app.var_ini_section.set(line.section)
        self.app.var_ini_key.set(line.key)

        if line.section.strip():
            self.app.var_ini_add_section.set(line.section)

        val = line.value
        value_type = self.detect_value_type(str(val))
        if value_type == "bool":
            self.app.ent_ini_value.grid_forget()
            self.app.cmb_ini_bool.grid(row=2, column=1, sticky="ew", padx=6, pady=(10, 0))
            self.app.var_ini_bool.set("True" if str(val).strip().lower() == "true" else "False")
            self.app.scale_ini.configure(state="disabled")
            self.app.canvas_ticks.delete("all")
        else:
            self.app.cmb_ini_bool.grid_forget()
            self.app.ent_ini_value.grid(row=2, column=1, sticky="ew", padx=6, pady=(10, 0))
            self.app.var_ini_value.set(str(val))

            if value_type in ("int", "float"):
                lo, hi = self.guess_numeric_range(str(val))
                self.app.scale_ini.configure(from_=lo, to=hi, state="normal")
                try:
                    self.app.var_ini_scale.set(float(val))
                except Exception:
                    self.app.var_ini_scale.set(float(lo))
                self.draw_ticks(lo, hi)
            else:
                self.app.scale_ini.configure(state="disabled")
                self.app.canvas_ticks.delete("all")

    def detect_value_type(self, s: str) -> str:
        v = s.strip()
        if v.lower() in ("true", "false"):
            return "bool"
        try:
            int(v)
            return "int"
        except Exception:
            pass
        try:
            float(v)
            return "float"
        except Exception:
            return "str"

    def guess_numeric_range(self, s: str) -> Tuple[float, float]:
        try:
            v = float(s)
        except Exception:
            return (0.0, 10.0)
        if -2.0 <= v <= 2.0:
            return (-5.0, 5.0)
        if 0.0 <= v <= 5.0:
            return (0.0, 10.0)
        if 0.0 <= v <= 100.0:
            return (0.0, 200.0)
        return (min(v * 0.5, v - 1.0), max(v * 1.5, v + 1.0))

    def draw_ticks(self, lo: float, hi: float) -> None:
        self.app.canvas_ticks.delete("all")
        try:
            w = self.app.canvas_ticks.winfo_width()
            if w <= 1:
                self.app.root.after(50, lambda: self.draw_ticks(lo, hi))
                return
        except Exception:
            return

        w = self.app.canvas_ticks.winfo_width()
        h = int(self.app.canvas_ticks["height"])
        n = 11
        for i in range(n):
            x = int((w - 2) * (i / (n - 1))) + 1
            tick_h = 10 if i in (0, n - 1) or i == (n - 1) // 2 else 6
            self.app.canvas_ticks.create_line(x, h, x, h - tick_h)

    def scale_changed(self, _=None) -> None:
        if self.app._ini_selected_line_idx is None:
            return
        cur = self.app.var_ini_value.get().strip()
        value_type = self.detect_value_type(cur)
        if value_type == "int":
            self.app.var_ini_value.set(str(int(round(self.app.var_ini_scale.get()))))
        elif value_type == "float":
            self.app.var_ini_value.set(f"{self.app.var_ini_scale.get():.6f}".rstrip("0").rstrip("."))
        self.schedule_apply()

    def schedule_apply(self) -> None:
        if self.app._ini_apply_after_id:
            try:
                self.app.root.after_cancel(self.app._ini_apply_after_id)
            except Exception:
                pass
        self.app._ini_apply_after_id = self.app.root.after(self.deps.ini_apply_debounce_ms, self.apply_now)

    def apply_now(self) -> None:
        self.app._ini_apply_after_id = None
        if not self.app._ini_doc or not self.app._ini_loaded_target or not self.app._ini_paths_current:
            return
        if self.app._ini_selected_line_idx is None:
            return

        if self.app.cmb_ini_bool.winfo_ismapped():
            val = self.app.var_ini_bool.get().strip()
        else:
            val = self.app.var_ini_value.get()

        self.app._ini_doc.update_value_at(self.app._ini_selected_line_idx, val)
        write_ini(self.app._ini_paths_current.stage, self.app._ini_doc)

        self.refresh_tree()
        self.app._set_status("INI staged")

    def append_line(self) -> None:
        if not self.app._ini_doc or not self.app._ini_paths_current:
            return
        sec = self.app.var_ini_add_section.get().strip()
        key = self.app.var_ini_add_key.get().strip()
        val = self.app.var_ini_add_value.get()

        if not sec or not key:
            messagebox.showerror("INI", "Section and Key are required.")
            return

        idx = self.app._ini_doc.append_kv(sec, key, val)
        if idx < 0:
            return

        write_ini(self.app._ini_paths_current.stage, self.app._ini_doc)
        self.app._ini_selected_line_idx = idx
        self.refresh_tree()
        self.app._set_status("INI line appended")

    def set_line(self) -> None:
        if not self.app._ini_doc or not self.app._ini_paths_current:
            return
        sec = self.app.var_ini_add_section.get().strip()
        key = self.app.var_ini_add_key.get().strip()
        val = self.app.var_ini_add_value.get()

        if not sec or not key:
            messagebox.showerror("INI", "Section and Key are required.")
            return

        self.app._ini_doc.set(sec, key, val)
        write_ini(self.app._ini_paths_current.stage, self.app._ini_doc)
        self.refresh_tree()
        self.app._set_status("INI key set")

    def delete_selected(self) -> None:
        if not self.app._ini_doc or not self.app._ini_paths_current:
            return
        if self.app._ini_selected_line_idx is None:
            return

        idx = self.app._ini_selected_line_idx
        self.app._ini_doc.delete_at(idx)
        write_ini(self.app._ini_paths_current.stage, self.app._ini_doc)

        self.app._ini_selected_line_idx = None
        self.app.var_ini_section.set("")
        self.app.var_ini_key.set("")
        self.app.var_ini_value.set("")
        self.app.var_ini_bool.set("")
        self.refresh_tree()
        self.app._set_status("INI line deleted")