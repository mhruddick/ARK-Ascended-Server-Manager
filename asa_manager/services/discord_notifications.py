from __future__ import annotations

import hashlib
import json
import logging
import re
import ssl
import threading
import time
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional
from urllib.error import HTTPError
from urllib.parse import urlparse
from urllib.request import Request, urlopen

from asa_manager.domain.defaults import DEFAULT_MAP
from asa_manager.domain.models import AppConfig
from asa_manager.persistence.support import atomic_write_text, ensure_dir


def format_duration(total_seconds: int) -> str:
    seconds = max(0, int(total_seconds))
    mins, sec = divmod(seconds, 60)
    hrs, mins = divmod(mins, 60)
    days, hrs = divmod(hrs, 24)
    if days > 0:
        return f"{days}d {hrs}h {mins}m"
    if hrs > 0:
        return f"{hrs}h {mins}m"
    return f"{mins}m {sec}s"


def utc_now_iso() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def validate_discord_webhook_url(url: str) -> None:
    cleaned = (url or "").strip()
    if not cleaned:
        raise ValueError("Discord webhook URL is empty.")

    parsed = urlparse(cleaned)
    if parsed.scheme.lower() != "https":
        raise ValueError("Discord webhook must use https://")

    host = (parsed.hostname or "").lower()
    allowed_hosts = {"discord.com", "ptb.discord.com", "canary.discord.com", "discordapp.com"}
    if host not in allowed_hosts:
        raise ValueError("Webhook host must be a Discord domain.")

    path = parsed.path or ""
    if not re.match(r"^/api/webhooks/\d+/.+", path):
        raise ValueError("Webhook path must look like /api/webhooks/<id>/<token>.")


def redact_webhook(url: str) -> str:
    try:
        parsed = urlparse(url)
        host = parsed.hostname or "discord.com"
        match = re.match(r"^/api/webhooks/(\d+)/", parsed.path or "")
        webhook_id = match.group(1) if match else "unknown"
        return f"https://{host}/api/webhooks/{webhook_id}/[REDACTED]"
    except Exception:
        return "[REDACTED]"


class DiscordWebhookClient:
    def __init__(self, webhook_url: str, logger: logging.Logger, timeout: float = 8.0):
        self.webhook_url = webhook_url.strip()
        validate_discord_webhook_url(self.webhook_url)
        self.logger = logger
        self.timeout = timeout

    def post(self, payload: Dict[str, Any]) -> None:
        if not self.webhook_url:
            self.logger.info("[Discord] Webhook URL missing; send skipped.")
            return

        ctx = ssl.create_default_context()
        try:
            import certifi  # type: ignore

            ctx.load_verify_locations(cafile=certifi.where())
        except Exception:
            pass

        data = json.dumps(payload).encode("utf-8")
        headers = {"Content-Type": "application/json", "User-Agent": "ARK-ASA-Manager/1.0"}

        def send_once() -> int:
            req = Request(self.webhook_url, data=data, headers=headers, method="POST")
            with urlopen(req, timeout=self.timeout, context=ctx) as resp:
                return int(getattr(resp, "status", resp.getcode()))

        try:
            status = send_once()
            if status in (200, 204):
                return
            self.logger.info(f"[Discord] Webhook returned status {status}")
        except HTTPError as exc:
            if int(getattr(exc, "code", 0)) == 429:
                retry_after = exc.headers.get("Retry-After") if exc.headers else None
                try:
                    delay = float(retry_after) if retry_after else 0.0
                except Exception:
                    delay = 0.0
                if delay > 0:
                    self.logger.info(f"[Discord] Rate limited. Retrying in {delay:.1f}s.")
                    time.sleep(delay)
                try:
                    status = send_once()
                    if status not in (200, 204):
                        self.logger.info(f"[Discord] Webhook returned status {status} after retry.")
                except Exception as retry_err:
                    self.logger.info(
                        f"[Discord] Webhook retry failed ({redact_webhook(self.webhook_url)}): "
                        f"{type(retry_err).__name__}"
                    )
            else:
                self.logger.info(f"[Discord] Webhook error ({redact_webhook(self.webhook_url)}): HTTP {exc.code}")
        except Exception as exc:
            self.logger.info(
                f"[Discord] Webhook error ({redact_webhook(self.webhook_url)}): {type(exc).__name__}"
            )


class PlayerListProvider:
    def __init__(self, rcon_fn: Callable[[str, float], str], logger: logging.Logger):
        self.rcon_fn = rcon_fn
        self.logger = logger
        self._patterns = [
            re.compile(r"^\s*\d+\.\s*(?P<name>.+?)[,;]\s*(?P<id>\d{6,20})\s*$"),
            re.compile(r"^\s*(?P<id>\d{6,20})\s*[,;]\s*(?P<name>.+?)\s*$"),
            re.compile(r"^\s*(?P<name>.+?)\s*[,;]\s*(?P<id>\d{6,20})\b.*$"),
        ]

    def get_players(self) -> Dict[str, Dict[str, str]]:
        raw = self.rcon_fn("ListPlayers", 6.0)
        if not raw:
            return {}

        players: Dict[str, Dict[str, str]] = {}
        lines = [line.strip() for line in raw.splitlines() if line.strip()]
        for line in lines:
            if line.lower().startswith("player") and "count" in line.lower():
                continue
            if "no players" in line.lower():
                continue

            cleaned = re.sub(r"^\s*\d+\.\s*", "", line).strip()
            name = ""
            player_id = ""
            for pattern in self._patterns:
                match = pattern.match(cleaned)
                if match:
                    name = match.group("name").strip()
                    player_id = match.group("id").strip()
                    break

            if not player_id:
                match = re.search(r"\d{6,20}", cleaned)
                if match:
                    player_id = match.group(0)
                    name = cleaned.replace(player_id, "").strip(" ,;-")

            if not name:
                name = cleaned

            if player_id:
                key = player_id
            else:
                key = hashlib.sha1(name.encode("utf-8", errors="ignore")).hexdigest()

            players[key] = {"name": name, "id": player_id, "raw": line}

        return players


class DiscordStateStore:
    def __init__(self, state_path: Path, logger: logging.Logger):
        self.path = state_path
        self.logger = logger

    def load(self) -> Dict[str, Any]:
        if not self.path.exists():
            return {}
        try:
            raw = self.path.read_text(encoding="utf-8")
            data = json.loads(raw)
            return data if isinstance(data, dict) else {}
        except Exception as exc:
            self.logger.info(f"[Discord] Failed to read state: {exc}")
            return {}

    def save(self, state: Dict[str, Any]) -> None:
        try:
            ensure_dir(self.path.parent)
            atomic_write_text(self.path, json.dumps(state, indent=2), encoding="utf-8")
        except Exception as exc:
            self.logger.info(f"[Discord] Failed to save state: {exc}")


class DiscordNotificationCoordinator:
    ERROR_THROTTLE_SEC = 3600

    def __init__(self, state_path: Path, server_id: str, logger: logging.Logger, rcon_fn: Callable[[str, float], str]):
        self.server_id = server_id
        self.logger = logger
        self.state_store = DiscordStateStore(state_path, logger)
        self.player_provider = PlayerListProvider(rcon_fn, logger)
        self._cfg: Optional[AppConfig] = None
        self._webhook: Optional[DiscordWebhookClient] = None
        self._state_lock = threading.Lock()
        self._poll_thread: Optional[threading.Thread] = None
        self._stop_event = threading.Event()
        self._server_instance_id: Optional[str] = None
        self._stop_requested = False

    def update_config(self, cfg: AppConfig) -> None:
        self._cfg = cfg
        if cfg.discord_enable and cfg.discord_webhook_url.strip():
            try:
                self._webhook = DiscordWebhookClient(cfg.discord_webhook_url, self.logger, timeout=8.0)
            except ValueError as exc:
                self._webhook = None
                self.logger.info(f"[Discord] Webhook URL invalid: {exc}")
        else:
            self._webhook = None
        if not (cfg.discord_notify_join or cfg.discord_notify_leave):
            self.stop_polling()

    @property
    def state_dir(self) -> Path:
        return self.state_store.path.parent

    def request_stop(self) -> None:
        self._stop_requested = True

    def start_instance(self, cfg: AppConfig, pid: int) -> None:
        self.update_config(cfg)
        instance_id = f"{utc_now_iso()}_pid{pid}"
        self._server_instance_id = instance_id
        self._stop_requested = False
        with self._state_lock:
            state = self.state_store.load()
            state["server_instance_id"] = instance_id
            state["server_started_ts"] = time.time()
            self.state_store.save(state)
        self._notify_start(cfg)

    def notify_stop(self, cfg: AppConfig, requested: bool, exit_code: Optional[int] = None) -> None:
        self.update_config(cfg)
        if requested:
            self._notify_stop(cfg)
        else:
            if self._stop_requested:
                return
            self._notify_crash(cfg, exit_code)

    def start_polling(self, cfg: AppConfig) -> None:
        self.update_config(cfg)
        if not cfg.discord_enable:
            return
        if not (cfg.discord_notify_join or cfg.discord_notify_leave):
            return
        if self._poll_thread and self._poll_thread.is_alive():
            return
        if not cfg.enable_rcon:
            return
        if not self._webhook:
            return
        self._stop_event.clear()
        self._poll_thread = threading.Thread(target=self._poll_loop, daemon=True)
        self._poll_thread.start()

    def stop_polling(self) -> None:
        self._stop_event.set()

    def send_test(self, cfg: AppConfig) -> None:
        self.update_config(cfg)
        if not self._webhook:
            self.logger.info("[Discord] Webhook not configured; test skipped.")
            return
        payload = {
            "embeds": [
                {
                    "title": "🔔 Discord webhook test",
                    "description": "The ARK ASA Server Manager webhook is configured correctly.",
                    "color": 0x3498DB,
                    "timestamp": utc_now_iso(),
                    "footer": {"text": "ARK ASA Server Manager"},
                }
            ]
        }
        self._webhook.post(payload)

    def _poll_loop(self) -> None:
        while not self._stop_event.is_set():
            cfg = self._cfg
            if cfg:
                interval = max(60, int(cfg.discord_poll_interval_sec))
                self._poll_once(cfg)
            else:
                interval = 60

            deadline = time.time() + interval
            while time.time() < deadline:
                if self._stop_event.is_set():
                    return
                time.sleep(1)

    def _poll_once(self, cfg: AppConfig) -> None:
        if not cfg.discord_enable:
            return
        if not cfg.enable_rcon:
            return
        if not self._webhook:
            return

        try:
            current = self.player_provider.get_players()
        except Exception as exc:
            self.logger.info(f"[Discord] RCON ListPlayers failed: {exc}")
            self._maybe_notify_error(cfg, exc)
            return

        with self._state_lock:
            state = self.state_store.load()
            previous = state.get("last_players", {})
            if not isinstance(previous, dict):
                previous = {}

            current_ids = set(current.keys())
            previous_ids = set(previous.keys())
            joined_ids = current_ids - previous_ids
            left_ids = previous_ids - current_ids

            if cfg.discord_notify_join and joined_ids:
                self._notify_player_change(cfg, current, joined_ids, joined=True)
            if cfg.discord_notify_leave and left_ids:
                self._notify_player_change(cfg, previous, left_ids, joined=False)

            state["last_players"] = current
            state["last_error_hash"] = ""
            state["last_error_notify_ts"] = 0
            self.state_store.save(state)

    def _load_mention_map(self, cfg: AppConfig) -> Dict[str, str]:
        raw = (cfg.discord_mention_map_json or "").strip()
        if not raw:
            return {}

        data: Dict[str, str] = {}
        try:
            parsed = json.loads(raw)
            if isinstance(parsed, dict):
                data = {str(k): str(v) for k, v in parsed.items()}
                return data
        except Exception:
            pass

        try:
            path = Path(raw)
            if path.exists() and path.is_file():
                parsed = json.loads(path.read_text(encoding="utf-8"))
                if isinstance(parsed, dict):
                    data = {str(k): str(v) for k, v in parsed.items()}
        except Exception as exc:
            self.logger.info(f"[Discord] Failed to load mention map: {exc}")

        return data

    def _format_player_mention(self, cfg: AppConfig, player: Dict[str, str], mapping: Optional[Dict[str, str]] = None) -> str:
        name = player.get("name") or "Unknown"
        mode = (cfg.discord_mention_mode or "name").strip().lower()
        if mode == "none":
            return name
        if mode == "mapping":
            mapping = mapping if mapping is not None else self._load_mention_map(cfg)
            key = player.get("id") or ""
            target = mapping.get(key) if key else None
            if not target:
                target = mapping.get(name)
            if target:
                return f"<@{target}>"
        return f"**{name}**"

    def _server_context_fields(self, cfg: AppConfig) -> List[Dict[str, Any]]:
        mods = cfg.normalized_mods()
        mods_display = mods.split(",") if mods else []
        if len(mods_display) > 5:
            mods_display = mods_display[:5] + ["..."]

        return [
            {"name": "Server", "value": cfg.server_name or "default", "inline": True},
            {"name": "Map", "value": cfg.map_name or DEFAULT_MAP, "inline": True},
            {"name": "Game Port", "value": str(int(cfg.port)), "inline": True},
            {"name": "Query Port", "value": str(int(cfg.query_port)), "inline": True},
            {"name": "Max Players", "value": str(int(cfg.max_players)), "inline": True},
            {"name": "Mods", "value": ", ".join(mods_display) if mods_display else "None", "inline": False},
        ]

    def _notify_start(self, cfg: AppConfig) -> None:
        if not cfg.discord_notify_start or not self._webhook:
            return
        if not self._server_instance_id:
            return

        with self._state_lock:
            state = self.state_store.load()
            if state.get("last_start_sent_instance") == self._server_instance_id:
                return
            state["last_start_sent_instance"] = self._server_instance_id
            self.state_store.save(state)

        payload = {
            "embeds": [
                {
                    "title": "🟢 Server started",
                    "description": f"{cfg.server_name or 'default'} is now online.",
                    "color": 0x2ECC71,
                    "fields": self._server_context_fields(cfg),
                    "timestamp": utc_now_iso(),
                    "footer": {"text": "ARK ASA Server Manager"},
                }
            ]
        }
        self._webhook.post(payload)

    def _notify_stop(self, cfg: AppConfig) -> None:
        if not cfg.discord_notify_stop or not self._webhook:
            return
        if not self._server_instance_id:
            return

        with self._state_lock:
            state = self.state_store.load()
            if state.get("last_stop_sent_instance") == self._server_instance_id:
                return
            state["last_stop_sent_instance"] = self._server_instance_id
            self.state_store.save(state)

        payload = {
            "embeds": [
                {
                    "title": "🛑 Server stopped",
                    "description": f"{cfg.server_name or 'default'} has been stopped.",
                    "color": 0xE74C3C,
                    "fields": self._stop_fields(state),
                    "timestamp": utc_now_iso(),
                    "footer": {"text": "ARK ASA Server Manager"},
                }
            ]
        }
        self._webhook.post(payload)

    def _notify_crash(self, cfg: AppConfig, exit_code: Optional[int]) -> None:
        if not cfg.discord_notify_crash or not self._webhook:
            return
        if not self._server_instance_id:
            return

        with self._state_lock:
            state = self.state_store.load()
            if state.get("last_crash_sent_instance") == self._server_instance_id:
                return
            state["last_crash_sent_instance"] = self._server_instance_id
            self.state_store.save(state)

        fields = self._stop_fields(state)
        if exit_code is not None:
            fields.append({"name": "Exit Code", "value": str(exit_code), "inline": True})

        payload = {
            "embeds": [
                {
                    "title": "💥 Server exited",
                    "description": f"{cfg.server_name or 'default'} exited unexpectedly.",
                    "color": 0xF39C12,
                    "fields": fields,
                    "timestamp": utc_now_iso(),
                    "footer": {"text": "ARK ASA Server Manager"},
                }
            ]
        }
        self._webhook.post(payload)

    def _stop_fields(self, state: Dict[str, Any]) -> List[Dict[str, Any]]:
        fields: List[Dict[str, Any]] = []
        started = state.get("server_started_ts")
        if isinstance(started, (int, float)):
            uptime = max(0, int(time.time() - float(started)))
            fields.append({"name": "Uptime", "value": format_duration(uptime), "inline": True})
        return fields

    def _notify_player_change(
        self,
        cfg: AppConfig,
        player_data: Dict[str, Dict[str, str]],
        player_ids: set,
        joined: bool,
    ) -> None:
        if not self._webhook:
            return
        title = "✅ Player joined" if joined else "👋 Player left"
        color = 0x2ECC71 if joined else 0x95A5A6

        mapping = self._load_mention_map(cfg) if cfg.discord_mention_mode == "mapping" else None
        mentions = [self._format_player_mention(cfg, player_data[player_id], mapping) for player_id in player_ids]
        online_now = len(player_data) if joined else max(0, len(player_data) - len(player_ids))

        if len(mentions) > 5:
            description = "\n".join(mentions)
            embed = {
                "title": title,
                "description": description,
                "color": color,
                "fields": [{"name": "Online now", "value": str(online_now), "inline": True}],
                "timestamp": utc_now_iso(),
                "footer": {"text": "ARK ASA Server Manager"},
            }
            self._webhook.post({"embeds": [embed]})
            return

        for player_id in player_ids:
            player = player_data[player_id]
            mention = self._format_player_mention(cfg, player, mapping)
            fields = [{"name": "Online now", "value": str(online_now), "inline": True}]
            if cfg.discord_include_player_id and player.get("id"):
                fields.append({"name": "Player ID", "value": player["id"], "inline": True})
            embed = {
                "title": title,
                "description": f"{mention} {'joined' if joined else 'left'} the server.",
                "color": color,
                "fields": fields,
                "timestamp": utc_now_iso(),
                "footer": {"text": "ARK ASA Server Manager"},
            }
            self._webhook.post({"embeds": [embed]})

    def _maybe_notify_error(self, cfg: AppConfig, error: Exception) -> None:
        if not self._webhook:
            return

        stage_interval_sec = 300
        required_stages = 3
        stale_reset_sec = 900
        post_notify_throttle_sec = 1800

        now = time.time()
        with self._state_lock:
            state = self.state_store.load()

            last_notify = state.get("rcon_last_notify_ts", 0)
            if isinstance(last_notify, (int, float)) and now - float(last_notify) < post_notify_throttle_sec:
                return

            last_seen = state.get("rcon_last_seen_ts", 0)
            if isinstance(last_seen, (int, float)) and now - float(last_seen) > stale_reset_sec:
                state.pop("rcon_stage_count", None)
                state.pop("rcon_stage_last_ts", None)

            state["rcon_last_seen_ts"] = now

            stage_count = int(state.get("rcon_stage_count", 0) or 0)
            stage_last_ts = float(state.get("rcon_stage_last_ts", 0) or 0)

            if stage_count == 0:
                state["rcon_stage_count"] = 1
                state["rcon_stage_last_ts"] = now
                self.state_store.save(state)
                return

            if now - stage_last_ts < stage_interval_sec:
                self.state_store.save(state)
                return

            stage_count += 1
            state["rcon_stage_count"] = stage_count
            state["rcon_stage_last_ts"] = now

            if stage_count < required_stages:
                self.state_store.save(state)
                return

            state["rcon_last_notify_ts"] = now
            state.pop("rcon_stage_count", None)
            state.pop("rcon_stage_last_ts", None)
            self.state_store.save(state)

        err_hash = hashlib.sha1(str(error).encode("utf-8", errors="ignore")).hexdigest()
        now = time.time()
        with self._state_lock:
            state = self.state_store.load()
            last_hash = state.get("last_error_hash", "")
            last_ts = state.get("last_error_notify_ts", 0)
            if err_hash == last_hash and isinstance(last_ts, (int, float)) and now - float(last_ts) < self.ERROR_THROTTLE_SEC:
                return
            state["last_error_hash"] = err_hash
            state["last_error_notify_ts"] = now
            self.state_store.save(state)

        payload = {
            "embeds": [
                {
                    "title": "⚠️ RCON polling error",
                    "description": str(error),
                    "color": 0xE67E22,
                    "timestamp": utc_now_iso(),
                    "footer": {"text": "ARK ASA Server Manager"},
                }
            ]
        }
        self._webhook.post(payload)
