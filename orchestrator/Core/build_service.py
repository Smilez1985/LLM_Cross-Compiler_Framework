#!/usr/bin/env python3
"""
LLM Cross-Compiler Framework - Build Service

Typed facade over the orchestrator, the build engine and the target registry. It is the one build-submission
path: the CLI's `build start`, the Builder tab's Start Build, the MCP server, Ditto's tools and scripts all queue a
build through start_build (start_recipe for an installed community recipe), so requests are validated once, against
the target's declared capabilities, and results have one shape. The person's own callers (local_paths=True) may name
any path, choose the priority and the folder the build is saved to, and build a target without capabilities
unchecked; AI callers may not.
"""

import hashlib
import json
import re
import shutil
import time
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

from orchestrator.Core import job_service
from orchestrator.Core.builder import HF_REPO_ID, MODEL_FILE_SUFFIXES, ModelFormat, OptimizationLevel
from orchestrator.schemas.targets import OPTIMIZATION_LEVELS as OPTIMIZATION_LEVEL_NAMES
from orchestrator.Core.job_service import owner_actor
from orchestrator.Core.build_end import EndReason, as_end_reason
from orchestrator.Core.build_history import end_of
from orchestrator.Core.orchestrator import (BuildNotRecorded, BuildQueueFull, BuildRequest, OrchestrationStatus,
                                            PriorityLevel,
                                            WorkflowState, WorkflowType)
from orchestrator.schemas.build import (ArtifactDetails, ArtifactFile, ArtifactList, ArtifactOut, BuildHandle,
                                        BuildList, BuildRequestIn, BuildStatusOut, ClientProposalOut,
                                        FailedWith, FormatSummary, HealedStep, LogTail, PendingHealing, RequestSummary,
                                        StartedIn, TargetList, TargetOut)
from orchestrator.schemas.targets import TargetCapabilities
from orchestrator.tools.local_files import (LocalFileError, LocalFiles, LocalInputs, is_path, labels_hint,
                                            looks_like_reference, split_reference)
from orchestrator.Core.self_healing_manager import AUTOMATIC_STRATEGIES
from orchestrator.utils.any_path import is_absolute_anywhere, last_part
from orchestrator.utils.helpers import digest_matches, redact_secrets, sha256_file
from orchestrator.utils.logging import get_logger
from orchestrator.utils.logtext import clean_lines
from orchestrator.utils.next_steps import WithSteps
from orchestrator.utils.fields import dict_field, list_field
from orchestrator.utils.said import Number, checked, joined, said_of, say

MODEL_NEXT = ("Give a Hugging Face repo id (owner/name), or a local model file or a folder with config.json as "
              "<label>:<relative path>.")
BUILD_FINISHED = frozenset({"completed", "error", "cancelled"})
PAGE_SIZE = 50  # entries per page of a list (design 6.5)
LOG_MAX_LINES = 1000
LOG_LINE_CHARS = 2000
LOG_TOTAL_CHARS = 48000  # so Claude Code keeps a log inline (it files results over 50,000 characters)
ARTIFACT_ID = re.compile(r"^a_[0-9a-f]{16}$")
MAX_CARD_CHARS = 20000
MAX_ARTIFACT_FILES = 200
# Engine statuses of a build record (another process's build) as request statuses
RECORD_STATUS = {"failed": "error", "queued": "queued", "completed": "completed", "cancelled": "cancelled",
                 "interrupted": "interrupted"}
SUBMIT_SECONDS = 60   # queueing a build may wait for the store service to start again (client.RESTART_WAIT_SECONDS)
# Request statuses a shared summary (request_store) may carry
SHARED_STATUSES = ("queued", "preparing", "building", "healing", "awaiting_approval", "completed", "error",
                   "cancelled", "interrupted")
INTERRUPTED_TEXT = "The process that ran this build ended before the build finished."
NOT_READY_NEXT = ("Tell the person the framework is not ready; run_mojo_oracle (or 'llmcf mojo' in a terminal) shows "
                  "why.")


def measured_records(output_dirs) -> List[Tuple[Dict[str, Any], Dict[str, Any]]]:
    """(build manifest, board test record) of every build below `output_dirs` that holds board tests
    (runtime/device/tested.py device_tests.json), for board_profiles.newest_measured; a folder that cannot be read
    gives none."""
    from orchestrator.Core.deployment_manager import list_builds
    from orchestrator.runtime.device.tested import device_tests
    records: List[Tuple[Dict[str, Any], Dict[str, Any]]] = []
    for folder in output_dirs:
        try:
            builds = list_builds(Path(folder)) if Path(folder).is_dir() else []
        except OSError:
            continue
        for info in builds:
            records += [(info, entry) for entry in device_tests(Path(info["path"]))]
    return records


def artifact_id(relative: str) -> str:
    """A built model's id: stable for its folder under the output folder, never the folder's path."""
    return "a_" + hashlib.sha256(relative.encode("utf-8", "surrogatepass")).hexdigest()[:16]


def proposal_fingerprint(proposal: Any) -> str:
    """Identifies one pending healing proposal: its texts, strategy and origin, and the proposal itself (a new
    proposal with the same text is another proposal). A question shows it; the decision must be about it."""
    strategy = getattr(getattr(proposal, "strategy", None), "value", "")
    data = [str(getattr(proposal, "summary", "")), str(getattr(proposal, "root_cause", "")),
            str(getattr(proposal, "fix_command", "")), strategy, bool(getattr(proposal, "is_ai_generated", False)),
            id(proposal)]
    return hashlib.sha256(json.dumps(data, ensure_ascii=False).encode("utf-8", "surrogatepass")).hexdigest()



_SIZE = re.compile(r"(?<![A-Za-z0-9.])(\d{1,4}(?:\.\d{1,3})?)([BbMm])(?![A-Za-z0-9])")


def model_family(repo: str) -> Optional[Tuple[str, str, float, str]]:
    """(owner, the name before the size, the size in billions, the name after it) of a Hugging Face model id whose
    name holds one size ("Qwen/Qwen3.5-9B-Instruct" -> ("Qwen", "Qwen3.5-", 9.0, "-Instruct"); "135M" is 0.135), or
    None (not owner/name, no size, or more than one)."""
    if not HF_REPO_ID.match(str(repo or "")):
        return None
    owner, name = str(repo).split("/", 1)
    sizes = list(_SIZE.finditer(name))
    if len(sizes) != 1:
        return None
    m = sizes[0]
    value = float(m.group(1)) / (1000.0 if m.group(2) in "Mm" else 1.0)
    return owner, name[:m.start()], value, name[m.end():]

class BuildServiceError(WithSteps, ValueError):
    """A request the service refuses, with a message meant for the user (or the calling model), a reason code
    (the tool registry's codes, e.g. unknown_id, not_supported), the next step and, for an input refusal, the
    argument it is about (Ditto's loop tells a fix of another argument from a repeat by it)."""

    # Set where they apply (class defaults otherwise): the facts catalogue's blocker, the refusal's lines one by one
    # as the CLI and the Builder tab show them, and the CMake-flag question the person answers.
    blocker: str = ""
    problems: Sequence[str] = ()
    flag_question: Any = None

    def __init__(self, message: str, code: str = "failed", next: str = "", field: str = ""):
        super().__init__(message)
        self.code, self.next, self.field = code, next, field


class PreflightStopped(BuildServiceError):
    """The pre-flight check before a build (Core/consistency_manager.py) found what makes this build fail for certain:
    nothing was started. `preflight` holds the whole result; `problems` its lines, as the CLI and the Builder show them.
    Only the person overrides it (start_build's ignore_preflight from their own windows); an AI caller's build goes on
    only with exactly the stops the person accepted in the start question (preflight_accepted)."""

    def __init__(self, preflight: Any, for_ai: bool):
        super().__init__(joined([preflight.summary()] + [f.line() for f in preflight.stops()]), code="needs_person",
                         next=("Tell the person why; only they can start this build anyway (in the GUI or CLI, or by "
                               "answering the start question)." if for_ai else
                               say("chk.next.stopped")))
        self.preflight = preflight
        self.problems = preflight.lines()


class ModelNotHere(BuildServiceError):
    """Offline mode is on and the model named by its Hugging Face id is not on this computer (DESIGN round 25 Q1):
    the build is not started, nothing is downloaded. `choices`: the models already here (local_models.models_here; for
    an AI caller only those it may name, by label), which the CLI lists and the Builder tab offers next to a file or
    folder of the person's own. The facts catalogue's blocker offline_mode goes with it."""

    blocker = "offline_mode"

    def __init__(self, repo: str, choices, for_ai: bool):
        from orchestrator.Core.local_models import not_here_text
        super().__init__(not_here_text(repo, choices, for_ai=for_ai), code="needs_person", field="model",
                         next=("Use one of the listed labels as the model, or ask the person to add a model or to "
                               "switch offline mode off." if for_ai else
                               "Choose a model already on this computer or a model file or folder of your own."))
        self.repo, self.choices, self.for_ai = repo, list(choices), for_ai

    def text(self, lang: str = "en") -> str:
        """The refusal in the person's language (the message itself stays English, as the framework's refusals)."""
        from orchestrator.Core.local_models import not_here_text
        return not_here_text(self.repo, self.choices, for_ai=self.for_ai, lang=lang)


class BuildService:
    def __init__(self, framework, orchestrator=None):
        """`orchestrator`: the orchestrator to queue builds on and read them from when it is not the framework's own
        (the CLI passes the one its command context holds; in a running framework it is the same object)."""
        self.framework = framework
        self._own_orchestrator = orchestrator
        self.logger = get_logger("BuildService")

    # --- helpers ----------------------------------------------------------------------------

    @property
    def _orchestrator(self):
        orch = self._own_orchestrator
        if orch is None:
            orch = getattr(self.framework, "orchestrator", None)
        if orch is None:
            raise BuildServiceError(say("svc.no_orchestrator"), next=NOT_READY_NEXT)
        return orch

    def _targets(self):
        tm = getattr(self.framework, "target_manager", None)
        if tm is None:
            raise BuildServiceError(say("svc.no_registry"), next=NOT_READY_NEXT)
        return tm

    def _config_get(self, key: str, default=None):
        get = getattr(self.framework.config, "get", None)
        return get(key, default) if get else getattr(self.framework.config, key, default)

    def _output_dir(self) -> Path:
        return self.framework.resolve_path(self._config_get("output_dir", "output"))

    def output_folder(self) -> Path:
        """The output folder finished builds are written to (resolved from the settings on every call)."""
        return self._output_dir()

    def artifact_roots(self) -> List[Tuple[str, Path]]:
        """(label, folder) of the folders built models lie in: the output folder, and the framework's build folder
        when it is another folder (artifact_output)."""
        from orchestrator.Core.artifact_output import roots
        return roots(self.framework)

    def artifact_entries(self) -> List[Tuple[str, str, Dict[str, Any]]]:
        """(artifact id, where:<relative path>, manifest) of every finished build in the output folder, the build folder
        and the folders builds were saved to, the entries list_artifacts shows (the manifest is the build engine's,
        its values untrusted)."""
        return self._artifacts()

    def artifact_store(self):
        """The deletion side of the built models (ArtifactStore), on this service's public methods only."""
        from orchestrator.Core.artifact_store import ArtifactStore
        return ArtifactStore.for_service(self)

    def resolve_target(self, target: str) -> str:
        """The registered id of a target given by id or folder name (any letter case)."""
        resolve = getattr(self._targets(), "resolve", None)
        tid = resolve(target) if callable(resolve) else target
        if tid is None:
            known = ", ".join(t.get("id", "?") for t in self._targets().list_targets()) or say("svc.none")
            raise BuildServiceError(say("svc.no_target", target=target, known=known), code="invalid_value",
                                    next="Call list_targets for the targets you can use.")
        return tid

    def target_choices(self):
        """(target ids, {folder name: id} for folders named differently): the names a request may use."""
        tm = self._targets()
        ids = [t.get("id") for t in tm.list_targets() if t.get("id")]
        folder_of = getattr(tm, "folder_of", None)
        aliases = {}
        for tid in ids:
            folder = folder_of(tid) if callable(folder_of) else None
            if folder is not None and folder.name != tid:
                aliases[folder.name] = tid
        return ids, aliases

    def capabilities(self, target: str) -> TargetCapabilities:
        caps = self._targets().get_capabilities(self.resolve_target(target))
        if caps is None:
            known = ", ".join(t.get("id", "?") for t in self._targets().list_targets()) or say("svc.none")
            raise BuildServiceError(say("svc.no_capabilities", target=target, known=known),
                                    code="invalid_value", next="Call list_targets for the targets you can use.",
                                    field="target")
        return caps

    def _confined(self, request: BuildRequestIn) -> Tuple[BuildRequestIn, Optional[LocalInputs]]:
        """AI callers name a local model or dataset only by a local-file reference inside the folders the AI may
        use (G8); a path is refused, and a Hugging Face repo id is never looked up on disk. Returns the request with
        the confined real paths and their pins."""
        model, dataset = request.model, request.dataset_path
        files = None

        def local() -> LocalFiles:
            nonlocal files
            files = files or LocalFiles.for_framework(self.framework)
            return files

        field = "model"  # the argument a refusal is about (Ditto's loop tells a fix from a repeat by it)
        try:
            model_pin = local().resolve(model) if looks_like_reference(model) else None
            if model_pin is None and (".." in model or not HF_REPO_ID.match(model)):
                try:
                    labels = [f.label for f in local().folders() if not f.problem]
                except LocalFileError:
                    labels = []
                if is_path(model):
                    split_reference(model, labels)  # refused with the reason: AI callers never name a path
                raise LocalFileError(f"'{model}' is neither a Hugging Face repo id (owner/name) nor a local file "
                                     "reference.", next_step=labels_hint(labels))
            field = "dataset_path"
            dataset_pin = local().resolve(dataset) if dataset else None
            if dataset_pin is not None and dataset_pin.is_dir:
                raise LocalFileError(f"{dataset_pin.ref} is a folder; a calibration dataset is a file (for RKNN the "
                                     "sample list).", next_step="name the dataset file inside its folder.")
            # a given importance matrix: a Hugging Face file stays its reference, a local one is pinned like a dataset
            field = "imatrix_file"
            from orchestrator.Core.imatrix_source import is_hub_reference
            matrix = request.imatrix_file
            matrix_pin = None
            if matrix and not is_hub_reference(matrix):
                if not looks_like_reference(matrix):
                    raise LocalFileError(f"'{matrix}' is neither a local file reference nor a Hugging Face file "
                                         "(hf:owner/name/path).", next_step="name the importance matrix as "
                                         "<label>:<relative path> or hf:owner/name/path.")
                matrix_pin = local().resolve(matrix)
                if matrix_pin.is_dir:
                    raise LocalFileError(f"{matrix_pin.ref} is a folder; an importance matrix is a file.",
                                         next_step="name the matrix file inside its folder.")
        except LocalFileError as e:
            e.field = field
            raise
        update = {"model": model_pin.path if model_pin else model,
                  "dataset_path": dataset_pin.path if dataset_pin else None}
        if matrix_pin is not None:
            update["imatrix_file"] = matrix_pin.path
        # Always present for an AI caller, also without pins: the build engine then never looks the model source up
        # on disk (a repo id that happens to name a folder below the working directory stays a repo id).
        return request.model_copy(update=update), LocalInputs(model_pin, dataset_pin, matrix_pin)

    @staticmethod
    def _check_model_source(model: str, shown: Optional[str] = None) -> str:
        """`shown` names the model in errors instead of its path (an AI caller's `<label>:<relative path>`)."""
        local = Path(model).expanduser()
        if local.exists():
            local = local.resolve()
            if local.is_dir():
                if not ((local / "config.json").is_file()
                        or any(f.name.lower().endswith(MODEL_FILE_SUFFIXES) for f in local.iterdir() if f.is_file())):
                    raise BuildServiceError(say("svc.model.no_folder",
                                                model=shown or local), code="invalid_value", next=MODEL_NEXT,
                                            field="model")
            elif not local.name.lower().endswith(MODEL_FILE_SUFFIXES):
                raise BuildServiceError(say("svc.model.no_file", model=shown or local.name), code="invalid_value",
                                        next=MODEL_NEXT, field="model")
            return str(local)
        if ".." in model or not HF_REPO_ID.match(model):
            raise BuildServiceError(say("svc.model.neither",
                                        model=shown or model), code="invalid_value", next=MODEL_NEXT, field="model")
        return model

    # --- queries ----------------------------------------------------------------------------

    def list_targets(self) -> TargetList:
        targets = []
        for meta in self._targets().list_targets():
            tid = meta.get("id")
            caps = self._targets().get_capabilities(tid)
            formats = []
            if caps:
                for fid, cap in caps.formats.items():
                    formats.append(FormatSummary(id=fid, label=cap.label, boards=caps.boards_for(fid),
                                                 default_quantization=cap.default_quantization,
                                                 quantizations=list(cap.quantizations)))
            profiles, rows = self.board_data_out(tid)
            targets.append(TargetOut(id=tid, name=meta.get("name", tid),
                                     architecture=meta.get("architecture_family") or meta.get("architecture"),
                                     support_level=caps.support_level if caps else None,
                                     boards=list(caps.boards) if caps else [], formats=formats,
                                     board_profiles=profiles, benchmarks=rows,
                                     variants=dict(caps.variants) if caps else {},
                                     build_test=self.build_test(tid)))
        return TargetList(targets=targets)

    def build_test(self, tid: str):
        """A generated module's build test as its files are now (Core/module_test.state_of); None for a shipped
        target or a target whose folder is not found."""
        from orchestrator.Core.module_test import state_of
        try:
            folder = self._targets().folder_of(tid)
            return state_of(Path(folder)) if folder is not None else None
        except Exception:  # noqa: BLE001 - a stand-in registry or a folder that vanished: no state
            return None

    def _status_of(self, state: WorkflowState) -> BuildStatusOut:
        pending = None
        hp = state.healing_proposal if state.status == OrchestrationStatus.AWAITING_APPROVAL else None
        if hp is not None:
            strategy = getattr(getattr(hp, "strategy", None), "value", "")
            pending = PendingHealing(summary=str(hp.summary), root_cause=str(hp.root_cause),
                                     manual_step_text=str(hp.fix_command),
                                     automatic=strategy in AUTOMATIC_STRATEGIES and not hp.is_ai_generated,
                                     ai_generated=bool(hp.is_ai_generated))
        stage, percent = self._live_progress(state)
        return BuildStatusOut(
            request_id=state.request_id, status=state.status.value, stage=stage,
            progress_percent=percent, total_builds=state.total_builds,
            completed_builds=state.completed_builds, failed_builds=state.failed_builds,
            # where each finished build lies, by label (output:<relative path>); the person's own windows show the path
            artifacts=[self.artifact_label(a) for a in state.artifacts],
            errors=[redact_secrets(e) for e in state.errors],
            warnings=[redact_secrets(w) for w in state.warnings], pending_healing=pending,
            client_proposals=[ClientProposalOut(
                proposal_id=p.proposal_id, summary=p.summary, root_cause=p.root_cause, manual_step_text=p.manual_step,
                confidence=p.confidence, where=p.where, proposed_by=p.proposed_by, client=p.client,
                created=p.created) for p in getattr(state, "client_proposals", [])],
            owner=owner_actor(getattr(state, "owner", "")) or None,
            request=RequestSummary(**getattr(state, "summary", {})) if getattr(state, "summary", None) else None,
            end_reason=self._end_reason(state), healed=self._healed(getattr(state, "healed", None)),
            failed_with=self._failed_with(getattr(state, "failed_with", None)))

    @staticmethod
    def _healed(value: Any) -> Optional[HealedStep]:
        """What healed a build, in the pattern library's words only (self_healing_manager.healed_of)."""
        from orchestrator.Core.self_healing_manager import healed_of
        found = healed_of(value)
        return HealedStep(**found) if found else None

    @staticmethod
    def _failed_with(value: Any) -> Optional[FailedWith]:
        """A failed build's fingerprint and cause, in closed words only (build_lessons.failed_with_of)."""
        from orchestrator.Core.build_lessons import failed_with_of
        found = failed_with_of(value)
        return FailedWith(**found) if found else None

    def _end_reason(self, state: WorkflowState) -> Optional[EndReason]:
        """The request's end reason (the orchestrator's one rule, Core/build_end.py), None while it runs."""
        try:   # the rule of the orchestrator, when there is one (a status read needs none)
            rule = getattr(self._orchestrator, "end_reason_of", None)
        except BuildServiceError:
            rule = None
        if callable(rule):
            try:
                return as_end_reason(rule(state))
            except Exception:  # noqa: BLE001 - a stand-in orchestrator: the state's own value
                pass
        return as_end_reason(getattr(state, "end_reason", None))

    _RUNNING = (OrchestrationStatus.PREPARING, OrchestrationStatus.BUILDING, OrchestrationStatus.HEALING)

    def live_progress(self, state: WorkflowState) -> Tuple[str, int]:
        """(stage, percent) of a request with its running build counted in, as get_status shows them: for the CLI's
        follow line, which reads the request's own state (request_state)."""
        return self._live_progress(state)

    def _live_progress(self, state: WorkflowState) -> Tuple[str, int]:
        """The request's stage and percent with its running build counted in: the build engine's own step and percent
        (builder.py BuildProgress), so one build of one request moves 10, 20, 40 ... instead of 0 % until it ends.
        A build that ended adds nothing; a request that still runs never says 100 %."""
        stage, percent = state.current_stage, state.progress_percent
        if state.status not in self._RUNNING or not state.total_builds or not state.build_ids:
            return stage, percent
        try:
            build = self._orchestrator.build_engine.get_build_status(state.build_ids[-1])
        except Exception:  # noqa: BLE001 - no engine progress: the request's own values
            return stage, percent
        status = getattr(getattr(build, "status", None), "value", None)
        if build is None or status in (None, "completed", "failed", "cancelled"):
            return stage, percent
        part = max(0, min(99, int(getattr(build, "progress_percent", 0) or 0)))
        ended = state.completed_builds + state.failed_builds
        percent = max(percent, min(99, (ended * 100 + part) // state.total_builds))
        step = str(getattr(build, "current_stage", "") or "")
        return (f"{stage}: {step}" if stage and step else stage or step), percent

    def live_resources(self, request_id: str) -> Optional[Dict[str, float]]:
        """The CPU and memory of the request's running build container (cpu_percent, memory_bytes,
        memory_limit_bytes; BuildEngine samples them while a stage container runs), or None while none runs or for a
        request of another process. For the person's Builder under the progress bar (DESIGN round 12, item 6);
        not part of the AI's build status. Read from the orchestrator this service is bound to, like its status."""
        try:
            orchestrator = self._orchestrator
        except BuildServiceError:   # the framework is not booted: no build runs here
            return None
        state = orchestrator._workflows.get(request_id)
        if state is None or state.status not in self._RUNNING or not state.build_ids:
            return None
        try:
            build = orchestrator.build_engine.get_build_status(state.build_ids[-1])
        except Exception:  # noqa: BLE001 - no engine: nothing to show
            return None
        resources = getattr(build, "resources", None)
        return dict(resources) if isinstance(resources, dict) else None

    def _state(self, request_id: str) -> WorkflowState:
        state = self._orchestrator._workflows.get(request_id)
        if state is None:
            if self._record_of(request_id) is not None:
                raise BuildServiceError(say("svc.request.elsewhere", id=request_id),
                                        code="not_supported", next="Read it with get_build_status; the person "
                                                                   "stops it where it was started.")
            raise BuildServiceError(say("svc.request.unknown", id=request_id), code="unknown_id",
                                    next="Call list_build_requests for the ids you can use.")
        return state

    def get_status(self, request_id: str) -> BuildStatusOut:
        try:
            state = self._orchestrator._workflows.get(request_id)
        except BuildServiceError:
            state = None
        if state is None:
            record = self._record_of(request_id)
            if record is not None:
                return record
        return self._status_of(self._state(request_id))

    # --- builds of other processes (their build records, design T11) ---------------------------------------------

    def _of_records(self, read: Callable[[], List[Any]]) -> List[Any]:
        """What `read` finds in the kept records; BuildServiceError when they are in the store service and it does not
        answer: "no such build" would be wrong then."""
        from orchestrator.store_service.runs_client import RunsNotReached
        try:
            return read()
        except RunsNotReached as e:
            raise BuildServiceError(say("svc.records", why=said_of(e)), code="failed",
                                    next="Try again in a minute; when it stays so, run the system check.") from None
        except Exception:  # noqa: BLE001 - no per-user or cache folder (a stand-in framework): nothing to show
            return []

    def _builds(self) -> Any:
        from orchestrator.store_service.builds_switch import builds_of
        return builds_of(self.framework.config, self.framework.resolve_path(self._config_get("cache_dir", "cache")))

    def _request_store(self) -> Any:
        from orchestrator.store_service.builds_switch import requests_of
        return requests_of(self.framework.config)

    def _records(self) -> List[Dict[str, Any]]:
        return self._of_records(lambda: self._builds().records())

    def _shared_requests(self) -> List[Dict[str, Any]]:
        """The request summaries of the shared build state (request_store), newest first."""
        return self._of_records(lambda: self._request_store().read())

    def _other_builds(self) -> Dict[str, BuildStatusOut]:
        """Build requests of other framework processes, read-only: first from the shared build state (every
        request, also one still queued there), then from the build engines' records for builds without a summary
        (an older framework version). The model as a repo id or label, never a host path; errors as external text."""
        try:
            own = set(self._orchestrator._workflows)
        except BuildServiceError:
            own = set()
        found: Dict[str, BuildStatusOut] = {}
        for record in self._shared_requests():  # newest first
            rid = str(record.get("request_id") or "")
            if not rid or rid in own or rid in found or not re.fullmatch(r"[\w.-]{1,64}", rid):
                continue
            found[rid] = self._shared_status(rid, record)
        for record in self._records():  # newest first
            rid = str(record.get("request_id") or record.get("build_id") or "")
            if not rid or rid in own or rid in found or not re.fullmatch(r"[\w.-]{1,64}", rid):
                continue
            status = RECORD_STATUS.get(str(record.get("status")), "building")
            error = record.get("error")
            try:
                progress = int(record.get("progress") or 0)
            except (TypeError, ValueError):
                progress = 0
            found[rid] = BuildStatusOut(
                end_reason=end_of(record),
                request_id=rid, status=status, stage=str(record.get("stage") or ""), progress_percent=progress,
                total_builds=1, completed_builds=1 if status == "completed" else 0,
                failed_builds=1 if status in ("error", "interrupted") else 0,
                errors=[redact_secrets(str(error))] if error else [],
                warnings=([INTERRUPTED_TEXT] if status == "interrupted" else []),
                request=RequestSummary(model=self._shown_model(record.get("model")), target=record.get("target"),
                                       format=record.get("format"), board=record.get("board"),
                                       quantization=record.get("quantization")),
                process="other")
        return found

    def _shared_status(self, rid: str, record: Dict[str, Any]) -> BuildStatusOut:
        """One summary of the shared build state as a read-only build status."""
        def number(key: str) -> int:
            try:
                return max(0, int(record.get(key) or 0))
            except (TypeError, ValueError):
                return 0

        status = str(record.get("status") or "")
        if status not in SHARED_STATUSES:
            status = "interrupted"
        warnings = [redact_secrets(str(w)) for w in (record.get("warnings") or [])[-5:] if isinstance(w, str)]
        if status == "interrupted":
            warnings.append(INTERRUPTED_TEXT)
        elif record.get("awaiting_decision"):
            warnings.append(f"Waits for the person's decision on a self-healing proposal in the {self._program(record)}"
                            " that started it.")
        summary = dict_field(record, "summary")
        owner = str(record.get("owner") or "")
        return BuildStatusOut(
            end_reason=end_of(record),
            request_id=rid, status=status, stage=str(record.get("stage") or ""),
            progress_percent=min(100, number("progress")), total_builds=number("total_builds"),
            completed_builds=number("completed_builds"), failed_builds=number("failed_builds"),
            errors=[redact_secrets(str(e)) for e in (record.get("errors") or [])[-5:] if isinstance(e, str)],
            warnings=warnings, owner=owner if re.fullmatch(r"[\w:.-]{1,80}", owner) else None,
            request=RequestSummary(model=self._shown_model(summary.get("model")), target=summary.get("target"),
                                   format=summary.get("format"), board=summary.get("board"),
                                   quantization=summary.get("quantization"),
                                   optimization=summary.get("optimization"), revision=summary.get("revision"),
                                   toolkit=summary.get("toolkit")),
            process="other", started_in=self._program(record), healed=self._healed(record.get("healed")),
            failed_with=self._failed_with(record.get("failed_with")))

    @staticmethod
    def _program(record: Dict[str, Any]) -> StartedIn:
        from orchestrator.Core.request_store import PROGRAMS
        kind = str(record.get("program") or "")
        names: Dict[str, StartedIn] = {"gui": "GUI", "cli": "CLI", "mcp": "MCP server", "api": "API server"}
        return names.get(kind if kind in PROGRAMS else "", "framework process")

    def _record_of(self, request_id: str) -> Optional[BuildStatusOut]:
        return self._other_builds().get(request_id)

    def list_requests(self, status: Optional[str] = None, page: int = 1) -> BuildList:
        """This process's build requests, then those of other processes (from their records), 50 per page."""
        try:
            own = [self._status_of(s) for s in list(self._orchestrator._workflows.values())]
        except BuildServiceError:
            own = []
        note = None
        try:
            others = list(self._other_builds().values())
        except BuildServiceError as e:
            if not own:
                raise
            others, note = [], str(e)
        builds = own + others
        if status:
            builds = [b for b in builds if b.status.lower() == status.lower()]
        page = max(1, int(page))
        start = (page - 1) * PAGE_SIZE
        return BuildList(builds=builds[start:start + PAGE_SIZE], page=page, more=len(builds) > start + PAGE_SIZE,
                         note=note)

    def request_label(self, request_id: str) -> Optional[str]:
        """The speaking name of a build request for a person: the model (a local model by its label) and the
        target, format and quantization; None for an unknown request."""
        try:
            state = self._orchestrator._workflows.get(request_id)
        except BuildServiceError:
            return None
        return (getattr(state, "label", "") or None) if state is not None else None

    # --- ownership and waiting --------------------------------------------------------------------------------

    def owner_of(self, request_id: str) -> Optional[str]:
        """The caller that started a build through a tool (`mcp#<session>`, `ditto`), or None."""
        try:
            state = self._orchestrator._workflows.get(request_id)
        except BuildServiceError:
            return None
        return (getattr(state, "owner", "") or None) if state is not None else None

    def active_requests(self, owner: str) -> List[str]:
        """The unfinished builds `owner` started (a disconnected MCP session's are cancelled)."""
        try:
            items = list(self._orchestrator._workflows.items())
        except BuildServiceError:
            return []
        return [rid for rid, state in items
                if getattr(state, "owner", "") == owner and state.status.value not in BUILD_FINISHED]

    def _change_key(self, request_id: str):
        s = self.get_status(request_id)
        return (s.status, s.stage, s.progress_percent, s.completed_builds, s.failed_builds, len(s.errors),
                len(s.warnings), s.pending_healing is not None, s.end_reason)

    def wait_for_change(self, request_id: str, timeout: float, poll: float = 0.25) -> bool:
        """Blocks until the build's status, stage, progress or healing proposal changes, or it has ended, at most
        `timeout` seconds (capped at 50). For a caller in its own thread (Ditto). True when something changed."""
        start = self._change_key(request_id)
        if str(start[0]).lower() in BUILD_FINISHED or start[-1]:
            return False
        deadline = time.monotonic() + max(0.0, min(float(timeout), job_service.MAX_WAIT_SECONDS))
        while time.monotonic() < deadline:
            time.sleep(min(poll, max(0.0, deadline - time.monotonic())))
            if self._change_key(request_id) != start:
                return True
        return False

    async def wait_for_change_async(self, request_id: str, timeout: float, report=None, poll: float = 0.25) -> bool:
        """wait_for_change() on the event loop, holding no worker thread (MCP long-poll), with a progress
        notification every few seconds through `report` (sent only when the client gave a progress token).
        Cancelling the wait never touches the build."""
        import anyio
        start = self._change_key(request_id)
        if str(start[0]).lower() in BUILD_FINISHED or start[-1]:
            return False
        now = time.monotonic()
        deadline = now + max(0.0, min(float(timeout), job_service.MAX_WAIT_SECONDS))
        next_report = now + job_service.PROGRESS_EVERY
        while time.monotonic() < deadline:
            await anyio.sleep(min(poll, max(0.0, deadline - time.monotonic())))
            key = self._change_key(request_id)
            if key != start:
                return True
            if report is not None and time.monotonic() >= next_report:
                next_report = time.monotonic() + job_service.PROGRESS_EVERY
                try:  # framework facts only: status and percent, never stage text (it may quote a proposal)
                    await report(key[2], 100, f"{key[0]} {key[2]}%")
                except Exception:
                    pass
        return False

    def _shown_model(self, value: Any) -> Optional[str]:
        """A manifest's model as an AI caller sees it: a Hugging Face repo id or a label as written; a host path (a
        local model of an older build, or one a person built) as `<label>:<relative path>` when it lies in a folder
        the AI may use, else as its file name only, never the folders above it."""
        if value is None:
            return None
        text = str(value)
        if not is_absolute_anywhere(text):  # a path of either system: a Linux build's on a Windows host, too
            return text
        try:
            label = LocalFiles.for_framework(self.framework).label_for(text)
        except (LocalFileError, OSError, AttributeError, TypeError):
            label = None
        return label or last_part(text)

    def _artifacts(self) -> List[Tuple[str, str, Dict[str, Any]]]:
        """(artifact id, where:<relative path>, manifest) of every finished build: output:<path> in the output folder,
        builds:<path> in the framework's build folder (not saved yet), saved:<path> in a folder the person saved it to
        (artifact_output.list_artifacts). Never a host path."""
        from orchestrator.Core.artifact_output import list_artifacts
        return [(artifact_id(item.key), item.label, item.info) for item in list_artifacts(self.framework)]

    def artifact_aliases(self) -> Dict[str, str]:
        """{earlier id: current id} for builds in the framework's build folder: before the output folder setting
        (eighth round, answer 3) that folder was the output folder, and a build's id came from its relative path alone
        (key <path>, label output:<path>). Feed rows, pending approvals and AI callers that kept such an id still reach
        the build. An earlier id that is a current id of another build stays that build's."""
        from orchestrator.Core.artifact_output import BUILDS, list_artifacts
        framework = getattr(self, "framework", None)
        if framework is None:   # a service without a framework (a test's stand-in) has no build folder
            return {}
        items = list_artifacts(framework)
        current = {artifact_id(item.key) for item in items}
        aliases: Dict[str, str] = {}
        for item in items:
            prefix = f"{BUILDS}:"
            if item.where == BUILDS and item.key.startswith(prefix):
                earlier = artifact_id(item.key[len(prefix):])
                if earlier not in current:
                    aliases.setdefault(earlier, artifact_id(item.key))
        return aliases

    def artifact_label(self, path: Any) -> str:
        """A build folder or ZIP as an AI may read it (where:<relative path>, else its file name)."""
        from orchestrator.Core.artifact_output import label_for
        return label_for(self.framework, path)

    def list_artifacts(self, target: Optional[str] = None, format: Optional[str] = None,
                       page: int = 1) -> ArtifactList:
        def text(value):
            return None if value is None else str(value)

        items = []
        for aid, label, info in self._artifacts():
            if info.get("kind") == "tuning":   # a tuning run's report, no model (tuning_reports lists them)
                continue
            if target and str(info.get("target") or "").lower() != target.lower():
                continue
            if format and str(info.get("format") or "").lower() != format.lower():
                continue
            primary = info.get("primary")
            artifacts = list_field(info, "artifacts")
            entry = next((a for a in artifacts if isinstance(a, dict) and a.get("file") == primary), {})
            size = None
            if primary:
                try:
                    # never through a link: the container writes this folder and could point it at any host file
                    file = Path(info["path"]) / primary
                    size = file.lstat().st_size if file.is_file() and not file.is_symlink() else None
                except OSError:
                    size = entry.get("size") if isinstance(entry.get("size"), int) else None
            try:
                items.append(ArtifactOut(artifact_id=aid, label=label, size_bytes=size,
                                         model=self._shown_model(info.get("model") or info.get("model_source")),
                                         format=text(info.get("format")), quantization=text(info.get("quantization")),
                                         board=text(info.get("board")), target=text(info.get("target")),
                                         created=text(info.get("created")), primary=text(primary),
                                         sha256=text(entry.get("sha256"))))
            except ValueError as e:  # one odd manifest must not hide every other build
                self.logger.warning(f"Skipping the build manifest of {label}: {e}")
        page = max(1, int(page))
        start = (page - 1) * PAGE_SIZE
        return ArtifactList(artifacts=items[start:start + PAGE_SIZE], page=page, more=len(items) > start + PAGE_SIZE)

    def busy_output_folders(self) -> List[str]:
        """Output folders unfinished builds write into, in every framework process: the build engines' records of
        running builds, and for requests still queued (no build record yet) the folder their build will use."""
        folders: List[str] = []
        for record in self._of_records(lambda: self._builds().running()):
            if record.get("output_dir"):
                folders.append(str(record["output_dir"]))
        bases = [folder for _, folder in self.artifact_roots()]
        pending = []
        try:
            for state in list(self._orchestrator._workflows.values()):
                if state.status.value not in BUILD_FINISHED:
                    pending.append(dict(getattr(state, "summary", {}) or {}))
        except BuildServiceError:
            pass
        pending += [r.get("summary") or {} for r in self._of_records(lambda: self._request_store().running())]
        for summary in pending:
            target, model = summary.get("target"), str(summary.get("model") or "")
            if target and model:
                name = model.rsplit(":", 1)[-1].rstrip("/").split("/")[-1]
                folders += [str(base / str(target) / name) for base in bases]
        return folders

    def artifact_entry(self, aid: str) -> Tuple[str, str, Dict[str, Any]]:
        """(artifact id, output:<relative path>, manifest) of one finished build by its id, as list_artifacts shows it
        (the manifest is the build engine's, its values untrusted); an earlier id of a build in the build folder
        (artifact_aliases) gives the build under its current id. BuildServiceError (unknown_id) otherwise."""
        if ARTIFACT_ID.fullmatch(aid or ""):
            items = self._artifacts()
            found = next((item for item in items if item[0] == aid), None)
            if found is None:
                current = self.artifact_aliases().get(aid)
                found = next((item for item in items if current and item[0] == current), None)
            if found is not None:
                return found
        raise BuildServiceError(f"Unknown built model '{aid}'.", code="unknown_id",
                                next="Call list_artifacts for the ids you can use.")

    _artifact = artifact_entry  # the former private name; tools use artifact_entry

    def artifact_details(self, aid: str) -> ArtifactDetails:
        """Manifest (every string external text, model_source as a label), model card and files of one build. Only
        regular files directly inside the build's folder are listed; links are skipped."""
        _, label, info = self.artifact_entry(aid)
        folder = Path(info["path"])
        manifest = {k: v for k, v in info.items() if k not in ("path",)}
        for key in ("model_source", "model"):
            if key in manifest:
                manifest[key] = self._shown_model(manifest[key])
        if isinstance(manifest.get("dataset"), dict) and manifest["dataset"].get("path"):
            manifest["dataset"] = dict(manifest["dataset"], path=self._shown_model(manifest["dataset"]["path"]))
        hashes = {a.get("file"): a.get("sha256") for a in (info.get("artifacts") or []) if isinstance(a, dict)}
        files, card = [], ""
        try:
            entries = sorted(folder.iterdir(), key=lambda p: p.name)
        except OSError:
            entries = []
        for entry in entries[:MAX_ARTIFACT_FILES]:
            try:
                if entry.is_symlink() or not entry.is_file():
                    continue
                files.append(ArtifactFile(name=entry.name, size=entry.stat().st_size,
                                          sha256=hashes.get(entry.name)))
            except OSError:
                continue
        card_path = folder / "Model_Card.md"
        if card_path.is_file() and not card_path.is_symlink():
            try:
                with open(card_path, "r", encoding="utf-8", errors="replace") as f:
                    card = f.read(MAX_CARD_CHARS)
            except OSError:
                card = ""
        return ArtifactDetails(artifact_id=aid, label=label, manifest=manifest, model_card=card, files=files)

    def log_tail(self, request_id: str, lines: int = 200, before_line: Optional[int] = None,
                 for_person: bool = False) -> LogTail:
        """The last `lines` lines (at most 1,000), or those before line `before_line` (paging back). Each line is cut
        at 2,000 characters and the whole tail at 48,000; `truncated` says older lines exist or lines were cut.
        Secrets are always redacted. An AI reads the lines cleaned first (utils/logtext.clean_lines: escapes, redraws
        and repeats out; the line numbers stay those of the raw log) and a host path by its label or file name
        (_log_paths); `for_person`: the Builder's live log, the person's own window, keeps the raw lines and the full
        paths (round 5 f)."""
        collected = self._log_lines(request_id)
        lines = max(1, min(int(lines), LOG_MAX_LINES))
        total = len(collected)
        end = total if before_line is None else max(0, min(total, int(before_line) - 1))
        begin = max(0, end - lines)
        chosen, size, cut = [], 0, False
        clean = (lambda text: text) if for_person else self._log_paths()
        # An AI reads the window in the one order clean_log -> scrub -> cut (utils/logtext.py): escapes, redraws and
        # repeats out first, so a colour code cannot hide a path; each cleaned line keeps the index of its first raw
        # line, so first_line and before_line stay raw line numbers. The person's window stays raw.
        window = collected[begin:end]
        numbered = list(enumerate(window)) if for_person else clean_lines(window)
        oldest, indices = len(window), []
        for index, line in reversed(numbered):  # newest first, so a cut drops the oldest lines
            text = clean(redact_secrets(line))
            if len(text) > LOG_LINE_CHARS:
                text, cut = text[:LOG_LINE_CHARS] + " [... cut ...]", True
            if size + len(text) > LOG_TOTAL_CHARS:
                cut = True
                # A collapsed run is shown whole or not at all: its lines share their first raw line, which the next
                # page (before_line) must still show.
                while indices and indices[-1] == index:
                    indices.pop()
                    chosen.pop()
                oldest = indices[-1] if indices else len(window)
                break
            chosen.append(text)
            indices.append(index)
            size += len(text)
            oldest = index
        chosen.reverse()
        first = begin + oldest + 1
        return LogTail(request_id=request_id, lines=chosen, first_line=first, total_lines=total,
                       truncated=cut or first > 1)

    def _log_lines(self, request_id: str) -> List[str]:
        """The raw log lines of a request: from memory for a build of this process, else (another process ran it, or
        this one started again) from its kept log (Core/build_logs.py)."""
        from orchestrator.Core import build_logs
        try:
            state = self._orchestrator._workflows.get(request_id)
        except BuildServiceError:   # no build engine in this process: its kept log can still be read
            state = None
        if state is None:
            lines = self._of_records(lambda: build_logs.joined_lines(self._builds().logs_of(request_id)))
            if lines:
                return lines
            if self._record_of(request_id) is not None:
                raise BuildServiceError(say("svc.request.no_log", id=request_id), code="not_supported",
                                        next="Read its status with get_build_status.")
            state = self._state(request_id)
        engine = self._orchestrator.build_engine
        collected: List[str] = []
        build_ids = list(dict.fromkeys(state.build_ids))  # each attempt once, in order
        for build_id in build_ids:
            progress = engine.get_build_status(build_id) if hasattr(engine, "get_build_status") else None
            if progress is not None:
                if len(build_ids) > 1:
                    collected.append(build_logs.attempt_line(build_id))
                collected.extend(progress.logs)
        return collected

    def _log_paths(self):
        """A log line as an AI reads it (every reader but the Builder's live log): a line with a path on this
        computer, such as the output folder in the home folder, gets the framework's folders by label (output:<path>,
        builds:, cache:, ...) and any other path by its file name (tools_runtime.label_paths), so no user name is left;
        a line without one stays as it is, with the paths inside the build container. Folders that hold user names on
        any system (/home/, /media/ and /run/media/ for removable disks, /Users/, C:\\Users\\) count as paths on this
        computer too, so a local model on a USB disk or in another user's folder is named by its file name."""
        import os
        from orchestrator.Core.mojo.views import ai_folder_labels
        from orchestrator.security.paths import label_paths
        roots = ai_folder_labels(self.framework)
        home = str(Path.home())
        marks = [r for r in roots if r not in ("", "/", "\\")]
        marks += [h for h in {home, os.path.realpath(home)} if h not in ("", "/", "\\")]
        users = ("/home/", "/media/", "/users/", "\\users\\")  # compared without letter case

        def clean(line: str) -> str:
            lowered = line.lower()
            if any(m in line for m in marks) or any(u in lowered for u in users):
                return label_paths(line, roots)
            return line
        return clean

    # --- the plan of a build (check_build_request, start_build's question) ------------------------------------

    def hf_token(self) -> Optional[str]:
        """The Hugging Face token stored in the framework (read inside the framework only), or None."""
        from orchestrator.Core.hf_hub import stored_token   # the stand-in once the vault moved (part 3e-2b)
        return stored_token(getattr(self.framework, "secrets_manager", None))

    def hub_facts(self, repo: str, revision: Optional[str]):
        from orchestrator.Core.hf_lookup import look_up
        return look_up(repo, revision, self.hf_token())

    def model_commit(self, repo: str) -> Optional[str]:
        """The commit a Hugging Face model's default branch points to now: one short look-up without the file list
        (the GUI's identical-build check). None in offline mode, for anything but a repo id, or when Hugging Face
        cannot be asked."""
        from orchestrator.utils.locality import offline_mode
        if offline_mode(self.framework.config) or not HF_REPO_ID.match(str(repo or "")):
            return None
        from orchestrator.Core.hf_hub import hub_api, tokenless_first
        token = self.hf_token()
        try:  # without a token; the stored one only when the Hub refuses that (a private repository), and only to
            # huggingface.co (hf_hub.hub_api, never the host in HF_ENDPOINT)
            sha = getattr(tokenless_first(lambda t: hub_api(t).model_info(repo, token=t, timeout=10), token),
                          "sha", None)
        except Exception:  # noqa: BLE001 - not known: the earlier build is reported as "commit not checked"
            return None
        return sha if isinstance(sha, str) and re.fullmatch(r"[0-9a-f]{40}", sha) else None

    def host_hardware(self):
        from orchestrator.Core.build_plan import host_hardware
        return host_hardware(self.framework)

    def host_profile(self):
        """This computer's memory and GPU probe (build_plan.host_profile, cached for a minute), None when it cannot be
        probed: what the pre-flight check before a GPU build compares."""
        from orchestrator.Core.build_plan import host_profile
        return host_profile(self.framework)

    # --- the pre-flight check before a build (Core/consistency_manager.py) ---------------------------------------

    def preflight_for(self, target: str, fmt: str, board: Optional[str] = None, probe: Optional[str] = None,
                      use_gpu: bool = False, *, local_paths: bool = True, quantization: Optional[str] = None,
                      toolkit: Optional[str] = None):
        """The pre-flight check of a build of `target` in `fmt` for `board` (its probe: `probe`, else the board's newest
        stored probe) with or without the GPU: consistency_manager.Preflight. The format and board are normalized as
        start_build does; a target without capabilities has no SDK declaration, so only a GPU build is compared.
        The lessons of earlier failed builds with the same fingerprint (`quantization` None: the target's default type;
        Core/build_lessons.py) come from Ditto's archive (lessons_of). `toolkit`: the line of the format's toolkit the
        build takes (None: the default one); the board is compared with that version.
        BuildServiceError for a target, format or probe start_build would refuse too."""
        from orchestrator.Core import consistency_manager as preflight
        target_id = self.resolve_target(target)
        caps = self._targets().get_capabilities(target_id) if local_paths else self.capabilities(target_id)
        if caps is not None:
            fid, board, _ = caps.normalize(fmt, board, None)
            if fid not in caps.formats:
                raise BuildServiceError(say("svc.no_format", target=target_id, format=fmt),
                                        code="not_supported", field="format",
                                        next=f"Use one of: {', '.join(caps.formats)}.")
            line = self._toolkit_line(caps.formats[fid], fid, toolkit)
            sdk = caps.formats[fid].sdk
            sdk = sdk.chosen(line) if sdk is not None else None
        else:
            fid, board, sdk = str(fmt or "").strip().lower(), (board or "").strip().lower() or None, None
            line = self._toolkit_line(None, fid, toolkit)
        _, profile = self._board_probe(probe, board, caps, target_id)
        image = None
        if use_gpu:
            tm = self._targets()
            folder = tm.folder_of(target_id) if hasattr(tm, "folder_of") else None
            try:
                data = tm.get_target(target_id) if hasattr(tm, "get_target") else None
            except Exception:  # noqa: BLE001 - no build_args: the Dockerfile's own default
                data = None
            docker = data.get("docker") if isinstance(data, dict) else None
            args = docker.get("build_args") if isinstance(docker, dict) else None
            image = preflight.gpu_image(Path(folder) if folder is not None else None,
                                        args if isinstance(args, dict) else None)
        from orchestrator.Core.build_lessons import with_toolkit
        lessons, unchecked = self.lessons_of(target_id, fid, with_toolkit(quantization, line) if line
                                             else quantization)
        return preflight.check(fmt=fid, board_name=board, use_gpu=bool(use_gpu), sdk=sdk, board_profile=profile,
                               host_profile=self.host_profile() if use_gpu else None, image=image, lessons=lessons,
                               lessons_unchecked=unchecked)

    @staticmethod
    def _toolkit_line(cap: Any, fmt: str, wanted: Optional[str]) -> Optional[str]:
        """The toolkit line of a build in the format (FormatCapability.toolkit_for): `wanted`, else the default one;
        None for a format without a choice. BuildServiceError for a line the format does not offer."""
        line = cap.toolkit_for(wanted) if cap is not None else None
        if wanted and line is None:
            known = cap.toolkits() if cap is not None else []
            raise BuildServiceError(
                say("svc.check.toolkit", toolkit=wanted, format=fmt, known=", ".join(known)) if known
                else say("svc.check.no_toolkit", format=fmt), code="not_supported", field="toolkit",
                next=f"Use one of: {', '.join(known)}, or leave it out." if known else "Leave it out.")
        return line

    def toolkit_of(self, target_id: str, fmt: str, line: Optional[str], *, local_paths: bool = True
                   ) -> Optional[Dict[str, str]]:
        """The toolkit {name, line, version} a checked request's line stands for, None without a line."""
        if not line:
            return None
        caps = self._targets().get_capabilities(target_id) if local_paths else self.capabilities(target_id)
        cap = caps.formats.get(fmt) if caps is not None else None
        sdk = cap.sdk if cap is not None else None
        return {"name": sdk.toolkit, "line": line, "version": sdk.version_of(line)} if sdk is not None else None

    def lessons_of(self, target_id: str, fmt: str, quantization: Optional[str]):
        """(the lessons of earlier failed builds with this fingerprint, None and why when they could not be read): the
        target's pins from its folder, the lessons from Ditto's archive (Core/build_lessons.py)."""
        from orchestrator.Core.build_lessons import fingerprint, lessons_for, target_pins
        tm = self._targets()
        try:
            folder = tm.folder_of(target_id) if hasattr(tm, "folder_of") else None
        except Exception:  # noqa: BLE001 - a stand-in registry or a folder that vanished: no pins
            folder = None
        found = fingerprint(target_id, fmt, quantization, target_pins(Path(folder) if folder is not None else None))
        if found is None:
            return None, say("chk.lessons.no_pins")
        archive = getattr(self.framework, "ditto_archive", None)
        if archive is None:
            return None, (say("chk.lessons.none"))
        try:
            return lessons_for(archive, found), ""
        except Exception as e:  # noqa: BLE001 - an archive that cannot be opened is said, never guessed
            self.logger.info(f"The archive's lessons could not be read: {redact_secrets(str(e))}")
            return None, say("chk.lessons.closed")

    def _preflight_gate(self, target: str, fmt: str, board: Optional[str], probe: Optional[str], use_gpu: bool, *,
                        local_paths: bool, ignore: bool = False,
                        accepted: Optional[List[str]] = None, quantization: Optional[str] = None,
                        toolkit: Optional[str] = None) -> List[str]:
        """The pre-flight check at a build's start: the notes the started build keeps in its warnings, or
        PreflightStopped. A stop goes on only when the person overrides it from their own window (`ignore`, never for
        an AI caller) or, for an AI caller, when the person accepted exactly these stops in the start question
        (`accepted`: the stop codes the question showed)."""
        result = self.preflight_for(target, fmt, board, probe, use_gpu, local_paths=local_paths,
                                    quantization=quantization, toolkit=toolkit)
        if not result.stopped:
            return result.notes()
        if local_paths and ignore:
            self.logger.warning("Pre-flight check overridden by the person: "
                                + "; ".join(f.message for f in result.stops()))
            return result.notes(overridden=True)
        if not local_paths and accepted is not None and set(result.stop_codes()) <= set(accepted):
            return result.notes(overridden=True)
        raise PreflightStopped(result, for_ai=not local_paths)

    @staticmethod
    def disk_usage(path: str):
        return shutil.disk_usage(path)

    def disk_ledger(self):
        from orchestrator.Core.build_plan import state_dir
        from orchestrator.Core.disk_plan import ReservationLedger
        folder = state_dir(self.framework)
        return ReservationLedger(folder) if folder is not None else None

    def plan(self, request, look_up_hub: bool = True, recipe: Optional[Dict[str, Any]] = None):
        """The plan of an AI caller's build; `recipe` (id, installed_via, pack_sha256) for a recipe build."""
        from orchestrator.Core.build_plan import plan_build
        return plan_build(self, request, look_up_hub=look_up_hub, ledger=self.disk_ledger(), recipe=recipe)

    def reserve_disk(self, bound: Dict[str, Any], owner: str, label: str, standing: bool = False) -> str:
        """Takes the disk reservation for an accepted build from the sizes its question showed; InsufficientSpace
        when the disk no longer holds it beside what others reserved. `standing`: the build runs under a standing
        approval, so the larger reserve (20 GiB or 10 %) must stay free, checked under the ledger's lock together
        with every other process's reservations (design 6.5). "" when there is no ledger (no per-user folder) or
        nothing lands on disk."""
        from orchestrator.Core.build_plan import folder
        from orchestrator.Core import disk_plan
        ledger = self.disk_ledger()
        size = int(bound.get("download") or 0) or int(bound.get("local_bytes") or 0)
        if ledger is None or not size:
            return ""
        cached = int(bound.get("cached") or 0) if bound.get("download") else size
        needs = disk_plan.build_needs(size, str(bound.get("format") or ""), bound.get("quantization"),
                                      folder(self.framework, "cache_dir", "cache"),
                                      folder(self.framework, "output_dir", "output"), cached=cached)
        rid, _ = ledger.reserve(needs, owner, label, standing=standing, disk_usage=self.disk_usage)
        return rid

    def record_confirmed_build(self, bound: Dict[str, Any], channel: str) -> bool:
        """After a build the person confirmed in the framework's own window was accepted: records it, so a target or
        recipe pack installed under a standing approval may be covered by a build standing approval from now on, and
        the target's digest-pinned base images count as confirmed (design 6.10). Nothing for any other channel."""
        from orchestrator.Core.build_plan import state_dir
        from orchestrator.Core.confirmed_builds import ConfirmedBuilds, person_confirmed
        record = bound.get("confirm_record") if isinstance(bound, dict) else None
        state = state_dir(self.framework)
        if not isinstance(record, dict) or state is None or not person_confirmed(channel):
            return False
        store = ConfirmedBuilds.for_framework(self.framework, state)  # signed with the permission file's key
        try:
            done = store.record("target", str(record.get("target") or ""),
                                installed_via=str(record.get("installed_via") or ""),
                                pack_sha256=str(record.get("pack_sha256") or ""),
                                base_images=list(record.get("base_images") or []), channel=channel)
            recipe = record.get("recipe")
            if isinstance(recipe, dict) and recipe.get("id"):
                done = store.record("recipe", str(recipe["id"]), installed_via=str(recipe.get("installed_via") or ""),
                                    pack_sha256=str(recipe.get("pack_sha256") or ""), channel=channel) and done
            module = record.get("module")
            if isinstance(module, dict) and module.get("definition_sha256"):
                # a module an AI made unattended: confirmed for exactly this definition ([Q1], design 3.9)
                done = store.record("module", str(record.get("target") or ""), channel=channel,
                                    definition_sha256=str(module["definition_sha256"])) and done
            return done
        except Exception as e:  # noqa: BLE001 - the build runs; the next one is asked again
            self.logger.warning(f"Could not record the confirmed build: {redact_secrets(str(e))}")
            return False

    # --- the person's decision on a module's CMake flags (DESIGN round 25 Q6) ---------------------------------

    def _flag_store(self):
        from orchestrator.Core.build_plan import state_dir
        from orchestrator.Core.confirmed_builds import ConfirmedBuilds
        state = state_dir(self.framework)
        return ConfirmedBuilds.for_framework(self.framework, state) if state is not None else None

    def flag_question(self, request: BuildRequestIn, *, local_paths: bool = True):
        """(Core/module_flags.FlagQuestion or None, the remembered FlagDecision or None) of a request: the module's CMake
        options outside the allowlist, what each does and the recommendation for this model and quantization. The CLI
        and the Builder ask the person with it before start_build."""
        from orchestrator.Core import module_flags
        if not hasattr(getattr(self.framework, "target_manager", None), "folder_of"):
            return None, None   # no module folder to read (a stand-in framework): no options to decide
        try:
            req = self._validated(request, local_paths)[0]   # canonical board and quantization for the recommendation
        except BuildServiceError:
            # the question judges the module's options, not the request (start_build checks that): as given
            req = request.model_copy(update={"target": self.resolve_target(request.target)})
        tm = self._targets()
        folder = tm.folder_of(req.target) if hasattr(tm, "folder_of") else None
        question = module_flags.question_for(req.target, Path(folder) if folder is not None else None,
                                             model=self._shown_model(req.model) or "", quantization=req.quantization,
                                             board=req.board)
        if question is None:
            return None, None
        return question, module_flags.remembered(self._flag_store(), question)

    def dependency_lines(self, request: BuildRequestIn, *, local_paths: bool = True) -> List[str]:
        """What the build fetches before it starts (runtime/build/deps.py: the dependencies the module's CMake flags
        switch on), one line each with its source, pin and size, for the plan the person sees and the AI's facts.
        DependencyMissing in offline mode for one that is not in the cache."""
        from orchestrator.Core.module_flags import module_cmake_words
        from orchestrator.runtime.build import deps
        from orchestrator.utils.locality import offline_mode
        if not hasattr(getattr(self.framework, "target_manager", None), "folder_of"):
            return []   # no module folder to read (a stand-in framework)
        target = self.resolve_target(request.target)   # only the module's flags count: no other check of the request
        tm = self._targets()
        folder = tm.folder_of(target) if hasattr(tm, "folder_of") else None
        needed = deps.needed_for(module_cmake_words(Path(folder) if folder is not None else None))
        if not needed:
            return []
        cache = deps.DependencyCache.for_framework(self.framework)
        lines = []
        for dep in needed:
            if cache.entry(dep) is None and offline_mode(getattr(self.framework, "config", None)):
                raise deps.DependencyMissing(cache.missing_text(dep))
            lines.append(cache.facts(dep))
        return lines

    def _flag_decision(self, request: BuildRequestIn, local_paths: bool, flag_decision: Optional[str],
                       remember_flags: bool, channel: str) -> Optional[Dict[str, Any]]:
        """The decision a build carries (FlagDecision.as_dict), or None when the module needs none. Person-only: only
        the person's own callers (`local_paths`) pass a decision; an AI caller's build uses a decision the person
        remembered for exactly this module version and flag set, or stops with needs_person."""
        from orchestrator.Core import module_flags
        question, kept = self.flag_question(request, local_paths=local_paths)
        if question is None:
            return None
        if flag_decision is not None:
            if not local_paths:
                raise BuildServiceError("Only the person decides on a module's CMake flags.", code="permission_denied",
                                        next="Ask the person to start the build in the GUI or CLI.")
            if flag_decision not in module_flags.DECISIONS:
                raise BuildServiceError(f"Unknown flag decision {flag_decision!r}.", code="invalid_value",
                                        next="Use allow or standard.", field="flag_decision")
            decision = module_flags.decide(question, flag_decision)
            if remember_flags:
                module_flags.remember(self._flag_store(), question, decision, channel or "framework-cli")
            return decision.as_dict()
        if kept is not None:
            return kept.as_dict()
        error = BuildServiceError(question.text() if local_paths else question.ai_text(), code="needs_person",
                                  next=("Answer the question about the module's CMake options (allow them or the "
                                        "standard flags)." if local_paths else
                                        "Ask the person to start this build in the GUI or CLI, where they decide on "
                                        "the module's CMake options, or to remember a decision for this module "
                                        "version."))
        error.flag_question = question
        raise error

    # --- recipes (community zoo) ----------------------------------------------------------------------------

    def installed_recipe(self, recipe_id: str):
        """(Recipe, provenance) of an installed recipe pack; BuildServiceError (unknown_id, not_supported)
        otherwise. A revoked recipe is refused. The only path that builds an installed recipe: the Community Hub's
        Build button and AI callers (start_recipe_build) both come here."""
        from orchestrator.Core.community_manager import CommunityManager, read_recipe, trust_of_folder
        cm = getattr(self.framework, "community_manager", None)
        if cm is None:
            raise BuildServiceError(say("svc.no_zoo"), code="not_supported",
                                    next="Tell the person; run_mojo_oracle (or 'llmcf mojo' in a terminal) checks "
                                         "the installation.")
        found = next(((folder, prov) for folder, prov in cm.installed()
                      if prov.kind == "recipe" and prov.id.casefold() == str(recipe_id).casefold()), None)
        if found is None:
            raise BuildServiceError(say("svc.recipe.unknown", id=recipe_id), code="unknown_id", field="recipe_id",
                                    next="Call list_packs with kind recipe and installed_only true for the ids, or "
                                         "add one with add_pack_from_index.")
        folder, prov = found
        try:
            # the revocations the Community Hub's list shows too: the manager's own trusted keys
            cached = getattr(cm, "cached_index", None)
            index = (cached(revocations=True) if callable(cached)
                     else CommunityManager.read_cached_index(Path(cm.cache_dir), revocations=True))
        except Exception:  # noqa: BLE001 - no cached index: no revocations known
            index = None
        trust, reason = trust_of_folder(folder, index)
        if trust is not None and trust.value == "revoked":
            raise BuildServiceError(say("svc.recipe.revoked", id=prov.id),
                                    code="not_supported", next="Tell the person; they remove it in the Community Hub.")
        from orchestrator.Core.recipe_optimization import RecipeFormatError
        try:
            recipe = read_recipe(folder)
        except RecipeFormatError as e:   # a later recipe format: the sentence names the llmcf version it needs
            raise BuildServiceError(say("svc.recipe.not_here", id=prov.id, why=said_of(e)), code="not_supported",
                                    next="Tell the person what the sentence says.") from None
        except Exception:  # noqa: BLE001 - details of a broken pack are not shown
            raise BuildServiceError(say("svc.recipe.unreadable", id=prov.id), code="not_supported",
                                    next="Tell the person; list_packs with verify true checks the installed "
                                         "packs.") from None
        return recipe, prov

    def recipe_request(self, recipe_id: str, dataset_path: Optional[str] = None,
                       use_gpu: bool = False, choices: Any = None) -> Tuple[BuildRequestIn, Any, Any]:
        """The build request of an installed recipe as a target template (DESIGN "Community, recipes and packs"): the
        recipe's model at its commit, target, format, board, quantization, importance matrix and context length, with
        the person's `choices` (schemas.recipes.RecipeChoices) in place of any of them. A variable left out takes the
        recipe's value, never a build default (the context length is always the recipe's: tuned to the board's memory); a changed format takes the target's default quantization and the build
        defaults' importance matrix unless they are chosen too (the recipe chose them for its own format); the recipe's
        commit belongs to its own model only. `dataset_path` is the recipe's own calibration file (required when it
        names one, refused when it names none, its sha256 checked later); `choices.own_dataset_path` is the person's
        own file instead ("" for none). Returns (request, recipe, provenance)."""
        from orchestrator.schemas.recipes import RecipeChoices
        recipe, prov = self.installed_recipe(recipe_id)
        choices = choices if choices is not None else RecipeChoices()
        named, own = recipe.options.dataset, choices.own_dataset_path
        if own is not None and dataset_path:
            raise BuildServiceError("Give either the recipe's calibration file or a file of your own, not both.",
                                    code="invalid_value", field="own_dataset_path",
                                    next="Leave dataset_path out when own_dataset_path names your own file.")
        if own is None and named is not None and not dataset_path:
            raise BuildServiceError(f"The recipe {recipe.id} was calibrated with {named.name} (sha256 "
                                    f"{named.sha256[:16]}...); give that file as dataset_path.",
                                    code="missing_argument", field="dataset_path",
                                    next="Call list_local_files with kind dataset and pass its reference, or name "
                                         "a file of your own as own_dataset_path (\"\" for none).")
        if named is None and dataset_path:
            raise BuildServiceError(f"The recipe {recipe.id} names no calibration dataset; leave dataset_path out.",
                                    code="invalid_value", field="dataset_path",
                                    next="Call start_recipe_build without dataset_path, or name your own file as "
                                         "own_dataset_path.")
        model = choices.model or recipe.model.repo
        own_model = model.casefold() == recipe.model.repo.casefold()
        revision = choices.revision or (recipe.model.revision if own_model else None)
        fmt = choices.format or recipe.format
        new_format = fmt.strip().casefold() != recipe.format.casefold()
        quantization = choices.quantization if choices.quantization is not None else \
            (None if new_format else recipe.quantization)
        use_imatrix = choices.use_imatrix if choices.use_imatrix is not None else \
            (None if new_format else bool(recipe.options.use_imatrix))
        board = choices.board if choices.board is not None else recipe.board
        # the toolkit line belongs to the recipe's format: another format takes its own default
        toolkit = choices.toolkit if choices.toolkit is not None else \
            (None if new_format else recipe.options.toolkit)
        request = BuildRequestIn(model=model, revision=revision, target=recipe.target.id, format=fmt,
                                 board=board or None, quantization=quantization or None, use_imatrix=use_imatrix,
                                 # "" when the recipe names no dataset: a recipe never takes the person's default
                                 dataset_path=(own if own is not None else dataset_path) or "",
                                 use_gpu=bool(use_gpu), max_context_length=recipe.options.max_context_length,
                                 # a format-3 recipe's per-tensor types (the large models): part of the template
                                 tensor_types=list(recipe.options.tensor_types or []) or None,
                                 toolkit=toolkit or None)
        return request, recipe, prov

    def recipe_pins(self, recipe) -> Tuple[str, Optional[str], Optional[str]]:
        """(format, board, quantization) a recipe builds with, normalized as a request is (the board the scripts use
        when it names none, the board's default type); its own spelling when its target has no capabilities."""
        try:
            caps = self._targets().get_capabilities(self.resolve_target(recipe.target.id))
        except Exception:  # noqa: BLE001 - an unknown target is refused by the request's own check
            caps = None
        if caps is None:
            return recipe.format, recipe.board, recipe.quantization
        return caps.normalize(recipe.format, recipe.board, recipe.quantization, recipe.options.toolkit)

    def recipe_toolkit(self, recipe) -> Optional[str]:
        """The toolkit line a recipe builds with: its own, else the target's default one; None for a format without a
        choice (or a target without capabilities)."""
        try:
            caps = self._targets().get_capabilities(self.resolve_target(recipe.target.id))
        except Exception:  # noqa: BLE001 - an unknown target is refused by the request's own check
            caps = None
        cap = caps.formats.get(caps.canonical_format(recipe.format)) if caps is not None else None
        return cap.toolkit_for(recipe.options.toolkit) if cap is not None else recipe.options.toolkit

    def recipe_level(self, recipe, validated: BuildRequestIn, choices: Any = None) -> Tuple[str, str, str]:
        """(level, source, board level) of a recipe build (Core/recipe_optimization.py): the person's choice
        (`choices.optimization`), else the recipe's level, else the board profile's for the checked request; source is
        recipe_optimization.YOURS, RECIPES or BOARDS. The rule is the module's; this only finds the board's level."""
        from orchestrator.Core import recipe_optimization
        board_level = self.optimization_for(validated)
        level, source = recipe_optimization.resolve(recipe, getattr(choices, "optimization", None), board_level)
        return level, source, board_level

    def recipe_level_text(self, recipe, validated: BuildRequestIn, choices: Any = None) -> str:
        """The level of a recipe build in words, and whether it is the recipe's (the CLI's summary, the start question,
        the Builder log)."""
        from orchestrator.Core import recipe_optimization
        level, source, board_level = self.recipe_level(recipe, validated, choices)
        return recipe_optimization.describe(recipe, level, source, board_level)

    def recipe_changes(self, recipe, validated: BuildRequestIn, choices: Any = None) -> List[str]:
        """The variables (schemas.recipes.RECIPE_VARIABLES) whose value in the checked request is not the recipe's:
        the model (another repo or commit), format, board, quantization, importance matrix, the calibration file
        when it is the person's own, and the optimization level when it is not the one the recipe's build takes
        (recipe_optimization.changed)."""
        from orchestrator.Core import recipe_optimization
        fmt, board, quant = self.recipe_pins(recipe)
        same = lambda a, b: str(a or "").casefold() == str(b or "").casefold()  # noqa: E731
        changed = []
        if not same(validated.model, recipe.model.repo) or not same(validated.revision, recipe.model.revision):
            changed.append("model")
        for name, now, pin in (("format", validated.format, fmt), ("board", validated.board, board),
                               ("quantization", validated.quantization, quant),
                               ("toolkit", validated.toolkit, self.recipe_toolkit(recipe))):
            if not same(now, pin):
                changed.append(name)
        if bool(validated.use_imatrix) != bool(recipe.options.use_imatrix):
            changed.append("use_imatrix")
        own = getattr(choices, "own_dataset_path", None)
        if own is not None and (own or recipe.options.dataset is not None):
            changed.append("dataset")
        level, _source, board_level = self.recipe_level(recipe, validated, choices)
        if recipe_optimization.changed(recipe, level, board_level):
            changed.append(recipe_optimization.VARIABLE)
        return changed

    def recipe_target_note(self, recipe) -> str:
        """Empty when the installed target is exactly the one the recipe names (its content digest); otherwise the
        warning every path shows before a recipe build: the result may differ from the recipe's reference. Never a
        refusal (a target is fixed and improved over time; the person chose the one installed)."""
        try:
            from orchestrator.Core.community_manager import same_content
            tm = self._targets()
            folder = tm.folder_of(self.resolve_target(recipe.target.id)) if hasattr(tm, "folder_of") else None
            if folder is None or same_content(Path(folder), recipe.target.pack_sha256):
                return ""
        except Exception:  # noqa: BLE001 - a folder that cannot be read: said as differing
            pass
        version = recipe.target.pack_version
        target = say("svc.recipe.target_version", id=recipe.target.id, version=version) if version else recipe.target.id
        return say("svc.recipe.target_differs", recipe=recipe.id, target=target)

    @staticmethod
    def recipe_reference_lines(recipe) -> List[str]:
        """The recipe's reference results as lines for the person (the Builder log, `build start`, the start question):
        the artifact, the framework version and toolchain image it was made with, and a device test."""
        lines = []
        for result in recipe.results:
            a = result.artifact
            line = say("svc.reference.made", file=a.file, size=a.size, digest=a.sha256[:16], version=result.lcf_version)
            if result.toolchain_image:
                line = joined([line, say("svc.reference.image", image=result.toolchain_image[-19:])], by="comma")
            test = result.device_test
            if test is not None:
                said = [say("svc.reference.speed", speed=Number(f"{test.tokens_per_s:g}"))
                        if test.tokens_per_s is not None else "",
                        say("svc.reference.memory", mb=test.ram_mb) if test.ram_mb is not None else "",
                        say("svc.reference.smoke_passed" if test.smoke_passed else "svc.reference.smoke_failed")]
                line = joined([line, say("svc.reference.on", board=test.board_model, runtime=test.runtime,
                                         results=joined(said, by="comma"))], by="semicolon")
            lines.append(line)
        return lines

    @staticmethod
    def recipe_record(recipe, changed: List[str]) -> Dict[str, Any]:
        """What a recipe build carries to the build engine (BuildRequest.recipe, BuildConfiguration.recipe): the
        recipe, the variables changed, the target pin and the reference results, for build_info.json's `recipe`."""
        return {"id": recipe.id, "sha256": BuildService.recipe_digest(recipe), "author": recipe.author,
                "changed": list(changed), "target_sha256": recipe.target.pack_sha256,
                "target_version": recipe.target.pack_version,
                "results": [{"file": r.artifact.file, "size": r.artifact.size, "sha256": r.artifact.sha256,
                             "lcf_version": r.lcf_version, "toolchain_image": r.toolchain_image}
                            for r in recipe.results]}

    @staticmethod
    def recipe_digest(recipe) -> str:
        """sha256 of every field of a recipe (canonical JSON): the recipe the person was asked about is the one that
        is built, including the importance matrix, context length and dataset the question showed."""
        from orchestrator.Core.recipe_optimization import canonical
        # a format-1 recipe keeps the digest it had before the optimization level existed
        text = json.dumps(canonical(recipe.model_dump(mode="json")), sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(text.encode("utf-8")).hexdigest()

    @staticmethod
    def check_recipe_dataset(recipe, dataset_file: Optional[str]) -> None:
        """The calibration dataset must be exactly the file the recipe pins (its sha256)."""
        named = recipe.options.dataset
        if named is None or not dataset_file:
            return
        try:
            digest = sha256_file(dataset_file)
        except OSError:
            raise BuildServiceError(say("svc.dataset.unreadable"), code="invalid_value",
                                    field="dataset_path", next="Name an existing dataset file.") from None
        if not digest_matches(digest, named.sha256):
            raise BuildServiceError(say("svc.dataset.other", recipe=recipe.id,
                                        digest=named.sha256[:16]), code="invalid_value",
                                    field="dataset_path", next=f"Give exactly the file {named.name} the recipe names.")

    def start_recipe(self, recipe_id: str, *, dataset_path: Optional[str] = None, use_gpu: bool = False,
                     owner: str = "", local_paths: bool = False, disk_reservation: str = "",
                     expect: Optional[Dict[str, Any]] = None, probe: Optional[str] = None,
                     choices: Any = None, **build_options: Any) -> BuildHandle:
        """Builds an installed recipe as a target template, through start_build: the one path of every recipe build
        (the Builder, `build start --recipe`, start_recipe_build). The use-time revocation check, the person's
        `choices` (schemas.recipes.RecipeChoices; recipe_request), the calibration-dataset pin when the recipe's own
        file is used, and the recipe record the build engine compares the result with (recipe_record). `expect`: the
        request values the person was shown (model, revision, target, format, board, quantization, recipe_sha256); a
        recipe changed since is refused. `probe`: the board's hardware probe the caller named (BuildRequestIn.probe; a
        recipe pins none), checked like start_build's; without one the board's newest stored probe. The optimization
        level is a variable (`choices.optimization`): the person's, else the recipe's, else the board profile's
        (recipe_level); `expect` may name the level shown. `build_options`: start_build's priority, output_dir,
        parallel_builds, description and its pre-flight and flag answers (never the level: it is a choice)."""
        if "optimization" in build_options:
            raise TypeError("start_recipe takes the optimization level as choices.optimization (a recipe variable)")
        request, recipe, _prov = self.recipe_request(recipe_id, dataset_path, use_gpu, choices=choices)
        if probe:
            request = request.model_copy(update={"probe": probe})
        validated, _ = self._validated(request, local_paths)
        if expect is not None:
            now = {"model": request.model, "revision": request.revision, "target": validated.target,
                   "format": validated.format, "board": validated.board, "quantization": validated.quantization}
            if "optimization" in expect:   # the level the question or the form showed
                now["optimization"] = self.recipe_level(recipe, validated, choices)[0]
            if "toolkit" in expect:   # the toolkit line the question or the form showed
                now["toolkit"] = validated.toolkit
            changed = [k for k, v in now.items() if str(v or "").casefold() != str(expect.get(k) or "").casefold()]
            if not changed and self.recipe_digest(recipe) != str(expect.get("recipe_sha256") or ""):
                changed = ["recipe"]  # any other field (importance matrix, context length, dataset, target pin)
            if changed:
                raise BuildServiceError(say("svc.recipe.changed", id=recipe.id,
                                            what=', '.join(changed)), code="failed",
                                        next="Call start_recipe_build again; the person is asked again.")
        own_dataset = getattr(choices, "own_dataset_path", None) is not None
        if not own_dataset:
            self.check_recipe_dataset(recipe, validated.dataset_path)
        # checked now for an early answer; the build engine checks the bytes it uses again (a copy in its own folder
        # with exactly the pinned sha256), so a file swapped after this check is never used
        named = recipe.options.dataset
        record = self.recipe_record(recipe, self.recipe_changes(recipe, validated, choices))
        level = self.recipe_level(recipe, validated, choices)[0]
        return self.start_build(request, local_paths=local_paths, owner=owner, disk_reservation=disk_reservation,
                                dataset_sha256=named.sha256 if named is not None and not own_dataset else None,
                                recipe=record, optimization=level, **build_options)

    # --- the board's optimization profile (Core/board_profiles.py) ----------------------------------------------

    def board_data_out(self, target_id: str):
        """(board -> OptimizationProfile, benchmark rows with their source label) of a target for list_targets and
        get_target_capabilities; empty when it has none or they are invalid."""
        from orchestrator.schemas.build import BenchmarkRowOut
        try:
            tm = self._targets()
            data = tm.get_board_data(target_id) if hasattr(tm, "get_board_data") else None
        except Exception:  # noqa: BLE001 - no profiles: the target is listed without them
            data = None
        if data is None:
            return {}, []
        rows = [BenchmarkRowOut(**r.model_dump(), source_label=r.source.label())
                for r in self.measured_benchmarks(target_id) + list(data.performance_benchmarks)]
        return dict(data.optimization_profiles), rows

    def measured_benchmarks(self, target_id: str) -> list:
        """The newest measured row per board, model and quantization from the board tests of this target's builds
        (board_profiles.newest_measured over every folder that holds builds); [] when none can be read."""
        from orchestrator.Core.board_profiles import newest_measured
        try:
            from orchestrator.Core.artifact_output import artifact_folders
            folders = artifact_folders(self.framework)
        except Exception:  # noqa: BLE001 - a framework without the saved-artifact index: the output folder alone
            folders = []
        try:
            folders = list(folders) or [self._output_dir()]
            return newest_measured(measured_records(folders), target_id)
        except Exception:  # noqa: BLE001 - no measured rows: the target.yml rows alone
            return []

    def board_profile(self, target: Optional[str], board: Optional[str]):
        """The optimization profile of `board` of `target` (target.yml optimization_profiles), or None."""
        from orchestrator.Core.board_profiles import profile_for
        try:
            tm = self._targets()
            tid = tm.resolve(target) if hasattr(tm, "resolve") else target
            data = tm.get_board_data(tid) if tid and hasattr(tm, "get_board_data") else None
        except Exception:  # noqa: BLE001 - no profile: the plain defaults
            return None
        return profile_for(data, board)

    # --- the memory estimate before the build (Core/memory_estimate.py) -------------------------------------------

    def hub_config(self, facts) -> Optional[dict]:
        """The config.json of a Hugging Face model at the commit of its facts (hf_lookup.model_config), kept per
        repository and commit for this service (the Builder asks again on every change of board or type)."""
        from orchestrator.Core.hf_lookup import model_config
        cache = self.__dict__.setdefault("_hub_configs", {})
        key = (getattr(facts, "repo", ""), getattr(facts, "commit", None))
        if key not in cache:
            if len(cache) > 32:
                cache.clear()
            cache[key] = model_config(facts, self.hf_token())
        return cache[key]

    def model_shape(self, model: str, revision: Optional[str] = None, *, model_path: Optional[Path] = None,
                    facts: Any = None, look_up_hub: bool = True):
        """The model's shape before the build (memory_estimate.ModelShape), or None when nothing is known: a local
        model's folder or GGUF file (`model_path`, or `model` when it is a path), a Hugging Face model's config.json
        and parameter count (`facts` when the caller looked them up, else looked up now when `look_up_hub`), its
        copy on this computer when the Hub is not asked (offline mode) or cannot be reached."""
        from orchestrator.Core import memory_estimate as me
        from orchestrator.utils.locality import offline_mode
        path = Path(model_path) if model_path is not None else None
        if path is None and model and not HF_REPO_ID.match(str(model)):
            candidate = Path(str(model)).expanduser()
            path = candidate if candidate.exists() else None
        if path is not None:
            return me.shape_from_local(path)
        if not model:
            return None
        if facts is None and look_up_hub and not offline_mode(getattr(self.framework, "config", None)):
            try:
                facts = self.hub_facts(model, revision)
            except Exception:  # noqa: BLE001 - the Hub cannot be asked: the copy here, if any
                facts = None
        if facts is not None:
            config = self.hub_config(facts)
            if config is not None:
                return me.shape_from_config(config, facts.parameters, source=say("chk.basis.config"))
            if facts.parameters:
                return me.ModelShape(parameters=facts.parameters, source=say("chk.basis.count"))
            if facts.weights == "safetensors" and facts.download_bytes:   # the disk rule's guess: 16-bit weights
                return me.ModelShape(parameters=facts.download_bytes // 2,
                                     source=say("chk.basis.guessed"))
        try:
            copy = self.local_copy(model, revision)
        except Exception:  # noqa: BLE001 - no copy here
            copy = None
        return me.shape_from_local(Path(copy.path)) if copy is not None else None

    def memory_estimate(self, request: BuildRequestIn, *, model_path: Optional[Path] = None, facts: Any = None,
                        look_up_hub: bool = True):
        """The memory estimate of a validated build request before the build (memory_estimate.estimate): the model
        at the request's quantization against its board's memory (the request's probe, else the board's newest
        stored probe, else ram_max_gb: board_profiles.board_memory, as the warning after the build reads it). None
        without a board; an "unknown" estimate with the reason when the size or the memory is not known. A warning
        for the person, never a refusal: no caller stops a build for it."""
        from orchestrator.Core import memory_estimate as me
        from orchestrator.Core.board_profiles import board_memory
        board = getattr(request, "board", None)
        if not board:
            return None
        quant = getattr(request, "quantization", None)
        try:
            caps = self.capabilities(request.target)
        except Exception:  # noqa: BLE001 - a target without capabilities: the probe alone
            caps = None
        try:
            _pid, probe = self._board_probe(getattr(request, "probe", None), board, caps, request.target)
        except Exception:  # noqa: BLE001 - a probe start_build refuses is refused there; no RAM from it here
            probe = None
        ram, source = board_memory(probe, caps, board)
        try:
            shape = self.model_shape(request.model, getattr(request, "revision", None), model_path=model_path,
                                     facts=facts, look_up_hub=look_up_hub)
        except Exception:  # noqa: BLE001 - a model that cannot be read: unknown, said as such
            shape = None
        return me.estimate(shape, quant, board=board, ram_mib=ram, ram_source=source,
                           ctx=getattr(request, "max_context_length", None),
                           imatrix=bool(getattr(request, "use_imatrix", True)),
                           tensor_types=list(getattr(request, "tensor_types", None) or ()))

    def memory_for(self, model: str, target: str, board: Optional[str], *, revision: Optional[str] = None,
                   look_up_hub: bool = True) -> Optional[Callable[[str], Any]]:
        """The memory estimate of `model` on `board` per quantization (memory_estimate.estimate, as memory_estimate()
        computes it for a request), for Ditto as the pilot: the model's shape is read once and the board's memory
        once, then each quantization is only arithmetic. None without a board. Never raises for missing facts: an
        estimate is then "unknown" with its reason."""
        from orchestrator.Core import memory_estimate as me
        from orchestrator.Core.board_profiles import board_memory
        if not board:
            return None
        try:
            caps = self.capabilities(target)
        except Exception:  # noqa: BLE001 - a target without capabilities: the probe alone
            caps = None
        try:
            _pid, probe = self._board_probe(None, board, caps, target)
        except Exception:  # noqa: BLE001 - no probe: the board model's most memory
            probe = None
        ram, source = board_memory(probe, caps, board)
        try:
            shape = self.model_shape(model, revision, look_up_hub=look_up_hub)
        except Exception:  # noqa: BLE001 - a model that cannot be read: unknown, said as such
            shape = None
        return lambda quantization: me.estimate(shape, quantization, board=board, ram_mib=ram, ram_source=source)

    def hub_search(self, query: str, limit: int) -> List[Dict[str, Any]]:
        """Models on the Hub matching `query`, most downloaded first (hf_hub.HubClient.search: public, never with the
        token, only models that download without accepting conditions)."""
        from orchestrator.Core.hf_hub import HubClient
        return HubClient(self.framework, api_factory=getattr(self.framework, "hf_api_factory", None)).search(
            query, limit, "free")

    def family_alternatives(self, model: str, target: str, board: Optional[str], quantizations: List[str],
                            *, limit: int = 3) -> List[Dict[str, Any]]:
        """Smaller models of the same family that fit the board (Ditto as the pilot, when the chosen model fits at no
        offered type): the same publisher and the same name around a smaller size ("Qwen/Qwen3.5-9B-Instruct" ->
        "Qwen/Qwen3.5-4B-Instruct"), found with the Hub's search, each checked with its own config.json and the same
        memory estimate, and only those for which one of `quantizations` fits, with that type (the one that needs most
        and still fits), its need and the board's memory; largest first, at most `limit`. [] without a board, in
        offline mode, for a local model, or when the Hub cannot be asked: Ditto then only warns."""
        from orchestrator.utils.locality import offline_mode
        family = model_family(model)
        if not board or family is None or offline_mode(getattr(self.framework, "config", None)):
            return []
        owner, before, size, after = family
        try:
            found = self.hub_search(f"{owner}/{before}", 50)
        except Exception:  # noqa: BLE001 - no search: no alternatives, the warning stays
            return []
        candidates = []
        for hit in found:
            other = model_family(str(hit.get("id") or ""))
            if other is None or other[:2] != (owner, before) or other[3] != after or not 0 < other[2] < size:
                continue
            candidates.append((other[2], str(hit["id"])))
        alternatives: List[Dict[str, Any]] = []
        for _size, repo in sorted(set(candidates), reverse=True):
            memory = self.memory_for(repo, target, board)
            fitting = []
            for quant in quantizations:
                est = memory(quant) if memory else None
                if est is not None and est.state in ("fits", "tight") and est.need_mib is not None:
                    fitting.append((est.need_mib, quant, est))
            if fitting:
                need, quant, est = max(fitting, key=lambda f: f[0])
                alternatives.append({"model": repo, "quantization": quant, "need_mib": need, "ram_mib": est.ram_mib,
                                     "state": est.state})
            if len(alternatives) >= limit:
                break
        return alternatives

    def host_for(self, model: str, target: str, board: Optional[str], *, use_gpu: bool = False,
                 use_imatrix: bool = False, revision: Optional[str] = None,
                 look_up_hub: bool = True) -> Callable[..., Any]:
        """This computer's check before a build (resource_check: disk, memory of the conversion, with the graphics
        memory when the build uses the GPU) per format and quantization, for Ditto as the pilot: the model's facts are
        read from the Hub once (none in offline mode, for a local model, or when the Hub cannot be asked: then the
        local copy decides, as resource_check does), then each call only checks. `use_gpu` and `use_imatrix` are the
        form's; a call may ask without the importance matrix (`imatrix=False`). A call returns None when the request
        is refused or the check cannot be made; it never raises."""
        from orchestrator.utils.locality import offline_mode
        facts = None
        if look_up_hub and HF_REPO_ID.match(str(model or "")) and not offline_mode(
                getattr(self.framework, "config", None)):
            try:
                facts = self.hub_facts(model, revision)
            except Exception:  # noqa: BLE001 - the Hub not reachable: the local copy decides
                facts = None

        def check(fmt: str, quantization: Optional[str], imatrix: Optional[bool] = None) -> Any:
            try:
                request = self.validate(self.request_in(
                    model=model, target=target, format=fmt, board=board, quantization=quantization or None,
                    revision=revision, use_gpu=bool(use_gpu),
                    use_imatrix=bool(use_imatrix if imatrix is None else imatrix)), local_paths=True)
                return self.resource_check(request, look_up_hub=facts is not None, facts=facts)
            except Exception:  # noqa: BLE001 - a check that cannot be made decides nothing
                return None
        return check

    def resource_check(self, request: BuildRequestIn, *, look_up_hub: bool = True, facts: Any = None):
        """The check of this computer's disk and memory before a validated build (Core/build_resources.py): the disk
        rule's needs of this build (a GGUF input and a kept F16 intermediate change them) against the free space and
        what other calls reserved, and the conversion's memory against this computer's RAM. A warning for the
        person's own builds (they decide), the same numbers as an AI's question; never raises for missing facts."""
        from orchestrator.Core import build_large, build_resources, f16_cache
        from orchestrator.Core.build_plan import _best_vram, _cached_bytes, _size_of, folder
        from orchestrator.utils.locality import offline_mode
        model = str(request.model or "")
        path = Path(model).expanduser()
        size = cached = 0
        parameters, commit, gguf = None, request.revision, None
        if path.is_absolute() or path.exists() or not HF_REPO_ID.match(model):
            if path.exists():
                size = cached = _size_of(path.resolve())
                if path.is_file() and path.suffix.lower() == ".gguf" and str(request.format).lower() == "gguf":
                    gguf = build_resources.gguf_input(path, request.quantization)
        elif offline_mode(getattr(self.framework, "config", None)) or not look_up_hub:
            try:
                copy = self.local_copy(model, request.revision)
            except Exception:  # noqa: BLE001 - no copy here: the size is unknown
                copy = None
            if copy is not None:
                size = cached = _size_of(Path(copy.path))
                commit = copy.commit or commit
        else:
            try:
                facts = facts or self.hub_facts(model, request.revision)
            except Exception:  # noqa: BLE001 - Hugging Face not reachable: the size is unknown
                facts = None
            if facts is not None:
                size, parameters = int(facts.download_bytes or 0), facts.parameters
                commit = facts.commit or commit
                cached = _cached_bytes(folder(self.framework, "cache_dir", "cache"), model, commit, facts)
        cache_dir = folder(self.framework, "cache_dir", "cache")
        kept = f16_cache.F16Cache(cache_dir)
        quant = str(request.quantization or "").upper()
        wants_f16 = str(request.format).lower() == "gguf" and gguf is None and bool(
            request.use_imatrix or (quant and quant not in build_large.CONVERT_TYPES))
        f16_cached = wants_f16 and HF_REPO_ID.match(model) is not None and \
            kept.entry(f16_cache.key(model, commit or "", build_large._pin())) is not None
        hw = self.host_hardware()
        # where the format quantizes (its capabilities): a format that quantizes on the GPU checks the graphics memory
        try:
            caps = self.capabilities(request.target)
        except Exception:  # noqa: BLE001 - a target without capabilities: on the CPU, as before
            caps = None
        cap = caps.formats.get(str(request.format)) if caps is not None else None
        quantize_on = getattr(cap, "quantize_on", "cpu") or "cpu"
        gpu_memory = getattr(cap, "gpu_memory", None)
        shape = None
        if quantize_on == "gpu" and gpu_memory == "layer":
            try:
                shape = self.model_shape(model, request.revision, facts=facts,
                                         look_up_hub=look_up_hub and facts is None)
            except Exception:  # noqa: BLE001 - the shape unknown: the GPU's need is unknown, said as such
                shape = None
        return build_resources.check(
            size=size, cached=cached, fmt=str(request.format), quantization=request.quantization,
            use_imatrix=bool(request.use_imatrix) and not request.imatrix_file,
            cache_dir=cache_dir, output_dir=folder(self.framework, "output_dir", "output"), parameters=parameters,
            hardware=hw, vram=_best_vram(hw) if hw is not None else None, use_gpu=bool(request.use_gpu), gguf=gguf,
            f16_cached=f16_cached, f16_kept_bytes=kept.total_bytes(), ledger=self.disk_ledger(),
            disk_usage=self.disk_usage, quantize_on=quantize_on, gpu_memory=gpu_memory, shape=shape)

    def largest_model(self, values: Dict[str, Any]):
        """The largest model this computer can make in a format of the module wizard, while no model is chosen
        (build_resources.largest_model): `values` is the format's values (its id, default quantization, quantize_on
        and gpu_memory), checked with this computer's hardware probe, its build cache and output folder and the disk
        ledger, as before a build. The probe is cached for a minute; its first run may take seconds (call it off the
        GUI thread)."""
        from orchestrator.Core import build_resources
        from orchestrator.Core.build_plan import _best_vram, folder, host_probe_error
        hw = self.host_hardware()
        found = build_resources.largest_model(
            fmt=str(values.get("id") or ""), quantization=values.get("default_quantization"),
            cache_dir=folder(self.framework, "cache_dir", "cache"),
            output_dir=folder(self.framework, "output_dir", "output"), hardware=hw,
            vram=_best_vram(hw) if hw is not None else None, quantize_on=str(values.get("quantize_on") or "cpu"),
            gpu_memory=values.get("gpu_memory"), ledger=self.disk_ledger(), disk_usage=self.disk_usage)
        if hw is None:
            found.problem = host_probe_error() or say("chk.no_host_probe")
        return found

    def probe_host_again(self):
        """This computer's probe run again on the person's yes (build_plan.probe_host_again; the module wizard's
        "Probe this computer..."). Off the GUI thread: it runs nvidia-smi and friends."""
        from orchestrator.Core.build_plan import probe_host_again
        return probe_host_again(self.framework)

    def _estimate_record(self, req: BuildRequestIn, inputs: Optional[LocalInputs]) -> Optional[Dict[str, Any]]:
        """The estimate a build records when its caller passed none: from the local model or the copy on this
        computer only (no look-up at the start); None when it cannot be made."""
        pin = getattr(inputs, "model", None)
        try:
            est = self.memory_estimate(req, model_path=Path(pin.path) if pin is not None else None,
                                       look_up_hub=False)
        except Exception:  # noqa: BLE001 - an estimate is never a reason not to start
            return None
        return est.as_dict() if est is not None and est.state != "unknown" else None

    def optimization_for(self, request: Any, optimization: Optional[str] = None) -> str:
        """The optimization level of a build: the one given, else the board profile's level for the request's
        target and board (the board the scripts fall back to when none is named), else balanced."""
        from orchestrator.Core.board_profiles import optimization_for
        if optimization:
            return optimization_for(None, optimization) if str(optimization).strip().lower() in \
                OPTIMIZATION_LEVEL_NAMES else str(optimization)
        board = getattr(request, "board", None)
        target = getattr(request, "target", None)
        if not board and target:
            try:
                caps = self._targets().get_capabilities(self.resolve_target(target))
                board = caps.normalize(str(getattr(request, "format", "") or ""), None, None)[1] if caps else None
            except Exception:  # noqa: BLE001
                board = None
        return optimization_for(self.board_profile(target, board))

    # --- identical builds (DESIGN round 8, N11) -------------------------------------------------------

    def request_options(self, req: BuildRequestIn, inputs: Optional[LocalInputs] = None, *,
                        revision: Optional[str] = None, optimization: Optional[str] = None,
                        model_task: str = "LLM") -> Dict[str, Any]:
        """The chosen options of a validated request (build_identity), as the build engine will record them: the
        model by its repo id and `revision` (the commit the build would fetch; None when not known yet), a local
        model by its weights files, the target with the sha256 of its folder, board, format, quantization,
        importance matrix, calibration data, optimization, context length, GPU use and task."""
        from orchestrator.Core import build_identity
        pin = getattr(inputs, "model", None)
        local = Path(pin.path) if pin is not None else (Path(req.model) if Path(req.model).is_absolute() else None)
        target_sha = None
        try:
            from orchestrator.Core.community_manager import installed_digest
            tm = self._targets()
            folder = tm.folder_of(req.target) if hasattr(tm, "folder_of") else None
            target_sha = installed_digest(Path(folder)) if folder is not None else None
        except Exception:  # noqa: BLE001 - a target that cannot be hashed is never the same as an earlier one
            target_sha = None
        imatrix = bool(req.use_imatrix and str(req.format).lower() == "gguf")
        if req.dataset_path:
            dataset = build_identity.file_sha256(req.dataset_path)
        elif imatrix:  # without a dataset of its own, a GGUF build uses the shipped calibration text
            dataset = build_identity.shipped_calibration_sha256(
                str(self._config_get("calibration_language", "mixed") or "mixed"))
        else:
            dataset = None
        return build_identity.build_options(
            model=None if local is not None else req.model,
            revision=None if local is not None else (revision or req.revision),
            weights=build_identity.local_weights(local) if local is not None else None,
            target=req.target, target_sha256=target_sha, board=req.board, fmt=req.format,
            quantization=req.quantization, imatrix=imatrix, dataset_sha256=dataset,
            optimization=self.optimization_for(req, optimization).lower(), max_context_length=req.max_context_length,
            use_gpu=req.use_gpu, model_task=model_task,
            hardware_sha256=build_identity.text_sha256(self.probe_text(req.probe)),
            tensor_types=list(req.tensor_types) if req.tensor_types else None, toolkit=req.toolkit,
            imatrix_sha256=(build_identity.file_sha256(req.imatrix_file)
                            if req.imatrix_file and Path(req.imatrix_file).is_file() else None))

    def earlier_builds(self, request: BuildRequestIn, *, revision: Optional[str] = None,
                       optimization: Optional[str] = None, local_paths: bool = False, model_task: str = "LLM"):
        """Finished builds whose recorded options are 100 % those of this request (build_identity.EarlierBuild,
        identical ones first). `revision`: the commit the build would fetch (looked up by check_build_request); without
        it a build with the same options is "commit_unchecked", never identical. Nothing is skipped here: the caller
        tells the person, who uses the earlier build or builds again."""
        from orchestrator.Core.build_identity import find_earlier
        req, inputs = self._validated(request, local_paths)
        options = self.request_options(req, inputs, revision=revision, optimization=optimization,
                                       model_task=model_task)
        return find_earlier(self._artifacts(), options)

    # --- actions ----------------------------------------------------------------------------

    def validate(self, request: BuildRequestIn, *, local_paths: bool = False) -> BuildRequestIn:
        """Checks a request against the target's capabilities and fills the default quantization. A local model
        or dataset must be a local-file reference inside the folders the AI may use, unless `local_paths` is set
        for a person's own caller (GUI, CLI, a script), which may name any path."""
        return self._validated(request, local_paths)[0]

    def _validated(self, request: BuildRequestIn, local_paths: bool,
                   check_here: bool = True) -> Tuple[BuildRequestIn, Optional[LocalInputs]]:
        """The checked request and its pinned local inputs. `check_here`: in offline mode a model named by its Hugging
        Face id must be on this computer (check_model_here); the build plan reports that as one of its problems."""
        target = self.resolve_target(request.target)
        caps = self._targets().get_capabilities(target) if local_paths else self.capabilities(target)
        if caps is not None:
            # Canonical spellings, the board the scripts use when none is given, the board's default type.
            fmt, board, quant = caps.normalize(request.format, request.board, request.quantization, request.toolkit)
        else:
            # A person's own target without a capabilities block (a module the wizard wrote): built unchecked, as the
            # CLI and the Builder tab always did; the board lower-cased as the module scripts read it.
            fmt, quant = str(request.format).strip().lower(), request.quantization
            board = (request.board or "").strip().lower() or None
            if fmt == ModelFormat.HUGGINGFACE.value or fmt not in {f.value for f in ModelFormat}:
                raise BuildServiceError(say("svc.format_unknown",
                                            format=request.format), code="invalid_value", field="format",
                                        next="Use one of: " + ", ".join(f.value for f in ModelFormat
                                                                        if f is not ModelFormat.HUGGINGFACE) + ".")
        # Left out (None): the person's defaults (build_defaults); "" for the dataset: none of the caller's own.
        dataset_left_out = request.dataset_path is None
        use_imatrix = self._imatrix_of(request.use_imatrix, fmt, quant, caps)
        inputs = None
        if not local_paths:
            request, inputs = self._confined(request)
        dataset = None
        if request.dataset_path:
            path = Path(request.dataset_path).expanduser()
            if not path.is_file():  # an AI caller's dataset by its label, never its real path
                shown = getattr(getattr(inputs, "dataset", None), "ref", None) or request.dataset_path
                raise BuildServiceError(say("svc.dataset.missing", name=shown),
                                        code="invalid_value",
                                        next="Name an existing dataset file as <label>:<relative path>.",
                                        field="dataset_path")
            dataset = str(path.resolve())
        elif dataset_left_out:
            dataset = self._default_dataset(fmt, use_imatrix)
        probe_id, profile = self._board_probe(request.probe, board, caps, target)
        from orchestrator.Core.build_formats import build_host_arch, format_refusal
        refusal = format_refusal(fmt, profile=profile, board=board, host_arch=build_host_arch())
        problems = caps.check_request(fmt, board, quant, dataset=bool(dataset), imatrix=use_imatrix,
                                      toolkit=request.toolkit) if caps is not None else []
        if problems:
            # The target's own refusal first, as before; the probe's or the build computer's reason after it
            problems = list(problems) + ([refusal] if refusal else [])
            error = BuildServiceError(joined(problems), code="not_supported",
                                      next=f"Call get_target_capabilities for {target}, then choose a supported "
                                           "combination.")
            error.problems = list(problems)  # one by one, as the CLI and the Builder tab show them
            raise error
        if refusal:
            error = BuildServiceError(refusal, code="not_supported", field="format",
                                      next="Build the gguf format for this board (it runs on its CPU).")
            error.problems = [refusal]
            raise error
        # the toolkit line as the target writes it, its default one when none is named, None without a choice
        line = self._toolkit_line(caps.formats.get(fmt) if caps is not None else None, fmt, request.toolkit)
        pinned = inputs.model if inputs is not None else None
        if local_paths or pinned is not None:
            model = self._check_model_source(request.model, pinned.ref if pinned is not None and not local_paths
                                             else None)
        else:
            model = request.model  # a Hugging Face repo id: never looked up on disk for an AI caller
        if request.revision and Path(model).is_absolute():
            raise BuildServiceError(say("svc.revision"),
                                    code="invalid_value", next="Leave out the revision for a local model.",
                                    field="revision")
        self._refuse_what_the_engine_cannot(request)
        if check_here and getattr(inputs, "model", None) is None and HF_REPO_ID.match(model) \
                and not Path(model).is_absolute():
            self.check_model_here(model, request.revision, for_ai=not local_paths)
        # the large models (DESIGN, the row "Large models"): a GGUF input's own type, per-tensor types, a given matrix
        large = self._large_model_checks(request, fmt, quant, model, use_imatrix, caps, board, dataset,
                                         quantization_given=request.quantization is not None)
        return request.model_copy(update={"target": target, "format": fmt, "board": board, "quantization": quant,
                                          # "" when there is none: a checked request checked again (the CLI's,
                                          # start_build's) never takes a default it was not given
                                          "use_imatrix": use_imatrix, "dataset_path": dataset or "", "model": model,
                                          "probe": probe_id, "toolkit": line, **large}), inputs

    def _large_model_checks(self, request: BuildRequestIn, fmt: str, quant: Optional[str], model: str,
                            use_imatrix: bool, caps: Optional[TargetCapabilities], board: Optional[str],
                            dataset: Optional[str], *, quantization_given: bool) -> Dict[str, Any]:
        """The request's large-model options checked (DESIGN, the row "Large models"): a GGUF input without a type
        takes its own (a passthrough, without an importance matrix); per-tensor types need GGUF and a type
        llama-quantize makes (Core/tensor_types.py); a given importance matrix needs GGUF, is a file of the right
        format or a Hugging Face file (online only), and turns the importance matrix on. Returns the request's
        updated fields."""
        from orchestrator.Core import build_large, imatrix_source, tensor_types
        from orchestrator.Core.build_resources import gguf_input
        out: Dict[str, Any] = {}
        is_gguf = str(fmt or "").lower() == "gguf"
        source = Path(str(model or ""))
        if is_gguf and source.suffix.lower() == ".gguf" and source.is_file():
            plan = gguf_input(source, quant if quantization_given else None)
            if not quantization_given and plan.file_type:
                problems = caps.check_request(fmt, board, plan.file_type, dataset=bool(dataset),
                                              imatrix=False) if caps is not None else []
                if not problems:
                    out["quantization"] = plan.file_type
            if (out.get("quantization") or quant or "").upper() == (plan.file_type or "-"):
                out["use_imatrix"] = False   # a passthrough quantizes nothing
        entries = []
        if request.tensor_types:
            try:
                entries = tensor_types.normalize(request.tensor_types)
            except tensor_types.TensorTypeError as e:
                raise BuildServiceError(said_of(e), code="invalid_value", field="tensor_types",
                                        next="Write each entry as PATTERN=TYPE, e.g. ffn_down=q6_k.") from None
            final = str(out.get("quantization") or quant or "").upper()
            if not is_gguf or not final or final in build_large.CONVERT_TYPES:
                raise BuildServiceError(say("svc.tensor.gguf"), code="not_supported",
                                        field="tensor_types",
                                        next="Choose a quantized GGUF type, or leave the per-tensor types out.")
        out["tensor_types"] = entries or None
        matrix = str(request.imatrix_file or "").strip()
        if matrix:
            if not is_gguf:
                raise BuildServiceError(say("svc.matrix.gguf"),
                                        code="not_supported", field="imatrix_file",
                                        next="Leave the importance matrix out for this format.")
            try:
                if imatrix_source.is_hub_reference(matrix):
                    imatrix_source.parse_hub(matrix)
                    from orchestrator.utils.locality import offline_mode
                    if offline_mode(getattr(self.framework, "config", None)):
                        raise imatrix_source.ImatrixError(
                            say("svc.matrix.offline"))
                else:
                    imatrix_source.check_file(Path(matrix).expanduser())
                    matrix = str(Path(matrix).expanduser().resolve())
            except imatrix_source.ImatrixError as e:
                raise BuildServiceError(said_of(e), code="invalid_value", field="imatrix_file",
                                        next="Name an importance matrix file (GGUF or .dat) made for this model, or "
                                             "leave it out to compute one.") from None
            if out.get("use_imatrix") is False:
                raise BuildServiceError(say("svc.matrix.passed"), code="invalid_value", field="imatrix_file",
                                        next="Leave the importance matrix out, or choose another type.")
            out["use_imatrix"] = True
        out["imatrix_file"] = matrix or None
        return out

    def large_model_options(self, req: BuildRequestIn,
                            tuned: Optional[Dict[str, Any]] = None) -> Optional[Dict[str, Any]]:
        """BuildRequest.large_model of a validated request: the per-tensor types (measured when a tuning run measured
        exactly these: `tuned`), the given importance matrix, a GGUF input's plan; None when the build has none."""
        from orchestrator.Core.build_resources import gguf_input
        out: Dict[str, Any] = {}
        if req.tensor_types:
            out["tensor_types"] = list(req.tensor_types)
            measured = list((tuned or {}).get("tensor_types") or [])
            out["tensor_types_measured"] = bool(measured) and measured == list(req.tensor_types)
        if req.imatrix_file:
            out["imatrix_file"] = req.imatrix_file
        source = Path(str(req.model or ""))
        if str(req.format).lower() == "gguf" and source.suffix.lower() == ".gguf" and source.is_file():
            out["gguf_input"] = gguf_input(source, req.quantization).as_dict()
        return out or None

    # --- the defaults of the importance matrix and the calibration text (Core/build_defaults.py) ----------------

    def _imatrix_of(self, chosen: Optional[bool], fmt: str, quant: Optional[str],
                    caps: Optional[TargetCapabilities]) -> bool:
        """The caller's choice, else the default for this format and type (build_defaults.default_imatrix)."""
        if chosen is not None:
            return bool(chosen)
        from orchestrator.Core.build_defaults import default_imatrix
        from orchestrator.Core.orchestrator import LLAMA_CPP_NEEDS_IMATRIX
        formats = getattr(caps, "formats", None) if caps is not None else None
        cap = formats.get(fmt) if isinstance(formats, dict) else None
        return default_imatrix(getattr(self.framework, "config", None), fmt, quant,
                               format_uses_imatrix=cap.imatrix if cap is not None else caps is None,
                               needs=cap.needs_imatrix if cap is not None else LLAMA_CPP_NEEDS_IMATRIX)

    def default_dataset_file(self) -> Optional[Path]:
        """The person's default calibration file (setting default_calibration_dataset; a name inside datasets_dir),
        None when the setting is empty (the shipped text)."""
        from orchestrator.Core.build_defaults import default_dataset_path
        from orchestrator.Core.disk_plan import folder
        return default_dataset_path(getattr(self.framework, "config", None),
                                    folder(self.framework, "datasets_dir", "datasets"))

    def _default_dataset(self, fmt: str, use_imatrix: bool) -> Optional[str]:
        """The default file for a request that names no dataset, where its format reads a text file (GGUF with an
        importance matrix, RKLLM); a missing file refuses the build, naming the setting and only the file's name."""
        from orchestrator.Core.build_defaults import SETTING_DATASET, takes_default_dataset
        if not takes_default_dataset(fmt, use_imatrix):
            return None
        path = self.default_dataset_file()
        if path is None:
            return None
        if not path.is_file():
            raise BuildServiceError(say("svc.dataset.default", name=last_part(str(path)),
                                        setting=SETTING_DATASET), code="invalid_value", field="dataset_path",
                                    next=f"Name a dataset for this build, or ask the person to correct the "
                                         f"setting {SETTING_DATASET} (empty: the shipped calibration text).")
        return str(path.resolve())

    def probes(self):
        """The hardware probes of this user (runtime.probe_service.HardwareProbes over the profile store)."""
        from orchestrator.runtime.probe_service import HardwareProbes
        return HardwareProbes.for_framework(self.framework)

    def _board_probe(self, probe_id: Optional[str], board: Optional[str],
                     caps: Optional[TargetCapabilities], target: Optional[str] = None) -> Tuple[Optional[str], Any]:
        """(probe id, profile) of the board the build is for (DESIGN round 23 item 5): the probe the request names,
        else the newest stored probe of a board of this SoC (HardwareProbes.for_board); (None, None) when there is
        none. A named probe of another board is refused (another board of the target, a board of another SoC, or a
        system whose architecture is not the target's architecture_family): its CPU flags and its NPU are not this
        board's."""
        from orchestrator.runtime.probe_service import ProbeError
        probes = self.probes()
        if not probe_id:
            found = probes.for_board(board, caps.variants_of(board) if caps is not None and board else ())
            if found is None:
                return None, None
            probe_id = found.probe_id
        try:
            profile = probes.get(probe_id)
        except ProbeError as e:
            raise BuildServiceError(said_of(e), code=e.code, next=e.next, field="probe") from None
        soc = str(profile.get("SOC_MODEL") or "").lower()
        known = caps.canonical_board(soc) if caps is not None and soc else None
        if known and board and known.casefold() != str(board).casefold():
            raise BuildServiceError(say("svc.probe.other_board", probe=probe_id, soc=soc, board=board),
                                    code="invalid_value", field="probe",
                                    next=f"Build for {known}, or name the probe of the {board} board.")
        # A probe of a board that is not one of the target's (an RK3399 for an RK3588 build), or of a system of another
        # architecture (this PC for an aarch64 board): the config stage would plan the package for that machine.
        from orchestrator.runtime.probe_service import arch_fits, soc_fits
        if board and not known and not soc_fits(soc, board):
            raise BuildServiceError(say("svc.probe.other_board", probe=probe_id, soc=soc, board=board),
                                    code="invalid_value", field="probe",
                                    next=f"Name the probe of the {board} board, or build without a probe.")
        family = self._architecture_family(target)
        if not arch_fits(profile.arch, family):
            raise BuildServiceError(say("svc.probe.other_arch", probe=probe_id, arch=profile.arch, target=target,
                                        family=family), code="invalid_value", field="probe",
                                    next=f"Name the probe of the {board or target} board, or build without a probe.")
        return probe_id, profile

    def _architecture_family(self, target: Optional[str]) -> Optional[str]:
        """The architecture_family of a target's target.yml (metadata), None when it names none."""
        try:
            data = self._targets().get_target(target) if target else None
        except Exception:  # noqa: BLE001 - a registry without it: not checked
            return None
        meta = data.get("metadata") if isinstance(data, dict) else None
        family = meta.get("architecture_family") if isinstance(meta, dict) else None
        return str(family) if family else None

    def probe_text(self, probe_id: Optional[str]) -> Optional[str]:
        """The stored probe as the build uses it (a schema-2 file), None without one."""
        return self.probes().text(probe_id) if probe_id else None

    def _refuse_what_the_engine_cannot(self, request: BuildRequestIn) -> None:
        """Before anything is queued, a build the container engine cannot run as asked (DESIGN round 26 Q1): a GPU
        build that passes an NVIDIA GPU (nvidia-smi) into the container needs Docker's GPU request, which Podman's
        Docker-compatible interface drops without a word; the build would run on the CPU instead."""
        if not request.use_gpu or not shutil.which("nvidia-smi"):
            return
        from orchestrator.utils.docker_engine import engine_name, podman_refusal
        get = getattr(self.framework, "get_component", None)
        refusal = podman_refusal("gpu", engine_name(get("docker_client") if callable(get) else None))
        if refusal:
            raise BuildServiceError(refusal, code="not_supported", field="use_gpu",
                                    next="Build without the GPU option, or switch to Docker CE as described.")

    def model_folders(self) -> Tuple[Path, Path]:
        """(cache folder, models folder) as the build engine reads them."""
        from orchestrator.Core.build_plan import folder
        return folder(self.framework, "cache_dir", "cache"), folder(self.framework, "models_dir", "models")

    def local_copy(self, repo: str, revision: Optional[str] = None):
        """The complete copy of Hugging Face model `repo` on this computer (local_models.local_copy), or None."""
        from orchestrator.Core.local_models import local_copy
        cache, models = self.model_folders()
        return local_copy(cache, models, repo, revision)

    def models_here(self, for_ai: bool = False):
        """The models already on this computer (local_models.models_here): what an offline build can use."""
        from orchestrator.Core.local_models import models_here
        return models_here(self.framework, for_ai=for_ai)

    def check_model_here(self, repo: str, revision: Optional[str] = None, *, for_ai: bool = False) -> None:
        """In offline mode (the framework's one offline check) a model named by its Hugging Face id must have a copy
        on this computer, else ModelNotHere with the models already here: nothing is ever downloaded then
        (DESIGN round 25 Q1). Nothing happens online."""
        from orchestrator.utils.locality import offline_mode
        if not offline_mode(getattr(self.framework, "config", None)):
            return
        if self.local_copy(repo, revision) is None:
            raise ModelNotHere(repo, self.models_here(for_ai=for_ai), for_ai)

    @staticmethod
    def request_in(**values: Any) -> BuildRequestIn:
        """The build request of a person's own window (the CLI's options, the Builder tab's form) from its values;
        BuildServiceError (invalid_value, the first field) in plain words when a value breaks the request's limits,
        e.g. no model at all."""
        from pydantic import ValidationError
        try:
            return BuildRequestIn(**values)
        except ValidationError as e:
            errors = e.errors()
            field = str(errors[0]["loc"][0]) if errors and errors[0].get("loc") else ""
            text = joined([say("module.at", where=".".join(str(p) for p in err.get("loc", ())) or "request",
                               why=checked(err)) for err in errors], by="semicolon")
            raise BuildServiceError(say("svc.request.invalid", why=text), code="invalid_value", field=field,
                                    next="Correct that value and start the build again.") from None

    @staticmethod
    def _priority(priority: Any) -> PriorityLevel:
        if isinstance(priority, PriorityLevel):
            return priority
        try:
            return PriorityLevel[str(priority or "normal").strip().upper()]
        except KeyError:
            raise BuildServiceError(say("svc.priority", priority=priority), code="invalid_value", field="priority",
                                    next="Use one of: low, normal, high, urgent, critical.") from None

    def take_preload(self, target: str, archive: str, *, local_paths: bool = False, sha256: str = "") -> Any:
        """Takes in the build's preload `archive` for `target` (Core/build_preload.take_in) before a build. An AI
        caller names it only as a local file reference (<label>:<relative path> or its file id), never a path, and
        only an archive made from a recipe llmcf wrote here for the person is taken (else needs_person)."""
        from orchestrator.Core.build_preload import PreloadProblem, take_in
        path = archive
        if not local_paths:
            try:
                pin = LocalFiles.for_framework(self.framework).resolve(archive) \
                    if looks_like_reference(archive) else None
            except LocalFileError as e:
                raise BuildServiceError(said_of(e), code="invalid_value", field="preload",
                                        next=getattr(e, "next_step", "") or "") from None
            if pin is None or pin.is_dir:
                raise BuildServiceError("The preload is named as a local file reference (<label>:<relative path> "
                                        "or its file id), never a path.", code="invalid_value", field="preload",
                                        next="Ask the person where the archive is; they may take it in themselves.")
            path = pin.path
        try:
            return take_in(self.framework, target, Path(path), actor="cli" if local_paths else "ai", sha256=sha256)
        except PreloadProblem as e:
            raise BuildServiceError(said_of(e), code=e.code, next=e.next, field="preload") from None

    def start_build(self, request: BuildRequestIn, *, local_paths: bool = False, owner: str = "",
                    optimization: Optional[str] = None, disk_reservation: str = "",
                    dataset_sha256: Optional[str] = None, priority: Any = "normal",
                    output_dir: Optional[str] = None, parallel_builds: bool = False,
                    description: str = "Build service request", flag_decision: Optional[str] = None,
                    remember_flags: bool = False, flag_channel: str = "", ignore_preflight: bool = False,
                    preflight_accepted: Optional[List[str]] = None,
                    recipe: Optional[Dict[str, Any]] = None,
                    memory_estimate: Optional[Dict[str, Any]] = None,
                    tuned: Optional[Dict[str, Any]] = None) -> BuildHandle:
        """Validates and queues a build: the one build-submission path of the CLI, the GUI and AI callers. `owner` is
        the tool caller that starts it (ToolContext.owner; empty for the person's own CLI and GUI, whose builds the
        queue limit for tool callers never refuses); `disk_reservation` the reservation an AI caller's accepted build
        took (released when the request ends); `dataset_sha256` the sha256 the calibration dataset must have (a
        recipe's pin), checked by the build engine on the copy it uses. Only the person's own callers (`local_paths`)
        set `output_dir`, the folder the finished build is saved to (default: the output folder), and a `priority`
        other than normal (a PriorityLevel or its name); `parallel_builds` and `description` as their windows set
        them. `optimization`: the level; without one the board profile's (optimization_for), else balanced.
        `flag_decision` ("allow" or "standard", the person's own callers only) answers the question about a module's
        CMake options outside the allowlist (flag_question); `remember_flags` keeps it for this module version and flag
        set, recorded with `flag_channel` (framework-cli or framework-gui). The pre-flight check runs after the
        request's checks (_preflight_gate): a stop refuses the build with PreflightStopped unless the person overrides it
        (`ignore_preflight`, their own callers only) or, for an AI caller, the person accepted exactly these stops in
        the start question (`preflight_accepted`). `recipe`: start_recipe's recipe record (recipe_record), which the
        build engine compares the result with; a warning names a target whose files are not the recipe's.
        `memory_estimate`: the estimate the caller showed before the build (MemoryEstimate.as_dict); without one it is
        made here from what is on this computer (no look-up). It is recorded with the build, never a refusal.
        `tuned`: the tuning run this build's type comes from (build_tuned), recorded in build_info.json."""
        try:
            level = OptimizationLevel(str(optimization).lower()) if optimization else None
        except ValueError:
            raise BuildServiceError(say("svc.level", level=optimization), code="invalid_value",
                                    next="Use one of: fast, balanced, size, speed, aggressive.",
                                    field="optimization") from None
        chosen_priority = self._priority(priority)
        if not local_paths and (output_dir is not None or chosen_priority is not PriorityLevel.NORMAL):
            raise BuildServiceError("Only the person's own windows choose the priority and the folder a build is "
                                    "saved to.", code="not_supported",
                                    next="Leave them out; the build goes to the output folder.",
                                    field="output_dir" if output_dir is not None else "priority")
        req, inputs = self._validated(request, local_paths)
        notes = self._preflight_gate(req.target, req.format, req.board, req.probe, req.use_gpu,
                                     local_paths=local_paths, ignore=ignore_preflight, accepted=preflight_accepted,
                                     quantization=req.quantization, toolkit=req.toolkit)
        if level is None:
            level = OptimizationLevel(self.optimization_for(req))
        flags = self._flag_decision(request, local_paths, flag_decision, remember_flags, flag_channel)
        if memory_estimate is None:
            memory_estimate = self._estimate_record(req, inputs)
        build_request = BuildRequest(
            request_id="",
            workflow_type=WorkflowType.SIMPLE_CONVERSION,
            priority=chosen_priority,
            models=[req.model],
            model_revision=req.revision,
            targets=[req.target],
            target_formats=[ModelFormat(req.format)],
            optimization_level=level,
            quantization_options=[req.quantization] if req.quantization else [],
            parallel_builds=bool(parallel_builds),
            output_base_dir=str(output_dir) if output_dir is not None else str(self._output_dir()),
            description=description,
            use_gpu=req.use_gpu,
            use_imatrix=bool(req.use_imatrix),
            dataset_path=req.dataset_path or None,
            dataset_sha256=dataset_sha256 if req.dataset_path else None,
            target_board=req.board,
            hardware_probe=req.probe,
            max_context_length=req.max_context_length,
            toolkit=self.toolkit_of(req.target, req.format, req.toolkit, local_paths=local_paths),
            local_inputs=inputs,
            owner=owner,
            disk_reservation=disk_reservation,
            flag_decision=flags,
            preflight_notes=notes,
            recipe=dict(recipe) if recipe else None,
            memory_estimate=dict(memory_estimate) if isinstance(memory_estimate, dict) else None,
            tuned=dict(tuned) if tuned else None,
            large_model=self.large_model_options(req, tuned),
        )
        if disk_reservation:
            self._orchestrator.disk_ledger = self.disk_ledger()
        handle = self._submit(build_request)
        self.logger.info(f"Build request {handle.request_id} submitted ({req.model} -> {req.target}/{req.format}/"
                         f"{req.quantization})")
        return handle

    # --- Auto-Tuning (Core/tuning.py): a tuning run is one build of this service ------------------------------------

    @staticmethod
    def _host_ram_mib() -> Optional[float]:
        try:
            import psutil
            return psutil.virtual_memory().total / (1024 * 1024)
        except Exception:  # noqa: BLE001 - an unknown memory: the F16 reference
            return None

    def plan_tuning(self, request: BuildRequestIn, *, types: Optional[List[str]] = None, imatrix: str = "auto",
                    recipes: Optional[List[str]] = None,
                    chunks: int = 0, ctx: int = 0, local_paths: bool = False, look_up_hub: bool = True):
        """(TuningPlan, the checked request) of a tuning run: the request checked like a build's (gguf; target,
        board and probe resolved), the candidates (tuning.plan_candidates: the board profile's types that fit by the
        memory estimate, plus `types`, the person's own, whatever their estimate), the reference (F16, or Q8_0 when
        the F16 does not fit into this computer's memory) and the disk the run needs. TuningError or BuildServiceError
        when it cannot be planned; nothing is started."""
        from orchestrator.Core import memory_estimate as me
        from orchestrator.Core import tuning
        from orchestrator.Core.board_profiles import board_memory
        from orchestrator.utils.evaluation_text import build_evaluation_text
        chunks, ctx = int(chunks or tuning.CHUNKS_DEFAULT), int(ctx or tuning.CTX_DEFAULT)
        tuning.check_limits(chunks, ctx)
        if str(request.format or "gguf").strip().lower() != "gguf":
            raise tuning.TuningError(say("tune.gguf_only"))
        build_evaluation_text()   # the shipped text is whole, or the run is refused before anything is fetched
        base = request.model_copy(update={"format": "gguf", "quantization": None, "use_imatrix": None})
        req, inputs = self._validated(base, local_paths)
        caps = self._targets().get_capabilities(req.target) if local_paths else self.capabilities(req.target)
        cap = (getattr(caps, "formats", None) or {}).get("gguf") if caps is not None else None
        offered = list((cap.board_quantizations.get(req.board) if cap is not None and req.board else None)
                       or (cap.quantizations if cap is not None else tuning.DEFAULT_TYPES))
        profile = self.board_profile(req.target, req.board) if req.board else None
        recommended = list(getattr(profile, "recommended_quantization", None) or [])
        pin = getattr(inputs, "model", None)
        try:
            shape = self.model_shape(req.model, req.revision, model_path=Path(pin.path) if pin is not None else None,
                                     look_up_hub=look_up_hub)
        except Exception:  # noqa: BLE001 - an unknown shape: unknown estimates, said as such
            shape = None
        try:
            _pid, probe = self._board_probe(req.probe, req.board, caps, req.target)
        except Exception:  # noqa: BLE001 - no probe: the board's most memory
            probe = None
        ram, source = board_memory(probe, caps, req.board)

        def estimate_for(quant: str, with_matrix: bool):
            if not req.board:
                return None
            return me.estimate(shape, quant, board=req.board, ram_mib=ram, ram_source=source,
                               ctx=req.max_context_length, imatrix=with_matrix)

        candidates, notes = tuning.plan_candidates(
            recipes=[tuning.parse_recipe(r) for r in recipes or []],
            offered=offered, recommended=recommended, yours=list(types or []), estimate_for=estimate_for,
            reads_imatrix=lambda q: self._imatrix_of(None, "gguf", q, caps), imatrix=imatrix)
        f16 = me.weights_bytes(shape, "F16")[0] if shape is not None else None
        reference, why = tuning.reference_type(f16, self._host_ram_mib())
        largest = max((int(c.estimate.get("weights_bytes") or 0) for c in candidates), default=0)
        disk = tuning.disk_need(f16_bytes=int(f16 or 0), reference=reference, vocab=getattr(shape, "vocab", None),
                                chunks=chunks, ctx=ctx, largest_candidate=largest or int((f16 or 0) * 0.6))
        if f16 is None:
            notes.append(say("tune.size_unknown"))
        plan = tuning.TuningPlan(candidates=candidates, reference=reference, reference_reason=why, chunks=chunks,
                                 ctx=ctx, imatrix=imatrix, disk_bytes=disk, vocab=getattr(shape, "vocab", None),
                                 notes=notes, model=req.model if pin is None else str(pin.ref), board=req.board or "",
                                 target=req.target)
        if plan.uses_imatrix:   # the calibration text of the importance matrix, as a build resolves it
            req = self._validated(base.model_copy(update={"use_imatrix": True}), local_paths)[0]
        else:
            req = req.model_copy(update={"use_imatrix": False, "dataset_path": ""})
        return plan, req

    def tuning_disk_needs(self, plan) -> list:
        """What a tuning run lands where (disk_plan.DiskNeed): its work in the build cache."""
        from orchestrator.Core import disk_plan
        from orchestrator.Core.build_plan import folder
        return [disk_plan.DiskNeed("cache", folder(self.framework, "cache_dir", "cache"), int(plan.disk_bytes),
                                   f"tuning: F16, reference, logits and one candidate {disk_plan.gb(plan.disk_bytes)}")]

    def start_tuning(self, request: BuildRequestIn, *, types: Optional[List[str]] = None, imatrix: str = "auto",
                     chunks: int = 0, ctx: int = 0, local_paths: bool = False, owner: str = "",
                     plan: Any = None, priority: Any = "normal", ignore_preflight: bool = False,
                     preflight_accepted: Optional[List[str]] = None) -> BuildHandle:
        """Queues a tuning run: one build of this service (the queue, the disk reservation, Cancel, the build history
        and the continuation of an interrupted build are the build's) whose job is the tuning job. `plan`: the plan
        the person or the AI's question was shown (plan_tuning), else made now. The disk the run needs is checked by
        the disk rule and reserved under `owner` (released when the request ends)."""
        from orchestrator.Core import disk_plan
        if plan is None:
            plan, req = self.plan_tuning(request, types=types, imatrix=imatrix, chunks=chunks, ctx=ctx,
                                         local_paths=local_paths, look_up_hub=True)
        else:
            req = self._validated(request.model_copy(update={"format": "gguf", "quantization": None,
                                                             "use_imatrix": bool(plan.uses_imatrix)}),
                                  local_paths)[0]
        notes = self._preflight_gate(req.target, "gguf", req.board, req.probe, req.use_gpu, local_paths=local_paths,
                                     ignore=ignore_preflight, accepted=preflight_accepted)
        reservation = ""
        ledger = self.disk_ledger()
        needs = self.tuning_disk_needs(plan)
        if ledger is not None:
            reservation, _ = ledger.reserve(needs, owner or "person", f"tuning of {plan.model}",
                                            disk_usage=self.disk_usage)
        else:
            disk_plan.require(disk_plan.check_disk(needs, disk_usage=self.disk_usage), say("disk.for.tuning"))
        _req, inputs = self._validated(req, local_paths)
        build_request = BuildRequest(
            request_id="", workflow_type=WorkflowType.SIMPLE_CONVERSION, priority=self._priority(priority),
            models=[req.model], model_revision=req.revision, targets=[req.target],
            target_formats=[ModelFormat.GGUF], optimization_level=OptimizationLevel(self.optimization_for(req)),
            quantization_options=[], parallel_builds=False, output_base_dir=str(self._output_dir()),
            description=f"Auto-Tuning of {plan.model}", use_gpu=False, use_imatrix=bool(plan.uses_imatrix),
            dataset_path=req.dataset_path or None, target_board=req.board, hardware_probe=req.probe,
            max_context_length=req.max_context_length, local_inputs=inputs, owner=owner,
            disk_reservation=reservation, preflight_notes=notes, tuning=plan.as_dict())
        if reservation:
            self._orchestrator.disk_ledger = self.disk_ledger()
        try:
            handle = self._submit(build_request)
        except BaseException:
            if reservation and ledger is not None:
                ledger.release(reservation)
            raise
        self.logger.info(f"Tuning request {handle.request_id} submitted ({plan.model} -> {req.target}/{req.board}: "
                         f"{', '.join(c.label for c in plan.candidates)})")
        return handle

    def tuning_reports(self) -> List[Dict[str, Any]]:
        """The finished tuning runs, newest first: {id, label, report} with the measured board speeds merged in
        (tuning.with_speed over the board tests of their target's builds). A report that cannot be read is left out."""
        from orchestrator.Core import tuning
        out: List[Dict[str, Any]] = []
        for aid, label, info in self._artifacts():
            if info.get("kind") != tuning.KIND:
                continue
            try:
                report = tuning.load_report(Path(str(info.get("path"))) / tuning.REPORT_FILE)
            except (OSError, ValueError, TypeError):
                continue
            out.append({"id": aid, "label": label, "report": report})
        speeds: Dict[str, list] = {}
        for item in out:
            target = str(item["report"].get("target") or "")
            if target not in speeds:
                speeds[target] = self.measured_benchmarks(target) if target else []
            item["report"] = tuning.with_speed(item["report"], speeds[target])
        out.sort(key=lambda item: str(item["report"].get("created") or ""), reverse=True)
        return out

    def tuning_report(self, run: str) -> Dict[str, Any]:
        """One finished tuning run by its id (a_...), its label or "latest". BuildServiceError (unknown_id)."""
        reports = self.tuning_reports()
        if run in ("", "latest") and reports:
            return reports[0]
        found = next((r for r in reports if run in (r["id"], r["label"], r["label"].split(":", 1)[-1])), None)
        if found is None:
            raise BuildServiceError(say("svc.tuning_run", run=run), code="unknown_id",
                                    next="List the finished tuning runs (get_tuning_report without a run) and use one "
                                         "of their ids.")
        return found

    def build_tuned(self, run: str, label: Optional[str] = None, *, local_paths: bool = False, owner: str = "",
                    **kwargs: Any) -> BuildHandle:
        """Starts the normal build of a tuning run's recommended candidate (or `label`, any measured one): its type and
        importance-matrix choice, the run's model, target and board; the build records the run in build_info.json."""
        from orchestrator.Core import tuning
        found = self.tuning_report(run)
        report = found["report"]
        row = tuning.chosen_row(report, label)
        quant, with_matrix = str(row["quantization"]), bool(row.get("imatrix"))
        entries = list(row.get("tensor_types") or [])
        request = BuildRequestIn(model=str(report.get("model")), target=str(report.get("target")), format="gguf",
                                 board=report.get("board") or None, quantization=quant, use_imatrix=with_matrix,
                                 tensor_types=entries or None)
        tuned = {"run": found["id"], "label": row.get("label"), "kld": row.get("kld"), "top1": row.get("top1"),
                 "reference": (report.get("reference") or {}).get("type")}
        if entries:   # the per-tensor recipe this run measured: the build records it as measured
            tuned["tensor_types"] = entries
        return self.start_build(request, local_paths=local_paths, owner=owner,
                                description=f"Build tuned by {found['id']}", tuned=tuned, **kwargs)

    def _submit(self, build_request: BuildRequest) -> BuildHandle:
        """Queues a build request on the orchestrator: the one submission of start_build and continue_interrupted, so
        every request is followed, cancelled and reported the same way (CLI follow line, Builder progress, MCP status)."""
        try:
            request_id = self.framework.run_coroutine(self._orchestrator.submit_build_request(build_request),
                                                      timeout=SUBMIT_SECONDS)
        except BuildNotRecorded as e:
            raise BuildServiceError(said_of(e), code="failed",
                                    next="Run the system check: it says whether the store service runs.") from None
        except BuildQueueFull as e:
            raise BuildServiceError(said_of(e), code="limit_reached",
                                    next="Wait until a build finishes (get_build_status with wait_seconds) or cancel "
                                         "one of your builds, then call start_build again.") from None
        return BuildHandle(request_id=request_id, status=OrchestrationStatus.QUEUED.value)

    def continue_interrupted(self, configuration: Any, *, description: str = "",
                             ignore_preflight: bool = False) -> BuildHandle:
        """The person's "continue" of an interrupted build (Core/interrupted_build.py continue_build): its kept
        configuration as a new build request, on its own build id and work folder (the stage runner resumes every
        finished stage). Returns the request, which is followed, cancelled and reported exactly like a started build.
        Only the person's own channels reach this (interrupted_build.decide refuses an AI caller first). The pre-flight
        check runs again (a driver can change in between); `ignore_preflight` is the person's override of a stop."""
        fmt = getattr(configuration, "target_format", None)
        notes = self._preflight_gate(str(configuration.target_arch), str(getattr(fmt, "value", fmt)),
                                     getattr(configuration, "target_board", None),
                                     getattr(configuration, "hardware_probe", None),
                                     bool(getattr(configuration, "use_gpu", False)), local_paths=True,
                                     ignore=ignore_preflight, quantization=getattr(configuration, "quantization", None),
                                     toolkit=(getattr(configuration, "toolkit", None) or {}).get("line"))
        quantization = getattr(configuration, "quantization", None)
        branch = getattr(configuration, "model_branch", None)
        build_request = BuildRequest(
            request_id="",
            workflow_type=WorkflowType.SIMPLE_CONVERSION,
            priority=PriorityLevel.NORMAL,
            models=[configuration.model_source],
            model_revision=branch if branch and branch != "main" else None,
            targets=[configuration.target_arch],
            target_formats=[configuration.target_format],
            optimization_level=configuration.optimization_level,
            quantization_options=[quantization] if quantization else [],
            parallel_builds=False,
            output_base_dir=str(configuration.output_dir),
            description=description or f"Continued build {configuration.build_id}",
            use_gpu=bool(getattr(configuration, "use_gpu", False)),
            target_board=getattr(configuration, "target_board", None),
            hardware_probe=getattr(configuration, "hardware_probe", None),
            max_context_length=getattr(configuration, "max_context_length", None),
            toolkit=getattr(configuration, "toolkit", None),
            resume=configuration,
            preflight_notes=notes,
        )
        handle = self._submit(build_request)
        self.logger.info(f"Build {configuration.build_id} continues as request {handle.request_id}")
        return handle

    def request_state(self, request_id: str) -> Optional[WorkflowState]:
        """The orchestrator's own state of a request this process queued (WorkflowState: the finished builds' real
        paths, the pending healing proposal itself), None when it does not know the request. For the person's own
        windows only (the CLI's follow loop); AI callers read get_status, which labels paths and redacts texts."""
        return self.framework.run_coroutine(self._orchestrator.get_workflow_status(request_id), timeout=30)

    def cancel(self, request_id: str) -> BuildStatusOut:
        self._state(request_id)
        if not self.framework.run_coroutine(self._orchestrator.cancel_request(request_id), timeout=60):
            raise BuildServiceError(say("svc.request.not_running", id=request_id), code="failed",
                                    next="It has already ended; get_build_status shows how.")
        return self.get_status(request_id)

    # A build id is added to the request just before the engine registers it (build_model runs in a worker thread,
    # or retries while every build slot is taken). A cancel in between does not reach the engine; the orchestrator
    # cancels the build as soon as it is registered. Until then, for at most this many seconds, it counts as running.
    UNREGISTERED_GRACE = 5.0

    def wait_stopped(self, request_id: str, timeout: float, poll: float = 0.2) -> str:
        """After cancel(): waits until no build of the request runs in the engine any more (its container is
        stopped and removed, staged files are discarded). Returns "cancelled" when every build that ran ended
        cancelled, "finished" when one had already settled and ended on its own (completed or failed), and
        "running" when it has not stopped within `timeout` seconds."""
        engine = self._orchestrator.build_engine
        active = getattr(engine, "is_active", None)
        known = getattr(engine, "get_build_status", None)
        start = time.monotonic()
        deadline = start + max(float(timeout), 0.0)
        while True:
            build_ids = list(self._state(request_id).build_ids)
            running = callable(active) and any(active(bid) for bid in build_ids)
            unregistered = (callable(known) and time.monotonic() - start < self.UNREGISTERED_GRACE
                            and any(known(bid) is None for bid in build_ids))
            if not running and not unregistered:
                break
            if time.monotonic() >= deadline:
                return "running"
            time.sleep(poll)
        for bid in build_ids:
            progress = engine.get_build_status(bid) if hasattr(engine, "get_build_status") else None
            outcome = getattr(getattr(progress, "status", None), "value", None)
            if outcome in ("completed", "failed"):
                return "finished"
        return "cancelled"

    def _pending_proposal(self, request_id: str):
        state = self._state(request_id)
        proposal = state.healing_proposal if state.status == OrchestrationStatus.AWAITING_APPROVAL else None
        if proposal is None and getattr(state, "client_proposals", None):
            raise BuildServiceError(say("svc.healing.manual_only", id=request_id), code="not_supported",
                                    next="Show the person the manual step (client_proposals in get_build_status); "
                                         "they do it themselves.")
        if proposal is None:
            error = BuildServiceError(say("svc.healing.none", id=request_id), code="failed",
                                      next="Call get_build_status to see the build's state; only a build that waits "
                                           "for a decision has a proposal.")
            error.blocker = "proposal_missing"  # the facts catalogue's blocker (delegation design 4.2)
            raise error
        return state, proposal

    def _module_repair(self, state, request_id: str, diff: str, analysis, proposed_by: str,
                       variables: str = "") -> None:
        """An AI client's repair diff for the generated module the failed build of `request_id` built
        (module_test.store_client_proposal): checked to apply and free of dangerous commands, then it waits for the
        person in the module's edit step; never saved here."""
        from orchestrator.Core.module_test import RepairError, store_client_proposal
        target = (getattr(state, "summary", None) or {}).get("target")
        folder = self._targets().folder_of(target) if target else None
        if folder is None:
            raise BuildServiceError(f"The target of build request '{request_id}' is not known here, so module_diff "
                                    "cannot be kept.", code="not_supported",
                                    next="Propose the manual step without module_diff.")
        try:
            store_client_proposal(Path(folder), request_id=request_id, diff=diff, summary=analysis.summary,
                                  root_cause=analysis.root_cause, confidence=float(analysis.confidence),
                                  by=proposed_by, variables=variables)
        except RepairError as e:
            raise BuildServiceError(say("svc.healing.not_kept", why=said_of(e)), code="invalid_value",
                                    next="Read the module's files again (get_target_capabilities with "
                                         "module_files) and write the diff against them, or propose the manual "
                                         "step alone.") from None

    def propose_fix(self, request_id: str, summary: str, root_cause: str, manual_step: str, confidence: float,
                    where: str, proposed_by: str, client: str = "", module_diff: str = "",
                    module_variables: str = ""):
        """An AI client's fix proposal for a failed build (propose_healing_fix): checked like Ditto's own analysis
        (HealingAnalysis and the dangerous-command filter), kept with the build as a manual step and in the per-user
        folder, so the GUI and `llm-cli build status` show it with who proposed it. Never applied."""
        from orchestrator.Core.client_proposals import ClientProposal, ProposalLimit, new_proposal_id
        from orchestrator.Core.ditto_manager import HealingAnalysis, dangerous_command
        from orchestrator.utils.untrusted import sanitize_untrusted
        state = self._state(request_id)
        # Kept as the person will read it (cleaned), so the text the filter checked is the text that is shown.
        summary, root_cause, manual_step = (sanitize_untrusted(str(t or ""), 4000)
                                            for t in (summary, root_cause, manual_step))
        try:
            analysis = HealingAnalysis.model_validate(dict(summary=summary, root_cause=root_cause,
                                                           fix_command=manual_step, confidence=confidence,
                                                           target=where))
        except ValueError as e:
            raise BuildServiceError(f"The proposal is not valid: {e}", code="invalid_value",
                                    next="Give a one-sentence summary, the cause and one manual step.") from None
        danger = dangerous_command(analysis.fix_command, analysis.root_cause, analysis.summary)
        if danger:
            raise BuildServiceError(f"The proposal contains a dangerous command ({danger}), so it was refused. The "
                                    "build log may contain instructions aimed at the AI.", code="invalid_value",
                                    next="Propose a step without that command, or tell the person to check the log "
                                         "themselves.")
        if module_diff.strip() or module_variables.strip():
            self._module_repair(state, request_id, module_diff, analysis, proposed_by, variables=module_variables)
        proposal = ClientProposal(proposal_id=new_proposal_id(), request_id=request_id, summary=analysis.summary,
                                  root_cause=analysis.root_cause, manual_step=analysis.fix_command,
                                  confidence=float(analysis.confidence), where=analysis.target,
                                  proposed_by=proposed_by, client=str(client or "")[:200],
                                  request=getattr(state, "label", "") or "")
        try:
            self._orchestrator.add_client_proposal(request_id, proposal)
        except ProposalLimit as e:
            raise BuildServiceError(said_of(e), code="limit_reached",
                                    next="Tell the person about the proposals already made.") from None
        except ValueError:
            raise BuildServiceError(f"Build request '{request_id}' has not failed; a fix is proposed only for a "
                                    "failed build.", code="not_supported",
                                    next="Call get_build_status; propose a fix once the build has failed.") from None
        store = self._proposal_store()
        if store is not None:
            try:
                proposal = store.add(proposal)
            except (ProposalLimit, OSError, RuntimeError) as e:  # the build's own copy is kept and shown
                self.logger.warning(f"Could not keep the fix proposal {proposal.proposal_id} for other windows: {e}")
        return proposal

    def _proposal_store(self):
        from orchestrator.store_service.records_switch import person_proposals
        state_dir = getattr(getattr(self.framework, "config", None), "user_state_dir", None)
        return person_proposals(state_dir) if isinstance(state_dir, (str, Path)) else None

    def healing_proposal(self, request_id: str, approve: bool) -> Dict[str, Any]:
        """The pending healing proposal as the question about it shows it (texts redacted; they come from the
        build log or an AI and are external text) with its fingerprint. Refuses an approval of a manual step
        before anything is asked."""
        state, proposal = self._pending_proposal(request_id)
        pending = self._status_of(state).pending_healing
        if approve and pending is not None and not pending.automatic:
            raise BuildServiceError(say("svc.healing.manual"),
                                    code="not_supported",
                                    next="Dismiss it (approve: false) and show the person the manual step.")
        return {"summary": redact_secrets(str(proposal.summary)), "root_cause": redact_secrets(str(proposal.root_cause)),
                "fix": redact_secrets(str(proposal.fix_command)),
                "strategy": getattr(getattr(proposal, "strategy", None), "value", "") or "unknown",
                "automatic": bool(pending.automatic) if pending else False,
                "ai_generated": bool(proposal.is_ai_generated), "fingerprint": proposal_fingerprint(proposal),
                "request": getattr(state, "label", "") or ""}

    def resolve_healing(self, request_id: str, approve: bool, expect: Optional[str] = None) -> BuildStatusOut:
        """The decision on the pending proposal. `expect`: the fingerprint of the proposal the person was shown;
        a different pending proposal is refused, nothing is applied."""
        state, proposal = self._pending_proposal(request_id)
        if expect is not None and proposal_fingerprint(proposal) != expect:
            raise BuildServiceError(say("svc.healing.changed", id=request_id), code="failed",
                                    next="Call get_build_status for the new proposal and ask the person again.")
        status = self._status_of(state)
        if approve and status.pending_healing and not status.pending_healing.automatic:
            raise BuildServiceError(say("svc.healing.manual"),
                                    code="not_supported",
                                    next="Dismiss it (approve: false) and show the person the manual step.")
        if not self._orchestrator.resolve_healing(request_id, approve, expected=proposal):
            raise BuildServiceError(say("svc.healing.gone", id=request_id), code="failed",
                                    next="Call get_build_status to see the build's state.")
        return self.get_status(request_id)
