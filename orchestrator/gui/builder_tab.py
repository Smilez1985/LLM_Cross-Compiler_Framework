#!/usr/bin/env python3
"""
LLM Cross-Compiler Framework - Builder Tab (v2.4.0)
DIREKTIVE: Goldstandard GUI Component. IMatrix Enabled.

Der Haupt-Tab für die Konfiguration und den Start von Builds.
Integriert Hardware-Probing, AI-Optimierung und Smart Calibration.

Updates v2.4.0:
- Added Smart Calibration (IMatrix) Controls.
- Updated BuildRequest handling for IMatrix parameters.
"""

import platform
from pathlib import Path
from typing import Any
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, 
    QComboBox, QPushButton, QGroupBox, QCheckBox, 
    QMessageBox, QFileDialog, QStackedWidget,
    QPlainTextEdit, QFormLayout, QMenu, QDialog, QLineEdit, QDialogButtonBox
)
from PySide6.QtCore import Qt, QThread, Signal, QTimer, QRect
from PySide6.QtGui import QPixmap, QAction

from orchestrator.gui.builder_parts import (BoardAdvice, BuildProgressPanel, PilotAlternatives, after_probe,
                                            apply_ditto_settings, bind_builder_form, board_confirmed, person_target,
                                            read_probe)
from orchestrator.gui.dialogs import fill_recent, select_recent
from orchestrator.gui.ditto_switch import SwitchBox
from orchestrator.gui.explain import term_label
from orchestrator.gui.plain import (ask, button_text, editable_field, error_text, lines_text, next_text, plain_label,
                                    plain_tooltip, problems_text)
from orchestrator.utils import input_history
from orchestrator.utils.localization import current_language, ui_text
from orchestrator.utils.said import in_language, said_of

# SSH needs paramiko (used through orchestrator.utils.ssh_trust): true while it imports, asked when first tested.
from orchestrator.remote.transport import PARAMIKO_AVAILABLE  # noqa: E402

from orchestrator.Core.orchestrator import ModelFormat, OptimizationLevel, PriorityLevel  # noqa: E402

# --- DIALOGS ---


# Formats with a working pipeline, and quantization suggestions per format (free text is allowed). The lists of what a
# target offers live in Core/build_formats.py (the CLI's `build start --format` offers the same); kept here under
# their old names.
from orchestrator.Core.build_formats import (PIPELINE_FORMATS, build_host_arch, offered_formats,  # noqa: E402
                                             probe_formats, unchecked_formats)

BUILD_FORMATS = list(PIPELINE_FORMATS)


def _unchecked_formats():
    """What a target without capabilities is offered (every ModelFormat but hf, the three with a working pipeline
    first; build_formats.unchecked_formats, as the CLI's --format offers it): it is not checked against any of them,
    by the CLI or here."""
    return unchecked_formats()


UNCHECKED_FORMATS = _unchecked_formats()
# The build priorities of `llm-cli build start --priority` (PriorityLevel names), normal first as the default.
PRIORITIES = ("NORMAL", "LOW", "HIGH", "URGENT", "CRITICAL")
QUANT_SUGGESTIONS = {
    "gguf": ["Q4_K_M", "Q5_K_M", "Q6_K", "Q8_0", "IQ4_XS", "Q3_K_M", "F16", "BF16"],
    "rkllm": ["w4a16", "w4a16_g128", "w8a8", "w8a8_g256"],
    "rknn": ["fp16", "i8"],
}
# Ungated models that build without a Hugging Face token, offered after the user's recent models: the model
# suggestions of the source catalogue (configs/project_sources.yml, sections tiny_models and models; small ones first),
# as `llm-cli models suggestions` lists them. The field stays editable: any Hugging Face id or local path works.
from orchestrator.Core.doc_sources import model_suggestions  # noqa: E402

MODEL_SUGGESTIONS = [m.repo_id for m in model_suggestions()]

class SSHConnectDialog(QDialog):
    """Simple Dialog to get SSH Credentials. recent: devices used before (newest first)."""
    def __init__(self, parent=None, recent=()):
        super().__init__(parent)
        self.setWindowTitle(ui_text("builder.ssh.title"))
        self.setFixedWidth(300)
        
        layout = QFormLayout(self)
        self.ip_input = QComboBox()
        self.ip_input.setEditable(True)
        self.ip_input.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        fill_recent(self.ip_input, recent)
        editable_field(self.ip_input).setPlaceholderText("192.168.1.X")
        self.user_input = QLineEdit()
        self.user_input.setPlaceholderText("root / pi / rock")
        self.pass_input = QLineEdit()
        self.pass_input.setEchoMode(QLineEdit.EchoMode.Password)
        
        layout.addRow(ui_text("builder.ssh.address"), self.ip_input)
        layout.addRow(ui_text("builder.ssh.user"), self.user_input)
        self.pass_input.setPlaceholderText(ui_text("builder.ssh.password.hint"))
        layout.addRow(ui_text("builder.ssh.password"), self.pass_input)
        self._add_port_and_label(layout)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _add_port_and_label(self, layout):
        """The board's SSH port and the person's name for it (`llmcf scan --device ... --port --label`)."""
        from PySide6.QtWidgets import QSpinBox
        from orchestrator.gui.plain import plain_tooltip
        self.setFixedWidth(360)
        self.port_input = QSpinBox()
        self.port_input.setObjectName("spin_scan_port")
        self.port_input.setRange(1, 65535)
        self.port_input.setValue(22)
        self.port_input.setToolTip(plain_tooltip(ui_text("deploy.port.tip")))
        layout.addRow(ui_text("deploy.port"), self.port_input)
        self.label_input = QLineEdit()
        self.label_input.setObjectName("txt_scan_label")
        self.label_input.setMaxLength(64)
        self.label_input.setPlaceholderText(ui_text("deploy.label.hint"))
        self.label_input.setToolTip(plain_tooltip(ui_text("deploy.label.tip")))
        layout.addRow(ui_text("deploy.label"), self.label_input)

    def get_data(self):
        return self.ip_input.currentText().strip(), self.user_input.text(), self.pass_input.text()

    def get_options(self):
        """(port, the person's name for the board or None)."""
        return int(self.port_input.value()), " ".join(self.label_input.text().split()) or None

# --- WORKERS ---

LOCAL_PROBE_FILE = "target_hardware_config_local.txt"  # the probe of this computer, in probe_result_dir()


def choose_save_file(parent, title: str, start: str, filters: str):
    """The operating system's own save dialog: (path, chosen filter); ("", "") when the person cancels (tests
    replace it)."""
    return QFileDialog.getSaveFileName(parent, title, start, filters)


def probe_result_dir(framework) -> Path:
    """Where the GUI keeps hardware probe results: <cache_dir>/probes, with cache_dir as configured (a relative value
    is relative to the installation, never the working directory)."""
    from orchestrator.Core.framework import resolve_install_path
    get = getattr(getattr(framework, "config", None), "get", None)
    cache = (get("cache_dir", "cache") if callable(get) else None) or "cache"
    resolve = getattr(framework, "resolve_path", None) or resolve_install_path
    return Path(resolve(cache)) / "probes"


class LocalScanWorker(QThread):
    """Runs the hardware probe on this computer the way `llmcf scan` does (orchestrator/runtime/scan_steps.scan_local:
    the Python probe, or the fallback script with `use_script`), stores it as this computer's probe (probe id local,
    the one AI clients and Ditto name) and writes the profile file (`--output`, with `as_json` the JSON view). The tab
    loads a KEY=VALUE copy in probe_result_dir (`gui_copy`) for the target match and the module wizard."""
    scanned = Signal(bool, str, str)  # success, message, the file the tab loads

    def __init__(self, framework, output_file, *, use_script=False, as_json=False, gui_copy=None):
        super().__init__()
        self.framework = framework
        self.output_file = Path(output_file)
        self.use_script, self.as_json = bool(use_script), bool(as_json)
        self.gui_copy = Path(gui_copy) if gui_copy else None

    def run(self):
        from orchestrator.runtime.probe_service import HardwareProbes, ProbeError
        from orchestrator.runtime.scan_steps import ProfileWriteError, scan_local, write_profile_file
        try:
            scan = scan_local(HardwareProbes.for_framework(self.framework), self.output_file, as_json=self.as_json,
                              use_script=self.use_script)
            load = self.output_file
            if self.gui_copy is not None and (self.as_json or self.gui_copy != self.output_file):
                write_profile_file(scan.profile, self.gui_copy)
                load = self.gui_copy
        except ProbeError as e:
            self.scanned.emit(False, "\n".join(p for p in (
                ui_text("deploy.scan.failed", reason=error_text(e)), e.detail, next_text(e)) if p), "")
            return
        except ProfileWriteError as e:
            self.scanned.emit(False, ui_text("deploy.scan.write_failed", path=str(e.path), reason=error_text(e)), "")
            return
        except Exception as e:  # noqa: BLE001 - shown to the person
            self.scanned.emit(False, ui_text("deploy.scan.failed", reason=error_text(e)), "")
            return
        how = ui_text("deploy.scan.how.script" if scan.how == "fallback script" else "deploy.scan.how.python")
        lines = [ui_text("deploy.scan.done", how=how, path=str(scan.output_file))]
        lines += [ui_text("deploy.scan.note", note=note) for note in scan.notes]
        lines.append(ui_text("deploy.scan.stored", path=str(scan.local_path)))
        if scan.needs_reprobe:
            lines.append(ui_text("deploy.scan.reprobe"))
        self.probe_id = "local"  # the probe id of this computer: the build the tab starts next is planned for it
        self.scanned.emit(True, "\n".join(lines), str(load))


class SSHProbeWorker(QThread):
    """Runs the hardware probe on a trusted device over SSH, the way `llm-cli scan --device` does (the same core step,
    orchestrator/runtime/scan_steps.scan_device): the probe script travels on the command's stdin (the Python probe
    with python3 -I when the device has Python 3.8 or newer, else the shell probe), so nothing is written on the
    device, also where /tmp is mounted noexec. The profile is kept under the device's ID (from its host key) with the
    person's label, written to result_dir for the GUI, the SSH user becomes the board's deploy user and the board's
    trusted, paired record is written (audited as the person's decision in the GUI). While the board's network is gone
    the scan waits for it (N5) and says so in `line` (remote/text.py wait_lines, as the Boards window says it);
    `cancel` (one session.CancelToken, as every board step has) ends the wait and the probe at once. `signer`: the
    framework's board signer for the pairing (`lambda: board_ops.framework_signer(framework)`, scan_device's)."""
    scanned = Signal(bool, str, str) # success, message, file_path
    line = Signal(str)   # a line for the log while the scan runs: the wait for the board and its answer

    def __init__(self, ip, user, password, state_dir, result_dir, port=22, *, label=None, audit=None,
                 audit_factory=None, signer=None, key=None):
        from orchestrator.remote.session import CancelToken
        super().__init__()
        self.ip = ip
        self.user = user
        self.password = password
        self.port = port
        self.label = label
        self.audit = audit
        self.audit_factory = audit_factory   # opens the audit log only when the board's record is written
        self.state_dir = Path(state_dir)
        self.result_dir = Path(result_dir)
        self.cancel = CancelToken()
        self.signer = signer
        self.key = key   # the host key of the window's question (gui/host_key.py)
        self.chooser: Any = None   # gui/key_tier_ask.py GuiTierChooser: the person's questions for a weaker board
        self.mode = "private"   # Core/config_manager.py framework_mode of the window's framework

    def run(self):
        password, self.password = self.password, None   # used once for this scan, never kept
        if not PARAMIKO_AVAILABLE:
            self.scanned.emit(False, ui_text("builder.ssh.no_paramiko"), "")
            return
        from orchestrator.remote import reasons
        from orchestrator.remote.address import valid_host
        from orchestrator.remote.text import wait_lines
        from orchestrator.runtime.scan_steps import DeviceScanError, scan_device
        if not valid_host(self.ip):
            self.scanned.emit(False, ui_text("builder.ssh.bad_address"), "")
            return
        # valid_host() allows no path separators, so the name stays inside result_dir.
        local_output = self.result_dir / f"target_hardware_config_{self.ip.replace(':', '_')}.txt"
        try:
            scan = scan_device(self.state_dir, self.ip, int(self.port), self.user, self.key, password=password,
                               label=self.label, output_file=local_output, via="gui", actor="gui", audit=self.audit,
                               audit_factory=self.audit_factory, cancel=self.cancel,
                               on_event=wait_lines(self.line.emit, self.ip), signer=self.signer,
                               chooser=self.chooser, mode=self.mode)
        except DeviceScanError as e:
            if e.kind == "cancelled":
                text = ui_text("deploy.remote.cancelled", address=self.ip)
            elif e.kind == "user":
                text = ui_text("deploy.bad_user")
            elif e.kind == "login":
                text = (reasons.person_text(e.reason, address=self.ip, port=int(self.port), error=e.error)
                        if e.reason in reasons.CODES
                        else ui_text("deploy.remote.login_failed", reason=error_text(e.error or e)))
            elif e.kind == "probe":
                text = ui_text("deploy.remote.probe_failed", address=self.ip, reason=error_text(e.error or e))
            elif e.kind == "weaker_tier":   # enterprise mode refuses the board's weaker key tier (nothing ran there)
                text = ui_text("boards.err.weaker_tier")
            else:
                text = ui_text("deploy.remote.save_failed", reason=error_text(e.error or e))
            self.scanned.emit(False, text, "")
            return
        except Exception as e:
            self.scanned.emit(False, ui_text("builder.ssh.error", reason=error_text(e)), "")
            return
        tool = ui_text(f"deploy.remote.tool.{'python' if scan.tool == 'python' else 'sh'}")
        lines = [ui_text("deploy.remote.done", address=self.ip, tool=tool, device_id=scan.device_id)]
        lines += [ui_text("deploy.scan.note", note=note) for note in scan.notes]
        if scan.trusted is not None:
            lines.append(ui_text("deploy.trusted", device_id=scan.trusted.device_id, label=scan.trusted.label))
        self.probe_id = scan.device_id  # the board's stored probe: the build the tab starts next is planned for it
        self.scanned.emit(True, "\n".join(lines), str(local_output))


class CommitLookupWorker(QThread):
    """Asks Hugging Face for the commit of a model's default branch (BuildService.model_commit: once, without the
    file list, never in offline mode) off the GUI thread, for the identical-build check of the Start button."""
    found = Signal(object)  # the commit, or None when it could not be told

    def __init__(self, service, model):
        super().__init__()
        self.service = service
        self.model = model

    def run(self):
        try:
            commit = self.service.model_commit(self.model)
        except Exception:  # noqa: BLE001 - no answer: the earlier build is shown as "not compared"
            commit = None
        self.found.emit(commit)


class MemoryEstimateWorker(QThread):
    """The memory estimate of the form's build before it starts (BuildService.memory_estimate: the model's
    config.json may be read from Hugging Face) off the GUI thread. `token` names the form state it was asked for."""
    done = Signal(int, object)  # the token, the MemoryEstimate or None
    resources = Signal(int, object)  # the token, the ResourceCheck or None

    def __init__(self, service, request, token):
        super().__init__()
        self.service, self.request, self.token = service, request, token

    def run(self):
        try:
            est = self.service.memory_estimate(self.request)
        except Exception:  # noqa: BLE001 - an estimate that cannot be made shows nothing, never a stop
            est = None
        self.done.emit(self.token, est)
        # this computer's disk and memory for the build (BuildService.resource_check; Core/build_resources.py)
        check = getattr(self.service, "resource_check", None)
        try:
            resources = check(self.request) if callable(check) else None
        except Exception:  # noqa: BLE001 - a check that cannot be made shows nothing, never a stop
            resources = None
        self.resources.emit(self.token, resources)


class CancelBuildWorker(QThread):
    """Cancels a build through the build service and waits until it has stopped (off the GUI thread)."""
    answered = Signal(str, str)  # outcome ("cancelled", "finished", "running" or "error"), message

    def __init__(self, service, request_id, wait_seconds=120):
        super().__init__()
        self.service = service
        self.request_id = request_id
        self.wait_seconds = wait_seconds

    def run(self):
        try:
            self.service.cancel(self.request_id)
            outcome = self.service.wait_stopped(self.request_id, self.wait_seconds)
            warnings = self.service.get_status(self.request_id).warnings
            self.answered.emit(outcome, " ".join(warnings))
        except Exception as e:  # BuildServiceError (it ended meanwhile) or the service is unavailable
            self.answered.emit("error", error_text(e))


class AIOptimizerWorker(QThread):
    recommended = Signal(bool, dict, str)
    
    def __init__(self, ditto_manager, model_info, target_info, use_rag, options=None, board=None, service=None,
                 use_gpu=False, use_imatrix=False):
        super().__init__()
        self.use_gpu, self.use_imatrix = bool(use_gpu), bool(use_imatrix)   # the form's, for this computer's check
        self.service = service   # the build service: the memory estimate per type on the board (Ditto as the pilot)
        self.ditto = ditto_manager
        self.model = model_info
        self.target = target_info
        self.use_rag = use_rag
        self.board = board
        # format -> quantization types the target offers (Ditto may only pick from these)
        self.options = options or dict(QUANT_SUGGESTIONS)
        
    def run(self):
        if not self.ditto:
            self.recommended.emit(False, {}, ui_text("builder.ai.not_ready"))
            return
        from orchestrator.Core.ditto_manager import DittoError
        try:
            memory_for = getattr(self.service, "memory_for", None)
            memory = memory_for(self.model, self.target, self.board) if callable(memory_for) and self.board else None
            family = getattr(self.service, "family_alternatives", None)
            alternatives = ((lambda quants: family(self.model, self.target, self.board, quants))
                            if callable(family) and self.board else None)
            # this computer's disk, memory and (for a GPU build) graphics memory per format (Core/build_resources.py)
            host_for = getattr(self.service, "host_for", None)
            host = host_for(self.model, self.target, self.board, use_gpu=self.use_gpu,
                            use_imatrix=self.use_imatrix) if callable(host_for) else None
            recommendation = self.ditto.recommend_build_settings(self.model, self.target, self.options,
                                                                 board=self.board, use_knowledge=self.use_rag,
                                                                 memory=memory, alternatives=alternatives, host=host)
            self.recommended.emit(True, recommendation.model_dump(), recommendation.explanation)
        except DittoError as e:
            self.recommended.emit(False, {}, in_language(said_of(e), None))
        except Exception as e:
            self.recommended.emit(False, {}, ui_text("builder.ai.error", reason=error_text(e)))

# --- WIDGETS ---

class SpriteAnimationWidget(QLabel):
    def __init__(self, image_path: Path, frame_count: int, interval: int = 150, parent=None):
        super().__init__(parent)
        self.frame_count = frame_count
        self.interval = interval
        self.current_frame = 0
        self.setFixedSize(120, 120)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        if image_path.exists():
            self.sprite_sheet = QPixmap(str(image_path))
        else:
            self.setText(ui_text("builder.no_image"))
            self.sprite_sheet = QPixmap(1,1) 
        self.total_width = self.sprite_sheet.width()
        self.frame_width = self.total_width // frame_count if frame_count > 0 else 1
        self.frame_height = self.sprite_sheet.height()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._update_frame)
        self._update_frame()

    def start(self):
        if not self.timer.isActive(): self.timer.start(self.interval)

    def stop(self):
        self.timer.stop()

    def _update_frame(self):
        if self.frame_width <= 1: return
        x = self.current_frame * self.frame_width
        frame = self.sprite_sheet.copy(QRect(x, 0, self.frame_width, self.frame_height))
        self.setPixmap(frame.scaled(self.size(), Qt.AspectRatioMode.KeepAspectRatio,
                                    Qt.TransformationMode.SmoothTransformation))
        self.current_frame = (self.current_frame + 1) % self.frame_count

class BuilderTab(QWidget):
    create_target_requested = Signal(str)  # no target fits the probe: the wizard with this probe file
    ask_ditto_requested = Signal(str)      # a question for the chat panel, sent only by the person
    probe_worker: QThread     # the running scan: LocalScanWorker, or SSHProbeWorker for a board over SSH
    fill_banner: QWidget      # set by builder_parts.bind_builder_form: the banner of what Ditto filled
    gui_form: Any             # set by builder_parts.bind_builder_form: the build form for Ditto's GUI tools
    _tier_token: object       # the running scan's key-tier questions (gui/key_tier_ask.py)
    _tier_relay: bool

    def __init__(self, framework_manager, parent=None):
        super().__init__(parent)
        self.framework = framework_manager
        self.history = input_history.for_config(getattr(framework_manager, "config", None))
        
        if hasattr(framework_manager, 'info') and hasattr(framework_manager.info, 'installation_path'):
             self.app_root = Path(framework_manager.info.installation_path)
        else:
             self.app_root = Path(".").resolve()

        self.assets_dir = self.app_root / "assets"
        self._recipe = None  # community recipe the settings were filled from (apply_recipe)
        # `build start --no-dataset`: offered while the setting default_calibration_dataset names a file. The entry is
        # recognised by its text, so the text stays the one the tab was built with, also when the language changes.
        self.NO_OWN_DATASET = ui_text("builder.dataset.none")
        self._init_ui()
        
    def _init_ui(self):
        main_layout = QHBoxLayout(self)
        
        # --- LEFT COLUMN: CONTROLS ---
        left_col = QVBoxLayout()
        
        # 1. SOURCE
        src_group = QGroupBox(ui_text("builder.source"))
        src_layout = QFormLayout()
        
        self.model_input = QComboBox()
        self.model_input.setObjectName("combo_builder_model")
        self.model_input.setEditable(True)
        self.model_input.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        self.model_input.setPlaceholderText(ui_text("builder.model.hint"))
        editable_field(self.model_input).setPlaceholderText(ui_text("builder.model.hint"))
        recent = self._recent("model")
        fill_recent(self.model_input, recent + MODEL_SUGGESTIONS, text=recent[0] if recent else "")
        
        browse_btn = QPushButton("📂")
        browse_btn.setFixedWidth(40)
        browse_btn.clicked.connect(self._browse_model)
        
        row_model = QHBoxLayout()
        row_model.addWidget(self.model_input)
        row_model.addWidget(browse_btn)
        
        src_layout.addRow(ui_text("builder.model"), row_model)
        src_group.setLayout(src_layout)
        left_col.addWidget(src_group)
        
        # 2. TARGET
        tgt_group = QGroupBox(ui_text("builder.target"))
        tgt_layout = QVBoxLayout()
        
        self.target_combo = QComboBox()
        self.target_combo.setObjectName("combo_builder_target")
        self._refresh_targets()
        
        h_layout = QHBoxLayout()
        h_layout.addWidget(QLabel(ui_text("builder.profile")))
        h_layout.addWidget(self.target_combo, 1)
        # Every target with its ID, boards, formats and support level, and the check of the selected one (the CLI's
        # `targets list` and `targets validate`)
        self.btn_targets = QPushButton(button_text(ui_text("bld.builder.targets")))
        self.btn_targets.setObjectName("btn_builder_targets")
        self.btn_targets.setToolTip(plain_tooltip(ui_text("bld.builder.targets.tip")))
        self.btn_targets.clicked.connect(self._open_targets)
        h_layout.addWidget(self.btn_targets)
        self.btn_check_target = QPushButton(button_text(ui_text("bld.builder.check")))
        self.btn_check_target.setObjectName("btn_builder_check_target")
        self.btn_check_target.setToolTip(plain_tooltip(ui_text("bld.builder.check.tip")))
        self.btn_check_target.clicked.connect(self._check_target)
        h_layout.addWidget(self.btn_check_target)
        
        # --- NEW SCAN MENU LOGIC ---
        self.scan_btn = QPushButton("🔍 " + ui_text("main.builder.scan"))
        self.scan_menu = QMenu(self)
        
        # Action 1: Import File (USB/HDD)
        act_import = QAction("📂 " + ui_text("main.builder.scan.import"), self)
        act_import.triggered.connect(self._import_probe_file)
        self.scan_menu.addAction(act_import)
        
        # Action 2: Remote SSH
        act_ssh = QAction("📡 " + ui_text("main.builder.scan.remote"), self)
        act_ssh.triggered.connect(self._open_ssh_dialog)
        self.scan_menu.addAction(act_ssh)
        
        self.scan_menu.addSeparator()
        
        # Action 3: Local Host
        act_local = QAction("💻 " + ui_text("main.builder.scan.local"), self)
        act_local.triggered.connect(self._run_local_probe)
        self.scan_menu.addAction(act_local)
        self._add_scan_entries(act_import, act_ssh, act_local)  # GUI parity: scan --script, --output, port, label
        
        self.scan_btn.setMenu(self.scan_menu)
        h_layout.addWidget(self.scan_btn)
        # The board scan's Cancel (as every board step has one): shown while a remote scan runs
        self.scan_cancel_btn = QPushButton(button_text(ui_text("deploy.remote.cancel")))
        self.scan_cancel_btn.setObjectName("btn_deploy_scan_cancel")
        self.scan_cancel_btn.setToolTip(plain_tooltip(ui_text("deploy.remote.cancel.tip")))
        self.scan_cancel_btn.clicked.connect(self._cancel_remote_scan)
        self.scan_cancel_btn.setVisible(False)
        h_layout.addWidget(self.scan_cancel_btn)
        
        tgt_layout.addLayout(h_layout)
        # A target without capabilities: every format is offered and nothing is checked; said, never silent
        self.lbl_no_caps = plain_label(ui_text("bld.builder.no_caps"), self)
        self.lbl_no_caps.setObjectName("lbl_builder_no_caps")
        self.lbl_no_caps.setVisible(False)
        tgt_layout.addWidget(self.lbl_no_caps)
        # The probe's board as a recommendation (source, how sure), or the offer when no target fits it
        self.board_advice = BoardAdvice(self)
        self.board_advice.create_target.connect(
            lambda: self.create_target_requested.emit(str(getattr(self, "_last_probe_path", "") or "")))
        self.board_advice.ask_ditto.connect(self._ask_ditto_in_chat)
        tgt_layout.addWidget(self.board_advice)
        tgt_group.setLayout(tgt_layout)
        left_col.addWidget(tgt_group)
        
        # 3. AI OPTIMIZER
        ai_group = QGroupBox(ui_text("builder.ai"))
        ai_layout = QVBoxLayout()
        # Ditto's switch for the Builder (gui/ditto_switch.py): follows the main switch, can turn Ditto off here alone;
        # hidden while Ditto is not set up (then Ask Ditto for Config says how to set it up)
        self.chk_ai = SwitchBox(self.framework, "builder")
        self.chk_rag = QCheckBox(ui_text("builder.ai.knowledge"))
        self.btn_optimize = QPushButton(ui_text("builder.ai.ask"))
        self.btn_optimize.clicked.connect(self._run_ai_optimizer)
        self.chk_ai.applied.connect(self._apply_ditto_switch)
        ai_layout.addWidget(self.chk_ai)
        ai_layout.addWidget(self.chk_rag)
        ai_layout.addWidget(self.btn_optimize)
        # Ditto as the pilot: smaller models of the family that fit, when the model fits the board at no type
        self.pilot_alternatives = PilotAlternatives(self)
        ai_layout.addWidget(self.pilot_alternatives)
        ai_group.setLayout(ai_layout)
        left_col.addWidget(ai_group)
        self._apply_ditto_switch()
        
        # 4. BUILD CONFIG
        build_group = QGroupBox(ui_text("builder.config"))
        build_layout = QFormLayout()
        self.format_combo = QComboBox()
        self.format_combo.setObjectName("combo_builder_format")
        for label, value in BUILD_FORMATS:
            self.format_combo.addItem(label, value)
        # The version line of the format's toolkit, a row of its own only for a format with more than one (RKLLM)
        self.toolkit_combo = QComboBox()
        self.toolkit_combo.setObjectName("combo_builder_toolkit")
        self.toolkit_combo.setToolTip(plain_tooltip(ui_text("builder.toolkit.tip")))
        self.toolkit_combo.setAccessibleName(ui_text("gui.field.toolkit"))
        self.toolkit_combo.currentIndexChanged.connect(self._update_quant_options)
        self.quant_combo = QComboBox()
        self.quant_combo.setObjectName("combo_builder_quantization")
        self.quant_combo.setEditable(True)
        # Only a type the user picked or typed survives a board/format change; defaults never count as a choice.
        self._quant_user_set = False
        self.quant_combo.activated.connect(self._mark_quant_user_set)
        editable_field(self.quant_combo).textEdited.connect(self._mark_quant_user_set)
        # Empty: the board's default type, or for a target without capabilities its scripts' own default.
        editable_field(self.quant_combo).setPlaceholderText(ui_text("builder.word.default"))
        # Filled from the selected target's capabilities (_apply_target_capabilities).
        self.board_combo = QComboBox()
        self.board_combo.setObjectName("combo_builder_board")
        self.format_combo.currentIndexChanged.connect(self._update_boards)
        self.board_combo.currentIndexChanged.connect(self._update_quant_options)
        self._update_quant_options()
        self.format_combo.currentIndexChanged.connect(self._update_calibration_options)
        # the importance matrix's default follows the type (Core/build_defaults.py) until the person ticks the box
        self.quant_combo.currentTextChanged.connect(self._update_calibration_options)
        self.opt_combo = QComboBox()
        self.opt_combo.setObjectName("combo_builder_optimization")
        self.opt_combo.addItems(["BALANCED", "SPEED", "SIZE", "AGGRESSIVE", "FAST"])  # every --optimization level
        # The board profile's level until the person picks one (board_profiles.optimization_for)
        self._opt_user_set = False
        self.opt_combo.activated.connect(self._mark_opt_user_set)
        # The board's optimization profile and benchmark rows, each marked measured or unmeasured
        self.lbl_board_profile = plain_label("", self)
        self.lbl_board_profile.setObjectName("lbl_builder_board_profile")
        self.lbl_board_profile.setWordWrap(True)
        self.lbl_board_profile.setVisible(False)
        # The memory estimate of the model at the chosen type against the board's memory, before the build
        # (Core/memory_estimate.py): a warning, never a refusal; updated when model, board or type change
        self.lbl_memory_estimate = plain_label("", self)
        self.lbl_memory_estimate.setObjectName("lbl_builder_memory_estimate")
        self.lbl_memory_estimate.setWordWrap(True)
        self.lbl_memory_estimate.setVisible(False)
        self._memory_token = 0
        self._memory_shown = None      # (form key, MemoryEstimate) of the line shown
        self._memory_workers = []
        self._memory_timer = QTimer(self)
        self._memory_timer.setSingleShot(True)
        self._memory_timer.setInterval(600)
        self._memory_timer.timeout.connect(self._update_memory_estimate)
        # This computer's disk and memory against what the build needs (Core/build_resources.py): a warning; Start
        # asks before a build that does not fit (No by default)
        self.lbl_resources = plain_label("", self)
        self.lbl_resources.setObjectName("lbl_builder_resources")
        self.lbl_resources.setWordWrap(True)
        self.lbl_resources.setVisible(False)
        self._resources_shown = None
        self._update_quant_options()
        # The queue orders by it; a failed critical build stops the pipeline (`build start --priority`)
        self.priority_combo = QComboBox()
        self.priority_combo.setObjectName("combo_builder_priority")
        for name in PRIORITIES:
            self.priority_combo.addItem(ui_text(f"bld.builder.priority.{name.lower()}"), name)
        self.priority_combo.setToolTip(plain_tooltip(ui_text("bld.builder.priority.tip")))
        self.chk_gpu = QCheckBox(ui_text("builder.gpu"))
        self.chk_gpu.setObjectName("chk_builder_gpu")
        if platform.system() == "Linux": self.chk_gpu.setChecked(True)
        
        # Calibration: the dataset is used by every format (GGUF imatrix, RKLLM calibration, RKNN INT8);
        # the importance matrix itself exists only for GGUF.
        self.chk_imatrix = QCheckBox(ui_text("builder.imatrix"))
        self.chk_imatrix.setObjectName("chk_builder_imatrix")
        self.chk_imatrix.setToolTip(ui_text("builder.imatrix.tip"))
        # The default follows format and quantization until the person (or a form fill) changes the box.
        self._imatrix_user_set = False
        self._imatrix_by_default = False
        self.chk_imatrix.toggled.connect(self._mark_imatrix_user_set)
        # Recent datasets are offered, never preselected: a dataset changes the quantization. Empty: the default
        # (setting default_calibration_dataset, else the shipped text), named in the placeholder.
        self.dataset_combo = QComboBox()
        self.dataset_combo.setObjectName("combo_builder_dataset")
        self.dataset_combo.setEditable(True)
        self.dataset_combo.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        editable_field(self.dataset_combo).setPlaceholderText(self._dataset_placeholder())
        self.dataset_combo.setAccessibleName(ui_text("builder.dataset"))
        fill_recent(self.dataset_combo, self._recent("dataset"), text="")
        self.btn_dataset = QPushButton("...")
        self.btn_dataset.setFixedWidth(40)
        self.btn_dataset.setAccessibleName(ui_text("builder.dataset.browse"))
        self.btn_dataset.clicked.connect(self._browse_dataset)
        
        row_dataset = QHBoxLayout()
        row_dataset.addWidget(self.chk_imatrix)
        row_dataset.addWidget(self.dataset_combo, 1)
        row_dataset.addWidget(self.btn_dataset)
        # The large models (DESIGN, the row "Large models"): a given importance matrix (a file or hf:owner/name/path)
        # instead of computing one, and per-tensor types for llama-quantize
        self.txt_imatrix_file = QLineEdit()
        self.txt_imatrix_file.setObjectName("txt_builder_imatrix_file")
        self.txt_imatrix_file.setPlaceholderText(ui_text("bld.large.imatrix.placeholder"))
        self.txt_imatrix_file.setToolTip(plain_tooltip(ui_text("bld.large.imatrix.tip")))
        self.txt_imatrix_file.setAccessibleName(ui_text("bld.large.imatrix"))
        self.btn_imatrix_file = QPushButton("...")
        self.btn_imatrix_file.setObjectName("btn_builder_imatrix_file")
        self.btn_imatrix_file.setFixedWidth(40)
        self.btn_imatrix_file.setAccessibleName(ui_text("bld.large.imatrix.browse"))
        self.btn_imatrix_file.clicked.connect(self._browse_imatrix_file)
        row_imatrix = QHBoxLayout()
        row_imatrix.addWidget(self.txt_imatrix_file, 1)
        row_imatrix.addWidget(self.btn_imatrix_file)
        self.txt_tensor_types = QLineEdit()
        self.txt_tensor_types.setObjectName("txt_builder_tensor_types")
        self.txt_tensor_types.setPlaceholderText(ui_text("bld.large.tensor.placeholder"))
        self.txt_tensor_types.setToolTip(plain_tooltip(ui_text("bld.large.tensor.tip")))
        self.txt_tensor_types.setAccessibleName(ui_text("bld.large.tensor"))
        self.txt_tensor_types.editingFinished.connect(self._schedule_memory_estimate)

        # Technical terms explained on mouse-over (F1 on the field), with a link to the page that explains them
        self.lbl_format = term_label(ui_text("builder.format"), "model_format", buddy=self.format_combo)
        self.lbl_format.setObjectName("lbl_builder_format")
        self.lbl_quant = term_label(ui_text("builder.quant"), "quantization", buddy=self.quant_combo)
        self.lbl_quant.setObjectName("lbl_builder_quantization")
        build_layout.addRow(self.lbl_format, self.format_combo)
        build_layout.addRow(ui_text("builder.board"), self.board_combo)
        build_layout.addRow("", self.lbl_board_profile)
        self._build_form = build_layout
        build_layout.addRow(ui_text("builder.toolkit"), self.toolkit_combo)
        build_layout.addRow(self.lbl_quant, self.quant_combo)
        build_layout.addRow("", self.lbl_memory_estimate)
        build_layout.addRow(ui_text("builder.optimization"), self.opt_combo)
        build_layout.addRow(ui_text("bld.builder.priority"), self.priority_combo)
        build_layout.addRow(ui_text("builder.calibration"), row_dataset)
        build_layout.addRow(ui_text("bld.large.imatrix") + ":", row_imatrix)
        build_layout.addRow(ui_text("bld.large.tensor") + ":", self.txt_tensor_types)
        build_layout.addRow("", self.lbl_resources)
        self._update_calibration_options()
        # Formats, boards and quantizations follow the selected target's declared capabilities.
        self.target_combo.currentIndexChanged.connect(self._apply_target_capabilities)
        self._apply_target_capabilities()
        self._show_toolkit_row()
        build_layout.addRow("", self.chk_gpu)
        for signal in (self.quant_combo.currentTextChanged, self.toolkit_combo.currentIndexChanged,
                       self.board_combo.currentIndexChanged, self.format_combo.currentIndexChanged,
                       self.target_combo.currentIndexChanged,
                       self.model_input.currentTextChanged):
            signal.connect(self._schedule_memory_estimate)
        
        build_group.setLayout(build_layout)
        left_col.addWidget(build_group)
        self._select_recent_target()
        
        # The pre-flight check of the build as the form describes it, without starting anything (the CLI's
        # `build preflight`); Start Build runs the same check and asks before a build it stops
        self.btn_preflight = QPushButton(button_text(ui_text("bld.preflight.button")))
        self.btn_preflight.setObjectName("btn_builder_preflight")
        self.btn_preflight.setToolTip(plain_tooltip(ui_text("bld.preflight.tip")))
        self.btn_preflight.clicked.connect(self._run_preflight)
        left_col.addWidget(self.btn_preflight)

        # START BUTTON
        self.btn_start = QPushButton(ui_text("bld.builder.start"))
        self.btn_start.setObjectName("btn_builder_start")
        self.btn_start.setMinimumHeight(50)
        self.btn_start.setStyleSheet("background-color: #2196F3; color: white; font-weight: bold; font-size: 14px;")
        self.btn_start.clicked.connect(self._submit_build)
        left_col.addWidget(self.btn_start)
        # Cancels the build this tab started (through the build service); enabled only while it runs.
        self.btn_cancel = QPushButton(ui_text("builder.cancel"))
        self.btn_cancel.setObjectName("btn_builder_cancel")
        self.btn_cancel.setEnabled(False)
        self.btn_cancel.setToolTip(ui_text("builder.cancel.tip"))
        self.btn_cancel.clicked.connect(self._cancel_build)
        left_col.addWidget(self.btn_cancel)
        self._active_request = None
        self._save_workers = []  # running saves of finished builds (kept until they end)
        self._build_timer = QTimer(self)
        self._build_timer.setInterval(1500)
        self._build_timer.timeout.connect(self._poll_build)
        left_col.addStretch()
        bind_builder_form(self)  # the build form for Ditto's GUI tools, with the banner of what Ditto filled
        left_col.insertWidget(0, self.fill_banner)
        main_layout.addLayout(left_col, 2)
        
        # RIGHT COLUMN
        right_col = QVBoxLayout()
        self.avatar_stack = QStackedWidget()
        self.avatar_stack.setFixedSize(120, 120)
        self._init_avatars()
        av_container = QWidget()
        av_layout = QHBoxLayout(av_container)
        av_layout.addStretch()
        av_layout.addWidget(self.avatar_stack)
        av_layout.addStretch()
        right_col.addWidget(av_container)
        right_col.addWidget(QLabel(ui_text("builder.log")))
        # Plain text: build output, Ditto's answers and names from community packs never render as HTML.
        self.log_area = QPlainTextEdit()
        self.log_area.setReadOnly(True)
        self.log_area.setStyleSheet("font-family: Consolas; background: #222; color: #0f0;")
        self.log_area.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.log_area.customContextMenuRequested.connect(self._log_context_menu)
        right_col.addWidget(self.log_area, 1)
        # The running build: stage and percent, and its live log with search and a level filter
        right_col.addWidget(plain_label(ui_text("gui.log.title"), self))
        self.progress_panel = BuildProgressPanel(self)
        self.progress_panel.setObjectName("panel_builder_progress")
        right_col.addWidget(self.progress_panel, 2)
        main_layout.addLayout(right_col, 3)

    def _init_avatars(self):
        states = {
            "default": ("Ditto.png", False, 1),
            "think": ("ditto_think.png", True, 4),
            "read": ("ditto_read.png", True, 6),
            "success": ("ditto_success.png", False, 1),
            "fail": ("ditto_fail.png", False, 1)
        }
        self.avatars = {}
        for state, (fname, is_anim, frames) in states.items():
            path = self.assets_dir / fname
            if is_anim:
                wid = SpriteAnimationWidget(path, frames)
            else:
                wid = QLabel()
                if path.exists():
                    wid.setPixmap(QPixmap(str(path)).scaled(100, 100, Qt.AspectRatioMode.KeepAspectRatio,
                                                            Qt.TransformationMode.SmoothTransformation))
                else:
                    wid.setText(state)
                    wid.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.avatar_stack.addWidget(wid)
            self.avatars[state] = wid
        self.avatar_stack.setCurrentWidget(self.avatars["default"])

    def _set_state(self, state):
        if state in self.avatars:
            curr = self.avatar_stack.currentWidget()
            if isinstance(curr, SpriteAnimationWidget): curr.stop()
            new_wid = self.avatars[state]
            self.avatar_stack.setCurrentWidget(new_wid)
            if isinstance(new_wid, SpriteAnimationWidget): new_wid.start()

    def _log(self, msg):
        self.log_area.appendPlainText(f"> {in_language(msg, None)}")

    # --- NEW SCAN LOGIC ---

    def _add_scan_entries(self, act_import, act_ssh, act_local):
        """GUI parity (W1'): names the scan menu's entries for the CLI paths they do (`llmcf scan --import`,
        `scan --device`, `scan`) and adds the fallback script (`scan --script`) and Save the Profile As...
        (`scan --output FILE`, `--json`). The host key of a board is read off the GUI thread (gui/host_key.py)."""
        from orchestrator.gui.host_key import HostKeyCheck
        self.scan_btn.setObjectName("btn_deploy_scan")
        for action, name in ((act_import, "act_deploy_scan_import"), (act_ssh, "act_deploy_scan_remote"),
                             (act_local, "act_deploy_scan_local")):
            action.setObjectName(name)
        self.act_scan_import, self.act_scan_remote, self.act_scan_local = act_import, act_ssh, act_local
        self.act_scan_script = QAction(ui_text("deploy.scan.script"), self)
        self.act_scan_script.setObjectName("act_deploy_scan_script")
        self.act_scan_script.triggered.connect(lambda _=False: self._run_local_scan(use_script=True))
        self.scan_menu.addAction(self.act_scan_script)
        self.act_scan_save = QAction(ui_text("deploy.scan.save"), self)
        self.act_scan_save.setObjectName("act_deploy_scan_save")
        self.act_scan_save.triggered.connect(lambda _=False: self._scan_local_save_as())
        self.scan_menu.addAction(self.act_scan_save)
        # `scan --script --output FILE`: the script writes the chosen file itself (a .json file gets the JSON view)
        self.act_scan_script_save = QAction(ui_text("deploy.scan.script_save"), self)
        self.act_scan_script_save.setObjectName("act_deploy_scan_script_save")
        self.act_scan_script_save.triggered.connect(lambda _=False: self._scan_local_save_as(use_script=True))
        self.scan_menu.addAction(self.act_scan_script_save)
        # `scan --kit FOLDER [--no-pair]`: the probe kit the person carries to a board (pairing on by default)
        self.act_scan_kit = QAction(ui_text("deploy.kit.action"), self)
        self.act_scan_kit.setObjectName("act_deploy_scan_kit")
        self.act_scan_kit.triggered.connect(lambda _=False: self._make_probe_kit())
        self.scan_menu.addAction(self.act_scan_kit)
        self.host_keys = HostKeyCheck(self, self.framework)

    def _make_probe_kit(self, folder=None, pair=None):
        """`llmcf scan --kit FOLDER [--no-pair]` by mouse (scan_steps.export_probe_kit, the same core step): a folder
        dialog, then the question with "Pair the board during the probe" ticked (the person may untick it)."""
        from PySide6.QtWidgets import QCheckBox, QMessageBox
        from orchestrator.gui.host_key import state_dir
        from orchestrator.gui.plain import plain_box
        from orchestrator.runtime.device import board_ops
        from orchestrator.runtime.device.person_steps import device_audit
        from orchestrator.runtime.scan_steps import export_probe_kit
        if folder is None:
            folder = QFileDialog.getExistingDirectory(self, ui_text("deploy.kit.folder"))
            if not folder:
                return
        if pair is None:
            box = QMessageBox(QMessageBox.Icon.Question, ui_text("deploy.kit.title"), ui_text("deploy.kit.question"),
                              QMessageBox.StandardButton.Ok | QMessageBox.StandardButton.Cancel, self)
            check = QCheckBox(ui_text("deploy.kit.pair"), box)
            check.setObjectName("chk_deploy_kit_pair")
            check.setChecked(True)
            box.setCheckBox(check)
            if box.exec() != QMessageBox.StandardButton.Ok:
                return
            pair = check.isChecked()
        home = state_dir(self.framework)
        try:
            kit = export_probe_kit(home, Path(folder), pair=pair, via="gui", actor="gui",
                                   signer=lambda: board_ops.framework_signer(self.framework),
                                   audit=lambda: device_audit(self.framework, home))
        except Exception as e:  # noqa: BLE001 - the folder could not be written: the person reads why
            text = getattr(e, "text", None)
            reason = text() if callable(text) else error_text(e)   # a refusal in the person's words
            plain_box(self, "warning", ui_text("deploy.kit.title"), ui_text("deploy.kit.failed", reason=reason))
            return None
        said = (ui_text("deploy.kit.paired", expires=kit.offer.expires_at) if kit.pairing
                else kit.problem or ui_text("deploy.kit.unpaired"))
        text = ui_text("deploy.kit.done", count=len(kit.files), pairing=said)
        self._log(text)
        plain_box(self, "information", ui_text("deploy.kit.title"), text)
        return kit

    def _import_probe_file(self):
        """Option 1: Import existing file (USB/Network), with the person's name for the board (`llmcf scan --import
        FILE --label`, the same core step scan_steps.import_probe)."""
        from PySide6.QtWidgets import QInputDialog
        from orchestrator.gui.plain import plain_box
        from orchestrator.runtime.scan_steps import import_probe, label_problem
        path, _ = QFileDialog.getOpenFileName(self, ui_text("builder.import.title"), "",
                                              ui_text("builder.import.filter"))
        if not path:
            return
        text, ok = QInputDialog.getText(self, ui_text("deploy.import.label_title"), ui_text("deploy.import.label_text"))
        if not ok:
            self._log(ui_text("deploy.import.cancelled"))
            return
        label = " ".join(str(text or "").split()) or None
        if label_problem(label):
            plain_box(self, "warning", ui_text("deploy.import.label_title"), ui_text("deploy.label.bad"))
            return
        self._log(ui_text("builder.import.reading", path=path))
        # A copy in the probe store (validated, no host name): AI clients and Ditto name it by its id (design T5).
        try:
            from orchestrator.runtime.probe_service import HardwareProbes
            tm = self.framework.get_component("target_manager") if hasattr(self.framework, "get_component") else None
            from orchestrator.gui.host_key import state_dir
            from orchestrator.runtime.device.person_steps import device_audit
            probes = HardwareProbes.for_framework(self.framework)
            # a probe kit's pairing in the file is completed through the person's channel (scan_steps.import_probe)
            imported = import_probe(probes, Path(path), label, tm, via="gui", actor="gui",
                                    audit=lambda: device_audit(self.framework, state_dir(self.framework)))
            self._probe_id = imported.probe_id  # the build the tab starts next is planned for this board
            self._log(ui_text("deploy.import.done", probe_id=imported.probe_id, label=imported.info.label))
            if imported.pairing.state != "none":   # paired, paired before, or refused: in the person's language
                self._log(ui_text("deploy.import.pairing", message=imported.pairing.text()))
            if imported.profile.needs_reprobe:
                self._log(ui_text("deploy.import.reprobe"))
        except Exception as e:  # not a probe file the framework can read: the match below still runs
            self._probe_id = None
            text = getattr(e, "text", None)   # PairedButNotStored: the board IS paired, only its data is missing
            self._log(text() if callable(text) else ui_text("deploy.import.failed", reason=error_text(e)))
            next_step = getattr(e, "next", "")
            if next_step:   # the next step, as `llmcf scan --import` prints it
                self._log(str(next_step))
        self._load_probe_config(Path(path))

    def _open_ssh_dialog(self):
        """Option 2: Remote SSH Scan (`llmcf scan --device HOST --user U --port --label`): the host key is read off
        the GUI thread and trusted only after the person's "Yes"; the probe runs in SSHProbeWorker."""
        from orchestrator.gui.plain import plain_box
        from orchestrator.remote.address import valid_host, valid_user
        from orchestrator.runtime.scan_steps import label_problem
        dlg = SSHConnectDialog(self, recent=self._recent("device"))
        if not dlg.exec():
            return
        ip, user, password = dlg.get_data()
        port, label = dlg.get_options()
        if not ip or not user:
            return
        problem = ("deploy.bad_address" if not valid_host(ip) else
                   "deploy.bad_user" if not valid_user(user, allow_root=True) else
                   "deploy.label.bad" if label_problem(label) else "")
        if problem:   # the checks of `llmcf scan --device`, before the board is contacted
            plain_box(self, "warning", ui_text("deploy.remote.title"), ui_text(problem))
            return
        self.scan_btn.setEnabled(False)
        self._log(ui_text("deploy.reading_key", address=ip, port=port))

        def trusted(ok: bool) -> None:
            if not ok:
                self.scan_btn.setEnabled(True)
                return
            if self.history:
                self.history.add("device", ip)  # a trusted, reachable device
            self._set_state("read")
            self._log(ui_text("deploy.remote.running", user=user, address=ip, port=port))
            config = self.framework.config
            state_dir = getattr(config, "user_state_dir", Path.home() / ".llm-framework")
            result_dir = probe_result_dir(self.framework)
            framework = self.framework

            def audit():
                """The one sink of the person's device rows (round 25 Q3), as `scan --device` writes them: the
                registry's log, else the per-user audit.db; opened only when the board's record is written."""
                from orchestrator.runtime.device.person_steps import device_audit
                return device_audit(framework, Path(state_dir))
            from orchestrator.runtime.device import board_ops
            # the framework's board signer (its secret_storage), looked up only when the password pairs the board
            worker = SSHProbeWorker(ip, user, password or None, state_dir, result_dir, port=port,
                                    label=label, audit_factory=audit,
                                    signer=lambda: board_ops.framework_signer(framework), key=self.host_keys.key)
            from orchestrator.Core.config_manager import framework_mode
            from orchestrator.gui.key_tier_ask import GuiTierChooser
            from orchestrator.gui.worker_relay import worker_relay
            # a board that cannot take the root-owned key line: the person's questions, asked in the GUI thread
            self._tier_token = object()
            if not getattr(self, "_tier_relay", False):
                worker_relay().done.connect(self._on_tier_question, Qt.ConnectionType.QueuedConnection)
                self._tier_relay = True
            worker.chooser = GuiTierChooser(self._tier_token, tell=lambda text: worker.line.emit(text))
            worker.mode = framework_mode(getattr(framework, "config", None))
            worker.line.connect(self._log)   # the wait for the board (N5) and its answer
            worker.scanned.connect(self._on_probe_finished)
            self.probe_worker = worker
            self.scan_cancel_btn.setEnabled(True)
            self.scan_cancel_btn.setVisible(True)
            worker.start()

        self.host_keys.start(ip, port, trusted, step="probe")

    def _on_tier_question(self, token: object, result: Any) -> None:
        """A key-tier question of the running scan (gui/key_tier_ask.py), asked here with "No" as the default."""
        from orchestrator.gui.key_tier_ask import answer
        from orchestrator.gui.worker_relay import WorkerQuestion
        if token is getattr(self, "_tier_token", None) and isinstance(result, WorkerQuestion):
            answer(self, result)

    def _run_local_probe(self):
        """Option 3: Local Scan: the Python probe, as `llmcf scan` runs it by default."""
        self._run_local_scan()

    def _run_local_scan(self, use_script=False, output=None, as_json=False):
        """The scan of this computer (`llmcf scan`, `--script`, `--output FILE`, `--json`) in LocalScanWorker; the
        profile file goes to `output` (default: the GUI's copy in probe_result_dir, which the tab also loads)."""
        self._set_state("read")
        how = ui_text("deploy.scan.how.script" if use_script else "deploy.scan.how.python")
        self._log(ui_text("deploy.scan.running", how=how))
        self.scan_btn.setEnabled(False)
        gui_copy = probe_result_dir(self.framework) / LOCAL_PROBE_FILE
        self.probe_worker = LocalScanWorker(self.framework, Path(output) if output else gui_copy,
                                            use_script=use_script, as_json=as_json, gui_copy=gui_copy)
        self.probe_worker.scanned.connect(self._on_probe_finished)
        self.probe_worker.start()

    def _scan_local_save_as(self, use_script=False):
        """Scan Local Host (with the Fallback Script) and Save the Profile As...: the save dialog for the profile file
        (`llmcf scan [--script] --output FILE`; a .json file gets the JSON view, `--json`), then the Python probe or,
        with `use_script`, the fallback script."""
        start = str(Path.home() / "target_hardware_config.txt")
        path, chosen = choose_save_file(self, ui_text("deploy.scan.save_title"), start,
                                        ui_text("deploy.scan.save_filter"))
        if not path:
            return
        target = Path(path)
        if not target.suffix:
            target = target.with_suffix(".json" if "json" in str(chosen).lower() else ".txt")
        self._run_local_scan(use_script=use_script, output=target, as_json=target.suffix.lower() == ".json")

    def _cancel_remote_scan(self):
        """Cancel of the running board scan: closes its board session, so the probe and a wait for the board end."""
        worker = getattr(self, "probe_worker", None)
        if isinstance(worker, SSHProbeWorker) and worker.isRunning():
            worker.cancel.cancel()
            self.scan_cancel_btn.setEnabled(False)
            self._log(ui_text("deploy.remote.cancelling", address=worker.ip))

    def _on_probe_finished(self, success, msg, output_path):
        self.scan_btn.setEnabled(True)
        self.scan_cancel_btn.setVisible(False)
        if success:
            self._log(ui_text("builder.scan.done", text=msg))
            self._probe_id = getattr(getattr(self, "probe_worker", None), "probe_id", None)
            if output_path:
                self._load_probe_config(Path(output_path))
        else:
            self._set_state("fail")
            self._log(ui_text("builder.scan.failed", reason=msg))

    def _load_probe_config(self, config_path: Path):
        """Loads and processes the hardware config file."""
        if not config_path.exists():
            self._set_state("fail")
            self._log(ui_text("builder.scan.no_file", path=config_path))
            return
            
        tm = self.framework.get_component("target_manager")
        if tm:
            data = tm.import_hardware_profile(config_path)
            match = tm.find_matching_target(data)
            self._last_probe_path = config_path
            profile = read_probe(config_path)
            self._probe_profile = profile  # the formats follow it (NPU formats only with its NPU)
            if not match:  # a schema-2 probe: its SoC, vendor and architecture against the targets
                try:
                    from orchestrator.runtime.probe_service import match_target
                    found = match_target(profile, tm)
                    match = found.target if found else None
                except Exception:
                    match = None
            
            cpu_model = data.get('CPU_MODEL', 'Unknown')
            self._log(ui_text("builder.scan.found", name=cpu_model))
            from orchestrator.runtime.probe_service import access_line as probe_access_line
            access_line = probe_access_line(profile)   # SSH server, sudo, ssh-keygen, init, packages (probe 3.3.0)
            if access_line:
                self._log(access_line)

            if match:
                idx = self.target_combo.findData(match)
                if idx >= 0 and person_target(self) not in (None, match):  # N9'': after_probe offers it
                    self._log(ui_text("gui.target.kept", target=match, chosen=person_target(self)))
                elif idx >= 0:
                    self.target_combo.setCurrentIndex(idx)
                    self._set_state("success")
                    self._log(ui_text("builder.scan.selected", name=match))
                else:
                    self._log(ui_text("builder.scan.not_listed", id=match))
                after_probe(self, profile, match if idx >= 0 else None)
            else:
                self._set_state("default")
                self._log(ui_text("builder.scan.no_match"))
                after_probe(self, profile, None)
            # The probe drives the formats and the build of the target it fits only (a scan of this PC fits no
            # Rockchip board: the build service would refuse it for one, and its NPU is not the board's)
            self._probe_target = match or None
            if hasattr(self, "format_combo"):
                self._apply_target_capabilities()

    # --- STANDARD LOGIC ---

    def _capabilities(self):
        tm = self.framework.get_component("target_manager") if self.framework and hasattr(self.framework, "get_component") else None
        target = self.target_combo.currentData() if hasattr(self, "target_combo") else None
        return tm.get_capabilities(target) if tm and target and hasattr(tm, "get_capabilities") else None

    def _declares_capabilities(self, target) -> bool:
        """Whether the target's target.yml has a capabilities block (valid or not), from the loaded targets."""
        from orchestrator.gui.targets_window import declares_capabilities
        return bool(self.framework) and declares_capabilities(self.framework, target)

    def _board_probe(self, target):
        """The profile of the probe the tab scanned or imported last, when it fits `target` (the target it matched);
        None otherwise: then the target's formats are not narrowed by it."""
        if target is None or target != getattr(self, "_probe_target", None):
            return None
        return getattr(self, "_probe_profile", None)

    def _board_probe_id(self, target):
        """The id of that probe for a build of `target` (BuildRequestIn.probe), None when it does not fit `target`:
        the build service then takes the newest stored probe of the board, if any."""
        if self._board_probe(target) is None:
            return None
        return getattr(self, "_probe_id", None)

    def _apply_target_capabilities(self):
        """Offers exactly the formats the selected target declares. A target that declares none gets what the CLI
        allows (every format), and the note that its boards, formats and quantizations are not checked."""
        caps = self._capabilities()
        current = self.format_combo.currentData()
        self.format_combo.blockSignals(True)
        self.format_combo.clear()
        # build_formats.offered_formats: exactly the declared formats, else every format (UNCHECKED_FORMATS), the
        # list the CLI's `build start --format` takes for this target too. With the board's probe and this build
        # computer they follow probe_formats (DESIGN round 23 item 15): an NPU format only with that NPU, RKLLM
        # only on an x86_64 computer; the build service refuses the others with the reason.
        offered = offered_formats(caps)
        if caps is not None:
            offered = probe_formats(caps, profile=self._board_probe(self.target_combo.currentData()),
                                    host_arch=build_host_arch()) or offered
        for label, value in offered:
            self.format_combo.addItem(label, value)
        if hasattr(self, "lbl_no_caps"):
            target = self.target_combo.currentData()
            if caps is None and target is not None:
                # A block that fails the schema counts as none for the build, but it is not "none declared"
                self.lbl_no_caps.setText(ui_text("bld.builder.invalid_caps" if self._declares_capabilities(target)
                                                 else "bld.builder.no_caps"))
            self.lbl_no_caps.setVisible(caps is None and target is not None)
        idx = self.format_combo.findData(current)
        self.format_combo.setCurrentIndex(idx if idx >= 0 else 0)
        self.format_combo.blockSignals(False)
        self._update_boards()
        self._update_calibration_options()

    def _update_boards(self):
        caps = self._capabilities()
        target = self.target_combo.currentData()
        current = self.board_combo.currentData() or self.board_combo.currentText().strip()
        # Free text survives only for the target it was typed for: another target's board id is never
        # carried into a target without capabilities.
        keep_typed = self.board_combo.isEditable() and getattr(self, "_boards_target", None) == target
        self._boards_target = target
        self.board_combo.blockSignals(True)
        self.board_combo.clear()
        if caps:
            self.board_combo.setEditable(False)
            self._add_board_entries(caps, self.format_combo.currentData())
            idx = self.board_combo.findData(current)
            self.board_combo.setCurrentIndex(idx if idx >= 0 else 0)
        else:
            # A target without capabilities (e.g. from the module wizard): no board, or one the user types.
            self.board_combo.setEditable(True)
            self.board_combo.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
            self.board_combo.addItem("(none)", None)
            for board in self._recent("board"):
                self.board_combo.addItem(board, board)
            self.board_combo.setCurrentIndex(0)
            if keep_typed and current and current != "(none)":
                idx = self.board_combo.findText(current)
                if idx > 0:
                    self.board_combo.setCurrentIndex(idx)
                else:
                    self.board_combo.setEditText(current)
        self.board_combo.blockSignals(False)
        self._update_quant_options()

    # The chip of an entry of `capabilities.variants` (its value is the board it points to)
    CHIP_ROLE = Qt.ItemDataRole.UserRole + 1

    def _add_board_entries(self, caps, fmt) -> None:
        """The target's boards for the format, each with its profile's guidance on model sizes as the tooltip, and
        after each board the chips it serves (`capabilities.variants`): the entry's value is that board, its tooltip
        the reason and the source."""
        from orchestrator.Core.board_profiles import board_tooltip
        data = self._board_data()
        for board in caps.boards_for(fmt):
            self.board_combo.addItem(caps.boards[board].label, board)
            sizes = board_tooltip(data, board)
            if sizes:
                self.board_combo.setItemData(self.board_combo.count() - 1,
                                             ui_text("bld.board.sizes.tip", text=sizes), Qt.ItemDataRole.ToolTipRole)
            for chip in caps.variants_of(board):
                entry = caps.variants[chip]
                tip = ui_text("bld.board.variant.tip", chip=chip, board=board, reason=entry.reason)
                if entry.source:
                    tip += "\n" + ui_text("bld.board.variant.source", source=entry.source)
                self.board_combo.addItem(entry.label, board)
                index = self.board_combo.count() - 1
                self.board_combo.setItemData(index, tip, Qt.ItemDataRole.ToolTipRole)
                self.board_combo.setItemData(index, chip, self.CHIP_ROLE)

    def _selected_chip(self):
        """The chip of `capabilities.variants` the selected entry names, or None for a board's own entry."""
        if self.board_combo.isEditable() or self.board_combo.currentIndex() < 0:
            return None
        return self.board_combo.itemData(self.board_combo.currentIndex(), self.CHIP_ROLE) or None

    def _selected_board(self):
        data = self.board_combo.currentData()
        if data:
            return data
        text = self.board_combo.currentText().strip() if self.board_combo.isEditable() else ""
        return text if text and text != "(none)" else None

    def _mark_quant_user_set(self, *_):
        self._quant_user_set = True

    def _mark_opt_user_set(self, *_):
        self._opt_user_set = True

    def _board_data(self):
        """The selected target's optimization profiles and benchmark rows (TargetManager.get_board_data), or None."""
        tm = self.framework.get_component("target_manager") if self.framework and hasattr(self.framework,
                                                                                        "get_component") else None
        target = self.target_combo.currentData() if hasattr(self, "target_combo") else None
        try:
            return tm.get_board_data(target) if tm and target and hasattr(tm, "get_board_data") else None
        except Exception:  # noqa: BLE001 - no profile: the plain lists
            return None

    def _show_board_profile(self, profile, data, board) -> None:
        """The board line: the profile's recommendation and its benchmark rows with their source mark; the
        optimization level follows the profile until the person picks one."""
        from orchestrator.Core.board_profiles import optimization_for, row_text, rows_for
        if not hasattr(self, "lbl_board_profile"):
            return
        if profile is None:
            self.lbl_board_profile.setVisible(False)
            if hasattr(self, "opt_combo") and not self._opt_user_set:
                # no profile: the level the CLI and start_build use then (balanced), not the last profile's
                idx = self.opt_combo.findText(optimization_for(None).upper())
                if idx >= 0:
                    self.opt_combo.setCurrentIndex(idx)
            return
        rows = [row_text(r) for r in rows_for(data, board)]
        self.lbl_board_profile.setText(ui_text(
            "bld.board.profile", quants=", ".join(profile.recommended_quantization),
            memory=profile.memory_profile.replace("_", " "), level=profile.optimization,
            bench="; ".join(rows) if rows else ui_text("bld.board.no_bench")))
        self.lbl_board_profile.setVisible(True)
        if hasattr(self, "opt_combo") and not self._opt_user_set:
            idx = self.opt_combo.findText(profile.optimization.upper())
            if idx >= 0:
                self.opt_combo.setCurrentIndex(idx)

    def _selected_toolkit(self):
        """The chosen line of the format's toolkit ("1.x"), None for a format without a choice."""
        return self.toolkit_combo.currentData()

    def _show_toolkit_row(self):
        if hasattr(self, "_build_form"):
            self._build_form.setRowVisible(self.toolkit_combo, self.toolkit_combo.count() > 0)

    def _update_toolkits(self, cap):
        """The versions of the format's toolkit a build can choose, the default one first; a chosen line stays while
        the format offers it."""
        sdk = cap.sdk if cap is not None and cap.toolkits() else None
        items = [(ui_text("builder.toolkit.item", line=line, name=sdk.toolkit, version=version), line)
                 for line, version in zip(sdk.lines(), sdk.versions())] if sdk is not None else []
        combo = self.toolkit_combo
        if items == [(combo.itemText(i), combo.itemData(i)) for i in range(combo.count())]:
            return
        current = combo.currentData()
        combo.blockSignals(True)
        combo.clear()
        for label, line in items:
            combo.addItem(label, line)
        if items:
            combo.setCurrentIndex(max(0, combo.findData(current)))
        combo.blockSignals(False)
        self._show_toolkit_row()

    def _update_quant_options(self):
        current = self.quant_combo.currentText().strip()
        caps = self._capabilities()
        cap = caps.formats.get(self.format_combo.currentData()) if caps else None
        self._update_toolkits(cap)
        board, toolkit = self._selected_board(), self._selected_toolkit()
        from orchestrator.Core.board_profiles import ordered_quantizations, profile_for
        data = self._board_data() if cap else None
        profile = profile_for(data, board)
        self.quant_combo.blockSignals(True)
        self.quant_combo.clear()
        if cap:
            # the board profile's recommended types first (round 23 item 10), then the rest the board accepts
            self.quant_combo.addItems(ordered_quantizations(cap.quantizations_for(board, toolkit), profile))
            default = cap.default_for(board, toolkit)
        else:
            self.quant_combo.addItems(QUANT_SUGGESTIONS.get(self.format_combo.currentData(), []))
            default = None
        # Keep a type the user picked if the new board/format allows it (free text for a target without
        # capabilities); otherwise the new default. Without capabilities that is the scripts' own: empty.
        if self._quant_user_set and current and (not cap or self.quant_combo.findText(current) >= 0):
            self.quant_combo.setCurrentText(current)
        elif default:
            self.quant_combo.setCurrentText(default)
            self._quant_user_set = False
        else:
            self.quant_combo.setCurrentIndex(-1)
            self.quant_combo.setEditText("")
            self._quant_user_set = False
        self.quant_combo.blockSignals(False)
        self._last_default_quant = default
        self._show_board_profile(profile, data, board)
        self._update_calibration_options()

    DATASET_HINTS = {fmt: f"builder.dataset.{fmt}" for fmt in ("gguf", "rkllm", "rknn")}   # the texts' keys

    def _update_calibration_options(self):
        if not hasattr(self, "chk_imatrix"):
            return
        fmt = self.format_combo.currentData()
        caps = self._capabilities()
        cap = caps.formats.get(fmt) if caps else None
        uses_imatrix = cap.imatrix if cap else fmt == "gguf"
        self.chk_imatrix.setEnabled(uses_imatrix)
        if not uses_imatrix:
            self._set_imatrix_default(False)
        elif not self._imatrix_user_set:
            self._set_imatrix_default(self._imatrix_default(fmt, cap))
        uses_dataset = cap is None or cap.dataset != "none" or cap.imatrix
        hint = (ui_text(self.DATASET_HINTS[fmt]) if fmt in self.DATASET_HINTS
                else cap.notes if cap and cap.notes else "")
        for widget in (self.dataset_combo, self.btn_dataset):
            widget.setEnabled(uses_dataset)
            widget.setToolTip(hint)
        editable_field(self.dataset_combo).setPlaceholderText(self._dataset_placeholder())
        self._sync_no_dataset_item()

    def _sync_no_dataset_item(self) -> None:
        from orchestrator.Core.build_defaults import dataset_setting
        config = getattr(self.framework, "config", None) if self.framework else None
        idx = self.dataset_combo.findText(self.NO_OWN_DATASET)
        text = self.dataset_combo.currentText()
        self.dataset_combo.blockSignals(True)
        try:
            if dataset_setting(config) and idx < 0:
                self.dataset_combo.addItem(self.NO_OWN_DATASET)
            elif not dataset_setting(config) and idx >= 0:
                self.dataset_combo.removeItem(idx)
                text = "" if text == self.NO_OWN_DATASET else text
            self.dataset_combo.setEditText(text)
        finally:
            self.dataset_combo.blockSignals(False)

    def _imatrix_default(self, fmt, cap) -> bool:
        """The importance matrix a build of the form's format and type gets by default (build_defaults)."""
        from orchestrator.Core.build_defaults import default_imatrix
        from orchestrator.Core.orchestrator import LLAMA_CPP_NEEDS_IMATRIX
        quant = self.quant_combo.currentText().strip() or None
        caps = self._capabilities()
        if caps and quant:
            try:
                quant = caps.normalize(fmt, self._selected_board(), quant, self._selected_toolkit())[2]
            except Exception:  # noqa: BLE001 - a type the target does not know: as typed
                pass
        config = getattr(self.framework, "config", None) if self.framework else None
        return default_imatrix(config, fmt, quant, format_uses_imatrix=cap.imatrix if cap else fmt == "gguf",
                               needs=cap.needs_imatrix if cap else LLAMA_CPP_NEEDS_IMATRIX)

    def _set_imatrix_default(self, checked: bool) -> None:
        """Sets the box to its default without counting as the person's choice."""
        self._imatrix_by_default = True
        try:
            self.chk_imatrix.setChecked(bool(checked))
        finally:
            self._imatrix_by_default = False

    def _mark_imatrix_user_set(self, *_):
        if not self._imatrix_by_default:
            self._imatrix_user_set = True

    def _dataset_placeholder(self) -> str:
        """The empty dataset field names what a build then uses: the default file, else the shipped text."""
        from orchestrator.Core.build_defaults import dataset_setting
        config = getattr(self.framework, "config", None) if self.framework else None
        name = dataset_setting(config)
        if name:
            from orchestrator.utils.any_path import last_part
            return ui_text("builder.dataset.default", name=last_part(name))
        return ui_text("builder.dataset.default_shipped")

    @property
    def dataset_path(self):
        """The calibration dataset typed, picked or browsed (None when the field is empty: the default; "" for the
        entry without a dataset of one's own)."""
        text = self.dataset_combo.currentText().strip()
        if text == self.NO_OWN_DATASET:
            return ""
        return text or None

    @dataset_path.setter
    def dataset_path(self, path):
        self.dataset_combo.setEditText(path or "")

    # --- RECENT INPUTS (per user, see orchestrator/utils/input_history.py) ---

    def _recent(self, field):
        return self.history.get(field) if self.history else []

    def _select_recent_target(self):
        """At startup: the most recently built target and board that are still offered."""
        if select_recent(self.target_combo, self._recent("target")) and not self.board_combo.isEditable():
            select_recent(self.board_combo, self._recent("board"))

    def _remember_build(self, model, target, board, dataset):
        if not self.history:
            return
        for field, value in (("model", model), ("target", target), ("board", board), ("dataset", dataset)):
            self.history.add(field, value)
        self.reload_history()

    def reload_history(self):
        """Refills the recent lists (after a build or after the history was cleared), keeping what is typed."""
        fill_recent(self.model_input, self._recent("model") + MODEL_SUGGESTIONS, text=self.model_input.currentText())
        fill_recent(self.dataset_combo, self._recent("dataset"), text=self.dataset_combo.currentText())
        self._sync_no_dataset_item()
        if self.board_combo.isEditable():
            self._update_boards()

    def _refresh_targets(self):
        previous = self.target_combo.currentData()
        # Repopulate silently and apply the capabilities once: the intermediate empty list would
        # otherwise run the no-capabilities fallback and leave its values behind.
        self.target_combo.blockSignals(True)
        try:
            self.target_combo.clear()
            tm = self.framework.get_component("target_manager") \
                if self.framework and hasattr(self.framework, 'get_component') else None
            if tm:
                for t in tm.list_targets():
                    arch = t.get('architecture') or t.get('architecture_family') or "?"
                    self.target_combo.addItem(f"{t.get('name')} ({arch})", t.get('id'))
                    tip = self._build_test_line(t.get('id'))
                    if tip:   # a generated module's build test (tested, untested, needs rework) as the tooltip
                        self.target_combo.setItemData(self.target_combo.count() - 1,
                                                      ui_text("bld.test.tip", line=tip), Qt.ItemDataRole.ToolTipRole)
            idx = self.target_combo.findData(previous)
            if idx >= 0:
                self.target_combo.setCurrentIndex(idx)
        finally:
            self.target_combo.blockSignals(False)
        if hasattr(self, "format_combo"):
            self._apply_target_capabilities()

    def _build_test(self, target):
        """A generated module's build test (Core/module_test.py) through the build service; None for a shipped
        target or without a service."""
        service = self._build_service()
        try:
            return service.build_test(target) if service is not None and target else None
        except Exception:  # noqa: BLE001 - a stand-in service: no state
            return None

    def _build_test_line(self, target) -> str:
        from orchestrator.gui.module_edit import test_line
        test = self._build_test(target)
        return test_line(test) if test is not None else ""

    def _module_after_build(self, request_id, status) -> None:
        """After a build ended: the module's build test in the log, and for a module now marked for rework the
        question to open its files with the error (the repair; nothing opens without the person's yes)."""
        service = self._build_service()
        try:
            request = service.get_status(request_id).request if service is not None else None
        except Exception:  # noqa: BLE001 - an unknown request: nothing to say
            request = None
        target = getattr(request, "target", None)
        test = self._build_test(target)
        if test is None:
            return
        from orchestrator.gui.module_edit import test_line
        self._log(ui_text("bld.repair.module_line", target=target, line=test_line(test)))
        if status != "error" or test.state != "needs_rework":
            return
        answer = QMessageBox.question(self, ui_text("bld.repair.ask_title"), ui_text("bld.repair.ask", target=target),
                                      QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                      QMessageBox.StandardButton.Yes)
        if answer == QMessageBox.StandardButton.Yes:
            self.open_repair(target)

    def open_repair(self, target):
        """The edit step of `target` with its failed build (gui/module_edit.py); a saved repair offers the failed
        build again in this form (retry_build)."""
        tm = self.framework.get_component("target_manager") if hasattr(self.framework, "get_component") else None
        folder = tm.folder_of(target) if tm is not None and hasattr(tm, "folder_of") else None
        if folder is None:
            return None
        from orchestrator.gui.module_edit import open_module_edit
        return open_module_edit(self, folder, registry=getattr(self.framework, "tool_registry", None),
                                on_saved=lambda _files: self._refresh_targets(), framework=self.framework,
                                on_retry=self.retry_build)

    def retry_build(self, settings) -> None:
        """A repaired module's failed build again: its settings in this form, then Start (the person said yes); the
        build's own checks and questions run as for any start."""
        idx = next((i for i in range(self.target_combo.count())
                    if str(self.target_combo.itemData(i)).casefold() == str(settings.get("target")).casefold()), -1)
        if idx < 0:
            return
        self.target_combo.setCurrentIndex(idx)
        if settings.get("model"):
            self.model_input.setCurrentText(str(settings["model"]))
        fmt = self.format_combo.findData(settings.get("format"))
        if fmt >= 0:
            self.format_combo.setCurrentIndex(fmt)
        if settings.get("board"):
            board = self.board_combo.findData(settings["board"])
            if board >= 0:
                self.board_combo.setCurrentIndex(board)
            elif self.board_combo.isEditable():
                self.board_combo.setCurrentText(str(settings["board"]))
        if settings.get("quantization"):
            self.quant_combo.setCurrentText(str(settings["quantization"]))
        self._submit_build()

    def _log_context_menu(self, pos):
        menu = self.log_area.createStandardContextMenu()
        menu.addSeparator()
        menu.addAction(ui_text("builder.export.title"), self._export_build_for_community)
        menu.exec(self.log_area.mapToGlobal(pos))

    def _export_build_for_community(self):
        """A finished build becomes a recipe pack (scrubbed, signed) for a pull request."""
        from orchestrator.gui.community_hub import CommunityExportDialog
        get_cfg = getattr(self.framework.config, 'get', lambda k, d=None: d)
        start = get_cfg("output_dir", "output")
        if hasattr(self.framework, "resolve_path"):
            start = self.framework.resolve_path(start)
        path, _ = QFileDialog.getOpenFileName(self, ui_text("builder.export.choose"), str(start),
                                              ui_text("builder.export.filter"))
        if path:
            CommunityExportDialog(self.framework, "recipe", path, self).exec()

    def apply_recipe(self, recipe):
        """Fills the build menu from a community recipe, a target template (DESIGN "Community, recipes and packs"):
        its target, and its tested values as the start of every variable (the model at its pinned commit, format,
        board, quantization, importance matrix). Every field stays the person's to change; the recipe stays while its
        target is selected, and Start Build builds through BuildService.start_recipe with what was changed."""
        idx = next((i for i in range(self.target_combo.count())
                    if str(self.target_combo.itemData(i)).casefold() == recipe.target.id.casefold()), -1)
        if idx < 0:
            QMessageBox.warning(self, ui_text("builder.recipe.title"),
                                ui_text("builder.recipe.no_target", id=recipe.target.id))
            return
        self._recipe = recipe
        self.model_input.setCurrentText(recipe.model.repo)
        self.target_combo.setCurrentIndex(idx)
        for combo, value in ((self.format_combo, recipe.format), (self.board_combo, recipe.board)):
            found = combo.findData(value) if value else -1
            if found >= 0:
                combo.setCurrentIndex(found)
        if self.toolkit_combo.count():   # the recipe's line, else the default one (which the recipe builds with)
            self.toolkit_combo.setCurrentIndex(max(0, self.toolkit_combo.findData(recipe.options.toolkit)))
        if recipe.quantization:
            self.quant_combo.setCurrentText(recipe.quantization)
            self._quant_user_set = True
        self.chk_imatrix.setChecked(recipe.options.use_imatrix)
        self._imatrix_user_set = True   # the recipe's value, kept when quantization or format change (a variable)
        # The recipe's optimization level is the start value of the field (Core/recipe_optimization.py), kept when the
        # board changes; a recipe without one leaves the field to the board profile's level
        from orchestrator.Core.recipe_optimization import level_of
        level = level_of(recipe)
        chosen = ["model", "target", "format", "board", "quantization", "imatrix"]
        if self._selected_toolkit():
            chosen.append("toolkit")
        if level:
            found = self.opt_combo.findText(level.upper())
            if found >= 0:
                self.opt_combo.setCurrentIndex(found)
                self._opt_user_set = True
                chosen.append("optimization")
        # The recipe the person chose to build: its values are the person's (an AI never overwrites them)
        self.gui_form.person_chose(chosen)
        self._log(ui_text("builder.recipe.filled", id=recipe.id, author=recipe.author, model=recipe.model.repo,
                          commit=recipe.model.revision[:12], licence=recipe.model.license,
                          context=recipe.options.max_context_length or ui_text("builder.recipe.context_default"),
                          level=(ui_text("builder.recipe.level", level=level) if level
                                 else ui_text("builder.recipe.level_none"))))
        if recipe.options.dataset:
            self._log(ui_text("builder.recipe.calibrated", name=recipe.options.dataset.name,
                              digest=recipe.options.dataset.sha256[:16]))
        from orchestrator.Core.build_service import BuildService
        service = self._build_service() or BuildService(self.framework)
        for line in BuildService.recipe_reference_lines(recipe):
            self._log(ui_text("builder.recipe.reference", text=line))
        note_of = getattr(service, "recipe_target_note", None)
        note = note_of(recipe) if callable(note_of) else ""
        if note:
            self._log(note)

    def _browse_model(self):
        path, _ = QFileDialog.getOpenFileName(self, ui_text("builder.model.choose"), "",
                                              ui_text("builder.model.filter"))
        if path:
            self.model_input.setEditText(path)
            self.gui_form.person_edited("model")  # the person's pick: never overwritten by an AI

    def _browse_dataset(self):
        """NEW: Browse for custom calibration dataset"""
        path, _ = QFileDialog.getOpenFileName(self, ui_text("builder.dataset.choose"), "",
                                              ui_text("builder.dataset.filter"))
        if path:
            self.dataset_path = path
            self.gui_form.person_edited("dataset")
            self._log(ui_text("builder.dataset.selected", name=Path(path).name))

    def _ditto_off(self) -> str:
        """Why Ditto does not act in the Builder now ("" when it may): its switch or the main switch is off."""
        from orchestrator.gui.ditto_switch import off_reason
        return off_reason(self.framework, "builder")

    def _apply_ditto_switch(self):
        """Ditto's buttons of the Builder follow its switch: off, they are disabled with the reason, and Ditto's
        alternatives go away (nothing of Ditto's stays offered)."""
        off = self._ditto_off()
        running = getattr(self, "ai_worker", None) is not None and self.ai_worker.isRunning()
        self.btn_optimize.setEnabled(not off and not running)
        self.chk_rag.setEnabled(not off)
        self.btn_optimize.setToolTip(plain_tooltip(off) if off else "")
        if off and hasattr(self, "pilot_alternatives"):
            self.pilot_alternatives.hide_alternatives()

    def _ask_ditto_in_chat(self, text):
        """The board advice's "Ask Ditto": to the chat, unless Ditto is switched off here (then the reason)."""
        off = self._ditto_off()
        if off:
            self._log(off)
            return
        self.ask_ditto_requested.emit(text)

    def _run_ai_optimizer(self):
        off = self._ditto_off()
        if off:
            self._log(off)
            return
        ditto = self.framework.get_component("ditto_manager")
        if not ditto:
            QMessageBox.critical(self, ui_text("builder.error"), ui_text("builder.ai.not_loaded"))
            return
            
        self._set_state("think")
        self._log(ui_text("builder.ai.asking"))
        self.btn_optimize.setEnabled(False)
        self.pilot_alternatives.hide_alternatives()
        
        self.ai_worker = AIOptimizerWorker(
            ditto, 
            self.model_input.currentText(),
            self.target_combo.currentText(),
            self.chk_rag.isChecked(),
            options=self._optimizer_options(),
            board=self._selected_board(),
            service=self._build_service(),
            use_gpu=self.chk_gpu.isChecked(),
            use_imatrix=self.chk_imatrix.isChecked(),
        )
        self.ai_worker.recommended.connect(self._on_ai_finished)
        self.ai_worker.start()

    def _optimizer_options(self):
        """Format -> quantization types the selected target (and board) can build, as offered in the combos."""
        caps = self._capabilities()
        if not caps:
            return {fmt: list(QUANT_SUGGESTIONS.get(fmt, [])) for _, fmt in BUILD_FORMATS}
        board = self._selected_board()
        options = {}
        for fid, cap in caps.formats.items():
            line = self._selected_toolkit() if fid == self.format_combo.currentData() else None
            options[fid] = cap.quantizations_for(board if board in caps.boards_for(fid) else None, line)
        return options

    def _on_ai_finished(self, success, config, msg):
        self.btn_optimize.setEnabled(not self._ditto_off())
        if self._ditto_off():   # switched off while Ditto was thinking: nothing of the answer is filled or offered
            self._set_state("default")
            self._log(self._ditto_off())
            return
        if success:
            self._set_state("success")
            self._log(ui_text("builder.ai.answer", text=msg))
            # the framework's own facts beside Ditto's words: the memory on the board and, when nothing fits, a warning
            for key in ("memory", "warning", "host", "host_warning"):
                line = config.get(key)
                if line:
                    self._log(str(line))
            # Through the build form: marked and undoable, and the person's own values stay (N9'')
            apply_ditto_settings(self, config)
            if config.get("fits") is False and config.get("alternatives"):
                self.pilot_alternatives.show_alternatives(self.model_input.currentText().strip(),
                                                          self._selected_board() or "", config["alternatives"])
        else:
            self._set_state("fail")
            self._log(ui_text("builder.ai.failed", reason=msg))

    # --- the memory estimate before the build (Core/memory_estimate.py) ---------------------------------------------

    def _schedule_memory_estimate(self, *_):
        """A change of model, board, format or type: the estimate is asked again shortly after the last change."""
        if hasattr(self, "_memory_timer"):
            self._memory_timer.start()

    def _memory_request(self):
        """(form key, validated build request) of the form as it would build, or (key, None) when it names no model or
        no board, or the service refuses it (start shows why)."""
        board = self._selected_board()
        quant = self.quant_combo.currentText().strip() or None
        fmt = self.format_combo.currentData()
        caps = self._capabilities()
        if caps:
            _, board, quant = caps.normalize(fmt, board, quant, self._selected_toolkit())
        model = self.model_input.currentText().strip()
        target = self.target_combo.currentData()
        key = (model, target, fmt, board, quant)
        service = self._build_service()
        if not (model and target and board) or service is None:
            return key, None
        try:
            request = service.validate(service.request_in(
                model=model, target=target, format=fmt, board=board, quantization=quant,
                use_imatrix=self.chk_imatrix.isChecked(), probe=self._board_probe_id(target),
                tensor_types=self._tensor_types() or None, toolkit=self._selected_toolkit()), local_paths=True)
        except Exception:  # noqa: BLE001 - a form the service refuses: no estimate (Start says why)
            return key, None
        return key, request

    def _tensor_types(self):
        """The form's per-tensor types (comma-separated PATTERN=TYPE entries), as written."""
        text = self.txt_tensor_types.text().strip() if hasattr(self, "txt_tensor_types") else ""
        return [part.strip() for part in text.split(",") if part.strip()]

    def _imatrix_file(self):
        """The form's given importance matrix (a file or hf:owner/name/path), or None."""
        text = self.txt_imatrix_file.text().strip() if hasattr(self, "txt_imatrix_file") else ""
        return text or None

    def _browse_imatrix_file(self):
        from PySide6.QtWidgets import QFileDialog
        path, _ = QFileDialog.getOpenFileName(self, ui_text("bld.large.imatrix.browse"), "",
                                              ui_text("builder.imatrix.filter"))
        if path:
            self.txt_imatrix_file.setText(path)

    def _on_resources(self, token, check):
        """The line of this computer's disk and memory for the form's build (an older answer is dropped)."""
        if token != self._memory_token:
            return
        self._resources_shown = check
        if check is None:
            self.lbl_resources.setVisible(False)
            return
        colors = {"does_not_fit": "color: #c62828;", "tight": "color: #b26a00;"}
        self.lbl_resources.setStyleSheet(colors.get(check.state, ""))
        self.lbl_resources.setText(lines_text(check.lines()))
        self.lbl_resources.setVisible(True)

    def _resources_fit(self, service, values) -> bool:
        """Before the build: this computer's disk and memory against what it needs (BuildService.resource_check), in
        the log; a part that does not fit is the person's decision (No by default). True: start."""
        check = getattr(service, "resource_check", None)
        if not callable(check):
            return True
        try:
            result = check(service.validate(self._service_request(values), local_paths=True))
        except Exception as e:  # noqa: BLE001 - a check that cannot be made is said, never a stop
            self._log(ui_text("bld.large.resources.not_made", reason=error_text(e)[:200]))
            return True
        for line in result.lines():
            self._log(line)
        if not result.risky:
            return True
        return ask(self, ui_text("bld.large.resources.title"),
                   ui_text("bld.large.resources.question", lines=lines_text(result.lines())))

    def _update_memory_estimate(self):
        """Asks the service for the estimate of the form's build in a worker; the line says it is reading meanwhile."""
        key, request = self._memory_request()
        self._memory_token += 1
        if request is None:
            self._memory_shown = None
            self.lbl_memory_estimate.setVisible(False)
            return
        self.lbl_memory_estimate.setText(ui_text("mem.estimating"))
        self.lbl_memory_estimate.setStyleSheet("")
        self.lbl_memory_estimate.setVisible(True)
        self._memory_pending = key
        worker = MemoryEstimateWorker(self._build_service(), request, self._memory_token)
        worker.done.connect(self._on_memory_estimate)
        worker.resources.connect(self._on_resources)
        worker.finished.connect(lambda w=worker: self._memory_workers.remove(w)
                                if w in self._memory_workers else None)
        self._memory_workers.append(worker)
        worker.start()

    def _on_memory_estimate(self, token, est):
        """The estimate's line under the quantization (an older answer than the form's last change is dropped)."""
        if token != self._memory_token:
            return
        if est is None:
            self._memory_shown = None
            self.lbl_memory_estimate.setVisible(False)
            return
        self._memory_shown = (getattr(self, "_memory_pending", None), est)
        colors = {"does_not_fit": "color: #c62828;", "tight": "color: #b26a00;"}
        self.lbl_memory_estimate.setStyleSheet(colors.get(est.state, ""))
        self.lbl_memory_estimate.setText(est.text(None))
        self.lbl_memory_estimate.setVisible(True)

    def _memory_record(self, values):
        """The estimate the line showed for exactly these form values, for the build's record (None otherwise)."""
        shown = getattr(self, "_memory_shown", None)
        if not shown:
            return None
        key, est = shown
        if key != (values["model"], values["target"], values["target_fmt"].value, values["board"], values["quant"]):
            return None
        return est.as_dict() if est.state != "unknown" else None

    def _submit_build(self):
        if not board_confirmed(self):  # a probe that was not sure about the board: the person confirms it (N9')
            return
        from orchestrator.Core.artifact_output import build_folder
        # A build the person starts here waits in the framework's build folder; when it has finished, the save dialog
        # opens at the output folder (eighth round, answer 3). The deployment window lists both folders.
        output_dir = str(build_folder(self.framework))

        # Check the request against the target's capabilities before starting a long build, and submit
        # exactly the values that were checked (an empty field means the board's default type).
        board, toolkit = self._selected_board(), self._selected_toolkit()
        quant = self.quant_combo.currentText().strip() or None
        caps = self._capabilities()
        if caps:
            _, board, quant = caps.normalize(self.format_combo.currentData(), board, quant, toolkit)
            problems = caps.check_request(self.format_combo.currentData(), board, quant,
                                          dataset=bool(self.dataset_path), imatrix=self.chk_imatrix.isChecked(),
                                          toolkit=toolkit)
            if problems:
                QMessageBox.warning(self, ui_text("builder.settings"), "\n".join(problems))
                return
            chip = caps.variant(self._selected_chip())
            if chip is not None:   # a chip without a board of its own: built and recorded as the board it uses
                self._log(ui_text("bld.board.variant.log", chip=chip[0], board=board, reason=chip[1].reason))

        # A recipe stays while its target is selected: the target is the template, every other value a variable
        recipe = self._recipe if self._recipe and str(self.target_combo.currentData() or "").casefold() == \
            self._recipe.target.id.casefold() else None
        try:
             target_fmt = ModelFormat(self.format_combo.currentData())
             opt_lvl = OptimizationLevel[self.opt_combo.currentText()]
        except (KeyError, ValueError):
             self._log(ui_text("builder.bad_choice"))
             return

        # Exactly the values checked above are compared with earlier builds and submitted, also when the person
        # changes the form while the model's commit is looked up.
        values = {"model": self.model_input.currentText().strip(), "target": self.target_combo.currentData(),
                  "target_fmt": target_fmt, "opt_lvl": opt_lvl, "quant": quant, "board": board,
                  "dataset": self.dataset_path, "recipe": recipe, "output_dir": output_dir,
                  "use_gpu": self.chk_gpu.isChecked(), "use_imatrix": self.chk_imatrix.isChecked(),
                  "priority": self._priority(), "probe": self._board_probe_id(self.target_combo.currentData()),
                  "imatrix_file": self._imatrix_file(), "tensor_types": self._tensor_types() or None,
                  "toolkit": toolkit}
        if not self._model_on_this_computer(values):
            return
        found, lookup = self._earlier_builds(values)
        if lookup is not None:
            self._look_up_commit(values, found, lookup)
            return
        self._start_or_reuse(values, found)

    def _model_on_this_computer(self, values) -> bool:
        """Offline mode (DESIGN round 25 Q1): a Hugging Face model that is not on this computer is never
        downloaded. The person chooses a model already here or a model file or folder of their own (the choice window,
        gui/offline_model.py); the build then starts with it. False: nothing starts. Reads the disk only."""
        from orchestrator.Core.build_service import BuildService, ModelNotHere
        from orchestrator.Core.builder import HF_REPO_ID
        model, recipe = values["model"], values["recipe"]
        if not HF_REPO_ID.match(model) or Path(model).expanduser().exists():
            return True   # a local file or folder: used as it is
        service = self._build_service() or BuildService(self.framework)
        try:
            service.check_model_here(model, self._recipe_commit(values), for_ai=False)
            return True
        except ModelNotHere as e:
            from orchestrator.gui.offline_model import OfflineModelDialog
            chosen = OfflineModelDialog.choose(self, e)
        if not chosen:
            self._log(ui_text("bld.offline.not_here", repo=values["model"]))
            return False
        pinned = recipe.model.revision if recipe is not None and chosen == recipe.model.repo else None
        if pinned and service.local_copy(chosen, pinned) is None:
            # The recipe pins another commit than the copy here: the recipe itself cannot be built offline (it would
            # come back to this choice). Only what is honest: cancel, or the copy built without the recipe.
            copy = service.local_copy(chosen)
            here = (copy.commit[:12] if copy is not None else "") or "?"
            if not ask(self, ui_text("bld.offline.pinned.title"),
                       ui_text("bld.offline.pinned.question", repo=chosen, pinned=pinned[:12], here=here)):
                self._log(ui_text("bld.offline.not_here", repo=values["model"]))
                return False
            self.model_input.setEditText(chosen)
            self.gui_form.person_edited("model")
            values["model"], values["recipe"] = chosen, None   # the person's own build of the copy, no recipe
            return True
        self.model_input.setEditText(chosen)
        self.gui_form.person_edited("model")  # the person's pick: never overwritten by an AI
        values["model"] = chosen   # with a recipe: the model is one of its variables
        return True

    def _start_or_reuse(self, values, found):
        """Asks about earlier builds with the same options (if any), then submits exactly `values`."""
        if found and not self._decide_about_earlier(found):
            return
        from orchestrator.Core.build_service import BuildService, BuildServiceError
        service = self._build_service() or BuildService(self.framework)
        recipe = values["recipe"]
        options = dict(local_paths=True, optimization=getattr(values["opt_lvl"], "value", "balanced"),
                       priority=values.get("priority", PriorityLevel.NORMAL), output_dir=values["output_dir"],
                       parallel_builds=True, description="Builder Tab Job")
        # The pre-flight check before the build: its lines go into the Builder log; a stop is the person's to
        # override for this one build (Cancel is the default)
        check = getattr(service, "preflight_for", None)   # a stand-in service without it: start_build checks
        try:
            preflight = check(values["target"], values["target_fmt"].value, values["board"], values.get("probe"),
                              values["use_gpu"], toolkit=values.get("toolkit")) if callable(check) else None
        except BuildServiceError as e:
            self._set_state("fail")
            self._log(ui_text("builder.not_started", reason=error_text(e)))
            QMessageBox.warning(self, ui_text("builder.settings"),
                                problems_text(e))
            return
        for line in preflight.lines() if preflight is not None else []:
            self._log(line)
        if preflight is not None and preflight.stopped:
            if not self._ask_preflight(preflight):
                self._log(ui_text("bld.preflight.cancelled"))
                return
            options["ignore_preflight"] = True
        # this computer's disk and memory (Core/build_resources.py): the person decides about a part that does not fit
        if not self._resources_fit(service, values):
            self._log(ui_text("bld.large.resources.cancelled"))
            return
        # Offline: the build's preload for what an offline build of the target lacks (written, then its archive
        # taken in; Core/build_preload.py); Cancel starts nothing
        if not self._preload_ready(values):
            self._log(ui_text("bimg.preload.cancelled"))
            return
        try:
            try:
                rid = self._submit(service, values, recipe, options)
            except BuildServiceError as e:
                # A module's CMake options outside the allowlist (DESIGN round 25 Q6): the person decides here,
                # after what each one does and the recommendation; then the same request is submitted once more.
                # A pre-flight stop found only now (a probe changed meanwhile): the person decides the same way.
                question = getattr(e, "flag_question", None)
                stopped = getattr(e, "preflight", None)
                if question is None and stopped is None:
                    raise
                if stopped is not None:
                    for line in stopped.lines():
                        self._log(line)
                    if not self._ask_preflight(stopped):
                        self._log(ui_text("bld.preflight.cancelled"))
                        return
                    options["ignore_preflight"] = True
                else:
                    answer = self._ask_module_flags(question)
                    if answer is None:
                        self._log(ui_text("bld.flags.cancelled"))
                        return
                    options.update(flag_decision=answer[0], remember_flags=answer[1], flag_channel="framework-gui")
                rid = self._submit(service, values, recipe, options)
            self._set_state("success")
            self._log(ui_text("builder.started", id=rid))
            self._track_build(rid)
            self._remember_build(values["model"], values["target"], values["board"], values["dataset"])
            QMessageBox.information(self, ui_text("builder.success"), ui_text("builder.started.box", id=rid))
        except BuildServiceError as e:  # refused by the service's checks: nothing was started
            self._set_state("fail")
            self._log(ui_text("builder.not_started", reason=error_text(e)))
            QMessageBox.warning(self, ui_text("builder.settings"),
                                problems_text(e))
        except Exception as e:
            self._set_state("fail")
            self._log(ui_text("builder.not_started", reason=error_text(e)))

    def _preload_ready(self, values) -> bool:
        """Offline mode: the dialog of the build's preload (gui/build_image_window.PreloadDialog). True: go on."""
        from orchestrator.gui.build_image_window import preload_before_build
        return preload_before_build(self, self.framework, values["target"], bool(values.get("use_gpu")))

    def _ask_preflight(self, result, anyway_key: str = "bld.preflight.anyway") -> bool:
        """The pre-flight check stopped the build: its findings and Build anyway / Cancel (Cancel is the default).
        True only when the person builds anyway, for this one build."""
        from orchestrator.gui.preflight_box import ask_preflight
        return ask_preflight(self, result, anyway_key)

    def _run_preflight(self):
        """Pre-flight check: the check of the build as the form describes it (BuildService.preflight_for, the CLI's
        `build preflight`), shown and written into the Builder log; nothing is started."""
        from orchestrator.Core.build_service import BuildService, BuildServiceError
        from orchestrator.gui.plain import plain_box
        target = self.target_combo.currentData()
        if not target:
            plain_box(self, "information", ui_text("bld.preflight.title"), ui_text("bld.builder.no_target"))
            return None
        service = self._build_service() or BuildService(self.framework)
        try:
            result = service.preflight_for(target, self.format_combo.currentData(), self._selected_board(),
                                           self._board_probe_id(target), self.chk_gpu.isChecked(),
                                           quantization=self.quant_combo.currentText().strip() or None,
                                           toolkit=self._selected_toolkit())
        except BuildServiceError as e:
            plain_box(self, "warning", ui_text("bld.preflight.title"),
                      problems_text(e))
            return None
        lines = result.lines()
        for line in lines:
            self._log(line)
        plain_box(self, "warning" if result.findings else "information", ui_text("bld.preflight.title"),
                  lines_text(lines, by="\n\n"))
        return result

    def _ask_module_flags(self, question):
        """The question about the module's CMake options outside the allowlist: (decision, remember) or None
        (cancelled). "Use the standard flags" is the default button."""
        from PySide6.QtWidgets import QCheckBox
        box = QMessageBox(self)
        box.setWindowTitle(ui_text("bld.flags.title"))
        box.setIcon(QMessageBox.Icon.Warning)
        box.setText(question.text(current_language()))
        allow = box.addButton(ui_text("bld.flags.allow"), QMessageBox.ButtonRole.AcceptRole)
        standard = box.addButton(ui_text("bld.flags.standard"), QMessageBox.ButtonRole.AcceptRole)
        box.addButton(QMessageBox.StandardButton.Cancel)
        box.setDefaultButton(standard)
        remember = QCheckBox(ui_text("bld.flags.remember"))
        box.setCheckBox(remember)
        box.exec()
        clicked = box.clickedButton()
        if clicked is allow:
            return "allow", remember.isChecked()
        if clicked is standard:
            return "standard", remember.isChecked()
        return None

    def _submit(self, service, values, recipe, options):
        """Submits exactly `values` and returns the request id. With a recipe: BuildService.start_recipe, the one path
        of a recipe build, with the form's values as the template's variables (_recipe_choices); the recipe is read as
        installed now (refused when the community index revoked it or it changed since it filled the form)."""
        # The one build path (BuildService), as for the CLI and AI callers: the service checks the request again
        # and queues it; the build keeps running on the framework's background loop after this slot returns.
        if recipe is not None:
            dataset, choices = self._recipe_choices(values)
            self._log_recipe_changes(service, recipe, values, choices)
            # the level is one of the recipe's variables (choices.optimization), not a build option
            options = {k: v for k, v in options.items() if k != "optimization"}
            return service.start_recipe(recipe.id, dataset_path=dataset, use_gpu=values["use_gpu"],
                                        expect=self._recipe_expect(values), probe=values.get("probe"),
                                        choices=choices, **options).request_id
        return service.start_build(self._service_request(values), memory_estimate=self._memory_record(values),
                                   **options).request_id

    def _log_recipe_changes(self, service, recipe, values, choices) -> None:
        """One line in the Builder log before a recipe build: built as the recipe pins it, or what the person changed
        (each with the recipe's value)."""
        pins = getattr(service, "recipe_pins", None)
        fmt, board, quant = pins(recipe) if callable(pins) else (recipe.format, recipe.board, recipe.quantization)
        toolkit_of = getattr(service, "recipe_toolkit", None)
        same = lambda a, b: str(a or "").casefold() == str(b or "").casefold()  # noqa: E731
        word = lambda name: ui_text(f"builder.word.{name}")  # noqa: E731
        changes = [ui_text("builder.recipe.change", name=ui_text(f"builder.recipe.change.{name}"),
                           now=now or word("default"), pin=pin or word("default")) for name, now, pin in (
            ("model", values["model"], recipe.model.repo), ("format", values["target_fmt"].value, fmt),
            ("board", values["board"], board), ("quantization", values["quant"], quant),
            ("toolkit", values.get("toolkit"), toolkit_of(recipe) if callable(toolkit_of) else recipe.options.toolkit),
            ("imatrix", word("yes" if values["use_imatrix"] else "no"),
             word("yes" if recipe.options.use_imatrix else "no"))) if not same(now, pin)]
        if choices.own_dataset_path is not None and (choices.own_dataset_path or recipe.options.dataset is not None):
            own = choices.own_dataset_path
            changes.append(ui_text("builder.recipe.change.dataset", name=Path(own).name if own else word("none")))
        level_of = getattr(service, "recipe_level", None)   # the level and whether it is the recipe's
        if callable(level_of):
            from orchestrator.Core import recipe_optimization
            level, source, board_level = level_of(recipe, self._service_request(values), choices)
            if recipe_optimization.changed(recipe, level, board_level):
                changes.append(ui_text("builder.recipe.change.level",
                                       text=recipe_optimization.describe(recipe, level, source, board_level)))
        if changes:
            self._log(ui_text("builder.recipe.changed", id=recipe.id, changes=", ".join(changes)))
        else:
            self._log(ui_text("builder.recipe.as_pinned", id=recipe.id))

    @staticmethod
    def _recipe_commit(values):
        """The commit a build of the form pins: the recipe's, while the recipe's own model is selected."""
        recipe = values.get("recipe")
        if recipe is None or str(values["model"]).casefold() != recipe.model.repo.casefold():
            return None
        return recipe.model.revision

    def _recipe_choices(self, values):
        """(the recipe's own calibration file or None, schemas.recipes.RecipeChoices) of the form: model, format,
        board, quantization and importance matrix as the form holds them. A calibration file with the sha256 the
        recipe pins is the recipe's (checked again by the build); any other file, or none for a recipe that names
        one, is the person's own choice, and the log says so."""
        from orchestrator.schemas.recipes import RecipeChoices
        from orchestrator.utils.helpers import digest_matches, sha256_file
        recipe = values["recipe"]
        named, path = recipe.options.dataset, values["dataset"]
        pinned, own = None, None
        if path and named is not None:
            try:
                same = digest_matches(sha256_file(path), named.sha256)
            except OSError:
                same = False   # the build refuses a file it cannot read
            if same:
                pinned = path
            else:
                own = path
                self._log(ui_text("builder.recipe.other_dataset", id=recipe.id))
        elif path:
            own = path
        elif named is not None:
            own = ""   # no calibration file: the person's choice for a recipe that names one
        model = values["model"]
        return pinned, RecipeChoices(
            model=None if str(model).casefold() == recipe.model.repo.casefold() else model,
            format=values["target_fmt"].value, board=values["board"] or None,
            quantization=values["quant"] or None, use_imatrix=bool(values["use_imatrix"]), own_dataset_path=own,
            optimization=getattr(values["opt_lvl"], "value", None), toolkit=values.get("toolkit"))

    @staticmethod
    def _recipe_expect(values):
        """The recipe values the person saw in the form, for BuildService.start_recipe's check that the installed
        recipe has not changed since."""
        from orchestrator.Core.build_service import BuildService
        recipe = values["recipe"]
        model = values["model"]
        return {"model": model, "revision": BuilderTab._recipe_commit(values), "target": values["target"],
                "format": values["target_fmt"].value, "board": values["board"], "quantization": values["quant"],
                "optimization": getattr(values["opt_lvl"], "value", None), "toolkit": values.get("toolkit"),
                "recipe_sha256": BuildService.recipe_digest(recipe)}

    @staticmethod
    def _service_request(values):
        """The build request of the checked form values (BuildRequestIn): a recipe pins the model commit while its
        model is selected, and its context length (not a field of the form)."""
        from orchestrator.Core.build_service import BuildService
        recipe = values["recipe"]
        return BuildService.request_in(model=values["model"], revision=BuilderTab._recipe_commit(values),
                                       target=values["target"], format=values["target_fmt"].value,
                                       board=values["board"], quantization=values["quant"],
                                       use_imatrix=values["use_imatrix"], dataset_path=values["dataset"],
                                       use_gpu=values["use_gpu"], probe=values.get("probe"),
                                       max_context_length=recipe.options.max_context_length if recipe else None,
                                       imatrix_file=values.get("imatrix_file"),
                                       tensor_types=values.get("tensor_types"), toolkit=values.get("toolkit"))

    def _earlier_builds(self, values):
        """(finished builds with 100 % the same options (eighth round, N11), the commit look-up still to do or None).
        The commit of a Hugging Face model's default branch is looked up (once, without the file list, never in
        offline mode) only when an earlier build could be identical; that look-up asks the network, so it runs in a
        worker (_look_up_commit), never on the GUI thread. ([], None) when nothing can be told."""
        service = self._build_service()
        if service is None or not hasattr(service, "earlier_builds"):
            return [], None
        try:
            request = self._service_request(values)
            level = getattr(values["opt_lvl"], "value", "balanced")
            found = service.earlier_builds(request, optimization=level, local_paths=True)
            if found and not request.revision and all(b.match == "commit_unchecked" for b in found):
                return found, (service, request, level)
            return found, None
        except Exception as e:  # noqa: BLE001 - the look-up never stops a build; the person builds as asked
            self._log(ui_text("builder.earlier.unchecked", reason=error_text(e)))
            return [], None

    def _look_up_commit(self, values, found, lookup):
        """Looks the model's commit up in a worker (up to 10 s on a slow network) while the window stays usable; the
        Start button waits meanwhile. The answer continues in _on_commit_found on the GUI thread."""
        service = lookup[0]
        self.btn_start.setEnabled(False)
        self._log(ui_text("builder.earlier.looking"))
        self._pending_build = (values, found, lookup)
        self._commit_worker = CommitLookupWorker(service, values["model"])
        self._commit_worker.found.connect(self._on_commit_found)
        self._commit_worker.start()

    def _on_commit_found(self, commit):
        pending, self._pending_build = getattr(self, "_pending_build", None), None
        self.btn_start.setEnabled(True)
        if pending is None:
            return
        values, found, (service, request, level) = pending
        if commit:
            try:
                found = service.earlier_builds(request, revision=commit, optimization=level, local_paths=True)
            except Exception as e:  # noqa: BLE001 - the look-up never stops a build
                self._log(ui_text("builder.earlier.unchecked", reason=error_text(e)))
                found = []
        self._start_or_reuse(values, found)

    def _decide_about_earlier(self, found) -> bool:
        """True when the build is to start: no earlier build with the same options, or the person chose to build
        again. "Use the existing build" starts nothing: the earlier build is named and copied into the folder the
        person picks in the dialog that opens at the output folder (artifact_save.ask_and_use, as `llm-cli build start`
        copies it to --output); nothing is skipped without the person."""
        if not found:
            return True
        from orchestrator.gui import artifact_save
        from orchestrator.utils.localization import ui_text
        choice = artifact_save.ask_earlier(self, found)
        if choice == "use":
            self._log(ui_text("earlier.used", path=str(found[0].info.get("path") or found[0].label)))
            worker = artifact_save.ask_and_use(self, self.framework, found[0], self._on_earlier_copied)
            if worker is not None:
                self._copy_workers = [w for w in getattr(self, "_copy_workers", []) if w.isRunning()] + [worker]
            return False
        return choice == "again"

    def _on_earlier_copied(self, ok: bool, text: str) -> None:
        """What "Use" did with the earlier build (copied, already there, refused): in the log and a plain box."""
        from orchestrator.gui.plain import plain_box
        from orchestrator.utils.localization import ui_text
        self._log(text)
        plain_box(self, "information" if ok else "warning", ui_text("earlier.title"), text)

    # --- SAVING A FINISHED BUILD (eighth round, answer 3) ---

    def _priority(self):
        """The chosen build priority (PriorityLevel; normal when the name is unknown)."""
        name = self.priority_combo.currentData() if hasattr(self, "priority_combo") else None
        return getattr(PriorityLevel, str(name or "NORMAL"), PriorityLevel.NORMAL)

    # --- TARGETS (the CLI's `targets list` / `targets validate`) ---

    def _open_targets(self):
        """Targets...: every target with its ID, boards, formats and support level; the window selects this one."""
        from orchestrator.gui.targets_window import open_targets_dialog
        return open_targets_dialog(self, self.framework, select=self.target_combo.currentData(),
                                   on_reload=self._refresh_targets, on_retry=self.retry_build)

    def _check_target(self):
        """Check target: TargetManager.validate on the selected target (its target.yml read again)."""
        from orchestrator.gui.plain import plain_box
        from orchestrator.gui.targets_window import show_target_check
        target = self.target_combo.currentData()
        if not target:
            plain_box(self, "information", ui_text("bld.check.title"), ui_text("bld.builder.no_target"))
            return None
        return show_target_check(self, self.framework, target)

    def _offer_save(self, request_id):
        """For every golden artifact of a finished build the person started here: the save dialog at the output
        folder (artifact_save.ask_and_save). Cancel keeps it in the build folder; nothing is deleted."""
        from orchestrator.gui import artifact_save
        orch = getattr(self.framework, "orchestrator", None)
        state = getattr(orch, "_workflows", {}).get(request_id) if orch is not None else None
        for folder in list(getattr(state, "artifacts", []) or []):
            worker = artifact_save.ask_and_save(self, self.framework, Path(folder), self._on_saved)
            if worker is not None:
                self._save_workers.append(worker)
                worker.finished.connect(lambda w=worker: self._save_workers.remove(w)
                                        if w in self._save_workers else None)

    def _on_saved(self, ok: bool, text: str):
        self._log(text)
        if ok:
            self._set_state("success")

    # --- RUNNING BUILD (Cancel button) ---

    def _build_service(self):
        return getattr(self.framework, "build_service", None)

    def track_build(self, request_id):
        """Follows a build request until it ends in the progress panel (stage, percent, log), Cancel enabled
        meanwhile: a build started here, or an interrupted build continued from Build > Build History."""
        self._track_build(request_id)

    def _track_build(self, request_id):
        """Follows the submitted build until it ends; Cancel is enabled meanwhile."""
        self._active_request = request_id
        self.btn_cancel.setEnabled(True)
        self.progress_panel.start(request_id)
        self._build_timer.start()

    def _poll_build(self):
        rid, service = self._active_request, self._build_service()
        if rid is None or service is None:
            self._build_timer.stop()
            return
        # Stage, percent and the new log lines; None when the service does not know the build any more
        status = self.progress_panel.poll(service, rid)
        if status in (None, "completed", "error", "cancelled"):
            self._build_timer.stop()
            self._active_request = None
            self.btn_cancel.setEnabled(False)
            if status:
                from orchestrator.Core.build_end import reason_text
                try:
                    reason = service.get_status(rid).end_reason
                except Exception:  # noqa: BLE001 - the status word then
                    reason = None
                self._log(ui_text("builder.ended", id=rid, reason=reason_text(reason) or status))
            if status in ("completed", "error"):
                self._module_after_build(rid, status)
            if status == "completed":
                self._offer_save(rid)

    def _cancel_build(self):
        rid, service = self._active_request, self._build_service()
        if rid is None or service is None:
            return
        answer = QMessageBox.question(
            self, ui_text("builder.cancel.title"),
            ui_text("builder.cancel.ask", id=rid),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No)
        if answer != QMessageBox.StandardButton.Yes:
            return
        self.btn_cancel.setEnabled(False)
        self._log(ui_text("builder.cancel.running", id=rid))
        self.cancel_worker = CancelBuildWorker(service, rid)
        self.cancel_worker.answered.connect(self._on_cancel_finished)
        self.cancel_worker.start()

    def _on_cancel_finished(self, outcome, message):
        rid = self._active_request
        if outcome == "cancelled":
            self._set_state("default")
            self._log(ui_text("builder.cancel.done", id=rid))
        elif outcome == "finished":
            self._log(ui_text("builder.cancel.too_late", id=rid, text=message).strip())
        elif outcome == "running":
            self._log(ui_text("builder.cancel.waits", id=rid))
        else:
            self._log(ui_text("builder.cancel.failed", reason=message))
        self._poll_build()
