#!/usr/bin/env python3
"""Inputs and outputs of the build service (also the schemas of the matching MCP / Ditto tools)."""

from typing import Annotated, Any, Dict, List, Literal, Optional

import os
import re

from pydantic import BaseModel, ConfigDict, Field, model_validator

from orchestrator.schemas.end_reasons import EndReason
from orchestrator.schemas.targets import (OPTIMIZATION_LEVELS, BenchmarkEntry, BoardVariant,  # noqa: F401
                                          OptimizationProfile, SupportLevel)  # OPTIMIZATION_LEVELS: its old place
from orchestrator.tools.output import Untrusted, UntrustedText

# The program that runs another process's build, where the person can stop it (BuildStatusOut.started_in).
StartedIn = Literal["GUI", "CLI", "MCP server", "API server", "framework process"]

# Fields with external text are marked (UntrustedText): build logs and stage names come from the build container,
# healing proposals from pattern matching on logs or from an AI, and build manifests are written by the container
# first. The tool registry cleans and caps them, and the output schema marks them as reference data.


class BuildRequestIn(BaseModel):
    """A conversion request. Format, board and quantization are checked against the target's capabilities."""
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    model: str = Field(min_length=1, max_length=512,
                       description="Hugging Face repo id (owner/name), also with its commit as owner/name@COMMIT "
                                   "(the 40-character commit, e.g. a model archive taken in), or a local model as "
                                   "<label>:<relative path> inside a folder the AI may use (e.g. "
                                   "models:qwen2.5-0.5b-instruct) or its file id (lf_...); never a path")
    revision: Optional[str] = Field(default=None, pattern=r"^[0-9a-f]{40}$",
                                    description="Commit of the Hugging Face model (a recipe's pinned revision); "
                                                "the default branch when omitted")
    target: str = Field(min_length=1, max_length=64, pattern=r"^[A-Za-z0-9][\w.-]*$",
                        description="Target id, e.g. Rockchip")
    format: str = Field(min_length=1, max_length=32, description="Output format, e.g. gguf, rkllm, rknn")
    board: Optional[str] = Field(default=None, max_length=64, description="Board within the target, e.g. rk3566")
    quantization: Optional[str] = Field(default=None, max_length=32,
                                        description="Quantization type; the target's default when omitted")
    use_imatrix: Optional[bool] = Field(default=None, description="Compute an importance matrix (GGUF only). "
                                        "Omitted: the person's default (on for GGUF types below 5 bits per weight "
                                        "unless the setting default_enable_imatrix is false, always for a type that "
                                        "needs one)")
    dataset_path: Optional[str] = Field(default=None, max_length=1024,
                                        description="Calibration dataset file as <label>:<relative path> (e.g. "
                                                    "datasets:calib/de.txt) or its file id; never a path. Omitted: "
                                                    "the person's default file (setting "
                                                    "default_calibration_dataset), else the shipped calibration text "
                                                    "for a GGUF importance matrix; \"\": no dataset of your own")
    use_gpu: bool = False
    max_context_length: Optional[int] = Field(default=None, ge=256, le=1_048_576)
    probe: Optional[str] = Field(default=None, pattern=r"^(local|[0-9a-f]{16})$",
                                 description="The board's hardware probe by its id (get_hardware_probe): the build "
                                             "is tuned to it, and NPU formats need its NPU. Omitted: the newest "
                                             "stored probe of a board of this SoC, if there is one")
    imatrix_file: Optional[str] = Field(default=None, max_length=1024,
                                        description="A given importance matrix (GGUF only), used instead of computing "
                                                    "one: a local file as <label>:<relative path> or its file id, or "
                                                    "a Hugging Face file as hf:owner/name/path/in/the/repository; "
                                                    "never a path. Omitted: computed from the calibration text when "
                                                    "the importance matrix is on")
    tensor_types: Optional[List[str]] = Field(default=None, max_length=32,
                                              description="Per-tensor quantization types for llama-quantize (GGUF, a "
                                                          "type llama-quantize makes), each PATTERN=TYPE: a regular "
                                                          "expression on the tensor's name and a ggml type, e.g. "
                                                          "ffn_down=q6_k; output=TYPE and token_embd=TYPE set the "
                                                          "output and embedding tensors. Measure such a recipe with "
                                                          "start_tuning before building it")
    toolkit: Optional[str] = Field(default=None, pattern=r"^\d{1,3}(\.[x\d]{1,4}){0,3}$",
                                   description="The version line of the format's toolkit, for a format that offers "
                                               "more than one (get_target_capabilities: the format's sdk, version and "
                                               "also), e.g. 1.x for rkllm. A model runs only with a board runtime of "
                                               "the same line. Omitted: the newest line")

    @model_validator(mode="before")
    @classmethod
    def _repo_at_commit(cls, data: Any) -> Any:
        """owner/name@COMMIT names the model and its commit in one value (the label of a model archive taken in):
        split into model and revision; a different revision beside it stays and is refused by the revision's
        check below."""
        if isinstance(data, dict):
            value = str(data.get("model") or "").strip()
            m = _REPO_AT_COMMIT.match(value)
            if m and not os.path.exists(value):
                data = dict(data)
                data["model"] = m.group(1)
                if data.get("revision") in (None, "", m.group(2)):
                    data["revision"] = m.group(2)
                else:
                    data["revision"] = f"{data.get('revision')} (and @{m.group(2)})"
        return data


_REPO_AT_COMMIT = re.compile(r"^([A-Za-z0-9][\w.-]*/[\w.-]+)@([0-9a-f]{40})$")


class StartBuildIn(BuildRequestIn):
    """start_build and check_build_request: a build request plus the optimization level (the GUI and the CLI offer
    the same five; without one the board's optimization profile decides, else balanced)."""
    optimization: Optional[Literal["fast", "balanced", "size", "speed", "aggressive"]] = Field(
        default=None, description="Optimization level of the conversion: fast, balanced, size, speed or aggressive; "
                                  "omitted: the level of the board's optimization profile "
                                  "(get_target_capabilities), else balanced")
    preload: Optional[str] = Field(default=None, max_length=1024,
                                   description="Offline mode only: the archive of the build's preload the person made "
                                               "with the preload scripts the framework wrote for this build, as a local file "
                                               "reference (<label>:<relative path> or its file id); checked and taken "
                                               "in before the build. Never a path, never an archive of another "
                                               "recipe")


class CheckBuildIn(StartBuildIn):
    include_download_size: bool = Field(default=True, description="Look up the download size and commit on Hugging "
                                                                  "Face (default true)")


class BuildHandle(BaseModel):
    request_id: str
    status: str


class PendingHealing(BaseModel):
    summary: UntrustedText
    root_cause: UntrustedText
    # A step for the person to do by hand (shown to them); never a command for a client to run.
    manual_step_text: UntrustedText
    automatic: bool = Field(description="True if approving makes the framework apply the fix and retry")
    ai_generated: bool


class RequestSummary(BaseModel):
    """What a build request builds (the model as the caller named it: a repo id or a label, never a host path)."""
    model: Optional[Annotated[str, Untrusted(512)]] = None
    target: Optional[Annotated[str, Untrusted(64)]] = None
    format: Optional[Annotated[str, Untrusted(32)]] = None
    board: Optional[Annotated[str, Untrusted(64)]] = None
    quantization: Optional[Annotated[str, Untrusted(32)]] = None
    optimization: Optional[str] = None
    revision: Optional[str] = None
    toolkit: Optional[Annotated[str, Untrusted(80)]] = None   # "RKLLM-Toolkit 1.3.1" where a build can choose one


class ClientProposalOut(BaseModel):
    """A fix proposal an AI client made for this build (propose_healing_fix): a manual step for the person, never run
    by the framework and never applied by resolve_healing."""
    proposal_id: str
    summary: UntrustedText
    root_cause: UntrustedText
    manual_step_text: UntrustedText
    confidence: float
    where: str
    proposed_by: str = Field(description="The caller that proposed it: mcp, mcp:<token name> or ditto")
    client: Annotated[str, Untrusted(200)] = Field(default="", description="The client's own name, as it reports it")
    ai_generated: bool = True
    created: str = ""


class HealedStep(BaseModel):
    """What healed a build that failed with a cause of the self-healing pattern library (step 5 of the one log): only
    the library's own words, never an AI's or a person's text."""
    target: str
    cause: str = Field(description="The pattern library's cause the build failed with")
    step: str = Field(description="The pattern library's step for that cause")
    how: Literal["automatic", "person"] = Field(description="automatic: the framework applied the library's step and "
                                                            "the retried build of the same run finished; person: the "
                                                            "same build failed with the cause within 7 days and this "
                                                            "one ended done")


class FailedWith(BaseModel):
    """The fingerprint of a build of the request that failed with a cause of the self-healing pattern library, and that
    cause (Core/build_lessons.py): what Ditto's archive learns as a lesson for the next build. Closed words only."""
    target: str
    format: str
    quantization: str = Field(description="The quantization; default: the target's default type")
    pins: str = Field(description="The target's pins: the first 12 hex characters of its folder's content digest")
    cause: str = Field(description="The pattern library's cause the build failed with")


class BuildStatusOut(BaseModel):
    request_id: str
    status: str
    stage: UntrustedText
    progress_percent: int
    total_builds: int
    completed_builds: int
    failed_builds: int
    artifacts: List[Annotated[str, Untrusted(1000)]] = Field(default_factory=list)
    errors: List[UntrustedText] = Field(default_factory=list)
    warnings: List[UntrustedText] = Field(default_factory=list)
    pending_healing: Optional[PendingHealing] = None
    client_proposals: List[ClientProposalOut] = Field(default_factory=list)
    owner: Optional[str] = Field(default=None, description="Caller that started it through a tool (mcp, "
                                                           "mcp:<token name>, ditto); empty for the GUI and the CLI")
    request: Optional[RequestSummary] = None
    process: Literal["this", "other"] = Field(default="this", description="'other': started by another framework "
                                                                          "process (GUI, CLI, another MCP server); "
                                                                          "shown from the shared build state, "
                                                                          "read-only")
    started_in: Optional[StartedIn] = Field(
        default=None, description="For process 'other': the program that runs it, where the person can stop it")
    end_reason: Optional[EndReason] = Field(
        default=None, description="How the build ended, None while it runs: done (its end record says done; the only "
                                  "success), failed, cancelled, soft_cap (an AI-started build ran past its soft cap) or "
                                  "idle (a step printed nothing for the idle timeout)")
    healed: Optional[HealedStep] = Field(default=None, description="What healed a failed build of it, by the "
                                                                   "self-healing pattern library; None when nothing "
                                                                   "did")
    failed_with: Optional[FailedWith] = Field(default=None, description="A failed build of it with a known cause of "
                                                                         "the pattern library, by its fingerprint; "
                                                                         "None when none")


class BuildList(BaseModel):
    builds: List[BuildStatusOut]
    page: int = 1
    more: bool = False
    note: Optional[str] = Field(default=None, description="What the list lacks, when the builds of other framework "
                                                          "processes could not be read")


class ArtifactOut(BaseModel):
    """One finished build, from its manifest (written by the build container first). Named by its id and its label
    under the output folder, never by a host path."""
    artifact_id: str = Field(description="Id of the built model (a_ and 16 hex characters)")
    label: Annotated[str,
                     Untrusted(1000)] = Field(description="Where it lies: output:<relative path> in the output folder, "
                                                    "builds:<relative path> in the framework's build folder (not "
                                                    "saved yet), saved:<relative path> in a folder the person chose")
    size_bytes: Optional[int] = None
    model: Optional[UntrustedText] = None
    format: Optional[Annotated[str, Untrusted(200)]] = None
    quantization: Optional[Annotated[str, Untrusted(200)]] = None
    board: Optional[Annotated[str, Untrusted(200)]] = None
    target: Optional[Annotated[str, Untrusted(200)]] = None
    created: Optional[Annotated[str, Untrusted(200)]] = None
    primary: Optional[Annotated[str, Untrusted(1000)]] = None
    sha256: Optional[Annotated[str, Untrusted(200)]] = None


class ArtifactList(BaseModel):
    artifacts: List[ArtifactOut]
    page: int = 1
    more: bool = False


class ArtifactFile(BaseModel):
    name: Annotated[str, Untrusted(300)]
    size: int
    sha256: Optional[Annotated[str, Untrusted(64)]] = None


class ArtifactDetails(BaseModel):
    """One built model: its manifest (written by the build container first, so every string is external text), its
    model card and its files."""
    artifact_id: str
    label: Annotated[str, Untrusted(1000)]
    manifest: Annotated[Dict[str, Any], Untrusted(2000)] = Field(
        default_factory=dict, json_schema_extra={"untrusted": True},
        description="build_info.json; every string value is external text")
    model_card: Annotated[str, Untrusted(20000)] = ""
    files: List[ArtifactFile] = Field(default_factory=list)


class FormatSummary(BaseModel):
    id: str
    label: Annotated[str, Untrusted(200)]  # from target.yml (a community target pack can install one)
    boards: List[str]
    default_quantization: str
    quantizations: List[str]


class BenchmarkRowOut(BenchmarkEntry):
    source_label: Annotated[str, Untrusted(600)] = Field(default="",
                                                         description="Where the numbers come from: measured on a board "
                                                                       "by the framework, published, or unmeasured (an "
                                                                       "estimate, never a measurement)")


class BuildTestOut(BaseModel):
    """A generated module's build test (Core/module_test.py): the record beside its target.yml, as the files are now.
    None for a shipped target."""
    state: Literal["untested", "tested", "needs_rework"] = Field(
        description="untested: no build passed since the module was made or changed; tested: a build of these files "
                    "passed its target stage; needs_rework: the newest build of these files failed in the module")
    line: Annotated[str, Untrusted(600)] = Field(default="", description="The state as one line of text")
    tested_build: Optional[str] = None
    tested_date: Optional[str] = None
    tested_version: Optional[str] = Field(default=None, description="The framework version of the passed build")
    failed_build: Optional[str] = None
    failed_request: Optional[str] = Field(default=None, description="The build request of the failed build "
                                                                    "(propose_healing_fix's request_id)")
    failed_date: Optional[str] = None
    failed_stage: Optional[Annotated[str, Untrusted(64)]] = None
    failed_error: Optional[Annotated[str, Untrusted(500)]] = None
    changed_since: Optional[str] = Field(default=None, description="The module's files changed since this build, so "
                                                                   "its result no longer counts")
    repairs: int = Field(default=0, description="Repairs and edits saved through the edit step")
    proposal_waiting: bool = Field(default=False, description="A repair proposal waits for the person in the edit "
                                                              "step")


class TargetOut(BaseModel):
    id: str
    name: Annotated[str, Untrusted(200)]  # from target.yml (a community target pack can install one)
    architecture: Optional[Annotated[str, Untrusted(200)]] = None
    support_level: Optional[SupportLevel] = None
    boards: List[str] = Field(default_factory=list)
    formats: List[FormatSummary] = Field(default_factory=list)
    board_profiles: Dict[str, OptimizationProfile] = Field(
        default_factory=dict, description="Per board: the llama.cpp options the build recipe plans for it, and the "
                                          "recommended quantizations, memory profile and optimization level")
    benchmarks: List[BenchmarkRowOut] = Field(default_factory=list,
                                              description="Benchmark rows of target.yml, each with its source")
    variants: Dict[str, BoardVariant] = Field(
        default_factory=dict, description="Chips without a board of their own: the board each one uses (a build for "
                                          "the chip runs as that board), the reason and its source")
    build_test: Optional[BuildTestOut] = Field(default=None, description="A generated module's build test (None: a "
                                                                        "shipped target)")


class TargetList(BaseModel):
    targets: List[TargetOut]


class LogTail(BaseModel):
    request_id: str
    lines: List[Annotated[str, Untrusted(2000)]]
    first_line: int = Field(default=1, description="Line number (from 1) of the first line returned")
    total_lines: int = 0
    truncated: bool = Field(default=False, description="Older lines exist (page back with before_line=first_line) "
                                                       "or lines were cut to fit")
