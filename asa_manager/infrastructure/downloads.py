from __future__ import annotations

import logging
import ssl
from pathlib import Path
from urllib.request import Request, urlopen

from asa_manager.persistence.support import atomic_write_bytes, ensure_dir


DOWNLOAD_TIMEOUT_SEC = 180


def download_file(url: str, dest: Path, logger: logging.Logger, timeout: int = DOWNLOAD_TIMEOUT_SEC) -> None:
    ensure_dir(dest.parent)
    logger.info(f"Downloading: {url}")

    ctx = ssl.create_default_context()
    try:
        import certifi  # type: ignore

        ctx.load_verify_locations(cafile=certifi.where())
    except Exception:
        pass

    req = Request(url, headers={"User-Agent": "ARK-ASA-Manager/1.0"})
    with urlopen(req, timeout=timeout, context=ctx) as response:
        data = response.read()

    if not data:
        raise RuntimeError("Empty download response")

    atomic_write_bytes(dest, data)
    logger.info(f"Saved: {dest}")
