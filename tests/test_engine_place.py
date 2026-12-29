"""The root-owned runtime of a board with root and the engines' own account (decision rounds 164 and 165): the root
helper's actions, `llmcf-run`, the choice of the server's account and the deploy with both.

The board is a temporary folder. The two programs run in the real sh with their paths moved into that folder and
stand-ins for what needs root (useradd, su, chown, sudo); that the real sudo lets the account start exactly this program
as llmcf-engine, and that only it can stop its run, was checked by hand against real programs."""

import hashlib
import json
import os
import re
import shutil
import stat
import subprocess
import time
from pathlib import Path

import pytest

import tests.test_device_runtime as tdr
from orchestrator.remote import gate, own_account
from orchestrator.runtime.device import board_ops, engine_place, launcher, measure
from orchestrator.runtime.device.engine_place import ENGINE, ENGINE_HOME, ROOT, RUN, USERS, EnginePaths, RuntimePlace
from orchestrator.runtime.device.launcher import KEY_REL, LIMITS_REL
from orchestrator.runtime.device.remote import RemoteError, RemoteShell, older_builds, verify_on_device
from tests.file_modes import MODE_755
from tests.test_device_runtime import device_base, source  # noqa: F401 - fixtures
from tests.test_own_account import _signer

REPO = Path(__file__).resolve().parents[1]
BOARD = pytest.mark.skipif(os.name != "posix" or shutil.which("sh") is None or shutil.which("ssh-keygen") is None,
                           reason="runs the board's sh scripts and checks a signature")
TOKEN = "Abcd1234"

OWN = own_account.ACCOUNT


class EngineBoard(tdr.FakeDevice):
    """A board with root: llmcf's root helper and sudo rules are there, everything below one folder."""

    def __init__(self, base: Path, *, more_accounts: str = "", nodes=(), own: bool = False):
        super().__init__(base)
        self.own = own   # llmcf's own account signs in; the person is dietpi, whose home is another one
        caller = OWN if own else "dietpi"
        self.signer = _signer()
        r = self.fakeroot
        self.paths = EnginePaths(
            root=str(r / "lib" / "llmcf" / "llama.cpp"), engine_home=str(r / "var" / "home" / ENGINE),
            run=str(r / "libexec" / "llmcf-run"), models=str(r / "var" / "models"),
            journal=str(r / "var" / "install" / "llmcf-runtime"), passwd=str(r / "etc" / "passwd"),
            group=str(r / "etc" / "group"), dev=str(r / "dev"), signers=str(r / "etc" / "llmcf" / "signers"),
            root_uid=os.getuid())
        for folder in ("libexec", "etc/llmcf", "dev/dri", "var"):
            (r / folder).mkdir(parents=True, exist_ok=True)
        for node in nodes:
            (r / "dev" / node).touch()
        self.person_home = r / "home" / "dietpi" if own else self.home
        self.person_home.mkdir(parents=True, exist_ok=True)
        self.person = r / "etc" / "llmcf" / "person"
        self.person.write_text("dietpi\n")
        Path(self.paths.passwd).write_text(f"dietpi:x:1000:1000::{self.person_home}:/bin/sh\n{more_accounts}"
                                           + (f"{OWN}:x:989:989:own:{self.home}:/bin/sh\n" if own else ""))
        Path(self.paths.group).write_text("")
        Path(self.paths.signers).write_text(self.signer.allowed_signers + "\n")
        self.members = r / "members"
        self.members.touch()
        self.unit = r / "etc" / "systemd" / "system" / launcher.UNIT_NAME
        self.helper = r / "libexec" / "llmcf-root"
        text = board_ops.render_root_helper(unit_path=str(self.unit), passwd=self.paths.passwd, place=self.paths,
                                            person_file=str(self.person))
        self.helper.write_text(self._stubbed(text))
        self.helper.chmod(MODE_755)
        install = shutil.which("install")
        for name, body in {
            "sudo": f'echo "$*" >> "{self.log}/sudo.log"; as=root; while :; do case $1 in -n) shift ;; '
                    f'-u) as=$2; shift 2 ;; *) break ;; esac; done; [ "$1" != true ] || exit 0; '
                    f'SUDO_USER={caller} FAKE_AS=$as exec "$@"',
            "id": f'case $* in -un) echo "${{FAKE_AS:-{caller}}}" ;; -u) echo 1000 ;; '
                  f'-nG*) sed -n "s/^$2 //p" "{self.members}" ;; *) exit 0 ;; esac',
            "usermod": f'echo "$4 $3" >> "{self.members}"',
            "groupadd": f'echo "$2:x:990:" >> "{self.paths.group}"',
            "useradd": 'while [ $# -gt 1 ]; do case $1 in --home-dir) h=$2; shift 2 ;; --comment) c=$2; shift 2 ;; '
                       f'--shell) shift 2 ;; *) shift ;; esac; done; '
                       f'echo "$1:x:991:991:$c:$h:/bin/false" >> "{self.paths.passwd}"',
            "install": 'a=; while [ $# -gt 0 ]; do case $1 in -o|-g) shift 2 ;; *) a="$a $1"; shift ;; esac; done; '
                       f'exec {install} $a',
            "chown": "exit 0", "systemctl": f'echo "systemctl $*" >> "{self.log}/sudo.log"',
            "su": 'exec sh -c "$5"',   # su NAME -s /bin/sh -c TEXT
            # the groups of the board's nodes, as the test gives them
            "ls": f'for p; do :; done; case $p in {self.paths.dev}/*) n=${{p##*/}}; '
                  'case $n in renderD*) g=render ;; card*) g=video ;; *) g=sudo ;; esac; '
                  'echo "crw-rw---- 1 root $g 226, 128 $p" ;; '
                  f'*) exec {shutil.which("ls")} "$@" ;; esac',
        }.items():
            (self.stubs / name).write_text("#!/bin/sh\n" + body + "\n")
            (self.stubs / name).chmod(MODE_755)

    def _stubbed(self, text: str) -> str:
        """The program with the stand-ins first in its own PATH."""
        return re.sub(r"^PATH=", f"PATH={self.stubs}:", text, flags=re.M)

    def answer(self, command, stdin):
        p = self.paths
        for real, moved in ((ROOT, p.root), (ENGINE_HOME, p.engine_home), (RUN, p.run),
                            (board_ops.ROOT_HELPER, str(self.helper))):
            command = command.replace(real, moved)
        return super().answer(command, stdin)

    def op(self, verb, *args, stdin=None):
        return RemoteShell(self).run(gate.script(verb, *args), stdin=stdin)

    def deploy(self, build, packaged, settings, **kw):
        def check(home, folder):
            board = folder.startswith(ROOT)
            return verify_on_device(RemoteShell(self), home=home, folder=folder, plan_verify=build.plan["verify"],
                                    pin_build=tdr.PIN.build_number, pin_commit=tdr.PIN.commit, port=8080,
                                    place=RuntimePlace(home, board, board and settings.engine_runs, self.own),
                                    served_model=settings.model_on_device(str(self.person_home)), **kw)
        return tdr.deploy(self, build, packaged, settings=settings, check=check, signer=self.signer)

    def upload(self, packaged, *, sign=True, extra=b""):
        folder = self.op("staging-create", str(self.root)).out.strip()
        Path(folder, "runtime.tar.gz").write_bytes(Path(packaged.path).read_bytes() + extra)
        if sign:
            Path(folder, "runtime.tar.gz.sig").write_text(self.signer.sign_file(Path(packaged.path)))
        return folder


@pytest.fixture
def board(device_base):  # noqa: F811 - the fixture
    return EngineBoard(device_base)


@pytest.fixture
def runtime(tmp_path, source):  # noqa: F811 - the fixture
    return tdr.packaged_build(tmp_path, source)


SYSTEMD = tdr.DeploySettings(install="systemd", ssh_user="dietpi", sudo_confirmed_at=tdr.CONFIRMED)


def test_the_account_is_the_one_llmcf_install_makes():
    sys_rs = (REPO / "rust" / "llmcf-install" / "src" / "sys.rs").read_text(encoding="utf-8")
    value = dict(re.findall(r'const (USER_COMMENT|HOME_BASE|STATE_BASE): &str = "([^"]+)"', sys_rs))
    assert value["USER_COMMENT"] == engine_place.ENGINE_COMMENT
    assert f"{value['HOME_BASE']}/{ENGINE}" == ENGINE_HOME
    assert engine_place.JOURNAL.rsplit("/", 1)[0] == value["STATE_BASE"]


def test_the_record_keeps_the_place_and_an_older_one_means_the_home():
    for place in (RuntimePlace("/home/a", True, True), RuntimePlace("/home/a", True), RuntimePlace("/home/a")):
        assert RuntimePlace.of_record("/home/a", place.facts()) == place
    assert RuntimePlace.of_record("/home/a", {}) == RuntimePlace("/home/a")
    assert RuntimePlace("/home/a", True, True).key == f"{ENGINE_HOME}/{KEY_REL}"
    assert RuntimePlace("/home/a", True).key == f"/home/a/{KEY_REL}"


@BOARD
class TestTheRootHelper:

    def test_the_account_its_group_and_its_program_are_set_up_once(self, board):
        for expected in ("person=added", "person=member"):
            res = board.op("engine-setup", "no")
            assert res.status == 0 and "engine=ready" in res.out and expected in res.out
        assert Path(board.paths.passwd).read_text().count(f"\n{ENGINE}:") == 1
        assert Path(board.paths.journal, "journal").read_text() == f"1\tuser-used\t{ENGINE}\n"
        assert os.access(board.paths.run, os.X_OK)
        conf = Path(board.paths.engine_home, KEY_REL).parent
        assert stat.S_IMODE(conf.stat().st_mode) == 0o2750
        assert sorted(board.members.read_text().splitlines()) == sorted([f"{ENGINE} {USERS}", f"dietpi {USERS}"])

    def test_the_devices_groups_go_to_the_person_only_after_their_yes(self, device_base):  # noqa: F811
        board = EngineBoard(device_base, nodes=("dri/renderD128", "dri/card0", "mali0"))
        out = board.op("engine-setup", "no").out
        assert "person-devices=missing" in out and "devices=render,video" in out
        assert "dietpi render" not in board.members.read_text()
        assert "person-devices=added" in board.op("engine-setup", "yes").out
        members = board.members.read_text()
        assert "dietpi render" in members and "dietpi video" in members
        assert "sudo" not in members, "a group that gives more rights is never joined"

    def test_an_account_of_that_name_the_framework_did_not_make_is_left_alone(self, device_base, runtime):  # noqa: F811
        board = EngineBoard(device_base, more_accounts=f"{ENGINE}:x:1001:1001:Somebody:/home/x:/bin/sh\n")
        assert board.op("engine-setup", "yes").out.strip() == "engine=unavailable reason=foreign"
        with pytest.raises(RemoteError, match="did not make.*Nothing of the runtime was changed"):
            board.deploy(*runtime, SYSTEMD.changed(model="m.gguf"))
        assert not Path(board.paths.root).exists() and not board.root.exists()

    def test_only_a_signed_unchanged_tarball_is_installed(self, board, runtime):
        build, packaged = runtime
        id16 = build.build_id[:16]
        board.op("engine-setup", "no")
        damaged = board.upload(packaged, extra=b"x")
        changed = hashlib.sha256(Path(damaged, "runtime.tar.gz").read_bytes()).hexdigest()
        for folder, sha, why in ((board.upload(packaged, sign=False), packaged.sha256, "signature is not on the board"),
                                 (damaged, packaged.sha256, "arrived damaged"), (damaged, changed, "not signed")):
            res = board.op("engine-install", folder, sha, id16)
            assert res.status == 3 and why in res.err
            assert not Path(board.paths.root, id16).exists()
        assert not list(Path(board.paths.root).parent.glob(".new.*")), "root's own copy is gone after a refusal"
        good = board.upload(packaged)
        assert board.op("engine-install", good, packaged.sha256, id16).out == "current=\n"
        assert "existed=1" in board.op("engine-install", good, packaged.sha256, id16).out
        for path in Path(board.paths.root, id16).rglob("*"):
            mode = stat.S_IMODE(path.stat().st_mode)
            assert mode & 0o044 == 0o044 and not mode & 0o022, "every account reads it, none but root writes it"

    def test_the_active_build_is_never_removed(self, board, runtime):
        build, packaged = runtime
        id16 = build.build_id[:16]
        board.op("engine-setup", "no")
        board.op("engine-install", board.upload(packaged), packaged.sha256, id16)
        assert [(b.build_id16, b.in_use) for b in older_builds(RemoteShell(board), ROOT)] == [(id16, False)]
        assert board.op("engine-activate", id16).status == 0
        assert board.op("runtime-current").out.strip() == id16
        assert older_builds(RemoteShell(board), ROOT) == []
        assert board.op("engine-remove", id16).out.strip() == "active"
        assert board.op("engine-remove", "0" * 16).out.strip() == "gone"
        assert board.op("engine-activate", "0" * 16).status == 126

    def test_wrong_arguments_are_refused(self, board):
        for args in (["engine-setup"], ["engine-setup", "maybe"], ["runtime-install", "/etc", "0" * 64, "0" * 16],
                     ["runtime-remove", "../x"], ["runtime-list", "x"], ["person-check", "0" * 16, "a/b"]):
            res = subprocess.run([str(board.helper), *args], env={"SUDO_USER": "dietpi", "PATH": "/usr/bin:/bin"},
                                 capture_output=True, text=True, timeout=30)
            assert res.returncode == 126 and "refused" in res.stderr, args


@BOARD
class TestLlmcfRun:

    @pytest.fixture
    def ready(self, board, runtime):
        """The board with an installed build and a model; `run(...)` starts llmcf-run as sudo would."""
        build, packaged = runtime
        id16 = build.build_id[:16]
        board.op("engine-setup", "no")
        board.op("engine-install", board.upload(packaged), packaged.sha256, id16)
        board.op("engine-activate", id16)
        model = Path(board.paths.models, "m.gguf")
        model.write_text("GGUF")

        def run(*args, who=ENGINE, wait=True):
            env = {"FAKE_AS": who, "PATH": "/usr/bin:/bin", "LLAMA_ARG_TOOLS": "all"}
            proc = subprocess.Popen([board.paths.run, *map(str, args)], env=env, stdout=subprocess.PIPE,
                                    stderr=subprocess.PIPE, stdin=subprocess.DEVNULL, text=True)
            if not wait:
                return proc
            out, err = proc.communicate(timeout=60)
            return subprocess.CompletedProcess(args, proc.returncode, out, err)
        program = Path(board.paths.root, id16, "bin")
        return board, run, model, program

    def test_it_runs_as_the_engines_account_only_and_knows_no_other_action(self, ready):
        _board, run, model, _program = ready
        assert "as llmcf-engine only" in run("version", "current", "llama-server", who="root").stderr
        for args in ((), ("sh", "-c", "id"), ("version", "../x", "llama-server"), ("version", "current", "sh"),
                     ("bench", "../../aaaa", "current", model, 0, 5), ("bench", TOKEN, "current", model, "1;id", 5),
                     ("measure", TOKEN, "current", model, 65431, "f64", 512), ("can-read", "../x"), ("stop", "x")):
            res = run(*args)
            assert res.returncode == 126 and "refused" in res.stderr, args

    def test_the_key_and_the_limits_are_readable_by_their_group(self, ready):
        board, run, _model, _program = ready
        assert run("keygen", "current").returncode == 0
        limits = measure.BoardLimits(True, "", 4096, 3000, 500, 2500, ctx=2048)
        assert measure.write_board_limits(RemoteShell(board), str(board.home), limits, engine=True)
        assert re.fullmatch(r"[0-9a-f]{64}\n", Path(board.paths.engine_home, KEY_REL).read_text())
        file = Path(board.paths.engine_home, LIMITS_REL)
        assert "ctx=2048\n" in file.read_text() and stat.S_IMODE(file.stat().st_mode) == 0o640
        assert not (board.home / LIMITS_REL).exists()

    def test_a_benchmark_leaves_nothing_and_ends_at_its_time_limit(self, ready):
        board, run, model, program = ready
        res = run("bench", TOKEN, "current", model, 0, 30)
        assert res.returncode == 0 and json.loads(res.stdout)[0]["n_prompt"] == 64
        runs = Path(board.paths.engine_home, engine_place.RUNS_REL)
        assert not list(runs.iterdir())
        (program / "llama-bench").write_text("#!/bin/sh\nexec sleep 40\n")
        began = time.monotonic()
        assert run("bench", TOKEN, "current", model, 0, 1).returncode != 0
        assert time.monotonic() - began < 20 and not list(runs.iterdir())

    def test_stop_ends_exactly_its_own_run(self, ready):
        board, run, model, program = ready
        (program / "llama-bench").write_text("#!/bin/sh\necho begun\nexec sleep 40\n")
        proc = run("bench", TOKEN, "current", model, 2, 60, wait=False)
        assert proc.stdout.readline() == "begun\n"
        assert run("stop", "Other123").returncode == 0 and proc.poll() is None
        assert run("bench", TOKEN, "current", model, 2, 60).returncode == 3, "a run's name is used once"
        assert run("stop", TOKEN).returncode == 0
        proc.communicate(timeout=20)
        assert proc.returncode != 0
        assert not list(Path(board.paths.engine_home, engine_place.RUNS_REL).iterdir())


@BOARD
class TestTheDeploy:

    def test_the_engines_account_runs_the_server_and_the_person_can_use_everything(self, board, runtime):
        build, packaged = runtime
        board.op("engine-setup", "no")
        # paths the framework names for real boards; here they lie in the temporary folder
        model = Path(board.paths.models, "m.gguf")
        model.write_text("GGUF")
        result = board.deploy(build, packaged, SYSTEMD.changed(model=str(model)), bench_model=str(model),
                              bench_allowed=True)
        assert result.activated and result.unit_started and result.root == ROOT
        assert result.place == RuntimePlace(str(board.home), True, True)
        checks = {c.name: c for c in result.report.checks}
        assert checks["person"].ok and "key can be read" in checks["person"].detail
        assert "model can be read" in checks["person"].detail and checks["smoke"].ok
        unit = board.unit.read_text()
        assert f"User={ENGINE}\n" in unit
        assert f"{board.paths.root}/current/{launcher.START_SCRIPT} serve {model}" in unit
        assert not list(board.root.glob("*")), "nothing of the runtime stays in the person's home"
        engine_calls = [c for c in board.sudo_calls() if RUN.rsplit("/", 1)[1] in c]
        assert engine_calls and all(c.startswith(f"-n -u {ENGINE} ") for c in engine_calls)

    def test_the_person_as_the_servers_account(self, board, runtime):
        model = board.home / "m.gguf"
        model.write_text("GGUF")
        result = board.deploy(*runtime, SYSTEMD.changed(model="m.gguf", server_account="person"))
        assert result.activated and result.place == RuntimePlace(str(board.home), True, False)
        unit = board.unit.read_text()
        assert "User=dietpi\n" in unit and f"{board.paths.root}/current/" in unit and str(model) in unit
        assert (board.home / KEY_REL).is_file() and not Path(board.paths.engine_home, KEY_REL).exists()

    def test_a_model_the_engines_account_cannot_read_stops_the_deploy_before_the_upload(self, board, runtime):
        model = board.home / "m.gguf"
        model.write_text("GGUF")
        real = board.answer
        board.answer = lambda command, stdin: (0, b"readable=no\n", b"") if " can-read " in command else \
            real(command, stdin)
        with pytest.raises(RemoteError, match="cannot read the model.*/var/lib/llmcf/models"):
            board.deploy(*runtime, SYSTEMD.changed(model=str(model)))
        assert not board.root.exists() and not list(Path(board.paths.root).iterdir())

    @pytest.mark.parametrize("answer, why", [
        (b"person-check programs=no key=yes model=yes\n", "programs do not start"),
        (b"person-check programs=yes key=no model=yes\n", "key cannot be read"),
        (b"person-check programs=yes key=yes model=no\n", "the model .* cannot be read")])
    def test_what_the_person_cannot_use_fails_the_deploy(self, board, runtime, answer, why):
        model = Path(board.paths.models, "m.gguf")
        real = board.answer
        board.answer = lambda command, stdin: (0, answer, b"") if " person-check " in command else real(command, stdin)
        result = board.deploy(*runtime, SYSTEMD.changed(model=str(model)))
        check = next(c for c in result.report.checks if c.name == "person")
        assert not result.activated and check.ok is False and re.search(why, check.detail)
        assert not board.unit.exists() and not list(Path(board.paths.root).iterdir())


@BOARD
def test_the_key_of_the_engines_home_has_its_groups_mode(tmp_path):
    """The start script makes the key: 0640 below the engines' home (root set its folder up), 0600 in any other."""
    for engine, mode in ((True, 0o640), (False, 0o600)):
        home = tmp_path / ("engine" if engine else "person")
        script = tdr.install_folder(home) / launcher.START_SCRIPT
        if engine:
            script.write_text(launcher.render_start_script().replace(ENGINE_HOME, str(home)))
        subprocess.run(["sh", str(script), "keygen"], env={"HOME": str(home), "PATH": "/usr/bin:/bin"}, check=True,
                       capture_output=True, timeout=30)
        assert stat.S_IMODE((home / KEY_REL).stat().st_mode) == mode


@BOARD
def test_with_llmcf_deploy_the_rights_go_to_the_person_of_the_pairing(device_base):  # noqa: F811
    board = EngineBoard(device_base, own=True, nodes=("dri/renderD128",))
    assert "person=added" in board.op("engine-setup", "yes").out
    members = board.members.read_text()
    assert f"dietpi {USERS}" in members and "dietpi render" in members and OWN not in members
    # a board that does not say whose it is changes nothing and says so
    for bad in ("", "root\n", OWN + "\n", "nobody-here\n", "a b\n"):
        board.person.write_text(bad)
        res = board.op("engine-setup", "no")
        assert res.status != 0 and "pair it again" in res.err, bad


@BOARD
@pytest.mark.parametrize("server", ["engine", "person"])
def test_a_deploy_of_llmcf_deploy_never_runs_an_engine_itself(device_base, runtime, server):  # noqa: F811
    board = EngineBoard(device_base, own=True)
    board.op("engine-setup", "no")
    model = Path(board.paths.models, "m.gguf") if server == "engine" else board.person_home / "m.gguf"
    model.write_text("GGUF")
    settings = SYSTEMD.changed(ssh_user=OWN, server_account=server, model=str(model))
    result = board.deploy(*runtime, settings)
    assert result.activated and result.unit_started and result.root == ROOT
    assert result.place == RuntimePlace(str(board.home), True, server == "engine", True)
    assert RuntimePlace.of_record(str(board.home), result.place.facts()) == result.place
    unit = board.unit.read_text()
    assert f"User={ENGINE if server == 'engine' else 'dietpi'}\n" in unit and OWN not in unit
    calls = [c for c in board.sudo_calls() if "llmcf-run" in c]
    assert calls and all(c.startswith(f"-n -u {ENGINE} ") for c in calls)
    assert next(c for c in result.report.checks if c.name == "person").ok


def test_the_engines_group_reads_both_files_from_one_folder():
    assert LIMITS_REL.startswith(KEY_REL.rsplit("/", 1)[0] + "/"), "the group reads both from one folder"
