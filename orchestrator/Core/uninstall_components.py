#!/usr/bin/env python3
"""
What the uninstaller removes besides the installation's folder: the entries of the install manifests
(utils/install_manifest.py), and only those (decided by the maintainer on 2026-11-18).

What is not written down was not installed by the installer and is never removed: a Python or a 7-Zip that was there before
stays, because other programs may need it. What is written down is shown first. What only the framework uses (`own`) is asked
once for all, and every system program (`shared`) is asked on its own, with a warning and with No as the answer.
A service the installer set up (`service`: llmcf-store) is removed always, before the questions and without one of its
own: it runs the installation's Python, so it cannot outlive the installation, and a new installation sets it up again
(decided by the maintainer on 2026-12-15). The account the service runs as (`account`: llmcf) is asked for on its own,
after the service and with No as the answer, and never removed while the service is still there (decided by the
maintainer on 2026-12-15); an account of that name the installer did not make (another comment on Linux, another
description on Windows) is never touched. The persons' data in its folder are never removed: on Linux they then belong
to root (an account made later with the same number must never own them), on Windows the removed account's SID is
taken out of their rights, and a new installation makes the account again and gives them to it.

A package of a Linux package manager is removed with the tool that REFUSES when another package needs it (`dpkg -r`, `rpm -e`,
`pacman -R`; for apk the reverse dependencies are read first), never with `apt-get remove`, `dnf remove` or `apk del`, which
remove the packages that depend on it as well: something that was there before the framework must never go with it. A package
that came as a dependency of one the installer installed was not written down and stays (`apt autoremove` is the person's
choice, and it shows what it would remove first).

`python -m orchestrator.Core.uninstall_components list|uninstall [--dry-run] --machine FILE --person FILE` is what
scripts/Uninstall-LLM-Cross-Compiler-Framework.bat calls; scripts/uninstall.sh calls uninstall_installation.py, which
calls uninstall() from here once the person said yes to removing the installation. It reads and
writes UTF-8 itself, so a path with an umlaut is no problem for a batch file. The calls into the system (`run`, `which`,
`ask`) are parameters, so the tests need none.
"""

import io
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Callable, List, NamedTuple, Optional, Sequence

from orchestrator.store_service import protocol as store_protocol
from orchestrator.utils import atomic
from orchestrator.utils import install_manifest as manifest
from orchestrator.utils.install_manifest import Entry

WINGET_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{1,80}$")
SHARED_WARNING = ("Andere Programme koennen es benutzen. Wird es entfernt, laufen sie vielleicht nicht mehr. "
                  "Der Installer hat es nur installiert, weil es vorher nicht da war.")


def _inside(path: Path, base: Path) -> bool:
    try:
        path.resolve().relative_to(base.resolve())
        return True
    except (ValueError, OSError):
        return False


# The tool that removes a package without removing the packages that need it (they make it refuse).
PACKAGE_REMOVERS = {"apt": ("dpkg", ["-r"]), "dnf": ("rpm", ["-e"]), "zypper": ("rpm", ["-e"]),
                    "pacman": ("pacman", ["-R", "--noconfirm"]), "apk": ("apk", ["del"])}


def _last_line(text: str) -> str:
    lines = [line.strip() for line in (text or "").strip().splitlines() if line.strip()]
    return lines[-1][:200] if lines else ""


APK_VERSION = re.compile(r"-[0-9][0-9A-Za-z.+~_]*(-r[0-9]+)?$")


def _apk_dependents(run: Callable, exe: str, names: List[str]) -> List[str]:
    """The packages that need one of `names`, by `apk info -r` (its lines after the heading, each as name-version-release,
    so the version is cut off before it is compared with the names of the entry itself); a failure to ask gives none here
    and apk itself decides then, which is why the answer is only used to refuse early."""
    found: List[str] = []
    for name in names:
        done = run([exe, "info", "-r", name], capture_output=True, text=True)
        if done.returncode != 0:
            continue
        for line in (done.stdout or "").splitlines()[1:]:
            word = line.strip().split(" ")[0] if line.strip() else ""
            if word and APK_VERSION.sub("", word) not in names and word not in found:
                found.append(word)
    return found


def remove_packages(entry: Entry, run: Callable = subprocess.run, which: Callable = shutil.which,
                    is_root: Optional[Callable[[], bool]] = None) -> str:
    """Removes the packages of an entry of a package manager, only when no other package needs them (see the module text).
    One plain line says what happened; a refusal says why and how to do it by hand."""
    names = manifest.package_names(entry)
    if not names:
        return "uebersprungen: ein Name im Manifest ist kein Paketname."
    tool, args = PACKAGE_REMOVERS[entry.kind]
    by_hand = f"sudo {tool} {' '.join(args)} {' '.join(names)}"
    root = is_root() if is_root is not None else getattr(os, "geteuid", lambda: 0)() == 0
    if not root:
        return f"nicht entfernt: dafuer braucht der Uninstaller Root-Rechte (mit sudo starten). Selbst: {by_hand}"
    exe = which(tool)
    if exe is None:
        return f"nicht entfernt: {tool} fehlt. Selbst: {by_hand}"
    if entry.kind == "apk":
        needed_by = _apk_dependents(run, exe, names)
        if needed_by:
            return ("nicht entfernt: andere Pakete brauchen es (" + ", ".join(needed_by[:6]) + "). Der Uninstaller entfernt nie "
                    "Pakete, die er nicht aufgeschrieben hat.")
    done = run([exe, *args, *names], capture_output=True, text=True)
    if done.returncode == 0:
        return "entfernt."
    reason = _last_line(done.stderr) or _last_line(done.stdout) or f"Code {done.returncode}"
    return (f"nicht entfernt: {reason} Meist braucht ein anderes Paket es. Der Uninstaller entfernt nie Pakete, die er nicht "
            f"aufgeschrieben hat. Selbst: {by_hand}")


# Where the installers put a service's parts: the systemd unit (install.sh) and the copy of NSSM (install.bat).
UNIT_DIR = Path("/etc/systemd/system")


def _windows_tool_dir(name: str) -> Path:
    return Path(os.environ.get("ProgramFiles") or "C:\\Program Files") / name


def _on_windows() -> bool:
    """Whether the system is Windows: the one place that asks, so a test chooses the other system's way here and never
    by changing os.name (which pathlib reads as well)."""
    return os.name == "nt"


def remove_service(entry: Entry, run: Callable = subprocess.run, which: Callable = shutil.which,
                   windows: Optional[bool] = None, unit_dir: Optional[Path] = None,
                   tool_dir: Optional[Path] = None) -> str:
    """Stops and removes a service the installer set up (only one of install_manifest.SERVICES): on Linux its systemd
    unit, on Windows its NSSM service and the copy of NSSM beside it. One plain line says what happened."""
    name = entry.ref
    if name not in manifest.SERVICES:
        return "uebersprungen: kein Dienst des Frameworks."
    if _on_windows() if windows is None else windows:
        folder = tool_dir if tool_dir is not None else _windows_tool_dir(name)
        nssm = folder / "nssm.exe"
        if nssm.is_file():
            run([str(nssm), "stop", name], capture_output=True, text=True)
            done = run([str(nssm), "remove", name, "confirm"], capture_output=True, text=True)
        else:
            sc = which("sc.exe") or which("sc") or "sc.exe"
            run([sc, "stop", name], capture_output=True, text=True)
            done = run([sc, "delete", name], capture_output=True, text=True)
        if done.returncode != 0:
            reason = _last_line(done.stderr) or _last_line(done.stdout) or done.returncode
            return (f"nicht entfernt: {reason}. Selbst, als Administrator: sc.exe stop {name}, dann "
                    f"sc.exe delete {name}")
        left = atomic.remove_tree(folder) if folder.is_dir() else []
        return "entfernt." if not left else f"entfernt; {folder} liess sich nicht ganz loeschen."
    unit = Path(unit_dir if unit_dir is not None else UNIT_DIR) / f"{name}.service"
    systemctl = which("systemctl")
    if systemctl:
        run([systemctl, "disable", "--now", name], capture_output=True, text=True)
    try:
        unit.unlink(missing_ok=True)
    except OSError as e:
        return (f"nicht entfernt: {unit} ({e.strerror or e}). Selbst: sudo systemctl disable --now {name}; "
                f"sudo rm {unit}; sudo systemctl daemon-reload")
    if systemctl:
        run([systemctl, "daemon-reload"], capture_output=True, text=True)
    return "entfernt."


# How the installers mark the account as their own: install.sh gives it this comment (useradd --comment, adduser -g),
# install.bat this description ($StoreDescription). An account of the same name without it is never touched.
ACCOUNT_COMMENT = store_protocol.ACCOUNT_COMMENT
ACCOUNT_DESCRIPTION = f"{ACCOUNT_COMMENT} (no sign-in)"
# Where install.bat keeps the account's password (DPAPI) and the service's log, and hides the account from sign-in.
_WINDOWS_SERVICE_DIR = "llmcf-service"
_USER_LIST = "HKLM:\\SOFTWARE\\Microsoft\\Windows NT\\CurrentVersion\\Winlogon\\SpecialAccounts\\UserList"


class AccountInfo(NamedTuple):
    comment: str           # the comment (Linux) or the description (Windows) the account carries
    ident: str             # its uid (Linux) or SID (Windows)
    group_id: str = ""     # Linux: the number of its main group
    group_name: str = ""   # Linux: the name of its main group


def _linux_account(name: str) -> Optional[AccountInfo]:
    import grp
    import pwd
    try:
        user = pwd.getpwnam(name)
    except KeyError:
        return None
    try:
        group = grp.getgrgid(user.pw_gid).gr_name
    except KeyError:
        group = ""
    return AccountInfo(user.pw_gecos.split(",")[0], str(user.pw_uid), str(user.pw_gid), group)


def _linux_group_exists(name: str) -> bool:
    import grp
    try:
        grp.getgrnam(name)
        return True
    except KeyError:
        return False


def _powershell(which: Callable) -> str:
    return (which("powershell") or which("powershell.exe")
            or str(Path(os.environ.get("SystemRoot") or "C:\\Windows") / "System32" / "WindowsPowerShell" / "v1.0"
                   / "powershell.exe"))


def _run_powershell(run: Callable, which: Callable, script: str):
    return run([_powershell(which), "-NoProfile", "-NonInteractive", "-Command", script], capture_output=True,
               text=True)


def _windows_account(name: str, run: Callable, which: Callable) -> Optional[AccountInfo]:
    """The local account's description and SID (Get-LocalUser); None when there is no such account. `name` is one of
    install_manifest.ACCOUNTS, never a name from outside."""
    done = _run_powershell(run, which, f"$u = Get-LocalUser -Name '{name}' -ErrorAction SilentlyContinue; "
                                       "if ($u) { 'found'; $u.Description; $u.SID.Value }")
    lines = [line.strip() for line in (done.stdout or "").splitlines()]
    if done.returncode != 0 or not lines or lines[0] != "found" or len(lines) < 3 or not lines[2].startswith("S-1-"):
        if done.returncode != 0:
            raise OSError(_last_line(done.stderr) or f"Get-LocalUser: Code {done.returncode}")
        return None
    return AccountInfo(lines[1], lines[2])


def lsa_remove_all_rights(sid: str) -> int:
    """Takes every user right of `sid` out of the local security policy (LsaRemoveAccountRights with AllRights), as
    install.bat gave them: log on as a service, and the three sign-ins denied. 0, or the Windows error code; an account
    without rights there is 0 as well (Windows only)."""
    import ctypes
    from ctypes import wintypes

    class LsaObjectAttributes(ctypes.Structure):
        _fields_ = [("Length", wintypes.ULONG), ("RootDirectory", wintypes.HANDLE), ("ObjectName", ctypes.c_void_p),
                    ("Attributes", wintypes.ULONG), ("SecurityDescriptor", ctypes.c_void_p),
                    ("SecurityQualityOfService", ctypes.c_void_p)]

    windll = getattr(ctypes, "WinDLL")
    advapi = windll("advapi32", use_last_error=True)
    kernel = windll("kernel32", use_last_error=True)
    advapi.ConvertStringSidToSidW.argtypes = [wintypes.LPCWSTR, ctypes.POINTER(ctypes.c_void_p)]
    advapi.ConvertStringSidToSidW.restype = wintypes.BOOL
    advapi.LsaOpenPolicy.argtypes = [ctypes.c_void_p, ctypes.POINTER(LsaObjectAttributes), wintypes.ULONG,
                                     ctypes.POINTER(wintypes.HANDLE)]
    advapi.LsaOpenPolicy.restype = wintypes.ULONG
    advapi.LsaRemoveAccountRights.argtypes = [wintypes.HANDLE, ctypes.c_void_p, wintypes.BOOLEAN, ctypes.c_void_p,
                                              wintypes.ULONG]
    advapi.LsaRemoveAccountRights.restype = wintypes.ULONG
    advapi.LsaClose.argtypes = [wintypes.HANDLE]
    advapi.LsaNtStatusToWinError.argtypes = [wintypes.ULONG]
    advapi.LsaNtStatusToWinError.restype = wintypes.ULONG
    kernel.LocalFree.argtypes = [ctypes.c_void_p]
    policy_lookup_names = 0x00000800
    status_object_name_not_found = 0xC0000034
    binary = ctypes.c_void_p()
    if not advapi.ConvertStringSidToSidW(sid, ctypes.byref(binary)):
        return getattr(ctypes, "get_last_error")() or 1337          # ERROR_INVALID_SID
    try:
        attributes = LsaObjectAttributes()
        attributes.Length = ctypes.sizeof(attributes)
        policy = wintypes.HANDLE()
        status = advapi.LsaOpenPolicy(None, ctypes.byref(attributes), policy_lookup_names, ctypes.byref(policy))
        if status != 0:
            return advapi.LsaNtStatusToWinError(status)
        try:
            status = advapi.LsaRemoveAccountRights(policy, binary, True, None, 0)
        finally:
            advapi.LsaClose(policy)
    finally:
        kernel.LocalFree(binary)
    if status in (0, status_object_name_not_found):
        return 0
    return advapi.LsaNtStatusToWinError(status)


def _venv_base(install_dir: Path) -> Optional[Path]:
    """The Python the installation's .venv rests on (`home` in pyvenv.cfg), which install.bat let the account read."""
    try:
        for line in (install_dir / ".venv" / "pyvenv.cfg").read_text(encoding="utf-8").splitlines():
            key, _, value = line.partition("=")
            if key.strip() == "home" and value.strip():
                return Path(value.strip())
    except OSError:
        pass
    return None


def _remove_windows_account(name: str, run: Callable, which: Callable, install_dir: Optional[Path],
                            data_dir: Path, service_dir: Path, lookup: Optional[Callable],
                            lsa: Callable[[str], int]) -> str:
    try:
        info = lookup(name) if lookup is not None else _windows_account(name, run, which)
    except OSError as e:
        return (f"nicht entfernt: das Konto liess sich nicht lesen ({e}). Selbst, als Administrator: "
                f"net user {name} /delete")
    if info is None:
        return "entfernt (es war schon nicht mehr da)."
    if info.comment != ACCOUNT_DESCRIPTION:
        return f"uebersprungen: das Konto {name} hat nicht dieser Installer angelegt; es bleibt, wie es ist."
    done = _run_powershell(run, which, f"Remove-LocalUser -Name '{name}' -ErrorAction Stop; "
                                       f"Remove-ItemProperty -Path '{_USER_LIST}' -Name '{name}' "
                                       "-ErrorAction SilentlyContinue")
    if done.returncode != 0:
        reason = _last_line(done.stderr) or _last_line(done.stdout) or f"Code {done.returncode}"
        return f"nicht entfernt: {reason}. Selbst, als Administrator: net user {name} /delete"
    left: List[str] = []
    code = lsa(info.ident)
    if code:
        left.append(f"seine Rechte in der lokalen Sicherheitsrichtlinie (Windows-Fehler {code})")
    icacls = str(Path(os.environ.get("SystemRoot") or "C:\\Windows") / "System32" / "icacls.exe")
    folders = [(data_dir, True), (service_dir / "logs", True)]
    if install_dir is not None:
        folders.append((install_dir, False))
        base = _venv_base(install_dir)
        if base is not None:
            folders.append((base, False))
    for folder, deep in folders:      # the persons' folders cut the inherited rights: their own entries need /T
        if not folder.is_dir():
            continue
        cleared = run([icacls, str(folder), "/remove", f"*{info.ident}", *(["/T", "/C"] if deep else [])],
                      capture_output=True, text=True)
        if cleared.returncode != 0:
            left.append(f"seine Rechte auf {folder}")
    try:
        (service_dir / "account.dpapi").unlink(missing_ok=True)
    except OSError:
        left.append(f"sein Passwort in {service_dir}")
    return "entfernt." if not left else "entfernt; geblieben: " + ", ".join(left) + "."


def _remove_linux_account(name: str, run: Callable, which: Callable, data_dir: Path, lookup: Optional[Callable],
                          group_exists: Callable[[str], bool]) -> str:
    info = lookup(name) if lookup is not None else _linux_account(name)
    if info is None:
        return "entfernt (es war schon nicht mehr da)."
    if info.comment != ACCOUNT_COMMENT:
        return f"uebersprungen: das Konto {name} hat nicht dieser Installer angelegt; es bleibt, wie es ist."
    deleter = which("userdel")
    argv = [deleter, name] if deleter else ([which("deluser"), name] if which("deluser") else [])
    if not argv:
        return f"nicht entfernt: weder userdel noch deluser gefunden. Selbst: sudo userdel {name}"
    done = run(argv, capture_output=True, text=True)
    if done.returncode != 0:
        reason = _last_line(done.stderr) or _last_line(done.stdout) or f"Code {done.returncode}"
        return f"nicht entfernt: {reason}. Selbst: sudo userdel {name}"
    left: List[str] = []
    # userdel takes a group of the account's name along when no one else is in it; the group is the shared
    # installation's.
    if info.group_name and info.group_id and not group_exists(info.group_name):
        adder = which("groupadd")
        argv = ([adder, "--gid", info.group_id, info.group_name] if adder else
                [which("addgroup") or "addgroup", "-g", info.group_id, info.group_name])
        back = run(argv, capture_output=True, text=True)
        if back.returncode != 0:
            left.append(f"die Gruppe {info.group_name} fehlt jetzt (selbst: sudo groupadd --gid {info.group_id} "
                        f"{info.group_name})")
    if data_dir.is_dir():
        chown = which("chown") or "chown"
        owned = run([chown, "-R", "root", str(data_dir)], capture_output=True, text=True)
        if owned.returncode != 0:
            left.append(f"{data_dir} gehoert noch der Nummer {info.ident} (selbst: sudo chown -R root {data_dir})")
    return "entfernt." if not left else "entfernt; offen: " + "; ".join(left) + "."


def remove_account(entry: Entry, run: Callable = subprocess.run, which: Callable = shutil.which,
                   windows: Optional[bool] = None, install_dir: Optional[Path] = None,
                   data_dir: Optional[Path] = None, service_dir: Optional[Path] = None,
                   lookup: Optional[Callable[[str], Optional[AccountInfo]]] = None,
                   group_exists: Optional[Callable[[str], bool]] = None,
                   lsa: Optional[Callable[[str], int]] = None) -> str:
    """Removes the account the service ran as (only one of install_manifest.ACCOUNTS, and only when it carries the
    installers' mark), never its data. Linux: userdel, the group given back when userdel took it, the data then root's.
    Windows: the local account, its entry for the sign-in screen, its user rights in the local security policy, its SID
    in the rights of the data, the service's log, the installation and the Python it rests on, and its kept password.
    One plain line says what happened; it starts with "entfernt" when the account is gone."""
    name = entry.ref
    if name not in manifest.ACCOUNTS:
        return "uebersprungen: kein Konto des Frameworks."
    if _on_windows() if windows is None else windows:
        program_data = Path(os.environ.get("ProgramData") or "C:\\ProgramData")
        return _remove_windows_account(
            name, run, which, install_dir,
            data_dir if data_dir is not None else program_data / store_protocol.WINDOWS_DATA_FOLDER,
            service_dir if service_dir is not None else program_data / _WINDOWS_SERVICE_DIR,
            lookup, lsa if lsa is not None else lsa_remove_all_rights)
    return _remove_linux_account(name, run, which,
                                 data_dir if data_dir is not None else Path(store_protocol.LINUX_DATA),
                                 lookup, group_exists if group_exists is not None else _linux_group_exists)


def remove_entry(entry: Entry, manifest_file: Path, run: Callable = subprocess.run, which: Callable = shutil.which) -> str:
    """Removes what one entry names and says in one plain line what happened. Nothing outside what the manifest names."""
    if entry.kind == "winget":
        if not WINGET_ID.match(entry.ref):
            return "uebersprungen: der Name im Manifest ist ungueltig."
        exe = which("winget")
        if exe is None:
            return f"nicht entfernt: winget fehlt. Selbst: winget uninstall -e --id {entry.ref}"
        done = run([exe, "uninstall", "-e", "--id", entry.ref], capture_output=True, text=True)
        return "entfernt." if done.returncode == 0 else f"nicht entfernt (winget Code {done.returncode}). Selbst: winget uninstall -e --id {entry.ref}"
    if entry.kind == "searxng":
        from orchestrator.Core import searxng_engine
        notes = searxng_engine.remove_files(manifest_file.parent)
        return " ".join(notes)
    if entry.kind == "folder":
        folder = Path(entry.ref)
        if not folder.is_absolute() or not _inside(folder, manifest_file.parent) or folder.resolve() == manifest_file.parent.resolve():
            return "uebersprungen: der Ordner liegt nicht unter dem Ordner dieses Manifests."
        left = atomic.remove_tree(folder)
        return "entfernt." if not left else "nicht ganz entfernt: einiges liegt noch in " + str(folder)
    if entry.kind in manifest.PACKAGE_KINDS:
        return remove_packages(entry, run, which)
    if entry.kind == "service":
        return remove_service(entry, run, which)
    if entry.kind == "account":
        return remove_account(entry, run, which, install_dir=manifest_file.parent)
    return f"nicht von hier entfernt: {entry.kind} {entry.ref}."


def uninstall(machine: Optional[Path], person: Optional[Path], ask: Callable[[str], str] = input,
              say: Callable[[str], None] = print, run: Callable = subprocess.run, which: Callable = shutil.which,
              dry_run: bool = False, as_owner: Callable[[Callable[[], str]], str] = lambda act: act()) -> int:
    """The uninstaller's questions and removals. A service is removed first, without a question; then the account it ran
    as is asked for on its own (and stays while a service is still there); own entries are asked once for all; every
    shared entry is asked on its own with its warning. Anything but a yes leaves it. With `dry_run` it only shows what
    it would ask about. What lies in the person's folder (the entries of `person`) is removed through `as_owner`, which
    runs it with that person's rights (Core/uninstall_installation.py). Returns how many entries were removed."""
    items = [(e, p) for p in (person, machine) if p is not None for e in manifest.read(p)]
    if not items:
        say("Der Installer hat nichts aufgeschrieben, was zusaetzlich entfernt werden koennte.")
        return 0
    say("Das hat der Installer selbst installiert (nur was vorher nicht da war):")
    for entry, _ in items:
        mark = ("   [wird vielleicht von anderen Programmen benutzt]" if entry.scope == "shared" else
                "   [wird immer mit der Installation entfernt]" if entry.kind == "service" else
                "   [eigene Frage; die Daten darin bleiben immer]" if entry.kind == "account" else "")
        say(f"  - {manifest.describe(entry)}" + mark)
    removed = 0
    if dry_run:
        say("(Nur gezeigt: nichts wird entfernt.)")
        return 0

    def take_away(entry: Entry, path: Path) -> str:
        def act() -> str:
            result = remove_entry(entry, path, run, which)
            manifest.forget(path, entry.id)
            return result
        try:
            return as_owner(act) if path == person else act()
        except OSError as e:
            return f"nicht entfernt: {e.strerror or e}."

    def yes(question: str) -> bool:
        try:
            return ask(question).strip().lower() in ("j", "ja", "y", "yes")
        except EOFError:
            return False

    # A service runs the installation's Python: it goes with the installation, without a question (the module text).
    service_left = False
    for entry, path in [(e, p) for e, p in items if e.kind == "service"]:
        result = remove_service(entry, run, which)
        say(f"  {entry.title}: {result}")
        if result.startswith("entfernt"):        # a service that is still there stays written down
            manifest.forget(path, entry.id)
            removed += 1
        else:
            service_left = True
    # The account the service ran as: its own question, No as the answer; its data stay in any case.
    for entry, path in [(e, p) for e, p in items if e.kind == "account"]:
        if service_left:
            say(f"  {entry.title}: bleibt, weil der Dienst noch da ist, der als dieses Konto laeuft.")
            continue
        say(f"  {entry.title}: das Konto, als das der Dienst lief. Die Daten darin bleiben in jedem Fall; ein neuer "
            "Lauf des Installers legt das Konto wieder an und gibt sie ihm.")
        if yes(f"  {entry.title} entfernen? [j/N]: "):
            result = remove_account(entry, run, which, install_dir=path.parent)
            say(f"  {entry.title}: {result}")
            if result.startswith("entfernt"):
                manifest.forget(path, entry.id)
                removed += 1
        else:
            say(f"  {entry.title}: bleibt.")
    items = [(e, p) for e, p in items if e.kind not in ("service", "account")]

    own = [(e, p) for e, p in items if e.scope == "own"]
    if own and yes(f"{len(own)} Teil(e), die nur das Framework nutzt, entfernen? [j/N]: "):
        for entry, path in own:
            say(f"  {entry.title}: {take_away(entry, path)}")
            removed += 1
    for entry, path in [(e, p) for e, p in items if e.scope == "shared"]:
        say(f"  {entry.title}: {SHARED_WARNING}")
        if yes(f"  {entry.title} trotzdem entfernen? [j/N]: "):
            say(f"  {entry.title}: {take_away(entry, path)}")
            removed += 1
        else:
            say(f"  {entry.title}: bleibt.")
    return removed


def main(argv: Sequence[str]) -> int:
    import argparse
    parser = argparse.ArgumentParser(prog="uninstall_components", description="what the installer installed itself")
    parser.add_argument("command", choices=("list", "uninstall"))
    parser.add_argument("--machine", help="the installation's manifest (install-manifest.json)")
    parser.add_argument("--person", help="the person's manifest (install-manifest.json in the state folder)")
    parser.add_argument("--dry-run", action="store_true", help="show what would be asked about; remove nothing")
    args = parser.parse_args(list(argv))
    if isinstance(sys.stdout, io.TextIOWrapper):  # a replaced stream (a test's capture) keeps its own encoding
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    machine, person = (Path(a) if a else None for a in (args.machine, args.person))
    if args.command == "list":
        items = [e for p in (person, machine) if p is not None for e in manifest.read(p)]
        for entry in items:
            print(f"{entry.id}\t{entry.scope}\t{entry.kind}\t{entry.ref}\t{entry.title}")
        return 0
    uninstall(machine, person, dry_run=args.dry_run)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

__all__ = ["ACCOUNT_COMMENT", "ACCOUNT_DESCRIPTION", "AccountInfo", "PACKAGE_REMOVERS", "SHARED_WARNING", "UNIT_DIR",
           "lsa_remove_all_rights", "main", "remove_account", "remove_entry", "remove_packages", "remove_service",
           "uninstall"]
