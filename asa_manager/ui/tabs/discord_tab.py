from __future__ import annotations

from tkinter import ttk

from asa_manager.ui.tabs.protocols import DiscordTabApp


def build_discord_tab(app: DiscordTabApp, parent: ttk.Frame) -> None:
    parent.columnconfigure(0, weight=1)

    lf_discord = ttk.LabelFrame(parent, text="Discord Webhooks", padding=10)
    lf_discord.grid(row=0, column=0, sticky="ew")
    lf_discord.columnconfigure(1, weight=1)

    ttk.Checkbutton(lf_discord, text="Enable Discord notifications", variable=app.var_discord_enable).grid(
        row=0,
        column=0,
        columnspan=2,
        sticky="w",
    )

    ttk.Label(lf_discord, text="Webhook URL").grid(row=1, column=0, sticky="w", pady=(6, 0))
    ttk.Entry(lf_discord, textvariable=app.var_discord_webhook_url).grid(row=1, column=1, sticky="ew", padx=6, pady=(6, 0))

    ttk.Label(lf_discord, text="Poll interval (minutes)").grid(row=2, column=0, sticky="w", pady=(6, 0))
    ttk.Entry(lf_discord, textvariable=app.var_discord_poll_interval_min).grid(row=2, column=1, sticky="w", padx=6, pady=(6, 0))

    notify_frame = ttk.LabelFrame(parent, text="Notifications", padding=10)
    notify_frame.grid(row=1, column=0, sticky="ew", pady=(10, 0))

    ttk.Checkbutton(notify_frame, text="Server start", variable=app.var_discord_notify_start).grid(row=0, column=0, sticky="w", padx=(0, 14))
    ttk.Checkbutton(notify_frame, text="Server stop", variable=app.var_discord_notify_stop).grid(row=0, column=1, sticky="w", padx=(0, 14))
    ttk.Checkbutton(notify_frame, text="Server crash/exit", variable=app.var_discord_notify_crash).grid(row=0, column=2, sticky="w")

    ttk.Checkbutton(notify_frame, text="Player join", variable=app.var_discord_notify_join).grid(row=1, column=0, sticky="w", padx=(0, 14))
    ttk.Checkbutton(notify_frame, text="Player leave", variable=app.var_discord_notify_leave).grid(row=1, column=1, sticky="w", padx=(0, 14))
    ttk.Checkbutton(
        notify_frame,
        text="Include player IDs (advanced)",
        variable=app.var_discord_include_player_id,
    ).grid(row=2, column=0, sticky="w", padx=(0, 14), pady=(6, 0))

    mention_frame = ttk.LabelFrame(parent, text="Mentions", padding=10)
    mention_frame.grid(row=2, column=0, sticky="ew", pady=(10, 0))
    mention_frame.columnconfigure(1, weight=1)

    ttk.Label(mention_frame, text="Mention mode").grid(row=0, column=0, sticky="w")
    app.cmb_discord_mention_mode = ttk.Combobox(
        mention_frame,
        textvariable=app.var_discord_mention_mode,
        state="readonly",
        values=["name", "mapping", "none"],
        width=14,
    )
    app.cmb_discord_mention_mode.grid(row=0, column=1, sticky="w", padx=6)

    ttk.Label(mention_frame, text="Mention map (JSON or file path)").grid(row=1, column=0, sticky="w", pady=(6, 0))
    ttk.Entry(mention_frame, textvariable=app.var_discord_mention_map_json).grid(row=1, column=1, sticky="ew", padx=6, pady=(6, 0))

    discord_btns = ttk.Frame(parent)
    discord_btns.grid(row=3, column=0, sticky="w", pady=(10, 0))
    ttk.Button(discord_btns, text="Send Test", command=app._discord_send_test).grid(row=0, column=0, padx=(0, 6))
    ttk.Button(discord_btns, text="Open State Folder", command=app._discord_open_state_folder).grid(row=0, column=1)