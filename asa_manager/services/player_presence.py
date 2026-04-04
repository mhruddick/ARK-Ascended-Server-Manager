from __future__ import annotations

import hashlib
import re
from typing import Callable, Dict


class PlayerPresenceService:
    def __init__(self, rcon_fn: Callable[[str, float], str]):
        self.rcon_fn = rcon_fn
        self._patterns = [
            re.compile(r"^\s*\d+\.\s*(?P<name>.+?)[,;]\s*(?P<id>\d{6,20})\s*$"),
            re.compile(r"^\s*(?P<id>\d{6,20})\s*[,;]\s*(?P<name>.+?)\s*$"),
            re.compile(r"^\s*(?P<name>.+?)\s*[,;]\s*(?P<id>\d{6,20})\b.*$"),
        ]

    def get_players(self, *, timeout: float = 6.0) -> Dict[str, Dict[str, str]]:
        raw = self.rcon_fn("ListPlayers", timeout)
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

    def get_player_count(self, *, timeout: float = 6.0) -> int:
        return len(self.get_players(timeout=timeout))
