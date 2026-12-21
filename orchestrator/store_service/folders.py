#!/usr/bin/env python3
"""
Each person's folder in the store service's data (docs/DESIGN.md, Secrets, sign-in and accounts: the account llmcf).

The service runs as the account llmcf and owns the data root (/var/lib/llmcf, %ProgramData%\\llmcf on Windows; the
installers create it). Each person has a folder there, named after their account, which the service creates when that
person first calls. The person may read their own folder, never write it, and never reach another person's:

- Linux: the folder is owned by llmcf; a POSIX ACL gives the owner everything, the person read and enter (r-x for
  folders, r-- for files, the same as the folder's default ACL, so every file the service writes there later is
  readable for the person), the owning group nothing and others nothing. The group llmcf is the group of everyone
  who uses the installation (install.sh, share_installation), so it must get nothing here. The ACL is written as the
  extended attributes system.posix_acl_access and system.posix_acl_default (the format the kernel and setfacl use),
  without an extra program. A file system without ACLs leaves the folder 0700: the service still works, but the
  person cannot read their data there (FolderState.problem says so, and Mojo Oracle reports it).
- Windows: icacls removes the inherited entries and grants full control to the service's account, SYSTEM and the
  administrators, and read and execute to the person (for the folder and everything in it).

The vault's own settings: a knowledge base kept in the Markdown vault in the service has a folder `.obsidian/` there,
where Obsidian keeps its settings. That one folder stays the person's (decision of round 146): the service makes it as
soon as the vault is there and sets its rights again on every call, and never reads or writes what is in it (the vault
ignores it, rag/vault_store.py):

- Linux: the folder is owned by llmcf; its ACL gives the owner and the person everything, the owning group and others
  nothing. Its default ACL adds the service's account with everything, so a folder the person makes there still lets
  the service clear it when the vault is deleted (a file the person makes there is the person's; its rights are
  theirs to change).
- Windows: icacls adds modify for the person (for the folder and everything in it) to the rights it inherits from the
  person's folder (full control for the service's account, SYSTEM and the administrators).

A place of `.obsidian/` that holds something else (a file, a link) is left as it is and named as the problem.

The folder's name is the person's account name; a name with other characters than letters, digits, ".", "_", "-" and
"@" (or "." and ".." themselves) is refused. On Windows the name is the account without its domain, and the person's
SID is kept in the folder (`.owner`): another account with the same name is refused there.
"""

import os
import re
import struct
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional, Tuple

from orchestrator.store_service.channel import Caller

NAME = re.compile(r"[A-Za-z0-9_][A-Za-z0-9._@-]{0,63}")
OWNER_FILE = ".owner"

# The POSIX ACL as the kernel keeps it in an extended attribute (linux/posix_acl_xattr.h).
ACL_ACCESS = "system.posix_acl_access"
ACL_DEFAULT = "system.posix_acl_default"
_ACL_VERSION = 2
_HEADER = struct.Struct("<I")
_ENTRY = struct.Struct("<HHI")
USER_OBJ, USER, GROUP_OBJ, GROUP, MASK, OTHER = 0x01, 0x02, 0x04, 0x08, 0x10, 0x20
_UNDEFINED_ID = 0xFFFFFFFF
READ, WRITE, EXECUTE = 4, 2, 1


class FolderRefused(Exception):
    """The caller gets no folder (a name the service does not take, root, another account with the same name)."""


@dataclass
class FolderState:
    path: Path
    created: bool = False
    readable_by_person: bool = True
    problem: str = ""
    settings_problem: str = ""   # why the person cannot write the vault's .obsidian/ ("" also when there is no vault)


def folder_name(caller: Caller) -> str:
    """The folder's name for `caller` (FolderRefused when the name is not one the service takes)."""
    name = caller.name.rsplit("\\", 1)[-1] if caller.kind == "sid" else caller.name
    if not name or name in (".", "..") or not NAME.fullmatch(name):
        raise FolderRefused("this account's name cannot name a folder of the store service")
    if caller.kind == "uid" and caller.id == "0":
        raise FolderRefused("root is no person here: use the framework from your own account")
    return name


def encode_acl(entries: List[Tuple[int, int, int]]) -> bytes:
    """The extended attribute of a POSIX ACL: its version, then each (tag, permissions, id), ordered as the kernel
    requires (by tag, then id)."""
    data = _HEADER.pack(_ACL_VERSION)
    for tag, perm, ident in sorted(entries, key=lambda e: (e[0], e[2])):
        data += _ENTRY.pack(tag, perm, ident if tag in (USER, GROUP) else _UNDEFINED_ID)
    return data


def decode_acl(data: bytes) -> List[Tuple[int, int, int]]:
    """(tag, permissions, id) of each entry of an ACL's extended attribute."""
    (version,) = _HEADER.unpack_from(data)
    if version != _ACL_VERSION or (len(data) - _HEADER.size) % _ENTRY.size:
        raise ValueError("not a POSIX ACL of version 2")
    return [_ENTRY.unpack_from(data, offset) for offset in range(_HEADER.size, len(data), _ENTRY.size)]


def person_acl(uid: int, folder: bool) -> List[Tuple[int, int, int]]:
    """The owner everything, the person read (and enter, for a folder), the owning group and others nothing."""
    person = READ | (EXECUTE if folder else 0)
    owner = READ | WRITE | (EXECUTE if folder else 0)
    return [(USER_OBJ, owner, 0), (USER, person, uid), (GROUP_OBJ, 0, 0), (MASK, person, 0), (OTHER, 0, 0)]


def _set_linux_acl(path: Path, uid: int) -> str:
    """Writes the person's ACL on the folder (access and default); "" or why it could not be written."""
    setxattr = getattr(os, "setxattr", None)
    if setxattr is None:
        return "this system keeps no ACLs"
    try:
        setxattr(path, ACL_ACCESS, encode_acl(person_acl(uid, True)))
        setxattr(path, ACL_DEFAULT, encode_acl(person_acl(uid, True)))
    except OSError as e:
        return f"the file system did not take the ACL ({e.strerror or type(e).__name__})"
    return ""


def settings_acl(person_uid: int, service_uid: int, default: bool) -> List[Tuple[int, int, int]]:
    """The ACL of the vault's .obsidian/: the owner (the service) and the person everything, the owning group and
    others nothing; the default ACL also names the service (module text), unless it runs as the person."""
    full = READ | WRITE | EXECUTE
    entries = [(USER_OBJ, full, 0), (USER, full, person_uid), (GROUP_OBJ, 0, 0), (MASK, full, 0), (OTHER, 0, 0)]
    if default and service_uid != person_uid:
        entries.append((USER, full, service_uid))
    return entries


def _set_settings_acl(path: Path, uid: int) -> str:
    """Writes the ACL of the vault's .obsidian/ (access and default); "" or why it could not be written."""
    setxattr = getattr(os, "setxattr", None)
    if setxattr is None:
        return "this system keeps no ACLs"
    service_uid = os.geteuid()
    try:
        setxattr(path, ACL_ACCESS, encode_acl(settings_acl(uid, service_uid, False)))
        setxattr(path, ACL_DEFAULT, encode_acl(settings_acl(uid, service_uid, True)))
    except OSError as e:
        return f"the file system did not take the ACL ({e.strerror or type(e).__name__})"
    return ""


def _icacls() -> str:
    return str(Path(os.environ.get("SystemRoot") or "C:\\Windows") / "System32" / "icacls.exe")


def windows_grant_argv(path: Path, service_sid: str, person_sid: str) -> List[str]:
    """icacls for a person's folder: the inherited entries removed; full control for the service's account, SYSTEM
    and the administrators; read and execute for the person; for the folder and everything in it."""
    return [_icacls(), str(path), "/inheritance:r",
            "/grant:r", f"*{service_sid}:(OI)(CI)F",
            "/grant:r", "*S-1-5-18:(OI)(CI)F",
            "/grant:r", "*S-1-5-32-544:(OI)(CI)F",
            "/grant:r", f"*{person_sid}:(OI)(CI)RX"]


def windows_settings_argv(path: Path, person_sid: str) -> List[str]:
    """icacls for the vault's .obsidian/: modify for the person, for the folder and everything in it, beside the
    rights it inherits from the person's folder."""
    return [_icacls(), str(path), "/grant:r", f"*{person_sid}:(OI)(CI)M"]


def _on_windows() -> bool:
    return os.name == "nt"


def ensure_own_settings(person_folder: Path, caller: Caller, *, only_missing: bool = False) -> str:
    """The vault's .obsidian/ in the person's folder, writable for the person (module text): made when the vault is
    there and it is missing, its rights set again (with `only_missing`: only when it was missing). "" when it is
    writable for the person or there is no vault; else why the person cannot write it."""
    from orchestrator.rag.vault_store import OWN_SETTINGS, vault_dir
    vault = vault_dir(Path(person_folder))
    if vault.is_symlink() or not vault.is_dir():
        return ""
    path = vault / OWN_SETTINGS
    try:
        path.mkdir(mode=0o700)
    except FileExistsError:
        if path.is_symlink() or not path.is_dir():
            return f"the place of the vault's {OWN_SETTINGS}/ folder holds something else"
        if only_missing:
            return ""
    except FileNotFoundError:
        return ""   # the vault went in the meantime (a change of store deleted it)
    except OSError as e:
        return f"the vault's {OWN_SETTINGS}/ folder cannot be made ({e.strerror or type(e).__name__})"
    if _on_windows():
        result = subprocess.run(windows_settings_argv(path, caller.id), capture_output=True, text=True, timeout=60,
                                check=False)
        return "" if result.returncode == 0 else f"icacls did not set the rights of the vault's {OWN_SETTINGS}/ folder"
    return _set_settings_acl(path, int(caller.id))


def _own_sid() -> str:
    """The SID of the account this process runs as (Windows)."""
    result = subprocess.run(["whoami", "/user", "/fo", "csv", "/nh"], capture_output=True, text=True, timeout=30,
                            check=False)
    fields = [f.strip('"') for f in result.stdout.strip().split('","')]
    if result.returncode != 0 or not fields or not fields[-1].startswith("S-1-"):
        raise OSError("the service's own SID could not be read")
    return fields[-1].strip('"')


def _windows_owner_ok(path: Path, caller: Caller) -> bool:
    owner = path / OWNER_FILE
    try:
        return owner.read_text(encoding="utf-8").strip() == caller.id
    except FileNotFoundError:
        owner.write_text(caller.id + "\n", encoding="utf-8")
        return True


def ensure_person_folder(root: Path, caller: Caller, *, service_sid: Optional[str] = None) -> FolderState:
    """The caller's folder under `root`: created when it is missing, its rights set for that person (again on every
    call, which is cheap and repairs a folder copied from another computer). FolderRefused when the caller gets none."""
    name = folder_name(caller)
    path = Path(root) / name
    created = False
    try:
        path.mkdir(mode=0o700)
        created = True
    except FileExistsError:
        if path.is_symlink() or not path.is_dir():
            raise FolderRefused("the place of this person's folder holds something else") from None
    state = FolderState(path=path, created=created)
    if os.name == "nt":
        if not _windows_owner_ok(path, caller):
            raise FolderRefused("another account with the same name owns this folder")
        argv = windows_grant_argv(path, service_sid or _own_sid(), caller.id)
        result = subprocess.run(argv, capture_output=True, text=True, timeout=60, check=False)
        if result.returncode != 0:
            state.readable_by_person = False
            state.problem = "icacls did not set the folder's rights"
        state.settings_problem = ensure_own_settings(path, caller)
        return state
    os.chmod(path, 0o700)
    problem = _set_linux_acl(path, int(caller.id))
    if problem:
        state.readable_by_person = False
        state.problem = problem
    state.settings_problem = ensure_own_settings(path, caller)
    return state


__all__ = ["ACL_ACCESS", "ACL_DEFAULT", "FolderRefused", "FolderState", "OWNER_FILE", "decode_acl", "encode_acl",
           "ensure_own_settings", "ensure_person_folder", "folder_name", "person_acl", "settings_acl",
           "windows_grant_argv", "windows_settings_argv"]
