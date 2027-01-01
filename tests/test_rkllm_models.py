"""The RKLLM runtime a model needs and the one a board has (DESIGN round 175, Core/rkllm_models.py): the line read from
the head of a `.rkllm` file, both hardware probes reading the versions of Rockchip's runtimes from their libraries,
the refusal of a model of the other line in every channel before anything is packaged or uploaded, and deploy.sh
looking at the board's own libraries (run here for real). The libraries are stand-ins with the text the released ones
carry. Every address is a documentation address."""

import os
import struct
import subprocess
import sys
import zipfile
from pathlib import Path
from types import SimpleNamespace

import pytest

from orchestrator.Core import rkllm_models
from test_board_bundle import DEVICE, _profile
from test_build_probe import RK3588
from test_docker_offer import ADDRESS, Manager

POSIX = pytest.mark.skipif(os.name == "nt", reason="the board's scripts run on a POSIX system")


def model_bytes(number: int = 4) -> bytes:
    return rkllm_models.MAGIC + struct.pack("<I", number) + bytes(56)


def library(version: str = "") -> bytes:
    """A stand-in for librkllmrt.so: bytes around the text the released libraries name themselves with (1.0 has none).
    Like some released ones it also carries the text of librknnrt, which must not be taken for its own version."""
    text = f"RKLLM SDK (version: {version} | target: Linux | build: 2026)" if version else "RKLLM"
    return b"\x7fELF\x00\xff\x80" + b"librknnrt version: 1.9.9 (abc@2024)\x00\xfe" + text.encode() + b"\x00\n\xff" * 9


# --- the line of a file ----------------------------------------------------------------------------------------------

@pytest.mark.parametrize("number, line", [(3, "1.x"), (4, "2.x"), (5, None), (0, None)])
def test_the_head_names_the_line_and_an_unknown_number_is_never_guessed(tmp_path, number, line):
    path = tmp_path / "m.RKLLM"
    path.write_bytes(model_bytes(number))
    model = rkllm_models.file_model(path)
    assert model is not None and (model.name, model.number, model.line) == ("m.RKLLM", number, line)


@pytest.mark.parametrize("data", [b"", b"\xda\xee\xb3\x36", b"GGUF" + bytes(60)])
def test_a_file_that_is_no_rkllm_model_is_refused_by_name(tmp_path, data):
    path = tmp_path / "m.rkllm"
    path.write_bytes(data)
    with pytest.raises(rkllm_models.NotRkllm, match="'m.rkllm' ends in .rkllm but is no RKLLM model"):
        rkllm_models.file_model(path)
    assert rkllm_models.file_model(tmp_path / "other.gguf") is None, "another kind is not read at all"


def _package(path: Path, number: int = 4, *extra: str, name: str = "m.rkllm") -> Path:
    with zipfile.ZipFile(path, "w") as zf:
        zf.writestr("deploy.sh", "#!/bin/sh\n")
        zf.writestr(name, model_bytes(number))
        for other in extra:
            zf.writestr(other, b"")
    return path


def test_a_package_names_the_model_it_installs(tmp_path):
    model = rkllm_models.package_model(_package(tmp_path / "a.zip", 3))
    assert model is not None and model.line == "1.x"
    assert rkllm_models.package_model(_package(tmp_path / "b.zip", 3, "images/inference.tar")) is None, \
        "in the container the container's own runtime counts"
    assert rkllm_models.package_model(_package(tmp_path / "c.zip", name="m.gguf")) is None
    (tmp_path / "d.zip").write_bytes(b"no zip")
    assert rkllm_models.package_model(tmp_path / "d.zip") is None


@pytest.mark.parametrize("number, runtime, refused", [
    (4, "2.0.0", False), (3, "1.3.1", False), (3, "1.1.4", False), (4, "1.3.1", True), (3, "2.0.0", True),
    (4, None, False), (9, "1.3.1", False), (4, "10.0.0", True)])
def test_only_two_known_and_different_lines_are_refused(number, runtime, refused):
    model = rkllm_models.RkllmModel("m.rkllm", number, rkllm_models.LINES.get(number))
    why = rkllm_models.runtime_refusal(model, runtime)
    assert (why is not None) is refused
    if why:
        assert f"RKLLM runtime {model.line}" in why and f"version {runtime}" in why and "Nothing was uploaded" in why


# --- the hardware probes ---------------------------------------------------------------------------------------------

def _board(tmp_path: Path, *libraries) -> Path:
    from test_hardware_probe import make_sysroot, write
    root = make_sysroot(tmp_path, "rk3588")
    for place, data in libraries:
        write(root, place, data)
    return root


RKNN = b"\x7fELF\xff\x00librknnrt version: 2.3.2 (429f97ae6b@2025-04-09T09:09:27)\x00\xff"


@POSIX
@pytest.mark.parametrize("libraries, expect, warning", [
    ((("/usr/lib/librkllmrt.so", library("2.0.0")), ("/usr/lib/librknnrt.so", RKNN)), ("2.0.0", "2.3.2"), False),
    # the loader's order: its own folder first
    ((("/usr/lib/librkllmrt.so", library("1.1.4")), ("/usr/local/lib/librkllmrt.so", library("2.0.0"))),
     ("2.0.0", None), False),
    ((("/usr/lib/librkllmrt.so", library()),), (None, None), True),   # 1.0 names no version
    ((), (None, None), False)])
def test_both_probes_read_the_versions_of_the_runtimes(tmp_path, libraries, expect, warning):
    from test_hardware_probe import PROBE_PY, PROBE_SH, available_shells, comparable, run_emitter, tool_dir
    root = _board(tmp_path, *libraries)
    bindir = tool_dir(tmp_path)
    texts = [run_emitter([sys.executable, "-I", str(PROBE_PY)], root, bindir, tmp_path)]
    texts += [run_emitter(shell.split() + [str(PROBE_SH)], root, bindir, tmp_path) for shell in available_shells()]
    for text in texts:
        values, warnings, _key = comparable(text)
        assert (values.get("RKLLM_RUNTIME_VERSION"), values.get("RKNN_RUNTIME_VERSION")) == expect
        assert ("not_determined:RKLLM_RUNTIME_VERSION" in warnings) is warning


def test_a_board_without_a_rockchip_npu_is_not_searched(tmp_path):
    from test_hardware_probe import make_sysroot, py_probe, write
    root = make_sysroot(tmp_path, "rpi5")
    write(root, "/usr/lib/librkllmrt.so", library("2.0.0"))
    assert "RKLLM_RUNTIME_VERSION" not in py_probe(root)


def test_the_probe_and_the_rule_search_the_same_folders_and_library():
    from orchestrator.runtime import hardware_probe
    assert hardware_probe.LIBRARY_FOLDERS == rkllm_models.LIBRARY_FOLDERS
    assert (rkllm_models.RUNTIME_KEY, rkllm_models.LIBRARY) == hardware_probe.ROCKCHIP_RUNTIMES[0][:2]


# --- before anything is packaged or uploaded ---------------------------------------------------------------------

def _stored(state: Path, runtime, address: str = ADDRESS) -> None:
    from orchestrator.runtime.profile import ProfileStore
    from test_preflight import changed
    ProfileStore(state).save_device(DEVICE, changed(RK3588, RKLLM_RUNTIME_VERSION=runtime), label="ROCK 5B",
                                    address=address)


def _deploy(tmp_path: Path, manager, port: int = 22, **how):
    from orchestrator.remote.address import Endpoint
    from orchestrator.runtime.device.person_steps import deploy_build
    framework = SimpleNamespace(config=SimpleNamespace(user_state_dir=str(tmp_path / "state")))
    return deploy_build(framework, manager, Endpoint(ADDRESS, port), "radxa", output_dir=tmp_path, via="cli",
                        actor="cli", **how)


@pytest.mark.parametrize("port", [22, 2222])
def test_a_build_of_the_other_line_is_refused_before_it_is_packaged(tmp_path, port):
    from orchestrator.utils.next_steps import steps_of
    _stored(tmp_path / "state", "1.3.1", ADDRESS if port == 22 else f"{ADDRESS}:{port}")
    model = tmp_path / "m.rkllm"
    model.write_bytes(model_bytes(4))
    manager = Manager()
    done = _deploy(tmp_path, manager, port, source=str(model), profile="Rockchip", runtime=False)
    assert manager.made == [] and manager.deployed == []
    assert "needs an RKLLM runtime 2.x" in str(done.package_error) and "1.3.1" in str(done.package_error)
    assert getattr(done.package_error, "code") == "not_supported"
    (step,) = steps_of(done.package_error)
    assert (step.id, dict(step.values)) == ("board.probe", {"host": ADDRESS, "user": "radxa"})
    model.write_bytes(model_bytes(3))   # the board's own line goes on
    done = _deploy(tmp_path, manager, port, source=str(model), profile="Rockchip", runtime=False)
    assert done.package_error is None and len(manager.made) == len(manager.deployed) == 1


def test_a_docker_deploy_finds_the_stored_board_on_another_ssh_port_too(tmp_path):
    from test_docker_offer import _docker_package
    from orchestrator.runtime.profile import ProfileStore
    ProfileStore(tmp_path / "state").save_device(DEVICE, _profile(RAM_TOTAL_MB=980), label="ZERO 3W",
                                                 address=f"{ADDRESS}:2222")
    manager = Manager()
    done = _deploy(tmp_path, manager, 2222, package=_docker_package(tmp_path / "with_images.zip"))
    assert "about 1 GB of memory" in str(done.package_error) and manager.deployed == []


def _real_manager(tmp_path: Path):
    from orchestrator.Core.deployment_manager import DeploymentManager
    return DeploymentManager(SimpleNamespace(config=SimpleNamespace(user_state_dir=str(tmp_path / "state"))))


def test_every_deploy_of_a_finished_package_is_refused_before_the_board_is_contacted(tmp_path, monkeypatch):
    from orchestrator.Core import deployment_manager
    monkeypatch.setattr(deployment_manager, "_BoardSession",
                        lambda *a, **k: pytest.fail("the board was contacted"), raising=True)
    _stored(tmp_path / "state", "2.0.0")
    result = _real_manager(tmp_path).deploy_package(_package(tmp_path / "a.zip", 3), ADDRESS, "radxa")
    assert not result.success and result.device_state == "ok" and "needs an RKLLM runtime 1.x" in result.reason
    with zipfile.ZipFile(tmp_path / "b.zip", "w") as zf:
        zf.writestr("m.rkllm", b"no model at all")
    result = _real_manager(tmp_path).deploy_package(tmp_path / "b.zip", ADDRESS, "radxa")
    assert not result.success and "is no RKLLM model" in result.reason


def test_an_ai_is_refused_before_the_person_is_asked(make_framework, monkeypatch):
    import test_deploy_tools as dt
    from orchestrator.tools.registry import ToolError
    from orchestrator.tools.policy import ToolPolicy
    fw = make_framework()
    fw.tool_registry.policy_store.replace(ToolPolicy(configured=True,
                                                     reviewed=[s.name for s in fw.tool_registry.list()]))
    device, _key = dt.trust(fw, host=ADDRESS)
    _stored(dt.state(fw), "1.3.1")
    out = Path(fw.resolve_path(fw.config.get("output_dir", "output")))
    out.mkdir(parents=True, exist_ok=True)
    pkg = dt.package(fw, dt.build(fw))
    _package(next(out.rglob(pkg["name"])), 4)   # the package now carries an RKLLM model
    confirm = dt.asking(True)
    with pytest.raises(ToolError) as refused:
        dt.call(fw, "deploy_to_device", {"package_id": pkg["package_id"], "device_id": device.device_id},
                confirm=confirm)
    error = refused.value
    assert error.blocker == "runtime_other_line" and error.field == "package_id" and confirm.asked == []
    assert "needs an RKLLM runtime 2.x" in str(error) and ADDRESS not in str(error)


# --- deploy.sh on the board ------------------------------------------------------------------------------------------

def _run_lines(tmp_path: Path, number: int, *libraries, **env):
    """The lines of deploy.sh as the board's sh runs them, with the library folders below a folder of the test."""
    root = tmp_path / "board"
    for place, data in libraries:
        path = root / place.lstrip("/")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    text = "\n".join(["set -e", *rkllm_models.deploy_sh_lines(
        rkllm_models.RkllmModel("m.rkllm", number, rkllm_models.LINES.get(number))), "echo installing"])
    for folder in rkllm_models.LIBRARY_FOLDERS:
        text = text.replace(f" {folder}/{rkllm_models.LIBRARY}", f" {root}{folder}/{rkllm_models.LIBRARY}")
    return subprocess.run(["sh", "-c", text], env={"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8", **env},
                          capture_output=True, text=True, timeout=60)


@POSIX
def test_deploy_sh_stops_when_only_a_runtime_of_the_other_line_is_there(tmp_path):
    done = _run_lines(tmp_path, 4, ("/usr/lib/librkllmrt.so", library("1.3.1")))
    assert done.returncode == 1 and "installing" not in done.stdout
    assert "needs an RKLLM runtime 2.x, and this board has 1.3.1" in done.stderr and "llm" not in \
        done.stderr.replace("librkllmrt", "").replace(str(tmp_path), ""), "no command of the framework on a board"


@POSIX
@pytest.mark.parametrize("number, libraries, words", [
    (4, (("/usr/lib/librkllmrt.so", library("1.3.1")), ("/usr/lib64/librkllmrt.so", library("2.0.0"))),
     "RKLLM runtime of this board: 2.0.0"),
    (3, (("/usr/lib/librkllmrt.so", library("1.1.4")),), "RKLLM runtime of this board: 1.1.4"),
    (4, (("/usr/lib/librkllmrt.so", library()),), "cannot be read"),
    (4, (), "none was found"),
    (9, (("/usr/lib/librkllmrt.so", library("1.3.1")),), "not known (number 9)")])
def test_deploy_sh_goes_on_with_a_runtime_that_fits_or_is_not_known(tmp_path, number, libraries, words):
    done = _run_lines(tmp_path, number, *libraries)
    assert done.returncode == 0, done.stderr
    assert words in done.stdout and done.stdout.endswith("installing\n") and done.stderr == ""


@POSIX
def test_a_runtime_in_another_folder_is_named_to_deploy_sh(tmp_path):
    own = tmp_path / "my runtime" / "librkllmrt.so"
    own.parent.mkdir()
    own.write_bytes(library("2.0.0"))
    done = _run_lines(tmp_path, 4, ("/usr/lib/librkllmrt.so", library("1.3.1")), RKLLM_RUNTIME=str(own))
    assert done.returncode == 0 and f"2.0.0, {own}" in done.stdout


def test_a_package_checks_the_runtime_before_it_installs_the_model(tmp_path):
    from orchestrator.Core.deployment_manager import DeployError
    from test_deploy_docker_model import script_of
    manager = _real_manager(tmp_path)
    model = tmp_path / "m.rkllm"
    model.write_bytes(model_bytes(4))
    script = manager._generate_deploy_script("m.rkllm", "", False, "", {}, rkllm=rkllm_models.file_model(model))
    assert script.index("rkllm_fits") < script.index("Installing model")
    assert "Run it with an RKLLM runtime 2.x (librkllmrt" in script
    assert "rkllm_fits" not in script_of("model.gguf", docker=False)
    model.write_bytes(b"GGUF" + bytes(64))
    with pytest.raises(DeployError, match="is no RKLLM model") as refused:
        manager.create_package(model, "Rockchip", {"use_docker": False}, tmp_path / "out")
    assert refused.value.code == "invalid_value"
