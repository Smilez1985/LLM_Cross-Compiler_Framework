#!/usr/bin/env python3
"""
The Linux uninstaller's questions about the installation itself (scripts/uninstall.sh calls it; docs/DESIGN.md, the
installer's rows): its folder, the launcher, the menu entry, the person's folder and the group. What the installer
installed besides them (packages, the service, its account) is uninstall_components.py, which runs from here once the
person said yes to the installation.

- The installation is asked for first, after a list of what goes: "No" is the answer without one, and then everything
  of it stays, its service included.
- `install.sh` writes down every file it copied (.lcf-installed-files). What is in the folder and neither in that list
  nor made by the installer is the person's: it is named, and the person chooses between a backup, keeping it, removing
  everything and stopping. A folder without that list (the installation under the old name) has the known data folders
  in its place.
- The launcher goes only when it starts this installation, the menu entry only when the framework wrote it for this
  installation, the group only when nobody is left in it.
- The person's folder (~/.llm-framework) has a question of its own, also when the installation stays. Only that of the
  person who called sudo is offered.
- What happens in a person's home happens with that person's rights (as_person), so a link there leads nowhere that the
  person could not go anyway. A folder that is a link or a git checkout is never touched, and neither are the data in
  /var/lib/llmcf.

Everything outside (paths, `ask`, `say`, `run`, `which`) is a parameter, so the tests need no root and no installation.
"""

import io
import json
import os
import shutil
import subprocess
import sys
import tarfile
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Iterable, Iterator, List, NamedTuple, Optional, Sequence, Set, Tuple

from orchestrator.Core import uninstall_components as components
from orchestrator.utils import atomic, launcher
from orchestrator.utils import install_manifest as manifest
from orchestrator.utils.install_manifest import Entry
from orchestrator.utils.sizes import format_size

PERSON_DIR = ".llm-framework"
SHIPPED_LIST = ".lcf-installed-files"
# What install.sh makes in the folder besides the files it copies.
MADE_BY_INSTALLER = frozenset({".venv", ".venv.previous", ".deps-fresh", ".install_source", ".lcf-installed-by",
                               ".lcf-installed-state", SHIPPED_LIST, manifest.FILE_NAME})
# The person's data in a folder without the list of the copied files.
KNOWN_DATA = ("configs/config.yml", "configs/framework.yml", "configs/secrets.store", "output", "cache", "models",
              "logs", "targets", "community")
SERVICE = Entry("llmcf-store", "own", "service", "llmcf-store", "Dienst llmcf-store")
SHOWN_OWN = 20
YES = ("j", "ja", "y", "yes")

Ask = Callable[[str], str]
Say = Callable[[str], None]


class Person(NamedTuple):
    name: str
    uid: int
    gid: int
    home: Path


@dataclass
class Places:
    install: Path
    old: Path
    launcher: Path
    group: str
    data: Path
    person: Optional[Person] = None
    failures: List[str] = field(default_factory=list)


def find_person(name: str) -> Optional[Person]:
    """The person from the system's user database (never from $HOME, which sudo often sets to root's)."""
    import pwd
    try:
        user = pwd.getpwnam(name)
    except KeyError:
        return None
    return Person(user.pw_name, user.pw_uid, user.pw_gid, Path(user.pw_dir))


def as_person(person: Optional[Person], act: Callable[[], str], meanwhile: Optional[Callable[[], None]] = None) -> str:
    """The answer of `act`, run with the person's own rights: in a child process that gives root's up for good. Without
    root's rights, or for root itself, it runs here. An error is raised here as OSError with its text. `meanwhile` runs
    here with root's rights while the child works (only with a child: it may feed it through a pipe)."""
    if person is None or os.geteuid() != 0 or person.uid == 0:
        return act()
    sys.stdout.flush()
    sys.stderr.flush()
    reader, writer = os.pipe()
    child = os.fork()
    if child == 0:   # pragma: no cover - runs in the child process
        answer = {"error": "abgebrochen"}
        try:
            os.close(reader)
            os.initgroups(person.name, person.gid)
            os.setgid(person.gid)
            os.setuid(person.uid)
            os.environ.update(HOME=str(person.home), USER=person.name, LOGNAME=person.name,
                              XDG_RUNTIME_DIR=f"/run/user/{person.uid}")
            for name in ("SUDO_USER", "SUDO_UID", "SUDO_GID", "XDG_DATA_HOME"):
                os.environ.pop(name, None)
            answer = {"done": act()}
        except BaseException as e:  # noqa: BLE001 - every failure goes to the parent as text
            answer = {"error": getattr(e, "strerror", None) or str(e) or type(e).__name__}
        finally:
            with os.fdopen(writer, "w", encoding="utf-8") as out:
                out.write(json.dumps(answer))
            sys.stdout.flush()
            os._exit(0)
    os.close(writer)
    failure: Optional[Exception] = None
    if meanwhile is not None:
        try:
            meanwhile()
        except BrokenPipeError:   # the child ended early; its own answer says why
            pass
        except (OSError, tarfile.TarError) as e:
            failure = e
    with os.fdopen(reader, encoding="utf-8") as source:
        text = source.read()
    os.waitpid(child, 0)
    if failure is not None:
        raise OSError(str(failure)) from failure
    answer = json.loads(text) if text else {"error": "der Vorgang endete ohne Antwort"}
    if "error" in answer:
        raise OSError(answer["error"])
    return answer["done"]


# --- what is there --------------------------------------------------------------------------------------------------

def shown(text: object) -> str:
    """A name for the terminal: control characters (which a file name may hold) become "?"."""
    return "".join(c if c.isprintable() else "?" for c in str(text))


def size_of(path: Path) -> int:
    """The bytes of a file or of everything below a folder; links are not followed, what cannot be read counts 0."""
    try:
        if path.is_symlink() or not path.is_dir():
            return path.lstat().st_size
    except OSError:
        return 0
    total = 0
    for folder, _, files in os.walk(path):
        for name in files:
            try:
                total += os.lstat(os.path.join(folder, name)).st_size
            except OSError:
                pass
    return total


def content_lines(folder: Path) -> List[str]:
    """One line for everything directly in `folder`, with its size."""
    lines = []
    for entry in sorted(folder.iterdir(), key=lambda p: p.name):
        kind = "/" if entry.is_dir() and not entry.is_symlink() else ""
        lines.append(f"{shown(entry.name)}{kind}  ({format_size(size_of(entry), 'de')})")
    return lines


def shipped_files(root: Path) -> Optional[Set[str]]:
    """The files install.sh copied (relative), or None when the folder has no such list."""
    try:
        data = (root / SHIPPED_LIST).read_bytes()
    except FileNotFoundError:
        return None
    return {os.fsdecode(name) for name in data.split(b"\0") if name}


def _holds_a_file(folder: Path) -> bool:
    """Whether a folder holds anything but empty folders and Python's compiled files; an unreadable one counts."""
    unreadable: List[OSError] = []
    for place, folders, files in os.walk(folder, onerror=unreadable.append):
        if "__pycache__" in folders:
            folders.remove("__pycache__")
        if files or any(os.path.islink(os.path.join(place, name)) for name in folders):
            return True
    return bool(unreadable)


def own_files(root: Path) -> List[str]:
    """What in the installation is the person's (relative, a folder that is theirs as a whole once), sorted."""
    shipped = shipped_files(root)
    if shipped is None:
        return [name for name in KNOWN_DATA if (root / name).is_symlink() or (root / name).is_file()
                or ((root / name).is_dir() and _holds_a_file(root / name))]
    folders = {parent.as_posix() for name in shipped for parent in Path(name).parents}
    own: List[str] = []

    def look(folder: Path, prefix: str) -> None:
        for entry in folder.iterdir():
            rel = prefix + entry.name
            if entry.name == "__pycache__" or (not prefix and entry.name in MADE_BY_INSTALLER):
                continue
            if entry.is_dir() and not entry.is_symlink():
                if rel in folders:
                    look(entry, rel + "/")
                elif _holds_a_file(entry):
                    own.append(rel)
            elif rel not in shipped:
                own.append(rel)
    look(root, "")
    return sorted(own)


def refusal(root: Path) -> str:
    """Why the folder is never touched, or ""."""
    if root.is_symlink():
        return f"{root} ist ein Link auf {shown(os.readlink(root))}"
    if os.path.lexists(root) and not root.is_dir():
        return f"{root} ist kein Ordner"
    if os.path.lexists(root / ".git"):
        return f"{root} ist ein git-Checkout, keine Installation"
    return ""


def launcher_starts(path: Path, root: Path) -> bool:
    """Whether the launcher at `path` is the one install.sh writes for the installation at `root`."""
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeDecodeError):
        return False
    return f'cd "{root}"' in lines and any("orchestrator/main.py" in line for line in lines)


def menu_entry(person: Optional[Person], root: Path) -> Optional[Path]:
    """The person's menu entry, when the framework wrote it for the installation at `root`."""
    if person is None:
        return None
    path = launcher.desktop_path({"HOME": str(person.home)})
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeDecodeError):
        return None
    return path if f"{launcher.MARKER_KEY}=true" in lines and f"Path={root}" in lines else None


def group_people(group: str) -> Tuple[Optional[int], List[str], List[str]]:
    """The group's number (None: no such group), its members, and the accounts that have it as their main group."""
    import grp
    import pwd
    try:
        entry = grp.getgrnam(group)
    except KeyError:
        return None, [], []
    return entry.gr_gid, list(entry.gr_mem), [u.pw_name for u in pwd.getpwall() if u.pw_gid == entry.gr_gid]


def running_programs(folders: Iterable[Path], proc: Path = Path("/proc")) -> List[str]:
    """The programs started from one of the folders, "number  name", without this uninstaller, what started it, and the
    service (which is stopped with the installation)."""
    mine, pid = set(), os.getpid()
    while pid > 1 and pid not in mine:
        mine.add(pid)
        try:
            pid = int((proc / str(pid) / "stat").read_text().rpartition(")")[2].split()[1])
        except (OSError, ValueError, IndexError):
            break
    prefixes = tuple(f"{folder}/" for folder in folders)
    found = []
    for entry in sorted((p for p in proc.iterdir() if p.name.isdigit()), key=lambda p: int(p.name)):
        try:
            words = [os.fsdecode(w) for w in (entry / "cmdline").read_bytes().split(b"\0") if w]
        except OSError:
            continue
        if int(entry.name) in mine or "orchestrator.store_service" in words:
            continue
        if any(word.startswith(prefixes) for word in words):
            found.append(f"{entry.name}  {shown(' '.join(words[:3]))[:300]}")
    return found


# --- what is done ---------------------------------------------------------------------------------------------------

def new_backup_folder(home: Path) -> Path:
    """A new folder in `home`, made now and readable only by its owner."""
    stamp = time.strftime("%Y%m%d-%H%M%S")
    for number in range(1, 100):
        folder = home / (f"llmcf-sicherung-{stamp}" + (f"-{number}" if number > 1 else ""))
        try:
            folder.mkdir(mode=0o700)
            return folder
        except FileExistsError:
            continue
    raise OSError(f"in {home} ließ sich kein neuer Ordner anlegen")


def _copy_here(root: Path, own: Sequence[str], home: Path) -> str:
    target = new_backup_folder(home)
    for rel in own:
        source, copy = root / rel, target / rel
        copy.parent.mkdir(parents=True, exist_ok=True)
        if source.is_dir() and not source.is_symlink():
            shutil.copytree(source, copy, symlinks=True)
        else:
            shutil.copy2(source, copy, follow_symlinks=False)
    return str(target)


def _checked(archive: tarfile.TarFile) -> Iterator[tarfile.TarInfo]:
    """The entries of a backup's stream, each one checked before it is unpacked: files, folders and links below the new
    folder. Where a link points to is not checked, because the backup keeps the person's links as they are."""
    for member in archive:
        parts = Path(member.name).parts
        if os.path.isabs(member.name) or ".." in parts:
            raise OSError(f"{shown(member.name)} läge außerhalb der Sicherung")
        if not (member.isreg() or member.isdir() or member.issym() or member.islnk()):
            raise OSError(f"{shown(member.name)} ist weder Datei noch Ordner noch Link")
        yield member


def back_up(root: Path, own: Sequence[str], person: Optional[Person]) -> Path:
    """Copies the person's files of the installation into a new folder of theirs. A link is copied as a link. Raises
    OSError (shutil.Error is one) when anything could not be copied. The files may belong to other accounts, so root
    reads them; they are written with the person's rights, because in a home its owner can swap any folder for a link,
    which would lead root's writing elsewhere. Between the two goes a tar stream through a pipe."""
    if person is None or os.geteuid() != 0 or person.uid == 0:
        return Path(_copy_here(root, own, person.home if person is not None else Path.home()))
    home = person.home
    reader, writer = os.pipe()

    def unpack() -> str:   # with the person's rights, in the child process
        os.close(writer)
        target = new_backup_folder(home)
        with os.fdopen(reader, "rb") as source, tarfile.open(fileobj=source, mode="r|", errorlevel=2) as archive:
            archive.extractall(target, members=_checked(archive), filter="tar")
        return str(target)

    def pack() -> None:   # with root's rights, here
        os.close(reader)
        with os.fdopen(writer, "wb") as sink, tarfile.open(fileobj=sink, mode="w|") as archive:
            for rel in own:
                archive.add(root / rel, arcname=rel)
    return Path(as_person(person, unpack, pack))


def _remove(path: Path) -> List[Path]:
    """Removes a file, a link or a folder with everything in it; returns what is still there."""
    return atomic.remove_tree(path, label=path.name)


def remove_folder(root: Path, keep: Sequence[str] = ()) -> List[Path]:
    """Removes the installation's folder, but for what `keep` names (relative); returns what stayed against that."""
    if not keep:
        return _remove(root)
    kept = set(keep)
    above = {parent.as_posix() for name in kept for parent in Path(name).parents}
    left: List[Path] = []

    def strip(folder: Path, prefix: str) -> None:
        for entry in list(folder.iterdir()):
            rel = prefix + entry.name
            if rel in kept:
                continue
            if rel in above and entry.is_dir() and not entry.is_symlink():
                strip(entry, rel + "/")
            else:
                left.extend(_remove(entry))
    strip(root, "")
    return left


def leave_group(places: Places, say: Say, run: Callable, which: Callable,
                people: Callable[[str], Tuple[Optional[int], List[str], List[str]]]) -> None:
    """Takes the person out of the installation's group and removes the group when nobody is left in it."""
    group = places.group
    number, members, main_of = people(group)
    if number is None:
        return
    person = places.person
    if person is not None and person.name in members:
        gpasswd, delgroup = which("gpasswd"), which("delgroup")
        argv = [gpasswd, "-d", person.name, group] if gpasswd else [delgroup or "delgroup", person.name, group]
        if run(argv, capture_output=True, text=True).returncode == 0:
            members = [name for name in members if name != person.name]
            say(f"  {person.name} ist nicht mehr in der Gruppe {group}.")
        else:
            places.failures.append(f"{person.name} ist noch in der Gruppe {group}: "
                                   f"sudo gpasswd -d {person.name} {group}")
    others = sorted(set(members) | set(main_of))
    if others:
        say(f"  Gruppe {group}: bleibt, darin sind noch: {', '.join(others)}. Entfernen, wenn niemand sie mehr "
            f"braucht: sudo groupdel {group}")
        return
    groupdel = which("groupdel")
    argv = [groupdel, group] if groupdel else [which("delgroup") or "delgroup", group]
    if run(argv, capture_output=True, text=True).returncode != 0:
        places.failures.append(f"die Gruppe {group}: sudo groupdel {group}")
        return
    say(f"  Gruppe {group}: entfernt.")
    if places.data.is_dir():   # a group made later with the same number must not own the persons' data
        done = run([which("chgrp") or "chgrp", "-hR", "root", str(places.data)], capture_output=True, text=True)
        if done.returncode != 0:
            places.failures.append(f"{places.data} gehört noch der Gruppennummer {number}: "
                                   f"sudo chgrp -hR root {places.data}")


# --- the questions --------------------------------------------------------------------------------------------------

def _answer(ask: Ask, question: str) -> str:
    try:
        return ask(question).strip().lower()
    except EOFError:
        return ""


def show_installation(root: Path, places: Places, say: Say, *, old: bool,
                      people: Callable[[str], Tuple[Optional[int], List[str], List[str]]]) -> None:
    say("")
    say(f"Installation unter dem früheren Namen (LLM Conversion Framework): {root}" if old else f"Installation: {root}")
    if root.is_dir():
        say("Entfernt wird der Ordner mit allem darin:")
        for line in content_lines(root):
            say(f"    {line}")
    else:
        say("Der Ordner ist schon weg; übrig ist:")
    if launcher_starts(places.launcher, root):
        say(f"  der Starter {places.launcher}")
    entry = menu_entry(places.person, root)
    if entry is not None:
        say(f"  dein Eintrag im Anwendungsmenü {entry}")
    if old:
        return
    number, members, _ = people(places.group)
    if number is not None:
        say(f"  die Gruppe {places.group}, wenn danach niemand mehr darin ist")
    others = [name for name in members if places.person is None or name != places.person.name]
    if others:
        say(f"ACHTUNG: Diese Installation nutzen auch: {', '.join(others)}. Danach haben sie das Framework nicht mehr; "
            "ihre eigenen Ordner bleiben.")


def ask_for_installation(root: Path, own: Sequence[str], ask: Ask, say: Say) -> str:
    """"all", "backup", "keep", or "" when the installation stays."""
    if not own:
        return "all" if _answer(ask, "Diese Installation entfernen? [j/N]: ") in YES else ""
    say("")
    say("ACHTUNG: Darin liegt, was nicht vom Installer ist:")
    for name in own[:SHOWN_OWN]:
        say(f"    {shown(name)}  ({format_size(size_of(root / name), 'de')})")
    if len(own) > SHOWN_OWN:
        say(f"    und {len(own) - SHOWN_OWN} weitere")
    say("  [S] Sichern, dann alles entfernen: das Genannte kommt in einen neuen Ordner in deinem Home")
    say("  [B] Behalten: das Genannte bleibt, wo es ist; alles andere wird entfernt")
    say("  [E] Alles entfernen, unwiderruflich")
    say("  [A] Abbrechen, nichts entfernen; so auch ohne Eingabe")
    return {"s": "backup", "b": "keep", "e": "all"}.get(_answer(ask, "Deine Wahl [S/B/E/A]: "), "")


def _remove_own_service(root: Path, places: Places, say: Say, run: Callable, which: Callable) -> None:
    """The service's unit when it is still there and runs from this folder (a manifest that did not name it)."""
    unit = Path(components.UNIT_DIR) / f"{SERVICE.ref}.service"
    try:
        if f"WorkingDirectory={root}" not in unit.read_text(encoding="utf-8").splitlines():
            return
    except (OSError, UnicodeDecodeError):
        return
    result = components.remove_service(SERVICE, run, which, windows=False)
    say(f"  {SERVICE.title}: {result}")
    if not result.startswith("entfernt"):
        places.failures.append(f"{SERVICE.title}: {result}")


def offer_installation(root: Path, places: Places, ask: Ask, say: Say, run: Callable, which: Callable, *, old: bool,
                       dry_run: bool, people: Callable[[str], Tuple[Optional[int], List[str], List[str]]]) -> bool:
    """Shows one installation, asks, and removes it; True when it was removed (or was to be)."""
    reason = refusal(root)
    if reason:
        say("")
        say(f"Nicht angefasst: {reason}.")
        return False
    try:
        own = own_files(root) if root.is_dir() else []
        show_installation(root, places, say, old=old, people=people)
    except PermissionError:
        say(f"{root} ist ohne Root-Rechte nicht lesbar; mit sudo zeigt --dry-run auch den Inhalt.")
        return False
    if dry_run:
        for name in own[:SHOWN_OWN]:
            say(f"  nicht vom Installer: {shown(name)}")
        return False
    choice = ask_for_installation(root, own, ask, say)
    if not choice:
        say("Die Installation bleibt, wie sie ist.")
        return False
    if choice == "backup":
        try:
            say(f"Gesichert in: {back_up(root, own, places.person)}")
        except OSError as e:
            say(f"Die Sicherung ist nicht gelungen ({shown(e)}); nichts wurde entfernt.")
            places.failures.append(f"{root}: nicht entfernt, weil die Sicherung nicht gelang")
            return False
    if not old:
        person = places.person
        components.uninstall(root / manifest.FILE_NAME, _person_manifest(person), ask, say, run, which,
                             as_owner=lambda act: as_person(person, act))
        _remove_own_service(root, places, say, run, which)
    say("")
    if launcher_starts(places.launcher, root):
        _report(places.launcher, _remove(places.launcher), "Starter", places, say)
    entry = menu_entry(places.person, root)
    if entry is not None:
        try:
            as_person(places.person, lambda: atomic.remove_file(entry) or "")
            say(f"  Eintrag im Anwendungsmenü: entfernt ({entry}).")
        except OSError as e:
            places.failures.append(f"der Eintrag im Anwendungsmenü ({shown(e)}): rm {entry}")
    if root.is_dir():
        kept = own if choice == "keep" else ()
        _report(root, remove_folder(root, kept), "Installationsordner", places, say)
        if kept:
            say(f"  Behalten in {root}: {', '.join(shown(name) for name in own[:SHOWN_OWN])}"
                + (" ..." if len(own) > SHOWN_OWN else ""))
    return True


def _report(path: Path, left: Sequence[Path], title: str, places: Places, say: Say) -> None:
    if left:
        places.failures.append(f"{title}: {len(left)} Teil(e) in {path}, zum Beispiel {shown(left[0])}; ansehen, dann "
                               f"von Hand: sudo rm -r {path}")
    else:
        say(f"  {title}: entfernt ({path}).")


def _person_manifest(person: Optional[Person]) -> Optional[Path]:
    return manifest.person_path(person.home / PERSON_DIR) if person is not None else None


def offer_person_folder(places: Places, ask: Ask, say: Say, *, dry_run: bool) -> None:
    """The question for the folder of the person who called sudo."""
    person = places.person
    if person is None:
        return
    folder = person.home / PERSON_DIR
    if folder.is_symlink():
        say("")
        say(f"Nicht angefasst: {folder} ist ein Link auf {shown(os.readlink(folder))}.")
        return
    if not folder.is_dir():
        return
    say("")
    say(f"Dein persönlicher Ordner {folder} (Einstellungen, Zugangsdaten, Builds, Modelle, eigene Targets):")
    try:
        for line in content_lines(folder):
            say(f"    {line}")
    except PermissionError:
        say("    (nicht lesbar)")
    if dry_run:
        return
    say("  [B] Behalten; so auch ohne Eingabe. Eine neue Installation nutzt ihn wieder")
    say("  [S] Beiseitelegen: der ganze Ordner kommt, mit den Zugangsdaten darin, in einen neuen Ordner in deinem Home")
    say("  [E] Alles darin entfernen, unwiderruflich")
    choice = _answer(ask, "Deine Wahl [B/S/E]: ")
    try:
        if choice == "s":
            say("  Beiseitegelegt: " + as_person(person, lambda: _set_aside(folder, person.home)))
        elif choice == "e":
            left = [Path(p) for p in json.loads(as_person(person, lambda: json.dumps(
                [str(p) for p in _remove(folder)])))]
            _report(folder, left, "Dein Ordner", places, say)
        else:
            say(f"  Dein Ordner bleibt: {folder}")
    except OSError as e:
        places.failures.append(f"dein Ordner {folder} ({shown(e)})")


def _set_aside(folder: Path, home: Path) -> str:
    target = new_backup_folder(home) / folder.name.lstrip(".")
    os.rename(folder, target)
    return str(target)


def uninstall(places: Places, ask: Ask = input, say: Say = print, run: Callable = subprocess.run,
              which: Callable = shutil.which, dry_run: bool = False, proc: Path = Path("/proc"),
              people: Callable[[str], Tuple[Optional[int], List[str], List[str]]] = group_people) -> int:
    """All questions in their order (see the module text). 0, or 1 when something chosen could not be removed."""
    roots = [(places.install, False), (places.old, True)]
    there = [(root, old) for root, old in roots
             if os.path.lexists(root) or launcher_starts(places.launcher, root)]
    person = places.person
    folder = person.home / PERSON_DIR if person is not None else None
    if not there and not (folder is not None and os.path.lexists(folder)):
        say("Es ist nichts mehr da, was dieses Skript entfernen könnte.")
        return 0
    programs = running_programs([root for root, _ in there] + ([folder] if folder is not None else []), proc)
    if programs:
        say("ACHTUNG: Diese Programme laufen noch daraus. Beende sie zuerst, sonst legen sie Dateien neu an oder "
            "brechen ab:")
        for line in programs:
            say(f"    {line}")
    removed = False
    for root, old in there:
        gone = offer_installation(root, places, ask, say, run, which, old=old, dry_run=dry_run, people=people)
        removed = removed or (gone and not old)
    if not removed:   # what the framework set up for the person alone, and with --dry-run what the installer installed
        machine = places.install / manifest.FILE_NAME if dry_run else None
        own = _person_manifest(person)
        if any(manifest.read(path) for path in (machine, own) if path is not None and os.access(path, os.R_OK)):
            say("")
            components.uninstall(machine, own, ask, say, run, which, dry_run=dry_run,
                                 as_owner=lambda act: as_person(person, act))
    offer_person_folder(places, ask, say, dry_run=dry_run)
    if removed:
        leave_group(places, say, run, which, people)
    if dry_run:
        say("")
        say("(Nur gezeigt: nichts wurde entfernt.)")
    if places.failures:
        say("")
        say("NICHT entfernt:")
        for line in places.failures:
            say(f"  - {line}")
        return 1
    return 0


def main(argv: Sequence[str]) -> int:
    import argparse
    parser = argparse.ArgumentParser(prog="uninstall_installation", description="the Linux uninstaller's questions")
    parser.add_argument("--install-dir", required=True)
    parser.add_argument("--old-dir", required=True, help="the installation under the old name")
    parser.add_argument("--launcher", required=True)
    parser.add_argument("--group", required=True)
    parser.add_argument("--data-dir", required=True, help="the service's data, which always stay")
    parser.add_argument("--user", default="", help="the person who called sudo")
    parser.add_argument("--dry-run", action="store_true", help="show what would be asked about; remove nothing")
    args = parser.parse_args(list(argv))
    if isinstance(sys.stdout, io.TextIOWrapper):   # a replaced stream (a test's capture) keeps its own encoding
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    places = Places(Path(args.install_dir), Path(args.old_dir), Path(args.launcher), args.group, Path(args.data_dir),
                    find_person(args.user) if args.user else None)
    os.chdir("/")   # never inside a folder that goes
    return uninstall(places, dry_run=args.dry_run)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))


__all__ = ["KNOWN_DATA", "MADE_BY_INSTALLER", "Person", "Places", "as_person", "back_up", "find_person",
           "group_people", "launcher_starts", "main", "menu_entry", "own_files", "refusal", "remove_folder",
           "running_programs", "uninstall"]
