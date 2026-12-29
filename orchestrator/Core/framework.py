#!/usr/bin/env python3
"""
LLM Cross-Compiler Framework - Framework Core (v2.4.0)
DIREKTIVE: Goldstandard, Central Dependency Injection.

Der Kernel des Systems. Initialisiert alle Manager in strikter,
sicherheitskritischer Reihenfolge und verknüpft die Komponenten.

Updates v2.4.0:
- Version Bump auf v2.4.0 (Smart Calibration Update).
"""

import asyncio
import threading
from pathlib import Path
from dataclasses import dataclass
from typing import TYPE_CHECKING, Optional, Any

# Utils
from orchestrator import __version__
from orchestrator.utils.lazy_imports import lazy_attributes, lazy_value
from orchestrator.utils.logging import setup_logging, get_logger

# Managers: imported when the framework boots (initialize), not when this module is imported, so a command that only
# reads the settings or the paths starts without them; the knowledge base (RAGManager) only once it is enabled. The
# names stay attributes of this module (framework.RAGManager, ...; a test may replace one).
from orchestrator.Core.config_manager import ConfigManager
_LAZY = {
    "UpdateManager": "orchestrator.utils.updater",
    "SecretsManager": "orchestrator.Core.secrets_manager",
    "DockerManager": "orchestrator.Core.docker_manager",
    "BuildEngine": "orchestrator.Core.builder",
    "TargetManager": "orchestrator.Core.target_manager",
    "ModelManager": "orchestrator.Core.model_manager",
    "RAGManager": "orchestrator.Core.rag_manager",
    "DittoCoder": "orchestrator.Core.ditto_manager",
    "SelfHealingManager": "orchestrator.Core.self_healing_manager",
    "DeploymentManager": "orchestrator.Core.deployment_manager",
    "CommunityManager": "orchestrator.Core.community_manager",
    "LLMOrchestrator": "orchestrator.Core.orchestrator",
    "BuildService": "orchestrator.Core.build_service",
    "JobService": "orchestrator.Core.job_service",
    "build_tool_registry": "orchestrator.tools.framework_tools",
}

__getattr__ = lazy_attributes(__name__, _LAZY)

if TYPE_CHECKING:  # annotations only
    from orchestrator.Core.build_service import BuildService
    from orchestrator.Core.community_manager import CommunityManager
    from orchestrator.Core.deployment_manager import DeploymentManager
    from orchestrator.Core.ditto_manager import DittoCoder
    from orchestrator.Core.docker_manager import DockerManager
    from orchestrator.Core.job_service import JobService
    from orchestrator.Core.model_manager import ModelManager
    from orchestrator.Core.orchestrator import LLMOrchestrator
    from orchestrator.Core.rag_manager import RAGManager
    from orchestrator.Core.self_healing_manager import SelfHealingManager
    from orchestrator.Core.target_manager import TargetManager
    from orchestrator.store_service.knowledge_client import ServiceKnowledge
    from orchestrator.utils.updater import UpdateManager


def _component(name: str) -> Any:
    """`name` of _LAZY: the value set on this module (imported earlier, or a test's stand-in), else imported now."""
    return lazy_value(globals(), name, __getattr__)


APP_ROOT = Path(__file__).resolve().parents[2]


def resolve_install_path(value, root=APP_ROOT) -> Path:
    """A configured path: "~" is the user's home, relative paths are relative to the installation (`root`), never
    the working directory."""
    path = Path(str(value)).expanduser()
    return path if path.is_absolute() else Path(root) / path


@dataclass
class FrameworkInfo:
    name: str = "LLM Cross-Compiler Framework"
    version: str = __version__
    edition: str = "Enterprise"
    installation_path: Path = Path(".")

class FrameworkManager:
    """
    Zentrale Instanz, die den Lebenszyklus aller Sub-Systeme steuert.
    """
    
    def __init__(self, config_file: Optional[str] = None, log_level: Optional[str] = None, interface: str = "cli"):
        # `interface`: "gui" or "cli", the actor the vault in the store service records each change with (part 3e-2)
        self.interface = interface
        # 0. Basic Setup (Pfade)
        self.app_root = APP_ROOT
        self.info = FrameworkInfo(installation_path=self.app_root)

        # Init Config & Logger first
        self.config = ConfigManager(config_file)
        level = (log_level or self.config.get("log_level", "INFO") or "INFO").upper()
        setup_logging(level=level if level in ("DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL") else "INFO")
        # One log of every process the person and Ditto can read (framework.log in the log folder, JSON lines)
        # or, once the person's records moved there, the log in the store service.
        from orchestrator.store_service.log_switch import add_framework_log
        add_framework_log(self.config)
        # the person's levels per part (`llmcf logs level`), after framework.log so it takes the lowest one asked for
        from orchestrator.utils.logging import LOG_LEVELS_SETTING, apply_part_levels
        apply_part_levels(self.config.get(LOG_LEVELS_SETTING, {}))
        self.logger = get_logger("FrameworkKernel")
        
        self.logger.info(f"Booting {self.info.name} v{self.info.version} ({self.info.edition})...")

        # Manager Placeholders (the annotations name the classes of _LAZY; they are not evaluated here)
        self.secrets_manager: Any = None   # SecretsManager, or ServiceSecrets once the vault moved (part 3e-2)
        self.docker_manager: Optional[DockerManager] = None
        self.target_manager: Optional[TargetManager] = None
        self.model_manager: Optional[ModelManager] = None
        # the person's own knowledge base, or the one in llmcf-store once their data moved (ensure_rag_manager)
        self.rag_manager: Optional[RAGManager | ServiceKnowledge] = None
        self.ditto_manager: Optional[DittoCoder] = None
        self.self_healing_manager: Optional[SelfHealingManager] = None
        self.deployment_manager: Optional[DeploymentManager] = None
        self.community_manager: Optional[CommunityManager] = None
        self.orchestrator: Optional[LLMOrchestrator] = None
        self.build_service: Optional[BuildService] = None
        self.job_service: Optional[JobService] = None
        self.tool_registry = None
        self.chat_feed = None  # Core.chat_feed.FeedStore: what arrives in the chat panel
        self.activity = None  # Core.activity.ActivityProducer: what Ditto and AI apps do, as rows of the chat feed
        self.ditto_archive = None  # Core.ditto_archive.DittoArchive: what Ditto learned (made with the recorder below)
        self.archive_recorder = None  # Core.archive_recorder.ArchiveRecorder: offers tool results to the archive
        self.updater: Optional[UpdateManager] = None

        self._initialized = False
        self.init_error: Optional[Exception] = None  # why initialize() failed (e.g. a StorageError)
        self._loop: Optional[asyncio.AbstractEventLoop] = None
        self._loop_thread: Optional[threading.Thread] = None

    def initialize(self) -> bool:
        """Führt die Boot-Sequenz durch."""
        if self._initialized: return True

        # The managers are imported here, at boot (see _LAZY), RAGManager in ensure_rag_manager. A broken
        # installation (a module that cannot be imported) stops the boot with that cause as init_error, like every
        # other boot error: the CLI prints it and exits with 1, the GUI shows it (no traceback).
        try:
            SecretsManager, DockerManager, BuildEngine, TargetManager, ModelManager, DittoCoder, \
                SelfHealingManager, DeploymentManager, CommunityManager, LLMOrchestrator, BuildService, JobService, \
                UpdateManager, build_tool_registry = map(_component, (
                    "SecretsManager", "DockerManager", "BuildEngine", "TargetManager",
                    "ModelManager", "DittoCoder", "SelfHealingManager", "DeploymentManager", "CommunityManager",
                    "LLMOrchestrator", "BuildService", "JobService", "UpdateManager", "build_tool_registry"))
        except ImportError as e:
            self.init_error = e
            self.logger.critical(f"A part of the framework cannot be imported (broken installation?): {e}")
            return False

        try:
            # === PHASE 1: SECURITY & BASE ===
            self.logger.info("[Boot Phase 1] Security & Infrastructure")
            
            # 1. Secrets (Keyring) - MUSS ZUERST KOMMEN
            # The person's own vault, or the vault in the store service once it moved there (part 3e-2).
            from orchestrator.Core.secret_hosts import framework_hosts
            from orchestrator.store_service.vault_switch import framework_vault
            self.secrets_manager = framework_vault(self, actor=self.interface, hosts_of=framework_hosts(self.config))
            if not self.secrets_manager.initialize():
                self.init_error = self.secrets_manager.storage_error
                self.logger.critical("Failed to initialize SecretsManager. Aborting for security reasons.")
                return False

            # The password of the framework's own account on a board opens its root window from this vault.
            from orchestrator.runtime.device.board_root import use_vault_of
            use_vault_of(self, self.config.user_state_dir)

            # 2. Docker Connectivity (the person's opt-in error report, enable_telemetry, is the crash dialog's:
            #    utils/crash_report.issue_link)
            # Relative data paths (targets, output, cache, models) resolve against the installation path,
            # never the working directory (the MCP server, for instance, is started from anywhere).
            self.docker_manager = DockerManager(self.config, base_dir=self.info.installation_path,
                                                secrets_manager=self.secrets_manager)
            if not self.docker_manager.initialize():
                self.logger.warning("Docker Engine not reachable. Build capabilities will be disabled.")
            
            # === PHASE 2: CORE LOGIC ===
            self.logger.info("[Boot Phase 2] Core Logic Managers")
            
            self.target_manager = TargetManager(self)
            self.target_manager.initialize() # Lädt Profile & Targets
            
            self.model_manager = ModelManager(self)  # models_dir resolves against the installation
            
            self.community_manager = CommunityManager(self)  # community modules and knowledge packs
            
            # === PHASE 3: AI SERVICES ===
            self.logger.info("[Boot Phase 3] AI & Knowledge Services")
            
            # RAG (Optional)
            self.ensure_rag_manager()

            # Ditto (the AI assistant): reads provider, model and keys from the settings on every call.
            self.ditto_manager = DittoCoder(self)
            
            # === PHASE 4: GUARDIANS & OPS ===
            self.logger.info("[Boot Phase 4] Guardians & Operations")
            
            # Self-Healing - needs Ditto!
            self.self_healing_manager = SelfHealingManager(self)
            
            # Deployment - needs Targets & Secrets!
            self.deployment_manager = DeploymentManager(self)
            
            # Orchestrator - needs everything
            build_engine = self.docker_manager.builder or BuildEngine(
                self.config, base_dir=self.info.installation_path, secrets_manager=self.secrets_manager)
            # One id -> folder map for the CLI, the build service, the orchestrator and the engine.
            build_engine.target_manager = self.target_manager
            self.orchestrator = LLMOrchestrator(self.config, build_engine=build_engine)
            # Typed entry point for tools (MCP server, Ditto) on top of the orchestrator
            self.build_service = BuildService(self)
            # Long operations other than builds (jobs); their summaries are kept in the per-user folder
            try:
                from orchestrator.store_service.jobs_switch import person_jobs
                state_dir = Path(self.config.user_state_dir)
                self.job_service = JobService(state_dir / "jobs", store=person_jobs(state_dir))
            except OSError as e:
                self.logger.warning(f"Job summaries are not kept (per-user folder: {e}).")
                self.job_service = JobService()
            # One tool registry with the user's permissions and the audit log, for Ditto and MCP.
            # Without it (e.g. an unusable per-user folder) only the AI tools are unavailable.
            try:
                self.tool_registry = build_tool_registry(self)
            except Exception as e:
                self.tool_registry = None
                self.logger.error(f"AI tools unavailable (tool permissions/audit log in the per-user folder): {e}")
            # The chat feed (messages, AI decisions with their reasons), signed with the permissions' key; opened on
            # first use, so a damaged file never stops the boot (`llm-cli doctor` reports it).
            try:
                from orchestrator.Core.chat_feed import open_chat_feed
                from orchestrator.store_service.records_switch import person_audit
                self.chat_feed = open_chat_feed(self, lambda: person_audit(self.config.user_state_dir))
            except Exception as e:
                self.chat_feed = None
                self.logger.error(f"The chat feed is unavailable (per-user folder): {e}")
            # What Ditto and AI apps do through tools becomes rows of that feed, written by this process (the GUI,
            # llmcf, every MCP server): the GUI shows them, whichever process did the work (Core/activity.py).
            try:
                from orchestrator.Core.activity import attach_activity
                self.activity = attach_activity(self)
            except Exception as e:
                self.activity = None
                self.logger.error(f"AI activity is not shown in the chat (it stays in the audit log): {e}")
            # What tool calls of every caller teach Ditto's archive (Core/archive_recorder.py): green-tested artifact
            # builds and a manufacturer's own pages; queued, never slowing or changing a call.
            try:
                from orchestrator.Core.archive_recorder import attach_archive
                self.archive_recorder = attach_archive(self)
            except Exception as e:
                self.archive_recorder = None
                self.logger.error(f"Ditto's archive does not learn from tool results: {e.__class__.__name__}")
            # Every build end of this process to the person's MQTT broker (Core/doorbell.py); nothing is sent until
            # the person sets one, and a broker that is down never blocks a build.
            try:
                from orchestrator.Core.doorbell import attach_doorbell
                self.doorbell = attach_doorbell(self)
            except Exception as e:
                self.doorbell = None
                self.logger.error(f"The MQTT doorbell is not available: {e.__class__.__name__}")

            # === DEPENDENCY INJECTION ===
            # Connect the Guardian (Self-Healing, which asks Ditto) to the Orchestrator
            self.orchestrator.inject_self_healing(self.self_healing_manager)

            # Updater (in development: not wired yet, see the roadmap)
            self.updater = UpdateManager(self.app_root)

            self._initialized = True
            self.logger.info("Framework successfully initialized.")
            return True

        except Exception as e:
            self.logger.critical(f"Fatal Error during framework initialization: {e}", exc_info=True)
            return False

    def run_coroutine(self, coro, timeout: Optional[float] = None):
        """Runs a coroutine on a long-lived background event loop and waits for its result.
        The orchestrator keeps build tasks on its loop, so that loop must outlive the caller (e.g. a GUI slot)."""
        if self._loop is None:
            self._loop = asyncio.new_event_loop()
            self._loop_thread = threading.Thread(target=self._loop.run_forever, name="framework-asyncio", daemon=True)
            self._loop_thread.start()
        return asyncio.run_coroutine_threadsafe(coro, self._loop).result(timeout)

    def _stop_loop(self, timeout: float = 10.0):
        """Ends the background event loop of run_coroutine: cancels what still runs on it (a request whose build is
        not finished stops being followed; the build itself is the engine's), stops the loop and waits for its
        thread. Without this every framework left a thread running until the process ended."""
        loop, thread = self._loop, self._loop_thread
        if loop is None:
            return
        self._loop, self._loop_thread = None, None
        if thread is threading.current_thread():  # called on the loop itself: it can only be told to stop
            loop.call_soon(loop.stop)
            return

        async def cancel_tasks():
            for _ in range(3):  # a cancelled worker may start the next one (the orchestrator's queue worker)
                tasks = [t for t in asyncio.all_tasks() if t is not asyncio.current_task()]
                if not tasks:
                    break
                for task in tasks:
                    task.cancel()
                await asyncio.gather(*tasks, return_exceptions=True)

        if loop.is_running():
            try:
                asyncio.run_coroutine_threadsafe(cancel_tasks(), loop).result(timeout)
            except Exception as e:  # a task that ignores its cancellation: stop the loop anyway
                self.logger.warning(f"Background tasks did not end: {e.__class__.__name__}")
            loop.call_soon_threadsafe(loop.stop)
        if thread is not None:
            thread.join(timeout)
        if thread is None or not thread.is_alive():
            loop.close()

    def ensure_rag_manager(self) -> Optional["RAGManager | ServiceKnowledge"]:
        """Creates the RAG manager on demand once RAG is enabled (also at runtime via GUI). Once the person's data
        moved into the store service llmcf-store, it is the service's knowledge base (store_service/switch_over.py,
        DESIGN round 155), with RAGManager's methods and results; when it cannot be told whether they moved, the
        service's is used for this call only (never the person's old copy) and the next call decides again. When the
        data moved while this process held the person's own knowledge base (DESIGN round 156), it follows them."""
        follow_move(self)
        if self.rag_manager is None and self.config.get("enable_rag_knowledge", False):
            from orchestrator.store_service import switch_over
            place = switch_over.where(self.config)
            if place.service:
                knowledge = switch_over.knowledge_base(self)
                if not place.settled:
                    return knowledge
                self.rag_manager = knowledge
            else:
                self.rag_manager = _component("RAGManager")(self)
            if self.community_manager is not None:  # knowledge packs installed while it was off
                self.community_manager.sync_knowledge_base(self.rag_manager)
        return self.rag_manager

    def _follow_move(self) -> None:
        """follow_move for this framework (store_service/move_flow.run_move calls it once the move is done)."""
        follow_move(self)

    def resolve_path(self, value) -> Path:
        """A configured path; relative ones are relative to the installation path, not the working directory."""
        return resolve_install_path(value, self.info.installation_path)

    def get_component(self, name: str) -> Any:
        """Service Locator für CLI/GUI Zugriff."""
        if not self._initialized:
            self.logger.warning("Framework not initialized. Auto-initializing...")
            self.initialize()
            
        components = {
            "secrets_manager": self.secrets_manager,
            "target_manager": self.target_manager,
            "model_manager": self.model_manager,
            "rag_manager": self.rag_manager,
            "ditto_manager": self.ditto_manager,
            "self_healing_manager": self.self_healing_manager,
            "deployment_manager": self.deployment_manager,
            "community_manager": self.community_manager,
            "orchestrator": self.orchestrator,
            "build_service": self.build_service,
            "job_service": self.job_service,
            "tool_registry": self.tool_registry,
            "chat_feed": self.chat_feed,
            "activity": self.activity,
            "ditto_archive": self.ditto_archive,
            "docker_client": getattr(getattr(self.docker_manager, "builder", None), "docker_client", None)
        }
        return components.get(name)

    def shutdown(self):
        """Graceful Shutdown."""
        self.logger.info("Shutting down Framework...")
        if self.archive_recorder is not None:  # what is queued is offered to the archive first
            self.archive_recorder.close()
        if self.rag_manager is not None:
            self.rag_manager.close()  # releases the lock on the embedded knowledge base storage
        approvals = getattr(self.tool_registry, "approvals", None)
        if approvals is not None:  # calls still waiting for the person end (audited); nothing runs after this
            try:
                approvals.close()
            except Exception as e:
                self.logger.warning(f"Pending approvals not closed: {e}")
        if self.activity is not None:  # the rows still queued are written first
            self.activity.close()
        if self.chat_feed is not None:
            self.chat_feed.close()
        self._stop_loop()
        self.logger.info("Shutdown complete.")


def follow_move(framework: Any) -> None:
    """When the person's data moved into llmcf-store while `framework` held their own knowledge base (another program
    moved them, or this one did), the own one is let go and the service's is used from here on, with Ditto's archive
    and its recorder over it; the old copy is never written again (RAGManager refuses to open it). One small file read
    while the own knowledge base is held; nothing otherwise. Reads only what it finds on `framework`."""
    from orchestrator.store_service import switch_over
    rag = getattr(framework, "rag_manager", None)
    if rag is None or switch_over.in_service(rag) or not switch_over.where(getattr(framework, "config", None)).service:
        return
    logger = getattr(framework, "logger", None)
    try:
        rag.close()
    except Exception as e:  # noqa: BLE001 - the old copy is let go either way
        if logger is not None:
            logger.warning(f"The old knowledge base did not close cleanly: {e.__class__.__name__}")
    framework.rag_manager = None
    if logger is not None:
        logger.info("The knowledge base moved into llmcf-store; this process uses it there from now on.")
    recorder = getattr(framework, "archive_recorder", None)
    if recorder is not None:
        from orchestrator.Core.archive_recorder import attach_archive
        recorder.close()
        framework.archive_recorder = attach_archive(framework)
