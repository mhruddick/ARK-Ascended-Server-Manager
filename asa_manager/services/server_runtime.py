from __future__ import annotations

import logging
import os
import subprocess
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Optional

from asa_manager.domain.defaults import DEFAULT_RCON_HOST
from asa_manager.domain.models import AppConfig, GlobalConfig
from asa_manager.domain.paths import ark_server_exe
from asa_manager.infrastructure.rcon import RCONAuthError, RCONConnectionError, RCONError
from asa_manager.services.dependency_installer import ensure_dependencies_first_install
from asa_manager.services.server_ops import (
    apply_staging_to_server,
    backup_server,
    build_server_command,
    ensure_baseline,
    ensure_required_server_settings,
    restore_baseline_to_server,
)
from asa_manager.services.steamcmd_service import ensure_steamcmd, steamcmd_app_update

RconFactory = Callable[[str, int, str, float], Any]
ARK_ASA_APP_ID = 2430930
READY_FOR_PLAYERS_LOG_MARKERS: tuple[str, ...] = (
    "!BLoggedOn()",
)


@dataclass
class RuntimeRconState:
    host: Optional[str] = None
    port: Optional[int] = None
    password: Optional[str] = None

    def capture(self, cfg: AppConfig) -> None:
        self.host = (cfg.rcon_host or DEFAULT_RCON_HOST).strip()
        self.port = int(cfg.rcon_port)
        self.password = str(cfg.admin_password or "")

    def clear(self) -> None:
        self.host = None
        self.port = None
        self.password = None

    def resolve(self, cfg: AppConfig, *, running: bool) -> tuple[str, int, str]:
        if running and self.host and self.port and self.password is not None:
            return self.host, int(self.port), str(self.password)

        host = (cfg.rcon_host or DEFAULT_RCON_HOST).strip()
        port = int(cfg.rcon_port)
        password = str(cfg.admin_password or "")
        return host, port, password


@dataclass
class ServerProcessState:
    process: Optional[subprocess.Popen[str]] = None
    process_lock: threading.Lock = field(default_factory=threading.Lock)
    stop_log_reader: threading.Event = field(default_factory=threading.Event)
    stop_requested: threading.Event = field(default_factory=threading.Event)
    server_ready_for_players: threading.Event = field(default_factory=threading.Event)
    runtime_rcon: RuntimeRconState = field(default_factory=RuntimeRconState)

    def is_running(self) -> bool:
        with self.process_lock:
            process = self.process
        return process is not None and process.poll() is None

    def get_process(self) -> Optional[subprocess.Popen[str]]:
        with self.process_lock:
            return self.process

    def set_process(self, process: Optional[subprocess.Popen[str]]) -> None:
        with self.process_lock:
            self.process = process
        if process is None:
            self.clear_ready_for_players()

    def mark_stop_requested(self) -> None:
        self.stop_requested.set()

    def clear_stop_requested(self) -> None:
        self.stop_requested.clear()

    def mark_ready_for_players(self) -> None:
        self.server_ready_for_players.set()

    def clear_ready_for_players(self) -> None:
        self.server_ready_for_players.clear()

    def is_ready_for_players(self) -> bool:
        return self.server_ready_for_players.is_set()

    def wait_for_ready_for_players(self, timeout: Optional[float] = None) -> bool:
        return self.server_ready_for_players.wait(timeout=timeout)

    def should_auto_restart(self, exit_code: Optional[int], *, busy: bool, auto_restart_exit_codes: set[int]) -> bool:
        if exit_code is None:
            return False
        if exit_code not in auto_restart_exit_codes:
            return False
        if self.stop_requested.is_set():
            return False
        if busy:
            return False
        return True


@dataclass(frozen=True)
class ServerStopResult:
    was_running: bool
    backup_path: Optional[Path] = None


class ServerRuntimeService:
    def __init__(
        self,
        app_base: Path,
        logger: logging.Logger,
        rcon_factory: RconFactory,
        create_no_window: int = 0,
    ):
        self.app_base = app_base
        self.logger = logger
        self.rcon_factory = rcon_factory
        self.create_no_window = create_no_window

    def perform_first_install(self, global_cfg: GlobalConfig, cfg: AppConfig) -> Path:
        ensure_dependencies_first_install(self.logger)
        self.update_install(global_cfg, cfg, validate=False)
        return ark_server_exe(Path(cfg.server_dir))

    def update_install(self, global_cfg: GlobalConfig, cfg: AppConfig, *, validate: Optional[bool] = None) -> None:
        steamcmd_exe = ensure_steamcmd(global_cfg.steamcmd_dir, self.logger)
        if validate is None:
            validate = bool(cfg.validate_on_update)

        steamcmd_app_update(
            logger=self.logger,
            steamcmd_exe=steamcmd_exe,
            install_dir=Path(cfg.server_dir),
            app_id=ARK_ASA_APP_ID,
            validate=bool(validate),
            lock_root=self.app_base,
            retries=2,
        )

    def start(self, state: ServerProcessState, server_id: str, cfg: AppConfig) -> Optional[int]:
        server_dir = Path(cfg.server_dir)
        exe = ark_server_exe(server_dir)
        if not exe.exists():
            raise FileNotFoundError(f"Server EXE not found: {exe}")

        if cfg.enable_rcon and not (cfg.admin_password or "").strip():
            raise RuntimeError("Admin/RCON password is empty. Set 'Admin Password (RCON/Admin)' before starting.")

        self._stage_required_configs(server_id, cfg)
        apply_staging_to_server(self.app_base, server_id, server_dir, self.logger)

        state.runtime_rcon.capture(cfg)
        state.clear_stop_requested()

        cmd = build_server_command(cfg)
        self.logger.info("Starting server...")
        self.logger.info(" ".join(cmd))

        with state.process_lock:
            if state.process and state.process.poll() is None:
                raise RuntimeError("Server already running")

            state.clear_ready_for_players()
            state.stop_log_reader.clear()
            state.process = subprocess.Popen(
                cmd,
                cwd=str(exe.parent),
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1,
                universal_newlines=True,
                creationflags=self.create_no_window if os.name == "nt" else 0,
            )
            return state.process.pid

    def _is_ready_for_players_log_line(self, line: str) -> bool:
        text = (line or "").strip()
        if not text:
            return False
        return any(marker in text for marker in READY_FOR_PLAYERS_LOG_MARKERS)

    def _update_ready_state_from_log_line(self, state: ServerProcessState, line: str) -> None:
        if state.is_ready_for_players():
            return
        if not self._is_ready_for_players_log_line(line):
            return
        state.mark_ready_for_players()
        self.logger.info("[Runtime] Server ready for player logins detected.")

    def stream_logs(self, state: ServerProcessState) -> Optional[int]:
        process = state.get_process()
        if not process or not process.stdout:
            return None

        code: Optional[int] = None
        try:
            for line in process.stdout:
                if state.stop_log_reader.is_set():
                    break
                text = line.rstrip()
                self.logger.info(text)
                self._update_ready_state_from_log_line(state, text)
        except Exception as exc:
            self.logger.info(f"Log reader stopped: {exc}")
        finally:
            try:
                code = process.poll()
                if code is not None:
                    self.logger.info(f"Server exited with code {code}")
            except Exception:
                pass

            with state.process_lock:
                if state.process is process:
                    state.process = None

            state.clear_ready_for_players()
            state.runtime_rcon.clear()

        return code

    def run_rcon(self, state: ServerProcessState, cfg: AppConfig, cmd: str, *, timeout: float = 4.0) -> str:
        if not cfg.enable_rcon:
            raise RCONError("RCON is disabled in the active profile.")

        host, port, password = state.runtime_rcon.resolve(cfg, running=state.is_running())
        if not password:
            raise RCONError("Admin password is empty.")

        try:
            with self.rcon_factory(host, port, password, float(timeout)) as rcon:
                return str(rcon.command(cmd) or "").strip()
        except RCONAuthError as exc:
            raise RCONAuthError(
                f"RCON auth failed ({host}:{port}). Check AdminPassword and server RCON settings."
            ) from exc
        except RCONConnectionError as exc:
            raise RCONConnectionError(
                f"RCON connection failed ({host}:{port}). Is the server running and port reachable?"
            ) from exc
        except Exception as exc:
            raise RCONError(f"RCON command failed: {type(exc).__name__}: {exc}") from exc

    def stop(self, state: ServerProcessState, server_id: str, cfg: AppConfig, *, inline: bool) -> ServerStopResult:
        process = state.get_process()

        if not process or process.poll() is not None:
            if not inline:
                self.logger.info("Server not running.")
            state.runtime_rcon.clear()
            state.set_process(None)
            return ServerStopResult(was_running=False)

        if cfg.enable_rcon:
            try:
                self.logger.info("RCON: SaveWorld")
                self.run_rcon(state, cfg, "SaveWorld", timeout=6.0)
            except Exception as exc:
                self.logger.info(f"RCON SaveWorld failed: {exc}")

            try:
                self.logger.info("RCON: DoExit")
                self.run_rcon(state, cfg, "DoExit", timeout=6.0)
            except Exception as exc:
                self.logger.info(f"RCON DoExit failed -> terminate process: {exc}")

        timeout_end = time.time() + 20
        while time.time() < timeout_end and process.poll() is None:
            time.sleep(0.5)

        if process.poll() is None:
            self.logger.info("Terminating server process...")
            state.stop_log_reader.set()
            process.terminate()
            try:
                process.wait(timeout=12)
            except subprocess.TimeoutExpired:
                self.logger.info("Killing server process...")
                process.kill()
                process.wait(timeout=5)

        state.set_process(None)
        state.runtime_rcon.clear()

        self.logger.info("Server stopped.")

        backup_path: Optional[Path] = None
        if cfg.backup_on_stop:
            backup_path = backup_server(cfg, self.app_base, self.logger)

        restore_baseline_to_server(self.app_base, server_id, Path(cfg.server_dir), self.logger)
        return ServerStopResult(was_running=True, backup_path=backup_path)

    def backup_now(self, cfg: AppConfig) -> Optional[Path]:
        return backup_server(cfg, self.app_base, self.logger)

    def _stage_required_configs(self, server_id: str, cfg: AppConfig) -> None:
        server_dir = Path(cfg.server_dir)
        ensure_baseline(self.app_base, server_id, server_dir, self.logger, refresh=True)
        ensure_required_server_settings(cfg, self.app_base, server_id, server_dir, self.logger)