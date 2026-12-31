#!/usr/bin/env python3
"""
LLM Cross-Compiler Framework - Ditto, the AI assistant.

Ditto runs on the provider layer (orchestrator.llm): provider and model per task, the privacy filter for
cloud providers, retries and the fallback chain all live there. Ditto adds prompts, tools and structured
answers. Its profiles map to the layer's task profiles (ChatRequest.task), which pick model and effort:

  profile    task     answer
  chat       chat     text; the framework tools run through the ToolRegistry as actor "ditto"
  healing    healing  HealingAnalysis: advice only, self-healing shows it as a manual step
  module     json     ModuleDefinition: reviewed by the user, checked again by the module generator
  optimizer  json     OptimizerRecommendation: limited to what the selected target can build

Rules:
- untrusted text (build logs, probe files, knowledge-base hits, tool results) goes into user turns wrapped by
  wrap_untrusted, never into a system prompt;
- structured answers are validated pydantic models; anything else is an error and is never applied;
- tool calls go through the user's tool permissions; "ask" needs the confirmation callback's yes;
- the chat history is append-only: a long conversation is summarized into a new conversation, earlier turns
  of the current one are never rebuilt or edited;
- Ditto's hands are the framework's own tools on this computer (DESIGN round 8): the same registry, permissions
  and audit log every MCP client gets; Ditto never connects to a framework on another computer.
"""

import json
import secrets
import os
import re
import tempfile
import unicodedata
from contextlib import nullcontext
from types import SimpleNamespace
from dataclasses import dataclass, field
from pathlib import Path
from typing import (Any, Callable, Dict, List, Literal, Mapping, Optional, Sequence, Tuple, Type, TypeVar, Union,
                    get_args)

from pydantic import (BaseModel, ConfigDict, Field, JsonValue, ValidationError, create_model, field_validator,
                      model_validator)

from orchestrator.Core.ai_override import SettingsOverlay as RunSettings, provider_problem  # noqa: F401 - shared
from orchestrator.Core.module_generator import (ArchitectureName, INPUT_LIST_BOUNDS, MODULE_NAME_RE,
                                                ModuleGenerator)
from orchestrator.schemas.modules import PackageSourceIn, PinnedDownloadIn
from orchestrator.llm import (AuthFailed, BadRequest, BillingError, ChatRequest, InvalidOutput, LLMClient, LLMError,
                              Message, NotConfigured, PermissionDenied, ProviderTimeout, ProviderUnavailable,
                              RateLimited, Refused, Truncated, Usage, make_registry_executor,
                              run_tool_loop, tool_specs_from_registry)
from orchestrator.llm.task_prompts import (CANNOT_REASONS, CANNOT_RETRY, CANNOT_RULE, CHAT_INTRO,  # noqa: F401
                                           CHAT_TOOLS, CannotReason, FRAMEWORK, HEALING_SYSTEM, MODULE_REPAIR_SYSTEM,
                                           MODULE_SYSTEM, OPTIMIZER_SYSTEM,
                                           SDK_HINTS, SUMMARY_SYSTEM, base_image_lines, format_listing, healing_parts,
                                           healing_query, is_official_image, knowledge_excerpts, KNOWLEDGE_TOKENS,
                                           module_parts,
                                           module_query, module_repair_parts, optimizer_parts,
                                           PORT_CONFLICT_SYSTEM, port_conflict_parts, ANSWER_FACTS_SYSTEM,
                                           answer_fact_parts)
# Tool calls and results pair up (one implementation, in the tool loop); the names are Ditto's too.
from orchestrator.llm.tool_loop import (CALL_NOT_RUN, close_open_calls, conversation_is_consistent,  # noqa: F401
                                        open_tool_calls)
from orchestrator.tools.registry import ToolContext, ToolDenied, ToolError, ToolInputError
from orchestrator.utils.helpers import redact_secrets
from orchestrator.utils.logging import get_logger
from orchestrator.utils.said import said_of, say
from orchestrator.utils.untrusted import UNTRUSTED_RULE, sanitize_said, sanitize_untrusted, wrap_untrusted

logger = get_logger("DittoManager")
_Model = TypeVar("_Model", bound=BaseModel)   # the structured answer's model (_structured)

MAX_TOOL_STEPS = 8             # model turns per question; every tool call is answered before the loop ends
FIX_EXTRA_STEPS = 4            # more turns while the model fixes an input error (design 6.11 D8)
MIN_MESSAGES_TO_SUMMARIZE = 4  # never summarize a conversation of a single exchange
DittoOptimization = Literal["BALANCED", "SPEED", "SIZE", "AGGRESSIVE"]
OPTIMIZATION_LEVELS: Tuple[str, ...] = get_args(DittoOptimization)

Confirm = Callable[[Any, BaseModel], bool]  # (ToolSpec, validated input) -> the user's yes/no

# Commands Ditto must never show as a fix or a recommendation, whatever a log or model name told the model
# (small local models follow injected instructions more often). The prompts forbid them too.
DANGEROUS_COMMANDS = (   # (what is searched, the key of the text that says it)
    (re.compile(r"\b(?:curl|wget|iwr|Invoke-WebRequest)\b[^\n|]*\|\s*(?:sudo\s+)?(?:ba|z|da|k)?sh\b|\biex\b", re.I),
     "module.danger.pipe"),
    (re.compile(r"\bchmod\s+(?:-\w+\s+)*0?(?:777|666|[0-7]?7[0-7]7)\b"), "module.danger.writable"),
    (re.compile(r"\brm\s+(?:-\w+\s+)*(?:--no-preserve-root\s+)?(?:/|~|\$HOME|\*|/\*|~/\*)(?=\s|$|;|&)"),
     "module.danger.delete"),
    (re.compile(r"\bmkfs(?:\.\w+)?\b|\bdd\s+[^\n]*\bof=/dev/(?:sd|nvme|mmcblk|hd|vd)", re.I), "module.danger.disk"),
    (re.compile(r":\s*\(\s*\)\s*\{[^}]*:\s*\|\s*:"), "module.danger.fork_bomb"),
)


def format_notes(caps) -> Dict[str, str]:
    """One line per format of a target's capabilities: label, accepted inputs and notes (for the optimizer)."""
    return {fmt: f"{cap.label}; input: {', '.join(cap.input)}" + (f"; {cap.notes}" if cap.notes else "")
            for fmt, cap in caps.formats.items()}


def dangerous_command(*texts: str) -> Optional[str]:
    """What is dangerous about the text (None if nothing found). The text is checked as given and as the person reads
    it (cleaned: NFKC, invisible characters removed), so a zero-width character or full-width letters cannot hide a
    command that the GUI and the CLI then show readable and whole."""
    for text in texts:
        shown = sanitize_untrusted(text or "")
        # The cleaning keeps a few joiners for emoji (ZWJ, variation selectors); they render invisibly, too.
        bare = "".join(ch for ch in shown if unicodedata.category(ch) not in ("Cf", "Mn"))
        for variant in (text or "", shown, bare):
            for rx, what in DANGEROUS_COMMANDS:
                if rx.search(variant):
                    return say(what)
    return None


class DittoError(RuntimeError):
    """Ditto could not answer. str() is a message for the user; it is never shown or stored as an answer."""

    def __init__(self, message: str, *, cause: Optional[BaseException] = None):
        super().__init__(message)
        self.cause = cause


# --- error messages ---------------------------------------------------------------------------------------------

# Errors with a known cause (LLMError.code): the text that says what to change, and the command it names. The
# plain-language cause follows as the details.
_LOGIN = "llm-cli ditto login <provider>"
_WORKSPACE_LOGIN = "llm-cli ditto login anthropic --workspace-id wrkspc_..."
CODE_HINTS = {
    "anthropic.workspace_required": ("dittoerr.workspace_required", _WORKSPACE_LOGIN),
    "anthropic.workspace_invalid": ("dittoerr.workspace_invalid", _WORKSPACE_LOGIN),
    "anthropic.workspace_not_found": ("dittoerr.workspace_not_found", _WORKSPACE_LOGIN),
    "anthropic.admin_key": ("dittoerr.admin_key", _LOGIN),
    "anthropic.profile": ("dittoerr.profile", "llm-cli ditto logout anthropic --method ant_profile"),
    "provider.removed": ("dittoerr.provider_removed", _LOGIN),
}


def _what_to_do(err: BaseException) -> str:
    code = getattr(err, "code", None)
    if code in CODE_HINTS:
        key, command = CODE_HINTS[code]
        return say(key, command=command)
    if isinstance(err, BillingError):  # a PermissionDenied subclass: check it first
        return say("dittoerr.no_credit")
    if isinstance(err, AuthFailed):
        return say("dittoerr.rejected", command=_LOGIN)
    if isinstance(err, PermissionDenied):
        return say("dittoerr.not_allowed")
    if isinstance(err, RateLimited):
        retry_after = getattr(err, "retry_after", None)
        return (say("dittoerr.rate_limit_wait", seconds=int(retry_after) + 1) if retry_after
                else say("dittoerr.rate_limit"))
    if isinstance(err, Refused):
        category = getattr(err, "category", None)
        return say("dittoerr.declined_why", reason=category) if category else say("dittoerr.declined")
    if isinstance(err, Truncated):
        return say("dittoerr.truncated")
    if isinstance(err, ProviderTimeout):
        return say("dittoerr.timeout")
    if isinstance(err, ProviderUnavailable):
        return say("dittoerr.unavailable")
    if isinstance(err, NotConfigured):
        return say("dittoerr.not_set_up", command=_LOGIN)
    if isinstance(err, InvalidOutput):
        return say("dittoerr.invalid_output")
    if isinstance(err, BadRequest):
        return say("dittoerr.bad_request")
    return say("dittoerr.failed")


def describe_llm_error(err: BaseException) -> str:
    """A message for the person: what happened and what to do; the provider's own (redacted) text follows. English, as a
    Said: a window shows it in its own language (utils/said.py)."""
    head, detail = _what_to_do(err), said_of(err)
    return say("dittoerr.details", head=head, detail=detail) if detail.strip() else head


# --- structured answers -----------------------------------------------------------------------------------------

# NVIDIA's prebuilt development images are an explicit opt-in of the user (decision D6): typed as the base image in the
# module wizard or `llm-cli module create`. A proposal, which a probe file can steer, never carries one; without it the
# GPU template provisions CUDA from the pinned redist archives.
PREBUILT_CUDA_IMAGE = re.compile(r"(?:^|/)nvidia/cuda(?:[:@]|$)", re.IGNORECASE)
PREBUILT_CUDA_REFUSAL = ("a prebuilt nvidia/cuda image is the user's explicit opt-in, never part of a proposal; "
                         "propose ubuntu:22.04 (CUDA comes from the framework's pinned redist archives)")


def _limit(value: str, size: int, name: str) -> str:
    # Lengths are checked here, not in the JSON schema: not every provider's strict mode accepts maxLength.
    value = value.strip()
    if len(value) > size:
        raise ValueError(f"{name} is longer than {size} characters")
    return value


class HealingAnalysis(BaseModel):
    """Ditto's analysis of a failed build. Shown to the user as a manual step; never executed."""
    model_config = ConfigDict(extra="forbid")

    summary: str = Field(description="One sentence: what went wrong")
    root_cause: str = Field(description="Technical explanation of the cause")
    fix_command: str = Field(description="Suggested manual step: one shell command or a short instruction. The "
                                         "user runs it; the framework never does.")
    confidence: float = Field(ge=0, le=1, description="How sure you are, from 0 to 1")
    target: Literal["HOST", "DEVICE"] = Field(description="HOST: the build machine; DEVICE: the edge device")

    @field_validator("summary")
    @classmethod
    def _summary(cls, v: str) -> str:
        v = _limit(v, 300, "summary")
        if not v:
            raise ValueError("summary is empty")
        return v

    @field_validator("root_cause", "fix_command")
    @classmethod
    def _texts(cls, v: str, info) -> str:
        return _limit(v, 2000, info.field_name)


MODULE_DIFF_CHARS = 20000   # a module repair's unified diff


class ModuleRepairAnalysis(BaseModel):
    """Ditto's repair of a generated module from its failed build's log: a unified diff of the module's files, shown
    in the edit step; only the person saves it, and nothing in it is ever run as a command."""
    model_config = ConfigDict(extra="forbid")

    summary: str = Field(description="One sentence: what went wrong in the module")
    root_cause: str = Field(description="The cause; say so when it is unclear or outside the module")
    diff: str = Field(description="A unified diff of the module's files ('--- a/<file>', '+++ b/<file>', '@@' hunks "
                                  "against the files as given); empty when the module needs no change")
    confidence: float = Field(ge=0, le=1, description="How sure you are, from 0 to 1")

    @field_validator("summary")
    @classmethod
    def _summary(cls, v: str) -> str:
        v = _limit(v, 300, "summary")
        if not v:
            raise ValueError("summary is empty")
        return v

    @field_validator("root_cause")
    @classmethod
    def _cause(cls, v: str) -> str:
        return _limit(v, 2000, "root_cause")

    @field_validator("diff")
    @classmethod
    def _diff(cls, v: str) -> str:
        if len(v) > MODULE_DIFF_CHARS:
            raise ValueError(f"diff is longer than {MODULE_DIFF_CHARS} characters")
        return v


class PortedLines(BaseModel):
    """Ditto's lines for one place a fork and its upstream both changed (Core/fork_port.py): part of a patch the person
    reviews in the module's edit step."""
    model_config = ConfigDict(extra="forbid")

    lines: str = Field(description="The complete lines of this place afterwards, with their indentation; empty when "
                                   "nothing stands there")
    reason: str = Field(description="One sentence: what was kept of each side and what is uncertain")

    @field_validator("lines")
    @classmethod
    def _lines(cls, v: str) -> str:
        if len(v) > MODULE_DIFF_CHARS:
            raise ValueError(f"lines is longer than {MODULE_DIFF_CHARS} characters")
        if re.search(r"^(?:<{7,}|>{7,}|\|{7,}|={7,}$|`{3,})", v, re.MULTILINE):
            raise ValueError("lines holds a conflict mark or a code fence; give the lines of the file only")
        return v

    @field_validator("reason")
    @classmethod
    def _reason(cls, v: str) -> str:
        return _limit(v, 300, "reason")


class AnswerFact(BaseModel):
    """One fact of an answer as the model names it; Core/answer_facts.check_answer_fact decides about it."""
    model_config = ConfigDict(extra="forbid")

    key: str = Field(description="kind:subject/property, for example chip:rk3588/npu_tops")
    value_type: Literal["text", "number", "version"]
    value: str = Field(description="The value as the page writes it")
    page: str = Field(description="The number of the page that states it: P1, P2 ...")
    quote: str = Field(description="20 to 400 characters copied exactly from that page's excerpt, with the value in "
                                   "them")


class AnswerFacts(BaseModel):
    """The facts of an answer the pages it rested on state."""
    model_config = ConfigDict(extra="forbid")

    facts: List[AnswerFact] = Field(description="At most five; empty when no excerpt states a fact of the answer")


class CannotAnswer(BaseModel):
    """A model's statement that it cannot do a task, with the specific reason (design 1.3). "Untested" is not a
    reason; the framework accepts it only when its own check of the task input agrees."""
    model_config = ConfigDict(extra="forbid")

    reason: CannotReason = Field(description="Why: missing_information, not_supported, no_tool, "
                                                        "permission_denied, needs_person, hardware_unavailable, "
                                                        "insufficient_resources or limit_reached")
    missing: str = Field(description="Exactly what is missing or impossible")
    next_step: str = Field(description="What the user can do about it")

    @field_validator("missing", "next_step")
    @classmethod
    def _texts(cls, v: str, info) -> str:
        return _limit(v, 500, info.field_name)


class DittoCannot(DittoError):
    """Ditto did not do the task and says why. `confirmed`: the framework's own check of the task input agrees
    (e.g. neither a probe nor a board was given); otherwise the reason is only the model's statement."""

    # What the person reads for each reason code (speaking names, DESIGN round 4 item 1); the code stays on .cannot.
    REASONS = ("missing_information", "not_supported", "no_tool", "permission_denied", "needs_person",
               "hardware_unavailable", "insufficient_resources", "limit_reached")

    def __init__(self, cannot: CannotAnswer, confirmed: bool, *, missing: str = "", next_step: str = ""):
        """`missing`, `next_step`: the framework's own sentences for them (utils/said.py), which the answer's plain
        text fields cannot keep."""
        self.cannot, self.confirmed = cannot, confirmed
        reason = cannot.reason if cannot.reason in self.REASONS else "other"
        super().__init__(say("dittoerr.cannot" if confirmed else "dittoerr.cannot_unconfirmed",
                             reason=say(f"dittoerr.why.{reason}"),
                             missing=missing or sanitize_untrusted(cannot.missing, 500),
                             next_step=next_step or sanitize_untrusted(cannot.next_step, 500)))


# A module answer that says `cannot` keeps the other fields only as placeholders (strict decoding makes the model
# send every field); they are never used.
_CANNOT_PLACEHOLDERS = {"module_name": "cannot", "architecture": "aarch64", "sdk": "none",
                        "base_os": "debian:bookworm-slim", "packages": [], "cpu_flags": "", "cmake_flags": "",
                        "setup_commands": "", "quantization_logic": "", "assumptions": [], "base_image_reason": "",
                        "package_sources": [], "pip_packages": [], "pip_index_url": "", "pinned_downloads": []}


class ModuleDefinition(BaseModel):
    """A hardware target module proposed from a probe file (input of the module generator)."""
    model_config = ConfigDict(extra="forbid")

    module_name: str = Field(description="Short target name: letters, digits, space, '_', '.', '-'; at most 64")
    architecture: ArchitectureName
    sdk: str = Field(description="SDK or vendor stack, e.g. rknn-toolkit2, cuda, none")
    base_os: str = Field(description="Docker base image as image:tag, e.g. debian:bookworm-slim (a Docker Official "
                                     "Image is preferred; CUDA targets get CUDA from the framework's pinned redist "
                                     "archives, so no nvidia/cuda image); never an invented digest")
    packages: List[str] = Field(description="Debian/Ubuntu package names for the build image")
    cpu_flags: str = Field(description="GCC flags for the target CPU, e.g. -mcpu=cortex-a76: the config stage uses "
                                       "them for the board package's cross build, and the plan from the board's "
                                       "probe comes after them and wins where it decides; may be empty")
    cmake_flags: str = Field(description="CMake options of llama.cpp, e.g. -DGGML_NATIVE=OFF: the config stage uses "
                                         "them for the board package's cross build, and the plan from the board's "
                                         "probe comes after them and wins where it decides; may be empty")
    setup_commands: str = Field(description="Bash the source stage runs once before converting, as the unprivileged "
                                            "build user and without network (e.g. exporting SDK variables; what it "
                                            "exports reaches the later stages); may be empty")
    quantization_logic: str = Field(description="Body of the bash `case \"$QUANT_TYPE\" in` block of the convert stage "
                                                "(modules/convert_module.sh)")
    assumptions: List[str] = Field(default_factory=list,
                                   description="Values you guessed rather than read from the probe or the "
                                               "documentation, each with what to check first; at most 10")
    base_image_reason: str = Field(default="", description="Why this base image; required when base_os is not a "
                                                           "Docker Official Image (e.g. a vendor image)")
    package_sources: List[PackageSourceIn] = Field(default_factory=list,
                                                   max_length=INPUT_LIST_BOUNDS["package_sources"],
                                                   description="Vendor apt repositories with their signing key "
                                                               "(usually at most 3)")
    pip_packages: List[str] = Field(default_factory=list, max_length=INPUT_LIST_BOUNDS["pip_packages"],
                                    description="Vendor Python packages, each pinned as name==version (usually at "
                                                "most 30)")
    pip_index_url: str = Field(default="", max_length=300,
                               description="One https Python package index for pip_packages; empty: PyPI")
    pinned_downloads: List[PinnedDownloadIn] = Field(default_factory=list,
                                                     max_length=INPUT_LIST_BOUNDS["pinned_downloads"],
                                                     description="Vendor files with https address, size and sha256 "
                                                                 "(usually at most 5); never llama.cpp")
    cannot: Optional[CannotAnswer] = Field(default=None, description="Only when there is nothing to base a module "
                                                                     "on; untested hardware is no reason")

    @model_validator(mode="before")
    @classmethod
    def _cannot_placeholders(cls, data: Any) -> Any:
        if isinstance(data, dict) and isinstance(data.get("cannot"), dict):
            return {**_CANNOT_PLACEHOLDERS, "cannot": data["cannot"]}
        return data

    @model_validator(mode="after")
    def _base_image(self):
        if self.cannot is None and not is_official_image(self.base_os) and not self.base_image_reason:
            raise ValueError("base_image_reason is required when base_os is not a Docker Official Image "
                             f"('{self.base_os}' comes from {self._registry()})")
        return self

    def _registry(self) -> str:
        from orchestrator.utils.image_ref import split_image
        info = split_image(self.base_os)
        return f"{info['registry']}, image {info['repository']}"

    @field_validator("assumptions")
    @classmethod
    def _assumptions(cls, v: List[str]) -> List[str]:
        if len(v) > 10:
            raise ValueError("assumptions has more than 10 entries")
        return [_limit(a, 300, "an assumption") for a in v if a.strip()]

    @field_validator("base_image_reason")
    @classmethod
    def _reason(cls, v: str) -> str:
        return _limit(v, 1000, "base_image_reason")

    @field_validator("module_name")
    @classmethod
    def _name(cls, v: str) -> str:
        v = v.strip()
        if not MODULE_NAME_RE.fullmatch(v):
            raise ValueError("module_name must be 1-64 letters, digits, spaces, '_', '.' or '-', starting with a "
                             "letter or digit")
        return v

    @field_validator("sdk", "base_os", "cpu_flags", "cmake_flags")
    @classmethod
    def _short(cls, v: str, info) -> str:
        return _limit(v, 500, info.field_name)

    @field_validator("base_os")
    @classmethod
    def _no_prebuilt_cuda(cls, v: str) -> str:
        if PREBUILT_CUDA_IMAGE.search(v):
            raise ValueError(PREBUILT_CUDA_REFUSAL)
        return v

    @field_validator("setup_commands", "quantization_logic")
    @classmethod
    def _code(cls, v: str, info) -> str:
        return _limit(v, 8000, info.field_name)

    @field_validator("packages")
    @classmethod
    def _packages(cls, v: List[str]) -> List[str]:
        if len(v) > 100:
            raise ValueError("packages has more than 100 entries")
        return [p.strip() for p in v if p.strip()]


def proposal_facts(definition: Union["ModuleDefinition", Dict[str, Any]]) -> str:
    """proposal_lines as the command line and an AI read it."""
    return "\n".join(proposal_lines(definition))


def proposal_lines(definition: Union["ModuleDefinition", Dict[str, Any]]) -> List[str]:
    """What the person must see before an AI-proposed module is created, besides its values: the base image block
    (registry, digest, Docker Official Image or plainly another registry, the image build runs with network, the
    AI's reason), the values the AI guessed, and that the module is untested."""
    data = definition.model_dump() if isinstance(definition, BaseModel) else dict(definition)
    lines = base_image_lines(str(data.get("base_os") or ""), str(data.get("base_image_reason") or ""))
    assumptions = [sanitize_untrusted(str(a), 300) for a in data.get("assumptions") or [] if str(a).strip()]
    if assumptions:
        lines.append(say("module.fact.guessed"))
        lines += [say("module.fact.entry", text=a) for a in assumptions]
    from orchestrator.Core.module_generator import vendor_fact_lines
    vendor = [sanitize_said(line, 600) for line in vendor_fact_lines(data)]
    if vendor:
        lines.append(say("module.fact.vendor_software"))
        lines += [say("module.fact.entry", text=line) for line in vendor]
    lines.append(say("module.fact.untested"))
    return lines


def ai_module_description(name: str, assumptions: Sequence[Any], lead: str = "") -> str:
    """The description of a target module made from Ditto's proposal (`llm-cli module generate-ai` and the module
    wizard alike): untested is a fact to state, not a reason to refuse, so it says so, with the values Ditto guessed
    (brackets removed: target.yml must not look like a template placeholder). `lead`: the person's own words for the
    module (the module wizard's Description field), kept in front of that note."""
    cleaned = [re.sub(r"[\[\]{}]", "", str(a)).strip() for a in assumptions or [] if str(a).strip()]
    description = f"AI-generated target for {name}, untested on real hardware"
    if cleaned:
        description += ". Assumptions: " + "; ".join(cleaned)[:1500]
    lead = " ".join(str(lead or "").split()).rstrip(".")
    return f"{lead}. {description}" if lead else description


# provider_problem() and the settings overlay for one run (RunSettings) are the shared ones of Core/ai_override.py
# (imported above): `module generate-ai --provider --model`, the module wizard's "for this analysis only", `ditto
# ask/eval --provider --model`, the chat panel's "For this question" and Ditto > Evaluation... check a provider with
# the same words and read the chosen values over the saved settings the same way.


def pin_base_image(definition: "ModuleDefinition", offline: bool = False, client: Any = None,
                   config: Any = None) -> "ModuleDefinition":
    """The proposal with its base image pinned to the digest its tag points at now (DESIGN round 3), before the
    person is asked: the module is written with exactly the digest shown (`llm-cli module generate-ai` and the
    module wizard's AI import alike). A reference with a digest stays as it is. Raises ImageLookupError (with
    .next) when the tag cannot be resolved (offline mode, the registry cannot be reached). `config`: the settings
    for the offline image rule (pin_reference)."""
    if "@sha256:" in definition.base_os:
        return definition
    return definition.model_copy(update={"base_os": pin_reference(definition.base_os, offline=offline, client=client,
                                                                  config=config)})


def pin_reference(reference: str, offline: bool = False, client: Any = None, config: Any = None) -> str:
    """The image reference pinned to the digest its tag points at now (one that has a digest stays as it is): what an
    AI-made module is written with, also for a base image an AI filled into the module wizard through the GUI tools.
    Network: call it off the GUI thread. Raises ImageLookupError (with .next) when the tag cannot be resolved. In
    offline mode the offline image rule decides (utils/image_ref.offline_pull_refusal with `config`): a registry the
    one locality rule counts as local (this computer, the own network) is still asked; any other is not."""
    if "@sha256:" in reference:
        return reference
    if offline and config is not None:
        from orchestrator.utils.image_ref import offline_pull_refusal
        offline = bool(offline_pull_refusal(reference, config))
    from orchestrator.utils.image_registry import inspect_image
    return inspect_image(reference, offline=offline, client=client).pinned


class OptimizerRecommendation(BaseModel):
    """Build settings for a model on a target (format and quantization from the target's own options)."""
    model_config = ConfigDict(extra="forbid")

    format: str = Field(description="One of the offered formats")
    quantization: str = Field(description="One of the quantization types offered for that format")
    optimization: DittoOptimization
    explanation: str = Field(description="Why, in one to three sentences")
    cannot: Optional[CannotAnswer] = Field(default=None, description="Only when no offered format takes this model; "
                                                                     "an unmeasured board is no reason")

    @field_validator("explanation")
    @classmethod
    def _explanation(cls, v: str) -> str:
        return _limit(v, 1500, "explanation")


class BuildAdvice(OptimizerRecommendation):
    """Ditto's recommendation with the framework's own facts (Ditto as the pilot): the memory on the board at the chosen
    quantization and a warning when none of the offered ones fits. These fields are never part of the model's answer
    schema (OptimizerRecommendation is): only the framework's estimate fills them."""
    memory: Optional[str] = Field(default=None, description="The memory estimate's line for the chosen quantization")
    warning: Optional[str] = Field(default=None, description="Set when no offered quantization fits the board")
    fits: Optional[bool] = Field(default=None, description="Whether the chosen quantization fits; None when unknown")
    alternatives: List[Dict[str, Any]] = Field(
        default_factory=list, description="Smaller models of the same family that fit, when this one fits at no type "
                                          "(model, quantization, need_mib, ram_mib); Ditto never switches by itself")
    host: Optional[str] = Field(default=None, description="This computer's check of the chosen build: disk, memory "
                                                          "of the conversion, graphics memory when it uses the GPU")
    host_state: Optional[str] = Field(default=None, description="fits, tight, does_not_fit or unknown")
    host_warning: Optional[str] = Field(default=None, description="Set when this computer may not manage the build, "
                                                                  "with what would work instead")


# --- chat history -----------------------------------------------------------------------------------------------

@dataclass
class ToolUse:
    """One tool call during a chat turn, for the transcript."""
    name: str
    title: str
    ok: bool
    detail: str = ""  # why it failed or was not run (the model saw the same text)
    # The result as the model saw it (filtered by the registry, wrapped as untrusted data), for a caller that shows it
    # (the ACP agent's tool_call_update); not part of the transcript and not compared.
    output: str = field(default="", compare=False, repr=False)


@dataclass
class ChatTurn:
    """Where the person who asks sits and what the caller listens to during one chat turn (DittoCoder.chat `turn`).
    The defaults are the chat as the GUI and the CLI have it.

    channel            ToolContext.channel of every tool call ("acp" for an editor that drives Ditto, None otherwise)
    client             the asking program's self-reported label (a label for people and the audit, never trusted)
    pending_approvals  a question nobody can answer in the caller's channel becomes a pending approval in the
                       framework (as for an MCP client) instead of a refusal
    cancel             set by the caller to end the turn: no further model turn or tool call starts, a running handler
                       that checks its context's cancel event stops early; the reply's stop is "cancelled"
    on_text            the text of a model turn that also calls tools (what the model says between its calls)
    on_tool_start      (name, title, arguments) right before a tool call goes to the registry"""
    channel: Optional[str] = None
    client: str = ""
    pending_approvals: bool = False
    cancel: Optional[Any] = None          # a threading.Event
    on_text: Optional[Callable[[str], None]] = None
    on_tool_start: Optional[Callable[[str, str, Dict[str, Any]], None]] = None


def tool_note(use: ToolUse) -> str:
    """The transcript line of a tool use (plain text)."""
    return f"Used tool: {use.title}" if use.ok else f"Tool not run: {use.title} ({use.detail})"


@dataclass
class ChatReply:
    question: str
    text: str
    # the results that close an earlier turn's open tool calls (CALL_NOT_RUN), the user turn and everything the model
    # and the tools added, in order
    new_messages: List[Message]
    new_conversation: bool = False    # earlier turns were summarized into a new conversation
    tools: List[ToolUse] = field(default_factory=list)
    stop: str = "end"                 # end | max_tokens | max_steps | cancelled
    provider: str = ""
    model: str = ""
    usage: Usage = field(default_factory=Usage)
    # True only once, for a saved conversation of the removed remote mode (a history whose tool source names a
    # framework on another computer): its tool calls named that computer's objects, so it starts anew.
    source_changed: bool = False
    # Why earlier turns were summarized (new_conversation): "long", or "no_tools" for a conversation with tool turns
    # asked without tools (tool turns need the tool definitions, which a question without tools does not send).
    new_conversation_reason: str = ""
    # The newest earlier turns a compaction kept word for word, the summary in front of the first (ChatHistory.apply
    # puts them before new_messages); empty when everything was summarized or nothing was compacted.
    kept_messages: List[Message] = field(default_factory=list)
    # What a compaction did (summary, summarized, kept, before, after, window), for the record ChatHistory keeps.
    compaction: Optional[Dict[str, Any]] = None
    # The turn's budget (llm/context_budget.TurnBudget) and the lines of what was compacted or cut, as the framework's
    # text keys with closed parameters (the chat panel's did lines in the Ditto console).
    budget: Any = None
    context_lines: List[Any] = field(default_factory=list)
    # The cloud cache (llm/cloud_cache.py): the conversation's sums after this turn (CacheTally, kept by
    # ChatHistory.apply), the turn's own numbers, and the did lines of the turn (the soft cap's line among them);
    # cache_cap is True in the turn that crossed the person's ai_cache_cost_limit (a notice; caching goes on).
    cache: Any = None
    cache_turn: Any = None
    cache_lines: List[Any] = field(default_factory=list)
    cache_cap: bool = False
    # What the prompt filter replaced in the turn's last request and put back in its answer (llm/filter_report.py);
    # None for a local model and when nothing was replaced. The report says no value; it finds the stretches of the
    # person's own text to mark (FilterReport.stretches).
    filter: Any = None
    # What the answer teaches Ditto's archive, under way in the background (Core/answer_facts.Learning); None when
    # there is nothing to learn from it.
    learning: Any = field(default=None, compare=False, repr=False)


# The transcript notice of a conversation summarized into a new one, by ChatReply.new_conversation_reason (the chat
# panel's chat.notice.new_conversation and chat.notice.new_conversation_no_tools).
NEW_CONVERSATION_NOTICES = {
    "long": "The conversation got long: Ditto summarized it and continues in a new conversation.",
    "no_tools": "Answered without tools: Ditto summarized the conversation, which used tools, and continues in a new "
                "conversation.",
}


class TranscriptEntry(BaseModel):
    role: Literal["user", "assistant", "tool", "notice"]
    text: str


# The notice of a conversation of the removed remote mode that starts anew (the chat panel's chat.notice.source_local).
SOURCE_LOCAL_NOTICE = "Ditto now uses its own tools: a new conversation."
COMPACTION_UNDONE_NOTICE = "The latest compaction was undone: the original conversation is back."
# The first words of the summary block a compaction puts in front of a turn (undo takes it out again).
SUMMARY_LEAD = "Summary of our earlier conversation, for context:\n"


class ChatHistory:
    """
    Ditto's chat, persisted as JSON (mode 0600) in the per-user state directory.

    messages    the current API conversation, append-only, with the providers' own assistant turns
    transcript  what the chat window shows, across conversations (tool uses and notices included)

    The file of earlier versions held a plain [{"role", "content"}] list; it is migrated on load. Versions 2 and 3
    are read as they are; the fields the removed remote mode wrote (a tool source naming another computer, a tool
    use's place) are read and ignored, and such a conversation starts anew once (ChatReply source_changed).
    """

    FILE_NAME = "chat_history.json"
    VERSION = 4
    READS = (2, 3, 4)
    MAX_TRANSCRIPT = 500

    def __init__(self, path: Optional[Path] = None):
        self.path = Path(path) if path else None
        self.messages: List[Message] = []
        self.transcript: List[TranscriptEntry] = []
        self.tool_source = "local"  # kept in the file for earlier readers; "mcp:..." came from the removed remote mode
        # Every compaction, oldest first (version 4): id, at, reason, summary, the original messages (as saved), how
        # many messages of the conversation it made ("made") and whether the summary sits in the question's turn.
        self.compactions: List[Dict[str, Any]] = []
        # The cloud cache's sums of this conversation (llm/cloud_cache.CacheTally as a dict; Clear chat clears them).
        self.cache: Dict[str, Any] = {}

    @classmethod
    def in_state_dir(cls, state_dir: Path) -> "ChatHistory":
        return cls.load(Path(state_dir) / cls.FILE_NAME)

    @classmethod
    def load(cls, path: Path) -> "ChatHistory":
        history = cls(path)
        try:
            raw = json.loads(Path(path).read_text(encoding="utf-8"))
        except FileNotFoundError:
            return history
        except (OSError, ValueError) as e:
            logger.warning(f"Chat history {path} cannot be read ({e.__class__.__name__}); starting a new one.")
            history._keep_copy()
            return history
        if isinstance(raw, list):
            history._migrate_plain(raw)
            history.save()
        elif isinstance(raw, dict) and raw.get("version") in cls.READS:
            history._read(raw)
        else:
            logger.warning(f"Chat history {path} has an unknown format; starting a new one.")
            history._keep_copy()
        return history

    def _migrate_plain(self, entries: list) -> None:
        for entry in entries:
            if (not isinstance(entry, dict) or entry.get("role") not in ("user", "assistant")
                    or not isinstance(entry.get("content"), str)):
                continue  # damaged entries are skipped; only the two known keys are kept
            self.messages.append(Message(role=entry["role"], content=entry["content"]))
            self.transcript.append(TranscriptEntry(role=entry["role"], text=entry["content"]))

    def _read(self, raw: dict) -> None:
        source = raw.get("tool_source")
        self.tool_source = source if isinstance(source, str) and source else "local"
        transcript = raw.get("transcript")
        for entry in transcript if isinstance(transcript, list) else []:
            try:
                self.transcript.append(TranscriptEntry.model_validate(entry))
            except ValidationError:
                continue
        cache = raw.get("cache")
        self.cache = dict(cache) if isinstance(cache, dict) else {}
        compactions = raw.get("compactions")
        for record in compactions if isinstance(compactions, list) else []:
            if (isinstance(record, dict) and isinstance(record.get("messages"), list)
                    and isinstance(record.get("made"), int)):
                self.compactions.append(record)
        messages = raw.get("messages")
        try:
            if messages is not None and not isinstance(messages, list):
                raise ValueError("messages is not a list")
            self.messages = [Message.model_validate(m) for m in messages or []]
            if not conversation_is_consistent(self.messages):
                # Every provider rejects a conversation that goes on after an unanswered call (an OpenAI-compatible
                # server may have accepted it): every later question on it would fail.
                raise ValueError("tool calls and tool results do not pair up")
        except (ValidationError, ValueError):
            # A conversation with a missing turn could pair a tool call with the wrong result: start anew.
            self.messages = []
            self.transcript.append(TranscriptEntry(role="notice", text="The saved conversation could not be read; "
                                                                       "Ditto starts a new one."))

    def _keep_copy(self) -> None:
        if self.path is None:
            return
        try:
            bad = self.path.with_name(self.path.name + ".bad")
            os.replace(self.path, bad)
        except OSError:
            pass

    def save(self) -> bool:
        if self.path is None:
            return True
        data = {"version": self.VERSION, "tool_source": self.tool_source,
                "messages": [m.model_dump(mode="json", exclude_defaults=True) for m in self.messages],
                "transcript": [t.model_dump() for t in self.transcript]}
        if self.compactions:
            data["compactions"] = self.compactions
        if self.cache:
            data["cache"] = self.cache
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            fd, tmp = tempfile.mkstemp(dir=self.path.parent, prefix=f".{self.path.name}.")
            try:
                with os.fdopen(fd, "w", encoding="utf-8") as f:
                    json.dump(data, f, ensure_ascii=False)
                os.chmod(tmp, 0o600)
                os.replace(tmp, self.path)
            except BaseException:
                try:
                    os.unlink(tmp)
                except OSError:
                    pass
                raise
            return True
        except OSError as e:
            logger.warning(f"Could not save the chat history: {e}")
            return False

    def migrating(self) -> bool:
        """Whether this conversation comes from the removed remote mode (its tool source names a framework on another
        computer): its tool calls named that computer's objects, so it starts anew once."""
        source = self.tool_source if isinstance(self.tool_source, str) else ""
        return source.startswith("mcp:")

    def apply(self, reply: ChatReply) -> None:
        """Appends a finished turn (only finished turns: an error is not an answer)."""
        if reply.source_changed:
            self.messages = []
            self.transcript.append(TranscriptEntry(role="notice", text=SOURCE_LOCAL_NOTICE))
        elif reply.new_conversation:
            if self.messages:
                self._keep_compaction(reply)
            self.messages = list(reply.kept_messages)
            notice = NEW_CONVERSATION_NOTICES.get(reply.new_conversation_reason, NEW_CONVERSATION_NOTICES["long"])
            self.transcript.append(TranscriptEntry(role="notice", text=notice))
        self.tool_source = "local"
        if reply.cache is not None:
            self.cache = reply.cache.model_dump() if hasattr(reply.cache, "model_dump") else dict(reply.cache)
        self.messages.extend(reply.new_messages)
        self.transcript.append(TranscriptEntry(role="user", text=reply.question))
        for use in reply.tools:
            self.transcript.append(TranscriptEntry(role="tool", text=tool_note(use)))
        self.transcript.append(TranscriptEntry(role="assistant", text=reply.text))
        del self.transcript[:-self.MAX_TRANSCRIPT]

    def _keep_compaction(self, reply: ChatReply) -> None:
        """The original conversation of a compaction, kept (never lost) for reading and undo."""
        from datetime import datetime, timezone
        info = dict(reply.compaction or {})
        number = 1 + max([int(str(r.get("id", "c0"))[1:] or 0) for r in self.compactions
                          if str(r.get("id", "")).startswith("c") and str(r.get("id"))[1:].isdigit()] or [0])
        self.compactions.append({
            "id": f"c{number}", "at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "reason": reply.new_conversation_reason or "long", "summary": str(info.get("summary") or ""),
            "summarized": int(info.get("summarized") or len(self.messages)),
            "kept": int(info.get("kept") or 0), "window": info.get("window"), "before": info.get("before"),
            "after": info.get("after"),
            "messages": [m.model_dump(mode="json", exclude_defaults=True) for m in self.messages],
            "made": len(reply.kept_messages), "summary_in_question": not reply.kept_messages})

    def compaction_messages(self, record: Dict[str, Any]) -> List[Message]:
        """The original messages a compaction record keeps."""
        return [Message.model_validate(m) for m in record.get("messages") or []]

    def undo_compaction(self) -> Optional[Dict[str, Any]]:
        """Undoes the newest compaction: its original messages come back in front of everything said after it (the
        summary taken out of the question's turn where it sat there). The record is returned and no longer kept; None
        when there is none or the result would not be a consistent conversation (nothing is changed then)."""
        if not self.compactions:
            return None
        record = self.compactions[-1]
        try:
            original = self.compaction_messages(record)
        except ValidationError:
            return None
        made = int(record.get("made") or 0)
        rest = [m.model_copy() for m in self.messages[made:]]
        if record.get("summary_in_question") and rest and isinstance(rest[0].content, list):
            blocks = [b for b in rest[0].content
                      if not (b.get("type") == "text" and str(b.get("text", "")).startswith(SUMMARY_LEAD))]
            if len(blocks) == 1 and blocks[0].get("type") == "text":
                rest[0] = rest[0].model_copy(update={"content": blocks[0].get("text", "")})
            elif blocks:
                rest[0] = rest[0].model_copy(update={"content": blocks})
        restored = original + rest
        if not conversation_is_consistent(restored):
            return None
        self.compactions.pop()
        self.messages = restored
        self.transcript.append(TranscriptEntry(role="notice", text=COMPACTION_UNDONE_NOTICE))
        del self.transcript[:-self.MAX_TRANSCRIPT]
        return record

    def clear(self) -> None:
        self.messages = []
        self.transcript = []
        self.compactions = []
        self.tool_source = "local"


def render_transcript(messages: Sequence[Message], tool_text: int = 800) -> str:
    """A conversation as plain text (for summaries); tool results are shortened."""
    lines = []
    for msg in messages:
        if msg.role == "tool":
            text = msg.text()
            lines.append(f"[tool result{' (error)' if msg.is_error else ''}] "
                         f"{text[:tool_text]}{' ...' if len(text) > tool_text else ''}")
            continue
        if msg.text():
            lines.append(f"{msg.role}: {msg.text()}")
        for call in msg.tool_calls:
            lines.append(f"[tool call] {call.name} {json.dumps(call.arguments, ensure_ascii=False, default=str)}")
    return "\n".join(lines)


# --- prompts ----------------------------------------------------------------------------------------------------
# The task texts live in orchestrator/llm/task_prompts.py, one source for Ditto and the MCP prompts.

# SUMMARY_SYSTEM, the conversation summary's system text, lives there too (imported above under the same name).


def _text_block(text: str) -> Dict[str, str]:
    return {"type": "text", "text": text}


# --- Ditto ------------------------------------------------------------------------------------------------------

NO_ANSWER = "(Ditto gave no answer.)"
ANSWER_FACTS_CHARS = 12000   # the answer and the excerpts of an answer-facts task


class DittoCoder:
    """Ditto: chat with tools, build-log analysis, module generation and build recommendations."""

    def __init__(self, framework_manager: Any = None, *, config_manager: Any = None, secrets_manager: Any = None,
                 client: Optional[LLMClient] = None, registry: Any = None):
        self.logger = logger
        self.framework = framework_manager
        self.config = config_manager if config_manager is not None else getattr(framework_manager, "config", None)
        self._secrets = secrets_manager
        self._client = client
        self._own_client = client is None  # an injected client (tests, tools) is kept by reload()
        self._registry_override = registry

    # --- settings and wiring ------------------------------------------------------------------------------
    def _cfg(self, key: str, default: Any = None) -> Any:
        try:
            value = self.config.get(key, default) if self.config is not None else default
        except Exception:
            value = default
        return default if value is None else value

    @property
    def offline_mode(self) -> bool:
        """Only local providers are used (read live from the settings: utils/locality.offline_mode, the one offline
        check)."""
        from orchestrator.utils.locality import offline_mode
        return offline_mode(self.config)

    @property
    def client(self) -> LLMClient:
        if self._client is None:
            secrets = self._secrets if self._secrets is not None else getattr(self.framework, "secrets_manager", None)
            self._client = LLMClient(self.config, secrets)
        return self._client

    def reload(self) -> None:
        """Drops the provider clients so changed settings and keys take effect on the next call (the settings
        themselves are read on every call)."""
        if self._own_client:
            self._client = None

    def _registry(self):
        return self._registry_override if self._registry_override is not None \
            else getattr(self.framework, "tool_registry", None)

    def knowledge_base(self) -> Any:
        """The framework's knowledge base, or None while it is switched off."""
        return self._rag_manager()

    def _rag_manager(self):
        if self.framework is None or not self._cfg("enable_rag_knowledge", False):
            return None
        ensure = getattr(self.framework, "ensure_rag_manager", None)
        return ensure() if ensure else getattr(self.framework, "rag_manager", None)

    def _attach_local_runtime(self, client: LLMClient) -> None:
        """Hands a running managed llama-server to the layer when the "local" provider may be used."""
        if self.framework is None:
            return
        try:
            providers = [client.primary_provider().id]
            providers += [client.catalog.resolve_id(p) or p for p, _ in client.fallback_targets("chat")]
            managed = [pid for pid in providers
                       if getattr(client.catalog.providers.get(pid), "runtime_endpoint", False)]
        except Exception:  # not set up: the call itself reports that
            return
        if not managed:
            return
        try:
            from orchestrator.runtime.llama_server import LocalLLMRuntime
            endpoint = LocalLLMRuntime.from_framework(self.framework).endpoint()
        except Exception as e:  # the runtime is optional; the layer then reports the server as not running
            self.logger.debug(f"Local runtime not available: {e.__class__.__name__}")
            endpoint = None
        for pid in managed:
            if endpoint is None:
                client.set_runtime_endpoint(pid, None)
            else:
                client.set_runtime_endpoint(pid, endpoint.base_url, endpoint.api_key, endpoint.model)

    def _client_for_call(self) -> LLMClient:
        client = self.client
        self._attach_local_runtime(client)
        return client

    def filter_preview(self, text: str) -> Any:
        """What the prompt filter would replace in `text` before it went to Ditto's provider (a FilterReport), or None:
        a local provider, no provider set up, nothing to replace (the chat panel marks the person's own text with it)."""
        try:
            return self._client_for_call().filter_preview(text)
        except Exception:  # noqa: BLE001 - no preview is no problem: the filter still runs when the question is sent
            return None

    def for_run(self, provider: Optional[str] = None, model: Optional[str] = None) -> "DittoCoder":
        """Ditto with the AI provider and/or model chosen for one run only (`--provider/--model`, the module wizard's
        "for this analysis only"): a Ditto of its own on the shared settings overlay (Core/ai_override.ditto_with, the
        same path as the chat panel's "For this question" and Ditto > Evaluation...), so the saved AI settings stay
        unchanged. This Ditto itself when neither is given. DittoError when the provider is unknown or removed."""
        if not provider and not model:
            return self
        problem = provider_problem(self.client.catalog, provider)
        if problem:
            raise DittoError(problem)
        from orchestrator.Core.ai_override import ditto_with, override_values
        return ditto_with(self, override_values(provider, model, ditto=self))

    def pin_base_image(self, definition: "ModuleDefinition") -> "ModuleDefinition":
        """pin_base_image() in this Ditto's offline mode (the settings' offline_mode)."""
        return pin_base_image(definition, offline=self.offline_mode, config=self.config)

    def describe(self, task: str = "chat") -> Dict[str, Any]:
        """Provider and model a call would use (no secrets); raises DittoError when not set up."""
        try:
            return self._client_for_call().describe(task)
        except LLMError as e:
            raise self._error(e) from None

    def is_configured(self, task: str = "chat") -> bool:
        try:
            self._client_for_call().resolve(task)
            return True
        except LLMError:
            return False

    def _error(self, err: LLMError, done: Sequence[str] = ()) -> DittoError:
        """The person's message for a failed request. `done`: titles of the tools that already ran in the failed chat
        turn; the turn is not stored, so the message says so (a build may have started)."""
        self.logger.warning(f"AI request failed: {type(err).__name__}: {err}")
        message = describe_llm_error(err)
        done = list(dict.fromkeys(done))
        if done:
            message = say("dittoerr.already_done", text=message, tools=", ".join(done))
        return DittoError(message, cause=err)

    # --- knowledge base -----------------------------------------------------------------------------------
    def _knowledge(self, query: str, limit: int = 5, rerank: Optional[bool] = None,
                   max_tokens: Optional[int] = None, used: Optional[List[Any]] = None) -> str:
        """Matching knowledge-base excerpts as one untrusted block ("" when disabled or nothing matches), within
        `max_tokens` (default: _excerpt_limit). rerank: see RAGManager.search (None: rag_rerank_default). `used`
        receives the hits (task_prompts.knowledge_excerpts)."""
        if not (query or "").strip():
            return ""
        # The same function builds the knowledge context of the MCP prompts (task_prompts.knowledge_excerpts).
        return knowledge_excerpts(self._rag_manager(), query, limit=limit, rerank=rerank,
                                  max_tokens=self._excerpt_limit() if max_tokens is None else max_tokens,
                                  logger=self.logger, used=used)

    # --- structured answers -------------------------------------------------------------------------------
    def _structured(self, task: str, system: str, prompt: str, output_model: Type[_Model]) -> _Model:
        request = ChatRequest(system=system, messages=[Message.user(prompt)], output_model=output_model, task=task)
        try:
            result = self._client_for_call().chat(request)
        except LLMError as e:
            raise self._error(e) from None
        if not isinstance(result.parsed, output_model):
            raise DittoError(say("dittoerr.no_result"))
        return result.parsed

    def _folder_labels(self) -> Optional[Dict[str, str]]:
        """The framework's own folders by the label an AI may read (output, builds, framework, ...), for the healing
        log; None without a framework (the log then keeps the home-folder rule only)."""
        if self.framework is None:
            return None
        from orchestrator.Core.folder_labels import ai_folder_labels
        return ai_folder_labels(self.framework)

    def analyze_error_log(self, log_content: str, context_info: str = "") -> HealingAnalysis:
        """A fix proposal for a failed build, from the log and context given here and this framework's knowledge
        base. Raises DittoError; the proposal is advice, never executed."""
        log_content = log_content or ""
        # Never reranked: the cross-encoder scores log lines against prose poorly and lost relevant excerpts in the
        # retrieval evaluation (cases tagged log).
        known = self._knowledge(healing_query(log_content), limit=3, rerank=False)
        parts = healing_parts(log_content, context_info, known, roots=self._folder_labels())
        parts.append("Analyze why the build failed and propose one fix.")
        analysis = self._structured("healing", HEALING_SYSTEM, "\n\n".join(parts), HealingAnalysis)
        danger = dangerous_command(analysis.fix_command, analysis.root_cause, analysis.summary)
        if danger:
            raise DittoError(say("dittoerr.danger_proposal", danger=danger))
        return analysis

    def propose_module_repair(self, log_content: str, files: Dict[str, str],
                              context_info: str = "") -> ModuleRepairAnalysis:
        """A change to a generated module from its failed build's log and its files (the edit step's files), as a
        unified diff. The log and the files reach the model cleaned, scrubbed and wrapped as untrusted text. Raises
        DittoError; the diff is a proposal the person reviews in the edit step, never saved or run here."""
        log_content = log_content or ""
        known = self._knowledge(healing_query(log_content), limit=3, rerank=False)
        parts = module_repair_parts(log_content, files, context_info, roots=self._folder_labels())
        if known:
            parts.append("Possibly related knowledge-base excerpts:\n" + known)
        parts.append("Find why the module's build failed and propose one change to its files as a unified diff.")
        answer = self._structured("healing", MODULE_REPAIR_SYSTEM, "\n\n".join(parts), ModuleRepairAnalysis)
        danger = dangerous_command(answer.diff, answer.root_cause, answer.summary)
        if danger:
            raise DittoError(say("dittoerr.danger_repair", danger=danger))
        return answer

    def solve_port_conflict(self, place: Any, context_info: str) -> PortedLines:
        """The lines of one place a fork and its upstream both changed (Core/fork_port.Conflict). Raises DittoError; the
        lines are a proposal the person reviews in the edit step."""
        answer = self._structured("json", PORT_CONFLICT_SYSTEM,
                                  "\n\n".join(port_conflict_parts(place, context_info)), PortedLines)
        danger = dangerous_command(answer.lines, answer.reason)
        if danger:
            raise DittoError(say("dittoerr.danger_repair", danger=danger))
        return answer

    def facts_of_answer(self, answer: str, provider: str, pages: Sequence[Tuple[int, str, str]],
                        keys: Sequence[str] = ()) -> Tuple[List[AnswerFact], int]:
        """(the facts of `answer` its pages state, as the model names them, the tokens the call used). `pages`:
        (number, address, excerpt). The question and the conversation are not part of it. Asked only of `provider`, the
        one that gave the answer, and never along the fallback chain: ([], 0) when Ditto's chat uses another one now.
        Raises DittoError."""
        client = self._client_for_call()
        try:
            if provider and client.resolve("chat").provider != provider:
                return [], 0
            room = min(ANSWER_FACTS_CHARS, self.context_window().tokens * 3 // 2)   # about half of a small window
            prompt = "\n\n".join(answer_fact_parts(answer, pages, keys, room))
            result = client.chat(ChatRequest(system=ANSWER_FACTS_SYSTEM, messages=[Message.user(prompt)],
                                             output_model=AnswerFacts, task="chat"), fallback=False)
        except LLMError as e:
            raise self._error(e) from None
        used = result.usage
        tokens = (used.input_tokens + used.output_tokens + used.cache_read_tokens + used.cache_write_tokens
                  if used is not None else 0)
        return (list(result.parsed.facts) if isinstance(result.parsed, AnswerFacts) else []), tokens

    def _learner(self) -> Any:
        """What takes the proven facts of an answer into Ditto's archive (Core/answer_facts.AnswerLearner), or None."""
        from orchestrator.Core.answer_facts import AnswerLearner
        learner = getattr(getattr(self.framework, "archive_recorder", None), "answers", None)
        return learner if isinstance(learner, AnswerLearner) else None

    def _task_answer(self, task: str, system: str, parts: List[str], output_model: Type[_Model]) -> _Model:
        """A structured answer that may say `cannot`. It is called only when the framework's own check of the task
        input found what the task needs, so a `cannot` is not confirmed: it is asked once more with the rule text
        (untested hardware is no reason), and a second one reaches the person as not confirmed (DittoCannot)."""
        answer = self._structured(task, system, "\n\n".join(parts), output_model)
        if getattr(answer, "cannot", None) is None:
            return answer
        answer = self._structured(task, system, "\n\n".join(parts + [CANNOT_RETRY]), output_model)
        cannot = getattr(answer, "cannot", None)
        if cannot is None:
            return answer
        raise DittoCannot(cannot, confirmed=False)

    def generate_module(self, probe_file: Optional[Path] = None, board: str = "") -> ModuleDefinition:
        """A target module definition from a hardware probe (target_hardware_config.txt), or from the board and its
        SoC (`board`, free text) when there is no probe. With neither there is nothing to base a module on: the
        framework says so itself (DittoCannot, missing_information) and asks no model."""
        probe = ""
        if probe_file is not None:
            probe_file = Path(probe_file)
            if not probe_file.is_file():
                raise FileNotFoundError(say("module.propose.no_probe_file", path=probe_file))
            probe = probe_file.read_text(encoding="utf-8", errors="ignore")
        board = (board or "").strip()
        if not probe.strip() and not board:
            missing, first = say("module.propose.missing"), say("module.propose.next_or_name")
            raise DittoCannot(CannotAnswer(reason="missing_information", missing=missing, next_step=first),
                              confirmed=True, missing=missing, next_step=first)
        # Never reranked either: for this keyword string the floor dropped the relevant excerpts too.
        docs = self._knowledge(module_query(probe, board), rerank=False)
        parts = module_parts(probe, board, docs)
        parts.append("Propose the module definition for this hardware.")
        return self._task_answer("json", MODULE_SYSTEM, parts, ModuleDefinition)

    def _format_notes(self, target: str) -> Dict[str, str]:
        """Label, accepted inputs and notes of each format of `target` (empty without a target registry)."""
        tm = getattr(self.framework, "target_manager", None)
        try:
            caps = tm.get_capabilities(target) if tm is not None else None
        except Exception:
            caps = None
        return format_notes(caps) if caps is not None else {}

    def recommend_build_settings(self, model: str, target: str, options: Mapping[str, Sequence[str]],
                                 board: Optional[str] = None, use_knowledge: bool = False,
                                 notes: Optional[Dict[str, str]] = None,
                                 memory: Optional[Callable[[str], Any]] = None,
                                 alternatives: Optional[Callable[[List[str]], List[Dict[str, Any]]]] = None,
                                 host: Optional[Callable[..., Any]] = None) -> BuildAdvice:
        """Format, quantization and optimization level for `model` on `target`. `options` maps each format the
        target can build to its quantization types; the answer is checked against them. `notes` describes each
        format (label, accepted inputs); by default it comes from the target's capabilities. `memory` (Ditto as the
        pilot): the framework's memory estimate per quantization on the board (BuildService.memory_for); a
        quantization it says does not fit is taken out of the choice before Ditto is asked, the estimates go to Ditto
        as facts, and when none fits the smallest one is returned with a warning (never a refusal). `host`: this
        computer's check before the build per format and quantization (BuildService.host_for): its verdict per format
        goes to Ditto as a fact, and the chosen build's check comes back with the answer, with a warning and what would
        work instead when a part does not fit (the person decides, as before every build)."""
        choices: Dict[str, List[str]] = {str(fmt): [str(q) for q in qs] for fmt, qs in options.items() if qs}
        if not choices:
            raise DittoError(say("dittoerr.no_quant_choice"))
        estimates, smallest = self._memory_choices(choices, memory)
        if estimates and smallest is not None:   # none of the offered quantizations fits: no model call, the warning
            fmt, quant, est = smallest
            try:
                others = list(alternatives(choices[fmt])) if alternatives else []
            except Exception:  # noqa: BLE001 - no alternatives found: the warning alone
                others = []
            return BuildAdvice(format=fmt, quantization=quant, optimization="SIZE", alternatives=others,
                               **self._host_advice(fmt, quant, host, {}),
                               explanation="None of the quantizations this target offers fits the board's memory; "
                                           "this is the smallest one.",
                               memory=est.text("en"), fits=False,
                               warning=f"The model is too large for {board}: even {quant}, the smallest offered "
                                       f"type, needs about {est.need_mib} MB of the {est.ram_mib} MB the board has. "
                                       + ("Smaller models of the same family that fit: " + "; ".join(
                                           f"{a['model']} at {a['quantization']} (about {a['need_mib']} MB)"
                                           for a in others) + ". " if others else "Choose a smaller model. ")
                                       + "The measurement on the board says the real need.")
        if estimates:
            choices = {fmt: [q for q in qs if estimates[(fmt, q)].state != "does_not_fit"]
                       for fmt, qs in choices.items()}
            choices = {fmt: qs for fmt, qs in choices.items() if qs}
        per_format = self._host_per_format(choices, host)
        formats = list(choices)
        quants = sorted({q for qs in choices.values() for q in qs})
        # The JSON schema itself lists the choices, so constrained decoding can only produce offered values;
        # the quantization is checked below per format (case-insensitively, like the target capabilities). The
        # formats are this target's, known only now: a Literal made at run time, which no type checker reads.
        format_enum: Dict[str, JsonValue] = {"enum": [*formats]}
        quantization_enum: Dict[str, JsonValue] = {"enum": [*quants]}
        schema = create_model(
            "OptimizerRecommendation", __base__=OptimizerRecommendation,
            format=(Literal[tuple(formats)],  # ty: ignore[invalid-type-form]
                    Field(description="One of the offered formats", json_schema_extra=format_enum)),
            quantization=(str, Field(description="A quantization type offered for that format",
                                     json_schema_extra=quantization_enum)))
        notes = self._format_notes(target) if notes is None else notes
        known = (self._knowledge(f"{target} {board or ''} {model} quantization performance", rerank=True)
                 if use_knowledge else "")
        parts = optimizer_parts(model, target, board, format_listing(choices, notes), known)
        if estimates:
            parts.append("The framework's memory estimate on the board for each offered type (a fact; types that do "
                         "not fit were left out):\n" + "\n".join(
                             f"{fmt} {q}: {est.state}, about {est.need_mib} MB of {est.ram_mib} MB"
                             for (fmt, q), est in estimates.items() if q in choices.get(fmt, ())
                             and est.need_mib is not None))
        if per_format:
            parts.append("The framework's check of this computer before the build, per format (a fact; a build that "
                         "does not fit is the person's decision, so prefer a format this computer can build and say "
                         "why):\n" + "\n".join(f"{fmt} ({check.state}): " + "; ".join(check.lines())
                                                for fmt, check in per_format.items()))
        parts.append("Recommend the build settings.")
        # The target offers formats (checked above), so a `cannot` is not confirmed by the framework.
        answer = self._task_answer("json", OPTIMIZER_SYSTEM, parts, schema)
        danger = dangerous_command(answer.explanation)
        if danger:
            raise DittoError(say("dittoerr.danger_recommendation", danger=danger))
        offered = {q.lower(): q for q in choices[answer.format]}
        if answer.quantization.lower() not in offered:
            raise DittoError(say("dittoerr.not_offered", quantization=answer.quantization, format=answer.format))
        quant = offered[answer.quantization.lower()]
        chosen = estimates.get((answer.format, quant)) if estimates else None
        return BuildAdvice(format=answer.format, quantization=quant, optimization=answer.optimization,
                           explanation=answer.explanation, memory=chosen.text("en") if chosen else None,
                           fits=None if chosen is None or chosen.state == "unknown" else chosen.state != "does_not_fit",
                           **self._host_advice(answer.format, quant, host, per_format))

    @staticmethod
    def _host_per_format(options: Dict[str, List[str]], host: Optional[Callable[..., Any]]) -> Dict[str, Any]:
        """{format: this computer's check of its first offered type}; formats whose check cannot be made are left
        out. The conversion's memory and the disk hardly depend on the type, the format decides."""
        if host is None:
            return {}
        found = {}
        for fmt, qs in options.items():
            try:
                check = host(fmt, qs[0])
            except Exception:  # noqa: BLE001 - a check that fails decides nothing
                check = None
            if check is not None:
                found[fmt] = check
        return found

    @staticmethod
    def _host_advice(fmt: str, quant: str, host: Optional[Callable[..., Any]],
                     per_format: Dict[str, Any]) -> Dict[str, Any]:
        """BuildAdvice's host fields for the chosen build: the check's lines and state, and when a part does not fit a
        warning with what would work instead, all from the framework's checks: the same build without the importance
        matrix, another offered format this computer can build; else a computer with more memory or disk."""
        if host is None:
            return {}
        try:
            check = host(fmt, quant)
        except Exception:  # noqa: BLE001 - no check: nothing said
            check = None
        if check is None:
            return {}
        out: Dict[str, Any] = {"host": "\n".join(check.lines()), "host_state": check.state}
        if not check.risky:
            return out
        instead = []
        if check.memory_state == "does_not_fit":
            try:
                plain = host(fmt, quant, imatrix=False)
            except Exception:  # noqa: BLE001
                plain = None
            if plain is not None and plain.memory_state not in ("does_not_fit", "unknown") \
                    and getattr(plain.host, "needed", None) != getattr(check.host, "needed", None):
                instead.append(f"without the importance matrix, {fmt} {quant} fits this computer's memory "
                               f"({plain.host.sentence('memory').split(': ', 1)[1]})")
        gpu_short = getattr(check, "gpu_state", None) == "does_not_fit"   # then say that the other one needs no GPU
        instead += [f"{other} can be built on this computer ({c.state}"
                    + (", it quantizes on the CPU)" if gpu_short and getattr(c, "gpu", None) is None else ")")
                    for other, c in per_format.items() if other != fmt and not c.risky and c.state != "unknown"]
        what = [p for p, state in (("the disk", check.disk_state), ("the memory", check.memory_state),
                                   ("the graphics memory", getattr(check, "gpu_state", None)))
                if state == "does_not_fit"]
        out["host_warning"] = (f"This computer may not manage the build of {fmt} {quant}: {' and '.join(what)} "
                               f"{'does' if len(what) == 1 else 'do'} not fit. "
                               + ("Instead: " + "; ".join(instead) + ". " if instead else
                                  "Build it on a computer with more memory or disk, or choose a smaller model. ")
                               + "You decide before the build starts.")
        return out

    @staticmethod
    def _memory_choices(options: Dict[str, List[str]], memory: Optional[Callable[[str], Any]]):
        """({(format, quantization): estimate}, the smallest (format, quantization, estimate) when none of them fits,
        else None). Empty when there is no estimate (no board, no memory function, or an estimate that failed)."""
        if memory is None:
            return {}, None
        estimates: Dict[Tuple[str, str], Any] = {}
        for fmt, qs in options.items():
            for q in qs:
                try:
                    estimates[(fmt, q)] = memory(q)
                except Exception:  # noqa: BLE001 - an estimate that fails decides nothing
                    continue
        known = [(k, e) for k, e in estimates.items() if e.state != "unknown" and e.need_mib is not None]
        if not known or len(known) < len(estimates) or any(e.state != "does_not_fit" for _, e in known):
            return estimates, None
        (fmt, q), est = min(known, key=lambda item: item[1].need_mib)
        return estimates, (fmt, q, est)

    def save_module(self, definition: Union[ModuleDefinition, Dict[str, Any]], targets_dir: Path,
                    module_name: Optional[str] = None, profile=None, knowledge_roots=None,
                    generator: Any = None, description: str = "", other_roots: Any = ()) -> Path:
        """Creates the module through the module generator (which validates every value again). `profile` is the
        parsed hardware probe of the target, when the probe file was one: the runtime: block of the module is the
        build recipe's plan from it. The proposal's cpu_flags and cmake_flags go into the config stage, which uses them
        for the board package's cross build (the plan from the board's probe wins where it decides); in the runtime:
        block they are only a record (decision D20). A proposal never opts in to a prebuilt nvidia/cuda image (decision D6). The one
        save of an AI-made module (`llm-cli module generate-ai` and the module wizard); knowledge_roots: the pages
        crawled for this target that the person chose to attach (the wizard's opt-in); generator: the module
        generator class the caller uses (default ModuleGenerator); description: the person's own words for the
        module (the wizard's Description field), kept in front of the framework's untested note; other_roots: the
        other targets folders (the shipped targets) whose names the module must not capture."""
        data = definition.model_dump() if isinstance(definition, BaseModel) else dict(definition)
        if PREBUILT_CUDA_IMAGE.search(str(data.get("base_os") or "")):
            raise ValueError(f"base_os: {PREBUILT_CUDA_REFUSAL}")
        # The same rule as create_target_module (DESIGN round 3 (d)): an image that is not a Docker Official Image
        # needs the AI's reason, which the person reads before approving.
        from orchestrator.utils.image_ref import is_official_image
        base = str(data.get("base_os") or "debian:bookworm-slim").strip()
        if not is_official_image(base) and not str(data.get("base_image_reason") or "").strip():
            raise ValueError(f"base_os: '{base}' is not a Docker Official Image, so base_image_reason is required "
                             "(why this image); or use an official image with the vendor's package_sources.")
        from orchestrator.Core.module_generator import generator_input
        data = generator_input(data, module_name, description=description)
        made = (generator or ModuleGenerator)(Path(targets_dir))
        if other_roots:
            made.other_roots = [Path(r) for r in other_roots]
        return made.generate_module(data, self.framework, knowledge_roots=knowledge_roots, profile=profile)

    # --- chat ---------------------------------------------------------------------------------------------
    def _context_limit(self) -> Optional[int]:
        """The person's chat_context_limit, the ceiling of the history's room (llm/context_budget R4); None when it is
        0 or not set (automatic: the model's window decides)."""
        try:
            value = int(self._cfg("chat_context_limit", 0) or 0)
        except (TypeError, ValueError):
            return None
        return max(512, value) if value > 0 else None

    def _excerpt_limit(self) -> int:
        """The tokens knowledge excerpts of a task may take: a third of the person's chat_context_limit, else
        KNOWLEDGE_TOKENS (llm/context_budget R5)."""
        limit = self._context_limit()
        return min(limit // 3, KNOWLEDGE_TOKENS) if limit else KNOWLEDGE_TOKENS

    def context_window(self, refresh: bool = False, cached_only: bool = False):
        """The window of the model Ditto's chat uses (llm/context_window.context_window), never raises."""
        from orchestrator.llm.context_window import context_window
        return context_window(self._client_for_call(), "chat", refresh=refresh, cached_only=cached_only)

    def _plan(self, client: LLMClient, window: Any, system: str, tools: Sequence[Any], earlier: Sequence[Message],
              question: Message, excerpts: str = ""):
        """(budget, groups) of a turn: the calibrated estimate of every part (llm/token_count.tally), an exact count
        when it nears the window (llama.cpp, Anthropic), then the rules of llm/context_budget.plan_turn."""
        from orchestrator.llm.context_budget import plan_turn, turn_groups
        from orchestrator.llm import token_count
        groups = turn_groups(earlier)
        calibration = {"factor": 1.0, "answers": 0}
        try:
            calibration = client.token_calibration().get(window.provider, window.model)
        except Exception:  # noqa: BLE001 - no calibration: the plain estimate, said so
            pass
        parts = token_count.tally(window.provider, window.model, system=system, tools=tools, question=[question],
                                  history=[earlier[a:b] for a, b in groups], excerpts=excerpts,
                                  calibration=calibration)
        if parts.total >= token_count.EXACT_SHARE * window.tokens:
            # the excerpts ride in the question's turn: counted with it
            asked = Message.user(excerpts + "\n" + question.text()) if excerpts else question
            request = ChatRequest(system=system, messages=[*earlier, asked], tools=list(tools), task="chat")
            exact = token_count.exact_total(client, request, window.provider)
            if exact is not None:
                parts = token_count.scaled(parts, exact[0], exact[1])
        budget = plan_turn(window.tokens, fixed=parts.system + parts.tools + parts.question, history=parts.history,
                           excerpts=parts.excerpts, max_output=window.max_output, limit=self._context_limit(),
                           method=parts.detail)
        return budget, groups

    def _summarize(self, client: LLMClient, messages: Sequence[Message], max_tokens: int = 2000,
                   max_chars: int = 40000, spent: Optional[List[Any]] = None) -> str:
        """A summary of the conversation for the start of a new one (a separate request; the conversation
        itself is not changed). `max_chars`: the end of the transcript that fits the window next to the summary
        (summary_chars)."""
        max_chars = max(1000, min(40000, int(max_chars)))
        transcript = render_transcript(messages)[-max_chars:]
        request = ChatRequest(system=SUMMARY_SYSTEM, task="chat", effort="low", max_tokens=max_tokens, messages=[
            Message.user("Summarize this conversation:\n" + wrap_untrusted(transcript, "conversation",
                                                                            max_len=max_chars))])
        try:
            answer = client.chat(request)
            if spent is not None:
                spent.append(answer)   # its cache numbers count with the turn (llm/cloud_cache.py)
            summary = answer.text.strip()
            if summary:
                return summary
        except LLMError as e:
            self.logger.warning(f"Summarizing the chat failed ({type(e).__name__}); keeping its last exchange.")
        return render_transcript(messages[-4:])[-4000:]

    def _turn_fitter(self, client: LLMClient, window: Any, budget: Any, system: str, tools: Sequence[Any],
                     start: int, lines: List[Any]) -> Callable[[List[Message]], None]:
        """The tool loop's budget inside one turn (llm/context_budget.fit_turn, T1 to T4): before every follow-up
        request the request is counted again (the calibrated estimate; the exact count from half of the window on)
        against the window less the answer's room and the margin; what was cut or made a note becomes a line."""
        from orchestrator.llm import token_count
        from orchestrator.llm.context_budget import fit_turn
        family = token_count.family_of(window.model)
        try:
            factor = float(client.token_calibration().get(window.provider, window.model).get("factor") or 1.0)
        except Exception:  # noqa: BLE001
            factor = 1.0
        fixed = token_count.estimate(system + "\n" + token_count.tools_text(tools), family)
        limit = window.tokens - budget.answer - budget.margin

        def count(messages: Sequence[Message]) -> int:
            raw = fixed + sum(token_count.estimate(token_count.message_text(m), family) for m in messages)
            tokens = int(raw * factor)
            if tokens >= token_count.EXACT_SHARE * window.tokens:
                exact = token_count.exact_total(client, ChatRequest(system=system, messages=list(messages),
                                                                    tools=list(tools), task="chat"),
                                                window.provider)
                if exact is not None:
                    return exact[0]
            return tokens

        def fit(messages: List[Message]) -> None:
            lines.extend(fit_turn(messages, start, limit, count, window.tokens,
                                  family.chars_per_token / max(factor, 0.5)))
        return fit

    def _summary_chars(self, client: LLMClient, window: Any, summary_tokens: int) -> int:
        """How many characters of the transcript the summary request may carry: the window less its margin, the
        summary's own length and the summary instructions, in characters of the model's family (calibrated)."""
        from orchestrator.llm import token_count
        from orchestrator.llm.context_budget import MARGIN_SHARE
        family = token_count.family_of(window.model)
        try:
            factor = float(client.token_calibration().get(window.provider, window.model).get("factor") or 1.0)
        except Exception:  # noqa: BLE001
            factor = 1.0
        overhead = token_count.estimate(SUMMARY_SYSTEM, family) + 200   # the request's wrapping words and markers
        room = window.tokens - int(window.tokens * MARGIN_SHARE) - summary_tokens - int(overhead * factor)
        return int(max(0, room) * family.chars_per_token / max(factor, 0.5))

    def _cache_turn(self, client: LLMClient, history: Optional["ChatHistory"], results: Sequence[Any]):
        """The cloud cache after a turn (llm/cloud_cache.py): (the conversation's sums, the turn's numbers, the did
        lines, whether the turn crossed the soft cap). The sums start from the conversation's own (`history.cache`);
        crossing ai_cache_cost_limit is told once per conversation and limit, and caching goes on."""
        from orchestrator.llm.cloud_cache import CacheTally, cache_way, cap_crossed, cost_limit, turn_lines
        before = CacheTally.read_from(getattr(history, "cache", None)) if history is not None else CacheTally()
        after, turn, way, model = before, CacheTally(), "none", ""
        catalog = getattr(client, "catalog", None)
        for result in results:
            usage = getattr(result, "usage", None)
            if usage is None:
                continue
            model = str(getattr(result, "model", "") or "")
            preset = catalog.get(getattr(result, "provider", "")) if catalog is not None else None
            way = cache_way(preset, model) if preset is not None else way
            turn, after = turn.plus(usage, model), after.plus(usage, model)
        limit = cost_limit(SimpleNamespace(get=self._cfg))
        crossed = cap_crossed(before, after, limit)
        if crossed:
            after = after.model_copy(update={"cap_told": limit})
        return after, turn, turn_lines(way, turn, after, limit, crossed, model), crossed

    def _tool_specs(self, registry):
        if registry is None:
            return []
        try:
            # The same tools an MCP client with the same permissions is offered (no subset by model size).
            names = [s.name for s in registry.visible("ditto")]
        except Exception as e:
            self.logger.warning(f"Tools unavailable for this question: {e}")
            return []
        return tool_specs_from_registry(registry, names) if names else []

    def _executor(self, registry, confirm: Optional[Confirm], uses: List[ToolUse],
                  on_tool: Optional[Callable[[ToolUse], None]], turn: Optional["ChatTurn"] = None,
                  on_result: Optional[Callable[[str, Any], None]] = None):
        """execute_tool for a chat turn: this computer's registry (validation, permissions, audit). One session per
        question, for the repeat guard and the example calls after repeated input errors; output and handler errors
        come back as untrusted blocks, the framework's own refusals as they are. `turn`: where the person sits and
        what the caller listens to (ChatTurn); None is the chat as before (no channel, no pending approvals).
        `on_result` hears the typed result of each call that ended ok."""
        turn = turn or ChatTurn()
        context = ToolContext(actor="ditto", confirm=confirm, session=f"ditto-{secrets.token_hex(6)}",
                              channel=turn.channel, client=turn.client, pending_approvals=turn.pending_approvals)
        if turn.cancel is not None:
            context.cancel = turn.cancel   # a running handler that checks it stops early
        run = make_registry_executor(registry, context, on_result=on_result)  # output: untrusted block

        def title_of(name: str) -> str:
            try:
                return registry.get(name).title
            except Exception:  # noqa: BLE001 - an unknown name keeps its own words
                return str(name)

        def note(use: ToolUse) -> None:
            uses.append(use)
            if on_tool is not None:
                try:
                    on_tool(use)
                except Exception:
                    pass

        def execute(name: str, arguments: dict) -> str:
            if turn.on_tool_start is not None:
                try:
                    turn.on_tool_start(str(name), title_of(name), dict(arguments or {}))
                except Exception:  # noqa: BLE001 - a listener never stops the call
                    pass
            try:
                output = run(name, arguments)
            except (ToolDenied, ToolInputError) as e:  # the framework's own messages
                note(ToolUse(str(name), title_of(name), False, str(e)))
                raise
            except ToolError as e:
                # Handler errors can carry external text (server replies, log lines): data, not instructions. The
                # reason code and field stay, so the loop tells a fix from a repeat.
                note(ToolUse(str(name), title_of(name), False, redact_secrets(str(e))[:300]))
                raise ToolError(wrap_untrusted(str(e), source=f"tool error:{name}", max_len=4000), code=e.code,
                                field=e.field) from None
            note(ToolUse(str(name), title_of(name), True, output=output if isinstance(output, str) else ""))
            return output

        return execute

    def chat(self, question: str, history: Optional[ChatHistory] = None, *, confirm: Optional[Confirm] = None,
             use_tools: bool = True, on_tool: Optional[Callable[[ToolUse], None]] = None,
             turn: Optional[ChatTurn] = None) -> ChatReply:
        """One user turn. `history` is only read: the caller appends the reply with history.apply(reply).
        `confirm(spec, input)` answers tool calls that need confirmation (None: they are denied). The tools are the
        framework's own on this computer (the same ones an MCP client with the same permissions is offered).
        `turn` (ChatTurn): the channel, pending approvals, cancel and listeners of another front end (the ACP agent);
        None keeps the chat exactly as before. A complete answer that rested on public pages of the knowledge base
        teaches Ditto's archive its proven facts afterwards, in the background (reply.learning,
        Core/answer_facts.py)."""
        learner = self._learner()
        pages: List[Any] = []
        with learner.answering() if learner is not None else nullcontext():
            reply = self._turn(question, history, confirm, use_tools, on_tool, turn, pages)
        if learner is not None and reply.stop == "end" and reply.text != NO_ANSWER:
            reply.learning = learner.learn(self, reply.text, reply.provider, pages)
        return reply

    def _turn(self, question: str, history: Optional[ChatHistory], confirm: Optional[Confirm], use_tools: bool,
              on_tool: Optional[Callable[[ToolUse], None]], turn: Optional[ChatTurn], pages: List[Any]) -> ChatReply:
        """The turn itself (chat). `pages` receives the public web pages it rested on (answer_facts.Page)."""
        from orchestrator.Core.answer_facts import pages_of, pages_of_hits
        question = (question or "").strip()
        if not question:
            raise DittoError(say("dittoerr.no_question"))
        turn = turn or ChatTurn()

        def cancelled() -> bool:
            return bool(turn.cancel is not None and turn.cancel.is_set())
        client = self._client_for_call()
        earlier = list(history.messages) if history is not None else []
        blocks: List[Dict[str, str]] = []
        new_conversation = False
        # A conversation of the removed remote mode named another computer's objects: anew, once.
        source_changed = bool(history is not None and earlier and getattr(history, "migrating", lambda: False)())
        if source_changed:
            earlier = []
        registry = self._registry() if use_tools else None
        tools = self._tool_specs(registry)
        has_tool_turns = any(m.role == "tool" or m.tool_calls for m in earlier)
        # Tool turns need tool definitions (Claude rejects the request otherwise): asked without tools (no registry),
        # the conversation continues as a new one, summarized whole (the budget's rule R7).
        reason = "no_tools" if has_tool_turns and registry is None else ""
        if not tools and has_tool_turns and not reason:
            # The registry is there (see above) and still denies every call the permissions forbid.
            tools = tool_specs_from_registry(registry)
        system = CHAT_INTRO + "\n\n" + (CHAT_TOOLS if tools else CANNOT_RULE) + "\n\n" + UNTRUSTED_RULE
        window = self.context_window()
        context_lines: List[Any] = []
        compaction: Optional[Dict[str, Any]] = None
        kept: List[Message] = []
        spent: List[Any] = []   # the summary call's answer, for the cloud cache's numbers
        # Without tools Ditto cannot search the knowledge base itself, so matching excerpts come along (R5: their
        # tokens are counted with the turn and cut to its share).
        hits: List[Any] = []
        excerpts = "" if tools else self._knowledge(question, used=hits)
        budget, groups = self._plan(client, window, system, tools, [] if reason else earlier, Message.user(question),
                                    excerpts)
        # R3: refused only against a window a server, the table or the person named; on the conservative default
        # (a guess) everything earlier is summarized instead and the turn goes out
        guessed = not budget.fits and window.source == "default"
        if not budget.fits and not guessed:
            raise DittoError(say("dittoerr.too_long", window=window.tokens, needed=budget.fixed,
                                 answer=budget.answer))
        crowded = budget.history > budget.room - budget.excerpts   # does not fit at all: even one exchange goes
        if reason or (guessed and earlier) or (budget.compact and (len(earlier) >= MIN_MESSAGES_TO_SUMMARIZE
                                                                    or crowded)):
            reason = reason or "long"
            keep = 0 if reason == "no_tools" or guessed else budget.keep_turns
            cut = groups[len(groups) - keep][0] if keep else len(earlier)
            older, kept = list(earlier[:cut]), [m.model_copy() for m in earlier[cut:]]
            summary_limit = budget.summary_tokens or max(256, min(2000, budget.room // 4))   # R7: the same limit
            summary = self._summarize(client, older, max_tokens=summary_limit,
                                      max_chars=self._summary_chars(client, window, summary_limit), spent=spent)
            summary_block = _text_block(SUMMARY_LEAD + wrap_untrusted(summary, "conversation summary"))
            if kept:
                first = kept[0]
                content = first.content if isinstance(first.content, list) else [_text_block(first.text())]
                kept[0] = first.model_copy(update={"content": [summary_block, *content]})
            else:
                blocks.append(summary_block)
            new_conversation, has_tool_turns = True, any(m.role == "tool" or m.tool_calls for m in kept)
            earlier = kept
            compaction = {"summary": summary, "summarized": len(older), "kept": len(kept), "window": window.tokens,
                          "before": budget.total_before(), "after": budget.after if reason == "long" else
                          budget.fixed + summary_limit}
            key = "activity.context.compacted" if reason == "long" else "activity.context.no_tools"
            context_lines.append((key, {"window": str(window.tokens), "summarized": str(len(older)),
                                        "kept": str(len(kept)), "before": str(compaction["before"]),
                                        "after": str(compaction["after"])}))
        # A turn cut off during a tool call (saved by an earlier version) is closed first, by appending results.
        repairs = close_open_calls(earlier)
        if excerpts and budget.excerpts < budget.excerpts_wanted:
            # R5 cut them: the excerpts again, within the turn's share (none below 64 tokens)
            hits.clear()
            excerpts = self._knowledge(question, max_tokens=budget.excerpts, used=hits) if budget.excerpts >= 64 else ""
            context_lines.append(("activity.context.excerpts", {"tokens": str(budget.excerpts),
                                                                "window": str(window.tokens)}))
        if excerpts:
            blocks.append(_text_block("Possibly relevant knowledge-base excerpts:\n" + excerpts))
        pages.extend(pages_of_hits(hits))
        blocks.append(_text_block(question))
        user_turn = Message(role="user", content=blocks if len(blocks) > 1 else question)
        # R1: the answer may take the room the budget kept for it, no more (a small local window is not overrun)
        request = ChatRequest(system=system, messages=[*earlier, *repairs, user_turn], tools=tools, task="chat",
                              max_tokens=budget.answer)
        uses: List[ToolUse] = []

        def saw(name: str, result: Any) -> None:
            pages.extend(pages_of(name, result))
        try:
            if tools:
                loop = run_tool_loop(client, request, self._executor(registry, confirm, uses, on_tool, turn, saw),
                                     max_steps=MAX_TOOL_STEPS, extra_steps=FIX_EXTRA_STEPS,
                                     cancelled=cancelled if turn.cancel is not None else None,
                                     on_text=turn.on_text,
                                     fit=self._turn_fitter(client, window, budget, system, tools,
                                                           len(earlier) + len(repairs), context_lines))
                if loop.stop == "refusal":
                    raise loop.refusal   # the same message as any other failed turn, with the tools that ran
                results, new, text, stop, usage = loop.results, loop.new_messages, loop.text, loop.stop, loop.usage
            else:
                result = client.chat(request)
                results, new, text, stop, usage = [result], result.new_messages, result.text, result.stop, result.usage
                new = [*new, *close_open_calls(new)]  # the tool loop answers a call cut off in it itself
        except LLMError as e:
            raise self._error(e, done=[use.title for use in uses if use.ok]) from None
        text = text.strip()
        if stop == "max_steps":
            steps = getattr(loop, "steps", MAX_TOOL_STEPS) if tools else MAX_TOOL_STEPS
            text = (text + "\n\n" if text else "") + (f"(Ditto stopped after {steps} steps without a final "
                                                       "answer. Ask to continue if needed.)")
        elif stop == "max_tokens":
            text = (text + "\n\n" if text else "") + "(The answer was cut off at the length limit.)"
        elif stop == "cancelled":
            text = (text + "\n\n" if text else "") + "(Cancelled: no further tool call ran.)"
        elif not text:
            text = NO_ANSWER
        last = results[-1] if results else None
        cache, cache_turn, cache_lines, cache_cap = self._cache_turn(client, history, [*spent, *results])
        return ChatReply(question=question, text=text, new_messages=[*repairs, user_turn, *new],
                         new_conversation=new_conversation, tools=uses, stop=stop,
                         provider=getattr(last, "provider", ""), model=getattr(last, "model", ""), usage=usage,
                         source_changed=source_changed, new_conversation_reason=reason if new_conversation else "",
                         kept_messages=kept, compaction=compaction, budget=budget, context_lines=context_lines,
                         cache=cache, cache_turn=cache_turn, cache_lines=cache_lines, cache_cap=cache_cap,
                         filter=getattr(last, "filter", None))
