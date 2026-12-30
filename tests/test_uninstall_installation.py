"""The Linux uninstaller's questions about the installation itself (orchestrator/Core/uninstall_installation.py, called
by scripts/uninstall.sh; decision round 168): nothing goes without an answer, what the installer did not bring is named
and can be backed up or kept, the launcher and the menu entry go only when they are this installation's, the person's
folder has its own question, the group goes only when nobody is left in it, and what did not go is said."""

import io
import json
import os
import shutil
import stat
import subprocess
import tarfile
import tempfile
from pathlib import Path

import pytest

pytestmark = pytest.mark.skipif(os.name == "nt", reason="the Linux uninstaller")

from orchestrator.Core import uninstall_components as uc
from orchestrator.Core import uninstall_installation as ui
from orchestrator.utils import install_manifest, launcher
from file_modes import MODE_555, MODE_755

REPO = Path(__file__).resolve().parents[1]
SHIPPED = ("orchestrator/__init__.py", "orchestrator/main.py", "scripts/uninstall.sh", "configs/board.yml",
           "targets/rk3588/target.yml")


class World:
    """An installation, a person with a home, and the outside as stand-ins."""

    def __init__(self, tmp_path: Path):
        self.root = tmp_path / "opt" / "llm-cross-compiler-framework"
        self.old = tmp_path / "opt" / "llm-conversion-framework"
        self.launcher = tmp_path / "bin" / "llm-framework"
        self.home = tmp_path / "alices-home"
        self.data = tmp_path / "data"
        self.units = tmp_path / "units"
        self.proc = tmp_path / "proc"
        for folder in (self.launcher.parent, self.home, self.data, self.units, self.proc):
            folder.mkdir(parents=True)
        self.person = ui.Person("alice", os.getuid(), os.getgid(), self.home)
        self.said, self.asked, self.calls = [], [], []
        self.members, self.main_of, self.group = ["alice"], [], 991
        self.failing = ()
        self.places = ui.Places(self.root, self.old, self.launcher, "llmcf", self.data, self.person)

    def install(self, root=None, listed=True):
        root = root or self.root
        for name in SHIPPED:
            (root / name).parent.mkdir(parents=True, exist_ok=True)
            (root / name).write_text("x\n")
        (root / ".venv" / "bin").mkdir(parents=True)
        (root / ".venv" / "bin" / "python").symlink_to("/usr/bin/python3")
        (root / "orchestrator" / "__pycache__").mkdir()
        (root / "orchestrator" / "__pycache__" / "main.pyc").write_text("x")
        if listed:
            (root / ".lcf-installed-files").write_bytes(b"".join(os.fsencode(n) + b"\0" for n in SHIPPED))
            (root / ".lcf-installed-by").write_text("alice\n")
        self.launcher.write_text(f'#!/bin/bash\ncd "{root}"\nsource .venv/bin/activate\n'
                                 'exec python3 orchestrator/main.py "$@"\n')
        entry = launcher.desktop_path({"HOME": str(self.home)})
        entry.parent.mkdir(parents=True, exist_ok=True)
        entry.write_text(launcher.desktop_entry(root), encoding="utf-8")
        return entry

    def person_folder(self):
        folder = self.home / ".llm-framework"
        folder.mkdir()
        (folder / "secrets.store").write_text("sealed")
        (folder / "output").mkdir()
        (folder / "output" / "model.gguf").write_text("m" * 2000)
        return folder

    def which(self, name):
        return f"/usr/sbin/{name}"

    def run(self, argv, **_):
        self.calls.append(list(argv))
        failed = Path(argv[0]).name in self.failing
        return subprocess.CompletedProcess(argv, 1 if failed else 0, "", "refused" if failed else "")

    def people(self, _group):
        return self.group, list(self.members), list(self.main_of)

    def uninstall(self, *answers, dry_run=False):
        left = list(answers)

        def ask(question):
            self.asked.append(question)
            if not left:
                raise EOFError
            return left.pop(0)
        code = ui.uninstall(self.places, ask, self.said.append, self.run, self.which, dry_run, self.proc, self.people)
        assert not left, f"never asked: {left}"
        return code

    @property
    def text(self):
        return "\n".join(self.said)


@pytest.fixture
def world(tmp_path, monkeypatch):
    made = World(tmp_path)
    monkeypatch.setattr(uc, "UNIT_DIR", made.units)
    return made


def everything(base: Path):
    return sorted(str(p.relative_to(base)) for p in base.rglob("*"))


def test_without_an_answer_everything_stays_the_service_too(world, tmp_path):
    entry, folder = world.install(), world.person_folder()
    install_manifest.record(world.root / "install-manifest.json",
                            install_manifest.Entry("llmcf-store", "own", "service", "llmcf-store", "Dienst"))
    unit = world.units / "llmcf-store.service"
    unit.write_text(f"WorkingDirectory={world.root}\n")
    before = everything(tmp_path)
    assert world.uninstall() == 0
    assert everything(tmp_path) == before and entry.exists() and folder.exists() and unit.exists()
    assert world.calls == []
    assert "Die Installation bleibt" in world.text and "Dein Ordner bleibt" in world.text


def test_a_dry_run_asks_nothing_shows_everything_and_changes_nothing(world, tmp_path):
    world.install()
    world.person_folder()
    (world.root / "targets" / "mine").mkdir()
    (world.root / "targets" / "mine" / "target.yml").write_text("x")
    before = everything(tmp_path)
    assert world.uninstall(dry_run=True) == 0
    assert everything(tmp_path) == before and world.asked == [] and world.calls == []
    for named in (str(world.root), "orchestrator/", str(world.launcher), "nicht vom Installer: targets/mine",
                  "die Gruppe llmcf", str(world.home / ".llm-framework"), "output/  (2 kB)", "Nur gezeigt"):
        assert named in world.text, named


def test_a_yes_removes_the_installation_its_launcher_entry_service_and_group(world):
    entry, folder = world.install(), world.person_folder()
    unit = world.units / "llmcf-store.service"
    unit.write_text(f"[Service]\nWorkingDirectory={world.root}\n")      # not in the manifest
    assert world.uninstall("j", "") == 0
    assert not world.root.exists() and not world.launcher.exists() and not entry.exists() and not unit.exists()
    assert folder.exists() and "Dein Ordner bleibt" in world.text
    assert ["/usr/sbin/systemctl", "disable", "--now", "llmcf-store"] in world.calls
    assert world.calls[-3:] == [["/usr/sbin/gpasswd", "-d", "alice", "llmcf"], ["/usr/sbin/groupdel", "llmcf"],
                                ["/usr/sbin/chgrp", "-hR", "root", str(world.data)]]


def test_the_manifests_questions_come_only_after_the_yes(world):
    world.install()
    install_manifest.record(world.root / "install-manifest.json",
                            install_manifest.Entry("python", "shared", "apt", "python3", "Python"))
    world.uninstall("n")
    assert not any("Python" in q for q in world.asked)
    world.uninstall("j", "n")
    assert "Python trotzdem entfernen" in world.asked[-1] and not world.root.exists()


def test_what_is_not_the_installers_is_named_exactly(world):
    world.install()
    root = world.root
    (root / "targets" / "mine").mkdir()
    (root / "targets" / "mine" / "target.yml").write_text("x")
    (root / "targets" / "rk3588" / "notes.txt").write_text("x")
    (root / "configs" / "config.yml").write_text("x")
    (root / "output" / "empty").mkdir(parents=True)
    (root / "link").symlink_to("/etc")
    assert ui.own_files(root) == ["configs/config.yml", "link", "targets/mine", "targets/rk3588/notes.txt"]


@pytest.mark.parametrize("answer", ["a", "", "x", "j"])
def test_with_own_files_a_plain_yes_is_no_answer(world, answer):
    world.install()
    (world.root / "mine.txt").write_text("x")
    assert world.uninstall(answer) == 0
    assert world.root.exists() and world.launcher.exists() and "Die Installation bleibt" in world.text


def test_keeping_removes_all_but_the_persons_files(world):
    world.install()
    (world.root / "targets" / "mine").mkdir()
    (world.root / "targets" / "mine" / "target.yml").write_text("x")
    (world.root / "configs" / "config.yml").write_text("x")
    assert world.uninstall("b") == 0
    assert everything(world.root) == ["configs", "configs/config.yml", "targets", "targets/mine",
                                      "targets/mine/target.yml"]
    assert not world.launcher.exists() and "Behalten in" in world.text


def test_a_backup_holds_the_persons_files_and_links_as_links(world, tmp_path):
    world.install()
    secret = tmp_path / "elsewhere"
    secret.write_text("not copied")
    (world.root / "output").mkdir()
    (world.root / "output" / "model.gguf").write_text("model")
    (world.root / "output" / "link").symlink_to(secret)
    (world.root / "configs" / "config.yml").write_text("mine")
    assert world.uninstall("s") == 0
    (backup,) = world.home.glob("llmcf-sicherung-*")
    assert backup.stat().st_mode & 0o777 == 0o700 and not world.root.exists()
    assert everything(backup) == ["configs", "configs/config.yml", "output", "output/link", "output/model.gguf"]
    assert (backup / "output" / "link").is_symlink() and secret.read_text() == "not copied"


def test_a_backup_that_fails_removes_nothing(world, monkeypatch):
    entry = world.install()
    (world.root / "mine.txt").write_text("x")

    def full(*_args, **_kw):
        raise OSError(28, "No space left on device")
    monkeypatch.setattr(ui.shutil, "copy2", full)
    assert world.uninstall("s") == 1
    assert (world.root / "orchestrator" / "main.py").exists() and entry.exists() and world.launcher.exists()
    assert "nichts wurde entfernt" in world.text and "NICHT entfernt:" in world.text and world.calls == []


def test_a_launcher_and_a_menu_entry_of_something_else_stay(world):
    entry = world.install()
    world.launcher.write_text('#!/bin/sh\ncd "/srv/other"\nexec python3 orchestrator/main.py\n')
    entry.write_text("[Desktop Entry]\nName=Mine\nPath=" + str(world.root) + "\n")
    assert world.uninstall("j") == 0
    assert not world.root.exists() and world.launcher.exists() and entry.exists()


def test_a_link_and_a_git_checkout_are_never_touched(world, tmp_path):
    real = tmp_path / "real"
    world.install(real)
    world.root.parent.mkdir()
    world.root.symlink_to(real)
    assert world.uninstall() == 0
    assert "ist ein Link auf" in world.text and world.asked == [] and real.exists()
    world.root.unlink()
    world.install()
    (world.root / ".git").mkdir()
    assert world.uninstall() == 0
    assert "git-Checkout" in world.text and world.asked == [] and world.root.exists()


def test_the_old_installation_has_its_own_question_and_known_data(world):
    world.install(world.old, listed=False)
    (world.old / "output").mkdir()
    (world.old / "output" / "model.gguf").write_text("m")
    world.install()
    assert world.uninstall("j", "a") == 0
    assert not world.root.exists() and world.old.exists() and len(world.asked) == 2
    assert "früheren Namen" in world.text and "    output  (" in world.text
    world.launcher.write_text(f'cd "{world.old}"\nexec python3 orchestrator/main.py\n')
    world.calls.clear()
    assert world.uninstall("e") == 0
    assert not world.old.exists() and not world.launcher.exists()
    assert world.calls == []                 # the group and the service are the new installation's


@pytest.mark.parametrize("members,main_of,named", [(["alice", "bob"], [], "bob"), (["alice"], ["llmcf"], "llmcf")])
def test_the_group_stays_while_somebody_is_left_in_it(world, members, main_of, named):
    world.install()
    world.members, world.main_of = members, main_of
    assert world.uninstall("j") == 0
    assert [c[0] for c in world.calls] == ["/usr/sbin/gpasswd"]
    assert f"Gruppe llmcf: bleibt, darin sind noch: {named}" in world.text
    assert ("nutzen auch: bob" in world.text) == (named == "bob")


def test_what_did_not_go_is_said_and_the_code_is_one(world, monkeypatch):
    world.install()
    world.failing = ("groupdel",)
    real = ui.atomic.remove_tree
    monkeypatch.setattr(ui.atomic, "remove_tree",
                        lambda path, label="": [world.root / "busy"] if Path(path) == world.root else real(path))
    assert world.uninstall("j") == 1
    assert f"Installationsordner: 1 Teil(e) in {world.root}" in world.text and "sudo groupdel llmcf" in world.text
    assert "Installationsordner: entfernt" not in world.text and "Gruppe llmcf: entfernt" not in world.text


def test_the_persons_folder_is_kept_set_aside_or_removed(world):
    folder = world.person_folder()
    assert world.uninstall("") == 0 and folder.exists()
    assert world.uninstall("s") == 0 and not folder.exists()
    (aside,) = world.home.glob("llmcf-sicherung-*")
    assert (aside / "llm-framework" / "secrets.store").read_text() == "sealed"
    folder = world.person_folder()
    assert world.uninstall("e") == 0 and not folder.exists() and aside.exists()
    assert world.calls == []


def test_a_linked_person_folder_is_not_touched(world, tmp_path):
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    (world.home / ".llm-framework").symlink_to(elsewhere)
    assert world.uninstall() == 0
    assert "ist ein Link auf" in world.text and world.asked == [] and elsewhere.exists()


def test_the_persons_search_engine_is_offered_when_the_installation_stays(world, monkeypatch):
    world.install()
    folder = world.person_folder()
    part = folder / "part"
    part.mkdir()
    install_manifest.record(folder / "install-manifest.json",
                            install_manifest.Entry("part", "own", "folder", str(part), "Teil"))
    acted = []
    real = ui.as_person
    monkeypatch.setattr(ui, "as_person", lambda person, act: acted.append(person.name) or real(person, act))
    assert world.uninstall("n", "j", "") == 0
    assert not part.exists() and world.root.exists() and acted == ["alice"]


def test_nothing_there_is_said(world):
    assert world.uninstall() == 0
    assert "nichts mehr da" in world.text and world.asked == []


def test_a_launcher_left_alone_is_still_offered(world):
    world.install()
    shutil.rmtree(world.root)
    assert world.uninstall("j") == 0
    assert "Der Ordner ist schon weg" in world.text and not world.launcher.exists()


def test_running_programs_are_named_but_not_the_service_or_the_uninstaller(world):
    world.install()

    def process(number, *words):
        (world.proc / str(number)).mkdir()
        (world.proc / str(number) / "cmdline").write_bytes(b"\0".join(w.encode() for w in words) + b"\0")
    python = f"{world.root}/.venv/bin/python"
    process(70001, python, "-m", "orchestrator.cli", "mcp", "serve", "--token", "hidden")
    process(70002, python, "-m", "orchestrator.store_service")
    process(70003, "/usr/bin/other", str(world.root) + "-else/x")
    process(os.getpid(), python)
    found = ui.running_programs([world.root], world.proc)
    assert found == [f"70001  {python} -m orchestrator.cli"]
    world.uninstall()
    assert "Diese Programme laufen noch" in world.text


def test_a_name_with_control_characters_does_not_reach_the_terminal(world):
    world.install()
    (world.root / "bad\x1b[2Jname").write_text("x")
    world.uninstall("a")
    assert "\x1b" not in world.text and "bad?[2Jname" in world.text


@pytest.fixture
def open_folder():
    """A folder another account can enter (pytest's own is root's alone)."""
    folder = Path(tempfile.mkdtemp())
    folder.chmod(MODE_755)
    yield folder
    shutil.rmtree(folder)


@pytest.mark.filterwarnings("ignore:.*fork.*:DeprecationWarning")       # pytest-xdist has threads, the uninstaller none
@pytest.mark.skipif(getattr(os, "geteuid", lambda: 1)() != 0, reason="needs root to become somebody else")
def test_what_happens_in_a_home_happens_with_the_persons_rights(open_folder):
    import pwd
    tmp_path = open_folder
    nobody = pwd.getpwnam("nobody")
    person = ui.Person("nobody", nobody.pw_uid, nobody.pw_gid, tmp_path)
    who = json.loads(ui.as_person(person, lambda: json.dumps(
        [os.getuid(), os.geteuid(), os.getgid(), 0 in os.getgroups(), os.environ["HOME"]])))
    assert who == [nobody.pw_uid, nobody.pw_uid, nobody.pw_gid, False, str(tmp_path)]
    assert os.geteuid() == 0
    kept = tmp_path / "roots"
    kept.mkdir(mode=0o700)
    (kept / "file").write_text("x")
    left = json.loads(ui.as_person(person, lambda: json.dumps([str(p) for p in ui._remove(kept)])))
    assert left and (kept / "file").exists()
    with pytest.raises(OSError, match="Permission denied"):
        ui.as_person(person, lambda: os.unlink(kept / "file") or "")


@pytest.mark.parametrize("name,kind,refused", [
    ("output/model.gguf", tarfile.REGTYPE, ""), ("output", tarfile.DIRTYPE, ""), ("output/link", tarfile.SYMTYPE, ""),
    ("/etc/shadow", tarfile.REGTYPE, "außerhalb"), ("output/../../x", tarfile.REGTYPE, "außerhalb"),
    ("output/pipe", tarfile.FIFOTYPE, "weder Datei"), ("output/disk", tarfile.BLKTYPE, "weder Datei")])
def test_every_entry_of_a_backup_is_checked_before_it_is_unpacked(name, kind, refused):
    stream = io.BytesIO()
    with tarfile.open(fileobj=stream, mode="w") as archive:
        member = tarfile.TarInfo(name)
        member.type, member.linkname = kind, "/etc/hostname" if kind == tarfile.SYMTYPE else ""
        archive.addfile(member)
    stream.seek(0)
    with tarfile.open(fileobj=stream) as archive:
        if refused:
            with pytest.raises(OSError, match=refused):
                list(ui._checked(archive))
        else:
            assert [m.name for m in ui._checked(archive)] == [name]


@pytest.fixture
def somebody(open_folder):
    """An installation with files of root's and a home of an account that is not root's."""
    import pwd
    nobody = pwd.getpwnam("nobody")
    home, root = open_folder / "home", open_folder / "opt"
    home.mkdir()
    os.chown(home, nobody.pw_uid, nobody.pw_gid)
    (root / "output" / "deep").mkdir(parents=True, mode=0o700)
    (root / "output" / "deep" / "model.gguf").write_bytes(b"m" * 300_000)   # more than a pipe holds
    (root / "output" / "deep" / "model.gguf").chmod(stat.S_IRUSR | stat.S_IWUSR)
    (root / "output" / "link").symlink_to("/etc/hostname")
    return ui.Person("nobody", nobody.pw_uid, nobody.pw_gid, home), root


@pytest.mark.filterwarnings("ignore:.*fork.*:DeprecationWarning")
@pytest.mark.skipif(getattr(os, "geteuid", lambda: 1)() != 0, reason="needs root to become somebody else")
def test_a_backup_is_read_by_root_and_written_by_the_person(somebody, monkeypatch):
    person, root = somebody

    def never(*_args, **_kw):
        raise AssertionError("root changed an owner in a home, where a folder can be swapped for a link")
    for name in ("chown", "lchown"):
        monkeypatch.setattr(os, name, never)
    backup = ui.back_up(root, ["output"], person)
    assert backup.parent == person.home and backup.stat().st_mode & 0o777 == 0o700
    copy = backup / "output" / "deep" / "model.gguf"
    assert copy.read_bytes() == b"m" * 300_000 and os.readlink(backup / "output" / "link") == "/etc/hostname"
    assert {p.lstat().st_uid for p in (backup, *backup.rglob("*"))} == {person.uid}


@pytest.mark.filterwarnings("ignore:.*fork.*:DeprecationWarning")
@pytest.mark.skipif(getattr(os, "geteuid", lambda: 1)() != 0, reason="needs root to become somebody else")
def test_a_backup_fails_when_either_side_fails(somebody):
    person, root = somebody
    with pytest.raises(OSError, match="gone"):
        ui.back_up(root, ["output", "gone"], person)
    person.home.chmod(MODE_555)
    with pytest.raises(OSError, match="Permission denied"):
        ui.back_up(root, ["output"], person)
    assert (root / "output" / "deep" / "model.gguf").exists()


def test_install_sh_and_the_module_agree_on_the_names():
    text = (REPO / "install.sh").read_text(encoding="utf-8")
    for name in ui.MADE_BY_INSTALLER:
        assert name in text, name
    configure = text[text.index("\nconfigure() {"):]
    assert 'cd "$INSTALL_DIR"\n' in configure and "exec python3 orchestrator/main.py" in configure
    assert 'WorkingDirectory=$INSTALL_DIR\n' in text
    script = (REPO / "scripts" / "uninstall.sh").read_text(encoding="utf-8")
    for line in ('OLD_INSTALL_DIR="/opt/llm-conversion-framework"', 'SHARED_GROUP="llmcf"',
                 'STORE_DATA="/var/lib/llmcf"'):
        assert line in script and line in text, line


def test_the_command_reads_the_places_it_is_given(tmp_path):
    root = tmp_path / "opt"
    (root / "orchestrator").mkdir(parents=True)
    done = subprocess.run(
        [shutil.which("python3") or "python3", "-m", "orchestrator.Core.uninstall_installation",
         "--install-dir", str(root), "--old-dir", str(tmp_path / "old"), "--launcher",
         str(tmp_path / "launcher"), "--group", "no-such-group",
         "--data-dir", str(tmp_path / "data")],
        cwd=REPO, input="j\n", capture_output=True, text=True, timeout=120)
    assert done.returncode == 0 and not root.exists(), done.stdout + done.stderr
