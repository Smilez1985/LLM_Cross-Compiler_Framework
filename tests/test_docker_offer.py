"""Docker on a board by its measured memory (DESIGN round 145, Core/docker_offer.py): below 2 GB it is not offered,
from 2 to under 4 GB it is offered with a note that memory is tight, from 4 GB it is offered but not recommended. The
same rule runs in deploy.sh on the board (run here for real with a stand-in docker and a stand-in /proc/meminfo), in
the deploy of a build before anything is uploaded (the board's stored probe), and in the Deployment tab. Every
address is a documentation address."""

import zipfile
from pathlib import Path
from types import SimpleNamespace

import pytest

from test_board_bundle import DEVICE, _profile
from test_deploy_docker_model import POSIX, Board

GIB_KIB = 1024 * 1024
ADDRESS = "192.0.2.10"


# --- the rule --------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("mib, gib, state", [
    (None, None, "unknown"), (0, None, "unknown"), (512, 1, "refused"), (1024, 1, "refused"),
    (1890, 2, "tight"),      # a 2 GB board measures less: the kernel and the firmware keep part of it
    (3912, 4, "offered"),    # a 4 GB board (the RK3566 probe of the tests)
    (2900, 3, "tight"), (7800, 8, "offered")])
def test_the_offer_follows_the_boards_memory_rounded_up_as_boards_are_sold(mib, gib, state):
    from orchestrator.Core.docker_offer import docker_offer
    offer = docker_offer(mib)
    assert (offer.gib, offer.state) == (gib, state)
    assert offer.refused is (state == "refused")
    assert "recommended" not in offer.text or "not recommended" in offer.text, "Docker is never recommended"


# --- deploy.sh on the board ------------------------------------------------------------------------------------------

def _board_with_memory(tmp_path: Path, mem_kib) -> Board:
    """A board whose /proc/meminfo says MemTotal `mem_kib` (None: a meminfo without the line)."""
    board = Board(tmp_path)
    meminfo = tmp_path / "meminfo"
    meminfo.write_text("MemFree:  1000 kB\n" + (f"MemTotal:       {mem_kib} kB\n" if mem_kib is not None else ""))
    script = board.package / "deploy.sh"
    text = script.read_text()
    assert text.count("/proc/meminfo") == 1, "deploy.sh reads the board's own memory"
    script.write_text(text.replace("/proc/meminfo", str(meminfo)))
    return board


@POSIX
def test_deploy_sh_stops_below_2_gb_before_any_image_is_loaded(tmp_path):
    board = _board_with_memory(tmp_path, 900_000)
    done = board.run()
    assert done.returncode == 1
    assert "about 1 GB of memory: Docker is not used below 2 GB" in done.stderr
    assert "again without Docker images" in done.stderr and "llm-cli" not in done.stderr
    assert board.docker_calls() == [] and not board.installed.exists(), "nothing was loaded or installed"


@POSIX
def test_deploy_sh_notes_tight_memory_from_2_to_under_4_gb(tmp_path):
    board = _board_with_memory(tmp_path, 1_900_000)   # a 2 GB board
    done = board.run()
    assert done.returncode == 0, done.stdout + done.stderr
    assert "Note: this board has about 2 GB of memory; memory is tight" in done.stdout
    assert board.installed.exists()


@pytest.mark.parametrize("mem_kib", [8 * GIB_KIB - 300_000, 4 * GIB_KIB - 200_000, None])
@POSIX
def test_deploy_sh_says_nothing_from_4_gb_or_when_the_memory_cannot_be_read(tmp_path, mem_kib):
    board = _board_with_memory(tmp_path, mem_kib)
    done = board.run()
    assert done.returncode == 0, done.stdout + done.stderr
    assert "memory" not in done.stdout + done.stderr


def test_a_package_without_docker_images_has_no_memory_check():
    from test_deploy_docker_model import script_of
    assert "meminfo" not in script_of("model.gguf", docker=False)


# --- the deploy of a build, before the upload --------------------------------------------------------------------

class Manager:
    def __init__(self):
        self.made, self.deployed = [], []

    def create_package(self, artifact_path, profile_name, docker_config, output_dir, **extra):
        self.made.append(dict(docker_config))
        return Path(output_dir) / "deploy_x.zip"

    def deploy_package(self, package, host, user, **options):
        from orchestrator.Core.deployment_manager import DeployResult
        self.deployed.append(package)
        return DeployResult(False, reason="not reached")


def _stored(state: Path, ram_mib) -> None:
    from orchestrator.runtime.profile import ProfileStore
    ProfileStore(state).save_device(DEVICE, _profile(RAM_TOTAL_MB=ram_mib), label="ZERO 3W", address=ADDRESS)


def _deploy(tmp_path: Path, manager: Manager, **how):
    from orchestrator.remote.address import Endpoint
    from orchestrator.runtime.device.person_steps import deploy_build
    framework = SimpleNamespace(config=SimpleNamespace(user_state_dir=str(tmp_path / "state")))
    return deploy_build(framework, manager, Endpoint(ADDRESS, 22), "radxa", output_dir=tmp_path, via="cli",
                        actor="cli", **how)


def _docker_package(path: Path) -> Path:
    with zipfile.ZipFile(path, "w") as zf:
        zf.writestr("deploy.sh", "#!/bin/sh\n")
        zf.writestr("images/inference.tar", b"")
    return path


def test_a_docker_deploy_to_a_stored_board_below_2_gb_is_refused_before_anything_is_made(tmp_path):
    _stored(tmp_path / "state", 980)
    model = tmp_path / "m.gguf"
    model.write_bytes(b"GGUF")
    manager = Manager()
    done = _deploy(tmp_path, manager, source=str(model), profile="Rockchip", docker=True)
    assert manager.made == [] and manager.deployed == []
    assert "about 1 GB of memory" in str(done.package_error) and "Nothing was packaged or uploaded" in \
        str(done.package_error)
    from orchestrator.utils.next_steps import steps_of
    assert [s.id for s in steps_of(done.package_error)] == ["deploy.package"]
    assert done.package_error.code == "not_supported"
    # an existing package with Docker images is refused the same way; one without images goes on
    done = _deploy(tmp_path, manager, package=_docker_package(tmp_path / "with_images.zip"))
    assert done.package_error is not None and manager.deployed == []
    done = _deploy(tmp_path, manager, source=str(model), profile="Rockchip", docker=False)
    assert done.package_error is None and manager.made == [{"use_docker": False}] and len(manager.deployed) == 1


@pytest.mark.parametrize("ram_mib", [1890, 3912, None])
def test_a_docker_deploy_goes_on_from_2_gb_and_for_a_board_never_probed(tmp_path, ram_mib):
    if ram_mib is not None:
        _stored(tmp_path / "state", ram_mib)
    manager = Manager()
    done = _deploy(tmp_path, manager, package=_docker_package(tmp_path / "with_images.zip"))
    assert done.package_error is None and len(manager.deployed) == 1, "deploy.sh decides on the board"


def test_the_cli_says_why_and_exits_before_the_upload(tmp_path, monkeypatch):
    """`llm-cli deploy run` with a package carrying Docker images to a stored board below 2 GB: the real deploy step
    refuses it after the host key is known and before anything is uploaded."""
    from typing import cast

    from click.testing import CliRunner
    from test_cli_builds import quiet_console
    from test_deploy_trust_step import Audit
    from test_deploy_trust_step import Manager as KeyManager

    from orchestrator import cli as cli_module
    from orchestrator.Core.deployment_manager import DeploymentManager, DeployResult
    from orchestrator.Core.framework import FrameworkManager
    printed = quiet_console(monkeypatch)
    _stored(tmp_path / "state", 980)
    manager = KeyManager("known", DeployResult(True))
    ctx = cli_module.FrameworkContext()
    ctx._initialized = True
    # A stand-in deliberately replaces the framework: the command reads only these fields.
    ctx.framework_manager = cast(FrameworkManager, SimpleNamespace(
        config=SimpleNamespace(get=lambda key, default=None: default, user_state_dir=str(tmp_path / "state")),
        resolve_path=lambda p: tmp_path / p, tool_registry=SimpleNamespace(audit=Audit())))
    ctx.deployment_manager = cast(DeploymentManager, manager)   # a stand-in: the command reads the key and deploys
    package = _docker_package(tmp_path / "with_images.zip")
    out = CliRunner().invoke(cli_module.cli, ["-q", "deploy", "run", str(package), "--host", ADDRESS, "--user",
                                              "radxa"], obj=ctx)
    text = printed.getvalue() + out.output
    assert out.exit_code == 1, text
    assert "about 1 GB of memory" in text and "Next: Create a package only" in text
    assert [c[0] for c in manager.calls] == ["key"], "the key was read, nothing was deployed"


# --- the Deployment tab ------------------------------------------------------------------------------------------

@pytest.fixture
def window_framework(make_framework, tmp_path):
    import inspect

    from test_input_history import framework as make_window_framework
    return inspect.unwrap(make_window_framework)(make_framework, tmp_path)


@pytest.fixture
def tab(qapp, window_framework, monkeypatch):
    from test_deploy_parity import TestDeploymentTab
    return TestDeploymentTab()


@pytest.mark.parametrize("ram_mib, enabled, words", [
    (980, False, "Docker is not offered below 2 GB"),
    (1890, True, "memory is tight"),
    (3912, True, "not recommended")])
def test_the_docker_group_follows_the_board_the_address_names(tab, window_framework, monkeypatch, ram_mib, enabled,
                                                              words):
    _stored(Path(window_framework.config.user_state_dir), ram_mib)
    win = tab.window(window_framework, monkeypatch)
    win.grp_docker.setChecked(True)
    win.cb_device.setEditText(ADDRESS)
    assert win.grp_docker.isEnabled() is enabled
    assert win.grp_docker.isChecked() is enabled, "below 2 GB the group is unticked"
    assert words in win.lbl_docker_offer.text() and win.lbl_docker_offer.objectName() == "lbl_deploy_docker_offer"
    win.cb_device.setEditText("192.0.2.99")   # a board never probed
    assert win.grp_docker.isEnabled() and "deploy.sh checks it there" in win.lbl_docker_offer.text()
