from __future__ import annotations

import ctypes
import os
import sys
from pathlib import Path
from typing import Optional

import tkinter as tk
from tkinter import font as tkfont
from tkinter import ttk

THEME_COLORS = {
    "bg": "#f5f7fb",
    "surface": "#ffffff",
    "border": "#d7deea",
    "text": "#1f2937",
    "muted": "#6b7280",
    "accent": "#2563eb",
    "accent_dark": "#1d4ed8",
    "accent_light": "#e6eefc",
    "console_bg": "#0b1220",
    "console_fg": "#e2e8f0",
    "console_select": "#1e293b",
}


def set_windows_appusermodel_id(app_id: str) -> None:
    if os.name != "nt":
        return
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(app_id)
    except Exception:
        pass


def _set_tk_window_icon_from_ico(root: tk.Tk, ico_path: str) -> None:
    if os.name != "nt":
        return

    try:
        hwnd = root.winfo_id()
        user32 = ctypes.windll.user32

        wm_seticon = 0x0080
        icon_small = 0
        icon_big = 1
        image_icon = 1
        lr_loadfromfile = 0x0010
        lr_defaultsize = 0x0040

        hicon_small = user32.LoadImageW(None, ico_path, image_icon, 16, 16, lr_loadfromfile)
        hicon_big = user32.LoadImageW(None, ico_path, image_icon, 32, 32, lr_loadfromfile | lr_defaultsize)

        if hicon_small:
            user32.SendMessageW(hwnd, wm_seticon, icon_small, hicon_small)
        if hicon_big:
            user32.SendMessageW(hwnd, wm_seticon, icon_big, hicon_big)
    except Exception:
        pass


def _set_tk_window_icon_from_exe(root: tk.Tk) -> None:
    if os.name != "nt":
        return
    try:
        hwnd = root.winfo_id()
        user32 = ctypes.windll.user32
        shell32 = ctypes.windll.shell32

        wm_seticon = 0x0080
        icon_small = 0
        icon_big = 1

        exe_path = os.path.abspath(sys.executable)

        large = (ctypes.c_void_p * 1)()
        small = (ctypes.c_void_p * 1)()

        count = shell32.ExtractIconExW(exe_path, 0, large, small, 1)
        if count <= 0:
            return

        if small[0]:
            user32.SendMessageW(hwnd, wm_seticon, icon_small, small[0])
        if large[0]:
            user32.SendMessageW(hwnd, wm_seticon, icon_big, large[0])
    except Exception:
        pass


def apply_window_icon(root: tk.Tk, ico_path: Optional[str] = None) -> None:
    try:
        if ico_path and Path(ico_path).exists():
            root.iconbitmap(ico_path)
            _set_tk_window_icon_from_ico(root, ico_path)
        else:
            _set_tk_window_icon_from_exe(root)
    except Exception:
        _set_tk_window_icon_from_exe(root)


def configure_modern_theme(root: tk.Tk) -> None:
    style = ttk.Style()
    if "clam" in style.theme_names():
        style.theme_use("clam")

    default_font = tkfont.nametofont("TkDefaultFont")
    default_font.configure(family="Segoe UI", size=10)
    tkfont.nametofont("TkTextFont").configure(family="Segoe UI", size=10)
    tkfont.nametofont("TkHeadingFont").configure(family="Segoe UI Semibold", size=10)

    theme = THEME_COLORS
    root.configure(bg=theme["bg"])

    style.configure(
        ".",
        background=theme["bg"],
        foreground=theme["text"],
        bordercolor=theme["border"],
        lightcolor=theme["border"],
        darkcolor=theme["border"],
        troughcolor=theme["bg"],
        focuscolor=theme["accent"],
        borderwidth=1,
    )

    style.configure("TFrame", background=theme["bg"])
    style.configure("TLabel", background=theme["bg"], foreground=theme["text"])
    style.configure("TSeparator", background=theme["border"])

    style.configure("TLabelframe", background=theme["bg"], bordercolor=theme["border"])
    style.configure(
        "TLabelframe.Label",
        background=theme["bg"],
        foreground=theme["text"],
        font=("Segoe UI Semibold", 10),
    )

    style.configure(
        "TButton",
        background=theme["surface"],
        foreground=theme["text"],
        padding=(12, 6),
        relief="flat",
        borderwidth=1,
    )
    style.map(
        "TButton",
        background=[
            ("active", theme["accent_light"]),
            ("pressed", theme["accent_light"]),
            ("disabled", theme["bg"]),
        ],
        foreground=[("disabled", theme["muted"])],
    )

    style.configure(
        "TEntry",
        fieldbackground=theme["surface"],
        foreground=theme["text"],
        padding=4,
    )
    style.configure(
        "TCombobox",
        fieldbackground=theme["surface"],
        background=theme["surface"],
        foreground=theme["text"],
        padding=4,
    )
    style.map(
        "TCombobox",
        fieldbackground=[("readonly", theme["surface"])],
        foreground=[("readonly", theme["text"])],
        selectbackground=[("readonly", theme["accent_light"])],
    )

    style.configure("TCheckbutton", background=theme["bg"], foreground=theme["text"])
    style.configure("TRadiobutton", background=theme["bg"], foreground=theme["text"])
    style.configure("TScale", background=theme["bg"], troughcolor=theme["border"])

    style.configure("TNotebook", background=theme["bg"], borderwidth=0)
    style.configure(
        "TNotebook.Tab",
        background=theme["bg"],
        foreground=theme["muted"],
        padding=(14, 8),
    )
    style.map(
        "TNotebook.Tab",
        background=[("selected", theme["surface"])],
        foreground=[("selected", theme["text"])],
    )

    style.configure(
        "Treeview",
        background=theme["surface"],
        fieldbackground=theme["surface"],
        foreground=theme["text"],
        rowheight=24,
        bordercolor=theme["border"],
    )
    style.map(
        "Treeview",
        background=[("selected", theme["accent"])],
        foreground=[("selected", "#ffffff")],
    )
    style.configure(
        "Treeview.Heading",
        background=theme["bg"],
        foreground=theme["text"],
        relief="flat",
        padding=(8, 6),
    )

    style.configure(
        "Vertical.TScrollbar",
        background=theme["border"],
        troughcolor=theme["bg"],
        arrowcolor=theme["text"],
    )
    style.configure(
        "Horizontal.TScrollbar",
        background=theme["border"],
        troughcolor=theme["bg"],
        arrowcolor=theme["text"],
    )


def configure_dpi_awareness() -> None:
    if os.name != "nt":
        return
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
        return
    except Exception:
        pass
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass


def apply_tk_scaling(root: tk.Tk) -> None:
    try:
        dpi = root.winfo_fpixels("1i")
        scaling = max(1.0, dpi / 72.0)
        root.tk.call("tk", "scaling", scaling)
    except Exception:
        pass


def _scaled_dimension(root: tk.Tk, size: int) -> int:
    try:
        scaling = float(root.tk.call("tk", "scaling"))
    except Exception:
        scaling = 1.0
    return max(1, int(size * scaling))


class HoverTooltip:
    def __init__(self, widget: tk.Widget, text: str, delay_ms: int = 500) -> None:
        self.widget = widget
        self.text = text
        self.delay_ms = delay_ms
        self._after_id: Optional[str] = None
        self._tip_window: Optional[tk.Toplevel] = None

        self.widget.bind("<Enter>", self._schedule, add="+")
        self.widget.bind("<Leave>", self._hide, add="+")
        self.widget.bind("<ButtonPress>", self._hide, add="+")
        self.widget.bind("<FocusOut>", self._hide, add="+")

    def _schedule(self, _event: tk.Event) -> None:
        self._cancel()
        self._after_id = self.widget.after(self.delay_ms, self._show)

    def _cancel(self) -> None:
        if self._after_id:
            try:
                self.widget.after_cancel(self._after_id)
            except Exception:
                pass
            self._after_id = None

    def _show(self) -> None:
        if self._tip_window or not self.text:
            return
        theme = THEME_COLORS
        self._tip_window = tk.Toplevel(self.widget)
        self._tip_window.overrideredirect(True)
        try:
            self._tip_window.attributes("-topmost", True)
        except Exception:
            pass

        frame = tk.Frame(
            self._tip_window,
            background=theme["surface"],
            borderwidth=1,
            relief="solid",
        )
        label = tk.Label(
            frame,
            text=self.text,
            background=theme["surface"],
            foreground=theme["text"],
            padx=8,
            pady=4,
        )
        label.pack()
        frame.pack()

        self._tip_window.update_idletasks()
        x = self.widget.winfo_rootx() + 10
        y = self.widget.winfo_rooty() + self.widget.winfo_height() + 6
        self._tip_window.geometry(f"+{x}+{y}")

    def _hide(self, _event: tk.Event) -> None:
        self._cancel()
        if self._tip_window:
            try:
                self._tip_window.destroy()
            except Exception:
                pass
            self._tip_window = None


def apply_min_window_size(root: tk.Tk, width: int, height: int) -> None:
    scaled_w = _scaled_dimension(root, width)
    scaled_h = _scaled_dimension(root, height)
    screen_w = root.winfo_screenwidth()
    screen_h = root.winfo_screenheight()
    root.minsize(min(scaled_w, screen_w), min(scaled_h, screen_h))


def apply_initial_window_geometry(root: tk.Tk, width: int, height: int) -> None:
    scaled_w = _scaled_dimension(root, width)
    scaled_h = _scaled_dimension(root, height)
    screen_w = root.winfo_screenwidth()
    screen_h = root.winfo_screenheight()
    target_w = min(scaled_w, int(screen_w * 0.95))
    target_h = min(scaled_h, int(screen_h * 0.9))
    root.geometry(f"{target_w}x{target_h}")