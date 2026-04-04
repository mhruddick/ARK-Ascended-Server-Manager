from __future__ import annotations

import tkinter as tk
from tkinter import font as tkfont
from tkinter import ttk

from asa_manager.ui.tabs.protocols import ConsolePanelApp


def build_console_panel(app: ConsolePanelApp, parent: ttk.Frame, *, theme: dict[str, str]) -> None:
    parent.columnconfigure(0, weight=1)
    parent.rowconfigure(0, weight=1)

    lf_console = ttk.LabelFrame(parent, text="Console", padding=5)
    lf_console.grid(row=0, column=0, sticky="nsew")
    lf_console.columnconfigure(0, weight=1)
    lf_console.rowconfigure(0, weight=1)

    app.txt_log = tk.Text(
        lf_console,
        height=12,
        wrap="word",
        state="disabled",
        background=theme["console_bg"],
        foreground=theme["console_fg"],
        insertbackground=theme["console_fg"],
        selectbackground=theme["console_select"],
        highlightthickness=1,
        highlightbackground=theme["border"],
        highlightcolor=theme["accent"],
        font=tkfont.nametofont("TkFixedFont"),
    )
    vs = ttk.Scrollbar(lf_console, orient="vertical", command=app.txt_log.yview)
    app.txt_log.configure(yscrollcommand=vs.set)
    app.txt_log.grid(row=0, column=0, sticky="nsew")
    vs.grid(row=0, column=1, sticky="ns")