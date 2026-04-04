from __future__ import annotations

import base64
import ctypes
import os
from ctypes import wintypes


class DATA_BLOB(ctypes.Structure):
    _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_byte))]


def _blob_from_bytes(data: bytes) -> DATA_BLOB:
    buf = (ctypes.c_byte * len(data)).from_buffer_copy(data)
    return DATA_BLOB(len(data), ctypes.cast(buf, ctypes.POINTER(ctypes.c_byte)))


def dpapi_encrypt(plain: str) -> str:
    if os.name != "nt":
        raise RuntimeError("DPAPI is only available on Windows.")
    crypt32 = ctypes.windll.crypt32
    kernel32 = ctypes.windll.kernel32

    data_in = _blob_from_bytes(plain.encode("utf-8"))
    data_out = DATA_BLOB()
    flags = 0x4

    if not crypt32.CryptProtectData(ctypes.byref(data_in), None, None, None, None, flags, ctypes.byref(data_out)):
        raise RuntimeError("DPAPI encrypt failed.")

    try:
        out = ctypes.string_at(data_out.pbData, data_out.cbData)
        return base64.b64encode(out).decode("ascii")
    finally:
        kernel32.LocalFree(data_out.pbData)


def dpapi_decrypt(enc_b64: str) -> str:
    if os.name != "nt":
        raise RuntimeError("DPAPI is only available on Windows.")
    crypt32 = ctypes.windll.crypt32
    kernel32 = ctypes.windll.kernel32

    raw = base64.b64decode(enc_b64.encode("ascii"))
    data_in = _blob_from_bytes(raw)
    data_out = DATA_BLOB()

    if not crypt32.CryptUnprotectData(ctypes.byref(data_in), None, None, None, None, 0, ctypes.byref(data_out)):
        raise RuntimeError("DPAPI decrypt failed.")

    try:
        out = ctypes.string_at(data_out.pbData, data_out.cbData)
        return out.decode("utf-8", errors="replace")
    finally:
        kernel32.LocalFree(data_out.pbData)
