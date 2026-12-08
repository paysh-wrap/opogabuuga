"""Windows DPAPI wrapper for the Paytience master key (audit #6, opt-in). Current-user scope, no UI prompts.
Non-Windows raises KeystoreUnavailable. Never logs or prints the data."""

from __future__ import annotations

import os

CRYPTPROTECT_UI_FORBIDDEN = 0x01


class KeystoreUnavailable(RuntimeError):
    """DPAPI is not available here (not Windows) or the call failed."""


def _call(data: bytes, encrypt: bool) -> bytes:
    if os.name != "nt":
        raise KeystoreUnavailable("Windows DPAPI is only available on Windows")
    import ctypes
    from ctypes import wintypes

    class Blob(ctypes.Structure):
        _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]

    crypt32 = ctypes.windll.crypt32  # type: ignore[attr-defined]
    kernel32 = ctypes.windll.kernel32  # type: ignore[attr-defined]
    buf = ctypes.create_string_buffer(data, len(data))
    src = Blob(len(data), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char)))
    out = Blob()
    fn = crypt32.CryptProtectData if encrypt else crypt32.CryptUnprotectData
    ok = fn(ctypes.byref(src), None, None, None, None, CRYPTPROTECT_UI_FORBIDDEN, ctypes.byref(out))
    if not ok:
        raise KeystoreUnavailable("DPAPI call failed")
    try:
        return ctypes.string_at(out.pbData, out.cbData)
    finally:
        kernel32.LocalFree(out.pbData)


def protect(data: bytes) -> bytes:
    return _call(data, True)


def unprotect(blob: bytes) -> bytes:
    return _call(blob, False)
