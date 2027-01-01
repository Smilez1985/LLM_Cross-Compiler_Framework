"""The RKLLM runtime delivered with the model, and the probe that decides before a deploy (DESIGN round 175): the pins
and their cache (Core/rkllm_runtime.py), the package that carries the library with its licence, deploy.sh putting it
into a folder of its own (run here for real), the verdict from model, chip and runtime (Core/npu_fit.py) with the
stored probe and with a fresh one before anything is uploaded, and the switch in the CLI, the Deployment tab and the
AI's tool. Nothing is downloaded: the libraries are stand-ins. Every address is a documentation address."""

import dataclasses
import hashlib
import io
import os
import subprocess
import zipfile
from pathlib import Path
from types import SimpleNamespace

import pytest

from conftest import REPO_ROOT
from orchestrator.Core import npu_fit, rkllm_models, rkllm_runtime, rockchip_socs
from test_build_probe import RK3566, RK3588, RK3588_NO_NPU, with_soc
from test_rkllm_models import _package, _real_manager, library, model_bytes

POSIX = pytest.mark.skipif(os.name == "nt", reason="the board's scripts run on a POSIX system")
LICENCE_TEXT = b"a licence text\n"


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


@pytest.fixture
def served(monkeypatch):
    """Stand-in runtimes pinned in place of the released ones, and a downloader that hands them out."""
    from orchestrator.utils import download
    blobs = {}
    pins = {}
    for line, pin in rkllm_runtime.RUNTIMES.items():
        data = library(pin.version)
        pins[line] = dataclasses.replace(pin, size=len(data), sha256=digest(data))
        blobs[pin.library_url], blobs[pin.licence_url] = data, LICENCE_TEXT
    monkeypatch.setattr(rkllm_runtime, "RUNTIMES", pins)
    monkeypatch.setattr(rkllm_runtime, "LICENCE_SIZE", len(LICENCE_TEXT))
    monkeypatch.setattr(rkllm_runtime, "LICENCE_SHA256", digest(LICENCE_TEXT))
    asked = []

    def _download_range(self, url, part, have, size, name, progress, stop=None):
        asked.append(url)
        part.write_bytes(blobs[url])
    monkeypatch.setattr(download.PinnedDownloader, "_download_range", _download_range)
    return SimpleNamespace(asked=asked, blobs=blobs, pins=pins)


# --- the pins --------------------------------------------------------------------------------------------------------

def test_every_toolkit_version_of_the_target_has_its_runtime_and_the_other_way_round():
    from test_preflight import rockchip_sdk
    sdk = rockchip_sdk("rkllm")
    assert {line: pin.version for line, pin in rkllm_runtime.RUNTIMES.items()} == dict(zip(sdk.lines(), sdk.versions()))
    for line, pin in rkllm_runtime.RUNTIMES.items():
        assert rkllm_models.line_of(pin.version) == line and rkllm_runtime.for_toolkit(pin.version) is pin
        assert len(pin.commit) == 40 and len(pin.sha256) == 64
        assert pin.library_url.startswith("https://raw.githubusercontent.com/airockchip/rknn-llm/" + pin.commit)
    assert rkllm_runtime.for_toolkit("1.3.0") is None and rkllm_runtime.for_model(None) is None
    assert rkllm_runtime.for_model(rkllm_models.RkllmModel("m", 9, None)) is None, "an unknown line is never guessed"


def test_the_runtime_is_loaded_once_and_then_used_offline(tmp_path, served):
    pin = served.pins["2.x"]
    with pytest.raises(rkllm_runtime.RuntimeOffline, match="RKLLM runtime 2.0.0"):
        rkllm_runtime.fetch(pin, tmp_path, offline=True)
    assert served.asked == []
    folder = rkllm_runtime.fetch(pin, tmp_path)
    assert sorted(p.name for p in folder.iterdir() if not p.name.startswith(".")) == ["LICENSE", "librkllmrt.so"]
    assert served.asked == [pin.licence_url, pin.library_url]
    assert rkllm_runtime.fetch(pin, tmp_path, offline=True) == folder and len(served.asked) == 2
    (folder / "librkllmrt.so").write_bytes(b"changed")   # a copy that is not the pinned file counts as none
    with pytest.raises(rkllm_runtime.RuntimeOffline):
        rkllm_runtime.fetch(pin, tmp_path, offline=True)
    rkllm_runtime.fetch(pin, tmp_path)
    assert digest((folder / "librkllmrt.so").read_bytes()) == pin.sha256


def test_a_download_that_is_not_the_pinned_file_is_refused(tmp_path, served):
    from orchestrator.utils.download import IntegrityError
    pin = served.pins["1.x"]
    served.blobs[pin.library_url] = b"x" * pin.size
    with pytest.raises(IntegrityError):
        rkllm_runtime.fetch(pin, tmp_path)
    assert not (pin.folder(tmp_path) / "librkllmrt.so").exists()


# --- the package -----------------------------------------------------------------------------------------------------

def _model(tmp_path: Path, number: int = 4) -> Path:
    model = tmp_path / "m.rkllm"
    model.write_bytes(model_bytes(number))
    return model


@pytest.mark.parametrize("number, version", [(3, "1.3.1"), (4, "2.0.0")])
def test_a_package_carries_the_runtime_of_its_models_line_with_the_licence(tmp_path, served, number, version):
    package = _real_manager(tmp_path).create_package(_model(tmp_path, number), "Rockchip", {}, tmp_path / "out")
    with zipfile.ZipFile(package) as zf:
        names = zf.namelist()
        assert zf.read(f"runtime/rkllm/{version}/LICENSE") == LICENCE_TEXT
        assert zf.read(f"runtime/rkllm/{version}/librkllmrt.so") == library(version)
        assert f"runtime/rkllm/{version}/librkllmrt.so" in zf.read("checksums.sha256").decode()
    assert len([n for n in names if n.startswith("runtime/")]) == 2
    model = rkllm_models.package_model(package)
    assert model is not None and model.runtime == version
    for have in ("1.3.1", "2.0.0", None):
        assert rkllm_models.runtime_refusal(model, have) is None, "the board's own runtime does not matter then"


def test_a_package_without_it_when_it_is_left_out_not_known_or_no_rkllm_model(tmp_path, served):
    manager = _real_manager(tmp_path)
    left_out = manager.create_package(_model(tmp_path), "Rockchip", {}, tmp_path / "a", runtime=False)
    unknown = manager.create_package(_model(tmp_path, 9), "Rockchip", {}, tmp_path / "b")
    other = tmp_path / "m.rknn"
    other.write_bytes(b"RKNN" + bytes(60))
    vision = manager.create_package(other, "Rockchip", {}, tmp_path / "c")
    for package in (left_out, unknown, vision):
        with zipfile.ZipFile(package) as zf:
            assert not [n for n in zf.namelist() if n.startswith("runtime/")]
    assert served.asked == []


def test_a_runtime_that_cannot_be_had_makes_no_package_and_names_the_ways_on(tmp_path, served, monkeypatch):
    from orchestrator.Core.deployment_manager import DeployError
    from orchestrator.utils import locality
    from orchestrator.utils.next_steps import steps_of
    manager = _real_manager(tmp_path)
    monkeypatch.setattr(locality, "offline_mode", lambda config: True)
    with pytest.raises(DeployError, match="offline mode keeps it from being downloaded") as refused:
        manager.create_package(_model(tmp_path), "Rockchip", {}, tmp_path / "out")
    assert [s.id for s in steps_of(refused.value)] == ["settings.offline_off"]
    assert "leave the RKLLM runtime out" in refused.value.next
    monkeypatch.undo()
    served.blobs.clear()
    from orchestrator.utils.download import DownloadError, PinnedDownloader

    def down(self, *args, **kwargs):
        raise DownloadError("no route")
    monkeypatch.setattr(PinnedDownloader, "fetch", down)
    with pytest.raises(DeployError, match="could not be downloaded: no route"):
        manager.create_package(_model(tmp_path), "Rockchip", {}, tmp_path / "out")
    assert not (tmp_path / "out").exists() or list((tmp_path / "out").iterdir()) == []


# --- deploy.sh on the board ------------------------------------------------------------------------------------------

def _on_board(tmp_path: Path, package: Path, *, loader: bool = True, system: bytes = b"", **env):
    """deploy.sh of a package as the board's sh runs it, its library folders and its loader below a folder of the
    test."""
    root, there = tmp_path / "board", tmp_path / "unpacked"
    (root / "usr/lib").mkdir(parents=True, exist_ok=True)
    if system:
        (root / "usr/lib/librkllmrt.so").write_bytes(system)
    if loader:
        (root / "lib").mkdir(exist_ok=True)
        (root / "lib/ld-linux-aarch64.so.1").write_bytes(b"")
    with zipfile.ZipFile(package) as zf:
        zf.extractall(there)
    text = (there / "deploy.sh").read_text(encoding="utf-8").replace("sha256sum -c checksums.sha256", ":")
    for folder in rkllm_models.LIBRARY_FOLDERS:
        text = text.replace(f" {folder}/{rkllm_models.LIBRARY}", f" {root}{folder}/{rkllm_models.LIBRARY}")
    assert f"-e {rkllm_runtime.LOADER} " in text or "runtime/rkllm" not in text
    text = text.replace(f"-e {rkllm_runtime.LOADER} ", f"-e {root}{rkllm_runtime.LOADER} ")
    return subprocess.run(["sh", "-c", text], cwd=there, capture_output=True, text=True, timeout=60,
                          env={"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8", "HOME": str(tmp_path / "account"), **env})


@POSIX
def test_deploy_sh_puts_the_runtime_beside_the_models_and_leaves_the_boards_own_alone(tmp_path, served):
    """A board with the other line: refused before, now both lines lie side by side."""
    manager = _real_manager(tmp_path)
    models = tmp_path / "account/models"
    old = library("1.3.1")
    for number, version in ((4, "2.0.0"), (3, "1.3.1")):
        package = manager.create_package(_model(tmp_path, number), "Rockchip", {}, tmp_path / version)
        done = _on_board(tmp_path, package, system=old)
        assert done.returncode == 0, done.stderr
        own = models / f"rkllm-runtime-{version}"
        assert (own / "librkllmrt.so").read_bytes() == library(version) and (own / "LICENSE").is_file()
        assert (own / "librkllmrt.so").stat().st_mode & 0o777 == 0o644
        assert f"RKLLM runtime {version} installed: {own}" in done.stdout
        assert f'LD_LIBRARY_PATH={own} PROGRAM {models}/m.rkllm' in done.stdout
    assert (tmp_path / "board/usr/lib/librkllmrt.so").read_bytes() == old
    assert sorted(p.name for p in models.iterdir()) == ["m.rkllm", "rkllm-runtime-1.3.1", "rkllm-runtime-2.0.0"]
    again = _on_board(tmp_path, package, system=old)
    assert again.returncode == 0 and "RKLLM runtime 1.3.1 already in place (same sha256)" in again.stdout
    assert not [p for p in models.rglob("*") if p.name.endswith(".llmcf-part")]


@POSIX
def test_a_damaged_runtime_on_the_board_is_written_again(tmp_path, served):
    package = _real_manager(tmp_path).create_package(_model(tmp_path), "Rockchip", {}, tmp_path / "out")
    _on_board(tmp_path, package)
    installed = tmp_path / "account/models/rkllm-runtime-2.0.0/librkllmrt.so"
    installed.write_bytes(b"half")
    assert _on_board(tmp_path, package).returncode == 0 and installed.read_bytes() == library("2.0.0")


@POSIX
def test_a_board_that_cannot_load_it_and_a_named_library_are_checked_as_before(tmp_path, served):
    """Without the 64-bit ARM loader the package's library is of no use, and a person who names a library wants that
    one: both get the look at the board's own runtimes, which stops for the other line."""
    package = _real_manager(tmp_path).create_package(_model(tmp_path), "Rockchip", {}, tmp_path / "out")
    done = _on_board(tmp_path, package, loader=False, system=library("1.3.1"))
    assert done.returncode == 1 and "this board has 1.3.1" in done.stderr
    assert not (tmp_path / "account/models").exists(), "nothing was changed"
    named = tmp_path / "named.so"
    named.write_bytes(library("2.0.0"))
    done = _on_board(tmp_path, package, system=library("1.3.1"), RKLLM_RUNTIME=str(named))
    assert done.returncode == 0 and f"RKLLM runtime of this board: 2.0.0, {named}" in done.stdout
    assert not (tmp_path / "account/models/rkllm-runtime-2.0.0").exists() and "RK3562 or RV1126B" in done.stdout


@POSIX
def test_libraries_the_runtime_needs_and_the_board_lacks_are_named(tmp_path, served):
    tools = tmp_path / "tools"
    tools.mkdir()
    ldd = tools / "ldd"
    ldd.write_text("#!/bin/sh\nprintf '\\tlibgomp.so.1 => not found\\n\\tlibm.so.6 => /lib/libm.so.6 (0x1)\\n"
                   "\\tlibstdc++.so.6 => not found\\n'\nexit 1\n", encoding="utf-8")
    ldd.chmod(0o755)
    package = _real_manager(tmp_path).create_package(_model(tmp_path), "Rockchip", {}, tmp_path / "out")
    done = _on_board(tmp_path, package, PATH=f"{tools}:/usr/bin:/bin")
    assert done.returncode == 0, done.stderr
    assert "needs libraries this board does not have: libgomp.so.1 libstdc++.so.6" in done.stdout


# --- model, purpose and hardware -------------------------------------------------------------------------------------

@pytest.mark.parametrize("soc, runs", [
    ("rk3588", True), ("RK3588S", True), ("rk3588s2", True), ("rk3588j", True), ("rk3582", True), ("rk3576", True),
    ("rk3562", True), ("rv1126b", True), ("rk3566", False), ("rk3568", False), ("rv1126", False), ("rk35880", False),
    ("rk3399", False), ("", False)])
def test_rkllm_runs_on_its_chips_only(soc, runs):
    assert rockchip_socs.rkllm_soc(soc) is runs


def test_the_chips_agree_with_the_targets_own_list():
    from orchestrator.Core.target_manager import read_target_folders
    from orchestrator.schemas.targets import TargetCapabilities
    caps = TargetCapabilities.model_validate(
        read_target_folders(REPO_ROOT / "targets")["Rockchip"][1]["capabilities"])
    boards = caps.formats["rkllm"].boards or []
    for board in caps.formats["rknn"].boards or []:
        assert rockchip_socs.rkllm_soc(board) is (board in boards)
    for chip, variant in caps.variants.items():
        assert rockchip_socs.rkllm_soc(chip) is (variant.board in boards), chip


def test_the_source_catalogue_names_no_chip_for_rkllm_that_it_does_not_run_on():
    import yaml
    for name, path in (("project_sources.yml", ("hardware_targets", "rockchip", "rkllm_toolkit",
                                                "supported_platforms")),
                       ("detailed_project_sources.yml", ("rockchip_npu", "rkllm_toolkit", "platforms"))):
        found = yaml.safe_load((REPO_ROOT / "configs" / name).read_text(encoding="utf-8"))
        for key in path:
            found = found[key]
        assert sorted(s.lower() for s in found) == sorted(rockchip_socs.RKLLM_SOCS)


def _zip(name: str, data: bytes = b"") -> io.BytesIO:
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as zf:
        zf.writestr(name, data)
    return out


@pytest.mark.parametrize("name, data, profile, words", [
    ("m.gguf", b"GGUF", RK3566, None),                          # a language model on the CPU: every board
    ("m.rkllm", model_bytes(4), RK3566, "an LLM runs on its CPU there, so build GGUF"),
    ("m.rknn", b"RKNN", RK3566, None),                          # a vision model on the same chip's NPU
    ("m.rknn", b"RKNN", RK3588_NO_NPU, "no Rockchip NPU"),
    ("m.rkllm", model_bytes(4), RK3588_NO_NPU, "no Rockchip NPU"),
    ("m.rkllm", model_bytes(4), RK3588, None),
    ("m.rkllm", model_bytes(4), with_soc(RK3588, "rk3588s"), None),
    ("m.rkllm", b"GGUF", RK3588, "is no RKLLM model"),
    ("m.rkllm", b"GGUF", None, "is no RKLLM model")])
def test_the_verdict_follows_from_the_kind_of_model_and_the_probe(name, data, profile, words):
    why = npu_fit.package_refusal(_zip(name, data), profile)
    assert (why is None) if words is None else (why is not None and words in why), why


def test_a_build_is_checked_before_it_is_packaged(tmp_path, served):
    from orchestrator.runtime.device.person_steps import npu_refusal
    from orchestrator.runtime.profile import ProfileStore
    from orchestrator.remote.address import Endpoint
    from test_board_bundle import DEVICE
    from test_docker_offer import ADDRESS
    framework = SimpleNamespace(config=SimpleNamespace(user_state_dir=str(tmp_path)))

    def why(profile, **how):
        ProfileStore(tmp_path).save_device(DEVICE, profile, address=ADDRESS)
        return npu_refusal(framework, None, str(_model(tmp_path)), Endpoint(ADDRESS, 22), "radxa", **how)
    for docker in (False, True):
        assert "build GGUF" in str(why(RK3566, docker=docker)), "in a container too the chip decides"
    from test_preflight import board
    other = board(rkllm="1.3.1")
    assert why(other) is None, "the package brings the runtime"
    assert "needs an RKLLM runtime 2.x" in str(why(other, runtime=False))
    assert why(other, runtime=False, docker=True) is None, "the container has its own"


# --- the probe before the upload ---------------------------------------------------------------------------------

class TestTheProbeBeforeTheUpload:
    """The deploy's own session probes the board before it uploads a model for the NPU (the fake board of
    tests/test_board_deploy.py)."""

    @pytest.fixture
    def deploy(self, tmp_path, monkeypatch):
        pytest.importorskip("paramiko")
        import inspect
        import test_board_deploy as tbd
        from orchestrator.runtime import remote_probe
        from test_deployment import config
        conf = inspect.unwrap(config)(tmp_path) if "tmp_path" in inspect.signature(
            inspect.unwrap(config)).parameters else inspect.unwrap(config)()
        board = next(iter([inspect.unwrap(tbd.board)(monkeypatch)]))
        manager = inspect.unwrap(tbd.manager)(conf, board)
        state = SimpleNamespace(profile=RK3588, probed=0, manager=manager, board=board)

        def probe(session):
            state.probed += 1
            assert board.sent == 0, "the probe comes before the upload"
            if isinstance(state.profile, Exception):
                raise state.profile
            return remote_probe.RemoteProbeResult(state.profile, "sh", [])
        monkeypatch.setattr(remote_probe, "probe_over_ssh", probe)
        state.run = lambda package: manager.deploy_package(package, tbd.HOST, "radxa")
        return state

    def _stored(self, deploy):
        from orchestrator.runtime.profile import ProfileStore, device_id_for_host_key
        from orchestrator.utils import ssh_trust
        device = device_id_for_host_key(ssh_trust.fingerprint(deploy.board.key))
        store = ProfileStore(deploy.manager._state_dir())
        return store.load_device(device), store.device_info(device)

    def test_a_board_that_fits_gets_the_model_and_its_probe_is_stored(self, deploy, tmp_path):
        from test_board_deploy import HOST
        result = deploy.run(_package(tmp_path / "deploy_model_1.zip", 4))
        assert result.success and deploy.probed == 1, result.reason
        profile, info = self._stored(deploy)
        assert profile.get("SOC_MODEL") == "rk3588" and info["address"] == HOST

    def test_the_fresh_probe_refuses_what_the_board_cannot_run_and_nothing_is_uploaded(self, deploy, tmp_path):
        deploy.profile = RK3566
        result = deploy.run(_package(tmp_path / "deploy_model_1.zip", 4))
        assert not result.success and result.device_state == "ok" and "build GGUF" in result.reason
        assert deploy.board.sent == 0 and deploy.board.starts == 0 and deploy.board.files == {}

    def test_a_probe_that_fails_stops_nothing(self, deploy, tmp_path):
        from orchestrator.runtime.remote_probe import RemoteProbeError
        deploy.profile = RemoteProbeError("no answer")
        assert deploy.run(_package(tmp_path / "deploy_model_1.zip", 4)).success and deploy.probed == 1

    def test_a_model_for_the_cpu_needs_no_probe(self, deploy, tmp_path):
        assert deploy.run(_package(tmp_path / "deploy_model_1.zip", name="m.gguf")).success and deploy.probed == 0


# --- the switch in every channel -------------------------------------------------------------------------------------

def test_the_cli_hands_the_switch_to_the_package(make_framework, tmp_path, monkeypatch):
    from click.testing import CliRunner
    from orchestrator import cli
    from orchestrator.Core import deployment_manager
    seen = []

    def make(*args, runtime=True, **how):
        seen.append(runtime)
        return tmp_path / "p.zip"
    monkeypatch.setattr(deployment_manager, "make_package", make)
    framework = make_framework()
    monkeypatch.setattr(cli.FrameworkContext, "require_framework", lambda self: framework)
    monkeypatch.setattr(cli.FrameworkContext, "deployment_manager", object(), raising=False)
    monkeypatch.setattr(cli.FrameworkContext, "framework_manager", framework, raising=False)
    monkeypatch.setattr(cli, "_output_dir", lambda ctx: tmp_path)
    for option in ([], ["--runtime"], ["--no-runtime"]):
        command = cli.deploy.commands["package"]
        result = CliRunner().invoke(command, ["x", "--profile", "Rockchip", *option],
                                    obj=cli.FrameworkContext.__new__(cli.FrameworkContext))
        assert result.exit_code == 0, result.output
    assert seen == [True, True, False]


def test_make_package_names_the_switch_only_when_it_is_off(tmp_path):
    from orchestrator.Core.deployment_manager import make_package
    calls = []
    manager = SimpleNamespace(create_package=lambda *a, **how: calls.append(how) or tmp_path)
    for runtime in (True, False):
        make_package(manager, None, str(_model(tmp_path)), "Rockchip", False, tmp_path, runtime=runtime)
    assert calls == [{}, {"runtime": False}]


def test_the_ai_sees_the_runtime_in_the_question_and_can_leave_it_out(make_framework, served):
    import json
    import test_deploy_tools as dt
    from orchestrator.tools.policy import ToolPolicy
    fw = make_framework()
    fw.tool_registry.policy_store.replace(ToolPolicy(configured=True,
                                                     reviewed=[s.name for s in fw.tool_registry.list()]))
    artifact = dt.build(fw)
    out = Path(fw.resolve_path(fw.config.get("output_dir", "output")))
    (gguf,) = out.rglob("*.gguf")
    gguf.with_suffix(".rkllm").write_bytes(model_bytes(4))
    gguf.unlink()
    manifest = gguf.parent / "build_info.json"
    data = json.loads(manifest.read_text(encoding="utf-8"))
    data["primary"] = gguf.with_suffix(".rkllm").name
    manifest.write_text(json.dumps(data), encoding="utf-8")
    for include in (True, False):
        confirm = dt.asking(True)
        started = dt.call(fw, "create_deploy_package", {"artifact_id": artifact, "include_runtime": include},
                          confirm=confirm)
        job = dt.wait_job(fw, started.job_id)
        assert job.state == "done", job.error
        package = next(out.rglob(job.result["name"]))
        model = rkllm_models.package_model(package)
        assert model is not None and model.runtime == ("2.0.0" if include else None)
        assert ("RKLLM runtime" in str(confirm.asked)) is include
        package.unlink()


class TestTheDeploymentTab:

    @pytest.fixture
    def tab(self):
        pytest.importorskip("PySide6")
        import test_deploy_parity
        classes = [c for c in vars(test_deploy_parity).values() if isinstance(c, type) and hasattr(c, "package_window")]
        return classes[0]()

    def test_the_box_is_ticked_and_decides_about_the_runtime(self, qapp, tab, make_framework, tmp_path, monkeypatch):
        import inspect
        import test_deploy_parity
        from orchestrator.gui import plain
        from test_deploy_parity import a_build
        monkeypatch.setattr(plain, "message", lambda *a, **k: None, raising=False)
        framework = inspect.unwrap(test_deploy_parity.window_framework)(make_framework, tmp_path)
        inspect.unwrap(test_deploy_parity.told)(monkeypatch)
        win, calls = tab.package_window(framework, monkeypatch, lambda start: start)
        try:
            tab.select_build(win, a_build(tmp_path / "b"))
            win.cb_profiles.setCurrentIndex(win.cb_profiles.findText("Rockchip"))
            assert win.chk_runtime.isChecked() and "1.x or 2.x" in win.chk_runtime.toolTip()
            win._on_package()
            win.chk_runtime.setChecked(False)
            win._on_package()
            assert ["runtime" in extra for *_rest, extra in calls] == [False, True]
            assert calls[1][-1]["runtime"] is False
        finally:
            win.deleteLater()
