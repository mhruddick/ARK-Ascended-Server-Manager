from __future__ import annotations

import contextlib
import json
import socket
from pathlib import Path

from asa_manager.domain.models import AppConfig, GlobalConfig, ServerRef
from asa_manager.domain.paths import server_config_path


class ProfilePortService:
    def __init__(
        self,
        app_base: Path,
        *,
        default_port: int,
        default_query_port: int,
        default_rcon_port: int,
    ):
        self.app_base = app_base
        self.default_port = default_port
        self.default_query_port = default_query_port
        self.default_rcon_port = default_rcon_port

    def server_ref_by_id(self, global_cfg: GlobalConfig, server_id: str) -> ServerRef | None:
        for ref in global_cfg.servers:
            if ref.id == server_id:
                return ref
        return None

    def server_dir_in_use(
        self,
        global_cfg: GlobalConfig,
        server_dir: str,
        *,
        exclude_id: str | None = None,
    ) -> bool:
        target_dir = server_dir.strip().lower()
        for ref in global_cfg.servers:
            if exclude_id and ref.id == exclude_id:
                continue
            if ref.server_dir.strip().lower() == target_dir:
                return True
        return False

    def _udp_port_free(self, port: int, host: str = "0.0.0.0") -> bool:
        if not (1 <= port <= 65535):
            return False
        try:
            with contextlib.closing(socket.socket(socket.AF_INET, socket.SOCK_DGRAM)) as sock:
                if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
                    sock.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
                else:
                    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)

                sock.bind((host, port))
            return True
        except OSError:
            return False

    def _tcp_port_free(self, port: int, host: str = "0.0.0.0") -> bool:
        if not (1 <= port <= 65535):
            return False
        try:
            with contextlib.closing(socket.socket(socket.AF_INET, socket.SOCK_STREAM)) as sock:
                if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
                    sock.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
                else:
                    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)

                sock.bind((host, port))
                sock.listen(1)
            return True
        except OSError:
            return False

    def read_profile_ports(self, server_id: str) -> tuple[int | None, int | None, int | None]:
        try:
            cfg_path = server_config_path(self.app_base, server_id)
            if not cfg_path.exists():
                return None, None, None

            data = json.loads(cfg_path.read_text(encoding="utf-8"))

            def _get_int(*keys: str) -> int | None:
                for key in keys:
                    value = data.get(key)
                    if isinstance(value, int):
                        return value
                    if isinstance(value, str) and value.isdigit():
                        return int(value)
                return None

            game = _get_int("port", "game_port", "gamePort")
            query = _get_int("query_port", "queryPort")
            rcon = _get_int("rcon_port", "rconPort")
            return game, query, rcon
        except Exception:
            return None, None, None

    def collect_used_ports(self, global_cfg: GlobalConfig, *, ignore_server_id: str | None = None) -> set[int]:
        used: set[int] = set()
        for ref in getattr(global_cfg, "servers", []):
            if not ref.id or ref.id == ignore_server_id:
                continue
            game, query, rcon = self.read_profile_ports(ref.id)
            for port in (game, query, rcon):
                if isinstance(port, int):
                    used.add(port)
        return used

    def auto_assign_ports(
        self,
        global_cfg: GlobalConfig,
        cfg: AppConfig,
        *,
        stride: int = 10,
        max_tries: int = 200,
        ignore_server_id: str | None = None,
    ) -> tuple[int, int, int]:
        used = self.collect_used_ports(global_cfg, ignore_server_id=ignore_server_id)

        base_game = int(getattr(cfg, "port", 0) or self.default_port)
        base_query = int(getattr(cfg, "query_port", 0) or self.default_query_port)
        base_rcon = int(getattr(cfg, "rcon_port", 0) or self.default_rcon_port)

        def _block_ok(game: int, query: int, rcon: int) -> bool:
            if game in used or query in used or rcon in used:
                return False
            if len({game, query, rcon}) != 3:
                return False
            if not self._udp_port_free(game):
                return False
            if not self._udp_port_free(query):
                return False
            if not self._tcp_port_free(rcon):
                return False
            return True

        if _block_ok(base_game, base_query, base_rcon):
            cfg.port = base_game
            cfg.query_port = base_query
            cfg.rcon_port = base_rcon
            return base_game, base_query, base_rcon

        for n in range(1, max_tries + 1):
            game = base_game + n * stride
            query = base_query + n * stride
            rcon = base_rcon + n * stride

            if max(game, query, rcon) > 65535:
                break

            if _block_ok(game, query, rcon):
                cfg.port = game
                cfg.query_port = query
                cfg.rcon_port = rcon
                return game, query, rcon

        raise RuntimeError(
            "No free port block found "
            f"(base={base_game}/{base_query}/{base_rcon}, stride={stride}, tries={max_tries})."
        )


__all__ = ["ProfilePortService"]