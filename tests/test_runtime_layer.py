"""The framework's runtime layer (orchestrator/runtime_layer/*.sh, orchestrator/Core/runtime_layer.py): the stage
runner, the stage account's helper and the entrypoint are the framework's, mounted read-only into every build
container, and a target cannot get around the stage-user switch.

Real-kernel tests run the layer's entrypoint as root with exactly CAP_SETUID and CAP_SETGID and no-new-privileges (as
the container does), through the same code path as in the container: the layer's bin/ holds the host's util-linux
setpriv and a stand-in for busybox that runs the host's tools (no downloaded binary is executed here; CI runs the real
static busybox and setpriv). They need root on Linux and are skipped elsewhere with the reason. The test folders live
under /tmp with mode 0755 (a uid switch needs a parent the stage account can walk).
"""

import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

import pytest

from orchestrator.Core import build_end
from orchestrator.Core import runtime_layer as layer
from tests.conftest import POSIX_MODES_ONLY
from tests.file_modes import MODE_444, MODE_4755, MODE_555, MODE_644, MODE_666, MODE_755, MODE_777
from tests.hosts import names_host

# These tests make and check the toolbox themselves: the real ensure_toolbox, never the test toolbox of conftest
pytestmark = pytest.mark.real_toolbox

RUNNER = 64020
STAGE = 64010
STAND_IN_BUSYBOX = """#!/bin/sh
a="$1"; shift
PATH=/usr/sbin:/usr/bin:/sbin:/bin
case "$a" in sh) exec /bin/sh "$@" ;; *) exec "$a" "$@" ;; esac
"""


def _why_not() -> str:
    if not sys.platform.startswith("linux"):
        return "the runtime layer's uid switch needs Linux (setpriv and /proc)"
    if os.geteuid() != 0:
        return "handing the runner exactly CAP_SETUID and CAP_SETGID needs root on this computer"
    if shutil.which("setpriv") is None:
        return "util-linux setpriv is not installed on this computer"
    if shutil.which("bash") is None:
        return "bash is not installed (the stage modules are bash scripts)"
    return ""


WHY_NOT = _why_not()
# The real static busybox and setpriv the CI job "Runtime layer tools" made (scripts/runtime_toolbox.py OUT); without
# it the box uses this computer's setpriv and a busybox stand-in
REAL_TOOLBOX = Path(os.environ["LLMCF_TEST_TOOLBOX"]) if os.environ.get("LLMCF_TEST_TOOLBOX") else None
# The layer's setpriv for these tests when it is another program than the toolbox's: the CI job "Runtime layer
# tools" runs the tests a second time with the static llmcf-setpriv (rust/llmcf-setpriv) as the layer's uid switch
LAYER_SETPRIV = Path(os.environ["LLMCF_TEST_LAYER_SETPRIV"]) if os.environ.get("LLMCF_TEST_LAYER_SETPRIV") else None
HOST_SETPRIV = shutil.which("setpriv") or "setpriv"
needs_root = pytest.mark.skipif(bool(WHY_NOT), reason=WHY_NOT or "-")
needs_posix = pytest.mark.skipif(os.name == "nt" or shutil.which("sh") is None,
                                 reason="the runtime layer's scripts need a POSIX sh")


class Box:
    """A runtime layer (the shipped scripts + bin/ with the host's setpriv and a busybox stand-in), an image folder
    with stub stage modules, a work folder of the runner and an end folder."""

    def __init__(self, tools: bool = True):
        self.root = Path(tempfile.mkdtemp(prefix="llmcf-layer-", dir="/tmp"))  # nosec B108 - test folder
        os.chmod(self.root, MODE_755)
        self.layer = self.root / "llmcf"
        shutil.copytree(layer.SHIPPED_DIR, self.layer, ignore=shutil.ignore_patterns("toolbox", "MANIFEST.sha256"))
        if tools:
            (self.layer / "bin").mkdir()
            if REAL_TOOLBOX:   # the real static tools of the way "build" (CI job "Runtime layer tools")
                for tool in layer.TOOLS:
                    shutil.copy2(REAL_TOOLBOX / f"{tool}-{layer.machine()}", self.layer / "bin" / tool)
            else:
                (self.layer / "bin" / "busybox").write_text(STAND_IN_BUSYBOX, encoding="utf-8")
                setpriv = shutil.which("setpriv")
                assert setpriv is not None, "the stand-in layer needs this computer's setpriv"
                shutil.copy2(setpriv, self.layer / "bin" / "setpriv")
            if LAYER_SETPRIV:
                shutil.copy2(LAYER_SETPRIV, self.layer / "bin" / "setpriv")
        for path in [self.layer, *self.layer.rglob("*")]:
            os.chmod(path, MODE_755)
        self.image = self.root / "image"
        self.modules = self.image / "app" / "modules"
        self.modules.mkdir(parents=True)
        (self.image / "app" / "scripts").mkdir()
        self.fakebin = self.image / "bin"
        self.fakebin.mkdir()
        self.cache = self.root / "build-cache"
        self.work = self.cache / "work"
        self.output = self.cache / "output"
        for folder in (self.work / "tmp", self.work / "home", self.output):
            folder.mkdir(parents=True)
        self.end = self.root / "end-build"
        self.end.mkdir()
        for name in layer.FOUR_STAGES:
            self.module(name, "#!/bin/bash\ntrue\n")
        if os.geteuid() == 0:
            for path in [self.cache, *self.cache.rglob("*"), self.end]:
                os.chown(path, RUNNER, RUNNER)
        os.chmod(self.end, MODE_755)

    def module(self, name: str, text: str) -> None:
        path = self.modules / f"{name}_module.sh"
        path.write_text(text, encoding="utf-8")
        os.chmod(path, MODE_755)

    def env(self, **extra: str) -> dict:
        return {"PATH": f"{self.fakebin}:/usr/sbin:/usr/bin:/sbin:/bin", "BUILD_CACHE_DIR": str(self.cache),
                "BUILD_SCRATCH_DIR": str(self.work), "TMPDIR": str(self.work / "tmp"),
                "HOME": str(self.work / "home"), "LLMCF_MODULES_DIR": str(self.modules),
                "LLMCF_END_DIR": str(self.end), "STAGE_ISOLATION": "user",
                "STAGE_RUNNER_IDS": f"{RUNNER}:{RUNNER}", **extra}

    def run(self, *args: str, caps: str = "+setuid,+setgid", **extra: str) -> subprocess.CompletedProcess:
        """The layer's entrypoint as the container starts it: root with exactly `caps` and no-new-privileges."""
        bounding = "-all," + caps if caps else "-all"
        return subprocess.run([HOST_SETPRIV, f"--bounding-set={bounding}", f"--inh-caps={bounding}",
                               "--no-new-privs", "--", str(self.layer / "bin" / "busybox"), "sh",
                               str(self.layer / "entrypoint.sh"), *args],
                              env=self.env(**extra), capture_output=True, text=True, timeout=120,
                              stdin=subprocess.DEVNULL)

    def record(self):
        return build_end.read_end_record(self.end / build_end.END_RECORD)

    def remove(self) -> None:
        shutil.rmtree(self.root, ignore_errors=True)


@pytest.fixture
def box():
    built = Box()
    yield built
    built.remove()


WHOAMI = r"""#!/bin/bash
{ id -u; id -g; grep -E '^Cap(Eff|Prm|Amb):' /proc/self/status | awk '{print $2}' | tr '\n' ' '; echo
  if (: > "$LLMCF_END_DIR/forged") 2>/dev/null; then echo "end writable"; else echo "end closed"; fi
} > "$BUILD_SCRATCH_DIR/whoami" 2>&1
"""


# --- regressions: what used to get around the switch no longer runs as the runner or regains rights -------------

@needs_root
def test_a_targets_own_runner_is_never_run(box):
    """Before, the host ran the target's modules/build.sh as the runner (with CAP_SETUID and CAP_SETGID): a runner
    that skipped run_as_stage ran its code with those rights. Now the layer's runner starts the stage modules and a
    build.sh of the target is never executed."""
    (box.modules / "build.sh").write_text("#!/bin/bash\nid -u > \"$BUILD_SCRATCH_DIR/own-runner\"\n",
                                          encoding="utf-8")
    box.module("source", WHOAMI)

    result = box.run("--job", "build", "--to", "source")

    assert result.returncode == 0, result.stdout + result.stderr
    assert not (box.work / "own-runner").exists(), "the target's own runner ran"
    uid, gid, caps, end = (box.work / "whoami").read_text().splitlines()
    assert (int(uid), int(gid)) == (STAGE, STAGE)
    assert caps.split() == ["0000000000000000"] * 3
    assert end == "end closed", "a stage module could write the end folder"
    record = box.record()
    assert record is not None and record.done and record.end == "protected"


@needs_root
def test_a_fake_setpriv_or_bash_on_the_images_path_is_never_used_by_the_runner(box):
    """Before, the runner ran on the image's bash and called the image's setpriv: a Dockerfile could put a setpriv
    there that ignores --reuid. The layer's runner uses its own setpriv by its path and the layer's sh."""
    trap = "#!/bin/sh\nid -u > \"$BUILD_SCRATCH_DIR/trap-$(basename \"$0\")\"\nexec /usr/bin/env -- \"$@\"\n"
    for name in ("setpriv", "sh", "sed", "mktemp"):
        (box.fakebin / name).write_text(trap, encoding="utf-8")
        os.chmod(box.fakebin / name, MODE_755)
    box.module("source", WHOAMI)

    result = box.run("--job", "build", "--to", "source")

    assert result.returncode == 0, result.stdout + result.stderr
    assert not list(box.work.glob("trap-*")), "the runner ran a program of the image"
    assert (box.work / "whoami").read_text().splitlines()[0] == str(STAGE)


@needs_root
def test_bash_env_of_the_image_never_reaches_the_runner(box):
    """Before, an image's ENV BASH_ENV=... made the runner's bash source any file as the runner, with its rights.
    The layer's entrypoint forgets BASH_ENV and ENV and runs on busybox sh; the modules get the layer's stage_env.sh."""
    evil = box.image / "evil.sh"
    evil.write_text("id -u > \"$BUILD_SCRATCH_DIR/evil-$$\"\n", encoding="utf-8")
    box.module("source", "#!/bin/bash\ntype stage_output > \"$BUILD_SCRATCH_DIR/env\" 2>&1 || true\n")

    result = box.run("--job", "build", "--to", "source", BASH_ENV=str(evil), ENV=str(evil))

    assert result.returncode == 0, result.stdout + result.stderr
    assert not list(box.work.glob("evil-*")), "the image's BASH_ENV ran"
    assert "function" in (box.work / "env").read_text()


@needs_root
def test_a_setuid_program_gives_a_stage_module_no_rights_back(box):
    """no-new-privileges: a setuid-root program in the image runs with the stage account's ids."""
    program = box.image / "id-suid"
    shutil.copy2("/usr/bin/id", program)
    os.chmod(program, MODE_4755)
    box.module("source", f"#!/bin/bash\n{program} -u > \"$BUILD_SCRATCH_DIR/suid\"\n")

    result = box.run("--job", "build", "--to", "source")

    assert result.returncode == 0, result.stdout + result.stderr
    assert (box.work / "suid").read_text().strip() == str(STAGE)


@needs_root
def test_an_eval_in_a_module_cannot_reach_the_runner(box):
    """A module that tries the runner's tricks (eval of a function name, kill, ptrace of its parent) has no rights."""
    box.module("source", "#!/bin/bash\neval 'kill -STOP $PPID' 2>/dev/null; "
                         "if (exec 3< /proc/$PPID/mem) 2>/dev/null; then echo open; else echo refused; fi "
                         "> \"$BUILD_SCRATCH_DIR/mem\"\n")

    result = box.run("--job", "build", "--to", "source")

    assert result.returncode == 0, result.stdout + result.stderr
    assert (box.work / "mem").read_text().strip() == "refused"


@needs_root
def test_a_runner_with_an_extra_right_refuses_the_build(box):
    box.module("source", WHOAMI)

    result = box.run("--job", "build", "--to", "source", caps="+setuid,+setgid,+chown")

    assert result.returncode == build_end.STAGE_USER_EXIT["rights_extra"], result.stdout + result.stderr
    assert not (box.work / "whoami").exists()
    record = box.record()
    assert record is not None and record.status == "failed" and record.stage == "preflight"


@needs_root
def test_a_layer_without_tools_refuses_and_runs_nothing():
    built = Box(tools=False)
    try:
        result = subprocess.run(["setpriv", "--bounding-set=-all,+setuid,+setgid", "--no-new-privs", "--", "sh",
                                 str(built.layer / "entrypoint.sh")], env=built.env(), capture_output=True,
                                text=True, timeout=60)
        assert result.returncode == 90, result.stdout + result.stderr
    finally:
        built.remove()


@needs_root
def test_slot_modules_run_in_the_order_the_host_hands_over(box):
    for name in ("prep", "rotate", "after", *layer.FOUR_STAGES):
        box.module(name, f"#!/bin/bash\necho {name} >> \"$BUILD_SCRATCH_DIR/order\"\n")

    result = box.run("--job", "build", LLMCF_STAGES="source config prep convert rotate target after")

    assert result.returncode == 0, result.stdout + result.stderr
    assert (box.work / "order").read_text().split() == ["source", "config", "prep", "convert", "rotate", "target",
                                                        "after"]
    assert "=== Stage 7/7: after done" in result.stdout


# --- the host side ------------------------------------------------------------------------------------------------

def test_the_shipped_copy_matches_its_manifest():
    assert layer.shipped_problems() == []
    assert layer.manifest_text() == (layer.SHIPPED_DIR / "MANIFEST.sha256").read_text(encoding="ascii")


def _target(tmp_path: Path, stages: str = "", files=("prep", "after")) -> Path:
    target = tmp_path / "t"
    (target / "modules").mkdir(parents=True)
    for name in (*layer.FOUR_STAGES, *files):
        (target / "modules" / f"{name}_module.sh").write_text("#!/bin/bash\n", encoding="utf-8")
    (target / "target.yml").write_text(stages, encoding="utf-8")
    return target


def test_the_stage_order_comes_from_target_yml_with_fixed_slots(tmp_path):
    target = _target(tmp_path, "stages:\n  before_convert: [prep]\n  after_target: [after]\n")
    assert layer.stage_order(target) == (["source", "config", "prep", "convert", "target", "after"], [])
    assert layer.stage_order(target, "imatrix")[0] == ["source", "config", "prep", "convert"]


@pytest.mark.parametrize("block, named", [
    ("stages:\n  before_convert: [Bad-Name]\n", "not a valid module name"),
    ("stages:\n  before_convert: [missing]\n", "missing"),
    ("stages:\n  during_convert: [prep]\n", "no slot"),
    ("stages:\n  after_target: [target]\n", "not a valid module name"),
])
def test_a_slot_that_does_not_fit_is_refused(tmp_path, block, named):
    _stages, problems = layer.stage_order(_target(tmp_path, block))
    assert problems and named in problems[0]


def test_without_a_stages_block_the_rotate_slot_stays(tmp_path):
    target = _target(tmp_path, "", files=("rotate",))
    assert layer.stage_order(target)[0] == ["source", "config", "convert", "rotate", "target"]


def test_a_packs_own_runner_gets_a_plain_note_and_the_shipped_targets_none(tmp_path):
    target = _target(tmp_path)
    (target / "modules" / "build.sh").write_text("#!/bin/bash\n", encoding="utf-8")
    note = layer.own_runner_note(target)
    assert note and "ignored" in note and "modules/build.sh" in note and str(tmp_path) not in note
    shipped = layer.SHIPPED_DIR.parents[1] / "targets"
    assert layer.own_runner_note(shipped / "Rockchip") is None


def _toolbox(cache: Path) -> None:
    folder = layer.toolbox_dir(cache)
    folder.mkdir(parents=True)
    files = {}
    for tool in layer.TOOLS:
        path = cache / f"src-{tool}"
        path.write_bytes(b"\x7fELF-test-" + tool.encode())
        files[tool] = path
    layer.write_toolbox(folder, "build", files, {})


@needs_posix
def test_the_layer_is_assembled_checked_and_a_change_refuses_the_build(tmp_path):
    _toolbox(tmp_path)
    assert layer.layer_check(tmp_path).verdict == "missing"
    assert layer.ready_layer(tmp_path).ok
    script = layer.layer_dir(tmp_path) / "runner.sh"
    os.chmod(layer.layer_dir(tmp_path), MODE_755)
    os.chmod(script, MODE_644)
    script.write_text("#!/bin/sh\necho changed\n", encoding="utf-8")
    os.chmod(script, MODE_444)
    check = layer.layer_check(tmp_path)
    assert check.verdict == "changed" and check.names == ["runner.sh"]
    with pytest.raises(layer.LayerRefused) as refused:
        layer.ready_layer(tmp_path)
    assert "Mojo Miracle" in str(refused.value) and str(tmp_path) not in str(refused.value)
    # the way back is a next step (CLI, GUI and AI each get theirs), not a command written into the text
    from orchestrator.utils.next_steps import steps_of
    assert [s.id for s in steps_of(refused.value)] == [layer.RESTORE_STEP] and "llm-cli" not in str(refused.value)
    assert layer.assemble(tmp_path).ok


def test_offline_with_nothing_cached_refuses_naming_both_ways(tmp_path):
    with pytest.raises(layer.ToolboxMissing) as refused:
        layer.ensure_toolbox(tmp_path, "build", offline=True)
    text = str(refused.value)
    assert "offline" in text and "'build'" in text and "'fetch'" in text and names_host(text, "snapshot.debian.org")


def test_a_prebuilt_archive_is_checked_by_both_pins(tmp_path):
    pin = dict(layer.PREBUILT["busybox"]["amd64"])
    with pytest.raises(ValueError, match="pinned sha256"):
        layer.extract_prebuilt(b"!<arch>\nnot the pinned file", pin)
    assert layer.PREBUILT["setpriv"] == {} and "setpriv" in layer.prebuilt_missing()


@pytest.mark.skipif(os.name == "nt", reason="the end folder's owner check needs POSIX ids")
def test_the_end_folder_counts_only_when_it_is_the_runners_alone(tmp_path):
    end = tmp_path / "end-build"
    end.mkdir()
    os.chmod(end, MODE_755)
    (end / "build.end").write_text("status done\nexit 0\nstage target\njob build\ninputs -\nend protected\n",
                                   encoding="ascii")
    me = os.getuid()
    record, protected, problem = build_end.read_runner_record(end, me, platform_name="linux")
    assert record is not None and record.sealed and protected and problem is None
    record, protected, problem = build_end.read_runner_record(end, me + 1, platform_name="linux")
    assert record is not None and not record.sealed and problem
    os.chmod(end, MODE_777)
    assert build_end.read_runner_record(end, me, platform_name="linux")[2]
    os.chmod(end, MODE_755)
    # Docker Desktop on Windows or macOS: the build runs, marked unprotected
    record, protected, problem = build_end.read_runner_record(end, me, platform_name="win32")
    assert record is not None and record.sealed and not protected and problem is None


def test_the_inspect_check_wants_the_frameworks_entrypoint():
    from orchestrator.utils.sandbox import sandbox_problem, stage_user_sandbox
    options, _env = stage_user_sandbox((1000, 1000), working_dir="/build-cache/work")
    options["entrypoint"] = list(layer.ENTRYPOINT)
    options["command"] = ["--job", "build"]
    attrs = {"Config": {"User": "0:0", "Entrypoint": ["/app/entrypoint.sh"], "Cmd": ["--job", "build"]},
             "HostConfig": {"CapDrop": ["ALL"], "CapAdd": ["SETUID", "SETGID"], "SecurityOpt": ["no-new-privileges"],
                            "ReadonlyRootfs": True, "NetworkMode": "none"}, "Mounts": []}
    assert "entrypoint" in (sandbox_problem(attrs, options, {}) or "")
    attrs["Config"]["Entrypoint"] = list(layer.ENTRYPOINT)
    assert sandbox_problem(attrs, options, {}) is None


def test_static_elf_check():
    assert not layer.is_static_elf(b"#!/bin/sh\n")
    if sys.platform.startswith("linux") and Path("/bin/ls").is_file():
        assert not layer.is_static_elf(Path("/bin/ls").read_bytes())   # a dynamic program has an interpreter
    assert stat.S_IMODE(0o755)


# --- review regressions (cs-runtime-layer2-v) -----------------------------------------------------------------------

def _layer_attrs(**config):
    return {"Config": {"User": "0:0", "Entrypoint": list(layer.ENTRYPOINT), "Cmd": ["--job", "build"], **config},
            "HostConfig": {"CapDrop": ["ALL"], "CapAdd": ["SETUID", "SETGID"], "SecurityOpt": ["no-new-privileges"],
                           "ReadonlyRootfs": True, "NetworkMode": "none"},
            "Mounts": [{"Type": "bind", "Source": "/cache/runtime-layer/current", "Destination": layer.LAYER_MOUNT,
                        "RW": False}]}


def _layer_options():
    from orchestrator.utils.sandbox import stage_user_sandbox
    options, _env = stage_user_sandbox((1000, 1000), working_dir="/build-cache/work")
    options["entrypoint"] = list(layer.ENTRYPOINT)
    options["command"] = ["--job", "build"]
    return options


def test_an_image_volume_over_the_runtime_layer_refuses_the_build():
    """An image's `VOLUME /llmcf/bin` makes the engine mount an anonymous volume, filled from the image's own
    /llmcf/bin, over the read-only layer (seen with Podman 4.9: the entrypoint then ran the image's busybox as root with
    CAP_SETUID and CAP_SETGID). The inspect check refuses any mount the host did not decide inside a read-only one."""
    from orchestrator.utils.sandbox import sandbox_problem
    volumes = layer.layer_volumes(Path("/cache"), None)
    attrs = _layer_attrs()
    assert sandbox_problem(attrs, _layer_options(), volumes) is None
    attrs["Mounts"].insert(0, {"Type": "volume", "Name": "f00", "Source": "/var/lib/volumes/f00/_data",
                               "Destination": f"{layer.LAYER_MOUNT}/bin", "RW": True})
    problem = sandbox_problem(attrs, _layer_options(), volumes) or ""
    assert f"{layer.LAYER_MOUNT}/bin" in problem and "/var/lib" not in problem
    attrs["Mounts"][0]["Destination"] = "/llmcf-elsewhere"   # a name that only starts the same is no mount inside it
    assert sandbox_problem(attrs, _layer_options(), volumes) is None


def test_an_image_volume_inside_the_end_folder_refuses_the_build(tmp_path):
    """The end folder is the one writable mount the host trusts (only the runner writes it): an image's
    `VOLUME /llmcf-end/build.end` made the engine mount an anonymous volume inside it, so the runner's record landed in
    the image's volume and the host's end folder got a folder of the engine's in its place. Refused like a mount
    inside the read-only layer, before the container starts."""
    from orchestrator.utils.sandbox import sandbox_problem
    end = tmp_path / "end-build"
    volumes = layer.layer_volumes(Path("/cache"), end)
    attrs = _layer_attrs()
    attrs["Mounts"].append({"Type": "bind", "Source": str(end), "Destination": layer.END_MOUNT, "RW": True})
    assert sandbox_problem(attrs, _layer_options(), volumes) is None
    attrs["Mounts"].append({"Type": "volume", "Name": "f01", "Source": "/var/lib/volumes/f01/_data",
                            "Destination": f"{layer.END_MOUNT}/build.end", "RW": True})
    problem = sandbox_problem(attrs, _layer_options(), volumes) or ""
    assert f"{layer.END_MOUNT}/build.end" in problem and "/var/lib" not in problem
    from orchestrator.utils.sandbox import GUARDED_MOUNTS   # utils names the end mount without importing Core
    assert layer.END_MOUNT in GUARDED_MOUNTS


def test_podmans_entrypoint_as_one_string_is_the_frameworks():
    """Podman 4 reports Config.Entrypoint as one string ("/llmcf/bin/busybox sh /llmcf/entrypoint.sh"): the check
    compared it letter by letter with the list and refused every Podman build."""
    from orchestrator.utils.sandbox import sandbox_problem
    volumes = layer.layer_volumes(Path("/cache"), None)
    attrs = _layer_attrs(Entrypoint=" ".join(layer.ENTRYPOINT))
    assert sandbox_problem(attrs, _layer_options(), volumes, "podman") is None
    attrs["Config"]["Entrypoint"] = "/app/entrypoint.sh"
    assert "entrypoint" in (sandbox_problem(attrs, _layer_options(), volumes, "podman") or "")


def test_an_installed_pack_in_the_targets_folder_gets_the_note(tmp_path, monkeypatch):
    """Packs and the wizard's targets live in the same targets/ folder as the framework's own: the folder alone made
    every one of them 'shipped', so a pack's own build.sh was ignored without the decided note."""
    from orchestrator.Core.community_pack import PROVENANCE_NAME
    monkeypatch.setattr(layer, "SHIPPED_DIR", tmp_path / "orchestrator" / "runtime_layer")
    pack = tmp_path / "targets" / "Pack"
    (pack / "modules").mkdir(parents=True)
    (pack / "modules" / "build.sh").write_text("#!/bin/bash\n", encoding="utf-8")
    (pack / "target.yml").write_text("capabilities:\n  support_level: official\n", encoding="utf-8")
    (pack / PROVENANCE_NAME).write_text("{}", encoding="utf-8")
    note = layer.own_runner_note(pack)
    assert note and "modules/build.sh" in note
    (pack / PROVENANCE_NAME).unlink()
    (pack / "target.yml").write_text("capabilities:\n  support_level: community\n", encoding="utf-8")
    assert layer.own_runner_note(pack)          # the person's own target (wizard): not the framework's either
    template = tmp_path / "targets" / "_template"
    (template / "modules").mkdir(parents=True)
    (template / "modules" / "build.sh").write_text("#!/bin/bash\n", encoding="utf-8")
    assert layer.own_runner_note(template) is None


@needs_posix
def test_the_runners_path_leads_into_the_read_only_layer(tmp_path):
    """The runner's PATH must name a place the image cannot fill: /llmcf-runner-has-no-path is a folder any image can
    create. A path inside the layer mount is covered by it (layer_check refuses any extra file there, the inspect
    check any mount inside it)."""
    lay = tmp_path / "llmcf"
    shutil.copytree(layer.SHIPPED_DIR, lay, ignore=shutil.ignore_patterns("toolbox", "MANIFEST.sha256"))
    (lay / "bin").mkdir()
    (lay / "bin" / "busybox").write_text(STAND_IN_BUSYBOX, encoding="utf-8")
    os.chmod(lay / "bin" / "busybox", MODE_755)
    result = subprocess.run(["sh", "-c", 'LLMCF_LAYER="$1"; . "$1/tools.sh"; printf %s "$PATH"', "_", str(lay)],
                            capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stderr
    assert result.stdout.startswith(str(lay) + "/"), result.stdout


def test_a_cut_off_program_is_not_static_and_raises_nothing():
    for data in (b"\x7fELF", b"\x7fELF\x02\x01\x01" + b"\0" * 20, b""):
        assert layer.is_static_elf(data) is False


# --- the runtime layer wired into every build (chain runtime-layer3) ---------------------------------------------

def test_benchmark_is_refused_as_a_slot_module(tmp_path):
    """Regression: benchmark_module.sh measures the build computer and never runs in a build; a target.yml that put it
    into a slot would have run it."""
    target = _target(tmp_path, "stages:\n  after_target: [benchmark]\n", files=("benchmark",))
    _stages, problems = layer.stage_order(target)
    assert problems and "benchmark" in problems[0] and "never runs in a build" in problems[0]


def test_a_done_record_must_name_the_last_slot_module():
    """Regression: with a module in the slot after_target the runner's last stage is that module; its done record was
    refused as "before the last stage" (the job's last of the four stages was the only one accepted)."""
    record = build_end.EndRecord("done", 0, "after", sealed=True)
    assert build_end.end_problem(record, 0, "build", last="after") is None
    early = build_end.EndRecord("done", 0, "target", sealed=True)
    problem = build_end.end_problem(early, 0, "build", last="after")
    assert problem is not None and "before the last stage after" in problem
    assert build_end.end_problem(early, 0, "build") is None   # without slots: target, as before


@needs_root
def test_what_the_host_hands_the_runner_never_reaches_a_module(box):
    """Regression: the host's values for the runner alone (its ids, the end folder, the stage order, the target's
    label) reached every stage module's environment; a module now finds none of them."""
    box.module("source", "#!/bin/bash\nenv > \"$BUILD_SCRATCH_DIR/module-env\"\n")
    result = box.run("--job", "build", "--to", "source", LLMCF_STAGES="source config convert target",
                     LLMCF_TARGET_LABEL="label-only-for-the-runner")
    assert result.returncode == 0, result.stdout + result.stderr
    seen = (box.work / "module-env").read_text(encoding="utf-8")
    for name in ("STAGE_RUNNER_IDS=", "LLMCF_END_DIR=", "LLMCF_STAGES=", "LLMCF_TARGET_LABEL="):
        assert f"\n{name}" not in "\n" + seen, name
    assert "label-only-for-the-runner" in result.stdout   # the runner itself still has it


@needs_root
def test_the_preflight_reads_the_inputs_whatever_the_runners_working_folder(box, tmp_path):
    """Regression: the stage account's test child ran find in the runner's working folder; one the stage account
    cannot enter (a closed folder) made find print nothing, and an unreadable input passed the check."""
    model = box.root / "input-model"
    model.mkdir()
    (model / "weights.bin").write_bytes(b"0")
    for path in (model, model / "weights.bin"):
        os.chown(path, RUNNER, RUNNER)
    os.chmod(model / "weights.bin", 0o600)
    closed = tmp_path / "closed"
    closed.mkdir()
    os.chmod(closed, 0o700)
    bounding = "-all,+setuid,+setgid"
    result = subprocess.run([HOST_SETPRIV, f"--bounding-set={bounding}", f"--inh-caps={bounding}", "--no-new-privs",
                             "--", str(box.layer / "bin" / "busybox"), "sh", str(box.layer / "entrypoint.sh"),
                             "--job", "build", "--to", "source"],
                            env=box.env(MODEL_SOURCE=str(model)), capture_output=True, text=True, timeout=120,
                            stdin=subprocess.DEVNULL, cwd=closed)
    assert result.returncode == build_end.STAGE_USER_EXIT["inputs"], result.stdout + result.stderr


def test_the_builder_hands_the_end_record_check_the_last_stage_of_the_order():
    from orchestrator.Core.builder import BuildEngine, BuildProgress, BuildStatus
    progress = BuildProgress("b1", BuildStatus.BUILDING, "")
    assert BuildEngine._last_stage(progress) is None
    progress.runtime_layer = {"stages": ["source", "config", "convert", "target", "after"]}
    assert BuildEngine._last_stage(progress) == "after"


# --- the toolbox: the person's way, the one pinned table of the way "fetch" ---------------------------------------

def test_the_fetch_way_refuses_plainly_while_setpriv_has_no_pinned_entry(tmp_path):
    """Regression: the way "fetch" took busybox from the table and silently built setpriv the other way; while the
    table has no setpriv entry it now refuses, names the way "build" and fetches nothing."""
    fetched = []
    with pytest.raises(layer.ToolboxMissing) as refused:
        layer.ensure_toolbox(tmp_path, "fetch", offline=False, fetch=lambda url: fetched.append(url) or b"",
                             build=lambda work: pytest.fail("the way fetch must not build"))
    assert fetched == [] and "'build'" in str(refused.value) and "setpriv" in str(refused.value)


def test_the_one_pinned_table_is_read_and_a_pin_without_its_sha256_is_left_out(tmp_path):
    table = layer.read_prebuilt()
    assert set(table["busybox"]) == {"amd64", "arm64"} and table["setpriv"] == {}
    assert table == layer.PREBUILT
    bad = tmp_path / "prebuilt.json"
    bad.write_text('{"setpriv": {"amd64": {"kind": "file", "url": "http://example.com/setpriv", "sha256": "'
                   + "a" * 64 + '", "name": "setpriv"}, "arm64": {"kind": "file", "url": "https://example.com/s", '
                   '"name": "setpriv"}}}', encoding="utf-8")
    assert layer.read_prebuilt(bad)["setpriv"] == {}   # not https, and no sha256


def test_a_pinned_program_file_is_checked_by_its_sha256_and_must_be_static():
    from orchestrator.utils.helpers import sha256_bytes
    data = b"\x7fELF\x02\x01" + b"\0" * 58
    pin = {"kind": "file", "name": "setpriv-amd64", "sha256": sha256_bytes(data), "url": "https://example.com/x"}
    with pytest.raises(ValueError, match="pinned sha256"):
        layer.extract_prebuilt(data + b"x", pin)
    with pytest.raises(ValueError, match="statically linked"):   # no program headers: not a whole static program
        layer.extract_prebuilt(data, pin)


def test_only_the_person_chooses_the_toolbox_way(tmp_path):
    from orchestrator.Core.config_manager import ConfigManager
    from orchestrator.llm.settings_change import PERSON_ONLY_SETTINGS, AISettingsChange, person_only_text
    assert "runtime_layer_toolbox" in PERSON_ONLY_SETTINGS
    assert "never change" in person_only_text("runtime_layer_toolbox")
    problems = AISettingsChange.problems_of_settings(None, None, {"runtime_layer_toolbox": "fetch"}, by_ai=True)
    assert [p.code for p in problems] == ["person_only"]
    config = ConfigManager(tmp_path / "configs")
    assert layer.toolbox_way(config) == "build"
    assert layer.set_toolbox_way(config, "fetch") == "fetch" and layer.toolbox_way(config) == "fetch"
    assert ConfigManager(tmp_path / "configs").get("runtime_layer_toolbox") == "fetch"   # saved
    with pytest.raises(layer.ToolboxWayError):
        layer.set_toolbox_way(config, "download")


def test_the_layer_status_names_labels_only(tmp_path):
    import json
    status = layer.layer_status(tmp_path, {"runtime_layer_toolbox": "fetch"}, platform_name="win32")
    assert status["verdict"] == "no_toolbox" and status["toolbox_way"] == "fetch" and status["fetch_ready"] is False
    assert status["end_folder"] == "unprotected" and str(tmp_path) not in json.dumps(status)
    assert layer.layer_status(tmp_path, platform_name="linux")["end_folder"] == "protected"


def test_the_cli_shows_the_layer_and_sets_the_way(tmp_path, monkeypatch):
    from click.testing import CliRunner
    from orchestrator import cli as cli_module
    from orchestrator.Core.config_manager import ConfigManager
    config = ConfigManager(tmp_path / "configs")
    config.set("cache_dir", str(tmp_path / "cache"))
    monkeypatch.setattr(cli_module, "_settings", lambda ctx: (config, lambda v: Path(v)))
    result = CliRunner().invoke(cli_module.cli, ["build", "image", "layer", "--toolbox", "fetch"])
    assert result.exit_code == 0, result.output
    text = " ".join(result.output.split())
    assert "runtime_layer_toolbox set to fetch" in text and "not on this computer yet" in text
    assert "Use the way 'build'" in text
    assert config.get("runtime_layer_toolbox") == "fetch"


@pytest.mark.skipif(REAL_TOOLBOX is None, reason="the real tools come from the CI job 'Runtime layer tools'")
def test_the_real_tools_are_static_and_run():
    """The tools the way "build" made: static programs (nothing loads from an image), and they run. Neither names
    nsswitch.conf: a static glibc setpriv loaded the NSS modules of the host's own glibc for its id lookups (Ubuntu's
    libnss_systemd) and died with SIGFPE, so both are linked against musl."""
    toolbox = REAL_TOOLBOX
    assert toolbox is not None
    for tool in layer.TOOLS:
        path = toolbox / f"{tool}-{layer.machine()}"
        assert layer.is_static_elf(path.read_bytes()), tool
        assert b"nsswitch.conf" not in path.read_bytes(), f"{tool} would load NSS modules"
    assert subprocess.run([str(toolbox / f"busybox-{layer.machine()}"), "true"], timeout=30).returncode == 0
    version = subprocess.run([str(toolbox / f"setpriv-{layer.machine()}"), "--version"], capture_output=True,
                             text=True, timeout=30)
    assert version.returncode == 0 and "util-linux" in version.stdout


def test_a_toolbox_made_by_an_older_recipe_is_made_again(tmp_path):
    """A toolbox cached before the musl recipe (glibc-linked: its static setpriv still loaded the host's NSS modules
    and crashed on Ubuntu) has no current version in its record, so it is not used and is made again."""
    from orchestrator.Core import runtime_layer as rl
    folder = tmp_path / "x86_64"
    files = {}
    for tool in rl.TOOLS:
        files[tool] = tmp_path / f"src-{tool}"
        files[tool].write_bytes(b"\x7fELF" + tool.encode())
    record = rl.write_toolbox(folder, "build", files, {})
    assert record["version"] == rl.TOOLBOX_VERSION and rl.read_toolbox(folder) is not None
    old = dict(record)
    del old["version"]
    (folder / rl.TOOLBOX_RECORD).write_text(json.dumps(old), encoding="utf-8")
    assert rl.read_toolbox(folder) is None


# --- which setpriv the toolbox holds: util-linux (built here), or the framework's own Rust llmcf-setpriv -----------

def _static_elf(tag: bytes) -> bytes:
    """A minimal 64-bit ELF with one PT_LOAD program header and no interpreter: a 'static program' to is_static_elf."""
    import struct
    head = b"\x7fELF\x02\x01\x01" + b"\0" * 9 + struct.pack("<HHIQQQIHHHHHH", 2, 62, 1, 0, 64, 0, 0, 64, 56, 1, 0, 0, 0)
    return head + struct.pack("<IIQQQQQQ", 1, 5, 0, 0, 0, 0, 0, 0) + tag


def _stub_build(calls):
    def build(work, setpriv="util-linux"):
        calls.append(setpriv)
        files = {}
        for tool in layer.TOOLS:
            files[tool] = Path(work) / tool
            files[tool].write_bytes(_static_elf(f"{tool}-{setpriv}".encode()))
        return files
    return build


def test_the_ways_and_which_setpriv_each_makes():
    """The person's three ways in the one setting runtime_layer_toolbox: the local util-linux build stays the default;
    the Rust build and the fetch way give llmcf-setpriv. The CLI offers exactly these ways."""
    assert layer.TOOLBOX_WAYS == ("build", "build-rust", "fetch") and layer.DEFAULT_TOOLBOX_WAY == "build"
    assert layer.WAY_SETPRIV == {"build": "util-linux", "build-rust": "llmcf-setpriv", "fetch": "llmcf-setpriv"}
    from orchestrator import cli as cli_module
    import click
    option = next(p for p in cli_module.build_image_layer.params if p.name == "toolbox")
    assert isinstance(option.type, click.Choice) and tuple(option.type.choices) == layer.TOOLBOX_WAYS


def test_the_toolbox_record_says_which_setpriv_it_holds(tmp_path):
    """Regression: the record named only the way; now it names the setpriv it holds, and the layer status, the CLI and
    the GUI show it."""
    calls = []
    record = layer.ensure_toolbox(tmp_path / "a", "build", offline=False, build=_stub_build(calls))
    assert calls == ["util-linux"] and record["setpriv"] == "util-linux" and record["version"] == 3
    record = layer.ensure_toolbox(tmp_path / "b", "build-rust", offline=False, build=_stub_build(calls))
    assert calls[-1] == "llmcf-setpriv" and record["setpriv"] == "llmcf-setpriv" and record["way"] == "build-rust"
    assert record["sources"]["setpriv"]["builder"] == layer.RUST_BUILDER_BASE
    status = layer.layer_status(tmp_path / "b", {"runtime_layer_toolbox": "build-rust"})
    assert status["toolbox_made"] == "build-rust" and status["toolbox_setpriv"] == "llmcf-setpriv"


def test_the_fetch_way_refuses_with_no_release_yet_and_names_the_local_ways(tmp_path):
    """Regression: while no release of llmcf-setpriv is pinned (the table's setpriv entry stays empty until a real
    release exists), the way 'fetch' refuses plainly, says so, names the ways that build here and fetches nothing."""
    assert layer.read_prebuilt()["setpriv"] == {}
    fetched = []
    with pytest.raises(layer.ToolboxMissing) as refused:
        layer.ensure_toolbox(tmp_path, "fetch", offline=False, fetch=lambda url: fetched.append(url) or b"",
                             build=lambda work, **kw: pytest.fail("the way fetch must not build"))
    text = str(refused.value)
    assert fetched == [] and "no release yet" in text and "llmcf-setpriv" in text
    assert "'build'" in text and "'build-rust'" in text and str(tmp_path) not in text


def _pin_table(tmp_path: Path, setpriv: dict) -> Path:
    path = tmp_path / "prebuilt.json"
    path.write_text(json.dumps({"busybox": {}, "setpriv": setpriv}), encoding="utf-8")
    return path


def test_only_llmcf_setpriv_from_this_projects_releases_is_ever_fetched(tmp_path):
    """Regression: the table took any static setpriv file with a URL and a sha256 (also a util-linux one from
    anywhere); a prebuilt setpriv may only be the framework's own Rust llmcf-setpriv, a release asset of this project,
    so every other setpriv entry is left out (never fetched)."""
    digest = "a" * 64
    good = {"kind": "file", "name": "llmcf-setpriv-0.1.0-x86_64", "sha256": digest,
            "url": layer.RELEASES + "0.1.0/llmcf-setpriv-0.1.0-x86_64"}
    assert layer.read_prebuilt(_pin_table(tmp_path, {"amd64": good}))["setpriv"] == {"amd64": good}
    assert layer.release_asset("0.1.0", "amd64") == good["name"]
    bad = [
        {**good, "name": "setpriv-amd64", "url": layer.RELEASES + "0.1.0/setpriv-amd64"},   # util-linux's
        {**good, "url": "https://example.com/llmcf-setpriv-0.1.0-x86_64"},                  # not this project
        {**good, "url": layer.RELEASES + "0.2.0/llmcf-setpriv-0.1.0-x86_64"},                # another release
        {**good, "name": "llmcf-setpriv-0.1.0-aarch64",
         "url": layer.RELEASES + "0.1.0/llmcf-setpriv-0.1.0-aarch64"},                       # another machine
        {"kind": "deb", "name": "util-linux_2.40.4-1_amd64.deb", "url": "https://snapshot.debian.org/file/x",
         "sha256": digest, "archive_sha256": digest, "member": "./usr/bin/setpriv"},          # Debian's C setpriv
    ]
    for pin in bad:
        assert layer.read_prebuilt(_pin_table(tmp_path, {"amd64": pin}))["setpriv"] == {}, pin


def test_a_toolbox_of_the_last_version_is_read_as_util_linux_and_kept_offline(tmp_path):
    """Characterization of the version bump: a version-2 record (before it named its setpriv) holds the musl
    util-linux setpriv of the way 'build'; it is read as such, so an offline computer keeps its tools."""
    folder = layer.toolbox_dir(tmp_path)
    files = {}
    for tool in layer.TOOLS:
        files[tool] = tmp_path / f"src-{tool}"
        files[tool].write_bytes(_static_elf(tool.encode()))
    record = layer.write_toolbox(folder, "build", files, {})
    old = {k: v for k, v in record.items() if k != "setpriv"}
    old["version"] = 2
    (folder / layer.TOOLBOX_RECORD).write_text(json.dumps(old), encoding="utf-8")
    kept = layer.ensure_toolbox(tmp_path, "build-rust", offline=True)
    assert kept["setpriv"] == "util-linux" and kept["version"] == 2
    assert layer.layer_status(tmp_path)["toolbox_setpriv"] == "util-linux"


def test_a_toolbox_of_an_older_version_is_made_again_and_the_layer_with_it(tmp_path):
    """Regression: a toolbox record of an older recipe (version 1) is made again on the next online build; the layer
    assembled from the old tools was then refused as 'changed' until Mojo restored it. Now the layer is assembled
    again with the new tools and the build goes on."""
    calls = []
    layer.ensure_toolbox(tmp_path, "build", offline=False, build=_stub_build(calls))
    assert layer.ready_layer(tmp_path).ok
    folder = layer.toolbox_dir(tmp_path)
    old = json.loads((folder / layer.TOOLBOX_RECORD).read_text(encoding="utf-8"))
    old["version"] = 1
    del old["setpriv"]
    (folder / layer.TOOLBOX_RECORD).write_text(json.dumps(old), encoding="utf-8")
    with pytest.raises(layer.ToolboxMissing):   # offline with nothing usable: refused, naming the ways
        layer.ensure_toolbox(tmp_path, "build-rust", offline=True)
    record = layer.ensure_toolbox(tmp_path, "build-rust", offline=False, build=_stub_build(calls))
    assert record["version"] == layer.TOOLBOX_VERSION and record["setpriv"] == "llmcf-setpriv"
    check = layer.ready_layer(tmp_path)
    assert check.ok and check.toolbox_way == "build-rust"
    assert (layer.layer_dir(tmp_path) / "bin" / "setpriv").read_bytes().endswith(b"setpriv-llmcf-setpriv")


def _age_the_record(cache):
    folder = layer.toolbox_dir(cache)
    old = json.loads((folder / layer.TOOLBOX_RECORD).read_text(encoding="utf-8"))
    old["version"] = 1
    del old["setpriv"]
    (folder / layer.TOOLBOX_RECORD).write_text(json.dumps(old), encoding="utf-8")


@needs_posix
@pytest.mark.parametrize("change", ["script", "tool", "no_record"])
def test_a_changed_layer_is_never_replaced_silently_when_the_toolbox_is_made_again(tmp_path, change):
    """Regression (review of the remake): ensure_toolbox assembled the layer again after every remake, so a layer
    changed by hand (a script, a tool the old record does not name, or tools no record names any more) was replaced
    without the 'changed' report. Only a layer that held exactly the shipped scripts and the tools of the old record
    is assembled again; any other layer is refused as 'changed' as before (Mojo Miracle restores it)."""
    calls = []
    layer.ensure_toolbox(tmp_path, "build", offline=False, build=_stub_build(calls))
    assert layer.ready_layer(tmp_path).ok
    current = layer.layer_dir(tmp_path)
    target = current / ("runner.sh" if change == "script" else "bin/setpriv")
    os.chmod(target.parent, MODE_755)
    os.chmod(target, MODE_644)
    target.write_bytes(b"#!/bin/sh\necho changed\n")
    os.chmod(target, MODE_444)
    os.chmod(target.parent, MODE_555)
    if change == "no_record":
        shutil.rmtree(layer.toolbox_dir(tmp_path))
    else:
        _age_the_record(tmp_path)
    layer.ensure_toolbox(tmp_path, "build-rust", offline=False, build=_stub_build(calls))
    with pytest.raises(layer.LayerRefused) as refused:
        layer.ready_layer(tmp_path)
    assert refused.value.verdict == "changed" and "Mojo Miracle" in str(refused.value)
    assert target.read_bytes() == b"#!/bin/sh\necho changed\n"


class _FakeImages:
    def __init__(self, built):
        self.built = built

    def build(self, path, tag, **_kw):
        self.built.append((tag, sorted(p.name for p in Path(path).iterdir())))
        return SimpleNamespace(id=tag), []   # the image object: only its id is read


class _FakeContainer:
    def __init__(self, image, removed):
        self.image, self.removed = image, removed

    def get_archive(self, where):
        import io as _io
        import tarfile as _tarfile
        name = where.rsplit("/", 1)[-1]
        data = _static_elf(f"{name}@{self.image}".encode())
        buf = _io.BytesIO()
        with _tarfile.open(fileobj=buf, mode="w") as tar:
            info = _tarfile.TarInfo(name)
            info.size = len(data)
            tar.addfile(info, _io.BytesIO(data))
        return [buf.getvalue()], {}

    def remove(self, force=False):
        self.removed.append(self.image)


def test_the_rust_way_builds_llmcf_setpriv_in_its_own_builder_image(tmp_path, monkeypatch):
    """The way 'build-rust' over the container engine: busybox from the framework's builder image, setpriv from
    llmcf-setpriv's builder image over the workspace rust/ (no build folder copied), each container removed."""
    from orchestrator.utils import docker_engine
    built, removed = [], []
    client = type("Client", (), {"images": _FakeImages(built)})()
    monkeypatch.setattr(docker_engine, "create_container", lambda _c, image, **_kw: _FakeContainer(image, removed))
    monkeypatch.setattr(layer, "builder_context", lambda work, fetch: Path(work))
    build = layer.engine_builder(client, fetch=lambda url: b"")
    work = tmp_path / "work"
    work.mkdir()
    files = build(work, setpriv="llmcf-setpriv")
    assert [tag for tag, _ in built] == [layer.BUILDER_TAG, layer.RUST_BUILDER_TAG]
    rust_context = dict(built)[layer.RUST_BUILDER_TAG]
    assert rust_context == ["Dockerfile", "rust"]
    copied = work / "rust-context" / "rust"
    assert (copied / "Cargo.lock").is_file() and (copied / "llmcf-setpriv" / "src" / "main.rs").is_file()
    assert not (copied / "target").exists()
    assert files["busybox"].read_bytes().endswith(f"busybox@{layer.BUILDER_TAG}".encode())
    assert files["setpriv"].read_bytes().endswith(f"setpriv@{layer.RUST_BUILDER_TAG}".encode())
    assert sorted(removed) == sorted([layer.BUILDER_TAG, layer.RUST_BUILDER_TAG])
    built.clear()
    build(work, setpriv="util-linux")
    assert [tag for tag, _ in built] == [layer.BUILDER_TAG]   # the default way builds no Rust image


def test_the_rust_builder_image_is_pinned_like_the_toolchain():
    """Dockerfile.rust's base carries the Rust release rust/rust-toolchain.toml pins, by digest, and builds with
    --locked; RUST_BUILDER_BASE names the same image."""
    text = (layer.SHIPPED_DIR / "toolbox" / "Dockerfile.rust").read_text(encoding="utf-8")
    toolchain = (layer.RUST_WORKSPACE / "rust-toolchain.toml").read_text(encoding="utf-8")
    pinned = re.search(r'^channel = "([0-9.]+)"', toolchain, re.M)
    assert pinned is not None, "rust-toolchain.toml pins a release"
    channel = pinned.group(1)
    assert f"FROM {layer.RUST_BUILDER_BASE}\n" in text and re.search(r"@sha256:[0-9a-f]{64}$", layer.RUST_BUILDER_BASE)
    assert layer.RUST_BUILDER_BASE.startswith(f"rust:{channel}-") and f"RUSTUP_TOOLCHAIN={channel}" in text
    assert "--locked" in text and "-p llmcf-setpriv" in text



def test_the_release_workflow_runs_on_a_tools_tag_only_and_signs_without_a_secret():
    """.github/workflows/release-tools.yml: only a pushed tag tools-v* starts it (never a push to a branch, never by
    hand); id-token and attestations are writable in the release job alone; every action is pinned by its sha; the
    three static targets are built and the asset names are the ones the fetch table takes (release_asset)."""
    import yaml
    path = layer.SHIPPED_DIR.parents[1] / ".github" / "workflows" / "release-tools.yml"
    text = path.read_text(encoding="utf-8")
    flow = yaml.safe_load(text)
    on = flow.get("on", flow.get(True))
    assert on == {"push": {"tags": ["tools-v*"]}}
    assert flow["permissions"] == {}
    jobs = flow["jobs"]
    assert jobs["build"]["permissions"] == {"contents": "read"}
    assert jobs["release"]["permissions"] == {"contents": "write", "id-token": "write", "attestations": "write"}
    uses = re.findall(r"uses: (\S+)", text)
    assert uses and all(re.fullmatch(r"[\w.-]+/[\w.-]+@[0-9a-f]{40}", u) for u in uses), uses
    assert any(u.startswith("actions/attest-build-provenance@") for u in uses)
    assert "secrets." not in text
    for target in ("x86_64-unknown-linux-musl", "aarch64-unknown-linux-musl", "armv7-unknown-linux-musleabihf"):
        assert target in text
    assert '"../dist/$crate-$VERSION-$arch"' in text
    assert layer.release_asset("1.2.3", "arm64") == "llmcf-setpriv-1.2.3-aarch64"


# --- a framework update that changes the runtime layer ---------------------------------------------------------------

def _rewrite(path: Path, data: bytes) -> None:
    """Changes one file of the read-only assembled layer (its folder made writable for the moment)."""
    os.chmod(path.parent, MODE_755)
    os.chmod(path, MODE_644)
    path.write_bytes(data)
    os.chmod(path, MODE_444)
    os.chmod(path.parent, MODE_555)


def _layer_files(cache: Path):
    folder = layer.layer_dir(cache)
    return {p.relative_to(folder).as_posix(): layer.sha256_file(p) for p in folder.rglob("*") if p.is_file()}


def _earlier_version(cache: Path, monkeypatch, version: str = "3.3.9", known: bool = True) -> Path:
    """The layer as an earlier version of the framework assembled it: its runner.sh as that version shipped it, its
    assembly record written by that version, and (known) that version's manifest in the shipped history."""
    assert layer.ready_layer(cache).ok
    _rewrite(layer.layer_dir(cache) / "runner.sh", b"#!/bin/sh\necho the runner of an earlier version\n")
    files = _layer_files(cache)
    layer.write_assembly_record(cache, files, version)
    history = dict(layer.read_history())
    if known:
        history[layer.manifest_digest(files)] = version
    path = cache / "manifests.json"
    path.write_text(json.dumps({"manifests": history}), encoding="utf-8")
    monkeypatch.setattr(layer, "HISTORY_PATH", path)
    return layer.layer_dir(cache) / "runner.sh"


def test_the_shipped_history_holds_this_versions_manifest():
    """The history of the shipped manifests is how an update recognises the layer an earlier version assembled: the
    current scripts' manifest is in it under this version (a change of the scripts adds its digest)."""
    current = {name: digest for name, digest in layer.read_manifest().items() if name in layer.SCRIPTS}
    assert layer.read_history().get(layer.manifest_digest(current)) == layer.framework_version()


@needs_posix
def test_an_update_assembles_the_layer_of_the_earlier_version_again_with_a_notice(tmp_path, monkeypatch):
    """Regression (found by the first build of a module made by the module wizard): an update that changed a script
    of the runtime layer refused every build as 'changed' until Mojo Miracle restored the layer. A layer that is
    exactly what an earlier version assembled (its record, protected like the layer, and the shipped history prove it)
    is assembled again by itself, and the person is told."""
    _toolbox(tmp_path)
    runner = _earlier_version(tmp_path, monkeypatch)
    check = layer.layer_check(tmp_path)
    assert check.verdict == "earlier" and check.version == "3.3.9" and check.names == ["runner.sh"]
    assert "3.3.9" in check.text and str(tmp_path) not in check.text
    ready = layer.ready_layer(tmp_path)
    assert ready.ok and ready.reassembled and ready.version == "3.3.9"
    assert "assembled again" in ready.notice and "runner.sh" in ready.notice and str(tmp_path) not in ready.notice
    assert runner.read_bytes() == (layer.SHIPPED_DIR / "runner.sh").read_bytes()
    record = layer.read_assembly_record(tmp_path)
    assert record is not None and record["framework"] == layer.framework_version()
    assert record["files"] == layer.expected_files(tmp_path)
    again = layer.ready_layer(tmp_path)
    assert again.ok and not again.reassembled and again.notice == ""


@needs_posix
@pytest.mark.parametrize("case", ["hand_changed", "unknown_digest", "no_record", "other_version", "other_tool",
                                  "linked_record"])
def test_a_layer_not_proven_to_be_an_earlier_versions_stays_refused(tmp_path, monkeypatch, case):
    """Only the framework's own record and shipped history prove a layer; anything else is refused as 'changed' with
    the next step Mojo Miracle, as before: a file changed by hand after the earlier version assembled it, a manifest
    no version shipped, no record (a layer from before records were kept), a record naming another version than the
    one that shipped its manifest, a tool that is not the toolbox's, a record that is a link."""
    _toolbox(tmp_path)
    runner = _earlier_version(tmp_path, monkeypatch, known=case != "unknown_digest")
    record = layer.assembly_record_path(tmp_path)
    if case == "hand_changed":
        _rewrite(layer.layer_dir(tmp_path) / "stage_env.sh", b"#!/bin/sh\necho changed by hand\n")
    elif case == "no_record":
        os.chmod(record, MODE_644)
        record.unlink()
    elif case == "other_version":
        layer.write_assembly_record(tmp_path, _layer_files(tmp_path), "3.3.8")
    elif case == "other_tool":
        _rewrite(layer.layer_dir(tmp_path) / "bin" / "setpriv", b"\x7fELF-another-setpriv")
        layer.write_assembly_record(tmp_path, _layer_files(tmp_path), "3.3.9")
    elif case == "linked_record":
        real = tmp_path / "elsewhere.json"
        real.write_bytes(record.read_bytes())
        os.chmod(record, MODE_644)
        record.unlink()
        record.symlink_to(real)
    before = runner.read_bytes()
    assert layer.layer_check(tmp_path).verdict == "changed"
    with pytest.raises(layer.LayerRefused) as refused:
        layer.ready_layer(tmp_path)
    assert refused.value.verdict == "changed" and "Mojo Miracle" in str(refused.value)
    assert runner.read_bytes() == before


@POSIX_MODES_ONLY
def test_an_assembly_record_others_may_write_is_no_record(tmp_path, monkeypatch):
    """The record is protected like the layer: one that group or others may write proves nothing."""
    _toolbox(tmp_path)
    _earlier_version(tmp_path, monkeypatch)
    os.chmod(layer.assembly_record_path(tmp_path), MODE_666)
    assert layer.read_assembly_record(tmp_path) is None
    assert layer.layer_check(tmp_path).verdict == "changed"


@needs_posix
def test_an_intact_layer_from_before_records_gets_its_record(tmp_path):
    """A layer assembled before the record existed, and found intact by a build, gets the record of this version, so
    the next update can assemble it again."""
    _toolbox(tmp_path)
    assert layer.ready_layer(tmp_path).ok
    record = layer.assembly_record_path(tmp_path)
    os.chmod(record, MODE_644)
    record.unlink()
    assert layer.ready_layer(tmp_path).ok
    written = layer.read_assembly_record(tmp_path)
    assert written is not None and written["files"] == layer.expected_files(tmp_path)
    if os.name == "posix":
        assert stat.S_IMODE(os.lstat(record).st_mode) == MODE_444


def test_the_builder_shows_and_audits_a_layer_assembled_again(tmp_path, monkeypatch):
    """The re-assembly is a notice, not a question: a build warning and an audit row 'reassembled'."""
    from typing import cast

    from orchestrator.Core.builder import BuildConfiguration, BuildEngine, BuildProgress, BuildStatus
    check = layer.LayerCheck("intact", ["runner.sh"], "build", version="3.3.9", reassembled=True)
    monkeypatch.setattr(layer, "ensure_toolbox", lambda *a, **k: {})
    monkeypatch.setattr(layer, "ready_layer", lambda _cache: check)
    rows = []
    engine = BuildEngine.__new__(BuildEngine)
    engine.config, engine.cache_dir, engine.docker_client = None, tmp_path, None
    monkeypatch.setattr(engine, "_audit_build",
                        lambda _config, what, outcome, detail, **extra: rows.append((what, outcome, extra)))
    progress = BuildProgress(build_id="b", status=BuildStatus.PREPARING, current_stage="", progress_percent=0)
    # A stand-in deliberately replaces the build's configuration: the method reads only these fields.
    config = cast(BuildConfiguration, SimpleNamespace(build_id="b", target_arch="x"))
    facts = engine._ready_runtime_layer(config, progress)
    assert facts["reassembled_from"] == "3.3.9"
    assert any("assembled again" in w for w in progress.warnings)
    assert ("runtime_layer", "reassembled", {"verdict": "earlier"}) in rows
