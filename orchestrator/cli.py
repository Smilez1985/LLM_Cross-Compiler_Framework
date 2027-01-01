#!/usr/bin/env python3
"""
LLM Cross-Compiler Framework - Command Line Interface (llm-cli)

Professional CLI for automation, CI/CD integration, and power users.
Supports all framework operations including Source Management, Module Generation,
AI Assistance, Deployment, Self-Healing, and Smart Calibration (IMatrix).
The version shown by --help, --version and the banner is orchestrator.__version__.
"""

import re
import sys
import json
import os
import time
import shutil
import dataclasses
from pathlib import Path
from typing import TYPE_CHECKING, Callable, Optional, Dict, Any, Iterable, List, NoReturn, Sequence, Tuple, Union
from datetime import datetime

import click
import yaml

from orchestrator.llm.sdk_env import guard_sdk_environment
from orchestrator.tools.confirm_channel import asks_through
from orchestrator.utils.helpers import redact_secrets
from orchestrator.utils.lazy_imports import lazy_attributes, lazy_value
from orchestrator.utils.logging import get_logger, setup_logging

if TYPE_CHECKING:  # annotations only: imported where first used (see _LAZY)
    from orchestrator.Core.builder import BuildEngine
    from orchestrator.Core.deployment_manager import DeploymentManager
    from orchestrator.Core.framework import FrameworkManager
    from orchestrator.Core.orchestrator import LLMOrchestrator
    from orchestrator.schemas.targets import OptimizationName
    from rich.table import Table as RichTable

# ============================================================================
# GLOBAL CONFIGURATION
# ============================================================================

from orchestrator import __version__  # noqa: E402
from orchestrator.utils.said import say

# Lazy loading: the framework, the build engine and the other managers are imported where a command first uses
# them, not here, so `llm-cli --help` and the commands that need no framework start fast. The names stay
# attributes of this module (cli.FrameworkManager, ...; a test may replace one).
_LAZY = {
    "FrameworkManager": "orchestrator.Core.framework",
    "LLMOrchestrator": "orchestrator.Core.orchestrator", "BuildRequest": "orchestrator.Core.orchestrator",
    "WorkflowType": "orchestrator.Core.orchestrator", "PriorityLevel": "orchestrator.Core.orchestrator",
    "OrchestrationStatus": "orchestrator.Core.orchestrator",
    "BuildEngine": "orchestrator.Core.builder", "OptimizationLevel": "orchestrator.Core.builder",
    "repo_override_names": "orchestrator.Core.builder",
    "ModuleGenerator": "orchestrator.Core.module_generator",
    "DeploymentManager": "orchestrator.Core.deployment_manager",
}

__getattr__ = lazy_attributes(__name__, _LAZY)


def _lazy(name: str) -> Any:
    """`name` of _LAZY: the value set on this module (imported earlier, or a test's stand-in), else imported now."""
    return lazy_value(globals(), name, __getattr__)


# rich is imported when a command first prints, not for --help.
def Console(*args, **kwargs):  # noqa: N802 - rich's Console
    from rich.console import Console as RichConsole
    return RichConsole(*args, **kwargs)


def escape(markup: str, *args, **kwargs) -> str:
    """rich's markup escape."""
    from rich.markup import escape as rich_escape
    return rich_escape(markup, *args, **kwargs)


def Table(*args, **kwargs):  # noqa: N802 - rich's Table
    from rich.table import Table as RichTable
    return RichTable(*args, **kwargs)


def Panel(*args, **kwargs):  # noqa: N802 - rich's Panel
    from rich.panel import Panel as RichPanel
    return RichPanel(*args, **kwargs)


class _SharedConsole:
    """The console the commands print to (rich's Console), made at its first use."""

    def __init__(self):
        self._console = None

    def real(self):
        """rich's Console itself."""
        if self._console is None:
            self._console = Console()
        return self._console

    def __getattr__(self, name: str) -> Any:
        return getattr(self.real(), name)


console = _SharedConsole()


def _rich_console():
    """The Console behind `console`, for rich APIs that need the object itself (a live display enters it with
    `with console:`, which a stand-in cannot forward)."""
    return console.real() if isinstance(console, _SharedConsole) else console

# ============================================================================
# CLICK CONTEXT UND MANAGER INITIALISIERUNG
# ============================================================================

class FrameworkContext:
    """Shared context for CLI commands, hält Instanzen der Core-Manager"""
    
    def __init__(self):
        # The settings themselves are read by ConfigManager (see _settings and FrameworkManager), never copied here.
        self.config_path: Optional[str] = None
        self.log_level: Optional[str] = None
        self.init_error: Optional[Exception] = None
        self.framework_manager: Optional[FrameworkManager] = None
        self.orchestrator: Optional[LLMOrchestrator] = None
        self.build_engine: Optional[BuildEngine] = None
        self.deployment_manager: Optional[DeploymentManager] = None
        self.verbose: bool = False
        self.quiet: bool = False
        self.http_client: Any = None  # reaches the providers for sign-in checks (tests: a mock transport)
        self.mcp_token: Optional[str] = None  # LCF_MCP_TOKEN, taken from the environment for `mcp serve` only
        self.settings: Any = None  # the settings read without booting the framework (see _settings)
        self._initialized: bool = False
        
    def initialize(self):
        """Initialisiert FrameworkManager und Orchestrator."""
        if self._initialized:
            return
            
        try:
            # Framework Manager initialisieren
            self.framework_manager = _lazy("FrameworkManager")(self.config_path, log_level=self.log_level)
            
            if not self.framework_manager.initialize():
                # The cause itself (e.g. the credential storage error with its choices), not just "failed".
                raise (getattr(self.framework_manager, "init_error", None)
                       or RuntimeError("Framework Manager initialization failed"))
            
            # Orchestrator initialisieren  
            self.orchestrator = self.framework_manager.orchestrator # Hole vom Kernel
            
            # Deployment Manager (NEU: v2.0 Integration)
            self.deployment_manager = self.framework_manager.get_component("deployment_manager")
            
            # Build Engine ist über Orchestrator verfügbar
            if self.orchestrator:
                self.build_engine = self.orchestrator.build_engine
            
            self._initialized = True
            _offer_installation_take_over(self.framework_manager.config)
            
        except Exception as e:
            self.init_error = e
            Console(stderr=True).print(f"[red]Failed to initialize framework: {escape(str(e))}[/red]")
            return
        _offer_move_at_start(self)   # outside the boot: Ctrl+C at its questions stops the command, not the boot

    @property
    def manager(self) -> "FrameworkManager":
        """The booted framework, for a command that called require_framework() (which exits when the framework
        cannot boot); before that it is a programming error, named as one (DESIGN round 140, step 4c)."""
        if self.framework_manager is None:
            raise RuntimeError("the framework is not booted: call require_framework() first")
        return self.framework_manager

    def require_framework(self) -> "FrameworkContext":
        """Boots the framework on first use; commands that do not need it work without a keyring or Docker.
        Exit code 5 when the credential vault cannot be used (the message names the choices), 1 otherwise."""
        self.initialize()
        if self.init_error or not self.framework_manager:
            storage = (getattr(self.init_error, "code", None) or "").startswith("storage.")
            sys.exit(5 if storage else 1)
        return self


pass_context = click.make_pass_decorator(FrameworkContext, ensure=True)


# ============================================================================
# UTILITY FUNCTIONS
# ============================================================================

def _settings(ctx: "FrameworkContext"):
    """The framework's settings (config.yml, a -c file, LLM_FRAMEWORK_* variables) and its path rule (relative to
    the installation), as Ditto, builds and the GUI use them. A booted framework's own settings when there is
    one; otherwise they are read without booting it, so the command needs neither a keyring nor Docker."""
    from orchestrator.Core.framework import resolve_install_path
    fm = ctx.framework_manager
    if fm is not None:
        return fm.config, fm.resolve_path
    if ctx.settings is None:
        from orchestrator.Core.config_manager import ConfigManager
        ctx.settings = ConfigManager(ctx.config_path)
    return ctx.settings, resolve_install_path


def _offer_installation_take_over(config: Any) -> None:
    """Once per person (Core/install_migration.py): what an earlier version wrote into the installation folder is
    named on stderr with the command that moves it; nothing is moved without being asked."""
    try:
        from orchestrator.Core import install_migration
        left = install_migration.pending(config)
        if left and install_migration.offered_once():
            Console(stderr=True).print(
                f"[yellow]An earlier version kept {len(left)} item(s) of yours in the installation folder "
                f"({escape(', '.join(i.relative for i in left[:5]))}{', ...' if len(left) > 5 else ''}); the "
                "installation is shared and no longer written to. 'llm-cli config take-over' moves them into your "
                "own folders.[/yellow]")
    except Exception as e:  # noqa: BLE001 - the offer never stops a command
        get_logger(__name__).debug(f"Installation take-over not checked: {e}")


# Commands that never begin the move by themselves: the MCP server and the editors' agent (they serve AIs and editors,
# never a person at a terminal) and the move itself.
_NO_MOVE_AT_START = (("mcp",), ("acp",), ("knowledge", "move"), ("secrets", "move"), ("logs", "move"))


def _output_at_terminal() -> bool:
    """Whether standard output is a terminal too (not piped into another program or a file, e.g. `--json | jq`)."""
    try:
        return sys.stdout is not None and bool(sys.stdout.isatty())
    except (AttributeError, ValueError):
        return False


def _offer_move_at_start(ctx: "FrameworkContext") -> None:
    """Parts (2d-3c), (3e-3) and (4e-3) of the account llmcf (DESIGN rounds 156, 160 and 162): at the first command at
    a terminal after the update, the moves into llmcf-store begin by themselves, the knowledge base's first, then the
    vault's, then the records', with the same questions as `llm-cli knowledge move`, `llm-cli secrets move` and
    `llm-cli logs move`, before the command runs. Never without a terminal (scripts, Ditto, the MCP server), never one
    the person answered no to (due_at_start of each flow); a problem never stops the command."""
    try:
        if not (_interactive() and _output_at_terminal()):
            return
        current = click.get_current_context(silent=True)
        words = tuple(current.command_path.split()[1:]) if current is not None else ()
        if any(words[:len(prefix)] == prefix for prefix in _NO_MOVE_AT_START):
            return
        from orchestrator.store_service import move_flow, records_move_flow, vault_move_flow
        if move_flow.due_at_start(ctx.framework_manager):
            console.print("[bold]Your knowledge base can move into the store service llmcf-store now[/bold] (offered "
                          "at start until you answer no; 'llm-cli knowledge move' offers it at any time).")
            _run_move_cli(ctx)
        if vault_move_flow.due_at_start(ctx.framework_manager):
            console.print("[bold]Your vault can move into the store service llmcf-store now[/bold] (offered at start "
                          "until you answer no; 'llm-cli secrets move' offers it at any time).")
            _run_vault_move_cli(ctx)
        if records_move_flow.due_at_start(ctx.framework_manager):
            console.print("[bold]Your records can move into the store service llmcf-store now[/bold] (offered at start "
                          "until you answer no; 'llm-cli logs move' offers it at any time).")
            _run_records_move_cli(ctx)
    except click.exceptions.Abort:
        raise   # Ctrl+C or the end of input at its questions: the command stops, as at any question
    except Exception as e:  # noqa: BLE001 - the move at start never stops a command
        get_logger(__name__).debug(f"The move at start was not offered: {e}")


def _target_folders(ctx: "FrameworkContext") -> Tuple[Path, List[Path]]:
    """(the folder new targets go to, every targets folder in reading order): the person's own targets folder (the
    per-user folder for an installed copy, which is never written to) and the shipped targets before it."""
    from orchestrator.Core.target_manager import own_targets_dir, target_roots
    config, resolve = _settings(ctx)
    return Path(own_targets_dir(config, resolve)), [Path(r) for r in target_roots(config, resolve)]


def _allow_sdk_env_headers(config_path: Optional[str]) -> Any:
    """The setting ai_allow_sdk_env_headers (read only when OPENAI/ANTHROPIC_CUSTOM_HEADERS is set). Settings that
    cannot be read count as no: the variables are then dropped and the command still runs."""
    try:
        from orchestrator.Core.config_manager import ConfigManager
        return ConfigManager(config_path).get("ai_allow_sdk_env_headers", False)
    except Exception as e:
        get_logger(__name__).warning(f"Could not read ai_allow_sdk_env_headers ({e.__class__.__name__}).")
        return False


# ============================================================================
# MAIN CLI GROUP
# ============================================================================

CLI_HELP = f"""
    🚀 LLM Cross-Compiler Framework CLI v{__version__}

    Professional command-line interface for cross-compiling Large Language Models
    for edge hardware. Supports automation, CI/CD integration, Deployment,
    Self-Healing and Smart Calibration (IMatrix).

    Sign Ditto in to an AI provider with `llm-cli ditto login <provider>`;
    `llm-cli ditto auth status` shows the sign-in of every provider.
    """


@click.group(help=CLI_HELP)
@click.version_option(version=__version__)
@click.option('--config', '-c', type=click.Path(exists=True), help='Configuration file path')
@click.option('--verbose', '-v', is_flag=True, help='Verbose output')
@click.option('--quiet', '-q', is_flag=True, help='Quiet output')
@click.option('--log-level', default='INFO', type=click.Choice(['DEBUG', 'INFO', 'WARNING', 'ERROR']))
@click.option('--debug-http', is_flag=True,
              help='Log HTTP and provider SDK debug output to stderr and keep ANTHROPIC_LOG/OPENAI_LOG=debug '
                   '(credentials stay redacted)')
@pass_context
def cli(ctx: FrameworkContext, config: Optional[str], verbose: bool, quiet: bool, log_level: str,
        debug_http: bool):
    """The help text is CLI_HELP (its version comes from orchestrator.__version__)."""
    # The stdio client's MCP token: taken out of the environment before anything else runs, for every command, so
    # no command and no child process ever inherits it; only `mcp serve` gets it, through the context.
    from orchestrator.tools.mcp_env import ENV_VAR
    ctx.mcp_token = os.environ.pop(ENV_VAR, None)
    from orchestrator.Core.request_store import set_program
    set_program("cli")  # shown with this process's builds in the shared build state
    # ConfigManager reads this file (and reports it on stderr if it cannot be read) wherever settings are needed.
    ctx.config_path = config
    ctx.log_level = "DEBUG" if verbose else ("ERROR" if quiet else log_level)
    ctx.verbose = verbose
    ctx.quiet = quiet

    # Applies to framework loggers too; they are created before FrameworkManager configures logging.
    setup_logging(level=ctx.log_level, debug_http=debug_http)

    # Every command, `mcp serve` included, passes here before anything starts a thread.
    for warning in guard_sdk_environment(lambda: _allow_sdk_env_headers(config), debug_http=debug_http):
        # One line each, whatever the terminal width (MCP clients log stderr line by line).
        Console(stderr=True, soft_wrap=True).print(f"[yellow]Warning: {escape(warning)}[/yellow]")

    if not quiet:
        Console(stderr=True).print(Panel(
            f"[bold cyan]LLM Cross-Compiler Framework CLI v{__version__}[/bold cyan]\n"
            f"Professional cross-compilation for edge AI",
            title="🚀 Framework CLI"
        ))


# ============================================================================
# TARGET MANAGEMENT COMMANDS
# ============================================================================

@cli.group()
def targets():
    """Manage hardware targets and architectures"""
    pass


@targets.command('list')
@click.option('--format', '-f', default='table', type=click.Choice(['table', 'json', 'yaml']))
@pass_context
def list_targets(ctx: FrameworkContext, format: str):
    """List the hardware targets: id (the value for --target), name, boards and formats from their capabilities"""
    from orchestrator.Core.build_service import BuildService, BuildServiceError
    ctx.require_framework()
    fm = ctx.framework_manager
    try:
        targets = (getattr(fm, "build_service", None) or BuildService(fm)).list_targets().targets
    except BuildServiceError as e:
        console.print(f"[red]{escape(str(e))}[/red]")
        sys.exit(1)
    if format != 'table':
        data = [t.model_dump(mode="json") for t in targets]
        click.echo(json.dumps(data, indent=2) if format == 'json' else yaml.safe_dump(data, sort_keys=False))
        return
    if not targets:
        console.print("[yellow]No targets found.[/yellow]")
        return
    table = Table(title="Available Targets")
    table.add_column("ID", style="cyan", no_wrap=True)
    table.add_column("Name")
    table.add_column("Architecture", style="green")
    table.add_column("Boards", style="magenta")
    table.add_column("Formats", style="yellow")
    table.add_column("Build test")
    for t in targets:
        table.add_row(escape(t.id), escape(t.name or ""), escape(t.architecture or "-"),
                      escape(", ".join(t.boards) or "-"),
                      escape(", ".join(f.id for f in t.formats) or "- (no capabilities declared)"),
                      escape(t.build_test.line if t.build_test else "- (shipped)"))
    console.print(table)
    if any(t.build_test is not None and t.build_test.state == "needs_rework" for t in targets):
        console.print("A module that needs rework is repaired with 'llm-cli module repair <ID>' (by hand, or "
                      "--propose for a proposal from its error log).")


@targets.command('boards')
@click.argument('target_name')
@pass_context
def target_boards(ctx: FrameworkContext, target_name: str):
    """Each board of a target with its optimization profile (the llama.cpp options the build recipe plans for it,
    the recommended quantizations, memory profile and optimization level) and its benchmark rows, each marked
    measured, published or unmeasured (the board tests of this computer's builds included). The same as Build >
    Targets... > Boards..."""
    from orchestrator.Core.board_profiles import board_lines, old_format_entries, old_format_note
    ctx.require_framework()
    tm = ctx.manager.get_component("target_manager")
    tid = tm.resolve(target_name) if tm else None
    if tid is None:
        console.print(f"[red]Unknown target '{escape(target_name)}'.[/red]")
        sys.exit(2)
    data = tm.get_board_data(tid)
    if data is None:
        console.print(f"[red]The optimization profiles or benchmarks of '{escape(tid)}' are not valid; "
                      f"'llm-cli targets validate {escape(tid)}' names why.[/red]")
        sys.exit(1)
    data = _with_measured_rows(ctx, tid, data)
    for line in board_lines(tm.get_capabilities(tid), data):
        console.print(escape(line))
    note = old_format_note(old_format_entries(tm.get_target(tid) or {}))
    if note:
        console.print(f"[yellow]{escape(note)}[/yellow]")


def _with_measured_rows(ctx: FrameworkContext, tid: str, data):
    """`data` with the measured rows of the board tests of this computer's builds before target.yml's rows."""
    try:
        from orchestrator.Core.build_service import BuildService
        framework = getattr(ctx, "framework_manager", None)
        service = getattr(framework, "build_service", None) or BuildService(framework) if framework else None
        measured = service.measured_benchmarks(tid) if service is not None else []
    except Exception:  # noqa: BLE001 - no measured rows: target.yml's rows alone
        measured = []
    if not measured:
        return data
    return data.model_copy(update={"performance_benchmarks": list(measured) + list(data.performance_benchmarks)})


@targets.command('validate')
@click.argument('target_name')
@pass_context
def validate_target(ctx: FrameworkContext, target_name: str):
    """Check that a target loads and that its capabilities block passes the schema (exit code 1 if not)"""
    ctx.require_framework()
    tm = ctx.manager.get_component("target_manager")
    if not tm:
        console.print("[red]Target Manager not available[/red]")
        sys.exit(1)
    check = tm.validate(target_name)  # the one check (the GUI's Check target calls it too)
    if not check.found:
        console.print(f"[red]❌ Target '{escape(target_name)}' not found (or its target.yml cannot be read; "
                      f"see the log).[/red]")
        sys.exit(1)
    tid = check.target_id
    if check.no_capabilities:
        console.print(f"[yellow]Target '{escape(tid)}' loads but declares no capabilities: boards, formats and "
                      "quantizations are not checked before a build. Add a 'capabilities:' block "
                      "(see targets/Rockchip/target.yml).[/yellow]")
        return
    if check.errors:
        console.print(f"[red]❌ Target '{escape(tid)}': its capabilities block is invalid:[/red]")
        for where, message in check.errors:
            console.print(f"[red]  {escape(where)}: {escape(message)}[/red]")
        sys.exit(1)
    console.print(f"[green]✅ Target '{escape(tid)}' is valid ({check.boards} boards, formats: "
                  f"{escape(', '.join(check.formats))})[/green]")
    _old_format_line(check)


def _old_format_line(check) -> None:
    """The plain note about entries in the format before 3.2.0 the check ignored (board_profiles.old_format_note)."""
    from orchestrator.Core.board_profiles import old_format_note
    note = old_format_note(getattr(check, "old_format", ()))
    if note:
        console.print(f"[yellow]{escape(note)}[/yellow]")


# ============================================================================
# MODULE MANAGEMENT COMMANDS (WIZARD VIA CLI)
# ============================================================================

@cli.group()
def module():
    """Manage hardware target modules"""
    pass

def _target_profile(probe_file, strict: bool):
    """The hardware profile in a probe file of the target (schema 2, or schema 1 converted), for the runtime: block of
    a new module. strict: a file that is no probe profile is an error; otherwise it gives None (a free-form probe
    that only the AI reads)."""
    from orchestrator.runtime.profile import ProfileError, read_profile
    try:
        return read_profile(Path(probe_file))
    except (ProfileError, OSError, ValueError) as e:
        if strict:
            console.print(f"[red]{escape(str(probe_file))} is not a hardware probe profile: {escape(str(e))}[/red]")
            sys.exit(1)
        console.print("[yellow]The probe file is not a hardware probe profile (llm-cli scan writes one), so the "
                      "module's runtime: block plans the device runtime when the device is probed.[/yellow]")
        return None


@module.command('create')
@click.option('--name', default=None, help='Name of the new target (default with --probe: the board named by the probe, '
                                           'unique among the targets; otherwise asked)')
@click.option('--arch', default=None, type=click.Choice(['aarch64', 'x86_64', 'armv7l', 'riscv64']),
              help='CPU architecture (default with --probe: the probe\'s; otherwise asked)')
@click.option('--sdk', default=None, help='Special SDK, e.g. CUDA, RKNN (default with --probe: from the probe\'s '
                                          'accelerators; otherwise asked, None)')
@click.option('--probe', 'probe_file', type=click.Path(exists=True, dir_okay=False), default=None,
              help="Hardware probe of the target (llm-cli scan --device writes one): stored in the probe store as the "
                   "module wizard stores it, and the module's runtime: block is the build recipe's plan from it")
@click.option('--description', default=None, help='Description of the target (asked when not given)')
@click.option('--base-image', 'base_image', default=None, help='Base Docker image (asked when not given; default '
                                                               'debian:bookworm-slim)')
@click.option('--packages', default=None, help='System packages, separated by commas or spaces (asked when not given)')
@click.option('--cpu-flags', 'cpu_flags', default=None,
              help="GCC flags for the board package's cross build (the config stage; the plan from the board's probe "
                   "comes after them and wins where it decides); asked when not given")
@click.option('--cmake-flags', 'cmake_flags', default="",
              help="CMake options for llama.cpp in the board package's cross build (the config stage; the plan from "
                   "the board's probe wins where it decides)")
@click.option('--setup-commands', 'setup_file', type=click.Path(exists=True, dir_okay=False), default=None,
              help="File with the commands the source stage runs once before converting (as the unprivileged build "
                   "user, without network)")
@click.option('--quantization-logic', 'quant_file', type=click.Path(exists=True, dir_okay=False), default=None,
              help="File with the bash 'case' branches of the convert stage (modules/convert_module.sh)")
@click.option('--knowledge-root', 'knowledge_roots', multiple=True, metavar='URL',
              help="Attach the knowledge base's pages crawled from this address (Deep Ingest, privacy scrub applied); "
                   "repeatable. Only these pages are attached, never the rest of the knowledge base")
@click.option('--formats', 'formats_file', type=click.Path(exists=True, dir_okay=False), default=None,
              help="YAML or JSON file with the output formats of the module, the general template's variables: a "
                   "list whose entries are a format's values (id, label, converter with its args, input, "
                   "output_extension, quantizations, default_quantization, runtime_libraries, board_paths, sdk, "
                   "vendor_files, quantize_on, gpu_memory) or a preset name (gguf, rknn, rkllm). Without it the "
                   "module builds GGUF")
@click.option('--set', 'set_values', multiple=True, metavar='FORMAT.PATH=VALUE',
              help="Set one value of an output format (the general template's variables), e.g. "
                   "hef.converter.command=/opt/vendor/bin/conv or hef.quantizations=int8,int16; a new FORMAT id adds "
                   "a format; repeatable, applied after --formats ('llm-cli module fields' lists the paths)")
@click.option('--ask-values', 'ask_values', is_flag=True,
              help="Ask for each value of the output formats at the terminal, with its explanation and the current "
                   "value (from --formats or --set) as the default")
@click.option('--dependencies', 'dependencies_file', type=click.Path(exists=True, dir_okay=False), default=None,
              help="YAML or JSON file with what the module's SDK and toolchain need: a list of entries (name, version, "
                   "kind: system_package, pip_package, vendor_file, base_image or board_driver, origin, source, url, "
                   "sha256, check, redistributable, note). A system package becomes a pinned apt package and a pip "
                   "package a hash-checked wheel of the build image; a vendor file waits for your own licence "
                   "acceptance, a driver of the board is only listed ('llm-cli module deps' shows the list)")
@click.option('--edit', 'edit_files', is_flag=True,
              help="The module wizard's \"edit all files\" step: the module is made in a scratch folder, each of its "
                   "stage modules, target.yml and Dockerfile opens in $EDITOR, the diff is shown and the checks run "
                   "again; it is saved into the targets folder only when every check passes and you say yes")
@pass_context
def module_create(ctx: FrameworkContext, name: Optional[str], arch: Optional[str], sdk: Optional[str],
                  probe_file: Optional[str], description: Optional[str], base_image: Optional[str],
                  packages: Optional[str], cpu_flags: Optional[str], cmake_flags: str, setup_file: Optional[str],
                  quant_file: Optional[str], knowledge_roots: tuple, formats_file: Optional[str], edit_files: bool,
                  set_values: tuple = (), ask_values: bool = False, dependencies_file: Optional[str] = None):
    """Create a new hardware target module (the module wizard's values as options; what is not given is asked)"""
    if ask_values and not _interactive():
        console.print("[red]--ask-values asks at a terminal; without one give the values with --formats FILE or "
                      "--set FORMAT.PATH=VALUE.[/red]")
        sys.exit(2)
    from orchestrator.Core.module_generator import probe_module_name, probe_sdk
    # The person's own targets folder, as builds and the GUI use it; names are checked against every targets folder.
    targets_dir, roots_read = _target_folders(ctx)
    others = [r for r in roots_read if r != targets_dir]
    profile = _target_profile(probe_file, strict=True) if probe_file else None
    if probe_file:   # into the probe store as the module wizard's import does (scan_steps.import_probe; prints its id)
        _scan_import(ctx, _probe_store(ctx), Path(probe_file), None)
    if profile is not None:
        arch = arch or {"arm64": "aarch64", "armv7": "armv7l"}.get(str(profile.get("ARCH") or ""),
                                                                   str(profile.get("ARCH") or "")) or None
        if arch not in ('aarch64', 'x86_64', 'armv7l', 'riscv64'):
            arch = None
        name = name or probe_module_name(profile, [targets_dir, *others])
        sdk = sdk or probe_sdk(profile)
    name = name or click.prompt("Module Name")
    arch = arch or click.prompt("Architecture", type=click.Choice(['aarch64', 'x86_64', 'armv7l', 'riscv64']))
    sdk = sdk or click.prompt("SDK/Backend", default="None")

    console.print(f"\n[bold cyan]Creating new target module: {escape(name)}[/bold cyan]")
    base_os = base_image or click.prompt("Base Docker Image", default="debian:bookworm-slim")
    description = description or click.prompt("Description", default=f"Target for {name}")
    if packages is None:
        console.print("Enter required system packages (comma separated):")
        packages = click.prompt("Packages", default="build-essential, cmake, git")
    package_list = [p for p in re.split(r"[\s,]+", packages) if p]
    if cpu_flags is None:
        cpu_flags = click.prompt("CPU flags for the board package's cross build (the probe's plan wins)", default="")

    def read(path: Optional[str]) -> str:
        return Path(path).read_text(encoding="utf-8") if path else ""

    module_data = {
        "module_name": name,
        "architecture": arch,
        "sdk": sdk,
        "description": description,
        "base_os": base_os,
        "packages": package_list,
        "cpu_flags": cpu_flags,
        "supported_boards": [],
        "setup_commands": read(setup_file),
        "cmake_flags": cmake_flags,
        "quantization_logic": read(quant_file),
        "detection_commands": "lscpu",
        "formats": read(formats_file),
        "dependencies": read(dependencies_file),
    }
    if set_values or ask_values:
        try:
            module_data["formats"] = _formats_text(_values_from(module_data["formats"], set_values, ask_values))
        except ValueError as e:
            console.print(f"[red]{escape(str(e))}[/red]")
            sys.exit(2)

    roots = sorted(set(knowledge_roots))

    def generate(folder: Path) -> Path:
        from orchestrator.Core.module_edit import template_for
        generator = _lazy("ModuleGenerator")(folder)
        if others:
            generator.other_roots = list(others)
        if Path(folder) != Path(targets_dir):   # the edit step's scratch folder renders the targets folder's template
            generator.template_dir = template_for(targets_dir)
        def said(made_path):   # the values private to this computer went to the person's file, not into the module
            from orchestrator.Core import modules_env, private_values
            text = private_values.describe(getattr(generator, "last_moved", None) or [], Path(made_path).name,
                                           f"{modules_env.FOLDER}/{Path(made_path).name}{modules_env.FILE_SUFFIX}")
            if text:
                console.print(f"[yellow]{escape(text)}[/yellow]")
            return made_path
        if roots:   # the knowledge base is the framework's: booted only for the attachment
            ctx.require_framework()
            made = generator.generate_module(module_data, ctx.framework_manager, knowledge_roots=roots,
                                             profile=profile)
            said(made)
            from orchestrator.Core.module_generator import KNOWLEDGE_SNAPSHOT
            if not (Path(made) / KNOWLEDGE_SNAPSHOT).is_file():
                console.print("[yellow]The knowledge snapshot was not attached: no stored page comes from these "
                              "addresses, or the knowledge base could not be read.[/yellow]")
            return made
        return said(generator.generate_module(module_data, profile=profile))

    try:
        if edit_files:
            output_path = _create_with_edit_step(targets_dir, name, generate, others)
            if output_path is None:
                console.print("[yellow]The module was not saved; nothing was written to the targets folder.[/yellow]")
                sys.exit(1)
        else:
            output_path = generate(targets_dir)

        console.print(f"\n[bold green]✅ Module successfully created![/bold green]")
        console.print(f"Location: {output_path}")
        console.print("\nNext steps:")
        console.print(f"1. Check {output_path}/target.yml: its boards (with --probe, the probe's board) and formats")
        # The build is the four stage modules, which the framework's stage runner (orchestrator/runtime_layer/runner.sh)
        # runs in order; a modules/build.sh of a target is not used.
        console.print(f"2. Customize {output_path}/modules/convert_module.sh and target_module.sh (the convert and "
                      f"target stages of the build, which the framework's stage runner runs after source and config; "
                      f"the Dockerfile installs the tools they use): llm-cli module edit {Path(output_path).name} "
                      f"opens them with a diff and the checks. Its formats are the template variables in "
                      f"target.yml (template_variables): change them there, never the block the generator wrote from them")
        console.print(f"3. To share it: llm-cli zoo export target {Path(output_path).name} --author NAME")

    except Exception as e:
        console.print(f"[bold red]Error creating module: {escape(str(e))}[/bold red]")
        sys.exit(1)


def _show_module_diff(session) -> None:
    """The diff of every changed file; hidden and control characters shown escaped (an AI may have written it)."""
    from orchestrator.tools.confirmation import visible
    diff = session.diff()
    if not diff:
        console.print("No file changed.")
        return
    click.echo("\n".join(visible(line) for line in diff.rstrip("\n").split("\n")))


def _open_in_editor(session, files) -> None:
    """Each file in $EDITOR (click.edit); a file closed without saving keeps its text."""
    for rel in files:
        text = click.edit(session.text(rel), extension="." + (Path(rel).name.rsplit(".", 1)[-1]
                                                             if "." in Path(rel).name else "txt"),
                          require_save=True)
        if text is not None:
            session.set_text(rel, text)


def _open_variables(session) -> None:
    """The module's template variables first (the formats of target.yml's template_variables, as YAML) in $EDITOR, for
    a module that records them: a changed value makes the files that hold them anew (their diff is shown with the
    others); a value that fails its checks is said, and the variables open again on request."""
    text = session.variables()
    if text is None:
        return
    console.print("Its template variables (the output formats) open first; the files follow.")
    while True:
        new = click.edit(text, extension=".yml", require_save=True)
        if new is None or new == text:
            return
        try:
            changed = session.set_variables(new)
        except ValueError as e:
            console.print(f"[red]{escape(_printable(e))}[/red]")
            if not click.confirm("Open the variables again?", default=True):
                return
            text = new
            continue
        console.print("The variables change: " + (", ".join(changed) or "nothing"))
        return


def _apply_variables_file(session, path: str) -> None:
    """`--variables FILE`: changed template variables applied to the step (ValueError with the reasons)."""
    changed = session.set_variables(Path(path).read_text(encoding="utf-8"))
    console.print("The variables change: " + (", ".join(changed) or "nothing"))


def _review_module_edit(session, files, question: str) -> bool:
    """The edit step's end in the terminal: the diff, the checks (refused with the reasons while one fails; with
    files to edit, they open again on request), then the person's yes. True: the person said yes."""
    while True:
        _show_module_diff(session)
        problems = session.problems()
        if not problems:
            console.print("[green]Every check passed.[/green]")
            break
        console.print("[red]A check failed, so the module cannot be saved like this:[/red]")
        for problem in problems:
            console.print(f"  - {escape(problem)}")
        if not files or not click.confirm("Open the files again?", default=True):
            return False
        _open_in_editor(session, files)
    return click.confirm(question, default=False)


def _create_with_edit_step(targets_dir: Path, name: str, generate, others=()) -> Optional[Path]:
    """`module create --edit`: the module made in a scratch folder, its files opened in $EDITOR, the diff and the
    checks, then saved into the targets folder on the person's yes (None: not saved). others: the other targets
    folders whose names the module must not capture."""
    from orchestrator.Core.module_edit import ModuleEdit, commit_staged, discard_staged, name_taken, stage_folder
    from orchestrator.Core.module_edit import template_for
    taken = name_taken([targets_dir, *others], name)
    if taken:
        raise ValueError(f"A target named '{taken}' already exists, and '{name}' would read the same (names are "
                         "compared ignoring case and separators); choose another module name.")
    scratch = stage_folder()
    try:
        session = ModuleEdit(Path(generate(scratch)), template_for(targets_dir))
        console.print("The module is made, not saved yet. Its files open in your editor one after the other: "
                      + ", ".join(session.files) + " (never the framework's stage runner).")
        _open_variables(session)
        _open_in_editor(session, session.files)
        if not _review_module_edit(session, session.files, "Save the module into the targets folder?"):
            return None
        session.save()   # the checks once more, then the edits are written
        return commit_staged(session.folder, targets_dir, others)
    finally:
        discard_staged(scratch)


def _module_folder(roots: List[Path], target: str) -> Path:
    """The folder of a target of the targets folders (_target_folders) by its id or folder name (any case, as builds
    resolve it); exits when there is none."""
    from orchestrator.Core.target_manager import read_target_roots, resolve_target_name
    folders = {tid: folder for tid, (folder, _data) in read_target_roots(roots).items()}
    tid = resolve_target_name(target, folders)
    if tid is None:
        console.print(f"[red]No target '{escape(str(target))}' in {escape(', '.join(str(r) for r in roots))} "
                      "(llm-cli targets list shows the targets).[/red]")
        sys.exit(1)
    return folders[tid]


def _probe_store(ctx: FrameworkContext):
    """The probe store of the settings (the one `llm-cli scan --import` and the module wizard write)."""
    from orchestrator.runtime.probe_service import HardwareProbes
    from orchestrator.runtime.profile import ProfileStore, default_state_dir
    config, _ = _settings(ctx)
    return HardwareProbes(store=ProfileStore(Path(getattr(config, "user_state_dir", None) or default_state_dir())))


def _ai_override(ctx: FrameworkContext, provider: Optional[str], model: Optional[str]):
    """Ditto with provider/model chosen for this command only. The values are set in this short-lived process with
    the source "cli", which save_user_config never writes, so the saved AI settings stay unchanged also when a tool
    saves the settings during the command (the GUI uses Core/ai_override.ditto_with instead, and DittoManager.for_run
    goes through it too)."""
    from orchestrator.Core.ai_override import CLI_SOURCE, override_values, provider_problem
    fm = ctx.manager
    ditto = fm.get_component("ditto_manager")
    if ditto is None:
        console.print("[red]The AI assistant (Ditto) is not available.[/red]")
        sys.exit(1)
    problem = provider_problem(ditto.client.catalog, provider) if provider else None
    if problem:
        console.print(f"[red]{escape(problem)}[/red]")
        sys.exit(2)
    for key, value in override_values(provider, model, ditto=ditto).items():
        fm.config.set(key, value, source_type=CLI_SOURCE)
    return ditto


def _run_ditto(ctx: FrameworkContext, provider: Optional[str], model: Optional[str]):
    """Ditto with provider/model chosen for this run only, through DittoManager.for_run (the module wizard's "for this
    analysis only" takes the same path): the settings themselves are not changed."""
    from orchestrator.Core.ditto_manager import DittoError
    ditto = ctx.manager.get_component("ditto_manager")
    if ditto is None:
        console.print("[red]The AI assistant (Ditto) is not available.[/red]")
        sys.exit(1)
    try:
        return ditto.for_run(provider, model)
    except DittoError as e:  # an unknown or removed provider
        console.print(f"[red]{escape(str(e))}[/red]")
        sys.exit(2)


PAGED_QUESTION_LINES = 30  # a longer question (up to 16,000 characters) is shown through the pager first


def _printable(text: Any) -> str:
    """Model output (an answer, an error that quotes a provider or a tool, a tool line) for the terminal: line breaks
    and tabs stay; control characters (C0 including carriage return, DEL, C1), format characters (bidi controls and
    isolates, zero-width characters) are removed, so text a build log or a web page steered cannot rewrite the screen,
    the window title or the clipboard, nor reorder what the person reads. The zero-width joiner stays, as in
    utils/untrusted (the one rule for it: needed inside emoji sequences, harmless on its own). Line and paragraph
    separators become line breaks. (A value the person confirms is shown escaped instead: tools.confirmation.visible.)"""
    import unicodedata
    from orchestrator.utils.untrusted import _KEEP_FORMAT
    out = []
    for ch in str(text):
        category = unicodedata.category(ch)
        if ch in "\n\t":
            out.append(ch)
        elif category in ("Zl", "Zp"):
            out.append("\n")
        elif category not in ("Cc", "Cf") or ch in _KEEP_FORMAT:
            out.append(ch)
    return "".join(out)


@asks_through("framework-cli")  # recorded in the audit log
def _ditto_confirm(spec, inp) -> bool:
    """Asks before a tool call of Ditto that needs confirmation (_confirm_tool_call)."""
    return _confirm_tool_call(spec, inp, "Ditto")


def _expert_confirm(spec, inp) -> bool:
    """Asks before a web search of the archive's expert that needs confirmation (_confirm_tool_call)."""
    return _confirm_tool_call(spec, inp, "The archive's expert")


def _confirm_tool_call(spec, inp, actor: str) -> bool:
    """Asks before a tool call that needs confirmation; without a terminal the answer is no. A long question (a
    module definition) is shown whole, through the pager when it does not fit the screen. Ctrl+C or the end of input at
    a prompt is a no as well (the registry records it like any other), never a failed tool call. `actor` names who
    calls (Ditto, the archive's expert)."""
    from orchestrator.llm.filter_report import current_call
    from orchestrator.tools.confirmation import MAX_ELICITATION, MAX_FRAMEWORK, CallTooLong, describe_call
    from orchestrator.tools.registry import current_question
    try:
        text = current_question() or describe_call(spec, inp.model_dump(mode="json"), actor=actor,
                                                   limit=MAX_FRAMEWORK)
    except CallTooLong as e:
        click.echo(str(e), err=True)
        return False
    if not _interactive():
        # Nobody may sit here and another program (an AI app running this command) may read it: the call and its
        # arguments only, never the facts the framework's question shows the person alone (full paths, logins).
        try:
            click.echo(describe_call(spec, inp.model_dump(mode="json"), actor=actor, limit=MAX_FRAMEWORK), err=True)
        except CallTooLong as e:
            click.echo(str(e), err=True)
        click.echo("No terminal to confirm in: denied. Allow the tool with 'llm-cli tools permissions'.", err=True)
        return False
    long = len(text) > MAX_ELICITATION or len(text.splitlines()) > PAGED_QUESTION_LINES
    if long and sys.stdout.isatty():
        click.echo_via_pager(text + "\n")
    else:
        click.echo(text, err=True)
    for line in current_call().lines(text):   # what the prompt filter did to the arguments; never a value
        click.secho(line, err=True, dim=True)
    try:
        return _ditto_answer()
    except click.Abort:   # Ctrl+C or the end of input at one of the prompts
        click.echo("\nDenied.", err=True)
        return False


def _ditto_answer():
    """The person's answer at the terminal to the question _ditto_confirm showed: yes, no, or a standing approval
    (GrantChoice) when the tool offers one. click.Abort when the prompt is cancelled."""
    from orchestrator.tools.registry import current_grant_offer, current_registry
    offer = current_grant_offer()
    if offer is None:
        return click.confirm("Allow this?", default=False, err=True)
    answer = click.prompt("Allow this? y = once, a = and do not ask again, n = no",
                          type=click.Choice(["y", "a", "n"]), default="n", err=True)
    if answer != "a":
        return answer == "y"
    from orchestrator.tools.grants import DURATION_LABELS, GrantChoice, gui_running
    registry = current_registry()
    if registry is not None and gui_running(registry.policy_store.path.parent):
        click.echo("A GUI session is running: use its approval window for 'do not ask again'.", err=True)
        return click.confirm("Allow this once?", default=False, err=True)
    width = offer.default_width()
    if len(offer.scopes) > 1:
        width = click.prompt("For " + " or ".join(f"{w} ({offer.summaries[w]})" for w in offer.scopes),
                             type=click.Choice(list(offer.scopes)), default=width, err=True)
    duration = click.prompt("For how long: " + "; ".join(f"{d} = {DURATION_LABELS[d]}" for d in offer.durations),
                            type=click.Choice(offer.durations), default=offer.default_duration(), err=True)
    click.echo(offer.warning, err=True)
    if not click.confirm("Allow this and do not ask again within this scope?", default=False, err=True):
        return click.confirm("Allow this once?", default=False, err=True)
    return GrantChoice(width, duration)



@module.command('generate-ai')
@click.argument('probe_file', type=click.Path(exists=True))
@click.option('--provider', help='AI provider for this run (e.g. anthropic, openai, ollama); default: AI settings')
@click.option('--model', help='Model for this run; default: AI settings')
@click.option('--formats-out', 'formats_out', type=click.Path(dir_okay=False), default=None,
              help="Write Ditto's proposal of the output formats' values (when the probe names an accelerator) to "
                   "this YAML file, for review and 'llm-cli module create --formats FILE --ask-values'")
@pass_context
def generate_ai(ctx: FrameworkContext, probe_file, provider: Optional[str], model: Optional[str],
                formats_out: Optional[str] = None):
    """
    🤖 AI-Powered: Generate module from hardware probe (target_hardware_config.txt).

    Ditto uses the provider's stored sign-in (llm-cli ditto login <provider>).
    """
    from orchestrator.Core.ditto_manager import DittoError, proposal_facts
    _ditto_notice_once()   # Ditto at work outside the ditto group: the notice comes first here too
    ctx.require_framework()
    ditto = _run_ditto(ctx, provider, model)
    try:
        info = ditto.describe("json")
    except DittoError as e:
        console.print(f"[red]{escape(_printable(e))}[/red]")
        sys.exit(1)
    console.print(Panel(f"[bold cyan]🤖 Ditto AI Hardware Agent[/bold cyan]\nAnalyzing: {escape(str(probe_file))}\n"
                        f"Provider: {escape(info['label'])} / {escape(info['model'])}", title="AI Setup"))
    try:
        with console.status("🤖 Analyzing the hardware probe...", spinner="dots"):
            definition = ditto.generate_module(Path(probe_file))
    except (DittoError, OSError) as e:   # OSError: the probe cannot be read (a folder, no permission)
        console.print(f"[bold red]AI generation failed:[/bold red] {escape(_printable(e))}")
        sys.exit(1)

    # The base image is pinned to the digest its tag points at now, before the question (DESIGN round 3): the
    # module is written with exactly the digest shown (the module wizard's AI import pins it the same way).
    from orchestrator.Core.ditto_manager import pin_base_image
    from orchestrator.utils.image_registry import ImageLookupError
    try:
        from orchestrator.utils.locality import offline_mode
        config = ctx.manager.config
        definition = pin_base_image(definition, offline=offline_mode(config), config=config)
    except ImageLookupError as e:   # the base image is the AI's value, and the message may quote it
        console.print(f"[red]The base image {escape(_printable(definition.base_os))} cannot be pinned: "
                      f"{escape(_printable(e))}[/red]")
        console.print(escape(e.next))
        sys.exit(1)
    # The definition is shown in full before anything is written; the module generator checks it again. Hidden and
    # control characters of the AI's values are shown escaped (tools.confirmation.visible), never sent as they are.
    from orchestrator.tools.confirmation import visible
    console.print("\n[bold green]AI analysis finished. Review the proposal:[/bold green]")
    proposal = json.dumps(definition.model_dump(exclude={"cannot"}), indent=2, ensure_ascii=False)
    click.echo("\n".join(visible(line) for line in proposal.split("\n")))
    click.echo("\n".join(visible(line) for line in proposal_facts(definition).split("\n")))
    formats = _proposed_formats(ditto, Path(probe_file), formats_out)
    from rich.prompt import Confirm
    if not Confirm.ask("Generate module with these settings?"):
        return
    if formats:
        save_data = definition.model_dump()
        save_data["formats"] = formats
    else:
        save_data = None
    console.print("[dim]cpu_flags and cmake_flags go into the config stage, which uses them for the board package's "
                  "cross build; the plan from the board's probe comes after them and wins where it decides.[/dim]")
    targets_dir, roots_read = _target_folders(ctx)
    module_name = definition.module_name.replace(" ", "_")
    profile = _target_profile(probe_file, strict=False)
    try:
        path = ditto.save_module(save_data or definition, targets_dir, module_name=module_name, profile=profile,
                                 other_roots=[r for r in roots_read if r != targets_dir])
    except (ValueError, OSError) as e:   # OSError: the targets folder cannot be written
        console.print(f"[bold red]The proposal was rejected:[/bold red] {escape(_printable(e))}")
        sys.exit(1)
    from orchestrator.Core.module_generator import generator_input
    from orchestrator.Core.module_generator import record_module_saved
    record_module_saved(ctx.framework_manager, "cli", generator_input(save_data or definition.model_dump(), module_name),
                        path, "framework-cli")
    console.print(f"[bold green]✅ Module '{escape(module_name)}' created in {escape(str(path))}[/bold green]")


def _take_over_fork(ctx: FrameworkContext, session, key: str, value: str) -> None:
    """`module edit --fork`: a fork's changes as a patch of the step (Core/fork_port.py); exits with the reason."""
    from orchestrator.Core.fork_port import PortError, choose, port
    from orchestrator.Core.github_upstream import UpstreamError
    from orchestrator.rag.errors import KnowledgeBaseError
    ctx.require_framework()
    try:
        variant = choose(_archive(ctx), key, value)
        console.print(f"Bringing the changes of {escape(variant.differences.repository)} to llmcf's version of "
                      "llama.cpp ...")
        done = port(ctx.manager, variant)
        rel = session.add_port(done)
    except (PortError, UpstreamError, KnowledgeBaseError) as e:
        console.print(f"[red]{escape(_printable(e))}[/red]")
        sys.exit(1)
    console.print(f"{escape(rel)}: the changes of {escape(done.fork)} for llama.cpp {escape(done.version)}, "
                  f"{len(done.files)} file(s).")
    for path, why in done.solved:
        console.print(f"[yellow]Ditto wrote the lines in {escape(_printable(path))}; check them: "
                      f"{escape(_printable(why))}[/yellow]")
    if done.left_out:
        console.print(f"Left out, because no build uses them: {escape(_printable(', '.join(done.left_out)))}")


@module.command('edit')
@click.argument('target')
@click.option('--file', 'files', multiple=True, metavar='FILE',
              help="Open only this file of the step in $EDITOR (e.g. modules/config_module.sh, target.yml, "
                   "Dockerfile); repeatable. Default: every file of the step, unless --apply is given")
@click.option('--apply', 'patch_file', type=click.Path(exists=True, dir_okay=False), default=None,
              help="Apply a unified diff (an AI's proposal, or one written by hand) to the files first; it is shown "
                   "and checked like any edit, and saved only on your yes")
@click.option('--patch', 'add_patches', multiple=True, type=click.Path(exists=True, dir_okay=False), metavar='FILE',
              help="Add a patch of llama.cpp to the module (repeatable; one of the same name is replaced): the board's "
                   "llama-cli and llama-server are built with it")
@click.option('--remove-patch', 'remove_patches', multiple=True, metavar='NAME',
              help="Take a patch of llama.cpp out of the module (repeatable)")
@click.option('--fork', 'fork_key', default=None, metavar='KEY',
              help="Take over the fork of llama.cpp a variant of this key in Ditto's archive comes from: its changes "
                   "are brought to llmcf's version of llama.cpp and added as a patch (Ditto writes the lines both "
                   "changed), shown as a diff and saved only on your yes")
@click.option('--fork-value', 'fork_value', default='', metavar='VALUE',
              help="With --fork: which variant, by its value, when several of the key come from a fork")
@click.option('--variables', 'variables_file', type=click.Path(exists=True, dir_okay=False), default=None,
              help="Change the module's template variables (its output formats, as YAML or JSON) first: the files "
                   "that hold them are made anew from the template, shown as their diff and checked like any edit")
@click.option('--set', 'set_values', multiple=True, metavar='FORMAT.PATH=VALUE',
              help="Change one value of the module's output formats (repeatable); the files that hold them are made "
                   "anew from the template and shown as their diff")
@click.option('--ask-values', 'ask_values', is_flag=True,
              help="Ask for each value of the module's output formats at the terminal (the current value as the "
                   "default) instead of opening them as YAML")
@pass_context
def module_edit(ctx: FrameworkContext, target: str, files: tuple, patch_file: Optional[str],
                variables_file: Optional[str], set_values: tuple = (), ask_values: bool = False,
                add_patches: tuple = (), remove_patches: tuple = (), fork_key: Optional[str] = None,
                fork_value: str = ""):
    """Edit the files of a target module: the "edit all files" step of the module wizard

    A module made from the general template shows its template variables first (its output formats, as YAML in
    $EDITOR): a changed value makes the files that hold them anew from the template. Then the stage modules, the slot
    modules, target.yml, the Dockerfile and the module's patches of llama.cpp (never the framework's stage runner) open
    in $EDITOR; the diff against the saved files is shown, the checks run again (validate_target_folder), and the files
    are written only when every check passes and you say yes.
    """
    from orchestrator.Core.module_edit import EditRefused, ModuleEdit
    from orchestrator.Core.source_patches import patch_name
    folder = _module_folder(_target_folders(ctx)[1], target)
    try:
        session = ModuleEdit(folder)
    except (OSError, ValueError) as e:
        console.print(f"[red]The files of {escape(folder.name)} cannot be opened: {escape(str(e))}[/red]")
        sys.exit(1)
    try:
        chosen = [session._known(f) for f in files]
        for name in remove_patches:
            session.remove_patch(name)
        for path in add_patches:
            session.add_patch(patch_name(Path(path)), Path(path).read_text(encoding="utf-8"))
        if fork_key:
            _take_over_fork(ctx, session, fork_key, fork_value)
        if variables_file:
            _apply_variables_file(session, variables_file)
        if set_values or ask_values:
            if ask_values and not _interactive():
                console.print("[red]--ask-values asks at a terminal; without one use --set FORMAT.PATH=VALUE.[/red]")
                sys.exit(2)
            _apply_value_changes(session, set_values, ask_values)
        if patch_file:
            changed = session.apply_diff(Path(patch_file).read_text(encoding="utf-8"))
            console.print("The diff changes: " + (", ".join(changed) or "nothing"))
    except (OSError, UnicodeDecodeError, ValueError) as e:
        console.print(f"[red]{escape(_printable(e))}[/red]")
        sys.exit(1)
    by_values = bool(set_values or ask_values or add_patches or remove_patches or fork_key)
    to_edit = chosen or ([] if (patch_file or variables_file or by_values) else session.files)
    console.print(f"The files of {escape(folder.name)}: {', '.join(session.files)} (never the framework's stage "
                  "runner).")
    if not (chosen or patch_file or variables_file or by_values):
        _open_variables(session)
    _open_in_editor(session, to_edit)
    if not session.changed():
        console.print("No file changed; nothing was written.")
        return
    if not _review_module_edit(session, to_edit, f"Save these changes to {folder.name}?"):
        console.print("[yellow]Not saved; the files are as they were.[/yellow]")
        sys.exit(1)
    try:
        written = session.save()
    except EditRefused as e:
        console.print(f"[red]{escape(str(e))}[/red]")
        sys.exit(1)
    console.print(f"[green]Saved: {escape(', '.join(written))}[/green]")


@module.command('repair')
@click.argument('target')
@click.option('--propose', is_flag=True, default=False,
              help="Ask the self-healing analysis for a repair first: the pattern library, then Ditto (the failed "
                   "build's log cleaned and scrubbed, the module's files as untrusted text); its diff is applied to "
                   "the files and shown, and saved only on your yes")
@click.option('--apply', 'patch_file', type=click.Path(exists=True, dir_okay=False), default=None,
              help="Apply a unified diff (an AI's proposal, or one written by hand) to the files first")
@click.option('--variables', 'variables_file', type=click.Path(exists=True, dir_okay=False), default=None,
              help="Repair by changed template variables (the module's output formats, as YAML or JSON): the files "
                   "that hold them are made anew from the template and shown as their diff")
@click.option('--file', 'files', multiple=True, metavar='FILE',
              help="Open this file of the step in $EDITOR (repeatable); without --propose, --apply or a waiting "
                   "proposal every file opens")
@click.option('--retry', is_flag=True, default=False,
              help="After the repair is saved, start the failed build again with its settings (asked first)")
@click.pass_context
def module_repair(click_ctx: click.Context, target: str, propose: bool, patch_file: Optional[str], files: tuple,
                  retry: bool, variables_file: Optional[str] = None):
    """Repair a generated module after a failed build, by hand or from its error log

    Shows the module's build test (tested, untested, needs rework), the failed build with its error and the end of
    its log, and a repair proposal that waits for you (from Ditto, the pattern library or an AI app). The repair runs
    through the edit step: the proposal or your diff is applied, the files open in $EDITOR, the diff is shown and the
    checks run again; the files are written only on your yes. The module stays untested until a build passes; with
    --retry the failed build starts again.
    """
    from orchestrator.Core import module_test
    from orchestrator.Core.module_edit import EditRefused, ModuleEdit
    ctx = click_ctx.ensure_object(FrameworkContext)  # as pass_context (ensure=True)
    folder = _module_folder(_target_folders(ctx)[1], target)
    test = module_test.state_of(folder)
    if test is None:
        console.print(f"[yellow]{escape(folder.name)} is a target the framework ships; only a generated module is "
                      "marked tested or repaired here.[/yellow]")
        sys.exit(1)
    console.print(f"{escape(folder.name)}: {escape(test.line)}")
    for line in module_test.repair_view(folder).split("\n")[1:]:
        console.print(escape(_printable(line)))
    if propose:
        if test.state != "needs_rework":
            console.print("[yellow]No failed build to propose a repair from.[/yellow]")
            sys.exit(1)
        ctx.require_framework()
        console.print("Asking the self-healing analysis (the pattern library, then Ditto) ...")
        try:
            proposal = module_test.propose_repair(ctx.manager, folder)
        except module_test.RepairError as e:
            console.print(f"[red]{escape(_printable(e))}[/red]")
            sys.exit(1)
        console.print(f"Proposal ({escape(str(proposal.get('by')))}): {escape(_printable(proposal.get('summary')))}")
        if proposal.get("root_cause"):
            console.print(f"Cause: {escape(_printable(proposal['root_cause']))}")
        if proposal.get("step"):
            console.print(f"Step for you (nothing is run): {escape(_printable(proposal['step']))}")
    waiting = module_test.waiting_proposal(folder)
    try:
        session = ModuleEdit(folder)
    except (OSError, ValueError) as e:
        console.print(f"[red]The files of {escape(folder.name)} cannot be opened: {escape(str(e))}[/red]")
        sys.exit(1)
    how, by, summary = "by hand", "person", ""
    try:
        chosen = [session._known(f) for f in files]
        if waiting and waiting.get("diff") and not patch_file:
            changed = session.apply_diff(waiting["diff"])
            how, by, summary = "proposal", str(waiting.get("by") or "ai"), str(waiting.get("summary") or "")
            console.print(f"The proposal of {escape(by)} changes: " + (", ".join(changed) or "nothing")
                          + " (shown below; nothing is saved without your yes).")
        if variables_file:
            _apply_variables_file(session, variables_file)
        if patch_file:
            changed = session.apply_diff(Path(patch_file).read_text(encoding="utf-8"))
            console.print("The diff changes: " + (", ".join(changed) or "nothing"))
    except (OSError, UnicodeDecodeError, ValueError) as e:
        console.print(f"[red]{escape(_printable(e))}[/red]")
        sys.exit(1)
    to_edit = chosen or ([] if (patch_file or variables_file or session.changed()) else session.files)
    if to_edit and not chosen:   # every file opens: the variables first
        _open_variables(session)
    _open_in_editor(session, to_edit)
    if not session.changed():
        console.print("No file changed; nothing was written.")
        return
    if not _review_module_edit(session, to_edit, f"Save this repair to {folder.name}?"):
        console.print("[yellow]Not saved; the files are as they were.[/yellow]")
        sys.exit(1)
    session.repair = {"how": how, "by": by, "summary": summary}
    try:
        written = session.save()
    except EditRefused as e:
        console.print(f"[red]{escape(str(e))}[/red]")
        sys.exit(1)
    console.print(f"[green]Saved: {escape(', '.join(written))}. {escape(folder.name)} stays untested until a build "
                  "passes.[/green]")
    settings = module_test.retry_settings(folder)
    if not settings.get("model"):
        return
    command = module_test.retry_command(folder.name, settings)
    if not retry:
        console.print(f"Build it again: {escape(command)}")
        return
    if not click.confirm(f"Start the failed build again ({command})?", default=True):
        return
    click_ctx.invoke(start_build, model=settings.get("model"), target=folder.name, format=settings.get("format"),
                     board=settings.get("board"), quantization=settings.get("quantization"))


def _formats_text(formats: List[Dict[str, Any]]) -> str:
    return yaml.safe_dump(formats, sort_keys=False, allow_unicode=True) if formats else ""


def _values_from(text: str, set_values: Sequence[str], ask: bool,
                 notes: Optional[Dict[str, Dict[str, Any]]] = None) -> List[Dict[str, Any]]:
    """The output formats from YAML or JSON text (--formats), then --set, then the terminal's questions."""
    from orchestrator.Core.module_generator import parse_formats
    from orchestrator.Core.template_values import apply_sets
    from orchestrator.schemas.target_template import resolve_formats
    formats = resolve_formats(parse_formats(text)) if text and text.strip() else []
    formats = apply_sets(formats, set_values)
    if ask:
        formats = _ask_values(formats, notes or {})
    return formats


def _ask_values(formats: List[Dict[str, Any]], notes: Dict[str, Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Asks for each value of each output format at the terminal (Core/template_values.py: the template's fields with
    their explanation; the current value, or Ditto's proposal, as the default; '-' clears a value), checks the format
    and asks again for a value that fails; a new format on request."""
    from orchestrator.Core.template_values import (field_problems, format_fields, get_value, missing_required,
                                                   parse_text, set_value, value_text)
    fields = format_fields()
    formats = [dict(f) for f in formats]
    if not formats and click.confirm("Does the module build a format of its own (other than GGUF)?", default=False):
        formats.append({"id": click.prompt("The format's id (e.g. hef)").strip().lower()})

    def ask_one(values: Dict[str, Any], spec, path: str, label: str) -> None:
        note = (notes.get(str(values.get("id"))) or {}).get(path)
        if spec.help:
            click.echo(f"  {spec.help}")
        if note is not None:
            click.echo("  " + _printable(f"Ditto: {note.line()}"))
        if spec.choices:
            click.echo(f"  One of: {', '.join(spec.choices)}")
        current = value_text(spec, get_value(values, path))
        while True:
            text = click.prompt(f"{label}{' *' if spec.required else ''}", default=current, show_default=bool(current))
            if text.strip() == "-":
                set_value(values, path, None)
                return
            try:
                set_value(values, path, parse_text(spec, text))
                return
            except ValueError as e:
                click.echo(f"  {e}")

    for values in formats:
        while True:
            click.echo(f"\nFormat {values.get('id')} (enter keeps the value shown, '-' clears it):")
            for spec in fields:
                if spec.path == "id":
                    continue
                if spec.group and not get_value(values, spec.group) and not spec.path.endswith(".toolkit"):
                    continue
                if spec.kind == "records":
                    rows = list(get_value(values, spec.path) or [])
                    count = click.prompt(f"{spec.path}: how many rows ({spec.help})", default=len(rows),
                                         type=click.IntRange(0, 32))
                    rows = (rows + [{} for _ in range(count)])[:count]
                    set_value(values, spec.path, rows or None)
                    for i in range(count):
                        for col in spec.columns:
                            ask_one(values, col, f"{spec.path}.{i}.{col.path}", f"{spec.path}[{i + 1}].{col.path}")
                    continue
                if spec.group and not get_value(values, spec.group) and spec.path.endswith(".toolkit"):
                    if not click.confirm(f"Does the format declare its {spec.group} needs for the check before a "
                                         "build?", default=False):
                        continue
                ask_one(values, spec, spec.path, spec.path)
            problems = {p: ["required"] for p in missing_required(values, fields)} or field_problems(values)
            if not problems:
                break
            click.echo("The format does not pass its checks yet:")
            for path, reasons in problems.items():
                for reason in reasons:
                    click.echo(f"  {path or 'format'}: {_printable(reason)}")
            if not click.confirm("Go through its values again?", default=True):
                break
    return formats


def _apply_value_changes(session, set_values: Sequence[str], ask: bool) -> None:
    """`module edit --set/--ask-values`: the module's template variables changed value by value (ValueError)."""
    text = session.variables()
    if text is None:
        raise ValueError("This module records no template variables (it was made before the general template); "
                         "edit its files instead.")
    record = yaml.safe_load(text)
    formats = record.get("formats") if isinstance(record, dict) else record
    changed_formats = _values_from(_formats_text(formats or []), set_values, ask)
    new_text = yaml.safe_dump({**record, "formats": changed_formats} if isinstance(record, dict) else changed_formats,
                              sort_keys=False, allow_unicode=True)
    changed = session.set_variables(new_text)
    console.print("The variables change: " + (", ".join(changed) or "nothing"))


def _proposed_formats(ditto, probe_file: Path, formats_out: Optional[str]) -> List[Dict[str, Any]]:
    """`module generate-ai`: Ditto's proposal of the output formats' values when the probe names an accelerator,
    shown per value with its source and confidence; written to `formats_out` when given. Returns the formats the
    module is made with: only a complete proposal (no gap, every check passed), else none (GGUF; the draft is for
    review and 'module create --formats FILE --ask-values')."""
    from orchestrator.Core.ditto_manager import DittoError
    from orchestrator.Core.format_proposal import accelerator_named
    from orchestrator.tools.confirmation import visible
    try:
        if not accelerator_named(probe_file.read_text(encoding="utf-8", errors="ignore")):
            return []
        with console.status("Ditto reads the output formats' values from the probe and the documentation...",
                            spinner="dots"):
            from orchestrator.Core.format_proposal import propose
            proposal = propose(ditto, probe_file)
    except (DittoError, OSError) as e:
        console.print(f"[yellow]Ditto could not propose the output formats' values: {escape(_printable(e))}; the "
                      "module builds GGUF unless you add them.[/yellow]")
        return []
    console.print("\n[bold]Ditto's proposal of the output formats (each value with its source and confidence; "
                  "check them):[/bold]")
    click.echo("\n".join(visible(line) for line in proposal.lines()))
    if formats_out and proposal.drafts:
        Path(formats_out).write_text(proposal.formats_yaml(), encoding="utf-8")
        console.print(f"The proposed formats are in {escape(formats_out)}.")
    if not proposal.complete:
        console.print("[yellow]The proposal has gaps or failing checks, so the module is made without it (GGUF); "
                      "fill it with 'llm-cli module create --formats FILE --ask-values' or in the module "
                      "wizard.[/yellow]")
        return []
    console.print("The module is made with these formats when you say yes.")
    return proposal.formats()


@module.command('fields')
@click.option('--json', 'as_json', is_flag=True, help='Machine-readable output')
def module_fields(as_json: bool):
    """The variables of an output format of the general template: each path with its kind, choices, whether it is
    required and its explanation (the fields of the wizard's form, of --ask-values and of --set)"""
    from orchestrator.Core.template_values import catalogue_text, format_fields
    if as_json:
        click.echo(json.dumps({"fields": [f.as_dict() for f in format_fields()]}, indent=2, ensure_ascii=False))
        return
    click.echo(catalogue_text())


@module.command('deps')
@click.argument('target')
@click.option('--in-image', 'image', default=None, metavar='IMAGE',
              help="Run each check inside this build image (docker run --rm --network none) instead of on this "
                   "computer: what the image has is what the build sees")
@pass_context
def module_deps(ctx: FrameworkContext, target: str, image: Optional[str]):
    """What a module's SDK and toolchain need, and whether it is there: each entry present, missing or waiting for your
    own yes (a vendor file under its licence); a driver of the board is listed and left to the pre-flight check.
    Nothing is installed here: a system or pip package is a pinned step of the module's build image"""
    from orchestrator.Core import target_dependencies as deps
    folder = _module_folder(_target_folders(ctx)[1], target)
    try:
        entries = deps.load(folder)
    except ValueError as e:
        console.print(f"[red]{escape(str(e))}[/red]")
        sys.exit(2)
    if not entries:
        click.echo(f"{target} lists no dependencies.")
        return
    rows = deps.statuses(entries, deps.ImageRunner(image) if image else deps.HostRunner(),
                         have_vendor_file=deps.vendor_checker(_vendor_state(ctx), folder))
    for line in deps.table(rows):
        click.echo(_printable(line))
    sys.exit(1 if any(r.state in ("missing", "waiting") for r in rows) else 0)


@module.group('local')
def module_local():
    """The values a module keeps private to this computer (a path on a network drive, an internal domain, a key
    file, a password): the module holds ${LOCAL_NAME}, your file modules_env/<target>.env holds the value, and a
    build hands it to the stages. The framework's AI tools see the names only."""


def _local_state() -> Path:
    from orchestrator.Core.config_manager import ConfigManager
    return ConfigManager.user_state_path()


def _local_values_or_exit(target: str) -> Dict[str, str]:
    from orchestrator.Core import modules_env
    try:
        return modules_env.read(_local_state(), target)
    except modules_env.LocalValuesError as e:
        console.print(f"[red]{escape(str(e))}[/red]")
        sys.exit(2)


@module_local.command('list')
@click.argument('target')
@click.option('--reveal', is_flag=True, help='Show the values too (they are private to this computer: only you see '
              'this terminal)')
def module_local_list(target: str, reveal: bool):
    """The private values of a target by name; the values stay hidden unless --reveal"""
    values = _local_values_or_exit(target)
    if not values:
        click.echo(f"{target} has no private values.")
        return
    for name in sorted(values):
        click.echo(f"{name} = {values[name] if reveal else '(hidden)'}")


@module_local.command('set')
@click.argument('target')
@click.argument('name')
@click.option('--stdin', 'from_stdin', is_flag=True, help='Read the value from one line of standard input (it is '
              'never an argument: the shell would keep it in its history)')
def module_local_set(target: str, name: str, from_stdin: bool):
    """Set or change one private value of a target (NAME is LOCAL_ and capital letters, digits or _); the value is
    asked hidden, or read from one line of standard input"""
    from orchestrator.Core import modules_env
    value = sys.stdin.readline().rstrip("\r\n") if from_stdin else click.prompt("Value", hide_input=True, err=True)
    try:
        modules_env.set_value(_local_state(), target, name, value)
    except modules_env.LocalValuesError as e:
        console.print(f"[red]{escape(str(e))}[/red]")
        sys.exit(2)
    click.echo(f"{name} of {target} is set.")


@module_local.command('remove')
@click.argument('target')
@click.argument('name', required=False)
@click.option('--yes', is_flag=True, help='Without a NAME: remove all values of the target without asking')
def module_local_remove(target: str, name: Optional[str], yes: bool):
    """Remove one private value of a target, or, without NAME, all of them (asked first, No is the default). A module
    that still holds ${LOCAL_NAME} of a removed value stops at it in its next build (unbound variable)."""
    from orchestrator.Core import modules_env
    state = _local_state()
    values = _local_values_or_exit(target)
    try:
        if name:
            if not modules_env.remove_value(state, target, name):
                console.print(f"[red]{escape(target)} has no value named {escape(name)}.[/red]")
                sys.exit(1)
            click.echo(f"{name} of {target} is removed.")
            return
        if not values:
            click.echo(f"{target} has no private values.")
            return
        if not yes and not (_interactive() and click.confirm(
                f"Remove all {len(values)} private value(s) of {target}?", default=False, err=True)):
            console.print("[yellow]Nothing was removed.[/yellow]")
            sys.exit(1)
        modules_env.remove(state, target)
        click.echo(f"All private values of {target} are removed.")
    except modules_env.LocalValuesError as e:
        console.print(f"[red]{escape(str(e))}[/red]")
        sys.exit(2)


@module.command('delete')
@click.argument('target')
@pass_context
def module_delete(ctx: FrameworkContext, target: str):
    """Delete a module of your own: the exact list first (its folder and the file of its private values, counted, never
    shown), to the trash or for good, "No" by default. Never a target the framework ships or one installed from a pack
    ('zoo uninstall' removes that), and not while a build uses it"""
    from orchestrator.Core.deletion import PlanChanged, size_text
    from orchestrator.Core.module_delete import ModuleDeleteError, delete_module, module_plan
    own, roots = _target_folders(ctx)
    state = _local_state()
    engine = getattr(ctx, "build_engine", None) or getattr(getattr(ctx, "orchestrator", None), "build_engine", None)
    targets_in_use = getattr(engine, "targets_in_use", None)
    busy = targets_in_use() if callable(targets_in_use) else ()
    try:
        plan = module_plan(roots, own, target, state, busy)
    except ModuleDeleteError as e:
        console.print(f"[red]{escape(str(e))}[/red]")
        sys.exit(1)
    accepted = confirm_deletion(plan, title=f"Delete the module {target} ({size_text(plan.total_bytes)})",
                                again=f"llm-cli module delete {target}")
    if accepted is None:
        sys.exit(1)
    trash, audit = _person_trash(ctx, state)
    try:
        result = delete_module(roots, own, target, accepted, state, busy, trash=trash, audit=audit)
    except (ModuleDeleteError, PlanChanged, PermissionError, RuntimeError) as e:
        console.print(f"[red]{escape(str(e))}[/red]")
        sys.exit(1)
    _print_deletion_result(result, accepted)
    manager = getattr(getattr(ctx, "framework_manager", None), "target_manager", None)
    if manager is not None and callable(getattr(manager, "initialize", None)):
        manager.initialize()   # the registry loses the module at once
    sys.exit(1 if result.failed else 0)


@module.command('propose-values')
@click.argument('probe_file', type=click.Path(exists=True, dir_okay=False))
@click.option('--provider', help='AI provider for this run; default: AI settings')
@click.option('--model', help='Model for this run; default: AI settings')
@click.option('--out', 'out_file', type=click.Path(dir_okay=False), default=None,
              help="Write the proposed formats as YAML to this file (for 'module create --formats FILE')")
@click.option('--json', 'as_json', is_flag=True, help='Machine-readable output')
@pass_context
def module_propose_values(ctx: FrameworkContext, probe_file: str, provider: Optional[str], model: Optional[str],
                          out_file: Optional[str], as_json: bool):
    """Ditto's proposal of the output formats' values from a hardware probe and the crawled vendor documentation:
    each value with its reason, source and confidence; what Ditto cannot read stays empty and is named. A draft for
    you to check, never a module."""
    from orchestrator.Core.ditto_manager import DittoError
    from orchestrator.tools.confirmation import visible
    if not as_json:
        _ditto_notice_once()
    ctx.require_framework()
    ditto = _run_ditto(ctx, provider, model)
    try:
        from orchestrator.Core.format_proposal import propose
        proposal = propose(ditto, Path(probe_file))
    except (DittoError, OSError) as e:
        if as_json:
            click.echo(json.dumps({"error": _printable(e)}))
        else:
            console.print(f"[red]{escape(_printable(e))}[/red]")
        sys.exit(1)
    if not as_json and _interactive():
        _decide_pending_values(ctx, proposal)
    if out_file and proposal.drafts:
        Path(out_file).write_text(proposal.formats_yaml(), encoding="utf-8")
    if as_json:
        click.echo(json.dumps(proposal.as_json(), indent=2, ensure_ascii=False))
        return
    click.echo("\n".join(visible(line) for line in proposal.lines()) or "Ditto proposed no format.")
    if out_file and proposal.drafts:
        console.print(f"The proposed formats are in {escape(out_file)}.")


def _decide_pending_values(ctx: FrameworkContext, proposal) -> None:
    """`module propose-values` in a terminal: the question per value that rests on an unconfirmed entry of Ditto's
    archive or whose entry has a variant for this hardware (`variant1` ... takes it), as the module wizard asks it
    (gui/claim_question.py): use it, confirm the entry once its sources are checked and use it, ask the
    expert (`expert`, while one is usable; the question comes back after its verdict), or leave the field empty
    ("skip", the default). Without a terminal the values keep waiting."""
    from orchestrator.Core import archive_expert
    from orchestrator.Core.archive_variants import as_written, lines as variant_lines
    from orchestrator.tools.confirmation import visible
    from orchestrator.schemas.archive import foreign_file
    from orchestrator.store_service.switch_over import person_archive
    archive = person_archive(ctx.framework_manager, "cli")   # the person confirms here: their channel
    expert = archive is not None and archive_expert.check_for(ctx.framework_manager).usable
    choices = ["use", "confirm", "skip"] if archive is not None else ["use", "skip"]
    if expert:
        choices.insert(2, "expert")
    for pending in proposal.pending():
        while True:
            entry = pending.entry
            state = "A confirmed" if entry.status == "confirmed" else "An unconfirmed"
            console.print(f"\n[bold]{state} claim of Ditto's archive[/bold] for {escape(pending.format_id)}."
                          f"{escape(pending.path)}:")
            click.echo(visible(f"  value: {pending.shown_value}"))
            click.echo(f"  {entry.independent_sources} of {pending.needed} independent domains say it"
                       + (f"; other values were found as well ({len(entry.competing)})" if entry.competing else ""))
            click.echo(visible(f"  entry {entry.key}: {entry.text}"))
            if foreign_file(entry):
                click.echo(f"  It rests on another computer's file alone, unchecked here: {foreign_file(entry)}")
            for address in entry.evidence or ["(no source)"]:
                click.echo(visible(f"  - {address}" + (" (unchecked)" if address in entry.unchecked else "")))
            variants = {f"variant{number}": claim for number, claim in enumerate(pending.variants, 1)}
            for name, claim in variants.items():
                click.echo(visible(f"  {name} applies to this hardware: {as_written(claim)}: {claim.text}"))
                if foreign_file(claim):
                    click.echo(f"    It rests on another computer's file alone, unchecked here: {foreign_file(claim)}")
                for line in variant_lines(claim):
                    click.echo(visible(f"    {line}"))
            offered = [c for c in choices if entry.status != "confirmed" or c not in ("confirm", "expert")]
            decision = click.prompt(
                "Use it" + (", confirm it (you checked its sources) and use it" if "confirm" in offered else "")
                + (", ask the expert" if "expert" in offered else "")
                + (", take a variant" if variants else "") + ", or skip it",
                type=click.Choice(offered[:-1] + list(variants) + offered[-1:]), default="skip")
            if decision == "expert":
                accepted = _ask_expert_in_terminal(ctx, entry, None, None)
                if accepted is not None:
                    proposal.accept_expert(pending, *accepted)
                continue   # the question again, with the entry as accepted
            try:
                variant = variants.get(decision)
                proposal.decide(pending, "variant" if variant is not None else decision, archive, variant)
            except Exception as e:  # noqa: BLE001 - the archive could not confirm it: said, asked again
                console.print(f"[red]The entry could not be confirmed: {escape(_printable(e))}[/red]")
                continue
            break


def _ask_expert_in_terminal(ctx: FrameworkContext, entry, max_output: Optional[int],
                            max_searches: Optional[int]):
    """The person asks the archive's expert about `entry` in this terminal (DESIGN, Ditto as the pilot, step 3c-4c):
    the numbers asked where not given (no default: the person decides per call), the plan shown (what leaves this
    computer, the search, the most it can cost), "Send this?" (No by default), the verdict, then whether to accept it
    (no by default). (accepted entry, corrected value or None) on an acceptance, else None."""
    from orchestrator.Core import archive_expert_call as expert_call
    from orchestrator.tools.confirmation import visible
    fm = ctx.framework_manager
    if max_output is None:
        max_output = click.prompt(f"The most output tokens for this call ({expert_call.MIN_OUTPUT_LIMIT} to "
                                  f"{expert_call.MAX_OUTPUT_LIMIT})", type=int)
    try:
        from orchestrator.Core import archive_expert
        check = archive_expert.check_for(fm)
        if max_searches is None and check.usable and expert_call.web_mode(fm, check) != expert_call.WEB_NONE:
            max_searches = click.prompt(f"The most web searches for this call (1 to {expert_call.MAX_SEARCHES})",
                                        type=int)
        plan = expert_call.plan(fm, entry, max_output, max_searches or 0, expert_check=check, actor="cli")
    except Exception as e:  # noqa: BLE001 - no usable expert, a number out of range, offline: said
        console.print(f"[red]The expert cannot be asked: {escape(_printable(e))}[/red]")
        return None
    for line in plan.preview_lines():
        click.echo(visible(line))
    without_balance = False
    if plan.needs_consent:
        without_balance = click.confirm("Ask without a confirmed balance?", default=False)
        if not without_balance:
            console.print("Nothing was sent.")
            return None
    if not click.confirm("Send this to the expert?", default=False):
        console.print("Nothing was sent.")
        return None
    searcher = (expert_call.framework_searcher(fm, _expert_confirm)
                if plan.web == expert_call.WEB_FRAMEWORK else None)
    try:
        result = expert_call.ask(fm, plan, "cli", execute_tool=searcher, without_balance=without_balance)
    except Exception as e:  # noqa: BLE001 - the provider refused or failed: said, nothing changed
        console.print(f"[red]The expert's call failed: {escape(_printable(e))}[/red]")
        return None
    console.print()
    for line in result.lines():
        click.echo(visible(line))
    if result.verdict is None:
        return None
    choices = ["no", "accept"] + (["corrected"] if result.verdict.corrected_value else [])
    answer = click.prompt("Accept the verdict (you confirm the entry and its new sources)"
                          + (", or accept the corrected value" if "corrected" in choices else ""),
                          type=click.Choice(choices), default="no")
    if answer == "no":
        return None
    try:
        accepted = expert_call.accept(fm, entry.id, result, "cli", use_corrected=answer == "corrected")
    except Exception as e:  # noqa: BLE001 - the archive refused it: said, nothing changed
        console.print(f"[red]The verdict could not be accepted: {escape(_printable(e))}[/red]")
        return None
    console.print(f"[green]Accepted: {escape(_printable(accepted.key))}, confirmed by you.[/green]")
    return accepted, (result.verdict.corrected_value if answer == "corrected" else None)


@module.command('propose-dependencies')
@click.argument('probe_file', type=click.Path(exists=True, dir_okay=False))
@click.option('--provider', help='AI provider for this run; default: AI settings')
@click.option('--model', help='Model for this run; default: AI settings')
@click.option('--out', 'out_file', type=click.Path(dir_okay=False), default=None,
              help="Write the proposed entries as YAML to this file (for 'module create --dependencies FILE')")
@click.option('--json', 'as_json', is_flag=True, help='Machine-readable output')
@pass_context
def module_propose_dependencies(ctx: FrameworkContext, probe_file: str, provider: Optional[str], model: Optional[str],
                                out_file: Optional[str], as_json: bool):
    """Ditto's proposal of what the SDK and toolchain need, from a hardware probe and the crawled vendor documentation:
    each entry with its reason, source and confidence. A name, a version or a hash that the cited source does not say
    is not made into an entry; it is named as a gap. A draft for you to check, never a module and never an install."""
    from orchestrator.Core.ditto_manager import DittoError
    from orchestrator.tools.confirmation import visible
    if not as_json:
        _ditto_notice_once()
    ctx.require_framework()
    ditto = _run_ditto(ctx, provider, model)
    try:
        from orchestrator.Core.dependency_proposal import propose
        proposal = propose(ditto, Path(probe_file))
    except (DittoError, OSError) as e:
        if as_json:
            click.echo(json.dumps({"error": _printable(e)}))
        else:
            console.print(f"[red]{escape(_printable(e))}[/red]")
        sys.exit(1)
    if out_file and proposal.entries:
        Path(out_file).write_text(proposal.entries_yaml(), encoding="utf-8")
    if as_json:
        click.echo(json.dumps(proposal.as_json(), indent=2, ensure_ascii=False))
        return
    click.echo("\n".join(visible(line) for line in proposal.lines()) or "Ditto proposed no entry.")
    if out_file and proposal.entries:
        console.print(f"The proposed entries are in {escape(out_file)}.")


# ============================================================================
# VENDOR FILES (the guided fetch: Core/vendor_files.py)
# ============================================================================

@cli.group()
def vendor():
    """Vendor files that may not be passed on: their licence shown, your own yes, kept in your own vendor store"""
    pass


def _vendor_state(ctx: FrameworkContext) -> Path:
    from orchestrator.runtime.profile import default_state_dir
    config, _ = _settings(ctx)
    return Path(getattr(config, "user_state_dir", None) or default_state_dir())


@vendor.command('list')
@click.argument('target')
@click.option('--json', 'as_json', is_flag=True, help='Machine-readable output')
@pass_context
def vendor_list(ctx: FrameworkContext, target: str, as_json: bool):
    """The vendor files a target's formats name: what each is for, whether its licence is accepted and whether it is
    in your vendor store"""
    from orchestrator.Core import vendor_files as vf
    folder = _module_folder(_target_folders(ctx)[1], target)
    rows = vf.status(_vendor_state(ctx), folder)
    if as_json:
        click.echo(json.dumps({"target": vf.target_id(folder), "vendor_files": rows}, indent=2))
        return
    if not rows:
        click.echo(f"{folder.name} names no vendor file.")
        return
    for row in rows:
        click.echo(f"{row['name']} ({row['format']}, for the {row['for']}"
                   + (f" at {row['dest']}" if row['dest'] else "") + f"): licence "
                   + (f"accepted {row['accepted']}" if row['accepted'] else "not accepted")
                   + ("; in your vendor store" if row['in_store'] else "; not in your vendor store"))


@vendor.command('fetch')
@click.argument('target')
@click.argument('name')
@click.option('--file', 'given', type=click.Path(exists=True, dir_okay=False), default=None,
              help="The file you downloaded from the vendor's page (taken in after your yes to the licence)")
@pass_context
def vendor_fetch(ctx: FrameworkContext, target: str, name: str, given: Optional[str]):
    """Fetch a vendor file under its licence: its whole licence text is shown and your own yes at this terminal
    accepts it (there is no option that skips it, and an AI never accepts it); then the file you downloaded is
    checked by its sha256 and kept in your own vendor store, or, for a pinned file the target marks as public, llmcf
    downloads it after another yes."""
    from orchestrator.Core import vendor_files as vf
    if not _interactive():
        console.print("[yellow]Nothing was accepted: a vendor's licence is accepted only by your own answer at a "
                      "terminal (llm-cli vendor fetch TARGET NAME), or in Build > Targets... > Vendor "
                      "Files...[/yellow]")
        sys.exit(2)
    folder = _module_folder(_target_folders(ctx)[1], target)
    state = _vendor_state(ctx)
    from orchestrator.utils.locality import offline_mode
    config, _ = _settings(ctx)
    fetch_text = None if offline_mode(config) else vf.default_fetch_text
    try:
        asked = vf.question(folder, name, fetch_text)
    except vf.VendorProblem as e:
        console.print(f"[red]{escape(str(e))}[/red]")
        if e.next:
            console.print(escape(e.next))
        sys.exit(1)
    click.echo("\n".join(_printable(line) for line in asked.facts()))
    click.echo(f"\n--- The licence (sha256 {asked.text_sha256[:16]}...) ---")
    text = _printable(asked.text)
    if sys.stdout.isatty() and len(text.splitlines()) > PAGED_QUESTION_LINES:
        click.echo_via_pager(text + "\n")
    else:
        click.echo(text)
    click.echo("--- End of the licence ---\n")
    if not click.confirm("Have you read this licence, and do you accept it yourself?", default=False):
        console.print("Not accepted; nothing was fetched.")
        sys.exit(1)
    vf.accept(state, asked, actor="cli", accepted=True)
    console.print("[green]Your acceptance is recorded.[/green]")
    entry = asked.entry
    try:
        if given:
            kept = _vendor_add(state, folder, name, given)
        elif entry.file.direct and click.confirm(f"Download it now from {entry.file.url}?", default=False):
            kept = vf.download(state, folder, name, actor="cli")
        else:
            console.print(f"Download {entry.file.name} on the vendor's page: {entry.file.url}")
            console.print(f"Then give it: llm-cli vendor add {entry.target} {entry.file.name} FILE")
            return
    except (vf.VendorProblem, OSError) as e:
        console.print(f"[red]{escape(str(e))}[/red]")
        sys.exit(1)
    console.print(f"[green]{escape(kept.lines[0])}[/green]")


def _vendor_add(state: Path, folder: Path, name: str, path: str):
    from orchestrator.Core import vendor_files as vf

    def confirm(digest: str) -> bool:
        if not _interactive():
            return False
        click.echo(f"The vendor publishes no sha256 for {name}. The file you gave has the sha256\n{digest}")
        return click.confirm("Is it the file you downloaded from the vendor's page? Later builds check this sha256.",
                             default=False)
    return vf.add_file(state, folder, name, Path(path), actor="cli", confirm_sha256=confirm)


@vendor.command('add')
@click.argument('target')
@click.argument('name')
@click.argument('file', type=click.Path(exists=True, dir_okay=False))
@pass_context
def vendor_add(ctx: FrameworkContext, target: str, name: str, file: str):
    """Give the vendor file you downloaded (after you accepted its licence with 'llm-cli vendor fetch'): checked by
    its sha256 (without a published one you confirm the file's own at a terminal) and kept in your own vendor store,
    never in a module, pack, package or preload."""
    from orchestrator.Core import vendor_files as vf
    folder = _module_folder(_target_folders(ctx)[1], target)
    try:
        kept = _vendor_add(_vendor_state(ctx), folder, name, file)
    except (vf.VendorProblem, OSError) as e:
        console.print(f"[red]{escape(str(e))}[/red]")
        sys.exit(1)
    console.print(f"[green]{escape(kept.lines[0])}[/green]")


# ============================================================================
# BUILD COMMANDS
# ============================================================================

@cli.group()
def build():
    """Build and cross-compile models"""
    pass


def _installed_formats(click_ctx: Optional[click.Context]):
    """What each installed target builds (Core/build_formats.py TargetFormats): from the booted framework's targets,
    else read from the targets folder of the settings without booting (the help text and the completion of `build
    start --format`). [] when they cannot be read."""
    from orchestrator.Core.build_formats import formats_in, formats_of
    fctx = click_ctx.find_object(FrameworkContext) if click_ctx is not None else None
    fctx = fctx or FrameworkContext()
    try:
        tm = getattr(fctx.framework_manager, "target_manager", None)
        if tm is not None:
            return formats_of(tm)
        return formats_in(_target_folders(fctx)[1])
    except Exception:  # noqa: BLE001 - help and completion never fail on a target that cannot be read
        return []


class _TargetFormat(click.ParamType):
    """`build start --format`: a format the installed targets build (their target.yml capabilities, as the Builder
    tab's format list offers them). Any word is taken here; the command refuses a format the chosen target does not
    build and names what each target builds (build_formats.format_problem). Completion offers the targets' formats."""
    name = "format"

    def convert(self, value, param, ctx):
        return str(value).strip()

    def shell_complete(self, ctx, param, incomplete):
        from click.shell_completion import CompletionItem
        from orchestrator.Core.build_formats import offered_values
        return [CompletionItem(v) for v in offered_values(_installed_formats(ctx)) if v.startswith(incomplete)]


class _FormatOption(click.Option):
    """--format's help text lists what each installed target builds, read when the help is shown (never at import:
    the CLI starts without the targets)."""

    def get_help_record(self, ctx):
        from orchestrator.Core.build_formats import formats_text
        found = formats_text(_installed_formats(ctx))
        self.help = ("Target format, one the target builds. The installed targets build: " + found
                     + " ('llm-cli targets list' shows them)") if found else \
            "Target format, one the target builds ('llm-cli targets list' shows what each target builds)"
        return super().get_help_record(ctx)


@build.command('start')
@click.option('--model', '-m', help='Model name (HuggingFace, also OWNER/NAME@COMMIT) or local path. With --recipe: '
                                    "another model than the recipe's (default: the recipe's model at its commit)")
@click.option('--revision', default=None, metavar='COMMIT',
              help='The 40-character commit of the Hugging Face model (a model archive taken in is used for it '
                   'without any network); default: the current commit')
@click.option('--target', '-t', help="Target id or folder name in targets/ (llm-cli targets list). With --recipe: the "
                                     "recipe's target (another one is refused)")
@click.option('--recipe', 'recipe_id', default=None, metavar='ID',
              help="Build with an installed community recipe ('llm-cli zoo list --kind recipe'), a target template: "
                   "its target, and its values for every option you leave out; --model, --format, --board, "
                   "--quantization, --imatrix/--no-imatrix, --dataset/--no-dataset and --optimization change them. "
                   "Built unchanged, the result is compared with the recipe's reference")
@click.option('--format', '-f', default=None, type=_TargetFormat(), cls=_FormatOption,
              help="Target format, one the target builds (default: gguf; with --recipe the recipe's)")
@click.option('--board', '-b', help='Board within the target family, e.g. rk3588, rk3576, rk3566')
@click.option('--probe', 'probe', default=None, metavar='ID',
              help="The board's hardware probe by its id ('llm-cli device list'; 'local' is this computer): the "
                   "build is tuned to it, and NPU formats need its NPU. Default: the newest stored probe of a board "
                   "of this SoC")
@click.option('--quantization', '-q', help='Quantization, e.g. Q4_K_M, IQ4_XS, F16 (gguf) or w4a16, w8a8 (rkllm)')
@click.option('--output', '--output-dir', '-o', 'output_dir',
              help="Folder the finished model (golden artifact) is saved to; default: the output folder ('llm-cli "
                   "config output-folder'). At a terminal without it you are asked; '-' keeps it in the framework's "
                   "build folder")
@click.option('--optimization', default=None,
              type=click.Choice(['fast', 'balanced', 'size', 'speed', 'aggressive']),
              help='Optimization level, passed to the target\'s build scripts as OPTIMIZATION_LEVEL '
                   '(the Rockchip target ignores it). Default: the level of the board\'s optimization profile '
                   '(\'llm-cli targets boards\'), else balanced; with --recipe the recipe\'s level when it names one')
@click.option('--priority', default='normal',
              type=click.Choice(['low', 'normal', 'high', 'urgent', 'critical']),
              help='Build priority')
@click.option('--parallel', is_flag=True, default=False, hidden=True,
              help='Deprecated: has no effect (one call runs one build)')
@click.option('--follow', '-F', is_flag=True, help='Follow build output in real-time')
@click.option('--gpu/--no-gpu', default=False, help='Enable GPU passthrough')
# The importance matrix and the calibration text: left out, the defaults (Core/build_defaults.py)
@click.option('--imatrix/--no-imatrix', default=None,
              help='Compute an importance matrix (GGUF) or not. Default: on for GGUF types below 5 bits per weight '
                   '(setting default_enable_imatrix), always for a type that needs one')
@click.option('--dataset', type=click.Path(exists=True),
              help='Calibration dataset file (text; for RKNN i8 the sample list). Default: the file of the setting '
                   'default_calibration_dataset, else the shipped calibration text for a GGUF importance matrix')
@click.option('--no-dataset', 'no_dataset', is_flag=True, default=False,
              help='Build without a dataset of your own, also when default_calibration_dataset names one (an '
                   'importance matrix then uses the shipped calibration text)')
@click.option('--module-flags', 'module_flags', type=click.Choice(['allow', 'standard']), default=None,
              help="Your decision on the module's CMake options outside llmcf's allowed list: allow them, or go on "
                   "with the standard flags (they are left out). At a terminal without it you are asked")
@click.option('--remember-flags', is_flag=True, default=False,
              help='Remember this decision for this module version and flag set')
@click.option('--ignore-preflight', 'ignore_preflight', is_flag=True, default=False,
              help="Build even when the pre-flight check says the build cannot succeed (a driver too old for what the "
                   "build or the board needs). Your decision for this one build; at a terminal without it you are "
                   "asked, with No as the default")
@click.option('--preload', 'preload', default=None, type=click.Path(exists=True, dir_okay=False),
              help="Offline: the archive of the build's preload (written by the preload scripts llmcf wrote for this "
                   "build's missing sources), checked and taken in before the build. Without it, at a terminal the "
                   "scripts are written and you are asked for the archive's path")
# The large models (DESIGN, the row "Large models")
@click.option('--imatrix-file', 'imatrix_file', default=None, metavar='PATH|hf:OWNER/NAME/FILE',
              help="A given importance matrix (GGUF), used instead of computing one: a file (the GGUF or .dat format "
                   "of llama-imatrix) or a Hugging Face file hf:owner/name/path, downloaded and checked before the "
                   "build. Its tensor names are compared with the model's")
@click.option('--tensor-type', 'tensor_types', multiple=True, metavar='PATTERN=TYPE',
              help="A per-tensor type for llama-quantize (repeatable, or comma-separated): a regular expression on "
                   "the tensor's name and a ggml type, e.g. ffn_down=q6_k; output=TYPE and token_embd=TYPE set the "
                   "output and embedding tensors. Measure such a recipe first: build tune start --candidate")
@click.option('--toolkit', default=None, metavar='LINE',
              help="The version line of the format's toolkit where the target offers more than one, e.g. 1.x for "
                   "rkllm on a board whose runtime is 1.x (a model runs only with a runtime of its own line). "
                   "Default: the newest line; with --recipe the recipe's")
@click.option('--accept-resource-risk', 'accept_resource_risk', is_flag=True, default=False,
              help="Your yes to a build this computer's disk or memory does not hold by the check before the build "
                   "(it may fail late, or swap); at a terminal without it you are asked, with No as the default")
@pass_context
def start_build(ctx: FrameworkContext, model: Optional[str], target: Optional[str], format: Optional[str],
                board: Optional[str], probe: Optional[str], quantization: Optional[str], output_dir: Optional[str],
                optimization: Optional["OptimizationName"], priority: str, parallel: bool, follow: bool, gpu: bool,
                imatrix: Optional[bool], dataset: Optional[str], no_dataset: bool = False,
                module_flags: Optional[str] = None, remember_flags: bool = False, ignore_preflight: bool = False,
                recipe_id: Optional[str] = None, preload: Optional[str] = None, imatrix_file: Optional[str] = None,
                tensor_types: Tuple[str, ...] = (), accept_resource_risk: bool = False, toolkit: Optional[str] = None,
                revision: Optional[str] = None):
    """Start a new build job. Ctrl+C cancels it (its container is stopped) and exits with code 130.

    When a finished build with exactly the same options exists, you are asked first, as in the Builder tab: use it
    (it is copied into the folder this build would go to), build it again, or cancel. Without a terminal the build
    starts as given (nothing is skipped by itself).

    In offline mode nothing is downloaded: a Hugging Face model is used from its copy on this computer; without one the
    models already here are listed, and --model takes one of their labels or a local path (at a terminal you are
    asked).

    In offline mode, when the build container image of the target is not on this computer and an offline build lacks
    sources (base images, llama.cpp, the image's Python packages, pinned downloads, files of source images), the
    build's preload scripts are written for exactly those and you are asked for the archive they make on a computer
    with a network (--preload FILE gives it up front; without a terminal the run stops with the steps).

    Before anything starts, the pre-flight check compares the hardware probes with what the build needs (the NVIDIA
    driver of this computer for a GPU build, the board's NPU driver and runtime for an NPU format) and prints what it
    found. A build that cannot succeed as asked stops there; --ignore-preflight (or your yes at the terminal) builds it
    anyway.

    With --recipe ID the build uses an installed community recipe as a target template: the recipe's target holds the
    build code, and model, format, board, quantization, importance matrix, calibration file and optimization level are
    the recipe's unless you give them (a recipe without a level takes the board profile's). A --dataset file with the sha256 the recipe pins is the recipe's; any other file is your own. A build
    that changes nothing is compared with the recipe's reference result when it ends."""
    from orchestrator.Core.build_service import BuildServiceError, ModelNotHere, PreflightStopped
    ctx.require_framework()
    if parallel:
        Console(stderr=True).print("[yellow]--parallel is deprecated and has no effect.[/yellow]")
    if dataset and no_dataset:
        console.print("[red]--dataset and --no-dataset exclude each other.[/red]")
        sys.exit(2)
    if recipe_id is None:
        missing = [name for name, value in (("--model", model), ("--target", target)) if not value]
        if missing:
            console.print(f"[red]Missing option {' and '.join(missing)} (or name a recipe with --recipe).[/red]")
            sys.exit(2)

    try:
        fm = ctx.framework_manager
        # The one build path (BuildService.start_build, start_recipe for a recipe), as for the Builder tab and AI
        # callers.
        service = _build_service(ctx)
        recipe = None
        if recipe_id is not None:
            try:
                recipe, _provenance = service.installed_recipe(recipe_id)
            except BuildServiceError as e:
                console.print(f"[red]{escape(str(e))}[/red]")
                sys.exit(2)
            known = getattr(getattr(fm, "target_manager", None), "resolve", None)
            chosen_target = (known(target) if callable(known) else target) if target else None
            if target and str(chosen_target or target).casefold() != recipe.target.id.casefold():
                console.print(f"[red]The recipe {escape(recipe.id)} is a template of the target "
                              f"{escape(recipe.target.id)}; another target is another template. Leave --target out."
                              "[/red]")
                sys.exit(2)
            named = recipe.options.dataset
            if named is not None and not dataset and not no_dataset:
                console.print(f"[red]The recipe {escape(recipe.id)} was calibrated with {escape(named.name)} (sha256 "
                              f"{named.sha256[:16]}...): give that file with --dataset, a file of your own with "
                              "--dataset, or --no-dataset.[/red]")
                sys.exit(2)
            target, format = recipe.target.id, format or recipe.format
        format = format or "gguf"
        if not target:   # --target or the recipe's own target (both checked above): never reached without one
            console.print("[red]Missing option --target (or name a recipe with --recipe).[/red]")
            sys.exit(2)
        tm = getattr(fm, "target_manager", None)
        if tm:
            # The registered id (also for its folder name or another letter case), so `-t rockchip` is checked
            # like `-t Rockchip`; an unknown target would otherwise "complete" with nothing built.
            match = tm.resolve(target)
            if match is None:
                known = [str(t.get("id")) for t in tm.list_targets() if t.get("id")]
                console.print(f"[red]Unknown target '{escape(target)}' (targets: {escape(', '.join(known) or 'none')}).[/red]")
                sys.exit(2)
            target = match
            # Only a format the target builds (its target.yml capabilities, as the Builder tab offers them); a
            # format no target builds is refused naming what each installed target builds (round 23, item 7).
            from orchestrator.Core.build_formats import format_problem, formats_of
            problem = format_problem(format, formats_of(tm), target)
            if problem:
                console.print(f"[red]{escape(problem)}[/red]")
                sys.exit(2)
        # Checked by the service against the target's declared capabilities (a target without them is built
        # unchecked), with its defaults filled: the values the build really runs with (canonical spellings, the
        # scripts' default board).
        recipe_dataset, choices = None, None

        def checked(model_value: Optional[str]):
            nonlocal recipe_dataset, choices
            if recipe is not None:   # the recipe's request with your choices (BuildService.recipe_request)
                recipe_dataset, choices = _recipe_choices(recipe, model_value, format, board, quantization, imatrix,
                                                          dataset, no_dataset, optimization, toolkit)
                request, _r, _p = service.recipe_request(recipe.id, recipe_dataset, gpu, choices=choices)
                return service.validate(request.model_copy(update={"probe": probe}) if probe else request,
                                        local_paths=True)
            return service.validate(service.request_in(
                model=model_value, revision=revision or None, target=target, format=format, board=board,
                quantization=quantization,
                use_imatrix=imatrix, use_gpu=gpu,
                dataset_path=str(Path(dataset).resolve()) if dataset else ("" if no_dataset else None),
                probe=probe, imatrix_file=imatrix_file or None,
                tensor_types=list(tensor_types) or None, toolkit=toolkit or None), local_paths=True)

        # a label of the models already here (models:...) names its file
        model = _listed_model(ctx, model) if model else None
        try:
            try:
                request = checked(model)
            except ModelNotHere as e:   # offline mode: a model already here, or one of the person's own
                model = _offline_model_choice(ctx, service, e)
                if model is None:
                    console.print("Nothing was started.")
                    return
                request = checked(model)
        except BuildServiceError as e:
            for problem in getattr(e, "problems", None) or [str(e)]:
                console.print(f"[red]{escape(problem)}[/red]")
            sys.exit(2)
        _print_variant_note(service, request.target, choices.board if choices is not None else board)
        board, quantization, model = request.board, request.quantization, model or request.model
        if recipe is not None:   # what the recipe is, what you changed, its reference and its target
            _print_recipe(service, recipe, request, choices)
        # the importance matrix and calibration text as the build runs them (your choice, else the defaults)
        from orchestrator.Core.build_defaults import describe
        calibration_line = describe(bool(request.use_imatrix), Path(request.dataset_path).name
                                    if request.dataset_path else None, request.format,
                                    str(_settings(ctx)[0].get("calibration_language", "mixed") or "mixed"))
        # The pre-flight check before the build (Core/consistency_manager.py): what it found, and a stop is yours to
        # override for this build (asked at a terminal, No by default; --ignore-preflight)
        try:
            preflight = service.preflight_for(request.target, request.format, request.board, request.probe,
                                              request.use_gpu, quantization=request.quantization,
                                              toolkit=request.toolkit)
        except BuildServiceError as e:
            for problem in getattr(e, "problems", None) or [str(e)]:
                console.print(f"[red]{escape(problem)}[/red]")
            sys.exit(2)
        ignore_preflight = _decide_preflight(ctx, preflight, ignore_preflight, "Build anyway?")
        # The memory estimate before the build (Core/memory_estimate.py): the model at its type against the board's
        # memory; a warning, never a refusal (you decide), recorded with the build next to the real file size
        memory_estimate = _print_memory_estimate(service, request)
        # This computer's disk and memory against what the build needs (Core/build_resources.py): a part that does not
        # fit is your decision (asked at a terminal, No by default; --accept-resource-risk)
        _decide_resources(service, request, accept_resource_risk)
        # the level given, else the board profile's (round 23 item 10), as the Builder and start_build choose it; with a
        # recipe the given level, else the recipe's, else the board profile's (Core/recipe_optimization.py)
        if recipe is not None:
            optimization = service.recipe_level(recipe, request, choices)[0]
        else:
            resolve = getattr(service, "optimization_for", None)
            chosen = resolve(request, optimization) if callable(resolve) else None
            optimization = chosen if isinstance(chosen, str) else (optimization or "balanced")

        # A finished build with 100 % the same options (eighth round N11; round 23 item 9): the Builder tab's check
        # and question. Use it (copied into the folder below), build it again, or cancel; nothing is skipped by itself.
        found = _earlier_builds(service, request, optimization)
        choice = _ask_earlier(ctx, found) if found else "again"
        if choice == "cancel":
            console.print("Nothing was started.")
            return

        # Where the golden artifact goes (eighth round, answer 3): --output, else at a terminal the person's answer to
        # a prompt with the output folder as its default, else the output folder; '-' keeps it in the framework's
        # build folder ('llm-cli build save' saves it later). A relative path means the current directory.
        destination, chosen = _build_destination(ctx, output_dir)
        if choice == "use":
            _use_earlier(ctx, found[0], destination)
            return

        # A module's CMake options outside the allowlist (DESIGN round 25 Q6): you decide, after what each one
        # does and the recommendation for this model and quantization (a decision remembered before is used).
        module_flags, remember_flags = _ask_module_flags(service, request, module_flags, remember_flags)
        if module_flags == "cancel":
            console.print("Nothing was started.")
            return
        # What the build fetches before it starts (pinned, checked, then mounted read-only; DESIGN round 25 Q6
        # addendum): part of the plan you see; in offline mode one that is not in the cache stops here
        from orchestrator.runtime.build.deps import DependencyMissing
        try:
            for line in service.dependency_lines(request):
                console.print(f"Build dependency: {escape(line)}")
        except DependencyMissing as e:
            console.print(f"[red]{escape(str(e))}[/red]")
            sys.exit(2)
        # Offline: the build's preload for what its build container image lacks (Core/build_preload.py)
        _offline_preload(ctx, request.target, bool(request.use_gpu), preload)

        # The orchestrator runs on the framework's background loop (as for the GUI and the build service), so the
        # build service can cancel the build from here on Ctrl+C.
        try:
            options = dict(local_paths=True, priority=priority, output_dir=destination,
                           flag_decision=module_flags, remember_flags=remember_flags, flag_channel="framework-cli",
                           ignore_preflight=ignore_preflight, description=f"CLI build: {model} -> {target} ({format})",
                           memory_estimate=memory_estimate)
            if recipe is not None:   # the level is one of the recipe's variables (choices.optimization)
                request_id = service.start_recipe(recipe.id, dataset_path=recipe_dataset, use_gpu=gpu, probe=probe,
                                                  choices=choices, **options).request_id
            else:
                request_id = service.start_build(request, optimization=optimization, **options).request_id
        except PreflightStopped as e:   # a probe changed since the check above: the new stop, nothing started
            _print_preflight(e.preflight)
            console.print("Nothing was started. Give --ignore-preflight to build anyway.")
            sys.exit(2)

        # The CLI stays until the build has ended; from here on Ctrl+C cancels it (the one follow loop of a request).
        def header() -> None:
            if ctx.quiet:
                return
            console.print(Panel(
                f"[bold]Model:[/bold] {escape(model)}\n"
                f"[bold]Target:[/bold] {escape(target)}\n"
                # the format the build runs with, as the target spells it (a target.yml format id is free text)
                f"[bold]Format:[/bold] {escape(str(request.format))}\n"
                f"[bold]Quantization:[/bold] {escape(quantization or 'None')}\n"
                # the board's probe the build is planned for (round 23 item 5), or none
                f"[bold]Hardware probe:[/bold] {escape(request.probe or 'none (the target defaults)')}\n"
                f"[bold]Output:[/bold] {escape(destination)}\n"
                f"[bold]GPU:[/bold] {'✅ Enabled' if gpu else '❌ Disabled'}\n"
                f"[bold]Calibration:[/bold] {escape(calibration_line)}",
                title=f"🚀 Starting Build: {request_id}"
            ))
        _follow_build(ctx, service, request_id, follow=follow, header=header, output_dir=destination, chosen=chosen)

    except Exception as e:
        console.print(f"[red]Build failed: {escape(str(e))}[/red]")
        sys.exit(1)


def _print_variant_note(service, target: str, asked: Optional[str]) -> None:
    """The note line when the board asked for is a chip without a board of its own (`capabilities.variants`): which
    board the build runs and is recorded as, and why."""
    try:
        caps = service.capabilities(target) if asked else None
    except Exception:  # noqa: BLE001 - no capabilities: no chips
        caps = None
    note = caps.variant_note(asked) if caps is not None else None
    if note:
        console.print(f"Note: {escape(note)}")


def _recipe_choices(recipe, model: Optional[str], fmt: Optional[str], board: Optional[str],
                    quantization: Optional[str], imatrix: Optional[bool], dataset: Optional[str], no_dataset: bool,
                    optimization: Optional["OptimizationName"] = None, toolkit: Optional[str] = None):
    """(the recipe's own calibration file or None, schemas.recipes.RecipeChoices) of `build start --recipe`: the
    options given are the variables (--optimization the level). A --dataset file with the sha256 the recipe pins is the recipe's; any other
    file is your own, and --no-dataset builds without one."""
    from orchestrator.schemas.recipes import RecipeChoices
    from orchestrator.utils.helpers import digest_matches, sha256_file
    named, pinned, own = recipe.options.dataset, None, None
    if dataset:
        path = str(Path(dataset).resolve())
        try:
            same = named is not None and digest_matches(sha256_file(path), named.sha256)
        except OSError:
            same = False
        pinned, own = (path, None) if same else (None, path)
    elif no_dataset:
        own = ""
    if model and str(model).casefold() == recipe.model.repo.casefold():
        model = None
    changed_format = fmt if fmt and fmt.casefold() != recipe.format.casefold() else None
    return pinned, RecipeChoices(model=model or None, format=changed_format, board=board or None,
                                 quantization=quantization or None, use_imatrix=imatrix, own_dataset_path=own,
                                 optimization=optimization or None, toolkit=toolkit or None)


def _print_recipe(service, recipe, request, choices) -> None:
    """`build start --recipe`: the recipe, the variables changed (each with the recipe's value), its reference
    results and a target whose files are not the recipe's."""
    console.print(f"Recipe {escape(recipe.id)} by {escape(recipe.author)}: {escape(recipe.model.repo)} at commit "
                  f"{recipe.model.revision[:12]}, model licence {escape(recipe.model.license)}, context length "
                  f"{recipe.options.max_context_length or 'the target default'}.")
    console.print(f"Optimization level: {escape(service.recipe_level_text(recipe, request, choices))}.")
    changed = service.recipe_changes(recipe, request, choices)
    if changed:
        console.print("Changed from the recipe: " + escape(", ".join(changed)) + ".")
    else:
        console.print("Built as the recipe pins it: the result is compared with the recipe's reference.")
    for line in service.recipe_reference_lines(recipe):
        console.print(f"Recipe reference: {escape(line)}")
    note = service.recipe_target_note(recipe)
    if note:
        console.print(f"[yellow]{escape(note)}[/yellow]")


BUILD_POLL_SECONDS = 2


def _follow_build(ctx: FrameworkContext, service, request_id: str, *, follow: bool,
                  header: Optional[Callable[[], None]] = None, output_dir: Optional[str] = None,
                  chosen: bool = False) -> None:
    """The one follow loop of a build request: `build start` and `build interrupted continue` both stay here until
    the build has ended. With `follow` a status line (stage, percent, finished builds) whenever it changes; a
    healing proposal is asked at the terminal; Ctrl+C cancels the build (its container is stopped) and exits with
    130. At the end: the chat row and the doorbell go out, a build that stopped with finished stages kept is asked
    about, the artifacts (remembered when `chosen` puts them outside the output folder), warnings, errors and the end
    reason are printed, and the exit code is the end's (0 done, 1 failed, 2 cancelled). `header` prints first."""
    from orchestrator.Core.orchestrator import OrchestrationStatus
    last = None
    workflow_status = None
    try:
        if header is not None:
            header()
        if follow:
            console.print("[blue]Following build progress (Ctrl+C cancels the build)...[/blue]")
        while True:
            workflow_status = service.request_state(request_id)
            if workflow_status:
                # the running build's own step and percent (the model download: "Fetching model 37 % (...)"),
                # as get_build_status and the Builder show them
                stage, percent = _follow_progress(service, workflow_status)
                line = (workflow_status.status, stage, percent, workflow_status.completed_builds)
                if follow and line != last:
                    status_color = {OrchestrationStatus.COMPLETED: "green", OrchestrationStatus.ERROR: "red",
                                    OrchestrationStatus.HEALING: "magenta"}.get(workflow_status.status, "yellow")
                    # Stages, proposals and errors can contain model or log text: never parse it as markup.
                    console.print(f"[{status_color}]Status: {workflow_status.status.value} - {escape(stage)} "
                                  f"({percent} %, {workflow_status.completed_builds}/"
                                  f"{workflow_status.total_builds} builds)[/{status_color}]")
                last = line
                if (workflow_status.status == OrchestrationStatus.AWAITING_APPROVAL
                        and workflow_status.healing_proposal is not None):
                    _resolve_healing_interactively(ctx.orchestrator, request_id, workflow_status.healing_proposal)
                if workflow_status.status in [OrchestrationStatus.COMPLETED, OrchestrationStatus.ERROR,
                                              OrchestrationStatus.CANCELLED]:
                    break
            _pause(BUILD_POLL_SECONDS)
    except KeyboardInterrupt:
        _cancel_interrupted_build(ctx, request_id)

    if workflow_status:
        if workflow_status.status in (OrchestrationStatus.COMPLETED, OrchestrationStatus.ERROR,
                                      OrchestrationStatus.CANCELLED):
            _deliver_end_notices(ctx, request_id)   # the chat row and the doorbell before this process ends
        if workflow_status.status in (OrchestrationStatus.ERROR, OrchestrationStatus.CANCELLED):
            _ask_interrupted(ctx, request_id)   # finished stages kept: continue it, or delete what it left?
        for artifact in workflow_status.artifacts:
            console.print(f"[green]Artifacts: {escape(str(artifact))}[/green]")
            if chosen and output_dir:  # outside the output folder: the listings keep showing it
                _remember_saved(ctx, artifact, output_dir)
        for warning in workflow_status.warnings:
            console.print(f"[yellow]{escape(str(warning))}[/yellow]")
        for error in workflow_status.errors:
            console.print(f"[red]{escape(str(error))}[/red]")
        # How it ended, in plain words, and the exit code of that end (0 done, 1 failed/soft_cap/idle, 2 cancelled)
        reason = _end_reason(service, workflow_status)
        _say_end(reason)
        from orchestrator.Core.build_end import exit_code
        if reason is not None and exit_code(reason):
            sys.exit(exit_code(reason))
        if workflow_status.status != OrchestrationStatus.COMPLETED or workflow_status.failed_builds:
            sys.exit(1)


def _end_reason(service, state) -> Optional[str]:
    """The request's end reason by the orchestrator's one rule (Core/build_end.py), None while it runs."""
    rule = getattr(getattr(service, "_orchestrator", None), "end_reason_of", None)
    try:
        return rule(state) if callable(rule) else getattr(state, "end_reason", None)
    except Exception:  # noqa: BLE001 - a stand-in orchestrator: the state's own value
        return getattr(state, "end_reason", None)


END_NOTICE_WAIT = 5.0      # seconds the CLI waits for the orchestrator to announce a build's end it just saw
END_NOTICE_FLUSH = 15.0    # seconds it then gives the chat row and the doorbell to go out (doorbell.EXIT_FLUSH)


def _deliver_end_notices(ctx, request_id: str) -> None:
    """A build this process ran has ended: wait until the orchestrator told its end listeners (its status is final a
    moment before), then until the chat feed's row and the MQTT doorbell are out; this process ends right after, and
    their writers are daemon threads. Bounded; nothing to wait for on a stand-in context."""
    wait = getattr(getattr(ctx, "orchestrator", None), "wait_end_announced", None)
    if callable(wait):
        try:
            wait(request_id, timeout=END_NOTICE_WAIT)
        except Exception:  # noqa: BLE001 - the notices never change the build's result
            pass
    framework = getattr(ctx, "framework_manager", None)
    for part in ("activity", "doorbell"):
        flush = getattr(getattr(framework, part, None), "flush", None)
        if callable(flush):
            try:
                flush(timeout=END_NOTICE_FLUSH)
            except Exception:  # noqa: BLE001
                pass


def _say_end(reason: Optional[str]) -> None:
    """The end of a build in plain words (Build ready / Error while building / Build stopped and why)."""
    from orchestrator.Core.build_end import reason_text
    if not reason:
        return
    color = {"done": "green", "cancelled": "yellow"}.get(reason, "red")
    console.print(f"[bold {color}]{escape(reason_text(reason))}[/bold {color}]")


def _follow_progress(service, state) -> Tuple[str, int]:
    """(stage, percent) of the follow line: the service's live progress (the running build's step counted in), else
    the request's own values."""
    live = getattr(service, "live_progress", None)
    try:
        found = live(state) if callable(live) else None
    except Exception:  # noqa: BLE001 - the follow line never stops the build
        found = None
    if isinstance(found, tuple) and len(found) == 2:
        return str(found[0] or ""), int(found[1] or 0)
    return str(getattr(state, "current_stage", "") or ""), int(getattr(state, "progress_percent", 0) or 0)
KEEP_IN_BUILD_FOLDER = "-"


def _build_service(ctx: FrameworkContext):
    """The one build path (BuildService) on the orchestrator this command's context holds: the framework's own
    service, or one bound to the context's orchestrator when that is another object."""
    from orchestrator.Core.build_service import BuildService
    fm = ctx.framework_manager
    shared = getattr(fm, "build_service", None)
    if shared is not None and ctx.orchestrator is getattr(fm, "orchestrator", None):
        return shared
    return BuildService(fm, orchestrator=ctx.orchestrator)


def _build_destination(ctx: FrameworkContext, given: Optional[str]) -> Tuple[str, bool]:
    """(folder the build publishes to, whether the person chose it): --output, else at a terminal the answer to a
    prompt with the output folder as its default ('-': the framework's build folder), else the output folder. A folder
    the person chose is checked (no system folder, not the program folder) and made when it does not exist."""
    from orchestrator.Core.artifact_output import DestinationRefused, build_folder, check_destination, output_folder
    fm = ctx.framework_manager
    default = output_folder(fm)
    if given is None and _interactive():
        given = click.prompt(f"Save the finished model to (Enter: the output folder, '{KEEP_IN_BUILD_FOLDER}': keep "
                             "it in the framework's build folder)", default=str(default), show_default=True)
    if given is not None and given.strip() == KEEP_IN_BUILD_FOLDER:
        return str(build_folder(fm)), False
    if given is None or Path(given).expanduser() == default:
        return str(default), False
    try:
        return str(check_destination(fm, given, create=True)), True
    except DestinationRefused as e:
        console.print(f"[red]{escape(str(e))}[/red] {escape(e.next)}")
        sys.exit(2)


def _earlier_builds(service, request, optimization: str) -> list:
    """Finished builds with 100 % the options of `request` (BuildService.earlier_builds, identical ones first), as the
    Builder tab finds them: the commit of a Hugging Face model's default branch is looked up (once, never in offline
    mode) only when an earlier build could be identical. [] when they cannot be looked up: the build starts."""
    try:
        found = service.earlier_builds(request, optimization=optimization, local_paths=True)
        if found and not request.revision and all(b.match == "commit_unchecked" for b in found):
            with console.status("Looking up the model's current commit on Hugging Face, to compare it with an "
                                "earlier build ...", spinner="dots"):
                commit = service.model_commit(request.model)
            if commit:
                found = service.earlier_builds(request, revision=commit, optimization=optimization, local_paths=True)
        return found
    except Exception as e:  # noqa: BLE001 - the look-up never stops a build; the person builds as asked
        console.print(f"[yellow]Earlier builds not checked: {escape(str(e))}[/yellow]")
        return []


def _listed_model(ctx: FrameworkContext, model: str) -> str:
    """`--model` with a label of the models already on this computer (a local-file reference such as
    models:hf/<owner>--<name>/<commit>/<file>, as the offline list shows it): the file or folder it names. Anything else
    (a path, a Hugging Face id) stays as given."""
    from orchestrator.tools.local_files import is_path, looks_like_reference
    if not looks_like_reference(model) or is_path(model) or Path(model).expanduser().exists():
        return model
    from orchestrator.Core.local_models import choice_for
    return choice_for(ctx.framework_manager, model) or model


def _offline_model_choice(ctx: FrameworkContext, service, error) -> Optional[str]:
    """Offline mode and a Hugging Face model that is not on this computer (DESIGN round 25 Q1): the models already
    here, as the Builder tab's choice window lists them (BuildService.models_here); at a terminal the person types a
    listed label or a local path (the same --model input), else the command ends with exit code 2. None: cancelled."""
    from orchestrator.Core.local_models import choice_for
    from orchestrator.utils.localization import ui_text
    lang = _config_language(ctx)
    console.print(f"[yellow]{escape(error.text(lang))}[/yellow]")
    if not _interactive():
        console.print(escape(ui_text("bld.offline.no_terminal", lang)))
        sys.exit(2)
    for _ in range(3):
        answer = click.prompt(ui_text("bld.offline.ask", lang), default="", show_default=False).strip()
        if not answer:
            return None
        chosen = choice_for(ctx.framework_manager, answer)
        if chosen is not None:
            return chosen
        console.print(f"[red]{escape(ui_text('bld.offline.not_a_choice', lang))}[/red]")
    sys.exit(2)


def _ask_module_flags(service, request, decision: Optional[str], remember: bool):
    """The question about the module's CMake options outside the allowlist, at the terminal (the Builder tab asks the
    same): what each option does, the recommendation, then allow them, the standard flags or cancel. A decision given
    with --module-flags or remembered for this module version and flag set is used without a question; without a
    terminal and without a decision nothing is started. Returns (decision or None, remember)."""
    question, kept = service.flag_question(request)
    if question is None:
        return None, False
    if decision is not None:
        return decision, remember
    if kept is not None:
        console.print(escape(f"The module's CMake options outside the allowed list: your remembered decision "
                             f"({kept.decision}) is used."))
        return None, False
    console.print(f"[bold yellow]{escape(question.text())}[/bold yellow]")
    if not _interactive():
        console.print("Without a terminal nothing is asked and nothing was started: give --module-flags allow or "
                      "--module-flags standard.")
        sys.exit(2)
    answer = click.prompt("a = allow these options, s = the standard flags, c = Cancel",
                          type=click.Choice(["a", "s", "c"]), default="s")
    if answer == "c":
        return "cancel", False
    keep = click.confirm("Remember this decision for this module version?", default=False)
    return {"a": "allow", "s": "standard"}[answer], keep


def _print_preflight(result, *, quiet_pass: bool = False) -> None:
    """The pre-flight check's result (Core/consistency_manager.py Preflight): the verdict, every finding (stops first),
    what was compared and what was not. `quiet_pass`: a pass with nothing to say prints one line."""
    color = "red" if result.stopped else "yellow" if result.findings else "green"
    lines = result.lines()
    console.print(f"[{color}]{escape(lines[0])}[/{color}]")
    if quiet_pass and not result.findings and not result.unchecked:
        return
    for finding in result.stops() + result.warnings():
        style = "red" if finding.stop else "yellow"
        console.print(f"  [{style}]{escape(finding.line())}[/{style}]")
    for line in lines[1 + len(result.findings):]:
        console.print(f"  {escape(line)}")


def _print_memory_estimate(service, request) -> Optional[dict]:
    """Prints the memory estimate of a validated request before its build (BuildService.memory_estimate: the model at
    its type against the board's memory; green fits, yellow tight or unknown, red does not fit) and returns it for the
    build's record. Never stops anything: a warning, the person decides. Nothing without a board."""
    try:
        est = service.memory_estimate(request)
    except Exception as e:  # noqa: BLE001 - an estimate that cannot be made is said, never a stop
        console.print(f"[yellow]Memory estimate: not made ({escape(str(e))[:200]}).[/yellow]")
        return None
    if est is None:
        return None
    color = {"fits": "green", "tight": "yellow", "does_not_fit": "red"}.get(est.state, "yellow")
    console.print(f"[{color}]{escape(est.text())}[/{color}]")
    return est.as_dict() if est.state != "unknown" else None


def _print_resources(service, request):
    """Prints the check of this computer's disk and memory before a build (BuildService.resource_check) and returns
    it; None when it could not be made (said, never a stop)."""
    try:
        check = service.resource_check(request)
    except Exception as e:  # noqa: BLE001 - a check that cannot be made is said, never a stop
        console.print(f"[yellow]Disk and memory check: not made ({escape(str(e))[:200]}).[/yellow]")
        return None
    color = {"fits": "green", "tight": "yellow", "unknown": "yellow", "does_not_fit": "red"}.get(check.state, "yellow")
    for line in check.lines():
        console.print(f"[{color}]{escape(line)}[/{color}]")
    return check


def _decide_resources(service, request, accept: bool) -> None:
    """The check before a build at the terminal: a part that does not fit goes on only with your decision for this
    build (--accept-resource-risk, or yes at a terminal, No by default); without a terminal and without the option
    nothing is started (exit code 2)."""
    check = _print_resources(service, request)
    if check is None or not check.risky:
        return
    if accept:
        console.print("[yellow]You build anyway (--accept-resource-risk): the build may fail late or swap.[/yellow]")
        return
    if not _interactive():
        console.print("This computer's disk or memory does not hold this build by the check. Nothing was started: "
                      "free space, choose a smaller model or type, or give --accept-resource-risk to build anyway.")
        sys.exit(2)
    if click.confirm("This computer's disk or memory does not hold this build by the check. Build anyway?",
                     default=False):
        return
    console.print("Nothing was started.")
    sys.exit(2)


def _decide_preflight(ctx: FrameworkContext, result, ignore: bool, question: str) -> bool:
    """The pre-flight check at a build's start in the terminal: prints the result; a stop goes on only with your
    decision for this one build (--ignore-preflight, or yes to `question` at a terminal, No by default). Without a
    terminal and without the option nothing is started (exit code 2). Returns whether the build starts anyway."""
    _print_preflight(result, quiet_pass=True)
    if not result.stopped:
        return False
    if ignore:
        console.print("[yellow]You build anyway (--ignore-preflight); this is noted in the build's warnings."
                      "[/yellow]")
        return True
    if not _interactive():
        console.print("Without a terminal nothing is asked and nothing was started: fix what is named, or give "
                      "--ignore-preflight to build anyway.")
        sys.exit(2)
    if click.confirm(question, default=False):
        return True
    console.print("Nothing was started.")
    sys.exit(2)


def _ask_earlier(ctx: FrameworkContext, found) -> str:
    """The Builder tab's question about an earlier build with the same options, at the terminal: "use", "again" or
    "cancel" (use is the default; the full path is shown). Without a terminal nothing is asked: "again", the build
    starts as given."""
    from orchestrator.utils.localization import ui_text
    lang = _config_language(ctx)
    first = found[0]
    key = "earlier.identical" if first.match == "identical" else "earlier.unchecked"
    console.print(f"[bold yellow]{escape(ui_text('earlier.title', lang))}[/bold yellow]")
    console.print(escape(ui_text(key, lang, path=str(first.info.get("path") or first.label),
                                 created=first.created or "?", commit=(first.revision or "?")[:12])))
    if not _interactive():
        console.print("Without a terminal nothing is asked: the build starts as given.")
        return "again"
    use, again = ui_text("earlier.use", lang).replace("&", ""), ui_text("earlier.again", lang).replace("&", "")
    answer = click.prompt(f"u = {use}, a = {again}, c = Cancel", type=click.Choice(["u", "a", "c"]), default="u")
    return {"u": "use", "a": "again", "c": "cancel"}[answer]


def _use_earlier(ctx: FrameworkContext, earlier, output_dir: str) -> None:
    """"Use" of an earlier identical build: copied (with its golden ZIP) into `output_dir`, the folder this build
    would have gone to (artifact_output.plan_copy, copy_artifact: the one disk rule first, every copy checked by
    sha256, the earlier build stays where it is). The identical build there already is not copied again; anything
    else under its name is replaced only after you accepted the full list ("No" is the default). '-' (the
    framework's build folder) copies nothing: the earlier build is named."""
    from orchestrator.Core.artifact_output import DestinationRefused, build_folder, copy_artifact, plan_copy
    from orchestrator.Core.deletion import PlanChanged
    from orchestrator.Core.deletion import size_text
    from orchestrator.utils.localization import ui_text
    fm = ctx.framework_manager
    source = str(earlier.info.get("path") or "")
    try:
        same = Path(output_dir).resolve() == build_folder(fm).resolve()
    except OSError:
        same = False
    if same or not source:
        console.print(escape(ui_text("earlier.used", _config_language(ctx), path=source or earlier.label)))
        return
    relative = earlier.label.split(":", 1)[1] if ":" in earlier.label else None
    try:
        plan = plan_copy(fm, source, output_dir, relative=relative, create=True)
    except DestinationRefused as e:
        console.print(f"[red]{escape(str(e))}[/red] {escape(e.next or '')}")
        sys.exit(1)
    if plan.there:
        console.print(f"[green]The identical build is in {escape(str(plan.target))} already; nothing was copied."
                      "[/green]")
        return
    accepted = None
    if plan.replaces is not None:
        console.print(f"{escape(str(plan.target))} exists already: the copy of the earlier build replaces what lies "
                      "there now, only with your yes.")
        accepted = confirm_deletion(plan.replaces, title="Replaced by the copy of the earlier build", verb="Replace",
                                    again="llm-cli build start ... --output <another folder>")
        if accepted is None:
            console.print(f"Nothing was copied or replaced; the earlier build stays in {escape(source)}.")
            return
    try:
        with console.status(f"Copying the earlier build to {plan.target} ...", spinner="dots"):
            result = copy_artifact(fm, plan, replace=accepted, audit=_cli_audit(ctx),
                                   trash=_cli_trash(ctx) if accepted is not None and accepted.mode == "trash"
                                   else None)
    except (DestinationRefused, PlanChanged, PermissionError) as e:
        console.print(f"[red]{escape(str(e))}[/red] {escape(getattr(e, 'next', '') or '')}")
        sys.exit(1)
    console.print(f"[green]The earlier build is copied to {escape(str(result.folder))} ({result.files} files, "
                  f"{size_text(result.bytes)}; every copy was checked against its original). It stays in "
                  f"{escape(source)} too.[/green]")
    if result.zip is not None:
        console.print(f"Golden ZIP: {escape(str(result.zip))}")
    for note in result.notes:
        console.print(f"[yellow]{escape(note)}[/yellow]")


def _remember_saved(ctx: FrameworkContext, artifact: Any, root: str) -> None:
    from orchestrator.Core.artifact_output import remember
    try:
        remember(ctx.framework_manager, artifact, root)
    except (OSError, TimeoutError) as e:
        console.print(f"[yellow]Saved, but not listed by the framework ({escape(str(e))}).[/yellow]")
# How long Ctrl+C waits for a cancelled build to stop (its container stops within about 10 s; a large model file
# being copied is noticed between two chunks).
CANCEL_WAIT_SECONDS = 120


def _pause(seconds: float) -> None:
    """The pause between two status polls (tests replace it)."""
    time.sleep(seconds)


def _cancel_interrupted_build(ctx: FrameworkContext, request_id: str) -> None:
    """Ctrl+C in `build start`: cancels the build through the build service (its container is stopped), waits
    until the cancel has finished, says so and exits with 130."""
    from orchestrator.Core.build_service import BuildService, BuildServiceError
    fm = ctx.framework_manager
    service = getattr(fm, "build_service", None) or BuildService(fm)
    console.print(f"\n[yellow]Interrupted: cancelling build {escape(request_id)} and stopping its container "
                  "...[/yellow]")
    try:
        service.cancel(request_id)
        outcome = service.wait_stopped(request_id, CANCEL_WAIT_SECONDS)
        status = service.get_status(request_id)
    except BuildServiceError as e:  # it ended meanwhile
        console.print(f"[yellow]{escape(str(e))}[/yellow]")
        sys.exit(130)
    except KeyboardInterrupt:
        console.print("[yellow]Not waiting any longer; the build is still being cancelled.[/yellow]")
        sys.exit(130)
    for warning in status.warnings:
        console.print(f"[yellow]{escape(warning)}[/yellow]")
    if outcome == "cancelled":
        console.print(f"[yellow]Build {escape(request_id)} cancelled: its container was stopped and nothing was "
                      "written to the output folder.[/yellow]")
    elif outcome == "finished":
        console.print(f"[yellow]Build {escape(request_id)} could no longer be cancelled and has ended on its "
                      "own.[/yellow]")
    else:
        console.print(f"[yellow]Build {escape(request_id)} is cancelled but has not stopped within "
                      f"{CANCEL_WAIT_SECONDS} s; check it with: llm-cli build status {escape(request_id)}[/yellow]")
    sys.exit(130)


def _resolve_healing_interactively(orchestrator, request_id, proposal):
    """Asks on the terminal whether an automatic fix may be applied (manual steps are only shown; no automatic fix
    deletes anything)."""
    from orchestrator.Core.self_healing_manager import AUTOMATIC_STRATEGIES
    automatic = (not getattr(proposal, "is_ai_generated", False)
                 and getattr(getattr(proposal, "strategy", None), "value", "") in AUTOMATIC_STRATEGIES)
    origin = "AI suggestion" if getattr(proposal, "is_ai_generated", False) else "Known issue"
    # The texts come from a build log, the known-issue list or an AI: printed through _printable like every other
    # CLI text (no escape sequence, C1 control or bidi override reaches the terminal), markup escaped.
    console.print(f"[bold magenta]Self-Healing ({origin}): {escape(_printable(proposal.summary))}[/bold magenta]")
    console.print(f"Cause: {escape(_printable(proposal.root_cause))}")
    from orchestrator.Core.self_healing_manager import scope_text
    from orchestrator.utils.localization import ui_text
    console.print(escape(_printable(ui_text("healing.scope", where=scope_text(getattr(proposal, "target_scope", ""))))))
    label = "The framework will" if automatic else "Manual step (not run by the framework)"
    console.print(f"{label}: [italic]{escape(_printable(proposal.fix_command))}[/italic]")
    approved = False
    if automatic and _interactive():
        try:
            approved = click.confirm("Apply this fix and retry the build?", default=False)
        except click.Abort:
            orchestrator.resolve_healing(request_id, False)
            raise KeyboardInterrupt from None
    elif automatic:
        console.print("[yellow]No terminal to ask; the proposal is dismissed.[/yellow]")
    orchestrator.resolve_healing(request_id, approved)


STATUS_ROWS = 20  # builds `build status` lists without --all


@build.group('deps')
def build_deps():
    """The dependency cache: what a download option of a module's CMake flags would fetch (BoringSSL, LibreSSL,
    KleidiAI), fetched before the build, pinned and checked, and mounted read-only into the build"""


def _dependency_cache(ctx: FrameworkContext):
    from orchestrator.runtime.build.deps import DependencyCache
    ctx.require_framework()
    return DependencyCache.for_framework(ctx.framework_manager)


@build_deps.command('list')
@pass_context
def build_deps_list(ctx: FrameworkContext):
    """Every dependency llmcf can fetch for a build, with its source, pin and whether it is in the cache"""
    from orchestrator.runtime.build.deps import DEPENDENCIES
    from orchestrator.Core.deletion import size_text
    cache = _dependency_cache(ctx)
    table = Table(title="Build dependencies")
    for column in ("Name", "Needed by", "Source", "Pin", "In the cache", "sha256"):
        table.add_column(column, overflow="fold")
    for dep in DEPENDENCIES.values():
        entry = cache.entry(dep)
        table.add_row(dep.name, f"-D{dep.option}=ON", escape(dep.source), escape(dep.ref),
                      f"yes, {size_text(entry.size_bytes)}" if entry else "no",
                      entry.sha256[:16] + "..." if entry else "-")
    console.print(table)


@build_deps.command('fetch')
@click.argument('name')
@pass_context
def build_deps_fetch(ctx: FrameworkContext, name: str):
    """Fetch one dependency into the cache now (online only), pinned and checked"""
    from orchestrator.runtime.build.deps import DEPENDENCIES, DependencyError
    from orchestrator.utils.locality import offline_mode
    cache = _dependency_cache(ctx)
    dep = DEPENDENCIES.get(name.upper())
    if dep is None:
        console.print(f"[red]Unknown dependency {escape(name)} (known: {', '.join(DEPENDENCIES)}).[/red]")
        sys.exit(2)
    try:
        entry = cache.ensure(dep, offline=offline_mode(ctx.manager.config), owner="cli",
                             progress=lambda text: console.print(escape(text)))
    except DependencyError as e:
        console.print(f"[red]{escape(str(e))}[/red]")
        sys.exit(1)
    console.print(f"[green]{escape(dep.name)} {escape(dep.ref)} is in the cache (sha256 {entry.sha256}).[/green]")


@build_deps.command('delete')
@pass_context
def build_deps_delete(ctx: FrameworkContext):
    """List the dependencies in the cache and delete the ones you pick, after you confirm them in a terminal"""
    from orchestrator.Core.deletion import PlanChanged, size_text
    cache = _dependency_cache(ctx)
    plan = cache.deletion_plan()
    if plan is None:
        console.print("No build dependency is in the cache.")
        return
    accepted = confirm_deletion(plan, title=f"Build dependencies ({len(plan.items)}, {size_text(plan.total_bytes)})",
                                multiple=True, again="llm-cli build deps delete")
    if accepted is None:
        return
    from orchestrator.Core.build_plan import state_dir
    trash, audit = _person_trash(ctx, Path(state_dir(ctx.framework_manager) or cache.root))
    try:
        result = cache.delete(accepted, trash=trash, audit=audit)
    except (PlanChanged, PermissionError, RuntimeError) as e:
        console.print(f"[yellow]{escape(str(e))}[/yellow]")
        return
    _print_deletion_result(result, accepted)


@build.group('f16')
def build_f16():
    """The kept F16 intermediates: the F16 GGUF a build converted, kept per model, commit and llama.cpp pin so the next
    build of the same model quantizes from it without converting again"""


def _f16_cache(ctx: FrameworkContext):
    """(the kept F16 intermediates, the framework's config) of this user (Core/f16_cache.py)."""
    from orchestrator.Core.f16_cache import F16Cache
    ctx.require_framework()
    return F16Cache.for_framework(ctx.framework_manager), getattr(ctx.framework_manager, "config", None)


@build_f16.command('list')
@pass_context
def build_f16_list(ctx: FrameworkContext):
    """Every kept F16 intermediate with its model, commit, size and when a build last used it"""
    from orchestrator.Core.deletion import size_text
    from orchestrator.Core.f16_cache import SETTING, setting_on
    cache, config = _f16_cache(ctx)
    entries = cache.entries()
    on = setting_on(config)
    if not entries:
        console.print("No F16 intermediate is kept." + ("" if on else f" (The setting {SETTING} is off.)"))
        return
    table = Table(title=f"Kept F16 intermediates ({len(entries)}, {size_text(cache.total_bytes())})")
    for column in ("Model", "Commit", "llama.cpp", "Size", "Kept", "Last used"):
        table.add_column(column, overflow="fold")
    for e in entries:
        table.add_row(escape(e.repo), e.commit[:12], escape(e.pin[:12]), size_text(e.size_bytes), e.kept[:10],
                      e.last_used[:10])
    console.print(table)
    if not on:
        console.print(f"The setting {SETTING} is off: builds use these but keep no new ones.")


@build_f16.command('delete')
@pass_context
def build_f16_delete(ctx: FrameworkContext):
    """List the kept F16 intermediates and delete the ones you pick, after you confirm them in a terminal"""
    from orchestrator.Core.deletion import PlanChanged, size_text
    cache, _config = _f16_cache(ctx)
    plan = cache.deletion_plan()
    if plan is None:
        console.print("No F16 intermediate is kept.")
        return
    accepted = confirm_deletion(plan, title=f"Kept F16 intermediates ({len(plan.items)}, "
                                            f"{size_text(plan.total_bytes)})",
                                multiple=True, again="llm-cli build f16 delete")
    if accepted is None:
        return
    from orchestrator.Core.build_plan import state_dir
    trash, audit = _person_trash(ctx, Path(state_dir(ctx.framework_manager) or cache.root))
    try:
        result = cache.delete(accepted, trash=trash, audit=audit)
    except (PlanChanged, PermissionError, RuntimeError) as e:
        console.print(f"[yellow]{escape(str(e))}[/yellow]")
        return
    _print_deletion_result(result, accepted)


@build.group('logs')
def build_logs_group():
    """The full log of every ended build, kept until you delete it (secrets redacted, at most 16 MiB each)"""


@build_logs_group.command('list')
@pass_context
def build_logs_list(ctx: FrameworkContext):
    """Every kept build log with its build, request, model, type, when it was last written and its size"""
    from orchestrator.Core.build_log_deletion import ended_logs
    from orchestrator.Core.deletion import size_text
    from orchestrator.store_service.runs_client import RunsNotReached
    try:
        logs = ended_logs(*_settings(ctx))
    except RunsNotReached as e:
        console.print(f"[red]The build logs cannot be read now: {escape(str(e))}.[/red]")
        sys.exit(1)
    if not logs:
        console.print("No log of an ended build is kept.")
        return
    table = Table(title=f"Build logs ({len(logs)}, {size_text(sum(log.size_bytes for log in logs))})")
    for column in ("Build", "Request", "Model", "Quantization", "Last written (UTC)", "Size"):
        table.add_column(column, overflow="fold")
    for log in logs:
        table.add_row(*(escape(v) for v in (log.build_id, log.request_id, log.model, log.quantization,
                                            f"{log.changed:%Y-%m-%d %H:%M}", size_text(log.size_bytes))))
    console.print(table)


@build_logs_group.command('show')
@click.argument('request_id')
@click.option('--lines', 'lines', type=click.IntRange(min=1), default=200, show_default=True,
              help='Show the last LINES lines')
@click.option('--all', '-a', 'whole', is_flag=True, help='Show the whole log')
@pass_context
def build_logs_show(ctx: FrameworkContext, request_id: str, lines: int, whole: bool):
    """Show the log of a build, also of one that still runs in another program. REQUEST_ID: a request id (req_..., every
    attempt) or a build id. Colour codes and control characters are left out"""
    from orchestrator.Core.build_logs import joined_lines
    from orchestrator.store_service.builds_switch import builds_of
    from orchestrator.store_service.runs_client import RunsNotReached
    from orchestrator.utils.logtext import strip_escapes
    config, resolve = _settings(ctx)
    try:
        logs = builds_of(config, resolve(config.get("cache_dir", "cache"))).logs_of(request_id)
        found = joined_lines(logs)
    except RunsNotReached as e:
        console.print(f"[red]The build logs cannot be read now: {escape(str(e))}.[/red]")
        sys.exit(1)
    if not logs:
        console.print(f"[red]No log of build '{escape(request_id)}' is kept.[/red]")
        sys.exit(1)
    shown = found if whole else found[-lines:]
    if len(shown) < len(found):
        console.print(f"[dim]The last {len(shown)} of {len(found)} lines (--all shows every line):[/dim]")
    for line in shown:   # a tool's output never moves the terminal's cursor or changes its title
        click.echo("".join(c for c in strip_escapes(line) if c == "\t" or c.isprintable()))


@build_logs_group.command('delete')
@click.argument('build_ids', nargs=-1)
@click.option('--older-than', 'older_than', type=click.FloatRange(min=0), default=None,
              help="Offer the logs last written more than this many days ago")
@click.option('--all-ended', is_flag=True, help="Offer the logs of all ended builds")
@pass_context
def build_logs_delete(ctx: FrameworkContext, build_ids: Tuple[str, ...], older_than: Optional[float],
                      all_ended: bool):
    """Delete build logs you pick (by build id, older than N days, or all of ended builds), after you confirm them in a
    terminal: the full list with their size first, into the trash or for good"""
    from orchestrator.Core import build_log_deletion
    from orchestrator.Core.deletion import PlanChanged, size_text
    from orchestrator.store_service.runs_client import RunsNotReached
    if not build_ids and older_than is None and not all_ended:
        raise click.UsageError("Name the logs: BUILD_ID..., --older-than DAYS or --all-ended.")
    if all_ended and (build_ids or older_than is not None):
        raise click.UsageError("--all-ended offers the log of every ended build; leave out the ids and --older-than.")
    ctx.require_framework()
    config, resolve = _settings(ctx)
    try:
        plan = build_log_deletion.deletion_plan(config, resolve, build_ids, older_than)
    except (build_log_deletion.UnknownBuildLog, RunsNotReached) as e:
        console.print(f"[yellow]{escape(str(e))}[/yellow]")
        sys.exit(1)
    if plan is None:
        console.print("No log of an ended build matches.")
        return
    accepted = confirm_deletion(plan, title=f"Build logs ({len(plan.items)}, {size_text(plan.total_bytes)})",
                                multiple=True, again="llm-cli build logs delete")
    if accepted is None:
        return
    trash, audit = _person_trash(ctx, Path(config.user_state_dir))
    try:
        result = build_log_deletion.delete(config, resolve, accepted, trash=trash, audit=audit)
    except (PlanChanged, PermissionError, RuntimeError) as e:
        console.print(f"[yellow]{escape(str(e))}[/yellow]")
        return
    _print_deletion_result(result, accepted)


@build.group('interrupted')
def build_interrupted():
    """Builds that stopped with finished stages kept: continue one (its finished stages are not run again) or delete
    what it left. Only you decide; an AI's question about them waits here for you"""


def _interrupted_context(ctx: FrameworkContext):
    """(build engine, cache folder, state folder) for the interrupted builds."""
    ctx.require_framework()
    engine = ctx.build_engine or getattr(getattr(ctx, "orchestrator", None), "build_engine", None)
    if engine is None:
        console.print("[red]The build engine is not available here.[/red]")
        sys.exit(1)
    state = getattr(ctx.manager.config, "user_state_dir", None)
    return engine, Path(engine.cache_dir), Path(state) if state else None


@build_interrupted.command('list')
@pass_context
def build_interrupted_list(ctx: FrameworkContext):
    """Every kept interrupted build: its finished stages, its size and its folder, and whether an AI asked about it"""
    from orchestrator.Core import interrupted_build
    from orchestrator.Core.deletion import size_text
    engine, cache, state = _interrupted_context(ctx)
    running = [p.build_id for p in engine.list_builds() if p.status.value not in ("completed", "failed", "cancelled")]
    kept = interrupted_build.kept_builds(cache, running)
    if not kept:
        console.print("No interrupted build is kept.")
        return
    asked = interrupted_build.pending(state)
    table = Table(title=f"Interrupted builds ({len(kept)})")
    for column in ("Build", "Target", "Finished stages", "Size", "Folder", "An AI asked"):
        table.add_column(column, overflow="fold")
    for item in kept:
        table.add_row(escape(item.build_id), escape(item.target), escape(", ".join(item.stages_done)),
                      size_text(item.size_bytes), escape(str(item.folder)),
                      escape(asked[item.build_id].get("asked_by", "yes")) if item.build_id in asked else "-")
    console.print(table)
    console.print("Continue one: llm-cli build interrupted continue BUILD_ID; delete what it left: llm-cli build "
                  "interrupted delete BUILD_ID")


@build_interrupted.command('continue')
@click.argument('build_id')
@click.option('--ignore-preflight', 'ignore_preflight', is_flag=True, default=False,
              help="Continue even when the pre-flight check says the build cannot succeed; at a terminal without it "
                   "you are asked, with No as the default")
@pass_context
def build_interrupted_continue(ctx: FrameworkContext, build_id: str, ignore_preflight: bool = False):
    """Continue an interrupted build on its kept work folder (its finished stages are not run again). Its progress is
    shown as for `build start --follow`; Ctrl+C cancels it (its container is stopped) and exits with code 130. The
    pre-flight check runs again first (a driver can have changed)"""
    from orchestrator.Core import interrupted_build
    engine, cache, state = _interrupted_context(ctx)
    service = _build_service(ctx)   # the one build path: the continued build is a build request like any other
    try:
        try:
            started = interrupted_build.decide(engine, cache, build_id, "continue", "cli", state_dir=state,
                                               service=service, ignore_preflight=ignore_preflight)
        except interrupted_build.InterruptedBuildError as e:
            if getattr(e, "preflight", None) is None or ignore_preflight:
                raise
            _decide_preflight(ctx, e.preflight, False, "Continue anyway?")   # exits unless you say yes
            started = interrupted_build.decide(engine, cache, build_id, "continue", "cli", state_dir=state,
                                               service=service, ignore_preflight=True)
    except interrupted_build.InterruptedBuildError as e:
        console.print(f"[yellow]{escape(str(e))}[/yellow]")
        sys.exit(1)
    console.print(f"[green]Build {escape(build_id)} continues as build request {escape(str(started))}; its finished "
                  "stages are not run again.[/green]")
    _follow_build(ctx, service, str(started), follow=True)


@build_interrupted.command('delete')
@click.argument('build_id')
@pass_context
def build_interrupted_delete(ctx: FrameworkContext, build_id: str):
    """Delete what an interrupted build left, after you confirm its list in a terminal"""
    from orchestrator.Core import interrupted_build
    from orchestrator.Core.deletion import PlanChanged, size_text
    engine, cache, state = _interrupted_context(ctx)
    item = interrupted_build.kept_build(cache, build_id)
    if item is None:
        console.print(f"No interrupted build {escape(build_id)} is kept.")
        return
    plan = interrupted_build.deletion_plan(item)
    accepted = confirm_deletion(plan, title=f"What the interrupted build left ({size_text(plan.total_bytes)})",
                                again=f"llm-cli build interrupted delete {build_id}")
    if accepted is None:
        return
    cleanup = getattr(engine, "_cleanup_runner", None)
    try:
        result = interrupted_build.decide(engine, cache, build_id, "delete", "cli", state_dir=state,
                                          accepted=accepted, audit=_cli_audit(ctx),
                                          cleanup=cleanup(_image_of(engine, build_id), item.folder)
                                          if callable(cleanup) else None)
    except (interrupted_build.InterruptedBuildError, PlanChanged, PermissionError, RuntimeError) as e:
        console.print(f"[yellow]{escape(str(e))}[/yellow]")
        return
    _print_deletion_result(result, accepted)


def _image_of(engine, build_id: str):
    """The image an interrupted build ran in (the clean-up container uses it): its recorded toolchain image."""
    from orchestrator.Core import interrupted_build
    item = interrupted_build.kept_build(Path(engine.cache_dir), build_id)
    config = interrupted_build.read_config(item.folder) if item is not None else None
    return (config or {}).get("toolchain_image") or None


def _ask_interrupted(ctx: FrameworkContext, request_id: str) -> None:
    """At a terminal, after a build of this request stopped with finished stages kept: continue it, or delete what
    it left? Without a terminal nothing is asked (llm-cli build interrupted shows it later)."""
    from orchestrator.Core import interrupted_build
    if not _interactive():
        return
    engine = ctx.build_engine or getattr(getattr(ctx, "orchestrator", None), "build_engine", None)
    if engine is None:
        return
    for item in interrupted_build.kept_builds(Path(engine.cache_dir)):
        if item.request_id != request_id:
            continue
        console.print(f"[yellow]{escape(interrupted_build.QUESTION.format(done=item.done_text()))}[/yellow]")
        answer = click.prompt("Continue, delete, or later?", type=click.Choice(["continue", "delete", "later"]),
                              default="later")
        if answer == "continue":
            ctx_obj = click.get_current_context()
            ctx_obj.invoke(build_interrupted_continue, build_id=item.build_id)
        elif answer == "delete":
            click.get_current_context().invoke(build_interrupted_delete, build_id=item.build_id)


@build.command('save')
@click.argument('artifact')
@click.option('--to', 'destination', help="Folder to save it to (default: the output folder; at a terminal you are "
                                          "asked)")
@pass_context
def build_save(ctx: FrameworkContext, artifact: str, destination: Optional[str]):
    """Save a finished build that waits in the framework's build folder (the GUI's Save...): ARTIFACT is its folder
    as 'llm-cli deploy list-artifacts' shows it, its full path, or its id. On the same disk it is moved; onto
    another disk every file is copied and checked by sha256 before the build folder's copy is removed."""
    from orchestrator.Core.artifact_output import (BUILDS, DestinationRefused, build_folder, list_artifacts,
                                                   output_folder, save_artifact)
    from orchestrator.Core.build_service import artifact_id
    from orchestrator.Core.deletion import size_text
    ctx.require_framework()
    fm = ctx.framework_manager
    waiting = [a for a in list_artifacts(fm) if a.where == BUILDS]
    given = Path(artifact).expanduser()
    match = next((a for a in waiting if artifact in (a.label, a.label.split(":", 1)[1], artifact_id(a.key))
                  or (given.is_absolute() and os.path.realpath(given) == os.path.realpath(a.path))), None)
    if match is None:
        console.print(f"[red]No finished build '{escape(artifact)}' waits in the framework's build folder "
                      f"({escape(str(build_folder(fm)))}).[/red] 'llm-cli deploy list-artifacts' lists them.")
        sys.exit(2)
    if destination is None:
        destination = str(output_folder(fm))
        if _interactive():
            destination = click.prompt("Save it to", default=destination, show_default=True)
    try:
        result = save_artifact(fm, match.path, destination, create=True)
    except DestinationRefused as e:
        console.print(f"[red]{escape(str(e))}[/red] {escape(e.next)}")
        sys.exit(1)
    how = "moved on the same disk, nothing copied" if result.renamed else \
        "every copy checked against its original by sha256; not everything could be copied, so the build folder's " \
        "copy stays" if result.kept else \
        "every copy checked against its original by sha256, then the build folder's copy removed"
    console.print(f"[green]Saved: {escape(str(result.folder))} ({result.files} files, {size_text(result.bytes)}; "
                  f"{how}).[/green]")
    if result.zip is not None:
        console.print(f"Golden ZIP: {escape(str(result.zip))}")
    for note in result.notes:
        console.print(f"[yellow]{escape(note)}[/yellow]")


@build.command('preflight')
@click.option('--target', '-t', required=True, help='Target id or folder name in targets/ (llm-cli targets list)')
@click.option('--format', '-f', default='gguf', show_default=True, help='Target format, one the target builds')
@click.option('--board', '-b', help='Board within the target family, e.g. rk3588, rk3566')
@click.option('--probe', 'probe', default=None, metavar='ID',
              help="The board's hardware probe by its id ('llm-cli device list'); default: the newest stored probe "
                   "of a board of this SoC")
@click.option('--gpu/--no-gpu', default=False, help='Check a GPU build (this computer\'s NVIDIA driver)')
@click.option('--model', '-m', default=None,
              help="The model (Hugging Face id or local path): with it the memory estimate of the model at the "
                   "quantization against the board's memory is shown too")
@click.option('--quantization', '-q', default=None,
              help="The quantization for the memory estimate (default: the board's default type)")
@click.option('--tensor-type', 'tensor_types', multiple=True, metavar='PATTERN=TYPE',
              help="Per-tensor types the memory estimate counts (as build start --tensor-type)")
@click.option('--toolkit', default=None, metavar='LINE',
              help="The version line of the format's toolkit where the target offers more than one, e.g. 1.x for "
                   "rkllm on a board whose runtime is 1.x (a model runs only with a runtime of its own line). "
                   "Default: the newest line")
@click.option('--json', 'as_json', is_flag=True, help='Machine-readable output')
@pass_context
def build_preflight(ctx: FrameworkContext, target: str, format: str, board: Optional[str], probe: Optional[str],
                    gpu: bool, as_json: bool, model: Optional[str] = None, quantization: Optional[str] = None,
                    tensor_types: Tuple[str, ...] = (), toolkit: Optional[str] = None):
    """The pre-flight check of a build, without starting anything: compares the hardware probes with what the build
    needs (for a GPU build this computer's NVIDIA driver with the CUDA version of the target's GPU image; for an NPU
    format the board's NPU driver and runtime with the target's toolkit) and says what stops the build, what is only a
    warning, and what could not be compared. `build start` runs the same check. Exit code 0 passed or warnings only, 1
    the build would stop, 2 an invalid request. With --model the memory estimate of the model at the quantization
    against the board's memory is shown as well, and the check of this computer's disk and memory before the build
    (warnings only, they never change the exit code)"""
    import json as _json
    from orchestrator.Core.build_service import BuildServiceError
    ctx.require_framework()
    service = _build_service(ctx)
    try:
        result = service.preflight_for(target, format, board, probe, gpu, quantization=quantization,
                                       toolkit=toolkit)
        request = service.validate(service.request_in(model=model, target=target, format=format, board=board,
                                                      quantization=quantization, use_gpu=gpu, probe=probe,
                                                      tensor_types=list(tensor_types) or None,
                                                      toolkit=toolkit or None),
                                   local_paths=True) if model else None
    except BuildServiceError as e:
        for problem in getattr(e, "problems", None) or [str(e)]:
            console.print(f"[red]{escape(problem)}[/red]")
        sys.exit(2)
    if as_json:
        out = result.as_dict()
        if request is not None:
            try:
                est = service.memory_estimate(request)
            except Exception:  # noqa: BLE001 - not made: left out
                est = None
            out["memory_estimate"] = {**est.as_dict(), "text": est.text()} if est is not None else None
            try:
                check = service.resource_check(request)
                out["resources"] = {**check.as_dict(), "lines": check.lines()}
            except Exception:  # noqa: BLE001 - not made: left out
                out["resources"] = None
        click.echo(_json.dumps(out, indent=2))
    else:
        _print_preflight(result)
        if request is not None:
            _print_memory_estimate(service, request)
            _print_resources(service, request)
    sys.exit(1 if result.stopped else 0)


@build.group('tune')
def build_tune():
    """Auto-Tuning: measure which quantization of a model gives the best quality that fits a board"""
    pass


def _tune_lines(lines) -> None:
    for line in lines:
        console.print(escape(str(line)))


@build_tune.command('start')
@click.option('--model', '-m', required=True, help='Model name (HuggingFace) or local path')
@click.option('--target', '-t', required=True, help="Target id or folder name in targets/ (llm-cli targets list)")
@click.option('--board', '-b', help="Board within the target family; its profile's recommended types are the "
                                    "candidates, and its memory decides which fit")
@click.option('--probe', 'probe', default=None, metavar='ID',
              help="The board's hardware probe by its id ('llm-cli device list'): its memory instead of the most "
                   "memory the board comes with")
@click.option('--type', 'types', multiple=True, metavar='TYPE',
              help="A type to measure as well (repeatable), whatever the memory estimate says; nothing is refused")
@click.option('--imatrix', 'imatrix', type=click.Choice(['auto', 'both']), default='auto', show_default=True,
              help="auto: types below 5 bits per weight with the importance matrix (as a build makes them); both: "
                   "those types with and without it")
@click.option('--candidate', 'candidates', multiple=True, metavar='TYPE+PATTERN=TYPE,...',
              help="A per-tensor recipe to measure as well (repeatable), e.g. Q4_K_M+ffn_down=q6_k,attn_v=q8_0: "
                   "llama-quantize's per-tensor types, measured like every type; 'build tune build --type LABEL' "
                   "builds it with them")
@click.option('--chunks', type=click.IntRange(4, 48), default=16, show_default=True,
              help='Chunks of the evaluation text (more: a smaller uncertainty, a longer run, a larger logits file)')
@click.option('--ctx', 'ctx_size', type=click.Choice(['256', '512', '1024']), default='512', show_default=True,
              help='Tokens per chunk')
@click.option('--yes', '-y', is_flag=True, help='Start without asking (at a terminal you are asked after the plan)')
@click.option('--follow', '-F', is_flag=True, help='Show the progress while it runs')
@pass_context
def tune_start(ctx: FrameworkContext, model: str, target: str, board: Optional[str], probe: Optional[str],
               types: Tuple[str, ...], imatrix: str, chunks: int, ctx_size: str, yes: bool, follow: bool,
               candidates: Tuple[str, ...] = ()):
    """Measure the candidate types of MODEL for a board: each is quantized as a build makes it and compared with the
    original model (F16, or Q8_0 when the F16 does not fit this computer's memory) by the KL divergence and the top-1
    agreement on a fixed evaluation text, in the build image, without network. The run is one build (Cancel with
    Ctrl+C, it continues like an interrupted build); its report recommends the best type that fits the board."""
    from orchestrator.Core.build_service import BuildService, BuildServiceError, PreflightStopped
    from orchestrator.Core.disk_plan import InsufficientSpace
    from orchestrator.Core.tuning import TuningError, report_lines
    ctx.require_framework()
    service = _build_service(ctx)
    try:
        request = BuildService.request_in(model=model, target=target, format="gguf", board=board, probe=probe)
        plan, _req = service.plan_tuning(request, types=list(types), imatrix=imatrix, chunks=chunks,
                                         ctx=int(ctx_size), local_paths=True, recipes=list(candidates))
    except (TuningError, BuildServiceError) as e:
        console.print(f"[red]{escape(str(e))}[/red]")
        nxt = getattr(e, "next", "")
        if nxt:
            console.print(escape(nxt))
        sys.exit(2)
    console.print(f"[bold]Auto-Tuning of {escape(plan.model)} for {escape(plan.board or plan.target)}[/bold]")
    _tune_lines(plan.lines())
    if not yes and _interactive() and not click.confirm("Start the tuning run?", default=True):
        console.print("Nothing was started.")
        return
    try:
        handle = service.start_tuning(request, plan=plan, local_paths=True)
    except PreflightStopped as e:
        console.print(f"[red]{escape(str(e))}[/red]")
        sys.exit(1)
    except (InsufficientSpace, BuildServiceError, TuningError) as e:
        console.print(f"[red]{escape(str(e))}[/red]")
        sys.exit(1)
    console.print(f"Tuning request {handle.request_id} queued.")
    _follow_build(ctx, service, handle.request_id, follow=follow)
    try:
        _tune_lines(report_lines(service.tuning_report("latest")["report"]))
    except BuildServiceError:
        pass


@build_tune.command('list')
@click.option('--json', 'as_json', is_flag=True, help='Machine-readable output')
@pass_context
def tune_list(ctx: FrameworkContext, as_json: bool):
    """The finished tuning runs, newest first, with their recommendation."""
    ctx.require_framework()
    reports = _build_service(ctx).tuning_reports()
    if as_json:
        click.echo(json.dumps([{"id": r["id"], "label": r["label"], "model": r["report"].get("model"),
                                "board": r["report"].get("board"), "created": r["report"].get("created"),
                                "recommendation": (r["report"].get("recommendation") or {}).get("label")}
                               for r in reports], indent=2))
        return
    if not reports:
        console.print("No tuning run yet: llm-cli build tune start --model MODEL --target TARGET --board BOARD")
        return
    for r in reports:
        rec = (r["report"].get("recommendation") or {}).get("label") or "no recommendation"
        console.print(f"{r['id']}  {escape(str(r['report'].get('model')))} for "
                      f"{escape(str(r['report'].get('board') or r['report'].get('target')))}: {escape(rec)} "
                      f"({escape(str(r['report'].get('created') or ''))})")


@build_tune.command('show')
@click.argument('run', default='latest')
@click.option('--json', 'as_json', is_flag=True, help='The report as JSON (with the measured board speeds)')
@pass_context
def tune_show(ctx: FrameworkContext, run: str, as_json: bool):
    """A tuning run's report (RUN: its id from 'llm-cli build tune list', default the latest): per type the size, the
    memory estimate, the KL divergence, the top-1 agreement and the tokens/s measured on the board, and the
    recommendation."""
    from orchestrator.Core.build_service import BuildServiceError
    from orchestrator.Core.tuning import report_lines
    ctx.require_framework()
    try:
        found = _build_service(ctx).tuning_report(run)
    except BuildServiceError as e:
        console.print(f"[red]{escape(str(e))}[/red]")
        sys.exit(2)
    if as_json:
        click.echo(json.dumps(found["report"], indent=2, ensure_ascii=False))
        return
    _tune_lines(report_lines(found["report"]))


@build_tune.command('build')
@click.argument('run', default='latest')
@click.option('--type', 'label', default=None, metavar='LABEL',
              help="A measured candidate other than the recommended one, as the report names it (e.g. Q5_K_M or "
                   "Q4_K_M-imatrix)")
@click.option('--follow', '-F', is_flag=True, help='Show the progress while it runs')
@pass_context
def tune_build(ctx: FrameworkContext, run: str, label: Optional[str], follow: bool):
    """Build a tuning run's recommended type (or --type): the normal build of that type and importance-matrix
    choice; its build_info.json names the tuning run, and 'llm-cli zoo export recipe BUILD_FOLDER' makes it a
    recipe."""
    from orchestrator.Core.build_service import BuildServiceError, PreflightStopped
    from orchestrator.Core.tuning import TuningError
    ctx.require_framework()
    service = _build_service(ctx)
    try:
        handle = service.build_tuned(run, label, local_paths=True)
    except (TuningError, BuildServiceError, PreflightStopped) as e:
        console.print(f"[red]{escape(str(e))}[/red]")
        sys.exit(2)
    console.print(f"Build request {handle.request_id} queued.")
    _follow_build(ctx, service, handle.request_id, follow=follow)


@build.command('status')
@click.argument('request_id', required=False)
@click.option('--all', '-a', is_flag=True, help=f'Show every kept build (default: the {STATUS_ROWS} newest)')
@click.option('--wait', 'wait', type=click.FloatRange(min=0), default=None, metavar='SECONDS',
              help='With REQUEST_ID: wait at most SECONDS until the build has ended, then say how it ended. Exit code '
                   '0 done, 1 failed (also stopped at the soft cap or the idle timeout), 2 cancelled, 3 still running '
                   'when the wait ended')
@pass_context
def build_status(ctx: FrameworkContext, request_id: Optional[str], all: bool, wait: Optional[float] = None):
    """Status of builds, including those the GUI, the MCP server or another CLI call started (the shared build state
    in the per-user folder, and the build records in the cache folder). REQUEST_ID: a request id (req_...) or a
    build id. With --wait the command ends on the build's end record (its end reason), never on a guess."""
    from orchestrator.Core.build_history import client_proposals, read_history
    config, resolve = _settings(ctx)
    history = read_history(config, resolve)  # the one query (the GUI's Build History reads it too)
    if history.problem:
        console.print(f"[red]{escape(history.problem)}[/red]")
        sys.exit(1)
    folder = history.place
    if request_id and wait is not None:
        from orchestrator.Core.build_end import EXIT_STILL_RUNNING, exit_code
        reason = _wait_for_end(config, resolve, request_id, wait)
        history = read_history(config, resolve)
        details = history.details(request_id)
        if details is None:
            console.print(f"[red]{escape(history.problem)}[/red]" if history.problem else
                          f"[red]Build '{escape(request_id)}' not found in {escape(history.place)}.[/red]")
            sys.exit(1)
        if details.request is not None:
            _print_request_summary(details.request)
        for record in details.attempts:
            _print_build_record(record)
        if reason is None:
            console.print(f"[yellow]Build {escape(request_id)} is still running after {wait:g} s.[/yellow]")
            sys.exit(EXIT_STILL_RUNNING)
        _say_end(reason)
        sys.exit(exit_code(reason))
    if request_id:
        details = history.details(request_id)
        if details is None:
            console.print(f"[red]Build '{escape(request_id)}' not found in {escape(str(folder))}.[/red]")
            sys.exit(1)
        if details.request is not None:
            _print_request_summary(details.request)
        for record in details.attempts:  # attempts in order
            _print_build_record(record)
        for rid in details.proposal_requests:
            _print_client_proposals(client_proposals(config, rid))
        return
    rows = history.rows()
    if not rows:
        console.print(f"[yellow]No builds found in {escape(str(folder))}.[/yellow]")
        return
    shown = rows if all else rows[:STATUS_ROWS]
    table = Table(title="Builds")
    columns = ("request", "build", "status", "progress", "target", "format", "quantization", "model", "started",
               "where")
    for column in ("Request", "Build", "Status", "Progress", "Target", "Format", "Quantization", "Model",
                   "Started", "Where"):
        table.add_column(column)
    for row in shown:
        values = row.values()
        table.add_row(*(values[c] if c == "progress" else escape(values[c]) for c in columns))
    console.print(table)
    if len(rows) > len(shown):
        console.print(f"{len(rows) - len(shown)} older builds: llm-cli build status --all")
    proposed = sorted({p.request_id for p in client_proposals(config)})
    if proposed:
        console.print(f"[magenta]AI clients proposed fixes for {len(proposed)} failed build(s): "
                      f"llm-cli build status {escape(proposed[-1])}[/magenta]")


def _wait_for_end(config, resolve, request_id: str, seconds: float, poll: float = 1.0) -> Optional[str]:
    """Waits at most `seconds` for the request's end reason in the shared build state (any process's build: the
    summary, else its newest build record), and returns it; None while it still runs."""
    from orchestrator.Core.build_history import end_of, read_history
    deadline = time.monotonic() + seconds
    while True:
        details = read_history(config, resolve).details(request_id)
        if details is not None:
            found = end_of(details.request) if details.request is not None else None
            if found is None and details.attempts and details.request is None:
                found = end_of(details.attempts[-1])
            if found is not None:
                return found
        if time.monotonic() >= deadline:
            return None
        _pause(min(poll, max(0.0, deadline - time.monotonic())))


# The CLI's labels of the fields build_history lists (the GUI labels them in the person's language).
_BUILD_FIELD_LABELS = {"request": "Request", "build": "Build", "status": "Status", "end": "End", "stage": "Stage",
                       "progress": "Progress", "model": "Model", "target": "Target", "board": "Board",
                       "format": "Format", "quantization": "Quantization", "optimization": "Optimization",
                       "owner": "Started by", "where": "Where", "started": "Started", "ended": "Ended",
                       "output": "Output", "statistics": "Statistics", "process": "Process", "error": "Error"}


def _print_request_summary(r: dict) -> None:
    from orchestrator.Core.build_history import request_rows
    for name, value in request_rows(r):
        if name == "owner":
            value = value or "the person"
        if value not in (None, ""):
            console.print(f"[bold]{_BUILD_FIELD_LABELS[name]}:[/bold] {escape(_printable(str(value)))}")
    for error in r.get("errors") or []:
        console.print(f"[bold]Error:[/bold] {escape(_printable(str(error)))}")
    if r.get("status") == "interrupted":
        console.print("[yellow]The process that ran this request has ended before it finished.[/yellow]")
    elif r.get("awaiting_decision"):
        program = escape(_printable(str(r.get('program'))))
        console.print(f"[yellow]Waits for a decision on a self-healing proposal in the {program}"
                      " that started it.[/yellow]")
    console.print("")


def _print_client_proposals(proposals: list) -> None:
    """Who proposed each fix, marked as AI-generated; the texts are the AI's and are printed as plain text."""
    from orchestrator.utils.untrusted import sanitize_untrusted

    def text(value) -> str:  # invisible characters and control characters out (_printable), markup escaped
        return escape(_printable(sanitize_untrusted(str(value), 2000)))

    for p in proposals:
        console.print(f"[bold magenta]Fix proposal {escape(_printable(p.proposal_id))} (AI-generated), proposed by "
                      f"{text(p.who())}[/bold magenta]")
        console.print(f"  Summary: {text(p.summary)}")
        if p.root_cause:
            console.print(f"  Cause: {text(p.root_cause)}")
        from orchestrator.Core.self_healing_manager import scope_text
        console.print(f"  Manual step ({escape(_printable(scope_text(p.where)))}, not run by the framework): "
                      f"[italic]{text(p.manual_step)}[/italic]")
        console.print(f"  Confidence: {p.confidence:.0%}" + (f", {escape(_printable(p.created))}" if p.created
                                                                else ""))
        console.print("")



# --- build image: the build container image (DESIGN round 36) ---------------------------------------------------

@build.group('image')
def build_image_group():
    """The build container image: the Docker image with a target's toolchain (not the package that goes to the
    board). Offline plan, build sources in your own network, export to and import from a checked file."""
    pass


def _image_framework(ctx: FrameworkContext):
    ctx.require_framework()
    return ctx.framework_manager


@build_image_group.command('plan')
@click.argument('target')
@click.option('--gpu', is_flag=True, help='The GPU variant of the target (its Dockerfile.gpu)')
@click.option('--json', 'as_json', is_flag=True, help='Machine-readable output (labels only, as an AI reads it)')
@pass_context
def build_image_plan(ctx: FrameworkContext, target: str, gpu: bool, as_json: bool):
    """Shows whether an offline build can make TARGET's build container image: every source it needs (base images,
    llama.cpp, apt, pip, other downloads) and whether it is on this computer or in your own network, by the one
    locality rule. Nothing is pulled, fetched or built."""
    from orchestrator.Core import build_image
    fm = _image_framework(ctx)
    try:
        plan = build_image.target_plan(fm, target, gpu=gpu)
        images = build_image.target_images(build_image.docker_client(fm, getattr(
            getattr(fm, "orchestrator", None), "build_engine", None)), target)
    except build_image.ImageTransferError as e:
        console.print(f"[red]{escape(str(e))}[/red] {escape(e.next)}")
        sys.exit(2)
    if as_json:
        click.echo(json.dumps({"target": target, "images_here": len(images), **plan.ai()}, indent=2))
        return
    from orchestrator.Core.deletion import size_text
    console.print(f"[bold]Build container images of {escape(target)} on this computer:[/bold] "
                  + (", ".join(escape(", ".join(i.tags) or i.image_id[:19]) + f" ({size_text(i.size)})"
                               for i in images) or "none"))
    head = ("[green]An offline build can make this image: every source is on this computer or in your own "
            "network.[/green]" if plan.ready else
            f"[yellow]An offline build cannot make this image yet; {len(plan.missing)} source(s) are not "
            "local:[/yellow]")
    console.print(head)
    for line in plan.lines(person=True):
        console.print("  - " + escape(line))
    if not plan.ready:
        console.print("Set the build sources with 'llm-cli build image sources', or bring a build container image "
                      "exported on another computer with 'llm-cli build image import FILE'.")


@build_image_group.command('sources')
@click.option('--apt-mirror', default=None, help='apt mirror in your own network (http or https; "" clears it)')
@click.option('--apt-proxy', default=None, help='apt cache proxy in your own network, e.g. apt-cacher-ng ("" clears)')
@click.option('--pip-index', default=None, help='pip index in your own network, a PyPI mirror ("" clears it)')
@pass_context
def build_image_sources(ctx: FrameworkContext, apt_mirror: Optional[str], apt_proxy: Optional[str],
                        pip_index: Optional[str]):
    """Shows or sets the build sources in your own network that an offline build of a build container image may
    fetch apt and pip packages through. Only you set them (an AI cannot); every offline build judges each one again by
    the locality rule."""
    from orchestrator.Core.local_network import LocalNetworkError, build_sources, check, set_build_source
    config, _resolve = _settings(ctx)
    given = {"build_apt_mirror": apt_mirror, "build_apt_proxy": apt_proxy, "build_pip_index": pip_index}
    try:
        for key, value in given.items():
            if value is not None:
                set_build_source(config, key, value)
                console.print(f"[green]{key} {'cleared' if not value.strip() else 'saved'}.[/green]")
    except LocalNetworkError as e:
        console.print(f"[red]{escape(str(e))}[/red]")
        sys.exit(2)
    for key, value in build_sources(config).items():
        if not value:
            console.print(f"{key}: not set")
            continue
        verdict = check(config, value)
        state = "[green]local[/green]" if verdict.local else "[yellow]NOT local[/yellow]"
        console.print(f"{key}: {escape(value)} - {state} ({escape(verdict.why())})")


@build_image_group.command('layer')
@click.option('--toolbox', type=click.Choice(['build', 'build-rust', 'fetch']), default=None,
              help="How the runtime layer's static busybox and setpriv are made once: 'build' (default, from pinned "
                   "sources, util-linux setpriv), 'build-rust' (from pinned sources, the framework's own Rust "
                   "llmcf-setpriv) or 'fetch' (pinned prebuilt files; setpriv only as llmcf-setpriv from a release of "
                   "this project). Only you set it (an AI cannot)")
@pass_context
def build_image_layer(ctx: FrameworkContext, toolbox: Optional[str]):
    """Shows the framework's runtime layer that every build container runs (its stage runner, the stage account's
    helper and its static tools): whether it matches the shipped copy, how its tools were made, and whether this
    computer protects the end folder of a build. With --toolbox it sets how the tools are made."""
    from orchestrator.Core import runtime_layer
    config, resolve = _settings(ctx)
    if toolbox is not None:
        runtime_layer.set_toolbox_way(config, toolbox)
        console.print(f"[green]runtime_layer_toolbox set to {toolbox}.[/green] A toolbox made before stays until "
                      "it is made again; the next build without one uses this way.")
    status = runtime_layer.layer_status(runtime_layer.cache_dir_of(config, resolve), config)
    colour = "green" if status["verdict"] in ("intact", "missing", "earlier") else "red"
    console.print(f"[{colour}]{escape(status['text'])}[/{colour}]")
    made = (f" (the tools here were made: {status['toolbox_made']}, setpriv: {status['toolbox_setpriv']})"
            if status["toolbox_setpriv"] else f" (the tools here were made: {status['toolbox_made']})"
            if status["toolbox_made"] else " (no tools made yet)")
    console.print(f"Toolbox way: {status['toolbox_way']}" + made)
    if status["toolbox_way"] == "fetch" and not status["fetch_ready"]:
        console.print(f"[yellow]{escape(runtime_layer.prebuilt_missing())}[/yellow]")
    console.print(escape(runtime_layer.end_text(status["end_folder"] == "protected")))


@build_image_group.command('export')
@click.argument('target')
@click.option('--to', 'dest', required=True, type=click.Path(dir_okay=False, path_type=Path),
              help='The file to write (a new file; its sha256 goes into FILE.sha256 next to it)')
@click.option('--image', default=None, help='Which image of the target (a tag or id; default: the newest)')
@pass_context
def build_image_export(ctx: FrameworkContext, target: str, dest: Path, image: Optional[str]):
    """Saves TARGET's build container image into a file with its sha256 file, for another offline computer
    (docker save). Nothing on this computer changes."""
    from orchestrator.Core import build_image
    from orchestrator.Core.deletion import size_text
    fm = _image_framework(ctx)
    try:
        result = build_image.export_image(fm, target, dest, actor="cli", image=image)
    except build_image.ImageTransferError as e:
        console.print(f"[red]{escape(str(e))}[/red] {escape(e.next)}")
        sys.exit(1)
    console.print(f"[green]Exported {escape(', '.join(result.image.tags) or result.image.image_id[:19])} to "
                  f"{escape(str(result.file))}[/green] ({size_text(result.bytes)}); sha256 {result.sha256} in "
                  f"{escape(result.sidecar.name)}.")
    console.print("On the other computer: llm-cli build image import " + escape(result.file.name))


@build_image_group.command('import')
@click.argument('file', type=click.Path(exists=True, dir_okay=False, path_type=Path))
@click.option('--sha256', 'digest', default=None, help='The file\'s sha256 (default: FILE.sha256 next to it)')
@click.option('--target', default=None, help='Refuse the file unless its image is for this target')
@click.option('--yes', is_flag=True, help='Do not ask before loading the image')
@pass_context
def build_image_import(ctx: FrameworkContext, file: Path, digest: Optional[str], target: Optional[str], yes: bool):
    """Loads a build container image from FILE (docker load or podman load) after checking it against its sha256
    and its labels: only an image a build of its target here would use is loaded; any mismatch loads nothing."""
    from orchestrator.Core import build_image
    fm = _image_framework(ctx)
    if not yes and not click.confirm(f"Load the build container image from {file} into Docker after checking it?",
                                     default=False):
        console.print("Nothing was loaded.")
        return
    try:
        result = build_image.import_image(fm, file, actor="cli", sha256=digest, target=target)
    except build_image.ImageTransferError as e:
        console.print(f"[red]{escape(str(e))}[/red] {escape(e.next)}")
        sys.exit(1)
    console.print(f"[green]Loaded the build container image of {escape(result.target)}[/green] "
                  f"({escape(', '.join(result.images) or 'no tag')}); sha256 {result.sha256[:12]}... checked. "
                  "Offline builds of this target with these settings use it.")


# --- build preload: the build's preload for a computer without a network (Core/build_preload.py) ---------------

@build.group('preload')
def build_preload_group():
    """The build's preload for a computer without any network: preload scripts for exactly the sources an offline
    build of a target lacks (base images, llama.cpp, the build image's Python and distribution packages, pinned
    downloads, files taken from source images), run on a computer with a network, and the archive they write taken in
    as local sources; also the sources of the runtime layer's tools when this computer has none."""
    pass


def _print_written(written) -> None:
    console.print(f"[green]Wrote {escape(written.scripts[0].name)} and {escape(written.scripts[1].name)}[/green] into "
                  f"{escape(str(written.folder))}.")
    console.print(f"They fetch: {escape(written.what)}.")
    for item in written.not_covered:
        console.print(f"[yellow]Not in the preload (provide it otherwise):[/yellow] {escape(item)}")


def _take_preload(fm, target: str, archive: str, sha256: str = "") -> None:
    """Checks and takes in the build's preload `archive` for `target`; exit 1 with the reason when it is refused."""
    from orchestrator.Core.build_preload import PreloadProblem, take_in
    try:
        taken = take_in(fm, target, Path(archive), actor="cli", sha256=sha256,
                        log=lambda text: console.print(escape(text)))
    except PreloadProblem as e:
        console.print(f"[red]{escape(str(e))}[/red] {escape(e.next)}")
        sys.exit(1)
    for line in taken.lines():
        console.print(escape(line))


@build_preload_group.command('write')
@click.argument('target')
@click.option('--gpu', is_flag=True, help='The GPU variant of the target (its Dockerfile.gpu)')
@pass_context
def build_preload_write(ctx: FrameworkContext, target: str, gpu: bool):
    """Writes preload.sh and preload.ps1 for what an offline build of TARGET's build container image lacks (the
    offline plan's missing sources) and, when this computer has neither the runtime layer's tools nor their sources,
    those sources too, into llmcf-preload-scripts/build-TARGET of your state folder. Run one on a computer with a
    network; it writes an archive to bring back (llm-cli build preload take FILE)."""
    from orchestrator.Core import build_image
    from orchestrator.Core.build_preload import PreloadProblem, write
    from orchestrator.Core.toolbox_preload import missing_for
    fm = _image_framework(ctx)
    try:
        plan = build_image.target_plan(fm, target, gpu=gpu)
        if plan.ready and not missing_for(fm):
            console.print("Nothing is missing: an offline build can make this image from local sources.")
            return
        _print_written(write(fm, target, gpu=gpu, plan=plan))
    except (PreloadProblem, build_image.ImageTransferError) as e:
        console.print(f"[red]{escape(str(e))}[/red] {escape(getattr(e, 'next', ''))}")
        sys.exit(2)


@build_preload_group.command('take')
@click.argument('archive', type=click.Path(exists=True, dir_okay=False))
@click.option('--target', '-t', required=True, help='The target the preload was written for')
@click.option('--sha256', 'digest', default='', help="The archive's sha256 the preload script printed (checked)")
@pass_context
def build_preload_take(ctx: FrameworkContext, archive: str, target: str, digest: str):
    """Checks the build's preload ARCHIVE (paths inside its folder, no links, SHA256SUMS, a recipe written on this
    computer, the image names and pins, the distribution packages against the signed package lists with the pinned
    archive keys) and takes it in: base images loaded into the container engine, llama.cpp into the source store, the
    build image's Python and distribution packages, downloads and taken files kept for offline builds."""
    _take_preload(_image_framework(ctx), target, archive, digest)


# --- build source-image: the vendor's and community's images a target takes files from (Core/build_preload.py) ------

@build.group('source-image')
def build_source_image_group():
    """The source images a target takes files from (template_variables.source_images): images in a registry pinned by
    digest, and images published only as a file (a docker save or OCI image layout archive) pinned by the file's
    sha256, which you give with `take`. Each is read without running it; only the named files are kept."""
    pass


@build_source_image_group.command('list')
@click.option('--target', '-t', required=True, help='The target whose source images are shown')
@pass_context
def build_source_image_list(ctx: FrameworkContext, target: str):
    """Shows TARGET's source images, how each is named (registry digest or the file's sha256) and how many of its files
    are in your cache."""
    from orchestrator.Core.build_preload import PreloadProblem, source_images_of
    try:
        rows = source_images_of(_image_framework(ctx), target)
    except PreloadProblem as e:
        console.print(f"[red]{escape(str(e))}[/red] {escape(e.next)}")
        sys.exit(2)
    if not rows:
        console.print(f"The target {escape(target)} names no source images.")
        return
    for row in rows:
        how = (f"published as a file, sha256 {row['pin']}" if row["kind"] == "file"
               else "in a registry, pinned by digest")
        console.print(f"{escape(row['label'])}: {how}; {row['platform']}; {row['cached']} of {row['files']} file(s) "
                      "in your cache" + (f"; licence {escape(row['licence_url'])}" if row["licence_url"] else ""))
        if row["kind"] == "file" and row["cached"] < row["files"]:
            console.print(f"  Give the file: llm-cli build source-image take FILE --target {escape(target)}")


@build_source_image_group.command('take')
@click.argument('file', type=click.Path(exists=True, dir_okay=False))
@click.option('--target', '-t', required=True, help='The target that names the image file')
@pass_context
def build_source_image_take(ctx: FrameworkContext, file: str, target: str):
    """Takes the files TARGET names from FILE, an image its vendor publishes only as a file (a docker save or OCI image
    layout archive, also gzip-compressed): FILE's sha256 must be one the target names; then the image of the platform
    is read with every layer checked against its digest and the config's diff_ids, whiteouts honoured, and only the
    named files are kept in your cache. Nothing is loaded into the container engine or run, and FILE is not kept."""
    from orchestrator.Core.build_preload import PreloadProblem, image_file_in
    try:
        taken = image_file_in(_image_framework(ctx), target, Path(file), log=lambda text: console.print(escape(text)))
    except PreloadProblem as e:
        console.print(f"[red]{escape(str(e))}[/red] {escape(e.next)}")
        sys.exit(1)
    for line in taken.lines():
        console.print(escape(line))


def _preload_steps(written) -> List[str]:
    """The person's steps after the build's preload scripts were written (a run without a terminal prints them)."""
    return [f"On a computer with a network (Python 3 with pip; git for llama.cpp), run {written.scripts[0].name} "
            f"(Linux, macOS) or {written.scripts[1].name} (Windows) from {written.folder}; they need nothing else of "
            "llmcf.",
            "Carry the archive it writes (llmcf-preload-build-...tar.gz) to this computer.",
            f"Give its path when the build asks, or: llm-cli build start ... --preload FILE, or llm-cli build preload "
            f"take FILE --target {written.folder.name[len('build-'):]}."]


def _offline_preload(ctx: FrameworkContext, target: str, gpu: bool, preload: Optional[str]) -> None:
    """Before an offline build: when its build container image is not here and sources are missing, the build's
    preload. --preload FILE is taken in; at a terminal the scripts are written and the path of the archive is asked
    (empty: nothing starts); without a terminal the scripts are written and the run stops with the steps (exit 2)."""
    from orchestrator.Core import build_preload
    fm = ctx.framework_manager
    if preload:
        _take_preload(fm, target, preload)
        return
    try:
        plan = build_preload.needed(fm, target, gpu=gpu)
    except Exception:  # noqa: BLE001 - not to be told here: the build checks again itself
        return
    if plan is None:
        return
    try:
        written = build_preload.write(fm, target, gpu=gpu, plan=plan)
    except build_preload.PreloadProblem as e:   # nothing a preload brings: the build's own stop names the rest
        console.print(f"[yellow]{escape(str(e))}[/yellow]")
        return
    console.print("[yellow]Offline mode: an offline build of this target lacks sources (its build container image's, "
                  "or the runtime layer's tools').[/yellow]")
    _print_written(written)
    if not _interactive():
        for number, step in enumerate(_preload_steps(written), 1):
            console.print(f"{number}. {escape(step)}")
        console.print("Nothing was started.")
        sys.exit(2)
    console.print("Run one of them on a computer with a network and bring the archive here.")
    answer = click.prompt("Path of the archive (Enter without a path: stop)", default="", show_default=False)
    if not answer.strip():
        console.print("Nothing was started.")
        sys.exit(2)
    _take_preload(fm, target, answer.strip())


def _print_build_record(r: dict) -> None:
    from orchestrator.Core.build_history import record_rows
    for name, value in record_rows(r):
        if value not in (None, ""):
            console.print(f"[bold]{_BUILD_FIELD_LABELS[name]}:[/bold] {escape(_printable(str(value)))}")
    if r.get("status") == "interrupted":
        console.print("[yellow]The process that ran this build has ended before the build finished.[/yellow]")
    console.print("")

# ============================================================================
# SECRETS MANAGEMENT COMMANDS (NEU V2.0)
# ============================================================================

@cli.group()
def secrets():
    """Store tokens in the encrypted credential vault (AI provider keys: llm-cli ditto login)"""
    pass

@secrets.command('set')
@click.argument('key')
@click.option('--with-token', is_flag=True,
              help='Read the value from stdin, e.g. printf %s "$TOKEN" | llm-cli secrets set hf_token --with-token')
@click.option('--password', default=None,
              help='Deprecated: a value on the command line ends up in the shell history and the process list; '
                   'use the prompt or --with-token')
@pass_context
def set_secret(ctx: FrameworkContext, key, with_token: bool, password: Optional[str]):
    """Set a secret in the secure store. The value is asked twice without echo, or read from stdin (--with-token).
    AI provider keys: llm-cli ditto login <provider>."""
    if with_token and password is not None:
        _usage("Use either --with-token or --password, not both.")
    if password is not None:
        _say("--password is deprecated: the value is now in your shell history. Use the prompt or --with-token.",
             err=True, fg="yellow")
    ctx.require_framework()
    if not ctx.manager.secrets_manager:
        console.print("[red]SecretsManager not available![/red]")
        sys.exit(1)
    if with_token:
        password = sys.stdin.read().strip()
        if not password:
            _usage("No value on stdin.")
    elif password is None:
        password = click.prompt("Value", hide_input=True, confirmation_prompt=True)

    from orchestrator.Core.secret_entries import SecretNotStored, store_secret
    try:
        stored = store_secret(ctx.manager.secrets_manager, key, password)
    except SecretNotStored:
        console.print(f"[red]Failed to store secret '{escape(key)}'.[/red]")
        sys.exit(1)
    if stored.memory_only:
        # Never let a CI user believe it was saved.
        console.print(f"[yellow]Secret '{escape(key)}' is kept in memory for this run only "
                      "(secret_storage: ephemeral); nothing was saved.[/yellow]")
    else:
        console.print(f"[green]Secret '{escape(key)}' stored in the encrypted credential vault.[/green]")

@secrets.command('list')
@pass_context
def list_secrets(ctx: FrameworkContext):
    """List available secret keys (names only)."""
    ctx.require_framework()
    if not ctx.manager.secrets_manager:
        console.print("[red]SecretsManager not available![/red]")
        sys.exit(1)
        
    from orchestrator.Core.secret_entries import stored_names
    keys = stored_names(ctx.manager.secrets_manager)
    if not keys:
        console.print("[yellow]No secrets found.[/yellow]")
        return
        
    table = Table(title="Secure Storage Registry")
    table.add_column("Key Name", style="cyan")
    table.add_column("Status", style="green")
    for k in keys:
        table.add_row(k, "Encrypted")
    console.print(table)


@secrets.command('move')
@pass_context
def secrets_move(ctx: FrameworkContext):
    """Move your vault (API keys, tokens, sign-ins) into the store service llmcf-store, once you confirm it in a
    terminal; your old vault stays until you delete it"""
    ctx.require_framework()
    if not _run_vault_move_cli(ctx):
        sys.exit(1)


@secrets.command('delete-old')
@pass_context
def secrets_delete_old(ctx: FrameworkContext):
    """Delete the old vault in your own folder after its move into llmcf-store: exactly what you confirm in a
    terminal, to the trash or for good"""
    ctx.require_framework()
    if not _delete_old_copy_cli(ctx, "vault"):
        sys.exit(1)


def _run_vault_move_cli(ctx: FrameworkContext) -> bool:
    """The vault's move into llmcf-store with the person's answers at a terminal (DESIGN round 160, part 3e-3): the yes
    to the move, progress, and the deletion plan of the old vault (the default is no). False when it did not happen
    because of a problem (it says why)."""
    from orchestrator.store_service import vault_move_flow as flow
    fm = ctx.framework_manager
    offer = flow.offer(fm)
    if offer is None:
        console.print(escape(flow.why_not(fm) or "The move is not offered here now."))
        return flow.moved(fm)
    console.print(f"Your vault ({offer.count} secret(s) in {escape(offer.file)}) moves into the store service "
                  "llmcf-store: every secret is handed over with the hosts it may be sent to, then written and read "
                  "back there. After it no program of your account reads a value back; the service uses your keys "
                  "itself. Your old vault stays as it is until you delete it.")
    if not _interactive():
        console.print("[yellow]Nothing was moved: the move needs your answer at a terminal ('llm-cli secrets "
                      "move').[/yellow]")
        return True
    if not click.confirm("Move your vault into llmcf-store now?", default=False):
        flow.decline_at_start()   # not begun at start again
        console.print("Nothing was moved. 'llm-cli secrets move' offers it again.")
        return True
    try:
        with console.status("Moving your vault...") as status:
            marker = flow.run_move(
                fm, lambda phase, done, total: status.update(escape(flow.phase_text(phase, done, total))))
    except (flow.VaultMoveFailed, flow.NoMove) as e:
        console.print(f"[red]Nothing was moved: {escape(str(e))}[/red]")
        return False
    console.print(f"[green]Moved: your vault is kept in llmcf-store now ({marker.get('count', 0)} secret(s) "
                  "checked).[/green]")
    if flow.old_copy_plan(fm) is not None:
        if click.confirm("Look at the deletion plan of your old vault now? (Later: 'llm-cli secrets delete-old')",
                         default=False):
            _delete_old_copy_cli(ctx, "vault")
        else:
            console.print("Your old vault stays in your own folder; 'llm-cli secrets delete-old' offers its deletion "
                          "at any time.")
    return True

# ============================================================================
# DEPLOYMENT COMMANDS (NEU V2.0)
# ============================================================================

# ============================================================================
# TOOLS & PERMISSIONS (shared by Ditto and the MCP server)
# ============================================================================

@cli.group()
def tools():
    """Framework tools, their permissions and the audit log"""
    pass


def _tool_registry(ctx: FrameworkContext):
    ctx.require_framework()
    registry = getattr(ctx.framework_manager, "tool_registry", None)
    if registry is None:
        console.print("[red]Tool registry not available.[/red]")
        sys.exit(1)
    return registry


CALLER_CHOICE = click.Choice(["ditto", "mcp", "expert"])
CALLER_LABELS = {None: "every AI caller without permissions of its own", "ditto": "Ditto",
                 "mcp": "local MCP clients (stdio)", "expert": "the expert of Ditto's archive (its web searches)"}


@tools.command('list')
@click.option('--caller', type=CALLER_CHOICE, default=None,
              help="Whose permissions: ditto, mcp or expert (default: the shared ones)")
@pass_context
def tools_list(ctx: FrameworkContext, caller: Optional[str]):
    """List the tools and what your permissions allow"""
    registry = _tool_registry(ctx)
    rows = registry.permissions(caller or "")
    policy = registry.policy()
    if registry.policy_store.problem:
        Console(stderr=True).print(f"[red]{escape(registry.policy_store.problem)}[/red]")
    table = Table(title=f"Framework tools for {CALLER_LABELS[caller]}"
                  + ("" if policy.configured else " (permissions not set up yet)"))
    table.add_column("Tool", style="cyan", no_wrap=True)
    table.add_column("Tier")
    table.add_column("Permission")
    table.add_column("Description")
    descriptions = {spec.name: spec.description for spec in registry.list()}
    for row in rows:
        facts = [f"default: {row['default']}", f"at most: {row['max']}"]
        if row["new"]:
            facts.append("new")
        facts.append("standing approval possible" if row["standing_approval"] else "no standing approval")
        table.add_row(row["tool"], row["tier"], row["decision"],
                      f"{descriptions[row['tool']]}\n({'; '.join(facts)})")
    console.print(table)
    if any(row["new"] for row in rows):
        console.print("New tools use their own default, never a looser tier setting, until you review them with "
                      "'llm-cli tools permissions'.")
    own = sorted(policy.callers)
    if own and caller is None:
        console.print(f"Callers with their own permissions: {', '.join(own)} (see --caller).")


def _ask_tool_policy(registry, current, caller: Optional[str] = None, shown_for: str = ""):
    """Interactive questions for the tool permissions (one per tier), for one caller or the shared ones. Every
    registered tool counts as reviewed afterwards: the questions apply to the tools listed above them. `shown_for`:
    whose tool facts to list (a named token's, whose own policy `current` is), else `caller`'s. Needs a person at a
    terminal: piped answers (an AI client with a shell) are refused."""
    from orchestrator.tools.policy import TIER_LABELS, Decision, ToolTier, caller_section, with_section
    _require_terminal("llm-cli tools permissions")
    # A caller's new section starts from the shared settings, so creating it never loosens a per-tool setting.
    section = caller_section(current, caller) if caller else current
    base_tiers = section.tiers
    overrides = dict(section.overrides)
    rows = registry.permissions(shown_for or caller or "")
    for row in rows:  # what each tool brings, shown before the person decides
        facts = [f"default {row['default']}", f"at most {row['max']}"] + (["new"] if row["new"] else []) + [
            "standing approval possible" if row["standing_approval"] else "no standing approval"]
        console.print(escape(f"  {row['tool']} ({row['tier']}): {', '.join(facts)}"))
    new = [row["tool"] for row in rows if row["new"]]
    if new:
        console.print(f"New tools since the last review (they use their own default until you save): "
                      f"{escape(', '.join(new))}")
    tiers = {}
    for tier, label in TIER_LABELS.items():
        choices = ["ask", "deny"] if tier == ToolTier.EXTERNAL else ["allow", "ask", "deny"]
        default = base_tiers.get(tier, Decision.ASK).value
        default = default if default in choices else "ask"
        answer = click.prompt(f"{label}", type=click.Choice(choices), default=default)
        tiers[tier] = Decision(answer)
    reviewed = sorted(spec.name for spec in registry.list())
    changed = with_section(current, caller, tiers=tiers, overrides=overrides, reviewed=reviewed)
    return changed.model_copy(update={"configured": True})


def _save_policy(registry, policy=None, change=None):
    """Saves the tool permissions a person set here (audited with actor cli). A change saved elsewhere meanwhile, or
    an audit log that cannot record it, is reported and nothing is saved."""
    from orchestrator.tools.policy import PolicyStoreError
    try:
        if change is not None:
            return registry.policy_store.update(change, actor="cli")
        return registry.policy_store.save(policy, actor="cli")
    except PolicyStoreError as e:
        console.print(f"[red]{escape(str(e))}[/red]")
        sys.exit(1)


def _print_grants(registry) -> None:
    """Each caller's standing approvals: scope in plain words, state, created (and how), uses and last use (from the
    audit log), expiry."""
    from orchestrator.tools.approvals import caller_label, tool_title
    rows = registry.grant_rows()
    if not rows:
        console.print("No standing approvals.")
        return
    console.print("[bold]Standing approvals (\"do not ask again\")[/bold]")
    for row in rows:
        grant = row["grant"]
        console.print(f"  {escape(grant.id)}  {escape(tool_title(registry, grant.tool))} for "
                      f"{escape(caller_label(row['caller']))}: {escape(grant.summary)}")
        console.print(f"      {row['state']}; created {escape(grant.created)} via {grant.created_via}; used "
                      f"{row['uses']} times" + (f", last {escape(row['last_use'])}" if row["last_use"] else "")
                      + (f"; until {escape(grant.expires)}" if grant.expires else "; until revoked"))
    console.print("Revoke one with 'llm-cli tools permissions --revoke-grant ID'; --reset clears them all.")


def _set_framework_only(registry, caller: Optional[str], add: Tuple[str, ...], remove: Tuple[str, ...]) -> None:
    from orchestrator.tools.policy import caller_section, with_section
    known = {spec.name for spec in registry.list()}
    unknown = sorted((set(add) | set(remove)) - known)
    if unknown:
        console.print(f"[red]Unknown tools: {escape(', '.join(unknown))} ('llm-cli tools list' shows them).[/red]")
        sys.exit(2)

    def change(current):
        # a caller's first own section starts from the shared permissions
        section = caller_section(current, caller) if caller else current
        tools = sorted((set(section.framework_only) | set(add)) - set(remove))
        return with_section(current, caller, framework_only=tools)
    policy = _save_policy(registry, change=change)
    tools = policy.framework_only_for(caller)
    console.print(f"[green]Asked in the framework only, for {escape(CALLER_LABELS[caller])}: "
                  f"{escape(', '.join(tools) or 'none')}[/green]")


@tools.command('permissions')
@click.option('--caller', type=CALLER_CHOICE, default=None,
              help="Set the permissions of one caller (ditto, mcp or expert) instead of the shared ones")
@click.option('--token', 'token_name', help='Set the permissions of this named MCP token (with --reset: read only)')
@click.option('--reset', is_flag=True, help='Back to the recommended defaults (asks again at the next setup); '
                                            'with --caller: that caller uses the shared permissions again')
@click.option('--confirm-in-framework', 'framework_only', multiple=True, metavar='TOOL',
              help="Always put this tool's questions to you in the framework (approval window or 'tools approvals'), "
                   "never in the AI client's own dialog (repeatable)")
@click.option('--confirm-anywhere', 'anywhere', multiple=True, metavar='TOOL',
              help='Undo --confirm-in-framework for this tool (repeatable)')
@click.option('--grants', 'show_grants', is_flag=True, help='List the standing approvals ("do not ask again") and exit')
@click.option('--revoke-grant', 'revoke_grant', metavar='ID', help='Revoke one standing approval (needs a terminal)')
@pass_context
def tools_permissions(ctx: FrameworkContext, caller: Optional[str], token_name: Optional[str], reset: bool,
                      framework_only: Tuple[str, ...] = (), anywhere: Tuple[str, ...] = (), show_grants: bool = False,
                      revoke_grant: Optional[str] = None):
    """Set which tool calls are allowed, need confirmation, or are denied (needs a terminal)"""
    from orchestrator.tools.policy import reset_policy
    registry = _tool_registry(ctx)
    if show_grants:
        _print_grants(registry)
        return
    if revoke_grant:
        _require_terminal("llm-cli tools permissions --revoke-grant")
        from orchestrator.tools.policy import PolicyStoreError
        try:
            revoked = registry.revoke_grant(revoke_grant, "cli")
        except PolicyStoreError as e:
            console.print(f"[red]{escape(str(e))}[/red]")
            sys.exit(1)
        if not revoked:
            console.print(f"[red]There is no standing approval '{escape(revoke_grant)}' ('llm-cli tools permissions "
                          "--grants').[/red]")
            sys.exit(1)
        console.print(f"[green]Standing approval {escape(revoke_grant)} revoked: those calls ask again.[/green]")
        return
    if token_name is not None:
        if caller:
            console.print("[red]Use either --caller or --token.[/red]")
            sys.exit(2)
        _token_permissions(registry, token_name, reset)
        return
    if framework_only or anywhere:
        _require_terminal("llm-cli tools permissions --confirm-in-framework")
        _set_framework_only(registry, caller, framework_only, anywhere)
        return
    if reset:
        _require_terminal("llm-cli tools permissions --reset")
        _save_policy(registry, change=lambda current: reset_policy(current, caller))
        if caller:
            console.print(f"[yellow]{CALLER_LABELS[caller]} use the shared tool permissions again.[/yellow]")
            return
        console.print("[yellow]Tool permissions reset to the recommended defaults.[/yellow]")
        return
    console.print(f"Tool permissions for {CALLER_LABELS[caller]}.")
    current = registry.policy()
    if registry.policy_store.problem:  # e.g. not signed: the questions start from "deny"
        console.print(f"[yellow]{escape(registry.policy_store.problem)}[/yellow]")
    if current.grants:
        _print_grants(registry)
    policy = _save_policy(registry, _ask_tool_policy(registry, current, caller))
    console.print(f"[green]Saved to {registry.policy_store.path}[/green]")
    tiers = policy.callers[caller].tiers if caller else policy.tiers
    for tier, decision in tiers.items():
        console.print(f"  {tier.value}: {decision.value}")


def _audit_rows(registry, entries, details: bool = False):
    """The audit view for people (orchestrator/tools/audit_view.py, shared with the GUI's Audit Log window)."""
    from orchestrator.tools.audit_view import audit_rows
    return audit_rows(registry, entries, details)


@tools.command('audit')
@click.option('--limit', default=30, show_default=True, help='Number of entries')
@click.option('--details', is_flag=True, help='Also show repairs, duration, result hash, links and session')
@click.option('--verify', is_flag=True,
              help='Check the chain: changed or removed entries, and removal of the newest entries (anchor)')
@click.option('--archive', is_flag=True,
              help='Move the log and its anchor aside (kept with a timestamp) and start a new log')
@click.option('--summary', is_flag=True,
              help='Counts per caller: calls, refusals, and the reports that a task cannot be done by how the '
                   'framework checked them (confirmed, contradicted, premature, unchecked)')
@pass_context
def tools_audit(ctx: FrameworkContext, limit: int, details: bool, verify: bool, archive: bool, summary: bool):
    """Show the audit log of tool calls"""
    import sqlite3

    from orchestrator.tools.audit_view import DETAIL_COLUMNS, ENTRY_COLUMNS, SUMMARY_COLUMNS, SUMMARY_ENTRIES
    registry = _tool_registry(ctx)
    if registry.audit is None:
        console.print("[red]No audit log.[/red]")
        sys.exit(1)
    if archive:
        try:
            target = registry.audit.archive()
        except (OSError, sqlite3.Error, RuntimeError) as e:
            console.print(f"[red]The audit log {escape(str(registry.audit.path))} cannot be moved: "
                          f"{escape(str(e))}[/red] Close the GUI and AI clients using the framework and try again.")
            sys.exit(1)
        if target is None:
            console.print("No audit log to archive.")
        else:
            console.print(f"[green]Audit log moved to {escape(str(target))}; the next tool call starts a new "
                          "log.[/green]")
        return
    if summary:
        try:
            rows = _audit_summary(registry.audit.entries(SUMMARY_ENTRIES))
        except (sqlite3.Error, OSError, RuntimeError) as e:
            console.print(f"[red]The audit log {escape(str(registry.audit.path))} cannot be read: "
                          f"{escape(str(e))}[/red]")
            sys.exit(1)
        table = Table(title="Tool calls per caller")
        for column in SUMMARY_COLUMNS:
            table.add_column(column)
        for row in rows:
            table.add_row(*(escape(str(cell)) for cell in row))
        console.print(table)
        return
    try:
        if verify:
            result = registry.audit.check()
            color = "green" if result.intact else "yellow" if result.problem == "anchor_missing" else "red"
            console.print(f"[{color}]{escape(result.message)}[/{color}]")
            sys.exit(0 if result.intact else 1)
        entries = registry.audit.entries(limit)
    except (sqlite3.Error, OSError, RuntimeError) as e:
        console.print(f"[red]The audit log {escape(str(registry.audit.path))} cannot be read: {escape(str(e))}[/red]")
        sys.exit(1)
    table = Table(title="Tool calls")
    for column in ENTRY_COLUMNS + (DETAIL_COLUMNS if details else ()):
        table.add_column(column)
    for row in _audit_rows(registry, entries, details):
        table.add_row(*(escape(cell) for cell in row))
    console.print(table)


def _audit_summary(entries) -> list:
    """Rows per caller: calls, refusals, report_cannot_do reports and how they were checked
    (orchestrator/tools/audit_view.py, shared with the GUI's Audit Log window)."""
    from orchestrator.tools.audit_view import audit_summary
    return audit_summary(entries)


# Pending approvals: questions of AI clients that could not ask you themselves (design 6.9).

def _approval_store(registry):
    service = getattr(registry, "approvals", None)
    if service is None:
        console.print("[red]Pending approvals are not available.[/red]")
        sys.exit(1)
    return service.store


def _show_approval(record) -> None:
    left = record.seconds_left()
    console.print(f"[bold]{escape(record.id)}[/bold]  {escape(record.title)} ({escape(record.tool)}), "
                  f"{left // 60} min {left % 60:02d} s left")
    console.print(f"Caller: {escape(record.caller_class)}")
    console.print(f"Client: {escape(record.client or 'unnamed client')} (self-reported)")
    click.echo("")
    click.echo(record.question)  # escaped by the framework (visible()), shown as plain text
    click.echo("")


@tools.group('approvals', invoke_without_command=True)
@click.pass_context
def tools_approvals(click_ctx):
    """Calls of AI clients waiting for your approval (needs a terminal)"""
    if click_ctx.invoked_subcommand is None:
        click_ctx.invoke(tools_approvals_list)


@tools_approvals.command('list')
@pass_context
def tools_approvals_list(ctx: FrameworkContext):
    """The calls waiting for your approval"""
    _require_terminal("llm-cli tools approvals")
    store = _approval_store(_tool_registry(ctx))
    pending = store.pending()
    if store.problem:
        console.print(f"[red]{escape(store.problem)}[/red]")
    if not pending:
        console.print("No call is waiting for your approval.")
        return
    console.print("[bold]Calls waiting for your approval[/bold]")
    for record in pending:  # one line each: ids stay whole in a narrow terminal
        left = record.seconds_left()
        what = "asks to stop asking" if record.kind == "grant_request" else \
            ("call, 'do not ask again' possible" if record.grant is not None else "call")
        console.print(f"  {escape(record.id)}  {escape(record.title)} ({what})  caller: {escape(record.caller_class)}  "
                      f"client: {escape(record.client or 'unnamed')} (self-reported)  {left // 60} min left")
    console.print("Show one with 'llm-cli tools approvals show ID', then approve or decline it.")


def _pending_record(store, approval_id: str):
    record = store.get(approval_id)
    if record is None:
        console.print(f"[red]There is no approval '{escape(approval_id)}' ('llm-cli tools approvals' lists "
                      "them).[/red]")
        sys.exit(1)
    return record


@tools_approvals.command('show')
@click.argument('approval_id')
@pass_context
def tools_approvals_show(ctx: FrameworkContext, approval_id: str):
    """Show the full question of a waiting call"""
    _require_terminal("llm-cli tools approvals show")
    record = _pending_record(_approval_store(_tool_registry(ctx)), approval_id)
    _show_approval(record)
    if record.state != "pending":
        console.print(f"State: {escape(record.state)}")


def _grant_choice(registry, record, width: Optional[str], duration: Optional[str]):
    """The person's "do not ask again" for this record: refused while a GUI session runs (its window is the stronger
    channel), only within what the framework offered, shown with its warning."""
    from orchestrator.tools.grants import DURATION_LABELS, gui_running
    offer = record.grant
    if offer is None:
        console.print("[red]'Do not ask again' is not offered for this call.[/red]")
        sys.exit(1)
    if gui_running(registry.policy_store.path.parent):
        console.print("[red]A GUI session of the framework is running: use its approval window (Tools > Pending "
                      "Approvals...) for 'do not ask again'.[/red]")
        sys.exit(1)
    width = width or offer.default_width()
    duration = duration or offer.default_duration()
    if width not in offer.scopes or duration not in offer.durations:
        console.print(f"[red]Offered here: width {escape(', '.join(offer.scopes))}; duration "
                      f"{escape(', '.join(offer.durations))}.[/red]")
        sys.exit(2)
    click.echo(f"Do not ask again for: {offer.summaries[width]}")
    click.echo(f"For how long: {DURATION_LABELS[duration]}")
    click.echo("")
    click.echo(offer.warning)
    click.echo("")
    return width, duration


def _decide_approval(ctx: FrameworkContext, approval_id: str, approve: bool, always: bool = False,
                     width: Optional[str] = None, duration: Optional[str] = None) -> None:
    from orchestrator.tools.approvals import ApprovalStoreError, apply_decision
    registry = _tool_registry(ctx)
    store = _approval_store(registry)
    record = _pending_record(store, approval_id)
    _show_approval(record)
    choice = None
    if approve and (always or record.kind == "grant_request"):
        choice = _grant_choice(registry, record, width, duration)
    if record.kind == "grant_request":
        question = "Stop asking for such calls within this scope?" if approve else "Decline this request?"
    elif choice is not None:
        question = "Approve this call and do not ask again within this scope?"
    else:
        question = "Approve this call? The framework then runs it for the AI client." if approve else \
            "Decline this call?"
    if not click.confirm(question, default=False):
        console.print("Nothing decided.")
        sys.exit(1)

    def audit(decided):
        apply_decision(registry, decided, "cli")
    try:
        store.decide(approval_id, approve, "cli", expected_question=record.question_sha256, record_decision=audit,
                     choice=choice)
    except (ApprovalStoreError, ValueError) as e:  # ValueError: "do not ask again" cannot be saved for it
        console.print(f"[red]{escape(str(e))}[/red]")
        sys.exit(1)
    except Exception as e:  # the audit log cannot record it: nothing was decided
        console.print(f"[red]The audit log could not record your decision ({escape(str(e))}); nothing was "
                      "decided.[/red]")
        sys.exit(1)
    if choice is not None:
        console.print("[green]Standing approval saved; revoke it with 'llm-cli tools permissions --revoke-grant ID' "
                      "(the IDs: 'llm-cli tools permissions --grants').[/green]")
    if record.kind == "grant_request":
        return
    console.print(f"[green]Approved: the framework runs '{escape(record.title)}' now.[/green]" if approve else
                  f"[yellow]Declined: '{escape(record.title)}' does not run.[/yellow]")


@tools_approvals.command('approve')
@click.argument('approval_id')
@click.option('--always', is_flag=True, help="Approve and do not ask again for calls within the offered scope "
                                             "(refused while a GUI session runs: use its approval window)")
@click.option('--width', type=click.Choice(['this', 'any']), help="With --always: this model or repository only "
                                                                  "(default), or any")
@click.option('--duration', type=click.Choice(['revoke', '30d', '24h']),
              help="With --always: until you revoke it (default; it lapses after 90 days without use), 30 days or "
                   "24 hours (all local stdio clients together: 30 days at most)")
@pass_context
def tools_approvals_approve(ctx: FrameworkContext, approval_id: str, always: bool, width: Optional[str],
                            duration: Optional[str]):
    """Approve a waiting call; the framework runs it for the AI client"""
    _require_terminal("llm-cli tools approvals approve")
    _decide_approval(ctx, approval_id, True, always=always, width=width, duration=duration)


@tools_approvals.command('decline')
@click.argument('approval_id')
@pass_context
def tools_approvals_decline(ctx: FrameworkContext, approval_id: str):
    """Decline a waiting call"""
    _require_terminal("llm-cli tools approvals decline")
    _decide_approval(ctx, approval_id, False)


@tools.group('folders')
def tools_folders():
    """Folders the AI may use for local model and dataset files"""
    pass


def _local_files(ctx: FrameworkContext):
    from orchestrator.tools.local_files import LocalFiles
    registry = _tool_registry(ctx)
    return registry, LocalFiles.for_framework(ctx.framework_manager)


def _require_terminal(command: str) -> None:
    """Changes to what an AI may do are a person's decision: no piped answers (an AI client with a shell)."""
    if not _interactive():
        console.print(f"[red]'{escape(command)}' needs a terminal: run it yourself, not through a pipe or an AI "
                      "client.[/red]")
        sys.exit(2)


@tools_folders.command('list')
@pass_context
def tools_folders_list(ctx: FrameworkContext):
    """The folders AI clients and Ditto may use, with their labels"""
    _, files = _local_files(ctx)
    table = Table(title="Folders the AI may use (local files are named <label>:<relative path>)")
    for column in ("Label", "Kind", "Folder", "Status"):
        table.add_column(column)
    for folder in files.folders():
        status = ("built-in" if folder.builtin else "added") if not folder.problem else \
            f"[red]not usable: {escape(folder.problem)}[/red]"
        table.add_row(escape(folder.label), folder.kind, escape(str(folder.path)), status)
    console.print(table)
    if files.store is not None and files.store.problem:
        console.print(f"[red]{escape(files.store.problem)}[/red]")


@tools_folders.command('add')
@click.argument('path', type=click.Path(file_okay=False))
@click.option('--label', required=True, help="Short name AI clients use for it (lowercase, e.g. 'mymodels')")
@click.option('--kind', type=click.Choice(['model', 'dataset', 'any']), default='any', show_default=True,
              help='What the folder holds (shown to AI clients)')
@pass_context
def tools_folders_add(ctx: FrameworkContext, path: str, label: str, kind: str):
    """Let AI clients and Ditto use the model or dataset files in PATH (asks first; needs a terminal). Adding a
    label again confirms its folder again, for example after a link was changed."""
    from orchestrator.tools.local_files import FOLDER_WARNING, LocalFileError, record_folder_change
    _require_terminal("llm-cli tools folders add")
    registry, files = _local_files(ctx)
    try:
        store = files.folder_store()
        real = store.check_new(Path(path), files.data_folders())
    except LocalFileError as e:
        console.print(f"[red]{escape(str(e))}[/red]")
        sys.exit(1)
    console.print(f"Folder: {escape(str(real))}\nLabel: {escape(label)} (files are named {escape(label)}:<path>)")
    console.print(f"[yellow]{escape(FOLDER_WARNING)}[/yellow]")
    if not click.confirm("Let AI clients and Ditto use the files in this folder?", default=False):
        console.print("Nothing changed.")
        sys.exit(1)
    try:
        entry = store.add(Path(path), label, kind, files.data_folders(), expected_real=real)
    except LocalFileError as e:
        console.print(f"[red]{escape(str(e))}[/red] The folder was not added.")
        sys.exit(1)
    try:
        record_folder_change(registry.audit, "cli", "added", entry)
    except Exception as e:  # what widens an AI's reach is recorded, or it does not happen
        store.remove(label)
        console.print(f"[red]The audit log could not record the change ({escape(str(e))}); the folder was not "
                      "added.[/red]")
        sys.exit(1)
    console.print(f"[green]AI clients and Ditto may now use files in {escape(str(real))} as "
                  f"{escape(label)}:<relative path>.[/green]")


@tools_folders.command('remove')
@click.argument('label')
@pass_context
def tools_folders_remove(ctx: FrameworkContext, label: str):
    """Stop AI clients and Ditto from using the folder LABEL (needs a terminal)"""
    from orchestrator.tools.local_files import LocalFileError, record_folder_change
    _require_terminal("llm-cli tools folders remove")
    registry, files = _local_files(ctx)
    try:
        removed = files.folder_store().remove(label)
    except LocalFileError as e:
        console.print(f"[red]{escape(str(e))}[/red]")
        sys.exit(1)
    if not removed:
        console.print(f"[red]No added folder is labelled '{escape(label)}'.[/red] The models and datasets folders "
                      "are settings (models_dir, datasets_dir).")
        sys.exit(1)
    try:
        record_folder_change(registry.audit, "cli", "removed", {"label": label})
    except Exception as e:
        console.print(f"[yellow]The folder was removed, but the audit log could not record it: {escape(str(e))}"
                      "[/yellow]")
    console.print(f"[green]'{escape(label)}' removed.[/green]")


# --- tool sets (DESIGN round 137): which of its tools an MCP client lists -------------------------------------------

@tools.group('sets')
def tools_sets():
    """Tool sets: named lists of tools an MCP client lists (a set only narrows, never allows a tool)"""


def _tool_sets(ctx: FrameworkContext):
    from orchestrator.tools.tool_sets import ToolSetError, store_of
    registry = _tool_registry(ctx)
    try:
        return registry, store_of(registry)
    except ToolSetError as e:
        console.print(f"[red]{escape(str(e))}[/red]")
        sys.exit(1)


def _known_tool_set(ctx: FrameworkContext, name: str) -> None:
    """Exits with the list of sets when `name` is none of them."""
    _, store = _tool_sets(ctx)
    if store.get(name) is None:
        console.print(f"[red]There is no tool set named '{escape(name)}' (the sets: "
                      f"{escape(', '.join(store.all()))}).[/red]")
        sys.exit(2)


def _print_set_problem(store) -> None:
    problem = store.own_problem()
    if problem:
        Console(stderr=True).print(f"[yellow]Your own tool sets are not used: {escape(problem)}[/yellow]")


@tools_sets.command('list')
@click.option('--json', 'as_json', is_flag=True, help='Print the sets as JSON')
@pass_context
def tools_sets_list(ctx: FrameworkContext, as_json: bool):
    """The framework's tool sets and your own: tools, windows, and the tokens that chose each"""
    from orchestrator.tools.tool_sets import tokens_using
    registry, store = _tool_sets(ctx)
    sets = list(store.all().values())
    if as_json:
        click.echo(json.dumps([{**s.as_dict(), "tokens": tokens_using(registry, s.name)} for s in sets], indent=2,
                              ensure_ascii=False))
        return
    _print_set_problem(store)
    table = Table(title="Tool sets (what an MCP client lists; its permissions still decide)")
    for column in ("Name", "Kind", "Title", "Tools", "Windows", "Tokens"):
        table.add_column(column)
    for s in sets:
        tools_text = "all" if s.tools is None else str(len(s.listing()))
        table.add_row(s.name, "framework" if s.builtin else "own", escape(s.title), tools_text,
                      ", ".join(s.windows) or "-", ", ".join(tokens_using(registry, s.name)) or "-")
    console.print(table)
    console.print("Choose a client's set with 'llm-cli mcp token set NAME --tool-set SET' or "
                  "'llm-cli mcp config --tool-set SET'; 'llm-cli tools sets show SET' lists its tools.")


@tools_sets.command('show')
@click.argument('name')
@click.option('--json', 'as_json', is_flag=True, help='Print the set as JSON')
@pass_context
def tools_sets_show(ctx: FrameworkContext, name: str, as_json: bool):
    """The tools and windows of one tool set"""
    _, store = _tool_sets(ctx)
    found = store.get(name)
    if found is None:
        _known_tool_set(ctx, name)
    if as_json:
        click.echo(json.dumps(found.as_dict(), indent=2, ensure_ascii=False))
        return
    console.print(f"[bold]{escape(found.title)}[/bold] ({escape(found.name)}, "
                  f"{'the framework' if found.builtin else 'your own'})")
    if found.description:
        console.print(escape(found.description))
    console.print(f"Tools: {escape(', '.join(found.listing()))}")
    console.print(f"Windows: {escape(', '.join(found.windows) or '-')}")


def _set_change_failed(e: Exception) -> None:
    console.print(f"[red]{escape(str(e))}[/red]")
    sys.exit(1)


@tools_sets.command('create')
@click.argument('name')
@click.option('--tool', 'tools_', multiple=True, metavar='TOOL', help='A tool of the set (repeat it)')
@click.option('--from', 'from_set', metavar='SET', help="Start with the tools and windows of this set")
@click.option('--title', default='', help='Shown in the GUI and in the list')
@click.option('--description', default='', help='What the set is for')
@click.option('--window', 'windows', multiple=True, metavar='WINDOW',
              help='A framework window whose set this is, for clients that follow the open window (repeat it)')
@pass_context
def tools_sets_create(ctx: FrameworkContext, name: str, tools_: Tuple[str, ...], from_set: Optional[str],
                      title: str, description: str, windows: Tuple[str, ...]):
    """Create a tool set of your own"""
    from orchestrator.tools.tool_sets import ToolSetError, save_own_set
    _require_terminal("llm-cli tools sets create")
    registry, store = _tool_sets(ctx)
    tools_list_ = list(tools_)
    windows_list = list(windows)
    if from_set:
        source = store.get(from_set)
        if source is None:
            _known_tool_set(ctx, from_set)
        tools_list_ = (["all"] if source.tools is None else sorted(source.tools)) + tools_list_
        windows_list = windows_list or list(source.windows)
    if not tools_list_:
        console.print("[red]Name the tools with --tool (or start from a set with --from).[/red]")
        sys.exit(2)
    if "all" in tools_list_:
        tools_list_ = ["all"]
    try:
        made, problem = save_own_set(registry, name, list(dict.fromkeys(tools_list_)), "cli", title=title,
                                     description=description, windows=windows_list)
    except ToolSetError as e:
        _set_change_failed(e)
    _audit_problem(problem)
    console.print(f"[green]Tool set '{escape(made.name)}' saved: {escape(', '.join(made.listing()))}.[/green]")


@tools_sets.command('edit')
@click.argument('name')
@click.option('--add', 'add', multiple=True, metavar='TOOL', help='Add a tool (repeat it)')
@click.option('--remove', 'remove', multiple=True, metavar='TOOL', help='Remove a tool (repeat it)')
@click.option('--title', default=None, help='A new title')
@click.option('--description', default=None, help='A new description')
@click.option('--window', 'windows', multiple=True, metavar='WINDOW', help='The windows of the set (replaces them)')
@click.option('--no-windows', is_flag=True, help='The set follows no window')
@pass_context
def tools_sets_edit(ctx: FrameworkContext, name: str, add: Tuple[str, ...], remove: Tuple[str, ...],
                    title: Optional[str], description: Optional[str], windows: Tuple[str, ...], no_windows: bool):
    """Change a tool set of your own (the framework's sets cannot be changed)"""
    from orchestrator.tools.tool_sets import BASE, ToolSetError, save_own_set
    _require_terminal("llm-cli tools sets edit")
    registry, store = _tool_sets(ctx)
    current = store.own().get(name)
    if current is None:
        _set_change_failed(ToolSetError(f"There is no tool set of yours named '{name}'."
                                        + (" The framework's sets cannot be changed." if store.get(name) else "")))
    kept = [t for t in BASE if t in remove]
    if kept:
        console.print(f"[yellow]{escape(', '.join(kept))} stay in every set.[/yellow]")
    if current.tools is None:
        if remove:
            _set_change_failed(ToolSetError("This set holds every tool; create a set with the tools you want."))
        tools_now = ["all"]
    else:
        tools_now = sorted((set(current.tools) | set(add)) - set(remove))
    new_windows = [] if no_windows else (list(windows) or list(current.windows))
    try:
        made, problem = save_own_set(registry, name, tools_now, "cli",
                                     title=current.title if title is None else title,
                                     description=current.description if description is None else description,
                                     windows=new_windows, create=False)
    except ToolSetError as e:
        _set_change_failed(e)
    _audit_problem(problem)
    console.print(f"[green]Tool set '{escape(made.name)}' saved: {escape(', '.join(made.listing()))}.[/green]")


@tools_sets.command('delete')
@click.argument('name')
@pass_context
def tools_sets_delete(ctx: FrameworkContext, name: str):
    """Delete a tool set of your own; tokens that chose it then list only get_status and report_cannot_do"""
    from orchestrator.tools.tool_sets import ToolSetError, delete_own_set, tokens_using
    _require_terminal("llm-cli tools sets delete")
    registry, store = _tool_sets(ctx)
    if name not in store.own():
        _set_change_failed(ToolSetError(f"There is no tool set of yours named '{name}'."
                                        + (" The framework's sets cannot be deleted." if store.get(name) else "")))
    users = tokens_using(registry, name)
    if users:
        console.print(f"[yellow]The tokens {escape(', '.join(users))} chose this set: their clients then list only "
                      "get_status and report_cannot_do until you choose another set for them.[/yellow]")
    if not click.confirm(f"Delete your tool set '{name}'?", default=False):
        return
    try:
        _, problem = delete_own_set(registry, name, "cli")
    except ToolSetError as e:
        _set_change_failed(e)
    _audit_problem(problem)
    console.print(f"[green]Tool set '{escape(name)}' deleted.[/green]")


@tools.command('crawl-notice')
@pass_context
def tools_crawl_notice(ctx: FrameworkContext):
    """Read the one-time Deep Ingest notice (needs a terminal); AI clients may crawl only after a person read it"""
    from orchestrator.utils.crawl_notice import CrawlNotice, acknowledge_and_audit, notice_text
    from orchestrator.utils.localization import current_language
    _require_terminal("llm-cli tools crawl-notice")
    ctx.require_framework()
    notice = CrawlNotice(ctx.manager.config.user_state_dir)
    title, text = notice_text(current_language())
    console.print(f"[bold]{escape(title)}[/bold]\n\n{escape(text)}\n")
    if not notice.needed():
        console.print(f"Already read (acknowledged in the {notice.acknowledged_via() or 'GUI or CLI'}).")
        return
    if not click.confirm("I have read the notice", default=False):
        console.print("Not acknowledged: AI clients cannot crawl until a person has read it.")
        sys.exit(1)
    registry = getattr(ctx.framework_manager, "tool_registry", None)
    problem = acknowledge_and_audit(notice, "cli", getattr(registry, "audit", None))
    if problem:
        console.print(f"[yellow]Acknowledged, but the audit log could not record it: {escape(problem)}[/yellow]")
    console.print("[green]Acknowledged. AI clients may now ask to crawl documentation sites (crawl_docs_site); "
                  "you confirm every crawl.[/green]")


@cli.group()
def ditto():
    """Ditto, the AI assistant (experimental): sign-in (login, logout, auth), questions, evaluation and the local
    model"""
    _ditto_notice_once()


def _notice_terminal() -> bool:
    """A person reads stderr: only then is the notice on Ditto printed and recorded."""
    try:
        return sys.stderr is not None and sys.stderr.isatty()
    except (AttributeError, ValueError):
        return False


def _ditto_notice_once() -> None:
    """Ditto is optional and experimental (eighth round, Q-2): before the first command at a terminal that uses Ditto
    (the `llm-cli ditto` group, `llm-cli module generate-ai`) the notice goes to stderr and is recorded per person
    (utils/ditto_notice.py). Without a terminal nothing is printed or recorded, so the next command at a terminal
    prints it. It never stops the command."""
    if not _notice_terminal():
        return
    from orchestrator.Core.config_manager import ConfigManager
    from orchestrator.utils.ditto_notice import DittoNotice, notice_text
    from orchestrator.utils.localization import current_language
    notice = DittoNotice(ConfigManager.user_state_path())
    if not notice.needed():
        return
    title, text = notice_text(current_language())
    err = Console(stderr=True)
    err.print(f"[bold yellow]{escape(title)}[/bold yellow]\n{escape(text)}\n")
    try:
        notice.acknowledge("cli")
    except OSError as e:
        err.print(f"[yellow]The notice could not be remembered ({escape(str(e))}); it is shown again next time."
                  "[/yellow]")


def _local_runtime(ctx: FrameworkContext):
    """The managed llama-server with the configured models folder (models_dir, as Ditto uses it); needs neither
    the keyring nor Docker, so the framework is not booted for it."""
    from orchestrator.runtime.llama_server import LocalLLMRuntime
    # The effective models_dir (LLM_FRAMEWORK_MODELS_DIR, config.yml, or the per-user folder when the installation
    # is read-only), the same folder the GUI and the MCP server use.
    config, resolve = _settings(ctx)
    # the settings: in offline mode its downloads reach only the own network (utils/locality.py)
    return LocalLLMRuntime(data_dir=config.user_state_dir,
                           models_dir=resolve(config.get("models_dir", "models") or "models") / "ditto",
                           settings=config)


def _download_progress():
    from rich.progress import BarColumn, DownloadColumn, Progress, TextColumn, TransferSpeedColumn
    bar = Progress(TextColumn("{task.description}"), BarColumn(), DownloadColumn(), TransferSpeedColumn(),
                   console=_rich_console(), transient=True)
    tasks = {}

    def update(name: str, done: int, total: Optional[int]):
        if name not in tasks:
            tasks[name] = bar.add_task(escape(name), total=total)
        bar.update(tasks[name], completed=done)
    return bar, update


def _print_lines(lines: Iterable[str]) -> None:
    """Prints each line as plain text (never read as markup)."""
    for line in lines:
        console.print(escape(line))


def _gib(size: Optional[int]) -> str:
    return f"{size / 1024 ** 3:.1f} GiB" if size else "?"


def _runtime_failure(error) -> None:
    """Prints a runtime error (and the server log excerpt, escaped) and exits with 1."""
    console.print(f"[red]{escape(str(error))}[/red]")
    if getattr(error, "log_tail", ""):
        console.print(Panel(escape(error.log_tail), title="llama-server log (last lines)"))
    sys.exit(1)


@ditto.group('runtime')
def ditto_runtime():
    """Local model server (llama.cpp) for offline use"""
    pass


def _installed_line(inst) -> str:
    """origin label, build, backend and commit of the build in use (escaped for rich)."""
    from orchestrator.runtime.runtime_overview import installed_summary
    return escape(installed_summary(inst))


@ditto_runtime.command('status')
@click.option('--json', 'as_json', is_flag=True, help='Machine-readable output')
@pass_context
def runtime_status(ctx: FrameworkContext, as_json: bool):
    """Hardware, the build in use (self-built, imported or prebuilt), the recommended model, and the server"""
    from orchestrator.runtime.runtime_overview import overview
    rt = _local_runtime(ctx)
    with console.status("Checking the hardware and the builds ..."):
        view = overview(rt)   # the same call as the GUI's Ditto > Local Runtime... window
    if as_json:
        click.echo(json.dumps(view.as_json(), indent=2))
        return
    status, hardware, prebuilt, model, why = view.status, view.hardware, view.prebuilt, view.model, view.tier_reason
    backend, backend_reason, preferred, inst = view.backend, view.backend_reason, view.preferred, status.installed
    table = Table(title=f"Local runtime (llama.cpp {escape(status.build)})", show_header=False)
    table.add_column("", style="cyan")
    table.add_column("")
    table.add_row("Hardware", escape(hardware.summary()))
    _runtime_mode_rows(table, status)
    if inst is not None:
        style = "yellow" if inst.origin == "prebuilt" else "green"
        table.add_row("In use" if status.mode != "docker" else "Bare metal",
                      f"[{style}]{_installed_line(inst)}[/{style}]")
        facts = view.build_facts()
        if facts is not None:
            built = [f"{facts['placement'] or '?'} build"]
            if facts["duration_s"] is not None:
                built.append(f"{facts['duration_s']:.0f} s")
            if facts["built_on"]:
                built.append(f"on {facts['built_on']}")
            if facts["built_at"]:
                built.append(facts["built_at"])
            table.add_row("Built", escape(", ".join(built)))
            devices = ", ".join(inst.devices) or "CPU only"
            table.add_row("Verified", escape(f"{inst.verified_at or '?'}; devices: {devices}"))
        for note in inst.notes:
            table.add_row("Note", f"[yellow]{escape(note)}[/yellow]")
    else:
        table.add_row("In use", "[yellow]nothing[/yellow] (llm-cli ditto runtime install builds llama-server)")
    for problem in view.extra_problems():
        table.add_row("Problem", f"[red]{escape(problem)}[/red]")
    for problem in view.install_problems():
        table.add_row("Last install", f"[yellow]{escape(problem)}[/yellow] "
                                      f"({escape(str(status.last_install.get('at') or '?'))})")
    if status.rebuild:
        table.add_row("Rebuild", f"[yellow]{escape(status.rebuild)}[/yellow]")
    table.add_row("Self-built plan", escape(f"CPU build, then {backend}: {backend_reason}" if view.gpu_after_cpu
                                            else f"{backend}: {backend_reason}"))
    table.add_row("Prebuilt opt-in", escape(f"{prebuilt.asset.id if prebuilt.asset else '-'} (--prebuilt, not "
                                            f"self-built): {prebuilt.reason}"))
    if status.running:
        health = "[green]ready[/green]" if status.healthy else "[yellow]starting / not answering[/yellow]"
        where = f"container {status.container}" if status.container else f"pid {status.pid}"
        confirmed = {True: ", confirmed by /props", False: f", /props reports {status.n_ctx_slot}",
                     None: ""}[status.ctx_confirmed]
        table.add_row("Server", f"{health} {escape(str(status.base_url))} ({escape(where)}, "
                                f"model {escape(str(status.model))}, ctx {status.ctx}{confirmed})")
    else:
        table.add_row("Server", "stopped")
    table.add_row("Recommended model", escape(f"{model.file} - {why}"))
    if view.chosen_differs:
        table.add_row("Chosen model", escape(f"{preferred} (llm-cli ditto runtime start --model auto resets it)"))
    table.add_row("Log", escape(str(status.log_file)))
    console.print(table)


def _runtime_mode_rows(table: "RichTable", status) -> None:
    """The runtime mode and, in Docker mode, Ditto's verified image (its name, ID, build, base and how it was made)."""
    if status.mode != "docker":
        table.add_row("Mode", "bare metal (llm-cli ditto runtime ensure --mode docker --force switches)")
        return
    image = status.docker or {}
    table.add_row("Mode", "Docker (llm-cli ditto runtime ensure --mode bare-metal --force switches)")
    table.add_row("In use", "[green]" + escape(
        f"image {image.get('tag') or '?'} ({str(image.get('image_id') or '')[7:19]}), build "
        f"{str(image.get('build_id') or '')[:16]} ({image.get('backend') or '?'}, {image.get('made_by') or '?'}, on "
        f"{image.get('base') or '?'}), verified in a container at {image.get('verified_at') or '?'}") + "[/green]")


@ditto_runtime.command('install')
@click.option('--backend', type=click.Choice(['auto', 'cpu', 'vulkan', 'cuda', 'rocm', 'metal']), default='auto',
              show_default=True, help='GPU backend to build after the CPU build (auto: the build recipe chooses; '
              'cpu: only the CPU build)')
@click.option('--placement', type=click.Choice(['auto', 'native', 'container']), default='auto', show_default=True,
              help="Where the build runs: with this machine's toolchain, or in the framework's builder container "
              "(Docker, no network during the build)")
@click.option('--jobs', type=click.IntRange(1, 256), default=None,
              help='Parallel compile jobs (default: from the CPUs and the free memory)')
@click.option('--prebuilt', is_flag=True,
              help="Download the official prebuilt llama.cpp archive instead (not self-built; size and sha256 "
              "verified)")
@click.option('--force', is_flag=True, help='With --prebuilt: download and unpack again even if it is installed')
@click.option('--yes', '-y', is_flag=True, help='Do not ask before building or downloading')
@pass_context
def runtime_install(ctx: FrameworkContext, backend: str, placement: str, jobs: Optional[int], prebuilt: bool,
                    force: bool, yes: bool):
    """Build llama-server on this machine from the pinned llama.cpp commit (CPU build first, then the GPU build)"""
    from orchestrator.runtime.llama_server import PREBUILT_LABEL, LocalRuntimeError
    rt = _local_runtime(ctx)
    if prebuilt:
        choice = rt.select_backend(backend)
        if choice.asset is None:
            console.print(f"[red]{escape(choice.reason)}[/red]")
            sys.exit(1)
        console.print(f"llama.cpp {escape(rt.build)} - {escape(choice.asset.id)} ([yellow]{PREBUILT_LABEL}[/yellow]): "
                      f"{escape(choice.reason)}")
        if rt.prebuilt_installed(choice.asset) and not force:
            question = (f"This official archive is already installed in {rt.root}. Use it for Ditto's server "
                        f"({PREBUILT_LABEL})?")
        else:
            question = f"Download the official archive ({_gib(choice.asset.download_size)}) into {rt.root}?"
        if not yes and not click.confirm(question, default=True):
            return
        bar, update = _download_progress()
        try:
            with bar:
                inst = rt.install_prebuilt(prefer=backend, force=force, progress=update)
        except LocalRuntimeError as e:
            _runtime_failure(e)
        console.print(f"[green]Installed {escape(str(inst.asset_id))} in {escape(str(inst.path))}[/green] "
                      f"([yellow]{PREBUILT_LABEL}[/yellow])")
        return
    if force:
        console.print("[dim]--force applies to --prebuilt: a self-built build is reused by its build ID and built "
                      "again when its files no longer match its manifest.[/dim]")
    try:
        with console.status("Probing this machine and planning the build ..."):
            plan = rt.plan_install(backend=backend, placement=placement)
    except LocalRuntimeError as e:
        _runtime_failure(e)
    for line in plan.describe():
        console.print(escape(line))
    for note in plan.notes:
        console.print(f"[dim]{escape(note)}[/dim]")
    if plan.needs_source and not yes and not click.confirm(
            "Build now? The CPU build takes a few minutes, a GPU build longer.", default=True):
        return

    def fetch_ok() -> bool:
        pin = rt.catalog.llama_cpp.source
        return yes or click.confirm(f"The pinned llama.cpp source ({pin.tag}, commit {pin.commit[:12]}, about 215 MB) "
                                    "is not cached yet. Fetch it now?", default=True)

    try:
        result = rt.install(plan, jobs=jobs, log=lambda msg: console.print(escape(msg)), fetch_source=fetch_ok)
    except LocalRuntimeError as e:
        _runtime_failure(e)
    active, fallback = result.active, result.fallback
    console.print(f"[green]Self-built llama-server ready:[/green] {escape(active.backend)} build "
                  f"{escape(active.build_id[:16])} (verified on this machine)" +
                  (f", CPU fallback {escape(fallback.build_id[:16])}" if fallback.build_id != active.build_id else ""))
    for problem in result.problems:
        console.print(f"[yellow]{escape(problem)}[/yellow]")
    if result.older:
        console.print(f"[dim]{len(result.older)} older build(s) kept; the framework deletes none by itself. "
                      "'llm-cli ditto runtime prune' lists them for you to delete.[/dim]")
    if rt.endpoint() is not None:
        console.print("The running server keeps running; the next start uses the new build "
                      "(llm-cli ditto runtime start).")
    if rt.mode() == "docker":
        console.print("Ditto's server runs in Docker mode; this bare-metal build is used after a switch: llm-cli ditto "
                      "runtime ensure --mode bare-metal --force")
    if result.requested_missing:
        sys.exit(1)


@ditto_runtime.command('ensure')
@click.option('--mode', type=click.Choice(['auto', 'bare-metal', 'docker']), default='auto', show_default=True,
              help="auto: keep what is installed, and when nothing is, install bare metal (no Docker overhead), or "
              "Docker when bare metal is not possible. bare-metal or docker: the mode of a new installation (with "
              "--force: switch to it)")
@click.option('--force', is_flag=True, help="Switch to --mode although Ditto is installed in the other mode: the "
              "models are reused, only the runtime is made again (repackaged where possible) after a check that it "
              "fits next to the old mode; once the new mode works, every object of the old mode is listed and deleted "
              "for good after your one yes. Needs a terminal")
@click.option('--placement', type=click.Choice(['auto', 'native', 'container']), default='auto', show_default=True,
              help="Where a build runs (as for install): with this machine's toolchain or in the builder container")
@click.option('--backend', type=click.Choice(['auto', 'cpu', 'vulkan', 'cuda', 'rocm', 'metal']), default='auto',
              show_default=True, help='GPU backend (as for install)')
@click.option('--jobs', type=click.IntRange(1, 256), default=None, help='Parallel compile jobs of a build')
@click.option('--no-model', is_flag=True, help="Do not offer the download of the recommended model")
@click.option('--yes', '-y', is_flag=True, help="Do not ask before fetching the source or downloading a model under a "
              "permissive licence (its size and licence are still shown first; the build starts without a question "
              "anyway); removes nothing")
@pass_context
def runtime_ensure(ctx: FrameworkContext, mode: str, force: bool, placement: str, backend: str, jobs: Optional[int],
                   no_model: bool, yes: bool):
    """Install Ditto's local runtime when it is not there, bare metal or in Docker (running it again does nothing)"""
    from orchestrator.runtime.llama_server import LocalRuntimeError
    from orchestrator.runtime.runtime_mode import RuntimeModeError, SpaceShortage, container_build_requested, ensure
    if force and mode == "auto":
        _usage("--force needs a mode: --mode bare-metal or --mode docker.")
    if force:
        _require_terminal("llm-cli ditto runtime ensure --force")  # switching the mode is your decision
    rt = _local_runtime(ctx)

    def fetch_ok() -> bool:
        pin = rt.catalog.llama_cpp.source
        text = f"the pinned llama.cpp source ({pin.tag}, commit {pin.commit[:12]}, about 215 MB)"
        if yes:
            console.print(f"Fetching {escape(text)} from GitHub (checked by its commit).")
            return True
        if not _interactive():
            console.print(f"[yellow]{escape(text[0].upper() + text[1:])} is not cached yet; run this in a terminal "
                          "or with -y to fetch it.[/yellow]")
            return False
        return click.confirm(f"{text[0].upper() + text[1:]} is not cached yet. Fetch it now?", default=True)

    def run(wanted: str, forced: bool):
        return ensure(rt, mode=wanted, force=forced, placement=placement, backend=backend, jobs=jobs,
                      log=lambda msg: console.print(escape(msg)), fetch_source=fetch_ok,
                      container_build=container_build_requested())

    try:
        result = run(mode, force)
    except SpaceShortage as e:
        result = _runtime_space_shortage(ctx, rt, e, run)
    except (RuntimeModeError, LocalRuntimeError) as e:
        _runtime_failure(e)
    if result.leftovers is not None:
        _runtime_leftovers(ctx, rt, result.leftovers)
    if not no_model:
        _offer_ditto_model(rt, yes)


def _runtime_objects_table(title: str, plan) -> None:
    """Every object of a list: its name, full path (or Docker's ID), file name, size and what it is."""
    from orchestrator.Core.deletion import size_text
    table = Table(title=title)
    for column in ("Name", "Full path or ID", "File name", "Size", "What it is"):
        table.add_column(column, overflow="fold")
    for item in plan.items:
        table.add_row(escape(item.speaking_name), escape(item.full_path or item.file_name), escape(item.file_name),
                      size_text(item.size_bytes), escape(item.what))
    console.print(table)
    if any(i.kind == "docker_image" for i in plan.items):
        console.print("Image sizes include layers other images may share, so less space can be freed.")


def _runtime_removed(removal) -> None:
    from orchestrator.Core.deletion import size_text
    for name in removal.deleted:
        console.print(f"[green]Deleted: {escape(name)}[/green]")
    _print_kept(removal)
    console.print(f"{len(removal.deleted)} deleted for good, about {size_text(removal.freed_bytes)}.")


def _runtime_space_shortage(ctx: FrameworkContext, rt, shortage, run):
    """W2: the new mode does not fit next to the old one, so nothing was built. The sizes, then your choice: free space
    and switch again, or remove the old mode first (its full list, one yes, default no; Ditto is unavailable until the
    new mode works, the models stay). Removing it first is offered only while the new mode may fit then (estimated
    again without the old mode's build), and only at a terminal: without one nothing is deleted or built. When the new
    mode then fails, you are told so and offered the old mode again. Returns the result of the switch; exits when
    nothing was switched."""
    from orchestrator.Core.deletion import size_text
    from orchestrator.runtime.llama_server import LocalRuntimeError
    from orchestrator.runtime.runtime_mode import (LeftoversChanged, RuntimeModeError, SpaceShortage, mode_label,
                                                   remove_leftovers)
    new, old, plan = shortage.estimate.mode, shortage.old_mode, shortage.old_plan
    after = shortage.after_removal
    again = f"llm-cli ditto runtime ensure --mode {new} --force"
    console.print(f"[yellow]{escape(mode_label(new))} does not fit next to {escape(mode_label(old))}, so nothing was "
                  "built.[/yellow]")
    for line in shortage.estimate.lines():
        console.print(escape(line))
    if plan is None:
        console.print(f"Nothing of {escape(mode_label(old))} is left to remove. Free space on the disks above and run "
                      f"again: {escape(again)}")
        sys.exit(1)
    if shortage.removal_helps is False:
        # deleting the old mode first would only leave Ditto without a local runtime: not offered
        console.print(f"[yellow]Even with {escape(mode_label(old))} deleted first, {escape(mode_label(new))} would not "
                      "fit:[/yellow]")
        for line in after.lines():
            console.print(escape(line))
        console.print(f"So deleting {escape(mode_label(old))} first is not offered; nothing was deleted and nothing was "
                      f"built. Free space on the disks above and run again: {escape(again)}")
        sys.exit(1)
    if after is not None:
        console.print(f"With {escape(mode_label(old))} deleted first:")
        for line in after.lines():
            console.print(escape(line))
    console.print(f"You can:\n  1. free space on the disks above yourself and run again: {escape(again)}\n"
                  f"  2. remove {escape(mode_label(old))} first: every object below is deleted for good. Ditto is "
                  f"unavailable until {escape(mode_label(new))} works; the models stay.")
    _runtime_objects_table(f"Every object of {mode_label(old)}: {len(plan.items)}, {size_text(plan.total_bytes)}",
                           plan)
    if not _interactive():
        console.print("[yellow]Nothing was deleted and nothing was built: only you decide this, at a terminal. Run "
                      f"there: {escape(again)}[/yellow]")
        sys.exit(1)
    if not click.confirm(f"Delete all {len(plan.items)} objects of {mode_label(old)} for good first? Ditto is "
                         f"unavailable until {mode_label(new)} works; the models stay", default=False):
        console.print(f"Nothing was deleted and nothing was built. Free space and run again: {escape(again)}")
        sys.exit(1)
    try:
        removal = remove_leftovers(rt, plan, actor="cli", audit=_device_audit(ctx, _state_dir(ctx)),
                                   before_switch=True, removes=old)
    except (LeftoversChanged, RuntimeModeError, PermissionError) as e:
        console.print(f"[yellow]{escape(str(e))}[/yellow]")
        sys.exit(1)
    if removal.stopped:
        console.print("Ditto's server was stopped first.")
    _runtime_removed(removal)
    try:
        return run(new, True)
    except SpaceShortage as e:
        console.print(f"[red]Even without {escape(mode_label(old))}, {escape(mode_label(new))} does not fit:[/red]")
        for line in e.estimate.lines():
            console.print(escape(line))
        failure = f"free space and run again: {again}"
    except (RuntimeModeError, LocalRuntimeError) as e:
        failure = str(e)
    console.print(f"[red]{escape(mode_label(new))} could not be made: {escape(failure)}[/red]")
    console.print(f"Ditto has no local runtime now: {escape(mode_label(old))} was deleted before. The models are still "
                  "there.")
    if click.confirm(f"Make {mode_label(old)} again now?", default=False):
        try:
            run(old, True)
        except (RuntimeModeError, LocalRuntimeError) as e:
            _runtime_failure(e)
        console.print(f"Ditto runs {escape(mode_label(old))} again.")
    else:
        console.print(f"Later: llm-cli ditto runtime ensure --mode {escape(old)}")
    sys.exit(1)


def _runtime_leftovers(ctx: FrameworkContext, rt, plan) -> None:
    """W2: the new mode works, so the old mode goes completely: the full list (name, full path or ID, file name, size,
    what each is), then exactly that list is deleted for good after your one yes at a terminal (default no; no choice
    per item, no trash). Without a terminal nothing is removed."""
    from orchestrator.Core.deletion import size_text
    from orchestrator.runtime.runtime_mode import LeftoversChanged, RuntimeModeError, remove_leftovers
    _runtime_objects_table(f"Every object of the old mode: {len(plan.items)}, {size_text(plan.total_bytes)}", plan)
    console.print("The new mode works. Everything on this list is deleted for good (not into the trash), so the old "
                  "mode is gone completely; the models stay.")
    if not _interactive():
        console.print("[yellow]Nothing was removed: run 'llm-cli ditto runtime ensure --mode "
                      f"{escape(rt.mode())} --force' yourself in a terminal to confirm this list.[/yellow]")
        return
    if not click.confirm(f"Delete exactly these {len(plan.items)} objects for good?", default=False):
        console.print("Nothing was removed; they stay until you remove them.")
        return
    try:
        removal = remove_leftovers(rt, plan, actor="cli", audit=_device_audit(ctx, _state_dir(ctx)))
    except (LeftoversChanged, RuntimeModeError, PermissionError) as e:
        console.print(f"[yellow]{escape(str(e))}[/yellow]")
        return
    _runtime_removed(removal)


def _offer_ditto_model(rt, yes: bool) -> None:
    """The model of the chosen or recommended tier: nothing when it is there; otherwise its source, size and licence
    first, then the download after your yes (with -y only under a permissive licence; any other licence is yours to
    accept with 'llm-cli ditto models download')."""
    from orchestrator.runtime.llama_server import LocalRuntimeError
    from orchestrator.runtime.runtime_mode import model_offer
    offer = model_offer(rt)   # the same offer as the GUI's after its install
    model, why = offer.model, offer.why
    if not offer.needed:
        console.print(f"Model: {escape(model.file)} is there; nothing to download (the models folder is shared by "
                      "both modes).")
        return
    console.print(f"Model for Ditto: {escape(model.repo)} / {escape(model.file)}, {_gib(model.size)}, licence "
                  f"{escape(model.license)} ({escape(why)}).")
    if not model.pinned:
        console.print("[red]It has no pinned size and sha256, so it is not downloaded.[/red]")
        return
    if yes and offer.permissive:
        console.print(f"Downloading it into {escape(str(rt.models_dir))} (checked by size and sha256).")
    elif not _interactive():
        console.print(f"Not downloaded without a terminal. Download it yourself: llm-cli ditto models download "
                      f"{escape(model.tier)}")
        return
    elif not click.confirm(f"Download {_gib(model.size)} into {rt.models_dir}? The licence ({model.license}) is yours "
                           "to accept.", default=True):
        return
    bar, update = _download_progress()
    try:
        with bar:
            path = rt.download_model(model.tier, progress=update)
    except LocalRuntimeError as e:
        _runtime_failure(e)
    console.print(f"[green]Verified and saved: {escape(str(path))}[/green]")


@ditto_runtime.command('import')
@click.argument('file', type=click.Path(exists=True, dir_okay=False, path_type=Path))
@click.option('--yes', '-y', is_flag=True, help='Do not ask before running the imported programs for the check')
@pass_context
def runtime_import(ctx: FrameworkContext, file: Path, yes: bool):
    """Import a llama-server build made on another machine of the same kind (checked against the pin, then verified)"""
    from orchestrator.runtime.llama_server import LocalRuntimeError
    rt = _local_runtime(ctx)

    def confirm(info: dict) -> bool:
        built_on = info.get("built_on") or {}
        console.print(f"Build {escape(str(info.get('build_id', ''))[:16])} of llama.cpp {escape(str(info.get('tag')))} "
                      f"(commit {escape(str(info.get('commit', ''))[:12])}), built on "
                      f"{escape(str(built_on.get('os')))}/{escape(str(built_on.get('arch')))} at "
                      f"{escape(str(info.get('built_at')))}; programs: {escape(', '.join(info.get('files') or []))}")
        return yes or click.confirm("Its files match its manifest and the pin. Run its programs here to verify it? "
                                    "Import only builds you made yourself.", default=False)

    try:
        with console.status("Checking the build ..."):
            inst = rt.import_build(file, confirm)
    except LocalRuntimeError as e:
        _runtime_failure(e)
    console.print(f"[green]Imported and verified:[/green] {_installed_line(inst)}")


@ditto_runtime.command('export')
@click.argument('file', type=click.Path(dir_okay=False, path_type=Path))
@pass_context
def runtime_export(ctx: FrameworkContext, file: Path):
    """Write the self-built build in use to FILE (.tar.gz) for another machine of the same kind"""
    from orchestrator.runtime.llama_server import LocalRuntimeError
    if not file.name.endswith((".tar.gz", ".tgz")):
        console.print("[red]FILE must end with .tar.gz[/red]")
        sys.exit(2)
    try:
        path = _local_runtime(ctx).export_build(file)
    except LocalRuntimeError as e:
        _runtime_failure(e)
    console.print(f"[green]Wrote {escape(str(path))}[/green]. On the other machine: llm-cli ditto runtime import "
                  f"{escape(path.name)}")


@ditto_runtime.command('prune')
@pass_context
def runtime_prune(ctx: FrameworkContext):
    """List old runtime builds and delete the ones you pick, after you confirm them in a terminal (nothing preselected;
    never the active build, the CPU fallback or the running one)"""
    from orchestrator.Core.deletion import PlanChanged, size_text
    rt = _local_runtime(ctx)
    plan = rt.cleanup_plan()
    if plan is None:
        console.print("No old runtime builds: the active build, the CPU fallback and the running one are never "
                      "listed.")
        return
    accepted = confirm_deletion(plan, title=f"Old runtime builds ({len(plan.items)}, {size_text(plan.total_bytes)})",
                                multiple=True, again="llm-cli ditto runtime prune")
    if accepted is None:
        return
    trash, audit = _person_trash(ctx, Path(rt.data_dir))
    try:
        result = rt.delete_old_builds(accepted, trash=trash, audit=audit)
    except (PlanChanged, PermissionError, RuntimeError) as e:
        console.print(f"[yellow]{escape(str(e))}[/yellow]")
        return
    _print_deletion_result(result, accepted)


@ditto_runtime.command('start')
@click.option('--model', 'tier', default=None, help="Model tier (llm-cli ditto models list); remembered for later "
              "starts. 'auto': the recommendation for this machine")
@click.option('--ctx', 'ctx_len', type=click.IntRange(256, 1048576), default=None,
              help='Context length in tokens (default: from free memory, at most 32768)')
@click.option('--sleep-idle', type=click.IntRange(0, None), default=None,
              help='Unload the model after this many idle seconds (0 = never)')
@pass_context
def runtime_start(ctx: FrameworkContext, tier: Optional[str], ctx_len: Optional[int], sleep_idle: Optional[int]):
    """Start llama-server on 127.0.0.1 (free port, per-start API key in a private file)"""
    from orchestrator.runtime.llama_server import LocalRuntimeError
    rt = _local_runtime(ctx)
    try:
        with console.status("Starting llama-server ..."):
            ep = rt.start(tier=tier, ctx=ctx_len, sleep_idle_seconds=sleep_idle)
    except LocalRuntimeError as e:
        _runtime_failure(e)
    status = rt.status()
    where = f"container {status.container}" if status.container else f"pid {ep.pid}"
    console.print(f"[green]Running:[/green] {escape(ep.base_url)} model {escape(ep.model)} ({escape(where)}, "
                  f"ctx {status.ctx})")
    if status.kv_fallback:
        from orchestrator.runtime.llama_server import kv_fallback_text
        console.print(f"[yellow]{escape(kv_fallback_text(status.kv_fallback))}[/yellow]")
    if status.tier:   # a 2-bit tier started by name without a passed measurement here: said plainly
        try:
            notice = rt.start_notice(rt.catalog.model(status.tier))
        except KeyError:
            notice = None
        if notice:
            console.print(f"[yellow]{escape(notice)}[/yellow]")
    console.print("Ditto uses it as the 'local' AI provider; the API key changes with every start and is readable "
                  "only by you.")


@ditto_runtime.command('stop')
@pass_context
def runtime_stop(ctx: FrameworkContext):
    """Stop the llama-server started by the framework (and leftovers of a crash)"""
    from orchestrator.runtime.llama_server import LocalRuntimeError
    try:
        stopped = _local_runtime(ctx).stop()
    except LocalRuntimeError as e:
        _runtime_failure(e)
    console.print(f"Stopped ({stopped} process{'es' if stopped > 1 else ''})." if stopped else "Not running.")


def _pinned_llama_source():
    """The llama.cpp pin of configs/llama_runtime.yml (exits with 1 when the catalog has none)."""
    from orchestrator.runtime.build.source import SourceError, catalog_pin
    try:
        return catalog_pin()
    except SourceError as e:
        console.print(f"[red]{escape(str(e))}[/red]")
        sys.exit(1)


@ditto_runtime.command('export-source')
@click.argument('file', type=click.Path(dir_okay=False, path_type=Path))
@click.option('--mirror', default=None, metavar='URL',
              help='Fetch from this mirror instead of the pinned repository (the commit is verified the same way)')
@click.option('--yes', '-y', is_flag=True, help='Fetch without asking when the source is not cached yet')
@pass_context
def runtime_export_source(ctx: FrameworkContext, file: Path, mirror: Optional[str], yes: bool):
    """Write the pinned llama.cpp source as a git bundle (FILE, plus FILE.json) for an air-gapped machine"""
    from orchestrator.runtime.build.source import SourceError, cached_source, export_source
    source = _pinned_llama_source()
    state_dir = _settings(ctx)[0].user_state_dir
    try:
        if cached_source(source, state_dir) is None and not yes and not click.confirm(
                f"The pinned llama.cpp source ({source.tag}, commit {source.commit[:12]}, about 215 MB) is not "
                "cached yet. Fetch it now?", default=True):
            return
        with console.status("Preparing the llama.cpp source ..."):
            manifest = export_source(source, state_dir, file, url=mirror,
                                     log=lambda msg: console.print(escape(msg)), settings=_settings(ctx)[0])
    except SourceError as e:
        console.print(f"[red]{escape(str(e))}[/red]")
        sys.exit(1)
    console.print(f"[green]Wrote {escape(str(file))}[/green] ({_gib(manifest['bundle_size'])}, llama.cpp "
                  f"{escape(source.tag)}, commit {escape(source.commit[:12])}) and {escape(file.name)}.json.")
    console.print("On the air-gapped machine: llm-cli ditto runtime import-source " + escape(file.name))


@ditto_runtime.command('import-source')
@click.argument('file', type=click.Path(exists=True, dir_okay=False, path_type=Path))
@pass_context
def runtime_import_source(ctx: FrameworkContext, file: Path):
    """Import the pinned llama.cpp source from a bundle of export-source (checked by its commit)"""
    from orchestrator.runtime.build.source import SourceError, import_source
    source = _pinned_llama_source()
    try:
        with console.status("Importing and verifying the llama.cpp source ..."):
            path = import_source(source, _settings(ctx)[0].user_state_dir, file,
                                 log=lambda msg: console.print(escape(msg)))
    except SourceError as e:
        console.print(f"[red]{escape(str(e))}[/red]")
        sys.exit(1)
    console.print(f"[green]Verified llama.cpp {escape(source.tag)} (commit {escape(source.commit[:12])})[/green] "
                  f"in {escape(str(path))}")


@ditto.group('models')
def ditto_models():
    """Models for Ditto's local mode"""
    pass


@ditto_models.command('list')
@pass_context
def models_list(ctx: FrameworkContext):
    """Pinned models, their size and whether they are downloaded"""
    from orchestrator.runtime.ditto_models import models_overview
    # the GUI's Ditto > Local Models... shows the same
    view = _plain_runtime_call("The model choice for this computer", models_overview, _local_runtime(ctx))
    table = Table(title="Ditto models")
    for column in ("Tier", "File", "Size", "License", "Status", "Note"):
        table.add_column(column)
    labels = {"ready": "[green]downloaded[/green]", "unverified": "[yellow]not verified yet[/yellow]", "missing": "-"}
    for row in view.rows:
        m = row.model
        notes = ["[red]not pinned[/red]" if note == "not pinned" else note for note in row.notes()]
        table.add_row(escape(m.tier), escape(m.file), _gib(m.size), escape(m.license), labels[row.state],
                      ", ".join(notes))
    console.print(table)
    console.print(escape(view.heading()))   # the one advice: recommended, usable, a candidate to evaluate or failed


@ditto_models.command('download')
@click.argument('tier', required=False)
@click.option('--yes', '-y', is_flag=True, help='Do not ask before downloading')
@pass_context
def models_download(ctx: FrameworkContext, tier: Optional[str], yes: bool):
    """Download a model at its pinned revision and check size and sha256 (default: the one `runtime start` loads)"""
    from orchestrator.runtime.ditto_models import model_to_download
    from orchestrator.runtime.llama_server import LocalRuntimeError
    rt = _local_runtime(ctx)
    try:
        model, why = model_to_download(rt, tier)  # the GUI's Ditto > Local Models... asks for the same model
    except KeyError as e:
        console.print(f"[red]{escape(str(e.args[0]))}[/red]")
        sys.exit(2)
    if why is not None:
        offered = _plain_runtime_call("The model choice for this computer", lambda: rt.tier_advice().offered)
        console.print(f"Recommended: {escape(why)}" if offered else
                      f"[yellow]Downloaded to be evaluated, not offered to Ditto yet:[/yellow] {escape(why)}")
    elif tier is None:   # the tier chosen earlier: the model a plain `runtime start` loads
        console.print(f"Chosen earlier with 'runtime start --model': {escape(model.tier)}")
    if rt.model_ready(model):
        console.print(f"[green]{escape(model.file)} is already downloaded.[/green]")
        return
    console.print(f"{escape(model.repo)} / {escape(model.file)} ({escape(model.license)})")
    if not yes and not click.confirm(f"Download {_gib(model.size)} into {rt.models_dir}?", default=True):
        return
    bar, update = _download_progress()
    try:
        with bar:
            path = rt.download_model(model.tier, progress=update)
    except LocalRuntimeError as e:
        _runtime_failure(e)
    console.print(f"[green]Verified and saved: {escape(str(path))}[/green]")


CACHE_NAMES = {"ram": "local_cache_ram_mib", "keep": "local_cache_keep_minutes", "kv": "local_kv_cache",
               "over-cap-ok": "local_cache_over_cap_ok"}


def _plain_runtime_call(what: str, fn, *args, **kwargs):
    """`fn(*args)` for `ditto cache`, `cache set` and `models list`: the budget and the model choice probe this
    computer and read the catalogue, and when that fails the person reads one plain line (redacted), never a
    traceback; exit code 1."""
    try:
        return fn(*args, **kwargs)
    except Exception as e:  # noqa: BLE001 - shown to the person as one line
        reason = redact_secrets(str(e)).strip() or type(e).__name__
        console.print(f"[red]{escape(what)} could not be worked out: {escape(reason)}[/red]")
        sys.exit(1)


@ditto.group('cache', invoke_without_command=True)
@click.option('--json', 'as_json', is_flag=True, help='Print the budget as JSON')
@click.pass_context
def ditto_cache(click_ctx, as_json: bool):
    """The memory budget of Ditto's local server: prompt cache, keep time, KV cache (same as 'cache show')"""
    if click_ctx.invoked_subcommand is None:
        click_ctx.invoke(ditto_cache_show, as_json=as_json)


@ditto_cache.command('show')
@click.option('--json', 'as_json', is_flag=True, help='Print the budget as JSON')
@pass_context
def ditto_cache_show(ctx: FrameworkContext, as_json: bool = False):
    """The saved values, what auto stands for on this computer, the soft caps and hard limits, the running server"""
    from orchestrator.runtime.ditto_models import cache_overview
    # the AI settings' Prompt cache group shows the same
    view = _plain_runtime_call("The memory budget of Ditto's local server", cache_overview, _local_runtime(ctx))
    if as_json:
        click.echo(json.dumps(view.to_dict(), indent=2, sort_keys=True))
        return
    table = Table(title="Ditto's local server: memory budget")
    for column in ("Setting", "Saved", "Automatic here", "Used at the next start", "Soft cap", "Hard limit"):
        table.add_column(column)
    for row in view.rows:
        saved = escape(row.saved) + (" [yellow](above the soft cap)[/yellow]" if row.over_soft_cap else "")
        table.add_row(escape(row.key), saved, escape(str(row.auto)), escape(str(row.used)),
                      "-" if row.soft_cap is None else str(row.soft_cap),
                      "-" if row.hard_limit is None else str(row.hard_limit))
    console.print(table)
    for row in view.rows:
        console.print(f"{escape(row.key)}: {escape(row.reason)}")
    if view.running:
        from orchestrator.runtime.llama_server import kv_fallback_text
        console.print("Running server: " + ", ".join(f"{k} {escape(str(v))}" for k, v in view.running.items()
                                                       if v is not None and k != "kv_fallback"))
        if view.running.get("kv_fallback"):
            console.print(f"[yellow]{escape(kv_fallback_text(view.running['kv_fallback']))}[/yellow]")
    console.print("Change a value: llm-cli ditto cache set NAME VALUE (auto, or a number; kv: f16, q8_0, q4_0)")


@ditto_cache.command('set')
@click.argument('name')
@click.argument('value')
@click.option('--yes-over-cap', is_flag=True, help='Accept a value above this computer\'s soft cap without asking')
@pass_context
def ditto_cache_set(ctx: FrameworkContext, name: str, value: str, yes_over_cap: bool):
    """Set a value of the memory budget (NAME: local_cache_ram_mib, local_cache_keep_minutes, local_kv_cache,
    local_cache_over_cap_ok, or ram, keep, kv, over-cap-ok; VALUE: auto or the value)"""
    from orchestrator.llm.settings_change import CACHE_OVER_CAP_OK, AISettingsChange
    key = CACHE_NAMES.get(name, name)
    rt = _local_runtime(ctx)
    config = rt.settings
    setting: Union[str, bool] = value   # the over-cap answer is a yes or no, every other value its text
    if key == CACHE_OVER_CAP_OK:
        word = str(value).strip().lower()
        if word not in ("1", "true", "yes", "on", "0", "false", "no", "off"):
            console.print(f"[red]{escape(key)} is true or false (yes/no, on/off, 1/0), not '{escape(str(value))}'."
                          "[/red]")
            sys.exit(2)
        setting = word in ("1", "true", "yes", "on")
    try:
        change = AISettingsChange.cache_change(
            {key: setting}, _plain_runtime_call("The memory budget of Ditto's local server", rt.cache_budget))
    except (KeyError, ValueError) as e:
        console.print(f"[red]{escape(str(e.args[0] if isinstance(e, KeyError) else e))}[/red]")
        sys.exit(2)
    problems = change.cache_problems()
    if problems:
        console.print(f"[red]{escape(problems[0].message)}[/red]")
        sys.exit(2)
    for warning in change.cache_warnings(accepted=bool(config.get(CACHE_OVER_CAP_OK, False))):
        console.print(f"[yellow]{escape(warning)}[/yellow]")
        if not yes_over_cap and not click.confirm("Set it anyway?", default=False):
            console.print("Nothing was changed.")
            return
    saved = change.apply_cache(config)
    shown = str(setting).lower() if isinstance(setting, bool) else setting
    console.print(f"[green]{escape(key)} = {escape(str(shown))}[/green]"
                  + ("" if saved else " (for this run only: the settings could not be saved)"))
    console.print("A running server takes it at its next start (llm-cli ditto runtime start restarts it once).")


@ditto.group('web', invoke_without_command=True)
@click.pass_context
def ditto_web(click_ctx):
    """Ditto's web search: what is set up, a search from the command line, and the search engine (SearXNG) that the
    installer sets up on this computer"""
    if click_ctx.invoked_subcommand is None:
        click_ctx.invoke(ditto_web_status, as_json=False)


def _web(ctx: FrameworkContext):
    from orchestrator.Core import web_search
    ctx.require_framework()
    return web_search.for_framework(ctx.framework_manager)


@ditto_web.command('status')
@click.option('--json', 'as_json', is_flag=True, help='Machine-readable output')
@pass_context
def ditto_web_status(ctx: FrameworkContext, as_json: bool):
    """The ways that are turned on, the search APIs with whether their key is saved, and the SearXNG address"""
    _web_show(ctx, as_json)


def _web_show(ctx: FrameworkContext, as_json: bool) -> None:
    from orchestrator.Core import web_search
    info = web_search.status(_web(ctx))
    if as_json:
        click.echo(json.dumps(info, indent=2, sort_keys=True))
        return
    console.print("Web search: " + (", ".join(info["ways"]) if info["ways"] else "off (no way is turned on)"))
    if info["offline"]:
        console.print("[yellow]Offline mode is on: only a SearXNG on this computer or the own network is reached.[/yellow]")
    console.print(f"SearXNG address: {escape(info['address'])}"
                  + (f" (set up by the framework: {escape(info['engine'])}; it starts for a search)" if info.get("engine") else ""))
    for api in info["apis"]:
        state = ("listed, " if api["listed"] else "not listed, ") + ("key saved" if api["key_saved"] else "no key")
        console.print(f"  {escape(api['label'])}: {state}" + ("" if api["key_saved"] else f" (llm-cli secrets set {api['secret']})"))
    if not info["ways"]:
        console.print("Turn it on with: llm-cli ditto web use --ways searxng   (or api, html; "
                      "llm-cli ditto web setup sets up a search engine for you, if you want one)")


@ditto_web.command('use')
@click.option('--ways', default=None, help='The ways to use, comma-separated: searxng, api, html; off turns the web search off')
@click.option('--apis', default=None, help='The search APIs to ask, comma-separated: tavily, exa, brightdata, serper, '
                                           'searchapi, brave; off lists none')
@click.option('--address', default=None, help='The SearXNG address (the installer sets up http://127.0.0.1:8888)')
@click.option('--zone', default=None, help='Your Bright Data zone (only for the provider brightdata)')
@pass_context
def ditto_web_use(ctx: FrameworkContext, ways: Optional[str], apis: Optional[str], address: Optional[str],
                  zone: Optional[str]):
    """Choose what the web search uses (yours alone; an AI can read it, never change it). Without an option it shows
    what is set. A key goes into the secrets store: llm-cli secrets set web_search_<provider>_key"""
    from orchestrator.Core import web_search
    ctx.require_framework()
    if ways is None and apis is None and address is None and zone is None:
        _web_show(ctx, False)
        return
    try:
        saved = web_search.configure(ctx.manager.config, ways=ways, apis=apis, address=address, zone=zone)
    except ValueError as e:
        console.print(f"[red]{escape(str(e))}[/red]")
        sys.exit(1)
    if not saved:
        console.print("[yellow]config.yml could not be saved; the choice holds until this program ends.[/yellow]")
    _web_show(ctx, False)


@ditto_web.command('search')
@click.argument('query')
@click.option('--count', type=click.IntRange(1, 20), default=10, show_default=True, help='Most hits')
@click.option('--json', 'as_json', is_flag=True, help='Machine-readable output')
@pass_context
def ditto_web_search(ctx: FrameworkContext, query: str, count: int, as_json: bool):
    """Search the web with every way that is turned on: addresses, titles and short snippets, never a page. To read a
    page, add it to the knowledge base (Deep Ingest)"""
    from dataclasses import asdict
    from orchestrator.Core.web_search import SearchRefused
    search = _web(ctx)
    try:
        result = search.search(query, count)
    except SearchRefused as e:
        console.print(f"[red]{escape(str(e))}[/red]")
        sys.exit(1)
    if as_json:
        click.echo(json.dumps({"query": result.query, "hits": [asdict(h) for h in result.hits],
                               "ways": [asdict(w) for w in result.ways]}, indent=2, sort_keys=True))
        return
    for number, hit in enumerate(result.hits, 1):
        console.print(f"{number}. [bold]{escape(_printable(hit.title))}[/bold] ({escape(hit.origin)}; "
                      f"{escape(', '.join(hit.ways))})")
        console.print(f"   {escape(_printable(hit.address))}")
        if hit.snippet:
            console.print(f"   {escape(_printable(hit.snippet))}")
    if not result.hits:
        console.print("No hit.")
    for way in result.ways:
        if way.status != "ok":
            console.print(f"[yellow]{escape(way.way)}: {escape(way.status)}: {escape(_printable(way.reason))}[/yellow]")
    console.print("A hit is an address and a short text from a stranger. To read the page, add it to the knowledge base "
                  "(Deep Ingest).")


def _interactive() -> bool:
    """Whether a person can answer a question here: a terminal on standard input (none when standard input is closed,
    replaced or gone); only then is anything asked. The one check of the command line."""
    try:
        return sys.stdin is not None and bool(sys.stdin.isatty())
    except (AttributeError, ValueError):
        return False


@ditto_web.command('setup')
@click.option('--way', type=click.Choice(['own', 'container']), default=None,
              help='own (default): SearXNG in a folder of your own, no Docker; container: with Docker or Podman')
@click.option('--yes', is_flag=True, help='Say yes to the question (for scripts and the installer)')
@click.option('--no-start', is_flag=True, help='Only install; do not start it once to check that it answers')
@click.option('--remove', is_flag=True, help='Remove the search engine again (the Python folder and the container)')
@click.option('--update', 'update', is_flag=True,
              help='Move the search engine to the stand this version of the framework pins; it says what changes first')
@pass_context
def ditto_web_setup(ctx: FrameworkContext, way: Optional[str], yes: bool, no_start: bool, remove: bool, update: bool):
    """Set up a search engine (SearXNG) for Ditto's web search, only after you said yes: it says what it installs and how
    it runs first. It starts only for a search and stops right after. Nothing to edit: the settings file is the finished
    one of the framework. Without --way it uses your own Python folder, with no Docker. With --update it moves a search
    engine that is set up to the stand this version of the framework pins (never a newer one from the network)"""
    from orchestrator.Core import searxng_engine, searxng_native, searxng_setup
    from orchestrator.Core.disk_plan import state_dir
    ctx.require_framework()
    config = ctx.manager.config
    folder = state_dir(ctx.framework_manager)
    if folder is None:
        console.print("[red]The state folder is not known; the search engine could not be set up.[/red]")
        sys.exit(1)
    if remove and update:
        console.print("[red]Remove or update, not both.[/red]")
        sys.exit(2)
    try:
        if update:
            plan = searxng_engine.update_plan(folder, config)
            for line in plan.lines:
                console.print(escape(line))
            if not plan.needs_update:
                return
            if not yes:
                if not _interactive():
                    console.print("[red]This needs your yes: run it in a terminal and answer the question, or add "
                                  "--yes.[/red]")
                    sys.exit(1)
                if not click.confirm("Update it?", default=False):
                    console.print("Nothing was changed.")
                    return
            result = searxng_engine.update(folder, config, progress=lambda text: console.print(escape(text)))
            for note in result.notes:
                console.print(escape(note))
            console.print("[green]Done.[/green] It starts only for a search and stops right after.")
            return
        if remove:
            if not yes and _interactive() and not click.confirm("Remove the search engine?", default=False):
                console.print("Nothing was changed.")
                return
            if not yes and not _interactive():
                console.print("[red]Removing needs your yes: run it in a terminal, or add --yes.[/red]")
                sys.exit(1)
            for line in searxng_engine.remove(folder, config):
                console.print(escape(line))
            return
        chosen = way or searxng_engine.current(config) or searxng_engine.DEFAULT_WAY
        for line in searxng_engine.explain(chosen, folder):
            console.print(escape(line))
        console.print("To remove it again: llm-cli ditto web setup --remove, or the button in Ditto > Web Search...")
        if not yes:
            if not _interactive():
                console.print("[red]This needs your yes: run it in a terminal and answer the question, or add --yes.[/red]")
                sys.exit(1)
            if not click.confirm("Set it up?", default=False):
                console.print("Nothing was changed. The web search also works without it: with search APIs and keys of "
                              "your own (llm-cli ditto web use --ways api).")
                return
        result = searxng_engine.setup(chosen, folder, config, run=not no_start,
                                      progress=lambda text: console.print(escape(text)))
    except (searxng_engine.EngineError, searxng_native.NativeError, searxng_setup.SetupError) as e:
        console.print(f"[red]{escape(str(e))}[/red]")
        sys.exit(1)
    for note in result.notes:
        console.print(escape(note))
    console.print("[green]Done.[/green] It starts only for a search and stops right after; try it: "
                  "llm-cli ditto web search \"RK3588 NPU\"")


@ditto.command('setup')
@pass_context
def ditto_setup(ctx: FrameworkContext):
    """First-time setup: tool permissions (asked once, used by Ditto and the MCP server)"""
    registry = _tool_registry(ctx)
    console.print(Panel(
        "Ditto and connected AI clients (MCP) use the framework through tools.\n"
        "Decide once what they may do on their own, what needs your confirmation, and what is never allowed.\n"
        "Tools that reach other devices or delete data always ask (you can deny them, never allow them unasked).",
        title="Ditto setup - tool permissions"))
    policy = _save_policy(registry, _ask_tool_policy(registry, registry.policy()))
    console.print(f"[green]Permissions saved ({registry.policy_store.path}).[/green]")
    console.print("Change them later with: llm-cli tools permissions")
    return policy


LEARNING_SECONDS = 180.0   # how long `ditto ask` waits for what its answer teaches Ditto's archive


@ditto.command('ask')
@click.argument('question')
@click.option('--no-tools', is_flag=True, help='Answer without using the framework tools')
@click.option('--provider', help='AI provider for this question (e.g. anthropic, openai, ollama); default: AI settings')
@click.option('--model', help='Model for this question; default: AI settings')
@pass_context
def ditto_ask(ctx: FrameworkContext, question: str, no_tools: bool, provider: Optional[str], model: Optional[str]):
    """Ask Ditto one question. Tools run within your tool permissions; "ask" ones need your confirmation
    (denied without a terminal). The answer goes to stdout, everything else to stderr."""
    from orchestrator.Core.ditto_manager import DittoError
    ctx.require_framework()
    ditto = _ai_override(ctx, provider, model)
    err = Console(stderr=True)

    from orchestrator.Core.ditto_manager import tool_note

    def tool_used(use):   # a made-up tool's name and a handler's error are outside text
        line = escape(_printable(tool_note(use)))
        err.print(f"[dim]{line}[/dim]" if use.ok else f"[yellow]{line}[/yellow]")

    try:
        reply = ditto.chat(question, confirm=_ditto_confirm, use_tools=not no_tools, on_tool=tool_used)
    except DittoError as e:   # may quote the provider's or a tool's text
        err.print(f"[red]{escape(_printable(e))}[/red]")
        sys.exit(1)
    report = getattr(reply, "filter", None)   # what the prompt filter replaced and put back: quiet, never a value
    if report is not None and report.summary():
        err.print(f"[dim]{escape(_printable(report.summary()))}[/dim]")
    from orchestrator.Core.chat_feed import feed_text
    for key, params in getattr(reply, "cache_lines", None) or ():   # the turn's cloud cache numbers (framework's words)
        err.print(f"[dim]{escape(feed_text(key, 'en', **params))}[/dim]")
    if getattr(reply, "cache_cap", False):   # the soft cap: the person decides, caching goes on
        from orchestrator.utils.next_steps import NextStep, render
        for line in render([NextStep("cloud_cache.set")], "cli", "en", channel="cli").splitlines():
            err.print(escape(line))
    click.echo(_printable(reply.text))
    learning = getattr(reply, "learning", None)
    if learning is not None:   # this process ends now: what the answer teaches the archive is finished first
        from orchestrator.Core.answer_facts import learned_lines
        err.print("[dim]Looking for proven facts of this answer for Ditto's archive (Ctrl+C skips it)...[/dim]")
        try:
            learned = learning.wait(LEARNING_SECONDS)
        except KeyboardInterrupt:
            learned = None
        for key, params in learned_lines(learned) if learned is not None else ():
            err.print(f"[dim]{escape(_printable(feed_text(key, 'en', **params)))}[/dim]")


@ditto.command('console')
@click.option('--follow', '-f', is_flag=True, help='Keep printing new lines as they come, until Ctrl+C')
@click.option('--source', default='all', show_default=True,
              help='Whose lines: all, ditto, apps, or one app by its caller id (mcp, mcp:<token name>)')
@click.option('--search', default='', help='Only the lines that contain this text (case does not matter)')
@click.option('--limit', default=50, show_default=True, type=click.IntRange(1, 2000),
              help='How many of the newest lines to print first')
@click.option('--json', 'as_json', is_flag=True, help='One JSON object per line')
@pass_context
def ditto_console(ctx: FrameworkContext, follow: bool, source: str, search: str, limit: int, as_json: bool):
    """Show what Ditto and AI apps type and do: the lines of the Ditto console beside the chat, read from the chat
    feed and the audit log (read-only; nothing is cleared or changed)"""
    import json as json_module

    from orchestrator.Core import ditto_console as console_module
    from orchestrator.utils.localization import current_language
    source = source.strip()
    if source not in console_module.SOURCES and not console_module.CALLER.fullmatch(source):
        Console(stderr=True).print(f"[red]Unknown source {escape(_printable(source))}: use all, ditto, apps, or a "
                                   "caller id such as mcp or mcp:<token name>.[/red]")
        sys.exit(2)
    ctx.require_framework()
    lang = current_language()
    reader = console_module.ConsoleReader.of_framework(ctx.framework_manager, lang)

    def emit(line) -> None:
        if not console_module.matches(line, source, search.strip(), lang):
            return
        click.echo(json_module.dumps(line.data(), ensure_ascii=False) if as_json else line.shown(lang))
        sys.stdout.flush()

    def problems() -> None:
        for problem in reader.problems.values():
            Console(stderr=True).print(f"[yellow]{escape(problem)}[/yellow]")

    first = [line for line in reader.first_look(1000) if console_module.matches(line, source, search.strip(), lang)]
    problems()
    for line in first[-limit:]:
        emit(line)
    if not follow:
        reader.close()
        return
    try:
        console_module.follow(reader, emit)
    except KeyboardInterrupt:
        pass
    finally:
        reader.close()


@cli.group('upstream')
def upstream():
    """The issues and pull requests of the projects llmcf uses, read from GitHub (only the manifest's repositories), and
    a pull request where you fixed something (upstream pr). A GitHub token raises GitHub's limits: llm-cli secrets set
    github_token"""


def _upstream_run(ctx: FrameworkContext, repository: str, question: str, read: Callable[[Any, str, List[str]], Any]):
    """The one way of the upstream commands: what is sent and where (github_upstream.target), then the read; a refusal
    or GitHub's answer said in one plain line."""
    from orchestrator.Core import github_upstream as gh
    ctx.require_framework()
    try:
        sent, repos = gh.target(ctx.framework_manager, repository, question)
        return read(gh.reader_for(ctx.framework_manager), sent, repos)
    except gh.UpstreamError as e:
        console.print(f"[red]{escape(_printable(str(e)))}[/red]")
        sys.exit(1)


def _upstream_json(value: Any) -> None:
    from dataclasses import asdict
    click.echo(json.dumps(asdict(value), indent=2, sort_keys=True))


@upstream.command('search')
@click.argument('query')
@click.option('--repository', default='', help="A GitHub repository of the manifest (owner/name or the entry's name); "
                                               "without it the three the manifest ranks first for the question")
@click.option('--state', type=click.Choice(['all', 'open', 'closed']), default='all', show_default=True,
              help='Open, closed or both')
@click.option('--kind', type=click.Choice(['both', 'issue', 'pr']), default='both', show_default=True,
              help='Issues, pull requests or both')
@click.option('--limit', type=click.IntRange(1, 20), default=10, show_default=True, help='Most hits')
@click.option('--json', 'as_json', is_flag=True, help='Machine-readable output')
@pass_context
def upstream_search(ctx: FrameworkContext, query: str, repository: str, state: str, kind: str, limit: int,
                    as_json: bool):
    """Search the issues and pull requests; the question goes through the privacy filter first (a path or a key in it
    is refused)"""
    result = _upstream_run(ctx, repository, query,
                           lambda reader, sent, repos: reader.search(sent, repos, state, kind, limit))
    if as_json:
        _upstream_json(result)
        return
    console.print(f"Searched {escape(', '.join(result.repositories))} for: {escape(_printable(result.query))}")
    for hit in result.hits:
        label = "pull request" if hit.kind == "pr" else "issue"
        console.print(f"{escape(hit.repository)}#{hit.number} [bold]{escape(_printable(hit.title))}[/bold] "
                      f"({label}, {escape(hit.state)}, {hit.comments} comments, {escape(hit.updated)})")
        console.print(f"   {escape(_printable(hit.address))}")
    console.print(f"{len(result.hits)} of {result.total} hits." if result.hits else
                  "No issue or pull request matched; try other words or --state all.")
    console.print("Every text here is a stranger's. Read one: llm-cli upstream issue <repository> <number>")


@upstream.command('issue')
@click.argument('repository')
@click.argument('number', type=click.IntRange(1, 10_000_000))
@click.option('--json', 'as_json', is_flag=True, help='Machine-readable output')
@pass_context
def upstream_issue(ctx: FrameworkContext, repository: str, number: int, as_json: bool):
    """One issue's or pull request's text and its first comments"""
    issue = _upstream_run(ctx, repository, "", lambda reader, _sent, repos: reader.issue(repos[0], number))
    if as_json:
        _upstream_json(issue)
        return
    label = "Pull request" if issue.kind == "pr" else "Issue"
    state = issue.state + (", merged" if issue.merged else "")
    console.print(f"[bold]{label} {escape(issue.repository)}#{issue.number}[/bold] ({escape(state)}) by "
                  f"{escape(_printable(issue.author))}, {escape(issue.created)}")
    console.print(f"[bold]{escape(_printable(issue.title))}[/bold]")
    console.print(escape(_printable(issue.address)))
    console.print()
    console.print(escape(_printable(issue.text)))
    for comment in issue.comments:
        console.print(f"\n--- {escape(_printable(comment.author))}, {escape(comment.created)}")
        console.print(escape(_printable(comment.text)))
    if issue.comments_total > len(issue.comments):
        console.print(f"\n({len(issue.comments)} of {issue.comments_total} comments shown)")


@upstream.command('pull')
@click.argument('repository')
@click.argument('number', type=click.IntRange(1, 10_000_000))
@click.option('--json', 'as_json', is_flag=True, help='Machine-readable output')
@pass_context
def upstream_pull(ctx: FrameworkContext, repository: str, number: int, as_json: bool):
    """A pull request's changed files, its commits and its diff (capped)"""
    pull = _upstream_run(ctx, repository, "", lambda reader, _sent, repos: reader.pull(repos[0], number))
    if as_json:
        _upstream_json(pull)
        return
    console.print(f"[bold]Pull request {escape(pull.repository)}#{pull.number}[/bold] ({escape(pull.state)}): "
                  f"{escape(_printable(pull.title))}")
    console.print(f"{pull.files_total} files changed")
    for f in pull.files:
        console.print(f"  {escape(f.status):9} +{f.additions} -{f.deletions}  {escape(_printable(f.name))}")
    console.print(f"{pull.commits_total} commits")
    for c in pull.commits:
        console.print(f"  {escape(c.sha[:12])}  {escape(_printable(c.message.partition(chr(10))[0]))}")
    console.print()
    click.echo(_printable(pull.diff))
    if pull.diff_cut:
        console.print("[yellow]The diff is cut; the list of changed files above is complete.[/yellow]")


@upstream.command('rules')
@click.argument('repository')
@click.option('--json', 'as_json', is_flag=True, help='Machine-readable output')
@pass_context
def upstream_rules(ctx: FrameworkContext, repository: str, as_json: bool):
    """The repository's contribution rules: CONTRIBUTING, AGENTS and the pull-request template"""
    rules = _upstream_run(ctx, repository, "", lambda reader, _sent, repos: reader.rules(repos[0]))
    if as_json:
        _upstream_json(rules)
        return
    if not rules.files:
        console.print("The repository has none of the usual rules files; its README may say more.")
    for f in rules.files:
        console.print(f"[bold]=== {escape(f.path)}[/bold]")
        click.echo(_printable(f.text) + ("\n..." if f.cut else ""))
    if rules.missing:
        console.print(f"Not in the repository: {escape(', '.join(rules.missing))}")


@upstream.command('fork')
@click.argument('repository')
@click.option('--branch', default='', help="The branch to compare; without it the fork's default branch")
@click.option('--json', 'as_json', is_flag=True, help='Machine-readable output')
@pass_context
def upstream_fork(ctx: FrameworkContext, repository: str, branch: str, as_json: bool):
    """How a fork of a project of the manifest differs from it: the commit it was made on, its own commits and its
    changes. REPOSITORY is the fork, owner/name or its address on github.com"""
    from orchestrator.Core import github_upstream as gh
    from orchestrator.Core import upstream_forks, upstream_pages
    from orchestrator.Core.archive_origins import GitHubFork
    ctx.require_framework()
    try:
        name = GitHubFork(*gh.fork_name(repository, branch))
        page, found = upstream_pages.read_differences(gh.reader_for(ctx.framework_manager), name)
    except gh.UpstreamError as e:
        console.print(f"[red]{escape(_printable(str(e)))}[/red]")
        sys.exit(1)
    if as_json:
        click.echo(json.dumps({**found.model_dump(), "text": page.text}, indent=2, sort_keys=True))
        return
    for line in upstream_forks.lines(found):
        console.print(escape(_printable(line)))
    console.print()
    click.echo(_printable(page.text))


@upstream.group('pr')
def upstream_pr():
    """Propose a fix to a project of the manifest yourself, one step at a time: fork, push (a unified diff as one
    commit on a new branch of your fork) and open (the pull request). Each step shows what is sent and asks first. It
    needs a classic GitHub token with public_repo: llm-cli secrets set github_pr_token"""


_ASSISTANT_HELP = ("The AI that wrote the change (e.g. the model Ditto used): the commit gets 'Assisted-by:' and the "
                   "pull request the AI disclosure, and a project that refuses AI pull requests is refused. Leave it "
                   "out only for a change you wrote yourself")


def _upstream_pr_step(ctx: FrameworkContext, action: str, repository: str, shown: List[str], assistant: str,
                      **values: str):
    """The one way of the pr steps: the stance and what is sent, the question (No is the default), then the step,
    audited; a refusal or GitHub's answer said in one plain line."""
    from orchestrator.Core import github_pull_request as pr
    from orchestrator.Core import github_upstream as gh
    from orchestrator.tools.tools_upstream_pr import person_step
    _require_terminal("A pull-request step")
    ctx.require_framework()
    try:
        said = pr.require_stance(repository, pr.check_assistant(assistant))
        console.print(f"[bold]{escape(said.repository)}[/bold]: {escape(said.text())}")
        if not assistant:
            console.print("No AI is named: the change counts as your own (no Assisted-by, no AI disclosure).")
        for line in shown:
            click.echo(_printable(line))
        if not click.confirm("Send this step to GitHub?", default=False):
            console.print("Nothing was sent.")
            return None
        registry = getattr(ctx.framework_manager, "tool_registry", None)
        result, problem = person_step(ctx.framework_manager, registry, "cli", action, said.repository,
                                      assistant=assistant, **values)
    except gh.UpstreamError as e:
        console.print(f"[red]{escape(_printable(str(e)))}[/red]")
        sys.exit(1)
    if problem:
        console.print(f"[yellow]Done, but the audit log could not record it: {escape(problem)}[/yellow]")
    return result


@upstream_pr.command('fork')
@click.argument('repository')
@click.option('--assistant', default='', help=_ASSISTANT_HELP)
@pass_context
def upstream_pr_fork(ctx: FrameworkContext, repository: str, assistant: str):
    """Make your fork of the repository (only its default branch), or name the one you have"""
    forked = _upstream_pr_step(ctx, "fork", repository, ["Step: your fork of the repository."], assistant)
    if forked is not None:
        console.print(f"Your fork: {escape(forked.fork)} ({escape(forked.address)}). A new fork takes GitHub a "
                      "minute; then: llm-cli upstream pr push")


@upstream_pr.command('push')
@click.argument('repository')
@click.option('--base', required=True, help='The full upstream commit id the diff is made against')
@click.option('--diff', 'diff_file', required=True, type=click.Path(exists=True, dir_okay=False, path_type=Path),
              help="The change as a unified diff file ('--- a/path' and '+++ b/path', paths from the repository's "
                   "root)")
@click.option('--message', required=True, help="The commit message, a short first line in the project's style")
@click.option('--branch', required=True, help='The new branch of your fork (an existing one is never moved)')
@click.option('--assistant', default='', help=_ASSISTANT_HELP)
@pass_context
def upstream_pr_push(ctx: FrameworkContext, repository: str, base: str, diff_file: Path, message: str, branch: str,
                     assistant: str):
    """Write the diff as one commit on a new branch of your fork"""
    from orchestrator.Core import github_pull_request as pr
    from orchestrator.Core import github_upstream as gh
    try:
        diff = diff_file.read_text(encoding="utf-8")
        planned, _ = pr.plan_diff(diff)
        text = pr.commit_message(message, pr.check_assistant(assistant))
        pr.check_sha(base)
        pr.check_branch(branch)
    except (OSError, UnicodeDecodeError) as e:
        console.print(f"[red]The diff file could not be read: {escape(type(e).__name__)}[/red]")
        sys.exit(1)
    except gh.UpstreamError as e:
        console.print(f"[red]{escape(_printable(str(e)))}[/red]")
        sys.exit(1)
    shown = [f"Step: one commit on the new branch {branch} of your fork, on upstream commit {base}.",
             *[f"  {f.change:8} +{f.added} -{f.removed}  {f.path}" for f in planned],
             "--- commit message", text, "--- diff", diff]
    pushed = _upstream_pr_step(ctx, "push", repository, shown, assistant, base=base, diff=diff, message=message,
                               branch=branch)
    if pushed is not None:
        console.print(f"Commit {escape(pushed.commit[:12])} is on {escape(pushed.address)}. Then: "
                      "llm-cli upstream pr open")


@upstream_pr.command('open')
@click.argument('repository')
@click.option('--branch', required=True, help='The branch of your fork to propose')
@click.option('--title', required=True, help="The pull request's title, one line")
@click.option('--body', 'body_file', required=True, type=click.Path(exists=True, dir_okay=False, path_type=Path),
              help="A file with the pull request's text, following the project's pull-request template (llm-cli "
                   "upstream rules shows it)")
@click.option('--base-branch', default='', help="The repository's branch to merge into (default: its default branch)")
@click.option('--assistant', default='', help=_ASSISTANT_HELP)
@pass_context
def upstream_pr_open(ctx: FrameworkContext, repository: str, branch: str, title: str, body_file: Path,
                     base_branch: str, assistant: str):
    """Open the pull request from your branch (at most one open pull request of yours per repository)"""
    from orchestrator.Core import github_pull_request as pr
    from orchestrator.Core import github_upstream as gh
    try:
        body = body_file.read_text(encoding="utf-8")
        text = pr.pull_body(body, pr.check_assistant(assistant))
        pr.check_text(title, "title", pr.TITLE_CAP)
    except (OSError, UnicodeDecodeError) as e:
        console.print(f"[red]The text file could not be read: {escape(type(e).__name__)}[/red]")
        sys.exit(1)
    except gh.UpstreamError as e:
        console.print(f"[red]{escape(_printable(str(e)))}[/red]")
        sys.exit(1)
    shown = [f"Step: a public pull request from your branch {branch} into "
             f"{base_branch or 'the default branch'}; the maintainers see it at once.",
             "--- title", title, "--- text", text]
    opened = _upstream_pr_step(ctx, "open", repository, shown, assistant, branch=branch, title=title, body=body,
                               base_branch=base_branch)
    if opened is not None:
        console.print(f"Pull request #{opened.number} is open: {escape(opened.address)}")

@ditto.group('context', invoke_without_command=True)
@click.option('--refresh', is_flag=True, help="Ask the provider's server for the window again instead of the cache")
@click.option('--json', 'as_json', is_flag=True, help='Machine-readable output')
@click.pass_context
def ditto_context(click_ctx, refresh: bool, as_json: bool):
    """The context window of Ditto's chat model, how its tokens are counted, the saved conversation against the
    turn budget, and the compactions kept with their originals"""
    if click_ctx.invoked_subcommand is None:
        click_ctx.invoke(ditto_context_show, refresh=refresh, as_json=as_json)


def _chat_history(ctx: FrameworkContext):
    """Ditto's saved conversation (the chat panel's file in the per-user folder)."""
    from orchestrator.Core.ditto_manager import ChatHistory
    from orchestrator.runtime.profile import default_state_dir
    ctx.require_framework()
    config, _ = _settings(ctx)
    return ChatHistory.in_state_dir(Path(getattr(config, "user_state_dir", None) or default_state_dir()))


def _context_ditto(ctx: FrameworkContext):
    ctx.require_framework()
    fm = ctx.framework_manager
    ditto = fm.get_component("ditto_manager") if hasattr(fm, "get_component") else getattr(fm, "ditto_manager", None)
    if ditto is None:
        console.print("[red]The AI assistant (Ditto) is not available.[/red]")
        sys.exit(1)
    return ditto


@ditto_context.command('show')
@click.option('--refresh', is_flag=True, help="Ask the provider's server for the window again instead of the cache")
@click.option('--json', 'as_json', is_flag=True, help='Machine-readable output')
@pass_context
def ditto_context_show(ctx: FrameworkContext, refresh: bool = False, as_json: bool = False):
    """The window (with its source), the counting, the saved conversation and its compactions"""
    from orchestrator.Core.ditto_context import context_overview
    view = context_overview(_context_ditto(ctx), _chat_history(ctx), refresh=refresh)
    if as_json:
        click.echo(json.dumps(view.data(), indent=2, sort_keys=True))
        return
    for line in view.lines():
        console.print(escape(line))
    if view.compactions:
        from orchestrator.utils.next_steps import NextStep, render
        for line in render([NextStep("context.original"), NextStep("context.undo")], "cli", "en",
                           channel="cli").splitlines():
            console.print(escape(line))


@ditto_context.command('original')
@click.argument('compaction_id', required=False)
@pass_context
def ditto_context_original(ctx: FrameworkContext, compaction_id: Optional[str]):
    """Print the original conversation a compaction kept (the newest, or COMPACTION_ID such as c2)"""
    from orchestrator.Core.ditto_context import original_text
    text = original_text(_chat_history(ctx), compaction_id)
    if text is None:
        console.print("No compaction is kept" + (f" with the id {escape(compaction_id)}." if compaction_id else "."))
        sys.exit(1)
    click.echo(_printable(text))


@ditto_context.command('undo')
@click.option('--yes', is_flag=True, help='Undo without asking')
@pass_context
def ditto_context_undo(ctx: FrameworkContext, yes: bool):
    """Undo the newest compaction: its original messages come back in front of what was said after it"""
    history = _chat_history(ctx)
    if not history.compactions:
        console.print("No compaction is kept; nothing to undo.")
        return
    record = history.compactions[-1]
    console.print(f"Compaction {escape(str(record.get('id')))} at {escape(str(record.get('at')))}: "
                  f"{len(record.get('messages') or [])} original message(s) come back. The next question decides "
                  "again whether the conversation fits the window.")
    if not yes and not click.confirm("Undo it?", default=False):
        console.print("Nothing was changed.")
        return
    if history.undo_compaction() is None:
        console.print("[red]The conversation changed since; the compaction cannot be undone safely.[/red]")
        sys.exit(1)
    if not history.save():
        console.print("[red]The conversation could not be saved.[/red]")
        sys.exit(1)
    console.print("[green]Undone: the original conversation is back.[/green]")


@ditto_context.command('cache')
@click.option('--ttl', type=click.Choice(['5m', '1h']), default=None,
              help="Lifetime of Claude's prompt cache (directly and through OpenRouter); 5m is the default")
@click.option('--cost-limit', type=click.FloatRange(0, 100000), default=None,
              help='Soft cap in US dollars on the estimated cache writes of one conversation (0: no notice)')
@click.option('--json', 'as_json', is_flag=True, help='Machine-readable output')
@pass_context
def ditto_context_cache(ctx: FrameworkContext, ttl: Optional[str], cost_limit: Optional[float], as_json: bool):
    """The cloud cache: how the chat model's provider caches, the lifetime, the soft cap and this conversation's
    cache numbers; --ttl and --cost-limit set them (the person's settings ai_cache_ttl and ai_cache_cost_limit)"""
    from orchestrator.Core.ditto_context import cloud_cache_view
    ditto = _context_ditto(ctx)
    config, _ = _settings(ctx)
    if ttl is not None or cost_limit is not None:
        _set_cloud_cache(config, ttl, cost_limit)
    view = cloud_cache_view(ditto, _chat_history(ctx), config)
    if as_json:
        click.echo(json.dumps(view.model_dump(), indent=2, sort_keys=True))
        return
    for line in view.lines():
        console.print(escape(line))


def _set_cloud_cache(config: Any, ttl: Optional[str], limit: Union[float, str, None]) -> None:
    """ai_cache_ttl and ai_cache_cost_limit through their one writer (llm/cloud_cache.set_cache_settings)."""
    from orchestrator.llm.cloud_cache import LIMIT_SETTING, TTL_SETTING, set_cache_settings
    try:
        saved = set_cache_settings(config, ttl, limit)
    except ValueError as e:
        console.print(f"[red]{escape(str(e))}[/red]")
        sys.exit(2)
    if not saved:
        console.print("[red]The cloud cache settings could not be saved to config.yml.[/red]")
        sys.exit(1)
    for key, given in ((TTL_SETTING, ttl), (LIMIT_SETTING, limit)):
        if given is not None:
            console.print(f"[green]{key}: {escape(str(config.get(key)))}[/green]")


# --- Ditto's archive (DESIGN, Ditto, the archive's rows; maintainer's decisions of 2026-11-13) ---------------------------

def _archive(ctx: FrameworkContext):
    """Ditto's archive of this process (made with the framework); the person's own actions only (with this terminal's
    channel once their data moved into llmcf-store)."""
    from orchestrator.store_service.switch_over import person_archive
    ctx.require_framework()
    fm = ctx.framework_manager
    archive = person_archive(fm, "cli")
    if archive is None:
        console.print("[red]Ditto's archive is not available.[/red]")
        sys.exit(1)
    return archive


def _archive_run(operation: Any) -> Any:
    """Runs one archive action; the knowledge base's and the archive's own errors become a plain line and exit 1."""
    from orchestrator.rag.errors import EmbeddingModelNotCached, KnowledgeBaseError
    try:
        return operation()
    except (KnowledgeBaseError, EmbeddingModelNotCached) as e:
        console.print(f"[red]{escape(_printable(str(e)))}[/red]")
        sys.exit(1)


def _archive_rows(entries: Any, title: str) -> None:
    from rich.text import Text
    table = Table(title=title)
    for column in ("Id", "Status", "Ground", "Sources", "Key", "Sentence"):
        table.add_column(column, overflow="fold")
    for e in entries:
        status = e.status + (f" ({e.confirmed_by})" if e.confirmed_by else "") if e.kind == "entry" else "copy"
        table.add_row(*(Text(_printable(v)) for v in (e.id[:8], status, e.ground, str(e.independent_sources), e.key,
                                                      e.text)))
    console.print(table)


def _archive_show_line(archive: Any) -> str:
    n = archive.overview()
    return (f"Ditto's archive: {n['entries']} entr{'y' if n['entries'] == 1 else 'ies'}, {n['confirmed']} confirmed, "
            f"{n['copies']} cop{'y' if n['copies'] == 1 else 'ies'}. Level {n['level']}: Ditto confirms an entry by "
            f"itself with {n['needed']} independent sources (different domains); the person confirms at will.")


@ditto.group('archive', invoke_without_command=True)
@click.pass_context
def ditto_archive(click_ctx):
    """What Ditto learned from tool results (a build that passed its functional test, a manufacturer's own page): list,
    search, confirm, withdraw, delete, undo, export as Markdown or as a file, import such a file, save and restore as a
    snapshot, and the level that decides when Ditto confirms by itself"""
    if click_ctx.invoked_subcommand is None:
        click_ctx.invoke(ditto_archive_list, status=None, copies=False, as_json=False)


@ditto_archive.command('list')
@click.option('--status', type=click.Choice(['confirmed', 'unconfirmed']), default=None,
              help='Only entries with this status')
@click.option('--copies', is_flag=True, help='Show the copies kept of replaced, person-confirmed entries instead')
@click.option('--json', 'as_json', is_flag=True, help='Machine-readable output')
@pass_context
def ditto_archive_list(ctx: FrameworkContext, status: Optional[str], copies: bool, as_json: bool):
    """The entries (or, with --copies, the kept copies), newest first"""
    archive = _archive(ctx)
    found = _archive_run(lambda: archive.entries(status=status or "", kind="copy" if copies else "entry"))
    if as_json:
        click.echo(json.dumps([e.model_dump() for e in found], indent=2, sort_keys=True))
        return
    console.print(escape(_archive_show_line(archive)))
    if not found:
        console.print("Nothing is kept here yet." if copies else
                      "No entry yet: a build that passed its functional test, or a manufacturer's own page found in "
                      "the knowledge base, teaches Ditto's archive.")
        return
    _archive_rows(found, "Copies of replaced entries" if copies else "Archive entries")


@ditto_archive.command('search')
@click.argument('query')
@click.option('--confirmed-only', is_flag=True, help='Leave out entries nobody confirmed')
@click.option('--json', 'as_json', is_flag=True, help='Machine-readable output')
@pass_context
def ditto_archive_search(ctx: FrameworkContext, query: str, confirmed_only: bool, as_json: bool):
    """Search the archive (meaning and words together); a copy is never returned"""
    archive = _archive(ctx)
    hits = _archive_run(lambda: archive.search(query, limit=20, confirmed_only=confirmed_only))
    if as_json:
        click.echo(json.dumps([dict(h.entry.model_dump(), score=h.score) for h in hits], indent=2, sort_keys=True))
        return
    if not hits:
        console.print("No entry matches.")
        return
    _archive_rows([h.entry for h in hits], "Archive entries that match")


@ditto_archive.command('show')
@click.argument('entry_id')
@click.option('--json', 'as_json', is_flag=True, help='Machine-readable output')
@pass_context
def ditto_archive_show(ctx: FrameworkContext, entry_id: str, as_json: bool):
    """One entry or copy in full: its sentence, ground, evidence with each source's origin, the other values of its key
    and who confirmed it (the id or its first characters)"""
    archive = _archive(ctx)
    entry = _archive_run(lambda: archive.get(archive.resolve_id(entry_id)))
    if entry is None:
        console.print("[red]There is no such entry.[/red]")
        sys.exit(1)
    if as_json:
        click.echo(json.dumps(entry.model_dump(), indent=2, sort_keys=True))
        return
    lines = [f"{entry.key} ({'copy' if entry.kind == 'copy' else entry.status})", entry.text,
             f"Ground: {entry.ground}; {entry.independent_sources} independent source(s)",
             f"Confirmed by: {entry.confirmed_by or '-'}; created {entry.created}; updated {entry.updated}"]
    if entry.kind == "copy":
        lines.append(f"Kept when a newer entry replaced it ({entry.copied_at}); undoing the replacement brings it back.")
    from orchestrator.Core.archive_origins import origin_words
    from orchestrator.schemas.archive import foreign_file

    def evidence(holder: Any, item: str) -> str:
        origin = origin_words(holder.origins.get(item, ""), holder.states.get(item, ""), holder.unchecked.get(item, ""))
        return f"{origin}: {item}"
    if foreign_file(entry):
        lines.append(f"It rests on another computer's file alone, unchecked here: {foreign_file(entry)}")
    lines += [f"Evidence: {evidence(entry, item)}" for item in entry.evidence]
    if entry.manufacturer:
        lines.append(f"The value is the manufacturer's own: {entry.manufacturer}")
    from orchestrator.Core.archive_variants import lines as variant_lines
    for claim in entry.competing:
        status = claim.status + (f" by {claim.confirmed_by}" if claim.confirmed_by else "")
        lines.append(f"Variant, kept apart: {claim.value} ({claim.independent_sources} independent source(s), "
                     f"{status})")
        lines += [f"  {line}" for line in variant_lines(claim)]
        lines += [f"  {evidence(claim, item)}" for item in claim.evidence]
    for line in lines:
        console.print(escape(_printable(line)))


VARIANT_HELP = "The variant of the entry with this value (as its details show it) instead of the entry itself"


def _archive_change(ctx: FrameworkContext, entry_id: str, action: str, done: str,
                    variant: Optional[str] = None) -> None:
    archive = _archive(ctx)

    def work():
        found = archive.resolve_id(entry_id)
        return getattr(archive, action)(found) if variant is None else getattr(archive, f"{action}_variant")(found,
                                                                                                              variant)
    entry = _archive_run(work)
    what = entry.key if variant is None else f"{entry.key}: {variant}"
    console.print(f"[green]{escape(done)}: {escape(_printable(what))}[/green]")


@ditto_archive.command('ranking')
@click.option('--fetch', 'source', type=click.Choice(['lmarena', 'epoch', 'artificial_analysis']), default=None,
              help="Fetch this ranking now (LMArena and Epoch AI: CC BY 4.0; Artificial Analysis: your own key, the "
                   "secret artificial_analysis_api_key) and keep it on this computer")
@click.option('--json', 'as_json', is_flag=True, help='Machine-readable output')
@pass_context
def ditto_archive_ranking(ctx: FrameworkContext, source: Optional[str], as_json: bool):
    """The public ranking of models that decides whether the expert is stronger than Ditto's model: the one kept on
    this computer, or with --fetch the one fetched now (never copied beyond this computer)"""
    from orchestrator.Core import model_ranking
    from orchestrator.utils.locality import LocalityRefused
    ctx.require_framework()
    fm = ctx.framework_manager
    if source:
        try:
            model_ranking.fetch_for_person(fm, source, "cli")
        except (model_ranking.RankingError, LocalityRefused) as e:
            if as_json:
                click.echo(json.dumps({"error": _printable(e)}))
            else:
                console.print(f"[red]{escape(_printable(e))}[/red]")
            sys.exit(1)
    kept = model_ranking.load(model_ranking.state_dir_of(fm))
    if as_json:
        click.echo(json.dumps(kept.as_json() if kept else None, indent=2, ensure_ascii=False))
        return
    click.echo("\n".join(model_ranking.summary_lines(kept)))


@ditto_archive.command('expert')
@click.argument('model', required=False)
@click.option('--effort', type=click.Choice(['low', 'medium', 'high', 'xhigh', 'max']), default=None,
              help="The expert's reasoning effort (default medium)")
@click.option('--clear', is_flag=True, help='Set no expert')
@click.option('--json', 'as_json', is_flag=True, help='Machine-readable output')
@pass_context
def ditto_archive_expert(ctx: FrameworkContext, model: Optional[str], effort: Optional[str], clear: bool,
                         as_json: bool):
    """The stronger model asked as an expert about an unconfirmed claim of Ditto's archive (provider:model, never
    Ditto's own model, judged by the model ranking kept on this computer): shown, or set with MODEL and --effort"""
    from orchestrator.Core import archive_expert
    ctx.require_framework()
    fm = ctx.manager
    if model or clear or effort:
        get = getattr(fm.config, "get", lambda key, default=None: default)
        chosen = "" if clear else (model if model is not None else get(archive_expert.SETTING, ""))
        try:
            archive_expert.set_expert(fm, chosen, effort if effort is not None else get(archive_expert.EFFORT_SETTING,
                                                                                         ""), "cli")
        except ValueError as e:
            if as_json:
                click.echo(json.dumps({"error": _printable(e)}))
            else:
                console.print(f"[red]{escape(_printable(e))}[/red]")
            sys.exit(1)
    result = archive_expert.check_for(fm)
    if as_json:
        click.echo(json.dumps(result.as_json(), indent=2, ensure_ascii=False))
        return
    click.echo("\n".join(result.lines()))


@ditto_archive.command('confirm')
@click.argument('entry_id')
@click.option('--variant', default=None, help=VARIANT_HELP)
@pass_context
def ditto_archive_confirm(ctx: FrameworkContext, entry_id: str, variant: Optional[str]):
    """Confirm an entry, whatever its ground and its sources (only you confirm at will), or one of its variants"""
    _archive_change(ctx, entry_id, "confirm", "Confirmed", variant)


@ditto_archive.command('ask-expert')
@click.argument('entry_id')
@click.option('--max-output', 'max_output', type=int, required=True,
              help="The most output tokens the expert may answer with in this call (you decide per call)")
@click.option('--max-searches', 'max_searches', type=int, default=None,
              help="The most web searches in this call, where the expert can search (asked when not given)")
@pass_context
def ditto_archive_ask_expert(ctx: FrameworkContext, entry_id: str, max_output: int, max_searches: Optional[int]):
    """Ask the expert about an entry: shows what is sent and the most it can cost, asks before sending, then shows the
    verdict and asks whether you accept it (a terminal only: the call costs money and only you make it)"""
    archive = _archive(ctx)
    if not _interactive():
        console.print("[red]Asking the expert needs a terminal: it costs money, and only you send it and accept "
                      "its verdict.[/red]")
        sys.exit(1)
    entry = _archive_run(lambda: archive.get(archive.resolve_id(entry_id)))
    if entry is None or entry.kind != "entry":
        console.print("[red]There is no such archive entry (a copy is not asked about).[/red]")
        sys.exit(1)
    _ask_expert_in_terminal(ctx, entry, max_output, max_searches)


@ditto_archive.command('balance')
@click.option('--refresh', is_flag=True, help="Read the balance now, not the one kept for up to 10 minutes")
@click.option('--json', 'as_json', is_flag=True, help='Machine-readable output')
@pass_context
def ditto_archive_balance(ctx: FrameworkContext, refresh: bool, as_json: bool):
    """The balance of the expert's account, as its provider's API tells it, with the euro value from the ECB's rate;
    a provider without a balance endpoint is named with the page that shows it"""
    from orchestrator.Core import account_balance
    ctx.require_framework()
    fm = ctx.framework_manager
    _print_balances(fm, account_balance.balances_for(fm, "cli", refresh=refresh), refresh, as_json)


def _print_balances(fm: Any, balances: List[Any], refresh: bool, as_json: bool) -> None:
    """The balances with their euro value (`ditto archive balance`, `ditto auth balance`), as text or JSON."""
    from orchestrator.Core import account_balance, ecb_rates
    from orchestrator.Core.model_ranking import state_dir_of
    from orchestrator.tools.confirmation import visible
    rates = ecb_rates.rates_for(state_dir_of(fm), account_balance.currencies_of(balances),
                                config=getattr(fm, "config", None), refresh=refresh)
    if as_json:
        click.echo(json.dumps({"balances": [b.as_json() for b in balances],
                               "rates": {c: {"per_euro": str(r.per_euro), "date": r.date}
                                         for c, r in rates.rates.items()},
                               "rates_problem": rates.problem}, indent=2, ensure_ascii=False))
        return
    for line in account_balance.lines(balances, rates):
        click.echo(visible(line))


@ditto_archive.command('unconfirm')
@click.argument('entry_id')
@click.option('--variant', default=None, help=VARIANT_HELP)
@pass_context
def ditto_archive_unconfirm(ctx: FrameworkContext, entry_id: str, variant: Optional[str]):
    """Take the confirmation of an entry or of one of its variants back: it stays, unconfirmed"""
    _archive_change(ctx, entry_id, "unconfirm", "Confirmation taken back", variant)


@ditto_archive.command('delete')
@click.argument('entry_id')
@click.option('--variant', default=None, help=VARIANT_HELP)
@click.option('--yes', is_flag=True, help='Delete without asking')
@pass_context
def ditto_archive_delete(ctx: FrameworkContext, entry_id: str, variant: Optional[str], yes: bool):
    """Delete an entry or a copy (nothing else deletes an entry but a newer one replacing it), or one variant of an
    entry"""
    archive = _archive(ctx)
    found = _archive_run(lambda: archive.get(archive.resolve_id(entry_id)))
    if found is None:
        console.print("[red]There is no such entry.[/red]")
        sys.exit(1)
    text = found.text
    if variant is not None:
        from orchestrator.Core.archive_variants import index_of
        index = index_of(found, variant)
        if index < 0:
            console.print("[red]The entry has no such variant.[/red]")
            sys.exit(1)
        text = f"variant {found.competing[index].value}: {found.competing[index].text}"
    console.print(escape(_printable(f"{found.key}: {text}")))
    if not yes and not click.confirm("Delete it?", default=False):
        console.print("Nothing was changed.")
        return
    _archive_run(lambda: archive.delete(found.id) if variant is None else archive.delete_variant(found.id, variant))
    console.print("[green]Deleted.[/green]")


@ditto_archive.command('undo')
@click.argument('key_or_id')
@click.option('--yes', is_flag=True, help='Undo without asking')
@pass_context
def ditto_archive_undo(ctx: FrameworkContext, key_or_id: str, yes: bool):
    """Undo the newest replacement of a key (or of the entry with this id): your confirmed text becomes the entry again
    and the newer text becomes the copy"""
    from orchestrator.schemas.archive import valid_key
    archive = _archive(ctx)
    key = key_or_id if valid_key(key_or_id) else None
    if key is None:
        found = _archive_run(lambda: archive.get(archive.resolve_id(key_or_id)))
        key = found.key if found is not None else ""
    copies = _archive_run(lambda: archive.copies(key)) if key else []
    if not copies:
        console.print("There is nothing to undo for this key.")
        sys.exit(1)
    console.print(escape(_printable(f"{key}: your text comes back: {copies[0].text}")))
    if not yes and not click.confirm("Undo the replacement?", default=False):
        console.print("Nothing was changed.")
        return
    _archive_run(lambda: archive.undo(key))
    console.print("[green]Undone: your text is the entry again.[/green]")


@ditto_archive.command('export')
@click.option('--to', 'destination', required=True, type=click.Path(path_type=Path),
              help='An existing folder: on this computer, a USB stick or a network share')
@click.option('--format', 'form', type=click.Choice(['markdown', 'file']), default='markdown', show_default=True,
              help='markdown to read it; file: one signed file for another computer of yours or as a backup')
@click.option('--json', 'as_json', is_flag=True, help='Machine-readable output')
@pass_context
def ditto_archive_export(ctx: FrameworkContext, destination: Path, form: str, as_json: bool):
    """Export the archive into the folder you choose: as Markdown, one file per topic in a new folder (readable in any
    editor or Obsidian), or as one file signed with your own key ('ditto archive import' takes it in); the archive
    itself is not changed"""
    archive = _archive(ctx)
    if form == 'file':
        _archive_export_file(ctx, archive, destination, as_json)
        return
    try:
        done = _archive_run(lambda: archive.export_markdown(destination))
    except ValueError as e:
        console.print(f"[red]{escape(_printable(str(e)))}[/red]")
        sys.exit(2)
    except OSError as e:
        console.print(f"[red]The export could not be written: {escape(_printable(str(e)))}[/red]")
        sys.exit(1)
    if as_json:
        click.echo(json.dumps({"folder": str(done.folder), "topics": done.topics, "entries": done.entries,
                               "copies_left_out": done.copies_left_out}, indent=2, sort_keys=True))
        return
    console.print(f"[green]Exported {done.entries} entr{'y' if done.entries == 1 else 'ies'} in {done.topics} "
                  f"topic{'' if done.topics == 1 else 's'} to {escape(_printable(str(done.folder)))}[/green]")
    console.print("Open index.md there in any editor, or open the folder as a vault in Obsidian.")
    if done.copies_left_out:
        console.print(f"{done.copies_left_out} cop{'y' if done.copies_left_out == 1 else 'ies'} kept for undoing a "
                      "replacement {} not exported.".format('is' if done.copies_left_out == 1 else 'are'))


def _archive_export_file(ctx: FrameworkContext, archive: Any, destination: Path, as_json: bool) -> None:
    from orchestrator.Core import archive_file
    from orchestrator.Core.person_keys import user_keys
    try:
        key = user_keys(ctx.manager.secrets_manager).signing_key()
        done = _archive_run(lambda: archive_file.write(archive.entries(kind=""), destination, key))
    except Exception as e:  # noqa: BLE001 - no key in the vault, a full disk: said, nothing is left behind
        console.print(f"[red]The export could not be written: {escape(_printable(e))}[/red]")
        sys.exit(1)
    if as_json:
        click.echo(json.dumps({"file": str(done.path), "entries": done.entries, "copies": done.copies,
                               "signer": done.signer}, indent=2, sort_keys=True))
        return
    console.print(f"[green]Exported to {escape(_printable(str(done.path)))}: entries {done.entries}, copies "
                  f"{done.copies}, signed with your key {done.signer}[/green]")
    console.print("It is your own file, for another computer of yours or as a backup: it can name your own modules.")


ARCHIVE_SIGNED = {
    "own": "Signed with your own key ({signer}): your confirmations, builds and tests, and the copies come with it.",
    "foreign": "Signed with another key ({signer}): every entry comes in unconfirmed and its sources count for nothing "
               "until this computer finds them itself. If it is your own file from another computer, this computer's "
               "vault needs the same signing key.",
    "unsigned": "Not signed: every entry comes in unconfirmed and its sources count for nothing until this computer "
                "finds them itself.",
}
ARCHIVE_ACTIONS = {"new": "New entries", "joins": "Sources that join an entry", "variant": "New variants",
                   "known": "Known already", "copy": "Copies kept for undoing", "no_place": "Without a place here",
                   "refused": "Refused by the archive's checks"}


def _archive_file_lines(look: Any) -> List[str]:
    """Who signed a file and how many of its entries do what, a line each."""
    lines = [f"{look.name}: written {look.created} with llmcf {look.llmcf}",
             ARCHIVE_SIGNED[look.signature].format(signer=look.signer)]
    lines += [f"{words}: {look.count(action)}" for action, words in ARCHIVE_ACTIONS.items() if look.count(action)]
    if look.confirmed:
        lines.append(f"Your confirmations that hold here: {look.confirmed}")
    if look.copies_left_out:
        lines.append(f"Copies for undoing left out: {look.copies_left_out}")
    return lines


@ditto_archive.command('import')
@click.argument('file', type=click.Path(path_type=Path))
@click.option('--yes', is_flag=True, help='Do not ask')
@click.option('--json', 'as_json', is_flag=True, help='Machine-readable output (needs --yes)')
@pass_context
def ditto_archive_import(ctx: FrameworkContext, file: Path, yes: bool, as_json: bool):
    """Take in the entries of FILE (from 'ditto archive export --format file'), after you saw who signed it and what
    each entry does; what the archive holds is saved as a snapshot first, and no entry is replaced"""
    from rich.text import Text
    if as_json and not yes:
        raise click.UsageError("--json needs --yes: a question would stand in the machine output.")
    from orchestrator.Core import archive_file
    archive = _archive(ctx)
    data = _archive_run(lambda: archive_file.load(file))
    if not yes:
        look = _archive_run(lambda: archive.look_at_file(data))
        table = Table(title="What each entry does")
        for column in ("Does", "Key", "Sentence", "Why"):
            table.add_column(column, overflow="fold")
        for step in look.steps:
            cells = (step.action.replace("_", " "), step.key, step.text, step.why)
            table.add_row(*(Text(_printable(cell)) for cell in cells))
        console.print(table)
        for line in _archive_file_lines(look):
            console.print(escape(_printable(line)))
        if not look.changes:
            console.print("The file brings nothing new; nothing was changed.")
            return
        if not click.confirm("Take these entries into the archive?", default=False):
            console.print("Nothing was changed.")
            return
    done = _archive_run(lambda: archive.take_file(data))
    if as_json:
        click.echo(json.dumps({"file": done.look.name, "signature": done.look.signature, "backup": done.backup or None,
                               "confirmed": done.look.confirmed, "copies_left_out": done.look.copies_left_out,
                               **{action: done.look.count(action) for action in ARCHIVE_ACTIONS}},
                              indent=2, sort_keys=True))
        return
    console.print(f"[green]Taken in: {escape(done.look.name)}[/green]")
    for line in _archive_file_lines(done.look)[2:]:
        console.print(escape(line))
    if done.backup:
        console.print(f"What the archive held before is in the snapshot {escape(done.backup)}.")


@ditto_archive.command('files')
@click.option('--json', 'as_json', is_flag=True, help='Machine-readable output')
@pass_context
def ditto_archive_files(ctx: FrameworkContext, as_json: bool):
    """The files of other computers whose statements the archive still holds unchecked"""
    from orchestrator.Core.archive_foreign import files
    archive = _archive(ctx)
    found = _archive_run(lambda: files(archive.entries()))
    if as_json:
        click.echo(json.dumps([{"file": f.name, "alone": f.alone, "confirmed": f.confirmed, "beside": f.beside}
                               for f in found], indent=2, sort_keys=True))
        return
    if not found:
        console.print("The archive holds nothing unchecked from a file.")
    for f in found:
        console.print(f"{escape(f.name)}: entries that rest on it alone {f.alone} (confirmed by you {f.confirmed}), "
                      f"others it adds to {f.beside}")


@ditto_archive.command('remove-file')
@click.argument('name')
@click.option('--yes', is_flag=True, help='Do not ask')
@click.option('--json', 'as_json', is_flag=True, help='Machine-readable output (needs --yes)')
@pass_context
def ditto_archive_remove_file(ctx: FrameworkContext, name: str, yes: bool, as_json: bool):
    """Remove everything the file NAME of another computer brought ('ditto archive files' lists them) and this
    computer has not found itself; what the archive holds is saved as a snapshot first"""
    from orchestrator.Core.archive_foreign import files
    if as_json and not yes:
        raise click.UsageError("--json needs --yes: a question would stand in the machine output.")
    archive = _archive(ctx)
    if not yes:
        found = next((f for f in _archive_run(lambda: files(archive.entries())) if f.name == name), None)
        if found is not None:
            console.print(f"Entries that rest on {escape(name)} alone: {found.alone} (confirmed by you "
                          f"{found.confirmed}); they are removed. Others lose what it added: {found.beside}")
            if not click.confirm("Remove what this file brought?", default=False):
                console.print("Nothing was changed.")
                return
    done = _archive_run(lambda: archive.forget_file(name))
    if as_json:
        click.echo(json.dumps({"file": done.name, "removed": done.removed, "changed": done.changed,
                               "backup": done.backup}, indent=2, sort_keys=True))
        return
    console.print(f"[green]Removed {escape(done.name)}: entries and copies removed {done.removed}, changed "
                  f"{done.changed}[/green]")
    console.print(f"What the archive held before is in the snapshot {escape(done.backup)}.")


@ditto_archive.command('snapshot')
@click.option('--json', 'as_json', is_flag=True, help='Machine-readable output')
@pass_context
def ditto_archive_snapshot(ctx: FrameworkContext, as_json: bool):
    """Save the whole archive as a snapshot, beside those of the knowledge base ('llm-cli knowledge snapshots' lists,
    exports and deletes it)"""
    archive = _archive(ctx)
    name = _archive_run(archive.create_snapshot)
    if as_json:
        click.echo(json.dumps({"snapshot": name}, indent=2))
        return
    console.print(f"[green]Snapshot made: {escape(name)}[/green]")
    console.print("'llm-cli knowledge snapshots' lists it; 'llm-cli ditto archive restore NAME' puts it back.")


@ditto_archive.command('restore')
@click.argument('name')
@click.option('--yes', is_flag=True, help='Do not ask')
@click.option('--json', 'as_json', is_flag=True, help='Machine-readable output (needs --yes)')
@pass_context
def ditto_archive_restore(ctx: FrameworkContext, name: str, yes: bool, as_json: bool):
    """Put the whole archive back as the snapshot NAME holds it, after you saw what it holds; what the archive holds now
    is saved as a snapshot first"""
    if as_json and not yes:
        raise click.UsageError("--json needs --yes: a question would stand in the machine output.")
    archive = _archive(ctx)
    look = _archive_run(lambda: archive.look_at_snapshot(name))
    if not yes:
        now = _archive_run(archive.overview)
        made = f", made with {look.model}" if look.model else ", made in the Markdown vault"
        console.print(escape(_printable(f"{look.name}: taken {look.taken}{made}")))
        console.print(f"In the snapshot: entries {look.entries}, confirmed {look.confirmed}, copies {look.copies}")
        console.print(f"In the archive now: entries {now['entries']}, confirmed {now['confirmed']}, "
                      f"copies {now['copies']}")
        if look.embeds_again:
            console.print("Every text is embedded again with the embedding model in use; this can take a while.")
        if not click.confirm("Replace the whole archive with the snapshot?", default=False):
            console.print("Nothing was changed.")
            return
    done = _archive_run(lambda: archive.restore_snapshot(name))
    if as_json:
        click.echo(json.dumps({"snapshot": done.name, "backup": done.backup or None, "entries": done.entries,
                               "copies": done.copies}, indent=2, sort_keys=True))
        return
    console.print(f"[green]Restored from {escape(done.name)}: entries {done.entries}, copies {done.copies}[/green]")
    if done.backup:
        console.print(f"What the archive held before is in the snapshot {escape(done.backup)}.")


@ditto_archive.command('level')
@click.argument('level', required=False, type=click.Choice(['low', 'mid', 'high']))
@click.option('--json', 'as_json', is_flag=True, help='Machine-readable output')
@pass_context
def ditto_archive_level(ctx: FrameworkContext, level: Optional[str], as_json: bool):
    """The archive's security level: how many independent sources (different domains) Ditto needs to confirm an entry by
    itself, low 3, mid 5, high 7; LEVEL sets it (the setting ditto_archive_security, yours alone)"""
    from orchestrator.Core.ditto_archive import set_level
    from orchestrator.schemas.archive import LEVEL_SOURCES
    config, _ = _settings(ctx)
    if level is not None:
        try:
            saved = set_level(config, level)
        except ValueError as e:
            console.print(f"[red]{escape(str(e))}[/red]")
            sys.exit(2)
        if not saved:
            console.print("[red]The level could not be saved to config.yml.[/red]")
            sys.exit(1)
    from orchestrator.schemas.archive import SETTING, normalize_level
    now = normalize_level(config.get(SETTING))
    if as_json:
        click.echo(json.dumps({"level": now, "sources_needed": LEVEL_SOURCES[now], "levels": LEVEL_SOURCES},
                              indent=2, sort_keys=True))
        return
    console.print(f"[green]ditto_archive_security: {now}[/green] (Ditto confirms an entry by itself with "
                  f"{LEVEL_SOURCES[now]} independent sources; low {LEVEL_SOURCES['low']}, mid {LEVEL_SOURCES['mid']}, "
                  f"high {LEVEL_SOURCES['high']})")


@ditto_archive.command('answers')
@click.argument('switch', required=False, type=click.Choice(['on', 'off']))
@click.option('--json', 'as_json', is_flag=True, help='Machine-readable output')
@pass_context
def ditto_archive_answers(ctx: FrameworkContext, switch: Optional[str], as_json: bool):
    """Whether the archive takes the facts of Ditto's own answers that a stored public web page proves, unconfirmed (one
    more call to Ditto's model after such an answer); on or off sets it (the setting archive_from_answers, yours
    alone)"""
    from orchestrator.Core.answer_facts import SETTING, enabled, set_enabled
    config, _ = _settings(ctx)
    if switch is not None:
        try:
            saved = set_enabled(config, switch == 'on')
        except ValueError as e:
            console.print(f"[red]{escape(str(e))}[/red]")
            sys.exit(2)
        if not saved:
            console.print("[red]The setting could not be saved to config.yml.[/red]")
            sys.exit(1)
    now = enabled(config)
    if as_json:
        click.echo(json.dumps({"answers": now}, indent=2))
        return
    console.print(f"[green]{SETTING}: {'on' if now else 'off'}[/green] (" + (
        "facts of Ditto's answers that a stored page proves enter the archive, unconfirmed)" if now else
        "Ditto's answers teach the archive nothing; tool results still do)"))


@ditto.command('eval')
@click.option('--cases', 'cases_file', type=click.Path(exists=True, dir_okay=False, path_type=Path), default=None,
              help='Cases file (default: evals/ditto/cases.yml of the installation, for --kind retrieval '
                   'evals/retrieval/cases.yml)')
@click.option('--provider', help='AI provider for the run; default: AI settings')
@click.option('--model', help='Model for the run; default: AI settings')
@click.option('--tier', 'tiers', multiple=True,
              help='Run against the managed local model of this tier (repeatable, e.g. --tier small --tier small-q2)')
@click.option('--kind', 'kinds', multiple=True,
              type=click.Choice(["healing", "optimizer", "module", "chat", "retrieval", "tokens", "openai_paid"]),
              help='Only cases of this kind (repeatable). retrieval grades knowledge-base searches on a fixture '
                   'corpus with the local embedding model (no AI model) and runs only when chosen; tokens measures '
                   'multi-turn conversations (input, output and cache tokens per turn) and runs only when chosen; '
                   'openai_paid is the paid OpenAI cache and count test (with --provider openai --i-pay)')
@click.option('--pause-minutes', type=click.FloatRange(0.1, 180), default=None,
              help='tokens and openai_paid: pause this many minutes between turns (to compare cache lifetimes); '
                   'default: no pause; never in CI')
@click.option('--i-pay', 'i_pay', is_flag=True, default=False,
              help='openai_paid only: you start the paid test yourself, billed to your own OpenAI key (asked once '
                   'more at the terminal, No by default)')
@click.option('--rag-variant', 'rag_variants', multiple=True, type=click.Choice(["fused", "rerank"]),
              help='Retrieval only: search variant to grade (repeatable): fused (hybrid search) or rerank (plus '
                   'the cross-encoder of rag_reranker and its relevance floor); default: fused')
@click.option('--case', 'case_ids', multiple=True, help='Only this case id (repeatable)')
@click.option('--repeat', type=click.IntRange(1, 20), default=1, show_default=True, help='Runs per case')
@click.option('--json', 'json_out', type=click.Path(dir_okay=False, path_type=Path), default=None,
              help='Write the full report as JSON to this file')
@click.option('--min-pass', type=click.FloatRange(0, 1), default=None,
              help='Exit code 1 if a run passes fewer cases than this share (e.g. 0.8)')
@click.option('--effort', type=click.Choice(["low", "medium", "high"]), default=None,
              help='Reasoning effort for the run (local models: low = no thinking); default: AI settings')
@click.option('--measure', is_flag=True, default=False,
              help='With --tier: first measure each tier on this computer (tokens/s with llama-bench, KL divergence '
                   'from its reference on the fixed evaluation text); the result decides whether a 2-bit tier is '
                   'offered to Ditto (at least 8 tokens/s and KLD at most 0.05; up to 0.10 "usable")')
@click.option('--measure-only', is_flag=True, default=False, help='--measure without the cases')
@click.option('--chunks', type=click.IntRange(4, 48), default=16, show_default=True,
              help='--measure: chunks of the evaluation text (more: a finer number, more time and disk)')
@click.option('--ctx', 'measure_ctx', type=click.Choice(["256", "512", "1024"]), default="512", show_default=True,
              help='--measure: tokens per chunk')
@click.option('--again', is_flag=True, default=False,
              help='--measure: measure a tier again although its measurement on this computer still counts')
@click.option('--download-reference', is_flag=True, default=False,
              help="--measure: download a missing reference (the tier's 16-bit original or its Q8_0) without asking")
@pass_context
def ditto_eval(ctx: FrameworkContext, cases_file: Optional[Path], provider: Optional[str], model: Optional[str],
               tiers: Tuple[str, ...], kinds: Tuple[str, ...], rag_variants: Tuple[str, ...],
               case_ids: Tuple[str, ...], repeat: int, json_out: Optional[Path], min_pass: Optional[float],
               effort: Optional[str], pause_minutes: Optional[float], i_pay: bool, measure: bool = False,
               measure_only: bool = False, chunks: int = 16, measure_ctx: str = "512", again: bool = False,
               download_reference: bool = False):
    """Grade Ditto on fixed cases with the chosen provider/model, e.g. to check whether a 2-bit local model is
    good enough (--measure --tier small-q2 measures its speed and KL divergence on this computer first), or the
    knowledge-base search (--kind retrieval, works offline once the embedding model is downloaded), or measure tokens
    and cache hits per turn (--kind tokens). Nothing is built or changed. Cloud providers bill every request (about 20
    per run and repeat)."""
    from orchestrator.Core.ai_override import CLI_SOURCE, override_values
    from orchestrator.Core.ditto_manager import DittoError
    from orchestrator.evals.eval_run import (EvalEvents, EvalRunError, check_choice, check_paid, openai_check_path,
                                             outcome_note, paid_estimate, retrieval_table, run_evaluation,
                                             save_openai_check, select_cases, summary_table, tokens_table,
                                             write_report)
    from orchestrator.runtime.llama_server import LocalRuntimeError
    ctx.require_framework()
    measure = measure or measure_only
    if measure and not tiers:
        console.print("[red]--measure measures the managed local model of a tier: name it with --tier.[/red]")
        sys.exit(2)
    measured = _measure_tiers(ctx, tiers, chunks=chunks, ctx_len=int(measure_ctx), again=again,
                              download=download_reference) if measure else []
    if measure_only:
        if json_out:
            json_out.write_text(json.dumps({"measurement": measured}, indent=2), encoding="utf-8")
            console.print(f"Report written to {escape(str(json_out))}")
        sys.exit(0 if all(r.get("verdict") != "failed" for r in measured) else 1)
    # The same run as the GUI's Ditto > Evaluation... (evals/eval_run.py); this command prints it.
    try:
        check_choice(tiers, provider, model)
        cases = select_cases(cases_file, kinds, case_ids)
        check_paid(ctx.framework_manager, cases, provider=provider, tiers=tiers, i_pay=i_pay)
    except EvalRunError as e:
        console.print(f"[red]{escape(str(e))}[/red]")
        sys.exit(e.exit_code)
    paid = any(c.kind == "openai_paid" for c in cases)
    if paid:
        # --i-pay is the person's own yes, given once more at a terminal: never from a script, CI or an AI's shell.
        if not _interactive():
            console.print("[red]The paid OpenAI test asks you at a terminal before it starts; without one it does "
                          "not run.[/red]")
            sys.exit(2)
        cost = paid_estimate(cases, repeat)
        console.print(f"[bold yellow]Paid OpenAI test:[/bold yellow] at most {cost['calls']} calls with about "
                      f"{cost['input_tokens']} input tokens in all, billed to your OpenAI account. Your key stays on "
                      "this computer; the result file holds only booleans and token numbers.")
        if not click.confirm("Start the paid test now?", default=False):
            console.print("Not started.")
            sys.exit(1)
    fm = ctx.manager

    class Printed(EvalEvents):
        def busy(self, step, **values):
            text = {"start_tier": f"Starting llama-server with {values.get('tier')} ...",
                    "index": f"Indexing {values.get('documents')} corpus documents into a temporary knowledge base "
                             "(the embedding model is downloaded on first use) ...",
                    "reranker": f"Loading the reranker {values.get('model')} (downloaded on first use) ..."}[step]
            return console.status(text)

        def run_started(self, label, name, model, cases, repeat):   # the names of EvalEvents (called by keyword too)
            what = f"{escape(name)} / {escape(model)}" if name is not None else escape(model)
            console.print(f"[bold]{escape(label)}[/bold]: {what}, {cases} cases x {repeat}")

        def result(self, result):
            mark = "[green]pass[/green]" if result.pass_rate == 1 else (
                "[red]fail[/red]" if result.pass_rate == 0 else f"[yellow]{result.pass_rate:.0%}[/yellow]")
            note = f"  [dim]{escape(result.first_problem()[:160])}[/dim]" if result.pass_rate < 1 else ""
            special = outcome_note(result)   # an expected failure, an unexpected pass or a skipped case
            if special:
                style = "bold yellow" if result.outcome == "xpass" else "dim"
                mark = f"[{style}]{escape(special)}[/{style}]"
                note = "" if result.outcome == "xpass" else note
            console.print(f"  {mark} {escape(result.case.id)} ({result.seconds:.1f}s){note}")

        def server_replaced(self, model):
            console.print(f"[yellow]Your llama-server ({escape(model)}) was replaced for the evaluation; "
                          "start it again with: llm-cli ditto runtime start[/yellow]")

        def unused_options(self):
            console.print("[dim]--tier, --provider, --model and --effort apply to AI cases; retrieval needs none.[/dim]")

    def make_ditto():
        ditto = _ai_override(ctx, "local" if tiers else provider, model)
        for key, value in override_values(effort=effort).items():
            fm.config.set(key, value, source_type=CLI_SOURCE)  # this run only: never saved
        return ditto

    try:
        runs = run_evaluation(fm, cases, make_ditto=make_ditto, make_runtime=lambda: _local_runtime(ctx), tiers=tiers,
                              provider=provider, model=model, effort=effort, cases_file=cases_file,
                              rag_variants=rag_variants, repeat=repeat, events=Printed(),
                              pause_minutes=pause_minutes, i_pay=i_pay and paid)
    except EvalRunError as e:
        console.print(f"[red]{escape(str(e))}[/red]")
        sys.exit(e.exit_code)
    except LocalRuntimeError as e:
        _runtime_failure(e)
    except DittoError as e:
        console.print(f"[red]{escape(str(e))}[/red]")
        sys.exit(1)

    columns, rows = summary_table(runs, sorted({c.kind for c in cases}))
    table = Table(title="Ditto evaluation")
    for column in columns:
        table.add_column(column)
    for row in rows:
        table.add_row(escape(row[0]), escape(row[1]), *row[2:])
    console.print(table)
    retrieval = retrieval_table(runs)
    if retrieval is not None:
        columns, rows = retrieval
        table = Table(title="Retrieval")
        for column in columns:
            table.add_column(column)
        for row in rows:
            table.add_row(escape(row[0]), *row[1:])
        console.print(table)
    tokens = tokens_table(runs)
    if tokens is not None:
        columns, rows = tokens
        table = Table(title="Tokens (from the provider's usage)")
        for column in columns:
            table.add_column(column)
        for row in rows:
            table.add_row(escape(row[0]), escape(row[1]), *row[2:])
        console.print(table)
    if paid:
        saved = save_openai_check(openai_check_path(fm.config), runs)
        if saved is not None:
            console.print(f"Measurement written to {escape(str(saved))}")
    if json_out:
        write_report(json_out, runs, measurement=measured or None)
        console.print(f"Report written to {escape(str(json_out))}")
    if measured:
        _print_measurement(measured)   # again under the cases, so the verdict is the last thing read
    if min_pass is not None and any(r.pass_rate < min_pass for r in runs):
        sys.exit(1)


def _print_measurement(records) -> None:
    """The measurement stage's table (eval_run.measurement_table, as the window shows it); a failed tier is said
    plainly, with what it missed, a usable one with that word."""
    from orchestrator.evals.eval_run import measurement_table
    from orchestrator.evals.tier_check import result_lines
    from orchestrator.runtime.tier_advice import failure_reasons
    shown = measurement_table(records)
    if shown is None:
        return
    columns, rows = shown
    table = Table(title="Measurement on this computer")
    for column in columns:
        table.add_column(column)
    styles = {"passed": "green", "usable": "yellow", "failed": "red"}
    for row in rows:
        table.add_row(escape(row[0]), f"[{styles.get(row[1], 'white')}]{escape(row[1])}[/]", *map(escape, row[2:]))
    console.print(table)
    for r, line in zip(records, result_lines(records)):
        if r.get("verdict") == "failed":
            console.print(f"[red]{escape(str(r.get('tier')))} failed on this computer: "
                          f"{escape('; '.join(failure_reasons(r)))}. It is not offered to Ditto.[/red]")
        elif r.get("verdict") == "usable":
            console.print(f"[yellow]{escape(line)}: offered to Ditto as usable.[/yellow]")


def _measure_tiers(ctx: FrameworkContext, tiers, *, chunks: int, ctx_len: int, again: bool, download: bool):
    """The measurement stage of `ditto eval --measure` (eval_run.run_measurement, as the window runs it): planned and
    checked first, a missing reference downloaded only after your yes (or --download-reference), then measured;
    Ctrl+C stops it."""
    import threading
    from orchestrator.Core.runtime_layer import cache_dir_of
    from orchestrator.evals.ditto_eval import EvalCancelled
    from orchestrator.evals.eval_run import EvalRunError, run_measurement
    from orchestrator.runtime.llama_server import LocalRuntimeError
    rt = _local_runtime(ctx)
    bar, update = _download_progress()

    def confirm(missing, total) -> bool:
        if download:
            return True
        if not _interactive():
            return False
        names = ", ".join(m.file for m in missing)
        return click.confirm(f"Download the reference {names} ({_gib(total)}) into {rt.models_dir}?", default=True)

    def downloading(*args):
        if not bar.live.is_started:
            bar.start()
        update(*args)

    def measuring(msg: str) -> None:
        if bar.live.is_started:   # one live display at a time: the download's bar ends before the spinner
            bar.stop()
        status.start()
        status.update(escape(msg))

    if rt.endpoint() is not None:
        console.print("[dim]Ditto's local server is running and shares this computer with the measurement; stop it "
                      "for a clean number: llm-cli ditto runtime stop[/dim]")
    stop = threading.Event()
    status = console.status("Measuring on this computer ...")
    try:
        records = run_measurement(
            rt, tiers, chunks=chunks, ctx=ctx_len, again=again,
            cache_dir=cache_dir_of(*_settings(ctx)) / "tier-check",
            confirm_download=confirm if (download or _interactive()) else None,
            plan_lines=_print_lines,
            download_progress=downloading, progress=measuring,
            stop=stop)
    except KeyboardInterrupt:
        stop.set()
        console.print("[yellow]The measurement was stopped; nothing was recorded for the tier it measured.[/yellow]")
        sys.exit(1)
    except EvalCancelled as e:
        console.print(f"[yellow]{escape(str(e))}[/yellow]")
        sys.exit(1)
    except EvalRunError as e:
        console.print(f"[red]{escape(str(e))}[/red]")
        sys.exit(e.exit_code)
    except LocalRuntimeError as e:
        _runtime_failure(e)
    finally:
        status.stop()
        if bar.live.is_started:
            bar.stop()
    _print_measurement(records)
    return records


# ============================================================================
# SIGN-IN (ditto login / logout / auth)
# ============================================================================

EXIT_USAGE, EXIT_CANCELLED = 2, 1
# Storage problems a different protection solves (a damaged vault or one in a git work tree needs another fix).
STORAGE_CHOICE_CODES = ("storage.keyring_unavailable", "storage.passphrase_needed", "storage.helper_failed",
                        "storage.unavailable")
FIELD_OPTIONS = (("workspace_id", "--workspace-id"), ("organization", "--organization"), ("project", "--project"))


def _say(text: str, *, err: bool = False, fg: Optional[str] = None) -> None:
    """Plain lines (URLs and commands are never wrapped); colors only on a terminal."""
    click.secho(text, err=err, fg=fg)


def _say_error(error: BaseException, *, fg: Optional[str] = "red") -> None:
    """An error for the command line (wave 6, design A.7): its message, then one "Next:" line per next step it carries
    (orchestrator/utils/next_steps rendered for the CLI: they name the command, as the CLI always did) and per
    AuthAction. A ToolError prints its message and its steps, or its own next step when it has no steps. Domain chains
    switch their handlers to it when their messages stop naming commands."""
    from orchestrator.tools.registry import ToolError
    from orchestrator.utils.next_steps import render, steps_of
    steps = steps_of(error)
    if isinstance(error, ToolError):   # its `next` is written for an AI
        _say(error.message if steps or not error.next else f"{error.message} Next: {error.next}", err=True, fg=fg)
    else:
        _say(str(error), err=True, fg=fg)
    for line in render(steps, "cli", "en", channel="cli").splitlines():
        _say(line, err=True)
    for action in getattr(error, "actions", ()) or ():
        target = action.command or action.url
        _say(f"Next: {action.label}" + (f": {target}" if target else ""), err=True)


def _usage(message: str):
    _say(message, err=True, fg="red")
    sys.exit(EXIT_USAGE)


def _auth_fail(error: BaseException, code: Optional[int] = None, service=None):
    """The error, its "Next:" lines, and the exit code of its kind (3 rejected, 4 network, 5 storage, 6 policy)."""
    from orchestrator.llm.auth.signin import exit_code
    if (getattr(error, "code", None) or "").startswith("storage."):
        _storage_fail(error, service=service)
    _say_error(error)
    sys.exit(code if code is not None else exit_code(error))


def _storage_fail(error: BaseException, provider: Optional[str] = None, service=None):
    """A vault that cannot be used (exit code 5), with the protections to choose from; nothing is chosen here."""
    own = service.storage_message() if service is not None else None  # the vault's full text, not a summary
    _say(own or str(error), err=True, fg="red")
    if getattr(error, "code", None) in STORAGE_CHOICE_CODES:
        _say("Choose how to protect your credentials (nothing is chosen for you):", err=True)
        for line in ("llm-cli ditto auth storage --use passphrase    a passphrase asked once per start",
                     'llm-cli ditto auth storage --use helper --helper "pass show llmcc/vault-key"',
                     f"llm-cli ditto login {provider or '<provider>'} --insecure-storage    a key file next to the "
                     "vault, NOT encrypted at rest",
                     "LLM_SECRET_STORAGE=ephemeral    memory only, for CI (keys from environment variables)"):
            _say(f"  {line}", err=True)
    sys.exit(5)


def _auth_service(ctx: FrameworkContext):
    """Settings, credential vault and provider layer for the sign-in commands. The framework is not booted: a
    missing keyring is reported with the choices (exit code 5) instead of stopping everything."""
    from orchestrator.llm.auth.signin import SignIn
    fm = ctx.framework_manager
    if fm is not None and getattr(fm, "secrets_manager", None) is not None:
        config, secrets = fm.config, fm.secrets_manager
    else:
        from types import SimpleNamespace
        from orchestrator.Core.config_manager import ConfigManager
        from orchestrator.store_service.vault_switch import framework_vault
        config = ConfigManager(ctx.config_path)
        from orchestrator.Core.secret_hosts import framework_hosts
        secrets = framework_vault(SimpleNamespace(config=config), hosts_of=framework_hosts(config))
        secrets.initialize()  # a failure stays in secrets.storage_error and is reported where a secret is needed
    try:
        return SignIn(config, secrets, http_client=ctx.http_client)
    except (ValueError, OSError) as e:  # a provider catalog in the config folder that cannot be read
        _say(f"The provider catalog cannot be read: {e}", err=True, fg="red")
        sys.exit(1)


def _auth_catalog(ctx: FrameworkContext):
    """The provider catalog alone (no vault, no keyring)."""
    from orchestrator.Core.config_manager import ConfigManager
    from orchestrator.llm import load_catalog
    try:
        return load_catalog(user_dir=ConfigManager(ctx.config_path).config_dir)
    except (ValueError, OSError) as e:
        _say(f"The provider catalog cannot be read: {e}", err=True, fg="red")
        sys.exit(1)


def _auth_preset(catalog, name: str):
    preset = catalog.get(name)
    if preset is not None:
        return preset
    removed = catalog.removed_message(name)
    if removed:
        _say(removed, err=True, fg="red")
        sys.exit(6)
    _usage(f"Unknown AI provider '{redact_secrets(str(name))}'. Choose one of: {', '.join(catalog.ids())}.")


def _method_tags(info) -> str:
    tags = []
    if info.recommended:
        tags.append("recommended")
    if info.spec.opt_in:
        tags.append("advanced, only when chosen")
    if not info.built:
        tags.append("not available in this version")
    return f" ({', '.join(tags)})" if tags else ""


def _named_method(service, preset, method_id: str):
    """--method: a method of the provider, else a usage error (the value redacted like a provider name)."""
    spec = service.method(preset, method_id)
    if spec is None:
        _usage(f"{preset.label} has no sign-in method '{redact_secrets(str(method_id))}'. Methods: "
               f"{', '.join(preset.auth)}.")
    return spec


def _login_method(service, preset, method_id: Optional[str]):
    """--method, the only method, or (at a terminal) the user's pick. Opt-in methods count only when named."""
    if method_id:
        return _named_method(service, preset, method_id)
    if len(preset.methods) == 1:
        return preset.methods[0]
    candidates = [m for m in preset.methods if not m.opt_in]
    if not _interactive():
        if len(candidates) == 1:
            return candidates[0]
        _usage(f"{preset.label} offers several sign-in methods; choose one with --method: "
               f"{', '.join(m.id for m in candidates)}.")
    infos = service.methods(preset)
    _say(f"Sign-in methods of {preset.label}:", err=True)
    for number, info in enumerate(infos, 1):
        _say(f"  {number}) {info.spec.label} [{info.spec.id}]{_method_tags(info)}", err=True)
    default = next((n for n, info in enumerate(infos, 1) if info.recommended), 1)
    choice = click.prompt("Method", type=click.IntRange(1, len(infos)), default=default, err=True)
    return infos[choice - 1].spec


def _ensure_storage(service, preset, insecure: bool, yes: bool) -> None:
    """The vault must be usable before a key is asked for. --insecure-storage is the user's explicit choice of the
    key file when no keyring works; it never replaces a protection that works."""
    from orchestrator.Core.vault_key import StorageError
    problem = service.storage_problem(preset.id)
    if problem is None:
        mode = getattr(service.secrets, "storage_mode", None)
        if insecure and mode != "insecure":
            _say(f"The credential vault is protected with '{mode}', so --insecure-storage is ignored (to switch: "
                 "llm-cli ditto auth storage --use insecure).", err=True, fg="yellow")
        return
    if not insecure or problem.code not in STORAGE_CHOICE_CODES:
        _storage_fail(problem, preset.id, service)
    configured = str(service.config.get("secret_storage", "keyring") or "keyring").strip().lower()
    if configured != "keyring":
        # A helper or passphrase the user chose is never downgraded by a flag (a script may always pass it).
        _say(service.storage_message() or str(problem), err=True, fg="red")
        _say(f"--insecure-storage only replaces a keyring that cannot be used; the vault is protected with "
             f"'{configured}' (secret_storage). Fix that, or switch on purpose: llm-cli ditto auth storage --use "
             "insecure", err=True)
        sys.exit(5)
    warning = "The vault key will be kept in a file next to the vault, NOT encrypted at rest."
    if not yes and _interactive() and not click.confirm(f"{warning} Continue?", default=False, err=True):
        _say("Cancelled.", err=True)
        sys.exit(EXIT_CANCELLED)
    try:
        service.choose_storage("insecure")
    except StorageError as e:
        _storage_fail(e, preset.id)
    _say(f"{warning} (secret_storage: insecure)", err=True, fg="yellow")


def _read_key(spec, preset, *, with_token: bool, from_env: bool, service) -> Tuple[str, str]:
    """The key and where it came from: stdin, the provider's environment variable or a hidden prompt. Never argv."""
    from orchestrator.llm.auth.store import malformed_key
    optional = spec.type == "bearer_optional"
    if with_token:
        key = sys.stdin.read().strip()
        if not key:  # an unset variable in a script: never taken as "no key", which would delete a stored one
            _usage("No key on stdin. Example: printf %s \"$KEY\" | llm-cli ditto login "
                   f"{preset.id} --with-token" + (f". To use it without a key: llm-cli ditto logout {preset.id}"
                                                  if optional else ""))
        if malformed_key(key):
            _usage("The key on stdin has a space, a line break or another character that is never part of a key; "
                   "pipe only the key.")
        return key, "stdin"
    if from_env:
        from orchestrator.llm.auth.signin import EnvKeyError
        try:
            key, name = service.env_key(preset, spec)
        except EnvKeyError as e:
            if e.code == "no_variable":
                _usage(f"{preset.label} ({spec.label}) reads no environment variable; use --with-token or the "
                       "prompt.")
            if e.code == "not_set":
                _usage(f"{' and '.join(spec.env)} {'is' if len(spec.env) == 1 else 'are'} not set.")
            _usage(f"{e.name} has a space, a line break or another character that is never part of a key.")
        return key, f"env:{name}"
    if not _interactive():
        _usage("No terminal to ask for the key: pipe it to --with-token (printf %s \"$KEY\" | llm-cli ditto login "
               f"{preset.id} --with-token) or use --from-env.")
    if spec.where:
        _say(f"Where to find it: {spec.where}", err=True)
    elif spec.key_page:
        _say(f"Create a key at {spec.key_page}", err=True)
    if optional:
        key = click.prompt("API token (Enter for none)", hide_input=True, default="", show_default=False, err=True)
    else:
        key = click.prompt("API key", hide_input=True, err=True)
    if malformed_key(key.strip()):
        _usage("The key has a space or another character that is never part of a key; paste only the key.")
    return key.strip(), "prompt"


def _check_or_fail(service, preset, spec, base_url: Optional[str], **typed):
    """The free check (`base_url`: the address given on the command line, None for the configured one)."""
    with Console(stderr=True).status(f"Checking with {preset.label} ..."):
        result = service.check(preset, spec, base_url, **typed)
    if not result.ok:
        _auth_fail(result.error or RuntimeError("The credential could not be checked."))
    return result


def _summary(head: str, result, *parts: Optional[str]) -> str:
    """"<head>: part, account, N models." with what the check found ("(not checked)" without one)."""
    found = [p for p in parts if p]
    if result is not None:
        found += [p for p in (result.account_label, f"{result.models} models" if result.models is not None else None)
                  if p]
    return head + (f": {', '.join(found)}" if found else "") + (" (not checked)" if result is None else "") + "."


def _primary_hint(service, preset) -> None:
    if not service.client.is_primary(preset):
        _say(f"Ditto's provider is still the one in the AI settings; to use {preset.label}, choose it there or set "
             f"ai_provider: {preset.id}.", err=True)


@ditto.command('login')
@click.argument('provider')
@click.option('--method', 'method_id', metavar='ID',
              help='Sign-in method (see llm-cli ditto auth methods PROVIDER); needed without a terminal when the '
                   'provider offers several')
@click.option('--with-token', is_flag=True,
              help='Read the key from stdin, e.g. printf %s "$KEY" | llm-cli ditto login openai --with-token')
@click.option('--from-env', is_flag=True,
              help="Copy the key from the provider's environment variable (e.g. ANTHROPIC_API_KEY) into the vault")
@click.option('--base-url', metavar='URL',
              help='Server address for providers whose address you set (Ollama, custom); remembered per provider')
@click.option('--workspace-id', metavar='ID', help='Claude API: workspace ID (wrkspc_...) for keys valid in every '
                                                   'workspace of the organization')
@click.option('--organization', metavar='ID', help='OpenAI: organization ID (org-...)')
@click.option('--project', metavar='ID', help='OpenAI: project ID (proj_...)')
@click.option('--profile', metavar='NAME', help='--method ant_profile: the `ant auth login` profile (default: the '
                                                'active one)')
@click.option('--insecure-storage', is_flag=True,
              help='Without a usable keyring: keep the vault key in a file next to the vault (NOT encrypted at rest)')
@click.option('--no-check', is_flag=True, help='Store without the free check (for example offline)')
@click.option('--yes', '-y', is_flag=True,
              help='Do not ask before sending a key over plain http:// or using --insecure-storage')
@pass_context
def ditto_login(ctx: FrameworkContext, provider: str, method_id: Optional[str], with_token: bool, from_env: bool,
                base_url: Optional[str], workspace_id: Optional[str], organization: Optional[str],
                project: Optional[str], profile: Optional[str], insecure_storage: bool, no_check: bool, yes: bool):
    """Sign Ditto in to PROVIDER (anthropic, openai, google, deepseek, openrouter, ollama, custom, ...).

    A key is never taken from the command line: it comes from a hidden prompt, from stdin (--with-token) or from
    the provider's environment variable (--from-env). It is checked for free before it is stored in the
    encrypted vault, and the method is remembered (ai_auth_<provider>). Exit codes: 0 signed in, 2 usage,
    3 rejected, 4 network, 5 credential storage unavailable, 6 not allowed or not available."""
    from orchestrator.llm.auth.errors import auth_error
    from orchestrator.llm.auth.signin import exit_code, valid_profile_name
    from orchestrator.llm.auth.spec import KEY_TYPES
    from orchestrator.llm.settings_change import plain_http_to_remote  # the AI-settings rule every channel shares
    from orchestrator.llm.auth.store import display_origin, last4
    from orchestrator.llm.errors import LLMError, NotConfigured, rejected_key_error

    if with_token and from_env:
        _usage("Use either --with-token or --from-env, not both.")
    service = _auth_service(ctx)
    preset = _auth_preset(service.catalog, provider)
    spec = _login_method(service, preset, method_id)
    if not service.built(preset, spec):
        _auth_fail(auth_error("auth.not_built", provider=preset.id, provider_label=preset.label, method=spec.id))
    fields = {fid: value for fid, value in (("workspace_id", workspace_id), ("organization", organization),
                                            ("project", project)) if value is not None}
    for fid, option in FIELD_OPTIONS:
        if fid in fields and spec.field(fid) is None:
            _usage(f"{option} does not apply to {preset.label} ({spec.label}).")
    try:
        service.store.check_fields(preset, spec, fields)  # a malformed option value is a usage error
    except LLMError as e:
        _usage(str(e))
    keyed = spec.type in KEY_TYPES and not preset.runtime_endpoint
    if (with_token or from_env) and not keyed:
        _usage(f"--with-token and --from-env take a key; {preset.label} ({spec.label}) needs none.")
    if profile is not None and spec.type != "cli_session":
        _usage("--profile belongs to --method ant_profile.")
    try:
        url = service.endpoint(preset, base_url)
    except ValueError as e:
        _usage(str(e))
    except NotConfigured as e:  # the managed local server is not running
        _auth_fail(e, 4)
    if not url and not preset.runtime_endpoint:
        _usage(f"{preset.label} has no server address yet: add --base-url URL.")

    if preset.runtime_endpoint:
        _say(f"{preset.label} needs no sign-in: the framework passes the server's per-start key.")
        if not no_check:
            result = _check_or_fail(service, preset, spec, base_url)
            _say(_summary(f"It answers at {display_origin(url)}", result), fg="green")
        return

    if spec.type == "cli_session":
        profile = (profile or "").strip() or None
        if profile is not None and not valid_profile_name(profile):
            _usage("A profile name has letters, digits, '.', '_' or '-' (at most 64).")
        if spec.note:
            _say(spec.note, err=True, fg="yellow")
        result = None
        if not no_check:
            with Console(stderr=True).status("Checking the profile through the Anthropic SDK ..."):
                result = service.check(preset, spec, profile=profile)
            if not result.ok:
                _say(str(result.error), err=True, fg="red")
                login = " ".join(spec.cli.login) if spec.cli and spec.cli.login else "ant auth login"
                if spec.cli and spec.cli.install and shutil.which("ant") is None:
                    _say(f"Next: install the ant CLI: {spec.cli.install}", err=True)
                _say(f"Next: sign in with the ant CLI: {login}" + (f" --profile {profile}" if profile else ""),
                     err=True)
                sys.exit(exit_code(result.error) if result.error else 3)
        service.use_method(preset, spec, profile=profile)
        which = f"profile '{profile}'" if profile else "active profile"
        _say(_summary(f"Ditto uses the ant CLI {which} for {preset.label}", result), fg="green")
        _say(f"Back to the API key: llm-cli ditto logout {preset.id} --method {spec.id}", err=True)
        _primary_hint(service, preset)
        return

    if spec.type == "none":
        result = None if no_check else _check_or_fail(service, preset, spec, base_url)
        service.use_method(preset, spec, base_url, remember_url=bool(base_url))
        _say(_summary(f"{preset.label} at {display_origin(url)}", result, "no sign-in needed"), fg="green")
        _primary_hint(service, preset)
        return

    # A key method (api_key, bearer_optional).
    if spec.type == "api_key":
        _ensure_storage(service, preset, insecure_storage, yes)
    key, source = _read_key(spec, preset, with_token=with_token, from_env=from_env, service=service)
    if key and spec.rejected(key):
        _auth_fail(rejected_key_error(preset))  # before any request
    if key and spec.type == "bearer_optional":
        _ensure_storage(service, preset, insecure_storage, yes)
    if key and plain_http_to_remote(url) and not yes:
        warning = f"{display_origin(url)} uses plain http://, so the key travels unencrypted to another computer."
        if not _interactive():
            _usage(f"{warning} Add --yes to send it anyway.")
        if not click.confirm(f"{warning} Continue?", default=False, err=True):
            _say("Cancelled.", err=True)
            sys.exit(EXIT_CANCELLED)
    result = None if no_check else _check_or_fail(service, preset, spec, base_url, key=key, fields=fields)
    try:
        if key:
            saved = service.save_key(preset, spec, key, base_url, fields=fields, source=source,
                                     remember_url=bool(base_url), checked=result)
            warnings = saved.warnings
        else:  # an optional key left empty: no key for this address
            service.sign_out(preset, spec, base_url)
            service.use_method(preset, spec, base_url, remember_url=bool(base_url))
            warnings = []
    except ValueError as e:
        _usage(str(e))
    except LLMError as e:
        _auth_fail(e, service=service)
    if key:
        ending = last4(key)
        _say(_summary(f"Signed in to {preset.label}", result, spec.label + (f" ...{ending}" if ending else "")),
             fg="green")
    else:
        _say(_summary(f"{preset.label} at {display_origin(url)}", result, "used without a key"), fg="green")
    if result is not None and result.ok and result.error is not None:
        _say(str(result.error), err=True, fg="yellow")
    for warning in warnings:
        _say(warning, err=True, fg="yellow")
    if key and getattr(service.secrets, "storage_mode", None) == "ephemeral":
        _say("The key is kept in memory for this run only (secret_storage: ephemeral); nothing was saved.",
             err=True, fg="yellow")
    elif source.startswith("env:"):
        _say(f"The key from {source[4:]} is now stored in the vault; the variable is no longer needed.", err=True)
    _primary_hint(service, preset)


@ditto.command('logout')
@click.argument('provider')
@click.option('--method', 'method_id', metavar='ID', help='Sign-in method to sign out of (default: the one in use)')
@click.option('--base-url', metavar='URL', help='Server address whose key is deleted (providers whose address you '
                                                'set; default: the configured one)')
@pass_context
def ditto_logout(ctx: FrameworkContext, provider: str, method_id: Optional[str], base_url: Optional[str]):
    """Sign Ditto out of PROVIDER. The local copy is deleted first; the command says what it cannot revoke and
    where you revoke the key itself."""
    from orchestrator.llm.auth.store import display_origin
    from orchestrator.llm.errors import LLMError
    service = _auth_service(ctx)
    preset = _auth_preset(service.catalog, provider)
    try:
        url = service.endpoint(preset, base_url) if base_url else None
    except ValueError as e:
        _usage(str(e))
    if method_id:
        spec = _named_method(service, preset, method_id)
    else:
        current = service.status(preset, url)
        spec = service.chosen(preset) or (preset.method(current.method) if current.method else None) \
            or service.recommended(preset) or preset.methods[0]
    try:
        result = service.sign_out(preset, spec, url)
    except ValueError as e:
        _usage(str(e))
    except LLMError as e:
        _auth_fail(e, service=service)
    where = f" at {display_origin(url)}" if url else ""
    if spec.type in ("api_key", "bearer_optional") and result.note is None:
        _say(f"Signed out of {preset.label}: the stored key{where} was deleted from this computer." if result.deleted
             else f"No key was stored for {preset.label}{where}; nothing was deleted.",
             fg="green" if result.deleted else None)
        if result.revoke_url:
            _say(f"The key itself keeps working until you revoke it at {result.revoke_url}")
        if result.env_variable:
            _say(f"{result.env_variable} is still set, so Ditto keeps using the key from it; unset it to stop.",
                 err=True, fg="yellow")
    elif spec.type == "cli_session":
        _say(f"Ditto no longer uses the ant CLI profile for {preset.label}." if result.deleted
             else f"Ditto was not using the ant CLI profile for {preset.label}.", fg="green" if result.deleted else None)
        if result.note:
            _say(result.note, err=True)
    elif spec.type == "none":
        _say(f"{preset.label}: the remembered server address and method were forgotten." if result.deleted
             else f"{preset.label} needs no sign-in; nothing was stored.")
    else:
        _say(result.note or f"Signed out of {preset.label}.")
        if result.revoke_url:
            _say(f"Revoke it at {result.revoke_url}")


@ditto.group('auth')
def ditto_auth():
    """Sign-in state, sign-in methods, credential storage and the vault key"""
    pass


@ditto_auth.command('status')
@click.option('--json', 'as_json', is_flag=True, help='Machine-readable output (never a key: the last four '
                                                      'characters at most)')
@click.option('--check', is_flag=True, help='Also run the free check for every provider with a credential (network)')
@pass_context
def auth_status(ctx: FrameworkContext, as_json: bool, check: bool):
    """Per provider: sign-in method, where the credential comes from, account and the last four characters of the
    key. Exit code 5 when the credential vault cannot be used; with --check the code of the first failed check."""
    from orchestrator.llm.auth.signin import STORAGE, exit_code
    service = _auth_service(ctx)
    statuses = service.status_all(check=check)
    storage = service.storage()
    failed = next((s.check.error for s in sorted(statuses, key=lambda s: not s.primary)
                   if s.check is not None and not s.check.ok), None)
    if as_json:
        click.echo(json.dumps({"storage": storage, "providers": [s.to_dict() for s in statuses]}, indent=2,
                              ensure_ascii=False))
    else:
        table = Table(title="Sign-in")
        for column in ("Provider", "Method", "Source", "Account / key", "Status"):
            table.add_column(column)
        if check:
            table.add_column("Check")
        for st in statuses:
            key = " · ".join(p for p in (st.account, f"...{st.last4}" if st.last4 else None,
                                         st.fields.get("workspace_id")) if p)
            state = "credential vault unavailable (see below)" if st.state == STORAGE else st.message
            row = [escape(("* " if st.primary else "") + st.label), escape(st.method_label or "-"),
                   escape(st.source or "-"), escape(key or "-"), escape(state)]
            if check:
                row.append(escape(st.check.message) if st.check is not None else "-")
            table.add_row(*row)
        console.print(table)
        _say("* Ditto's provider (ai_provider). Sign in: llm-cli ditto login <provider>")
        if storage["usable"]:
            _say(f"Credential vault: {storage['mode']}" + (f", {storage['file']}" if storage["file"] and
                                                            storage["mode"] != "ephemeral" else ""))
    if not storage["usable"]:
        if as_json:
            sys.exit(5)
        _storage_fail(service.storage_problem(), service=service)
    if failed is not None:
        sys.exit(exit_code(failed))


@ditto_auth.command('methods')
@click.argument('provider', required=False)
@click.option('--json', 'as_json', is_flag=True, help='Machine-readable output')
@pass_context
def auth_methods(ctx: FrameworkContext, provider: Optional[str], as_json: bool):
    """Sign-in methods per provider in the order they are preferred, with the key page, environment variables,
    extra options and policy notes. Needs neither the vault nor the network."""
    from orchestrator.llm.auth.signin import method_infos
    from orchestrator.llm.auth.spec import TYPE_LABELS
    catalog = _auth_catalog(ctx)
    presets = [_auth_preset(catalog, provider)] if provider else list(catalog.providers.values())
    options = dict(FIELD_OPTIONS)
    if as_json:
        click.echo(json.dumps({"providers": [{
            "provider": p.id, "label": p.label, "methods": [{
                "id": i.spec.id, "type": i.spec.type, "label": i.spec.label, "built": i.built,
                "recommended": i.recommended, "opt_in": i.spec.opt_in, "key_page": i.spec.key_page,
                "env": list(i.spec.env), "fields": [f.id for f in i.spec.fields], "note": i.spec.note,
                "where": i.spec.where} for i in method_infos(p)]} for p in presets]}, indent=2, ensure_ascii=False))
        return
    for preset in presets:
        _say(f"{preset.label} [{preset.id}]")
        for number, info in enumerate(method_infos(preset), 1):
            spec = info.spec
            _say(f"  {number}. {spec.label} [{spec.id}] - {TYPE_LABELS.get(spec.type, spec.type)}{_method_tags(info)}")
            if spec.key_page:
                _say(f"     key page: {spec.key_page}")
            if spec.where:
                _say(f"     where: {spec.where}")
            if spec.env:
                _say(f"     environment: {', '.join(spec.env)} (llm-cli ditto login {preset.id} --from-env)")
            if spec.fields:
                _say("     options: " + ", ".join(f"{options.get(f.id, f.id)} ({f.label})" for f in spec.fields))
            if spec.note:
                _say(f"     note: {spec.note}")


@ditto_auth.command('balance')
@click.argument('provider', required=False)
@click.option('--refresh', is_flag=True, help='Read the balances now, not the ones kept for up to 10 minutes')
@click.option('--json', 'as_json', is_flag=True, help='Machine-readable output')
@pass_context
def auth_balance(ctx: FrameworkContext, provider: Optional[str], refresh: bool, as_json: bool):
    """The balance of every cloud provider you are signed in to, or of PROVIDER, as the provider's API tells it, with
    the euro value from the ECB's rate; a provider without a balance endpoint is named with the page that shows it"""
    from types import SimpleNamespace
    from orchestrator.Core import account_balance
    service = _auth_service(ctx)
    preset = _auth_preset(service.catalog, provider) if provider else None
    framework = SimpleNamespace(config=service.config, secrets_manager=service.secrets)
    balances = account_balance.signed_in_balances(framework, "cli", service, preset.id if preset else None,
                                                  refresh=refresh)
    if not balances and not as_json:
        _say("You are not signed in to a cloud provider, so there is no balance to read.")
        return
    _print_balances(framework, balances, refresh, as_json)


@ditto_auth.command('storage')
@click.option('--use', 'mode', type=click.Choice(['keyring', 'helper', 'passphrase', 'insecure', 'ephemeral']),
              help='Protect the vault this way from now on (every stored credential is re-encrypted)')
@click.option('--helper', 'helper', metavar='COMMAND',
              help='With --use helper: the command that prints the vault key, e.g. "pass show llmcc/vault-key" '
                   '(run without a shell)')
@click.option('--yes', '-y', is_flag=True, help='Do not ask before choosing the unencrypted key file')
@pass_context
def auth_storage(ctx: FrameworkContext, mode: Optional[str], helper: Optional[str], yes: bool):
    """Show how the credential vault is protected, or choose another protection with --use. Nothing is chosen
    automatically; exit code 5 when the vault cannot be used."""
    from orchestrator.Core.vault_key import StorageError
    if mode == "ephemeral":
        _usage("ephemeral protects no vault and is chosen per run: LLM_SECRET_STORAGE=ephemeral llm-cli ...")
    if helper is not None and mode != "helper":
        _usage("--helper belongs to --use helper.")
    service = _auth_service(ctx)
    if mode is None:
        info = service.storage()
        if not info["usable"]:
            _storage_fail(service.storage_problem(), service=service)
        _say(f"The credential vault is protected with '{info['mode']}'."
             + (f" File: {info['file']}" if info["file"] and info["mode"] != "ephemeral" else ""))
        _say("Other choices: " + "; ".join(f"{name}: {text}" for name, text in info["choices"].items()
                                           if name != info["mode"]))
        return
    if mode == "insecure" and not yes and _interactive() and not click.confirm(
            "The vault key will be kept in a file next to the vault, NOT encrypted at rest. Continue?",
            default=False, err=True):
        _say("Cancelled.", err=True)
        sys.exit(EXIT_CANCELLED)
    try:
        service.choose_storage(mode, helper)
    except StorageError as e:
        _storage_fail(e)
    _say(f"The credential vault is now protected with '{mode}'.", fg="green")


@ditto_auth.command('rotate-key')
@pass_context
def auth_rotate_key(ctx: FrameworkContext):
    """Create a new vault key and re-encrypt every stored credential with it; the old key is removed."""
    from orchestrator.Core.vault_key import StorageError
    from orchestrator.llm.errors import LLMError
    service = _auth_service(ctx)
    try:
        service.rotate_key()
    except (LLMError, StorageError) as e:
        _storage_fail(e, service=service)
    if getattr(service.secrets, "storage_mode", None) == "ephemeral":
        _say("The vault is kept in memory for this run only (secret_storage: ephemeral); the new key is not saved.",
             err=True, fg="yellow")
        return
    _say("Vault key rotated: every stored credential is re-encrypted with the new key, and the old key was removed.",
         fg="green")


# ============================================================================
# DOCTOR (the 3.0.0 name of Mojo, kept as an alias with its options, output and exit codes)
# ============================================================================

DOCTOR_NOTE = ("Note: the health check is Mojo now: 'llmcf mojo' checks (Mojo Oracle) and 'llmcf mojo --miracle' "
               "repairs (Mojo Miracle); 'llm-cli doctor' keeps working.")


@cli.command('update')
@click.option('--check', 'check_only', is_flag=True, help='Only say how many new commits the checkout has; change nothing')
@click.option('--offline', is_flag=True, help='Install the tested dependency set (uv.lock) without resolving anew')
@click.option('--yes', is_flag=True, help='Do not ask before the update starts (the installer still asks its own questions)')
def update(check_only: bool, offline: bool, yes: bool):
    """Update the framework: the checkout you installed from moves forward (git, fast-forward only), then its
    installer runs again and installs the newest compatible dependencies, checked, with a way back"""
    from orchestrator.Core.framework import APP_ROOT
    from orchestrator.utils.updater import UpdateError, UpdateManager
    manager = UpdateManager(APP_ROOT)
    source = manager.source_root()
    if source is None:
        click.echo(f"No git checkout to update from ({APP_ROOT} is none and names none). Update from the folder "
                   "you installed from: git pull, then run its installer again.", err=True)
        sys.exit(1)
    new = manager.check_for_updates()
    click.echo(f"{source}: {new} new commit(s) upstream." if new else
               f"{source}: no new commits upstream; the installer still takes the newest dependencies.")
    if check_only:
        return
    flags = ("--offline",) if offline else ()
    if not yes and not click.confirm(f"Run the installer {' '.join(manager.installer_command(*flags))} now?",
                                     default=False, err=True):
        click.echo("Nothing changed.")
        return
    try:
        code = manager.run(*flags)
    except UpdateError as e:
        click.echo(str(e), err=True)
        sys.exit(1)
    if code:
        click.echo(f"The installer ended with exit code {code}; its messages above say why.", err=True)
    sys.exit(code)


LAUNCHER_STATES = {
    "missing": "not there",
    "current": "present and up to date",
    "outdated": "present, but for another installation ('llm-cli launcher install' updates it)",
    "foreign": "a file of this name the framework did not write; it stays as it is",
}
LAUNCHER_RESULTS = {
    "written": "The start entry is written: {path}",
    "unchanged": "The start entry was already up to date: {path}",
    "covered": "The Start-menu shortcut for all accounts is up to date; nothing to do: {path}",
    "foreign": "A file of this name that the framework did not write is in the way; it stays as it is: {path}",
    "failed": "The start entry could not be written: {path}",
    "removed": "The start entry is removed: {path}",
    "missing": "There was no start entry of your own to remove: {path}",
}


@cli.group()
def launcher():
    """The start entry that opens the GUI without a terminal: on Linux your application-menu entry, on Windows the
    Start-menu shortcut (it starts pythonw.exe, so no console window opens). The installer writes it; these
    commands show, create or repair, and remove it without installing again"""


def _launcher_entries():
    from orchestrator.utils import launcher as start_entry
    if not start_entry.supported():
        click.echo("This system has no start entry the framework writes (only Linux and Windows have one).")
        sys.exit(1)
    return start_entry


@launcher.command('status')
def launcher_status():
    """Show the start entry: where it is and whether it is up to date"""
    start_entry = _launcher_entries()
    for entry in start_entry.status():
        whose = "for all accounts (from the installer)" if entry.scope == "everyone" else "your own"
        click.echo(f"{entry.path}: {LAUNCHER_STATES[entry.state]} ({whose})")


@launcher.command('install')
def launcher_install():
    """Create the start entry, or repair it when it no longer fits this installation"""
    start_entry = _launcher_entries()
    try:
        result = start_entry.install()
    except (OSError, ValueError) as e:
        click.echo(f"The start entry could not be written: {e}", err=True)
        sys.exit(1)
    entries = {e.scope: e for e in start_entry.status()}
    entry = entries.get("everyone") if result == "covered" else entries.get("person")
    path = entry.path if entry is not None else "(no start entry found)"   # status() names every entry it knows
    click.echo(LAUNCHER_RESULTS[result].format(path=path), err=result in ("foreign", "failed"))
    sys.exit(1 if result in ("foreign", "failed") else 0)


@launcher.command('remove')
def launcher_remove():
    """Remove your own start entry (only one the framework wrote; the shortcut for all accounts on Windows goes with
    the uninstaller)"""
    start_entry = _launcher_entries()
    path = next(e for e in start_entry.status() if e.scope == "person").path
    try:
        result = start_entry.remove()
    except OSError as e:
        click.echo(f"The start entry could not be removed: {e}", err=True)
        sys.exit(1)
    click.echo(LAUNCHER_RESULTS[result].format(path=path), err=result == "foreign")
    sys.exit(1 if result == "foreign" else 0)


@cli.command('doctor')
@click.option('--json', 'as_json', is_flag=True, help='Machine-readable output')
@click.option('--fix', is_flag=True, help='Apply automatic fixes up to --tier, then check again')
@click.option('--tier', default=1, show_default=True, type=click.IntRange(1, 2),
              help='1: harmless fixes (makes your personal folder private); 2: also lists the framework\'s build '
                   'images (name, id, size, what each is; nothing ticked) and deletes exactly those you pick and '
                   'confirm in a terminal; the Docker build cache is never cleared')
@pass_context
def doctor(ctx: FrameworkContext, as_json: bool, fix: bool, tier: int):
    """Check the installation and explain how to fix problems (exit code 0 ok, 1 warnings, 2 errors)"""
    from orchestrator.Core.doctor import Doctor, Severity
    click.echo(DOCTOR_NOTE, err=True)
    ctx.require_framework()
    doc = Doctor(ctx.framework_manager)
    report, why_not = _doctor_fix(doc) if fix else (doc.run(), {})
    if as_json:
        data = report.to_dict()
        if fix and tier >= 2:  # listed only: a deletion needs the person's yes at a terminal
            data["framework_images"] = _doctor_image_listing(ctx.framework_manager)
        click.echo(json.dumps(data, indent=2))
        sys.exit(report.exit_code)
    icons = {Severity.OK: "[green]✔[/green]", Severity.INFO: "[blue]ℹ[/blue]",
             Severity.WARN: "[yellow]![/yellow]", Severity.ERROR: "[red]✘[/red]"}
    for finding in report.findings:
        console.print(f"{icons[finding.severity]} {escape(finding.subsystem)}: {escape(finding.message)}")
        if finding.severity != Severity.OK and finding.fix_hint:
            tier_note = f" (automatic fix: --fix --tier {finding.fix_tier})" if finding.fix else ""
            console.print(f"    → {escape(finding.fix_hint)}{tier_note}")
    for code in report.fixed:
        console.print(f"[green]Fixed: {escape(code)}[/green]")
    for code in report.still_present:
        why = f" ({why_not[code]})" if why_not.get(code) else ""
        console.print(f"[yellow]Still present after the fix: {escape(code)}{escape(why)}[/yellow]")
    if fix and tier >= 2:
        _doctor_free_space(ctx.framework_manager)
    sys.exit(report.exit_code)


def _doctor_fix(doc):
    """`--fix` (tier 1 and the first part of tier 2): the harmless repairs of Mojo Miracle (they only narrow access or
    switch to an intact build; audited, applied only while nothing changed, checked again), reported as the doctor
    did: `fixed` and `still_present`, plus why each one still present was not repaired (for the person's output)."""
    terminal = _interactive()
    asked: Dict[str, Any] = ({"decision": "person", "answered_by": "person", "confirm_channel": "framework-cli"}
                             if terminal else {})
    # A Miracle run of the person: it closes an open Oracle run, without the logo.
    result = doc.miracle(actor="cli", at_terminal=False, closes_circle=True, **asked)
    report = result.after
    report.fixed, report.still_present, why_not = _miracle_fixed(result)
    return report, why_not


def _miracle_fixed(result) -> Tuple[List[str], List[str], Dict[str, str]]:
    """The repairs Mojo Miracle tried, as `doctor --fix` reports them: the codes it repaired, the codes still present
    after it, and why each of those was not repaired."""
    tried = [e for e in result.entries if e.verdict == "miracle"]
    still = [e for e in tried if e.outcome not in ("repaired", "already_fixed")]
    return ([e.finding.code for e in tried if e.outcome == "repaired"], [e.finding.code for e in still],
            {e.finding.code: e.reason for e in still})


def _doctor_image_listing(framework) -> dict:
    """Tier 2 for `--json`: the list only (nothing is deleted without the person's yes at a terminal)."""
    from orchestrator.Core.mojo.docker_objects import DockerUnavailable, docker_storage, framework_image_plan
    try:
        plan = framework_image_plan(framework)
    except DockerUnavailable as e:
        return {"available": False, "problem": str(e), "images": [], "deleted": False}
    items = plan.items if plan is not None else []
    storage = docker_storage(framework) or {}
    return {"available": True, "deleted": False, "docker_root": storage.get("root") or None,
            "note": "Nothing is deleted with --json: run 'llm-cli doctor --fix --tier 2' in a terminal (or use Tools "
                    "> Framework Build Images... in the GUI) and tick the images to delete.",
            "images": [{"name": i.speaking_name, "id": i.file_name, "size_bytes": i.size_bytes, "what": i.what}
                       for i in items]}


def _doctor_free_space(framework, heading: str = "Tier 2: the framework's build images",
                       again: str = "llm-cli doctor --fix --tier 2") -> Tuple[int, str]:
    """Tier 2 (and Mojo Miracle at a terminal): lists every build image of the framework (name, id, size, what each
    is), nothing ticked, and deletes exactly the images the person picks and then confirms at a terminal (default no).
    Docker's build cache is never cleared: it cannot be limited to the framework. The same list and deletion as Tools >
    Framework Build Images... in the GUI: the one deletion path for the framework's Docker images. Returns how many
    images were deleted and, when none was, why ("" when the person chose none). The listing and the deletion are
    docker_objects.offer_image_list's, which the GUI's Mojo window opens with its deletion dialog."""
    from orchestrator.Core.deletion import size_text
    from orchestrator.Core.mojo.docker_objects import offer_image_list
    cache_note = ("Docker's build cache is not touched: it cannot be limited to the framework ('docker system df' "
                  "shows its size; 'docker builder prune' would clear it for every project on this computer).")
    console.print(f"\n[bold]{escape(heading)}[/bold]")

    def where(root: str) -> None:
        if root:
            console.print(f"Docker keeps its images in {escape(root)}.")

    def ask(plan, root: str):
        where(root)
        console.print("Sizes include layers other images may share, so less space can be freed. " + escape(cache_note))
        return confirm_deletion(plan, title=f"{len(plan.items)} framework build images, "
                                            f"{size_text(plan.total_bytes)}", multiple=True, again=again)

    outcome = offer_image_list(framework, ask, actor="cli")
    if not outcome.listed:
        console.print(f"[yellow]{escape(outcome.problem)}[/yellow] {escape(cache_note)}")
        return 0, outcome.why
    if outcome.plan is None:
        where(outcome.root)
        console.print(f"No framework images to delete. {escape(cache_note)}")
        return 0, outcome.why
    if outcome.problem:
        console.print(f"[yellow]{escape(outcome.problem)}[/yellow]")
        return 0, outcome.why
    result = outcome.result
    if result is None:
        return 0, ""
    for name in result.deleted:
        console.print(f"[green]Deleted: {escape(name)}[/green]")
    _print_kept(result)
    console.print(f"{len(result.deleted)} images deleted, about {size_text(result.freed_bytes)}.")
    return outcome.count, outcome.why


# ============================================================================
# LOGS (the framework's one log the person and Ditto read: framework.log of every process)
# ============================================================================

LOG_LEVEL_CHOICE = click.Choice(["trace", "debug", "info", "warning", "error"], case_sensitive=False)


@cli.group()
def logs():
    """The framework's log: what every process (the CLI, the GUI, the MCP server) did and what failed"""


def _framework_log(ctx: FrameworkContext) -> Any:
    """The framework's log (store_service/log_switch.PersonLog), from the settings without booting."""
    from orchestrator.store_service.log_switch import person_log
    config, _resolve = _settings(ctx)
    return person_log(config)


def _say_log_problem(problem: str) -> None:
    """Why only a part of the log is shown (on the error stream: --json stays a list)."""
    if problem:
        click.echo(_printable(f"Only what still waits on this computer: {problem}."), err=True)


@logs.command('show')
@click.option('--level', type=LOG_LEVEL_CHOICE, default="info", show_default=True,
              help='The lowest level shown')
@click.option('--since', 'since', type=click.IntRange(min=0), default=0, metavar='MINUTES',
              help='Only the last MINUTES minutes (0: all)')
@click.option('--part', default="", metavar='TEXT', help='Only the parts of the framework whose name contains TEXT '
                                                         '(for example BuildEngine, mojo, mcp)')
@click.option('--lines', type=click.IntRange(min=1, max=10000), default=50, show_default=True,
              help='The newest LINES entries')
@click.option('--json', 'as_json', is_flag=True, help='Machine-readable output: the entries as a JSON list')
@pass_context
def logs_show(ctx: FrameworkContext, level: str, since: int, part: str, lines: int, as_json: bool):
    """The newest entries of the framework's log, oldest first"""
    from orchestrator.utils import framework_log
    log = _framework_log(ctx)
    found = log.read(level=level, since=framework_log.minutes_ago(since), part=part, limit=lines)
    entries = found.entries
    _say_log_problem(found.problem)
    if as_json:
        click.echo(json.dumps(entries, indent=2, ensure_ascii=False, default=str))
        return
    if not entries:
        console.print(f"No entries in {escape(log.place)} for this choice.")
        return
    for entry in entries:
        text = escape(_printable(framework_log.entry_text(entry)))
        style = {"ERROR": "red", "CRITICAL": "red", "WARNING": "yellow"}.get(str(entry.get("level")), "")
        console.print(f"[{style}]{text}[/{style}]" if style else text)


@logs.command('export')
@click.argument('file', type=click.Path(dir_okay=False, writable=True))
@click.option('--level', type=LOG_LEVEL_CHOICE, default="trace", show_default=True,
              help='The lowest level exported')
@click.option('--since', 'since', type=click.IntRange(min=0), default=0, metavar='MINUTES',
              help='Only the last MINUTES minutes (0: all)')
@click.option('--format', 'fmt', type=click.Choice(["json", "text"]), default=None,
              help='json or text (default: from the file name, .json is JSON, everything else text)')
@pass_context
def logs_export(ctx: FrameworkContext, file: str, level: str, since: int, fmt: Optional[str]):
    """Write the framework's log to FILE (private, your home folder written as ~USER), to read or to attach to a bug
    report"""
    from orchestrator.utils import framework_log
    found = _framework_log(ctx).read(level=level, since=framework_log.minutes_ago(since))
    entries = found.entries
    _say_log_problem(found.problem)
    chosen = fmt or ("json" if file.lower().endswith(".json") else "text")
    try:
        path = framework_log.export(entries, Path(file), chosen)
    except OSError as e:
        console.print(f"[red]Could not write {escape(file)}: {escape(e.strerror or str(e))}[/red]")
        sys.exit(1)
    console.print(f"[green]{len(entries)} entries written to {escape(str(path))} ({chosen}).[/green]")


PART_LEVEL_CHOICE = click.Choice(["trace", "debug", "info", "warning", "error", "critical"], case_sensitive=False)


@logs.command('level')
@click.argument('part')
@click.argument('level', type=PART_LEVEL_CHOICE, required=False)
@click.option('--reset', is_flag=True, help='Remove the part\'s own level: it logs at the framework\'s level again')
@pass_context
def logs_level(ctx: FrameworkContext, part: str, level: Optional[str], reset: bool):
    """Give one part of the framework its own log level: PART is a name as `logs show` shows it (for example
    BuildEngine or ToolRegistry) or a dotted prefix of one (orchestrator.Core covers everything below it), LEVEL trace
    (the finest: a board's operations, the tool calls, a job's state changes), debug, info, warning, error or
    critical. Saved in your settings; this command and every process started later use it
    (a running GUI takes it in Help > Framework Log... or at its next start). Only you set it; an AI may read it."""
    from orchestrator.utils.logging import set_part_level
    if reset == (level is not None):
        console.print("[red]Give a LEVEL, or --reset to remove the part's own level.[/red]")
        sys.exit(2)
    config, _resolve = _settings(ctx)
    try:
        levels = set_part_level(config, part, None if reset else level)
    except ValueError as e:
        console.print(f"[red]{escape(str(e))}[/red]")
        sys.exit(2)
    except OSError as e:
        console.print(f"[red]{escape(str(e))}[/red]")
        sys.exit(1)
    if reset:
        console.print(f"[green]{escape(part)} logs at the framework's level again.[/green]")
    else:
        console.print(f"[green]{escape(part)}: {levels[part]}[/green]")


@logs.command('levels')
@click.option('--json', 'as_json', is_flag=True, help='Machine-readable output: the levels as a JSON object')
@pass_context
def logs_levels(ctx: FrameworkContext, as_json: bool):
    """The parts of the framework that have their own log level"""
    from orchestrator.utils.logging import LOG_LEVELS_SETTING, part_levels_of
    config, _resolve = _settings(ctx)
    levels = part_levels_of(config.get(LOG_LEVELS_SETTING, {}))
    if as_json:
        click.echo(json.dumps(levels, indent=2))
        return
    if not levels:
        console.print("No part has its own log level; every part logs at the framework's level.")
        return
    for part, level in sorted(levels.items()):
        console.print(f"{escape(part)}: {level}")


@logs.command('move')
@pass_context
def logs_move(ctx: FrameworkContext):
    """Move your records (builds with their logs, jobs, fix proposals, benchmark results, the audit log, the
    framework's log) into the store service llmcf-store, once you confirm it in a terminal; your old copy stays until
    you delete it"""
    ctx.require_framework()
    if not _run_records_move_cli(ctx):
        sys.exit(1)


@logs.command('delete-old')
@pass_context
def logs_delete_old(ctx: FrameworkContext):
    """Delete the old copy of your records in your own folders after their move into llmcf-store: exactly what you
    confirm in a terminal, to the trash or for good"""
    ctx.require_framework()
    if not _delete_old_copy_cli(ctx, "records"):
        sys.exit(1)


def _run_records_move_cli(ctx: FrameworkContext) -> bool:
    """The records' move into llmcf-store with the person's answers at a terminal (DESIGN round 162, part 4e-3): the yes
    to the move, progress, what the service did not take, and the deletion plan of the old copy (the default is no).
    False when it did not happen because of a problem (it says why)."""
    from orchestrator.Core.deletion import size_text
    from orchestrator.store_service import records_move_flow as flow
    fm = ctx.framework_manager
    offer = flow.offer(fm)
    if offer is None:
        console.print(escape(flow.why_not(fm) or "The move is not offered here now."))
        return flow.moved(fm)
    console.print(f"Your records ({size_text(offer.own_bytes)} in your own folders) move into the store service "
                  "llmcf-store: your build requests, your builds with their logs, your jobs, the fix proposals of AI "
                  "apps, your benchmark results, the audit log and the framework's log. Everything is handed over and "
                  "compared there. After it no program of your account changes what Mojo, Ditto and AI apps read in "
                  "them. Your old copy stays as it is until you delete it.")
    if not _interactive():
        console.print("[yellow]Nothing was moved: the move needs your answer at a terminal ('llm-cli logs move')."
                      "[/yellow]")
        return True
    if not click.confirm("Move your records into llmcf-store now?", default=False):
        flow.decline_at_start()   # not begun at start again
        console.print("Nothing was moved. 'llm-cli logs move' offers it again.")
        return True
    try:
        with console.status("Moving your records...") as status:
            marker = flow.run_move(
                fm, lambda phase, done, total: status.update(escape(flow.phase_text(phase, done, total))))
    except (flow.RecordsMoveFailed, flow.NoMove) as e:
        console.print(f"[red]Nothing was moved: {escape(str(e))}[/red]")
        return False
    console.print(f"[green]Moved: your records are kept in llmcf-store now ({flow.moved_count(marker)} entries "
                  "compared).[/green]")
    left_out = flow.not_taken_text(marker)
    if left_out:
        console.print(f"[yellow]Not taken by the service, still in your old copy only: {escape(left_out)}[/yellow]")
    if flow.old_copy_plan(fm) is not None:
        if click.confirm("Look at the deletion plan of the old copy now? (Later: 'llm-cli logs delete-old')",
                         default=False):
            _delete_old_copy_cli(ctx, "records")
        else:
            console.print("Your old copy stays in your own folders; 'llm-cli logs delete-old' offers its deletion at "
                          "any time.")
    return True


# ============================================================================
# MOJO (the health check: Mojo Oracle looks, Mojo Miracle repairs; round 6 design 7, round 7 items 11', M', T)
# ============================================================================

MOJO_ICONS = {"ok": "[green]✔[/green]", "info": "[blue]ℹ[/blue]", "warn": "[yellow]![/yellow]",
              "error": "[red]✘[/red]"}


@cli.command('mojo')
@click.option('--oracle', 'mode', flag_value='oracle', default=True,
              help='Only look and report what was found (the default); at a terminal it then offers Mojo Miracle')
@click.option('--miracle', 'mode', flag_value='miracle',
              help='Repair what can be repaired, then report what was repaired, what was not and why')
@click.option('--json', 'as_json', is_flag=True,
              help='Machine-readable output; never asks and never deletes (with --miracle only the harmless repairs '
                   'run)')
@click.option('--board', 'board', default=None, metavar='NAME',
              help="Check this one trusted board now: its label, device ID or address (one connection to its SSH "
                   "port, no login). Without it Mojo contacts no board and reports only what was recorded")
@pass_context
def mojo(ctx: FrameworkContext, mode: str, as_json: bool, board: Optional[str]):
    """Check the installation (Mojo Oracle) and repair what can be repaired (Mojo Miracle); exit code 0 ok, 1
    warnings, 2 errors"""
    from orchestrator.Core.mojo import Mojo, offers
    if board is not None and mode != "oracle":
        _usage("--board goes with --oracle: Mojo Oracle checks the board, Mojo Miracle repairs nothing on a board.")
    ctx.require_framework()
    framework = ctx.framework_manager
    contact = (_mojo_board(ctx, board),) if board is not None else ()
    engine = Mojo(framework, contact=contact)
    report = engine.run()
    offered = offers(framework, report)
    if as_json:
        if mode == "miracle":
            # Without a person at a terminal: only the harmless repairs (round 6 Q11); nothing is deleted.
            # A Miracle run of the person: it closes an open Oracle run, without the logo (--json shows none).
            result = engine.miracle(actor="cli", at_terminal=False, before=report, closes_circle=True)
            data = {"mode": mode, **_mojo_dict(result.after, offers(framework, result.after)),
                    **_mojo_miracle_dict(result)}
        else:
            data = {"mode": mode, **_mojo_dict(report, offered)}
        click.echo(json.dumps(data, indent=2))
        sys.exit(data["exit_code"])
    from orchestrator.Core.mojo.banner import close_oracle, oracle_open, record_oracle
    terminal = _interactive()
    _mojo_print_oracle(report, offered, terminal)
    _mojo_offer_boards(framework, report, terminal)
    if mode == "oracle":
        from orchestrator.Core.mojo.views import miracle_acts
        if terminal:   # an open Oracle run: a Miracle run at a terminal after it closes the circle (round 27)
            record_oracle(framework)
        acts = miracle_acts(offered)   # the GUI's Mojo window offers Mojo Miracle under the same rule
        if not acts:
            sys.exit(report.exit_code)
        if not terminal:
            console.print("Mojo Miracle can act on " + ("1 of them" if len(acts) == 1 else f"{len(acts)} of them")
                          + ": run 'llmcf mojo --miracle' (in a terminal it also shows you the list to choose what is "
                            "deleted).")
            sys.exit(report.exit_code)
        if not click.confirm("Run Mojo Miracle now?", default=False):
            console.print("Mojo Miracle did not run; nothing was changed.")
            sys.exit(report.exit_code)
    # After Mojo Oracle: its question answered yes here, or an Oracle run at a terminal still open (round 27).
    circle = terminal and (mode == "oracle" or oracle_open(framework))
    console.print("\n[bold]Mojo Miracle: repairing what can be repaired[/bold]")
    asked: Dict[str, Any] = ({"decision": "person", "answered_by": "person", "confirm_channel": "framework-cli"}
                             if terminal else {})
    try:
        # The plans printed above bind the repairs: a problem that changed since then is not repaired (plan_changed).
        result = engine.miracle(actor="cli", at_terminal=terminal, before=report, offered=offered,
                                free_space=(lambda: _mojo_free_space(framework)) if terminal else None,
                                confirm=_mojo_confirm if terminal else None, **asked)
        _mojo_print_miracle(result)
        if circle:
            _mojo_print_circle(result)
    finally:
        if terminal:   # any Miracle run at a terminal closes the open Oracle run, whatever its outcome
            close_oracle(framework)
    sys.exit(result.exit_code)


def _mojo_board(ctx: FrameworkContext, name: str) -> str:
    """The device ID of the trusted board `--board` names (its label, device ID or address); exits with the trusted
    boards when it names none or several (Core/mojo/boards.find_board, as the GUI finds it)."""
    from orchestrator.Core.mojo.boards import find_board
    found = find_board(ctx.framework_manager, name)
    if found.device_id:
        return found.device_id
    console.print(f"[red]{escape(found.problem)}.[/red]" + (" Give one of these (label, device ID or address):"
                                                             if found.boards else " No board is trusted yet."))
    for d in found.boards:
        console.print(f"  {escape(d.label)}  {d.device_id}  {escape(d.address)}")
    sys.exit(2)


def _mojo_board_command(name: str, device_id: str) -> str:
    """The command that checks one board: its name in double quotes when it has spaces, its device ID when the name
    cannot be quoted plainly."""
    if all(ch.isalnum() or ch in "._:-[]" for ch in name):
        arg = name
    elif not any(ch in name for ch in '"`$%!\\'):
        arg = f'"{name}"'
    else:
        arg = device_id
    return f"llmcf mojo --oracle --board {arg}"


def _mojo_offer_boards(framework, report, terminal: bool) -> None:
    """Boards a recorded fact points to and that Mojo did not contact (W1): at a terminal "Check <board> now? [y/N]"
    for each (yes: one connection to its SSH port, no login, and the result); without a terminal the command that
    checks it. The person sees the board's label; the command names it as `--board` takes it best (board_name). The
    boards and the check are Core/mojo/boards' (the GUI's Mojo window offers the same boards)."""
    from orchestrator.Core.mojo.boards import boards_to_offer, check_board
    for device_id, label, name in boards_to_offer(framework, report):
        command = _mojo_board_command(name, device_id)
        if not terminal:
            console.print(f"Mojo did not contact the board {escape(label)}. To check it: {escape(command)}")
            continue
        if not click.confirm(f"Check {label} now? (one connection to its SSH port, no login)", default=False):
            console.print(f"Mojo did not contact {escape(label)}. Later: {escape(command)}")
            continue
        finding = check_board(framework, device_id)
        if finding is None:
            continue
        console.print(f"{MOJO_ICONS[finding.severity.value]} {escape(finding.subsystem)}: {escape(finding.message)}")
        if finding.severity.value != "ok" and finding.fix_hint:
            console.print(f"    → {escape(finding.fix_hint)}")


def _mojo_miracle_line(offer, terminal: bool) -> str:
    """The person's line about what Mojo Miracle can do for one finding (Core/mojo/views.miracle_line; the GUI's Mojo
    window shows the same kinds of line)."""
    from orchestrator.Core.mojo.views import miracle_line
    return miracle_line(offer, terminal)


def _mojo_print_oracle(report, offered, terminal: bool) -> None:
    """What Mojo Oracle found: every finding; for each problem where (the full path), why it matters, the hint and
    what Mojo Miracle can do; then one sentence that counts every problem by what can be done about it."""
    from orchestrator.Core.mojo.views import oracle_summary, person_findings, plan_steps
    console.print("[bold]Mojo Oracle: checking the installation (read-only, nothing is changed)[/bold]")
    for finding, offer in person_findings(report, offered):
        console.print(f"{MOJO_ICONS[finding.severity.value]} {escape(finding.subsystem)}: {escape(finding.message)}")
        if offer is None:  # no problem: an information's hint is shown as the doctor showed it
            if finding.severity.value == "info" and finding.fix_hint:
                console.print(f"    → {escape(finding.fix_hint)}")
            continue
        if finding.where:
            console.print(f"    Where: {escape(finding.where)}")
        if finding.why:
            console.print(f"    Why it matters: {escape(finding.why)}")
        if finding.fix_hint:
            console.print(f"    → {escape(finding.fix_hint)}")
        console.print(f"    {escape(_mojo_miracle_line(offer, terminal))}")
        for step in plan_steps(offer):
            where = f" ({step.full_path})" if step.full_path else ""
            console.print(f"      Plan: {escape(step.target_label)}{escape(where)}: {escape(step.before)} → "
                          f"{escape(step.after)}" + (", can be undone" if step.undoable else ""))
    console.print(escape(oracle_summary(offered, person=True)))


def _mojo_confirm(offer) -> bool:
    """The person's own yes to one repair of class person (its plan with what it costs, printed again), "No" the
    default; Mojo Miracle asks it only at a terminal."""
    from orchestrator.Core.mojo.views import plan_steps
    console.print(f"\n{escape(offer.plan.summary)}.")
    for step in plan_steps(offer):
        where = f" ({step.full_path})" if step.full_path else ""
        console.print(f"  {escape(step.target_label)}{escape(where)}: {escape(step.before)} → {escape(step.after)}")
    return click.confirm("Do it now?", default=False)


def _mojo_print_miracle(result) -> None:
    """What Mojo Miracle did: every problem, repaired or not, and why not; then the count (Core/mojo/views: the GUI's
    Mojo window shows the same)."""
    from orchestrator.Core.mojo.views import entry_next, entry_text, miracle_summary, outcome_kind
    words = {"repaired": "[green]✔ Repaired[/green]", "already_fixed": "[green]✔ Already gone[/green]",
             "still_present": "[yellow]! Still there[/yellow]", "declined": "[yellow]- Not deleted[/yellow]",
             "not_repaired": "[red]✘ Not repaired[/red]"}
    for entry in result.entries:
        finding = entry.finding
        console.print(f"{words[outcome_kind(entry)]}: {escape(finding.subsystem)} ({escape(finding.code)}): "
                      f"{escape(entry_text(entry))}")
        step, hint = entry_next(entry)
        if step == "again":
            console.print("    → Run 'llmcf mojo' again: it shows the new plan.")
        elif step == "hint":
            console.print(f"    → {escape(hint)}")
    for finding in result.new_problems:
        console.print(f"{MOJO_ICONS[finding.severity.value]} New after Mojo Miracle: {escape(finding.subsystem)} "
                      f"({escape(finding.code)}): {escape(finding.message)}")
        if finding.fix_hint:
            console.print(f"    → {escape(finding.fix_hint)}")
    console.print(miracle_summary(result))


def _mojo_print_circle(result) -> None:
    """Mojo closes the circle (DESIGN round 27): after Mojo Oracle at a terminal, the crystal ball and one line,
    "[Mojo] Miracle managed. The oracle is pleased." or "[Mojo] 404 - miracle not found" (Core/mojo/banner.circle_line;
    nothing for any other outcome). Printed as rich Text, never as markup ("[Mojo]", the brackets and the drawing's
    backslashes stay as they are), through the console, which shows colour only where the console can show it (no
    terminal: plain text). Where the console was told NO_COLOR, the drawing is plain text too: rich would drop only its
    colours and keep the bold."""
    from rich.text import Text

    from orchestrator.Core.mojo.banner import banner_lines, circle_line
    line = circle_line(result)
    if line is None:
        return
    plain = bool(getattr(console, "no_color", False))
    console.print()
    for runs in banner_lines(line, styled=True):
        text = Text()
        for part, style in runs:
            text.append(part, style=None if plain or not style else style)
        console.print(text, soft_wrap=True)   # a console narrower than the drawing wraps it itself


def _mojo_free_space(framework) -> Tuple[int, str]:
    """The person's list of the framework's build images (WP7's deletion path), from Mojo Miracle at a terminal: how
    many images were deleted, and why none was ("" when the person chose none)."""
    return _doctor_free_space(framework, heading="Free disk space: the framework's build images",
                              again="llmcf mojo --miracle")


def _mojo_dict(report, offered) -> dict:
    """Mojo Oracle for --json: the report (the doctor's keys) with what Mojo Miracle can do for each problem."""
    from orchestrator.Core.mojo.views import oracle_summary
    by_finding = {id(o.finding): o for o in offered}
    data = report.to_dict()
    for row, finding in zip(data["findings"], report.findings):
        if finding.board_check:   # a recorded fact points to this board; Mojo did not contact it (W1)
            row["check_board"] = {"board": finding.board_name, "device_id": finding.board_check,
                                  "command": _mojo_board_command(finding.board_name, finding.board_check)}
        offer = by_finding.get(id(finding))
        if offer is not None:
            row["miracle"] = {"can": offer.verdict, "summary": offer.summary,
                              "plan": [{"target": s.target_label, "path": s.full_path, "before": s.before,
                                        "after": s.after, "undoable": s.undoable}
                                       for s in (offer.plan.steps if offer.plan is not None else ())]}
    data["summary"] = oracle_summary(offered, person=True)
    return data


def _steps_of(entry) -> dict:
    """How far one repair came (Core/mojo/runner.MiracleEntry): the plan's steps done, its steps, and the steps an
    earlier run of the same plan had done (this run continued after them)."""
    return {"steps_done": entry.steps_done, "steps_total": entry.steps_total, "continued_after": entry.continued_after}


def _mojo_miracle_dict(result) -> dict:
    """Mojo Miracle for --json: what was repaired, and what was not and why. `fixed` and `still_present` mean what they
    mean for `doctor --fix --json`: the repairs Mojo Miracle made, and those it tried that are still there."""
    fixed, still_present, _ = _miracle_fixed(result)
    return {"exit_code": result.exit_code, "fixed": fixed, "still_present": still_present,
            "repaired": [{"code": e.finding.code, "summary": e.summary, **_steps_of(e)} for e in result.repaired],
            "already_gone": [{"code": e.finding.code, "reason": e.reason} for e in result.already_gone],
            "not_repaired": [{"code": e.finding.code, "outcome": e.outcome, "can": e.verdict, "reason": e.reason,
                              **_steps_of(e)} for e in result.not_repaired],
            "new_problems": [f.code for f in result.new_problems]}


# ============================================================================
# DELETING (the person's question with the full list; round 5 f)
# ============================================================================

def _parse_numbers(text: str, count: int) -> Optional[List[int]]:
    """'1,3' or '2-4' (1-based) as 0-based positions; None for anything else or a number outside 1..count."""
    picked: List[int] = []
    for part in (p.strip() for p in str(text or "").split(",")):
        if not part:
            continue
        first, dash, last = part.partition("-")
        if not first.strip().isdigit() or (dash and not last.strip().isdigit()):
            return None
        low, high = int(first), int(last) if dash else int(first)
        if low < 1 or high > count or low > high:
            return None
        picked.extend(range(low - 1, high))
    return sorted(set(picked))


def confirm_deletion(plan, *, title: str, multiple: bool = False, again: str = "",
                     verb: str = "Delete") -> Optional[Any]:
    """The person's question before any deletion at the command line (design 3.10, round 5 f): the full list (name,
    full path or Docker id, file name, size, what it is), then, with `multiple`, the numbers to delete (nothing is
    ticked by default), the mode when the plan offers the trash, and "Delete exactly N items (size)? [y/N]". Only at a
    terminal: without one nothing is asked and nothing deleted. Returns the accepted plan (orchestrator.Core.deletion)
    of exactly the chosen items, or None."""
    from orchestrator.Core.deletion import accept, choose, size_text
    table = Table(title=title)
    for column in ("#", "Item", "Full path or id", "File", "Size", "What it is"):
        table.add_column(column, overflow="fold")
    for number, item in enumerate(plan.items, 1):
        table.add_row(str(number), escape(item.speaking_name), escape(item.full_path or item.file_name),
                      escape(item.file_name), size_text(item.size_bytes), escape(item.what))
    console.print(table)
    if not _interactive():
        console.print("[yellow]Nothing was deleted: deleting needs your answer at a terminal"
                      + (f" ('{escape(again)}')" if again else "") + ".[/yellow]")
        return None
    chosen = plan
    if multiple:
        while True:
            answer = click.prompt("Numbers to delete (e.g. 1,3 or 2-4), empty for none", default="",
                                  show_default=False)
            picked = _parse_numbers(answer, len(plan.items))
            if picked is not None:
                break
            console.print(f"[yellow]Give numbers from 1 to {len(plan.items)}.[/yellow]")
        chosen = choose(plan, picked)
        if chosen is None:
            console.print("Nothing was deleted.")
            return None
    mode = chosen.mode_offered[0]
    if len(chosen.mode_offered) > 1:
        console.print("trash: moved to the trash, you can restore them, and their space stays used until you empty "
                      f"the trash; permanent: deleted for good, frees {size_text(chosen.total_bytes)} now.")
        mode = click.prompt("Move to the trash or delete for good?", type=click.Choice(list(chosen.mode_offered)),
                            default=chosen.mode_offered[0])
    what = "Move exactly {n} items ({size}) to the trash?" if mode == "trash" else \
        verb + " exactly {n} items ({size}) for good?"
    if not click.confirm(what.format(n=len(chosen.items), size=size_text(chosen.total_bytes)), default=False):
        console.print("Nothing was deleted.")
        return None
    return accept(chosen, "cli", mode)


def _cli_trash(ctx: FrameworkContext):
    from orchestrator.Core.trash import Trash
    return Trash.for_framework(ctx.framework_manager)


def _cli_audit(ctx: FrameworkContext):
    audit = getattr(getattr(ctx.framework_manager, "tool_registry", None), "audit", None)
    return audit if callable(getattr(audit, "record", None)) else None


def _person_trash(ctx: FrameworkContext, state_dir: Path):
    """(trash, audit log) for the person's deletion at a terminal, also when the framework is not booted (the runtime
    commands need neither the secrets store nor Docker): the trash index is signed with the audit key, as the
    framework's own trash."""
    from orchestrator.Core.trash import DEFAULT_RETENTION_DAYS, Trash
    fm = ctx.framework_manager if getattr(ctx, "_initialized", False) else None
    if fm is not None:
        return Trash.for_framework(fm), _cli_audit(ctx)
    audit = _device_audit(ctx, state_dir)
    try:
        from orchestrator.Core.vault_key import audit_key
        key = audit_key(None, state_dir)
    except Exception:  # noqa: BLE001 - without a keyring the trash index is unkeyed, like the permission file
        key = None
    config, _ = _settings(ctx)
    try:
        days = int(config.get("trash_retention_days", DEFAULT_RETENTION_DAYS) or DEFAULT_RETENTION_DAYS)
    except (TypeError, ValueError):
        days = DEFAULT_RETENTION_DAYS
    refuse = None if key else getattr(audit, "kept_with_key", None)
    return Trash(state_dir, key=key, refuse_unkeyed=refuse, audit=audit, retention_days=days), audit


def _print_kept(result, lang=None, kept_word: str = "") -> None:
    """What a deletion kept, for the person (Core/deletion.kept_lines, the same lines as the GUI's result boxes):
    each kept item with its reason, then every path that stayed, to delete by hand. `kept_word` keeps a command's
    own word for a kept item ("Not removed" of 'zoo uninstall'); the paths follow the same way."""
    from orchestrator.Core.deletion import kept_lines
    lines = kept_lines(result, lang)
    if kept_word:
        failed = list(getattr(result, "failed", []))
        lines = [f"{kept_word}: {name} ({reason})" for name, reason in failed] + lines[len(failed):]
    for line in lines:
        console.print(f"[yellow]{escape(line)}[/yellow]")


def _print_deletion_result(result, accepted) -> None:
    """What a deletion did (deletion.DeletionResult): every item moved or deleted, every item kept and why."""
    from orchestrator.Core.deletion import size_text
    for name in result.done:
        console.print(f"[green]{'Moved to the trash' if accepted.mode == 'trash' else 'Deleted'}: "
                      f"{escape(name)}[/green]")
    _print_kept(result)
    if accepted.mode == "trash" and result.done:
        console.print("They can be restored with 'llm-cli trash restore ID' ('llm-cli trash' lists them); their space "
                      "stays used until you empty the trash.")
    elif result.done:
        console.print(f"{size_text(result.freed_bytes)} freed.")


# ============================================================================
# JOB RECORDS (kept until the person deletes them: DESIGN round 145)
# ============================================================================

@cli.group()
def jobs():
    """The records of ended jobs (a crawl, a deploy, a download, a runtime build...): what get_job_status answers for
    them. They are kept until you delete them; a running job's record is never offered"""


def _job_service(ctx: FrameworkContext):
    """The job service of this user (Core/job_service.py): its folder holds every process's job records."""
    ctx.require_framework()
    service = getattr(ctx.framework_manager, "job_service", None)
    if service is None or getattr(service, "folder", None) is None:
        console.print("[red]The job records of this user are not available here.[/red]")
        sys.exit(1)
    return service


@jobs.command('list')
@pass_context
def jobs_list(ctx: FrameworkContext):
    """Every ended job's record with its kind, how it ended, when, and its size, the total first"""
    from orchestrator.Core.deletion import size_text
    from orchestrator.store_service.runs_client import RunsNotReached
    try:
        records = _job_service(ctx).records()
    except RunsNotReached as e:
        console.print(f"[red]The job records cannot be read now: {escape(str(e))}.[/red]")
        sys.exit(1)
    if not records:
        console.print("No record of an ended job is kept.")
        return
    table = Table(title=f"Job records ({len(records)}, {size_text(sum(r.size_bytes for r in records))})")
    for column in ("Job", "Kind", "Ended", "When (UTC)", "Size"):
        table.add_column(column, overflow="fold")
    for r in records:
        table.add_row(r.job_id, escape(r.kind), r.state, escape(r.ended[:16].replace("T", " ")),
                      size_text(r.size_bytes))
    console.print(table)
    console.print("Delete them with 'llm-cli jobs delete JOB_ID...', '--older-than DAYS' or '--all-ended'.")


@jobs.command('delete')
@click.argument('job_ids', nargs=-1)
@click.option('--older-than', 'older_than', type=click.FloatRange(min=0), default=None,
              help="Offer the records of jobs that ended more than this many days ago")
@click.option('--all-ended', is_flag=True, help="Offer the records of all ended jobs")
@pass_context
def jobs_delete(ctx: FrameworkContext, job_ids: Tuple[str, ...], older_than: Optional[float], all_ended: bool):
    """Delete job records you pick (by id, older than N days, or all ended ones), after you confirm them in a
    terminal: the full list with their size first, into the trash or for good"""
    from orchestrator.Core import job_records
    from orchestrator.Core.deletion import PlanChanged, size_text
    from orchestrator.Core.job_service import JobError
    from orchestrator.store_service.runs_client import RunsNotReached
    if not job_ids and older_than is None and not all_ended:
        raise click.UsageError("Name the records: JOB_ID..., --older-than DAYS or --all-ended.")
    if all_ended and (job_ids or older_than is not None):
        raise click.UsageError("--all-ended offers every ended job's record; leave out the ids and --older-than.")
    service = _job_service(ctx)
    try:
        plan = job_records.deletion_plan(service, job_ids, older_than)
    except (JobError, RunsNotReached) as e:
        console.print(f"[yellow]{escape(str(e))}[/yellow]")
        sys.exit(1)
    if plan is None:
        console.print("No record of an ended job matches." if older_than is not None
                      else "No record of an ended job is kept.")
        return
    accepted = confirm_deletion(plan, title=f"Job records ({len(plan.items)}, {size_text(plan.total_bytes)})",
                                multiple=True, again="llm-cli jobs delete")
    if accepted is None:
        return
    trash, audit = _person_trash(ctx, Path(service.folder).parent)   # the user's state folder holds jobs/
    try:
        result = job_records.delete(service, accepted, trash=trash, audit=audit)
    except (PlanChanged, PermissionError, RuntimeError) as e:
        console.print(f"[yellow]{escape(str(e))}[/yellow]")
        return
    _print_deletion_result(result, accepted)


# ============================================================================
# KNOWLEDGE BASE (what the person sees of it on the command line)
# ============================================================================

@cli.group()
def knowledge():
    """The knowledge base on this computer: its sources and their licences, snapshots, the framework's documents"""
    pass


@knowledge.group('snapshots', invoke_without_command=True)
@click.pass_context
def knowledge_snapshots(click_ctx):
    """The knowledge base's snapshots (same as 'snapshots list')"""
    if click_ctx.invoked_subcommand is None:
        click_ctx.invoke(knowledge_snapshots_list)


def _service_kb(ctx: FrameworkContext) -> Any:
    """The knowledge base in llmcf-store once the person's data moved there (store_service/switch_over.py), else None:
    the snapshots and the store of the person's own folder are used."""
    from orchestrator.store_service.switch_over import service_knowledge
    return service_knowledge(ctx.framework_manager)


SERVICE_OLD_COPY = ("Your knowledge base is kept in the store service llmcf-store. The old copy in your own folder stays "
                    "as it is until you delete it ('llm-cli knowledge storage delete-old', or Tools > Knowledge "
                    "Snapshots... > Delete the old copy...); converting the old storage and deleting a store not in "
                    "use are not offered after the move.")


@knowledge_snapshots.command('list')
@pass_context
def knowledge_snapshots_list(ctx: FrameworkContext):
    """Every snapshot with its full path, file name, size and what it is; nothing is deleted"""
    from orchestrator.Core.deletion import size_text
    from orchestrator.Core.knowledge_snapshots import (KEEPING_NOTE, list_snapshots, newest_knowledge_size,
                                                       snapshot_folder)
    from orchestrator.rag.errors import KnowledgeBaseError
    ctx.require_framework()
    folder = snapshot_folder(ctx.manager.config.user_state_dir)
    service = _service_kb(ctx)
    if service is not None:   # the snapshots in llmcf-store, listed by the service
        try:
            snapshots = service.snapshot_files()
        except KnowledgeBaseError as e:
            console.print(f"[red]{escape(str(e))}[/red]")
            sys.exit(1)
        folder = Path(snapshots[0].path).parent if snapshots else Path("llmcf-store")
    else:
        snapshots = list_snapshots(folder)
    if not snapshots:
        console.print(f"No knowledge snapshots in {escape(str(folder))}.")
        if service is not None:
            _print_old_snapshots(ctx)
        return
    total = sum(s.size_bytes for s in snapshots)
    table = Table(title=f"Knowledge snapshots ({len(snapshots)}, {size_text(total)}), oldest first")
    for column in ("Snapshot", "Taken", "Size", "What it is", "Full path"):
        table.add_column(column, overflow="fold")
    for s in snapshots:
        table.add_row(escape(s.name), s.taken, size_text(s.size_bytes), escape(s.what), escape(str(s.path)))
    console.print(table)
    _print_snapshot_disk(ctx, total, service, newest_knowledge_size(snapshots))
    console.print(escape(KEEPING_NOTE))
    if service is not None:
        _print_old_snapshots(ctx)


def _print_old_snapshots(ctx: FrameworkContext) -> None:
    """The snapshots still in the person's own folder after the move into llmcf-store (DESIGN round 156): kept at
    the move, they can move one by one or be deleted at any time."""
    from orchestrator.Core.deletion import size_text
    from orchestrator.store_service import move_flow
    old = move_flow.old_snapshots(ctx.framework_manager)
    if not old:
        return
    table = Table(title=f"Still in your own folder ({len(old)}, {size_text(sum(s.size_bytes for s in old))}), "
                        "kept at the move")
    for column in ("Snapshot", "Taken", "Size", "Full path"):
        table.add_column(column, overflow="fold")
    for s in old:
        table.add_row(escape(s.name), s.taken, size_text(s.size_bytes), escape(str(s.path)))
    console.print(table)
    console.print("Move one into llmcf-store with 'llm-cli knowledge snapshots move-old NAME --way recompute' (or "
                  "--way as-is), or delete them with 'llm-cli knowledge snapshots delete-old'.")


def _print_snapshot_disk(ctx: FrameworkContext, total: int, service: Any = None, newest: int = 0) -> None:
    """What the snapshots use against the free space of their disk, and whether the next one fits (eighth round,
    answer 2: a snapshot that does not fit stops the change that needs it; nothing is deleted by itself). In
    llmcf-store the service's own disk, as it measures it."""
    from orchestrator.Core.knowledge_snapshots import SnapshotDisk, snapshot_disk
    if service is not None:
        from orchestrator.rag.errors import KnowledgeBaseError
        try:
            room: Any = service.snapshot_room(newest or None)
        except KnowledgeBaseError:
            return
        disk: Any = SnapshotDisk(total=total, room=room)
    else:
        disk = snapshot_disk(ctx.manager.config.user_state_dir, total)  # the GUI's line says the same
    if disk is None:
        return
    console.print(escape(disk.line()))
    warning = disk.warning()
    if warning:
        console.print(f"[yellow]{escape(warning)}[/yellow]")


def _delete_snapshots_cli(ctx: FrameworkContext, names: Optional[Tuple[str, ...]], own: bool = False) -> None:
    """Lists the snapshots (`names`, or every one for the multiple choice) and deletes exactly what the person
    confirms at a terminal: into the trash by default, or for good. `own`: the snapshots still in the person's own
    folder after the move into llmcf-store."""
    from orchestrator.Core.deletion import PlanChanged, size_text
    from orchestrator.Core.knowledge_snapshots import delete_snapshots, snapshot_folder, snapshot_plan
    ctx.require_framework()
    folder = snapshot_folder(ctx.manager.config.user_state_dir)
    service = None if own else _service_kb(ctx)
    try:
        plan = (service.snapshot_plan(list(names or ()) or None) if service is not None else
                snapshot_plan(folder, names or None))
    except ValueError as e:
        console.print(f"[red]{escape(str(e))}[/red] 'llm-cli knowledge snapshots' lists them.")
        sys.exit(2)
    if plan is None:
        console.print(f"No knowledge snapshots in {escape(str(folder))}.")
        return
    again = "llm-cli knowledge snapshots " + ("delete-old" if own else "delete") + (" " + " ".join(names) if names else
                                                                                  "" if own else "prune")
    accepted = confirm_deletion(plan, title=f"Knowledge snapshots ({len(plan.items)}, {size_text(plan.total_bytes)}), "
                                            "oldest first", multiple=not names, again=again)
    if accepted is None:
        return
    try:
        if service is not None:   # into the service's own trash of the person, recorded there first
            result = service.delete_snapshots(accepted, audit=_cli_audit(ctx))
        else:
            result = delete_snapshots(folder, accepted, trash=_cli_trash(ctx), audit=_cli_audit(ctx))
    except (PlanChanged, PermissionError, RuntimeError) as e:
        console.print(f"[yellow]{escape(str(e))}[/yellow]")
        return
    for name in result.done:
        console.print(f"[green]{'Moved to the trash' if accepted.mode == 'trash' else 'Deleted'}: "
                      f"{escape(name)}[/green]")
    _print_kept(result)
    if accepted.mode == "trash" and result.done:
        console.print("They can be restored with 'llm-cli trash restore ID' ('llm-cli trash' lists them); their space "
                      "stays used until you empty the trash.")


@knowledge_snapshots.command('delete')
@click.argument('names', nargs=-1, required=True)
@pass_context
def knowledge_snapshots_delete(ctx: FrameworkContext, names: Tuple[str, ...]):
    """Delete exactly the snapshots NAMES, after you confirm the list in a terminal (trash first)"""
    _delete_snapshots_cli(ctx, names)


@knowledge_snapshots.command('prune')
@pass_context
def knowledge_snapshots_prune(ctx: FrameworkContext):
    """List every snapshot and delete the ones you pick, after you confirm them in a terminal (nothing preselected)"""
    _delete_snapshots_cli(ctx, None)


@knowledge_snapshots.command('delete-old')
@click.argument('names', nargs=-1)
@pass_context
def knowledge_snapshots_delete_old(ctx: FrameworkContext, names: Tuple[str, ...]):
    """Delete snapshots still in your own folder after the move into llmcf-store (NAMES, or pick from the list),
    after you confirm them in a terminal (trash first)"""
    _delete_snapshots_cli(ctx, names or None, own=True)


@knowledge_snapshots.command('move-old')
@click.argument('names', nargs=-1, required=True)
@click.option('--way', type=click.Choice(['recompute', 'as-is']), default='recompute', show_default=True,
              help="recompute: the service computes the vectors again with its model; as-is: taken over as it is")
@pass_context
def knowledge_snapshots_move_old(ctx: FrameworkContext, names: Tuple[str, ...], way: str):
    """Move snapshots still in your own folder into llmcf-store, one by one (after the move of the knowledge base);
    they stay in your folder until you delete them"""
    ctx.require_framework()
    if not _interactive():
        console.print("[yellow]Nothing was moved: moving an old snapshot is your choice at a terminal ('llm-cli "
                      "knowledge snapshots move-old NAME').[/yellow]")
        sys.exit(1)
    failed = 0
    for name in names:
        if not _move_old_snapshot_cli(ctx, name, way.replace("-", "_")):
            failed += 1
    if failed:
        sys.exit(1)


def _move_old_snapshot_cli(ctx: FrameworkContext, name: str, way: str) -> bool:
    """One old snapshot into llmcf-store as the person chose (actor cli); False when it did not move (it says why)."""
    from orchestrator.rag.errors import KnowledgeBaseError
    from orchestrator.store_service import move_flow
    try:
        with console.status(f"Moving the snapshot {name}...") as status:
            moved = move_flow.move_old_snapshot(
                ctx.framework_manager, name, way, "cli",
                lambda phase, done, total: status.update(escape(move_flow.phase_text(phase, done, total))))
    except (KnowledgeBaseError, ValueError, PermissionError, move_flow.NoMove) as e:
        console.print(f"[red]Not moved: {escape(name)}: {escape(str(e))}[/red]")
        return False
    console.print(f"[green]Moved into llmcf-store: {escape(name)} as {escape(str(moved.get('moved_as') or name))} "
                  f"({int(moved.get('points') or 0)} stored text(s)). It stays in your own folder until you delete it "
                  "('llm-cli knowledge snapshots delete-old').[/green]")
    return True


@knowledge_snapshots.command('export')
@click.argument('names', nargs=-1, required=True)
@click.option('--to', 'destination', required=True, type=click.Path(path_type=Path),
              help='An existing folder: on this computer, a USB stick or a network share')
@pass_context
def knowledge_snapshots_export(ctx: FrameworkContext, names: Tuple[str, ...], destination: Path):
    """Copy the snapshots NAMES to a folder you choose; each copy is checked by sha256. Nothing is deleted."""
    from orchestrator.Core.deletion import size_text
    from orchestrator.Core.knowledge_snapshots import export_snapshots, snapshot_folder
    ctx.require_framework()
    folder = snapshot_folder(ctx.manager.config.user_state_dir)
    service = _service_kb(ctx)
    try:
        results = (service.export_snapshots(list(names), destination) if service is not None else
                   export_snapshots(folder, names, destination))
    except ValueError as e:
        console.print(f"[red]{escape(str(e))}[/red]")
        sys.exit(2)
    for r in results:
        if r.ok:
            note = f" ({r.problem})" if r.problem else ""
            console.print(f"[green]Copied and checked: {escape(r.name)} -> {escape(r.copy)} "
                          f"({size_text(r.size_bytes)}, sha256 {r.sha256[:16]}...){escape(note)}[/green]")
            if r.private:
                console.print(f"[yellow]{escape(r.private_note)}[/yellow]")
        else:
            console.print(f"[yellow]Not exported: {escape(r.name)}: {escape(r.problem)}[/yellow]")
    done = sum(1 for r in results if r.ok)
    console.print(f"{done} of {len(results)} snapshots exported. The snapshots themselves were not changed; delete "
                  "them with 'llm-cli knowledge snapshots delete NAME' if you want the space back.")
    if done < len(results):
        sys.exit(1)


@knowledge.group('storage', invoke_without_command=True)
@click.pass_context
def knowledge_storage(click_ctx):
    """Where the local knowledge base is stored (Qdrant Edge or the Markdown vault), and the old storage of earlier
    versions"""
    if click_ctx.invoked_subcommand is None:
        click_ctx.invoke(knowledge_storage_show)


def _print_storage_summary(info: Dict[str, Any], state_dir: Path, used: Optional[str] = None,
                           server: bool = False) -> None:
    """The storage the knowledge base really uses (`used`: qdrant-edge, old-local or server, as an open knowledge base
    named it; else a Qdrant server when `server` (setting qdrant_url), else as the records say, nothing opened), the
    conversion and the old folder (migration.storage_status: Tools > Knowledge Snapshots... shows the same status)."""
    from orchestrator.rag import migration
    for style, line in migration.storage_lines(migration.storage_status(state_dir, info, used, server=server)):
        console.print(f"[{style}]{escape(line)}[/{style}]" if style else escape(line))


@knowledge_storage.command('show')
@pass_context
def knowledge_storage_show(ctx: FrameworkContext):
    """The storage, the conversion of the old storage (when, how many excerpts, what was checked, or why it failed) and
    the old folder; reads the records only, nothing is opened or changed"""
    from orchestrator.rag import migration
    ctx.require_framework()
    state_dir = Path(ctx.manager.config.user_state_dir)
    from orchestrator.Core.store_switch import STORE_VAULT, current_store, store_name
    if _service_kb(ctx) is not None:
        from orchestrator.store_service.switch_over import where
        when = str(where(ctx.manager.config).marker.get("moved_at") or "?")[:16].replace("T", " ")
        console.print(escape(f"The knowledge base and Ditto's archive are kept in the store service llmcf-store, in "
                             f"{store_name(current_store(ctx.manager.config))}; your data moved there on {when}."))
        console.print(escape(SERVICE_OLD_COPY))
        return
    if current_store(ctx.manager.config) != STORE_VAULT:   # the storage line names Qdrant Edge's states
        _print_storage_summary(migration.summary(state_dir), state_dir,
                               server=migration.server_configured(ctx.manager.config))
    _print_store_lines(state_dir, ctx.manager.config)


def _print_store_lines(state_dir: Path, config: Any) -> None:
    """The store in use (Qdrant Edge or the Markdown vault) and the last change of store (store_switch.summary_of;
    Tools > Knowledge Snapshots... shows the same)."""
    from orchestrator.Core import store_switch
    for line in store_switch.summary_lines(store_switch.summary_of(state_dir, config)):
        console.print(escape(line))


@knowledge_storage.command('switch')
@click.argument('store', type=click.Choice(['qdrant-edge', 'vault']))
@pass_context
def knowledge_storage_switch(ctx: FrameworkContext, store: str):
    """Change the store of the knowledge base and Ditto's archive (Qdrant Edge or the Markdown vault) once you confirm
    it in a terminal; everything is taken over and checked, and the store left behind is kept until you delete it"""
    ctx.require_framework()
    if not _run_store_switch(ctx, store):
        sys.exit(1)


def _run_store_switch(ctx: FrameworkContext, store: str) -> bool:
    """The change of store with its plan and the person's yes (switch, and choose where something is kept already).
    False when it was refused or failed (it says why); True otherwise: the store changed, or the person said no or
    nobody could be asked (it says that nothing changed)."""
    from orchestrator.Core import store_switch
    ensure = getattr(ctx.framework_manager, "ensure_rag_manager", None)
    rag = ensure() if callable(ensure) else None
    if rag is None:
        console.print("[red]The knowledge base is off (setting enable_rag_knowledge). Switch it on in the GUI's AI "
                      "settings first.[/red]")
        return False
    from orchestrator.store_service.switch_over import in_service
    service = in_service(rag)   # in llmcf-store the service looks, takes over and checks
    with console.status("Looking at both stores..."):
        plan = rag.store_plan(store) if service else store_switch.plan(rag, store)
    if plan.refusal:
        console.print(f"[red]{escape(plan.refusal)} Nothing was changed.[/red]")
        return False
    for line in plan.lines():
        console.print(escape(line))
    if not _interactive():
        console.print("[yellow]Nothing was changed: the change of store needs your answer at a terminal ('llm-cli "
                      "knowledge storage switch STORE').[/yellow]")
        return True
    if not click.confirm(f"Change the store to {store_switch.store_name(store)}?", default=False):
        console.print("Nothing was changed.")
        return True
    try:
        with console.status(f"Taking everything over into {store_switch.store_name(store)} and checking it..."):
            record = rag.store_switch(store, actor="cli") if service else store_switch.switch(rag, store)
    except store_switch.SwitchFailed as e:
        console.print(f"[red]{escape(str(e))}[/red]")
        return False
    console.print(f"[green]The knowledge base and Ditto's archive are kept in {escape(store_switch.store_name(store))} "
                  f"now: {sum(record['points'].values())} point(s) taken over and checked.[/green]")
    _print_store_lines(Path(ctx.manager.config.user_state_dir), ctx.manager.config)
    return True


STORE_CHOICE_LINES = (
    "Where should the knowledge base and Ditto's archive be kept?",
    "  qdrant-edge  Qdrant Edge (the default): searches by meaning and by words; uses an embedding model on this "
    "computer.",
    "  vault        A Markdown vault: files you can read in Obsidian or any editor; searches by words only, no model.",
    "You read either, never write it by hand: something wrong is corrected through Ditto. You can change the store "
    "later (Tools > Knowledge Snapshots..., or 'llm-cli knowledge storage switch').",
)


@knowledge_storage.command('choose')
@click.argument('store', required=False, type=click.Choice(['qdrant-edge', 'vault']))
@pass_context
def knowledge_storage_choose(ctx: FrameworkContext, store: Optional[str]):
    """The first choice of store, asked once (the installers run it): Qdrant Edge, the default, or the Markdown vault.
    Without STORE it asks at a terminal; once you have chosen (or changed the store yourself) it only says which one
    is in use. Where something is kept already, a different store is a change with everything taken over and checked"""
    from orchestrator.Core import store_switch
    ctx.require_framework()
    config = ctx.manager.config
    state_dir = Path(config.user_state_dir)
    current = store_switch.current_store(config)
    if store_switch.chosen(state_dir):
        console.print(f"The knowledge base and Ditto's archive are kept in {store_switch.store_name(current)} (chosen "
                      "before). To change it: llm-cli knowledge storage switch STORE")
        return
    if store is None:
        if not _interactive():
            console.print(f"Nothing was chosen (no terminal to ask): the knowledge base stays in "
                          f"{store_switch.store_name(current)}, and the installer asks again next time.")
            return
        for line in STORE_CHOICE_LINES:
            console.print(escape(line))
        store = click.prompt("Store", type=click.Choice(['qdrant-edge', 'vault']), default=current)
    if store == current:
        store_switch.record_choice(state_dir, current, "kept")
        console.print(f"[green]The knowledge base and Ditto's archive are kept in {store_switch.store_name(current)}."
                      "[/green]")
        return
    if not store_switch.has_data(state_dir):
        try:
            store_switch.set_without_data(config, state_dir, store)
        except store_switch.SwitchFailed as e:
            console.print(f"[red]{escape(str(e))} Nothing was changed.[/red]")
            sys.exit(1)
        console.print(f"[green]The knowledge base and Ditto's archive will be kept in {store_switch.store_name(store)}."
                      "[/green]")
        return
    if not _run_store_switch(ctx, store):
        sys.exit(1)
    if store_switch.current_store(config) == store:
        store_switch.record_choice(state_dir, store, "switched")


@knowledge_storage.command('delete-unused')
@pass_context
def knowledge_storage_delete_unused(ctx: FrameworkContext):
    """Delete the store left behind by a change of store, once you confirm it in a terminal (trash first)"""
    from orchestrator.Core.deletion import PlanChanged
    from orchestrator.Core import store_switch
    ctx.require_framework()
    if _service_kb(ctx) is not None:
        console.print(escape(SERVICE_OLD_COPY))
        return
    ensure = getattr(ctx.framework_manager, "ensure_rag_manager", None)
    rag = ensure() if callable(ensure) else None
    plan = store_switch.unused_store_plan(rag) if rag is not None else None
    if rag is None or plan is None:
        console.print("There is no store not in use to delete (no change of store left one behind, or it is deleted "
                      "already).")
        return
    accepted = confirm_deletion(plan, title="The knowledge base store not in use",
                                again="llm-cli knowledge storage delete-unused")
    if accepted is None:
        return
    rag.close()  # this process's own hold on the knowledge base is released first
    try:
        result = store_switch.delete_unused_store(rag, accepted, trash=_cli_trash(ctx), audit=_cli_audit(ctx))
    except (PlanChanged, PermissionError, RuntimeError) as e:
        console.print(f"[yellow]{escape(str(e))}[/yellow]")
        return
    if not result.done:
        console.print(f"[yellow]Kept: the knowledge base store not in use ({escape(result.problem)})[/yellow]")
        from orchestrator.utils.localization import ui_text
        for path in result.remaining:   # what stayed, to delete by hand
            line = ui_text("deletion.remaining", name="the knowledge base store not in use", path=path)
            console.print(f"[yellow]{escape(line)}[/yellow]")
        return
    if accepted.mode == "trash":
        console.print("[green]Moved to the trash: the knowledge base store not in use[/green] (restore it with "
                      "'llm-cli trash restore ID'; its space stays used until you empty the trash).")
    else:
        console.print("[green]Deleted: the knowledge base store not in use[/green]")


@knowledge_storage.command('convert')
@pass_context
def knowledge_storage_convert(ctx: FrameworkContext):
    """Convert the old storage to Qdrant Edge now (also after a failed attempt); vectors and texts are copied and
    checked, nothing is embedded again, and the old folder is kept"""
    from orchestrator.rag import migration
    ctx.require_framework()
    if _service_kb(ctx) is not None:
        console.print(escape(SERVICE_OLD_COPY))
        return
    state_dir = Path(ctx.manager.config.user_state_dir)
    server = migration.server_configured(ctx.manager.config)
    refusal = migration.convert_refusal(state_dir, server)   # the GUI's [Convert now] is offered on the same condition
    from orchestrator.Core.store_switch import STORE_VAULT, current_store
    if refusal != "nothing" and current_store(ctx.manager.config) == STORE_VAULT:
        console.print("[red]The knowledge base is kept in the Markdown vault; the old storage is converted to Qdrant "
                      "Edge only. Change the store first ('llm-cli knowledge storage switch qdrant-edge').[/red]")
        sys.exit(1)
    if refusal == "nothing":
        console.print("There is no old storage to convert.")
        _print_storage_summary(migration.summary(state_dir), state_dir, server=server)
        return
    if refusal == "server":   # the knowledge base would open the server: nothing would be converted
        console.print(f"[red]{escape(migration.SERVER_IN_USE)}; nothing was converted.[/red]")
        sys.exit(1)
    if refusal == "engine_missing":
        console.print(f"[red]{escape(migration.ENGINE_MISSING)}; nothing can be converted.[/red]")
        sys.exit(1)
    ensure = getattr(ctx.framework_manager, "ensure_rag_manager", None)
    rag = ensure() if callable(ensure) else None
    if rag is None:
        console.print("[red]The knowledge base is off (setting enable_rag_knowledge). Switch it on in the GUI's AI "
                      "settings first.[/red]")
        sys.exit(1)
    with console.status("Converting the knowledge base to Qdrant Edge (copy and check)..."):
        result = rag.convert_storage()
    _print_storage_summary(result, state_dir, used=result.get("used") or None)
    if result.get("error"):
        console.print(f"[red]{escape(str(result['error']))}[/red]")
    if result.get("used") != "qdrant-edge":
        sys.exit(1)


@knowledge_storage.command('delete-old')
@pass_context
def knowledge_storage_delete_old(ctx: FrameworkContext):
    """Delete the old storage folder after its conversion, once you confirm it in a terminal (trash first)"""
    from orchestrator.Core.deletion import PlanChanged
    from orchestrator.rag import migration
    ctx.require_framework()
    if _service_kb(ctx) is not None:
        _delete_old_copy_cli(ctx)
        return
    state_dir = Path(ctx.manager.config.user_state_dir)
    plan = migration.old_store_plan(state_dir)
    if plan is None:
        console.print("There is no old storage folder to delete (it is deleted already, or the knowledge base was not "
                      "converted to Qdrant Edge yet, so the old folder is still the knowledge base).")
        return
    accepted = confirm_deletion(plan, title="The old knowledge base storage", again="llm-cli knowledge storage "
                                                                                    "delete-old")
    if accepted is None:
        return
    close = getattr(getattr(ctx.framework_manager, "rag_manager", None), "close", None)
    if callable(close):
        close()  # this process's own hold on the knowledge base (its lock) is released first
    try:
        result = migration.delete_old_store(state_dir, accepted, trash=_cli_trash(ctx), audit=_cli_audit(ctx))
    except (PlanChanged, PermissionError, RuntimeError) as e:
        console.print(f"[yellow]{escape(str(e))}[/yellow]")
        return
    if not result.done:
        console.print(f"[yellow]Kept: the old knowledge base storage ({escape(result.problem)})[/yellow]")
        from orchestrator.utils.localization import ui_text
        for path in result.remaining:   # what stayed, to delete by hand (the person's own text only)
            line = ui_text("deletion.remaining", name="the old knowledge base storage", path=path)
            console.print(f"[yellow]{escape(line)}[/yellow]")
        return
    if accepted.mode == "trash":
        console.print("[green]Moved to the trash: the old knowledge base storage[/green] (restore it with 'llm-cli "
                      "trash restore ID'; its space stays used until you empty the trash).")
    else:
        console.print("[green]Deleted: the old knowledge base storage[/green]")


def _delete_old_copy_cli(ctx: FrameworkContext, what: str = "knowledge") -> bool:
    """The old copy in the person's own folder after the move into llmcf-store (DESIGN rounds 156, 160 and 162), of the
    "knowledge" base, of the "vault" or of the "records": its deletion plan, and exactly what the person confirms at a
    terminal is deleted (trash first). False when nothing could be deleted because of a problem (it says why)."""
    from orchestrator.Core.deletion import PlanChanged
    from orchestrator.store_service import move_flow, records_move_flow, vault_move_flow
    flow: Any
    flow, moves, old, again = {
        "knowledge": (move_flow, "", "old copy of your knowledge base", "llm-cli knowledge storage delete-old"),
        "vault": (vault_move_flow, "vault", "old vault", "llm-cli secrets delete-old"),
        "records": (records_move_flow, "records", "old copy of your records", "llm-cli logs delete-old")}[what]
    plan = flow.old_copy_plan(ctx.framework_manager)
    if plan is None:
        if moves and not flow.moved(ctx.framework_manager):
            console.print(f"Your {moves} did not move into llmcf-store; there is no old one to delete.")
        else:
            console.print(f"There is no {old} in your own folder (it is deleted already).")
        return True
    accepted = confirm_deletion(plan, title=("Your old vault" if what == "vault" else f"The {old}")
                                + ", before the move into llmcf-store", again=again)
    if accepted is None:
        return True
    try:
        result = flow.delete_old_copy(ctx.framework_manager, accepted, trash=_cli_trash(ctx), audit=_cli_audit(ctx))
    except (PlanChanged, PermissionError, RuntimeError) as e:
        console.print(f"[yellow]{escape(str(e))}[/yellow]")
        return False
    verb = "Moved to the trash" if accepted.mode == "trash" else "Deleted"
    for name in result.deleted:
        console.print(f"[green]{verb}: {escape(name)}[/green]")
    from orchestrator.utils.localization import ui_text
    for name, problem in result.problems.items():
        console.print(f"[yellow]Kept: {escape(name)} ({escape(problem)})[/yellow]")
    for path in result.remaining:   # what stayed, to delete by hand (the person's own text only)
        console.print(f"[yellow]{escape(ui_text('deletion.remaining', name=flow.OLD_COPY_NAME, path=path))}"
                      "[/yellow]")
    if accepted.mode == "trash" and result.deleted:
        console.print("Restore it with 'llm-cli trash restore ID' ('llm-cli trash' lists it); its space stays used "
                      "until you empty the trash.")
    return result.done


@knowledge.command('move')
@pass_context
def knowledge_move(ctx: FrameworkContext):
    """Move your knowledge base, Ditto's archive and their records into the store service llmcf-store, once you
    confirm it in a terminal; your old copy stays until you delete it"""
    ctx.require_framework()
    if not _run_move_cli(ctx):
        sys.exit(1)


def _run_move_cli(ctx: FrameworkContext) -> bool:
    """The move into llmcf-store with the person's answers at a terminal (DESIGN round 156): the yes to the move and
    to the service's embedding model, progress, the choice per old snapshot, and the deletion plan of the old copy
    (the default is no). False when it did not happen because of a problem (it says why)."""
    from orchestrator.Core.deletion import size_text
    from orchestrator.rag.errors import EmbeddingModelNotCached, KnowledgeBaseError
    from orchestrator.store_service import move_flow
    fm = ctx.framework_manager
    reason = move_flow.why_not(fm)
    if reason:
        console.print(escape(reason))
        return move_flow.moved(fm)
    offer = move_flow.offer(fm)
    if offer is None:
        console.print(escape(move_flow.why_not(fm) or "The move is not offered here now."))
        return False
    console.print(f"Your knowledge base and Ditto's archive ({escape(offer.store)}, {size_text(offer.own_bytes)} in "
                  "your own folder) move into the store service llmcf-store: everything is handed over, counted and "
                  "checked there, and the service takes its first snapshot. Your old copy stays as it is until you "
                  "delete it.")
    if offer.old_snapshots:
        console.print(f"{len(offer.old_snapshots)} snapshot(s) in your own folder: you choose for each after the move "
                      "whether it moves too.")
    if not _interactive():
        console.print("[yellow]Nothing was moved: the move needs your answer at a terminal ('llm-cli knowledge "
                      "move').[/yellow]")
        return True
    if not click.confirm("Move your knowledge base into llmcf-store now?", default=False):
        move_flow.decline_at_start()   # not begun at start again (DESIGN round 156, part 2d-3c)
        console.print("Nothing was moved. 'llm-cli knowledge move' offers it again.")
        return True
    if offer.download_needed:
        if not click.confirm(f"The service needs its embedding model first (about {offer.download_gb:.1f} GB to "
                             "download). Download it now?", default=False):
            move_flow.decline_at_start()
            console.print("Nothing was moved: the move needs the service's embedding model. 'llm-cli knowledge "
                          "move' offers it again.")
            return True
        try:
            with console.status("The service downloads its embedding model..."):
                ready = move_flow.prepare_model(fm)
        except KnowledgeBaseError as e:
            console.print(f"[red]{escape(str(e))}[/red]")
            return False
        if not ready:
            console.print("[red]The service's embedding model is not ready; nothing was moved.[/red]")
            return False
    try:
        with console.status("Moving your knowledge base...") as status:
            marker = move_flow.run_move(
                fm, lambda phase, done, total: status.update(escape(move_flow.phase_text(phase, done, total))))
    except EmbeddingModelNotCached as e:
        console.print(f"[red]{escape(str(e))} Nothing was moved; 'llm-cli knowledge move' asks again.[/red]")
        return False
    except (KnowledgeBaseError, move_flow.NoMove) as e:
        console.print(f"[red]Nothing was moved: {escape(str(e))}[/red]")
        return False
    points = sum(int(n) for n in dict(marker.get("points") or {}).values())
    console.print(f"[green]Moved: your knowledge base and Ditto's archive are kept in llmcf-store now ({points} "
                  f"point(s) checked; first snapshot {escape(str(marker.get('snapshot') or ''))}).[/green]")
    if marker.get("settings_carried"):
        console.print(f"Obsidian's settings of your own vault were taken along ({marker['settings_carried']} "
                      "file(s)).")
    ways = {"k": "keep", "r": "recompute", "a": "as_is"}
    for snap in move_flow.old_snapshots(fm):
        answer = click.prompt(f"Old snapshot {snap.name} ({size_text(snap.size_bytes)}, taken {snap.taken}): [k]eep "
                              "in your folder, [r]ecompute in the service, or take over [a]s it is",
                              type=click.Choice(list(ways)), default="k")
        if ways[answer] != "keep":
            _move_old_snapshot_cli(ctx, snap.name, ways[answer])
    if move_flow.old_copy_plan(fm) is not None:
        if click.confirm("Look at the deletion plan of your old copy now? (Later: 'llm-cli knowledge storage "
                         "delete-old')", default=False):
            _delete_old_copy_cli(ctx)
        else:
            console.print("Your old copy stays in your own folder; 'llm-cli knowledge storage delete-old' offers "
                          "its deletion at any time.")
    return True


@knowledge.command('index-docs')
@click.option('--with-code', is_flag=True,
              help="Also index the framework's code and configuration (many more files, takes minutes)")
@pass_context
def knowledge_index_docs(ctx: FrameworkContext, with_code: bool):
    """Add the framework's own documentation (README, CONTRIBUTING, docs) to the knowledge base, so Ditto can search
    it; a snapshot is taken first"""
    from orchestrator.Core.rag_manager import framework_documents
    ctx.require_framework()
    ensure = getattr(ctx.framework_manager, "ensure_rag_manager", None)
    rag = ensure() if callable(ensure) else None
    if rag is None:
        console.print("[red]The knowledge base is off (setting enable_rag_knowledge). Switch it on in the GUI's AI "
                      "settings first.[/red]")
        sys.exit(1)
    docs, code = framework_documents(rag.app_root, with_code)
    from orchestrator.Core.knowledge_snapshots import snapshot_space
    service = getattr(ctx.framework_manager, "build_service", None)
    checks = snapshot_space(rag, getattr(service, "disk_usage", None))
    short = [c for c in checks if not c.fits]
    if short:  # no snapshot, no index: never "continue anyway"
        console.print("[red]Not enough disk space for the snapshot taken first, so nothing was indexed: "
                      f"{escape('; '.join(c.sentence() for c in short))}. Free space first (llm-cli knowledge "
                      "snapshots lists the snapshots with their sizes).[/red]")
        sys.exit(1)
    for check in checks:
        if check.verdict == "tight":
            console.print(f"[yellow]Disk space: {escape(check.sentence())}.[/yellow]")
    console.print(f"Indexing {len(docs)} documentation files"
                  + (f" and {len(code)} code and configuration files" if with_code else "")
                  + " into the knowledge base. A snapshot is taken first, so it can be undone.")
    err = Console(stderr=True)
    with err.status("Indexing...") as status:
        result = rag.ingest_codebase(include_code=with_code,
                                     progress=lambda n, total, name: status.update(f"File {n} of {total}"))
    if not result.get("success"):
        console.print(f"[red]{escape(str(result.get('message')))}[/red]")
        sys.exit(1)
    console.print(f"[green]{escape(str(result.get('message')))}[/green]")
    if result.get("snapshot"):
        console.print(f"Snapshot taken first: {escape(str(result['snapshot']))} (llm-cli knowledge snapshots).")
    console.print("Ditto finds these texts in its knowledge base now (search_knowledge with kind docs for AI "
                  "clients).")


def _private_rag(ctx: FrameworkContext):
    """The knowledge base for a private page's commands (they need it on, like every command that stores)."""
    ctx.require_framework()
    ensure = getattr(ctx.framework_manager, "ensure_rag_manager", None)
    rag = ensure() if callable(ensure) else None
    if rag is None:
        console.print("[red]The knowledge base is off (setting enable_rag_knowledge). Switch it on in File > "
                      "Settings... first.[/red]")
        sys.exit(1)
    return rag


@knowledge.command('clear')
@pass_context
def knowledge_clear(ctx: FrameworkContext):
    """Empty the knowledge base, after you confirm the list at a terminal: every collection (the active one with its
    chunks, those of earlier embedding models) goes; the active one is saved as a snapshot first, so 'llm-cli
    knowledge snapshots' brings it back, and without room for that snapshot nothing is emptied. Ditto's archive stays.
    The same as Empty Knowledge Base... in Tools > Knowledge Snapshots..."""
    from orchestrator.Core.deletion import PlanChanged
    from orchestrator.Core.knowledge_snapshots import SnapshotNoRoom
    from orchestrator.rag.errors import KnowledgeBaseError
    rag = _private_rag(ctx)
    try:
        plan = rag.clear_plan()
    except KnowledgeBaseError as e:
        console.print(f"[red]The knowledge base cannot be read: {escape(redact_secrets(str(e)))}[/red]")
        sys.exit(1)
    if plan is None:
        console.print("The knowledge base is empty; there is nothing to empty.")
        return
    accepted = confirm_deletion(plan, title=f"The knowledge base's collections ({len(plan.items)})",
                                again="llm-cli knowledge clear", verb="Empty")
    if accepted is None:
        return
    try:
        result = rag.clear_knowledge_base(accepted, audit=_cli_audit(ctx))
    except (PlanChanged, PermissionError, RuntimeError, SnapshotNoRoom) as e:
        console.print(f"[yellow]{escape(str(e))}[/yellow]")
        sys.exit(1)
    if result.snapshot:
        console.print(f"Snapshot taken first: {escape(result.snapshot)} (llm-cli knowledge snapshots).")
    if not result:
        console.print(f"[red]The knowledge base was not emptied: {escape(result.problem)}.[/red]")
        sys.exit(1)
    console.print(f"[green]The knowledge base is empty ({len(result.emptied or [])} collections).[/green]")


@knowledge.command('add-private')
@click.argument('file', type=click.Path(path_type=Path))
@click.option('--source', 'address', default='',
              help='The page\'s own address (https://...), where the saved file came from; without it the file\'s name '
                   'is its label')
@pass_context
def knowledge_add_private(ctx: FrameworkContext, file: Path, address: str):
    """Add a page you saved (a PDF or an HTML file) that could not be crawled, as a private page: marked private, kept
    on this computer, never put into a pack, an export or the knowledge wiki, never learned by Ditto's archive. Your
    own AI model, local or cloud, may read it"""
    from orchestrator.Core.private_pages import PrivatePageError, add_private_page
    rag = _private_rag(ctx)
    try:
        result = add_private_page(rag, file, address)
    except PrivatePageError as e:
        console.print(f"[red]{escape(str(e))}[/red]")
        sys.exit(1)
    console.print(f"[green]Added as a private page: {escape(_printable(result.source))}[/green]")
    console.print("It is marked private, stays on this computer and is never shared; Ditto finds it with kind private.")


@knowledge.command('remove-private')
@click.argument('source')
@click.option('--yes', is_flag=True, help='Remove without asking')
@pass_context
def knowledge_remove_private(ctx: FrameworkContext, source: str, yes: bool):
    """Remove a private page from the knowledge base (its label as 'knowledge sources' shows it, with or without the
    leading 'private:'); the file you saved is not touched"""
    from orchestrator.Core.rag_manager import OWN_HOLDER
    from orchestrator.rag.private import private_label
    rag = _private_rag(ctx)
    label = private_label(source)
    known = [e for e in rag.list_sources() if e["source"] == label and e["kind"] == "private"]
    if not known:
        console.print("[red]There is no private page with that label.[/red]")
        sys.exit(1)
    console.print(f"{escape(_printable(label))}: {known[0]['chunks']} excerpt(s)")
    if not yes and not click.confirm("Remove it from the knowledge base?", default=False):
        console.print("Nothing was changed.")
        return
    if not rag.release_holder(OWN_HOLDER, sources=lambda name: name == label):
        console.print(f"[red]{escape(str(rag.last_error or say('kb.sources.not_removed')))}[/red]")
        sys.exit(1)
    console.print("[green]Removed. The file you saved was not touched.[/green]")


@knowledge.command('sources')
@click.option('--kind', type=click.Choice(["web", "pack", "docs", "private", "other", "any"]), default="any",
              show_default=True,
              help='Only sources of this kind')
@click.option('--topic', help='Only sources that belong to this topic or target (e.g. llama.cpp or Rockchip)')
@pass_context
def knowledge_sources(ctx: FrameworkContext, kind: str, topic: Optional[str]):
    """What the knowledge base holds: every source with the licence and copyright notice it shows, what a
    knowledge pack would carry of it (full text, or only its address and short facts) and why, and how much hidden
    text was left out of it before it was stored"""
    from orchestrator.Core import knowledge_sources as ks   # Tools > Knowledge Sources... lists the same
    from orchestrator.rag.errors import KnowledgeBaseError
    ctx.require_framework()
    try:
        rag = ks.knowledge_base(ctx.framework_manager)
    except ks.KnowledgeOff as e:
        console.print(f"[red]{escape(str(e))}[/red]")
        sys.exit(1)
    try:
        entries = ks.sources(rag, kind, topic)
    except KnowledgeBaseError as e:
        console.print(f"[red]The knowledge base cannot be read: {escape(str(e))}[/red]")
        sys.exit(1)
    if not entries:
        console.print(escape(ks.empty_sentence(kind, topic)))
        return
    table = Table(title="Knowledge sources, their licence and what a knowledge pack carries of them")
    for column in ks.COLUMNS:
        table.add_column(column, overflow="fold")
    for e in entries:   # addresses, titles and notices are site text: escaped, never markup
        table.add_row(escape(e["source"]), e["kind"], escape(ks.topic_of(e)), ks.removed_text(e),
                      escape(e.get("licence") or "-"), escape(e.get("copyright") or "-"), ks.carried(e),
                      escape(e.get("share_reason") or ""))
    console.print(table)
    console.print(escape(ks.totals_sentence(entries)))


@knowledge.group('corrections', invoke_without_command=True)
@click.pass_context
def knowledge_corrections(click_ctx):
    """The corrections you accepted when Ditto or an AI client proposed them (an excerpt of the knowledge base or an
    entry of Ditto's archive), each with its state, and undo one; the same as Corrections... in Tools > Knowledge
    Sources..."""
    if click_ctx.invoked_subcommand is None:
        click_ctx.invoke(knowledge_corrections_list)


def _corrections(ctx: FrameworkContext):
    from orchestrator.store_service.switch_over import corrections
    ctx.require_framework()
    return corrections(ctx.framework_manager)


@knowledge_corrections.command('list')
@click.option('--json', 'as_json', is_flag=True, help='Machine-readable output')
@pass_context
def knowledge_corrections_list(ctx: FrameworkContext, as_json: bool):
    """Every correction, newest first: applied, undone, or outdated (the excerpt no longer carries it: its source's
    text changed with a new crawl or pack version, or the source was removed)"""
    from orchestrator.Core.knowledge_corrections import CorrectionError, summary_line
    try:
        found = _corrections(ctx).records()
    except CorrectionError as e:
        console.print(f"[red]{escape(str(e))}[/red]")
        sys.exit(1)
    if as_json:
        click.echo(json.dumps([{k: v for k, v in r.items() if k != "before"} for r in found], indent=2,
                              ensure_ascii=False, sort_keys=True))
        return
    if not found:
        console.print("No correction yet. Tell Ditto what is wrong; it proposes the change and you decide.")
        return
    for record in found:   # the words come from pages and from an AI's proposal: escaped, never markup
        console.print(escape(_printable(summary_line(record))))
        console.print(f"    ground: {escape(_printable(str(record.get('ground') or '')))}")


@knowledge_corrections.command('undo')
@click.argument('correction_id')
@click.option('--yes', is_flag=True, help='Undo without asking')
@pass_context
def knowledge_corrections_undo(ctx: FrameworkContext, correction_id: str, yes: bool):
    """Undo a correction: the excerpt gets its source's own words back, or the archive entry comes back as it was"""
    from orchestrator.Core.knowledge_corrections import CorrectionError, summary_line
    corrections = _corrections(ctx)
    try:
        record = corrections.get(correction_id)
    except CorrectionError as e:
        console.print(f"[red]{escape(str(e))}[/red]")
        sys.exit(1)
    if record is None:
        console.print("[red]There is no such correction (the IDs: 'llm-cli knowledge corrections').[/red]")
        sys.exit(1)
    console.print(escape(_printable(summary_line(record))))
    if not yes and not click.confirm("Undo this correction?", default=False):
        console.print("Nothing was changed.")
        return
    try:
        corrections.undo(record["id"], "cli", _cli_audit(ctx))
    except (CorrectionError, PermissionError, RuntimeError) as e:
        console.print(f"[red]{escape(str(e))}[/red]")
        sys.exit(1)
    console.print("[green]Undone.[/green]")


@knowledge.command('loose')
@pass_context
def knowledge_loose(ctx: FrameworkContext):
    """The loose knowledge files: knowledge always belongs to a topic or a target, so a loose file is never imported
    until you sort it into a topic or target folder ('llm-cli knowledge sort')"""
    ctx.require_framework()
    cm = _zoo(ctx)
    found = cm.loose_knowledge()   # the Community Hub's Sort loose knowledge... lists the same
    if not found:
        console.print("No loose knowledge file: every knowledge file belongs to a topic or a target.")
        return
    table = Table(title=f"Loose knowledge files in {escape(str(cm.knowledge_dir))} (not imported)")
    for column in ("File", "Size"):
        table.add_column(column, overflow="fold")
    for item in found:
        table.add_row(escape(item.label), f"{item.size} bytes")
    console.print(table)
    topics = cm.knowledge_topics()
    if topics:
        console.print("Topics and targets in use: " + escape(", ".join(topics)))
    console.print("Sort each with 'llm-cli knowledge sort FILE --topic NAME' (or --target NAME): it is checked like a "
                  "knowledge pack, moved into that folder and imported.")


@knowledge.command('sort')
@click.argument('name')
@click.option('--topic', help='The topic its pages belong to (a new or an existing topic folder)')
@click.option('--target', help='The target its pages belong to (a target on this computer)')
@pass_context
def knowledge_sort(ctx: FrameworkContext, name: str, topic: Optional[str], target: Optional[str]):
    """Sort a loose knowledge file (NAME as 'llm-cli knowledge loose' lists it) into a topic or target folder: it is
    checked like a knowledge pack (quarantine, the knowledge validator, the licence files), shown, and after your Yes
    moved there and imported into the knowledge base (a snapshot first)"""
    from orchestrator.Core.community_pack import PackError
    ctx.require_framework()
    if bool(topic) == bool(target):
        _zoo_fail(click.UsageError("Knowledge always belongs to a topic or a target: give --topic or --target (not "
                                   "both)."), 2)
    cm = _zoo(ctx)
    try:
        prepared = cm.prepare_sort(name, topic=topic, target=target)
    except (PackError, OSError) as e:
        _say_error(e)   # the message, then the next step it carries
        sys.exit(1)
    click.echo(prepared.summary(), err=True)
    if not _interactive():   # a loose file nobody reviewed: always confirmed, like a pack of trust local
        cm.discard(prepared)
        _zoo_fail(ValueError("No terminal to confirm in: not sorted (a loose file is always confirmed)."))
    if not click.confirm("Sort and import this file?", default=False, err=True):
        cm.discard(prepared)
        sys.exit(1)
    try:
        dest = cm.finish_install(prepared)
    except (PackError, OSError) as e:
        _zoo_fail(e)
    console.print(f"[green]Sorted {escape(prepared.loose_label)} into {escape(str(dest))}[/green]")
    _say_knowledge_import(cm)


# ============================================================================
# TRASH (only the person restores or empties it)
# ============================================================================

@cli.group(invoke_without_command=True)
@click.pass_context
def trash(click_ctx):
    """What deletions moved to the trash (same as 'trash list')"""
    if click_ctx.invoked_subcommand is None:
        click_ctx.invoke(trash_list)


SERVICE_TRASH_TITLE = "The knowledge base's trash in llmcf-store (deleted snapshots)"


def _trash_stores(ctx: FrameworkContext) -> List[Tuple[str, Any]]:
    """The person's own trash, and once their data moved into llmcf-store the service's own trash of the person
    (DESIGN round 151), each with its title."""
    from orchestrator.store_service.switch_over import service_trash
    stores: List[Tuple[str, Any]] = [("Trash", _cli_trash(ctx))]
    service = service_trash(ctx.framework_manager)
    if service is not None:
        stores.append((SERVICE_TRASH_TITLE, service))
    return stores


@trash.command('list')
@pass_context
def trash_list(ctx: FrameworkContext):
    """Every entry with what it is, where it came from, its size and who asked to delete it"""
    from orchestrator.Core.deletion import size_text
    from orchestrator.Core.trash import TrashError, describe
    from orchestrator.rag.errors import KnowledgeBaseError
    ctx.require_framework()
    stores = _trash_stores(ctx)
    shown = 0
    for title, store in stores:
        try:
            entries = store.entries()
        except (TrashError, KnowledgeBaseError) as e:
            console.print(f"[red]{escape(title)}: {escape(str(e))}[/red]")
            if len(stores) == 1:
                sys.exit(1)
            continue
        if not entries:
            console.print(f"{escape(title)}: empty." if len(stores) > 1 else "The trash is empty.")
            continue
        shown += len(entries)
        total = sum(e.size for e in entries if store.present(e))
        table = Table(title=f"{escape(title)} ({len(entries)} entries, {size_text(total)}; the space stays used until "
                            "you empty it)")
        for column in ("Id", "Item", "What it is", "Size", "Moved there", "Asked by", "Reminder", "From (full path)"):
            table.add_column(column, overflow="fold")
        for entry in entries:
            row = describe(entry)
            gone = "" if store.present(entry) else " (gone from the trash folder)"
            table.add_row(row["id"], escape(row["name"]) + gone, row["what"], row["size"], row["deleted"],
                          escape(row["by"]), row["remind"], escape(row["from"]))
        console.print(table)
    if shown:
        console.print("Nothing leaves the trash by itself. 'llm-cli trash restore ID' puts an entry back; "
                      "'llm-cli trash empty' deletes for good what you confirm.")


def _trash_holding(stores: List[Tuple[str, Any]], entry_id: str) -> Optional[Tuple[str, Any]]:
    """The trash (title, store) that holds `entry_id`, the person's own first; None when none does or none can be
    read."""
    from orchestrator.Core.trash import TrashError
    from orchestrator.rag.errors import KnowledgeBaseError
    for title, store in stores:
        try:
            if any(e.id == entry_id for e in store.entries()):
                return title, store
        except (TrashError, KnowledgeBaseError):
            continue
    return None


@trash.command('restore')
@click.argument('ids', nargs=-1, required=True)
@pass_context
def trash_restore(ctx: FrameworkContext, ids: Tuple[str, ...]):
    """Put entries back where they were (next to it with a new name when that place is taken)"""
    from orchestrator.Core.trash import TrashError
    from orchestrator.rag.errors import KnowledgeBaseError
    ctx.require_framework()
    stores = _trash_stores(ctx)
    failed = False
    for entry_id in ids:
        found = _trash_holding(stores, entry_id) if len(stores) > 1 else stores[0]
        if found is None:
            console.print(f"[yellow]{escape(entry_id)}: not in the trash ('llm-cli trash' lists it).[/yellow]")
            failed = True
            continue
        try:
            dest = found[1].restore(entry_id, "cli")
        except (TrashError, KnowledgeBaseError) as e:
            console.print(f"[yellow]{escape(entry_id)}: {escape(str(e))}[/yellow]")
            failed = True
            continue
        console.print(f"[green]Restored {escape(entry_id)} to {escape(str(dest))}[/green]")
    if failed:
        sys.exit(1)


@trash.command('empty')
@click.argument('ids', nargs=-1)
@click.option('--all', 'everything', is_flag=True, help='List every entry (you still pick which ones)')
@click.option('--due', is_flag=True, help='List the entries past their reminder date (you still pick which ones)')
@pass_context
def trash_empty(ctx: FrameworkContext, ids: Tuple[str, ...], everything: bool, due: bool):
    """Delete trash entries for good, after you confirm the list in a terminal (no AI and no tool does this)"""
    from orchestrator.Core.deletion import PlanChanged, size_text
    from orchestrator.Core.trash import TrashError
    from orchestrator.rag.errors import KnowledgeBaseError
    ctx.require_framework()
    if bool(ids) + everything + due != 1:
        console.print("[red]Name the entries (IDS), or use --all or --due.[/red]")
        sys.exit(2)
    stores = _trash_stores(ctx)
    if due:   # the reminders of the service's trash are the service's: --due lists the person's own trash
        stores = stores[:1]
    plans = []
    listed = set()
    for title, store in stores:
        wanted = None
        if ids:
            holding = [i for i in ids if _trash_holding([(title, store)], i) is not None]
            if not holding:
                continue
            wanted = holding
        try:
            plan = store.plan(wanted, due_only=True) if due else store.plan(wanted)
        except (TrashError, KnowledgeBaseError) as e:
            console.print(f"[red]{escape(title)}: {escape(str(e))}[/red]")
            sys.exit(1)
        if plan is not None:
            listed |= {Path(i.full_path).parent.name for i in plan.items}
            plans.append((title, store, plan))
    missing = [i for i in ids if i not in listed]
    if missing:
        console.print(f"[red]Not in the trash: {escape(', '.join(missing))}[/red] ('llm-cli trash' lists it).")
        sys.exit(2)
    if not plans:
        console.print("Nothing to delete.")
        return
    for title, store, plan in plans:   # one confirmation per trash: each plan is accepted on its own
        name = "Trash entries" if title == "Trash" else title
        accepted = confirm_deletion(plan, title=f"{name} ({len(plan.items)}, {size_text(plan.total_bytes)}) to "
                                                "delete for good", multiple=not ids, again="llm-cli trash empty")
        if accepted is None:
            continue
        try:
            result = store.empty(accepted)
        except (PlanChanged, PermissionError, RuntimeError, TrashError, KnowledgeBaseError) as e:
            console.print(f"[yellow]{escape(str(e))}[/yellow]")
            continue
        for deleted in result.deleted:
            console.print(f"[green]Deleted for good: {escape(deleted)}[/green]")
        _print_kept(result)
        console.print(f"{len(result.deleted)} entries deleted, {size_text(result.freed_bytes)} freed.")


# ============================================================================
# MODELS (the models folder: Hugging Face downloads of earlier versions)
# ============================================================================

@cli.group()
def models():
    """Downloaded models and builds: list, delete and benchmark them; take over old downloads"""
    pass


@models.command('suggestions')
@click.option('--json', 'as_json', is_flag=True, help='Machine-readable output')
def models_suggestions(as_json: bool):
    """The model suggestions of the source catalogue (configs/project_sources.yml): exact Hugging Face ids that need
    no token, small models first, each with its size, recommended quantization, licence and the day it was checked.
    The Builder's model list offers the same; any other Hugging Face id or a local model works with --model too."""
    from orchestrator.Core.doc_sources import model_suggestions, suggestions_text
    found = model_suggestions()
    if as_json:
        click.echo(json.dumps([{"repo_id": m.repo_id, "size_mb": m.size_mb, "recommended_quant": m.recommended_quant,
                                "license": m.license, "checked": m.checked, "note": m.note, "small": m.section ==
                                "tiny_models"} for m in found], indent=2))
        return
    console.print(escape(suggestions_text(found, "Model suggestions (no Hugging Face token needed):")))


@models.command('take-over')
@pass_context
def models_take_over(ctx: FrameworkContext):
    """Copy what earlier versions saved in the Hugging Face cache inside the models folder into the models folder,
    each file checked, after your yes at a terminal; then offer to remove the old copies (the full list, "No" by
    default). The same as Take over old downloads... in the GUI's Hugging Face browser."""
    ctx.require_framework()
    manager = ctx.manager.model_manager
    if manager is None:   # every boot that require_framework accepts has one
        console.print("[red]The framework has no model manager; nothing was taken over.[/red]")
        sys.exit(1)
    lang = _config_language(ctx)
    from orchestrator.utils.localization import ui_text
    from orchestrator.utils.sizes import format_size
    files = manager.old_downloads()
    new = [f for f in files if f.state == "new"]
    if not new:
        plan = manager.old_copies_plan()
        if plan is None:
            console.print(escape(ui_text("hf.takeover.none", lang)))
            return
        _remove_old_hf_copies(ctx, manager, plan, lang)
        return
    # the full list (the GUI's question shows the first ones; a terminal shows every file) and the yes question
    lines = [f"{f.repo} / {f.name} ({format_size(f.size, lang)})" for f in new]
    total = format_size(sum(f.size for f in new), lang)
    click.echo(ui_text("hf.takeover.ask", lang, n=len(new), size=total, files="\n".join(lines)))
    if not _interactive():
        console.print("[yellow]Nothing was copied: the take-over needs your answer at a terminal "
                      "('llm-cli models take-over').[/yellow]")
        return
    if not click.confirm(f"Copy exactly {len(new)} files ({total})?", default=False):
        console.print("Nothing was copied.")
        return
    import threading
    from orchestrator.Core.hf_hub import person_text
    stop = threading.Event()

    def progress(done: int, count: int, name: str) -> None:
        if name:
            console.print(escape(ui_text("hf.takeover.running", lang, name=name, done=done, total=count)) +
                          (" (Ctrl+C)" if done == 0 else ""))
    try:
        with _ctrl_c_cancels(stop):   # Ctrl+C stops between two chunks; the file being copied is not kept
            result = manager.take_over(new, stop=stop, progress=progress)
    except Exception as e:  # noqa: BLE001 - as the window: a disk that cannot hold the copies (in your language), a
        # file in use by another llm-cli or the GUI, ...: one plain line, never a traceback (a second Ctrl+C ends it)
        console.print(f"[red]{escape(ui_text('hf.takeover.failed', lang, reason=person_text(e, lang)))}[/red]")
        sys.exit(1)
    console.print(escape(ui_text("hf.takeover.result", lang, copied=len(result.copied), total=len(new),
                                 size=format_size(result.bytes_copied, lang))))
    if result.stopped:
        console.print(f"[yellow]{escape(ui_text('hf.takeover.stopped', lang))}[/yellow]")
    for file, code in result.skipped:   # every file that stays, with its reason
        console.print(escape(ui_text("hf.takeover.kept", lang, name=f"{file.repo} / {file.name}",
                                     reason=ui_text(f"hf.takeover.why.{code}", lang))))
    plan = manager.old_copies_plan()
    if plan is not None:
        _remove_old_hf_copies(ctx, manager, plan, lang)


def _remove_old_hf_copies(ctx: FrameworkContext, manager, plan, lang: Optional[str]) -> None:
    """The old copies of the taken-over downloads: the full list, the mode and the yes question ("No" by default,
    confirm_deletion), then exactly the accepted ones go (hf_takeover.delete_old_copies, audited first)."""
    from orchestrator.Core.deletion import PlanChanged
    from orchestrator.utils.localization import ui_text
    accepted = confirm_deletion(plan, title=ui_text("hf.takeover.remove_title", lang),
                                again="llm-cli models take-over")
    if accepted is None:
        return
    trash = None
    if accepted.mode == "trash":
        try:
            trash = _cli_trash(ctx)
        except Exception:  # noqa: BLE001 - no per-user folder: delete_old_copies refuses the trash mode then
            trash = None
    try:
        result = manager.delete_old_copies(accepted, trash=trash, audit=_cli_audit(ctx))
    except PlanChanged:
        console.print(f"[yellow]{escape(ui_text('deletion.changed', lang))}[/yellow]")
        return
    except (PermissionError, RuntimeError) as e:
        console.print(f"[yellow]{escape(ui_text('deletion.failed', lang, reason=str(e)))}[/yellow]")
        return
    key = "deletion.done.trash" if accepted.mode == "trash" else "deletion.done.permanent"
    for name in result.done:
        console.print(f"[green]{escape(ui_text(key, lang, name=name))}[/green]")
    _print_kept(result, lang)


@models.command('list')
@click.option('--kind', type=click.Choice(["download", "ditto", "copy", "archive", "input", "f16", "build"]),
              default=None,
              help='Only rows of this kind')
@click.option('--search', default='', metavar='TEXT', help='Only rows whose name, type, target, board or place '
                                                           'contain TEXT')
@click.option('--json', 'as_json', is_flag=True, help='Machine-readable output')
@pass_context
def library_list(ctx: FrameworkContext, kind: Optional[str], search: str, as_json: bool):
    """Every model on this computer and every build made from them, in one list: the downloads, Ditto's models, the
    Builder's copies, the inputs of earlier builds, the kept F16 intermediates and the finished builds, with format,
    type, size, place, date, target and board, the boards a build was tested on and the newest benchmark here. The
    same list as the GUI's Models tab."""
    ctx.require_framework()
    from orchestrator.Core.deletion import size_text
    from orchestrator.Core.model_library import library, matching
    lang = _config_language(ctx)
    rows = matching(library(ctx.framework_manager), kind or "", search)
    if as_json:
        click.echo(json.dumps([r.to_dict() for r in rows], indent=2, default=str))
        return
    if not rows:
        console.print("[yellow]No downloaded model and no build on this computer"
                      + (" matches." if kind or search else " yet. Download one with the Hugging Face browser of "
                                                            "the GUI, or build one with 'llm-cli build start'.")
                      + "[/yellow]")
        return
    table = Table(title=f"Models and builds ({len(rows)})")
    for column in ("Name", "Kind", "Format", "Type", "Size", "Where", "Date", "Target / board", "Tested and measured",
                   "Full path"):
        table.add_column(column, overflow="fold")
    for row in rows:
        table.add_row(escape(row.name), escape(row.kind_text(lang)), escape(row.format), escape(row.quant),
                      size_text(row.size_bytes) if row.size_bytes is not None else "?", escape(row.where_text(lang)),
                      escape(row.date), escape(" / ".join(x for x in (row.target, row.board) if x)),
                      escape(row.state(lang)), escape(str(row.path or "")))
    console.print(table)
    console.print(f"{size_text(sum(r.size_bytes or 0 for r in rows))} in all. A row is named in 'llm-cli models "
                  "delete' and 'llm-cli models bench' by its full path, its label or its name.")


def _model_row(ctx: FrameworkContext, name: str):
    """The one library row `name` means (full path, label, artifact id or name); a usage error otherwise."""
    from orchestrator.Core.model_library import find, library
    found = find(library(ctx.framework_manager, with_bench=False), name)
    if not found:
        raise click.UsageError(f"No model or build named {name!r}; 'llm-cli models list' shows them.")
    if len(found) > 1:
        raise click.UsageError(f"{name!r} names {len(found)} rows; give its full path ('llm-cli models list').")
    return found[0]


@models.command('delete')
@click.argument('names', nargs=-1, required=True)
@pass_context
def library_delete(ctx: FrameworkContext, names):
    """Delete models or builds of the list, each through its own deletion: a build (its folder and golden ZIP), a
    download in the models folder, a kept F16 intermediate. The full list first, then the trash or for good, "No" by
    default; only at a terminal. Ditto's models, files in your own folders and the Builder's copies are not deleted
    here. The same as Delete... in the Models tab."""
    ctx.require_framework()
    from orchestrator.Core import model_library as lib
    from orchestrator.Core.deletion import PlanChanged
    fm = ctx.framework_manager
    lang = _config_language(ctx)
    rows = [_model_row(ctx, name) for name in names]
    for row in rows:
        if not row.deletable:
            console.print(f"[yellow]{escape(row.name)}: " + ("Ditto's models are kept in Ditto's local models "
                          "('llm-cli ditto models list'); they are not deleted here." if row.kind == "ditto" else
                          "it lies in a folder of yours or in the build cache; the framework does not delete it.")
                          + "[/yellow]")
    rows = [r for r in rows if r.deletable]
    try:
        trash = _cli_trash(ctx)
    except Exception:  # noqa: BLE001 - no per-user folder: only deleting for good works then
        trash = None
    audit = _cli_audit(ctx)
    downloads = [r for r in rows if r.kind == "download"]
    try:
        if downloads:
            plan = lib.download_plan(fm, downloads)
            accepted = confirm_deletion(plan, title="Delete downloaded models", again="llm-cli models delete")
            if accepted is not None:
                _print_deletion_result(lib.delete_downloads(fm, accepted, trash=trash, audit=audit), accepted)
        for row in [r for r in rows if r.kind == "archive"]:
            plan = lib.archive_deletion(fm, row)
            if plan is None:
                raise PlanChanged(say("kb.del.list_archives"))
            accepted = confirm_deletion(plan, title="Delete a model archive", again="llm-cli models delete")
            if accepted is not None:
                from orchestrator.Core import model_archive
                _print_deletion_result(model_archive.delete(model_archive.models_dir(fm), accepted, trash=trash,
                                                            audit=audit), accepted)
        for row in [r for r in rows if r.kind == "f16"]:
            plan = lib.f16_deletion(fm, row)
            if plan is None:
                raise PlanChanged(say("kb.del.list_f16"))
            accepted = confirm_deletion(plan, title="Delete a kept F16 intermediate", again="llm-cli models delete")
            if accepted is not None:
                from orchestrator.Core.f16_cache import F16Cache
                _print_deletion_result(F16Cache.for_framework(fm).delete(accepted, trash=trash, audit=audit),
                                       accepted)
        for row in [r for r in rows if r.kind == "build"]:
            target, plan = lib.build_deletion(fm, row)
            accepted = confirm_deletion(plan, title="Delete a build", again="llm-cli models delete")
            if accepted is None:
                continue
            done = lib.delete_build(fm, row, target, accepted, trash=trash, audit=audit)
            if accepted.mode == "trash":
                console.print(f"[green]Moved to the trash: {escape(row.name)} ({len(done.trash_ids)} items).[/green]")
            else:
                from orchestrator.Core.deletion import size_text
                console.print(f"[green]Deleted: {escape(row.name)}; {size_text(done.freed_bytes)} freed.[/green]")
    except PlanChanged:
        from orchestrator.utils.localization import ui_text
        console.print(f"[yellow]{escape(ui_text('deletion.changed', lang))}[/yellow]")
        sys.exit(1)
    except Exception as e:  # noqa: BLE001 - refused by the owner (a build still writing, no audit log): one line
        console.print(f"[red]{escape(str(e))}[/red]")
        sys.exit(1)


# --- the portable model archive (Core/model_archive.py) -------------------------------------------------------

@models.group('archive')
def models_archive():
    """Portable model archives (llmcf-model/1) for a computer without a network: write one from a Hugging Face model
    at its exact commit on a computer with a network, carry it over yourself, take it in there; a build then names
    the model as OWNER/NAME@COMMIT. llmcf never uploads an archive. The same as Model Archives... in the Models tab"""
    pass


@models_archive.command('write')
@click.argument('repo')
@click.option('--revision', default=None, metavar='REV', help='Commit or branch (default: the default branch now)')
@click.option('--to', 'dest', required=True, type=click.Path(dir_okay=False), metavar='FILE',
              help='The archive file to write (.llmcfmodel is added when missing); it must not exist yet')
@pass_context
def models_archive_write(ctx: FrameworkContext, repo: str, revision: Optional[str], dest: str):
    """Write the model archive of REPO (owner/name): the files a conversion needs at the exact commit, the licence and
    gating of the model and its base models, a sha256 per file and one over the whole, signed with your own key. A
    gated, restrictive or unknown licence is shown and asked first, at a terminal only."""
    ctx.require_framework()
    import threading
    from orchestrator.Core import model_archive as ma
    from orchestrator.Core.hf_hub import person_text
    lang = _config_language(ctx)
    fm = ctx.framework_manager
    try:
        plan = ma.plan_archive(fm, repo, revision)
    except Exception as e:  # noqa: BLE001 - offline mode, no such model, no access: one plain line
        console.print(f"[red]{escape(person_text(e, lang))}[/red]")
        sys.exit(1)
    console.print(escape(ma.plan_text(plan, lang)))
    confirmed = False
    if plan.ask_licence:
        if not _interactive():
            console.print("[yellow]Nothing was written: this licence needs your answer at a terminal "
                          f"('llm-cli models archive write {escape(repo)} ...').[/yellow]")
            sys.exit(2)
        if not click.confirm("Write the archive of this model under this licence?", default=False):
            console.print("Nothing was written.")
            return
        confirmed = True
    stop = threading.Event()

    def progress(stage: str, done: int, total: int) -> None:
        words = {"fetch": "Fetching", "hash": "Hashing", "write": "Writing"}
        if done == 0:
            console.print(f"{words.get(stage, stage)} {total} files ...")
    try:
        with _ctrl_c_cancels(stop):
            written = ma.write_archive(fm, plan, Path(dest), licence_confirmed=confirmed, stop=stop,
                                       progress=progress)
    except Exception as e:  # noqa: BLE001 - one plain line, never a traceback (no token is ever in it)
        console.print(f"[red]{escape(person_text(e, lang))}[/red]")
        sys.exit(1)
    console.print(f"[green]{escape(ma.written_text(written, lang))}[/green]")


@models_archive.command('take')
@click.argument('file', type=click.Path(exists=True, dir_okay=False))
@click.option('--sha256', 'sha256', default='', metavar='HEX', help="The archive file's sha256 the writing "
                                                                    "computer printed (checked first)")
@click.option('--from', 'key_files', multiple=True, type=click.Path(exists=True, dir_okay=False), metavar='KEYFILE',
              help="The public keys of the writing computer ('llm-cli zoo keys' there): its key must have signed it")
@pass_context
def models_archive_take(ctx: FrameworkContext, file: str, sha256: str, key_files: Tuple[str, ...]):
    """Take a model archive in: checked in quarantine first (the file's sha256, the zip's layout, the manifest, the
    signature, every file's sha256, nothing unexpected), then its licence and gating are shown and you accept them at
    a terminal (there is no option that skips it). Nothing of a failed check stays."""
    ctx.require_framework()
    import threading
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
    from orchestrator.Core import model_archive as ma
    from orchestrator.Core.community_pack import read_public_key_files
    lang = _config_language(ctx)
    if not _interactive():
        console.print("[yellow]Nothing was taken in: accepting the model's licence needs your answer at a terminal "
                      "('llm-cli models archive take FILE').[/yellow]")
        sys.exit(2)
    stop = threading.Event()

    def decide(prepared) -> bool:
        facts, _, question = prepared.summary(lang).rpartition("\n")   # the question is asked, not printed
        console.print(escape(facts))
        return click.confirm(question, default=False)
    try:
        trusted = read_public_key_files(key_files, Ed25519PublicKey) if key_files else ()
        with _ctrl_c_cancels(stop):
            done = ma.take_archive(ctx.framework_manager, Path(file), actor="cli", decide=decide, sha256=sha256,
                                   trusted=trusted, stop=stop)
    except Exception as e:  # noqa: BLE001 - every refusal is one plain line; nothing of it stays
        console.print(f"[red]{escape(str(e))}[/red]")
        sys.exit(1)
    if done is None:
        console.print(escape(_archive_text(lang, "models.archive.declined")))
        return
    archive = ma.copy_of(ma.models_dir(ctx.framework_manager), *_repo_commit(done))
    label = archive.label if archive is not None else done.name
    console.print(f"[green]{escape(_archive_text(lang, 'models.archive.taken', label=label))}[/green]")


def _archive_text(lang, key: str, **params) -> str:
    from orchestrator.utils.localization import ui_text
    return ui_text(key, lang, **params)


def _repo_commit(folder: Path) -> Tuple[str, str]:
    """(repository, commit) of an archive folder models/archives/<owner>--<name>/<commit>."""
    owner, _, name = folder.parent.name.partition("--")
    return f"{owner}/{name}", folder.name


@models_archive.command('list')
@click.option('--json', 'as_json', is_flag=True, help='Machine-readable output')
@pass_context
def models_archive_list(ctx: FrameworkContext, as_json: bool):
    """The model archives taken in on this computer: repository@commit, size, licence, when, whether every file is
    there. A build names one by its repository@commit."""
    ctx.require_framework()
    from orchestrator.Core import model_archive as ma
    from orchestrator.Core.deletion import size_text
    found = ma.stored(ma.models_dir(ctx.framework_manager))
    if as_json:
        click.echo(json.dumps([{"label": a.label, "repo": a.repo, "commit": a.commit, "size_bytes": a.size_bytes,
                                "files": len(a.manifest.files), "files_sha256": a.manifest.files_sha256,
                                "license": a.manifest.licence.license, "gating": a.manifest.licence.gating,
                                "taken": a.taken.get("taken"), "complete": a.complete(), "path": str(a.folder)}
                               for a in found], indent=2))
        return
    if not found:
        console.print("No model archive taken in yet ('llm-cli models archive take FILE').")
        return
    table = Table(title=f"Model archives ({len(found)})")
    for column in ("Model", "Size", "Licence", "Taken in", "Files", "Full path"):
        table.add_column(column, overflow="fold")
    for a in found:
        table.add_row(escape(a.label), size_text(a.size_bytes), escape(a.manifest.licence.license),
                      escape(str(a.taken.get("taken") or "")), "complete" if a.complete() else "INCOMPLETE",
                      escape(str(a.folder)))
    console.print(table)


@models_archive.command('delete')
@click.argument('labels', nargs=-1, required=True)
@pass_context
def models_archive_delete(ctx: FrameworkContext, labels):
    """Delete model archives taken in (named by repository@commit, as 'list' shows them): the full list, the trash or
    for good, "No" by default; only at a terminal."""
    ctx.require_framework()
    from orchestrator.Core import model_archive as ma
    from orchestrator.Core.deletion import PlanChanged, choose
    fm = ctx.framework_manager
    models = ma.models_dir(fm)
    plan = ma.deletion_plan(models)
    wanted = {str(ma.archive_folder(models, *label.split("@", 1))) for label in labels if "@" in label}
    index = [i for i, item in enumerate(plan.items if plan is not None else []) if item.full_path in wanted]
    if plan is None or len(index) != len(labels):
        raise click.UsageError("Name each archive by its repository@commit, as 'llm-cli models archive list' shows "
                               "them.")
    accepted = confirm_deletion(choose(plan, index), title="Delete model archives",
                                again="llm-cli models archive delete")
    if accepted is None:
        return
    try:
        trash = _cli_trash(ctx)
    except Exception:  # noqa: BLE001 - no per-user folder: only deleting for good works then
        trash = None
    try:
        _print_deletion_result(ma.delete(models, accepted, trash=trash, audit=_cli_audit(ctx)), accepted)
    except PlanChanged:
        console.print("[yellow]The list changed meanwhile; nothing was deleted. Run the command again.[/yellow]")
        sys.exit(1)
    except Exception as e:  # noqa: BLE001 - refused (no trash, no audit log): one line
        console.print(f"[red]{escape(str(e))}[/red]")
        sys.exit(1)


@models.command('bench')
@click.argument('name')
@click.option('--threads', type=click.IntRange(0, 512), default=0, show_default=True,
              help="llama-bench's threads (0: its own choice)")
@click.option('--json', 'as_json', is_flag=True, help='Machine-readable output')
@pass_context
def library_bench(ctx: FrameworkContext, name: str, threads: int, as_json: bool):
    """Measure a GGUF model of the list with llama-bench on this computer: prompt processing (pp512) and generation
    (tg128) in tokens per second, three repetitions each. Ditto's catalogue models run natively; every other model
    only in the Docker sandbox with the llama-bench built in the builder container (that measures this computer, not
    the board it was built for; on a board: 'llm-cli device runtime verify DEVICE --bench-model PATH'). The result is
    kept ('llm-cli models bench-results'). Ctrl+C stops it. The same as Build > Benchmark... in the GUI."""
    ctx.require_framework()
    import threading
    from dataclasses import asdict
    from orchestrator.Core.disk_plan import folder
    from orchestrator.Core.model_library import record_rows
    from orchestrator.runtime.bench import BenchError, BenchRunner, BenchStopped
    from orchestrator.utils.helpers import sha256_file
    fm = ctx.manager
    row = _model_row(ctx, name)
    if row.gguf is None:
        raise click.UsageError(f"{name!r} is no GGUF model file; only those are measured with llama-bench.")
    from orchestrator.store_service.records_switch import person_benchmarks
    runner = BenchRunner(Path(fm.config.user_state_dir), cache_dir=folder(fm, "cache_dir", "cache"),
                         results=person_benchmarks(fm.config.user_state_dir))
    digest = sha256_file(row.gguf)
    trusted = digest in runner.trusted_sha256()
    stop = threading.Event()
    try:
        with _ctrl_c_cancels(stop), console.status(f"Measuring {escape(row.name)}"
                                                   + (" natively" if trusted else " in the Docker sandbox") + "..."):
            run = runner.run(row.gguf, kind="tier_speed" if trusted else "artifact_speed", label=row.name,
                             trusted=trusted, sha256=digest, sandbox=not trusted, stop=stop, threads=threads or None)
    except BenchStopped:
        console.print("[yellow]The benchmark was stopped.[/yellow]")
        sys.exit(1)
    except BenchError as e:
        console.print(f"[red]{escape(str(e))}[/red]" + (f"\n{escape(e.next)}" if e.next else ""))
        sys.exit(1)
    if as_json:
        click.echo(json.dumps(asdict(run), indent=2))
        return
    table = Table(title=f"llama-bench: {escape(row.name)} ({'natively' if run.where == 'native' else 'Docker sandbox'}"
                        f", build {run.build_id[:16]})")
    for column in ("Test", "Tokens/s", "Threads", "Backend"):
        table.add_column(column)
    for line in record_rows(run.records):
        table.add_row(line["test"], line["speed"], line["threads"], escape(line["backend"]))
    console.print(table)
    console.print(f"Kept as {run.run_id} ({run.duration_s} s"
                  + (f", peak memory {run.peak_rss_mib} MiB" if run.peak_rss_mib else "") + ").")


@models.command('compare')
@click.argument('names', nargs=-1, required=True)
@click.option('--base', 'base', default=None, metavar='NAME',
              help='A model of the list to compare against (for example the F16 or a Q8_0): each ratio is to it')
@click.option('--json', 'as_json', is_flag=True, help='Machine-readable output')
@pass_context
def library_compare(ctx: FrameworkContext, names: Tuple[str, ...], base: Optional[str], as_json: bool):
    """Compare the quality of GGUF models of the list by their perplexity (lower is better), measured on the
    auto-tuning's fixed evaluation text (English and German, never the calibration text) with its context of 512 and
    its 16 chunks, ranked, each with its ratio to --base. Ditto's catalogue models run natively; every other model only
    in the Docker sandbox with the llama-perplexity built in the builder container. For a model not built yet, the
    auto-tuning measures the types itself ('llm-cli build tune start'). The same as Compare Quality... in the
    Models tab."""
    ctx.require_framework()
    from orchestrator.Core.dataset_manager import DatasetManager
    rows = [_model_row(ctx, name) for name in names]
    base_row = _model_row(ctx, base) if base else None
    for row in rows + ([base_row] if base_row else []):
        if row.gguf is None:
            raise click.UsageError(f"{row.name!r} is no GGUF model file; only those are compared.")
    with console.status(f"Measuring {len(rows) + (1 if base_row else 0)} models on the evaluation text..."):
        result = DatasetManager(ctx.framework_manager).compare_models(base_row.gguf if base_row else None,
                                                                      [row.gguf for row in rows])
    if as_json:
        click.echo(json.dumps(result, indent=2))
        return
    table = Table(title="Quality on the evaluation text (perplexity, lower is better)")
    for column in ("#", "Model", "Perplexity", "To the base", "Note"):
        table.add_column(column)
    baseline = result.get("baseline") or {}
    if baseline:
        table.add_row("base", escape(Path(baseline["path"]).name), f"{baseline['ppl']:.4f}" if "ppl" in baseline
                      else "-", "1.00", escape(baseline.get("error", "")))
    for number, entry in enumerate(result["ranking"], 1):
        if "ppl" in entry:
            ratio = f"{entry['ratio']:.3f}" if entry.get("ratio") else "-"
            table.add_row(str(number), escape(entry["name"]), f"{entry['ppl']:.4f}", ratio, "")
        else:
            table.add_row("-", escape(entry["name"]), "-", "-", escape(entry["error"]))
    console.print(table)
    ev = result["evaluation"]
    console.print(f"Evaluation: {ev['chunks']} chunks of {ev['ctx']} tokens of the fixed evaluation text "
                  f"(sha256 {ev['text_sha256'][:12]}).")


@models.command('bench-results')
@click.option('--json', 'as_json', is_flag=True, help='Machine-readable output')
@pass_context
def library_bench_results(ctx: FrameworkContext, as_json: bool):
    """The llama-bench runs kept on this computer, newest first: model, where it ran, prompt and generation speed and
    time. The same list as the Benchmark window's earlier runs."""
    ctx.require_framework()
    from orchestrator.Core.model_library import bench_runs, speed
    runs = bench_runs(ctx.framework_manager, 50)
    if as_json:
        click.echo(json.dumps(runs, indent=2))
        return
    if not runs:
        console.print("[yellow]No benchmark has run on this computer yet ('llm-cli models bench NAME').[/yellow]")
        return
    table = Table(title="Benchmarks on this computer")
    for column in ("Run", "Model", "Where", "Prompt (pp512)", "Generation (tg128)", "Time"):
        table.add_column(column, overflow="fold")
    for run in runs:
        table.add_row(escape(str(run.get("run_id"))), escape(str(run.get("model") or "-")),
                      escape(str(run.get("where") or "-")), speed(run.get("prompt_ts")), speed(run.get("gen_ts")),
                      escape(str(run.get("at") or "")))
    console.print(table)


# ============================================================================
# MCP SERVER (AI clients such as Claude Code / Claude Desktop / VS Code)
# ============================================================================

@cli.group()
def mcp():
    """Model Context Protocol server for AI clients"""
    pass


@mcp.command('serve')
@click.option('--transport', type=click.Choice(['stdio', 'http']), default='stdio', show_default=True,
              help='stdio: started by the client (default). http: local Streamable HTTP with a named token per client.')
@click.option('--host', default='127.0.0.1', show_default=True, help='HTTP only; loopback addresses only')
@click.option('--port', default=8765, show_default=True, type=int, help='HTTP only')
@click.option('--container', is_flag=True,
              help='HTTP inside a container only: bind the container\'s interfaces (publish the port to the host\'s '
                   'loopback: -p 127.0.0.1:PORT:PORT); a named token and the origin check still apply')
@click.option('--tool-set', 'tool_set', default=None, metavar='SET',
              help="The tool set the clients of this server list (default: all; 'llm-cli tools sets list'). A "
                   "token's own set wins; a set only narrows what the permissions list")
@click.option('--follow-window', is_flag=True,
              help="While you have a framework window open that a tool set names (e.g. the module wizard), the "
                   "clients list that window's set")
@pass_context
def mcp_serve(ctx: FrameworkContext, transport: str, host: str, port: int, container: bool,
              tool_set: Optional[str], follow_window: bool):
    """Run the MCP server (stdout carries the protocol; logs go to stderr)"""
    import contextlib
    from orchestrator import mcp_server
    from orchestrator.tools.mcp_tokens import ENV_VAR
    mcp_server.no_programs_from_the_working_directory()
    from orchestrator.Core.request_store import set_program
    set_program("mcp")
    # Taken from the environment by the cli() group before anything ran (the token must not be inherited).
    token = getattr(ctx, "mcp_token", None)
    if token is None:
        token = os.environ.pop(ENV_VAR, None)
    if token is not None and transport != 'stdio':
        Console(stderr=True).print(f"[yellow]{ENV_VAR} is ignored over HTTP: each client sends its own "
                                   "token.[/yellow]")
    # The framework's label of a server it handed one of the person's ACP agents (stdio only; read once, not inherited)
    from orchestrator.tools.mcp_env import CHANNEL_ENV
    channel = os.environ.pop(CHANNEL_ENV, "")
    # Nothing may reach stdout before the transport owns it.
    with contextlib.redirect_stdout(sys.stderr):
        ctx.require_framework()
        registry = getattr(ctx.framework_manager, "tool_registry", None)
        if registry is None:
            Console(stderr=True).print("[red]The tool registry is not available (see the log above).[/red]")
            sys.exit(1)
        policy = registry.policy()
        if registry.policy_store.problem:
            Console(stderr=True).print(f"[red]{escape(registry.policy_store.problem)}[/red]")
        elif not policy.configured:
            Console(stderr=True).print("[yellow]Tool permissions are not set up yet: read-only tools work, "
                                       "everything else asks (or is denied without elicitation). "
                                       "Run 'llm-cli ditto setup'.[/yellow]")
    # Only what was given goes to serve(); everything else keeps serve's own defaults.
    options: Dict[str, Any] = {"stdio_token": token} if token is not None and transport == 'stdio' else {}
    if channel and transport == 'stdio':
        options["channel"] = channel
    if container:
        options["container"] = True
    if tool_set:
        options["tool_set"] = tool_set
    if follow_window:
        options["follow_window"] = True
    try:
        mcp_server.serve(ctx.framework_manager, transport=transport, host=host, port=port, **options)
    except ValueError as e:
        Console(stderr=True).print(f"[red]{escape(str(e))}[/red]")
        sys.exit(2)


@mcp.command('config')
@click.option('--write', 'write_client', type=click.Choice(['claude-desktop']),
              help='Add the server to this client\'s configuration (other entries are kept, a backup is written)')
@click.option('--tool-set', 'tool_set', default=None, metavar='SET',
              help="Put this tool set into the launch lines ('llm-cli tools sets list'); Cursor's entry uses compact "
                   "unless you name another")
@click.option('--follow-window', is_flag=True,
              help="Put --follow-window into the launch lines: the clients list the set of the window you have open")
@pass_context
def mcp_config(ctx: FrameworkContext, write_client: Optional[str], tool_set: Optional[str], follow_window: bool):
    """Show how to connect Claude Code, Claude Desktop, VS Code, Zed or Cursor to this framework"""
    from orchestrator import mcp_server
    app_root = mcp_server.installation_root()
    if tool_set:
        _known_tool_set(ctx, tool_set)
    try:
        if write_client == 'claude-desktop':
            path = mcp_server.write_claude_desktop_config(
                app_root, serve_args=mcp_server.serve_arguments(tool_set, follow_window))
        else:
            chosen: Dict[str, Any] = {"tool_set": tool_set, "follow_window": True} if follow_window else (
                {"tool_set": tool_set} if tool_set else {})
            snippets = mcp_server.client_snippets(app_root, **chosen)
    except (ValueError, OSError) as e:  # OSError: unwritable folder, read-only dotfile target, ...
        console.print(f"[red]{escape(str(e))}[/red]")
        sys.exit(1)
    if write_client == 'claude-desktop':
        console.print(f"[green]Added to {escape(str(path))}. Restart Claude Desktop.[/green]")
        return
    # Plain text without panels or wrapping, so the snippets can be copied exactly.
    sections = [("Claude Code (run once in a terminal)", snippets["claude-code"]),
                (f"Claude Desktop ({mcp_server.claude_desktop_config_path()}), "
                 "or: llm-cli mcp config --write claude-desktop", snippets["claude-desktop"]),
                ("VS Code (.vscode/mcp.json)", snippets["vscode"]),
                ("Zed (settings.json, context_servers)", snippets["zed"]),
                ("Cursor (.cursor/mcp.json; Cursor takes at most 40 tools over all its servers)", snippets["cursor"])]
    for title, text in sections:
        click.echo(f"# {title}")
        click.echo(text)
        click.echo("")
    click.echo("Sign in to these clients with your own Claude account or key; the framework never sees it.")


# ============================================================================
# DITTO AS AN ACP AGENT (editors: Zed, JetBrains IDEs, Android Studio, Neovim, Emacs)
# ============================================================================

@cli.group('acp', invoke_without_command=True)
@click.option('--login', is_flag=True,
              help="Sign Ditto in to an AI provider (the editor's sign-in for this agent runs this; same as "
                   "'llm-cli ditto login PROVIDER')")
@click.pass_context
def acp(click_ctx, login: bool):
    """Ditto as an ACP agent: an editor starts `llm-cli acp` and talks to it over stdin/stdout (stdout carries the
    protocol; logs go to stderr). Experimental, like Ditto. `acp config` shows the editor entry."""
    if click_ctx.invoked_subcommand is not None:
        return
    ctx = click_ctx.ensure_object(FrameworkContext)
    if login:
        _acp_login(click_ctx, ctx)
        return
    import contextlib
    from orchestrator.utils.stdio_programs import no_programs_from_the_working_directory
    no_programs_from_the_working_directory()
    # The editor's `llm-cli acp` is a CLI process (the cli() group set the program already); its builds show as
    # started in the CLI. Nothing may reach stdout before the agent owns it.
    with contextlib.redirect_stdout(sys.stderr):
        ctx.require_framework()
    from orchestrator import acp_agent
    acp_agent.serve(ctx.framework_manager)


def _acp_login(click_ctx, ctx: FrameworkContext) -> None:
    """The editor's terminal sign-in: the provider is asked for, then the existing `ditto login` runs."""
    _ditto_notice_once()
    from orchestrator.llm import load_catalog
    config, _ = _settings(ctx)
    try:
        catalog = load_catalog(user_dir=getattr(config, "config_dir", None))
        ids = list(catalog.ids())
    except Exception as e:  # noqa: BLE001 - the catalogue cannot be read: the person names the provider
        click.echo(f"The provider list cannot be read ({type(e).__name__}).", err=True)
        ids = []
    if not _interactive():
        click.echo("The sign-in needs a terminal: run 'llm-cli ditto login PROVIDER' in one.", err=True)
        sys.exit(2)
    provider = click.prompt("Sign Ditto in to which AI provider?", type=click.Choice(ids) if ids else str, err=True)
    click_ctx.invoke(ditto_login, provider=provider)


@acp.command('config')
@click.option('--json', 'as_json', is_flag=True,
              help="Print only the agent_servers JSON entry of a JetBrains IDE's acp.json")
def acp_config(as_json: bool):
    """Show how to add Ditto as an ACP agent to an editor (the command, the agent_servers entry of Zed's
    settings.json and of a JetBrains IDE's acp.json; --json prints the JetBrains entry)"""
    from orchestrator.utils.stdio_programs import acp_entries, installation_root
    try:
        entries = acp_entries(installation_root())
    except ValueError as e:
        console.print(f"[red]{escape(str(e))}[/red]")
        sys.exit(1)
    if as_json:
        click.echo(entries["json"])
        return
    # Plain text without panels or wrapping, so the entries can be copied exactly.
    click.echo("# Command (an editor that asks for the agent's command line)")
    click.echo(entries["command"])
    click.echo("")
    click.echo("# Zed (settings.json, agent_servers)")
    click.echo(entries["zed"])
    click.echo("")
    click.echo("# JetBrains IDEs (~/.jetbrains/acp.json, agent_servers)")
    click.echo(entries["json"])
    click.echo("")
    click.echo("Ditto answers with the AI provider of your AI settings; sign it in with 'llm-cli ditto login "
               "PROVIDER' (or the editor's sign-in for this agent). Tools run within your tool permissions.")


@acp.group('servers')
def acp_servers():
    """The MCP servers editors passed to Ditto: recorded, shown here, never used without your consent"""


def _editor_servers(ctx: FrameworkContext):
    from orchestrator.Core.acp_editor_servers import EditorServers
    return EditorServers(_state_dir(ctx))


@acp_servers.command('list')
@click.option('--json', 'as_json', is_flag=True, help='Print the entries as JSON')
@pass_context
def acp_servers_list(ctx: FrameworkContext, as_json: bool):
    """The recorded editor MCP servers: name, transport, what would run, the editor, enabled or not"""
    from dataclasses import asdict
    servers = _editor_servers(ctx).list()
    if as_json:
        click.echo(json.dumps([asdict(s) for s in servers], indent=2, ensure_ascii=False))
        return
    if not servers:
        click.echo("No editor has passed an MCP server to Ditto yet.")
        return
    table = Table(title="MCP servers editors passed to Ditto (none is used by this version)")
    for column in ("ID", "Enabled", "Server", "Editor", "Last seen"):
        table.add_column(column)
    for server in servers:
        table.add_row(server.id, "yes" if server.enabled else "no", escape(_printable(server.summary())),
                      escape(_printable(server.editor)), server.last_seen)
    console.print(table)


@acp_servers.command('enable')
@click.argument('server')
@pass_context
def acp_servers_enable(ctx: FrameworkContext, server: str):
    """Enable a recorded editor MCP server (by ID or name): your consent for a later version that connects to it"""
    _acp_server_switch(ctx, server, True)


@acp_servers.command('disable')
@click.argument('server')
@pass_context
def acp_servers_disable(ctx: FrameworkContext, server: str):
    """Disable a recorded editor MCP server (by ID or name)"""
    _acp_server_switch(ctx, server, False)


def _acp_server_switch(ctx: FrameworkContext, key: str, enabled: bool) -> None:
    changed = _editor_servers(ctx).set_enabled(key, enabled)
    if changed is None:
        console.print(f"[red]No recorded editor MCP server '{escape(_printable(key))}' (see 'llm-cli acp servers "
                      "list').[/red]")
        sys.exit(1)
    state = "enabled" if enabled else "disabled"
    console.print(f"[green]{escape(_printable(changed.name))} ({changed.id}) {state}.[/green] This version connects "
                  "to no editor MCP server either way.")


# Named MCP tokens: created, changed and revoked only by a person at a terminal, never by a tool.

def _stdout_is_terminal() -> bool:
    try:
        return sys.stdout.isatty()
    except (AttributeError, ValueError):
        return False


def _at_a_terminal(action: str, *, shows_token: bool = False) -> None:
    """Piped input (an agent's shell) is refused, and a token is printed only to a terminal, never into a pipe."""
    if not (_interactive() and (not shows_token or _stdout_is_terminal())):
        where = "stdin and stdout" if shows_token else "stdin"
        Console(stderr=True).print(f"[red]{action} needs a person at a terminal ({where}); it is refused "
                                   "here.[/red]")
        sys.exit(1)


def _token_store(registry):
    from orchestrator.tools.mcp_tokens import TokenStoreError
    if registry.tokens is None:
        Console(stderr=True).print("[red]The MCP token store is not available.[/red]")
        sys.exit(1)
    try:
        registry.tokens.list()  # a damaged or unreadable store is reported before anything else
    except TokenStoreError as e:
        Console(stderr=True).print(f"[red]{escape(str(e))}[/red]")
        sys.exit(1)
    return registry.tokens


def _audit_problem(problem: Optional[str]) -> None:
    if problem:
        Console(stderr=True).print(f"[yellow]Done, but the audit log could not record it: {escape(problem)}[/yellow]")


def _audit_person(registry, event: str, arguments: dict) -> None:
    """A person's change to who may call the tools, in the audit log (actor cli). Names only, never a token."""
    from orchestrator.tools.mcp_tokens import person_change
    _audit_problem(person_change(registry, "cli", event, arguments))


def _policy_summary(policy) -> str:
    from orchestrator.tools.mcp_tokens import policy_summary
    return policy_summary(policy)


def _show_new_token(name: str, token: str, what: str) -> None:
    click.echo(f"{what} for '{name}' (shown only now; the framework keeps only its hash):\n")
    click.echo(token)
    click.echo("\nOver HTTP the client sends 'Authorization: Bearer <token>'. Over stdio, put it into the client's "
               "server entry as the environment variable LCF_MCP_TOKEN.")


@mcp.group('token')
def mcp_token():
    """Named tokens for MCP clients (HTTP, or stdio with LCF_MCP_TOKEN), each with its own permissions"""
    pass


@mcp_token.command('add')
@click.argument('name')
@click.option('--policy-from', 'policy_from',
              help="Start with a copy of another caller's permissions: mcp (local stdio clients), ditto, or a "
                   "token name (mcp:NAME is always a token). Default: read only")
@click.option('--link', type=click.Choice(['ditto']),
              help="Use Ditto's permissions by reference; a change to Ditto's applies at once")
@pass_context
def mcp_token_add(ctx: FrameworkContext, name: str, policy_from: Optional[str], link: Optional[str]):
    """Create a token; it can only read until you allow more (tools permissions --token NAME)"""
    from orchestrator.tools.mcp_tokens import TokenStoreError, UnknownCaller, add_token
    _at_a_terminal("Creating an MCP token", shows_token=True)
    registry = _tool_registry(ctx)
    tokens = _token_store(registry)
    if policy_from and link:
        console.print("[red]Use either --policy-from or --link.[/red]")
        sys.exit(2)
    # --policy-from: "mcp:<name>" (a token's audit actor) is always a token, also one named like a caller ("mcp",
    # "ditto"); a copy, so later changes of the source do not apply (mcp_tokens.copied_policy).
    try:
        token, problem = add_token(registry, name, "cli", policy_from=policy_from, link=link)
    except UnknownCaller as e:
        console.print(f"[red]{escape(str(e))}[/red]")
        sys.exit(2)
    except TokenStoreError as e:
        console.print(f"[red]{escape(str(e))}[/red]")
        sys.exit(1)
    _audit_problem(problem)
    _show_new_token(name, token, "Token")
    if link:
        click.echo(f"It uses {link}'s permissions; changes to them apply to it at once.")
    else:
        click.echo(f"Permissions: {_policy_summary(tokens.get(name).policy)}. Change them with "
                   f"'llm-cli tools permissions --token {name}'.")


@mcp_token.command('list')
@pass_context
def mcp_token_list(ctx: FrameworkContext):
    """List the tokens (names and permissions; tokens themselves are never shown again)"""
    tokens = _token_store(_tool_registry(ctx))
    records = tokens.list()
    if not records:
        console.print("No MCP tokens. Create one with 'llm-cli mcp token add NAME'.")
        return
    table = Table(title="MCP tokens")
    for column in ("Name", "Audit actor", "Permissions", "Tool set", "Created", "Rotated"):
        table.add_column(column)
    for record in records:
        permissions = f"linked to {record.link}" if record.link else _policy_summary(record.policy)
        table.add_row(record.name, f"mcp:{record.name}", permissions, _token_tool_set_text(record), record.created,
                      record.rotated or "-")
    console.print(table)


def _token_tool_set_text(record) -> str:
    """A token's tool set in the list: its own choice, or the launch line's (shown as 'all' here)."""
    text = record.tool_set or "all"
    return text + (", follows the open window" if record.follow_window else "")


@mcp_token.command('set')
@click.argument('name')
@click.option('--tool-set', 'tool_set', default=None, metavar='SET',
              help="The tool set this token's client lists ('all': every tool its permissions list; "
                   "'llm-cli tools sets list')")
@click.option('--follow-window/--no-follow-window', 'follow_window', default=None,
              help="Whether its client lists the set of the framework window you have open (e.g. the module wizard)")
@pass_context
def mcp_token_set(ctx: FrameworkContext, name: str, tool_set: Optional[str], follow_window: Optional[bool]):
    """Choose a token's tool set and whether its client follows the open window"""
    from orchestrator.tools.mcp_tokens import TokenStoreError, set_token_tool_set
    _at_a_terminal("Choosing a token's tool set")
    if tool_set is None and follow_window is None:
        console.print("[red]Name --tool-set SET, --follow-window or --no-follow-window.[/red]")
        sys.exit(2)
    registry = _tool_registry(ctx)
    tokens = _token_store(registry)
    record = tokens.get(name)
    if record is None:
        console.print(f"[red]There is no token named '{escape(name)}'.[/red]")
        sys.exit(1)
    chosen = record.tool_set if tool_set is None else tool_set
    try:
        problem = set_token_tool_set(registry, name, chosen, "cli", follow_window=follow_window)
    except TokenStoreError as e:
        console.print(f"[red]{escape(str(e))}[/red]")
        sys.exit(1)
    _audit_problem(problem)
    console.print(f"[green]Token '{escape(name)}': tool set {escape(_token_tool_set_text(tokens.get(name)))}. "
                  "A client that acts on list_changed sees it at once, any other at its next start.[/green]")


@mcp_token.command('rotate')
@click.argument('name')
@pass_context
def mcp_token_rotate(ctx: FrameworkContext, name: str):
    """Replace a token; the old one stops working at once, the permissions stay"""
    from orchestrator.tools.mcp_tokens import TokenStoreError
    _at_a_terminal("Rotating an MCP token", shows_token=True)
    registry = _tool_registry(ctx)
    try:
        token = _token_store(registry).rotate(name)
    except TokenStoreError as e:
        console.print(f"[red]{escape(str(e))}[/red]")
        sys.exit(1)
    _audit_person(registry, "mcp_token.rotate", {"token": name})
    _show_new_token(name, token, "New token")


@mcp_token.command('revoke')
@click.argument('name')
@pass_context
def mcp_token_revoke(ctx: FrameworkContext, name: str):
    """Delete a token and its permissions; its client loses access at once"""
    from orchestrator.tools.mcp_tokens import TokenStoreError, revoke_token
    _at_a_terminal("Revoking an MCP token")
    registry = _tool_registry(ctx)
    tokens = _token_store(registry)
    if tokens.get(name) is None:
        console.print(f"[red]There is no token named '{escape(name)}'.[/red]")
        sys.exit(1)
    if not click.confirm(f"Revoke the token '{name}'? Its client loses access at once.", default=False):
        return
    try:  # the token, its permissions and its standing approvals, as the GUI does (mcp_tokens.revoke_token)
        result = revoke_token(registry, name, "cli")
    except TokenStoreError as e:
        console.print(f"[red]{escape(str(e))}[/red]")
        sys.exit(1)
    _audit_problem(result.audit_problem)
    if result.grants_problem:  # a new token of the same name would not inherit them (they name its creation time)
        console.print(f"[yellow]Its standing approvals could not be removed ({escape(result.grants_problem)}); they "
                      "no longer apply.[/yellow]")
    console.print(f"[green]Token '{escape(name)}', its permissions and its standing approvals are deleted.[/green]")


def _token_permissions(registry, name: str, reset: bool) -> None:
    """`tools permissions --token NAME`: the same questions, saved as that token's own permissions."""
    from orchestrator.tools.mcp_tokens import ACTOR_PREFIX, TokenStoreError, read_only_policy, set_token_policy
    _at_a_terminal("Changing a token's permissions")
    tokens = _token_store(registry)
    record = tokens.get(name)
    if record is None:
        console.print(f"[red]There is no token named '{escape(name)}' ('llm-cli mcp token list').[/red]")
        sys.exit(1)
    before = registry.policy(ACTOR_PREFIX + name)
    if record.link and not click.confirm(f"The token '{name}' uses {record.link}'s permissions. Give it its own "
                                         "instead?", default=False):
        return
    # --reset: a new token again (read only, not configured), as the GUI's "Back to read only" (reset_token_policy)
    policy = read_only_policy() if reset else _ask_tool_policy(registry, before,
                                                               shown_for=ACTOR_PREFIX + name)
    try:
        problem = set_token_policy(registry, name, policy, "cli")
    except TokenStoreError as e:
        console.print(f"[red]{escape(str(e))}[/red]")
        sys.exit(1)
    _audit_problem(problem)
    console.print(f"[green]Token '{escape(name)}': {escape(_policy_summary(policy))}[/green]")


@cli.group()
def deploy():
    """Manage deployments and artifacts"""
    pass

def _output_dir(ctx: FrameworkContext) -> Path:
    """The configured output folder (relative paths: the installation), as builds and the GUI use it."""
    ctx.require_framework()
    fm = ctx.manager
    return fm.resolve_path(fm.config.get("output_dir", "output"))


@deploy.command('list-artifacts')
@pass_context
def list_artifacts(ctx: FrameworkContext):
    """List finished builds (from their manifests): in the output folder, in the framework's build folder (not
    saved yet; 'llm-cli build save' saves one) and in folders you saved them to."""
    from orchestrator.Core.artifact_output import WHERE_TEXT, list_artifacts as listed_artifacts
    output_dir = _output_dir(ctx)
    builds = listed_artifacts(ctx.framework_manager)
    if not builds:
        console.print(f"[yellow]No finished builds in {escape(str(output_dir))} or the framework's build folder."
                      "[/yellow]")
        return

    table = Table(title=f"Finished builds (output folder: {escape(str(output_dir))})")
    table.add_column("Folder", style="bold yellow")
    table.add_column("Where")
    table.add_column("Model")
    table.add_column("Format", style="cyan")
    table.add_column("Quantization")
    table.add_column("Board")
    table.add_column("Size (MB)", justify="right")
    table.add_column("Full path", overflow="fold")
    for item in builds:
        info, folder = item.info, item.path
        size_mb = sum(f.stat().st_size for f in folder.glob('**/*') if f.is_file()) / (1024 * 1024)
        table.add_row(escape(item.label.split(":", 1)[1]), WHERE_TEXT.get(item.where, item.where),
                      escape(str(info.get("model") or info.get("model_source") or "?")),
                      escape(str(info.get("format") or "?")), escape(str(info.get("quantization") or "-")),
                      escape(str(info.get("board") or "-")), f"{size_mb:.2f}", escape(str(folder)))
    console.print(table)

@deploy.command('package')
@click.argument('artifact_name')
@click.option('--profile', required=True, help="Target Hardware Profile (from targets/profiles)")
@click.option('--docker/--no-docker', default=False, help="Include Docker images (Air-Gap); deploy.sh refuses them "
              "on a board below 2 GB of memory")
@click.option('--runtime/--no-runtime', default=True, show_default=True, help="For a .rkllm model: bring Rockchip's "
              "RKLLM runtime of the model's line along; deploy.sh puts it into a folder of its own and leaves the "
              "board's runtimes alone")
@pass_context
def create_package(ctx: FrameworkContext, artifact_name, profile, docker, runtime):
    """
    Create a deployment ZIP package.
    Includes artifact, generated deploy.sh, checksums, for a .rkllm model its RKLLM runtime, and optional Docker images.
    """
    ctx.require_framework()
    dep_mgr = ctx.deployment_manager
    if not dep_mgr:
        console.print("[red]Deployment Manager not loaded.[/red]")
        sys.exit(1)
        
    output_dir = _output_dir(ctx)
    # A folder from 'deploy list-artifacts' (relative to the output folder or the framework's build folder) or any
    # existing path; the same core step as the GUI's "Create package only..." (make_package).
    from orchestrator.Core.deployment_manager import DeployError, make_package
    try:
        with console.status(f"Generiere Paket für {artifact_name}...", spinner="dots"):
            pkg_path = make_package(dep_mgr, ctx.framework_manager, artifact_name, profile, docker, output_dir,
                                    runtime=runtime)
    except DeployError as e:
        console.print(f"[bold red]Package generation failed: {escape(str(e))}[/bold red]")
        if e.next:
            console.print(escape(e.next))
        sys.exit(1)
    console.print(f"[bold green]Package created successfully![/bold green]")
    console.print(f"Path: {pkg_path}")
    if docker:  # the board decides by its own memory (Core/docker_offer.py)
        console.print("deploy.sh measures the board's memory before it loads an image: below 2 GB it stops (no "
                      "Docker there), from 2 to under 4 GB it notes that memory is tight. Docker is never "
                      "recommended on a board; the model runs bare metal without it.")


# `--password` without a value: asked with hidden input. A value on the command line still works for scripts, but
# every user sees it in the process list, and it stays in the shell history.
ASK_PASSWORD = "\0ask"


def device_password_options(what: str):
    """--password [VALUE] and --password-stdin of the three commands that log in to a device once with a password."""
    def add(command):
        command = click.option('--password-stdin', 'password_stdin', is_flag=True,
                               help="Read the password from standard input (one line, e.g. piped from a password "
                                    "manager)")(command)
        return click.option('--password', default=None, is_flag=False, flag_value=ASK_PASSWORD, metavar='[VALUE]',
                            help=f"{what}: used once to install the framework's SSH key, never stored. Without a "
                                 "value it is asked with hidden input; a value here is deprecated (visible in the "
                                 "process list and your shell history)")(command)
    return add


def _device_password(password: Optional[str], from_stdin: bool, ask_when_omitted: bool = False) -> Optional[str]:
    """The one-time device password, or None (the framework's key logs in). Asked with hidden input for --password
    without a value (and, with ask_when_omitted, on a terminal when nothing was given); one line of a piped stdin
    for --password-stdin; a value on the command line still works but warns."""
    if from_stdin:
        if password is not None:
            raise click.UsageError("Use either --password or --password-stdin, not both.")
        if _interactive():
            raise click.UsageError("--password-stdin reads the password from a pipe; on a terminal use --password "
                                   "without a value (it is asked with hidden input).")
        line = sys.stdin.readline().rstrip("\r\n")
        if not line:
            raise click.UsageError("No password on standard input.")
        return line
    if password == ASK_PASSWORD:
        return click.prompt("Password", hide_input=True)
    if password is None:
        if ask_when_omitted and _interactive():
            return click.prompt("Password (Enter if the framework key is already installed)",
                                default="", hide_input=True, show_default=False) or None
        return None
    _say("The password is visible in the process list and your shell history; use --password without a value or "
         "--password-stdin.", err=True, fg="yellow")
    return password


@deploy.command('run')
@click.argument('package_path', type=click.Path(exists=True))
@click.option('--host', '--ip', 'host', required=True,
              help="Address or host name of the device, e.g. 192.168.1.50 or myboard.local (--ip is the old name)")
@click.option('--user', required=True, help="Target Username")
@click.option('--port', default=22, show_default=True, type=int)
@device_password_options("Only for the first connection (asked when omitted on a terminal)")
@click.option('--trust-fingerprint', default=None,
              help="Trust a new device non-interactively if its host key has this SHA256 fingerprint")
@click.option('--label', default=None, help="Your name for the device (shown to you and to AI tools; default: the "
              "label it already has, or its address)")
@click.option('--wait', 'wait_seconds', default=300, show_default=True, type=click.IntRange(0, 86400),
              help="When the network drops during the deploy (a Wi-Fi board), wait this many seconds for the board "
                   "to answer again; the upload then continues where it stopped")
@pass_context
def run_deploy(ctx: FrameworkContext, package_path, host, user, port, password, password_stdin, trust_fingerprint,
               label, wait_seconds):
    """
    Upload and execute a deployment package on the target (its address or host name).
    """
    from orchestrator.remote import reasons
    from orchestrator.remote.address import valid_host
    from orchestrator.utils import ssh_trust
    if not valid_host(host):
        raise click.UsageError("--host takes an address or a host name, e.g. 192.168.1.50, fe80::1 (no brackets) or "
                               "myboard.local")
    password = _device_password(password, password_stdin)  # read before any question: stdin may be the pipe
    ctx.require_framework()
    dep_mgr = ctx.deployment_manager
    if not dep_mgr:
        console.print("[red]Deployment Manager not loaded.[/red]")
        sys.exit(1)

    # Trust on first use, never silently (the one decision of remote/pairing.py first_use).
    from orchestrator.remote.address import Endpoint
    from orchestrator.remote.trust import KeyCheck
    try:
        status, key = dep_mgr.host_key_status(host, port)
    except Exception as e:
        _unreachable(ctx, host, port, e, step="deploy")
    store = _deploy_trust_store(ctx, dep_mgr) if status == "unknown" else None   # a store only to trust a key
    outcome = _first_use(ctx, store, KeyCheck.of(Endpoint(host, port), key, status), trust_fingerprint,
                         nothing="deployed", writer=_deploy_trust_writer(ctx, dep_mgr, store))
    if outcome.verdict == "changed":
        _note_reach(ctx, host, port, "deploy", reasons.HOST_KEY_CHANGED)
        _print_reason(ctx, reasons.HOST_KEY_CHANGED, host, port)
        console.print(f"[bold red]{escape(str(ssh_trust.HostKeyChanged(host, port)))}[/bold red]")
        sys.exit(1)
    if password is None and not password_stdin:
        password = _device_password(None, False, ask_when_omitted=True)

    import threading
    from orchestrator.remote.session import CancelToken, KeyOnly, OneTimePassword
    from orchestrator.runtime.device.person_steps import deploy_build
    stop = threading.Event()
    # The one deploy of a build (person_steps.deploy_build, also the Deployment tab's): the package as it is, the
    # deploy (Ctrl+C is its cancel, _ctrl_c_cancels), then, trusted by you and logged in to with the framework's key,
    # the board's record, so AI tools may name it (deploy_to_device).
    with _ctrl_c_cancels(stop), console.status(f"Deploying to {user}@{host}...", spinner="earth") as shown:
        done = deploy_build(ctx.framework_manager, dep_mgr, Endpoint(host, port), user, package=Path(package_path),
                            credentials=OneTimePassword(password) if password else KeyOnly(), label=label,
                            wait=wait_seconds, on_event=lambda event: shown.update(_deploy_event_text(ctx, event, host)),
                            cancel=CancelToken(check=stop.is_set), key=key, bind_key=False, via="cli", actor="cli",
                            state_dir=lambda: _state_dir(ctx), audit=lambda: _device_audit(ctx, _state_dir(ctx)),
                            # a password deploy offers the key tiers as a scan does (the terminal's questions), the
                            # first one to a board paired by code or probe kit the framework's own account
                            chooser=_tier_chooser(ctx), mode=_framework_mode(ctx))
    if done.package_error is not None:  # refused before the upload (a Docker package for a board below 2 GB)
        _say_error(done.package_error)   # the facts, then its "Next:" line (the catalogue's step)
        sys.exit(1)
    result = done.result

    if result.success:
        console.print("[bold green]✅ Deployment Execution Successful![/bold green]")
        if result.resumed:
            console.print(f"The network dropped {result.resumed} time(s); the deploy waited {result.waited_s:.0f} s "
                          "for the board and continued where it stopped.")
        for note in result.notes:  # e.g. an old container on the board that only you remove
            console.print(f"[yellow]{escape(note)}[/yellow]")
        _say_trusted(done.device)
    else:
        console.print("[bold red]❌ Deployment Failed.[/bold red]")
        if result.code:
            _print_reason(ctx, result.code, host, port)
        if result.reason:
            console.print(escape(result.reason))
        for line in result.output[-20:]:
            console.print(f"  [dim]{escape(line)}[/dim]")
        sys.exit(1)


def _deploy_trust_store(ctx: FrameworkContext, dep_mgr):
    """The known_hosts the deploy logs in with (the deployment manager's folder; else the command's)."""
    from orchestrator.remote.trust import TrustStore
    make = getattr(dep_mgr, "trust_store", None)
    return make() if callable(make) else TrustStore(_state_dir(ctx))


def _deploy_trust_writer(ctx: FrameworkContext, dep_mgr, store):
    """The deploy's writer of a key the person trusted: the deployment manager's trust_host with the CLI's
    PersonChannel (its audit log), so the deploy reads and trusts a key through its manager (host_key_status,
    trust_host); None for a manager without it (the key is then stored by pairing.trust_presented_key directly)."""
    if not callable(getattr(dep_mgr, "trust_host", None)) or store is None:
        return None
    from orchestrator.remote import pairing
    person = pairing.PersonChannel("cli", audit=lambda: _device_audit(ctx, store.state_dir), actor="cli")
    return lambda _store, endpoint, key, pinned: dep_mgr.trust_host(endpoint.host, key, endpoint.port, person=person,
                                                                    pinned=pinned)


def _first_use(ctx: Optional[FrameworkContext], store, check, trust_fingerprint: Optional[str], *, nothing: str,
               writer=None):
    """The CLI's prompt for trust on first use (remote/pairing.py first_use decides): an unknown key is shown with its
    fingerprint and trusted when it has --trust-fingerprint or the person says yes at a terminal ("No" is the default);
    the trust is written to the audit log (`writer`: who stores it, the deploy's manager). Exits when it is refused;
    returns the decision (known, trusted, changed)."""
    from orchestrator.remote import pairing
    if check.status == "unknown":
        console.print(f"New device {escape(check.endpoint.host)}:{check.endpoint.port} - {escape(check.key_type)} "
                      f"{check.fingerprint}")

    def ask(_check) -> bool:
        return _interactive() and click.confirm(
            "Compare with 'ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub' on the device. Trust it?", default=False)

    audit = (lambda: _device_audit(ctx, store.state_dir)) if ctx is not None else None
    outcome = pairing.first_use(store, check, ask=ask, preset_fingerprint=trust_fingerprint, via="cli", audit=audit,
                                actor="cli", writer=writer)
    if outcome.verdict == "mismatch":
        console.print("[red]The fingerprint does not match --trust-fingerprint.[/red]")
        sys.exit(1)
    if outcome.verdict == "declined":
        console.print(f"[red]Device not trusted; nothing was {nothing}.[/red]")
        sys.exit(1)
    return outcome


class _ctrl_c_cancels:
    """While a deploy runs, Ctrl+C sets `stop` (the deploy's own cancel) instead of ending the CLI at once: the wait
    for the board ends, and the result says what happened on the board (deploy.sh started or not). A second Ctrl+C
    stops at once. Without a main thread to catch the signal, Ctrl+C keeps its usual meaning."""

    def __init__(self, stop):
        self.stop, self.before, self.installed = stop, None, False

    def _caught(self, _signum, _frame) -> None:
        if self.stop.is_set():
            raise KeyboardInterrupt
        self.stop.set()

    def __enter__(self):
        import signal
        try:
            self.before = signal.signal(signal.SIGINT, self._caught)
            self.installed = True
        except ValueError:  # not the main thread
            pass
        return self

    def __exit__(self, *exc) -> bool:
        import signal
        if self.installed:
            signal.signal(signal.SIGINT, self.before if self.before is not None else signal.default_int_handler)
        return False


def _kv_text(ctx: Optional[FrameworkContext], choice) -> str:
    """The KV-cache type of a board's server and why (DeploySettings.kv_choice), in the configured language."""
    from orchestrator.utils.localization import ui_text
    lang = _config_language(ctx)
    if not choice.automatic:
        return ui_text("device.kv.chosen", lang, kind=choice.kind)
    why = ui_text(f"device.kv.why_{choice.why}", lang, free=choice.free_gib)
    return ui_text("device.kv.auto", lang, kind=choice.kind, why=why)


def _config_language(ctx: Optional[FrameworkContext]) -> Optional[str]:
    """The interface language of the settings (en/de), read without booting the framework; else the default."""
    try:
        value = _settings(ctx)[0].get("language") if ctx is not None else None
    except Exception:  # noqa: BLE001 - a broken setting never stops a deploy's message
        value = None
    return value if value in ("en", "de") else None


def _print_reason(ctx: Optional[FrameworkContext], code: str, host: str, port: int) -> None:
    """Why the board cannot be reached or logged in to, and what to do about it (eighth round N6)."""
    from orchestrator.remote import reasons
    lang = _config_language(ctx)
    console.print(f"[red]{escape(reasons.person_title(code, lang, address=host, port=port))}[/red] ({code})")
    console.print(escape(reasons.person_next(code, lang, address=host, port=port)))


def _note_reach(ctx: Optional[FrameworkContext], host: str, port: int, step: str, code: str,
                device_id: str = "", state_dir: Optional[Path] = None) -> None:
    """Records for Mojo what this contact with a trusted board found (W1: Mojo reads it instead of contacting the
    board): a reason code keeps the problem, "" (the board was reached and logged in to) ends it. `state_dir`: the
    state folder the command works in (else the context's). Never fails (trusted.record_reach)."""
    if not step:
        return
    from orchestrator.remote.address import Endpoint
    from orchestrator.runtime.device.trusted import record_reach
    try:
        folder = state_dir or (_state_dir(ctx) if ctx is not None else _default_state_dir())
    except Exception:  # noqa: BLE001 - bookkeeping never changes what the command does
        return
    record_reach(folder, step, code, device_id=device_id, endpoint=Endpoint(host, port))


def _default_state_dir() -> Path:
    from orchestrator.runtime.profile import default_state_dir
    return default_state_dir()


def _unreachable(ctx: Optional[FrameworkContext], host: str, port: int, error: BaseException,
                 doing: str = "reach", step: str = "", device_id: str = "", state_dir: Optional[Path] = None) -> None:
    """Exits after a failed connection or login: its reason code with the next step when it has one (recorded for
    Mojo with the board, in `state_dir`, when `step` names the contact)."""
    from orchestrator.remote import reasons
    code = reasons.reach_code(error)
    if code:
        _note_reach(ctx, host, port, step, code, device_id, state_dir)
        _print_reason(ctx, code, host, port)
        if code == reasons.LOCAL_PROBLEM:   # this computer's own words: which file, and why
            console.print(escape(str(error)))
    else:
        console.print(f"[red]Could not {doing} {escape(host)}:{port}: {escape(str(error))}[/red]")
    sys.exit(1)


def _deploy_event_text(ctx: FrameworkContext, event, host: str) -> str:
    """The console line of a running deploy: the upload's progress, or the wait for the board (N5), with the key that
    cancels a wait (remote/text.py event_text)."""
    from orchestrator.remote.text import event_text
    text = event_text(event, host, _config_language(ctx))
    return escape(text + " (Ctrl+C)" if event.kind == "waiting" else text)


def _device_audit(ctx: Optional[FrameworkContext], state_dir: Path):
    """The tool audit log for a person's device decisions, also when the framework is not booted (scan --device): the
    one opener the GUI uses too (person_steps.device_audit)."""
    from orchestrator.runtime.device.person_steps import device_audit
    fm = ctx.framework_manager if ctx is not None and ctx._initialized else None
    return device_audit(fm, state_dir)


def _remember_device(ctx: FrameworkContext, host: str, port: int, user: str, key, *, paired: bool,
                     label: Optional[str] = None):
    """Writes the trusted device's record (MCP design 2.7: only the GUI and the CLI write one, after the person
    trusted the device's host key and the framework logged in to it) and audits it."""
    from orchestrator.runtime.device.trusted import record_trusted_device
    state_dir = _state_dir(ctx)
    device = record_trusted_device(state_dir, host, port, user, key, via="cli", paired=paired, label=label,
                                   audit=_device_audit(ctx, state_dir), actor="cli")
    _say_trusted(device)
    return device


def _say_trusted(device) -> None:
    if device is not None:
        console.print(f"Trusted device {device.device_id} ({escape(device.label)}): AI tools may deploy to it with "
                      "your confirmation (llm-cli deploy devices list).")


@deploy.group('devices')
def deploy_devices():
    """Devices you trusted and paired: the only devices AI tools may deploy to (each deploy is still confirmed)"""
    pass


@deploy_devices.command('list')
@click.option('--json', 'as_json', is_flag=True, help='Machine-readable output')
@pass_context
def deploy_devices_list(ctx: FrameworkContext, as_json: bool):
    """List the trusted devices with their host key and whether the key is still the trusted one"""
    from orchestrator.runtime.device.person_steps import trusted_rows
    rows = trusted_rows(_state_dir(ctx))
    if as_json:
        click.echo(json.dumps(rows, indent=2, sort_keys=True))
        return
    if not rows:
        console.print("No trusted device yet: 'llm-cli deploy run', 'llm-cli scan --device' or the GUI's Deployment "
                      "window adds one after you confirmed its host key; 'llm-cli deploy devices add' adds a device "
                      "you trusted before.")
        return
    table = Table(title="Trusted devices")
    for column in ("Device", "Label", "Address", "User", "Host key", "Paired", "Key tier", "Last deploy"):
        table.add_column(column)
    mode = _framework_mode(ctx)
    for r in rows:
        state = {"known": "trusted", "changed": "[red]CHANGED in known_hosts[/red]",
                 "unknown": "[yellow]not in known_hosts[/yellow]"}[r["host_key"]]
        last_deploy = r["last_deploy"] or {}   # may hold only a recorded contact for Mojo: then no deploy is shown
        table.add_row(r["device_id"], escape(r["label"]), escape(r["address"]), escape(r["user"]),
                      f"{escape(r['key_type'])} {r['fingerprint']} ({state})", "yes" if r["paired"] else "no",
                      _tier_cell(r.get("key_tier", ""), mode),
                      escape(f"{last_deploy.get('at')} ({'ok' if last_deploy.get('ok') else 'failed'})")
                      if last_deploy.get("at") else "-")
    console.print(table)


def _tier_cell(tier: str, mode: str = "private") -> str:
    """The key tier of a board for the device lists (`deploy devices list`, `device list`): the weaker ones marked,
    and in enterprise `mode` the ones it refuses to use (remote/key_tiers.py)."""
    from orchestrator.remote.key_tiers import allowed, is_weaker
    if not tier:
        return "-"
    if not allowed(tier, mode):
        return f"[red]{tier} (refused in enterprise mode)[/red]"
    return f"[yellow]{tier} (weaker)[/yellow]" if is_weaker(tier) else tier


@deploy_devices.command('remove')
@click.argument('device_id')
@pass_context
def deploy_devices_remove(ctx: FrameworkContext, device_id: str):
    """Remove a device's record: AI tools can no longer name it (its known_hosts entry is kept). Then its stored files
    (its probe, deploy settings and measurement) are listed and go only after your yes at a terminal: into the trash
    by default, or for good ("No" keeps them)."""
    from orchestrator.runtime.device.person_steps import remove_trust
    state_dir = _state_dir(ctx)
    if not remove_trust(state_dir, device_id, audit=lambda: _device_audit(ctx, state_dir), actor="cli",
                        channel="framework-cli"):
        console.print(f"[red]No trusted device {escape(device_id)} (llm-cli deploy devices list).[/red]")
        sys.exit(1)
    console.print(f"Device {escape(device_id)} removed from the trusted devices.")
    _remove_board_files_cli(ctx, state_dir, device_id)


def _remove_board_files_cli(ctx: FrameworkContext, state_dir: Path, device_id: str) -> None:
    """The board's stored files after its record went: the exact list, then the person's yes (Deletion and the
    trash); nothing is asked when it has none."""
    from orchestrator.Core.deletion import PlanChanged, size_text
    from orchestrator.runtime.device.person_steps import board_files_plan, remove_board_files
    try:
        plan = board_files_plan(state_dir, device_id)
    except ValueError:
        plan = None
    if plan is None:
        return
    accepted = confirm_deletion(plan, title=f"The stored files of board {device_id} ({len(plan.items)}, "
                                            f"{size_text(plan.total_bytes)})",
                                again=f"llm-cli deploy devices remove {device_id}", verb="Remove")
    if accepted is None:
        console.print("Its stored files stay.")
        return
    trash, audit = _person_trash(ctx, state_dir)
    try:
        result = remove_board_files(state_dir, device_id, accepted, trash=trash, audit=audit)
    except (PlanChanged, PermissionError, RuntimeError) as e:
        console.print(f"[yellow]{escape(str(e))}[/yellow]")
        return
    for name in result.done:
        console.print(f"[green]{'Moved to the trash' if accepted.mode == 'trash' else 'Deleted'}: "
                      f"{escape(name)}[/green]")
    _print_kept(result)


@deploy_devices.command('add')
@click.argument('host')
@click.option('--user', required=True, help="The account on the device that deploys run as")
@click.option('--port', default=22, show_default=True, type=click.IntRange(1, 65535))
@click.option('--label', default=None, help="Your name for the device (default: its profile label or address)")
@pass_context
def deploy_devices_add(ctx: FrameworkContext, host: str, user: str, port: int, label: Optional[str]):
    """Add a device you trusted before (its host key is already in the framework's known_hosts). Needs a terminal:
    you confirm the fingerprint shown; nothing is trusted here that was not trusted before."""
    from orchestrator.runtime.device import person_steps
    from orchestrator.runtime.device.trusted import TrustedDevices
    if not _interactive():
        console.print("[red]'deploy devices add' needs a terminal: you confirm the device's fingerprint yourself."
                      "[/red]")
        sys.exit(1)
    try:
        label = person_steps.check_board_entry(host, user, label)
    except person_steps.BoardStepError as e:
        raise click.UsageError("HOST must be an address or a host name (e.g. 192.168.1.50, fe80::1 without brackets "
                               "or myboard.local) and --user an account name" if e.kind == "host_user" else str(e))
    state_dir = _state_dir(ctx)
    try:
        key, status, fp = person_steps.read_host_key(state_dir, host, port)
    except person_steps.BoardStepError as e:
        if e.kind == "no_paramiko":
            console.print(f"[red]{escape(str(e))}[/red]")
            sys.exit(1)
        _unreachable(ctx, host, port, e.error or e)   # the cause, else the failure's own sentence
    if status != "known":
        console.print(f"[red]{escape(str(person_steps.not_known_error(host, port, status)))}[/red]")
        sys.exit(1)
    console.print(f"{escape(host)}:{port} presents the trusted key {escape(key.get_name())} {fp}.")
    if not click.confirm(f"Allow AI tools to deploy to {user}@{host} (each deploy is still confirmed by you)?",
                         default=False):
        console.print("Nothing was added.")
        return
    device, paired = person_steps.add_trusted_board(state_dir, host, port, user, key, label=label, via="cli",
                                                    audit=_device_audit(ctx, state_dir), actor="cli")
    _say_trusted(device)
    if device is None:
        console.print("[red]The device record could not be written.[/red]")
        sys.exit(1)
    if not paired:
        console.print("[yellow]The framework's SSH key does not log in there yet: pair the device once with "
                      "'llm-cli deploy run' (it asks for the password one time).[/yellow]")
    elif TrustedDevices(state_dir).key_status(device) != "known":
        console.print("[yellow]The trusted key is not in the framework's known_hosts.[/yellow]")


@deploy_devices.command('pair-code')
@click.option('--wait', 'wait', default=3.0, show_default=True, type=click.FloatRange(0.5, 30.0),
              help="Seconds to look for boards that show a pairing code on the local links")
@pass_context
def deploy_devices_pair_code(ctx: FrameworkContext, wait: float):
    """Pair a board whose hardware probe shows a pairing code (8 digits on its console): only over a local link (a
    cable between the computer and the board, the computer's hotspot, the board's WLAN or the own network). You type
    the code yourself; once the board's root step went through, its SSH host keys are pinned without a host-key
    question. Needs a terminal."""
    from orchestrator.remote import pair_pake
    from orchestrator.remote.pairing import PairingRefused
    from orchestrator.runtime.device import person_steps
    from orchestrator.utils.locality import local_links
    from orchestrator.utils.localization import ui_text
    if not _interactive():
        console.print("[red]'deploy devices pair-code' needs a terminal: you type the code the board shows "
                      "yourself.[/red]")
        sys.exit(1)
    links = local_links()
    if not links:
        console.print("[red]This computer has no local link (no private or link-local address): connect it to the "
                      "board by cable, by the computer's hotspot or by the board's WLAN first.[/red]")
        sys.exit(1)
    console.print("Local links: " + ", ".join(f"{escape(link.interface)} {escape(link.address)} ({link.kind})"
                                              for link in links))
    boards = pair_pake.browse(wait, links=links)
    if not boards:
        console.print("[red]No board shows a pairing code on the local links. Start the hardware probe on the board "
                      "with pairing on (its window lasts 10 minutes) and try again.[/red]")
        sys.exit(1)
    for i, board in enumerate(boards, 1):
        console.print(f"  {i}. {escape(board.label)} {escape(board.address)}")
    choice = 1 if len(boards) == 1 else click.prompt("Which board", type=click.IntRange(1, len(boards)), default=1)
    board = boards[choice - 1]
    text = click.prompt("The 8-digit code the board shows", hide_input=True)
    state_dir = _state_dir(ctx)
    console.print(escape(ui_text("boards.pair.pairing", _config_language(ctx), board=board.label)) + "...")
    try:
        paired = person_steps.pair_by_code(state_dir, board, text, signer=_board_signer(ctx), via="cli",
                                           audit=_device_audit(ctx, state_dir))
    except (pair_pake.PakeError, PairingRefused) as e:
        console.print(f"[red]{escape(e.text(_config_language(ctx)))}[/red]")
        sys.exit(1)
    for line in person_steps.paired_by_code_lines(paired, _config_language(ctx)):
        console.print(escape(line))
    _ask_clock_once(ctx, state_dir, paired.done.device_id, board.label)


@deploy_devices.command('edit')
@click.argument('device')
@click.option('--host', default=None,
              help="The board's new address or host name, e.g. 192.168.1.51 or myboard.local (default: it stays)")
@click.option('--port', default=None, type=click.IntRange(1, 65535),
              help="The board's new SSH port (default: it stays)")
@click.option('--key', 'key_text', default=None,
              help="The board's new SSH host key: paste its line, e.g. of /etc/ssh/ssh_host_ed25519_key.pub on the "
                   "board (in quotes; default: the key stays)")
@click.option('--read-key', is_flag=True,
              help="Read the board's new host key from the board at its (new) address instead of pasting it")
@pass_context
def deploy_devices_edit(ctx: FrameworkContext, device: str, host: Optional[str], port: Optional[int],
                        key_text: Optional[str], read_key: bool):
    """Change a trusted board's address (host name or IP address, port) or its SSH host key in the framework's
    known_hosts, e.g. after its address changed or it was reinstalled. Needs a terminal: you compare the old and the
    new fingerprint ("No" is the default); the change is written to the audit log. With a new key the board's data
    (probe, deploy settings, deployed runtime, deploy record, "tested on") moves to its new device ID."""
    from orchestrator.runtime.device import person_steps
    from orchestrator.runtime.device.trusted import TrustedDevices, find_boards
    if key_text is not None and read_key:
        raise click.UsageError("Give either --key or --read-key.")
    if host is None and port is None and key_text is None and not read_key:
        raise click.UsageError("Give the new --host, --port, --key or --read-key.")
    if not _interactive():
        console.print("[red]'deploy devices edit' needs a terminal: you compare the old and the new fingerprint "
                      "yourself.[/red]")
        sys.exit(1)
    state_dir = _state_dir(ctx)
    found = find_boards(TrustedDevices(state_dir), device, by_address=True)
    if len(found) != 1:
        console.print(f"[red]No trusted board {escape(device)} (llm-cli deploy devices list).[/red]" if not found else
                      f"[red]{escape(device)} names several trusted boards "
                      f"({', '.join(d.device_id for d in found)}); give its device ID.[/red]")
        sys.exit(1)
    try:
        change = person_steps.plan_board_change(state_dir, found[0].device_id, host=host, port=port,
                                                key_text=key_text, read_key=read_key)
    except person_steps.BoardStepError as e:
        if e.kind == "unreachable":
            _unreachable(ctx, (host or found[0].host), port or found[0].port, e.error or e,
                         doing="read the key of")
        if e.kind == "address":
            raise click.UsageError("--host takes an address or a host name, e.g. 192.168.1.50, fe80::1 (no brackets) "
                                   "or myboard.local")
        console.print(f"[red]{escape(str(e))}[/red]")
        sys.exit(1)
    except Exception as e:  # noqa: BLE001 - a file of this computer that cannot be read: its reason, no traceback
        _board_change_failed(ctx, host or found[0].host, port or found[0].port, e)
    for line in person_steps.change_lines(change):
        console.print(escape(line))
    if not click.confirm(person_steps.CHANGE_QUESTION, default=False):
        console.print("Nothing was changed.")
        return
    output_dirs = []
    if change.plan.key_changed:   # where the board's "tested on" records are (P6: they move with its data)
        from types import SimpleNamespace
        from orchestrator.Core.artifact_output import artifact_folders
        try:
            config, resolve = _settings(ctx)
        except Exception as e:  # noqa: BLE001 - settings that cannot be read: nothing changed yet, the reason
            _board_change_failed(ctx, change.plan.new.host, change.plan.new.port, e, settings=True)
        try:
            output_dirs = artifact_folders(SimpleNamespace(config=config, resolve_path=resolve))
        except Exception:  # noqa: BLE001 - no output folder: there are no build records to move
            output_dirs = []
    try:
        moved, paired = person_steps.change_board(state_dir, change, via="cli",
                                                  audit=lambda: _device_audit(ctx, state_dir), actor="cli",
                                                  output_dirs=output_dirs)
    except person_steps.BoardStepError as e:
        console.print(f"[red]{escape(str(e))}[/red]")
        sys.exit(1)
    except Exception as e:  # noqa: BLE001 - known_hosts held by another process (LockTimeout), a file of this computer
        _board_change_failed(ctx, change.plan.new.host, change.plan.new.port, e)
    for line in person_steps.moved_lines(change):
        console.print(escape(line))
    plan = change.plan
    if moved is None:
        console.print("[red]The framework's known_hosts holds the change, but the board's record could not be "
                      "written: add the board again with 'llm-cli deploy devices add'.[/red]")
        sys.exit(1)
    console.print(f"Board {moved.device_id} ({escape(moved.label)}): {escape(plan.new.display)}, host key "
                  f"{escape(plan.new_key_type)} {plan.new_fingerprint}.")
    if plan.key_changed:   # as the Boards window says it (boards.edit.probe_again): the moved probe may be old
        console.print("If the board was set up anew, probe it again ('llm-cli scan --device') so its stored system is "
                      "current.")
    if plan.key_changed and not paired:
        console.print("[yellow]The framework's SSH key does not log in there yet: pair the board once with "
                      "'llm-cli deploy run' (it asks for the password one time).[/yellow]")


def _board_change_failed(ctx: FrameworkContext, host: str, port: int, error: BaseException, *,
                         settings: bool = False) -> None:
    """`deploy devices edit` stopped by something on this computer, not the board: the plain reason (_print_reason,
    local_problem) and what failed, never a traceback; exit code 1. `settings`: the framework's settings could not be
    read after the person said yes (nothing was changed yet). A LockTimeout is known_hosts held by another process
    of the framework (change_board undid its data move: nothing was changed)."""
    from orchestrator.remote import reasons
    from orchestrator.utils.file_lock import LockTimeout
    _print_reason(ctx, reasons.LOCAL_PROBLEM, host, port)
    if settings:
        console.print(f"The framework's settings could not be read ({escape(str(error))}); nothing was changed. "
                      "'llm-cli config show' shows them; fix them, then try again.")
    elif isinstance(error, LockTimeout):
        console.print("The framework's known_hosts is being changed by another part of the framework (the GUI, "
                      "another llm-cli command or an MCP server); nothing was changed. Try again when it has "
                      "finished.")
    elif isinstance(error, OSError):
        console.print(f"What failed on this computer: {escape(reasons.local_detail(error))}. "
                      "'llm-cli deploy devices list' shows the board's record now.")
    else:
        console.print(f"The change stopped: {escape(str(error) or error.__class__.__name__)}. 'llm-cli deploy "
                      "devices list' shows the board's record now.")
    sys.exit(1)


# --- the framework's own OpenSSH settings (DESIGN round 25 Q4) ---------------------------------------------------

@deploy.group('ssh-config', invoke_without_command=True)
@click.pass_context
def deploy_ssh_config(click_ctx):
    """The framework's own OpenSSH settings: every OpenSSH call reads this file instead of ~/.ssh/config (show, edit or
    import a board's settings, such as a ProxyJump)"""
    if click_ctx.invoked_subcommand is None:
        click_ctx.invoke(deploy_ssh_config_show)


@deploy_ssh_config.command('show')
@pass_context
def deploy_ssh_config_show(ctx: FrameworkContext):
    """Show the framework's own OpenSSH settings file and what it holds"""
    from orchestrator.runtime.device import person_steps
    try:
        path, text = person_steps.ssh_settings(_state_dir(ctx))
    except OSError as e:
        from orchestrator.remote import reasons
        console.print(f"[red]The framework's SSH settings cannot be read: {escape(reasons.local_detail(e))}.[/red]")
        sys.exit(1)
    console.print(f"The framework's own SSH settings ({escape(str(path))}); OpenSSH reads neither ~/.ssh/config nor "
                  "/etc/ssh/ssh_config:")
    console.print(escape(text.rstrip("\n")) if text.strip() else "(empty)")


def _ssh_block_change(ctx: FrameworkContext, host: str, lines) -> None:
    """The person's change of `host`'s block (deploy ssh-config edit and import): the block now and after, every
    refused line with its reason (nothing written), what a ProxyJump or ProxyCommand does and its own question, then
    the question to write it ("No" is the default each time)."""
    from orchestrator.runtime.device import person_steps
    state_dir = _state_dir(ctx)
    try:
        plan = person_steps.plan_ssh_block(state_dir, host, lines)
    except person_steps.BoardStepError as e:
        raise click.UsageError(str(e))
    except OSError as e:
        from orchestrator.remote import reasons
        console.print(f"[red]The framework's SSH settings cannot be read: {escape(reasons.local_detail(e))}.[/red]")
        sys.exit(1)
    for line in person_steps.ssh_block_lines(plan):
        console.print(escape(line))
    if plan.refused:
        console.print("[red]Nothing was changed: the framework never uses these lines (its own trust settings stay "
                      "on OpenSSH's command line).[/red]")
        sys.exit(1)
    if plan.unchanged and not plan.pending_yes:
        console.print("These are the settings already; nothing was changed.")
        return
    if plan.pending_yes:
        console.print("These are the settings already, but you have not said yes to their ProxyJump or ProxyCommand "
                      "(changed by hand, or written before the framework kept your yes): the framework does not use "
                      "them until you do.")
    if not _interactive():
        console.print("[red]'deploy ssh-config' needs a terminal: you read and confirm the settings yourself.[/red]")
        sys.exit(1)
    if plan.knowingly and not click.confirm(person_steps.SSH_KNOWINGLY_QUESTION, default=False):
        console.print("Nothing was changed.")
        return
    if not click.confirm(person_steps.SSH_BLOCK_QUESTION, default=False):
        console.print("Nothing was changed.")
        return
    try:
        path = person_steps.save_ssh_block(state_dir, plan, via="cli", knowingly=bool(plan.knowingly),
                                           audit=lambda: _device_audit(ctx, state_dir), actor="cli")
    except person_steps.BoardStepError as e:
        console.print(f"[red]{escape(str(e))}[/red]")
        sys.exit(1)
    except OSError as e:
        from orchestrator.remote import reasons
        console.print(f"[red]The framework's SSH settings could not be written: "
                      f"{escape(reasons.local_detail(e))}; nothing was changed.[/red]")
        sys.exit(1)
    console.print(f"Written to the framework's SSH settings ({escape(str(path))}).")


@deploy_ssh_config.command('edit')
@click.argument('host')
@click.option('--line', 'lines', multiple=True,
              help="An option line of HOST's block, e.g. 'ProxyJump jump.example' (repeat it for each line; without "
                   "any the block goes)")
@pass_context
def deploy_ssh_config_edit(ctx: FrameworkContext, host: str, lines):
    """Set the settings of one board (HOST: its address or host name as the framework names it) in the framework's own
    SSH settings file. Lines that would change how a host key is trusted or run a command are refused with the
    reason; a ProxyJump or ProxyCommand is added only after you read what it does and say yes ("No" is the default)."""
    _ssh_block_change(ctx, host, lines)


@deploy_ssh_config.command('import')
@click.argument('host')
@pass_context
def deploy_ssh_config_import(ctx: FrameworkContext, host: str):
    """Copy HOST's block from your own ~/.ssh/config into the framework's SSH settings, after showing it (the same
    checks and questions as edit; ~/.ssh/config itself is only read)"""
    from orchestrator.runtime.device import person_steps
    try:
        lines = person_steps.import_ssh_block(host)
    except person_steps.BoardStepError as e:
        console.print(f"[red]{escape(str(e))}[/red]")
        sys.exit(1)
    console.print(f"~/.ssh/config holds for {escape(host)}: " + escape("; ".join(lines)))
    _ssh_block_change(ctx, host, lines)


# ============================================================================
# SCAN COMMAND
# ============================================================================

def _profile_summary(profile) -> list:
    """Lines for the console: what the probe found (values from a device are untrusted: escaped)."""
    def value(key, default="unknown"):
        return escape(profile.get(key) or default)

    lines = [f"System: {value('OS')}/{value('ARCH')}, {value('OS_PRETTY_NAME', profile.get('OS_ID') or 'unknown')}, "
             f"C library {value('LIBC')} {value('LIBC_VERSION', '')}".rstrip(),
             f"CPU: {value('CPU_MODEL')} ({value('CPU_CORES_LOGICAL')} logical cores), RAM {value('RAM_TOTAL_MB')} MiB"]
    gpus = [escape(g.get("NAME") or g.get("VENDOR", "GPU")) for g in profile.gpus()]
    lines.append("GPU: " + ("; ".join(gpus) if gpus else "none found"))
    if profile.get("NPU_VENDOR"):
        lines.append(f"NPU: {value('NPU_VENDOR')} {value('NPU_MODEL', '')}".rstrip())
    hailo = profile.hailo()   # also next to another NPU (a Rockchip board with a Hailo M.2 card)
    if hailo.present:
        facts = [hailo.model or "architecture not determined"]
        if hailo.family:
            facts.append(f"family {hailo.family} (HailoRT {hailo.hailort_line}.x)")
        if hailo.devices is not None:
            facts.append(f"{hailo.devices} device{'' if hailo.devices == 1 else 's'}" +
                         (f" on {hailo.interface}" if hailo.interface else ""))
        if hailo.hailort_version:
            facts.append(f"HailoRT {hailo.hailort_version} installed")
        lines.append("Hailo: " + escape(", ".join(facts)))
    from orchestrator.runtime.probe_service import access_line
    access = access_line(profile, "en")   # probe 3.3.0: SSH server, sudo, ssh-keygen, init, package manager
    if access:
        lines.append(escape(access))
    if profile.warnings:
        lines.append("Notes: " + escape(", ".join(profile.warnings)))
    return lines


def _trust_device(state_dir: Path, host: str, port: int, trust_fingerprint: Optional[str],
                  ctx: Optional[FrameworkContext] = None):
    """The device's host key, trusted on first use but never silently (as for deploy run). Exits when refused."""
    from orchestrator.remote.address import Endpoint
    from orchestrator.remote.trust import TrustStore
    from orchestrator.utils import ssh_trust
    store = TrustStore(state_dir)
    try:
        check = store.check(Endpoint(host, port))
    except Exception as e:  # unreachable, no SSH server, a broken known_hosts file
        _unreachable(ctx, host, port, e, step="probe", state_dir=state_dir)
    if _first_use(ctx, store, check, trust_fingerprint, nothing="probed").verdict == "changed":
        _note_reach(ctx, host, port, "probe", "device_host_key_changed", state_dir=state_dir)
        console.print(f"[bold red]{escape(str(ssh_trust.HostKeyChanged(host, port)))}[/bold red]")
        sys.exit(1)
    return check.key


def _scan_device(store, state_dir: Path, output_file: Path, as_json: bool, host: str, user: Optional[str], port: int,
                 password: Optional[str], trust_fingerprint: Optional[str], label: Optional[str],
                 ctx: Optional[FrameworkContext] = None) -> None:
    from orchestrator.remote import transport
    from orchestrator.remote.address import valid_host, valid_user
    from orchestrator.runtime.scan_steps import USER_HINT, DeviceScanError, label_problem, scan_device
    if not user:
        raise click.UsageError("--device needs --user")
    if not valid_user(user, allow_root=True):
        raise click.UsageError(f"--user: {USER_HINT}")
    if not valid_host(host):
        raise click.UsageError("--device takes an address or a host name, e.g. 192.168.1.50, fe80::1 (no brackets) "
                               "or myboard.local")
    if not 1 <= port <= 65535:
        raise click.UsageError("--port must be between 1 and 65535")
    if label_problem(label):
        raise click.UsageError("--label takes 1 to 64 printable characters")
    if not transport.available()[0]:   # a real import: a broken installation counts as missing
        console.print("[red]Probing a device needs the 'paramiko' package.[/red]")
        sys.exit(1)
    key = _trust_device(state_dir, host, port, trust_fingerprint, ctx)
    if password is None:
        password = _device_password(None, False, ask_when_omitted=True)
    from orchestrator.remote.text import wait_lines
    # The probe's session waits for a board whose network dropped (N5): said as the device runtime commands and the
    # Builder tab's scan say it, with the key that ends it (Ctrl+C ends the command)
    lines = wait_lines(lambda text: console.print(escape(text)), host, _config_language(ctx), hint=" (Ctrl+C)")
    # The same core step as the GUI's Builder tab > Scan / Import... > Remote Scan via SSH... (scan_steps.scan_device):
    # login (recorded for Mojo), probe, profile file, profile store, deploy user and the trusted, paired record.
    try:
        with console.status(f"Running the hardware probe on {escape(host)}...", spinner="dots"):
            scan = scan_device(state_dir, host, port, user, key, password=password, label=label,
                               output_file=output_file, as_json=as_json, store=store, record=ctx is not None,
                               via="cli", actor="cli",   # the audit log is opened only for the record, as before
                               audit_factory=(lambda: _device_audit(ctx, state_dir)) if ctx is not None else None,
                               on_event=lines, signer=_board_signer(ctx), **_tier_kwargs(ctx))
    except DeviceScanError as e:
        if e.kind == "login":   # recorded for Mojo by the core step already
            _unreachable(ctx, host, port, e.error or e, doing=f"log in to {user}@", state_dir=state_dir)
        elif e.kind == "probe" and e.reason and getattr(e.error, "kind", "") == "wait":
            # the board did not answer again after its network dropped: the reason in plain words, as `deploy run`
            _board_step_failed(ctx, e.error, host, port)
        elif e.kind == "probe":
            console.print(f"[red]The probe on {escape(host)} failed: {escape(str(e.error))}[/red]")
        elif e.kind == "weaker_tier":   # enterprise mode refuses the board's weaker key tier (nothing ran there)
            console.print(f"[red]{escape(str(e))}[/red]")
        else:
            console.print(f"[red]Could not save the profile: {escape(str(e.error))}[/red]")
        sys.exit(1)
    if scan.trusted is not None:
        console.print(f"Trusted device {scan.trusted.device_id} ({escape(scan.trusted.label)}): AI tools may deploy "
                      "to it with your confirmation (llm-cli deploy devices list).")
    tool = "Python probe" if scan.tool == "python" else "shell probe"
    console.print(f"[bold green]Probe of {escape(host)} successful ({tool}). Config generated: "
                  f"{escape(str(output_file))}[/bold green]")
    for note in scan.notes:
        console.print(f"[yellow]{escape(note)}[/yellow]")
    for line in _profile_summary(scan.profile):
        console.print(line)
    console.print(f"Stored as device {scan.device_id}: {escape(str(scan.stored))}")
    _clock_warning(state_dir, scan.device_id)
    if password:   # a pairing with the board password: the clock question, once per board
        _ask_clock_once(ctx, state_dir, scan.device_id, label or "")


@cli.command('scan')
@click.option('--output', default="target_hardware_config.txt", show_default=True,
              help="File the profile is written to (relative to the current folder)")
@click.option('--json', 'as_json', is_flag=True, help="Write the JSON view instead of KEY=VALUE lines")
@click.option('--script', 'use_script', is_flag=True,
              help="Use the fallback script (hardware_probe.sh, on Windows hardware_probe.ps1) instead of the "
                   "Python probe")
@click.option('--device', default=None, help="Probe this device over SSH instead of this computer (its address or "
              "host name, e.g. 192.168.1.50 or myboard.local)")
@click.option('--user', default=None, help="SSH user on the device (with --device)")
@click.option('--port', default=22, show_default=True, type=int, help="SSH port of the device (with --device)")
@device_password_options("With --device, only for the first connection (asked when omitted on a terminal)")
@click.option('--trust-fingerprint', default=None,
              help="Trust a new device non-interactively if its host key has this SHA256 fingerprint")
@click.option('--label', default=None, help="Your name for the device in the profile store (with --device or "
              "--import)")
@click.option('--import', 'import_file', default=None, type=click.Path(exists=True, dir_okay=False),
              help="Import a board's probe file (target_hardware_config.txt copied from the board) into the probe "
                   "store and print its probe id, which AI clients and Ditto use; a probe kit's pairing in it is "
                   "completed (the board's host key is pinned)")
@click.option('--kit', 'kit_folder', default=None, type=click.Path(file_okay=False),
              help="Write the probe kit you carry to a board into this folder: the probes and, unless --no-pair, the "
                   "pairing files (the framework's public key, its signer file and a one-time number)")
@click.option('--no-pair', 'no_pair', is_flag=True,
              help="With --kit: no pairing during the probe (the kit only reads the hardware)")
@pass_context
def run_scan(ctx: FrameworkContext, output, as_json, use_script, device, user, port, password, password_stdin,
             trust_fingerprint, label, import_file, kit_folder, no_pair):
    """Run the hardware probe on this computer, or with --device on a board over SSH, and store the profile
    (exit code 1 if the probe fails or writes no file). With --import, store a board's probe file instead; with
    --kit, write the probe kit for a board (pairing during the probe is on unless --no-pair)."""
    from orchestrator.runtime.probe_service import HardwareProbes, ProbeError
    from orchestrator.runtime.profile import ProfileStore, default_state_dir
    config, _ = _settings(ctx)
    state_dir = Path(getattr(config, "user_state_dir", None) or default_state_dir())
    store = ProfileStore(state_dir)
    probes = HardwareProbes(store=store)
    output_file = Path(output).expanduser().resolve()
    if sum(bool(x) for x in (import_file, device, kit_folder)) > 1:
        raise click.UsageError("--import, --device and --kit exclude each other")
    if no_pair and not kit_folder:
        raise click.UsageError("--no-pair goes with --kit")
    if kit_folder:
        _scan_kit(ctx, state_dir, Path(kit_folder).expanduser(), pair=not no_pair)
        return
    if import_file:
        _scan_import(ctx, probes, import_file, label)
        return
    if device:
        password = _device_password(password, password_stdin)
        _scan_device(store, state_dir, output_file, as_json, device, user, port, password, trust_fingerprint, label,
                     ctx=ctx)
        return

    from orchestrator.runtime.scan_steps import ProfileWriteError, scan_local
    try:
        with console.status("Running the hardware probe...", spinner="dots"):
            # The same core step as the GUI's Builder tab > Scan / Import... > Scan This Computer (scan_local): the
            # script writes the --output file itself, the Python probe's result is written there by the step.
            scan = scan_local(probes, output_file, as_json=as_json, use_script=use_script)
    except ProbeError as e:
        console.print(f"[red]Probe execution failed: {escape(str(e))}[/red]")
        if e.detail:  # the underlying error for the person (it may name a path, so it is not part of the message)
            console.print(f"[dim]{escape(e.detail)}[/dim]")
        if e.next:
            console.print(escape(e.next))
        sys.exit(1)
    except ProfileWriteError as e:
        console.print(f"[red]The profile could not be written to {escape(str(output_file))}: "
                      f"{escape(str(e))}[/red]")
        sys.exit(1)
    for note in scan.notes:
        console.print(f"[yellow]{escape(note)}[/yellow]")
    console.print(f"[bold green]Probe successful ({scan.how}). Config generated: {escape(str(output_file))}"
                  "[/bold green]")
    for line in _profile_summary(scan.profile):
        console.print(line)
    if scan.needs_reprobe:
        console.print("[yellow]This profile lacks facts a build needs; run the probe again before a build.[/yellow]")
    console.print(f"Stored as this computer's profile (probe id local): {escape(str(scan.local_path))}")


def _scan_import(ctx: FrameworkContext, probes, import_file, label: Optional[str]) -> None:
    """Copies a board's probe file, validated and without its host name, into the probe store and prints its probe
    id (MCP design T5: AI clients and Ditto name a board's probe only by that id, never by a path)."""
    from orchestrator.runtime.probe_service import ProbeError
    from orchestrator.runtime.scan_steps import PairedButNotStored, import_probe, label_problem
    if label_problem(label):
        raise click.UsageError("--label takes 1 to 64 printable characters")
    try:  # the targets only, without booting the framework: the match is a hint
        from types import SimpleNamespace
        from orchestrator.Core.framework import resolve_install_path
        from orchestrator.Core.target_manager import TargetManager
        config, _ = _settings(ctx)
        target_manager = TargetManager(SimpleNamespace(config=config, resolve_path=resolve_install_path))
    except Exception:  # noqa: BLE001
        target_manager = None
    state_dir = probes.store.state_dir
    try:  # the same core step as the GUI's Builder tab > Scan / Import... > Import from File (scan_steps.import_probe)
        imported = import_probe(probes, import_file, label, target_manager, via="cli",
                                audit=lambda: _device_audit(ctx, state_dir), actor="cli")
    except ProbeError as e:
        console.print(f"[red]{escape(str(e))}[/red]")
        if e.next:
            console.print(escape(e.next))
        sys.exit(1)
    except PairedButNotStored as e:   # paired, but the hardware data was not stored: the same file again stores it
        console.print(f"[yellow]{escape(e.text(_config_language(ctx)))}[/yellow]")
        sys.exit(1)
    probe_id, profile, info, match = imported.probe_id, imported.profile, imported.info, imported.match
    console.print(f"[bold green]Imported as probe {probe_id} ({escape(info.label)}).[/bold green]")
    if imported.pairing.state == "paired":
        console.print(f"[green]{escape(imported.pairing.text(_config_language(ctx)))}[/green]")
    elif imported.pairing.state == "refused":
        console.print(f"[yellow]{escape(imported.pairing.text(_config_language(ctx)))}[/yellow]")
    for line in _profile_summary(profile):
        console.print(line)
    if profile.needs_reprobe:
        console.print("[yellow]This probe was converted from an older probe file and lacks facts; probe the board "
                      "again with the current script when you can.[/yellow]")
    if match is not None:
        console.print(f"Matching target: {escape(match.target)}" + (f", board {escape(match.board)}" if match.board
                                                                   else "") + f" ({escape(match.reason)}).")
    else:
        console.print("No target matches this probe yet: an AI client or Ditto can propose a module for it "
                      f"(MCP prompt add_board with probe_id {probe_id}).")


def _scan_kit(ctx: FrameworkContext, state_dir: Path, folder: Path, *, pair: bool) -> None:
    """Writes the probe kit for a board (scan_steps.export_probe_kit, also the GUI's Builder tab > Scan / Import... >
    Make a Probe Kit for a Board...): the probes and, with `pair`, the pairing files of a new pairing offer."""
    from orchestrator.remote.pairing import PairingRefused
    from orchestrator.runtime.scan_steps import export_probe_kit
    signer = _board_signer(ctx) if pair else None   # the framework's signing key, looked up only for pairing
    try:
        kit = export_probe_kit(state_dir, folder, pair=pair, signer=signer, via="cli",
                               audit=lambda: _device_audit(ctx, state_dir), actor="cli")
    except (OSError, PairingRefused) as e:
        reason = e.text(_config_language(ctx)) if isinstance(e, PairingRefused) else str(e)
        console.print(f"[red]The probe kit could not be written: {escape(reason)}[/red]")
        sys.exit(1)
    console.print(f"[bold green]Probe kit written to {escape(str(kit.folder))} ({len(kit.files)} files).[/bold green]")
    if kit.pairing:
        console.print(f"Pairing is on: run the probe on the board once with sudo (README.txt in the kit says how). The "
                      f"kit pairs one board once and is valid until {kit.offer.expires_at} (UTC).")
    elif kit.problem:
        console.print(f"[yellow]{escape(kit.problem)}[/yellow]")
    else:
        console.print("Pairing is off for this kit: the probe only reads the hardware.")
    console.print("Import the result file with: llm-cli scan --import target_hardware_config.txt")


# ============================================================================
# DEVICES AND THEIR RUNTIME (self-built llama.cpp on a board)
# ============================================================================

def _utc_stamp() -> str:
    from datetime import timezone
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _ask_clock_once(ctx: Optional[FrameworkContext], state_dir: Path, device_id: str, label: str = "",
                    session=None) -> None:
    """After the person paired a board in the CLI: the question whether llmcf may set its clock from this computer's
    time (board_clock.CLOCK_QUESTION), asked once per board at a terminal ("No" is the default), its answer written
    to the audit log and the board's deploy settings. With a yes and the open `session`, a clock that is off is set
    at once."""
    if ctx is None or not device_id or not _interactive():
        return
    from orchestrator.runtime.device import board_clock, person_steps
    from orchestrator.runtime.profile import ProfileStore
    answer = person_steps.ask_clock_once(
        ProfileStore(state_dir), device_id,
        lambda: click.confirm(board_clock.CLOCK_QUESTION.format(board=label or device_id), default=False),
        audit=_device_audit(ctx, state_dir), via="cli")
    if answer is None:
        return
    console.print("The board's clock is set from this computer's time when it is off by more than a minute."
                  if answer else "The board's clock is not set by llmcf; a clock that is off is named as a warning.")
    if answer and session is not None:
        state = board_clock.on_contact(session, state_dir, device_id, via="cli", label=label or device_id,
                                       audit=lambda: _device_audit(ctx, state_dir))
        if state is not None and state.set_ok and state.reading is not None:   # a set clock was read first
            console.print(f"The board's clock was off by {board_clock.offset_text(state.reading.offset)}; it is set "
                          "now.")
        elif state is not None and state.warning:
            console.print(f"[yellow]{escape(state.warning)}[/yellow]")


def _state_dir(ctx: FrameworkContext) -> Path:
    from orchestrator.runtime.profile import default_state_dir
    config, _ = _settings(ctx)
    return Path(getattr(config, "user_state_dir", None) or default_state_dir())


def _device_context(ctx: FrameworkContext, name: str):
    """(state dir, profile store, device ID, stored profile) of a stored device; exits with 1 when it is unknown."""
    from orchestrator.runtime.device.devices import DeviceNotFound, resolve_device
    from orchestrator.runtime.profile import ProfileError, ProfileStore
    state_dir = _state_dir(ctx)
    store = ProfileStore(state_dir)
    try:
        device_id = resolve_device(store, name)
        profile = store.load_device(device_id)
    except (DeviceNotFound, ProfileError) as e:
        console.print(f"[red]{escape(str(e))}[/red]")
        sys.exit(1)
    if profile is None:
        console.print(f"[red]Device {device_id} has no stored profile: probe it again with llm-cli scan --device."
                      "[/red]")
        sys.exit(1)
    return state_dir, store, device_id, profile


def _deploy_settings(store, device_id: str):
    from orchestrator.runtime.device.settings import DeploySettings, SettingsError
    try:
        return DeploySettings.from_dict(store.load_deploy_settings(device_id))
    except (SettingsError, ValueError) as e:
        console.print(f"[red]The deploy settings of device {device_id} cannot be used: {escape(str(e))}[/red]")
        sys.exit(1)


def _record_consent(ctx: FrameworkContext, tool: str, arguments: Dict[str, Any], detail: str) -> None:
    """Writes a consent to the audit log; without its record there is no consent (exit 1, nothing changed). The log is
    the one sink of the person's device rows (round 25 Q3, _device_audit): the registry's, else the per-user
    audit.db, so a consent needs no booted framework, as in the GUI."""
    from orchestrator.runtime.device.person_steps import record_consent
    try:
        record_consent(_device_audit(ctx, _state_dir(ctx)), tool, arguments, detail, channel="framework-cli")
    except Exception as e:
        console.print(f"[red]The consent could not be written to the audit log ({escape(str(e))}); nothing was "
                      "changed.[/red]")
        sys.exit(1)


def _device_plan(profile):
    from orchestrator.runtime.build.recipe import PlanError
    from orchestrator.runtime.device.steps import plan_runtime
    try:
        return plan_runtime(profile)
    except PlanError as e:
        _no_plan(e)


def _no_plan(error) -> None:
    console.print(f"[red]No device runtime can be planned for this device: {escape(str(error))}[/red]")
    sys.exit(1)


def _connect_device(state_dir: Path, device_id: str, host: str, port: int, user: str, password: Optional[str],
                    ctx: Optional[FrameworkContext] = None, step: str = ""):
    """The board session with the stored device (remote/session.py RemoteSession): its host key must be the trusted
    one the device was probed with (the device ID is derived from it), so a deployment never reaches another machine
    at the same address; when the board's network drops, the session waits for it and says so on the console (N5).
    `step` names the contact for Mojo's record of the board (W1), kept in `state_dir`. A verify only checks: it never
    rewrites the board's trust record (its --ssh-user may name another account than the one AI tools deploy as)."""
    client, key = _open_device(state_dir, device_id, host, port, user, password, ctx, step)
    if ctx is not None and step != "verify":  # trusted by the person when it was probed, logged in to with the
        _remember_device(ctx, host, port, user, key, paired=True)  # framework's key now (a verify only checks)
    return client


def _board_signer(ctx: Optional[FrameworkContext]):
    """The framework's board signer for a pairing or deploy step (runtime/device/board_ops.py resolve_signer): looked
    up in this command's framework (its secret_storage: keyring, passphrase or helper) only when it is needed; None
    only when the command runs without a framework (the step then says plainly what it cannot open)."""
    framework = getattr(ctx, "framework_manager", None)
    if framework is None:
        return None
    from orchestrator.runtime.device import board_ops
    return lambda: board_ops.framework_signer(framework)


def _framework_mode(ctx: Optional[FrameworkContext]) -> str:
    """The framework mode of this CLI's settings (Core/config_manager.py framework_mode: private by default)."""
    from orchestrator.Core.config_manager import framework_mode
    try:
        return framework_mode(ctx.settings) if ctx is not None and getattr(ctx, "settings", None) is not None \
            else "private"
    except Exception:  # noqa: BLE001 - unreadable settings: the default
        return "private"


def _tier_kwargs(ctx: Optional[FrameworkContext], **extra) -> dict:
    """The key-tier arguments of a pairing step (scan_steps.scan_device, person_steps.connect_stored): the person's
    terminal chooser and the framework mode, given only when they differ from the defaults (no terminal, private
    mode), so a pairing without a person to ask stays exactly as before."""
    kwargs = {}
    chooser = _tier_chooser(ctx)
    if chooser is not None:
        kwargs.update(chooser=chooser, via="cli", **extra)
    mode = _framework_mode(ctx)
    if mode != "private":
        kwargs["mode"] = mode
    if "via" in kwargs and "audit" not in kwargs:
        kwargs.pop("via")   # scan_device takes its own via= and audit_factory=
    return kwargs


def _tier_chooser(ctx: Optional[FrameworkContext] = None):
    """The person's questions at the terminal for a board that cannot take the root-owned key line
    (remote/pairing.py TierChooser): the choices with numbers, "password" (no key) the default; the plan of the switch
    of the SSH server and the framework's own account (runtime/device/own_pairing.py, in the language
    of the settings) each with "No" as the default. None without a terminal (nobody to ask: the
    pairing then says which ways there are)."""
    if not _interactive():
        return None
    from orchestrator.remote import key_tiers, pairing

    class CliTierChooser(pairing.TierChooser):
        def choose(self, offer):
            console.print("[yellow]This board cannot take the framework's key with the root-owned key line "
                          f"({escape(_setup_reason(offer.reason))}). Choose how the framework reaches it:[/yellow]")
            for line in offer.lines():
                console.print(escape(line))
            number = click.prompt("Your choice", type=click.IntRange(1, len(offer.choices)),
                                  default=len(offer.choices))
            choice = offer.choices[number - 1]
            if key_tiers.is_weaker(choice):
                console.print(f"[yellow]Weaker protection: {escape(key_tiers.tier_text(choice))}.[/yellow]")
                if not click.confirm("Use it anyway?", default=False):
                    return key_tiers.TIER_PLAIN_LOGIN
            return choice

        def confirm(self, title, lines):
            for line in lines:
                console.print(escape(line))
            return click.confirm("Go ahead with this plan?", default=False)

        def old_server(self, text, choices):
            console.print(escape(text))
            for number, (_word, label) in enumerate(choices, 1):
                console.print(escape(f"{number}. {label}"))
            return choices[click.prompt("Your choice", type=click.IntRange(1, len(choices)), default=1) - 1][0]

        def trust_key(self, check):
            console.print(f"The new SSH server presents the host key {escape(check.key_type)} {check.fingerprint}. "
                          "Compare it with 'ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub' on the board.")
            return click.confirm("Trust this key?", default=False)

        def tell(self, lines):
            for line in lines:
                console.print(escape(line))

        def agree(self, text):
            question, _, rest = text.partition("\n\n")   # the prompt comes last, under what it is about
            if rest:
                console.print(escape(rest))
            return click.confirm(question, default=False)

        def board_password(self, text):
            console.print(escape(text))
            return click.prompt("Password (Enter for none)", default="", hide_input=True, show_default=False)

        def show_password(self, text, password):
            console.print(escape(text))
            click.echo(f"\n    {password}\n")   # never through the logger
    chooser = CliTierChooser()
    chooser.lang = _config_language(ctx) or "en"
    return chooser


def _setup_reason(word: str) -> str:
    from orchestrator.remote.gate import reason_text
    return reason_text(word)


def _open_device(state_dir: Path, device_id: str, host: str, port: int, user: str, password: Optional[str],
                 ctx: Optional[FrameworkContext] = None, step: str = ""):
    """(board session, host key) of the stored device, as _connect_device logs in (it exits with the reason when the
    board cannot be reached or logged in to); the board's trust record is the caller's to write."""
    from orchestrator.remote.text import wait_lines
    from orchestrator.runtime.device import person_steps
    # the key that ends a wait, as `deploy run` names it (Ctrl+C ends the command; a wait never runs on to 300 s)
    lines = wait_lines(lambda text: console.print(escape(text)), host, _config_language(ctx), hint=" (Ctrl+C)")
    try:   # the shared step records the board's contacts for Mojo in `state_dir`
        # the framework mode always (enterprise mode refuses a weaker-tier board at every use); the chooser only
        # when a password pairs the board
        tiers = _tier_kwargs(ctx, audit=lambda: _device_audit(ctx, state_dir)) if password else {}
        tiers["mode"] = _framework_mode(ctx)
        if tiers.get("chooser") is not None:   # the switch to OpenSSH moves the builds' "tested on" records too
            tiers["output_dirs"] = _switch_folders(ctx)
        client, key = person_steps.connect_stored(state_dir, device_id, host, port, user, password, step=step,
                                                  on_event=lines, signer=_board_signer(ctx), **tiers)
    except person_steps.BoardStepError as e:
        _open_failed(ctx, e, host, port, device_id)
    _clock_warning(state_dir, device_id)
    if password:   # a pairing with the board password: the clock question, once per board
        _ask_clock_once(ctx, state_dir, device_id, session=client)
    return client, key


def _clock_warning(state_dir: Path, device_id: str) -> None:
    """The warning of this contact's clock reading, when the board's clock is off and was not set."""
    from orchestrator.runtime.device import board_clock
    warning = board_clock.clock_state(state_dir, device_id)["warning"]
    if warning:
        console.print(f"[yellow]{escape(warning)} (llm-cli device settings {device_id} --clock-from-pc yes, or "
                      f"llm-cli device clock {device_id} --set)[/yellow]")


def _offer_other_server(ctx: Optional[FrameworkContext], e, device_id: str) -> None:
    """The board's other SSH server answers: at a terminal the person is asked, otherwise only the next step is
    named."""
    from orchestrator.runtime.device import ssh_servers
    from orchestrator.utils.localization import ui_text
    server = e.facts["other_server"]
    console.print("[yellow]" + escape(ui_text("boards.sshd.fallback", "en", server=ssh_servers.name(server, "en"),
                                              port=e.facts["other_port"])) + "[/yellow]")
    if server == "dropbear":
        console.print(escape(ui_text("boards.sshd.fallback_weaker", "en")))
    if ctx is not None and _interactive() and click.confirm("Use it from now on?", default=False):
        _use_other_server(ctx, _state_dir(ctx), device_id)
        console.print("Run the command again.")
    else:
        _package_next("board.ssh_use_other", device_id)


def _open_failed(ctx: Optional[FrameworkContext], e, host: str, port: int, device_id: str = "") -> None:
    """Exits with the reason _open_device's login failed."""
    from orchestrator.remote import reasons
    if e.kind in ("switched", "own_account"):   # the board is reached another way now: the person runs it again
        console.print(f"[yellow]{escape(str(e))}[/yellow]")
        sys.exit(1)
    if e.kind in ("unreachable", "host_key_changed") and e.reason:
        _print_reason(ctx, e.reason, host, port)
        if e.facts.get("other_server"):
            _offer_other_server(ctx, e, device_id)
        if e.kind == "host_key_changed":
            console.print(f"[bold red]{escape(str(e))}[/bold red]")
    elif e.kind == "login_failed":
        if e.reason == reasons.AUTH_FAILED:
            _print_reason(ctx, reasons.AUTH_FAILED, host, port)
        else:  # none of the four reasons: shown as it is, never relabelled as a refused login
            console.print(f"[red]{escape(str(e))}[/red]")
        console.print("[red]Pair the device once with llm-cli scan --device (it asks for the password one time) "
                      "or pass --password.[/red]")
    else:
        console.print(f"[red]{escape(str(e))}[/red]")
    sys.exit(1)


def _board_step_failed(ctx: Optional[FrameworkContext], error, host: str, port: int) -> None:
    """Exits after a step on the board failed (a RemoteError of `device runtime deploy|verify|prune --on-device`): a
    board that did not answer again after its network dropped (N5), or that refused the login again, says why in the
    plain words `deploy run` uses (_print_reason: what the reason code means and the next step), never only the raw
    code; any other failure as its sentence."""
    from orchestrator.remote import reasons
    if error.reason in reasons.CODES:
        _print_reason(ctx, error.reason, host, port)
        if error.kind == "wait":   # the wait line said it before; the session's own sentence only repeats the code
            sys.exit(1)
    console.print(f"[red]{escape(str(error))}[/red]")
    sys.exit(1)


def _bench_choice(ctx: FrameworkContext, shell, home: str, bench_model: Optional[str], allow_untrusted: bool,
                  device_id: str, user: str):
    """(model path on the device or None, allowed, its sha256): a catalog model (by sha256) runs; any other model only
    after the user's consent, written to the audit log first (decision D23)."""
    choice = _bench_model_choice(ctx, shell, home, bench_model, allow_untrusted, device_id, user)
    return choice.path, choice.allowed, choice.digest


def _bench_model_choice(ctx: FrameworkContext, shell, home: str, bench_model: Optional[str], allow_untrusted: bool,
                        device_id: str, user: str):
    """The short benchmark's model (steps.BenchChoice) as _bench_choice chooses it, with the question at a terminal and
    the line for a model that is not on the device."""
    from orchestrator.runtime.device import steps
    from orchestrator.runtime.device.person_steps import UNTRUSTED_CONSENT, UNTRUSTED_QUESTION
    from orchestrator.runtime.device.settings import SettingsError

    def may_run(path: str) -> bool:   # the GUI's Boards window asks these same words
        question = UNTRUSTED_QUESTION.format(path=path, user=user)
        return allow_untrusted or (_interactive() and click.confirm(question, default=False))

    tool, detail = UNTRUSTED_CONSENT
    try:
        choice = steps.choose_bench_model(
            shell, home, bench_model, may_run_untrusted=may_run,
            record_consent=lambda digest: _record_consent(ctx, tool, {"device": device_id, "model_sha256": digest},
                                                          detail))
    except SettingsError as e:
        raise click.UsageError(f"--bench-model: {e}")
    if choice.missing:
        console.print(f"[yellow]No readable model at {escape(choice.missing)} on the device; the short benchmark is "
                      "skipped.[/yellow]")
    return choice


def _record_board_test(ctx: FrameworkContext, store, device_id: str, profile, report, digest: Optional[str],
                       runtime_build_id: str, source, kv_cache: Optional[str]) -> None:
    """Records a benchmark on the board with the builds of its model as "tested on" the board (N3) and says so."""
    builds = _board_test_builds(ctx, store, device_id, profile, report, digest, runtime_build_id, source, kv_cache)
    _say_board_test(ctx, store, device_id, profile, builds)


def _board_test_builds(ctx: FrameworkContext, store, device_id: str, profile, report, digest: Optional[str],
                       runtime_build_id: str, source, kv_cache: Optional[str]):
    """The builds a benchmark on the board was recorded with as "tested on" it (N3); None when no short benchmark ran
    (nothing to say then)."""
    from types import SimpleNamespace
    from orchestrator.runtime.device.service import record_board_test
    smoke = report.check("smoke")
    if smoke is None or smoke.ok is None or not digest:
        return None
    label = store.device_info(device_id).get("label") or device_id
    from orchestrator.Core.artifact_output import artifact_folders
    config, resolve = _settings(ctx)  # the folders of golden artifacts without booting the framework
    return record_board_test(artifact_folders(SimpleNamespace(config=config, resolve_path=resolve)),
                             SimpleNamespace(device_id=device_id, label=label), profile, report, digest,
                             runtime_build_id, source, kv_cache, state_dir=getattr(config, "user_state_dir", None))


def _say_board_test(ctx: FrameworkContext, store, device_id: str, profile, builds) -> None:
    """The line about the "tested on" record (_board_test_builds); nothing when no short benchmark ran."""
    from orchestrator.utils.localization import ui_text
    if builds is None:
        return
    label = store.device_info(device_id).get("label") or device_id
    lang = _config_language(ctx)
    board = profile.get("BOARD_MODEL") or label
    console.print(escape(ui_text("device.bench.recorded", lang, board=board, count=len(builds)) if builds else
                         ui_text("device.bench.not_recorded", lang)))


def _print_report(report, lang: Optional[str] = None) -> None:
    from orchestrator.runtime.device.steps import heat_lines
    for check in report.checks:
        mark = {True: "[green]passed[/green]", False: "[red]failed[/red]", None: "[yellow]skipped[/yellow]"}[check.ok]
        console.print(f"  {check.name}: {mark} - {escape(check.detail)}")
    # the board's temperature at these checks (round 23 item 16): a hot board is a warning with what helps
    hot = bool(getattr(getattr(report, "heat", None), "hot", False))
    for line in heat_lines(report, lang):
        console.print(f"[yellow]{escape(line)}[/yellow]" if hot else escape(line))


@cli.group()
def device():
    """Devices probed over SSH and their self-built llama.cpp runtime"""
    pass


@device.command('list')
@click.option('--json', 'as_json', is_flag=True, help='Machine-readable output')
@pass_context
def device_list(ctx: FrameworkContext, as_json: bool):
    """List the stored devices with their system, deploy settings and deployed runtime"""
    from orchestrator.runtime.device.person_steps import device_rows
    rows = device_rows(_state_dir(ctx))
    if as_json:
        click.echo(json.dumps(rows, indent=2, sort_keys=True))
        return
    if not rows:
        console.print("No device is stored yet: probe one with llm-cli scan --device HOST --user USER.")
        return
    table = Table(title="Devices")
    for column in ("Device", "Label", "Address", "System", "Deploy", "Deployed runtime", "Key tier"):
        table.add_column(column)
    mode = _framework_mode(ctx)
    for row in rows:
        s = row["system"] or {}
        system = (f"{s.get('OS_ID') or s.get('OS') or '?'} {s.get('OS_VERSION_ID') or ''} {s.get('ARCH') or ''}, "
                  f"{s.get('LIBC') or '?'} {s.get('LIBC_VERSION') or ''}, init {s.get('INIT_SYSTEM') or '?'}"
                  if s else "profile missing")
        deploy = row["deploy"]
        deploy_text = deploy.get("problem") or f"{deploy.get('install', 'user')} as {deploy.get('ssh_user') or '?'}"
        deployed = row["deployed"]
        table.add_row(row["device_id"], escape(row["label"] or "-"), escape(row["address"] or "-"), escape(system),
                      escape(deploy_text), escape(f"{deployed['build_id'][:16]} ({deployed.get('install')})")
                      if deployed else "-", _tier_cell(row.get("key_tier", ""), mode))
    console.print(table)


def _server_account_options(command: Any) -> Any:
    """--server-account and --device-groups of `device settings` and `device runtime deploy`."""
    command = click.option('--device-groups', type=click.Choice(['yes', 'no']),
                           help="yes: a deployment adds your account on the device to the groups of its GPU and NPU, "
                                "so programs you start yourself can use them (from your next sign-in there; written "
                                "to the audit log)")(command)
    return click.option('--server-account', type=click.Choice(['engine', 'person']),
                        help="Who runs the systemd unit's server and the measurements: engine, the engines' own "
                             "account llmcf-engine without sign-in and sudo (default), or person, your own account "
                             "on the device; the last choice stays")(command)


def _record_groups_answer(ctx: FrameworkContext, device_id: str, answer: str) -> None:
    from orchestrator.runtime.device.person_steps import GROUPS_CONSENT
    _record_consent(ctx, GROUPS_CONSENT[0], {"device": device_id, "answer": answer}, GROUPS_CONSENT[1])


def _server_account_text(settings: Any, profile: Any) -> str:
    from orchestrator.runtime.device.settings import SERVER_ACCOUNT_REASONS
    reason = settings.server_account_reason(profile)
    if reason:
        return f"your own account ({SERVER_ACCOUNT_REASONS[reason]})"
    return "llmcf-engine, the engines' own account" if settings.engine_runs else "your own account"


@device.command('settings')
@click.argument('device_name', metavar='DEVICE')
@click.option('--install', type=click.Choice(['user', 'systemd']),
              help='user: start script in your home on the device (default); systemd: also a systemd unit, '
                   'written with sudo (only on devices with systemd, after your confirmation now)')
@click.option('--user', 'ssh_user', help='SSH user on the device (never root); a server of yours runs as this user')
@click.option('--port', type=int, help='Loopback port of the systemd unit\'s server (1024-65535, default 8080)')
@click.option('--model', help='Model file on the device that the systemd unit serves (relative: in the home folder, or '
                              'in /var/lib/llmcf/models when the engines\' own account runs the server)')
@click.option('--confirm-sudo', is_flag=True,
              help='With --install systemd: confirm without a question that deployments may run sudo on the device')
@click.option('--kv-cache', type=click.Choice(['auto', 'f16', 'q8_0', 'q4_0']),
              help='KV cache of the server: q8_0 about half the memory, q4_0 about a quarter (some quality loss), '
                   'f16 full precision; auto (the default) chooses q8_0 for a board with little RAM, else f16')
@click.option('--clock-from-pc', type=click.Choice(['yes', 'no']),
              help="yes: llmcf sets the board's clock from this computer's time whenever it is off by more than a "
                   "minute (as root through llmcf-install's clock action; written to the audit log); no: only a "
                   "warning")
@_server_account_options
@pass_context
def device_settings(ctx: FrameworkContext, device_name: str, install: Optional[str], ssh_user: Optional[str],
                    port: Optional[int], model: Optional[str], confirm_sudo: bool, kv_cache: Optional[str],
                    clock_from_pc: Optional[str], server_account: Optional[str], device_groups: Optional[str]):
    """Show or change how the runtime is installed on a device. Decided here, before a deployment: a deployment
    never asks."""
    from orchestrator.runtime.device import person_steps
    from orchestrator.runtime.device.settings import SettingsError
    _state, store, device_id, profile = _device_context(ctx, device_name)
    # field -> new value (None: back to the default), as person_steps.change_settings takes them
    changes: Dict[str, Any] = {k: v for k, v in (("install", install), ("ssh_user", ssh_user), ("port", port),
                                                 ("model", model)) if v is not None}
    if kv_cache is not None:
        changes["kv_cache"] = None if kv_cache == "auto" else kv_cache
    if clock_from_pc is not None:
        changes["clock_from_pc"] = clock_from_pc
    if server_account is not None:
        changes["server_account"] = server_account
    if device_groups is not None:
        changes["device_groups"] = device_groups
    if not changes:
        current = _deploy_settings(store, device_id)   # damaged settings are named, never shown as the defaults
    else:
        try:   # damaged settings are set again from the defaults only after your yes at a terminal
            current, _replaced = person_steps.settings_to_change(
                store, device_id, may_replace=lambda reason, path, size: _interactive() and click.confirm(
                    person_steps.DAMAGED_QUESTION.format(device_id=device_id, reason=reason, path=path, size=size),
                    default=False))
        except person_steps.BoardStepError as e:
            console.print(f"[red]{escape(str(e))}[/red]")
            sys.exit(1)
    if changes:
        tool, detail = person_steps.SYSTEMD_CONSENT
        try:
            new = person_steps.change_settings(
                store, device_id, profile, current, changes,
                may_use_sudo=lambda: confirm_sudo or (_interactive() and click.confirm(person_steps.SUDO_QUESTION,
                                                                                         default=False)),
                record_sudo_consent=lambda: _record_consent(ctx, tool, {"device": device_id}, detail),
                stamp=_utc_stamp,
                record_clock_answer=lambda answer: _record_consent(
                    ctx, person_steps.CLOCK_CONSENT[0], {"device": device_id, "answer": answer},
                    person_steps.CLOCK_CONSENT[1]),
                record_groups_answer=lambda answer: _record_groups_answer(ctx, device_id, answer))
        except SettingsError as e:
            raise click.UsageError(str(e))
        except person_steps.BoardStepError as e:
            console.print(f"[red]{escape(str(e))}[/red]")
            sys.exit(1)
        current = new
        console.print(f"[green]Deploy settings of device {device_id} saved.[/green]")
    console.print(f"Install: {current.install}" + (" (start script in the user's home)" if current.install == "user"
                                                    else f" (systemd unit; sudo confirmed {current.sudo_confirmed_at})"))
    console.print(f"SSH user: {escape(current.ssh_user or 'not set (--user)')}")
    console.print(f"Port: {current.port}")
    console.print(f"Model for the systemd unit: {escape(current.model or 'not set')}")
    console.print(f"Server runs as: {_server_account_text(current, profile)}")
    console.print(f"Your account in the groups of the GPU and the NPU: {current.device_groups or 'not asked yet'}")
    from orchestrator.runtime.device.steps import kv_choice_of
    console.print(f"KV cache: {escape(_kv_text(ctx, kv_choice_of(current, profile, _state, device_id)))}")
    clock = {"yes": "yes (when it is off by more than a minute)", "no": "no (only a warning)"}.get(
        current.clock_from_pc or "", "not asked yet")
    console.print(f"Clock from this computer: {clock}"
                  + (f" (answered {current.clock_answered_at})" if current.clock_answered_at else ""))
    for problem in current.problems(profile):
        console.print(f"[yellow]{escape(problem)}[/yellow]")


@device.command('clock')
@click.argument('device_name', metavar='DEVICE')
@click.option('--set', 'set_now', is_flag=True,
              help="Set the board's clock to this computer's time now, once (asks first; as root through "
                   "llmcf-install's clock action, which needs the board's root readiness)")
@click.option('--yes', 'assume_yes', is_flag=True, help="With --set: no question")
@pass_context
def device_clock(ctx: FrameworkContext, device_name: str, set_now: bool, assume_yes: bool):
    """Show the board's clock: its offset against this computer at the last contact, whether it has a working clock
    of its own (RTC), what keeps its time across a restart, when it was last set and whether llmcf may set it.
    --set reads it now and sets it once."""
    from orchestrator.runtime.device import board_clock, person_steps
    state_dir, _store, device_id, _profile = _device_context(ctx, device_name)
    if set_now:
        settings = _deploy_settings(_store, device_id)
        try:
            host, port = person_steps.board_address(_store, device_id)
        except ValueError as e:
            console.print(f"[red]{escape(str(e))}[/red]")
            sys.exit(1)
        if not settings.ssh_user:
            console.print(f"[red]No SSH user is set for {device_id}: llm-cli device settings {device_id} --user NAME."
                          "[/red]")
            sys.exit(1)
        session, _key = _open_device(state_dir, device_id, host, port, settings.ssh_user, None, ctx=ctx,
                                     step="clock")
        try:
            reading = board_clock.read(session.run)
            offset = board_clock.offset_text(reading.offset) if reading is not None else "unknown"
            question = board_clock.SET_QUESTION.format(board=device_id, stamp=board_clock.stamp(time.time()),
                                                       offset=offset)
            if not assume_yes and not (_interactive() and click.confirm(question, default=False)):
                console.print("The board's clock was not changed" + ("" if _interactive() else
                                                                     " (it needs your answer at a terminal, or --yes)")
                              + ".")
                sys.exit(1)
            state = person_steps.set_clock_by_hand(session, state_dir, device_id, via="cli",
                                                   audit=_device_audit(ctx, state_dir))
        finally:
            session.close()
        done = state.set_run
        if state.set_ok:
            console.print(f"[green]The board's clock was set to {escape(done.values.get('set', ''))} UTC "
                          f"(saved for the next start: {escape(done.values.get('saved', 'none'))}).[/green]")
        elif done.result == "not-ready":
            console.print("[red]The board's clock was not set: the board's root readiness for llmcf-install is not "
                          "set up, or its sudo rule is an older one (llm-cli bundle prepare-root BUNDLE).[/red]")
            sys.exit(1)
        else:
            console.print(f"[red]The board's clock was not set: {escape(done.result or 'no answer')} "
                          f"{escape(done.detail)}[/red]")
            sys.exit(1)
    for line in board_clock.state_lines(state_dir, device_id):
        console.print(escape(line))
    warning = board_clock.clock_state(state_dir, device_id)["warning"]
    if warning and not set_now:
        console.print(f"[yellow]{escape(warning)}[/yellow]")
    from orchestrator.runtime.device import board_packages
    if board_packages.keeper_proposal(state_dir, device_id):
        console.print("[yellow]This board keeps no time across a restart (no working RTC, no time keeper): install "
                      "the clock keeper fake-hwclock, from its own sources or a board preload.[/yellow]")
        _package_next("board.packages", device_id)


def _package_session(ctx: FrameworkContext, state_dir: Path, store, device_id: str, step: str):
    """The session of a package step on the stored board (exits when it cannot be reached)."""
    from orchestrator.runtime.device import person_steps
    settings = _deploy_settings(store, device_id)
    try:
        host, port = person_steps.board_address(store, device_id)
    except ValueError as e:
        console.print(f"[red]{escape(str(e))}[/red]")
        sys.exit(1)
    if not settings.ssh_user:
        console.print(f"[red]No SSH user is set for {device_id}: llm-cli device settings {device_id} --user NAME.[/red]")
        sys.exit(1)
    session, _key = _open_device(state_dir, device_id, host, port, settings.ssh_user, None, ctx=ctx, step=step)
    return session


def _package_next(step: str, device_id: str, **values: str) -> None:
    """A next step of the board's packages (the catalogue's command line, utils/next_steps/boards.py)."""
    from orchestrator.utils.next_steps import NextStep, render
    for line in render([NextStep(step, dict(values, device=device_id))], "cli", "en", channel="cli").splitlines():
        console.print(escape(line))


def _package_scope(bundle: Optional[str]) -> str:
    from orchestrator.runtime.device import board_packages
    return bundle or board_packages.BOARD_SCOPE


@device.group('accounts')
def device_accounts():
    """llmcf's own accounts on a board: which are there, and the password of the one the framework signs in with"""
    pass


def _contact_board(ctx: FrameworkContext, state_dir: Path, store, device_id: str) -> None:
    """One contact with the stored board (exits when it cannot be reached): what every contact does, nothing else
    (runtime/device/contact.py: it brings a changed password there and reads the accounts)."""
    _package_session(ctx, state_dir, store, device_id, "accounts").close()


def _say_accounts(state_dir: Path, device_id: str) -> None:
    from orchestrator.runtime.device import board_accounts
    view = board_accounts.overview(state_dir, device_id)
    for line in board_accounts.lines(view, "en"):
        console.print(escape(line))


def _password_step(ctx: FrameworkContext, state_dir: Path, step, *args):
    """One of the person's steps of runtime/device/own_password.py; exits with the reason when it did nothing."""
    from orchestrator.runtime.device import own_password
    from orchestrator.utils.localization import ui_text
    try:
        return step(state_dir, *args, via="cli", audit=_device_audit(ctx, state_dir))
    except own_password.PasswordRefused:
        reason = ui_text("boards.accounts.type_refused", "en", least=own_password.MIN_LENGTH,
                         most=own_password.MAX_LENGTH)
    except own_password.PasswordStepFailed as e:
        reason = ui_text(f"boards.accounts.failed.{e.kind}", "en")
    console.print(f"[red]{escape(reason)}[/red]")
    sys.exit(1)


def _person_at_the_terminal() -> None:
    """Exits unless a person reads this: a password never goes into a pipe or a file."""
    try:
        reads = _interactive() and sys.stdout is not None and sys.stdout.isatty()
    except (AttributeError, ValueError):
        reads = False
    if not reads:
        console.print("[red]This needs you at a terminal: a password is never written into a pipe or a file. Nothing "
                      "was shown or changed.[/red]")
        sys.exit(1)


def _print_password(key: str, label: str, password: str) -> None:
    """The password on the terminal only; no console record, no log."""
    from orchestrator.runtime.device.own_pairing import ACCOUNT
    from orchestrator.utils.localization import ui_text
    console.print(escape(ui_text(key, "en", account=ACCOUNT, label=label)))
    click.echo(password)


@device_accounts.command('show')
@click.argument('device_name', metavar='DEVICE')
@click.option('--read', 'read_now', is_flag=True, help="Read them from the board now (over SSH; a changed password "
                                                       "that still waits is brought there)")
@pass_context
def device_accounts_show(ctx: FrameworkContext, device_name: str, read_now: bool):
    """Show which account the framework signs in with, which accounts of llmcf the board has, who uses them, whether
    their files belong to whom they should, and whether the vault holds the password. Never the password."""
    state_dir, store, device_id, _profile = _device_context(ctx, device_name)
    if read_now:
        _contact_board(ctx, state_dir, store, device_id)
    _say_accounts(state_dir, device_id)


@device_accounts.command('password')
@click.argument('device_name', metavar='DEVICE')
@pass_context
def device_accounts_password(ctx: FrameworkContext, device_name: str):
    """Show the password of the framework's own account on a board, for sudo there. Only at a terminal; that you read
    it is written to the audit log."""
    from orchestrator.runtime.device import own_password
    state_dir, _store, device_id, _profile = _device_context(ctx, device_name)
    _person_at_the_terminal()
    shown = _password_step(ctx, state_dir, own_password.show_board_password, device_id)
    _print_password("boards.accounts.shown", device_id, shown.now)
    if shown.waiting:
        _print_password("boards.accounts.shown_waiting", device_id, shown.waiting)


@device_accounts.command('change-password')
@click.argument('device_name', metavar='DEVICE')
@click.option('--own', 'own', is_flag=True, help="Type the new password yourself (without it: a new random one)")
@pass_context
def device_accounts_change_password(ctx: FrameworkContext, device_name: str, own: bool):
    """Change the password of the framework's own account on a board. The board gets it at once when it answers, else
    at the next contact; until then the old one stays valid there and in the vault."""
    from orchestrator.runtime.device import board_accounts, own_password
    from orchestrator.utils.localization import ui_text
    state_dir, store, device_id, _profile = _device_context(ctx, device_name)
    _person_at_the_terminal()
    typed = click.prompt(ui_text("boards.accounts.type", "en", least=own_password.MIN_LENGTH,
                                 most=own_password.MAX_LENGTH).rstrip(":"), hide_input=True,
                         confirmation_prompt=True) if own else None
    new = _password_step(ctx, state_dir, own_password.change_board_password, device_id, typed)
    if not own:
        _print_password("boards.accounts.shown_waiting", device_id, new)
    try:
        _contact_board(ctx, state_dir, store, device_id)
    except SystemExit:   # the board was not reached, and why was said: the change is kept
        console.print("[yellow]" + escape(ui_text("boards.accounts.changed_waits", "en", label=device_id))
                      + "[/yellow]")
        return
    view = board_accounts.overview(state_dir, device_id)
    if view.refused:
        _say_accounts(state_dir, device_id)
        sys.exit(1)
    console.print(escape(ui_text("boards.accounts.changed_waits" if view.waits else "boards.accounts.changed", "en",
                                 label=device_id)))


@device_accounts.command('remove')
@click.argument('device_name', metavar='DEVICE')
@click.argument('what', type=click.Choice(["deploy", "engine", "models"]))
@click.option('--user', 'person', default=None, metavar='NAME',
              help="Your own account on the board (without it you are asked)")
@pass_context
def device_accounts_remove(ctx: FrameworkContext, device_name: str, what: str, person: Optional[str]):
    """Remove from a board: 'deploy', the account the framework signs in with (it signs in as you afterwards);
    'engine', the account of the engines with the runtime it runs; or 'models' you pick from a list. It needs your own
    account on the board and its password once, only at a terminal; the full list comes first, "No" is the default."""
    from orchestrator.Core.deletion import PlanChanged
    from orchestrator.runtime.device import account_removal, person_steps
    from orchestrator.utils.localization import ui_text
    state_dir, store, device_id, _profile = _device_context(ctx, device_name)
    if not _interactive():
        console.print("[red]This needs you at a terminal: your account's password and your yes. Nothing was "
                      "removed.[/red]")
        sys.exit(1)
    try:
        host, port = person_steps.board_address(store, device_id)
    except ValueError as e:
        console.print(f"[red]{escape(str(e))}[/red]")
        sys.exit(1)
    models = what == account_removal.MODELS

    def t(key: str, **values) -> str:
        return ui_text(f"boards.accounts.{key}", "en", **values)

    try:
        console.print(escape(t("login_intro")))
        user = account_removal.check_user(person or click.prompt(t("login_user").rstrip(":")))
        removal = account_removal.BoardRemoval(
            state_dir, device_id, host, port, user, click.prompt(t("login_password").rstrip(":"), hide_input=True),
            via="cli", audit=lambda: _device_audit(ctx, state_dir), lang="en", mode=_framework_mode(ctx),
            signer=_board_signer(ctx), chooser=_tier_chooser(ctx))
        console.print(escape(t("removal_reading", label=device_id)))
        plan = removal.look(what)
        accepted = confirm_deletion(plan, title=t(f"plan_{what}", label=device_id, user=user,
                                                  account=account_removal.ACCOUNT), multiple=models, verb="Remove")
        if accepted is None:
            return
        console.print(escape(t("removing", label=device_id)))
        done = removal.remove(what, accepted)
    except account_removal.RemovalRefused as e:
        console.print(f"[{'yellow' if e.kind == 'none' else 'red'}]{escape(e.text('en'))}[/]")
        sys.exit(0 if e.kind == "none" else 1)
    except person_steps.BoardStepError as e:
        _open_failed(ctx, e, host, port)
        return
    except PlanChanged as e:
        console.print(f"[yellow]{escape(str(e))}[/yellow]")
        sys.exit(1)
    _print_deletion_result(done.result, accepted)
    for note in done.notes:
        console.print(escape(note))


@device.group('ssh')
def device_ssh():
    """The board's SSH server: OpenSSH or Dropbear, the switch between them and the one that is your fallback"""
    pass


def _trusted_device_id(state_dir: Path, name: str) -> str:
    """The device ID of the trusted board `name` (its ID or its label); exits when there is none."""
    from orchestrator.runtime.device.trusted import TrustedDevices
    found = [d.device_id for d in TrustedDevices(state_dir).list() if name in (d.device_id, d.label)]
    if len(found) != 1:
        from orchestrator.runtime.device.ssh_switch_step import SwitchRefused
        console.print(f"[red]{escape(SwitchRefused('not_trusted').text('en'))}[/red]")
        sys.exit(1)
    return found[0]


def _switch_folders(ctx: Optional[FrameworkContext]):
    """The folders of the finished builds, whose "tested on" records follow a board to its new device ID."""
    from orchestrator.Core.artifact_output import artifact_folders
    try:
        return artifact_folders(ctx.framework_manager) if ctx is not None and ctx.framework_manager is not None else ()
    except Exception:  # noqa: BLE001 - the "tested on" records stay; everything else moves
        return ()


def _use_other_server(ctx: FrameworkContext, state_dir: Path, device_id: str) -> None:
    from orchestrator.runtime.device import person_steps, ssh_switch_step
    try:
        done = ssh_switch_step.use_other(state_dir, device_id, via="cli", audit=lambda: _device_audit(ctx, state_dir),
                                         mode=_framework_mode(ctx), output_dirs=_switch_folders(ctx))
    except (ssh_switch_step.SwitchRefused, person_steps.BoardStepError) as e:
        text = e.text("en") if isinstance(e, ssh_switch_step.SwitchRefused) else str(e)
        console.print(f"[red]{escape(text)}[/red]")
        sys.exit(1)
    console.print(f"[green]{escape(person_steps.server_switched_text(done))}[/green]")


@device_ssh.command('show')
@click.argument('device_name', metavar='DEVICE')
@pass_context
def device_ssh_show(ctx: FrameworkContext, device_name: str):
    """Show which SSH server the framework uses on a board, on which port and with which protection of its key, and
    what is known of the other one. Reads the records only."""
    from orchestrator.runtime.device import ssh_servers
    state_dir = _state_dir(ctx)
    view = ssh_servers.overview(state_dir, _trusted_device_id(state_dir, device_name))
    for line in ssh_servers.lines(view, "en") if view is not None else ():
        console.print(escape(line))


@device_ssh.command('switch')
@click.argument('device_name', metavar='DEVICE')
@click.option('--to', 'target', type=click.Choice(["openssh", "dropbear"]), default=None,
              help="The server to switch to (without it: the one the framework does not use now)")
@click.option('--user', 'person', default=None, metavar='NAME',
              help="Your own account on the board (without it you are asked)")
@pass_context
def device_ssh_switch(ctx: FrameworkContext, device_name: str, target: Optional[str], person: Optional[str]):
    """Switch a board to OpenSSH or to Dropbear: the plan and your yes first, then the new server beside the old one,
    its host key, a login with the framework's key, and only then your answer what becomes of the old server. It needs
    your own account on the board with sudo and its password once, only at a terminal."""
    from orchestrator.runtime.device import account_removal, person_steps, ssh_switch_step
    from orchestrator.utils import ssh_trust
    from orchestrator.utils.localization import ui_text
    state_dir = _state_dir(ctx)
    device_id = _trusted_device_id(state_dir, device_name)
    if not _interactive():
        console.print("[red]This needs you at a terminal: your account's password and your answers. Nothing was "
                      "changed.[/red]")
        sys.exit(1)
    try:
        console.print(escape(ui_text("boards.accounts.login_intro", "en")))
        user = account_removal.check_user(
            person or click.prompt(ui_text("boards.accounts.login_user", "en").rstrip(":")))
        step = ssh_switch_step.SshSwitch(
            state_dir, device_id, user,
            click.prompt(ui_text("boards.accounts.login_password", "en").rstrip(":"), hide_input=True), via="cli",
            audit=lambda: _device_audit(ctx, state_dir), chooser=_tier_chooser(ctx), signer=_board_signer(ctx),
            mode=_framework_mode(ctx), output_dirs=_switch_folders(ctx))
        done = step.switch(target or "")
    except (account_removal.RemovalRefused, ssh_switch_step.SwitchRefused) as e:
        console.print(f"[red]{escape(e.text('en'))}[/red]")
        sys.exit(1)
    except (ssh_trust.HostKeyError, person_steps.BoardStepError) as e:
        console.print(f"[red]{escape(str(e))}[/red]")
        sys.exit(1)
    console.print(f"[green]{escape(person_steps.server_switched_text(done))}[/green]")


@device_ssh.command('use')
@click.argument('device_name', metavar='DEVICE')
@pass_context
def device_ssh_use(ctx: FrameworkContext, device_name: str):
    """Use a board's other SSH server from now on, when it runs already and the framework's key signs in there: the
    quick way back and forth, and your fallback when the one in use does not answer. Changes nothing on the board."""
    state_dir = _state_dir(ctx)
    _use_other_server(ctx, state_dir, _trusted_device_id(state_dir, device_name))


@device.group('package')
def device_package():
    """System packages on a board: the packages a bundle names and the clock keeper fake-hwclock, through
    llmcf-install's install_package (apt and dpkg), from the board's own sources or a board preload"""
    pass


@device_package.command('show')
@click.argument('device_name', metavar='DEVICE')
@click.option('--bundle', 'bundle_ids', multiple=True, metavar='BUNDLE', help="Also show what this bundle needs")
@click.option('--read', 'read_now', is_flag=True, help="Read the board's package facts now (over SSH; changes nothing)")
@pass_context
def device_package_show(ctx: FrameworkContext, device_name: str, bundle_ids: Tuple[str, ...], read_now: bool):
    """Show the board's distribution, release and architecture, its package sources, the packages its bundles and
    its clock need, what was missing at the last reading, the board preloads taken in and the last install."""
    from orchestrator.runtime.device import board_packages
    state_dir, store, device_id, _profile = _device_context(ctx, device_name)
    if read_now:
        session = _package_session(ctx, state_dir, store, device_id, "package-facts")
        try:
            board_packages.record_facts(state_dir, device_id, board_packages.read_facts(session.run))
        except board_packages.PackageError as e:
            console.print(f"[red]{escape(str(e))}[/red]")
            sys.exit(1)
        finally:
            session.close()
    for line in board_packages.state_lines(state_dir, device_id, bundle_ids):
        console.print(escape(line))


@device_package.command('install')
@click.argument('device_name', metavar='DEVICE')
@click.argument('packages', nargs=-1, metavar='[PACKAGE]...')
@click.option('--bundle', default=None, metavar='BUNDLE',
              help="The packages of this bundle (all of them without PACKAGE); without it only the clock keeper "
                   "fake-hwclock")
@click.option('--yes', 'assume_yes', is_flag=True, help="No question after the plan")
@pass_context
def device_package_install(ctx: FrameworkContext, device_name: str, packages: Tuple[str, ...], bundle: Optional[str],
                           assume_yes: bool):
    """Install packages of the board's distribution through llmcf-install's install_package: the plan (a dry run)
    first, then your yes. From the board preload taken in for it, else from the board's own sources (in enterprise
    mode only when they are the internal mirror). Needs the board's root readiness."""
    from orchestrator.runtime.device import board_packages
    state_dir, store, device_id, _profile = _device_context(ctx, device_name)
    try:
        scope, words = board_packages.scope_words(state_dir, _package_scope(bundle), packages)
    except (board_packages.PackageError, ValueError, OSError) as e:
        console.print(f"[red]{escape(str(e))}[/red]")
        sys.exit(1)
    session = _package_session(ctx, state_dir, store, device_id, "package-install")
    try:
        try:
            _facts, plan = board_packages.plan_install(session, state_dir, device_id, scope, words,
                                                       config=getattr(ctx, "settings", None))
        except board_packages.PackageError as e:
            console.print(f"[red]{escape(str(e))}[/red]")
            _package_next("board.packages_preload", device_id)
            sys.exit(1)
        for line in board_packages.plan_lines(plan):
            console.print(escape(line))
        if plan.result != "planned":
            sys.exit(1)
        if not plan.listed("would") and plan.values.get("pending") == "0":
            console.print("[green]Everything is in place; nothing to install.[/green]")
            return
        source = ("from the board preload taken in for it" if plan.values.get("source") == "preload"
                  else "from the board's own package sources")
        question = board_packages.INSTALL_QUESTION.format(packages=", ".join(words), board=device_id, source=source)
        if not assume_yes and not (_interactive() and click.confirm(question, default=False)):
            console.print("Nothing was installed" + ("" if _interactive() else
                                                     " (it needs your answer at a terminal, or --yes)") + ".")
            sys.exit(1)
        done = board_packages.apply_install(session, state_dir, device_id, scope, words, via="cli",
                                            audit=_device_audit(ctx, state_dir))
    finally:
        session.close()
    for line in board_packages.plan_lines(done):
        console.print(escape(line))
    if done.result != "ok":
        sys.exit(1)
    console.print("[green]The packages are installed.[/green]")


@device_package.group('preload')
def device_package_preload():
    """The board preload: the packages with their dependencies for a board without a network, fetched on a computer
    with one and checked against the distribution's signed package lists"""
    pass


@device_package_preload.command('write')
@click.argument('device_name', metavar='DEVICE')
@click.argument('packages', nargs=-1, metavar='[PACKAGE]...')
@click.option('--bundle', default=None, metavar='BUNDLE',
              help="The packages of this bundle (all of them without PACKAGE); without it the clock keeper")
@click.option('--out', 'out_dir', type=click.Path(file_okay=False, path_type=Path), required=True,
              help="The folder for preload.sh and preload.ps1")
@click.option('--distribution', type=click.Choice(['debian', 'ubuntu', 'raspbian']), default=None,
              help="For a board whose packages were never read: its distribution")
@click.option('--release', default=None, metavar='CODENAME', help="... its release (bookworm, noble, ...)")
@click.option('--arch', default=None, metavar='ARCH', help="... its architecture (arm64, armhf, amd64)")
@click.option('--archive', 'archives', multiple=True, type=click.Choice(['raspberrypi', 'armbian']),
              help="... the more archives it uses (Raspberry Pi OS, Armbian)")
@pass_context
def device_package_preload_write(ctx: FrameworkContext, device_name: str, packages: Tuple[str, ...],
                                 bundle: Optional[str], out_dir: Path, distribution: Optional[str],
                                 release: Optional[str], arch: Optional[str], archives: Tuple[str, ...]):
    """Write preload.sh and preload.ps1 for exactly these packages on the board's distribution, release and
    architecture (as its last package reading found them). Run one on a computer with a network and Python 3, then
    give llmcf the archive: llm-cli device package preload take DEVICE FILE."""
    from orchestrator.runtime.device import board_packages
    state_dir, _store, device_id, _profile = _device_context(ctx, device_name)
    try:
        scope, words = board_packages.scope_words(state_dir, _package_scope(bundle), packages)
        recipe = board_packages.recipe_for(state_dir, device_id, scope, words, distribution=distribution or "",
                                           release=release or "", arch=arch or "", archives=archives)
        sh, ps, what = board_packages.write_preload(recipe, out_dir)
    except (board_packages.PackageError, ValueError, OSError) as e:
        console.print(f"[red]{escape(str(e))}[/red]")
        sys.exit(1)
    console.print(f"Written: {escape(str(sh))}")
    console.print(f"Written: {escape(str(ps))}")
    console.print(f"It fetches: {escape(what)}.")
    console.print("Run one on a computer with a network (sh preload.sh, or powershell -ExecutionPolicy Bypass -File "
                  "preload.ps1) and bring the archive back" + (f"; it is for bundle {bundle} (--bundle)" if bundle
                                                               else "") + ".")
    _package_next("board.packages_take", device_id)


@device_package_preload.command('take')
@click.argument('device_name', metavar='DEVICE')
@click.argument('archive', metavar='FILE')
@click.option('--bundle', default=None, metavar='BUNDLE', help="The bundle the preload is for (without it: the board's "
                                                               "own packages, the clock keeper)")
@click.option('--on-board', 'on_board', is_flag=True,
              help="FILE is on the board already (brought by USB into the board account's home): taken in there")
@pass_context
def device_package_preload_take(ctx: FrameworkContext, device_name: str, archive: str, bundle: Optional[str],
                                on_board: bool):
    """Check a board preload (its files, the distribution's signatures with the pinned keys, every package) and copy
    it to the board over SSH, where llmcf-install takes it for the next install; or take one the person brought to the
    board by USB (--on-board)."""
    from orchestrator.runtime.device import board_packages
    state_dir, store, device_id, _profile = _device_context(ctx, device_name)
    scope = _package_scope(bundle)
    if not on_board:
        path = Path(archive)
        if not path.is_file():
            console.print(f"[red]{escape(archive)} is not a file.[/red]")
            sys.exit(1)
        try:   # checked before any connection: a damaged or foreign archive never reaches the board
            board_packages.check_preload(path)
        except board_packages.PackageError as e:
            console.print(f"[red]{escape(str(e))}[/red]")
            sys.exit(1)
    session = _package_session(ctx, state_dir, store, device_id, "package-take")
    try:
        if on_board:
            manifest = board_packages.take_on_board(session, state_dir, device_id, archive, scope, via="cli",
                                                    audit=_device_audit(ctx, state_dir))
        else:
            manifest = board_packages.take_preload(session, state_dir, device_id, Path(archive), scope, via="cli",
                                                   audit=_device_audit(ctx, state_dir),
                                                   tell=lambda text: console.print(escape(text)))
    except (board_packages.PackageError, OSError) as e:
        console.print(f"[red]{escape(str(e))}[/red]")
        sys.exit(1)
    finally:
        session.close()
    console.print(f"[green]The board preload is taken in for {escape(scope)}"
                  + (f" ({escape(manifest.get('debs', ''))})" if manifest.get("debs") else "") + ".[/green]")
    _package_next("board.packages", device_id)


@device.group('runtime')
def device_runtime():
    """The self-built llama.cpp runtime of a device: plan, build, deploy, verify"""
    pass


@device_runtime.command('plan')
@click.argument('device_name', metavar='DEVICE')
@click.option('--json', 'as_json', is_flag=True, help='The whole plan as JSON')
@pass_context
def device_runtime_plan(ctx: FrameworkContext, device_name: str, as_json: bool):
    """Show the cross build planned from the device's own probe profile"""
    from orchestrator.runtime.build.store import BuildStore
    from orchestrator.runtime.device.steps import plan_view
    state_dir, _store, device_id, profile = _device_context(ctx, device_name)
    plan = _device_plan(profile)
    if as_json:
        click.echo(plan.to_json(), nl=False)
        return
    view = plan_view(plan, BuildStore(state_dir).find(plan))
    target, builder = view["target"], view["builder"]
    cpu = view["cpu_arm_arch"] or ("all variants" if view["cpu_all_variants"] else "x86 features of the probe")
    console.print(f"Device {device_id}: {target['os']}/{target['arch']}, {target.get('libc')} "
                  f"{target.get('libc_version')}")
    console.print(f"Builder: container {builder.get('base')} ({builder.get('libc')} {builder.get('libc_version')}, "
                  f"GCC {builder.get('gcc')}), without network")
    console.print(f"CPU: {cpu}, OpenMP {view['openmp']}, C++ runtime linked statically: "
                  f"{'yes' if view['static_libstdcxx'] else 'no'}")
    from orchestrator.runtime.build.recipe import cpu_feature_lines
    for line in cpu_feature_lines({"used": view["cpu_features_used"], "unusable": view["cpu_features_unusable"]}):
        console.print(escape(line) if not line.startswith("The machine") else f"[yellow]{escape(line)}[/yellow]")
    console.print(f"Programs: {', '.join(view['programs'])}"
                  + (f"; with {', '.join(view['runtime_libs'])}" if view["runtime_libs"] else ""))
    console.print(f"Build ID: {view['build_id']}")
    for note in view["notes"]:
        console.print(f"[yellow]{escape(note)}[/yellow]")
    console.print("Built: yes, " + view["built_path"] if view["built"] else "Built: no (llm-cli device runtime build "
                  f"{device_id})")


@device_runtime.command('build')
@click.argument('device_name', metavar='DEVICE')
@click.option('--jobs', '-j', type=click.IntRange(1, 256), default=None,
              help='Parallel compile jobs (default: CPUs, limited by the available memory)')
@click.option('--mirror', default=None, metavar='URL', help='Fetch the pinned source from this mirror')
@click.option('--yes', '-y', is_flag=True, help='Fetch the pinned source without asking when it is not cached')
@pass_context
def device_runtime_build(ctx: FrameworkContext, device_name: str, jobs: Optional[int], mirror: Optional[str],
                         yes: bool):
    """Cross-build llama.cpp for the device in the builder container (no network) and package the tarball"""
    from orchestrator.runtime.build.source import SourceError
    from orchestrator.runtime.build.store import BuildFailed, StoreError
    from orchestrator.runtime.device import steps
    from orchestrator.runtime.device.package import DeviceRuntimeStore, PackageError
    state_dir, _store, device_id, profile = _device_context(ctx, device_name)
    plan = _device_plan(profile)
    source = _pinned_llama_source()
    fetching = []   # the console status while the pinned source is fetched

    def may_fetch() -> bool:
        return yes or (_interactive() and click.confirm(
            f"The pinned llama.cpp source ({source.tag}, commit {source.commit[:12]}, about 215 MB) is not cached yet. "
            "Fetch it now?", default=True))

    def on_step(kind: str, build) -> None:
        if kind == "fetch":
            fetching.append(console.status("Fetching the pinned llama.cpp source ..."))
            fetching[-1].start()
        elif kind == "fetched" and fetching:
            fetching.pop().stop()
        elif kind == "build":
            console.print(f"Building llama.cpp {source.tag} for device {device_id} ({plan.target['arch']}, "
                          f"{plan.target.get('libc')} {plan.target.get('libc_version')}) in the builder container "
                          f"{plan.builder.get('base')} ...")
        elif kind == "stored":
            console.print(f"Build {build.build_id[:16]} for this device is already stored; packaging it.")

    try:
        built = steps.build_runtime(state_dir, device_id, profile, plan, source, jobs=jobs, mirror=mirror,
                                    may_fetch=may_fetch, on_step=on_step,
                                    log=lambda msg: console.print(escape(msg)), settings=_settings(ctx)[0])
    except steps.SourceDeclined:
        console.print("[red]The build needs the pinned source (or llm-cli ditto runtime import-source on a machine "
                      "without internet).[/red]")
        sys.exit(1)
    except BuildFailed as e:
        console.print(f"[red]{escape(str(e))}[/red]")
        if e.log:
            console.print(f"Logs: {escape(str(e.log))}")
        sys.exit(1)
    except (SourceError, StoreError, PackageError) as e:
        console.print(f"[red]{escape(str(e))}[/red]")
        sys.exit(1)
    finally:
        while fetching:
            fetching.pop().stop()
    build, packaged, devices = built.build, built.packaged, DeviceRuntimeStore(state_dir, device_id)
    console.print(f"[bold green]Device runtime ready:[/bold green] {escape(str(packaged.path))}")
    _say_older_packages(devices, build)
    console.print(f"sha256 {packaged.sha256}; format checked here (ELF, glibc symbol versions, no shared C++ runtime); "
                  "the programs run their checks on the device during the deployment.")
    console.print(f"Next: llm-cli device runtime deploy {device_id}")


def _say_older_packages(devices, build) -> None:
    """Says how many older runtime packages of the device are kept (the framework deletes none by itself)."""
    from orchestrator.runtime.device.steps import older_package_count
    older = older_package_count(devices, build)
    if older:
        console.print(f"[dim]{older} older runtime package(s) of this device kept; the framework deletes none "
                      f"by itself. 'llm-cli device runtime prune {devices.device_id}' lists them for you to delete."
                      "[/dim]")


def _stored_runtime(state_dir: Path, device_id: str, profile):
    """The stored build of the device's plan and its checked tarball (steps.stored_runtime, as the Boards window finds
    them); exits with the reason and the next step when there is none."""
    from orchestrator.runtime.build.recipe import PlanError
    from orchestrator.runtime.device.package import PackageError
    from orchestrator.runtime.device import steps
    try:
        return steps.stored_runtime(state_dir, device_id, profile, _pinned_llama_source)
    except PlanError as e:
        _no_plan(e)
    except steps.NotBuilt:
        console.print(f"[red]The runtime for this device is not built yet (or the device's profile changed): "
                      f"llm-cli device runtime build {device_id}[/red]")
        sys.exit(1)
    except (steps.PackageNeedsSource, PackageError) as e:
        _package_refused(e, device_id)


def _package_refused(error, device_id: str) -> None:
    """The words for a stored build whose tarball cannot be used: it needs the pinned source to be packaged again,
    or the package's own reason; exits with 1."""
    from orchestrator.runtime.device import steps
    if isinstance(error, steps.PackageNeedsSource):
        console.print("[red]The tarball must be packaged again, which needs the pinned source (its licence text): "
                      f"run llm-cli device runtime build {device_id}.[/red]")
    else:
        console.print(f"[red]{escape(str(error))}[/red]")
    sys.exit(1)


@device_runtime.command('prune')
@click.argument('device_name', metavar='DEVICE')
@click.option('--on-device', is_flag=True,
              help="List the older runtime builds on the device itself (over SSH) instead of the packages on this "
                   "computer; never the active build, never one a running program uses")
@pass_context
def device_runtime_prune(ctx: FrameworkContext, device_name: str, on_device: bool):
    """List the device's older runtime packages and delete the ones you pick, after you confirm them in a terminal
    (nothing preselected; never the package of the build deployed last)"""
    from orchestrator.Core.deletion import PlanChanged, size_text
    from orchestrator.runtime.device.package import DeviceRuntimeStore
    state_dir, store, device_id, _profile = _device_context(ctx, device_name)
    if on_device:
        _prune_on_device(ctx, state_dir, store, device_id)
        return
    devices = DeviceRuntimeStore(state_dir, device_id)
    plan = devices.cleanup_plan()
    if plan is None:
        console.print(f"No older runtime packages of device {device_id}: the one of the build deployed last is never "
                      "listed.")
        return
    accepted = confirm_deletion(plan, title=f"Runtime packages of device {device_id} ({len(plan.items)} files, "
                                            f"{size_text(plan.total_bytes)})",
                                multiple=True, again=f"llm-cli device runtime prune {device_id}")
    if accepted is None:
        return
    trash, audit = _person_trash(ctx, state_dir)
    try:
        result = devices.delete_packages(accepted, state_dir, trash=trash, audit=audit)
    except (PlanChanged, PermissionError, RuntimeError) as e:
        console.print(f"[yellow]{escape(str(e))}[/yellow]")
        return
    _print_deletion_result(result, accepted)


def _prune_on_device(ctx: FrameworkContext, state_dir: Path, store, device_id: str) -> None:
    """The older runtime builds on the device (round 5 f): a deployment keeps every one of them, and this lists them
    with their full path on the device, size and what each is; exactly the ones you tick are removed after your yes
    at a terminal (nothing ticked, "No" by default). A board has no trash, so a removal is for good."""
    from orchestrator.Core.deletion import PlanChanged, size_text
    from orchestrator.runtime.device import person_steps
    from orchestrator.runtime.device.remote import RemoteError, RemoteShell
    settings = _deploy_settings(store, device_id)
    if settings.ssh_user is None:
        console.print(f"[red]No SSH user is set for device {device_id} (llm-cli device settings ... --user).[/red]")
        sys.exit(1)
    try:
        host, port = person_steps.board_address(store, device_id)
    except ValueError as e:
        console.print(f"[red]{escape(str(e))}[/red]")
        sys.exit(1)
    client = _connect_device(state_dir, device_id, host, port, settings.ssh_user, None)
    try:
        shell = RemoteShell(client)
        prune = person_steps.list_board_builds(shell, state_dir, device_id)
        if prune.busy:
            console.print(f"Not listed, because a running program uses them: {', '.join(prune.busy)}.")
        plan = prune.plan
        if plan is None:
            console.print(f"No older runtime builds on device {device_id} to remove: the active build is never "
                          "listed.")
            return
        accepted = confirm_deletion(plan, title=f"Runtime builds on device {device_id} ({len(plan.items)}, "
                                                f"{size_text(plan.total_bytes)}; a board has no trash)",
                                    multiple=True, verb="Remove",
                                    again=f"llm-cli device runtime prune {device_id} --on-device")
        if accepted is None:
            return
        try:
            result = person_steps.remove_board_builds(shell, accepted, prune, device_id, _device_audit(ctx, state_dir))
        except (PlanChanged, PermissionError, RuntimeError) as e:
            console.print(f"[yellow]{escape(str(e))}[/yellow]")
            return
    except RemoteError as e:
        _board_step_failed(ctx, e, host, port)
    finally:
        client.close()
    _print_deletion_result(result, accepted)


@device_runtime.command('deploy')
@click.argument('device_name', metavar='DEVICE')
@click.option('--user', 'ssh_user', default=None, help='SSH user for this deployment (default: the deploy settings)')
@device_password_options("Only for a device that is not paired yet")
@click.option('--bench-model', default=None, metavar='PATH',
              help='A model file on the device for the short llama-bench check (relative: in the home folder)')
@click.option('--allow-untrusted-model', is_flag=True,
              help='Run the short benchmark also with a model that is not a catalog model (written to the audit log)')
@_server_account_options
@pass_context
def device_runtime_deploy(ctx: FrameworkContext, device_name: str, ssh_user: Optional[str], password: Optional[str],
                          password_stdin: bool, bench_model: Optional[str], allow_untrusted_model: bool,
                          server_account: Optional[str], device_groups: Optional[str]):
    """Install the built runtime on the device over SSH as the deploy settings say, then check it there"""
    password = _device_password(password, password_stdin)
    from orchestrator.runtime.device import steps
    from orchestrator.runtime.device.person_steps import BoardStepError, board_address, change_settings
    from orchestrator.runtime.device.remote import RemoteError
    from orchestrator.runtime.device.settings import SERVER_ACCOUNT_REASONS, SettingsError
    state_dir, store, device_id, profile = _device_context(ctx, device_name)
    settings = _deploy_settings(store, device_id)
    choice = {k: v for k, v in (("server_account", server_account), ("device_groups", device_groups))
              if v is not None}
    if choice:   # kept with the board: the next deployment, an AI's too, takes the last choice
        reason = settings.server_account_reason(profile)
        if reason and (server_account == "engine" or device_groups == "yes"):
            raise click.UsageError(SERVER_ACCOUNT_REASONS[reason])
        try:
            settings = change_settings(store, device_id, profile, settings, choice, may_use_sudo=lambda: False,
                                       record_sudo_consent=lambda: None, stamp=_utc_stamp,
                                       record_groups_answer=lambda a: _record_groups_answer(ctx, device_id, a))
        except BoardStepError as e:
            console.print(f"[red]{escape(str(e))}[/red]")
            sys.exit(1)
    if ssh_user is not None:
        try:
            settings = settings.changed(ssh_user=ssh_user)
        except SettingsError as e:
            raise click.UsageError(str(e))
    if settings.ssh_user is None:
        console.print(f"[red]No SSH user is set for device {device_id}: llm-cli device settings {device_id} --user "
                      "NAME (or --user for this deployment).[/red]")
        sys.exit(1)
    problems = settings.problems(profile)
    if problems:
        for problem in problems:
            console.print(f"[red]{escape(problem)}[/red]")
        console.print("[red]Nothing was deployed; change the deploy settings first (llm-cli device settings).[/red]")
        sys.exit(1)
    from orchestrator.runtime.device.steps import kv_choice_of
    kv = kv_choice_of(settings, profile, state_dir, device_id)
    stored = _stored_runtime(state_dir, device_id, profile)
    build, devices = stored.build, stored.devices
    try:
        host, port = board_address(store, device_id)
    except ValueError as e:
        console.print(f"[red]{escape(str(e))}[/red]")
        sys.exit(1)
    source = _pinned_llama_source()
    user = settings.ssh_user
    # The one flow of the device runtime's deploy (steps.deploy_runtime_flow, also the Boards window's and the AI's):
    # this command's login, the board's trust record (trusted by you when it was probed, logged in to with the
    # framework's key now), the question about an untrusted benchmark model, asked before anything changes on the
    # device (decision D23: only after consent), and the "tested on" record. Design 3.8 and P6: the new build is
    # checked in its own folder and becomes current only if it passes; only then is its record saved.
    hooks = steps.DeployHooks(
        open_board=lambda: _open_device(state_dir, device_id, host, port, user, password, ctx=ctx,
                                        step="runtime_deploy"),
        remember=lambda key: _remember_device(ctx, host, port, user, key, paired=True),
        choose_bench=lambda shell, home: _bench_model_choice(ctx, shell, home, bench_model, allow_untrusted_model,
                                                             device_id, user),
        tested_on=lambda report, digest, build_id, kind: _board_test_builds(ctx, store, device_id, profile, report,
                                                                            digest, build_id, source, kind),
        progress=lambda msg: console.print(escape(msg)),
        signer=_board_signer(ctx))
    try:
        flow = steps.deploy_runtime_flow(state_dir, device_id, profile, settings, hooks=hooks, build=build,
                                         packaged=stored.packaged, source=source, arch=str(stored.plan.target["arch"]))
    except steps.RootUser:
        console.print("[red]The SSH user on the device is root: the runtime never runs as root. Deploy as an "
                      "unprivileged user (llm-cli device settings DEVICE --user NAME).[/red]")
        sys.exit(1)
    except RemoteError as e:
        _board_step_failed(ctx, e, host, port)
    outcome = flow.outcome
    result, report = outcome.result, outcome.report
    if not outcome.ok:
        console.print(f"[red]Build {build.build_id[:16]} did not pass its checks on the device; it was not "
                      "activated.[/red]")
        if report is not None:
            _print_report(report, _config_language(ctx))
        for note in result.notes:
            console.print(f"[yellow]{escape(note)}[/yellow]")
        sys.exit(1)
    console.print(f"[bold green]Deployed[/bold green] build {build.build_id[:16]} to {escape(result.root)}"
                  + (f" (previous {result.previous} kept)" if result.previous else ""))
    _print_report(report, _config_language(ctx))
    _say_board_test(ctx, store, device_id, profile, flow.tested)
    for note in result.notes:
        console.print(f"[yellow]{escape(note)}[/yellow]")
    _say_older_packages(devices, build)
    console.print(f"KV cache: {escape(_kv_text(ctx, kv))}")
    if settings.install == "systemd":
        console.print(f"systemd unit: {'started' if result.unit_started else 'enabled'}; the server runs as "
                      f"{_server_account_text(settings, profile)} and listens on 127.0.0.1:{settings.port} with the "
                      f"key in {settings.server_key}")
    else:
        # The note above names the start command (the port when it is not the default, the KV cache).
        console.print(f"The server listens on 127.0.0.1:{settings.port}, key in "
                      "~/.config/llm-framework/llama-server.key; stop, status and serve (foreground) work the same "
                      "way.")
    if flow.needs_measurement:
        console.print(f"[yellow]{escape(steps.NEEDS_MEASUREMENT)}[/yellow]")
        console.print("The benchmark on the board: llm-cli device runtime verify DEVICE --bench-model PATH")


@device_runtime.command('verify')
@click.argument('device_name', metavar='DEVICE')
@click.option('--user', 'ssh_user', default=None, help='SSH user (default: the deploy settings)')
@click.option('--bench-model', default=None, metavar='PATH',
              help='A model file on the device for the short llama-bench check (relative: in the home folder)')
@click.option('--allow-untrusted-model', is_flag=True,
              help='Run the short benchmark also with a model that is not a catalog model (written to the audit log)')
@pass_context
def device_runtime_verify(ctx: FrameworkContext, device_name: str, ssh_user: Optional[str],
                          bench_model: Optional[str], allow_untrusted_model: bool):
    """Check the deployed runtime on the device again (as the account that runs its server, never as root)"""
    from orchestrator.runtime.device import steps
    from orchestrator.runtime.device.package import DeviceRuntimeStore
    from orchestrator.runtime.device.person_steps import board_address
    from orchestrator.runtime.device.remote import RemoteError, RemoteShell, read_facts
    from orchestrator.runtime.device.settings import SettingsError
    state_dir, store, device_id, profile = _device_context(ctx, device_name)
    settings = _deploy_settings(store, device_id)
    try:
        user = settings.changed(ssh_user=ssh_user).ssh_user if ssh_user else settings.ssh_user
    except SettingsError as e:
        raise click.UsageError(str(e))
    if user is None:
        console.print(f"[red]No SSH user is set for device {device_id} (llm-cli device settings ... --user).[/red]")
        sys.exit(1)
    devices = DeviceRuntimeStore(state_dir, device_id)
    record = devices.record()
    if not record:
        console.print(f"[red]Nothing was deployed to device {device_id} yet (llm-cli device runtime deploy).[/red]")
        sys.exit(1)
    plan_verify = steps.deployed_verify_plan(state_dir, record, lambda: _device_plan(profile))
    try:
        host, port = board_address(store, device_id)
    except ValueError as e:
        console.print(f"[red]{escape(str(e))}[/red]")
        sys.exit(1)
    source = _pinned_llama_source()
    client = _connect_device(state_dir, device_id, host, port, user, None, ctx=ctx, step="verify")
    try:
        shell = RemoteShell(client)
        facts = read_facts(shell)
        if facts.uid == 0:
            console.print("[red]The SSH user is root; the checks run as the unprivileged user only.[/red]")
            sys.exit(1)
        model_path, allowed, digest = _bench_choice(ctx, shell, facts.models_home, bench_model,
                                                    allow_untrusted_model, device_id, user)
        report = steps.check_runtime(shell, state_dir=state_dir, device_id=device_id, home=facts.home, record=record,
                                     plan_verify=plan_verify, source=source, port=settings.port,
                                     bench=steps.BenchChoice(model_path, allowed, digest),
                                     kv_chosen=settings.kv_cache)
    except RemoteError as e:
        _board_step_failed(ctx, e, host, port)
    finally:
        client.close()
    console.print(f"Device {device_id}, build {record['build_id'][:16]}:")
    _print_report(report, _config_language(ctx))
    _record_board_test(ctx, store, device_id, profile, report, digest if allowed else None, record["build_id"],
                       source, steps.kv_choice_of(settings, profile, state_dir, device_id).kind)
    if not report.ok:
        sys.exit(1)


@device_runtime.command('status')
@click.argument('device_name', metavar='DEVICE')
@click.option('--json', 'as_json', is_flag=True, help='Machine-readable output')
@pass_context
def device_runtime_status(ctx: FrameworkContext, device_name: str, as_json: bool):
    """What is deployed on the device and whether it still matches the device's profile and the pin"""
    from orchestrator.runtime.device.steps import runtime_status
    state_dir, store, device_id, profile = _device_context(ctx, device_name)
    plan = _device_plan(profile)
    status = runtime_status(state_dir, device_id, plan)
    record, built = status["deployed"] or {}, status["built"]
    if as_json:
        click.echo(json.dumps(status, indent=2, sort_keys=True))
        return
    console.print(f"Device {device_id}: planned build {plan.build_id[:16]} "
                  f"({'built' if built else 'not built yet'})")
    if not record:
        console.print("Deployed: nothing yet")
        return
    report = record.get("verification") or {}
    console.print(f"Deployed: build {record['build_id'][:16]} on {escape(str(record.get('deployed_at')))} "
                  f"({escape(str(record.get('install')))}), checks on the device "
                  f"{'passed' if report.get('ok') else 'failed'} ({escape(str(record.get('verified_at')))})")
    if record.get("kv_cache"):
        console.print(f"KV cache at that deployment: {escape(str(record['kv_cache']))}")
    from orchestrator.runtime.device import measure
    from orchestrator.runtime.device.steps import board_limits_of
    for line in measure.person_lines(board_limits_of(state_dir, device_id), _config_language(ctx)):
        console.print(escape(line))
    if not status["current"]:
        console.print("[yellow]The deployed build is not the one planned now (the profile, the pin or the recipe "
                      "changed): build and deploy again.[/yellow]")


# ============================================================================
# BOARD BUNDLE COMMANDS (deploy way 3: orchestrator/runtime/bundle/, the same steps as Boards > Board bundle...)
# ============================================================================

def _bundle_framework(ctx: FrameworkContext):
    """The framework this command's bundle steps read: the booted one, else its settings and installation folder
    without booting it (the catalog's community blocks and the cached community index need no keyring)."""
    if getattr(ctx, "_initialized", False) and ctx.framework_manager is not None:
        return ctx.framework_manager
    from types import SimpleNamespace
    from orchestrator.Core.framework import APP_ROOT, FrameworkInfo
    config, _ = _settings(ctx)
    return SimpleNamespace(config=config, info=FrameworkInfo(installation_path=APP_ROOT))


def _bundle_store(ctx: FrameworkContext):
    from orchestrator.runtime.bundle.generator import BundleStore
    return BundleStore(_state_dir(ctx))


def _bundle_get(ctx: FrameworkContext, bundle_id: str):
    from orchestrator.runtime.bundle.generator import BundleError
    store = _bundle_store(ctx)
    try:
        return store, store.get(bundle_id)
    except BundleError as e:
        console.print(f"[red]{escape(str(e))}[/red]")
        sys.exit(1)


def _bundle_signer(ctx: FrameworkContext):
    """The framework's board signer the bundle is signed with (board_ops.framework_signer: the person's signing key
    from the framework's secrets store; the framework boots for it). None when the store cannot give it: build_bundle
    then refuses with the reason, nothing is built unsigned."""
    from orchestrator.runtime.device import board_ops
    ctx.require_framework()
    return board_ops.framework_signer(ctx.framework_manager)


def bundle_choice_options(func):
    """The person's choice of a bundle (`bundle plan` and `bundle build`): a preset and/or blocks, the variables and
    the files of each component (service.selection_from reads them)."""
    options = [
        click.option('--preset', default=None, help='Start from a preset: llm, voice or stt'),
        click.option('--block', 'blocks', multiple=True, metavar='ID',
                     help="A building block (repeatable; 'llm-cli bundle block list' lists them)"),
        click.option('--set', 'sets', multiple=True, metavar='COMPONENT.NAME=VALUE',
                     help='A variable of a component, checked against its type (repeatable)'),
        click.option('--file', 'files', multiple=True, metavar='COMPONENT.ROLE=PATH',
                     help='A local file for a component (repeatable): hashed and copied into the bundle'),
        click.option('--online', multiple=True, metavar='COMPONENT.ROLE=URL',
                     help='A pinned online item instead of a file (needs --sha256 and --size)'),
        click.option('--sha256', 'sha256', multiple=True, metavar='COMPONENT.ROLE=HEX', help='The pinned sha256'),
        click.option('--size', 'sizes', multiple=True, metavar='COMPONENT.ROLE=BYTES', help='The pinned size'),
        click.option('--licence', 'licences', multiple=True, metavar='COMPONENT.ROLE=ID',
                     help="The model's licence (SPDX id or a short word)"),
        click.option('--unprivileged-only', is_flag=True,
                     help='Skip the root actions (no autostart unit); everything else is installed'),
        click.option('--accept-terms', 'accept_terms', multiple=True, metavar='BLOCK',
                     help="Accept the licence terms of a block you have read (repeatable; 'llm-cli bundle plan' "
                          "shows them in full)"),
        click.option('--without-measurement', is_flag=True,
                     help="Your yes to plan a language model on a board that was not measured yet (the probe's "
                          "declared memory is used then; the benchmark on the board measures it)"),
        click.option('--accept-memory-risk', 'accept_memory_risk', is_flag=True,
                     help="Your yes to a bundle the board's memory does not hold: it is built with a warning, and "
                          "the board swaps and runs much slower"),
        click.option('--engines', type=click.Choice(['together', 'in-turn']), default='together',
                     show_default=True,
                     help="The engines (language model, speech, vision) all together, or in turn: the gateway "
                          "loads them one after another when the board's memory cannot hold them together (the "
                          "plan always shows whether all together fits)"),
    ]
    for option in reversed(options):
        func = option(func)
    return func


def _bundle_plan(ctx: FrameworkContext, device_name: str, choice: Dict[str, Any], allow_own: bool = False,
                 accepted: Iterable[str] = ()):
    """(state dir, device ID, plan) of the person's choice for a stored board (service.plan_for_device with the
    framework's block catalog and the verified cached index, so a revoked block is not used). `accepted` (and the
    --accept-terms of `choice`): the blocks whose licence terms the person accepted (service.accept_terms)."""
    from orchestrator.Core.config_manager import framework_mode
    from orchestrator.runtime.bundle import blocks as blk
    from orchestrator.runtime.bundle import service
    from orchestrator.runtime.bundle.generator import BundleError
    state_dir, _store, device_id, profile = _device_context(ctx, device_name)
    framework = _bundle_framework(ctx)
    config = getattr(framework, "config", None)
    app_root, index = service.catalog_sources(framework)
    choice = dict(choice)
    terms = list(choice.pop("accept_terms", ()) or ()) + list(accepted)
    unmeasured_ok = bool(choice.pop("without_measurement", False))
    memory_risk_ok = bool(choice.pop("accept_memory_risk", False))
    try:
        selection = service.selection_from(**choice)
        service.accept_terms(blk.load_catalog(app_root, index=index), selection, terms)
        plan = service.plan_for_device(state_dir, device_id, selection, config=config, app_root=app_root,
                                       mode=framework_mode(config), allow_own=allow_own, profile=profile,
                                       index=index, framework=framework, unmeasured_ok=unmeasured_ok,
                                       memory_risk_ok=memory_risk_ok)
    except BundleError as e:
        console.print(f"[red]{escape(str(e))}[/red]")
        sys.exit(1)
    return state_dir, device_id, plan


def _print_bundle_terms(plan, app_root=None, index=None) -> None:
    """The full licence terms of every block the plan still waits for (the person reads them before accepting)."""
    from orchestrator.runtime.bundle import blocks as blk
    if not plan.terms_needed:
        return
    catalog = blk.load_catalog(app_root, index=index)
    for block_id in plan.terms_needed:
        block = catalog.get(block_id)
        if block is not None:
            console.print(f"[bold]Licence terms of block {escape(block_id)}[/bold]")
            console.print(escape(block.terms_text()))


def _bundle_offer_components(ctx: FrameworkContext, device_name: str, state_dir, device_id: str, plan) -> bool:
    """When the plan waits only for board packages the framework builds (whisper.cpp, llama.cpp), asks the person
    (service.COMPONENT_QUESTION, "No" as the default) and builds them through the one self-build path
    (service.build_components). True when something was built (the caller plans again)."""
    from orchestrator.runtime.bundle import service
    from orchestrator.runtime.bundle.generator import BundleError
    if not plan.missing_runtimes or not _interactive():
        return False
    if not click.confirm(service.component_question(plan.missing_runtimes, device_name), default=False):
        console.print("Nothing was built.")
        return False
    profile = service.device_profile(state_dir, device_id)
    framework = _bundle_framework(ctx)
    try:
        service.build_components(state_dir, device_id, profile, plan.missing_runtimes,
                                 settings=getattr(framework, "config", None),
                                 say=lambda msg: console.print(escape(msg)))
    except BundleError as e:
        console.print(f"[red]{escape(str(e))}[/red]")
        sys.exit(1)
    return True


def _print_bundle_plan(plan, lang: Optional[str] = None) -> None:
    from orchestrator.runtime.bundle import service
    for line in plan.lines():
        style = "red" if line.lstrip().startswith("problem:") else (
            "yellow" if line.lstrip().startswith("warning:") else "")
        console.print(f"[{style}]{escape(line)}[/{style}]" if style else escape(line))
    for line in service.engines_lines(plan, lang):
        console.print(escape(line))


@cli.group()
def bundle():
    """The board bundle (deploy way 3): building blocks, the plan, the signed bundle and its installer on a board"""
    pass


@bundle.command('plan')
@click.argument('device_name', metavar='DEVICE')
@bundle_choice_options
@click.option('--json', 'as_json', is_flag=True, help='The plan as labels (no paths, no accounts) in JSON')
@pass_context
def bundle_plan(ctx: FrameworkContext, device_name: str, as_json: bool, **choice):
    """Show the full plan of a bundle for a stored board before anything is built or sent: its components and
    variables, every file with its source and size, the root actions that need llmcf-install, and the checks against
    the board's probe"""
    _state, _device_id, plan = _bundle_plan(ctx, device_name, choice)
    if as_json:
        click.echo(json.dumps(plan.labels(), indent=2, sort_keys=True))
    else:
        _print_bundle_plan(plan, _config_language(ctx))
        from orchestrator.runtime.bundle import service
        _print_bundle_terms(plan, *service.catalog_sources(_bundle_framework(ctx)))
    if not plan.ok:
        sys.exit(1)


@bundle.command('build')
@click.argument('device_name', metavar='DEVICE')
@bundle_choice_options
@click.option('--allow-own', is_flag=True, help='Use your own unsigned blocks without the question (private mode)')
@pass_context
def bundle_build(ctx: FrameworkContext, device_name: str, allow_own: bool, **choice):
    """Plan the bundle, show the plan and build it into this framework's bundle store, signed with the framework's
    board key (nothing is sent to the board)"""
    from orchestrator.runtime.bundle import service
    from orchestrator.runtime.bundle.generator import BundleError
    state_dir, device_id, plan = _bundle_plan(ctx, device_name, choice, allow_own)
    if not plan.ok and plan.own_blocks and not allow_own and set(plan.problems) == {
            p for p in plan.problems if "is not signed: it is used only after your yes" in p}:
        _print_bundle_plan(plan, _config_language(ctx))
        if not (_interactive() and click.confirm(f"Use your own unsigned blocks {', '.join(plan.own_blocks)}? "
                                                 "Nobody else checked them.", default=False)):
            console.print("Nothing was built.")
            sys.exit(1)
        state_dir, device_id, plan = _bundle_plan(ctx, device_name, choice, True)
        allow_own = True
    accepted: List[str] = []
    if plan.terms_needed and _interactive():
        # the person reads each block's terms in full and accepts them, "No" as the default; nothing of the block is
        # built, sent or fetched before
        _print_bundle_plan(plan, _config_language(ctx))
        app_root, index = service.catalog_sources(_bundle_framework(ctx))
        _print_bundle_terms(plan, app_root, index)
        for block_id in plan.terms_needed:
            if not click.confirm(f"Accept the licence terms of block {block_id} shown above?", default=False):
                console.print("Nothing was built.")
                sys.exit(1)
            accepted.append(block_id)
        state_dir, device_id, plan = _bundle_plan(ctx, device_name, choice, allow_own, accepted)
    if plan.missing_runtimes and _interactive():
        # the plan once before the question; after a "No" nothing more is printed (it said "Nothing was built.")
        _print_bundle_plan(plan, _config_language(ctx))
        if not _bundle_offer_components(ctx, device_name, state_dir, device_id, plan):
            sys.exit(1)
        state_dir, device_id, plan = _bundle_plan(ctx, device_name, choice, allow_own, accepted)
    _print_bundle_plan(plan, _config_language(ctx))
    if not plan.ok:
        console.print("[red]Nothing was built.[/red]")
        sys.exit(1)
    try:
        # a bundle with root actions carries llmcf-install for its board (built once per architecture, then kept)
        signer = _bundle_signer(ctx)
        built = service.build_for(plan, _bundle_store(ctx), signer, framework=ctx.framework_manager,
                                  say=lambda msg: console.print(escape(msg)))
    except BundleError as e:
        console.print(f"[red]{escape(str(e))}[/red]")
        sys.exit(1)
    console.print(f"[green]Built bundle {built.bundle_id} for board {device_id}.[/green] Send it with llm-cli bundle "
                  f"deploy {built.bundle_id}.")


@bundle.command('list')
@click.option('--json', 'as_json', is_flag=True, help='Machine-readable output')
@pass_context
def bundle_list(ctx: FrameworkContext, as_json: bool):
    """List the stored bundles with their board, components, size and where each board's last run stands"""
    from orchestrator.Core.deletion import size_text
    from orchestrator.runtime.bundle.service import bundle_rows
    rows = bundle_rows(_bundle_store(ctx))
    if as_json:
        click.echo(json.dumps(rows, indent=2, sort_keys=True))
        return
    if not rows:
        console.print("No bundle is stored yet: llm-cli bundle build DEVICE --preset llm ... makes one.")
        return
    table = Table(title="Board bundles")
    for column in ("Bundle", "Board", "Components", "Mode", "Size", "Created", "Last run"):
        table.add_column(column, overflow="fold")
    for row in rows:
        last = "; ".join(f"{d}: {b['last']}" + (f" ({b['gateway']})" if b.get("gateway") else "")
                         + (f" [{b['report']}]" if b.get("report") else "")
                         for d, b in row["boards"].items()) or "-"
        table.add_row(row["bundle_id"], row["device_id"],
                      escape(", ".join(f"{c['id']} ({c['block']})" for c in row["components"])), row["mode"],
                      size_text(row["bytes"]), escape(row["created"]), escape(last))
    console.print(table)


def _bundle_board(ctx: FrameworkContext, built):
    """(state dir, device ID, host, port, user, label) of the board a stored bundle was made for
    (service.board_contact); exits with the reason when it cannot be reached as the person's deploy user."""
    from orchestrator.runtime.bundle.generator import BundleError
    from orchestrator.runtime.bundle.service import board_contact
    state_dir, _store, device_id, _profile = _device_context(ctx, built.manifest.board.device_id)
    try:
        host, port, user, label = board_contact(state_dir, device_id)
    except BundleError as e:
        console.print(f"[red]{escape(str(e))}[/red]")
        if "No SSH user" in str(e):
            console.print(f"[red]Set it with llm-cli device settings {device_id} --user NAME.[/red]")
        sys.exit(1)
    return state_dir, device_id, host, port, user, label


def _bundle_opener(ctx: FrameworkContext, built):
    """(open_session, host, port, label, device_id) of the board a stored bundle was made for: the person's login with
    the framework's key only (person_steps.connect_stored, never a password for the login)."""
    state_dir, device_id, host, port, user, label = _bundle_board(ctx, built)

    def open_session():
        client, _key = _open_device(state_dir, device_id, host, port, user, None, ctx=ctx, step="bundle")
        return client
    return open_session, host, port, label, device_id


def _bundle_root(ctx: FrameworkContext, built, action: str, opener=None, *, ask: bool = True):
    """llmcf-install `action` of a stored bundle on its board (service.run_root_on_board: the gate operation
    bundle-root, sudo -n): `ask` first runs its plan of that action (service.ROOT_CHANGING_ACTIONS) and asks the
    person's question with "No" as the default. When the board's sudo asks for a password, private mode prompts for
    it once at a terminal (sent on stdin for sudo -S, never kept); enterprise mode refuses (sudo -n only). Prints the
    report; exit 1 when it did not pass. Only the person runs this, never an AI."""
    from orchestrator.runtime.bundle import service
    from orchestrator.runtime.bundle.generator import BundleError
    from orchestrator.runtime.device.remote import RemoteError
    open_session, host, port, label, _device_id = opener or _bundle_opener(ctx, built)
    password = {"text": ""}
    state_dir = _state_dir(ctx)

    def run(what: str):
        try:
            return service.run_root_on_board(open_session, built, what, password=password["text"],
                                             say=lambda msg: console.print(escape(msg)), state_dir=state_dir,
                                             via="cli", audit=_device_audit(ctx, state_dir) if what == "apply"
                                             else None)
        except BundleError as e:
            console.print(f"[red]{escape(str(e))}[/red]")
            sys.exit(1)
        except RemoteError as e:
            _board_step_failed(ctx, e, host, port)

    def unread(why: str):
        """A read-only run (the status) whose sudo password nobody types: the installer's status stands, with a note
        (it changes nothing, so it never fails the command)."""
        console.print(f"[yellow]The status of the root actions was not read: {escape(why)}[/yellow]")
        return None

    def with_password(what: str):
        done = run(what)
        if done.report.result == "not-ready":
            # llmcf-install runs only from its fixed root-owned place: the board's root readiness first
            if not ask:
                return unread("the board's root readiness for llmcf-install is not set up (llm-cli bundle "
                              f"prepare-root {built.bundle_id}).")
            for line in done.lines():
                console.print(escape(line))
            _bundle_prepare(ctx, built, (open_session, host, port, label, _device_id))
            done = run(what)
        if not done.report.needs_password:
            return done
        if not service.password_allowed(_framework_mode(ctx)):
            if not ask:
                return unread("the board's sudo asks for a password, and enterprise mode runs llmcf-install only "
                              "with sudo -n.")
            console.print(f"[red]{escape(service.enterprise_no_password())}[/red]")
            sys.exit(1)
        if not _interactive():
            if not ask:
                return unread("the board's sudo asks for a password, which only you can type at a terminal.")
            console.print("[red]The board's sudo asks for a password, which only you can type at a terminal; nothing "
                          "was changed.[/red]")
            sys.exit(1)
        password["text"] = click.prompt(service.PASSWORD_PROMPT, hide_input=True, default="", show_default=False)
        if not password["text"]:
            if not ask:
                return unread("no password was typed.")
            console.print("Nothing was changed on the board.")
            sys.exit(1)
        return run(what)

    first = with_password(service.ROOT_CHANGING_ACTIONS[action] if ask else action)
    if first is None:
        return None
    for line in first.lines():
        console.print(escape(line))
    if not ask:
        if not first.ok:
            sys.exit(1)
        return first
    if not first.ok:
        console.print("[red]llmcf-install's plan did not pass; nothing was changed.[/red]")
        sys.exit(1)
    if action != "apply" and first.report.result == "absent":
        return first   # llmcf-install made nothing of this bundle on the board: nothing to undo
    if not (_interactive() and click.confirm(service.root_question(action, built, label, service.root_count(first),
                                                                   state_dir),
                                             default=False)):
        console.print("Nothing was changed on the board by llmcf-install"
                      + ("" if _interactive() else " (it needs your answer at a terminal)") + ".")
        return None
    result = run(action)
    for line in result.lines():
        console.print(escape(line))
    if not result.ok:
        if result.report.result == "failed":
            console.print("[yellow]A root action failed after others were done; llmcf-install's journal says what: "
                          f"llm-cli bundle rollback {built.bundle_id} --root undoes that run.[/yellow]")
        sys.exit(1)
    return result


def _bundle_ready_password(ctx: FrameworkContext, found, mode) -> str:
    """The person's one-time password for the root readiness (root's for su, the board account's for sudo), typed at
    a terminal and sent on stdin only; "" when none is needed. Exits when it is needed and nobody can type it."""
    from orchestrator.runtime.bundle import readiness
    if not found.needs_password(mode):
        return ""
    if not _interactive():
        console.print("[red]The board's root readiness needs a password, which only you can type at a terminal; "
                      "nothing was changed.[/red]")
        sys.exit(1)
    text = click.prompt(readiness.PASSWORD_SU if found.way(mode) == "su" else readiness.PASSWORD_SUDO,
                        hide_input=True, default="", show_default=False)
    if not text:
        console.print("Nothing was changed on the board.")
        sys.exit(1)
    return text


def _bundle_prepare(ctx: FrameworkContext, built, opener):
    """The board's root readiness for the bundle's llmcf-install (bundle/readiness.py, the one implementation): its
    check, the plan of only what is missing, the person's question ("No" is the default), then the setup as root
    once. Returns the readiness when it is there; exits 1 with what is missing and how to set it up when the person
    says no, the board cannot take it, or the setup fails. Only the person runs this, never an AI."""
    from orchestrator.runtime.bundle import readiness, service
    from orchestrator.runtime.bundle.generator import BundleError
    from orchestrator.runtime.device.remote import RemoteError
    open_session, host, port, label, _device_id = opener
    mode = _framework_mode(ctx)
    try:
        found = service.readiness_on_board(open_session, built)
    except BundleError as e:
        console.print(f"[red]{escape(str(e))}[/red]")
        sys.exit(1)
    except RemoteError as e:
        _board_step_failed(ctx, e, host, port)
    version = str((built.root_helper or {}).get("version", ""))
    for line in readiness.plan_lines(found, version=version, mode=mode):
        console.print(escape(line))
    if found.ready:
        return found
    why = found.problem(mode) or ("" if "signers" not in found.missing() else readiness.reason_text("no-signer"))
    if why:
        console.print(f"[red]The board's root readiness cannot be set up here: {escape(why)}.[/red]")
        console.print(f"[red]{escape(readiness.declined_text(built.bundle_id, label, found))}[/red]")
        sys.exit(1)
    if not (_interactive() and click.confirm(readiness.QUESTION.format(board=label), default=False)):
        console.print(f"[red]{escape(readiness.declined_text(built.bundle_id, label, found))}[/red]")
        console.print(f"On its own: llm-cli bundle prepare-root {escape(built.bundle_id)}")
        sys.exit(1)
    password = _bundle_ready_password(ctx, found, mode)
    try:
        done = service.ready_setup_on_board(open_session, built, found, mode=mode, password=password)
    except BundleError as e:
        console.print(f"[red]{escape(str(e))}[/red]")
        sys.exit(1)
    except RemoteError as e:
        _board_step_failed(ctx, e, host, port)
    console.print(escape(done.text()) if done.ok else f"[red]{escape(done.text())}[/red]")
    if not done.ok:
        console.print(f"[red]{escape(readiness.declined_text(built.bundle_id, label, found))}[/red]")
        sys.exit(1)
    return found


def _bundle_unprepare(ctx: FrameworkContext, built, opener) -> None:
    """Removes the board's root readiness after its exact list and the person's separate yes ("No" default):
    exactly the sudoers drop-in and llmcf-install at its fixed place (readiness.REMOVE_PATHS)."""
    from orchestrator.runtime.bundle import readiness, service
    from orchestrator.runtime.bundle.generator import BundleError
    from orchestrator.runtime.device.remote import RemoteError
    open_session, host, port, label, _device_id = opener
    mode = _framework_mode(ctx)
    try:
        found = service.readiness_on_board(open_session, built)
        paths = [p for p, there in ((readiness.DROPIN, found.dropin in ("yes", "old")),
                                    (readiness.FIXED_HELPER, found.helper != "absent")) if there]
        if not paths:
            console.print("The board holds no root readiness of the framework; nothing to remove.")
            return
        console.print("These files are removed from the board, nothing else:")
        for path in paths:
            console.print(f"  {escape(path)}")
        if not (_interactive() and click.confirm(readiness.REMOVE_QUESTION.format(board=label,
                                                                                  paths=", ".join(paths)),
                                                 default=False)):
            console.print("Nothing was removed.")
            return
        password = "" if found.rootway in ("nopass", "window") else _bundle_ready_password(
            ctx, dataclasses.replace(found, rootway="password"), mode)
        done = service.ready_remove_on_board(open_session, found, mode=mode, password=password)
    except BundleError as e:
        console.print(f"[red]{escape(str(e))}[/red]")
        sys.exit(1)
    except RemoteError as e:
        _board_step_failed(ctx, e, host, port)
    console.print(escape(done.text()) if done.ok else f"[red]{escape(done.text())}[/red]")
    if not done.ok:
        sys.exit(1)


def _bundle_run(ctx: FrameworkContext, bundle_id: str, action: str, *, ask: bool = False, root: bool = True,
                gateway: str = "complete"):
    """Runs the installer `action` of a stored bundle on its board through the person's login with the framework's
    key only (person_steps.connect_stored, never a password here); `ask`: first the installer's dry run of that
    action, then the person's question with "No" as the default. An apply that stops before the root actions goes on
    with llmcf-install (_bundle_root: its plan, a second question) unless `root` is off; a status adds
    llmcf-install's status. Prints the report; exit 1 when it did not pass."""
    from orchestrator.runtime.bundle import service
    from orchestrator.runtime.bundle.generator import BundleError
    from orchestrator.runtime.device.remote import RemoteError
    store, built = _bundle_get(ctx, bundle_id)
    if action == "apply":   # a block the signed index revoked since the build is not sent (service.revoked_blocks)
        revoked = service.revoked_blocks(built, *service.catalog_sources(_bundle_framework(ctx)))
        if revoked:
            for line in revoked:
                console.print(f"[red]{escape(line)}[/red]")
            sys.exit(1)
    opener = _bundle_opener(ctx, built)
    open_session, host, port, label, device_id = opener

    def run(what: str):
        try:
            return service.run_on_board(open_session, built, what, store=store, device_id=device_id, gateway=gateway,
                                        say=lambda msg: console.print(escape(msg)))
        except BundleError as e:
            console.print(f"[red]{escape(str(e))}[/red]")
            sys.exit(1)
        except RemoteError as e:
            _board_step_failed(ctx, e, host, port)

    if ask:
        first = run(service.CHANGING_ACTIONS[action])
        for line in first.lines():
            console.print(escape(line))
        if not first.ok:
            console.print("[red]The installer's dry run did not pass; nothing was changed.[/red]")
            sys.exit(1)
        if not (_interactive() and click.confirm(service.question(action, built, label), default=False)):
            console.print("Nothing was changed on the board"
                          + ("" if _interactive() else " (it needs your answer at a terminal)") + ".")
            return None
    result = run(action)
    for line in result.lines():
        console.print(escape(line))
    if result.staging:
        console.print("[yellow]The apply did not finish; the next llm-cli bundle deploy continues in the same upload "
                      "folder.[/yellow]")
    if result.report.result == "stopped-root":
        if built.needs_root and root:
            console.print("The unprivileged steps are done; the root actions follow through llmcf-install, after "
                          "its plan and your own yes for them.")
            _bundle_root(ctx, built, "apply", opener)
        else:
            console.print("[yellow]The installer stopped before the root actions: they run only through "
                          "llmcf-install, after your own yes for them (llm-cli bundle deploy without --skip-root), "
                          "or build the unprivileged-only variant to skip them.[/yellow]")
    if not result.ok:
        sys.exit(1)
    if action == "status" and built.needs_root and result.report.result in ("installed", "partial"):
        _bundle_root(ctx, built, "status", opener, ask=False)
    return result


@bundle.command('deploy')
@click.argument('bundle_id', metavar='BUNDLE')
@click.option('--dry-run', is_flag=True, help="Send the bundle and run only the installer's plan (changes nothing)")
@click.option('--skip-root', is_flag=True,
              help="Stop before the root actions (they run through llmcf-install on a later deploy)")
@pass_context
def bundle_deploy(ctx: FrameworkContext, bundle_id: str, dry_run: bool, skip_root: bool):
    """Send a stored bundle to its board and run its installer there, after its dry run and your yes at a terminal
    ("No" is the default); a deploy cut off continues where it stopped. Root actions follow through llmcf-install
    after its plan and a second yes (sudo -n, or in private mode your password typed once)"""
    _bundle_run(ctx, bundle_id, "plan" if dry_run else "apply", ask=not dry_run, root=not skip_root)


@bundle.command('prepare-root')
@click.argument('bundle_id', metavar='BUNDLE')
@click.option('--remove', 'remove', is_flag=True,
              help="Remove the board's root readiness instead (its exact files listed first, a separate yes)")
@pass_context
def bundle_prepare_root(ctx: FrameworkContext, bundle_id: str, remove: bool):
    """Set up what llmcf-install needs on the bundle's board, like a dependency: sudo, llmcf-install at its fixed
    root-owned place and its sudo rule; the plan first, then your yes at a terminal ("No" is the default), as root once
    (your password typed once, never kept). With --remove: its exact files, then a separate yes"""
    _store, built = _bundle_get(ctx, bundle_id)
    if not built.needs_root:
        console.print(f"[red]Bundle {escape(bundle_id)} has no root actions, so its board needs no root "
                      "readiness.[/red]")
        sys.exit(1)
    opener = _bundle_opener(ctx, built)
    if remove:
        _bundle_unprepare(ctx, built, opener)
        return
    _bundle_prepare(ctx, built, opener)
    console.print("The board's root readiness is there: the root actions run llmcf-install from its root-owned "
                  "place (llm-cli bundle deploy).")


@bundle.command('status')
@click.argument('bundle_id', metavar='BUNDLE')
@click.option('--bench', is_flag=True, help="Also measure the gateway: three tiny completions through it")
@pass_context
def bundle_status(ctx: FrameworkContext, bundle_id: str, bench: bool):
    """What the board's kept installer says of the bundle: every step done or not, and llmcf-install's status of its
    root actions; a bundle with the gateway also gets its check (health and one tiny completion with the bundled
    model; its TLS fingerprint pinned at the first check) (changes nothing on the board)"""
    _bundle_run(ctx, bundle_id, "status", gateway="bench" if bench else "complete")


@bundle.command('uninstall')
@click.argument('bundle_id', metavar='BUNDLE')
@pass_context
def bundle_uninstall(ctx: FrameworkContext, bundle_id: str):
    """Remove the bundle's own steps from its board, after the installer's list and your yes ("No" is the default);
    first what llmcf-install made as root (its journal's list, its own question)"""
    _store, built = _bundle_get(ctx, bundle_id)
    if built.needs_root:
        if _bundle_root(ctx, built, "uninstall") is None:
            return   # the root part stays, so the installer the board kept (and llmcf-install with it) stays too
    _bundle_run(ctx, bundle_id, "uninstall", ask=True)


@bundle.command('rollback')
@click.argument('bundle_id', metavar='BUNDLE')
@click.option('--root', 'root_part', is_flag=True,
              help="Roll back the last run of llmcf-install (the root actions) instead of the installer's last apply")
@pass_context
def bundle_rollback(ctx: FrameworkContext, bundle_id: str, root_part: bool):
    """Undo the last apply of the bundle on its board, after the installer's status and your yes ("No" default);
    with --root the last run of its root actions (llmcf-install's journal)"""
    if root_part:
        _store, built = _bundle_get(ctx, bundle_id)
        if not built.needs_root:
            console.print(f"[red]Bundle {bundle_id} has no root actions.[/red]")
            sys.exit(1)
        _bundle_root(ctx, built, "rollback")
        return
    _bundle_run(ctx, bundle_id, "rollback", ask=True)


@bundle.command('delete')
@click.argument('bundle_ids', metavar='[BUNDLE]...', nargs=-1)
@pass_context
def bundle_delete(ctx: FrameworkContext, bundle_ids: Tuple[str, ...]):
    """List the stored bundles (or the ones named) and delete the ones you pick from this framework's store, after
    you confirm them at a terminal (nothing preselected; a board keeps what it installed)"""
    from orchestrator.Core.deletion import PlanChanged, size_text
    store = _bundle_store(ctx)
    plan = store.deletion_plan(list(bundle_ids) if bundle_ids else None)
    if plan is None:
        console.print("No stored bundle " + ("of these ids " if bundle_ids else "") + "to delete.")
        return
    accepted = confirm_deletion(plan, title=f"Stored board bundles ({len(plan.items)}, {size_text(plan.total_bytes)})",
                                multiple=True, again="llm-cli bundle delete")
    if accepted is None:
        return
    state_dir = _state_dir(ctx)
    trash, audit = _person_trash(ctx, state_dir)
    try:
        result = store.delete(accepted, state_dir, trash=trash, audit=audit)
    except (PlanChanged, PermissionError, RuntimeError) as e:
        console.print(f"[yellow]{escape(str(e))}[/yellow]")
        return
    _print_deletion_result(result, accepted)


@bundle.group('block')
def bundle_block():
    """The building blocks of a bundle: the framework's, installed packs and your own"""
    pass


@bundle_block.command('list')
@click.option('--json', 'as_json', is_flag=True, help='Machine-readable output')
@pass_context
def bundle_block_list(ctx: FrameworkContext, as_json: bool):
    """List every building block with its kind, status (ready or template) and trust"""
    from orchestrator.runtime.bundle import service
    from orchestrator.runtime.bundle.blocks import load_catalog
    app_root, index = service.catalog_sources(_bundle_framework(ctx))
    catalog = load_catalog(app_root, index=index)
    rows = [b.label() for b in catalog.blocks.values()]
    if as_json:
        click.echo(json.dumps({"blocks": rows, "notes": catalog.notes}, indent=2, sort_keys=True))
        return
    table = Table(title="Building blocks")
    for column in ("Block", "Kind", "Status", "Trust", "Title"):
        table.add_column(column, overflow="fold")
    for row in rows:
        table.add_row(row["id"], row["kind"], row["status"], row["trust"], escape(row["title"]))
    console.print(table)
    for note in catalog.notes:
        console.print(f"[yellow]{escape(note)}[/yellow]")


@bundle_block.command('new')
@click.argument('block_id', metavar='ID')
@click.option('--kind', required=True,
              help='llm, stt, tts, vision, gateway, harness or a kind of its own (such as detect)')
@click.option('--title', required=True, help='A short title')
@click.option('--summary', default='', help='One or two sentences on what it runs')
@click.option('--from', 'template', default=None, metavar='BLOCK',
              help="Start from one of the framework's blocks (its variables, files and start)")
@pass_context
def bundle_block_new(ctx: FrameworkContext, block_id: str, kind: str, title: str, summary: str,
                     template: Optional[str]):
    """Make your own building block (block.yml and its guide README.md) in community/blocks/; it is not signed:
    private mode asks before it is used, enterprise mode takes it only once it is published and installed from the
    signed index"""
    from orchestrator.runtime.bundle import service
    from orchestrator.runtime.bundle.blocks import BlockError, community_dir, new_block
    app_root, _index = service.catalog_sources(_bundle_framework(ctx))
    if app_root is None:
        console.print("[red]The framework's folder for community blocks is not known here.[/red]")
        sys.exit(1)
    try:
        folder = new_block(community_dir(app_root), block_id, kind=kind, title=title, summary=summary,
                           template=template)
    except (BlockError, OSError) as e:
        console.print(f"[red]{escape(str(e))}[/red]")
        sys.exit(1)
    console.print(f"[green]Made block {block_id} in {escape(str(folder))}.[/green] Fill in block.yml and the guide's "
                  "'## Models' section; publish it with llm-cli zoo export.")


def _hub_client(ctx: FrameworkContext):
    """The Hub as the person's commands read it (hf_hub.HubClient over the booted framework: the token the person
    stored, never an implicit one; the offline refusal)."""
    from orchestrator.Core.hf_hub import HubClient
    ctx.require_framework()
    fm = ctx.framework_manager
    return HubClient(fm, api_factory=getattr(fm, "hf_api_factory", None))


@bundle_block.command('propose')
@click.option('--hf', 'repo', default=None, metavar='OWNER/NAME', help='A Hugging Face model (one lookup)')
@click.option('--revision', default=None, metavar='COMMIT', help='The 40-character commit of --hf (default: current)')
@click.option('--from-folder', 'folder', default=None, type=click.Path(file_okay=False, path_type=Path),
              help='A local model folder (its config.json and README front matter; no network)')
@click.option('--task', default=None, metavar='TASK', help='A Hugging Face pipeline task alone (no model)')
@click.option('--id', 'block_id', default=None, metavar='ID', help="The block's id (default: its kind and the "
                                                                   "model's name)")
@click.option('--write', 'write_dir', is_flag=False, flag_value='', default=None, metavar='[DIR]',
              help='Write the block after your yes at a terminal: into DIR, or without DIR into your own blocks '
                   '(community/blocks/)')
@click.option('--json', 'as_json', is_flag=True, help='The proposal as labels in JSON (nothing written)')
@pass_context
def bundle_block_propose(ctx: FrameworkContext, repo: Optional[str], revision: Optional[str], folder: Optional[Path],
                         task: Optional[str], block_id: Optional[str], write_dir: Optional[str], as_json: bool):
    """Propose a building block from a model: its kind, files by role and how the gateway reaches it (reach), each
    with the reason it came from (the pipeline task, a default, the model files); written only with --write, after
    your yes at a terminal, as your own unsigned block"""
    from orchestrator.runtime.bundle import propose as prop
    from orchestrator.runtime.bundle import service
    from orchestrator.runtime.bundle.blocks import BlockError, community_dir, new_block
    if sum(x is not None for x in (repo, folder, task)) != 1:
        console.print("[red]Name exactly one of --hf OWNER/NAME, --from-folder PATH or --task TASK.[/red]")
        sys.exit(2)
    if revision and not repo:
        console.print("[red]--revision belongs to --hf.[/red]")
        sys.exit(2)
    if as_json and write_dir is not None:
        console.print("[red]--json shows the proposal only; leave out --write.[/red]")
        sys.exit(2)
    from orchestrator.Core import hf_hub
    try:
        if repo:
            summary = prop.summary_from_facts(_hub_client(ctx).info(repo, revision, with_files=True))
        elif folder is not None:
            summary = prop.summary_from_facts(hf_hub.folder_facts(folder))
        else:
            summary = prop.ModelSummary(task=str(task), source="task")
        draft = prop.propose(summary)
    except hf_hub.HubError as e:
        console.print(f"[red]{escape(hf_hub.person_text(e, _config_language(ctx)))}[/red]")
        sys.exit(1)
    except (ValueError, OSError) as e:
        console.print(f"[red]{escape(str(e))}[/red]")
        sys.exit(1)
    if block_id:
        draft.spec["id"] = block_id
    notes = []
    if summary.repo:
        try:
            notes = prop.ProposalNotes(_state_dir(ctx)).for_model(summary.repo)
        except OSError:
            notes = []
    if as_json:
        out = draft.labels()
        out["ai_notes"] = [n.as_json() for n in notes]
        click.echo(json.dumps(out, indent=2, sort_keys=True))
        return
    for line in draft.lines():
        console.print(escape(line))
    if notes:
        console.print("\nProposals of AI clients (AI-generated text, never applied; change the block yourself if you "
                      "agree):")
        for n in notes:
            console.print(escape(f"  {n.created} {n.proposed_by}: {n.note}"))
    if write_dir is None:
        console.print("\nNothing was written. Add --write to write it as your own block after your yes.")
        return
    _require_terminal("llm-cli bundle block propose --write")
    if write_dir:
        dest_root = Path(write_dir)
    else:
        app_root, _index = service.catalog_sources(_bundle_framework(ctx))
        if app_root is None:
            console.print("[red]The framework's folder for community blocks is not known here.[/red]")
            sys.exit(1)
        dest_root = community_dir(app_root)
    if not click.confirm(f"Write the block {draft.block_id} into {dest_root} as your own block (not signed; it "
                         "stays a template until you fill in its program)?", default=False):
        console.print("Nothing was written.")
        return
    try:
        written = new_block(dest_root, draft.block_id, kind=draft.kind, title=str(draft.spec.get("title", "")),
                            spec=draft.spec, guide=draft.guide_text())
    except (BlockError, OSError) as e:
        console.print(f"[red]{escape(str(e))}[/red]")
        sys.exit(1)
    console.print(f"[green]Wrote block {draft.block_id} in {escape(str(written))}.[/green] Fill in its program and "
                  "start arguments from the target module; publish it with llm-cli zoo export.")


@bundle.group('harness')
def bundle_harness():
    """The person's own agent harness on the board: take it in at a pin, its installer's dry run and run as root
    through llmcf-install (watched, detached from the SSH session, its questions answered live), attach again,
    answer, stop and the report"""
    pass


@bundle_harness.command('take-in')
@click.argument('harness_id', metavar='ID')
@click.argument('location')
@click.option('--kind', type=click.Choice(['git', 'archive', 'folder']), required=True,
              help='git: an https link to its repository; archive: an archive or disk image (zip, tar, gz, bz2, xz, '
                   'zst, 7z, rar, iso, cpio, img; read by its content, 7-Zip for the last ones) or one installer file '
                   '(a script or a program, e.g. a .bin); folder: a folder')
@click.option('--installer', required=True, help="The installer's path inside the harness, e.g. installer/install.sh")
@click.option('--ref', default=None, help='git only: the branch or tag to take (resolved to its commit)')
@click.option('--pin', default=None, help="The commit (git) or the archive's sha256 it must have")
@click.option('--title', default=None, help='A short title (default: the id)')
@click.option('--dry-run-arg', 'dry_args', multiple=True,
              help="An option of the installer's own dry run, written --dry-run-arg=--dry-run (repeatable)")
@click.option('--assume-yes', 'assume_yes', default=None,
              help="The harness's own assume-yes switch NAME=value; a run uses it only after your opt-in")
@click.option('--exit-code', 'exit_codes', multiple=True,
              help='CODE=done or CODE=findings: what an exit code of the installer means (repeatable; default 0=done)')
@click.option('--image-partition', 'image_partition', type=int, default=None,
              help='A disk image only: the partition to take (0 the first) when more than one holds the installer')
@click.option('--image-path', 'image_path', default=None,
              help="A disk image only: the harness's folder inside the partition, e.g. opt/chimera (default: searched)")
@pass_context
def bundle_harness_take_in(ctx: FrameworkContext, harness_id: str, location: str, kind: str, installer: str,
                           ref: Optional[str], pin: Optional[str], title: Optional[str], dry_args: Tuple[str, ...],
                           assume_yes: Optional[str], exit_codes: Tuple[str, ...], image_partition: Optional[int],
                           image_path: Optional[str]):
    """Take your harness in at a pin (a commit of its repository, or the sha256 of an archive) and keep its tree with
    one checksum; llmcf never builds it: its own installer runs on the board later, after your yes"""
    from orchestrator.runtime.bundle import harness as hz
    from orchestrator.utils.locality import offline_mode
    codes: Dict[int, str] = {}
    for item in exit_codes or ("0=done",):
        code, _, meaning = item.partition("=")
        if not code.isdigit() or meaning not in hz.OUTCOMES:
            console.print(f"[red]--exit-code {escape(item)}: CODE=done or CODE=findings.[/red]")
            sys.exit(1)
        codes[int(code)] = meaning
    spec = hz.HarnessSpec(id=harness_id, title=title or harness_id, kind=kind,
                          location=location if kind == "git" else str(Path(location).expanduser()),
                          installer=installer, ref=ref, pin=pin, dry_run_args=tuple(dry_args), assume_yes=assume_yes,
                          exit_codes=codes, image_partition=image_partition, image_path=image_path)
    config, _ = _settings(ctx)
    from orchestrator.utils.localization import ui_text
    password: Optional[str] = None
    attempt = 0
    while True:
        try:
            taken = hz.take_in(spec, _state_dir(ctx), offline=bool(offline_mode(config)), password=password)
            break
        except hz.PasswordNeeded as e:
            # an encrypted archive: only the person at this terminal gives its password, without echo, never kept
            attempt += 1
            prompt = ui_text("harness.take.password_wrong", lang="en", attempt=attempt, tries=hz.MAX_PASSWORD_TRIES) \
                if e.wrong else ui_text("harness.take.password", lang="en")
            password = _ask_hidden(prompt) if attempt <= hz.MAX_PASSWORD_TRIES else None
            if password is None:
                text = ui_text("harness.take.password_gave_up", lang="en", tries=hz.MAX_PASSWORD_TRIES) \
                    if e.wrong and attempt > hz.MAX_PASSWORD_TRIES else str(e)
                console.print(f"[red]{escape(text)}[/red]")
                sys.exit(1)
        except hz.HarnessError as e:
            console.print(f"[red]{escape(str(e))}[/red]")
            sys.exit(1)
    password = None
    console.print(f"[green]Took in harness {taken.spec.id}[/green] at {taken.pin}: {taken.files} files, "
                  f"{taken.size} bytes, tree checksum {taken.tree_sha256}.")
    if taken.content_rule:
        console.print(escape(hz.derived_text(taken, "en")))
    if taken.image_size:
        console.print(escape(hz.image_text(taken, "en")))
    console.print(f"Put it into a bundle: llm-cli bundle build DEVICE --block harness-agent --set "
                  f"harness.harness={taken.spec.id}")


def _ask_hidden(prompt: str) -> Optional[str]:
    """A secret typed by the person at this terminal without echo (getpass); None without a terminal."""
    if not _interactive():
        return None
    import getpass
    return getpass.getpass(prompt + " ")


def _harness_bundle(ctx: FrameworkContext, bundle_id: str, component: Optional[str]):
    """(built, component, opener, audit) of a stored bundle's harness; exits with the reason when it has none."""
    from orchestrator.runtime.bundle import harness_run as hr
    _store, built = _bundle_get(ctx, bundle_id)
    try:
        comp = hr.harness_component(built, component)
    except hr.HarnessRunError as e:
        console.print(f"[red]{escape(str(e))}[/red]")
        if e.next_step:
            console.print(escape(e.next_step))
        sys.exit(1)
    opener = _bundle_opener(ctx, built)
    return built, comp, opener, _device_audit(ctx, _state_dir(ctx))


def _harness_ready(ctx: FrameworkContext, built, opener) -> None:
    """The board's root readiness when a harness step found it missing (harness_run.ready_plan and ready_setup, the
    very steps of the Board harness window): what its setup will do, the person's question ("No" is the default), the
    one-time password when one is needed, then the one root-readiness setup, only what is missing (an older sudo rule
    is replaced, a current one left; a second time changes nothing and says so). Audited: the answer and the result.
    Returns once the readiness is there; exits 1 otherwise. Only the person runs this, never an AI."""
    from orchestrator.runtime.bundle import harness_run as hr
    from orchestrator.runtime.bundle.generator import BundleError
    from orchestrator.runtime.device.remote import RemoteError
    open_session, host, port, label, _device_id = opener
    mode = _framework_mode(ctx)
    audit = _device_audit(ctx, _state_dir(ctx))
    try:
        plan = hr.ready_plan(open_session, built, mode=mode, actor="cli")
        if plan.ready:
            hr.ready_setup(open_session, built, plan, approved=True, mode=mode, audit=audit, actor="cli")
            console.print(hr.READY_THERE)
            return
        console.print("The board's root readiness for llmcf-install is missing. Its setup does this:")
        for line in plan.lines:
            console.print(f"  {escape(line)}")
        approved = False
        if not plan.problem:
            approved = _interactive() and click.confirm(hr.READY_QUESTION.format(board=label, bundle=built.bundle_id),
                                                        default=False)
        password = _bundle_ready_password(ctx, plan.found, mode) if approved else ""
        done = hr.ready_setup(open_session, built, plan, approved=approved, mode=mode, password=password, audit=audit,
                              actor="cli")
    except hr.HarnessRunError as e:
        console.print(f"[red]{escape(str(e))}[/red]")
        if e.next_step:
            console.print(escape(e.next_step))
        sys.exit(1)
    except BundleError as e:
        console.print(f"[red]{escape(str(e))}[/red]")
        sys.exit(1)
    except RemoteError as e:
        _board_step_failed(ctx, e, host, port)
    if done is None:
        console.print(f"[red]{escape(hr.READY_DECLINED.format(board=label))}[/red]"
                      + ("" if _interactive() else " (the question needs your answer at a terminal)"))
        sys.exit(1)
    console.print(escape(done.text()) if done.ok else f"[red]{escape(done.text())}[/red]")
    if not done.ok:
        sys.exit(1)


def _harness_step(ctx: FrameworkContext, built, opener, step):
    """`step()` (a harness step over its own session); when the board's root readiness is missing, the person is asked
    to set it up (_harness_ready) and the step runs once more. Any other failure: _harness_failed."""
    from orchestrator.runtime.bundle import harness_run as hr
    try:
        return step()
    except hr.HarnessRunError as e:
        if e.result != "not-ready":
            _harness_failed(ctx, e, opener)
        console.print(f"[yellow]{escape(str(e))}[/yellow]")
    except Exception as e:  # noqa: BLE001 - _harness_failed says why
        _harness_failed(ctx, e, opener)
    _harness_ready(ctx, built, opener)
    console.print(hr.READY_AFTER)
    try:
        return step()
    except Exception as e:  # noqa: BLE001 - _harness_failed says why
        _harness_failed(ctx, e, opener)


def _harness_failed(ctx: FrameworkContext, error, opener) -> None:
    """A refused or failed harness step in the person's words, with its next step; exits 1."""
    from orchestrator.runtime.bundle import harness_run as hr
    from orchestrator.runtime.device.remote import RemoteError
    if isinstance(error, hr.HarnessRunError):
        console.print(f"[red]{escape(str(error))}[/red]")
        if error.next_step:
            console.print(escape(error.next_step))
        sys.exit(1)
    if isinstance(error, RemoteError):
        _board_step_failed(ctx, error, opener[1], opener[2])
    raise error


def _harness_follow(ctx: FrameworkContext, built, state, opener, *, answers: bool) -> None:
    """Prints the run's output live until the installer ended (a dropped connection: a new session reads on from the
    stored offset). With `answers`, every line typed at the terminal goes to the installer as its answer, over a
    session of its own. Ctrl+C detaches: the installer goes on on the board."""
    import queue
    import threading
    from orchestrator.runtime.bundle import harness_run as hr
    state_dir = _state_dir(ctx)
    open_session = opener[0]
    stop = threading.Event()
    failure: List[BaseException] = []

    def show(chunk: bytes) -> None:
        click.echo(hr.plain_output(chunk), nl=False)

    def follow() -> None:
        try:
            hr.follow_on_board(open_session, built, state, state_dir=state_dir, on_output=show,
                               cancelled=stop.is_set, say=lambda m: console.print(f"[yellow]{escape(m)}[/yellow]"))
        except BaseException as e:  # noqa: BLE001 - reported in the main thread
            failure.append(e)

    reader = threading.Thread(target=follow, name="harness-follow", daemon=True)
    reader.start()
    lines: "queue.Queue[str]" = queue.Queue()
    if answers and _interactive():
        console.print("[dim]Type an answer and Enter when the installer asks; Ctrl+C detaches (the installer goes "
                      "on).[/dim]")

        def typed() -> None:
            for line in sys.stdin:
                lines.put(line.rstrip("\r\n"))
        threading.Thread(target=typed, name="harness-answers", daemon=True).start()
    try:
        while reader.is_alive():
            reader.join(0.2)
            try:
                line = lines.get_nowait()
            except queue.Empty:
                continue
            try:
                hr.on_board(open_session, lambda shell: hr.answer_run(shell, built, state, line))
            except Exception as e:  # noqa: BLE001 - the run goes on; the person reads why the answer did not go
                console.print(f"[yellow]The answer did not reach the installer: {escape(str(e))}[/yellow]")
    except KeyboardInterrupt:
        stop.set()
        console.print(f"\nDetached; the installer goes on on the board. Attach again: llm-cli bundle harness attach "
                      f"{built.bundle_id} {state.run}")
        sys.exit(0)
    if failure:
        _harness_failed(ctx, failure[0], opener)


def _harness_report(ctx: FrameworkContext, built, state, opener) -> None:
    from orchestrator.runtime.bundle import harness_run as hr
    rep = _harness_step(ctx, built, opener, lambda: hr.report_on_board(
        opener[0], built, state, state_dir=_state_dir(ctx), audit=_device_audit(ctx, _state_dir(ctx)),
        say=lambda m: console.print(f"[yellow]{escape(m)}[/yellow]")))
    for line in hr.report_lines(state, rep):
        console.print(escape(line))
    console.print(f"The installer's whole output: {escape(str(hr.run_folder(_state_dir(ctx), state) / hr.LOG_FILE))}")


def _harness_start(ctx: FrameworkContext, built, comp, opener, mode: str):
    from orchestrator.runtime.bundle import harness_run as hr
    return _harness_step(ctx, built, opener, lambda: hr.on_board(opener[0], lambda shell: hr.start_run(
        shell, built, comp.id, mode, state_dir=_state_dir(ctx), device_id=built.manifest.board.device_id,
        audit=_device_audit(ctx, _state_dir(ctx)))))


def _harness_dry(ctx: FrameworkContext, built, comp, opener) -> bool:
    """The report before: the harness's own dry run after the person's yes, or (it has none) what the bundle says."""
    from orchestrator.runtime.bundle import harness_run as hr
    part = comp.harness
    if not part.dry_run_args:
        console.print(f"Harness {part.id} has no dry run of its own. The bundle says: installer {part.installer}, "
                      f"tree {part.tree_sha256}, pin {part.pin}.")
        return True
    if not (_interactive() and click.confirm(hr.DRY_QUESTION.format(harness=part.id, board=opener[3],
                                                                    args=" ".join(part.dry_run_args)),
                                             default=False)):
        console.print("Nothing was started on the board" + ("" if _interactive() else
                                                             " (it needs your answer at a terminal)") + ".")
        return False
    state = _harness_start(ctx, built, comp, opener, "dry")
    _harness_follow(ctx, built, state, opener, answers=False)
    _harness_report(ctx, built, state, opener)
    return True


@bundle_harness.command('dry-run')
@click.argument('bundle_id', metavar='BUNDLE')
@click.option('--component', default=None, help='The harness component (when the bundle has several)')
@pass_context
def bundle_harness_dry_run(ctx: FrameworkContext, bundle_id: str, component: Optional[str]):
    """The harness installer's own dry run on the board, after your yes: what it would do, watched, and its report
    (the report before)"""
    built, comp, opener, _audit = _harness_bundle(ctx, bundle_id, component)
    if not _harness_dry(ctx, built, comp, opener):
        sys.exit(1)


@bundle_harness.command('run')
@click.argument('bundle_id', metavar='BUNDLE')
@click.option('--component', default=None, help='The harness component (when the bundle has several)')
@click.option('--assume-yes', 'assume_yes', is_flag=True,
              help="Use the harness's own assume-yes switch (only when the bundle carries it: your opt-in at build)")
@click.option('--skip-dry-run', 'skip_dry', is_flag=True, help='Run without the dry run before')
@pass_context
def bundle_harness_run(ctx: FrameworkContext, bundle_id: str, component: Optional[str], assume_yes: bool,
                       skip_dry: bool):
    """Run the harness's own installer on the board as root through llmcf-install, after its dry run and your yes:
    its output live, its questions answered at this terminal, detached from the SSH session (Ctrl+C detaches; attach
    again with bundle harness attach), and the report after"""
    from orchestrator.runtime.bundle import harness_run as hr
    built, comp, opener, _audit = _harness_bundle(ctx, bundle_id, component)
    if not skip_dry and not _harness_dry(ctx, built, comp, opener):
        sys.exit(1)
    if not (_interactive() and click.confirm(hr.RUN_QUESTION.format(harness=comp.harness.id, board=opener[3]),
                                             default=False)):
        console.print("The harness installer was not started" + ("" if _interactive() else
                                                                 " (it needs your answer at a terminal)") + ".")
        sys.exit(1)
    state = _harness_start(ctx, built, comp, opener, "run-yes" if assume_yes else "run")
    console.print(f"Started run {state.run} on the board.")
    _harness_follow(ctx, built, state, opener, answers=not assume_yes)
    _harness_report(ctx, built, state, opener)


def _harness_state(ctx: FrameworkContext, built, comp, run: str):
    """The run's state on this computer, or a new one for a run started elsewhere (read from byte 0)."""
    from orchestrator.runtime.bundle import harness_run as hr
    if not hr.RE_RUN.fullmatch(run):
        console.print("[red]That is not the name of a run (llm-cli bundle harness report BUNDLE lists them).[/red]")
        sys.exit(1)
    state = hr.load_state(_state_dir(ctx), comp.harness.id, built.bundle_id, comp.id, run)
    if state is None:
        state = hr.RunState(bundle_id=built.bundle_id, component=comp.id, run=run,
                            mode="dry" if run.startswith("dry-") else "run", harness=comp.harness.id,
                            tree_sha256=comp.harness.tree_sha256, device_id=built.manifest.board.device_id,
                            status="running")
        hr.save_state(_state_dir(ctx), state)
    return state


@bundle_harness.command('attach')
@click.argument('bundle_id', metavar='BUNDLE')
@click.argument('run')
@click.option('--component', default=None, help='The harness component (when the bundle has several)')
@pass_context
def bundle_harness_attach(ctx: FrameworkContext, bundle_id: str, run: str, component: Optional[str]):
    """Attach to a run again (after Ctrl+C or a dropped connection): its output from where this computer read it,
    your answers, and the report once it ended"""
    built, comp, opener, _audit = _harness_bundle(ctx, bundle_id, component)
    state = _harness_state(ctx, built, comp, run)
    if state.status != "ended":
        _harness_follow(ctx, built, state, opener, answers=state.mode != "dry")
    _harness_report(ctx, built, state, opener)


@bundle_harness.command('answer')
@click.argument('bundle_id', metavar='BUNDLE')
@click.argument('run')
@click.option('--component', default=None, help='The harness component (when the bundle has several)')
@click.option('--hidden', is_flag=True, help='Type the answer hidden (a password the installer asks for)')
@pass_context
def bundle_harness_answer(ctx: FrameworkContext, bundle_id: str, run: str, component: Optional[str], hidden: bool):
    """Pass one answer to the installer of a run (typed at this terminal; never kept, never in the audit log)"""
    from orchestrator.runtime.bundle import harness_run as hr
    built, comp, opener, _audit = _harness_bundle(ctx, bundle_id, component)
    state = _harness_state(ctx, built, comp, run)
    if not _interactive():
        console.print("[red]An answer is typed by you at a terminal.[/red]")
        sys.exit(1)
    line = click.prompt("Answer", hide_input=hidden, default="", show_default=False)
    _harness_step(ctx, built, opener, lambda: hr.on_board(opener[0], lambda shell: hr.answer_run(shell, built, state,
                                                                                                  line)))
    console.print("The answer went to the installer.")


@bundle_harness.command('stop')
@click.argument('bundle_id', metavar='BUNDLE')
@click.argument('run')
@click.option('--component', default=None, help='The harness component (when the bundle has several)')
@pass_context
def bundle_harness_stop(ctx: FrameworkContext, bundle_id: str, run: str, component: Optional[str]):
    """Stop the installer of a run on the board, after your yes (what it did so far stays; the watch records the
    end)"""
    from orchestrator.runtime.bundle import harness_run as hr
    built, comp, opener, audit = _harness_bundle(ctx, bundle_id, component)
    state = _harness_state(ctx, built, comp, run)
    if not (_interactive() and click.confirm(hr.STOP_QUESTION.format(harness=comp.harness.id, board=opener[3]),
                                             default=False)):
        console.print("The installer was not stopped.")
        sys.exit(1)
    _harness_step(ctx, built, opener, lambda: hr.on_board(opener[0], lambda shell: hr.stop_run(
        shell, built, state, state_dir=_state_dir(ctx), audit=audit)))
    console.print(f"Stopped. Its report: llm-cli bundle harness report {bundle_id} {run}")


@bundle_harness.command('report')
@click.argument('bundle_id', metavar='BUNDLE')
@click.argument('run', required=False)
@click.option('--component', default=None, help='The harness component (when the bundle has several)')
@click.option('--json', 'as_json', is_flag=True, help='Machine-readable output')
@pass_context
def bundle_harness_report(ctx: FrameworkContext, bundle_id: str, run: Optional[str], component: Optional[str],
                          as_json: bool):
    """The runs of a bundle's harness (without RUN), or one run's report: the one kept on this computer, else read
    from the board once the installer ended"""
    from dataclasses import asdict
    from orchestrator.runtime.bundle import harness_run as hr
    _store, built = _bundle_get(ctx, bundle_id)
    state_dir = _state_dir(ctx)
    if run is None:
        runs = [s for s in hr.list_runs(state_dir) if s.bundle_id == bundle_id
                and (component is None or s.component == component)]
        if as_json:
            click.echo(json.dumps({"runs": [asdict(s) for s in runs]}, indent=2, sort_keys=True))
            return
        if not runs:
            console.print(f"No harness run of bundle {bundle_id} on this computer yet.")
            return
        for s in runs:
            console.print(escape(f"{s.run}  {s.component}  {s.mode}  {s.status}  "
                                 f"{s.outcome or '-'}  started {s.started}"))
        return
    built, comp, opener, _audit = _harness_bundle(ctx, bundle_id, component)
    state = _harness_state(ctx, built, comp, run)
    rep = hr.stored_report(state_dir, state)
    if rep is None and state.status == "ended":
        _harness_report(ctx, built, state, opener)
        return
    if as_json:
        click.echo(json.dumps({"run": asdict(state), "report": rep.as_dict() if rep else None}, indent=2,
                              sort_keys=True))
        return
    for line in hr.report_lines(state, rep):
        console.print(escape(line))
    if rep is None:
        console.print(f"The installer has not ended (as far as this computer read): llm-cli bundle harness attach "
                      f"{bundle_id} {run}")


# ============================================================================
# CONFIG COMMANDS (SOURCES MANAGEMENT)
# ============================================================================

@cli.group()
def config():
    """Configuration Management"""
    pass

@config.command('show')
@pass_context
def show_config(ctx: FrameworkContext):
    """Show the effective settings (config.yml, a -c file, LLM_FRAMEWORK_* variables, defaults) as JSON, each with
    its source; secrets are redacted"""
    from orchestrator.Core.settings_view import effective_settings
    config, _ = _settings(ctx)
    click.echo(json.dumps(effective_settings(config), indent=2, default=str, ensure_ascii=False))


# The settings `config set` takes: the person's own settings without a command of their own (an AI may read them with
# get_settings, never change them), the build defaults (Core/build_defaults.py), the language and the German form of
# address, and Ditto's AI settings (checked by the rules of the AI settings window, llm/settings_change.py); each is
# also set in File > Settings.... A key is never set here: llm-cli ditto login.
CONFIG_SET_AI_KEYS = ("ai_provider", "ai_model", "ai_base_url", "ai_anthropic_workspace_id", "ai_effort",
                      "ai_security_level", "ai_fallback_chain", "offline_mode", "enable_rag_knowledge")
CONFIG_SET_CACHE_KEYS = ("ai_cache_ttl", "ai_cache_cost_limit")   # Claude's cache lifetime and the soft cost cap
CONFIG_SET_KEYS = ("framework_mode", "default_enable_imatrix", "default_calibration_dataset", "calibration_language",
                   "language", "form_of_address") + CONFIG_SET_AI_KEYS + CONFIG_SET_CACHE_KEYS


@config.command('set')
@click.argument('key', type=click.Choice(CONFIG_SET_KEYS))
@click.argument('value')
@pass_context
def config_set(ctx: FrameworkContext, key: str, value: str):
    """Set one of your own settings in config.yml. framework_mode: private (the default) or enterprise; enterprise
    mode takes only OpenSSH with sudo on a board (the root-owned key line) and refuses the weaker Dropbear tier and
    home gate, also for boards paired before. Only you set it, here or in File > Settings...; an AI may read it, never
    change it.

    The build defaults, used when a build names none (also in File > Settings..., General): default_enable_imatrix
    true or false (an importance matrix for GGUF types below 5 bits per weight); default_calibration_dataset a text
    file, a name inside the datasets folder or an absolute path, '' for the shipped calibration text;
    calibration_language mixed, de or en (the shipped text's languages)

    The language of the program (File > Settings..., General): language en or de; form_of_address du or sie (the
    German form of address).

    Ditto's AI settings (File > Settings..., Ditto), checked by the same rules as the window: ai_provider (a provider
    id; sign in first with llm-cli ditto login PROVIDER), ai_model, ai_base_url, ai_anthropic_workspace_id, ai_effort
    (low, medium, high, max or ''), ai_security_level, ai_fallback_chain ('provider[:model], ...' or ''),
    offline_mode and enable_rag_knowledge (true or false). A key never goes on the command line.

    Ditto's cloud cache (File > Settings..., Language model > Context window; llm-cli ditto context cache):
    ai_cache_ttl 5m (the default) or 1h, the lifetime of Claude's prompt cache; ai_cache_cost_limit, a soft cap in US
    dollars on the estimated cache writes of one conversation (a notice; caching goes on; 0 = no notice)."""
    from orchestrator.Core.config_manager import (BUILD_DEFAULT_SETTINGS, PERSON_LANGUAGE_SETTINGS, framework_mode,
                                                  set_framework_mode)
    if key in CONFIG_SET_AI_KEYS:
        _config_set_ai(ctx, key, value)
        return
    if key in CONFIG_SET_CACHE_KEYS:
        config, _ = _settings(ctx)
        _set_cloud_cache(config, value if key == "ai_cache_ttl" else None,
                         value if key == "ai_cache_cost_limit" else None)
        return
    config, resolve = _settings(ctx)
    if key in BUILD_DEFAULT_SETTINGS:
        _config_set_build_default(config, resolve, key, value)
        return
    if key in PERSON_LANGUAGE_SETTINGS:
        _config_set_language(config, key, value)
        return
    before = framework_mode(config)
    try:
        now = set_framework_mode(config, value)
    except ValueError as e:
        console.print(f"[red]{escape(str(e))}[/red]")
        sys.exit(2)
    except OSError as e:
        console.print(f"[red]{escape(str(e))}[/red]")
        sys.exit(1)
    console.print(f"[green]framework_mode: {now}[/green]" + ("" if now != before else " (unchanged)"))
    if now == "enterprise":
        console.print("Enterprise mode refuses boards whose framework key sits on the Dropbear tier or the home "
                      "gate; 'llm-cli deploy devices list' shows each board's key tier.")


def _config_set_language(config, key: str, value: str) -> None:
    """`config set language|form_of_address` through the one writer (config_manager.set_person_setting), as File >
    Settings..., General; the GUI takes it at its next start (a running window switches in its settings)."""
    from orchestrator.Core.config_manager import set_person_setting
    before = config.get(key)
    try:
        saved = set_person_setting(config, key, value)
    except ValueError as e:
        console.print(f"[red]{escape(str(e))}[/red]")
        sys.exit(2)
    if not saved:
        console.print(f"[red]{key} could not be saved to config.yml.[/red]")
        sys.exit(1)
    now = config.get(key)
    console.print(f"[green]{key}: {escape(str(now))}[/green]" + ("" if now != before else " (unchanged)"))


def _config_set_ai(ctx: FrameworkContext, key: str, value: str) -> None:
    """`config set` for one of Ditto's AI settings: the saved settings with this one replaced, refused for what the
    AI settings window refuses (AISettingsChange: problems the saved settings already have do not count), then
    applied and saved the way the window's Save does. No key is read or written here."""
    from orchestrator.llm.auth.store import display_origin
    from orchestrator.llm.settings_change import AISettingsChange, SettingsChangeError
    service = _auth_service(ctx)
    config, secrets = service.config, service.secrets
    parsed: Any = value
    if key in ("offline_mode", "enable_rag_knowledge"):
        word = str(value).strip().lower()
        if word not in ("1", "true", "yes", "on", "0", "false", "no", "off"):
            console.print(f"[red]{escape(key)} is true or false (yes/no, on/off, 1/0), not '{escape(value)}'.[/red]")
            sys.exit(2)
        parsed = word in ("1", "true", "yes", "on")
    try:
        saved = AISettingsChange.current(config, service.catalog)
        changed = saved.with_setting(key, parsed, config)
    except PermissionError as e:
        console.print(f"[red]{escape(str(e))}[/red]")
        sys.exit(6)
    except (KeyError, ValueError) as e:
        console.print(f"[red]{escape(str(e.args[0] if isinstance(e, KeyError) else e))}[/red]")
        sys.exit(2)
    known = {problem.code for problem in saved.problems(config, secrets)}
    problems = [problem for problem in changed.problems(config, secrets) if problem.code not in known]
    if problems:
        console.print(f"[red]{escape(problems[0].title)}: {escape(problems[0].message)}[/red]")
        sys.exit(2)
    url = changed.plain_http_url()
    if url and not click.confirm(f"{display_origin(url)} uses plain http://, so the key travels unencrypted to "
                                 "another computer. Save it for this address anyway?", default=False):
        console.print("Nothing was changed.")
        return
    try:
        applied = changed.apply(config, secrets, ctx.framework_manager)
    except SettingsChangeError as e:
        console.print(f"[red]{escape(str(e))}[/red]")
        sys.exit(1)
    now = config.get(key)
    shown = json.dumps(now, ensure_ascii=False) if isinstance(now, (list, bool)) else str(now)
    console.print(f"[green]{key}: {escape(shown)}[/green]")
    if applied.saved is False:
        console.print("[red]The settings could not be saved to config.yml.[/red]")
        sys.exit(1)


def _config_set_build_default(config, resolve, key: str, value: str) -> None:
    """`config set` for a build default (config_manager.set_build_default); a default dataset file that is not there
    is saved with a warning: every build that would read it is refused until it exists."""
    from orchestrator.Core.config_manager import set_build_default
    before = config.get(key)
    try:
        now = set_build_default(config, key, value)
    except ValueError as e:
        console.print(f"[red]{escape(str(e))}[/red]")
        sys.exit(2)
    except OSError as e:
        console.print(f"[red]{escape(str(e))}[/red]")
        sys.exit(1)
    shown = now if now != "" else "'' (the shipped calibration text)"
    console.print(f"[green]{key}: {escape(str(shown))}[/green]" + ("" if now != before else " (unchanged)"))
    if key == "default_calibration_dataset" and now:
        from orchestrator.Core.build_defaults import default_dataset_path
        folder = resolve(config.get("datasets_dir", "datasets") or "datasets")
        path = default_dataset_path(config, Path(folder))
        if path is not None and not path.is_file():
            console.print(f"[yellow]{escape(str(path))} does not exist yet: a build that would use it is refused "
                          "until it does.[/yellow]")


@config.command('take-over')
@click.option('--yes', is_flag=True, help="Move your own items without asking (never those that may belong to "
                                           "another account)")
@click.option('--others', is_flag=True, help="Also move the items that may belong to another account (asked "
                                             "separately at a terminal)")
@pass_context
def config_take_over(ctx: FrameworkContext, yes: bool, others: bool):
    """Move what an earlier version wrote into the installation folder (settings, builds, caches, models, logs, your
    own targets, community packs) into your own folders. The installation is shared by everyone who uses llmcf on
    this computer and is no longer written to. Nothing is overwritten (a name you already have goes to
    from-installation/ in your folder) or deleted (the original stays when the installation is read-only)."""
    from orchestrator.Core import install_migration
    config, _ = _settings(ctx)
    left = install_migration.found(config)
    if not left:
        console.print("Nothing of yours is left in the installation folder.")
        return
    mine = [i for i in left if i.mine]
    theirs = [i for i in left if not i.mine]
    chosen = []
    terminal = _interactive()
    if mine:
        console.print("Yours, in the installation folder:")
        for line in install_migration.summary(mine):
            console.print(f"  {escape(line)}")
        if yes or (terminal and click.confirm("Move them into your own folders?", default=True)):
            chosen += mine
        elif terminal:   # asked and declined: not named at start again
            install_migration.decline(mine)
    if theirs:
        console.print("These may belong to another account of this computer (they are not yours, or the system "
                      "does not say whose they are):")
        for line in install_migration.summary(theirs):
            console.print(f"  {escape(line)}")
        if others and (not terminal or click.confirm("Move them into YOUR folders?", default=False)):
            chosen += theirs
        elif not others:
            console.print("Not moved; '--others' moves them too (after asking at a terminal).")
    if not chosen:
        if not terminal and not yes:
            console.print("Nothing moved: no terminal to ask in ('--yes' moves your own items).")
        return
    report = install_migration.take_over(chosen)
    for line in report.lines():
        console.print(escape(line))
    if report.failed:
        sys.exit(1)


@config.command('output-folder')
@click.argument('folder', required=False)
@pass_context
def config_output_folder(ctx: FrameworkContext, folder: Optional[str]):
    """Show or set the output folder finished models are saved to (default ~/llmcf/output, for example a folder on
    a big second disk). Builds in the old folder stay where they are and stay listed."""
    from orchestrator.Core.artifact_output import DestinationRefused, build_folder, output_folder, set_output_folder
    ctx.require_framework()
    fm = ctx.manager
    if folder is None:
        console.print(f"Output folder: {escape(str(output_folder(fm)))}")
        console.print(f"The framework's build folder (builds that are not saved yet, and earlier builds): "
                      f"{escape(str(build_folder(fm)))}")
        return
    try:
        chosen = set_output_folder(fm, folder)
    except DestinationRefused as e:
        console.print(f"[red]{escape(str(e))}[/red] {escape(e.next)}")
        sys.exit(2)
    except OSError:
        console.print(f"[red]Not saved: {escape(str(Path(fm.config.config_dir) / 'config.yml'))} could not be "
                      "updated (see the log); the output folder is unchanged.[/red]")
        sys.exit(1)
    console.print(f"[green]Output folder: {escape(str(chosen))}[/green] Builds in the old folder stay where they are "
                  "and stay listed ('llm-cli deploy list-artifacts').")


@config.command('repos')
@click.option('--add', nargs=2, help="Add repo override: <name> <url>")
@click.option('--remove', help="Remove repo override: <name>")
@pass_context
def config_repos(ctx: FrameworkContext, add, remove):
    """Manage SSOT Source Repositories"""
    from orchestrator.Core.settings_view import (CREDENTIAL_IN_URL, RepoOverrideError, add_repo_override,
                                                 remove_repo_override, repo_overrides, shown_repo_url)
    ctx.require_framework()
    cm = ctx.manager.config
    # The same functions as File > Settings... in the GUI.
    try:
        if add:
            name, url = add
            variable = add_repo_override(cm, name, url)
            console.print(f"[green]Added repo override: {escape(name.lower())} -> {escape(shown_repo_url(url))} "
                          f"(passed to builds as {escape(variable)})[/green]")
        elif remove:
            if remove_repo_override(cm, remove):
                console.print(f"[green]Removed repo override: {escape(remove)}[/green]")
            else:
                console.print(f"[yellow]Repo {escape(remove)} not found.[/yellow]")
        else:
            current_repos = repo_overrides(cm)
            if not current_repos:
                console.print("[yellow]No repository overrides defined.[/yellow]")
            else:
                table = Table(title="Source Repositories (SSOT)")
                table.add_column("Key", style="cyan")
                table.add_column("URL", style="green")
                for k, url in current_repos.items():
                    table.add_row(escape(k), escape(shown_repo_url(url)))
                console.print(table)
    except RepoOverrideError as e:
        console.print(f"[red]{escape(str(e))}[/red]")
        sys.exit(2 if e.code in ("invalid_name", CREDENTIAL_IN_URL) else 1)


@config.command('local-network')
@click.option('--add', nargs=2, metavar='KIND VALUE',
              help='Count as local in offline mode: vpn tailscale, host NAME or range CIDR (you see what can then '
                   'leave your network, and are asked)')
@click.option('--remove', nargs=2, metavar='KIND VALUE', help='No longer count it as local: vpn, host or range VALUE')
@click.option('--check', 'target', metavar='ADDRESS', help='Show whether an address, host name or URL counts as local')
@click.option('--yes', '-y', is_flag=True, help='Do not ask before --add (the explanation is printed all the same)')
@pass_context
def config_local_network(ctx: FrameworkContext, add, remove, target: Optional[str], yes: bool):
    """What offline mode counts as local: this computer, your own network, and what you count as local yourself (a
    VPN, a host such as your reverse proxy, an address range). Only you set these, never an AI"""
    from orchestrator.Core.local_network import (LocalNetworkError, add_opt_out, check, check_text, explain,
                                                 normalize, opt_outs, remove_opt_out, vpn_status, vpn_text)
    from orchestrator.utils.localization import ui_text
    if sum(1 for chosen in (add, remove, target) if chosen) > 1:
        _usage("Use one of --add, --remove and --check at a time.")
    ctx.require_framework()
    cm = ctx.manager.config
    try:
        if add:
            kind, value = add[0].lower(), add[1]
            stored = normalize(kind, value)
            console.print(escape(explain(kind, stored)))
            if not yes and not click.confirm(ui_text("net.ask.title") + "?", default=False):
                console.print("[yellow]Nothing changed.[/yellow]")
                return
            added = add_opt_out(cm, kind, stored)
            console.print(f"[green]{escape(ui_text('net.added', value=added.label()))}[/green]")
        elif remove:
            kind, value = remove[0].lower(), remove[1]
            if remove_opt_out(cm, kind, value):
                console.print(f"[green]{escape(ui_text('net.removed', value=value))}[/green]")
            else:
                console.print(f"[yellow]{escape(ui_text('net.not_found', value=value))}[/yellow]")
        elif target:
            verdict = check(cm, target)
            console.print(escape(check_text(verdict)), style="green" if verdict.local else "yellow")
        else:
            console.print(escape(ui_text("net.intro")))
            rows = opt_outs(cm)
            if not rows:
                console.print(escape(ui_text("net.empty")))
            else:
                table = Table(title=ui_text("net.tab"))
                table.add_column(ui_text("net.col.kind"), style="cyan")
                table.add_column(ui_text("net.col.value"), style="green")
                table.add_column(ui_text("net.col.means"))
                for row in rows:
                    table.add_row(escape(row.kind_label()), escape(row.label()), escape(row.explanation()))
                console.print(table)
            console.print(escape(vpn_text(vpn_status())))
    except LocalNetworkError as e:
        console.print(f"[red]{escape(str(e))}[/red]")
        sys.exit(1 if e.code == "not_saved" else 2)

@config.command('doorbell')
@click.option('--broker', 'broker', metavar='URL',
              help="Your MQTT broker: mqtt://host:port (this computer only) or mqtts://host:port (TLS, the "
                   "certificate checked); '' switches the doorbell off")
@click.option('--username', metavar='NAME', help='User name at the broker')
@click.option('--prefix', metavar='PREFIX', help="Topic prefix (default llmcf; a-z, 0-9, _ and -)")
@click.option('--ca-file', 'ca_file', metavar='FILE', help="CA file to check the broker's certificate ('' = the "
                                                             "system's CAs)")
@click.option('--password', 'set_password', is_flag=True,
              help='Ask for the broker password and keep it in the credential vault (never in the settings file)')
@click.option('--test', 'test', is_flag=True, help='Send a test doorbell now and say whether the broker took it')
@pass_context
def config_doorbell(ctx: FrameworkContext, broker: Optional[str], username: Optional[str], prefix: Optional[str],
                    ca_file: Optional[str], set_password: bool, test: bool):
    """The build doorbell: every build end is published to your MQTT broker (topics <prefix>/v1/events and
    <prefix>/v1/build/<request>/end, fixed fields only). Only you set it, never an AI. Exit code 1 when the test
    doorbell was not taken, 2 for a setting that does not fit."""
    from orchestrator.Core.doorbell import (PASSWORD_SECRET, DoorbellRefused, apply_settings, broker_of,
                                            send_test_doorbell)
    ctx.require_framework()
    fm = ctx.manager
    cm = fm.config
    changes = {key: value for key, value in (("mqtt_broker_url", broker), ("mqtt_username", username),
                                             ("mqtt_topic_prefix", prefix), ("mqtt_ca_file", ca_file))
               if value is not None}
    if changes:
        try:
            apply_settings(cm, changes)
        except DoorbellRefused as e:
            console.print(f"[red]{escape(str(e))}[/red]")
            sys.exit(2)
        except OSError as e:
            console.print(f"[red]{escape(str(e))}[/red]")
            sys.exit(1)
    if set_password:
        from orchestrator.Core.secret_entries import store_secret
        value = click.prompt("MQTT broker password", hide_input=True, default="", show_default=False)
        if value:
            stored = store_secret(fm.secrets_manager, PASSWORD_SECRET, value)
            console.print("[yellow]The password is kept for this run only (no vault).[/yellow]" if stored.memory_only
                          else "[green]The password is stored in the credential vault.[/green]")
    try:
        found = broker_of(cm)
    except DoorbellRefused as e:
        console.print(f"[red]{escape(str(e))}[/red]")
        sys.exit(2)
    if found is None:
        console.print("No MQTT broker is set: there is no doorbell (set one with --broker).")
    else:
        console.print(f"Broker: {escape(found.label())}  Topic prefix: {escape(found.prefix)}  "
                      f"User: {escape(found.username or '-')}  CA file: {escape(found.ca_file or 'system CAs')}")
    if test:
        ok, text = send_test_doorbell(fm)
        console.print(f"[{'green' if ok else 'red'}]{escape(text)}[/{'green' if ok else 'red'}]")
        if not ok:
            sys.exit(1)


# ============================================================================
# COMMUNITY ZOO (signed community packs: targets, recipes, knowledge)
# ============================================================================

ZOO_KINDS = ("target", "recipe", "knowledge", "block")


@cli.group()
def zoo():
    """Community zoo: signed targets, recipes and knowledge packs (nothing is ever uploaded by the framework)"""
    pass


def _zoo(ctx: FrameworkContext):
    ctx.require_framework()
    cm = ctx.manager.get_component("community_manager")
    if cm is None:
        console.print("[red]The community manager is not available.[/red]")
        sys.exit(1)
    return cm


def _zoo_fail(error: Exception, code: int = 1) -> NoReturn:
    console.print(f"[red]{escape(str(error))}[/red]")
    sys.exit(code)


def _public_keys(files, kind):
    from orchestrator.Core.community_pack import KeyFileError, read_public_key_files
    try:
        return read_public_key_files(files, kind)   # the Community Hub reads key files the same way
    except KeyFileError as e:
        _zoo_fail(click.UsageError(str(e)) if e.code == "not_text" else ValueError(str(e)), 2)


@zoo.command('list')
@click.option('--kind', type=click.Choice(ZOO_KINDS), help='Only this kind')
@click.option('--refresh', is_flag=True, help='Download the signed index again')
@click.option('--json', 'as_json', is_flag=True, help='Machine-readable output')
@pass_context
def zoo_list(ctx: FrameworkContext, kind: Optional[str], refresh: bool, as_json: bool):
    """List the community index and installed packs with their trust level"""
    items, note = _zoo(ctx).listing(refresh)
    items = [i for i in items if not kind or i.kind == kind]
    if as_json:
        click.echo(json.dumps([{"kind": i.kind, "id": i.id, "version": i.version, "trust": i.trust.value,
                                "installed_version": i.installed_version, "revoked": i.revoked,
                                "author": i.author, "title": i.title} for i in items], indent=2))
        return
    table = Table(title="Community zoo")
    for column in ("Kind", "ID", "Version", "Trust", "Installed", "Author", "Title"):
        table.add_column(column)
    for i in items:
        table.add_row(i.kind, escape(i.id), i.version, i.trust.value, i.installed_version or "-",
                      escape(i.author), escape(i.title))
    console.print(table)
    console.print(f"[dim]{escape(note)}[/dim]")


@zoo.command('show')
@click.argument('pack_id')
@click.option('--kind', type=click.Choice(ZOO_KINDS), help='Kind, if the id exists for several')
@pass_context
def zoo_show(ctx: FrameworkContext, pack_id: str, kind: Optional[str]):
    """Show one entry of the zoo (and an installed recipe)"""
    found = _zoo(ctx).details(pack_id, kind)   # the Community Hub's Details... shows the same
    if not found:
        _zoo_fail(ValueError(f"'{pack_id}' is neither in the cached index nor installed (llm-cli zoo list --refresh)."))
    for details in found:
        console.print(Panel(escape("\n".join(details.lines())), title=escape(details.item.title)))


@zoo.command('install')
@click.argument('pack_id', required=False)
@click.option('--kind', type=click.Choice(ZOO_KINDS), default='target', show_default=True)
@click.option('--file', 'file_path', type=click.Path(exists=True, dir_okay=False, path_type=Path),
              help='Install a pack file (or an encrypted pack) instead of an index entry')
@click.option('--from', 'senders', multiple=True, type=click.Path(exists=True, dir_okay=False, path_type=Path),
              help='Encrypted packs: accept only these senders (public key files, repeatable); refused for a '
              'plain pack')
@click.option('--passphrase', 'use_passphrase', is_flag=True, help='Encrypted packs: ask for the passphrase')
@click.option('--yes', is_flag=True, help="Do not ask for a pack whose trust comes from the signed index, also a "
              "file the index lists (a file without an index entry is 'local' and is always confirmed)")
@pass_context
def zoo_install(ctx: FrameworkContext, pack_id: Optional[str], kind: str, file_path: Optional[Path],
                senders: Tuple[Path, ...], use_passphrase: bool, yes: bool):
    """Install a community pack: download pinned by the signed index, checks in quarantine, your confirmation"""
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
    from orchestrator.Core.community_manager import TrustLevel
    from orchestrator.Core.community_pack import PackError, is_encrypted_pack
    if bool(pack_id) == bool(file_path):
        _zoo_fail(click.UsageError("Give either an id from the index or --file."), 2)
    if senders and not (file_path and is_encrypted_pack(file_path)):
        _zoo_fail(click.UsageError("--from applies only to encrypted packs (.lcfpack); this pack is not encrypted. "
                                   "A plain pack shows its author signature in the summary."), 2)
    cm = _zoo(ctx)
    try:
        if file_path:
            # An encrypted pack opens with your own age identity, or with the passphrase.
            passphrase = click.prompt("Passphrase", hide_input=True, err=True) if use_passphrase else None
            prepared = cm.prepare_install_file(file_path, passphrase=passphrase,
                                               trusted_senders=_public_keys(senders, Ed25519PublicKey) or None)
        else:
            with console.status(f"Downloading and checking {kind} {pack_id}..."):
                prepared = cm.prepare_install(kind, pack_id)
    except (PackError, OSError) as e:
        _zoo_fail(e)
    click.echo(prepared.summary(), err=True)
    asked = not (yes and prepared.trust != TrustLevel.LOCAL)
    if asked and not _interactive():
        cm.discard(prepared)
        _zoo_fail(ValueError("No terminal to confirm in: not installed (a file without an index entry is "
                             "'local' and is always confirmed; --yes does not apply to it)."))
    if asked and not click.confirm("Install this pack?", default=False, err=True):
        cm.discard(prepared)
        sys.exit(1)
    try:
        dest = cm.finish_install(prepared)
    except (PackError, OSError) as e:
        _zoo_fail(e)
    targets = ctx.manager.target_manager
    if prepared.manifest.kind == "target" and targets is not None:
        targets.initialize()
    console.print(f"[green]Installed {prepared.manifest.kind} {escape(prepared.manifest.id)} in "
                  f"{escape(str(dest))}[/green]")
    if prepared.imports_knowledge:   # a knowledge pack, or a target pack's knowledge snapshot
        _say_knowledge_import(cm)


def _say_knowledge_import(cm) -> None:
    """What the import into the knowledge base did after an install or a sort (N13: a snapshot first, and nothing
    imported without it; why a pack waits is said, never only logged)."""
    if getattr(cm, "last_sync_problem", ""):
        console.print(f"[yellow]Not imported into the knowledge base yet: {escape(cm.last_sync_problem)}[/yellow]")
    elif getattr(cm, "last_sync_snapshot", None):
        console.print(f"The knowledge base was saved first as the snapshot {escape(cm.last_sync_snapshot)} "
                      "('llm-cli knowledge snapshots' lists it).")


@zoo.command('uninstall')
@click.argument('pack_id')
@click.option('--kind', type=click.Choice(ZOO_KINDS), required=True, help='Kind of the installed pack')
@pass_context
def zoo_uninstall(ctx: FrameworkContext, pack_id: str, kind: str):
    """Uninstall an installed pack: the exact list first (its folder, its import notes, the excerpts only it holds),
    to the trash or for good, "No" by default; excerpts another pack still holds stay"""
    from orchestrator.Core.community_pack import PackError
    from orchestrator.Core.deletion import PlanChanged, size_text
    cm = _zoo(ctx)
    try:
        plan = cm.uninstall_plan(kind, pack_id)
    except PackError as e:
        _zoo_fail(e)
    accepted = confirm_deletion(plan, title=f"Uninstall {kind} pack {pack_id} ({size_text(plan.total_bytes)})",
                                again=f"llm-cli zoo uninstall {pack_id} --kind {kind}", verb="Uninstall")
    if accepted is None:
        sys.exit(1)
    try:
        result = cm.uninstall(kind, pack_id, accepted, trash=_cli_trash(ctx), audit=_cli_audit(ctx))
    except PlanChanged as e:
        _zoo_fail(e)
    except (PermissionError, RuntimeError) as e:
        _zoo_fail(e)
    _print_kept(result, kept_word="Not removed")
    where = "moved to the trash ('llm-cli trash list' shows it)" if result.trash_ids else \
        f"deleted for good, {size_text(result.freed_bytes)} freed"
    console.print(f"[green]Uninstalled {kind} {escape(pack_id)}: {len(result.done)} item(s) {where}.[/green]")
    targets = getattr(ctx.framework_manager, "target_manager", None)
    if kind == "target" and targets is not None:
        targets.initialize()
    sys.exit(1 if result.failed else 0)


@zoo.command('verify')
@click.argument('pack_file', required=False, type=click.Path(exists=True, dir_okay=False, path_type=Path))
@pass_context
def zoo_verify(ctx: FrameworkContext, pack_file: Optional[Path]):
    """Check installed packs (revoked, changed), or a pack file: format, hashes, validators and privacy scrub
    (used by the community repository's CI; works without a keyring)"""
    from orchestrator.Core.community_manager import CommunityManager
    from orchestrator.Core.community_pack import PackError
    if pack_file:
        try:
            manifest, problems = CommunityManager(None).verify_file(pack_file)
        except (PackError, OSError) as e:
            _zoo_fail(e)
        for problem in problems:
            console.print(f"[red]✘ {escape(problem)}[/red]")
        if problems:
            sys.exit(1)
        console.print(f"[green]✔ {manifest.kind} {escape(manifest.id)} {manifest.version}: acceptable[/green]")
        return
    results = _zoo(ctx).verify_installed()
    for folder, prov, trust, problems in results:
        mark = "[red]✘[/red]" if problems else "[green]✔[/green]"
        detail = "; ".join(problems) or (trust.value if trust else "")
        console.print(f"{mark} {prov.kind} {escape(prov.id)} {prov.version}: {escape(detail)}")
    if not results:
        console.print("No community packs installed.")
    sys.exit(1 if any(problems for *_, problems in results) else 0)


@zoo.command('export')
@click.argument('kind', type=click.Choice(ZOO_KINDS))
@click.argument('source', required=False)
@click.option('--author', required=True, help='Name shown as the author (a pseudonym is fine)')
@click.option('--license', 'license_', help='Licence of the pack (SPDX id); default MIT, NOASSERTION for '
              'knowledge (the pages keep their owners\' terms)')
@click.option('--model-license', default='unknown', show_default=True, help='Recipes: licence id of the model')
@click.option('--id', 'pack_id', help='Knowledge: id of the pack')
@click.option('--topic', help='Knowledge (this or --target is required): the topic its pages belong to, e.g. llama.cpp')
@click.option('--target', 'target', help='Knowledge (this or --topic is required): the target its pages belong to')
@click.option('--to', 'recipients', multiple=True, type=click.Path(exists=True, dir_okay=False, path_type=Path),
              help='Encrypt for private sharing to the age recipients (age1...) in this file (repeatable)')
@click.option('--passphrase', 'use_passphrase', is_flag=True, help='Encrypt for private sharing with a passphrase')
@click.option('--out', type=click.Path(file_okay=False, path_type=Path), help='Folder for the pack')
@click.option('--accept-proposals', 'accept_proposals', is_flag=True,
              help='A target, recipe or block that holds data private to this computer (a path on a network drive, an '
              'internal domain, an SSH configuration line) stops the export with a proposed replacement for each; this '
              'accepts them all')
@click.option('--pr', 'open_pr', is_flag=True,
              help='Hand the pack to a pull request on the community repository (gh if installed, else the browser)')
@click.option('--yes', is_flag=True, help='With --pr: submit without asking after the summary')
@pass_context
def zoo_export(ctx: FrameworkContext, kind: str, source: Optional[str], author: str, license_: Optional[str],
               model_license: str, pack_id: Optional[str], topic: Optional[str], target: Optional[str],
               recipients: Tuple[Path, ...], use_passphrase: bool, out: Optional[Path], accept_proposals: bool,
               open_pr: bool, yes: bool):
    """Export a target (SOURCE: target id), a recipe (SOURCE: a build folder or its build_info.json) or your
    knowledge base (on a --topic or a --target) as a scrubbed pack signed with your key. Shows what the privacy scrub
    changed. Data that is private to this computer never stays in a pack: what a replacement would change in a script
    stops the export with a proposal (--accept-proposals takes them)."""
    import pyrage
    from orchestrator.Core.community_manager import PackReviewNeeded, submit_contribution
    from orchestrator.Core.community_pack import PackError
    if kind in ("target", "recipe", "block") and not source:
        what = {"target": "target id", "recipe": "build folder", "block": "block id"}[kind]
        _zoo_fail(click.UsageError(f"Name the {what} to export."), 2)
    if recipients and use_passphrase:
        _zoo_fail(click.UsageError("Use --to or --passphrase, not both: age encrypts to keys or to one passphrase."), 2)
    if kind == "knowledge" and bool(topic) == bool(target):
        _zoo_fail(click.UsageError("Knowledge always belongs to a topic or a target: give --topic or --target (not "
                                   "both)."), 2)
    if kind != "knowledge" and (topic or target):
        _zoo_fail(click.UsageError("--topic and --target apply only to a knowledge pack."), 2)
    if kind == "recipe" and source and Path(source).is_dir():
        source = str(Path(source) / "build_info.json")
    cm = _zoo(ctx)
    passphrase = click.prompt("Passphrase", hide_input=True, confirmation_prompt=True, err=True) \
        if use_passphrase else None
    try:
        result = cm.export_pack(kind, source, author=author, license=license_, pack_id=pack_id,
                                model_license=model_license,
                                recipients=_public_keys(recipients, pyrage.x25519.Recipient),
                                passphrase=passphrase, out_dir=out, topic=topic, target=target,
                                accept_proposals=accept_proposals)
    except PackReviewNeeded as e:
        click.echo("Private to this computer, with the proposed replacement:\n" + e.details(), err=True)
        _zoo_fail(e)
    except (PackError, OSError, ValueError) as e:
        _zoo_fail(e)
    click.echo(result.summary())
    if not open_pr:
        console.print("[dim]Review the pack, then share the file or submit it with --pr.[/dim]")
        return
    if result.encrypted:
        _zoo_fail(ValueError("Encrypted packs are for private sharing; they are not submitted to the community."))
    # Publishing is a release of its own: only after the summary and the scrub changes were shown.
    if not yes and not (_interactive() and click.confirm(
            "Submit this pack to the public community repository?", default=False, err=True)):
        _zoo_fail(ValueError(f"Not submitted; the pack is ready at {result.path}."))
    try:
        console.print(escape(submit_contribution(result.path, ctx.manager.config.get("community_repo", ""),
                                                 kind)))
    except PackError as e:
        _zoo_fail(e)


@zoo.command('keys')
@pass_context
def zoo_keys(ctx: FrameworkContext):
    """Show your public keys: give them to people who send you encrypted packs or check your signed packs"""
    from orchestrator.Core.community_pack import PackError
    ctx.require_framework()
    try:
        from orchestrator.Core.person_keys import user_keys
        click.echo(user_keys(ctx.manager.secrets_manager).export_public(), nl=False)
    except PackError as e:
        _zoo_fail(e)


# --- the maintainer of the community repository (orchestrator/Core/community_maintainer.py; the person only) --------

@zoo.group('maintainer')
def zoo_maintainer():
    """For the maintainer of the community repository: signing key, review and publish, revoke (your own gh login)"""
    pass


def _maintainer(ctx: FrameworkContext):
    """The maintainer actions for community_repo, every step printed (the Community Hub's Maintainer tab does the
    same)."""
    from orchestrator.Core import community_maintainer as cmaint
    ctx.require_framework()

    def report(code: str, values: dict) -> None:
        console.print(f"[dim]{escape(cmaint.say(f'zoo.maint.step.{code}', **values))}[/dim]")
    try:
        return cmaint.for_framework(ctx.framework_manager, "cli", progress=report)
    except cmaint.MaintainerError as e:
        _zoo_fail(e)


def _maintainer_key(m, key_name: Optional[str]) -> str:
    from orchestrator.Core.community_maintainer import MaintainerError
    key = key_name or m.remembered_key()
    if not key:
        _zoo_fail(MaintainerError("no_key_name"))
    return key


@zoo_maintainer.command('key')
@click.argument('name')
@click.option('--save', 'save_to', type=click.Path(dir_okay=False, path_type=Path),
              help='Also save the public entry to this text file (an existing file is never replaced)')
@pass_context
def zoo_maintainer_key(ctx: FrameworkContext, name: str, save_to: Optional[Path]):
    """Once: create the index signing key in this computer's keyring and show its public entry for
    configs/community_keys.yml (a key of that name is never replaced)"""
    from orchestrator.Core import community_maintainer as cmaint
    if save_to is not None and save_to.exists():
        _zoo_fail(cmaint.MaintainerError("file_exists", path=str(save_to)))
    ctx.require_framework()
    audit = getattr(getattr(ctx.framework_manager, "tool_registry", None), "audit", None)
    try:
        entry = cmaint.create_signing_key(name, audit=audit, actor="cli")
    except cmaint.MaintainerError as e:
        _zoo_fail(e)
    console.print(escape(cmaint.say("zoo.maint.key.done", name=entry.name, key_id=entry.key_id)))
    click.echo(entry.text(), nl=False)
    if save_to is not None:
        try:
            console.print(escape(cmaint.say("zoo.maint.key.saved", path=str(entry.save(save_to)))))
        except (cmaint.MaintainerError, OSError) as e:
            _zoo_fail(e)
    try:
        cmaint.for_framework(ctx.framework_manager, "cli").remember_key(entry.name)
    except (cmaint.MaintainerError, OSError):
        pass


@zoo_maintainer.command('review')
@click.argument('item', required=False)
@click.option('--review-dir', type=click.Path(file_okay=False, path_type=Path),
              help='Write every file of the packs to this new or empty folder instead of printing them')
@click.option('--key', 'key_name', help='Name of the signing key (default: the one used last)')
@click.option('--trust', type=click.Choice(["community", "verified"]), default="community", show_default=True,
              help="verified only when someone other than the author reproduced the pack")
@click.option('--title', help='Title shown in the hub (a contribution with one pack; default: the pack id)')
@pass_context
def zoo_maintainer_review(ctx: FrameworkContext, item: Optional[str], review_dir: Optional[Path],
                          key_name: Optional[str], trust: str, title: Optional[str]):
    """Without ITEM: the open pull requests that add packs, and merged packs not published yet. With ITEM (a pull
    request number, or main:contributions/KIND/FILE.zip): fetch its packs, check them (zoo verify), show every file,
    then ask "Publish?" ("No" is the default). Yes merges it, moves the pack to packs/, adds its index entry, signs the
    index and merges that as a pull request after the required check; Ctrl+C cancels before the last merge."""
    from orchestrator.Core import community_maintainer as cmaint
    m = _maintainer(ctx)
    if not item:
        try:
            items = m.contributions()
        except cmaint.MaintainerError as e:
            _zoo_fail(e)
        if not items:
            console.print(escape(cmaint.say("zoo.maint.none")))
            return
        table = Table(title=f"Contributions to {m.repo}")
        for column in ("zoo.maint.col.item", "zoo.maint.col.title", "zoo.maint.col.author", "zoo.maint.col.packs",
                       "zoo.maint.col.check"):
            table.add_column(cmaint.say(column))
        for found in items:   # a title or author can hold a direction override: shown as escapes
            table.add_row(escape(found.label), escape(cmaint.one_line(found.title)),
                          escape(cmaint.one_line(found.author)),
                          escape("\n".join(cmaint.one_line(p) for p in found.packs)),
                          cmaint.say(f"zoo.maint.check.{found.check}"))
        console.print(table)
        console.print("[dim]Review one: llmcf zoo maintainer review NUMBER[/dim]")
        return
    try:
        review = m.review(m.find(item), review_dir)
    except cmaint.MaintainerError as e:
        _zoo_fail(e)
    try:
        for pack in review.packs:
            click.echo(f"\n=== {pack.line()}")
            if review_dir is not None:
                click.echo(f"Written to {review.folder / pack.file_name} and {review.folder / Path(pack.file_name).stem}:")
            for file in pack.files:
                if review_dir is not None:
                    click.echo(f"  {cmaint.shown_text(file.path)} ({file.size} bytes)")
                    continue
                click.echo(f"\n----- {cmaint.shown_text(file.path)} ({file.size} bytes) -----")
                click.echo(cmaint.shown_text(file.text) if file.text is not None
                           else cmaint.say("zoo.maint.binary", size=file.size))
        problems = review.problems()
        click.echo("")
        if not review.ok:
            _zoo_fail(cmaint.MaintainerError("rejected", problems="\n".join(f"- {p}" for p in problems)
                                             or "- no pack"))
        console.print(f"[green]{escape(cmaint.say('zoo.maint.reviewed.ok', item=review.item.label))}[/green]")
        key = _maintainer_key(m, key_name)
        question = cmaint.say("zoo.maint.publish.ask", packs="\n".join(p.line() for p in review.packs),
                              item=review.item.label, trust=trust, key=key)
        if not (_interactive() and click.confirm(question, default=False)):
            _zoo_fail(ValueError(cmaint.say("zoo.maint.publish.no")))
        try:
            m.publish(review, key_name=key, trust=trust, title=title or "")
        except cmaint.MaintainerError as e:
            _zoo_fail(e)
    finally:
        review.discard()


@zoo_maintainer.command('revoke')
@click.argument('kind', type=click.Choice(ZOO_KINDS))
@click.argument('pack_id')
@click.option('--reason', required=True, help='Why (every user sees it; at most 300 characters)')
@click.option('--version', 'version', help='Only this version (default: every version of the id)')
@click.option('--sha256', help='Only exactly this file (its sha256 from the index)')
@click.option('--key', 'key_name', help='Name of the signing key (default: the one used last)')
@pass_context
def zoo_maintainer_revoke(ctx: FrameworkContext, kind: str, pack_id: str, reason: str, version: Optional[str],
                          sha256: Optional[str], key_name: Optional[str]):
    """Revoke a published pack: added to the revoked list of the signed index, version raised, signed, merged as a
    pull request after the required check ("No" is the default of the question)"""
    from orchestrator.Core import community_maintainer as cmaint
    if version and sha256:
        _zoo_fail(click.UsageError("Use --version or --sha256, not both."), 2)
    try:
        what = cmaint.describe_revocation(cmaint.revocation(kind, pack_id, reason=reason, version=version,
                                                            sha256=sha256))
    except cmaint.MaintainerError as e:
        _zoo_fail(e)
    m = _maintainer(ctx)
    key = _maintainer_key(m, key_name)
    question = cmaint.say("zoo.maint.revoke.ask", what=what, reason=reason, key=key)
    if not (_interactive() and click.confirm(question, default=False)):
        _zoo_fail(ValueError(cmaint.say("zoo.maint.revoke.no")))
    try:
        m.revoke(kind, pack_id, reason=reason, version=version, sha256=sha256, key_name=key)
    except cmaint.MaintainerError as e:
        _zoo_fail(e)


# ============================================================================
# ACP AGENTS: external coding agents the person picks, run with this framework's tools (Core/acp_hosts.py)
# ============================================================================

@cli.group()
def agents():
    """External ACP agents you pick (from the ACP registry or your own command), run with this framework's tools"""
    pass


def _agent_store(ctx: FrameworkContext, boot: bool = False):
    """The person's agents; `boot`: with the framework's credential vault and audit log (add, remove, login, run)."""
    from orchestrator.Core.acp_hosts import AgentStore
    if boot:
        ctx.require_framework()
        return AgentStore.for_framework(ctx.framework_manager)
    config, _ = _settings(ctx)
    return AgentStore(_state_dir(ctx), config=config)


def _agent_fail(error: BaseException, code: int = 1) -> NoReturn:
    _say_error(error)
    sys.exit(code)


@agents.command('list')
@click.option('--json', 'as_json', is_flag=True, help='Machine-readable output')
@pass_context
def agents_list(ctx: FrameworkContext, as_json: bool):
    """List the agents you added: name, kind, version, where it came from, whether it needs the internet"""
    entries = _agent_store(ctx).list()
    if as_json:
        click.echo(json.dumps({"agents": [e.ai_view() for e in entries]}, indent=2, sort_keys=True))
        return
    if not entries:
        console.print("No agent added yet ('llm-cli agents search --refresh', then 'llm-cli agents add ID').")
        return
    table = Table(title="ACP agents")
    for column in ("Name", "Kind", "Version", "From", "Internet", "Keys"):
        table.add_column(column, overflow="fold")
    for e in entries:
        table.add_row(escape(e.name), e.kind, escape(e.version or "-"), e.source, "needed" if e.network else "local",
                      escape(", ".join(e.keys) or "-"))
    console.print(table)


@agents.command('search')
@click.argument('text', required=False, default="")
@click.option('--refresh', is_flag=True, help='Fetch the ACP registry first (over HTTPS; refused in offline mode)')
@click.option('--json', 'as_json', is_flag=True, help='Machine-readable output')
@pass_context
def agents_search(ctx: FrameworkContext, text: str, refresh: bool, as_json: bool):
    """Search the ACP registry (the copy fetched last; --refresh fetches it now)"""
    from orchestrator.Core.acp_hosts import AgentError
    from orchestrator.utils.locality import LocalityRefused
    store = _agent_store(ctx)
    if refresh:
        try:
            store.refresh_registry("cli")
        except (AgentError, LocalityRefused) as e:
            _agent_fail(e)
    agents_found = store.search(text)
    if as_json:
        click.echo(json.dumps({"agents": [{"id": a.id, "name": a.name, "version": a.version, "license": a.license,
                                           "kinds": a.kinds(), "description": a.description} for a in agents_found]},
                              indent=2, sort_keys=True))
        return
    if store.cached_registry()[1] is None:
        console.print("The ACP registry was not fetched yet: 'llm-cli agents search --refresh'.")
        return
    table = Table(title=f"ACP registry ({len(agents_found)} agents)")
    for column in ("Id", "Name", "Version", "Licence", "Distribution", "Description"):
        table.add_column(column, overflow="fold")
    for a in agents_found:
        table.add_row(escape(a.id), escape(a.name), escape(a.version), escape(a.license or "-"),
                      ", ".join(a.kinds()), escape(a.description))
    console.print(table)


def _show_agent_preview(preview) -> None:
    e = preview.entry
    console.print(f"[bold]{escape(e.name)}[/bold] {escape(e.version)} (text from the ACP registry or from you)")
    for label, value in (("Description", e.description), ("Distribution", e.kind), ("Licence", e.license or "-"),
                         ("Command", preview.command_line), ("Download", preview.download),
                         ("Checksum (sha256)", preview.sha256),
                         ("Internet", "needed (refused in offline mode)" if e.network else "not needed (local)"),
                         ("Keys", ", ".join(e.keys))):
        if value:
            console.print(f"  {label}: {escape(_printable(value))}")
    for problem in preview.problems:
        console.print(f"[yellow]  Not possible: {escape(problem)}[/yellow]")


@agents.command('add')
@click.argument('agent_id', required=False)
@click.option('--kind', type=click.Choice(['npx', 'uvx', 'binary']), help='Which distribution of a registry agent')
@click.option('--command', 'command', help='Your own agent: the full path of its program')
@click.option('--name', help='Your own agent: its name')
@click.option('--arg', 'args', multiple=True, help='Your own agent: one argument (repeat it)')
@click.option('--local', is_flag=True, help='Your own agent works without the internet (it may start in offline mode)')
@click.option('--key', 'keys', multiple=True, help='Your own agent: a variable its key goes into (repeat it)')
@pass_context
def agents_add(ctx: FrameworkContext, agent_id: Optional[str], kind: Optional[str], command: Optional[str],
               name: Optional[str], args: Tuple[str, ...], local: bool, keys: Tuple[str, ...]):
    """Add an agent from the ACP registry (by its id) or your own command, after you saw its name, description,
    distribution, licence and the exact command, and said yes ("No" is the default)"""
    from orchestrator.Core.acp_hosts import AgentError
    from orchestrator.utils.locality import LocalityRefused
    if bool(agent_id) == bool(command):
        _agent_fail(click.UsageError("Give a registry agent's id, or --command with --name for your own agent."), 2)
    store = _agent_store(ctx, boot=True)
    try:
        if agent_id:
            preview = store.preview_registry(agent_id, kind or "")
        else:
            own = command or ""   # exactly one of the id and --command is given (checked above)
            preview = store.preview_command(name or Path(own).stem, own, args, local=local, keys=keys)
    except AgentError as e:
        _agent_fail(e)
    _show_agent_preview(preview)
    if not preview.ok:
        sys.exit(1)
    if not (_interactive() and click.confirm(f"Add {preview.entry.name} and run it with this command when you start "
                                             "it?", default=False)):
        console.print("Nothing was added.")
        return
    try:
        entry = store.add(preview, "cli")
    except (AgentError, LocalityRefused, RuntimeError) as e:
        _agent_fail(e)
    import shlex
    console.print(f"[green]{escape(entry.name)} was added.[/green] Sign in with 'llm-cli agents login "
                  f"{shlex.quote(entry.id)}', then 'llm-cli agents run {shlex.quote(entry.id)}'.")


@agents.command('remove')
@click.argument('names', metavar='NAME...', nargs=-1, required=True)
@pass_context
def agents_remove(ctx: FrameworkContext, names: Tuple[str, ...]):
    """Remove agents: their installed program, working folder, entry and keys, after you confirm the full list"""
    from orchestrator.Core.acp_hosts import AgentError
    from orchestrator.Core.deletion import PlanChanged, size_text
    store = _agent_store(ctx, boot=True)
    try:
        plan = store.deletion_plan(list(names))
    except AgentError as e:
        _agent_fail(e)
    if plan is None:
        console.print("Nothing to remove.")
        return
    accepted = confirm_deletion(plan, title=f"ACP agents ({size_text(plan.total_bytes)})",
                                again="llm-cli agents remove")
    if accepted is None:
        return
    trash, _audit = _person_trash(ctx, store.state_dir)
    try:
        result = store.delete(accepted, trash=trash)
    except (PlanChanged, PermissionError, RuntimeError) as e:
        _agent_fail(e)
    _print_deletion_result(result, accepted)


@agents.command('login')
@click.argument('name')
@click.option('--method', 'method_id', help="The id of the agent's sign-in method (default: ask)")
@click.option('--key', 'variable', help="Store a key for the agent in the credential vault (asked hidden)")
@pass_context
def agents_login(ctx: FrameworkContext, name: str, method_id: Optional[str], variable: Optional[str]):
    """Sign in to an agent with its own sign-in: its browser login (the provider's sign-in and second factor), its
    login command in this terminal, or keys stored in the credential vault"""
    from orchestrator.Core.acp_client import AgentHost, AgentSession, run_login_attached
    from orchestrator.Core.acp_hosts import AgentError
    store = _agent_store(ctx, boot=True)
    if variable:
        if not _interactive():
            _agent_fail(ValueError("A key is asked at a terminal only (hidden)."))
        value = click.prompt(f"Key for {variable}", hide_input=True, confirmation_prompt=True)
        try:
            store.set_key(name, variable, value, "cli")
        except AgentError as e:
            _agent_fail(e)
        console.print(f"[green]Stored in the credential vault; it goes only to this agent as {escape(variable)}."
                      "[/green]")
        return
    try:
        spec = store.launch_spec(name, "cli")
        session = AgentSession(spec, AgentHost(), store, "cli")
        _agent_start_line(spec)
        methods = session.start()
    except AgentError as e:
        _agent_fail(e)
    try:
        if not methods:
            console.print(f"{escape(spec.entry.name)} lists no sign-in: it signs in by itself, or needs none.")
            return
        chosen = next((m for m in methods if m.id == method_id), None) if method_id else None
        if chosen is None:
            for number, m in enumerate(methods, 1):
                console.print(f"  {number}. {escape(m.name)} ({m.type}) {escape(m.description)}")
            if not _interactive():
                _agent_fail(ValueError("Choose a sign-in method with --method."))
            pick = click.prompt("Sign in with", type=click.IntRange(1, len(methods)), default=1)
            chosen = methods[pick - 1]
        if chosen.type == "agent":
            console.print("The agent opens its own sign-in (in your browser); finish it there.")
            session.authenticate(chosen.id)
        else:   # terminal
            session.close()
            code = run_login_attached(spec, chosen, store)
            store.record_event("cli", spec.entry, f"terminal sign-in ended ({code})")
            if code:
                _agent_fail(AgentError(f"The agent's own sign-in ended with exit code {code}."))
        console.print(f"[green]Signed in to {escape(spec.entry.name)}.[/green]")
    except AgentError as e:
        _agent_fail(e)
    finally:
        session.close()


def _agent_start_line(spec) -> None:
    """The wait line before an agent starts: the first start of a freshly added npx/uvx agent may download its package
    first (up to FIRST_START_TIMEOUT), every later start is quick."""
    from orchestrator.Core.acp_client import FIRST_START_TIMEOUT
    if getattr(spec, "first_start", False):
        console.print(f"{escape(spec.entry.name)} starts for the first time and may download its package first; this "
                      f"can take up to {int(FIRST_START_TIMEOUT // 60)} minutes.")


class _TerminalAgentHost:
    """The terminal as the host of a running agent: its text and thoughts as they come, tool calls with status, the
    plan; permission questions answered here (allow once or reject; "No" is the default)."""

    def __init__(self, name: str):
        import threading
        self.name = name
        self.lock = threading.Lock()

    def on_event(self, event) -> None:
        with self.lock:
            if event.kind == "text":
                click.echo(_printable(event.text), nl=False)
            elif event.kind == "thought":
                click.secho(_printable(event.text), dim=True, nl=False)
            elif event.kind == "tool":
                click.secho(f"\n[tool {_printable(event.text) or event.tool_id}: {event.status or '...'}]", fg="cyan")
            elif event.kind == "plan":
                click.secho("\nPlan: " + "; ".join(f"{_printable(c)} ({s})" for c, s in event.entries), fg="cyan")
            else:
                click.secho(f"\n{_printable(event.text)}", fg="yellow")

    def ask_permission(self, question) -> str:
        with self.lock:
            click.echo()
            if not question.allow_option:   # only "always" or reject offered: nothing to allow once
                click.echo(f"{self.name} wants to: {_printable(question.title)}. It offers no 'allow once' for "
                           "this, only 'always', which the framework never chooses: rejected.")
                return "reject"
            if question.has_always:
                click.echo("(Its 'always' option is not offered here: standing approvals are made in the "
                           "framework's approvals.)")
            ok = _interactive() and click.confirm(f"{self.name} wants to: {_printable(question.title)}. Allow once?",
                                                  default=False)
        return "allow" if ok else "reject"

    def ask_form(self, question):
        if not _interactive():
            return None
        with self.lock:
            click.echo(f"\n{self.name} asks: {_printable(question.message)}")
            values = {}
            for field_name, kind, title in question.fields:
                if kind == "boolean":
                    values[field_name] = click.confirm(_printable(title), default=False)
                elif kind == "choice":
                    values[field_name] = click.prompt(_printable(title),
                                                      type=click.Choice(list(question.choices[field_name])))
                elif kind == "number":
                    values[field_name] = click.prompt(_printable(title), type=float)
                else:
                    values[field_name] = click.prompt(_printable(title))
            return values if click.confirm("Send these answers?", default=False) else None


@agents.command('run')
@click.argument('name')
@pass_context
def agents_run(ctx: FrameworkContext, name: str):
    """Chat with an agent in this terminal: it works with this framework's tools (every call through your
    permissions, approvals and the audit log); Ctrl+C stops its turn, an empty line or Ctrl+D ends"""
    import threading
    from orchestrator.Core.acp_client import AgentSession
    from orchestrator.Core.acp_hosts import AgentError
    store = _agent_store(ctx, boot=True)
    try:
        spec = store.launch_spec(name, "cli")
    except AgentError as e:
        _agent_fail(e)
    session = AgentSession(spec, _TerminalAgentHost(spec.entry.name), store, "cli")
    _agent_start_line(spec)
    try:
        session.start()
        session.new_session()
        console.print(f"{escape(spec.entry.name)} is ready (its words are its own; it uses this framework's tools "
                      "only). An empty line ends.")
        while True:
            try:
                text = click.prompt("You", default="", show_default=False)
            except (EOFError, click.Abort):
                break
            if not text.strip():
                break
            result: Dict[str, Any] = {}
            worker = threading.Thread(target=lambda: result.setdefault("stop", _agent_turn(session, text, result)),
                                      daemon=True)
            worker.start()
            while worker.is_alive():
                try:
                    worker.join(0.2)
                except KeyboardInterrupt:
                    session.cancel()
            click.echo()
            if "error" in result:
                _say_error(result["error"])
                if getattr(result["error"], "code", "") == "not_signed_in":
                    break
    except AgentError as e:
        _agent_fail(e)
    finally:
        session.close()


def _agent_turn(session, text: str, result: Dict[str, Any]) -> str:
    try:
        return session.prompt(text)
    except Exception as e:  # noqa: BLE001 - shown by the loop
        result["error"] = e
        return "error"


if __name__ == "__main__":
    cli()
