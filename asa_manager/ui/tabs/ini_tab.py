from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from asa_manager.ui.tabs.protocols import IniTabApp


def build_ini_tab(app: IniTabApp, parent: ttk.Frame) -> None:
    parent.columnconfigure(0, weight=2)
    parent.columnconfigure(1, weight=1)
    parent.rowconfigure(2, weight=1)

    ini_top = ttk.Frame(parent)
    ini_top.grid(row=0, column=0, columnspan=2, sticky="ew")
    ini_top.columnconfigure(1, weight=1)

    ttk.Label(ini_top, text="Target").grid(row=0, column=0, sticky="w")
    app.lbl_ini_target = ttk.Label(ini_top, text="(not loaded)")
    app.lbl_ini_target.grid(row=0, column=1, sticky="w", padx=6)

    ttk.Button(ini_top, text="Load GameUserSettings.ini", command=app.load_gameusersettings).grid(row=0, column=2, padx=4)
    ttk.Button(ini_top, text="Load Game.ini", command=app.load_game_ini).grid(row=0, column=3, padx=4)
    ttk.Button(ini_top, text="Open Live + Staging", command=app.open_loaded_ini).grid(row=0, column=4, padx=4)
    ttk.Button(ini_top, text="Resync from Upstream", command=app._ini_resync_from_upstream).grid(row=0, column=5, padx=4)

    ttk.Label(ini_top, text="Filter").grid(row=1, column=0, sticky="w", pady=(6, 0))
    ent_filter = ttk.Entry(ini_top, textvariable=app.var_ini_filter)
    ent_filter.grid(row=1, column=1, sticky="ew", padx=6, pady=(6, 0))
    ent_filter.bind("<KeyRelease>", lambda _event: app._ini_refresh_tree())

    tree_frame = ttk.Frame(parent)
    tree_frame.grid(row=2, column=0, sticky="nsew", padx=(0, 10))
    tree_frame.columnconfigure(0, weight=1)
    tree_frame.rowconfigure(0, weight=1)

    app.tree_ini = ttk.Treeview(tree_frame, columns=("value",), show="tree headings")
    app.tree_ini.heading("#0", text="Section / Key")
    app.tree_ini.heading("value", text="Value")
    app.tree_ini.column("value", width=420, anchor="w")
    app.tree_ini.grid(row=0, column=0, sticky="nsew")

    vs_tree = ttk.Scrollbar(tree_frame, orient="vertical", command=app.tree_ini.yview)
    app.tree_ini.configure(yscrollcommand=vs_tree.set)
    vs_tree.grid(row=0, column=1, sticky="ns")

    app.tree_ini.bind("<<TreeviewSelect>>", lambda _event: app._ini_on_select())

    editor = ttk.LabelFrame(parent, text="Edit Selected Line", padding=10)
    editor.grid(row=2, column=1, sticky="nsew")
    editor.columnconfigure(1, weight=1)

    ttk.Label(editor, text="Section").grid(row=0, column=0, sticky="w")
    ttk.Entry(editor, textvariable=app.var_ini_section, state="readonly").grid(row=0, column=1, sticky="ew", padx=6)

    ttk.Label(editor, text="Key").grid(row=1, column=0, sticky="w", pady=(6, 0))
    ttk.Entry(editor, textvariable=app.var_ini_key, state="readonly").grid(row=1, column=1, sticky="ew", padx=6, pady=(6, 0))

    ttk.Label(editor, text="Value").grid(row=2, column=0, sticky="w", pady=(10, 0))

    app.ent_ini_value = ttk.Entry(editor, textvariable=app.var_ini_value)
    app.cmb_ini_bool = ttk.Combobox(editor, textvariable=app.var_ini_bool, state="readonly", values=["True", "False"])

    app.ent_ini_value.grid(row=2, column=1, sticky="ew", padx=6, pady=(10, 0))
    app.cmb_ini_bool.grid_forget()

    app.scale_ini = ttk.Scale(editor, variable=app.var_ini_scale, from_=0.0, to=10.0, command=app._ini_scale_changed)
    app.scale_ini.grid(row=3, column=0, columnspan=2, sticky="ew", pady=(10, 0))

    app.canvas_ticks = tk.Canvas(editor, height=14, highlightthickness=0)
    app.canvas_ticks.grid(row=4, column=0, columnspan=2, sticky="ew")

    btn_line = ttk.Frame(editor)
    btn_line.grid(row=5, column=0, columnspan=2, sticky="ew", pady=(10, 0))
    ttk.Button(btn_line, text="Delete Selected Line", command=app._ini_delete_selected).grid(row=0, column=0, sticky="w")

    ttk.Label(
        editor,
        text="Edits are staged and auto-saved.\n"
        "On Start: staging is copied into the server folder.\n"
        "On Stop (Safe): baseline is restored into the server folder.",
        wraplength=360,
    ).grid(row=6, column=0, columnspan=2, sticky="w", pady=(12, 0))

    app.ent_ini_value.bind("<KeyRelease>", lambda _event: app._ini_schedule_apply())
    app.cmb_ini_bool.bind("<<ComboboxSelected>>", lambda _event: app._ini_schedule_apply())

    add_box = ttk.LabelFrame(parent, text="Add / Append Line", padding=10)
    add_box.grid(row=3, column=0, columnspan=2, sticky="ew", pady=(10, 0))
    add_box.columnconfigure(1, weight=1)
    add_box.columnconfigure(3, weight=1)

    ttk.Label(add_box, text="Section").grid(row=0, column=0, sticky="w")
    ttk.Entry(add_box, textvariable=app.var_ini_add_section).grid(row=0, column=1, sticky="ew", padx=6)

    ttk.Label(add_box, text="Key").grid(row=0, column=2, sticky="w")
    ttk.Entry(add_box, textvariable=app.var_ini_add_key).grid(row=0, column=3, sticky="ew", padx=6)

    ttk.Label(add_box, text="Value").grid(row=1, column=0, sticky="w", pady=(6, 0))
    ttk.Entry(add_box, textvariable=app.var_ini_add_value).grid(row=1, column=1, columnspan=3, sticky="ew", padx=6, pady=(6, 0))

    add_btns = ttk.Frame(add_box)
    add_btns.grid(row=2, column=1, columnspan=3, sticky="w", pady=(8, 0))
    ttk.Button(add_btns, text="Append Line (duplicate keys allowed)", command=app._ini_append_line).grid(row=0, column=0, padx=(0, 8))
    ttk.Button(add_btns, text="Set/Replace First Occurrence", command=app._ini_set_line).grid(row=0, column=1)