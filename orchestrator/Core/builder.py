#!/usr/bin/env python3
"""
LLM Cross-Compiler Framework - Build Engine (v2.4.0-IMatrix)
DIREKTIVE: Goldstandard, vollständig, professionell geschrieben.

Core logic for orchestrating Docker builds, container execution, and artifact management.
Handles security scans, GPU passthrough, dynamic volume mounting, and IMatrix generation.

Updates v2.4.0-IMatrix:
- Added IMatrix ("Per-Path") generation logic.
- Two-stage build process: 1. Generate IMatrix (if requested), 2. Build Model.
- Integration with Dataset for importance matrix calculation.
- Robust ConfigManager integration (retained from v2.3).
"""

import hashlib
import os
import sys
import json
import subprocess
import threading
import time
import shutil
import re
import zipfile
from pathlib import Path
from typing import Callable, Dict, List, Mapping, Optional, Any, Tuple
from dataclasses import dataclass, field, asdict
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor
from enum import Enum

import yaml
import docker
from docker.models.containers import Container
from docker.models.images import Image
from docker.types import DeviceRequest

from orchestrator import __version__
from orchestrator.Core import build_identity, build_large, build_records, interrupted_build
from orchestrator.tools import local_files
from orchestrator.utils.logging import get_logger, log_performance
from orchestrator.utils.build_context import stage_build_context
from orchestrator.utils.docker_engine import (create_container, engine_name, ensure_docker_host, podman_refusal,
                                             save_image)
from orchestrator.utils.download import FileLock as DownloadLock
from orchestrator.utils.helpers import copy_hashed, digest_matches, sha256_file
from orchestrator.utils.llama_pin import pinned_source
from orchestrator.utils.sandbox import (FALLBACK_USER, container_sandbox, hand_over,  # noqa: F401 - re-exported
                                        runner_ids, sandbox_user, stage_user_sandbox, stage_user_support)
from orchestrator.utils.atomic import remove_tree
from orchestrator.utils.modes import SHARED_READ, SHARED_RUN

class StagingLock(DownloadLock):
    """The lock of one staging folder (a Hugging Face model's commit); its message names no path."""
    busy = "buildplan.dl.staging"   # the key of the sentence


# Files a build may produce that are models (data to install), never programs to execute.
MODEL_FILE_SUFFIXES = (".gguf", ".rkllm", ".rknn", ".onnx", ".safetensors", ".bin")
BUILD_MANIFEST = "build_info.json"
# Large models are copied, hashed and zipped in chunks; a cancel is noticed between two of them.
COPY_CHUNK = 8 * 1024 * 1024
# A build is staged in ".<output folder>.<build id>.partial" next to its output folder until it has completed.
STAGING_SUFFIX = ".partial"


def is_staging_folder(name: str) -> bool:
    return name.startswith(".") and name.endswith(STAGING_SUFFIX)

# Fallback Helper if utils module not fully ready during bootstrap
def ensure_directory(path: Path):
    if not path.exists():
        path.mkdir(parents=True, exist_ok=True)

class ValidationError(Exception): pass


class OfflineImageMissing(RuntimeError):
    """Offline mode, no build container image of the target built earlier from the same inputs, and a source of a new
    one is not local (Core/build_image.offline_plan): nothing is pulled, fetched or built. (The build container image is
    the Docker image with the target's toolchain; the target artifact, package or bundle is what goes to the board.)"""


class BuildCancelled(Exception):
    """The user cancelled the build; not a failure."""


STAGING_WATCH_EVERY = 2.0    # seconds between two disk checks while a model is staged
BUILD_STEP_MS = 0             # every build step gets its duration in the framework's log (a build has few steps)
CONTAINER_WATCH_EVERY = 5.0  # seconds between two disk checks while a stage container runs
CONTAINER_WAIT_POLL = 30.0   # the longest single wait for a stage container between two checks of its time limits
END_RECORD_POLL = 5.0        # the same while the stage runner's end record is watched for (Core/build_end.py)
RESOURCES_EVERY = 5.0        # seconds between two CPU and memory samples of a running stage container

# The line the stage runner (targets/*/modules/build.sh, DESIGN U9) prints for each of its stages: started
# ("=== Stage 3/4: convert ==="), finished ("... done in 41 s ==="), finished earlier ("... resumed ===") or stopped
# ("... failed (exit 1) ==="). It reaches the build's step and percent like every other step.
STAGE_LINE = re.compile(r"^=== Stage (\d{1,2})/(\d{1,2}): ([a-z][a-z0-9_-]{0,31})"
                        r"(?: (resumed|done in \d+ s|failed \(exit \d+\)))? ===$")
# The percent the stages of one container share, by its log prefix: the importance-matrix job from 50 to 60, the
# build from 60 to 85 (Extracting).
# The model download's share of a build's percent: after the image (40 %), before the importance matrix (50 %).
DOWNLOAD_BAND = (40, 50)
STAGE_BANDS = {"IMATRIX: ": ("Calculating IMatrix", 50, 60), "CONT: ": ("Running modules", 60, 85)}


class BuildSlotsBusy(RuntimeError):
    """Every build slot is taken (a cancelled build keeps its slot until its worker has stopped)."""


def _is_read_timeout(exc: Optional[BaseException]) -> bool:
    """True when docker-py reports an expired wait(timeout=...): a requests ReadTimeout, or a
    ConnectionError wrapping urllib3's ReadTimeoutError (unix socket transport)."""
    import requests
    from urllib3.exceptions import ReadTimeoutError
    seen = set()
    while exc is not None and id(exc) not in seen:
        seen.add(id(exc))
        if isinstance(exc, (requests.exceptions.ReadTimeout, ReadTimeoutError, TimeoutError)):
            return True
        if any(isinstance(arg, ReadTimeoutError) for arg in getattr(exc, "args", ())):
            return True
        exc = exc.__cause__ or exc.__context__
    return False

# ============================================================================
# ENUMS AND CONSTANTS
# ============================================================================

class BuildStatus(Enum):
    QUEUED = "queued"
    PREPARING = "preparing"
    BUILDING = "building"
    CALIBRATING = "calibrating" # New status for IMatrix
    CONVERTING = "converting"
    OPTIMIZING = "optimizing"
    PACKAGING = "packaging"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    CLEANING = "cleaning"

# Offline mode with a llama.cpp repository override: the image build's proxy variables (Docker passes them on as
# build arguments) are emptied, and nothing goes through a proxy (it would resolve the mirror's name itself).
OFFLINE_NO_PROXY_ARGS = {"HTTP_PROXY": "", "HTTPS_PROXY": "", "ALL_PROXY": "", "http_proxy": "", "https_proxy": "",
                         "all_proxy": "", "NO_PROXY": "*", "no_proxy": "*"}

# The build arguments that only say where the build container image's sources come from (Core/build_image.SOURCE_ARGS:
# the person's apt and pip mirrors in the own network, the local llama.cpp copy) and the proxy settings: not inputs of
# the image (INPUTS_LABEL).
SOURCE_ONLY_ARGS = frozenset(("APT_MIRROR", "APT_PROXY", "PIP_INDEX_URL", "PIP_TRUSTED_HOST", "LLAMA_CPP_SOURCE",
                              "PIP_FIND_LINKS", "PIP_NO_INDEX", "APT_PRELOAD")) \
    | frozenset(OFFLINE_NO_PROXY_ARGS)
# The build arguments that only say how this computer builds the image, never what it holds: the user and group id
# (the stage containers run as the host user: the sandbox's --user, or the entrypoint maps PUID/PGID; the image is no
# longer built with them), the number of parallel compile jobs, and the address llama.cpp is fetched from (the commit is
# pinned and checked by the Dockerfile). Not inputs of the image either, so an image exported on one computer is found
# on another.
MACHINE_ONLY_ARGS = frozenset(("USER_ID", "GROUP_ID", "BUILD_JOBS", "LLAMA_CPP_REPO"))

# ModelFormat and OptimizationLevel live in build_formats (the CLI imports them without this module).
from orchestrator.store_service.builds_switch import builds_of
from orchestrator.Core.build_formats import ModelFormat, OptimizationLevel  # noqa: E402,F401 - re-exported

TERMINAL_STATES = ("completed", "failed", "cancelled")
IMAGE_LABEL = "org.llm-framework.target"
# What a build container image was built from (its target folder, Dockerfile and build arguments, as one sha256): an
# offline build uses an image of the target built earlier from exactly these first (DESIGN round 24 L-NET, round 25),
# else builds one from local sources only (round 36, Core/build_image.py).
INPUTS_LABEL = "org.llm-framework.inputs"
# The stable name of each target's newest build image (llm-framework/<target>:last-build): the next build reuses its
# layers. The builder never deletes an image (round 7 item 12); older ones are listed for the person.
LAST_BUILD_TAG = "last-build"
# owner/name as used on huggingface.co; no path traversal
HF_REPO_ID = re.compile(r"^[A-Za-z0-9][\w.-]*/[\w.-]+$")
TARGET_ID = re.compile(r"^[A-Za-z0-9][\w.-]{0,63}$")
COMMIT_ID = re.compile(r"^[0-9a-f]{40}$")
# A llama.cpp repository override the target image may fetch the pinned commit from (the rule of the source stage's
# repo_url_ok): https, a host, an optional port and a path of plain characters; no user, password, token or query.
LLAMA_REPO_URL = re.compile(r"https://[A-Za-z0-9.-]+(:[0-9]{1,5})?(/[A-Za-z0-9._~%+/-]*)?", re.ASCII)
LLAMA_REPO_ARG = re.compile(r"^\s*ARG\s+LLAMA_CPP_REPO\b", re.MULTILINE)
IMAGE_ID = re.compile(r"^sha256:[0-9a-f]{64}$")
# Where the Trivy container sees the saved image (read-only); it never sees the Docker socket.
SCAN_ARCHIVE = "/scan/image.tar"


def repo_override_names(name: str) -> List[str]:
    """The variables a source_repositories entry reaches the build containers as. First the whole name in upper
    case, every run of characters other than letters and digits turned into "_": 'llama.cpp', 'llama_cpp' and
    'llama-cpp' all give LLAMA_CPP_REPO_OVERRIDE, the name targets/*/modules/source_module.sh reads. A dotted name
    also keeps the name earlier versions derived from its part after the last dot ('repos.llama_cpp' still gives
    LLAMA_CPP_REPO_OVERRIDE as well)."""
    names: List[str] = []
    for part in (str(name), str(name).split(".")[-1]):
        base = re.sub(r"[^A-Za-z0-9]+", "_", part).strip("_").upper()
        if base and f"{base}_REPO_OVERRIDE" not in names:
            names.append(f"{base}_REPO_OVERRIDE")
    return names

# ============================================================================
# DATA MODELS
# ============================================================================

@dataclass
class BuildConfiguration:
    """Complete build configuration object passed from Manager to Engine."""
    build_id: str
    timestamp: str
    model_source: str
    target_arch: str 
    target_format: ModelFormat
    output_dir: str
    
    # Optional / Defaults
    model_branch: Optional[str] = "main"
    source_format: ModelFormat = ModelFormat.HUGGINGFACE
    target_board: Optional[str] = None
    # The board's hardware probe by its id in the probe store (BuildService chooses it): written into the build's
    # folder and mounted read-only into every build container as HARDWARE_CONFIG_FILE (_hardware_probe_mount)
    hardware_probe: Optional[str] = None
    hardware_sha256: Optional[str] = None  # sha256 of the probe file the build read (set by _hardware_probe_mount)
    optimization_level: OptimizationLevel = OptimizationLevel.BALANCED
    quantization: Optional[str] = None
    max_context_length: Optional[int] = None
    # The chosen toolkit {name, line, version} of a format with more than one version (BuildRequest.toolkit)
    toolkit: Optional[Dict[str, str]] = None
    custom_flags: List[str] = field(default_factory=list)
    output_name: Optional[str] = None
    include_metadata: bool = True
    base_image: str = "debian:bookworm-slim"
    build_args: Dict[str, str] = field(default_factory=dict)
    dockerfile_template: Optional[str] = None
    parallel_jobs: int = 4
    # The soft cap of one step (setting build_timeout, utils/step_limits.py): it stops only an AI-started build; a
    # person's build goes on with a warning. build_idle_timeout stops a step that prints nothing for that long.
    build_timeout: int = 3600
    build_idle_timeout: Optional[int] = 1800
    cleanup_after_build: bool = True
    enable_hadolint: bool = True
    poetry_version: str = "latest"
    
    # Features
    model_task: str = "LLM" 
    use_gpu: bool = False
    use_imatrix: bool = False # New flag for IMatrix generation
    dataset_path: Optional[str] = None
    # The sha256 the calibration dataset must have (a recipe pins it): the build copies the file into its own folder
    # while hashing it and uses only that copy (_stage_dataset), so what was checked is what is used.
    dataset_sha256: Optional[str] = None
    dataset_source: Optional[str] = None  # the file the staged copy was made from (set by _stage_dataset)

    # Recorded during the build for build_info.json (recipes are written from it)
    model_revision: Optional[str] = None      # Hugging Face commit the downloaded files belong to
    target_pack_sha256: Optional[str] = None  # content digest of the target folder used
    target_version: Optional[str] = None      # metadata.version of its target.yml
    toolchain_image: Optional[str] = None     # id of the image that ran the conversion
    llama_cpp_tools: Optional[Dict[str, Any]] = None  # pin and recipe plan of the image's llama.cpp conversion tools
    request_id: Optional[str] = None  # the orchestrator request the build belongs to (shown by `build status`)
    # Local inputs of an AI caller's build (orchestrator.tools.local_files.LocalInputs): pinned files that are checked
    # again right before each container starts; without a pinned model the source is a Hugging Face repo id and is
    # never looked up on disk. None only for a person's own builds (GUI, CLI), whose paths are used as given.
    local_inputs: Optional[Any] = None
    # The disk reservation of the request (BuildRequest.disk_reservation; an AI caller's accepted build): the engine
    # records in it what has landed on disk (_report_landed), so a running build is not counted twice
    disk_reservation: str = ""
    # The person's decision on the module's CMake options outside the allowlist (Core/module_flags.FlagDecision
    # .as_dict): its variables go into the build container (_execute_build_modules)
    module_flags: Optional[Dict[str, Any]] = None
    # A recipe build (BuildService.recipe_record): compared with the target the build uses (_record_target) and with
    # the result (_recipe_outcome), written into build_info.json as "recipe"
    recipe: Optional[Dict[str, Any]] = None
    # The memory estimate before the build (Core/memory_estimate.py MemoryEstimate.as_dict, made by BuildService):
    # recorded in build_info.json next to the real file size, its KV cache counted by the warning after the build
    memory_estimate: Optional[Dict[str, Any]] = None
    # Who started it through a tool (BuildRequest.owner: "mcp#<session>", "ditto"; empty for the GUI and the CLI):
    # an AI-started build stops at the soft cap (_step_limits)
    owner: str = ""
    # A tuning run (Core/tuning.py TuningPlan.as_dict, made by BuildService.plan_tuning): the job tune runs instead of
    # the build job, and the run's result is its tuning_report.json, no model (_execute_tuning)
    tuning: Optional[Dict[str, Any]] = None
    # A build of a tuning run's chosen type (BuildService.build_tuned): build_info.json "tuning"
    tuned: Optional[Dict[str, Any]] = None
    # The large models (Core/build_large.py, made by BuildService): per-tensor types, a given importance matrix, a GGUF
    # input's plan; the engine adds the F16 intermediate's state and the matrix's record (build_info.json)
    large_model: Optional[Dict[str, Any]] = None

@dataclass
class BuildProgress:
    """Tracks the state of a single build job."""
    build_id: str
    status: BuildStatus
    current_stage: str
    progress_percent: int = 0
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    logs: List[str] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    artifacts: List[str] = field(default_factory=list)
    # The folder the build was published to: its planned folder, or next to it ("-2") when an earlier build is there
    published: Optional[str] = None
    # The running stage container's CPU and memory (docker_manager.container_resources: cpu_percent, memory_bytes,
    # memory_limit_bytes), sampled every RESOURCES_EVERY seconds; None while no stage container runs
    resources: Optional[Dict[str, float]] = None
    # How the build ended (Core/build_end.py END_REASONS: done, failed, cancelled, soft_cap, idle); None while it runs
    end_reason: Optional[str] = None
    # The stage runner's end record of the last stage container (build_end.EndRecord), when it wrote one
    end_record: Optional[Any] = None
    # How the stage modules ran: "stage_user" in the build sandbox (their own user, the runner's memory out of their
    # reach), "same_user" in the legacy mode (the runner's own user); None before a stage container started
    isolation: Optional[str] = None
    # How the end folder of the runtime layer guarded the end record: "protected" (only the runner could write it) or
    # "unprotected" (a host whose mounts keep no owner or mode, or the legacy mode); None before a stage container ended
    end_protection: Optional[str] = None
    # The runtime layer the stage containers ran with: its verdict, the toolbox way and the checks passed
    runtime_layer: Optional[Dict[str, Any]] = None
    # A build that stopped with finished stages: its folder is kept, and the person decides to continue it or delete
    # what it left (Core/interrupted_build.py)
    resumable: bool = False
    # The build failed while the target module's own part ran (its build image, its stage modules) and not for a
    # cause of the host (module_test.module_failure): a generated module is then marked for rework
    failed_in_module: bool = False
    failed_step: Optional[str] = None   # the step it failed in (current_stage then)
    # The build's kept log (build_logs.BuildLog, or the one in the store service), which every line of `logs` also
    # goes to; None without a per-user folder
    log_file: Any = field(default=None, repr=False, compare=False)
    # What a completed build proves, for its record: the type it was quantized to, its board and its functional test
    result: Optional[Dict[str, Any]] = None

    def end_facts(self, reason: Optional[str] = None) -> Optional[Dict[str, Any]]:
        """{'reason', 'exit', 'stage'} of an ended build, with how its stage modules ran, how its end folder guarded
        the end record and the runtime layer's verdict: build_info.json's "end" and the build record's "end" (the
        design of the build's end). `reason`: the reason before it is set (build_info.json is written while a done
        build is published); without one, and before the build ended, None."""
        reason = reason or self.end_reason
        if reason is None:
            return None
        record = self.end_record
        stage = getattr(record, "stage", None)
        facts = {"reason": reason, "exit": getattr(record, "exit", None),
                 "stage": stage if stage and stage != "-" else None}
        if self.isolation:
            facts["isolation"] = self.isolation
        if self.end_protection:
            facts["end_folder"] = self.end_protection
        if self.runtime_layer:
            facts["runtime_layer"] = dict(self.runtime_layer)
        return facts

    def add_log(self, message: str, level: str = "INFO"):
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        line = f"[{timestamp}] [{level}] {message}"
        self.logs.append(line)
        if self.log_file is not None:
            self.log_file.append(line)
    
    def add_error(self, error: str):
        self.errors.append(error)
        self.add_log(f"ERROR: {error}", "ERROR")
    
    def add_warning(self, warning: str):
        self.warnings.append(warning)
        self.add_log(f"WARNING: {warning}", "WARNING")

# ============================================================================
# BUILD ENGINE CORE CLASS
# ============================================================================

class BuildEngine:
    """
    The core execution engine.
    Responsible for:
    1. Docker Environment Setup
    2. Image Building
    3. IMatrix Generation (Optional)
    4. Container Execution (with GPU/Volume support)
    5. Security Scanning
    6. Artifact Extraction
    """
    
    def __init__(self, config_or_framework, max_concurrent_builds: Optional[int] = None, default_timeout: int = 3600,
                 secrets_manager=None, base_dir: Optional[Path] = None):
        self.logger = get_logger("BuildEngine")
        self.default_timeout = default_timeout
        
        # --- Robust Initialization ---
        self.framework = None
        self.config = None
        self.secrets_manager = secrets_manager
        
        # Check if we got the full FrameworkManager or just ConfigManager
        if hasattr(config_or_framework, 'info') and hasattr(config_or_framework, 'config'):
            # FrameworkManager
            self.framework = config_or_framework
            self.config = config_or_framework.config
            self.base_dir = Path(config_or_framework.info.installation_path)
            # Try to reuse existing client
            self.docker_client = config_or_framework.get_component("docker_client")
        else:
            # ConfigManager (Standalone)
            self.config = config_or_framework
            self.base_dir = Path(base_dir).resolve() if base_dir else Path(".").resolve()
            self.docker_client = None

        # Build slots: the argument, else the setting max_concurrent_builds (1-10, default 2).
        if max_concurrent_builds is None:
            try:
                max_concurrent_builds = int(self._get_conf("max_concurrent_builds", 2) or 2)
            except (TypeError, ValueError):
                max_concurrent_builds = 2
        self.max_concurrent_builds = max(1, min(int(max_concurrent_builds), 10))
        # The framework's target registry (set by FrameworkManager): its id -> folder map resolves targets.
        self.target_manager = None

        # Docker Client Fallback. Without a Docker daemon the person's Podman socket (DOCKER_HOST, set for this process
        # and the processes it starts; utils/docker_engine.py, DESIGN round 26 Q1).
        engine = ensure_docker_host()
        if engine.set_here:
            self.logger.info("No Docker daemon here: the framework uses Podman's Docker-compatible interface "
                             "(DOCKER_HOST is set to the person's Podman socket).")
        if not self.docker_client:
            try:
                self.docker_client = docker.from_env()
            except Exception as e:
                self.logger.error(f"Docker client not available: {e}")
        
        self._lock = threading.Lock()
        self._builds: Dict[str, BuildProgress] = {}
        self._active_containers: Dict[str, Container] = {}
        self._active_processes: Dict[str, subprocess.Popen] = {}
        self._running: set = set()  # builds whose worker thread has not returned yet
        self._build_targets: Dict[str, str] = {}  # build id -> the target it builds (targets_in_use)
        self._settled: set = set()  # builds whose outcome is fixed; a cancel comes too late for them
        self._build_images: Dict[str, str] = {}
        # offline mode: the checked local addresses of the llama.cpp repository override per build (--add-host)
        self._repo_hosts: Dict[str, List[str]] = {}
        self._records: Dict[str, Dict[str, Any]] = {}  # what each build's record says besides its progress
        self._executor = ThreadPoolExecutor(max_workers=self.max_concurrent_builds)
        
        # Paths initialization using centralized config getter
        # Relative to the installation; "~" means the user's home (same rule as FrameworkManager.resolve_path).
        self.targets_dir = self.base_dir / Path(str(self._get_conf("targets_dir", "targets"))).expanduser()
        # The person's own targets and installed target packs (the per-user folder for an installed copy), read
        # after the shipped ones; empty user_targets_dir: the same folder (a developer checkout)
        own = str(self._get_conf("user_targets_dir", "") or "")
        self.user_targets_dir = self.base_dir / Path(own).expanduser() if own else self.targets_dir
        self.target_roots = [self.targets_dir] + ([self.user_targets_dir]
                                                  if self.user_targets_dir != self.targets_dir else [])
        self.models_dir = self.base_dir / Path(str(self._get_conf("models_dir", "models"))).expanduser()
        self.output_dir = self.base_dir / Path(str(self._get_conf("output_dir", "output"))).expanduser()
        # The framework's build folder (GUI builds wait there to be saved; artifact_output): build_dir, else the same
        # folder as the output folder (a configuration without it)
        self.build_dir = self.base_dir / Path(str(self._get_conf("build_dir", None)
                                                  or self._get_conf("output_dir", "output"))).expanduser()
        self.cache_dir = self.base_dir / Path(str(self._get_conf("cache_dir", "cache"))).expanduser()
        # One record per build for `llm-cli build status` in other processes, and its full log, kept until the person
        # deletes it (build_store.py, or the store service)
        self.builds = builds_of(self.config, self.cache_dir)
        self._runs: Dict[str, Any] = {}
        # Nothing is created here: the folders are made when a build needs them (a CLI call or an MCP server
        # start must not leave empty cache/, models/ and output/ folders in the installation; the records
        # folder is made by the first record written).
        if self.docker_client:
            self._validate_docker_environment()
        
        self.logger.info(f"Build Engine initialized (max_workers: {self.max_concurrent_builds})")

    def _get_conf(self, key: str, default: Any = None) -> Any:
        """Centralized safe configuration retrieval."""
        if self.config:
            if hasattr(self.config, 'get'):
                return self.config.get(key, default)
            return getattr(self.config, key, default)
        return default
    
    def _validate_docker_environment(self):
        """Logs what the Docker check finds at the start (the check itself: validation.check_docker_environment,
        which Mojo's Docker check shares)."""
        from orchestrator.utils.validation import check_docker_environment
        docker = check_docker_environment(self.docker_client)
        if not docker.reachable:
            self.logger.warning(f"Docker environment check failed: {docker.error}")
        elif docker.engine == "podman":
            self.logger.info("Container engine: Podman (its Docker-compatible interface); images are built by "
                             "Podman's builder, without BuildKit.")
        elif not docker.docker_cli:
            self.logger.warning("Docker executable not found in PATH.")
        elif not docker.buildx:
            self.logger.warning("Docker BuildX not available, standard build will be used.")

    def resolve_target_dir(self, name: str) -> Optional[Path]:
        """The folder of a target given by id or folder name (any letter case), through the same id -> folder map
        as the target registry. A folder without a loadable target.yml is still found by its own name, as
        before; None if there is no such folder."""
        tm = self.target_manager
        if tm is not None and hasattr(tm, "folder_of"):
            folder = tm.folder_of(name)
        else:
            from orchestrator.Core.target_manager import read_target_roots, resolve_target_name
            folders = {tid: path for tid, (path, _) in read_target_roots(self.target_roots, self.logger).items()}
            tid = resolve_target_name(name, folders)
            folder = folders.get(tid) if tid else None
        if folder is not None or not name:
            return folder
        for exact in (True, False):
            for root in self.target_roots:
                for path in (root.iterdir() if root.is_dir() else ()):
                    if path.is_dir() and (path.name == name if exact else path.name.casefold() == name.casefold()):
                        return path
        return None

    def build_model(self, config: BuildConfiguration) -> str:
        """Submits a new build job."""
        self._validate_build_config(config)
        
        started = datetime.now()
        progress = BuildProgress(config.build_id, BuildStatus.QUEUED, "Initializing", start_time=started)

        with self._lock:
            # A cancelled build still counts until its worker has really stopped.
            if len(self._running) >= self.max_concurrent_builds:
                raise BuildSlotsBusy("Max concurrent builds reached")
            if config.build_id in self._running:
                raise RuntimeError(f"Build {config.build_id} is still running")
            self._builds[config.build_id] = progress
            self._running.add(config.build_id)
            self._build_targets[config.build_id] = str(config.target_arch or "")

        self._records[config.build_id] = info = {
            "build_id": config.build_id, "request_id": config.request_id, **build_records.this_process(),
            "model": config.model_source, "target": config.target_arch, "format": config.target_format.value,
            "quantization": config.quantization, "board": config.target_board, "output_dir": config.output_dir,
            "started": started.isoformat(timespec="seconds"),
        }
        try:
            run = self.builds.open(self._record_now(info, progress))   # raises when the store service opens none
            self._runs[config.build_id], progress.log_file = run, run.log
            self._executor.submit(self._execute_build, config)
        except BaseException as e:   # it never ran: no build is left as queued, and an opened record gets its end
            with self._lock:
                progress.status, progress.end_time = BuildStatus.FAILED, datetime.now()
                progress.add_error(f"The build did not start: {e}")
                if progress.log_file is not None:
                    progress.log_file.finish()
                self._save_record(config.build_id, ended=True)
                self._running.discard(config.build_id)
                for kept in (self._builds, self._records, self._build_targets):
                    kept.pop(config.build_id, None)
            raise
        self.logger.info(f"Build started: {config.build_id}")
        return config.build_id

    @staticmethod
    def _record_now(info: Dict[str, Any], progress: "BuildProgress") -> Dict[str, Any]:
        return dict(info, status=progress.status.value, stage=progress.current_stage,
                    progress=progress.progress_percent, end_reason=progress.end_reason,
                    end=progress.end_facts(),   # reason, exit and stage (the design of the build's end)
                    ended=progress.end_time.isoformat(timespec="seconds") if progress.end_time else None,
                    error=progress.errors[-1] if progress.errors else None, result=progress.result,
                    resumable=bool(getattr(progress, "resumable", False)) or None)

    def _save_record(self, build_id: str, *, ended: bool = False):
        """Writes the build's record with its current status, `ended`: for the last time. A record that cannot be
        written never stops a build that runs."""
        info, progress, run = self._records.get(build_id), self._builds.get(build_id), self._runs.get(build_id)
        if info is None or progress is None or run is None:
            return
        record = self._record_now(info, progress)
        if not ended:
            run.save(record)
            return
        self._runs.pop(build_id, None)
        run.end(record)

    def get_build_status(self, build_id: str) -> Optional[BuildProgress]:
        return self._builds.get(build_id)

    def targets_in_use(self) -> set:
        """The targets (ids, as the builds were asked for them) that a build whose worker still runs uses; a module of
        one of them is not deleted (Core/module_delete.py)."""
        with self._lock:
            return {self._build_targets[b] for b in self._running if self._build_targets.get(b)}

    def is_active(self, build_id: str) -> bool:
        """True while the build's worker runs (also after a cancel, until its container has stopped and its files
        are discarded)."""
        with self._lock:
            return build_id in self._running
    
    def list_builds(self) -> List[BuildProgress]:
        with self._lock: return list(self._builds.values())
    
    def cancel_build(self, build_id: str) -> bool:
        with self._lock:
            progress = self._builds.get(build_id)
            if not progress or progress.status in [BuildStatus.COMPLETED, BuildStatus.FAILED, BuildStatus.CANCELLED]:
                return False
            if build_id in self._settled:  # failed and cleaning up, or publishing its files: too late
                return False
            progress.status = BuildStatus.CANCELLED
            container = self._active_containers.get(build_id)
            process = self._active_processes.get(build_id)
        progress.add_log("Build cancelled by user.")
        self._save_record(build_id)
        if container:
            # The stage runner must not count this stop as a restart of its loop protection (build_end.CANCEL_NOTE)
            from orchestrator.Core.build_end import write_cancel_note
            write_cancel_note(self.cache_dir / "builds" / build_id / "work")

        # Stop whatever runs right now (image build, security scan, imatrix or conversion container);
        # every stage checks the status afterwards and ends the build.
        if process is not None and process.poll() is None:
            try:
                process.terminate()
            except Exception as e:
                self.logger.warning(f"Failed to stop the image build for {build_id}: {e}")
        if container:
            try: 
                container.stop(timeout=10)
            except Exception as e:
                self.logger.warning(f"Failed to stop container for {build_id}: {e}")
                
        return True

    @staticmethod
    def _check_cancelled(progress: "BuildProgress"):
        if progress.status == BuildStatus.CANCELLED:
            raise BuildCancelled("Build cancelled by user.")

    def _enter_stage(self, progress: "BuildProgress", status: "BuildStatus"):
        """Moves a build to its next stage - unless it was cancelled meanwhile: a cancel is never undone."""
        with self._lock:
            if progress.status == BuildStatus.CANCELLED:
                raise BuildCancelled("Build cancelled by user.")
            progress.status = status
        self._save_record(progress.build_id)

    def _settle(self, progress: "BuildProgress"):
        """Fixes a successful outcome before its files are published: raises BuildCancelled after a cancel,
        otherwise cancel_build refuses from now on."""
        with self._lock:
            if progress.status == BuildStatus.CANCELLED:
                raise BuildCancelled("Build cancelled by user.")
            self._settled.add(progress.build_id)

    def _run_container(self, config: "BuildConfiguration", progress: "BuildProgress", container: Container,
                       prefix: str, end_record: Optional[Path] = None,
                       decided: Optional[Tuple[Dict[str, Any], Dict[str, Dict[str, str]], Dict[str, str]]] = None
                       ) -> int:
        """Runs a stage container: streams its log into the progress, applies the step's time limits
        (utils/step_limits.py: a soft cap that stops only an AI-started build, an idle timeout for a step that prints
        nothing), honours cancellation and always removes the container. Returns the exit code.

        `end_record`: where the stage runner writes its end record (Core/build_end.py): build.end in the job's end
        folder of the runtime layer (Core/runtime_layer.py end_folder), which only the runner's uid may write. No key
        exists in the container: the record counts as the runner's only when the end folder and the record belong to
        the runner alone (build_end.read_runner_record), or, on a host whose mounts keep no owner or mode, as an
        unprotected end (progress.end_protection "unprotected": the exit status and the inspect check decide). Once
        such a record says "status done" for the job's last stage, the step's clock is switched off and the container
        gets END_GRACE seconds to exit by itself; then the framework stops it, and the build is NOT done (its exit
        status is not 0: _ended_by_record). The record is kept in progress.end_record.

        `decided`: the sandbox options, volumes and environment the container was created with (_sandbox). The log
        says how the stage modules run; with the stage account (the build sandbox) the container's inspect must show
        exactly the decided options before it starts (_verify_sandbox), else it never starts and the build fails with
        the reason."""
        from orchestrator.Core import build_end
        from orchestrator.Core.build_end import read_runner_record
        from orchestrator.utils.step_limits import StepClock, StepTimedOut
        clock = StepClock(self._step_limits(config), prefix.strip(': ').lower() or 'build')
        job = "build"
        owner = self._end_owner()
        if end_record is not None:
            progress.end_record = None
            end_record = Path(end_record)
            job = end_record.parent.name.replace("end-", "", 1) or "build"
            self._forget_end_record(end_record)   # a record of an earlier run never ends this one
        grace_until: Optional[float] = None
        with self._lock:
            self._active_containers[config.build_id] = container
        try:
            self._check_cancelled(progress)
            if decided is not None:
                self._verify_sandbox(container, progress, prefix, *decided)
            container.start()
            if progress.status == BuildStatus.CANCELLED:
                # cancel_build may have tried to stop the container before it was running
                try:
                    container.kill()
                except Exception:
                    pass
                raise BuildCancelled("Build cancelled by user.")

            def pump():
                try:
                    for line in container.logs(stream=True, follow=True):
                        text = line.decode(errors='replace').rstrip()
                        clock.output()
                        progress.add_log(f"{prefix}{text}")
                        self._note_stage(progress, prefix, text)
                except Exception as e:  # the container may be removed while streaming
                    self.logger.debug(f"Log stream of {config.build_id} ended: {e}")

            reader = threading.Thread(target=pump, name=f"logs-{config.build_id}", daemon=True)
            reader.start()
            watched = threading.Event()
            full: Dict[str, str] = {}

            def low(problem: str) -> None:
                full["text"] = problem
                progress.add_log(problem)
                try:
                    container.kill()
                except Exception:
                    pass
            # Disk watchdog (design 6.5, Core/disk_plan.py): the container is stopped when the cache disk falls below
            # half the reserve, so the per-user folder always keeps room to record what happened.
            from orchestrator.Core.disk_plan import DiskWatchdog
            DiskWatchdog(Path(self.cache_dir), prefix.strip(": ") or "The build", CONTAINER_WATCH_EVERY, low, watched,
                         check=self._disk_check(config), name=f"disk-watch-{config.build_id}").start()
            threading.Thread(target=self._sample_resources, args=(container, progress, prefix, watched),
                             name=f"resources-{config.build_id}", daemon=True).start()
            while True:
                wait_for = clock.next_wait(CONTAINER_WAIT_POLL if end_record is None else END_RECORD_POLL)
                if grace_until is not None:
                    wait_for = max(0.05, min(wait_for, grace_until - time.monotonic()))
                started = time.monotonic()
                try:
                    result = container.wait(timeout=wait_for)
                    break
                except Exception as e:
                    self._check_cancelled(progress)
                    expired = not full and (_is_read_timeout(e) or time.monotonic() - started >= wait_for)
                    if expired and end_record is not None:
                        # The done marker first: once it is there, no clock may stop the step.
                        if grace_until is None:
                            record = read_runner_record(end_record.parent, owner)[0]
                            # only the stage runner's own record (sealed, done, the job's last stage) counts here
                            if record is not None and build_end.end_problem(record, 0, job,
                                                                            self._last_stage(progress)) is None:
                                clock.finish()
                                grace_until = time.monotonic() + build_end.END_GRACE
                                progress.add_log(f"{prefix}The build wrote its end record (done); the container has "
                                                 f"{int(build_end.END_GRACE)} s to exit by itself.")
                        elif time.monotonic() >= grace_until:
                            progress.add_log(f"{prefix}The container had not exited {int(build_end.END_GRACE)} s "
                                             "after its end record (done); the framework stopped it, so the build "
                                             "is not counted as finished.")
                            try:
                                container.kill()
                            except Exception:
                                pass
                            result = {"StatusCode": 137}
                            break
                    if expired:
                        # one wait ended: the step goes on unless its limits stop it
                        try:
                            note = clock.check()
                        except StepTimedOut as stop:
                            try:
                                container.kill()
                            except Exception:
                                pass
                            raise stop from e
                        if note:
                            progress.add_warning(note)
                        # a wait that ended early (the daemon answered at once) must not turn this into a busy loop
                        time.sleep(max(0.0, min(wait_for, 1.0) - (time.monotonic() - started)))
                        continue
                    try:
                        container.kill()
                    except Exception:
                        pass
                    if full:  # the disk watchdog stopped it
                        from orchestrator.Core.disk_plan import InsufficientSpace
                        raise InsufficientSpace(full["text"]) from e
                    # Anything else (container removed, daemon restarted, API error) keeps its own message.
                    raise RuntimeError(f"The {clock.stage} stage failed while waiting for its container: {e}\n"
                                       f"{self._log_tail(progress, prefix)}") from e
            reader.join(timeout=10)
            watched.set()
            self._check_cancelled(progress)
            if full:
                from orchestrator.Core.disk_plan import InsufficientSpace
                raise InsufficientSpace(full["text"])
            if end_record is not None:
                record, protected, problem = read_runner_record(end_record.parent, owner)
                progress.end_record = record
                if self._get_conf("build_sandbox", True) is False:
                    protected = False   # the legacy mode: the modules run as the runner and could write the folder
                progress.end_protection = "protected" if protected else "unprotected"
                if problem:
                    progress.add_warning(f"{prefix}{problem}")
                elif protected and record is not None:
                    self._passed(progress, "end_folder")
                elif not protected and record is not None:
                    from orchestrator.Core.runtime_layer import end_text
                    progress.add_warning(f"{prefix}{end_text(False)}")
                    self._audit_build(config, "end_folder", "unprotected", end_text(False))
            return int(result.get("StatusCode", 1))
        finally:
            if "watched" in locals():
                watched.set()
            progress.resources = None
            with self._lock:
                self._active_containers.pop(config.build_id, None)
            try:
                container.remove(force=True)
            except Exception:
                pass

    def _note_stage(self, progress: "BuildProgress", prefix: str, line: str) -> None:
        """A progress line of the stage runner (STAGE_LINE) becomes the build's step and percent, which the build
        status, the Builder and BuildService._live_progress show: "Running modules: convert (3/4)", and the percent
        within the container's band. A stage that started counts the stages before it as done; one that finished or
        resumed counts itself too. The build's record follows, so other processes see the stage as well. A line the log
        reader delivers after the build moved on to its next step (the reader may lag behind the container's end)
        changes nothing."""
        band = STAGE_BANDS.get(prefix)
        match = STAGE_LINE.match(line.strip()) if band is not None else None
        if band is None or match is None:
            return
        number, total, name, state = int(match.group(1)), int(match.group(2)), match.group(3), match.group(4) or ""
        if not 1 <= number <= total or state.startswith("failed"):
            return  # a failed stage ends the container: its exit code and log tail report it
        step, low, high = band
        if not str(progress.current_stage or "").startswith(step):
            return
        done = number if state else number - 1
        progress.progress_percent = max(progress.progress_percent, low + (high - low) * done // total)
        label = f"{step}: {name} ({number}/{total}){' resumed' if state == 'resumed' else ''}"
        if label != progress.current_stage:
            progress.current_stage = label
            self._save_record(progress.build_id)

    def _step_limits(self, config: "BuildConfiguration"):
        """The time limits of the build's steps (utils/step_limits.py): the soft cap (build_timeout), the idle timeout
        (build_idle_timeout), and whether an AI started it (the request's owner), so the soft cap stops it."""
        from orchestrator.utils.step_limits import StepLimits
        idle = getattr(config, "build_idle_timeout", None)
        return StepLimits(soft_cap=float(getattr(config, "build_timeout", 0) or self.default_timeout),
                          idle=float(idle) if idle else None, ai_started=bool(getattr(config, "owner", "")))

    @staticmethod
    def _sample_resources(container: Container, progress: "BuildProgress", prefix: str, stop: threading.Event) -> None:
        """The running stage container's CPU and memory into progress.resources (the person's Builder shows them under
        the progress bar), until `stop`; one warning in the build log when it nears its memory limit, which is
        Docker's (or the WSL2 / Docker Desktop VM's) when the container has none of its own. A container whose
        statistics cannot be read is not sampled any further; the build goes on."""
        from orchestrator.Core.docker_manager import MEMORY_WARN_SHARE, container_resources, memory_near_limit
        from orchestrator.utils.sizes import format_size
        warned = False
        while not stop.wait(RESOURCES_EVERY):
            try:
                sample = container_resources(container.stats(stream=False))
            except Exception:  # noqa: BLE001 - ended, removed, or a daemon without statistics
                return
            if sample is None:
                continue
            progress.resources = sample
            if stop.is_set():   # the stage ended while it was read: never show a stale sample
                progress.resources = None
                return
            if not warned and memory_near_limit(sample):
                warned = True
                progress.add_log(
                    f"{prefix}The build container uses {format_size(int(sample['memory_bytes']), 'en')} of its "
                    f"{format_size(int(sample['memory_limit_bytes']), 'en')} memory limit "
                    f"({int(MEMORY_WARN_SHARE * 100)} % or more). If it runs out, the build stops: give Docker more "
                    "memory (the resource settings of Docker Desktop, or .wslconfig for WSL2) or close other programs.",
                    "WARNING")

    def _keep_as_last_build(self, tag: str) -> None:
        """Names the image of a build `llm-framework/<target>:last-build` and then drops its per-build name `tag`.
        Removing a name never deletes an image here: the per-build name is dropped only once the image is seen to
        carry the stable name too. The image that had the stable name before keeps its layers without a name; it is
        listed for the person (Tools > Framework Build Images..., 'llm-cli doctor --fix --tier 2'), who alone deletes
        it. A running build is not affected: its containers use the image by id. Framework processes that share the
        cache folder name their images one at a time, so another build cannot move the stable name away between the
        check and the drop (which would leave the per-build name as the image's last one)."""
        from orchestrator.utils.file_lock import file_lock
        repository = tag.rsplit(":", 1)[0]
        with file_lock(Path(self.cache_dir) / ".image-names.lock", timeout=60):
            image = self._docker().images.get(tag)
            image.tag(repository, LAST_BUILD_TAG)
            named = self._docker().images.get(f"{repository}:{LAST_BUILD_TAG}")
            if getattr(named, "id", None) != getattr(image, "id", None) or \
                    tag not in (getattr(named, "tags", None) or []):
                raise RuntimeError("the stable name did not land on the build's image")
            self._docker().images.remove(tag, noprune=True)

    def cleanup_build(self, build_id: str, keep_folder: bool = False) -> bool:
        """Removes the build's container and its per-build image name; its folder too, unless `keep_folder` (an
        interrupted build the person may continue: Core/interrupted_build.py). The folder goes through
        interrupted_build.discard_now, after the clean-up container when a stage module left files only the stage
        account could make removable."""
        progress = self._builds.get(build_id)
        if not progress: return False
        
        with self._lock:
            previous = progress.status
            if previous != BuildStatus.CANCELLED:  # a cancelled build stays cancelled while it is cleaned up
                progress.status = BuildStatus.CLEANING
        try:
            
            # Remove container
            container = self._active_containers.get(build_id)
            if container:
                try: 
                    container.remove(force=True)
                    with self._lock:
                        del self._active_containers[build_id]
                except Exception: pass

            # The builder never deletes an image (round 7 item 12): the build's image gets the stable name of its
            # target, then only the per-build name is dropped.
            tag = self._build_images.pop(build_id, None)
            build_temp = self.cache_dir / "builds" / build_id
            cleanup = self._cleanup_runner(tag, build_temp)
            if tag and self.docker_client:
                try:
                    self._keep_as_last_build(tag)
                except Exception as e:
                    self.logger.debug(f"The image of {build_id} keeps its per-build name: {e}")

            if not keep_folder:
                from orchestrator.Core.interrupted_build import discard_now
                left = discard_now(build_temp, cleanup)
                if left:
                    self.logger.warning(f"{len(left)} items of the build's working folder stayed.")
            return True
        except Exception: return False
        finally:
            # Pollers wait for a terminal state; cleanup after a failure must not hide it.
            if previous.value in TERMINAL_STATES:
                progress.status = previous
    
    def _cleanup_runner(self, image: Optional[str], build_temp: Path):
        """The clean-up container of a build folder (interrupted_build.run_cleanup) as a call, or None without an
        engine or an image: the stage account makes what it wrote removable, nothing else."""
        if not image or self.docker_client is None or not self._get_conf("build_sandbox", True):
            return None
        from orchestrator.utils.docker_engine import engine_name
        from orchestrator.utils.sandbox import runner_ids
        try:   # by its id: the per-build name is dropped right after (_keep_as_last_build)
            image = str(getattr(self._docker().images.get(image), "id", "") or image)
        except Exception:  # noqa: BLE001 - the name still works while it exists
            pass

        def run():
            try:
                return interrupted_build.run_cleanup(self.docker_client, image, runner_ids(self.docker_client)[1],
                                                     build_temp, Path(self.cache_dir),
                                                     engine=engine_name(self.docker_client) or "docker")
            except Exception as e:  # noqa: BLE001 - the deletion reports what stays; this says why
                return f"The clean-up container could not run: {e}"
        return run

    def _keep_or_discard(self, config: BuildConfiguration, prog: "BuildProgress") -> None:
        """After a failure or a Cancel: a build with finished stages keeps its folder (the person decides to continue
        it or delete what it left); any other build's folder goes at once."""
        kept = interrupted_build.kept_build(Path(self.cache_dir), config.build_id, ending=True)
        if kept is not None:
            prog.resumable = True
            prog.add_warning(interrupted_build.KEPT_WARNING.format(done=kept.done_text()))
            self._audit_build(config, "interrupted_build", "kept", kept.label)
        try:
            self.cleanup_build(config.build_id, keep_folder=kept is not None)
        except Exception:
            pass

    def _execute_build(self, config: BuildConfiguration):
        """Main execution flow running in worker thread."""
        bid = config.build_id
        prog = self._builds[bid]
        outcome = BuildStatus.FAILED
        self._sweep_dead_containers()
        try:
            outcome = self._execute_build_stages(config, prog)
        finally:
            # A generated module's mark is written before the outcome is visible, so a poller that sees the build
            # ended reads the module's state after it.
            if prog.status != BuildStatus.CANCELLED:
                try:
                    self._mark_module(config, prog, outcome)
                except Exception as e:  # noqa: BLE001 - the outcome stands; only the module's mark is missing
                    self.logger.warning(f"Build {bid}: the module's build test was not recorded: {e}")
            if prog.log_file is not None:   # whole before the outcome is visible
                prog.log_file.finish()
            folder = self.cache_dir / "builds" / bid
            if folder.is_dir():   # kept for the person's decision: nobody runs it any more
                try:
                    interrupted_build.note_owner(folder, running=False)
                except OSError as e:
                    self.logger.warning(f"Build {bid}: its folder still names this program as running it: {e}")
            # The outcome becomes visible together with the free slot, so a poller that sees it can submit
            # its next build right away. A cancel is never undone. The record names the outcome before the slot is
            # free: a poller that sees the build ended reads its record next.
            with self._lock:
                if prog.status != BuildStatus.CANCELLED:
                    prog.status = outcome
                prog.end_reason = self._end_reason_of(prog)
                prog.end_time = prog.end_time or datetime.now()
                self._save_record(bid, ended=True)
                self._running.discard(bid)
                self._settled.discard(bid)
                self.__dict__.get("_meters", {}).pop(bid, None)

    def _built_ports(self, config: BuildConfiguration, info: Mapping[str, Any]) -> List[Dict[str, str]]:
        """The variants of Ditto's archive whose fork's changes this build's board programs were built with
        (module_test.built_ports): by the patches the target stage wrote into build_info.json."""
        if not info.get("llama_cpp_patches"):
            return []
        from orchestrator.Core.module_test import built_ports
        try:
            folder = self.resolve_target_dir(config.target_arch)
            return built_ports(folder, info["llama_cpp_patches"], info.get("llama_cpp")) if folder else []
        except (OSError, ValueError) as e:   # the target's folder is gone: the build stands, nothing is learnt
            self.logger.warning(f"Build {config.build_id}: its patches could not be looked up: {e}")
            return []

    def _mark_module(self, config: BuildConfiguration, prog: "BuildProgress", outcome: "BuildStatus") -> None:
        """A generated module's build test (Core/module_test.py): a completed build (its target stage passed, the
        board package made) marks it tested; a failure in the module's own part marks it for rework with this build's
        log. A shipped target gets no record; a record that cannot be written never changes the build's outcome."""
        passed = outcome == BuildStatus.COMPLETED
        if not passed and not (outcome == BuildStatus.FAILED and prog.failed_in_module):
            return
        from orchestrator.Core.module_test import safe_record_build
        try:
            folder = self.resolve_target_dir(config.target_arch) if TARGET_ID.fullmatch(config.target_arch or "") \
                else None
        except Exception:  # noqa: BLE001 - the target's folder is gone: nothing to mark
            folder = None
        record = getattr(prog, "end_record", None)
        stage = getattr(record, "stage", None)
        settings = {"model": config.model_source, "format": getattr(config.target_format, "value", None),
                    "quantization": config.quantization, "board": config.target_board}
        done = safe_record_build(folder, build_id=config.build_id, passed=passed, request_id=config.request_id,
                                 stage=stage if stage and stage != "-" else prog.failed_step,
                                 error=prog.errors[-1] if prog.errors else "", log=prog.logs,
                                 target_sha256=config.target_pack_sha256, settings=settings)
        if done is not None:
            prog.add_log(f"Module {config.target_arch}: " + ("marked tested by this build." if passed else
                         "marked for rework; its repair starts from its files and this build's log."))

    @staticmethod
    def _end_reason_of(prog: "BuildProgress") -> str:
        """The build's one end reason (Core/build_end.py): cancelled for a cancel, done only for a completed build, a
        time limit's kind (soft_cap, idle) when one stopped it, else failed."""
        if prog.status == BuildStatus.CANCELLED:
            return "cancelled"
        if prog.status == BuildStatus.COMPLETED:
            return "done"
        return prog.end_reason if prog.end_reason in ("soft_cap", "idle") else "failed"

    def _execute_build_stages(self, config: BuildConfiguration, prog: "BuildProgress") -> "BuildStatus":
        """Runs the stages and returns the outcome; _execute_build publishes it."""
        bid = config.build_id
        try:
            self._enter_stage(prog, BuildStatus.PREPARING)
            self._resolve_dataset(config, prog)
            
            # 1. Resolve the target's folder (id or folder name; a plain name: no separators, no '..')
            if not TARGET_ID.fullmatch(config.target_arch or ""):
                raise ValueError(f"Invalid target name {config.target_arch!r}.")
            target_path = self.resolve_target_dir(config.target_arch)
            if target_path is None:
                raise FileNotFoundError(f"Target {config.target_arch} not found in {self.targets_dir}")

            self._record_target(config, prog, target_path)

            # 2. Prepare Environment
            self._prepare_build_environment(config, prog, target_path)
            # what lands here counts against the build's disk reservation (ReservationLedger.landed)
            self._report_landed(config, self.cache_dir / "builds" / bid, self._staging_root(config))
            self._stage_dataset(config, prog)
            
            # 3. Generate Dockerfile
            df_path = self._generate_dockerfile(config, prog, target_path)
            
            # 4. Build Docker Image
            image = self._build_docker_image(config, prog, df_path)
            image_id = getattr(image, "id", None)
            config.toolchain_image = image_id if isinstance(image_id, str) and IMAGE_ID.fullmatch(image_id) else None
            self._check_cancelled(prog)

            # 4a. Make the model available inside the containers
            staged = self._stage_model(config, prog)
            self._report_landed(config)
            self._check_cancelled(prog)
            # 4b. A given importance matrix (a file, or one from Hugging Face): checked, copied, used instead of the
            #     importance-matrix job (Core/build_large.py)
            given_imatrix = config.target_format == ModelFormat.GGUF and self._stage_given_imatrix(config, prog)
            
            # 5. Security Scan
            self._scan_image_security(image.tags[0], prog, build_id=bid,
                                      timeout=config.build_timeout or self.default_timeout)
            self._check_cancelled(prog)
            
            # 5a. Importance matrix: a llama.cpp (GGUF) concept. Other formats use the dataset directly.
            if config.use_imatrix and config.target_format != ModelFormat.GGUF:
                prog.add_warning(f"IMatrix applies to GGUF only; ignored for {config.target_format.value}.")
            elif config.use_imatrix and not given_imatrix:
                if config.dataset_path and os.path.exists(config.dataset_path):
                    self._generate_imatrix(config, prog, image, target_path, staged)
                else:
                    prog.add_warning("IMatrix requested but no dataset found. Skipping IMatrix generation.")
            
            # 6. Run Build Modules (Main Conversion/Quantization), or the tuning job of a tuning run
            if config.tuning:
                self._execute_tuning(config, prog, image, target_path, staged)
            else:
                self._execute_build_modules(config, prog, image, target_path, staged)
            
            # 7./8. Artifacts, manifest and golden ZIP are staged next to the output folder. They reach it
            # (and the deployment listings) only once the build can no longer be cancelled.
            self._enter_stage(prog, BuildStatus.PACKAGING)
            self._extract_artifacts(config, prog)
            self._report_landed(config)
            self._create_golden_artifact(config, prog)
            self._report_landed(config)  # the last count: publishing moves files, cleanup only frees space
            # 8a. The F16 intermediate this build converted, kept for the next build of the same model
            self._keep_f16(config, prog)

            # 9. Cleanup, before the outcome is settled: a cancel meanwhile still discards the staged files.
            if config.cleanup_after_build:
                self.cleanup_build(bid)

            self._settle(prog)
            self._publish_artifacts(config, prog)
            prog.end_time = datetime.now()
            prog.progress_percent = 100
            return BuildStatus.COMPLETED
            
        except BuildCancelled:
            return self._end_cancelled(config, prog)
        except Exception as e:
            with self._lock:
                cancelled = prog.status == BuildStatus.CANCELLED
                if not cancelled:
                    self._settled.add(bid)  # failed: a cancel now would only hide the error
            if cancelled:
                # Stopping the container makes the stage fail; that is the cancellation, not an error.
                return self._end_cancelled(config, prog)
            self._discard_staged(config, prog)
            prog.end_time = datetime.now()
            from orchestrator.Core.build_end import reason_of_timeout
            prog.end_reason = reason_of_timeout(e) or "failed"
            disk_full = self._disk_full_text(e)
            prog.add_error(disk_full or str(e))
            if not disk_full:
                from orchestrator.Core.module_test import module_failure
                prog.failed_step = prog.current_stage
                prog.failed_in_module = module_failure(prog.current_stage, prog.end_reason,
                                                       "\n".join(prog.logs[-400:]))
            step = prog.failed_step or prog.current_stage or "?"
            self.logger.error(f"Build {bid} failed in {step}: {e}", exc_info=True, extra={"step": step})
            self._keep_or_discard(config, prog)
            return BuildStatus.FAILED

    def _disk_full_text(self, error: BaseException) -> Optional[str]:
        """A full disk (ENOSPC, EDQUOT, or the message a tool printed) as reason insufficient_resources with the free
        space of the build's folders, by label (G40); None for any other error (disk_plan.disk_full_text)."""
        from orchestrator.Core.disk_plan import disk_full_text
        output = self.base_dir / Path(str(self._get_conf("output_dir", "output"))).expanduser()
        builds = Path(getattr(self, "build_dir", output))
        folders = {"cache": Path(self.cache_dir), "output": output, **({"builds": builds} if builds != output else {})}
        return disk_full_text(error, folders)

    def _end_cancelled(self, config: BuildConfiguration, prog: "BuildProgress") -> "BuildStatus":
        self._discard_staged(config, prog)
        prog.end_time = datetime.now()
        self._keep_or_discard(config, prog)
        return BuildStatus.CANCELLED

    def _record_target(self, config: BuildConfiguration, progress: BuildProgress, target_path: Path):
        """Notes which target content the build used, for build_info.json and recipes. A community target the
        signed index revoked is not built; one imported from a file without an index entry gets a warning."""
        from orchestrator.Core.community_manager import build_trust_check, installed_digest
        from orchestrator.Core.community_pack import PackError
        state = getattr(self.config, "user_state_dir", None)
        warning = build_trust_check(target_path, Path(state) / "community" if state else None)
        if warning:
            progress.add_warning(warning)
        try:
            # the installed pack's own digest where this file system dropped its modes (Windows), so a recipe made
            # here binds to the same target as one made elsewhere
            config.target_pack_sha256 = installed_digest(target_path)
        except (PackError, OSError) as e:
            progress.add_warning(f"Target fingerprint not recorded, so this build cannot become a recipe: {e}")
        recipe = getattr(config, "recipe", None)
        if recipe:
            self._compare_recipe_target(config, recipe, progress, target_path)
        try:
            meta = yaml.safe_load((target_path / "target.yml").read_text(encoding="utf-8")) or {}
            version = (meta.get("metadata") or {}).get("version")
            config.target_version = str(version) if version else None
        except (OSError, yaml.YAMLError, AttributeError):
            config.target_version = None

    @staticmethod
    def _compare_recipe_target(config: BuildConfiguration, recipe: Dict[str, Any], progress: BuildProgress,
                               target_path: Path) -> None:
        """A recipe build: whether the target folder holds the content the recipe names (community_manager.same_content,
        the rule of every recipe check). A different target is a warning, never a refusal."""
        from orchestrator.Core.community_manager import same_content
        from orchestrator.Core.community_pack import PackError
        try:
            same = same_content(target_path, recipe.get("target_sha256"))
        except (PackError, OSError):
            same = False
        recipe["target"] = "same" if same else "different"
        if not same:
            version = recipe.get("target_version")
            progress.add_warning(f"The installed target's files differ from the ones the recipe "
                                 f"{recipe.get('id')} was made with ({config.target_arch}"
                                 f"{f' version {version}' if version else ''}); the result may differ from the "
                                 "recipe's reference.")

    @staticmethod
    def _recipe_outcome(config: BuildConfiguration, primary: Optional[Dict[str, Any]],
                        progress: Optional[BuildProgress]) -> Dict[str, Any]:
        """build_info.json's "recipe" of a recipe build: id, digest, author, the changed variables, the target (same or
        different) and `reproduced`: after a build that changed no variable on the recipe's target, whether the primary
        artifact's sha256 is one of the recipe's reference results (a warning names both framework versions and
        toolchain images when it is not); None when there is nothing to compare."""
        recipe = config.recipe or {}
        results = [r for r in recipe.get("results") or [] if isinstance(r, dict)]
        reproduced: Optional[bool] = None
        if not recipe.get("changed") and recipe.get("target") == "same" and results and primary is not None:
            reproduced = any(digest_matches(primary["sha256"], r.get("sha256") or "") for r in results)
            if not reproduced and progress is not None:
                ref = results[0]
                progress.add_warning(
                    f"The build did not reproduce the recipe {recipe.get('id')}: {primary['file']} has sha256 "
                    f"{primary['sha256'][:16]}..., the recipe's {ref.get('file')} {str(ref.get('sha256'))[:16]}... "
                    f"(made with framework {ref.get('lcf_version')}, toolchain image "
                    f"{ref.get('toolchain_image') or 'not recorded'}; this build: framework {__version__}, "
                    f"toolchain image {config.toolchain_image or 'not recorded'}).")
        return {"id": recipe.get("id"), "sha256": recipe.get("sha256"), "author": recipe.get("author"),
                "changed": list(recipe.get("changed") or []), "target": recipe.get("target") or "unknown",
                "reproduced": reproduced, "reference": [r.get("sha256") for r in results]}

    def _validate_build_config(self, config: BuildConfiguration):
        if not config.build_id or not config.model_source or not config.output_dir:
            raise ValidationError("Missing required build config (ID, Source, or Output)")

    @log_performance("BuildEngine", BUILD_STEP_MS, step="build step environment")
    def _prepare_build_environment(self, config: BuildConfiguration, progress: BuildProgress, target_path: Path):
        progress.current_stage = "Preparing env"
        progress.progress_percent = 10
        progress.add_log(f"Preparing build environment for {config.target_arch}")
        
        build_temp = self.cache_dir / "builds" / config.build_id
        ensure_directory(build_temp)
        for d in ["output", "logs", "imatrix"]: ensure_directory(build_temp / d)
        # Mounted into every stage container: it must exist (and belong to the user) before Docker sees it.
        ensure_directory(self.cache_dir / "models")
        
        interrupted_build.note_owner(build_temp, running=True)
        # Dump config for debugging
        with open(build_temp / "build_config.json", 'w') as f:
            json.dump(asdict(config), f, indent=2, default=str)

    @log_performance("BuildEngine", BUILD_STEP_MS, step="build step dockerfile")
    def _generate_dockerfile(self, config: BuildConfiguration, progress: BuildProgress, target_path: Path) -> Path:
        progress.current_stage = "Generating Dockerfile"
        progress.progress_percent = 20
        
        build_temp = self.cache_dir / "builds" / config.build_id
        src_df_name = "Dockerfile.gpu" if config.use_gpu else "Dockerfile"

        # The Dockerfile COPYs modules/, scripts/ and docker/entrypoint.sh relative to its context.
        df_path = stage_build_context(target_path, self.base_dir, build_temp / "context", src_df_name)
        progress.add_log(f"Using Dockerfile from {target_path.name}, build context: {df_path.parent}")
        
        if config.enable_hadolint: 
            self._validate_dockerfile_hadolint(df_path, progress)
            
        return df_path

    # At most this many hadolint findings become progress warnings; every finding is in the build log.
    HADOLINT_WARNINGS = 10

    def _validate_dockerfile_hadolint(self, path: Path, prog: BuildProgress):
        """hadolint on the build's Dockerfile, advisory: the build goes on whatever it says (no setting makes the
        check stop a build). Tells apart hadolint not installed (a note on how to get it), findings (each one in the
        build log and as a progress warning) and no findings; a run without a result is said plainly too (round 23,
        item 4: before, every outcome was "skipped" and the findings were thrown away)."""
        from orchestrator.utils.hadolint import INSTALL_HINT, RULES_URL, run_hadolint
        name = path.name
        try:
            result = run_hadolint(path)
        except Exception as e:  # noqa: BLE001 - the check never stops a build
            prog.add_warning(f"Dockerfile check (hadolint) did not run: {e}. The check is advisory; the build goes on.")
            return
        if result.outcome == "missing":
            prog.add_log(f"Dockerfile check skipped: hadolint is not installed on this computer. The check is "
                         f"advisory; the build goes on. {INSTALL_HINT}")
        elif result.outcome == "passed":
            prog.add_log(f"Dockerfile check (hadolint): no findings in {name}.")
        elif result.outcome == "findings":
            prog.add_log(f"Dockerfile check (hadolint): {len(result.findings)} finding(s) in {name} "
                         f"({result.counts()}). The check is advisory; the build goes on. The rules are explained "
                         f"at {RULES_URL}.", "WARNING")
            for n, finding in enumerate(result.findings):
                text = f"hadolint, {name}: {finding.plain()}"
                if n < self.HADOLINT_WARNINGS:
                    prog.add_warning(text)
                else:
                    prog.add_log(text, "WARNING")
            if len(result.findings) > self.HADOLINT_WARNINGS:
                prog.add_warning(f"hadolint: {len(result.findings) - self.HADOLINT_WARNINGS} more finding(s) in "
                                 f"{name}, all in the build log.")
        else:
            prog.add_warning(f"Dockerfile check (hadolint) gave no result for {name}: {result.detail}. The check is "
                             "advisory; the build goes on.")

    @log_performance("BuildEngine", BUILD_STEP_MS, step="build step image")
    def _build_docker_image(self, config: BuildConfiguration, progress: BuildProgress, path: Path) -> Image:
        progress.current_stage = "Building Image"
        progress.progress_percent = 40
        
        tag = f"llm-framework/{config.target_arch.lower()}:{config.build_id.lower()}"
        context = path.parent
        rel_df = path.name

        progress.add_log(f"Building Docker Image: {tag}")
        
        try:
            buildargs, labels = self.image_labels(config, progress, path)
            self._build_images[config.build_id] = tag
            # The override's check pinned these in offline mode; they still hold when offline mode was switched off
            # since that check: no proxy, only the checked local addresses.
            hosts = self._repo_hosts.pop(config.build_id, None)
            if hosts is not None:   # offline mode with the override: no proxy, which would resolve the name itself
                buildargs.update(OFFLINE_NO_PROXY_ARGS)
            from orchestrator.utils.locality import offline_mode
            if offline_mode(self.config):
                # The image built earlier from the same settings, else a build from local sources only (round 36):
                # the plan judges every source before anything slow and stops naming the ones that are not local.
                earlier = self._earlier_image(config, progress, tag, labels[INPUTS_LABEL])
                if earlier is not None:
                    return earlier
                self._take_image_files(config, progress, path, online=False)
                self._stage_vendor_files(config, progress, path)
                plan = self._offline_build_plan(config, progress, path)
                buildargs.update(plan.build_args)
                buildargs.update(OFFLINE_NO_PROXY_ARGS)
                hosts = list(dict.fromkeys((hosts or []) + plan.hosts)) or None
                offline_build = True
            else:
                self._take_image_files(config, progress, path, online=True)
                self._stage_vendor_files(config, progress, path)
                offline_build = False
            if engine_name(self.docker_client) == "podman":
                progress.add_log("Podman builds the image (its builder buildah, through its Docker-compatible "
                                 "interface); BuildKit is not used.")
            use_buildkit = self._buildkit_available()
            if use_buildkit and offline_build and self._buildx_driver() != "docker":
                # A buildx builder of another driver (docker-container, remote, kubernetes) runs BuildKit apart from
                # the Docker daemon: it sees none of the images on this computer and none of the daemon's registry
                # mirrors and pulls every base image from its registry itself. The daemon's own builder builds from
                # the images the plan found here.
                use_buildkit = False
                progress.add_log("Offline mode: the current docker buildx builder does not use the Docker daemon's "
                                 "images, so the Docker daemon's own builder builds the image.")
            if use_buildkit:
                self._build_with_buildkit(tag, path, buildargs, progress, labels, **({"hosts": hosts} if hosts else {}))
            else:
                resp = self._docker().api.build(
                    path=str(context),
                    dockerfile=str(rel_df),
                    tag=tag,
                    buildargs=buildargs,
                    labels=labels,
                    decode=True,
                    **({"extra_hosts": [h.replace("=[", ":", 1)[:-1] if "=[" in h else h for h in hosts]}
                       if hosts else {})
                )
                for chunk in resp:
                    if 'stream' in chunk:
                        line = chunk['stream'].strip()
                        if line: progress.add_log(f"BUILD: {line}")
                    if 'error' in chunk:
                        raise RuntimeError(chunk['error'])

            return self._docker().images.get(tag)

        except OfflineImageMissing:
            raise
        except Exception as e:
            raise RuntimeError(f"Image build failed: {e}\n{self._log_tail(progress, 'BUILD: ')}")

    def image_labels(self, config: BuildConfiguration, progress: BuildProgress,
                     path: Path) -> Tuple[Dict[str, str], Dict[str, str]]:
        """(build arguments, labels) of the build container image of `config` from the Dockerfile `path`: the build
        jobs, the build's own arguments (never the pinned ones), the llama.cpp pin and recipe plan, and the labels
        IMAGE_LABEL and INPUTS_LABEL. The user id is not one of them: the stage containers run as the host user (the
        sandbox's --user, or the entrypoint's PUID/PGID mapping), so the image holds no host user id. The image build uses them, and an import checks a file against them
        (Core/build_image.expected_labels): the one computation of what a build here looks for."""
        from orchestrator.runtime.build.host_tools import PINNED_BUILD_ARGS
        buildargs: Dict[str, str] = {}
        build_jobs = int(self._get_conf("build_jobs", 0) or 0)
        if build_jobs > 0:
            buildargs["BUILD_JOBS"] = str(build_jobs)  # lowered by self-healing after an OOM
        given = dict(getattr(config, "build_args", None) or {})
        pinned = sorted(set(given) & set(PINNED_BUILD_ARGS))
        if pinned:
            progress.add_warning(f"Build arguments {', '.join(pinned)} come only from the llama.cpp pin and the "
                                 "build recipe; the values given for this build are not used.")
        buildargs.update({k: v for k, v in given.items() if k not in PINNED_BUILD_ARGS})
        buildargs.update(self._llama_cpp_args(config, progress, path))
        labels = {IMAGE_LABEL: config.target_arch, INPUTS_LABEL: self._image_inputs(config, path, buildargs)}
        return buildargs, labels

    def _offline_build_plan(self, config: BuildConfiguration, progress: BuildProgress, dockerfile: Path):
        """Offline mode without an image of the same settings: the plan of a build from local sources only
        (Core/build_image.offline_plan). A source that is not local stops the build here, before anything is pulled,
        fetched or built (OfflineImageMissing naming each one and how to provide it); otherwise the local copy of
        llama.cpp is staged into the build context when the plan uses it, and the plan is returned."""
        from orchestrator.Core.build_image import offline_plan, stage_llama_copy, stop_text
        from orchestrator.Core.build_preload import preload_sources, stage
        try:
            text = dockerfile.read_text(encoding="utf-8", errors="replace")
        except OSError:
            text = ""
        overrides = self._repo_overrides()
        state = getattr(self.config, "user_state_dir", None)
        folder = self.resolve_target_dir(config.target_arch)
        preload = preload_sources(state, config.target_arch, folder, text, bool(config.use_gpu)) \
            if folder is not None else None
        plan = offline_plan(text, self.config, self.docker_client, state_dir=state,
                            llama_repo=overrides.get("LLAMA_CPP_REPO_OVERRIDE") or None, preload=preload)
        for line in plan.lines(person=False):
            progress.add_log(f"Offline image plan: {line}")
        if not plan.ready:
            raise OfflineImageMissing(stop_text(config.target_arch, plan))
        self._pull_mirrored_bases(config, plan, progress)
        if plan.llama_copy is not None:
            stage_llama_copy(plan.llama_copy, dockerfile.parent)
        if plan.preload_stage:
            stage(dockerfile.parent, plan)
            progress.add_log("Offline mode: the sources the build's preload brought are in the build context.")
        progress.add_log(f"Offline mode: building the image of {config.target_arch} from local sources only (every "
                         "source is on this computer or in your own network; no proxy).")
        return plan

    def _take_image_files(self, config: BuildConfiguration, progress: BuildProgress, dockerfile: Path, *,
                          online: bool) -> None:
        """The files the target's template takes from source images (template_variables.source_images) into the build
        context: from the person's cache, and online the missing ones read from the image's registry (its layers read,
        nothing run, the rest of the image discarded; Core/build_preload.image_files). Offline, a file not in the cache
        is a source the offline plan names."""
        from orchestrator.Core.build_preload import image_files
        folder = self.resolve_target_dir(config.target_arch)
        state = getattr(self.config, "user_state_dir", None)
        if folder is None or state is None:
            return
        image_files(state, folder, dockerfile.parent, online=online, log=progress.add_log)

    def _stage_vendor_files(self, config: BuildConfiguration, progress: BuildProgress, dockerfile: Path) -> None:
        """The vendor files the target's template variables name for its build image (a `dest`), from the person's own
        vendor store into the build context's image files, each checked by its sha256 (Core/vendor_files.stage). They
        may not be passed on, so a missing one stops the build before anything is built and names the person's fetch
        under its licence; nothing of them leaves this computer."""
        from orchestrator.Core.vendor_files import stage
        folder = self.resolve_target_dir(config.target_arch)
        if folder is None:
            return
        stage(getattr(self.config, "user_state_dir", None), folder, dockerfile.parent, log=progress.add_log)

    def _pull_mirrored_bases(self, config: BuildConfiguration, plan: Any, progress: BuildProgress) -> None:
        """Offline mode: each Docker Hub base image the plan takes through a registry mirror of the Docker daemon in the
        own network is pulled from that mirror's own address before the build (Core/build_image.pull_from_mirror). A
        pull through the daemon's mirror setting falls back to Docker Hub on the internet when the mirror fails; this
        one cannot. A mirror that does not provide the image stops the build before anything is built, naming the
        image only (labels: never the mirror's address)."""
        from orchestrator.Core.build_image import pull_from_mirror
        for ref, mirror in getattr(plan, "mirror_pulls", None) or ():
            self._check_cancelled(progress)
            try:
                pull_from_mirror(self.docker_client, ref, mirror)
            except Exception as e:  # noqa: BLE001 - the engine's error names the mirror: the person's log only
                self.logger.warning(f"Offline mode: pulling {ref} from the registry mirror failed: {e}")
                raise OfflineImageMissing(
                    f"Offline mode is on, and the base image {ref} of the target {config.target_arch} could not be "
                    "pulled from the Docker daemon's registry mirror in your own network (it does not provide the "
                    "image, is not reachable, or, as an http mirror, is not among the daemon's insecure-registries). "
                    "Nothing was built. Bring the image onto this computer, fix the mirror, or import a build "
                    "container image exported on another computer.") from None
            progress.add_log(f"Offline mode: base image {ref} pulled from the registry mirror in your own network.")

    def _buildx_driver(self) -> str:
        """The driver of the current docker buildx builder ("docker", "docker-container", "remote", ...; "" when it
        cannot be told)."""
        try:
            out = subprocess.run(["docker", "buildx", "inspect"], capture_output=True, text=True, timeout=30,
                                 stdin=subprocess.DEVNULL, errors="replace").stdout
        except Exception:  # noqa: BLE001 - no answer: not known
            return ""
        found = re.search(r"^Driver:\s*(\S+)", out or "", re.MULTILINE)
        return found.group(1).strip().lower() if found else ""

    # The folders of the build context the Dockerfile copies into the image (utils/build_context.stage_build_context:
    # the target's modules/ and scripts/ and the framework's docker/entrypoint.sh). sources/ is not one of them: it only
    # holds the local llama.cpp copy of an offline build, which is the pinned commit (LLAMA_CPP_COMMIT, checked by the
    # Dockerfile), so where llama.cpp comes from never changes the image's inputs.
    CONTEXT_COPIES = ("modules", "scripts", "docker")

    @classmethod
    def _image_inputs(cls, config: BuildConfiguration, dockerfile: Path, buildargs: Dict[str, str]) -> str:
        """One sha256 of what the build container image is built from (INPUTS_LABEL): the target, its folder's content
        digest, the Dockerfile, the build arguments and every file the build context copies into the image
        (CONTEXT_COPIES, by its path in the context and its content), so an offline build never takes an image built
        from older copies of those files. The arguments that only say where sources come from (SOURCE_ONLY_ARGS: the
        apt and pip mirrors, the local llama.cpp copy) and the proxy settings are not part of it: an image built online
        is found offline and the other way round; nor are the ones that only say how this computer builds
        (MACHINE_ONLY_ARGS: user and group id, build jobs, the llama.cpp fetch address), so an image exported on one
        computer is found on another."""
        from orchestrator.utils.helpers import sha256_file
        try:
            text = dockerfile.read_text(encoding="utf-8", errors="replace")
        except OSError:
            text = ""
        context = dockerfile.parent
        files = []
        for sub in cls.CONTEXT_COPIES:
            root = context / sub
            if not root.is_dir():
                continue
            for path in sorted(p for p in root.rglob("*") if p.is_file() and not p.is_symlink()):
                try:
                    files.append((path.relative_to(context).as_posix(), sha256_file(path)))
                except OSError:
                    files.append((path.relative_to(context).as_posix(), "unreadable"))
        data = {"target": getattr(config, "target_arch", ""), "pack": getattr(config, "target_pack_sha256", "") or "",
                "dockerfile": hashlib.sha256(text.encode("utf-8")).hexdigest(),
                "args": sorted((str(k), str(v)) for k, v in buildargs.items()
                               if k not in SOURCE_ONLY_ARGS and k not in MACHINE_ONLY_ARGS),
                "context": files}
        return hashlib.sha256(json.dumps(data, sort_keys=True).encode("utf-8")).hexdigest()

    def _earlier_image(self, config: BuildConfiguration, progress: BuildProgress, tag: str,
                       inputs: str) -> Optional[Image]:
        """The image of this target built earlier from exactly the same inputs (its INPUTS_LABEL), named for this
        build like a built one; None when there is none."""
        found = list(self._docker().images.list(
            filters={"label": [f"{IMAGE_LABEL}={config.target_arch}", f"{INPUTS_LABEL}={inputs}"]}) or [])
        if not found:
            return None
        image = max(found, key=lambda i: str((getattr(i, "attrs", None) or {}).get("Created") or ""))
        repository, name = tag.rsplit(":", 1)
        image.tag(repository, name)
        progress.add_log(f"Offline mode: using the image of {config.target_arch} built earlier from the same settings "
                         f"({getattr(image, 'short_id', '') or 'an image on this computer'}); nothing is pulled or "
                         "downloaded.")
        return self._docker().images.get(tag)

    def _llama_cpp_args(self, config: BuildConfiguration, progress: BuildProgress, dockerfile: Path) -> Dict[str, str]:
        """LLAMA_CPP_TAG and LLAMA_CPP_COMMIT from the pin, and LLAMA_CMAKE_ARGS from the build recipe's plan for the
        conversion tools (purpose host-tools) on this machine, when the target's Dockerfile takes it. The image runs
        on the build host, so the tools are tuned to the build host's probe (design 4.3). Without a usable probe the
        Dockerfile keeps its default, the fixed x86-64 baseline. Options typed into the module wizard or proposed by
        an AI never reach this: only the recipe's plan does."""
        from orchestrator.runtime.build.host_tools import dockerfile_base, dockerfile_takes_cmake_args, host_tools
        source = pinned_source()
        if not source:
            raise RuntimeError("No llama.cpp pin: llama_cpp.source in configs/llama_runtime.yml is missing or broken")
        setting = str(self._get_conf("llama_cpp_version", "") or "").strip()
        if setting and setting != source["tag"]:
            progress.add_warning(f"The setting llama_cpp_version ({setting}) is not the llama.cpp pin "
                                 f"({source['tag']}): target images build the pinned commit {source['commit'][:12]}. "
                                 "Another llama.cpp version is a change of the pin in configs/llama_runtime.yml.")
        args = {"LLAMA_CPP_TAG": source["tag"], "LLAMA_CPP_COMMIT": source["commit"]}
        try:
            text = dockerfile.read_text(encoding="utf-8", errors="replace")
        except OSError:
            text = ""
        repo = self._llama_cpp_repo(progress) if LLAMA_REPO_ARG.search(text) else None
        if repo:
            args["LLAMA_CPP_REPO"] = repo
        if not dockerfile_takes_cmake_args(text):
            progress.add_log("The target's Dockerfile takes no LLAMA_CMAKE_ARGS: its llama.cpp build, if it has one, "
                             "does not follow the build recipe.")
            config.llama_cpp_tools = {"tag": source["tag"], "commit": source["commit"], "tuning": "not-recipe"}
            return args
        profile, why = self._build_host_profile(progress)
        try:
            from orchestrator.runtime.catalog import load_catalog
            catalog = load_catalog()
        except Exception as e:  # a broken catalog leaves the Dockerfile's baseline; the pin above still applies
            self.logger.warning(f"Runtime catalog not readable: {e}")
            catalog = None
        tools = host_tools(profile, pin=source, catalog=catalog, base_image=dockerfile_base(text),
                           why_no_profile=why)
        progress.add_log(tools.reason)
        for note in tools.notes:
            progress.add_log(f"llama.cpp plan: {note}")
        config.llama_cpp_tools = tools.record()
        args.update(tools.build_args())
        return args

    def _llama_cpp_repo(self, progress: BuildProgress) -> Optional[str]:
        """Where the target image fetches the pinned llama.cpp commit from: the source_repositories override of
        llama.cpp (LLAMA_CPP_REPO_OVERRIDE, e.g. a mirror inside a company network) when it is an https address
        without a user name, password, token or query (a build argument is visible in the image's history), else
        None (upstream). The image still fetches the pinned commit and stops unless `git rev-parse HEAD` gives it
        back, so a mirror changes where the source comes from, never which source it is."""
        url = self._repo_overrides().get("LLAMA_CPP_REPO_OVERRIDE", "")
        if not url:
            return None
        from orchestrator.Core.settings_view import shown_repo_url, url_credential
        shown = shown_repo_url(url)
        self._offline_idn_refusal(url)   # offline mode: an international name only in its xn-- form (round 26 g)
        if url_credential(url) or not LLAMA_REPO_URL.fullmatch(url):
            progress.add_warning(f"The llama.cpp repository override {shown} is not used for the image: only an https "
                                 "address without a user name, password, token or query is; the image fetches the "
                                 "pinned commit from upstream.")
            return None
        self._offline_repo_hosts(url, progress)   # offline mode: only from the own network, pinned
        progress.add_log(f"llama.cpp source: the pinned commit from the repository override {shown} (the image "
                         "checks that it is the pinned commit).")
        return url

    def _offline_idn_refusal(self, url: str) -> None:
        """Offline mode: an override whose host is an international name stops the build with the plain text that asks
        for its xn-- form (runtime/build/source.idn_refusal), before the address check would fall back to upstream."""
        from orchestrator.utils.locality import offline_mode
        if not offline_mode(self.config):
            return
        from urllib.parse import urlsplit

        from orchestrator.runtime.build.source import idn_refusal
        try:
            host = urlsplit(url).hostname or ""
        except ValueError:
            return
        refused = idn_refusal(host, "the llama.cpp repository override (LLAMA_CPP_REPO_OVERRIDE)")
        if refused:
            raise RuntimeError(refused)

    def _offline_repo_hosts(self, url: str, progress: BuildProgress) -> None:
        """Offline mode (round 24 L-NET, round 26 f): the llama.cpp repository override must be a mirror in the person's
        own network, judged and pinned as the pinned source from a mirror is (runtime/build/source.offline_reach: the
        locality rule with the opt-outs, an international name only in its xn-- form); a refusal stops the build with
        the plain text. The image build then resolves the mirror's name only to its checked local addresses (--add-host,
        extra_hosts) and gets no proxy (OFFLINE_NO_PROXY_ARGS). Online nothing changes."""
        from orchestrator.utils.locality import offline_mode
        if not offline_mode(self.config):
            return
        from orchestrator.runtime.build.source import SourceError, offline_reach
        try:
            pin = offline_reach(url, self.config, "the llama.cpp repository override (LLAMA_CPP_REPO_OVERRIDE)")
        except SourceError as e:
            raise RuntimeError(str(e)) from None
        from orchestrator.Core.build_image import add_host_entries
        # "HOST:PORT:ADDRESS[,ADDRESS...]" for a name (an address needs no pin), as --add-host entries
        self._repo_hosts[progress.build_id] = add_host_entries(pin)
        progress.add_log("Offline mode: the image fetches the pinned llama.cpp commit only from the checked local "
                         "addresses of the repository override, through no proxy.")

    def _build_host_profile(self, progress: BuildProgress) -> Tuple[Any, str]:
        """(profile, reason when there is none) of the machine whose CPU runs the image: a probe now (a fraction of a
        second), else this machine's stored profile. None when the Docker daemon is on another machine."""
        if self._docker_daemon_is_remote():
            return None, "the Docker daemon runs on another machine, which this machine's probe does not describe"
        try:
            from orchestrator.runtime.hardware import local_profile
            return local_profile(), ""
        except Exception as e:  # the stored profile is the fallback
            self.logger.debug(f"Hardware probe for the conversion tools failed: {e}")
        try:
            from orchestrator.runtime.profile import ProfileStore
            state = getattr(self.config, "user_state_dir", None)
            stored = (ProfileStore(state) if state else ProfileStore()).load_local()
        except Exception as e:
            self.logger.debug(f"Stored profile of this machine not readable: {e}")
            stored = None
        if stored is not None:
            progress.add_log("The hardware probe failed; the conversion tools follow this machine's stored profile.")
            return stored, ""
        return None, "the hardware probe of this machine failed and no profile of it is stored (llm-cli scan)"

    def _docker_daemon_is_remote(self) -> bool:
        """True when images are built by a Docker daemon on another machine (DOCKER_HOST or the client's address)."""
        host = os.environ.get("DOCKER_HOST", "").strip()
        if host and not host.startswith(("unix://", "npipe://")):
            return True
        base = str(getattr(getattr(self.docker_client, "api", None), "base_url", "") or "")
        return bool(base) and not base.startswith(("http+docker://localhost", "http+docker://localnpipe",
                                                   "http+unix://"))

    def _refuse_gpu_under_podman(self) -> None:
        """Docker's GPU request (DeviceRequests) passes the NVIDIA GPU into a build container; Podman's Docker-compatible
        interface drops it without a word. BuildService.start_build refuses such a build before it is queued; this
        stops one that got past it rather than letting it run on the CPU."""
        refusal = podman_refusal("gpu", engine_name(self.docker_client))
        if refusal:
            raise RuntimeError(refusal)

    def _buildkit_available(self) -> bool:
        """BuildKit (docker buildx) caches better than the legacy builder behind docker-py's api.build,
        which Docker deprecated; it is also what CI uses. Not under Podman: there 'docker buildx' is Podman's own
        builder (buildah) or Docker's CLI that expects BuildKit behind the API; images are built through Podman's API
        (buildah), which docker-py's api.build reaches."""
        if engine_name(self.docker_client) == "podman":
            return False
        if not shutil.which("docker"):
            return False
        try:
            subprocess.run(["docker", "buildx", "version"], capture_output=True, check=True, timeout=30)
            return True
        except Exception:
            return False

    def _build_with_buildkit(self, tag: str, dockerfile: Path, buildargs: Dict[str, str], progress: BuildProgress,
                             labels: Optional[Dict[str, str]] = None, hosts: Optional[List[str]] = None):
        """`hosts`: --add-host entries (offline mode: the checked local addresses of the llama.cpp mirror)."""
        cmd = ["docker", "buildx", "build", "--load", "--progress=plain", "-t", tag, "-f", str(dockerfile)]
        for entry in hosts or ():
            cmd += ["--add-host", entry]
        for key, value in buildargs.items():
            cmd += ["--build-arg", f"{key}={value}"]
        for key, value in (labels or {}).items():
            cmd += ["--label", f"{key}={value}"]
        cmd.append(str(dockerfile.parent))
        # stdin=DEVNULL: over stdio the MCP server's stdin is the protocol stream; a child must never read it (G25)
        proc = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                text=True, errors="replace")
        with self._lock:
            self._active_processes[progress.build_id] = proc  # cancel_build terminates it
        try:
            self._check_cancelled(progress)
            for line in proc.stdout or ():   # stdout=PIPE: always a stream
                line = line.rstrip()
                if line:
                    progress.add_log(f"BUILD: {line}")
            if proc.wait() != 0:
                self._check_cancelled(progress)
                raise RuntimeError(f"docker buildx build exited with code {proc.returncode}")
        finally:
            with self._lock:
                self._active_processes.pop(progress.build_id, None)
            if proc.poll() is None:
                proc.kill()

    @staticmethod
    def _log_tail(progress: BuildProgress, prefix: str, lines: int = 25) -> str:
        """The last log lines with the actual cause (e.g. 'No space left on device') for the user and self-healing."""
        tail = [l for l in progress.logs if prefix in l][-lines:]
        return "\n".join(tail)

    @log_performance("BuildEngine", BUILD_STEP_MS, step="build step security scan")
    def _scan_image_security(self, image_tag: str, progress: BuildProgress, build_id: Optional[str] = None,
                             timeout: Optional[int] = None):
        if not self._get_conf("enable_security_scan", True):
            progress.add_log("Security scan disabled (enable_security_scan=false).")
            return
        build_id = build_id or progress.build_id
        trivy_image = self._get_conf('image_trivy', "aquasec/trivy:0.75.0")
        # Offline mode (round 24 L-NET: only images on this computer or from a registry in the own network): a missing
        # scanner image would be pulled by containers.run, and Trivy would download its vulnerability database. So the
        # scanner runs without any network, with the database it already has, and its image is pulled only from a
        # registry the one locality rule counts as local (utils/image_ref.offline_pull_refusal, as for packages).
        from orchestrator.utils.locality import offline_mode
        offline = offline_mode(self.config)
        if offline and not self._image_here(trivy_image):
            from orchestrator.utils.image_ref import offline_pull_refusal
            if offline_pull_refusal(trivy_image, self.config):
                progress.add_warning(f"Security scan skipped: offline mode is on and the scanner image {trivy_image} "
                                     "is not on this computer; it would be pulled from a registry outside your own "
                                     "network. Run a build once with offline mode off; later scans use that image "
                                     "and its vulnerability database offline.")
                return
        progress.add_log(f"Scanning image {image_tag} for vulnerabilities...")
        container = None
        folder = None
        try:
            # The scanner never gets the Docker socket (whoever holds it is root on this computer): the image is saved
            # to an archive in a private folder, and Trivy reads only that file, read-only, without capabilities.
            folder, archive = self._save_image_for_scan(image_tag, progress, build_id)
            if archive is None:
                return
            scan_cmd = ["image", "--input", SCAN_ARCHIVE, "--exit-code", "1", "--severity", "HIGH,CRITICAL"]
            if offline:   # the database already in the trivy_cache volume; a missing one ends the scan with an error
                scan_cmd += ["--skip-db-update", "--skip-java-db-update", "--offline-scan"]

            # Detached and registered like the stage containers, so cancel_build can stop it.
            container = self._docker().containers.run(
                trivy_image,
                command=scan_cmd,
                volumes={
                    str(archive): {'bind': SCAN_ARCHIVE, 'mode': 'ro'},
                    'trivy_cache': {'bind': '/root/.cache/', 'mode': 'rw'}
                },
                cap_drop=["ALL"],
                security_opt=["no-new-privileges:true"],
                detach=True,
                **({"network_mode": "none"} if offline else {}),
            )
            with self._lock:
                self._active_containers[build_id] = container
            self._check_cancelled(progress)

            def pump():
                try:
                    for line in container.logs(stream=True, follow=True):
                        progress.add_log(f"TRIVY: {line.decode(errors='replace').strip()}")
                except Exception as e:  # the container may be removed while streaming
                    self.logger.debug(f"Scan log stream of {build_id} ended: {e}")

            reader = threading.Thread(target=pump, name=f"trivy-logs-{build_id}", daemon=True)
            reader.start()
            # A scan that hangs (e.g. on its database download) must not hold the build slot forever.
            timeout = timeout or self.default_timeout
            try:
                code = int(container.wait(timeout=timeout).get("StatusCode", 1))
            except Exception as e:
                self._check_cancelled(progress)
                if not _is_read_timeout(e):
                    raise
                try:
                    container.kill()
                except Exception:
                    pass
                progress.add_warning(f"Security scan did not finish within {timeout} s and was stopped "
                                     f"(setting build_timeout).")
                return
            reader.join(timeout=10)
            self._check_cancelled(progress)
            if code == 0:
                progress.add_log("Security scan passed.")
            elif code == 1:
                progress.add_warning("Security vulnerabilities found! Review logs above.")
            else:
                progress.add_warning(f"Security scan failed to run (exit code {code}).")
        except BuildCancelled:
            raise
        except Exception as e:
            self._check_cancelled(progress)
            # Docker and the file system name the archive's host path; build warnings reach AI clients too.
            from orchestrator.security.paths import label_paths
            progress.add_warning(f"Security scan failed to run: {label_paths(str(e), {str(self.cache_dir): 'cache'})}")
        finally:
            if container is not None:
                with self._lock:
                    if self._active_containers.get(build_id) is container:
                        self._active_containers.pop(build_id, None)
                try:
                    container.remove(force=True)
                except Exception:
                    pass
            if folder is not None:
                # The framework's own temporary copy of the image, made for this scan only (the image itself stays).
                remove_tree(folder)
                progress.add_log("Removed the temporary image archive of the scan.")

    def _image_here(self, reference: str) -> bool:
        """Whether the image is on this computer (a look-up in the engine, never a pull). An engine that cannot
        answer counts as no."""
        try:
            self._docker().images.get(reference)
            return True
        except Exception:  # noqa: BLE001 - docker.errors.ImageNotFound, or no answer from the engine
            return False

    def _save_image_for_scan(self, image_tag: str, progress: BuildProgress,
                             build_id: str) -> Tuple[Optional[Path], Optional[Path]]:
        """(private folder, archive): `docker save` of the image into a new folder only this user can open, inside the
        build's temporary folder. (None, None) when the cache disk has no room for it: the scan is skipped with a
        warning that says how much it needs."""
        import tempfile
        from orchestrator.Core.disk_plan import gb, low_disk_floor
        image = self._docker().images.get(image_tag)
        size = int((getattr(image, "attrs", None) or {}).get("Size") or 0)
        parent = self.cache_dir / "builds" / build_id
        parent.mkdir(parents=True, exist_ok=True)
        usage = shutil.disk_usage(parent)
        floor = low_disk_floor(usage.total)
        if usage.free - size < floor:
            progress.add_warning(f"Security scan skipped: the scanner reads a saved copy of the image (about "
                                 f"{gb(size)}), and the cache disk has {gb(usage.free)} free, of which {gb(floor)} "
                                 "must stay free.")
            return None, None
        folder = Path(tempfile.mkdtemp(prefix="trivy-", dir=parent))  # mode 0700
        archive = folder / "image.tar"
        try:   # docker save, the one helper (utils/docker_engine.save_image); a cancel is noticed between two chunks
            save_image(image, archive, cancelled=lambda: self._check_cancelled(progress))
        except BaseException:  # cancelled or the disk ran full: no half archive stays behind
            remove_tree(folder)
            raise
        # Readable for the scanner, which runs without capabilities; the folder around it stays private (0700).
        os.chmod(archive, SHARED_READ)
        progress.add_log(f"Saved the image to a temporary archive for the scan ({gb(archive.stat().st_size)}).")
        return folder, archive

    def _hf_token(self) -> Optional[str]:
        from orchestrator.Core.hf_hub import stored_token   # the stand-in once the vault moved (part 3e-2b)
        sm = self.secrets_manager or (getattr(self.framework, "secrets_manager", None) if self.framework else None)
        return stored_token(sm) if sm else None

    @log_performance("BuildEngine", BUILD_STEP_MS, step="build step model")
    def _stage_model(self, config: BuildConfiguration, progress: BuildProgress) -> Tuple[str, Dict[str, Dict[str, str]]]:
        """Returns the model path inside the container and the extra volumes needed to reach it.
        Local paths are mounted read-only; HuggingFace repo ids are downloaded into cache/models/hf."""
        progress.current_stage = "Fetching model"
        source = (config.model_source or "").strip()
        if not source:
            # Path("") is the current directory, which must never be mounted as "the model".
            raise ValueError("No model source given.")
        pin = getattr(config.local_inputs, "model", None)
        if pin is not None:  # named by an AI caller: confined, pinned, never more than the file or its own folder
            inner, volumes = local_files.mount_plan(pin, "/build-cache/input-model")
            progress.add_log(f"Using local model {pin.ref}")
            return inner, volumes
        # An AI caller's build without a pinned model names a Hugging Face repo: never looked up on disk, where
        # 'Documents/private' would be a folder below the working directory (G8).
        local = Path(source).expanduser()
        if config.local_inputs is None and local.exists():
            # A cache blob is named by its checksum: a link to it keeps the link's name, any other file its own.
            link_name = local.name if local.is_symlink() else ""
            local = local.resolve()
            linked_name = link_name if link_name and local_files.cache_blob(local) else ""
            progress.add_log(f"Using local model {local}")
            if local.is_dir():
                # A folder of links (a Hugging Face cache snapshot) file by file: its links lead out of it. The
                # bookkeeping of `hf download --local-dir` (.cache/huggingface) stays out of the model's mount.
                binds = local_files.linked_folder_binds(local, "/build-cache/input-model")
                return "/build-cache/input-model", local_files.without_download_metadata(
                    local, "/build-cache/input-model",
                    binds or {str(local): {"bind": "/build-cache/input-model", "mode": "ro"}})
            # Only the file itself: the folder it lies in may hold anything else (G8).
            inner = f"/build-cache/input-model/{linked_name or local.name}"
            return inner, {str(local): {"bind": inner, "mode": "ro"}}

        if not HF_REPO_ID.match(source) or ".." in source:
            raise ValueError(f"Model '{source}' is neither an existing local path nor a HuggingFace repo id (owner/name).")
        archived = self._stage_archive_copy(config, progress, source)
        if archived is not None:   # a model archive of exactly this commit: no request to Hugging Face at all
            return archived
        from orchestrator.utils.locality import offline_mode
        if offline_mode(self.config):   # never a download in offline mode: the copy on this computer, or no build
            return self._stage_local_copy(config, progress, source)

        from orchestrator.Core.hf_hub import DownloadStopped, hub_api
        from orchestrator.Core.hf_lookup import staged_files
        # The token stored in the framework, or none at all: never an implicit token (HF_TOKEN, the Hugging Face home
        # folder's token file) the person did not give the framework (G37), and only to huggingface.co, never to the
        # host in HF_ENDPOINT (hf_hub.hub_api, the one Hub API of the framework); and only where Hugging Face needs
        # it (DESIGN round 25 Q2): a gated or private repository, never a public one's files.
        auth = self._hf_token() or None
        # one API without a token, made first; one with the token only when the Hub refuses a request without it
        apis: Dict[Any, Any] = {False: hub_api(False)}

        def api_for(token: Any):
            if token not in apis:
                apis[token] = hub_api(token)
            return apis[token]
        revision = config.model_branch or None
        commit = self._model_commit(api_for, source, revision, auth)
        if not commit:
            raise ValueError(f"The commit of {source} could not be found out on Hugging Face (not reachable, or no "
                             f"such revision '{revision or 'main'}'); nothing was downloaded.")
        revision = config.model_revision = commit  # listing and download see the same commit
        files, needed = self._hub_files(api_for, source, commit, auth)
        keep = staged_files(list(files))
        dest = self.staging_folder(source, commit, revision)
        progress.add_log(f"Downloading {source} ({len(keep)} files, commit {commit}) from Hugging Face ...")
        # One folder per commit, under a lock: two builds of different commits never mix files, and two builds of
        # the same commit fetch it once (G38). Through the framework's Hugging Face fetcher (T6): each file resumable
        # from its .part file, checked against the Hub's size and sha256 before it gets its name, and stopped between
        # two chunks by a cancel or by the disk watchdog (G39), which keeps the .part file.
        stop = threading.Event()
        reason: Dict[str, Any] = {}

        def cancelled() -> bool:
            if progress.status == BuildStatus.CANCELLED:
                reason["cancelled"] = True
                stop.set()
                return True
            return False

        def low(problem: str) -> None:
            reason["disk"] = problem
            stop.set()
        from orchestrator.Core.disk_plan import DiskWatchdog
        watcher = DiskWatchdog(dest, "Staging", STAGING_WATCH_EVERY, low, stop, also_stop_when=cancelled,
                               check=self._disk_check(config), name=f"staging-watch-{config.build_id}")
        self._report_landed(config, dest)  # the download counts as landed while it arrives
        fetcher = self._hub_fetcher(auth if needed else None, stop)
        meter = self._download_meter(config, progress, dest, {name: files[name].size for name in keep})
        try:
            with StagingLock(dest.parent / f".{dest.name}.lock"):
                watcher.start()
                meter.start()
                for name in keep:
                    self._check_cancelled(progress)
                    self._check_staging_space(dest, progress)
                    try:
                        fetcher.fetch_file(source, commit, files[name], dest / name, progress=meter.file_progress)
                        meter.finish(name)
                    except DownloadStopped:
                        self._check_cancelled(progress)
                        if reason.get("disk"):
                            from orchestrator.Core.disk_plan import InsufficientSpace
                            raise InsufficientSpace(reason["disk"]) from None
                        raise
        finally:
            stop.set()
        self._check_cancelled(progress)
        from orchestrator.Core.local_models import write_complete
        try:  # every file is there: an offline build may use this copy (local_models.local_copy)
            write_complete(dest, source, commit, {name: files[name].size for name in keep})
        except OSError as e:
            self.logger.debug(f"The record of the complete copy of {source} was not written: {e}")
        inner = "/build-cache/input-model"
        return inner, {str(dest): {"bind": inner, "mode": "ro"}}

    def _download_meter(self, config: BuildConfiguration, progress: BuildProgress, dest: Path,
                        sizes: Dict[str, Optional[int]]):
        """The model download's progress (DESIGN round 23 item 12): bytes done of the total over all files of the
        snapshot, from the fetcher's progress callback, as the build's stage ("Fetching model 37 % (1.2 GB of
        3.4 GB)", the bytes alone when a size is unknown) and its percent within the download's band (40-50), which
        the build status, the Builder's progress bar, `build start --follow` and get_build_status show. At most once
        a second (utils/download.SnapshotProgress), never for every chunk; the bytes already on disk (a complete file
        or a .part file of an earlier attempt) count from the start; nothing changes after a cancel."""
        from orchestrator.utils.download import SnapshotProgress, snapshot_progress_text
        low, high = DOWNLOAD_BAND
        already: Dict[str, int] = {}
        for name, size in sizes.items():
            for path in (dest / name, dest / f"{name}.part"):
                try:
                    have = path.stat().st_size
                except OSError:
                    continue
                if path.name == name and size is not None and have != size:
                    continue   # a file of another size is fetched again
                already[name] = have if size is None else min(have, size)
                break

        def report(done: int, total: Optional[int]) -> None:
            if progress.status == BuildStatus.CANCELLED:
                return
            progress.current_stage = f"Fetching model {snapshot_progress_text(done, total)}"
            if total:
                progress.progress_percent = max(progress.progress_percent,
                                                low + (high - low) * min(done, total) // total)
            if getattr(self, "_records", None) is not None:   # other processes see the stage too
                self._save_record(progress.build_id)
        return SnapshotProgress(sizes, report, already=already)

    def _stage_archive_copy(self, config: BuildConfiguration, progress: BuildProgress,
                            source: str) -> Optional[Tuple[str, Dict[str, Dict[str, str]]]]:
        """A build of repo@commit whose commit came in a model archive the person took in (Core/model_archive.py,
        checked file by file on import): its files are mounted read-only, in offline mode and online alike, and
        Hugging Face is not asked anything (not even the commit). None when the build names no full commit or no
        complete archive copy of it is here."""
        from orchestrator.Core.model_archive import copy_of
        revision = str(config.model_branch or "")
        models_dir = getattr(self, "models_dir", None)
        if not COMMIT_ID.fullmatch(revision) or models_dir is None:
            return None
        archive = copy_of(models_dir, source, revision)
        if archive is None:
            return None
        config.model_revision = archive.commit
        progress.add_log(f"Using the model archive of {source} at commit {archive.commit[:12]} (taken in "
                         f"{str(archive.taken.get('taken') or '')[:10] or 'earlier'}); nothing is downloaded.")
        inner = "/build-cache/input-model"
        return inner, {str(archive.model_folder): {"bind": inner, "mode": "ro"}}

    def _stage_local_copy(self, config: BuildConfiguration, progress: BuildProgress,
                          source: str) -> Tuple[str, Dict[str, Dict[str, str]]]:
        """Offline mode (DESIGN round 25 Q1): a model named by its Hugging Face id is never downloaded. Its complete
        copy on this computer (local_models.local_copy: an earlier build's, the Hugging Face browser's, the old cache's)
        is mounted read-only, at the commit asked for when the branch is a commit; without one the build stops naming
        what to do (the build service refuses such a build before it is queued and lists the models already here)."""
        from orchestrator.Core.local_models import local_copy
        copy = local_copy(self.cache_dir, self.models_dir, source, config.model_branch)
        if copy is None:
            raise ValueError(f"Offline mode is on, so {source} is not downloaded from Hugging Face, and no copy of it "
                             "is on this computer. Choose a model already here or a model file or folder of your own, "
                             "or switch offline mode off.")
        if COMMIT_ID.fullmatch(copy.commit or ""):   # a browser download's folder names only the commit's first 12
            config.model_revision = copy.commit
        progress.add_log(f"Offline mode: using the copy of {source} on this computer (commit {copy.commit[:12]}); "
                         "nothing is downloaded.")
        inner = "/build-cache/input-model"
        # a cache snapshot's links lead out of the folder: bound file by file
        binds = local_files.linked_folder_binds(copy.path, inner)
        return inner, binds or {str(copy.path): {"bind": inner, "mode": "ro"}}

    @staticmethod
    def _hub_files(api_for, source: str, commit: str, token: Optional[str]) -> Tuple[Dict[str, Any], bool]:
        """The commit's files with the sizes and LFS sha256 the Hub lists (what the fetcher checks each file against),
        read by hf_hub.hub_file, the one parser of the Hub's file list, and whether the files need the token (a gated
        or private repository). Asked without the token; with it only when the Hub refuses that
        (hf_hub.tokenless_first). `api_for(token)`: the Hub's API (hf_hub.hub_api)."""
        from orchestrator.Core.hf_hub import hub_file, needs_token, tokenless_first
        sent: List[Any] = []

        def model_info(t: Any):
            sent.append(t)
            return api_for(t).model_info(source, revision=commit, files_metadata=True, token=t)
        info = tokenless_first(model_info, token)
        files = {f.name: f for f in (hub_file(s) for s in getattr(info, "siblings", None) or [])}
        return files, needs_token(info) or bool(sent and sent[-1])

    @staticmethod
    def _hub_fetcher(token: Optional[str], stop: threading.Event):
        from orchestrator.Core.hf_hub import HubFetcher
        return HubFetcher(token=token, stop=stop)

    def staging_folder(self, source: str, commit: Optional[str], revision: Optional[str]) -> Path:
        """<cache>/models/hf/<owner>--<name>/<commit>/: Hugging Face forbids '--' in repo ids, so the encoding never
        collides (with '__', 'a/b__c' and 'a__b/c' shared one folder). Without a known commit, a folder per branch."""
        owner, name = source.split("/", 1)
        leaf = commit if commit and COMMIT_ID.fullmatch(commit) else \
            "branch-" + (re.sub(r"[^A-Za-z0-9._-]+", "_", revision or "main")[:64] or "main")
        return self.cache_dir / "models" / "hf" / f"{owner}--{name}" / leaf

    def _check_staging_space(self, folder: Path, progress: BuildProgress) -> None:
        """Disk watchdog for staging: stops it when the file system falls below half the reserve, so the per-user
        folder (audit log, permissions) always keeps room to record what happened."""
        from orchestrator.Core.disk_plan import InsufficientSpace
        problem = self._low_disk_text(folder, "Staging")
        if problem:
            raise InsufficientSpace(problem)

    @staticmethod
    def _low_disk_text(folder: Path, what: str) -> Optional[str]:
        """Why `what` must stop when the file system of `folder` has fallen below half the reserve (design 6.5), or
        None while it has room (disk_plan.low_disk_text)."""
        from orchestrator.Core.disk_plan import low_disk_text
        return low_disk_text(folder, what)

    def _report_landed(self, config: BuildConfiguration, *folders: Path) -> None:
        """Records in the build's disk reservation (config.disk_reservation, an AI caller's accepted build) what of it
        is on disk now, so the free space and the reservation do not count those bytes twice for every other check
        (disk_plan.LandedMeter, ReservationLedger.landed); `folders` are watched from now on. Nothing without a
        reservation or a per-user folder; a ledger that cannot be written never stops a build."""
        rid = getattr(config, "disk_reservation", "")
        if not rid:
            return
        meters = self.__dict__.setdefault("_meters", {})
        try:
            meter = meters.get(config.build_id)
            if meter is None:
                # the ledger of the per-user folder, as the build service took the reservation in it
                # (build_plan.state_dir; ConfigManager raises AttributeError for a name it does not know)
                try:
                    folder = getattr(self.config, "user_state_dir", None)
                except Exception:  # noqa: BLE001
                    folder = None
                if not isinstance(folder, (str, Path)) or not str(folder):
                    return
                from orchestrator.Core.disk_plan import LandedMeter, ReservationLedger
                meter = meters.setdefault(config.build_id, LandedMeter(ReservationLedger(Path(folder)), rid))
            meter.watch(*folders)
            meter.report()
        except Exception as e:  # noqa: BLE001 - the reservation is released when the request ends anyway
            self.logger.debug(f"Disk reservation of {config.build_id} not updated: {e}")

    def _disk_check(self, config: BuildConfiguration) -> Callable[[Path, str], Optional[str]]:
        """The check of a build's disk watchdogs: records what has landed (_report_landed), then _low_disk_text."""
        def check(folder: Path, what: str) -> Optional[str]:
            self._report_landed(config)
            return self._low_disk_text(folder, what)
        return check

    @staticmethod
    def _model_commit(api_for, source: str, revision: Optional[str], token: Optional[str] = None) -> Optional[str]:
        """The commit a branch or tag points to (None when it cannot be found out). Asked without the token; with it
        only when the Hub refuses that (a private repository). `api_for(token)`: the Hub's API (hf_hub.hub_api)."""
        from orchestrator.Core.hf_hub import tokenless_first
        if revision and COMMIT_ID.fullmatch(revision):
            return revision
        try:
            sha = getattr(tokenless_first(lambda t: api_for(t).model_info(source, revision=revision, token=t),
                                          token), "sha", None)
        except Exception:
            return None
        return sha if isinstance(sha, str) and COMMIT_ID.fullmatch(sha) else None

    def _container_env(self, config: BuildConfiguration, model_path: str) -> Dict[str, str]:
        name = config.output_name or re.sub(r"[^\w.-]", "_", Path(config.model_source.rstrip("/")).name) or "model"
        env = {
            "BUILD_ID": config.build_id,
            "MODEL_SOURCE": model_path,
            "MODEL_NAME": name,
            "MODEL_TASK": config.model_task,
            "TARGET_ARCH": config.target_arch,
            "TARGET_BOARD": config.target_board or "",
            "TARGET_FORMAT": config.target_format.value,
            "OPTIMIZATION_LEVEL": config.optimization_level.value,
            "QUANTIZATION": config.quantization or "",
        }
        if config.max_context_length:
            env["MAX_CONTEXT_LENGTH"] = str(config.max_context_length)
        if config.toolkit:   # the chosen version of the format's toolkit; the stage runner's digest covers it
            env["TOOLKIT_VERSION"] = config.toolkit["version"]
        if config.model_revision:
            # The Hugging Face commit of the staged files: part of the resume digest of the stage runner (build.sh).
            env["MODEL_REVISION"] = config.model_revision
        if sys.platform != "win32":
            # Files written to the mounted output/cache dirs then belong to the host user.
            env["PUID"], env["PGID"] = str(os.getuid()), str(os.getgid())
        return env

    def _repo_overrides(self) -> Dict[str, str]:
        """<NAME>_REPO_OVERRIDE variables (see repo_override_names) from the setting source_repositories: entries
        {url: ...} as `llm-cli config repos --add` stores them, and plain URLs as earlier versions stored them. A
        variable named after a whole entry name wins over the same name derived from another entry's last part."""
        env, legacy = {}, {}
        repos = self._get_conf("source_repositories", {}) or {}
        for name, entry in (repos.items() if isinstance(repos, dict) else []):
            url = entry.get("url") if isinstance(entry, dict) else entry
            names = repo_override_names(name)
            if isinstance(url, str) and url.strip() and names:
                env[names[0]] = url.strip()
                legacy.update(dict.fromkeys(names[1:], url.strip()))
        return {**legacy, **env}

    RKNN_DATASET_QUANTS = ("i8", "int8", "q8", "q8_0")

    def _resolve_dataset(self, config: BuildConfiguration, progress: BuildProgress):
        """Checks the calibration dataset once. It is kept only where the build uses it (GGUF with an
        importance matrix, RKLLM, RKNN i8); a missing file fails only builds that need it."""
        if not config.dataset_path:
            return
        fmt = config.target_format
        quant = (config.quantization or "").lower()
        used = ((fmt == ModelFormat.GGUF and config.use_imatrix) or fmt == ModelFormat.RKLLM
                or (fmt == ModelFormat.RKNN and quant in self.RKNN_DATASET_QUANTS))
        path = Path(config.dataset_path).expanduser()
        if not used:
            progress.add_log(f"Calibration dataset not used by {fmt.value} {config.quantization or ''}; ignored.")
            config.dataset_path = None
        elif not path.is_file():
            if fmt == ModelFormat.RKNN:
                raise ValueError(f"Calibration dataset '{config.dataset_path}' not found (needed for RKNN {quant}).")
            progress.add_warning(f"Calibration dataset '{config.dataset_path}' not found; continuing without it.")
            config.dataset_path = None
        else:
            config.dataset_path = str(path.resolve())

    def _stage_dataset(self, config: BuildConfiguration, progress: BuildProgress) -> None:
        """A calibration dataset pinned by sha256 (a recipe's): the file is opened once (never through a link), its
        bytes are copied into the build's own folder while they are hashed, and the copy is used only when its sha256
        is the pinned one. From here on the build reads only that copy, so a file swapped after the check (at the
        question, at the start) is never used."""
        if not config.dataset_sha256 or not config.dataset_path:
            return
        source = Path(config.dataset_path)
        folder = self.cache_dir / "builds" / config.build_id / "dataset"
        folder.mkdir(parents=True, exist_ok=True)
        folder.chmod(0o750)   # the person and their group only: the stage account reads it through the group
        target = folder / (source.name or "dataset.txt")
        flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_BINARY", 0)
        try:
            fd = os.open(str(source), flags)
        except OSError:
            raise ValueError(f"The calibration dataset {source.name} cannot be opened; nothing was built.") from None
        try:
            import stat
            if not stat.S_ISREG(os.fstat(fd).st_mode):
                raise ValueError(f"The calibration dataset {source.name} is not a regular file; nothing was built.")
            digest = copy_hashed(fd, target)  # the bytes copied are the bytes hashed
        except BaseException:
            target.unlink(missing_ok=True)
            raise
        finally:
            os.close(fd)
        if not digest_matches(digest, config.dataset_sha256):
            target.unlink(missing_ok=True)
            raise ValueError(f"The calibration dataset {source.name} is not the file that was checked (its sha256 "
                             f"differs from {str(config.dataset_sha256)[:16]}...); nothing was built.")
        config.dataset_source, config.dataset_path = str(source), str(target)
        progress.add_log(f"Calibration dataset {source.name} copied into the build (sha256 checked).")

    def _dataset_mount(self, config: BuildConfiguration,
                       staged_volumes: Optional[Dict[str, Dict[str, str]]] = None) -> Tuple[Dict[str, Dict[str, str]], Optional[str]]:
        """Volumes and in-container path for the calibration dataset (none if no dataset is set).
        Text datasets keep their suffix (RKLLM reads .json as a JSON dataset). An RKNN dataset lists sample
        files relative to its own directory, so that directory is needed. A dataset inside an already
        mounted folder (often the model folder) is reached through that mount: docker-py keys binds by
        host path, so a second bind of the same folder would replace the first."""
        if not config.dataset_path:
            return {}, None
        if config.dataset_source:
            return self._staged_dataset_mount(config, staged_volumes)
        pin = getattr(config.local_inputs, "dataset", None)
        path = pin.verify() if pin is not None else Path(config.dataset_path).expanduser().resolve()
        if not path.is_file():
            raise ValueError(f"Calibration dataset '{config.dataset_path}' not found.")
        for host, bind in (staged_volumes or {}).items():
            if not Path(host).is_dir():
                continue  # a single bound file (the model itself) holds no dataset
            try:
                rel = path.relative_to(Path(host).resolve())
            except ValueError:
                continue
            return {}, f"{bind['bind'].rstrip('/')}/{rel.as_posix()}"
        if config.target_format == ModelFormat.RKNN:
            # A sample list names files relative to its folder; an AI caller's folder must be wholly allowed.
            folder = local_files.dataset_folder(pin) if pin is not None else path.parent
            return {str(folder): {"bind": "/build-cache/dataset", "mode": "ro"}}, f"/build-cache/dataset/{path.name}"
        suffix = path.suffix.lower() if path.suffix.lower() in (".txt", ".json") else ".txt"
        inner = f"/build-cache/dataset{suffix}"
        return {str(path): {"bind": inner, "mode": "ro"}}, inner

    def _staged_dataset_mount(self, config: BuildConfiguration, staged_volumes: Optional[Dict[str, Dict[str, str]]]
                              ) -> Tuple[Dict[str, Dict[str, str]], Optional[str]]:
        """The mount of a dataset copied into the build (_stage_dataset): always the checked copy. An RKNN sample list
        names files relative to its folder, so that folder is mounted as before and the checked copy is laid over the
        list's own name in it."""
        copy = Path(str(config.dataset_path))
        if not copy.is_file() or copy.is_symlink():
            raise ValueError(f"The checked copy of the calibration dataset {copy.name} is gone; nothing was run.")
        if config.target_format != ModelFormat.RKNN:
            suffix = copy.suffix.lower() if copy.suffix.lower() in (".txt", ".json") else ".txt"
            inner = f"/build-cache/dataset{suffix}"
            return {str(copy): {"bind": inner, "mode": "ro"}}, inner
        pin = getattr(config.local_inputs, "dataset", None)
        original = pin.verify() if pin is not None else Path(str(config.dataset_source)).expanduser().resolve()
        for host, bind in (staged_volumes or {}).items():
            if not Path(host).is_dir():
                continue
            try:
                rel = original.relative_to(Path(host).resolve())
            except ValueError:
                continue
            inner = f"{bind['bind'].rstrip('/')}/{rel.as_posix()}"
            return {str(copy): {"bind": inner, "mode": "ro"}}, inner
        folder = local_files.dataset_folder(pin) if pin is not None else original.parent
        inner = f"/build-cache/dataset/{original.name}"
        return {str(folder): {"bind": "/build-cache/dataset", "mode": "ro"},
                str(copy): {"bind": inner, "mode": "ro"}}, inner

    def _stage_given_imatrix(self, config: BuildConfiguration, progress: BuildProgress) -> bool:
        """A given importance matrix (Core/build_large.stage_imatrix): a Hugging Face file through the framework's
        verified fetcher (online only), checked and copied into the build's folder; True when one was given."""
        if not (config.large_model or {}).get("imatrix_file"):
            return False
        progress.current_stage = "Importance matrix"

        def download(repo: str, filename: str) -> str:
            manager = getattr(self.framework, "model_manager", None)
            if manager is None or not callable(getattr(manager, "download_file", None)):
                raise RuntimeError("The framework's Hugging Face downloader is not available; nothing was built.")
            return manager.download_file(repo, filename)
        try:
            return build_large.stage_imatrix(config, progress, self.cache_dir / "builds" / config.build_id,
                                             download=download)
        except build_large.imatrix_source.ImatrixError as e:
            raise ValueError(f"{e} Nothing was built.") from None

    def _keep_f16(self, config: BuildConfiguration, progress: BuildProgress) -> None:
        """After a finished build: its F16 intermediate kept for the next build of the model (build_large.keep_f16);
        a failure to keep it is a note, never a failed build."""
        try:
            build_large.keep_f16(config, progress, Path(self.cache_dir), self.cache_dir / "builds" / config.build_id,
                                 self.config)
        except Exception as e:  # noqa: BLE001 - the build is done; only the reuse is lost
            self.logger.warning(f"The F16 intermediate of build {config.build_id} could not be kept: {e}")

    @staticmethod
    def _verify_local_inputs(config: BuildConfiguration) -> None:
        """Right before a container starts: the files an AI caller named are still the ones it was shown (same
        identity, size and modification time, still inside a folder the AI may use)."""
        model = getattr(config.local_inputs, "model", None)
        if model is not None:
            model.verify()
        dataset = getattr(config.local_inputs, "dataset", None)
        if dataset is not None and config.dataset_path:
            dataset.verify()

    HARDWARE_MOUNT = "/build-cache/hardware"  # the board's probe in every build container (read-only)

    def _hardware_probe_mount(self, config: BuildConfiguration, progress: BuildProgress,
                              build_temp: Path) -> Tuple[Dict[str, Dict[str, str]], Dict[str, str]]:
        """(volumes, environment) that hand the board's hardware probe to a build container (DESIGN round 23 item
        5): the stored probe, written as a schema-2 file into the build's own folder and mounted read-only, with
        HARDWARE_CONFIG_FILE naming it. The config stage then plans the build for that board (its CPU flags, the
        toolchain, the package for the board). Nothing without a probe; a probe that is gone or damaged stops the
        build with the reason."""
        if not config.hardware_probe:
            return {}, {}
        from orchestrator.runtime.probe_service import HardwareProbes, ProbeError
        from orchestrator.runtime.profile import PROFILE_FILE_NAME
        state = getattr(self.config, "user_state_dir", None)
        probes = HardwareProbes(Path(state)) if isinstance(state, (str, Path)) else HardwareProbes()
        try:
            profile = probes.get(config.hardware_probe)
            label = probes.info(config.hardware_probe, profile).label
        except ProbeError as e:
            raise RuntimeError(f"The hardware probe of the board ({config.hardware_probe}) cannot be used: {e} "
                               f"{e.next}") from None
        text = profile.to_text()
        folder = build_temp / "hardware"
        ensure_directory(folder)
        target = folder / PROFILE_FILE_NAME
        if not target.is_file() or target.read_text(encoding="utf-8") != text:
            target.write_text(text, encoding="utf-8")
            os.chmod(target, SHARED_READ)  # read by the container's user through a read-only mount
        digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
        if config.hardware_sha256 != digest:
            config.hardware_sha256 = digest
            soc = profile.get("SOC_MODEL") or profile.arch or "unknown"
            progress.add_log(f"Hardware probe of the board: {label} (probe {config.hardware_probe}, {soc}): the "
                             f"build is planned for it (read-only in the container at {self.HARDWARE_MOUNT}).")
        return ({str(folder): {"bind": self.HARDWARE_MOUNT, "mode": "ro"}},
                {"HARDWARE_CONFIG_FILE": f"{self.HARDWARE_MOUNT}/{PROFILE_FILE_NAME}"})

    def _local_values_mount(self, config: BuildConfiguration, progress: BuildProgress,
                            build_temp: Path) -> Tuple[Dict[str, Dict[str, str]], Dict[str, str]]:
        """(volumes, environment) that hand the target's private values to a build container (DESIGN, the wizard's
        local layer for private values): the person's file modules_env/<target>.env copied into the build's own
        folder and mounted read-only, with LOCAL_ENV_FILE naming it; the stage runner exports its variables to the
        stages. The values are never merged into the module's text and never reach an image layer (the module is
        copied into the image; the layers are cached and can be exported). Nothing for a target without values. The
        log names the variables, never a value."""
        state = getattr(self.config, "user_state_dir", None)
        target = str(getattr(config, "target_arch", "") or "")
        if not isinstance(state, (str, Path)) or not target:
            return {}, {}
        from orchestrator.Core import modules_env
        try:
            staged = modules_env.stage(state, target, build_temp)
        except modules_env.LocalValuesError:
            return {}, {}   # a target id that cannot name a file has no values
        if staged is None:
            return {}, {}
        names = sorted(modules_env.parse(staged.read_text(encoding="utf-8")))
        progress.add_log(f"Private values of the target {target}: {', '.join(names) or 'none'} (read-only in the "
                         f"container at {modules_env.MOUNT}; the stages get them as variables).")
        return ({str(staged.parent): {"bind": modules_env.MOUNT, "mode": "ro"}},
                {modules_env.ENV_NAME: f"{modules_env.MOUNT}/{modules_env.STAGED_NAME}"})

    def _stage_mounts(self, config: BuildConfiguration, progress: BuildProgress,
                      build_temp: Path) -> Tuple[Dict[str, Dict[str, str]], Dict[str, str]]:
        """What every build container gets from this computer besides the model: the board's probe and the target's
        private values, as (volumes, environment)."""
        probe_vols, probe_env = self._hardware_probe_mount(config, progress, build_temp)
        local_vols, local_env = self._local_values_mount(config, progress, build_temp)
        return {**probe_vols, **local_vols}, {**probe_env, **local_env}

    SANDBOX_FALLBACK_USER = FALLBACK_USER  # the image's build user, used when the host user is root or on Windows

    def _sandbox(self, config: BuildConfiguration, build_temp: Path, target_path: Optional[Path] = None,
                 job: str = "build", progress: Optional[BuildProgress] = None
                 ) -> Tuple[Dict[str, Any], Dict[str, str], Dict[str, Dict[str, str]]]:
        """Container options for the conversion stages (imatrix, build). They run model tooling and the
        target's build code - possibly AI-generated - so: no network (the model was staged on the host),
        no capabilities, no privilege escalation, a read-only root filesystem, the host user instead of
        root, and a writable work folder for intermediates. Returns (create kwargs, env, extra volumes); the kwargs
        carry the container's command (and in the build sandbox its entrypoint), which the host sets itself.

        Every stage container gets the framework's runtime layer (Core/runtime_layer.py): checked against the shipped
        copy before every build (a changed layer refuses the build), mounted read-only at /llmcf, with the end folder
        of this job (only the runner's uid may write it). The target's own runner (modules/build.sh) is ignored with
        a plain note; the stage order comes from its target.yml."""
        from orchestrator.Core import runtime_layer as layer
        work = build_temp / "work"
        for sub in ("tmp", "home", "cache"):
            ensure_directory(work / sub)
        volumes = {str(work): {"bind": "/build-cache/work", "mode": "rw"}}
        env = {"BUILD_SCRATCH_DIR": "/build-cache/work", "TMPDIR": "/build-cache/work/tmp"}
        sandbox_on = self._get_conf("build_sandbox", True) is not False
        if sandbox_on:
            # A rootless engine whose sub-ids do not reach the stage account cannot run it: refused before anything
            supported, why = stage_user_support(self.docker_client)
            if supported is False:
                from orchestrator.utils.sandbox import STAGE_USER_NO_SUBIDS_WAY
                self._audit_build(config, "stage_user", "refused", why)
                raise RuntimeError(f"{why} {STAGE_USER_NO_SUBIDS_WAY}")
        stages = ["source", "config", "convert"] + ([] if job == "imatrix" else ["target"])
        if target_path is not None:
            stages, problems = layer.stage_order(Path(target_path), job)
            if problems:
                text = "The stage order of this target cannot be used: " + " ".join(problems)
                self._audit_build(config, "stage_order", "refused", text)
                raise RuntimeError(text)
            note = layer.own_runner_note(Path(target_path))
            if note and progress is not None and job == "build":
                progress.add_warning(note)
                self._audit_build(config, "own_runner", "ignored", note)
        checks = self._ready_runtime_layer(config, progress)
        user = runner_ids(self.docker_client)
        end_dir = layer.end_folder(build_temp, job)
        layer.prepare_end_folder(end_dir, user if sandbox_on else None)
        volumes.update(layer.layer_volumes(Path(self.cache_dir), end_dir))
        env.update({"LLMCF_STAGES": " ".join(stages), "LLMCF_END_DIR": layer.END_MOUNT,
                    "LLMCF_MODULES_DIR": layer.MODULES_IN_IMAGE, "JOB_TYPE": job,
                    "LLMCF_TARGET_LABEL": Path(target_path).name if target_path else str(config.target_arch or "")})
        if progress is not None:
            # the build's result records the mode its modules ran in and every check passed (_passed adds the
            # container's own: the inspect check and the end record)
            progress.runtime_layer = {**checks, "stages": stages, "mode": "sandbox" if sandbox_on else "legacy"}
        if not sandbox_on:
            # legacy mode: the image's entrypoint maps PUID/PGID and drops root; the framework's runner still runs
            env.update({"STAGE_ISOLATION": "", "STAGE_RUNNER_IDS": ""})
            return ({"user": "0:0", "command": [f"{layer.LAYER_MOUNT}/bin/busybox", "sh", f"{layer.LAYER_MOUNT}/runner.sh",
                                                "--job", job]}, env, volumes)

        hand_over(build_temp, user)  # a root host owns the per-build folders; hand them to the stage runner
        if os.name == "posix" and os.getuid() == 0:
            os.chmod(end_dir, SHARED_RUN)
        memory = str(self._get_conf("build_memory_limit", "") or "").strip()
        kwargs, isolation_env = stage_user_sandbox(
            user, working_dir="/build-cache/work", mem_limit=memory or None,
            pids_limit=int(self._get_conf("build_pids_limit", 4096) or 4096))
        kwargs["entrypoint"] = list(layer.ENTRYPOINT)
        kwargs["command"] = ["--job", job]
        env.update(isolation_env)
        env.update({
            "HOME": "/build-cache/work/home",
            "XDG_CACHE_HOME": "/build-cache/work/cache",
            # Everything the tools need is local; never let a library try the network.
            "HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1", "HF_DATASETS_OFFLINE": "1",
        })
        return kwargs, env, volumes

    def _ready_runtime_layer(self, config: BuildConfiguration, progress: Optional[BuildProgress]) -> Dict[str, Any]:
        """The runtime layer before a stage container: its tools made the person's way when none are cached
        (offline from the sources the build's preload brought, else refused with the ways named), the layer assembled
        or checked against the shipped copy. A refusal is shown and written to the audit log; the checks passed go into
        the build's result."""
        from orchestrator.Core import runtime_layer as layer
        from orchestrator.utils.locality import offline_mode
        way = layer.toolbox_way(self.config)
        log = (progress.add_log if progress is not None else self.logger.info)
        offline = bool(offline_mode(self.config))
        # offline, the sources of the tools the build's preload brought (Core/toolbox_preload.py), when kept here
        preload = None
        if offline:
            from orchestrator.Core.toolbox_preload import kept
            preload = kept(getattr(self.config, "user_state_dir", None))
        try:
            layer.ensure_toolbox(Path(self.cache_dir), way, offline=offline, fetch=self._layer_fetch,
                                 build=self._layer_builder(), log=log, preload=preload)
            check = layer.ready_layer(Path(self.cache_dir))
        except (layer.ToolboxMissing, layer.LayerRefused) as e:
            verdict = getattr(e, "verdict", "no_toolbox")
            self._audit_build(config, "runtime_layer", "refused", str(e), verdict=verdict)
            raise RuntimeError(str(e)) from e
        if check.reassembled:
            # an update changed the layer and the layer was exactly what the earlier version assembled (its record and
            # the shipped history prove it): assembled again, shown and audited, never asked
            if progress is not None:
                progress.add_warning(check.notice)
            else:
                self.logger.warning(check.notice)
            self._audit_build(config, "runtime_layer", "reassembled", check.notice, verdict="earlier")
        if progress is not None:
            progress.add_log(f"Runtime layer: {check.text}")
        self._audit_build(config, "runtime_layer", "checked", check.text, verdict=check.verdict)
        return {"verdict": check.verdict, "toolbox": check.toolbox_way or way,
                "checks": ["shipped_copy", "toolbox", "layer_files"],
                **({"reassembled_from": check.version} if check.reassembled else {})}

    @staticmethod
    def _layer_fetch(url: str) -> bytes:
        """A pinned https URL of the runtime layer's tools (the caller checks the sha256 pins; offline mode never gets
        here: ensure_toolbox refuses first)."""
        import urllib.request
        if not url.startswith("https://"):
            raise ValueError("only pinned https addresses are fetched")
        with urllib.request.urlopen(url, timeout=120) as response:  # nosec B310 - pinned https URL, sha256-checked
            return response.read(200 * 1024 * 1024)

    def _sweep_dead_containers(self) -> None:
        """Before a build's first container: the containers a killed process of this host left running go (DESIGN
        round 144); its build folder stays under the rules of an interrupted build. Never fails the build."""
        if self.docker_client is None:
            return
        from orchestrator.utils.docker_engine import sweep_dead_containers
        sweep_dead_containers(self.docker_client, log=self.logger.warning)

    def _docker(self) -> Any:
        """The container engine's client (DESIGN round 140): a build step that needs it reads it here; without one it
        stops with the reason instead of an AttributeError on None."""
        if self.docker_client is None:
            raise RuntimeError("Docker is not available: no Docker daemon or Podman socket answered.")
        return self.docker_client

    def _layer_builder(self):
        if self.docker_client is None:
            return None
        from orchestrator.Core.runtime_layer import engine_builder
        from orchestrator.Core.toolbox_preload import prepare
        return engine_builder(self.docker_client, self._layer_fetch, log=self.logger.info, prepare=prepare)

    def _end_owner(self) -> Optional[int]:
        """The host uid that owns what the stage runner writes (the end folder's rightful owner)."""
        from orchestrator.Core.runtime_layer import runner_owner_on_host
        from orchestrator.utils.docker_engine import rootless_docker, rootless_podman
        client = getattr(self, "docker_client", None)   # an engine made without a client (a test, no daemon)
        rootless = bool(client is not None and (rootless_docker(client) or rootless_podman(client)))
        return runner_owner_on_host(runner_ids(client), rootless)

    def _audit_build(self, config: BuildConfiguration, what: str, outcome: str, detail: str, **extra: Any) -> None:
        """One audit row of the runtime layer (a refusal, an ignored own runner, a check, an unprotected end): time
        and actor (the build's owner, else the person), never a host path (the texts here carry labels only)."""
        audit = getattr(getattr(self.framework, "tool_registry", None), "audit", None)
        if audit is None or not callable(getattr(audit, "record", None)):
            return
        from orchestrator.Core.job_service import owner_actor
        verdict = str(extra.get("verdict") or "")
        try:
            audit.record(owner_actor(getattr(config, "owner", "") or "") or "person", f"build.{what}", "local_write",
                         "allow", outcome, arguments={"build_id": config.build_id, "target": config.target_arch},
                         detail=(f"[{verdict}] " if verdict else "") + detail[:900])
        except Exception as e:  # noqa: BLE001 - the build goes on; the log says what could not be recorded
            self.logger.warning(f"The audit log could not record the runtime layer's {what}: {e}")

    @staticmethod
    def _render_group_ids() -> List[int]:
        """Groups owning /dev/dri render nodes: a non-root container user needs them for GPU access."""
        gids = set()
        for node in Path("/dev/dri").glob("renderD*") if Path("/dev/dri").exists() else []:
            try:
                gids.add(node.stat().st_gid)
            except OSError:
                pass
        return sorted(gids)

    @log_performance("BuildEngine", BUILD_STEP_MS, step="build step importance matrix")
    def _generate_imatrix(self, config: BuildConfiguration, progress: BuildProgress, image: Image, target_path: Path,
                          staged: Tuple[str, Dict[str, Dict[str, str]]]):
        """
        NEW in v2.4.0: Runs a pre-build container to generate the importance matrix.
        """
        progress.current_stage = "Calculating IMatrix"
        self._enter_stage(progress, BuildStatus.CALIBRATING)
        progress.progress_percent = 50
        progress.add_log("Starting IMatrix Generation (Smart Calibration)...")
        
        build_temp = self.cache_dir / "builds" / config.build_id
        imatrix_dir = build_temp / "imatrix"

        # Volumes for IMatrix run (the board's probe too: the config stage plans with it in this job as well)
        probe_vols, probe_env = self._stage_mounts(config, progress, build_temp)
        sandbox, sandbox_env, sandbox_vols = self._sandbox(config, build_temp, target_path=target_path, job="imatrix",
                                                           progress=progress)
        vols = {
            str(imatrix_dir): {"bind": "/build-cache/imatrix", "mode": "rw"},
            # the model arrives through staged[1]: only its own folder (one commit of a Hugging Face model) or file
        }
        self._verify_local_inputs(config)
        dataset_vols, dataset_inner = self._dataset_mount(config, staged[1])
        if dataset_inner is None:   # the build service sets the shipped calibration text when none is chosen
            raise RuntimeError("The importance matrix needs a calibration dataset, and none is set.")
        vols.update(dataset_vols)
        vols.update(staged[1])
        vols.update(sandbox_vols)
        vols.update(probe_vols)

        env = self._container_env(config, staged[0])
        env.update(sandbox_env)
        env.update(probe_env)
        env.update({
            "JOB_TYPE": "imatrix", # Signal to build.sh to run --imatrix mode
            "DATASET_PATH": dataset_inner,
        })
        # the F16 intermediate the build job quantizes from afterwards (one conversion per build and per model)
        f16_vols, f16_env = build_large.f16_plan(config, Path(self.cache_dir), build_temp)
        vols.update(f16_vols)
        env.update(f16_env)
        
        env.update(self._repo_overrides())  # SSOT repository overrides

        # GPU Handling for Calculation
        device_requests = []
        if config.use_gpu and shutil.which("nvidia-smi"):
             self._refuse_gpu_under_podman()
             device_requests = [DeviceRequest(count=-1, capabilities=[['gpu']])]
             
        container = create_container(self.docker_client,
            image=image.id,
            volumes=vols,
            environment=env,
            name=f"llm-imatrix-{config.build_id}",
            device_requests=device_requests,
            **sandbox,
        )
        # A requested importance matrix that fails stops the build (low-bit types would be unusable).
        from orchestrator.Core.build_end import END_RECORD
        from orchestrator.Core.runtime_layer import end_folder
        exit_code = self._run_container(config, progress, container, "IMATRIX: ",
                                        end_record=end_folder(build_temp, "imatrix") / END_RECORD,
                                        decided=(sandbox, vols, env))
        exit_code = self._ended_by_record(progress, exit_code, "IMATRIX: ", job="imatrix")
        if exit_code != 0:
            raise RuntimeError(f"IMatrix calculation failed (exit code {exit_code})\n{self._log_tail(progress, 'IMATRIX: ')}")
        if (imatrix_dir / "imatrix.dat").exists():
            progress.add_log("✅ IMatrix successfully generated.")
        else:
            progress.add_warning("IMatrix generation finished but 'imatrix.dat' not found.")

    @log_performance("BuildEngine", BUILD_STEP_MS, step="build step modules")
    def _execute_build_modules(self, config: BuildConfiguration, progress: BuildProgress, image: Image, target_path: Path,
                               staged: Tuple[str, Dict[str, Dict[str, str]]]):
        progress.current_stage = "Running modules"
        self._enter_stage(progress, BuildStatus.BUILDING)
        progress.progress_percent = 60
        progress.add_log("Starting Main Build Container...")
        
        build_temp = self.cache_dir / "builds" / config.build_id
        # The board's hardware probe, read-only (DESIGN round 23 item 5): the config stage plans the build for it
        probe_vols, probe_env = self._stage_mounts(config, progress, build_temp)
        sandbox, sandbox_env, sandbox_vols = self._sandbox(config, build_temp, target_path=target_path, job="build",
                                                           progress=progress)

        # 1. Volume Setup
        vols = {
            str(build_temp / "output"): {"bind": "/build-cache/output", "mode": "rw"},
            # The model arrives through staged[1]: only its own folder (one commit of a Hugging Face model) or file,
            # never the whole model cache with other models and commits.
            # modules/ are not mounted: the image was built from this target's staged context and
            # already contains them executable; a host mount would hide that copy (mode 644 on Linux).
        }
        vols.update(staged[1])
        vols.update(sandbox_vols)
        vols.update(probe_vols)
        # What a download option of the module would fetch: fetched before the build, outside the sandbox, pinned and
        # checked (runtime/build/deps.py; never in offline mode), and mounted read-only (DESIGN round 25 Q6
        # addendum); the build itself stays without network
        dep_vols, dep_env = self._build_dependencies(config, progress, target_path)
        vols.update(dep_vols)

        # 2. Environment Setup
        env = self._container_env(config, staged[0])
        env.update(sandbox_env)
        env.update(probe_env)
        env.update(dep_env)
        env["JOB_TYPE"] = "build"
        # The large models: the F16 intermediate's place, per-tensor types, a given importance matrix
        f16_vols, f16_env = build_large.f16_plan(config, Path(self.cache_dir), build_temp)
        vols.update(f16_vols)
        env.update(f16_env)
        env.update(build_large.stage_env(config))
        
        # Check for IMatrix from previous step
        imatrix_file = build_temp / "imatrix" / "imatrix.dat"
        if config.use_imatrix and config.target_format == ModelFormat.GGUF and imatrix_file.exists():
            vols[str(build_temp / "imatrix")] = {"bind": "/build-cache/imatrix", "mode": "ro"}
            env["USE_IMATRIX"] = "1"
            env["IMATRIX_PATH"] = "/build-cache/imatrix/imatrix.dat"
            progress.add_log("Using generated IMatrix for Quantization.")
        
        env.update(self._repo_overrides())  # SSOT repository overrides
        if config.module_flags:   # the person's decision on the module's CMake options outside the allowlist
            from orchestrator.Core.module_flags import FlagDecision
            env.update(FlagDecision(config.module_flags.get("decision", ""),
                                    tuple(config.module_flags.get("allowed") or ())).environment())

        # Calibration dataset (RKLLM calibration text, RKNN INT8 sample list; GGUF uses it via the imatrix)
        self._verify_local_inputs(config)
        dataset_vols, dataset_inner = self._dataset_mount(config, staged[1])
        if dataset_inner:
            vols.update(dataset_vols)
            env["DATASET_PATH"] = dataset_inner

        # 4. GPU Logic
        device_requests = []
        devices = []
        if config.use_gpu:
            if shutil.which("nvidia-smi"):
                self._refuse_gpu_under_podman()
                device_requests = [DeviceRequest(count=-1, capabilities=[['gpu']])]
            elif os.path.exists("/dev/dri"):
                devices = ["/dev/dri:/dev/dri"]
                if sandbox.get("read_only") and self._render_group_ids():
                    sandbox["group_add"] = [str(gid) for gid in self._render_group_ids()]

        # 5. Run Container
        container = create_container(self.docker_client,
            image=image.id,
            volumes=vols,
            environment=env, 
            name=f"llm-build-{config.build_id}", 
            device_requests=device_requests,
            devices=devices,
            **sandbox,
        )
        
        from orchestrator.Core.build_end import END_RECORD
        from orchestrator.Core.runtime_layer import end_folder
        exit_code = self._run_container(config, progress, container, "CONT: ",
                                        end_record=end_folder(build_temp, "build") / END_RECORD,
                                        decided=(sandbox, vols, env))
        exit_code = self._ended_by_record(progress, exit_code, "CONT: ")
        if exit_code != 0:
            raise RuntimeError(f"Build script failed with exit code {exit_code}\n{self._log_tail(progress, 'CONT: ')}")

    @log_performance("BuildEngine", BUILD_STEP_MS, step="build step tuning")
    def _execute_tuning(self, config: BuildConfiguration, progress: BuildProgress, image: Image, target_path: Path,
                        staged: Tuple[str, Dict[str, Dict[str, str]]]):
        """The tuning job of a tuning run (Core/tuning.py): the stages up to convert write the F16 into the job's own
        folder (not the build's output: no model is published), then the runtime layer's tune.sh measures every
        candidate against the reference's logits on the fixed evaluation text, in the same sandbox as the build job.
        The results become tuning_report.json in the build's output, which is published like a build's files."""
        from orchestrator.Core import tuning
        from orchestrator.Core.build_end import END_RECORD
        from orchestrator.Core.runtime_layer import end_folder
        from orchestrator.utils.evaluation_text import text_sha256, write_evaluation_text
        plan = tuning.TuningPlan.from_dict(config.tuning or {})
        progress.current_stage = "Tuning"
        self._enter_stage(progress, BuildStatus.BUILDING)
        progress.progress_percent = 60
        progress.add_log(f"Starting the tuning job: {len(plan.candidates)} candidates against the {plan.reference} "
                         f"reference, {plan.chunks} chunks of {plan.ctx} tokens.")
        build_temp = self.cache_dir / "builds" / config.build_id
        tune_out = build_temp / "tune"
        text_dir = build_temp / "tune-text"
        ensure_directory(tune_out)
        text = write_evaluation_text(text_dir / "evaluation.txt")
        probe_vols, probe_env = self._stage_mounts(config, progress, build_temp)
        sandbox, sandbox_env, sandbox_vols = self._sandbox(config, build_temp, target_path=target_path, job="tune",
                                                           progress=progress)
        vols = {str(tune_out): {"bind": "/build-cache/output", "mode": "rw"},
                str(text_dir): {"bind": "/build-cache/evaluation", "mode": "ro"}}
        vols.update(staged[1])
        vols.update(sandbox_vols)
        vols.update(probe_vols)
        env = self._container_env(config, staged[0])
        env.update(sandbox_env)
        env.update(probe_env)
        env.update(plan.env())
        env["JOB_TYPE"] = "tune"
        env["TUNE_TEXT"] = "/build-cache/evaluation/evaluation.txt"
        f16_vols, f16_env = build_large.f16_plan(config, Path(self.cache_dir), build_temp)
        vols.update(f16_vols)
        env.update(f16_env)
        # The convert stage writes the F16 the candidates are quantized from; a GGUF input is that file already
        # (the convert stage then only checks it, for a type it accepts)
        env["QUANTIZATION"] = "Q8_0" if str(staged[0]).lower().endswith(".gguf") else "F16"
        imatrix_file = build_temp / "imatrix" / "imatrix.dat"
        if plan.uses_imatrix:
            if not imatrix_file.exists():
                raise RuntimeError("The tuning measures types with the importance matrix, but none was computed.")
            vols[str(build_temp / "imatrix")] = {"bind": "/build-cache/imatrix", "mode": "ro"}
            env["IMATRIX_PATH"] = "/build-cache/imatrix/imatrix.dat"
        env.update(self._repo_overrides())
        self._verify_local_inputs(config)
        container = create_container(self.docker_client, image=image.id, volumes=vols, environment=env,
                                     name=f"llm-tune-{config.build_id}", **sandbox)
        exit_code = self._run_container(config, progress, container, "TUNE: ",
                                        end_record=end_folder(build_temp, "tune") / END_RECORD,
                                        decided=(sandbox, vols, env))
        exit_code = self._ended_by_record(progress, exit_code, "TUNE: ", job="tune")
        if exit_code != 0:
            raise RuntimeError(f"The tuning job failed with exit code {exit_code}\n"
                               f"{self._log_tail(progress, 'TUNE: ')}")
        reference, rows = tuning.read_results(tune_out / tuning.RESULTS_FOLDER, plan)
        tools = config.llama_cpp_tools or {}
        report = tuning.make_report(plan, reference, rows, build_id=config.build_id,
                                    text_sha256=text_sha256(),
                                    llama_cpp=str(tools.get("tag") or tools.get("commit") or "") or None)
        tuning.write_report(build_temp / "output", report)
        for line in tuning.report_lines(report):
            progress.add_log(line)
        del text

    @staticmethod
    def _forget_end_record(path: Path) -> None:
        """Removes an end record left by an earlier run, never through a link (the container writes the work folder:
        a linked job folder may point anywhere on this computer; the record behind it does not count either)."""
        try:
            if path.parent.is_symlink() or path.parent.parent.is_symlink():
                return
            path.unlink(missing_ok=True)   # a link in its place is removed itself, never what it points to
        except OSError:
            pass

    ISOLATION_LOG = {
        "stage_user": "Build sandbox: the stage modules run under their own user (the stage account, no "
                      "capabilities); the stage runner's memory and the end record's key are out of their reach.",
        "same_user": "Legacy mode (setting build_sandbox off): the stage modules run as the stage runner's own user; "
                     "the end record is sealed and checked against the exit status, but on a host that lets a process "
                     "read the memory of another of the same user, a module could read the key.",
    }

    def _verify_sandbox(self, container: Container, progress: "BuildProgress", prefix: str, options: Dict[str, Any],
                        volumes: Dict[str, Dict[str, str]], environment: Dict[str, str]) -> None:
        """Before a stage container starts: which mode its modules run in (progress.isolation, the log), and in the
        build sandbox the host's check that the engine created the container exactly as decided (utils/sandbox.py
        sandbox_problem over its inspect, Docker or Podman); a container that differs never starts."""
        from orchestrator.utils.sandbox import STAGE_ISOLATION_ENV, sandbox_problem
        isolated = (environment or {}).get(STAGE_ISOLATION_ENV) == "user"
        progress.isolation = "stage_user" if isolated else "same_user"
        progress.add_log(f"{prefix}{self.ISOLATION_LOG[progress.isolation]}")
        if not isolated:
            return
        reload = getattr(container, "reload", None)
        if callable(reload):
            try:
                reload()
            except Exception as e:  # noqa: BLE001 - no description: sandbox_problem refuses it
                self.logger.debug(f"Inspect of the stage container failed: {e}")
        from orchestrator.utils.docker_engine import engine_name
        problem = sandbox_problem(getattr(container, "attrs", None), options, volumes,
                                  engine=engine_name(self.docker_client) or "docker")
        if problem:
            raise RuntimeError(problem)
        self._passed(progress, "inspect")

    @staticmethod
    def _passed(progress: Optional["BuildProgress"], check: str) -> None:
        """One more check this build passed (the build's result lists them, runtime_layer.checks), once."""
        facts = getattr(progress, "runtime_layer", None)
        if isinstance(facts, dict):
            done = facts.setdefault("checks", [])
            if check not in done:
                done.append(check)

    @staticmethod
    def _last_stage(progress: "BuildProgress") -> Optional[str]:
        """The last stage module of the running job's stage order (target.yml's slot after_target may add one after
        target), which its done record must name; None before the order is known (build_end.LAST_STAGE then)."""
        stages = (progress.runtime_layer or {}).get("stages") or []
        return str(stages[-1]) if stages else None

    def _ended_by_record(self, progress: "BuildProgress", exit_code: int, prefix: str, job: str = "build") -> int:
        """The stage container's end by its end record AND its real exit status (Core/build_end.py end_problem):
        done (0) only for an exit status 0 with the stage runner's sealed done record of the job's last stage. Every
        other end with a plain text: an exit 0 without a record (never a silent success), a record a module script
        wrote, a done record with an exit status other than 0 (also after the framework stopped it past the grace)
        or before the last stage. A failed run keeps its exit code."""
        from orchestrator.Core.build_end import end_problem, stage_user_problem
        refused = stage_user_problem(progress.end_record, exit_code)
        if refused is not None:   # the stage runner's check of the stage account refused the build
            raise RuntimeError(f"{refused}\n{self._log_tail(progress, prefix)}")
        problem = end_problem(progress.end_record, exit_code, job, self._last_stage(progress))
        if problem is not None:
            raise RuntimeError(f"{problem}\n{self._log_tail(progress, prefix)}")
        return exit_code

    def _build_dependencies(self, config: BuildConfiguration, progress: BuildProgress,
                            target_path: Path) -> Tuple[Dict[str, Dict[str, str]], Dict[str, str]]:
        """(volumes, environment) of the dependencies the module's CMake flags switch on (runtime/build/deps.py):
        each fetched now when it is not in the cache (never in offline mode: DependencyMissing names it), checked
        against the sha256 recorded on its first fetch, and handed to the build read-only."""
        from orchestrator.Core.module_flags import module_cmake_words
        from orchestrator.runtime.build import deps
        needed = deps.needed_for(module_cmake_words(target_path))
        if not needed:
            return {}, {}
        from orchestrator.utils.locality import offline_mode
        cache = deps.DependencyCache(self.cache_dir, ledger=self._dependency_ledger())
        offline = offline_mode(self.config)
        entries = [cache.ensure(dep, offline=offline, owner=f"build {config.build_id}",
                                progress=lambda text: progress.add_log(text)) for dep in needed]
        for entry in entries:
            progress.add_log(f"Build dependency {entry.dependency.name} {entry.dependency.ref}: from the dependency "
                             f"cache, read-only (sha256 {entry.sha256[:16]}...).")
        return cache.mounts(entries), cache.environment(entries)

    def _dependency_ledger(self):
        """The per-user reservation ledger (the disk rule counts a dependency's fetch), None without a state folder."""
        framework = getattr(self, "framework", None)
        if framework is None:
            return None
        from orchestrator.Core.build_plan import state_dir
        state = state_dir(framework)
        if state is None:
            return None
        from orchestrator.Core.disk_plan import ReservationLedger
        return ReservationLedger(Path(state))

    @staticmethod
    def _staging_root(config: BuildConfiguration) -> Path:
        """Hidden folder next to the output folder (next to its target if it is a link): the same filesystem,
        so publishing is a rename, and deployment listings skip it."""
        out = Path(os.path.realpath(config.output_dir))
        return out.parent / f".{out.name}.{config.build_id}{STAGING_SUFFIX}"

    def _staged_output(self, config: BuildConfiguration) -> Path:
        return self._staging_root(config) / Path(config.output_dir).name

    def _discard_staged(self, config: BuildConfiguration, progress: BuildProgress):
        """Drops what a build that did not complete has staged; its output folder was never touched."""
        remove_tree(self._staging_root(config))
        progress.artifacts.clear()

    @staticmethod
    def _move(src: Path, dst: Path):
        try:
            os.replace(src, dst)  # atomic on one filesystem
        except OSError:
            shutil.move(str(src), str(dst))

    @staticmethod
    def _free_folder(dst: Path) -> Path:
        """The folder a build is published to: `dst`, or dst-2, dst-3, ... next to it when an earlier finished build
        (its manifest or its golden ZIP) is there. A golden artifact is never replaced by another build (eighth round,
        answer 3: golden artifacts are deleted only by the person)."""
        def taken(folder: Path) -> bool:
            return (folder / BUILD_MANIFEST).exists() or os.path.lexists(folder.parent / f"{folder.name}.zip")

        candidate, n = dst, 1
        while taken(candidate):
            n += 1
            candidate = dst.with_name(f"{dst.name}-{n}")
        return candidate

    @log_performance("BuildEngine", BUILD_STEP_MS, step="build step publish")
    def _publish_artifacts(self, config: BuildConfiguration, progress: BuildProgress):
        """Moves the staged files into the output folder (the manifest last) and the ZIP next to it. When an earlier
        build is in that folder, this one goes next to it (_free_folder): nothing of an earlier build is replaced."""
        root = self._staging_root(config)
        if not root.is_dir():
            return
        staged, planned = self._staged_output(config), Path(config.output_dir)
        dst = self._free_folder(planned)
        if dst != planned:
            progress.add_log(f"An earlier build is in {planned}; this build goes next to it: {dst}")
        files = sorted((f for f in staged.rglob("*") if f.is_file()),
                       key=lambda f: (f.name == BUILD_MANIFEST, str(f))) if staged.is_dir() else []
        ensure_directory(dst)
        for f in files:
            target = dst / f.relative_to(staged)
            ensure_directory(target.parent)
            self._move(f, target)
        archive = root / f"{planned.name}.zip"
        if archive.is_file():
            self._move(archive, dst.parent / f"{dst.name}.zip")
            progress.add_log(f"✅ Golden Artifact created: {dst.parent / f'{dst.name}.zip'}")
        if dst != planned:  # the artifacts are where they were published
            moved = []
            for item in progress.artifacts:
                path = Path(item)
                if path == planned.parent / f"{planned.name}.zip":
                    moved.append(str(dst.parent / f"{dst.name}.zip"))
                    continue
                try:
                    moved.append(str(dst / path.relative_to(planned)))
                except ValueError:
                    moved.append(item)
            progress.artifacts[:] = moved
            info = self._records.get(config.build_id)
            if info is not None:
                info["output_dir"] = str(dst)
        progress.published = str(dst)
        remove_tree(root)

    def _copy_file(self, src: Path, dst: Path, progress: BuildProgress):
        """shutil.copy2 that stops after a cancel and never follows a link."""
        self._check_cancelled(progress)
        fd = os.open(src, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_BINARY", 0))
        with open(fd, "rb") as fin, open(dst, "wb") as fout:
            for chunk in iter(lambda: fin.read(COPY_CHUNK), b""):
                self._check_cancelled(progress)
                fout.write(chunk)
        shutil.copystat(src, dst)

    @log_performance("BuildEngine", BUILD_STEP_MS, step="build step artifacts")
    def _extract_artifacts(self, config, progress):
        progress.current_stage = "Extracting"
        progress.progress_percent = 85
        
        src = self.cache_dir / "builds" / config.build_id / "output"
        dst = Path(config.output_dir)
        staged = self._staged_output(config)
        
        progress.add_log(f"Copying artifacts to {dst}...")
        if remove_tree(self._staging_root(config), label="build staging"):  # left over by an interrupted run
            # what stays would be published with this build's artifacts
            raise RuntimeError("The staging folder of an earlier attempt could not be removed (a file in it is "
                               "still open or cannot be deleted); close what uses it and start the build again.")
        ensure_directory(staged)
        
        if src.exists():
            count = 0
            root = os.path.realpath(src)
            for f in sorted(src.rglob("*")):
                inside = os.path.realpath(f).startswith(root + os.sep)
                if f.is_symlink() or not inside:
                    # Left by the sandboxed conversion: following it would copy a host file it cannot read.
                    # A link within the output is redundant, its target is copied anyway.
                    if not inside:
                        progress.add_warning(f"Not copied: '{f.relative_to(src)}' in the build output links "
                                             f"outside it.")
                    continue
                if f.is_file():
                    rel = f.relative_to(src)
                    target = staged / rel
                    ensure_directory(target.parent)
                    self._copy_file(f, target, progress)
                    progress.artifacts.append(str(dst / rel))  # where it is published
                    count += 1
            progress.add_log(f"Extracted {count} artifacts.")

    @staticmethod
    def _sha256_file(path: Path, progress: Optional[BuildProgress] = None) -> str:
        """sha256 of a model file; a cancelled build stops it between two chunks (BuildCancelled)."""
        return sha256_file(path, cancel=None if progress is None else lambda: BuildEngine._check_cancelled(progress))

    def _write_build_manifest(self, config: BuildConfiguration, output_dir: Path,
                              produced: Optional[List[str]] = None,
                              progress: Optional[BuildProgress] = None) -> Dict[str, Any]:
        """Completes build_info.json (written by the container) with the artifact list and hashes.
        Deployment finds builds through this manifest and installs its primary model file.
        `produced`: the files this build extracted; older files in the same folder (e.g. a build for
        another board) are not listed."""
        manifest_path = output_dir / BUILD_MANIFEST
        info: Dict[str, Any] = {}
        if manifest_path.is_file():
            try:
                loaded = json.loads(manifest_path.read_text(encoding="utf-8"))
                info = loaded if isinstance(loaded, dict) else {}
            except (OSError, ValueError):
                info = {}
        own = {Path(p).resolve() for p in produced} if produced is not None else None
        artifacts: List[Dict[str, Any]] = [
            {"file": f.name, "bytes": f.stat().st_size, "sha256": self._sha256_file(f, progress)}
            for f in sorted(output_dir.iterdir())
            if f.is_file() and f.name.lower().endswith(MODEL_FILE_SUFFIXES) and (own is None or f.resolve() in own)
        ]
        cards = self._model_cards(output_dir, artifacts, progress)
        target_ext = f".{config.target_format.value}"
        preferred = [a for a in artifacts if a["file"].lower().endswith(target_ext)] or artifacts
        primary = max(preferred, key=lambda a: a["bytes"])["file"] if preferred else None
        # Several weight files or bare safetensors/bin weights need their sidecar files (config, tokenizer).
        multi_file = len(preferred) > 1 or bool(primary and primary.lower().endswith((".safetensors", ".bin")))
        dataset = self._dataset_ref(config, progress)
        options = self._build_options(config, info, dataset)
        record = getattr(progress, "end_record", None) if progress is not None else None
        if progress is not None and record is not None and record.done:
            # How the build ended (Core/build_end.py, BuildProgress.end_facts): only a build whose end record says
            # done gets here; how its stage modules ran, how the end folder guarded the end record (protected, or
            # plainly "unprotected" on a host whose mounts keep no owner or mode) and the runtime layer's verdict
            info["end"] = progress.end_facts("done")
        info.update({
            "build_id": config.build_id,
            # A local model an AI caller pinned is recorded by its label, never its host path (it reaches AI callers)
            "model_source": getattr(getattr(config.local_inputs, "model", None), "ref", None) or config.model_source,
            "target": config.target_arch,
            "board": config.target_board or info.get("board"),
            "format": config.target_format.value,
            "quantization": config.quantization or info.get("quantization"),
            "imatrix": bool(config.use_imatrix and config.target_format == ModelFormat.GGUF),
            "created": datetime.now().isoformat(timespec="seconds"),
            "artifacts": artifacts,
            # the model card of each RKNN vision model (<name>.card.json, written by the Rockchip target module),
            # checked by the rules the board's engine checks it with
            "model_cards": cards,
            "primary": primary,
            "multi_file": multi_file,
            # What a recipe needs to reproduce the build
            "model_revision": config.model_revision,
            "target_pack_sha256": config.target_pack_sha256,
            "target_version": config.target_version,
            "toolchain_image": config.toolchain_image,
            "llama_cpp_tools": config.llama_cpp_tools,
            "max_context_length": config.max_context_length,
            # the toolkit that converted {name, line, version}, for a format whose version the person can choose
            **({"toolkit": dict(config.toolkit)} if config.toolkit else {}),
            "dataset": dataset,
            "lcf_version": __version__,
            # Every option this build was made with: an identical build is found by them (eighth round, N11)
            build_identity.MANIFEST_KEY: options,
            build_identity.DIGEST_KEY: build_identity.options_sha256(options),
        })
        if progress is not None:
            conversion = info.get("conversion")
            progress.result = {"quantization": info["quantization"], "board": info["board"], "functional_test":
                               conversion.get("functional_test") if isinstance(conversion, dict) else None}
            ports = self._built_ports(config, info)
            if ports:
                progress.result["ports"] = ports
        estimate = self._memory_estimate(config)
        if estimate is not None:   # the estimate before the build next to the real size, for later calibration
            real = next((a["bytes"] for a in artifacts if a["file"] == primary), None)
            info["memory_estimate"] = {**estimate, "real_model_bytes": real}
        tuned = getattr(config, "tuned", None)
        if tuned:   # a build of a tuning run's chosen type: the run and its measurement
            info["tuning"] = dict(tuned)
        # the large models: per-tensor types, the importance matrix's source, a GGUF input, the F16 intermediate
        info.update(build_large.record(config))
        if progress is not None:   # the tokenizer and chat-template check of the target stage, in the build's log
            lines, warnings = build_large.tokenizer_lines(info)
            for line in lines:
                progress.add_log(line)
            for warning in warnings:
                progress.add_warning(warning)
        if getattr(config, "tuning", None):   # a tuning run: its report, no model (Core/tuning.py)
            from orchestrator.Core.tuning import KIND, REPORT_FILE
            info["kind"] = KIND
            info["tuning_report"] = REPORT_FILE
        if getattr(config, "recipe", None):   # a recipe build: what was changed and whether the result reproduced the recipe's reference
            info["recipe"] = self._recipe_outcome(config, next((a for a in artifacts if a["file"] == primary), None),
                                                  progress)
        manifest_path.write_text(json.dumps(info, indent=2), encoding="utf-8")
        return info

    @staticmethod
    def _model_cards(output_dir: Path, artifacts: List[Dict[str, Any]],
                     progress: Optional[BuildProgress]) -> List[Dict[str, Any]]:
        """The model card next to each .rknn artifact, checked (runtime/bundle/model_card.py: the schema and that
        it names exactly this model by its SHA256); a missing or refused card is a warning, never a failed build: the
        person can give a card with the model."""
        from orchestrator.runtime.bundle.model_card import CardError, card_path_for, check_file
        out: List[Dict[str, Any]] = []
        for a in artifacts:
            if not a["file"].lower().endswith(".rknn"):
                continue
            path = card_path_for(output_dir / a["file"])
            if not path.is_file():
                out.append({"file": a["file"], "card": None, "result": "missing"})
                if progress is not None:
                    progress.add_warning(f"No model card next to {a['file']}: the conversion could not tell every "
                                         "fact the board's vision engine needs (its log says what); give the "
                                         "model's card with the model.")
                continue
            try:
                card = check_file(path, a["sha256"])
                out.append({"file": a["file"], "card": path.name, "result": "passed", "detail": card.summary()})
            except CardError as e:
                out.append({"file": a["file"], "card": path.name, "result": "refused", "detail": str(e)[:300]})
                if progress is not None:
                    progress.add_warning(f"The model card {path.name} is refused: {e}")
        return out

    @staticmethod
    def _build_options(config: BuildConfiguration, info: Dict[str, Any],
                       dataset: Optional[Dict[str, str]]) -> Dict[str, Any]:
        """The chosen options of this build (build_identity): a Hugging Face model by its repo id and the commit that
        was fetched, a local model by its weights files (name, size, time; never its path), the target and the sha256
        of its folder, board, format, quantization, importance matrix, calibration data, optimization, context
        length, GPU use and task."""
        pin = getattr(config.local_inputs, "model", None)
        local, is_local = None, pin is not None  # a local model is never named by its path here (AIs read manifests)
        if pin is not None:
            local = Path(pin.path) if getattr(pin, "path", None) else None
        elif config.local_inputs is None and config.model_source:
            candidate = Path(config.model_source).expanduser()
            if candidate.exists():
                local, is_local = candidate.resolve(), True
        return build_identity.build_options(
            model=None if is_local else config.model_source,
            revision=None if is_local else config.model_revision,
            weights=build_identity.local_weights(local) if local is not None else None,
            target=config.target_arch, target_sha256=config.target_pack_sha256,
            board=config.target_board or info.get("board"), fmt=config.target_format.value,
            quantization=config.quantization or info.get("quantization"),
            imatrix=bool(config.use_imatrix and config.target_format == ModelFormat.GGUF),
            dataset_sha256=(dataset or {}).get("sha256"), optimization=config.optimization_level.value,
            max_context_length=config.max_context_length, use_gpu=config.use_gpu, model_task=config.model_task,
            hardware_sha256=config.hardware_sha256,
            tensor_types=build_large.options(config).get("tensor_types") or None,
            toolkit=(config.toolkit or {}).get("line"),
            imatrix_sha256=(build_large.options(config).get("imatrix_source") or {}).get("sha256"))

    def _dataset_ref(self, config: BuildConfiguration, progress: Optional[BuildProgress]) -> Optional[Dict[str, str]]:
        path = Path(config.dataset_path) if config.dataset_path else None
        if path is None or not path.is_file():
            return None
        return {"name": path.name, "sha256": self._sha256_file(path, progress)}

    def _generate_model_card(self, config: BuildConfiguration, output_dir: Path, manifest: Optional[Dict[str, Any]] = None):
        readme_path = output_dir / "Model_Card.md"
        manifest = manifest or {}
        primary = next((a for a in manifest.get("artifacts", []) if a["file"] == manifest.get("primary")), None)
        model_hash = primary["sha256"] if primary else "n/a (no model file found)"

        usage_code = (
            "   Open the framework's Deployment window, select this build and deploy it to your device.\n"
            "   The generated package contains deploy.sh, which verifies the checksums and installs the model."
        )
        
        content = (
            f"# Model Card: {os.path.basename(config.model_source)}\n\n"
            f"## 🏗️ Build Information\n"
            f"- **Framework:** LLM Cross-Compiler Framework\n"
            f"- **Build ID:** {config.build_id}\n"
            f"- **Date:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n"
            f"- **Target Architecture:** {config.target_arch}\n"
            f"- **Target Format:** {config.target_format.value.upper()}\n"
            f"- **Quantization:** {config.quantization or 'FP16'}\n"
            f"- **IMatrix (Smart Calibration):** {'Enabled' if manifest.get('imatrix') else 'Disabled'}\n\n"
            f"## 🛡️ Security & Integrity\n"
            f"- **Primary Artifact:** {manifest.get('primary') or 'n/a'}\n"
            f"- **Primary Artifact Hash (SHA256):** `{model_hash}`\n"
            f"- **Base Image:** {config.base_image}\n\n"
            f"## 🚀 Usage\n"
            f"To deploy this model on your edge device:\n\n"
            f"{usage_code}\n\n"
            f"---\n"
            f"Generated automatically by LLM-Builder.\n"
        )
        
        try:
            with open(readme_path, "w", encoding="utf-8") as f: f.write(content)
        except Exception as e:
            self.logger.error(f"Failed to write Model Card: {e}")

    def _zip_folder(self, folder: Path, archive: Path, progress: BuildProgress):
        """The folder as <name>/... in a ZIP (like shutil.make_archive), stopping after a cancel."""
        with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as zf:
            zf.write(folder, folder.name)
            for path in sorted(folder.rglob("*")):
                arcname = str(Path(folder.name) / path.relative_to(folder))
                if path.is_dir():
                    zf.write(path, arcname)
                    continue
                info = zipfile.ZipInfo.from_file(path, arcname)
                info.compress_type = zipfile.ZIP_DEFLATED
                with open(path, "rb") as src, zf.open(info, "w") as dst:
                    for chunk in iter(lambda: src.read(COPY_CHUNK), b""):
                        self._check_cancelled(progress)
                        dst.write(chunk)

    def _board_ram(self, config: BuildConfiguration) -> Tuple[Optional[float], str]:
        """(MiB, where it comes from) of the build's board: its probe's RAM_TOTAL_MB when the build has a probe,
        else the most memory the board comes with (ram_max_gb of the target's capabilities); (None, "") when
        neither says (board_profiles.board_memory, the source the estimate before the build reads too)."""
        from orchestrator.Core.board_profiles import board_memory
        probe = None
        if config.hardware_probe:
            try:
                from orchestrator.runtime.probe_service import HardwareProbes
                state = getattr(self.config, "user_state_dir", None)
                probes = HardwareProbes(Path(state)) if isinstance(state, (str, Path)) else HardwareProbes()
                probe = probes.get(config.hardware_probe)
            except Exception:  # noqa: BLE001 - a probe that cannot be read: the capabilities' value
                probe = None
        caps = None
        tm = self.target_manager
        if config.target_board and tm is not None and hasattr(tm, "get_capabilities"):
            try:
                caps = tm.get_capabilities(config.target_arch)
            except Exception:  # noqa: BLE001 - no capabilities: nothing to compare with
                caps = None
        return board_memory(probe, caps, config.target_board)

    def _memory_estimate(self, config: BuildConfiguration) -> Optional[Dict[str, Any]]:
        """The memory estimate made before the build (BuildService.memory_estimate) when it is of this build's type."""
        est = getattr(config, "memory_estimate", None)
        if not isinstance(est, dict):
            return None
        if str(est.get("quantization") or "").casefold() != str(config.quantization or "").casefold():
            return None
        return est

    def _board_memory_warning(self, config: BuildConfiguration, manifest: Dict[str, Any],
                              progress: BuildProgress) -> None:
        """A warning when the build's model is large for its board's memory (board_profiles.memory_warning, with the
        KV cache the estimate before the build counted and that estimate's need named beside it): the build is never
        stopped for it, the person decides what they ask of their board."""
        primary = next((a for a in manifest.get("artifacts", []) if a["file"] == manifest.get("primary")), None)
        if primary is None or not config.target_board:
            return
        from orchestrator.Core.board_profiles import memory_warning
        ram, source = self._board_ram(config)
        est = self._memory_estimate(config) or {}
        text = memory_warning(int(primary.get("bytes") or 0), ram, str(config.target_board), source,
                              kv_bytes=int(est.get("kv_bytes") or 0), estimate_mib=est.get("need_mib"))
        if text:
            progress.add_warning(text)

    @log_performance("BuildEngine", BUILD_STEP_MS, step="build step golden artifact")
    def _create_golden_artifact(self, config: BuildConfiguration, progress: BuildProgress):
        progress.current_stage = "Archiving"
        progress.progress_percent = 95
        self._check_cancelled(progress)
        
        output_dir = Path(config.output_dir)
        staged = self._staged_output(config)
        ensure_directory(staged)
        
        progress.add_log("Writing build manifest and Model Card...")
        # Only this build's files are staged, so every model file there is its own.
        manifest = self._write_build_manifest(config, staged, progress=progress)
        if config.tuning:
            pass   # a tuning run's result is its report, no model
        elif not manifest.get("primary"):
            progress.add_warning("The build produced no model file.")
        else:
            self._board_memory_warning(config, manifest, progress)
        self._generate_model_card(config, staged, manifest)
        
        archive = self._staging_root(config) / f"{output_dir.name}.zip"
        try:
            progress.add_log("Creating Golden Artifact ZIP...")
            self._zip_folder(staged, archive, progress)
            progress.artifacts.append(str(output_dir.parent / archive.name))
        except BuildCancelled:
            raise
        except Exception as e:
            archive.unlink(missing_ok=True)
            progress.add_error(f"Failed to create Golden Artifact: {e}")
