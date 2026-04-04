from __future__ import annotations

import logging
import os
import re
import subprocess
import time
from pathlib import Path
from typing import List, Optional, Tuple


CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def find_powershell() -> Optional[str]:
    if os.name != "nt":
        return None
    candidates = ["powershell.exe", "powershell", "pwsh.exe", "pwsh"]
    for candidate in candidates:
        try:
            proc = subprocess.run(
                ["where", candidate],
                capture_output=True,
                text=True,
                creationflags=CREATE_NO_WINDOW,
            )
            if proc.returncode == 0:
                return candidate
        except Exception:
            continue
    return "powershell.exe"


def run_quiet(cmd: List[str], cwd: Optional[Path] = None) -> Tuple[int, str]:
    try:
        proc = subprocess.run(
            cmd,
            cwd=str(cwd) if cwd else None,
            capture_output=True,
            text=True,
            creationflags=CREATE_NO_WINDOW if os.name == "nt" else 0,
        )
        out = (proc.stdout or "") + ("\n" + proc.stderr if proc.stderr else "")
        return proc.returncode, out.strip()
    except Exception as exc:
        return 1, str(exc)


def stream_process_output(
    cmd: List[str],
    logger: logging.Logger,
    cwd: Optional[Path] = None,
    timeout_s: int = 0,
    log_prefix: str = "",
) -> Tuple[int, str]:
    logger.info(" ".join(cmd))
    proc = subprocess.Popen(
        cmd,
        cwd=str(cwd) if cwd else None,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        bufsize=0,
        creationflags=CREATE_NO_WINDOW if os.name == "nt" else 0,
    )
    assert proc.stdout is not None

    start = time.time()
    buf = b""
    collected: List[str] = []
    last_line = ""
    last_emit_t = 0.0

    def emit(line: str) -> None:
        nonlocal last_line, last_emit_t
        stripped = line.strip("\r\n")
        if not stripped:
            return
        now = time.time()
        if stripped == last_line and (now - last_emit_t) < 0.25:
            return
        last_line = stripped
        last_emit_t = now
        msg = f"{log_prefix}{stripped}" if log_prefix else stripped
        collected.append(msg)
        logger.info(msg)

    while True:
        if timeout_s > 0 and (time.time() - start) > timeout_s:
            try:
                proc.kill()
            except Exception:
                pass
            emit("Process timeout -> killed.")
            break

        chunk = proc.stdout.read(4096)
        if not chunk:
            break

        buf += chunk
        while True:
            match = re.search(br"[\r\n]", buf)
            if not match:
                break
            idx = match.start()
            line = buf[:idx]
            sep = buf[idx:idx + 1]
            buf = buf[idx + 1 :]
            try:
                emit(line.decode("utf-8", errors="replace"))
            except Exception:
                pass
            if sep == b"\r":
                continue

    if buf:
        try:
            emit(buf.decode("utf-8", errors="replace"))
        except Exception:
            pass

    code = proc.wait()
    return code, "\n".join(collected)
