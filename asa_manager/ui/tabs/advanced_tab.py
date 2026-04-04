from __future__ import annotations

from typing import Any

from tkinter import ttk

from asa_manager.ui.tabs.protocols import AdvancedTabApp


def build_advanced_tab(app: AdvancedTabApp, parent: ttk.Frame, *, vcmd: tuple[Any, ...]) -> None:
    parent.columnconfigure(0, weight=1)
    parent.columnconfigure(1, weight=1)

    lf_cluster = ttk.LabelFrame(parent, text="Cluster Configuration", padding=10)
    lf_cluster.grid(row=0, column=0, sticky="nsew", padx=5, pady=5)
    lf_cluster.columnconfigure(1, weight=1)

    ttk.Checkbutton(lf_cluster, text="Enable Cluster", variable=app.var_cluster_enable).grid(row=0, column=0, sticky="w")
    ttk.Label(lf_cluster, text="Cluster ID").grid(row=1, column=0, sticky="w", pady=(6, 0))
    ttk.Entry(lf_cluster, textvariable=app.var_cluster_id).grid(row=1, column=1, sticky="ew", padx=6, pady=(6, 0))

    ttk.Checkbutton(lf_cluster, text="NoTransferFromFiltering", variable=app.var_no_transfer_from_filtering).grid(row=2, column=0, sticky="w", pady=(8, 0))

    ttk.Checkbutton(lf_cluster, text="Enable Cluster Custom Path", variable=app.var_cluster_custom_path_enable).grid(row=3, column=0, sticky="w", pady=(8, 0))
    ttk.Label(lf_cluster, text="ClusterDirOverride Path").grid(row=4, column=0, sticky="w", pady=(6, 0))
    path_row = ttk.Frame(lf_cluster)
    path_row.grid(row=4, column=1, sticky="ew", padx=6, pady=(6, 0))
    path_row.columnconfigure(0, weight=1)
    ttk.Entry(path_row, textvariable=app.var_cluster_dir_override).grid(row=0, column=0, sticky="ew")
    ttk.Button(path_row, text="Browse", command=app._browse_cluster_dir).grid(row=0, column=1, padx=(6, 0))

    ttk.Label(lf_cluster, text="AltSaveDirectoryName (optional, per instance)").grid(row=5, column=0, sticky="w", pady=(8, 0))
    ttk.Entry(lf_cluster, textvariable=app.var_alt_save_directory_name).grid(row=5, column=1, sticky="ew", padx=6, pady=(8, 0))

    lf_platform = ttk.LabelFrame(parent, text="Platform / Crossplay", padding=10)
    lf_platform.grid(row=1, column=0, sticky="nsew", padx=5, pady=5)
    ttk.Checkbutton(
        lf_platform,
        text="ServerPlatform: PC+XSX+WINGDK",
        variable=app.var_server_platform_crossplay,
    ).grid(row=0, column=0, sticky="w")
    ttk.Checkbutton(lf_platform, text="Enable BattlEye", variable=app.var_enable_battleye).grid(row=1, column=0, sticky="w", pady=(6, 0))

    lf_dinos = ttk.LabelFrame(parent, text="Dinosaur Settings (mutual exclusive)", padding=10)
    lf_dinos.grid(row=0, column=1, sticky="nsew", padx=5, pady=5)

    dino_opts = [
        ("Default", ""),
        ("No Dinos", "NoDinos"),
        ("No Dinos Except Forced Spawn", "NoDinosExceptForcedSpawn"),
        ("No Dinos Except Streaming Spawn", "NoDinosExceptStreamingSpawn"),
        ("No Dinos Except Manual Spawn", "NoDinosExceptManualSpawn"),
        ("No Dinos Except Water Spawn", "NoDinosExceptWaterSpawn"),
    ]
    for index, (label, value) in enumerate(dino_opts):
        ttk.Radiobutton(lf_dinos, text=label, variable=app.var_dino_mode, value=value).grid(row=index, column=0, sticky="w")

    lf_logs = ttk.LabelFrame(parent, text="Logs", padding=10)
    lf_logs.grid(row=1, column=1, sticky="nsew", padx=5, pady=5)
    ttk.Checkbutton(lf_logs, text="servergamelog", variable=app.var_log_servergamelog).grid(row=0, column=0, sticky="w")
    ttk.Checkbutton(lf_logs, text="servergamelogincludetribelogs", variable=app.var_log_servergamelogincludetribelogs).grid(row=1, column=0, sticky="w")
    ttk.Checkbutton(lf_logs, text="ServerRCONOutputTribeLogs", variable=app.var_log_serverrconoutputtribelogs).grid(row=2, column=0, sticky="w")

    lf_runtime = ttk.LabelFrame(parent, text="Mods & RCON", padding=10)
    lf_runtime.grid(row=2, column=1, sticky="nsew", padx=5, pady=5)
    lf_runtime.columnconfigure(1, weight=1)

    ttk.Checkbutton(lf_runtime, text="Automanaged Mods", variable=app.var_automanaged_mods).grid(row=0, column=0, sticky="w")
    ttk.Checkbutton(lf_runtime, text="Enable RCON", variable=app.var_enable_rcon).grid(row=1, column=0, sticky="w", pady=(6, 0))

    ttk.Label(lf_runtime, text="RCON Host").grid(row=2, column=0, sticky="w", pady=(6, 0))
    ttk.Entry(lf_runtime, textvariable=app.var_rcon_host).grid(row=2, column=1, sticky="ew", padx=6, pady=(6, 0))

    ttk.Label(lf_runtime, text="RCON Port").grid(row=3, column=0, sticky="w", pady=(6, 0))
    ttk.Entry(lf_runtime, textvariable=app.var_rcon_port, validate="key", validatecommand=vcmd).grid(row=3, column=1, sticky="ew", padx=6, pady=(6, 0))

    lf_mech = ttk.LabelFrame(parent, text="Mechanics / Performance", padding=10)
    lf_mech.grid(row=2, column=0, sticky="nsew", padx=5, pady=5)

    mech_items = [
        ("DisableCustomCosmetics", app.var_m_disablecustomcosmetics),
        ("AutoDestroyStructures", app.var_m_autodestroystructures),
        ("ForceRespawnDinos", app.var_m_forcerespawndinos),
        ("NoWildBabies", app.var_m_nowildbabies),
        ("ForceAllowCaveFlyers", app.var_m_forceallowcaveflyers),
        ("disabledinonetrangescaling", app.var_m_disabledinonetrangescaling),
        ("UnstasisDinoObstructionCheck", app.var_m_unstasisdinoobstructioncheck),
        ("AlwaysTickDedicatedSkeletalMeshes", app.var_m_alwaystickdedicatedskeletalmeshes),
        ("disableCharacterTracker", app.var_m_disablecharactertracker),
        ("UseServerNetSpeedCheck", app.var_m_useservernetspeedcheck),
        ("StasisKeepControllers", app.var_m_stasiskeepcontrollers),
        ("ignoredupeditems", app.var_m_ignoredupeditems),
    ]
    for index, (label, variable) in enumerate(mech_items):
        ttk.Checkbutton(lf_mech, text=label, variable=variable).grid(row=index // 2, column=index % 2, sticky="w", padx=(0, 14), pady=2)

    lf_tools = ttk.LabelFrame(parent, text="Folders", padding=10)
    lf_tools.grid(row=3, column=1, sticky="nsew", padx=5, pady=5)
    app.btn_open_app = ttk.Button(lf_tools, text="Open App Folder", command=app.open_app_folder)
    app.btn_open_server_cfg = ttk.Button(lf_tools, text="Open Server Config", command=app.open_server_config_dir)
    app.btn_open_app.grid(row=0, column=0, sticky="ew", pady=(0, 6))
    app.btn_open_server_cfg.grid(row=1, column=0, sticky="ew")