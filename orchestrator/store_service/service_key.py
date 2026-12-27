#!/usr/bin/env python3
"""
The key of each person's vault in the store service `llmcf-store`, kept where only the service reaches it (step 3a of
the account llmcf, docs/DESIGN.md, Secrets, sign-in and accounts; decision round 159: the service's own protection for
everyone, never a person's setting).

The vault itself (`secrets.store`) lies in the person's folder in the service's data, which the person may read: it is
encrypted, and its key is not there. The keys are kept in `.secrets` under the data root, one file per person
(`<folder>.key`):

- Linux: the folder is 0700 and each file 0600, owned by the account llmcf (the data root is 0711, so no person can
  list it, and the persons' group gets nothing here). Only llmcf and root read them.
- Windows: the data root's rights already exclude every person (full control for the service's account, SYSTEM and
  the administrators); each file's content is protected in addition with DPAPI for the service's account
  (CryptProtectData without CRYPTPROTECT_LOCAL_MACHINE), so a copy of the file opens only in that account.

A file that cannot be protected or read again is never replaced by an unprotected one: the holder raises, and the
service answers that the vault cannot be used (nothing falls back on its own).

The holder has the methods vault_key.StoredKeyProvider expects (get, set, delete; `previous` for a rotation).
"""

import base64
import json
import os
import sys
from pathlib import Path
from typing import Any, Callable, Dict, Optional

from orchestrator.Core.vault_key import StorageError, StorageUnavailable
from orchestrator.utils.atomic import write_private

KEYS_FOLDER = ".secrets"
KEY_SUFFIX = ".key"
RECORDS_SUFFIX = ".records"   # the key of the person's audit log (record_store.py, part 4a)
_DPAPI_DESCRIPTION = "llmcf-store vault key"

Protect = Callable[[bytes], bytes]


def keys_folder(data_root: Path) -> Path:
    """The service's folder of vault keys under its data root, made only for its account (module text)."""
    folder = Path(data_root) / KEYS_FOLDER
    folder.mkdir(mode=0o700, exist_ok=True)
    if os.name != "nt":
        os.chmod(folder, 0o700)
    return folder


# --- DPAPI for the service's account (Windows) ----------------------------------------------------------------------

def _dpapi(data: bytes, protect: bool) -> bytes:
    """CryptProtectData / CryptUnprotectData for the account the service runs as, with no prompt."""
    if sys.platform != "win32":   # ctypes.WinDLL exists only there
        raise OSError(95, "DPAPI exists only on Windows")
    import ctypes
    from ctypes import wintypes

    class Blob(ctypes.Structure):
        _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]

    crypt32 = ctypes.WinDLL("crypt32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    buffer = ctypes.create_string_buffer(data, len(data))
    source = Blob(len(data), ctypes.cast(buffer, ctypes.POINTER(ctypes.c_char)))
    target = Blob()
    ui_forbidden = 0x1
    if protect:
        done = crypt32.CryptProtectData(ctypes.byref(source), ctypes.c_wchar_p(_DPAPI_DESCRIPTION), None, None, None,
                                        ui_forbidden, ctypes.byref(target))
    else:
        done = crypt32.CryptUnprotectData(ctypes.byref(source), None, None, None, None, ui_forbidden,
                                          ctypes.byref(target))
    if not done:
        raise OSError(ctypes.get_last_error(), "DPAPI refused")
    try:
        return ctypes.string_at(target.pbData, target.cbData)
    finally:
        kernel32.LocalFree(target.pbData)


def dpapi_protect(data: bytes) -> bytes:
    return _dpapi(data, True)


def dpapi_unprotect(data: bytes) -> bytes:
    return _dpapi(data, False)


class ServiceKeyHolder:
    """The key of one person's vault in the service's keys folder (module text). `protect`/`unprotect` wrap the
    file's content (DPAPI on Windows, nothing on Linux, where the file's rights protect it); tests give their own."""

    def __init__(self, path: Path, *, protect: Optional[Protect] = None, unprotect: Optional[Protect] = None,
                 of: str = "this vault"):
        self.path = Path(path)
        self.of = of   # what the key belongs to, for the reasons a person reads
        windows = os.name == "nt"
        self._protect: Optional[Protect] = protect or (dpapi_protect if windows else None)
        self._unprotect: Optional[Protect] = unprotect or (dpapi_unprotect if windows else None)

    @classmethod
    def for_person(cls, data_root: Path, folder_name: str, **wrap: Any) -> "ServiceKeyHolder":
        return cls(keys_folder(data_root) / f"{folder_name}{KEY_SUFFIX}", **wrap)

    @classmethod
    def for_records(cls, data_root: Path, folder_name: str, **wrap: Any) -> "ServiceKeyHolder":
        """The key of the person's audit log in the service (record_store.py), in a file of its own beside the
        vault's: neither key says anything of the other."""
        return cls(keys_folder(data_root) / f"{folder_name}{RECORDS_SUFFIX}", of="this audit log", **wrap)

    def _read(self) -> Dict[str, Any]:
        try:
            raw = self.path.read_bytes()
        except FileNotFoundError:
            return {}
        except OSError as e:
            raise StorageError("storage.vault_unreadable",
                               f"The service's key file of {self.of} cannot be read ({type(e).__name__}).") from None
        try:
            if self._unprotect is not None:
                raw = self._unprotect(base64.b64decode(raw, validate=True))
            data = json.loads(raw.decode("utf-8"))
        except (OSError, ValueError) as e:
            raise StorageError("storage.vault_unreadable",
                               f"The service's key file of {self.of} cannot be opened ({type(e).__name__}); it was "
                               "not changed.") from None
        return data if isinstance(data, dict) else {}

    def _write(self, data: Dict[str, Any]) -> None:
        data = {k: v for k, v in data.items() if v}
        if not data:
            try:
                self.path.unlink()
            except FileNotFoundError:
                pass
            return
        raw = json.dumps(data).encode("utf-8")
        try:
            if self._protect is not None:
                raw = base64.b64encode(self._protect(raw))
        except OSError as e:
            raise StorageUnavailable("storage.unavailable",
                                     f"The service cannot protect the key of {self.of} ({type(e).__name__}); "
                                     "nothing was stored.") from None
        write_private(self.path, raw.decode("ascii") if self._protect is not None else raw.decode("utf-8"))

    def get(self, previous: bool = False) -> Optional[str]:
        value = self._read().get("previous" if previous else "current")
        return value if isinstance(value, str) else None

    def set(self, value: str, previous: bool = False) -> None:
        data = self._read()
        data["previous" if previous else "current"] = value
        self._write(data)

    def delete(self, previous: bool = False) -> None:
        data = self._read()
        data.pop("previous" if previous else "current", None)
        self._write(data)


__all__ = ["KEYS_FOLDER", "KEY_SUFFIX", "RECORDS_SUFFIX", "ServiceKeyHolder", "dpapi_protect", "dpapi_unprotect", "keys_folder"]
