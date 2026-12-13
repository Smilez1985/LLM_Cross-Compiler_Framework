"""
This computer's largest model per format in the module wizard (DESIGN, Ditto as the pilot in the module wizard, step
3b; the maintainer's decision of 2026-11-28: no model is chosen in the wizard, so each format shows the largest model
this computer can make in it). Core/build_resources.largest_model searches the pre-build check (check) by size, so
the numbers are the build's own: the conversion's memory (disk_plan.host_fit), the disk rule (disk_plan.check_disk)
and, for a format that quantizes on the GPU, the graphics memory (disk_plan.gpu_fit); without this computer's
hardware probe it is unknown, and a calibration layer by layer follows the layer size, not the parameter count.
"""

from collections import namedtuple
from types import SimpleNamespace

from orchestrator.Core.build_resources import largest_model

GIB = 1024 ** 3
Usage = namedtuple("Usage", "total used free")


def roomy(_path):
    return Usage(100_000 * GIB, 0, 100_000 * GIB)


def hardware(ram_gib):
    return SimpleNamespace(ram_total=ram_gib * GIB, gpus=[])


def largest(tmp_path, **kw):
    kw.setdefault("disk_usage", roomy)
    return largest_model(cache_dir=tmp_path / "cache", output_dir=tmp_path / "out", **kw)


def test_a_cpu_format_is_set_by_the_memory_of_the_conversion(tmp_path):
    found = largest(tmp_path, fmt="rkllm", quantization="w8a8", hardware=hardware(64))
    expected = 0.85 * 64 * GIB / 5          # an export loads the model at 2.5 x its 16-bit size
    assert found.limit == "memory" and abs(found.parameters - expected) / expected < 0.002
    assert found.gpu is None and found.disk > found.memory


def test_the_disk_sets_it_when_it_is_smaller(tmp_path):
    small = lambda _p: Usage(200 * GIB, 150 * GIB, 50 * GIB)  # noqa: E731
    found = largest(tmp_path, fmt="rkllm", quantization="w8a8", hardware=hardware(512), disk_usage=small)
    assert found.limit == "disk" and 0 < found.parameters < found.memory


def test_a_gpu_format_is_set_by_the_graphics_memory(tmp_path):
    found = largest(tmp_path, fmt="exl2", quantization="int4", hardware=hardware(256), vram=24 * GIB,
                    quantize_on="gpu", gpu_memory="model")
    expected = (0.95 * 24 * GIB - GIB) / 2.2   # the whole model at 16 bit plus a tenth, plus the GPU's own memory
    assert found.limit == "gpu" and abs(found.parameters - expected) / expected < 0.002


def test_layer_by_layer_is_not_a_parameter_count_and_without_a_gpu_nothing_fits(tmp_path):
    with_gpu = largest(tmp_path, fmt="awq", quantization="int4", hardware=hardware(64), vram=24 * GIB,
                       quantize_on="gpu", gpu_memory="layer")
    assert with_gpu.layer and with_gpu.gpu is None and with_gpu.limit == "memory"
    without = largest(tmp_path, fmt="awq", quantization="int4", hardware=hardware(64), quantize_on="gpu",
                      gpu_memory="layer")
    assert without.parameters == 0 and without.limit == "gpu"


def test_without_the_hardware_probe_it_is_unknown(tmp_path):
    found = largest(tmp_path, fmt="rkllm", quantization="w8a8", hardware=None)
    assert found.parameters is None and found.limit is None and not found.hardware_known
    no_ram = largest(tmp_path, fmt="rkllm", quantization="w8a8", hardware=SimpleNamespace(ram_total=None, gpus=[]))
    assert no_ram.memory is None and no_ram.parameters is None


def test_a_failed_probe_says_why_and_runs_again_only_when_asked(monkeypatch):
    from orchestrator.Core import build_plan
    from orchestrator.runtime import hardware as runtime_hardware
    calls = []

    def fails():
        calls.append("probe")
        raise RuntimeError("nvidia-smi timed out")
    monkeypatch.setattr(runtime_hardware, "detect_profile", fails)
    monkeypatch.setattr(build_plan, "_HARDWARE", {})
    assert build_plan.host_profile(None) is None and build_plan.host_probe_error() == "nvidia-smi timed out"
    monkeypatch.setattr(runtime_hardware, "detect_profile", lambda: calls.append("again") or "profile")
    assert build_plan.probe_host_again(None) == "profile" and calls == ["probe", "again"]
    assert build_plan.host_probe_error() == ""
    assert build_plan.host_profile(None) == "profile" and calls == ["probe", "again"], "kept for a minute"


def test_the_build_service_names_why_it_is_unknown(monkeypatch, tmp_path):
    from orchestrator.Core import build_plan
    from orchestrator.Core.build_service import BuildService
    monkeypatch.setattr(build_plan, "_HARDWARE", {"error": "no memory reading"})
    service = BuildService.__new__(BuildService)
    service.framework = SimpleNamespace(config=SimpleNamespace(get=lambda key, default=None: str(tmp_path / key)))
    monkeypatch.setattr(service, "disk_usage", roomy, raising=False)
    monkeypatch.setattr(BuildService, "host_hardware", lambda self: None)
    monkeypatch.setattr(BuildService, "disk_ledger", lambda self: None)
    found = service.largest_model({"id": "rkllm", "default_quantization": "w8a8"})
    assert found.parameters is None and found.problem == "no memory reading"
