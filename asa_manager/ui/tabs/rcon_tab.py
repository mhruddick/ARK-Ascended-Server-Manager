from __future__ import annotations

from tkinter import ttk

from asa_manager.ui.tabs.protocols import RconTabApp


def build_rcon_tab(app: RconTabApp, parent: ttk.Frame) -> None:
    parent.columnconfigure(0, weight=1)

    lf_rcon = ttk.LabelFrame(parent, text="RCON", padding=10)
    lf_rcon.grid(row=0, column=0, sticky="ew")
    lf_rcon.columnconfigure(1, weight=1)

    ttk.Label(lf_rcon, text="Saved Commands").grid(row=0, column=0, sticky="w")
    app.cmb_rcon_saved = ttk.Combobox(lf_rcon, textvariable=app.var_rcon_saved, state="readonly", values=[])
    app.cmb_rcon_saved.grid(row=0, column=1, sticky="ew", padx=6)
    app.cmb_rcon_saved.bind("<<ComboboxSelected>>", lambda _event: app.var_rcon_cmd.set(app.var_rcon_saved.get()))

    ttk.Label(lf_rcon, text="Command").grid(row=1, column=0, sticky="w", pady=(8, 0))
    app.ent_rcon_cmd = ttk.Entry(lf_rcon, textvariable=app.var_rcon_cmd)
    app.ent_rcon_cmd.grid(row=1, column=1, sticky="ew", padx=6, pady=(8, 0))
    app.ent_rcon_cmd.bind("<Return>", lambda _event: app.send_rcon())

    app.btn_rcon_send = ttk.Button(lf_rcon, text="Send", command=app.send_rcon)
    app.btn_rcon_send.grid(row=1, column=2, pady=(8, 0))

    btn_row = ttk.Frame(lf_rcon)
    btn_row.grid(row=2, column=1, sticky="w", padx=6, pady=(10, 0))
    ttk.Button(btn_row, text="Save Command", command=app._rcon_save_current).grid(row=0, column=0, padx=(0, 6))
    ttk.Button(btn_row, text="Remove Selected", command=app._rcon_remove_selected).grid(row=0, column=1)

    ttk.Label(parent, text="Responses are written to the Console tab.").grid(row=1, column=0, sticky="w", pady=(8, 0))