from __future__ import annotations

import logging
from queue import Empty, SimpleQueue
import sys
from pathlib import Path
from typing import Callable

import tkinter as tk

from asa_manager.persistence.support import ensure_dir

LOG_FILE_NAME = "app.log"
LOG_LEVEL = logging.INFO


class TkTextHandler(logging.Handler):
    FLUSH_INTERVAL_MS = 50
    MAX_BATCH_SIZE = 200

    def __init__(self, text: tk.Text):
        super().__init__()
        self._text = text
        self._drop_predicate: Callable[[str], bool] = lambda _msg: False
        self._pending: SimpleQueue[str] = SimpleQueue()
        self._flush_scheduled = False

    def set_drop_predicate(self, pred: Callable[[str], bool]) -> None:
        self._drop_predicate = pred or (lambda _msg: False)

    def start(self) -> None:
        if self._flush_scheduled:
            return
        self._flush_scheduled = True
        try:
            self._text.after(self.FLUSH_INTERVAL_MS, self._flush_pending)
        except Exception:
            self._flush_scheduled = False

    def _flush_pending(self) -> None:
        lines: list[str] = []
        try:
            while len(lines) < self.MAX_BATCH_SIZE:
                lines.append(self._pending.get_nowait())
        except Empty:
            pass

        try:
            if lines:
                self._text.configure(state="normal")
                self._text.insert("end", "\n".join(lines) + "\n")
                self._text.see("end")
                self._text.configure(state="disabled")
        except Exception:
            self._flush_scheduled = False
            return

        try:
            self._text.after(self.FLUSH_INTERVAL_MS, self._flush_pending)
        except Exception:
            self._flush_scheduled = False

    def emit(self, record: logging.LogRecord) -> None:
        try:
            raw_msg = record.getMessage()
            if self._drop_predicate(raw_msg):
                return
        except Exception:
            pass

        msg = self.format(record)
        try:
            self._pending.put_nowait(msg)
        except Exception:
            pass


def build_logger(log_dir: Path, text_widget: tk.Text) -> tuple[logging.Logger, TkTextHandler]:
    ensure_dir(log_dir)
    logger = logging.getLogger("asa_manager")
    logger.setLevel(LOG_LEVEL)
    logger.handlers.clear()
    logger.propagate = False

    fmt = logging.Formatter("%(asctime)s [%(levelname)s] %(message)s", "%Y-%m-%d %H:%M:%S")

    h_gui = TkTextHandler(text_widget)
    h_gui.setLevel(LOG_LEVEL)
    h_gui.setFormatter(fmt)
    logger.addHandler(h_gui)
    h_gui.start()

    h_file = logging.FileHandler(log_dir / LOG_FILE_NAME, encoding="utf-8")
    h_file.setLevel(LOG_LEVEL)
    h_file.setFormatter(fmt)
    logger.addHandler(h_file)

    return logger, h_gui


def build_console_logger() -> logging.Logger:
    logger = logging.getLogger("asa_manager.cli")
    logger.setLevel(LOG_LEVEL)
    logger.handlers.clear()
    logger.propagate = False

    fmt = logging.Formatter("%(asctime)s [%(levelname)s] %(message)s", "%Y-%m-%d %H:%M:%S")
    stream = sys.stdout or sys.stderr or sys.__stdout__ or sys.__stderr__
    if stream is None:
        logger.addHandler(logging.NullHandler())
        return logger

    handler = logging.StreamHandler(stream)
    handler.setLevel(LOG_LEVEL)
    handler.setFormatter(fmt)
    logger.addHandler(handler)
    return logger
