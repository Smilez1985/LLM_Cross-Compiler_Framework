#!/usr/bin/env python3
"""
Machine-readable target capabilities (the `capabilities:` block of a target's target.yml), and the `runtime:`
block: what the build recipe planned for the target's device runtime (a record, never an input to a build).

One place says which boards a target has, which formats it can produce for which board, which
quantizations each format accepts and what calibration data it needs. GUI, CLI, the build service,
Ditto and the MCP server derive their choices and their request validation from it.
"""

import re
from enum import Enum
from typing import Annotated, Dict, List, Literal, Optional, Tuple, get_args

from pydantic import BaseModel, ConfigDict, Field, model_validator

from orchestrator.tools.output import Untrusted, UntrustedText
from orchestrator.utils.said import joined, say

# Labels, notes and board descriptions are free text from target.yml, which a community target pack installs: they
# are marked as external text (UntrustedText), so tool results clean, cap and mark them like a pack's other texts.

class SupportLevel(str, Enum):
    OFFICIAL = "official"          # maintained and tested by the project
    COMMUNITY = "community"        # contributed; works for its maintainers, use at your own risk
    EXPERIMENTAL = "experimental"  # incomplete or unverified


class BoardInfo(BaseModel):
    model_config = ConfigDict(extra="forbid")

    label: Annotated[str, Untrusted(200)]
    cpu: Optional[Annotated[str, Untrusted(200)]] = None
    ram_max_gb: Optional[float] = Field(default=None, gt=0)
    npu: Optional[Annotated[str, Untrusted(200)]] = None
    gpu: Optional[Annotated[str, Untrusted(200)]] = None
    examples: List[Annotated[str, Untrusted(200)]] = Field(default_factory=list)


class BoardVariant(BaseModel):
    """A chip with no board of its own that a board of the target serves (`capabilities.variants.<chip>`), or another
    name of a board's chip, as a maker's own kernel writes it (sun60iw2p1 is the sun60i-a733): the board it
    uses, its label in a board list, why that board serves it and where that comes from. Choosing the chip chooses the
    board; a build for it runs and is recorded as that board."""
    model_config = ConfigDict(extra="forbid")

    board: str = Field(min_length=1, max_length=64)
    label: Annotated[str, Untrusted(200)]
    reason: Annotated[str, Untrusted(500)]
    source: Optional[Annotated[str, Untrusted(300)]] = None


_DOTTED_VERSION = r"^\d{1,3}(\.\d{1,4}){1,3}$"
_PROBE_KEY = r"^[A-Z][A-Z0-9_]{1,47}$"
_SDK_NAME = r"^[A-Za-z0-9][A-Za-z0-9 ._+-]{0,39}$"   # a closed name: it reaches an AI's refusal text


# A line of a toolkit's versions: a major version whose models only that major version's runtime loads ("2.x").
_TOOLKIT_LINE = re.compile(r"^(\d{1,3})(?:\.x)?$", re.IGNORECASE | re.ASCII)


def toolkit_line(version: str) -> str:
    """The line of a toolkit version: "2.0.0" is "2.x"."""
    return f"{str(version).split('.', 1)[0]}.x"


def toolkit_name(toolkit: Optional[Dict[str, str]]) -> Optional[str]:
    """A build's chosen toolkit {name, line, version} in words ("RKLLM-Toolkit 1.3.1"), None without a choice."""
    return f"{toolkit['name']} {toolkit['version']}" if toolkit else None


class SdkVersion(BaseModel):
    """Another version of a format's toolkit the target's image has beside the default one (SdkNeeds.also): the newest
    of an older line, whose models run only with that line's runtime. `board_quantizations` names the types a board
    has with this version where they differ from the format's own list."""
    model_config = ConfigDict(extra="forbid")

    version: str = Field(pattern=_DOTTED_VERSION)
    board_quantizations: Dict[str, List[str]] = Field(default_factory=dict)


class SdkNeeds(BaseModel):
    """What a format's SDK needs on the board that runs the result, for the pre-flight check before a build
    (Core/consistency_manager.py): the toolkit that converts and its version, the probe keys of the board's runtime and
    NPU driver (configs/hardware_probe_schema.yml), and the driver's minimum (below it the build stops) and recommended
    version (below it a warning). A key or version left out is not checked."""
    model_config = ConfigDict(extra="forbid")

    toolkit: str = Field(pattern=_SDK_NAME)
    version: str = Field(pattern=_DOTTED_VERSION)
    runtime_key: Optional[str] = Field(default=None, pattern=_PROBE_KEY)
    runtime_name: Optional[str] = Field(default=None, pattern=_SDK_NAME)
    driver_key: Optional[str] = Field(default=None, pattern=_PROBE_KEY)
    driver_min: Optional[str] = Field(default=None, pattern=_DOTTED_VERSION)
    driver_recommended: Optional[str] = Field(default=None, pattern=_DOTTED_VERSION)
    # Further versions a build can choose, one per line (major version); `version` is the one a build takes by default
    also: List[SdkVersion] = Field(default_factory=list, max_length=4)

    @model_validator(mode="after")
    def _driver(self):
        if (self.driver_min or self.driver_recommended) and not self.driver_key:
            raise ValueError(say("module.schema.driver_key"))
        lines = self.lines()
        if len(set(lines)) != len(lines):
            raise ValueError(say("module.schema.sdk_lines", lines=", ".join(lines)))
        return self

    def versions(self) -> List[str]:
        """Every version a build can take, the default one first."""
        return [self.version, *(v.version for v in self.also)]

    def lines(self) -> List[str]:
        """The lines of these versions ("2.x", "1.x"), the default one first."""
        return [toolkit_line(v) for v in self.versions()]

    def line(self, wanted: Optional[str]) -> Optional[str]:
        """The offered line a request names as "1.x", "1" or the offered version itself ("1.3.1"); None when the
        toolkit has none such."""
        text = str(wanted or "").strip()
        found = _TOOLKIT_LINE.match(text)
        line = f"{int(found.group(1))}.x" if found else next((toolkit_line(v) for v in self.versions() if v == text),
                                                             None)
        return line if line in self.lines() else None

    def version_of(self, line: Optional[str]) -> str:
        """The version of an offered line (None or an unknown one: the default version)."""
        return dict(zip(self.lines(), self.versions())).get(str(line), self.version)

    def chosen(self, line: Optional[str]) -> "SdkNeeds":
        """These needs as a build with that line has them: its version as `version`, the other lines in `also`."""
        version = self.version_of(line)
        if version == self.version:
            return self
        others = [SdkVersion(version=self.version), *(v for v in self.also if v.version != version)]
        return self.model_copy(update={"version": version, "also": others})


# The model formats a conversion takes (target.yml formats.input, the module template's input list).
InputFormat = Literal["hf", "onnx", "gguf"]


def _hf_only() -> List[InputFormat]:
    return ["hf"]


class FormatCapability(BaseModel):
    model_config = ConfigDict(extra="forbid")

    label: Annotated[str, Untrusted(200)]
    input: List[InputFormat] = Field(default_factory=_hf_only)
    quantizations: List[str] = Field(min_length=1)
    default_quantization: str
    # Boards that can run this format (None: every board of the target).
    boards: Optional[List[str]] = None
    # Per-board subsets of `quantizations` where a SoC supports fewer types.
    board_quantizations: Dict[str, List[str]] = Field(default_factory=dict)
    board_default_quantization: Dict[str, str] = Field(default_factory=dict)
    imatrix: bool = False
    needs_imatrix: List[str] = Field(default_factory=list)
    dataset: Literal["none", "optional", "required"] = "none"
    dataset_kind: Literal["text", "sample_list"] = "text"
    dataset_required_for: List[str] = Field(default_factory=list)
    # Other spellings the module scripts accept, e.g. {INT8: Q8_0}; matched case-insensitively.
    aliases: Dict[str, str] = Field(default_factory=dict)
    notes: Optional[UntrustedText] = None
    # What the format's SDK needs on the board (the pre-flight check); None: nothing of the board is compared
    sdk: Optional[SdkNeeds] = None
    # Where the format's converter quantizes on this computer: cpu (in RAM) or gpu (in graphics memory, the check
    # before a build compares this computer's GPU); with gpu, whether the whole model is loaded there (model) or it is
    # calibrated layer by layer (layer, as AWQ, GPTQ and EXL3). Core/build_resources.py reads it.
    quantize_on: Literal["cpu", "gpu"] = "cpu"
    gpu_memory: Optional[Literal["model", "layer"]] = None

    @model_validator(mode="after")
    def _consistent(self):
        known = set(self.quantizations)
        problems = []
        if self.gpu_memory is not None and self.quantize_on != "gpu":
            problems.append(say("module.schema.gpu_memory"))
        if self.default_quantization not in known:
            problems.append(say("module.schema.default_type", type=repr(self.default_quantization)))
        for board, quants in self.board_quantizations.items():
            extra = set(quants) - known
            if extra:
                problems.append(say("module.schema.board_types", board=board, types=sorted(extra)))
        for board, quant in self.board_default_quantization.items():
            if quant not in self.board_quantizations.get(board, self.quantizations):
                problems.append(say("module.schema.board_default", board=board, type=repr(quant)))
        for other in self.sdk.also if self.sdk is not None else []:
            for board, quants in other.board_quantizations.items():
                extra = set(quants) - known
                if extra or not quants:
                    problems.append(say("module.schema.board_types", board=f"{board} ({other.version})",
                                        types=sorted(extra)))
        for name, values in (("needs_imatrix", self.needs_imatrix), ("dataset_required_for", self.dataset_required_for)):
            extra = set(values) - known
            if extra:
                problems.append(say("module.schema.unknown_types", field=name, types=sorted(extra)))
        if self.needs_imatrix and not self.imatrix:
            problems.append(say("module.schema.imatrix"))
        bad_aliases = {a: q for a, q in self.aliases.items() if q not in known}
        if bad_aliases:
            problems.append(say("module.schema.aliases", names=bad_aliases))
        if problems:
            raise ValueError(joined(problems, by="semicolon"))
        return self

    def canonical(self, quantization: Optional[str]) -> Optional[str]:
        """The listed spelling of a quantization type or of one of its aliases (case-insensitive), or None."""
        if not quantization:
            return None
        wanted = quantization.strip().casefold()
        found = next((q for q in self.quantizations if q.casefold() == wanted), None)
        if found is None:
            found = next((q for a, q in self.aliases.items() if a.casefold() == wanted), None)
        return found

    def toolkits(self) -> List[str]:
        """The toolkit lines a build of this format can choose ("2.x", "1.x"), the default one first; empty when the
        format has one toolkit version or none (there is nothing to choose)."""
        return self.sdk.lines() if self.sdk is not None and self.sdk.also else []

    def toolkit_for(self, wanted: Optional[str]) -> Optional[str]:
        """The line a build takes: the one named (None when the format does not offer it), the default one when none is
        named; None for a format without a choice."""
        lines = self.toolkits()
        if not lines or self.sdk is None:
            return None
        return self.sdk.line(wanted) if wanted else lines[0]

    def quantizations_for(self, board: Optional[str], toolkit: Optional[str] = None) -> List[str]:
        """The types a board has in this format, with the toolkit line `toolkit` (None: the default one)."""
        if board and toolkit and self.sdk is not None:
            other = next((v for v in self.sdk.also if toolkit_line(v.version) == toolkit), None)
            if other is not None and board in other.board_quantizations:
                return list(other.board_quantizations[board])
        if board and board in self.board_quantizations:
            return list(self.board_quantizations[board])
        return list(self.quantizations)

    def default_for(self, board: Optional[str], toolkit: Optional[str] = None) -> str:
        allowed = self.quantizations_for(board, toolkit)
        if board and self.board_default_quantization.get(board) in allowed:
            return self.board_default_quantization[board]
        return self.default_quantization if self.default_quantization in allowed else allowed[0]


class TargetCapabilities(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal[1] = 1
    support_level: SupportLevel = SupportLevel.OFFICIAL
    boards: Dict[str, BoardInfo] = Field(min_length=1)
    formats: Dict[str, FormatCapability] = Field(min_length=1)
    # The board the build scripts use when a request names none (must match the config stage, config_module.sh).
    default_board: Optional[str] = None
    # Chips without a board of their own, each served by one of the boards (BoardVariant).
    variants: Dict[str, BoardVariant] = Field(default_factory=dict, max_length=50)

    @model_validator(mode="after")
    def _boards_exist(self):
        problems = []
        if self.default_board is not None and self.default_board not in self.boards:
            problems.append(say("module.schema.default_board", board=repr(self.default_board)))
        for fmt, cap in self.formats.items():
            referenced = set(cap.boards or []) | set(cap.board_quantizations) | set(cap.board_default_quantization)
            referenced |= {b for v in (cap.sdk.also if cap.sdk is not None else []) for b in v.board_quantizations}
            unknown = referenced - set(self.boards)
            if unknown:
                problems.append(say("module.schema.format_boards", format=fmt, boards=sorted(unknown)))
        boards = {b.casefold() for b in self.boards}
        for chip, variant in self.variants.items():
            if chip.casefold() in boards:
                problems.append(say("module.schema.variant_board", chip=repr(chip)))
            elif variant.board not in self.boards:
                problems.append(say("module.schema.variant_unknown", chip=repr(chip), board=repr(variant.board)))
        if problems:
            raise ValueError(joined(problems, by="semicolon"))
        return self

    def boards_for(self, fmt: str) -> List[str]:
        cap = self.formats.get(fmt)
        if not cap:
            return []
        return list(cap.boards) if cap.boards is not None else list(self.boards)

    def canonical_format(self, fmt: Optional[str]) -> Optional[str]:
        if not fmt:
            return None
        wanted = fmt.strip().casefold()
        return next((f for f in self.formats if f.casefold() == wanted), None)

    def canonical_board(self, board: Optional[str]) -> Optional[str]:
        """The declared spelling of a board id (case-insensitive), the board a chip of `variants` uses, or None if
        unknown."""
        if not board:
            return None
        wanted = board.strip().casefold()
        found = next((b for b in self.boards if b.casefold() == wanted), None)
        if found is None:
            chip = self.variant(board)
            found = chip[1].board if chip else None
        return found

    def variant(self, chip: Optional[str]) -> Optional[Tuple[str, BoardVariant]]:
        """(declared id, entry) of a chip of `variants` (case-insensitive), or None when it is none."""
        wanted = str(chip or "").strip().casefold()
        return next(((c, v) for c, v in self.variants.items() if c.casefold() == wanted), None) if wanted else None

    def variants_of(self, board: str) -> List[str]:
        """The chips the board serves, in the order target.yml lists them."""
        return [c for c, v in self.variants.items() if v.board == board]

    def variant_note(self, chip: Optional[str]) -> Optional[str]:
        """The sentence a person or an AI reads when a request names a chip of `variants`: which board it is built
        as and why; None when `chip` is none."""
        found = self.variant(chip)
        if found is None:
            return None
        name, entry = found
        note = say("module.board.variant_note", chip=name, board=entry.board, reason=entry.reason)
        return say("module.board.sourced", text=note, source=entry.source) if entry.source else note

    def normalize(self, fmt: str, board: Optional[str], quantization: Optional[str], toolkit: Optional[str] = None
                  ) -> Tuple[str, Optional[str], Optional[str]]:
        """The values a build really runs with: canonical spellings, the board the scripts fall back to when
        none is given, and the board's default quantization (with the toolkit line `toolkit`, None: the default one).
        Unknown values are passed through unchanged (check_request reports them)."""
        fmt = self.canonical_format(fmt) or fmt
        cap = self.formats.get(fmt)
        if board:
            board = self.canonical_board(board) or board
        elif cap is not None:
            boards = self.boards_for(fmt)
            if len(boards) == 1:
                board = boards[0]
            elif self.default_board in boards:
                board = self.default_board
        if cap is not None:
            quantization = cap.canonical(quantization) or quantization or cap.default_for(
                board, cap.toolkit_for(toolkit))
        return fmt, board, quantization

    def check_request(self, fmt: str, board: Optional[str], quantization: Optional[str],
                      dataset: bool = False, imatrix: bool = False, toolkit: Optional[str] = None) -> List[str]:
        """Problems with a build request, as user-facing sentences (empty list: the request is valid).
        The values are normalized first (see normalize()); validate what will actually be built."""
        fmt, board, quantization = self.normalize(fmt, board, quantization, toolkit)
        cap = self.formats.get(fmt)
        if cap is None:
            return [say("svc.check.format", format=fmt, known=', '.join(self.formats))]
        line = cap.toolkit_for(toolkit)
        if toolkit and line is None:
            return [say("svc.check.toolkit", toolkit=toolkit, format=fmt, known=", ".join(cap.toolkits()))
                    if cap.toolkits() else say("svc.check.no_toolkit", format=fmt)]
        problems = []
        if board is None and cap.board_quantizations and len(self.boards_for(fmt)) > 1:
            return [say("svc.check.board", format=fmt, boards=', '.join(self.boards_for(fmt)))]
        if board is not None and board not in self.boards:
            problems.append(say("svc.check.unknown_board", board=board, known=', '.join(self.boards)))
        elif board is not None and board not in self.boards_for(fmt):
            problems.append(say("svc.check.not_on_board", format=fmt, board=board,
                                boards=', '.join(self.boards_for(fmt))))
        quant = cap.canonical(quantization) or quantization or cap.default_for(board, line)
        allowed = cap.quantizations_for(board, line)
        if quant not in allowed and line and board and quant in cap.quantizations_for(board):
            # another line of the toolkit makes the type on this board: say which one was asked
            problems.append(say("svc.check.quantization_toolkit", type=quant, format=fmt, board=board, toolkit=line,
                                known=", ".join(allowed), others=", ".join(
                                    t for t in cap.toolkits() if quant in cap.quantizations_for(board, t))))
        elif quant not in allowed:
            where = {"board": board} if board else {}
            problems.append(say("svc.check.quantization_on" if board else "svc.check.quantization", type=quant,
                                format=fmt, known=", ".join(allowed), **where))
        if imatrix and not cap.imatrix:
            problems.append(say("svc.check.no_matrix", format=fmt))
        if quant in cap.needs_imatrix and not imatrix:
            # Without a dataset of its own, the framework uses its shipped calibration text.
            problems.append(say("svc.check.needs_matrix", type=quant))
        if (cap.dataset == "required" or quant in cap.dataset_required_for) and not dataset:
            problems.append(say("svc.check.needs_dataset", format=fmt, type=quant,
                                kind=cap.dataset_kind.replace("_", " ")))
        if dataset and cap.dataset == "none" and not cap.imatrix:
            problems.append(say("svc.check.no_dataset", format=fmt))
        return problems


# --- the runtime: block (orchestrator/runtime/build/target_runtime.py writes it) ---------------------------------

_FLAG_TOKEN = re.compile(r"^-[A-Za-z][\w.=+,:/-]*$")
_NoteText = Annotated[str, Field(max_length=300)]


class RuntimeAdvisory(BaseModel):
    """Compiler and CMake flags from the module wizard or an AI, as a record: the device runtime does not use them; the
    board package's cross build (the config stage) does, after which the plan from the board's probe wins (D20)."""
    model_config = ConfigDict(extra="forbid")

    cpu_flags: str = Field(default="", max_length=500)
    cmake_flags: str = Field(default="", max_length=500)
    note: Optional[_NoteText] = None

    @model_validator(mode="after")
    def _plain_flags(self):
        bad = [t for t in (self.cpu_flags + " " + self.cmake_flags).split() if not _FLAG_TOKEN.fullmatch(t)]
        if bad:
            raise ValueError(say("module.schema.advisory", flags=', '.join(bad[:3])))
        return self


class TargetRuntime(BaseModel):
    """The `runtime:` block of a target.yml: what the build recipe planned for the target's device runtime from the
    target's probe. A record for the reader; a device runtime is always planned again from the device's own probe, so
    the block never feeds a build."""
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal[1] = 1
    built_from: Literal["source"] = "source"     # llama.cpp from the pinned commit; never a prebuilt image or binary
    recipe: Literal["orchestrator/runtime/build/recipe.py"] = "orchestrator/runtime/build/recipe.py"
    purpose: Literal["device-runtime"] = "device-runtime"
    # The probe's values (configs/hardware_probe_schema.yml) and the module generator's architecture names.
    os: Optional[Literal["linux", "windows", "macos", "freebsd", "android"]] = None
    arch: Literal["x86_64", "x86", "arm64", "armv7", "armv7l", "armv6", "riscv64", "ppc64le", "s390x", "loongarch64",
                  "other"]
    libc: Optional[Literal["glibc", "musl", "uclibc", "bionic", "ucrt", "libsystem", "bsdlibc"]] = None
    libc_min: Optional[str] = Field(default=None, pattern=r"^(glibc|musl)-\d{1,3}(\.\d{1,5}){1,3}$")
    placement: Optional[Literal["native", "cross", "on-device"]] = None
    builder_base: Optional[str] = Field(default=None, pattern=r"^[a-z0-9][a-z0-9._-]{0,63}$")
    cpu: Optional[Literal["native", "explicit", "all-variants"]] = None
    cpu_arm_arch: Optional[str] = Field(default=None, pattern=r"^armv8(\.[1-9])?-a(\+[a-z0-9]{2,12}){0,8}$")
    cpu_features: List[Annotated[str, Field(pattern=r"^GGML_[A-Z0-9_]{2,24}$")]] = Field(default_factory=list,
                                                                                         max_length=20)
    backends: List[Literal["cpu", "cuda", "vulkan", "rocm", "metal"]] = Field(default_factory=list, max_length=5)
    targets: List[Literal["llama-server", "llama-cli", "llama-bench", "llama-perplexity"]] = Field(
        default_factory=list, max_length=4)
    profile_perf_key: Optional[str] = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    notes: List[_NoteText] = Field(default_factory=list, max_length=12)
    advisory: Optional[RuntimeAdvisory] = None


# --- the optimization_profiles: and performance_benchmarks: blocks (orchestrator/Core/board_profiles.py reads them) ---

# The optimization levels of a build (start_build, `llm-cli build start --optimization`, the Builder); the build
# scripts get the level as OPTIMIZATION_LEVEL. schemas/build.py imports them from here.
OptimizationName = Literal["fast", "balanced", "size", "speed", "aggressive"]
OPTIMIZATION_LEVELS: Tuple[str, ...] = get_args(OptimizationName)
# What a board's memory allows (the target side of a profile): low_memory boards (1-4 GB) take models up to about 1.5B
# parameters at 4 bit, medium_memory (4-8 GB) up to about 4B, high_memory (8 GB and more) up to about 8B.
MemoryProfile = Literal["low_memory", "medium_memory", "high_memory"]
MEMORY_PROFILES: Tuple[str, ...] = get_args(MemoryProfile)
# CPU features a profile names, as the hardware probe reports them (SUPPORTS_<NAME>): the ARM ones the build recipe
# turns into GGML_CPU_ARM_ARCH (fp16 is SUPPORTS_FP16_ARITH), and the x86 ones it turns into GGML_<NAME> options.
CpuFeature = Literal["neon", "dotprod", "fp16", "i8mm", "sve", "sse42", "avx", "avx2", "bmi2", "f16c", "fma",
                     "avx512", "avx512_vbmi", "avx512_vnni", "avx512_bf16", "avx_vnni", "amx_tile", "amx_int8",
                     "amx_bf16"]
PROFILE_CPU_FEATURES: Tuple[str, ...] = get_args(CpuFeature)
# The architectures an optimization profile is planned for (the build recipe plans no other).
ProfileArch = Literal["arm64", "x86_64"]
_OPTION_NAME = re.compile(r"^[A-Z][A-Z0-9_]{0,63}$", re.ASCII)
_OPTION_VALUE = re.compile(r"^[A-Za-z0-9._+-]{1,64}$", re.ASCII)


class OptimizationProfile(BaseModel):
    """The optimization profile of one board (`optimization_profiles.<board>` in target.yml). Its source side is what
    the build recipe (orchestrator/runtime/build/recipe.py, the one place that decides llama.cpp's options and the
    compiler flags) plans for a cross build for this SoC; a test and the target check (TargetManager.validate) see that the two
    agree (Core/board_profiles.plan_problems), so the profile is never a second planner. Its target side is the
    framework's recommendation for the board: the quantizations offered first, the memory profile and the
    optimization level the Builder, the CLI and AI callers start from."""
    model_config = ConfigDict(extra="forbid")

    arch: ProfileArch
    # The cores as GCC's -mcpu names them (cortex-a76.cortex-a55 for big.LITTLE): for the reader and the tuning note;
    # the plan sets the architecture (-march) from cpu_features, so a board of the same SoC never gets more.
    cpu: str = Field(pattern=r"^[a-z0-9][a-z0-9.+-]{1,63}$")
    cpu_features: List[CpuFeature] = Field(default_factory=list, max_length=20)
    # Source side: llama.cpp's CMake options and the compiler flags of the recipe's cross-build plan for this SoC.
    cmake_options: Dict[str, str] = Field(default_factory=dict, max_length=32)
    cpu_flags: str = Field(default="", max_length=200)
    # Target side: the recommendation for the board.
    memory_profile: MemoryProfile
    optimization: OptimizationName = "balanced"
    recommended_quantization: List[str] = Field(min_length=1, max_length=12)
    note: Optional[Annotated[str, Untrusted(300)]] = None
    # Which model sizes suit which tasks on this board, as plain text: guidance only, never a limit.
    model_sizes: Optional[Annotated[str, Untrusted(500)]] = None

    @model_validator(mode="after")
    def _plain(self):
        problems = []
        for name, value in self.cmake_options.items():
            if not _OPTION_NAME.fullmatch(name) or not _OPTION_VALUE.fullmatch(str(value)):
                problems.append(say("module.schema.cmake_option", name=repr(name)))
        if self.cmake_options.get("GGML_NATIVE", "OFF") != "OFF":
            problems.append(say("module.schema.native"))
        flags = self.cpu_flags.split()
        bad = [t for t in flags if not _FLAG_TOKEN.fullmatch(t)]
        if bad:
            problems.append(say("module.schema.cpu_flags", flags=', '.join(bad[:3])))
        if any(t in ("-march=native", "-mcpu=native", "-mtune=native") for t in flags):
            problems.append(say("module.schema.cpu_native"))
        if self.arch == "arm64" and any(t.startswith("-mfpu") or t.startswith("-mfloat-abi") for t in flags):
            problems.append(say("module.schema.cpu_aarch32"))
        if self.arch == "arm64" and any(f not in ("neon", "dotprod", "fp16", "i8mm", "sve") for f in self.cpu_features):
            problems.append(say("module.schema.cpu_features"))
        if problems:
            raise ValueError(joined(problems, by="semicolon"))
        return self


# The values of a benchmark row. gen_ts and prompt_ts are the ones a measurement on the board fills (llama-bench -n 128
# and -p 512 in the board test, runtime/device/tested.py: device_tests.json gen_ts and prompt_ts).
BENCHMARK_VALUES = ("gen_ts", "prompt_ts", "first_token_ms", "memory_usage_mb", "cpu_usage_percent")
MEASURED_VALUES = ("gen_ts", "prompt_ts")
_DATE = r"^\d{4}-\d{2}-\d{2}$"
_PUBLISHED_URL = (r"^https://(?:[A-Za-z0-9](?:[A-Za-z0-9-]{0,62}[A-Za-z0-9])?\.)+[A-Za-z]{2,63}(?::\d{1,5})?"
                  r"(?:[/?#][A-Za-z0-9._~%/?#=&+:,;!*()'-]*)?$")


class BenchmarkSource(BaseModel):
    """Where the numbers of a benchmark row come from: measured on a board by the framework (a board test record), published
    (an https address and the date it was read) or unmeasured (an estimate without a source, shown as such)."""
    model_config = ConfigDict(extra="forbid")

    kind: Literal["measured", "published", "unmeasured"]
    # a plain https address (host name with a dot, optional port, path/query/fragment of URL characters): no
    # credential, no markup, no prose; it is shown to the person and to AI callers (list_targets)
    url: Optional[str] = Field(default=None, max_length=500, pattern=_PUBLISHED_URL)
    date: Optional[str] = Field(default=None, pattern=_DATE)
    # measured: the label the person gave the board, never an address
    board_label: Optional[Annotated[str, Untrusted(64)]] = None
    note: Optional[Annotated[str, Untrusted(300)]] = None

    @model_validator(mode="after")
    def _complete(self):
        if self.kind == "published" and not (self.url and self.date):
            raise ValueError(say("module.schema.published"))
        if self.kind == "measured" and not (self.board_label and self.date):
            raise ValueError(say("module.schema.measured"))
        if self.kind == "unmeasured" and (self.url or self.board_label):
            raise ValueError(say("module.schema.unmeasured"))
        return self

    def label(self) -> str:
        """How the row's source is shown (plain text): never a measurement unless it is one."""
        if self.kind == "measured":
            return say("module.board.measured", board=self.board_label, date=self.date)
        if self.kind == "published":
            return say("module.board.published", url=self.url, date=self.date)
        return say("module.board.unmeasured")


class BenchmarkEntry(BaseModel):
    """One row of `performance_benchmarks:` in target.yml: a model at a quantization on a board, and its source."""
    model_config = ConfigDict(extra="forbid")

    model: str = Field(min_length=1, max_length=96, pattern=r"^[A-Za-z0-9][A-Za-z0-9._/-]{0,95}$")
    board: str = Field(min_length=1, max_length=64)
    quantization: str = Field(min_length=1, max_length=32)
    gen_ts: Optional[float] = Field(default=None, ge=0)
    prompt_ts: Optional[float] = Field(default=None, ge=0)
    first_token_ms: Optional[float] = Field(default=None, ge=0)
    memory_usage_mb: Optional[float] = Field(default=None, ge=0)
    cpu_usage_percent: Optional[float] = Field(default=None, ge=0, le=100 * 256)
    source: BenchmarkSource

    @property
    def measured(self) -> bool:
        return self.source.kind == "measured"

    def values(self) -> Dict[str, float]:
        return {name: getattr(self, name) for name in BENCHMARK_VALUES if getattr(self, name) is not None}


class BoardData(BaseModel):
    """The optimization_profiles: and performance_benchmarks: blocks of a target.yml, checked against its
    capabilities (every board known, every recommended quantization one the board's formats accept)."""
    model_config = ConfigDict(extra="forbid")

    optimization_profiles: Dict[str, OptimizationProfile] = Field(default_factory=dict)
    performance_benchmarks: List[BenchmarkEntry] = Field(default_factory=list, max_length=500)

    def problems(self, caps: Optional[TargetCapabilities]) -> List[Tuple[str, str]]:
        """(field, message) for every board or quantization the capabilities do not have (empty: none)."""
        if caps is None:
            return []
        found: List[Tuple[str, str]] = []
        for board, profile in self.optimization_profiles.items():
            if caps.canonical_board(board) != board:
                found.append((f"optimization_profiles.{board}", say("module.board.unknown", board=repr(board),
                                                                  known=", ".join(caps.boards))))
                continue
            allowed = {q.casefold() for fid, fmt in caps.formats.items() if board in caps.boards_for(fid)
                       for q in fmt.quantizations_for(board)}
            unknown = [q for q in profile.recommended_quantization if q.casefold() not in allowed]
            if unknown:
                found.append((f"optimization_profiles.{board}.recommended_quantization",
                              say("module.board.not_offered", board=board, types=", ".join(unknown))))
        for number, row in enumerate(self.performance_benchmarks):
            if caps.canonical_board(row.board) != row.board:
                found.append((f"performance_benchmarks.{number}.board",
                              say("module.board.unknown_row", board=repr(row.board))))
        return found


# --- the input of the tools that name one target ----------------------------------------------------------------------
# First written in tools/framework_tools.py, which keeps the name; it lives here so the target tool module
# (tools/tools_targets.py, whose TargetCheckIn builds on it) does not import the tool hub. Its JSON schema, which an AI
# reads, is unchanged; a class docstring would become part of it, so the comment stays a comment. The capabilities
# result (TargetCapabilitiesOut) lives with the target tools: this bottom layer defines no ToolOutput.

class TargetIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    target: str = Field(min_length=1, max_length=64, description="Target id, e.g. Rockchip")
