from __future__ import annotations

from typing import Any, Sequence

import tkinter as tk
from tkinter import ttk

from asa_manager.ui.tabs.protocols import ServerTabApp
from asa_manager.ui.window_support import HoverTooltip


def build_server_tab(
    app: ServerTabApp,
    parent: ttk.Frame,
    *,
    theme: dict[str, str],
    vcmd: tuple[Any, ...],
    map_values: Sequence[str],
) -> None:
    parent.columnconfigure(0, weight=1)
    parent.columnconfigure(1, weight=1)

    lf_profiles = ttk.LabelFrame(parent, text="Server Profiles", padding=10)
    lf_profiles.grid(row=0, column=0, columnspan=2, sticky="ew", padx=5, pady=5)
    lf_profiles.columnconfigure(1, weight=1)

    ttk.Label(lf_profiles, text="Active Server").grid(row=0, column=0, sticky="w")
    app.cmb_server_profile = ttk.Combobox(
        lf_profiles,
        textvariable=app.var_server_profile,
        state="readonly",
        values=[],
    )
    app.cmb_server_profile.grid(row=0, column=1, sticky="ew", padx=6)
    app.cmb_server_profile.bind("<<ComboboxSelected>>", lambda _event: app._on_server_profile_selected())

    profile_actions = ttk.Frame(lf_profiles)
    profile_actions.grid(row=0, column=2, sticky="e")
    ttk.Button(profile_actions, text="Add", command=app._add_server_profile).grid(row=0, column=0, padx=(0, 6))
    ttk.Button(profile_actions, text="Rename", command=app._rename_server_profile).grid(row=0, column=1, padx=(0, 6))
    ttk.Button(profile_actions, text="Remove", command=app._remove_server_profile).grid(row=0, column=2)

    lf_paths = ttk.LabelFrame(parent, text="Paths", padding=10)
    lf_paths.grid(row=1, column=0, columnspan=2, sticky="ew", padx=5, pady=5)
    lf_paths.columnconfigure(1, weight=1)
    lf_paths.columnconfigure(4, weight=1)

    ttk.Label(lf_paths, text="SteamCMD Directory").grid(row=0, column=0, sticky="w")
    ttk.Entry(lf_paths, textvariable=app.var_steamcmd_dir).grid(row=0, column=1, sticky="ew", padx=6)
    ttk.Button(lf_paths, text="Browse", command=app._browse_steamcmd).grid(row=0, column=2)

    ttk.Label(lf_paths, text="Server Install Directory").grid(row=0, column=3, sticky="w", padx=(18, 0))
    ttk.Entry(lf_paths, textvariable=app.var_server_dir).grid(row=0, column=4, sticky="ew", padx=6)
    ttk.Button(lf_paths, text="Browse", command=app._browse_server_dir).grid(row=0, column=5)

    lf_server = ttk.LabelFrame(parent, text="Server Settings", padding=10)
    lf_server.grid(row=2, column=0, sticky="nsew", padx=5, pady=5)
    lf_server.columnconfigure(1, weight=1)

    lf_ops = ttk.LabelFrame(parent, text="Operations", padding=10)
    lf_ops.grid(row=2, column=1, sticky="nsew", padx=5, pady=5)
    lf_ops.columnconfigure(1, weight=1)

    ttk.Label(lf_server, text="Map Preset").grid(row=0, column=0, sticky="w")
    app.cmb_map = ttk.Combobox(
        lf_server,
        textvariable=app.var_map_preset,
        state="readonly",
        values=list(map_values),
    )
    app.cmb_map.grid(row=0, column=1, sticky="ew", padx=6)
    app.cmb_map.bind("<<ComboboxSelected>>", lambda _event: app._sync_map_mode())

    ttk.Label(lf_server, text="Custom Map Name").grid(row=1, column=0, sticky="w")
    app.ent_map_custom = ttk.Entry(lf_server, textvariable=app.var_map_custom)
    app.ent_map_custom.grid(row=1, column=1, sticky="ew", padx=6)

    ttk.Label(lf_server, text="Server Name").grid(row=2, column=0, sticky="w")
    ttk.Entry(lf_server, textvariable=app.var_server_name).grid(row=2, column=1, sticky="ew", padx=6)

    ttk.Label(lf_server, text="Port").grid(row=3, column=0, sticky="w")
    ttk.Entry(lf_server, textvariable=app.var_port, validate="key", validatecommand=vcmd).grid(row=3, column=1, sticky="ew", padx=6)

    ttk.Label(lf_server, text="Query Port").grid(row=4, column=0, sticky="w")
    ttk.Entry(lf_server, textvariable=app.var_query_port, validate="key", validatecommand=vcmd).grid(row=4, column=1, sticky="ew", padx=6)

    ttk.Label(lf_server, text="Max Players").grid(row=5, column=0, sticky="w")
    ttk.Entry(lf_server, textvariable=app.var_max_players, validate="key", validatecommand=vcmd).grid(row=5, column=1, sticky="ew", padx=6)

    ttk.Label(lf_server, text="Join Password").grid(row=6, column=0, sticky="w")
    ttk.Entry(lf_server, textvariable=app.var_join_password).grid(row=6, column=1, sticky="ew", padx=6)

    ttk.Label(lf_server, text="Admin Password (RCON/Admin)").grid(row=7, column=0, sticky="w")
    ttk.Entry(lf_server, textvariable=app.var_admin_password).grid(row=7, column=1, sticky="ew", padx=6)

    ttk.Label(lf_server, text="Mods (comma separated)").grid(row=8, column=0, sticky="nw", pady=(6, 0))
    mods_frame = ttk.Frame(lf_server)
    mods_frame.grid(row=8, column=1, sticky="ew", padx=6, pady=(6, 0))
    mods_frame.columnconfigure(0, weight=1)

    app.txt_mods = tk.Text(
        mods_frame,
        height=4,
        wrap="none",
        background=theme["surface"],
        foreground=theme["text"],
        insertbackground=theme["text"],
        selectbackground=theme["accent_light"],
        highlightthickness=1,
        highlightbackground=theme["border"],
        highlightcolor=theme["accent"],
    )
    app.txt_mods.grid(row=0, column=0, sticky="ew")

    xscroll = ttk.Scrollbar(mods_frame, orient="horizontal", command=app.txt_mods.xview)
    xscroll.grid(row=1, column=0, sticky="ew", pady=(2, 0))
    app.txt_mods.configure(xscrollcommand=xscroll.set)

    ttk.Label(lf_server, text="Custom Server Arguments (optional)").grid(row=9, column=0, sticky="w", pady=(8, 0))
    app.ent_custom_start_args = ttk.Entry(lf_server, textvariable=app.var_custom_start_args)
    app.ent_custom_start_args.grid(row=9, column=1, sticky="ew", padx=6, pady=(8, 0))
    ttk.Label(lf_server, text="").grid(row=10, column=1, sticky="w", padx=6, pady=(2, 0))
    app._custom_args_tooltip = HoverTooltip(app.ent_custom_start_args, "Example: -Parameter1 -Parameter2")

    actions = ttk.Frame(lf_server, padding=(0, 10, 0, 0))
    actions.grid(row=11, column=0, columnspan=2, sticky="ew")
    actions.columnconfigure(0, weight=1)
    actions.columnconfigure(1, weight=1)
    actions.columnconfigure(2, weight=1)

    app.btn_first_install = ttk.Button(actions, text="First Install", command=app.first_install)
    app.btn_update_validate = ttk.Button(actions, text="Update / Validate", command=app.update_validate)
    app.btn_update_restart = ttk.Button(actions, text="Update / Restart (Safe)", command=app.update_and_restart_safe)
    app.btn_start = ttk.Button(actions, text="Start Server", command=app.start_server)
    app.btn_stop = ttk.Button(actions, text="Stop Server (Safe)", command=app.stop_server_safe)
    app.btn_backup_now = ttk.Button(actions, text="Backup Now", command=app.backup_now)

    app.btn_first_install.grid(row=0, column=0, padx=5, pady=(0, 6), sticky="ew")
    app.btn_stop.grid(row=0, column=1, padx=5, pady=(0, 6), sticky="ew")
    app.btn_start.grid(row=0, column=2, padx=5, pady=(0, 6), sticky="ew")
    app.btn_update_validate.grid(row=1, column=0, padx=5, sticky="ew")
    app.btn_update_restart.grid(row=1, column=1, padx=5, sticky="ew")
    app.btn_backup_now.grid(row=1, column=2, padx=5, sticky="ew")

    update_frame = ttk.LabelFrame(lf_ops, text="Update Options", padding=8)
    update_frame.grid(row=0, column=0, columnspan=3, sticky="ew", pady=(10, 0))
    update_frame.columnconfigure(1, weight=1)

    ttk.Checkbutton(update_frame, text="Validate on Update", variable=app.var_validate_on_update).grid(row=0, column=0, sticky="w")
    ttk.Label(
        update_frame,
        text="Runs SteamCMD validation to repair missing or corrupt files (slower updates).",
        wraplength=380,
        justify="left",
    ).grid(row=1, column=0, columnspan=2, sticky="w", padx=(24, 0))
    ttk.Checkbutton(
        update_frame,
        text="Update on startup (before starting server)",
        variable=app.var_update_on_startup,
    ).grid(row=2, column=0, columnspan=2, sticky="w", pady=(6, 0))
    ttk.Label(
        update_frame,
        text="Checks for updates when launching the app and before starting the server.",
        wraplength=380,
        justify="left",
    ).grid(row=3, column=0, columnspan=2, sticky="w", padx=(24, 0))

    app.chk_auto_update_restart = ttk.Checkbutton(
        update_frame,
        text="Auto Update & Restart",
        variable=app.var_auto_update_restart,
        command=app._sync_auto_update_scheduler,
    )
    app.chk_auto_update_restart.grid(row=4, column=0, sticky="w", pady=(6, 0))
    ttk.Label(
        update_frame,
        text="Schedules a daily update window and restarts the server after applying updates.",
        wraplength=380,
        justify="left",
    ).grid(row=5, column=0, columnspan=2, sticky="w", padx=(24, 0))
    ttk.Label(update_frame, text="Schedule Time (HH:MM)").grid(row=6, column=0, sticky="w", pady=(6, 0))
    ttk.Entry(update_frame, textvariable=app.var_auto_update_time).grid(row=6, column=1, sticky="ew", padx=6, pady=(6, 0))
    app.btn_auto_update_test = ttk.Button(update_frame, text="Test", command=app.auto_update_test)
    app.btn_auto_update_test.grid(row=6, column=2, padx=(6, 0), pady=(6, 0))

    backup_frame = ttk.LabelFrame(lf_ops, text="Backup", padding=8)
    backup_frame.grid(row=1, column=0, columnspan=3, sticky="ew", pady=(10, 0))
    backup_frame.columnconfigure(1, weight=1)

    app.chk_auto_backup = ttk.Checkbutton(
        backup_frame,
        text="Automatic Backups",
        variable=app.var_auto_backup_enabled,
        command=app._sync_auto_backup_input_state,
    )
    app.chk_auto_backup.grid(row=0, column=0, sticky="w")

    ttk.Label(backup_frame, text="Backup Interval (minutes)").grid(row=0, column=1, sticky="w", padx=(6, 0))
    app.ent_auto_backup_interval = ttk.Entry(
        backup_frame,
        textvariable=app.var_auto_backup_interval_min,
        validate="key",
        validatecommand=vcmd,
        width=10,
    )
    app.ent_auto_backup_interval.grid(row=0, column=2, sticky="w", padx=(6, 0))

    app.chk_backup_on_stop = ttk.Checkbutton(
        backup_frame,
        text="Backup on Stop",
        variable=app.var_backup_on_stop,
        command=app._sync_backup_label_texts,
    )
    app.chk_backup_on_stop.grid(row=1, column=0, sticky="w")

    ttk.Label(backup_frame, text="Backup Directory").grid(row=2, column=0, sticky="w")
    ttk.Entry(backup_frame, textvariable=app.var_backup_dir).grid(row=2, column=1, sticky="ew", padx=6)
    ttk.Button(backup_frame, text="Browse", command=app._browse_backup_dir).grid(row=2, column=2, padx=(6, 0))

    ttk.Label(backup_frame, text="Retention (zip count)").grid(row=3, column=0, sticky="w")
    ttk.Entry(backup_frame, textvariable=app.var_backup_retention, validate="key", validatecommand=vcmd).grid(row=3, column=1, sticky="ew", padx=6)

    ttk.Checkbutton(
        lf_ops,
        text="Start server on app launch (last profile)",
        variable=app.var_auto_start_on_launch,
    ).grid(row=2, column=0, columnspan=3, sticky="w", pady=(10, 0))

    ttk.Checkbutton(
        lf_ops,
        text="Hide GameAnalytics debug spam (console only)",
        variable=app.var_hide_gameanalytics_console_logs,
        command=app._sync_console_log_filter_state,
    ).grid(row=3, column=0, columnspan=3, sticky="w", pady=(10, 0))