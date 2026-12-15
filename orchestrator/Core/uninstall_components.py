#!/usr/bin/env python3
"""
What the uninstaller removes besides the installation's folder: the entries of the install manifests
(utils/install_manifest.py), and only those (decided by the maintainer on 2026-11-18).

What is not written down was not installed by the installer and is never removed: a Python or a 7-Zip that was there before
stays, because other programs may need it. What is written down is shown first. What only the framework uses (`own`) is asked
once for all, and every system program (`shared`) is asked on its own, with a warning and with No as the answer.
A service the installer set up (`service`: llmcf-store) is removed always, before the questions and without one of its
own: it runs the installation's Python, so it cannot outlive the installation, and a new installation sets it up again
(decided by the maintainer on 2026-12-15: "der uninstaller soll den dienst immer entfernen"). The account llmcf and its
data stay.

A package of a Linux package manager is removed with the tool that REFUSES when another package needs it (`dpkg -r`, `rpm -e`,
`pacman -R`; for apk the reverse dependencies are read first), never with `apt-get remove`, `dnf remove` or `apk del`, which
remove the packages that depend on it as well: something that was there before the framework must never go with it. A package
that came as a dependency of one the installer installed was not written down and stays (`apt autoremove` is the person's
choice, and it shows what it would remove first).

`python -m orchestrator.Core.uninstall_components list|uninstall [--dry-run] --machine FILE --person FILE` is what
scripts/Uninstall-LLM-Cross-Compiler-Framework.bat and scripts/uninstall.sh call. It reads and writes UTF-8 itself, so a path with an umlaut is no
problem for a batch file. The calls into the system (`run`, `which`, `ask`) are parameters, so the tests need none.
"""

import io
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Callable, List, Optional, Sequence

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


def remove_service(entry: Entry, run: Callable = subprocess.run, which: Callable = shutil.which,
                   windows: Optional[bool] = None, unit_dir: Optional[Path] = None,
                   tool_dir: Optional[Path] = None) -> str:
    """Stops and removes a service the installer set up (only one of install_manifest.SERVICES): on Linux its systemd
    unit, on Windows its NSSM service and the copy of NSSM beside it. One plain line says what happened."""
    name = entry.ref
    if name not in manifest.SERVICES:
        return "uebersprungen: kein Dienst des Frameworks."
    if (os.name == "nt") if windows is None else windows:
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
    return f"nicht von hier entfernt: {entry.kind} {entry.ref}."


def uninstall(machine: Optional[Path], person: Optional[Path], ask: Callable[[str], str] = input,
              say: Callable[[str], None] = print, run: Callable = subprocess.run, which: Callable = shutil.which,
              dry_run: bool = False) -> int:
    """The uninstaller's questions and removals. A service is removed first, without a question; own entries are asked
    once for all; every shared entry is asked on its own with its warning. Anything but a yes leaves it. With `dry_run`
    it only shows what it would ask about. Returns how many
    entries were removed."""
    items = [(e, p) for p in (person, machine) if p is not None for e in manifest.read(p)]
    if not items:
        say("Der Installer hat nichts aufgeschrieben, was zusaetzlich entfernt werden koennte.")
        return 0
    say("Das hat der Installer selbst installiert (nur was vorher nicht da war):")
    for entry, _ in items:
        mark = ("   [wird vielleicht von anderen Programmen benutzt]" if entry.scope == "shared" else
                "   [wird immer mit der Installation entfernt]" if entry.kind == "service" else "")
        say(f"  - {manifest.describe(entry)}" + mark)
    removed = 0
    if dry_run:
        say("(Nur gezeigt: nichts wird entfernt.)")
        return 0
    # A service runs the installation's Python: it goes with the installation, without a question (the module text).
    for entry, path in [(e, p) for e, p in items if e.kind == "service"]:
        result = remove_service(entry, run, which)
        say(f"  {entry.title}: {result}")
        if result.startswith("entfernt"):        # a service that is still there stays written down
            manifest.forget(path, entry.id)
            removed += 1
    items = [(e, p) for e, p in items if e.kind != "service"]

    def yes(question: str) -> bool:
        try:
            return ask(question).strip().lower() in ("j", "ja", "y", "yes")
        except EOFError:
            return False

    own = [(e, p) for e, p in items if e.scope == "own"]
    if own and yes(f"{len(own)} Teil(e), die nur das Framework nutzt, entfernen? [j/N]: "):
        for entry, path in own:
            say(f"  {entry.title}: {remove_entry(entry, path, run, which)}")
            manifest.forget(path, entry.id)
            removed += 1
    for entry, path in [(e, p) for e, p in items if e.scope == "shared"]:
        say(f"  {entry.title}: {SHARED_WARNING}")
        if yes(f"  {entry.title} trotzdem entfernen? [j/N]: "):
            say(f"  {entry.title}: {remove_entry(entry, path, run, which)}")
            manifest.forget(path, entry.id)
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

__all__ = ["PACKAGE_REMOVERS", "SHARED_WARNING", "UNIT_DIR", "main", "remove_entry", "remove_packages",
           "remove_service", "uninstall"]
