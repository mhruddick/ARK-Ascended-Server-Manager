from __future__ import annotations

import socket
import struct
import time
from typing import List, Optional, Tuple


class RCONError(Exception):
    ...


class RCONAuthError(RCONError):
    ...


class RCONConnectionError(RCONError):
    ...


class RCONProtocolError(RCONError):
    ...


class RconClient:
    SERVERDATA_RESPONSE_VALUE = 0
    SERVERDATA_EXECCOMMAND = 2
    SERVERDATA_AUTH = 3
    SERVERDATA_AUTH_RESPONSE = 2

    def __init__(self, host: str, port: int, password: str, timeout: float = 4.0):
        self.host = host
        self.port = int(port)
        self.password = password
        self.timeout = float(timeout)
        self._sock: Optional[socket.socket] = None
        self._req_id = 100

    def __enter__(self) -> "RconClient":
        self.connect()
        self.login()
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()

    def connect(self) -> None:
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(self.timeout)
            sock.connect((self.host, self.port))
            self._sock = sock
        except Exception as exc:
            raise RCONConnectionError(str(exc))

    def close(self) -> None:
        try:
            if self._sock:
                self._sock.close()
        finally:
            self._sock = None

    @staticmethod
    def _pack(req_id: int, ptype: int, payload: str) -> bytes:
        body = struct.pack("<ii", req_id, ptype) + payload.encode("utf-8") + b"\x00\x00"
        return struct.pack("<i", len(body)) + body

    def _recv_exact(self, size: int) -> bytes:
        assert self._sock is not None
        buf = b""
        while len(buf) < size:
            chunk = self._sock.recv(size - len(buf))
            if not chunk:
                raise RCONConnectionError("Connection closed by remote host")
            buf += chunk
        return buf

    def _recv_packet(self) -> Tuple[int, int, str]:
        assert self._sock is not None
        length = struct.unpack("<i", self._recv_exact(4))[0]
        data = self._recv_exact(length)
        if len(data) < 10:
            raise RCONProtocolError("Malformed packet")
        req_id, ptype = struct.unpack("<ii", data[:8])
        payload = data[8:-2].decode("utf-8", errors="replace")
        return req_id, ptype, payload

    def login(self) -> None:
        assert self._sock is not None
        self._req_id += 1
        self._sock.sendall(self._pack(self._req_id, self.SERVERDATA_AUTH, self.password))

        deadline = time.time() + self.timeout
        while time.time() < deadline:
            try:
                req_id, ptype, _ = self._recv_packet()
            except socket.timeout:
                break
            if ptype == self.SERVERDATA_AUTH_RESPONSE:
                if req_id == -1:
                    raise RCONAuthError("Authentication failed")
                if req_id == self._req_id:
                    return

        raise RCONAuthError("Authentication timeout (no AUTH_RESPONSE)")

    def command(self, command_text: str) -> str:
        assert self._sock is not None
        self._req_id += 1
        self._sock.sendall(self._pack(self._req_id, self.SERVERDATA_EXECCOMMAND, command_text))

        chunks: List[str] = []
        deadline = time.time() + self.timeout
        while time.time() < deadline:
            try:
                req_id, ptype, payload = self._recv_packet()
            except socket.timeout:
                break
            if req_id == -1:
                raise RCONAuthError("Authentication failed")
            if req_id != self._req_id:
                continue
            if ptype == self.SERVERDATA_RESPONSE_VALUE:
                chunks.append(payload)
        return "".join(chunks).strip()


def create_rcon_client(host: str, port: int, password: str, timeout: float = 4.0) -> RconClient:
    return RconClient(host, port, password, timeout)
