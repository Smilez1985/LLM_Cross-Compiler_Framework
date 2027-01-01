#!/usr/bin/env python3
"""
LLM Cross-Compiler Framework - the pre-flight check before a build (DESIGN, "Build pipeline and target modules": a
build that cannot succeed stops before it starts).

`check` compares what the hardware probes found with what the build and the target's SDK need, and returns a
`Preflight`: its findings (each one stops the build or is a warning, with what was found, what is needed and what to
do), what was compared and what could not be compared. It is pure: the build service (Core/build_service.py
`BuildService.preflight_for`) gathers the inputs and runs it at every build start, in the build plan of an AI caller's
question (Core/build_plan.py) and for `llm-cli build preflight` and the Builder's Pre-flight check button.

Two probes, each for what it can tell, and the lessons of earlier failed builds:
- this computer (only a GPU build): the CUDA version of the target's GPU image (`gpu_image`) against the CUDA version
  the NVIDIA driver reports (NVIDIA_DRIVER_CUDA_MAX: the driver's place in NVIDIA's compatibility matrix). A newer
  CUDA major version than the driver supports stops (the CUDA runtime refuses a driver of an older major version);
  a newer minor version of the same major is a warning (minor version compatibility); no NVIDIA GPU with a working
  driver and a target without a GPU image are warnings (the build runs on the CPU).
- the board's probe (the board the build is for): the format's `sdk:` declaration of the target's capabilities
  (schemas/targets.py SdkNeeds). The NPU driver below its minimum stops, below the recommended version it is a
  warning; the board's runtime older than the toolkit (or of another major version) is a warning.

- Ditto's archive (Core/build_lessons.py): each lesson of an earlier build with the same target, format, quantization
  and target pins that failed with a cause of the self-healing pattern library is a warning that names the cause and
  the library's step (DESIGN round 145).

Only what makes the build or its result fail for certain stops; a value a probe does not have is listed as not checked,
never guessed. Probe values are untrusted: only versions that parse as numbers are compared and shown.

What the build service refuses outright before this check (the NPU missing in the board's probe, RKLLM on another SoC
or on a build computer that is not x86_64, a probe of another board, a GPU build under Podman:
build_formats.format_refusal and BuildService._validated) is not repeated here.
"""

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Tuple

from orchestrator.runtime.catalog import version_tuple
from orchestrator.utils.said import joined, say

# The closed codes of a finding: the facts catalogue's warning preflight_error names one of them as its `check`
STOP_CODES = ("cuda_driver", "npu_driver")
WARNING_CODES = ("cuda_minor", "no_nvidia_gpu", "no_gpu_image", "npu_driver_old", "npu_runtime", "known_failure")
CODES = STOP_CODES + WARNING_CODES

# Where a finding was found (Finding.where)
THIS_COMPUTER = "this computer"
THE_BOARD = "the board"
EARLIER_BUILDS = "earlier builds"
_WHERE = {THIS_COMPUTER: "chk.at.computer", THE_BOARD: "chk.at.board", EARLIER_BUILDS: "chk.at.earlier"}

_CUDA_ARG = re.compile(r"^\s*ARG\s+CUDA_VERSION\s*=\s*\"?(\d{1,2}\.\d{1,3}(?:\.\d{1,3})?)\"?\s*$", re.MULTILINE)
_CUDA_IMAGE = re.compile(r"^\s*FROM\s+(?:--\S+\s+)*\S*nvidia/cuda:(\d{1,2}\.\d{1,3}(?:\.\d{1,3})?)", re.MULTILINE |
                         re.IGNORECASE)
_VERSION = re.compile(r"^\d{1,3}(\.\d{1,5}){0,3}$")


@dataclass(frozen=True)
class Finding:
    """One result of the check: `code` (CODES), whether it stops the build, where the fact was found (this computer or
    the board), what was found and what is needed (`message`) and what to do (`next`)."""
    code: str
    stop: bool
    where: str
    message: str
    next: str

    def line(self) -> str:
        where = say(_WHERE[self.where]) if self.where in _WHERE else self.where
        return say("chk.line.stop" if self.stop else "chk.line.warning", where=where,
                   text=joined([self.message, self.next]))

    def as_dict(self) -> Dict[str, Any]:
        return {"code": self.code, "stop": self.stop, "where": self.where, "message": self.message, "next": self.next}


@dataclass
class Preflight:
    """The result of the pre-flight check: the findings, what was compared (`checked`) and what could not be compared,
    with how to get it (`unchecked`)."""
    findings: List[Finding] = field(default_factory=list)
    checked: List[str] = field(default_factory=list)
    unchecked: List[str] = field(default_factory=list)

    def stops(self) -> List[Finding]:
        return [f for f in self.findings if f.stop]

    def warnings(self) -> List[Finding]:
        return [f for f in self.findings if not f.stop]

    @property
    def stopped(self) -> bool:
        return bool(self.stops())

    def stop_codes(self) -> List[str]:
        return sorted({f.code for f in self.stops()})

    def verdict(self) -> str:
        """stopped, warnings or passed."""
        return "stopped" if self.stopped else "warnings" if self.findings else "passed"

    def summary(self) -> str:
        if self.stopped:
            n = len(self.stops())
            return say("chk.stopped_one" if n == 1 else "chk.stopped", n=n)
        if self.findings:
            return say("chk.passed_warnings")
        if self.checked:
            return say("chk.passed")
        return say("chk.nothing")

    def lines(self) -> List[str]:
        """The summary, every finding (stops first), what was compared and what was not."""
        out = [self.summary()]
        out += [f.line() for f in self.stops()] + [f.line() for f in self.warnings()]
        if self.checked:
            out.append(say("chk.compared", what=joined(self.checked, by="semicolon")))
        out += [say("chk.unchecked", what=u) for u in self.unchecked]
        return out

    def notes(self, overridden: bool = False) -> List[str]:
        """What a started build keeps in its warnings: every warning, and the stops the person overrode."""
        kept = [f"Pre-flight check: {f.message}" for f in self.warnings()]
        if overridden:
            kept = [f"Pre-flight check overridden by the person: {f.message}" for f in self.stops()] + kept
        return kept

    def as_dict(self) -> Dict[str, Any]:
        return {"verdict": self.verdict(), "summary": self.summary(),
                "findings": [f.as_dict() for f in self.stops() + self.warnings()],
                "checked": list(self.checked), "unchecked": list(self.unchecked)}


@dataclass(frozen=True)
class GpuImage:
    """The target's GPU image: whether it has one (Dockerfile.gpu) and the CUDA version it builds with (None: no CUDA
    found in it, or not readable), with where that version came from."""
    present: bool
    cuda: Optional[str] = None
    source: str = ""


def gpu_image(target_folder: Optional[Path], build_args: Optional[Mapping[str, Any]] = None) -> GpuImage:
    """The CUDA version of a target's GPU image: a CUDA_VERSION in target.yml docker.build_args (what the build passes
    to the image build), else the Dockerfile.gpu default (ARG CUDA_VERSION=...), else the tag of an nvidia/cuda base
    image. GpuImage(False) when the target has no Dockerfile.gpu (the build then uses its CPU Dockerfile)."""
    if target_folder is None:
        return GpuImage(False)
    path = Path(target_folder) / "Dockerfile.gpu"
    if not path.is_file() or path.is_symlink():
        return GpuImage(False)
    arg = str((build_args or {}).get("CUDA_VERSION") or "").strip()
    if re.fullmatch(r"\d{1,2}\.\d{1,3}(\.\d{1,3})?", arg):
        return GpuImage(True, arg, say("chk.source.args"))
    try:
        text = path.read_text(encoding="utf-8", errors="replace")[:200_000]
    except OSError:
        return GpuImage(True)
    match = _CUDA_ARG.search(text)
    if match:
        return GpuImage(True, match.group(1), "Dockerfile.gpu")
    match = _CUDA_IMAGE.search(text)
    if match:
        return GpuImage(True, match.group(1), say("chk.source.base"))
    return GpuImage(True)


def _version(value: Any) -> Optional[str]:
    """A probe or declared version that is plainly a number (digits and dots), else None (never shown or compared)."""
    text = str(value or "").strip().lstrip("vV")
    return text if _VERSION.fullmatch(text) else None


def _major_minor(value: str) -> Tuple[int, ...]:
    parts = version_tuple(value) or (0,)
    return tuple(parts[:2]) + (0,) * (2 - len(parts[:2]))


def _get(profile: Any, key: str) -> Optional[str]:
    get = getattr(profile, "get", None)
    return get(key) if callable(get) else None


def _needs_root(profile: Any, key: str) -> bool:
    warnings = getattr(profile, "warnings", None)
    try:
        listed = warnings() if callable(warnings) else (warnings or [])
    except Exception:  # noqa: BLE001 - a profile without warnings
        listed = []
    return f"needs_root:{key}" in list(listed or [])


def _nvidia_gpus(profile: Any) -> List[Dict[str, str]]:
    """The NVIDIA GPUs whose driver answered (seen by nvidia-smi); a GPU seen only on the PCI bus has no driver."""
    gpus = getattr(profile, "gpus", None)
    found = gpus() if callable(gpus) else []
    return [g for g in found if g.get("VENDOR") == "nvidia" and g.get("SOURCE") != "sysfs"]


# --- this computer: a GPU build -----------------------------------------------------------------------------------

def _host_findings(result: Preflight, host: Any, image: GpuImage) -> None:
    if not image.present:
        result.findings.append(Finding(
            "no_gpu_image", False, THIS_COMPUTER,
            say("chk.no_gpu_image"),
            say("chk.next.no_gpu_image")))
        return
    if host is None:
        result.unchecked.append(say("chk.not.host"))
        return
    nvidia = _nvidia_gpus(host)
    if not nvidia:
        result.findings.append(Finding(
            "no_nvidia_gpu", False, THIS_COMPUTER,
            say("chk.no_nvidia"),
            say("chk.next.no_nvidia")))
        return
    if image.cuda is None:
        result.unchecked.append(say("chk.not.image"))
        return
    driver_cuda = _version(_get(host, "NVIDIA_DRIVER_CUDA_MAX"))
    if driver_cuda is None:
        result.unchecked.append(say("chk.not.driver_cuda", cuda=image.cuda))
        return
    result.checked.append(say("chk.did.cuda", driver=driver_cuda, cuda=image.cuda))
    need, have = _major_minor(image.cuda), _major_minor(driver_cuda)
    if need[0] > have[0]:
        result.findings.append(Finding(
            "cuda_driver", True, THIS_COMPUTER,
            say("chk.cuda_driver", driver=driver_cuda, cuda=image.cuda, source=image.source, need=need[0],
                have=have[0]),
            say("chk.next.cuda_driver", major=need[0], minor=need[1])))
    elif need > have:
        result.findings.append(Finding(
            "cuda_minor", False, THIS_COMPUTER,
            say("chk.cuda_minor", driver=driver_cuda, cuda=image.cuda),
            say("chk.next.cuda_minor", major=need[0], minor=need[1])))


# --- the board: what the format's SDK needs -------------------------------------------------------------------------

def _board_findings(result: Preflight, fmt: str, sdk: Any, board: Any, board_name: str) -> None:
    toolkit = getattr(sdk, "toolkit", "") or say("chk.toolkit")
    version = _version(getattr(sdk, "version", None))
    label = fmt.upper()
    if board is None:
        what = [k for k in (getattr(sdk, "driver_key", None), getattr(sdk, "runtime_key", None)) if k]
        if what:
            result.unchecked.append(
                say("chk.not.board", board=board_name, format=label))
        return
    driver_key = getattr(sdk, "driver_key", None)
    if driver_key:
        driver = _version(_get(board, driver_key))
        minimum = _version(getattr(sdk, "driver_min", None))
        recommended = _version(getattr(sdk, "driver_recommended", None))
        if driver is None:
            why = (say("chk.why.root") if _needs_root(board, driver_key)
                   else say("chk.why.not_found"))
            result.unchecked.append(say("chk.not.npu", board=board_name, why=why, format=label))
        else:
            result.checked.append(say("chk.did.npu", driver=driver, board=board_name, format=label))
            have = version_tuple(driver) or (0,)
            if minimum and have < (version_tuple(minimum) or (0,)):
                result.findings.append(Finding(
                    "npu_driver", True, THE_BOARD,
                    say("chk.npu_driver", board=board_name, driver=driver, format=label, minimum=minimum),
                    say("chk.next.npu_driver", minimum=minimum, recommended=recommended or minimum)))
            elif recommended and have < (version_tuple(recommended) or (0,)):
                result.findings.append(Finding(
                    "npu_driver_old", False, THE_BOARD,
                    say("chk.npu_driver_old", board=board_name, driver=driver, recommended=recommended),
                    say("chk.next.npu_driver_old", recommended=recommended)))
    runtime_key = getattr(sdk, "runtime_key", None)
    if runtime_key and version:
        runtime = _version(_get(board, runtime_key))
        name = str(getattr(sdk, "runtime_name", "") or "runtime")
        from orchestrator.Core import rkllm_runtime
        if runtime_key == rkllm_runtime.RUNTIME_KEY and rkllm_runtime.for_toolkit(version) is not None:
            # the package brings this runtime in a folder of its own: what the board has does not matter
            result.checked.append(say("chk.did.runtime_brought", name=name, version=version))
            return
        if runtime is None:
            result.unchecked.append(say("chk.not.runtime", name=name, board=board_name, toolkit=toolkit,
                                        version=version))
            return
        result.checked.append(say("chk.did.runtime", name=name, runtime=runtime, board=board_name, toolkit=toolkit,
                                  version=version))
        have, need = version_tuple(runtime) or (0,), version_tuple(version) or (0,)
        if have[0] != need[0] or _major_minor(runtime) < _major_minor(version):
            # the board's runtime may belong to another line of the toolkit the build can choose
            other = next((v for v in getattr(sdk, "versions", list)()
                          if v != version and (version_tuple(v) or (0,))[0] == have[0]), None)
            result.findings.append(Finding(
                "npu_runtime", False, THE_BOARD,
                say("chk.npu_runtime", name=name, board=board_name, runtime=runtime, toolkit=toolkit, version=version,
                    least='.'.join(str(p) for p in _major_minor(version))),
                say("chk.next.npu_runtime_line", name=name, toolkit=toolkit, other=other,
                    line=f"{have[0]}.x") if other else say("chk.next.npu_runtime", name=name)))


def check(*, fmt: str, board_name: Optional[str] = None, use_gpu: bool = False, sdk: Any = None,
          board_profile: Any = None, host_profile: Any = None, image: Optional[GpuImage] = None,
          lessons: Optional[List[Any]] = None, lessons_unchecked: str = "") -> Preflight:
    """The pre-flight check of one build. `fmt`: the format; `board_name`: the board's id or label for the texts;
    `use_gpu`: a GPU build (this computer's GPU is passed into the build); `sdk`: the format's SdkNeeds (None: nothing
    of the board is compared); `board_profile`: the board's probe (a HardwareProfile, None: none stored);
    `host_profile`: this computer's probe (None: not probed); `image`: the target's GPU image (gpu_image);
    `lessons`: the lessons of earlier failed builds with the same fingerprint (Core/build_lessons.py Lesson; None: not
    looked at, with `lessons_unchecked` saying why)."""
    result = Preflight()
    fid = str(fmt or "").strip().lower()
    shown = str(board_name) if board_name else say("chk.board")
    if use_gpu:
        _host_findings(result, host_profile, image or GpuImage(False))
    if sdk is not None:
        _board_findings(result, fid, sdk, board_profile, shown)
    _lesson_findings(result, lessons, lessons_unchecked)
    return result


def _lesson_findings(result: Preflight, lessons: Optional[List[Any]], unchecked: str) -> None:
    """Each lesson of an earlier failed build with the same fingerprint is a warning that names it and the pattern
    library's step (DESIGN round 145: a failure must not happen a second time; the person decides, the build is not
    stopped, since the cause may be gone)."""
    if lessons is None:
        if unchecked:
            result.unchecked.append(unchecked)
        return
    result.checked.append(say("chk.did.lessons"))
    for lesson in lessons:
        result.findings.append(Finding("known_failure", False, EARLIER_BUILDS, lesson.text(),
                                       say("chk.next.lesson")))


__all__ = ["CODES", "EARLIER_BUILDS", "Finding", "GpuImage", "Preflight", "STOP_CODES", "THE_BOARD", "THIS_COMPUTER",
           "WARNING_CODES", "check", "gpu_image"]
