#!/usr/bin/env python3
"""
The module wizard (Tools > Create Hardware Module...): a new hardware target from a hardware probe, in six pages.

Two ways to fill the pages: the standard import reads a probe file by rules (hardware_probe.sh/.py/.ps1 output, stored
in the probe store through runtime/scan_steps.import_probe), and Ditto's AI analysis proposes a module definition from
it (marked AI-generated). Deep Ingest crawls the vendor's documentation into the knowledge base (CrawlWorker), and the
pages crawled here can be attached to the module. The module is written by Core/module_generator.py, the same
generator as `llm-cli module create`, `llm-cli module generate-ai` and the tool create_target_module; every text is
English and German (utils/l10n_build.py, "bld.wizard.*").

The last page is the "edit all files" step (gui/module_edit.py over Core/module_edit.py): when it opens, the module is
made in a private scratch folder outside the targets folder; the person finishes its stage modules, target.yml and
Dockerfile there with a diff, and Finish runs the checks again and moves the module into the targets folder only when
every check passes. Nothing is in the targets folder before Finish.
"""

import json
import threading
import re
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from PySide6.QtWidgets import (
    QWizard, QWizardPage, QVBoxLayout, QLabel, QFormLayout, 
    QLineEdit, QComboBox, QRadioButton, QButtonGroup, QTextEdit, 
    QMessageBox, QGroupBox, QPushButton, QFileDialog, QProgressBar,
    QDialog, QHBoxLayout, QPlainTextEdit, QStackedWidget, QCheckBox
)
from PySide6.QtCore import Qt, Signal, QThread, QTimer, QRect
from PySide6.QtGui import QPixmap

from orchestrator.Core.module_edit import (ModuleEdit, commit_staged, discard_staged, name_taken, stage_folder,
                                           template_for)
from orchestrator.Core.module_generator import KNOWLEDGE_SNAPSHOT, ModuleGenerator
from orchestrator.gui.dialogs import AIConfigurationDialog, URLInputDialog, show_crawl_notice_once
from orchestrator.gui.plain import editable_field, error_text, lines_text, next_text, plain_tooltip
from orchestrator.gui.worker_relay import worker_relay
from orchestrator.tools.confirmation import visible
from orchestrator.utils import input_history
from orchestrator.utils.announce import announce
from orchestrator.utils.localization import current_language, ui_text
from orchestrator.utils.said import in_language, said_of, say

# The Docker page's packages before anything is imported (a probe import puts them back after Ditto's proposal).
DEFAULT_PACKAGES = "build-essential cmake git python3-pip"
# The key under which the AI import's worker hands Ditto's proposal of the format values to on_ai_finished.
FORMAT_PROPOSAL_KEY = "__format_proposal__"
# How long after the formats change this computer's largest model per format is checked again (milliseconds).
CAPACITY_DELAY_MS = 600


def module_name_hint(raw: str) -> str:
    """A module name the generator accepts, derived from probe data or AI output (e.g. CPU model strings)."""
    name = re.sub(r"[^A-Za-z0-9_.-]+", "_", str(raw or "").strip())
    name = re.sub(r"_+", "_", name).strip("_.- ")[:64]
    return name or "Custom_Target"

class SummaryPage(QWizardPage):
    """The summary. Next (and Finish on the edit page) stays disabled while a Deep Ingest runs: the knowledge snapshot
    would be partial. `leave()` decides whether Next may make the module's files (an AI's base image is pinned
    first)."""

    def __init__(self, crawl_running: Callable[[], bool], leave: Optional[Callable[[], bool]] = None):
        super().__init__()
        self._crawl_running = crawl_running
        self._leave = leave

    def isComplete(self) -> bool:
        return super().isComplete() and not self._crawl_running()

    def validatePage(self) -> bool:
        return self._leave() if self._leave is not None else True


class ModuleEditPage(QWizardPage):
    """The "edit all files" step: the module made in a scratch folder when the page opens (see the module
    docstring)."""

    def __init__(self, crawl_running: Callable[[], bool], stage: Callable[[], None]):
        super().__init__()
        self._crawl_running = crawl_running
        self._stage = stage

    def initializePage(self) -> None:
        self._stage()

    def isComplete(self) -> bool:
        return super().isComplete() and not self._crawl_running()


# --- CUSTOM WIDGET: SPRITE ANIMATOR ---
class SpriteAnimationWidget(QLabel):
    """
    Plays an animation from a sprite sheet (a horizontal strip of frames).
    """
    def __init__(self, image_path: str, frame_count: int, interval: int = 150, parent=None):
        super().__init__(parent)
        self.frame_count = frame_count
        self.interval = interval
        self.current_frame = 0
        
        # Load full sprite sheet
        self.sprite_sheet = QPixmap(image_path)
        if self.sprite_sheet.isNull():
            # Fallback: Create dummy pixmap if image missing
            self.sprite_sheet = QPixmap(100, 100)
            self.sprite_sheet.fill(Qt.GlobalColor.red)
            
        # Calculate dimensions
        self.total_width = self.sprite_sheet.width()
        self.frame_width = self.total_width // frame_count if frame_count > 0 else 1
        self.frame_height = self.sprite_sheet.height()
        
        self.setFixedSize(120, 120) # Fixed UI size
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        
        # Timer setup
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._update_frame)
        
        # Show first frame immediately
        self._update_frame()

    def start(self):
        self.timer.start(self.interval)

    def stop(self):
        self.timer.stop()

    def _update_frame(self):
        # Extract current frame
        x = self.current_frame * self.frame_width
        frame_pixmap = self.sprite_sheet.copy(QRect(x, 0, self.frame_width, self.frame_height))
        
        # Scale to widget size (keeping aspect ratio)
        scaled = frame_pixmap.scaled(self.size(), Qt.AspectRatioMode.KeepAspectRatio,
                                     Qt.TransformationMode.SmoothTransformation)
        self.setPixmap(scaled)
        
        # Next frame loop
        self.current_frame = (self.current_frame + 1) % self.frame_count

class CrawlWorker(QThread):
    """
    Runs Deep Ingest in the background. Each page is stored as soon as it is read; stop() ends the crawl: a page
    that is still arriving is abandoned, a page already read is stored first, and what is stored stays. Like the rag4ll USB watcher's eject rule, a state is announced
    only once it is true: the outcome (success, partial or failure) is reported and spoken after the last write
    has returned.
    """
    progress = Signal(str)          # crawl log lines
    page = Signal(int, int, str)    # page n of at most m: url (before the request)
    done = Signal(str, str)         # outcome, message
    error = Signal(str)

    def __init__(self, rag_manager, urls: List[str], options: Dict[str, Any],
                 announcer: Optional[Callable[[str], Any]] = None, lang: Optional[str] = None, topic: str = ""):
        super().__init__()
        self.rag_manager = rag_manager
        self.urls = urls
        self.options = options
        self.topic = topic   # every page's topic; "" for each site's name
        self.announcer = announcer
        self.lang = lang or current_language()
        self._stop = threading.Event()
        # Why the crawl stopped when the knowledge snapshot taken first did not fit (eighth round, answer 2)
        self.no_room = ""

    def run(self):
        pages = chunks = 0
        outcomes, stopped = [], False
        try:
            for url in self.urls:
                if self._stop.is_set():
                    stopped = True
                    break
                self.progress.emit(ui_text("crawl.progress.start", self.lang) + f" {visible(url)}")
                # the person's crawl (actor "gui"): in offline mode it may read the own network (round 26 Q5)
                result = self.rag_manager.ingest_url(url, self.options, stop=self._stop, progress=self.page.emit,
                                                     actor="gui", **({"topic": self.topic} if self.topic else {}))
                if result.get("blocker") == "snapshot_no_room":  # no snapshot, no crawl: nothing more is read
                    self.no_room = in_language(result.get("message") or "", self.lang)
                    outcomes.append("failure")
                    break
                room = getattr(self.rag_manager, "last_snapshot_room", None)
                if room is not None and getattr(room, "verdict", "") == "tight":
                    from orchestrator.Core.deletion import size_text
                    self.progress.emit("  -> " + ui_text("snapshots.tight", self.lang,
                                                         size=size_text(room.estimate, self.lang),
                                                         free=size_text(max(0, room.check.after), self.lang)))
                for item in result.get("skipped", []):
                    self.progress.emit("  -> " + ui_text("crawl.line.skipped", self.lang, url=item["url"],
                                                         reason=item["reason"]))
                if result.get("skipped"):
                    from orchestrator.Core.private_pages import refused_hint
                    self.progress.emit("  -> " + in_language(refused_hint(result["skipped"]), self.lang))
                for item in result.get("failed", []):
                    self.progress.emit("  -> " + ui_text("crawl.line.failed", self.lang, url=item["url"],
                                                         reason=item["reason"]))
                outcome = result.get("outcome") or ("success" if result.get("success") else "failure")
                outcomes.append(outcome)
                stopped = stopped or bool(result.get("stopped"))
                if outcome == "failure":
                    reason = in_language(result.get("message") or "", self.lang)
                    self.progress.emit("  -> " + ui_text("crawl.line.failure", self.lang, reason=reason))
                else:
                    pages += result.get("documents", 0)
                    chunks += result.get("count", 0)
                    self.progress.emit(f"  -> {in_language(result.get('message') or '', self.lang)}")
        except Exception as e:
            # Pages of earlier sites are stored: say so instead of "nothing was stored".
            self._announce(self.summary(outcomes + ["failure"], pages, chunks, stopped)[1])
            self.error.emit(error_text(e))
            return
        outcome, message = self.summary(outcomes, pages, chunks, stopped)
        self._announce(message)
        self.done.emit(outcome, message)

    def summary(self, outcomes: List[str], pages: int, chunks: int, stopped: bool):
        """(outcome, message) over all URLs: success only when every URL fully succeeded."""
        if not pages:
            return "failure", ui_text("crawl.done.stopped_empty" if stopped else "crawl.done.failure", self.lang)
        if stopped:
            return "partial", ui_text("crawl.done.stopped", self.lang, pages=pages, chunks=chunks)
        if len(outcomes) == len(self.urls) and all(o == "success" for o in outcomes):
            return "success", ui_text("crawl.done.success", self.lang, pages=pages, chunks=chunks)
        return "partial", ui_text("crawl.done.partial", self.lang, pages=pages, chunks=chunks)

    def _announce(self, text: str) -> None:
        if self.announcer:
            try:
                self.announcer(text)
            except Exception:
                pass  # audio is extra; the outcome is shown in any case

    def stop(self):
        """Ends the crawl: a page still arriving is abandoned (a waiting delay is cut short); stored pages stay."""
        self._stop.set()

class ModuleCreationWizard(QWizard):
    """
    The six pages of a new target module: import, hardware, Docker, flags, summary, edit all files.
    """
    
    def __init__(self, targets_dir: Path, parent=None, other_roots=()):
        super().__init__(parent)
        # targets_dir: where the new module goes (the person's own targets folder); other_roots: the other targets
        # folders (the shipped targets) whose names it must not capture
        self.targets_dir = targets_dir
        self.other_roots = [Path(r) for r in other_roots]
        self.framework_manager = None
        
        # Access assets & framework via parent app root if available
        self.assets_dir = None
        if parent:
            if hasattr(parent, 'app_root'):
                self.assets_dir = parent.app_root / "assets"
            self.framework_manager = getattr(parent, 'framework_manager', None) or getattr(parent, 'framework', None)
            
        self.setWindowTitle(ui_text("wiz.title"))
        self.setObjectName("dlg_module_wizard")   # tool_windows.WINDOW_DIALOGS: the window a tool set follows
        self.setWizardStyle(QWizard.WizardStyle.ModernStyle)
        self.setMinimumSize(900, 700)
        
        self.module_data = {}
        self.ai_config = {}
        self.ai_proposal = None  # Ditto's proposal the fields were filled from: the module is marked untested
        self.crawl_worker = None
        self._close_result = None   # closing waits for a running crawl to finish a write in progress
        self.crawled_roots = set()  # URLs crawled in this wizard: the only pages a knowledge snapshot may hold
        self.probe_path = None      # the target's probe file: the runtime: block is planned from it
        self.probe_id = None        # its copy in the probe store, by which AI clients and Ditto name it

        # Ditto's AI import answers on the application's one worker relay, queued to the GUI thread (a worker never
        # emits on, or frees, a Qt object this wizard owns; gui/worker_relay.py). Only the latest request counts.
        self._ai_request: Optional[object] = None
        worker_relay().done.connect(self._on_ai_relay, Qt.ConnectionType.QueuedConnection)
        # The digest of a base image an AI filled in through the GUI tools is looked up the same way when the person
        # clicks Finish; the pinned image the person accepted is what the module is written with.
        self._pin_request: Optional[object] = None
        self._pinned_image: Optional[tuple] = None   # (the AI's image, its pinned reference)
        self._staged: Optional[Path] = None   # the module made for the edit step, in its scratch folder
        self._staged_key: Optional[str] = None   # the pages' values it was made from
        self._stage_error = ""
        worker_relay().done.connect(self._on_pin_relay, Qt.ConnectionType.QueuedConnection)
        self._formats_request: Optional[object] = None   # Ditto's proposal of the format values (Propose the Values)
        worker_relay().done.connect(self._on_formats_relay, Qt.ConnectionType.QueuedConnection)
        self._dependencies_request: Optional[object] = None   # Ditto's proposal of the dependency entries
        worker_relay().done.connect(self._on_dependencies_relay, Qt.ConnectionType.QueuedConnection)
        self._capacity_request: Optional[object] = None   # this computer's largest model per format
        worker_relay().done.connect(self._on_capacity_relay, Qt.ConnectionType.QueuedConnection)
        
        # Container for Avatar (Stacked to switch widgets)
        self.avatar_container = QStackedWidget()
        self.avatar_container.setFixedSize(120, 120)
        
        # Pages hinzufügen
        self.addPage(self.create_intro_page())
        self.addPage(self.create_hardware_page())
        self.addPage(self.create_docker_page())
        self.addPage(self.create_flags_page())
        self.summary_id = self.addPage(self.create_summary_page())
        self.edit_id = self.addPage(self.create_edit_page())
        self._apply_ditto_switch()   # Ditto's buttons follow the switch from the start
        self.gui_form = self._bind_gui_form()

    def _bind_gui_form(self):
        """The wizard's fields for Ditto's GUI tools, page by page (orchestrator/gui/form_surface.py). Finish is no field:
        only the person's click creates the module. Sharing (export, attached knowledge) stays the person's choice."""
        from orchestrator.gui.form_surface import FormBinding, QWizardPages, person_audit
        b = FormBinding("module_wizard", "gui.form.module_wizard")
        b.line("name", "gui.field.wizard.name", self.name_edit, page=1, hint="letters, digits, '_', '.', '-'")
        b.combo("arch", "gui.field.wizard.arch", self.arch_combo, by_data=False, page=1)
        b.line("sdk", "gui.field.wizard.sdk", self.sdk_edit, page=1, hint="e.g. RKNN, CUDA, OpenVINO, none")
        # Only the person types a description: the framework writes the untested note of a module an AI helps with
        b.line("description", "bld.field.wizard.description", self.desc_edit, page=1,
               hint="the person's own line about the target; empty: 'Target for <name>'",
               read_only=lambda: "only the person writes the description; for a module an AI helps with, the "
               "framework adds that it is AI-generated and untested")

        def base_image():
            if self.rad_debian.isChecked():
                return "debian:bookworm-slim"
            if self.rad_ubuntu.isChecked():
                return "ubuntu:22.04"
            return self.custom_os_edit.text().strip()

        def set_base_image(value):
            text = str(value).strip()
            if text == "debian:bookworm-slim":
                self.rad_debian.setChecked(True)
            elif text == "ubuntu:22.04":
                self.rad_ubuntu.setChecked(True)
            else:
                self.rad_custom.setChecked(True)
                self.custom_os_edit.setText(text)

        image_widgets = (self.rad_debian, self.rad_ubuntu, self.rad_custom, self.custom_os_edit)
        b.add("base_image", "gui.field.wizard.base_image", "text", base_image, set_base_image, image_widgets, page=2,
              hint="a Docker image as image:tag, best an official one pinned by digest (name@sha256:...)")
        for widget in image_widgets[:3]:
            widget.clicked.connect(lambda *_a: self.gui_form.person_edited("base_image"))
        self.custom_os_edit.textEdited.connect(lambda _t: self.gui_form.person_edited("base_image"))
        b.line("packages", "gui.field.wizard.packages", self.packages_edit, page=2, hint="Debian package names")
        b.line("cpu_flags", "gui.field.wizard.cpu_flags", self.cpu_flags, page=3)
        b.line("cmake_flags", "gui.field.wizard.cmake_flags", self.cmake_flags, page=3)
        b.text("quantization_logic", "gui.field.wizard.quantization_logic", self.quant_logic, page=3,
               hint="shell code (bash 'case' branches) for the convert stage (modules/convert_module.sh); the "
                    "person reviews it on the last page")
        b.text("setup_commands", "gui.field.wizard.setup_commands", self.setup_commands, page=3,
               hint="shell commands the source stage runs once before converting (no network, unprivileged); "
                    "what they export reaches the later stages")
        b.text("formats", "gui.field.wizard.formats", self.formats_edit, page=3,
               hint="YAML list of output formats, the template's variables: a preset (gguf, rknn, rkllm) or a "
                    "format's values (id, label, converter with command and args, input, output_extension, "
                    "quantizations, default_quantization, runtime_libraries, board_paths, sdk, vendor_files, "
                    "quantize_on: cpu or gpu, gpu_memory: model or layer) from the probe and the vendor's "
                    "documentation; empty: GGUF")

        b.text("dependencies", "gui.field.wizard.dependencies", self.dependencies_edit, page=3,
               hint="YAML list of what the SDK and toolchain need (name, version, kind: system_package, pip_package, "
                    "vendor_file, base_image or board_driver, origin, source, url, sha256, check, redistributable, "
                    "note); a system package becomes a pinned apt package and a pip package a hash-checked wheel of "
                    "the build image, a vendor file waits for the person's licence acceptance; empty: none")

        def person_only():
            return "only the person decides what a module shares"
        b.check("attach_knowledge", "gui.field.wizard.attach_knowledge", self.chk_knowledge, page=4,
                read_only=person_only)
        b.check("export", "gui.field.wizard.export", self.chk_export, page=4, read_only=person_only)

        def show():
            self.show()
            self.raise_()
            self.activateWindow()

        form = b.finish(self, show=show, pages=QWizardPages(self), is_open=self.isVisible)
        form.actions["deep_ingest"] = lambda: QTimer.singleShot(0, self.run_deep_ingest)
        b.close_with(self)
        registry = getattr(self.framework_manager, "tool_registry", None)
        for page_id in self.pageIds()[1:]:   # the banner of what Ditto filled, with its Undo, on every page
            if page_id == self.edit_id:   # the edit step has the banner of its own form
                continue
            layout = self.page(page_id).layout()
            if layout is not None:
                layout.addWidget(b.banner(self.page(page_id), audit=person_audit(registry)))
        b.refresh()
        self.gui_binding = b
        return form

    def create_intro_page(self):
        page = QWizardPage()
        page.setTitle(ui_text("wiz.intro.title"))
        page.setSubTitle(ui_text("wiz.intro.text"))
        
        layout = QVBoxLayout()
        
        # --- Import Section ---
        import_group = QGroupBox(ui_text("wiz.grp.import"))
        import_layout = QVBoxLayout()
        
        # Ditto Avatar & Info
        header_layout = QHBoxLayout()
        
        # Init Avatar (Default State)
        self._set_avatar_state("default")
        header_layout.addWidget(self.avatar_container)
        
        # Info Text
        info_lbl = QLabel(ui_text("bld.wizard.ai_info"))
        info_lbl.setWordWrap(True)
        header_layout.addWidget(info_lbl)
        header_layout.addStretch()
        
        import_layout.addLayout(header_layout)

        # Buttons Row 1: Imports
        hbox_btns = QHBoxLayout()
        
        # Button 1: Standard Import (Hardcoded Logic)
        self.btn_import_std = QPushButton(ui_text("wiz.btn.import_std"))
        self.btn_import_std.clicked.connect(self.run_standard_import)
        self.btn_import_std.setMinimumHeight(40)
        hbox_btns.addWidget(self.btn_import_std)
        
        # Button 2: AI Import (Ditto)
        self.btn_import_ai = QPushButton(ui_text("wiz.btn.import_ai"))
        self.btn_import_ai.clicked.connect(self.run_ai_analysis)
        self.btn_import_ai.setStyleSheet("background-color: #6a0dad; color: white; font-weight: bold;")
        self.btn_import_ai.setMinimumHeight(40)
        hbox_btns.addWidget(self.btn_import_ai)
        
        import_layout.addLayout(hbox_btns)
        # Ditto's switch for the wizard (gui/ditto_switch.py): follows the main switch, can turn Ditto off here alone;
        # hidden while Ditto is not set up (then Ditto's buttons offer the setup as before)
        from orchestrator.gui.ditto_switch import SwitchBox
        self.chk_ditto = SwitchBox(lambda: self.framework_manager, "wizard")
        self.chk_ditto.applied.connect(self._apply_ditto_switch)
        import_layout.addWidget(self.chk_ditto)
        
        # Buttons Row 2: Knowledge Ingest (v1.6.0)
        hbox_know = QHBoxLayout()
        self.btn_deep_ingest = QPushButton(ui_text("bld.wizard.ingest_button"))
        self.btn_deep_ingest.setToolTip(ui_text("bld.wizard.ingest_tip"))
        self.btn_deep_ingest.clicked.connect(self.run_deep_ingest)
        hbox_know.addWidget(self.btn_deep_ingest)
        self.btn_stop_crawl = QPushButton(ui_text("crawl.btn.stop"))
        self.btn_stop_crawl.setToolTip(ui_text("bld.wizard.stop_tip"))
        self.btn_stop_crawl.setAccessibleName(ui_text("bld.wizard.stop_name"))
        self.btn_stop_crawl.clicked.connect(self.stop_deep_ingest)
        self.btn_stop_crawl.setVisible(False)
        hbox_know.addWidget(self.btn_stop_crawl)
        
        hbox_know.addStretch()
        
        # AI Config Button
        self.btn_configure_ai = QPushButton(ui_text("wiz.btn.config_ai"))
        self.btn_configure_ai.clicked.connect(self.configure_ai)
        hbox_know.addWidget(self.btn_configure_ai)
        
        import_layout.addLayout(hbox_know)

        # Provider and model for this one analysis (`llm-cli module generate-ai --provider --model`): Ditto runs on
        # them through DittoManager.for_run, so the saved AI settings stay unchanged.
        hbox_run = QHBoxLayout()
        hbox_run.addWidget(QLabel(ui_text("bld.wizard.run_label")))
        self.combo_run_provider = QComboBox()
        self.combo_run_provider.setObjectName("combo_wizard_run_provider")
        self.combo_run_provider.setToolTip(plain_tooltip(ui_text("bld.wizard.run_tip")))
        self.combo_run_model = QComboBox()
        self.combo_run_model.setObjectName("combo_wizard_run_model")
        self.combo_run_model.setEditable(True)
        self.combo_run_model.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        editable_field(self.combo_run_model).setPlaceholderText(ui_text("bld.wizard.run_model_hint"))
        self.combo_run_model.setToolTip(plain_tooltip(ui_text("bld.wizard.run_tip")))
        self.combo_run_provider.currentIndexChanged.connect(lambda _i: self._fill_run_models())
        hbox_run.addWidget(self.combo_run_provider, 1)
        hbox_run.addWidget(self.combo_run_model, 1)
        import_layout.addLayout(hbox_run)
        self._fill_run_providers()

        # Progress & Status Area
        self.status_label = QLabel(ui_text("wiz.status.waiting"))
        self.status_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.status_label.setTextFormat(Qt.TextFormat.PlainText)  # shows crawled URLs
        self.status_label.setWordWrap(True)
        import_layout.addWidget(self.status_label)
        
        self.ai_progress = QProgressBar()
        self.ai_progress.setRange(0, 0) 
        self.ai_progress.setVisible(False)
        import_layout.addWidget(self.ai_progress)
        
        # Crawler Log (New v1.6.0)
        self.crawl_log = QPlainTextEdit()
        self.crawl_log.setReadOnly(True)
        self.crawl_log.setMaximumHeight(100)
        self.crawl_log.setVisible(False)
        self.crawl_log.setStyleSheet("background-color: #222; color: #0f0; font-family: Consolas;")
        import_layout.addWidget(self.crawl_log)

        import_group.setLayout(import_layout)
        layout.addWidget(import_group)
        
        # --- Manual Section ---
        layout.addSpacing(20)
        layout.addWidget(QLabel(ui_text("wiz.lbl.manual")))
        
        page.setLayout(layout)
        return page

    def _set_avatar_state(self, state: str):
        """
        Switches the Avatar Widget based on state.
        """
        if not self.assets_dir: return
        
        # Cleanup current widget
        while self.avatar_container.count():
            widget = self.avatar_container.widget(0)
            if widget is None:
                break
            if isinstance(widget, SpriteAnimationWidget):
                widget.stop()
            self.avatar_container.removeWidget(widget)
            widget.deleteLater()

        mapping = {
            "default": ("ditto.png", False, 1),
            "think": ("ditto_think.png", True, 4),
            "read": ("ditto_read.png", True, 6),
            "success": ("ditto_success.png", False, 1),
            "fail": ("ditto_fail.png", False, 1)
        }
        
        config = mapping.get(state, mapping["default"])
        filename, is_sprite, frames = config
        path = self.assets_dir / filename
        
        # Fallback check
        if not path.exists():
            path_jpg = path.with_suffix(".jpg")
            if path_jpg.exists(): path = path_jpg
        
        if not path.exists():
            lbl = QLabel("Ditto")
            lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.avatar_container.addWidget(lbl)
            return

        if is_sprite:
            widget = SpriteAnimationWidget(str(path), frame_count=frames, interval=200)
            widget.start()
            self.avatar_container.addWidget(widget)
        else:
            lbl = QLabel()
            lbl.setPixmap(QPixmap(str(path)).scaled(100, 100, Qt.AspectRatioMode.KeepAspectRatio,
                                                    Qt.TransformationMode.SmoothTransformation))
            lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.avatar_container.addWidget(lbl)

    def create_hardware_page(self):
        page = QWizardPage()
        page.setTitle(ui_text("wiz.page.hardware"))
        page.setSubTitle(ui_text("wiz.page.hardware.sub"))
        layout = QFormLayout()
        
        self.name_edit = QLineEdit()
        self.name_edit.setPlaceholderText(ui_text("bld.wizard.name_hint"))
        layout.addRow(ui_text("wiz.lbl.name"), self.name_edit)
        
        self.arch_combo = QComboBox()
        self.arch_combo.addItems(["aarch64", "x86_64", "armv7l", "riscv64"])
        layout.addRow(ui_text("wiz.lbl.arch"), self.arch_combo)
        
        self.sdk_edit = QLineEdit()
        self.sdk_edit.setPlaceholderText(ui_text("bld.wizard.sdk_hint"))
        layout.addRow(ui_text("wiz.lbl.sdk"), self.sdk_edit)

        # The module's description (`llm-cli module create` asks for it); empty: "Target for <name>"
        self.desc_edit = QLineEdit()
        self.desc_edit.setObjectName("edit_wizard_description")
        layout.addRow(ui_text("bld.wizard.description"), self.desc_edit)
        self.name_edit.textChanged.connect(lambda _text: self._update_description_hint())
        self._update_description_hint()
        
        # Auto-Detect Button
        self.detect_cb = QCheckBox(ui_text("bld.wizard.autofill"))
        self.detect_cb.stateChanged.connect(self.load_probe_data)
        layout.addRow("", self.detect_cb)
        self.status_lbl = QLabel("")
        layout.addRow("", self.status_lbl)

        page.setLayout(layout)
        page.registerField("name*", self.name_edit)
        return page

    def _update_description_hint(self):
        """Empty means "Target for <name>" (the CLI's default). A module made from Ditto's proposal gets the
        framework's own description (untested, with Ditto's guesses), so the field is read-only then."""
        if not hasattr(self, "desc_edit"):
            return
        ai = bool(self.ai_proposal)
        self.desc_edit.setReadOnly(ai)
        if ai:
            self.desc_edit.clear()
            self.desc_edit.setPlaceholderText(ui_text("bld.wizard.description_ai"))
        else:
            self.desc_edit.setPlaceholderText(ui_text("bld.wizard.description_hint",
                                                      name=self.name_edit.text().strip() or "..."))

    def description(self) -> str:
        """The description the person typed, or the CLI's default "Target for <name>"."""
        return self.desc_edit.text().strip() or f"Target for {self.name_edit.text()}"

    def person_description(self) -> str:
        """What the person typed into Description ("" for none); a module an AI helped with keeps it in front of the
        framework's untested note."""
        return "" if self.ai_proposal else self.desc_edit.text().strip()

    # --- provider and model for this one analysis ---

    def _fill_run_providers(self):
        """"(AI settings)" first, then every provider of Ditto's catalog (none without Ditto)."""
        current = self.combo_run_provider.currentData()
        self.combo_run_provider.blockSignals(True)
        self.combo_run_provider.clear()
        self.combo_run_provider.addItem(ui_text("bld.wizard.run_saved"), None)
        ditto = self._ditto()
        try:
            providers = ditto.client.catalog.providers if ditto is not None else {}
        except Exception:  # noqa: BLE001 - no catalog: only the AI settings
            providers = {}
        for pid, preset in providers.items():
            self.combo_run_provider.addItem(f"{getattr(preset, 'label', pid)} ({pid})", pid)
        index = self.combo_run_provider.findData(current)
        self.combo_run_provider.setCurrentIndex(index if index >= 0 else 0)
        self.combo_run_provider.blockSignals(False)
        self._run_providers_for = ditto
        self._fill_run_models()

    def _fill_run_models(self):
        """The chosen provider's suggested models; the field stays free text (empty: the AI settings' model)."""
        typed = self.combo_run_model.currentText()
        self.combo_run_model.clear()
        ditto, pid = self._ditto(), self.combo_run_provider.currentData()
        try:
            preset = ditto.client.catalog.get(pid) if ditto is not None and pid else None
        except Exception:  # noqa: BLE001
            preset = None
        for model in getattr(preset, "suggested_models", None) or []:
            self.combo_run_model.addItem(str(model))
        self.combo_run_model.setEditText(typed)

    def run_choice(self):
        """(provider, model) chosen for this analysis; None for each left at the AI settings."""
        return self.combo_run_provider.currentData() or None, self.combo_run_model.currentText().strip() or None

    def showEvent(self, event):
        if getattr(self, "_run_providers_for", None) is not self._ditto():   # the framework came after the pages
            self._fill_run_providers()
        self.chk_ditto.refresh()   # the switch of the framework that may have come after the pages
        super().showEvent(event)

    def load_probe_data(self):
        if not self.detect_cb.isChecked(): return
        
        # The Builder tab's local probe (in the probe folder), else the file `llm-cli scan` writes by default
        probe_file = Path("target_hardware_config.txt")
        if self.framework_manager is not None:
            from orchestrator.gui.builder_tab import LOCAL_PROBE_FILE, probe_result_dir
            local_probe = probe_result_dir(self.framework_manager) / LOCAL_PROBE_FILE
            if local_probe.exists():
                probe_file = local_probe

        if probe_file.exists():
            try:
                data = {}
                with open(probe_file, 'r', encoding='utf-8', errors='ignore') as f:
                    for line in f:
                        if "=" in line and not line.startswith("#"):
                            k, v = line.strip().split("=", 1)
                            data[k.strip()] = v.strip()
                
                # Auto-fill
                from orchestrator.Core.module_generator import probe_module_name
                if any(data.get(k) for k in ("BOARD_MODEL", "SOC_MODEL", "CPU_MODEL")):
                    self.name_edit.setText(probe_module_name(data, [self.targets_dir, *self.other_roots]))
                if "ARCH" in data:
                    # Probe files of schema 2 write arm64/armv7 (schema 1 wrote uname -m: aarch64/armv7l).
                    arch = {"arm64": "aarch64", "armv7": "armv7l"}.get(data["ARCH"], data["ARCH"])
                    idx = self.arch_combo.findText(arch)
                    if idx >= 0: self.arch_combo.setCurrentIndex(idx)
                    
                self.status_lbl.setText(ui_text("bld.wizard.autofill_done"))
            except Exception as e:
                self.status_lbl.setText(ui_text("bld.wizard.autofill_failed", reason=error_text(e)))
        else:
            self.status_lbl.setText(ui_text("bld.wizard.autofill_missing"))

    def create_docker_page(self):
        page = QWizardPage()
        page.setTitle(ui_text("wiz.page.docker"))
        page.setSubTitle(ui_text("wiz.page.docker.sub"))
        layout = QVBoxLayout()
        
        self.os_group = QButtonGroup(page)
        self.rad_debian = QRadioButton(ui_text("wiz.rad.debian"))
        self.rad_ubuntu = QRadioButton(ui_text("wiz.rad.ubuntu"))
        self.rad_custom = QRadioButton(ui_text("wiz.rad.custom"))
        self.rad_debian.setChecked(True)
        
        self.os_group.addButton(self.rad_debian)
        self.os_group.addButton(self.rad_ubuntu)
        self.os_group.addButton(self.rad_custom)
        
        layout.addWidget(QLabel(ui_text("wiz.lbl.base_os")))
        layout.addWidget(self.rad_debian)
        layout.addWidget(self.rad_ubuntu)
        layout.addWidget(self.rad_custom)
        
        self.custom_os_edit = QLineEdit()
        self.custom_os_edit.setPlaceholderText(ui_text("bld.wizard.custom_image_hint"))
        self.custom_os_edit.setEnabled(False)
        self.rad_custom.toggled.connect(lambda: self.custom_os_edit.setEnabled(self.rad_custom.isChecked()))
        layout.addWidget(self.custom_os_edit)
        
        layout.addWidget(QLabel(ui_text("wiz.lbl.packages")))
        self.packages_edit = QLineEdit()
        self.packages_edit.setText(DEFAULT_PACKAGES)
        layout.addWidget(self.packages_edit)
        
        page.setLayout(layout)
        return page

    def create_flags_page(self):
        page = QWizardPage()
        page.setTitle(ui_text("wiz.page.flags"))
        page.setSubTitle(ui_text("wiz.page.flags.sub"))
        layout = QFormLayout()
        
        self.cpu_flags = QLineEdit()
        self.cpu_flags.setPlaceholderText("-mcpu=cortex-a76 -mtune=cortex-a76")
        layout.addRow(ui_text("wiz.lbl.cpu_flags"), self.cpu_flags)
        
        self.cmake_flags = QLineEdit()
        self.cmake_flags.setPlaceholderText("-DGGML_CUDA=ON")
        layout.addRow(ui_text("wiz.lbl.cmake_flags"), self.cmake_flags)
        flags_note = QLabel(ui_text("bld.wizard.flags_note"))
        flags_note.setWordWrap(True)
        layout.addRow(flags_note)
        
        # Shell code that ends up in the generated build scripts: always visible and editable for review.
        mono = "font-family: Consolas, Monospace;"
        self.quant_logic = QTextEdit()
        self.quant_logic.setStyleSheet(mono)
        self.quant_logic.setPlaceholderText(ui_text("bld.wizard.quant_hint"))
        layout.addRow(ui_text("bld.wizard.quant_label"), self.quant_logic)

        self.setup_commands = QTextEdit()
        self.setup_commands.setStyleSheet(mono)
        self.setup_commands.setPlaceholderText(ui_text("bld.wizard.setup_hint"))
        layout.addRow(ui_text("bld.wizard.setup_label"), self.setup_commands)

        # The output formats: the general template's variables (orchestrator/schemas/target_template.py), a form per
        # value generated from the schema (gui/format_form.py) over the YAML, which stays as the advanced view; the
        # template's stages call the declared converter, so no stage code is typed here
        self.formats_edit = QTextEdit()
        self.formats_edit.setAcceptRichText(False)
        self.formats_edit.setStyleSheet(mono)
        self.formats_edit.setPlaceholderText(ui_text("bld.wizard.formats_hint"))
        from orchestrator.gui.format_form import FormatsForm
        self.formats_form = FormatsForm(self.formats_edit)
        self.formats_form.personEdited.connect(self._formats_person_edited)
        # this computer's largest model per format, checked again a moment after the formats change
        self._capacity_timer = QTimer(self)
        self._capacity_timer.setSingleShot(True)
        self._capacity_timer.setInterval(CAPACITY_DELAY_MS)
        self._capacity_timer.timeout.connect(self.refresh_capacity)
        self.formats_edit.textChanged.connect(self._capacity_timer.start)
        self.formats_form.probeRequested.connect(self.probe_this_computer)
        self.btn_formats_propose = QPushButton(ui_text("bld.wizard.formats_propose"))
        self.btn_formats_propose.setObjectName("btn_wizard_formats_propose")
        self.btn_formats_propose.setToolTip(ui_text("bld.wizard.formats_propose_tip"))
        self.btn_formats_propose.setAutoDefault(False)
        self.btn_formats_propose.clicked.connect(lambda *_a: self.propose_formats())
        self.format_proposal = None   # Ditto's proposal of the format values the form shows (None: none)
        self.dependency_proposal = None   # Ditto's proposal of the dependency entries (None: none)
        layout.addRow(ui_text("bld.wizard.formats_label"), self.btn_formats_propose)
        layout.addRow(self.formats_form)
        # What the SDK and toolchain need, as data (Core/target_dependencies.py): YAML, one entry per dependency
        self.dependencies_edit = QTextEdit()
        self.dependencies_edit.setAcceptRichText(False)
        self.dependencies_edit.setStyleSheet(mono)
        self.dependencies_edit.setPlaceholderText(ui_text("bld.wizard.dependencies_hint"))
        layout.addRow(ui_text("bld.wizard.dependencies_label"), self.dependencies_edit)
        self.btn_dependencies_propose = QPushButton(ui_text("bld.wizard.dependencies_propose"))
        self.btn_dependencies_propose.setObjectName("btn_wizard_dependencies_propose")
        self.btn_dependencies_propose.setToolTip(ui_text("bld.wizard.dependencies_propose_tip"))
        self.btn_dependencies_propose.setAutoDefault(False)
        self.btn_dependencies_propose.clicked.connect(lambda *_a: self.propose_dependencies())
        layout.addRow("", self.btn_dependencies_propose)
        
        page.setLayout(layout)
        return page

    def create_summary_page(self):
        page = self.summary_page = SummaryPage(self._crawl_running, self._leave_summary)
        page.setTitle(ui_text("wiz.page.summary"))
        page.setSubTitle(ui_text("wiz.page.summary.sub"))
        layout = QVBoxLayout()
        
        self.summary_text = QTextEdit()
        self.summary_text.setReadOnly(True)
        self.summary_text.setStyleSheet("font-family: Consolas, Monospace;")
        layout.addWidget(self.summary_text)
        # Both off by default: nothing of the knowledge base goes into the module, nothing is shared.
        self.chk_knowledge = QCheckBox(ui_text("bld.wizard.attach"))
        self.chk_knowledge.setToolTip(ui_text("bld.wizard.attach_tip"))
        layout.addWidget(self.chk_knowledge)
        self.chk_export = QCheckBox(ui_text("bld.wizard.export"))
        layout.addWidget(self.chk_export)
        self.lbl_crawl_running = QLabel(ui_text("crawl.finish_waits"))
        self.lbl_crawl_running.setWordWrap(True)
        self.lbl_crawl_running.setVisible(False)
        layout.addWidget(self.lbl_crawl_running)

        page.setLayout(layout)
        return page

    def create_edit_page(self):
        from orchestrator.gui.module_edit import ModuleEditPanel
        page = self.edit_page = ModuleEditPage(self._crawl_running, self._stage_module)
        page.setTitle(ui_text("bld.edit.page"))
        page.setSubTitle(ui_text("bld.edit.page.sub"))
        layout = QVBoxLayout()
        self.edit_panel = ModuleEditPanel(page, registry=getattr(self.framework_manager, "tool_registry", None),
                                          framework=self.framework_manager)
        layout.addWidget(self.edit_panel)
        page.setLayout(layout)
        return page

    def initializePage(self, page_id):
        if page_id == getattr(self, "summary_id", None):
            self.update_summary()
        super().initializePage(page_id)

    def update_summary(self):
        if self.rad_debian.isChecked(): base_os = "debian:bookworm-slim"
        elif self.rad_ubuntu.isChecked(): base_os = "ubuntu:22.04"
        else: base_os = self.custom_os_edit.text()
        
        summary = ui_text("bld.wizard.summary", name=self.name_edit.text(), arch=self.arch_combo.currentText(),
                          sdk=self.sdk_edit.text(), base=base_os, packages=self.packages_edit.text(),
                          cpu=self.cpu_flags.text(), cmake=self.cmake_flags.text(),
                          quant=self.quant_logic.toPlainText() or ui_text("bld.wizard.default"),
                          setup=self.setup_commands.toPlainText() or ui_text("bld.wizard.none"))
        formats = self._formats_summary()
        if formats:
            summary += "\n" + ui_text("bld.wizard.summary_formats", formats=formats)
        self.summary_text.setPlainText(summary)   # shell code and AI text: never rich text
        self.chk_knowledge.setEnabled(bool(self.crawled_roots))
        if not self.crawled_roots:
            self.chk_knowledge.setChecked(False)

    def _formats_summary(self) -> str:
        """The declared formats in one line for the summary (the checks' reasons when they fail; empty: none)."""
        from orchestrator.Core.module_generator import format_fact_lines, format_problems, parse_formats
        text = self.formats_edit.toPlainText()
        if not text.strip():
            return ""
        try:
            _values, problems = format_problems(parse_formats(text))
        except ValueError as e:
            problems = [error_text(e)]
        if problems:
            return lines_text(problems, by="; ")
        return "\n  " + lines_text(format_fact_lines({"formats": text}), by="\n  ")

    # --- DEEP INGEST LOGIC (v1.6.0) ---
    def run_deep_ingest(self):
        """Starts the Deep Ingest Process."""
        if not self.framework_manager:
            QMessageBox.critical(self, ui_text("status.error"), ui_text("bld.wizard.no_framework"))
            return

        cfg = self.framework_manager.config
        lang = current_language()

        def speak(text: str):
            announce(text, lang=lang, config=cfg)

        # before the first crawl, again when its text changes; audited, since AI clients may crawl only after it. It
        # comes before the knowledge base check: the notice is information, readable also while the base is off
        # (and any time from Tools > Deep Ingest Notice...).
        show_crawl_notice_once(self, cfg, announcer=speak,
                               registry=getattr(self.framework_manager, "tool_registry", None))

        # Offline mode reaches only the person's own network: the person's crawl reads only sites there (round 26
        # Q5; every redirect and link checked again, never a cloud metadata service). Said once before the address
        # question; an AI's crawl_docs_site stays refused in offline mode.
        from orchestrator.utils.locality import offline_mode
        if offline_mode(cfg):
            QMessageBox.information(self, ui_text("net.crawl.title", lang), ui_text("net.crawl.offline", lang))

        rag = self.framework_manager.get_component("rag_manager")
        if not rag:
            QMessageBox.critical(self, ui_text("status.error"), ui_text("bld.wizard.no_rag"))
            return

        # Show Input Dialog
        if not URLInputDialog:
             QMessageBox.critical(self, ui_text("status.error"), ui_text("bld.wizard.no_dialog"))
             return

        history = input_history.for_config(cfg)
        links = self.documentation_links()   # filled in for the person to check (N10)
        dlg = URLInputDialog(self, recent=history.get("url") if history else (), config=cfg,
                             **({"suggested": links} if links else {}))
        if dlg.exec() == QDialog.DialogCode.Accepted:
            urls = dlg.get_urls()
            options = dlg.get_options()

            if not urls:
                return
            if history:
                history.add("url", *urls)

            self._set_avatar_state("read")
            self.crawl_log.setVisible(True)
            self.crawl_log.clear()
            self.crawled_roots.update(urls)
            self.crawl_log.appendPlainText(ui_text("bld.wizard.crawl_start", n=len(urls)))
            self.btn_deep_ingest.setEnabled(False)
            self.btn_stop_crawl.setEnabled(True)
            self.btn_stop_crawl.setVisible(True)
            self.ai_progress.setRange(0, 1)  # "page N of M" replaces the endless spinner
            self.ai_progress.setValue(0)
            self.ai_progress.setVisible(True)
            self.status_label.setText(ui_text("crawl.progress.start", lang))

            # Start Worker
            topic = dlg.get_topic() if hasattr(dlg, "get_topic") else ""
            self.crawl_worker = CrawlWorker(rag, urls, options, announcer=speak, lang=lang, topic=topic)
            self.crawl_worker.progress.connect(self.on_crawl_progress)
            self.crawl_worker.page.connect(self.on_crawl_page)
            self.crawl_worker.done.connect(self.on_crawl_done)
            self.crawl_worker.error.connect(self.on_crawl_error)
            self.crawl_worker.finished.connect(self._crawl_state_changed)
            self.crawl_worker.start()
            self._crawl_state_changed()

    def documentation_links(self) -> List[str]:
        """The source catalogue's documentation links for this hardware (the probe's vendor, the SDK typed on the
        hardware page), offered in the Deep Ingest window; the person checks them and starts the crawl (N10)."""
        from orchestrator.Core.doc_sources import links_for
        try:
            return [link.url for link in links_for(self._target_profile(), self.sdk_edit.text())]
        except Exception:  # noqa: BLE001 - no links: the window opens empty, as before
            return []

    def _crawl_running(self) -> bool:
        return self.crawl_worker is not None and self.crawl_worker.isRunning()

    def _crawl_state_changed(self):
        """Finish waits for a running crawl (SummaryPage.isComplete); the summary page says why."""
        self.lbl_crawl_running.setVisible(self._crawl_running())
        self.summary_page.completeChanged.emit()
        self.edit_page.completeChanged.emit()

    def stop_deep_ingest(self):
        """Stop button: the crawl ends, abandoning a page that is still arriving, and keeps what is stored."""
        if self.crawl_worker is not None and self.crawl_worker.isRunning():
            self.crawl_worker.stop()
            self.btn_stop_crawl.setEnabled(False)
            self.status_label.setText(ui_text("crawl.stopping"))
            self.on_crawl_progress(ui_text("crawl.stopping"))

    def on_crawl_progress(self, msg):
        self.crawl_log.appendPlainText(msg)
        self.crawl_log.verticalScrollBar().setValue(self.crawl_log.verticalScrollBar().maximum())

    def on_crawl_page(self, number: int, maximum: int, url: str):
        self.ai_progress.setRange(0, max(maximum, 1))
        self.ai_progress.setValue(min(number, maximum))
        shown = visible(url)
        shown = shown if len(shown) <= 120 else shown[:117] + "..."
        self.status_label.setText(ui_text("crawl.progress.page", n=number, m=maximum, url=shown))

    def _crawl_controls_idle(self):
        self.btn_deep_ingest.setEnabled(True)
        self.btn_stop_crawl.setVisible(False)
        self.ai_progress.setVisible(False)

    def on_crawl_done(self, outcome: str, msg: str):
        self._set_avatar_state("fail" if outcome == "failure" else "success")
        self._crawl_controls_idle()
        self.status_label.setText(msg)
        icon = {"success": "✅", "partial": "⚠️"}.get(outcome, "❌")
        self.crawl_log.appendPlainText(f"\n{icon} {msg}")
        no_room = getattr(self.crawl_worker, "no_room", "")
        if no_room:  # the snapshot taken first did not fit: the person's list to delete or export snapshots
            from orchestrator.gui.knowledge_snapshots_window import offer_snapshot_list
            self.crawl_log.appendPlainText(no_room)
            offer_snapshot_list(self, self.framework_manager, no_room)
            return
        show = {"success": QMessageBox.information, "partial": QMessageBox.warning}.get(outcome, QMessageBox.critical)
        show(self, "Deep Ingest", msg)  # the message and the kind of box tell the outcome

    def on_crawl_error(self, err):
        self._set_avatar_state("fail")
        self._crawl_controls_idle()
        self.crawl_log.appendPlainText("\n" + ui_text("bld.wizard.crawl_error", reason=err))
        QMessageBox.critical(self, ui_text("bld.wizard.crawl_error_title"), str(err))

    def done(self, result):
        """Closing the wizard stops a running crawl (a page still arriving is abandoned). It closes once a page
        that is being written is stored (without blocking the GUI), so the knowledge base is never shut down in the
        middle of a write. A digest lookup still running is dropped: nothing is asked or saved after the window
        closed."""
        self._pin_request = None
        worker = self.crawl_worker
        if worker is not None and worker.isRunning():
            if self._close_result is None:
                worker.finished.connect(self._close_after_crawl)
            self._close_result = result
            self.stop_deep_ingest()
            return
        self._discard_staging()   # a module that was not saved leaves nothing behind
        super().done(result)

    def _close_after_crawl(self):
        result, self._close_result = self._close_result, None
        if result is not None:
            self.done(result)

    # --- STANDARD IMPORT LOGIC (Rule Based) ---

    def run_standard_import(self):
        path, _ = QFileDialog.getOpenFileName(self, ui_text("menu.import_profile"), "",
                                              ui_text("builder.import.filter"))
        if not path: return
        self.import_probe_file(path)

    def import_probe_file(self, path):
        """The rule-based import of a probe file (also from the Builder's offer when no target fits a probe)."""
        self.probe_path = path
        self._store_probe(path)

        self.status_label.setText(ui_text("bld.wizard.parsing"))
        
        try:
            config = {}
            with open(path, 'r', encoding='utf-8', errors='ignore') as f:
                for line in f:
                    line = line.strip()
                    if not line or line.startswith("#"): continue
                    if "=" in line:
                        key, val = line.split("=", 1)
                        config[key.strip()] = val.strip()
            
            if not config:
                raise ValueError(ui_text("bld.wizard.probe_empty"))

            # 1. Architecture Detection
            arch_map = {
                "aarch64": "aarch64", "arm64": "aarch64", 
                "x86_64": "x86_64", "amd64": "x86_64",
                "armv7l": "armv7l", "armv7": "armv7l", "riscv64": "riscv64"
            }
            detected_arch = config.get("Architecture", "").lower()
            if not detected_arch:
                 detected_arch = config.get("ARCH", "").lower() # Fallback for new probe script
                 
            if detected_arch in arch_map:
                self.arch_combo.setCurrentText(arch_map[detected_arch])
            
            # 2. Name and SDK from the probe (the same rules as `llm-cli module create --probe`): the board's name,
            # else its SoC or CPU, unique among the targets; the SDK from the accelerator keys of the current schema
            from orchestrator.Core.module_generator import probe_module_name, probe_sdk
            sdk = probe_sdk(config)
            self.sdk_edit.setText(sdk)
            self.name_edit.setText(probe_module_name(config, [self.targets_dir, *self.other_roots]))
            
            # 3. Docker Base Image Logic. CUDA targets get the GPU template, which provisions CUDA from NVIDIA's
            # pinned redist archives; a prebuilt nvidia/cuda image is only an explicit opt-in pinned by digest.
            if sdk == "CUDA":
                self.rad_ubuntu.setChecked(True)
            elif sdk == "OpenVINO":
                self.rad_ubuntu.setChecked(True) 
            else:
                self.rad_debian.setChecked(True) 

            # 4. No flags are proposed: the build recipe plans the CPU's flags and llama.cpp's options from the
            # board's probe in the config stage, after the module's own, so a proposal here would only repeat or
            # contradict it. The fields stay for flags the person adds.
            self.cpu_flags.clear()
            self.cmake_flags.clear()
            if self.ai_proposal:
                # Ditto's values the probe does not set go too: none of them may end up in a module saved as the
                # person's (unmarked, not audited)
                self.packages_edit.setText(DEFAULT_PACKAGES)
                self.setup_commands.setPlainText("")
                self.quant_logic.setPlainText("")
                self.custom_os_edit.clear()

            self.ai_proposal = None  # the fields now come from the probe, not from Ditto
            self._update_description_hint()
            self._set_avatar_state("success")
            self.status_label.setText(ui_text("msg.import_success"))
            note = getattr(self, "pairing_note", "")   # what became of a probe kit's pairing block
            QMessageBox.information(self, ui_text("msg.import_success"),
                                    ui_text("bld.wizard.probe_loaded", arch=detected_arch, sdk=sdk)
                                    + (f"\n\n{note}" if note else ""))
            self.next()
            
        except Exception as e:
            self._set_avatar_state("fail")
            self.status_label.setText(ui_text("status.error"))
            QMessageBox.critical(self, ui_text("status.error"),
                                 ui_text("bld.wizard.probe_failed", reason=error_text(e)))

    # --- AI LOGIC (Ditto) ---

    def configure_ai(self):
        if not AIConfigurationDialog:
             QMessageBox.critical(self, ui_text("status.error"), ui_text("bld.wizard.no_dialog"))
             return
             
        dialog = AIConfigurationDialog(self.framework_manager, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.ai_config = dialog.get_config()
            self._enable_ditto_button(self.btn_import_ai)
            self.status_label.setText(f"{ui_text('msg.ai_ready')}: {self.ai_config.get('provider')}")

    def _store_probe(self, path):
        """Copies the chosen probe file, validated and without its host name, into the probe store, so AI clients and
        Ditto can name the board's probe by its id (design T5); a file that is no probe the framework reads stays a
        file the AI analysis reads. The one import path of a probe file (runtime/scan_steps.import_probe, as the
        Builder tab's Import from File and `llmcf scan --import`): a probe kit's pairing block pairs here too, through
        the person's channel (gui) and the audit log; what became of it is kept in `pairing_note` (the person's
        language) and shown with the import's result."""
        self.pairing_note = ""
        try:
            from orchestrator.runtime.device.person_steps import device_audit
            from orchestrator.runtime.probe_service import HardwareProbes
            from orchestrator.runtime.scan_steps import import_probe
            framework = self.framework_manager
            probes = HardwareProbes.for_framework(framework)
            home = probes.store.state_dir
            imported = import_probe(probes, Path(path), None, None, via="gui", actor="gui",
                                    audit=lambda: device_audit(framework, home))
            self.probe_id = imported.probe_id
            self.pairing_note = imported.pairing.text()
        except Exception as e:  # noqa: BLE001 - not a probe file the framework reads: the AI analysis reads the file
            self.probe_id = None
            text = getattr(e, "text", None)   # PairedButNotStored: the board IS paired, only its data is missing
            self.pairing_note = text() if callable(text) else ""
        return self.probe_id

    def _target_profile(self):
        """The imported probe file as a hardware profile of the target (None without one, or when it is not a probe
        profile): the module's runtime: block is the build recipe's plan from it."""
        if not self.probe_path:
            return None
        from orchestrator.runtime.profile import ProfileError, read_profile
        try:
            return read_profile(Path(self.probe_path))
        except (ProfileError, OSError, ValueError):
            return None

    def _ditto(self):
        return getattr(self.framework_manager, "ditto_manager", None) if self.framework_manager else None

    # --- Ditto's switch (gui/ditto_switch.py) ---------------------------------------------------------------------

    def _ditto_off(self) -> str:
        """Why Ditto does not act in the wizard now ("" when it may): its switch or the main switch is off."""
        from orchestrator.gui.ditto_switch import off_reason
        return off_reason(self.framework_manager, "wizard")

    def _ditto_buttons(self):
        """(button, busy) of every button that asks Ditto: busy while its own request runs."""
        return ((self.btn_import_ai, self.ai_progress.isVisible()),
                (self.btn_formats_propose, getattr(self, "_formats_request", None) is not None),
                (self.btn_dependencies_propose, getattr(self, "_dependencies_request", None) is not None))

    def _apply_ditto_switch(self) -> None:
        """Ditto's buttons follow the switch: off, they are disabled and their tip says why."""
        off = self._ditto_off()
        for button, busy in self._ditto_buttons():
            if button.property("ditto_tip") is None:
                button.setProperty("ditto_tip", button.toolTip())
            button.setEnabled(not off and not busy)
            button.setToolTip(off or str(button.property("ditto_tip") or ""))

    def _enable_ditto_button(self, button) -> None:
        """A request of Ditto's ended: its button comes back, unless Ditto is switched off meanwhile."""
        button.setEnabled(not self._ditto_off())

    def _ditto_refused(self) -> bool:
        """Ditto is switched off here: the reason is shown and nothing is asked."""
        off = self._ditto_off()
        if off:
            self._run_problem(off)
        return bool(off)

    def _run_problem(self, text: str):
        box = QMessageBox(QMessageBox.Icon.Critical, ui_text("bld.wizard.ai_error_title"), text,
                          QMessageBox.StandardButton.Ok, self)
        box.setTextFormat(Qt.TextFormat.PlainText)
        box.exec()

    def run_ai_analysis(self):
        if self._ditto_refused():
            return
        ditto = self._ditto()
        if ditto is None:
            QMessageBox.critical(self, ui_text("status.error"), ui_text("bld.wizard.no_ditto"))
            return
        provider, model = self.run_choice()
        if provider or model:
            # This analysis only (`generate-ai --provider --model`): the saved AI settings stay as they are
            from orchestrator.Core.ditto_manager import DittoError
            try:
                ditto = ditto.for_run(provider, model)
            except DittoError as e:
                self._run_problem(ui_text("bld.wizard.run_refused", reason=in_language(said_of(e), None)))
                return
            if not ditto.is_configured("json"):
                self._run_problem(ui_text("bld.wizard.run_not_ready", provider=self.combo_run_provider.currentText()
                                          if provider else ui_text("bld.wizard.run_saved")))
                return
        elif not ditto.is_configured("json"):
            # Provider, model and key come from the AI settings; ask for them once when they are missing.
            self.configure_ai()
            if not ditto.is_configured("json"):
                return

        path, _ = QFileDialog.getOpenFileName(self, ui_text("menu.import_profile"), "",
                                              ui_text("builder.import.filter"))
        if not path: return
        self.probe_path = path
        self._store_probe(path)

        self._set_avatar_state("think") # ANIMATED SPRITE
        self.btn_import_ai.setEnabled(False)
        self.btn_import_std.setEnabled(False)
        self.ai_progress.setVisible(True)
        self.status_label.setText(ui_text("msg.ai_thinking"))
        
        token = self._ai_request = object()
        offline = bool(getattr(ditto, "offline_mode", False))
        threading.Thread(target=self._ai_worker, args=(ditto, Path(path), token, worker_relay(), offline),
                         name="ai-import", daemon=True).start()

    @staticmethod
    def _ai_worker(ditto, path, token, relay, offline=False):
        """Runs in a worker thread: touches no Qt object of the wizard, answers on the relay only. The proposal's
        base image is pinned to its digest here, before the person sees it, as `llm-cli module generate-ai` does
        (pin_base_image; the registry is asked off the GUI thread)."""
        from orchestrator.Core.ditto_manager import DittoError, ModuleDefinition, pin_base_image
        from orchestrator.Core.ditto_manager import DittoCannot
        from orchestrator.utils.image_registry import ImageLookupError
        try:
            definition = ditto.generate_module(path)
            if isinstance(definition, ModuleDefinition):
                try:
                    definition = pin_base_image(definition, offline=offline, config=getattr(ditto, "config", None))
                except ImageLookupError as e:
                    relay.done.emit(token, ("error", ui_text("bld.wizard.pin_failed", image=definition.base_os,
                                                             reason=error_text(e), next=next_text(e))))
                    return
            result = ("done", definition.model_dump())
            proposal = ModuleCreationWizard._format_proposal_of(ditto, path)
            if proposal is not None:
                result[1][FORMAT_PROPOSAL_KEY] = proposal
        except DittoCannot as e:  # its reason code decides whether Deep Ingest is offered
            result = ("cannot", (in_language(said_of(e), None), e.cannot.reason))
        except (DittoError, OSError) as e:
            result = ("error", in_language(said_of(e), None))
        except Exception as e:
            result = ("error", ui_text("bld.wizard.ai_unexpected", reason=error_text(e)))
        relay.done.emit(token, result)

    @staticmethod
    def _format_proposal_of(ditto, path):
        """Ditto's proposal of the format values (Core/format_proposal.py) when the probe names an accelerator of its
        own; None otherwise, or when Ditto cannot propose them (the definition stands on its own then)."""
        from orchestrator.Core.ditto_manager import DittoError
        from orchestrator.Core import format_proposal
        if not hasattr(ditto, "_structured"):
            return None
        try:
            if not format_proposal.accelerator_named(Path(path).read_text(encoding="utf-8", errors="ignore")):
                return None
            return format_proposal.propose(ditto, Path(path))
        except (DittoError, OSError, ValueError):
            return None

    def propose_formats(self) -> bool:
        """Ditto: Propose the Values: the format values from the imported probe and the crawled documentation, in a
        worker thread; the form shows them with their sources (on_formats_proposed). False when nothing was asked."""
        if self._ditto_refused():
            return False
        if not self.probe_path:
            self._run_problem(ui_text("bld.wizard.formats_no_probe"))
            return False
        ditto = self._ditto()
        if ditto is None:
            QMessageBox.critical(self, ui_text("status.error"), ui_text("bld.wizard.no_ditto"))
            return False
        if not ditto.is_configured("json"):
            self.configure_ai()
            if not ditto.is_configured("json"):
                return False
        probe = Path(self.probe_path)   # read now: the worker never sees a probe chosen after the click
        self.btn_formats_propose.setEnabled(False)
        token = self._formats_request = object()
        relay = worker_relay()

        def work():
            from orchestrator.Core import format_proposal
            from orchestrator.Core.ditto_manager import DittoError
            try:
                result = ("formats", format_proposal.propose(ditto, probe))
            except (DittoError, OSError, ValueError) as e:
                result = ("formats_error", in_language(said_of(e), None))
            relay.done.emit(token, result)
        threading.Thread(target=work, name="ai-formats", daemon=True).start()
        return True

    def propose_dependencies(self) -> bool:
        """Ditto: Propose Dependencies: the entries the SDK and toolchain need, from the imported probe and the crawled
        documentation, in a worker thread; the field takes their YAML (on_dependencies_proposed). False when nothing
        was asked."""
        if self._ditto_refused():
            return False
        if not self.probe_path:
            self._run_problem(ui_text("bld.wizard.formats_no_probe"))
            return False
        ditto = self._ditto()
        if ditto is None:
            QMessageBox.critical(self, ui_text("status.error"), ui_text("bld.wizard.no_ditto"))
            return False
        if not ditto.is_configured("json"):
            self.configure_ai()
            if not ditto.is_configured("json"):
                return False
        probe = Path(self.probe_path)   # read now: the worker never sees a probe chosen after the click
        self.btn_dependencies_propose.setEnabled(False)
        token = self._dependencies_request = object()
        relay = worker_relay()

        def work():
            from orchestrator.Core import dependency_proposal
            from orchestrator.Core.ditto_manager import DittoError
            try:
                result = ("dependencies", dependency_proposal.propose(ditto, probe))
            except (DittoError, OSError, ValueError) as e:
                result = ("dependencies_error", in_language(said_of(e), None))
            relay.done.emit(token, result)
        threading.Thread(target=work, name="ai-dependencies", daemon=True).start()
        return True

    def _on_dependencies_relay(self, token, result) -> None:
        if token is not getattr(self, "_dependencies_request", None) or not isinstance(result, tuple):
            return
        self._dependencies_request = None
        self._enable_ditto_button(self.btn_dependencies_propose)
        kind, value = result
        if kind == "dependencies":
            self.on_dependencies_proposed(value)
        else:
            self._run_problem(ui_text("bld.wizard.dependencies_failed", reason=value))

    def on_dependencies_proposed(self, proposal) -> None:
        """Ditto's proposal of the dependency entries fills the field: each entry under a comment with its source,
        confidence and reason, the gaps as comments. The field counts as Ditto's (marked, with its Undo, the module
        untested); what the person had typed there is not overwritten without that Undo."""
        self.dependency_proposal = proposal
        text = proposal.entries_yaml(lang=current_language())   # its comments say why, in the person's language
        form = getattr(self, "gui_form", None)
        outcome = form.fill({"dependencies": text}) if form is not None else None
        if outcome is None or "dependencies" not in outcome.filled:
            self.dependencies_edit.setPlainText(text)
        if proposal.problems or proposal.gaps or proposal.dropped or proposal.cannot:
            self._run_problem(lines_text(proposal.lines()))

    def refresh_capacity(self) -> bool:
        """This computer's largest model per format of the form (BuildService.largest_model: the pre-build check
        searched by size, with this computer's hardware probe), off the GUI thread; each tab says "checking" until
        the answer comes (on_capacity). False when there is no format or no build service to ask. It also answers a
        typed change still waiting for its pause (the timer of formats_edit), so that check does not run twice."""
        timer = getattr(self, "_capacity_timer", None)
        if timer is not None:
            timer.stop()
        formats = [f for f in self.formats_form.formats() if str(f.get("id") or "")]
        service = getattr(self.framework_manager, "build_service", None)
        if not formats or service is None or not hasattr(service, "largest_model"):
            self.formats_form.set_capacity({})
            return False
        self.formats_form.set_capacity({str(f["id"]): None for f in formats})
        token = self._capacity_request = object()
        relay = worker_relay()

        def work():
            out = {}
            for values in formats:
                try:
                    out[str(values["id"])] = service.largest_model(values)
                except Exception:  # noqa: BLE001 - a check that fails says unknown, never a crash
                    from orchestrator.Core.build_resources import LargestModel
                    out[str(values["id"])] = LargestModel(hardware_known=False)
            relay.done.emit(token, ("capacity", out))
        threading.Thread(target=work, name="wizard-capacity", daemon=True).start()
        return True

    def probe_this_computer(self) -> bool:
        """"Probe This Computer...": offered while a format's line says unknown. Only the person's yes ("No" is the
        default) runs this computer's probe again (BuildService.probe_host_again), off the GUI thread; then every
        format is checked again (refresh_capacity), a probe that fails again says why. False when nothing ran."""
        from orchestrator.gui.plain import plain_box
        service = getattr(self.framework_manager, "build_service", None)
        if service is None or not hasattr(service, "probe_host_again"):
            return False
        answer = plain_box(self, "question", ui_text("bld.form.capacity.probe"),
                           ui_text("bld.form.capacity.probe_ask"), buttons=QMessageBox.StandardButton.Yes
                           | QMessageBox.StandardButton.No,
                           default=QMessageBox.StandardButton.No)
        if answer != QMessageBox.StandardButton.Yes:
            return False
        self.formats_form.set_capacity({str(f["id"]): None for f in self.formats_form.formats() if f.get("id")})
        token = self._capacity_request = object()
        relay = worker_relay()

        def work():
            try:
                service.probe_host_again()
            except Exception:  # noqa: BLE001 - said by the check that follows (unknown, with why)
                pass
            relay.done.emit(token, ("probed", None))
        threading.Thread(target=work, name="wizard-probe", daemon=True).start()
        return True

    def _on_capacity_relay(self, token, result) -> None:
        if token is not self._capacity_request or not isinstance(result, tuple) or len(result) != 2:
            return
        self._capacity_request = None
        if result[0] == "probed":   # the person's probe ran: every format is checked again with it
            self.refresh_capacity()
            return
        self.on_capacity(result[1])

    def on_capacity(self, by_id) -> None:
        """The answer of refresh_capacity: each format's line of this computer's largest model."""
        self.formats_form.set_capacity(by_id)

    def _on_formats_relay(self, token, result) -> None:
        if token is not getattr(self, "_formats_request", None) or not isinstance(result, tuple):
            return
        self._formats_request = None
        self._enable_ditto_button(self.btn_formats_propose)
        kind, value = result
        if kind == "formats":
            self.on_formats_proposed(value)
        else:
            self._run_problem(ui_text("bld.wizard.formats_failed", reason=value))

    def on_formats_proposed(self, proposal) -> None:
        """Ditto's proposal of the format values fills the form: each value with its reason, source and confidence
        beside its field, the gaps empty with why. The field counts as Ditto's (marked, the module untested). A value
        that rests on an unconfirmed entry of Ditto's archive is asked first (decide_pending)."""
        self.decide_pending(proposal)
        self.format_proposal = proposal
        form = getattr(self, "gui_form", None)
        text = self.formats_form.proposal_text(proposal)
        outcome = form.fill({"formats": text}) if form is not None else None
        if outcome is not None and "formats" in outcome.filled:   # Ditto's value: marked, with its Undo
            self.formats_form.set_proposal_notes(proposal)
        else:   # the person asked for it over their own values (or the same values): the form takes it
            self.formats_form.load_proposal(proposal)

    def decide_pending(self, proposal) -> None:
        """The framework's question per value that rests on an unconfirmed entry of Ditto's archive, or whose entry
        has a variant for this hardware
        (gui/claim_question.py), before the form shows the proposal: the person's answer goes into the proposal
        (FormatProposal.decide). A confirmation that fails is shown and asked again; after the expert's verdict was
        accepted (*Ask the Expert...*) the question comes again with the entry as accepted and the verdict shown."""
        from orchestrator.gui import claim_question
        from orchestrator.gui.plain import plain_box
        from orchestrator.store_service.switch_over import person_archive
        archive = person_archive(self.framework_manager, "gui")   # the person confirms here: their channel
        for pending in list(getattr(proposal, "pending", lambda: [])()):
            verdict: list = []
            while True:
                answer = claim_question.claim_answer(self, pending, self.framework_manager,
                                                     can_confirm=archive is not None, verdict=verdict)
                decision, accepted = answer.decision, answer.accepted_entry
                if decision == "expert" and accepted is not None:   # asked again with the entry as accepted (round 130)
                    proposal.accept_expert(pending, *accepted)
                    verdict = answer.verdict_lines
                    continue
                try:
                    proposal.decide(pending, decision, archive, getattr(answer, "variant", None))
                except Exception as e:  # noqa: BLE001 - the archive could not confirm it: shown, asked again
                    plain_box(self, "warning", ui_text("pilot.claim.title"),
                              ui_text("pilot.claim.failed", reason=error_text(e)))
                    continue
                break

    def _formats_person_edited(self) -> None:
        form = getattr(self, "gui_form", None)
        if form is not None:
            form.person_edited("formats")

    def _on_ai_relay(self, token, result) -> None:
        """GUI thread: the answer of this wizard's latest AI import (other workers' results are not ours)."""
        if token is not self._ai_request or not isinstance(result, tuple) or len(result) != 2:
            return
        self._ai_request = None
        kind, value = result
        if kind == "done":
            self.on_ai_finished(value)
        elif kind == "cannot" and isinstance(value, tuple) and len(value) == 2:
            self.on_ai_error(value[0], reason=value[1])
        else:
            self.on_ai_error(value)

    def on_ai_error(self, err, reason=""):
        self._set_avatar_state("fail")
        self._enable_ditto_button(self.btn_import_ai)
        self.btn_import_std.setEnabled(True)
        self.ai_progress.setVisible(False)
        self.status_label.setText(f"❌ {ui_text('status.error')}")
        # The error can quote the model (Ditto's stated reason for "cannot"): AI text is never rendered as rich text.
        box = QMessageBox(QMessageBox.Icon.Critical, ui_text("bld.wizard.ai_error_title"), str(err),
                          QMessageBox.StandardButton.Ok, self)
        box.setTextFormat(Qt.TextFormat.PlainText)
        box.exec()
        if reason == "missing_information":
            self.offer_deep_ingest()

    def offer_deep_ingest(self) -> bool:
        """Ditto lacks information about this hardware: Deep Ingest is offered with the framework's documentation links
        for it. Nothing is crawled unless the person checks the links and starts it."""
        from orchestrator.gui.plain import ask
        links = self.documentation_links()
        text = ui_text("gui.wizard.ingest_offer", n=len(links)) if links else ui_text("gui.wizard.ingest_offer_none")
        if not ask(self, ui_text("gui.wizard.ingest_title"), text):
            return False
        self.run_deep_ingest()
        return True

    def on_ai_finished(self, config):
        self._set_avatar_state("success")
        self._enable_ditto_button(self.btn_import_ai)
        self.btn_import_std.setEnabled(True)
        self.ai_progress.setVisible(False)
        self.status_label.setText(ui_text("msg.ai_complete"))
        
        if not isinstance(config, dict):
            self.on_ai_error(ui_text("bld.wizard.ai_not_json"))
            return
        config = dict(config)
        formats_proposal = config.pop(FORMAT_PROPOSAL_KEY, None)
        self.ai_proposal = dict(config)
        self._update_description_hint()

        def text(key):
            value = config.get(key, "")
            if isinstance(value, (list, tuple)):
                return " ".join(str(v) for v in value)
            return "" if value is None else str(value)

        warnings = []
        if "module_name" in config: self.name_edit.setText(module_name_hint(text("module_name")))
        if "architecture" in config:
            arch = text("architecture")
            if self.arch_combo.findText(arch) >= 0:
                self.arch_combo.setCurrentText(arch)
            else:
                warnings.append(ui_text("bld.wizard.ai_unknown_arch", arch=arch))
        if "sdk" in config: self.sdk_edit.setText(text("sdk"))
        if "base_os" in config:
            # Only the exact images of the two buttons select them; any other image (also one with "debian" in its
            # name, a tag or a digest) is kept as it is, so the image shown below is the one that is built.
            base_os = text("base_os")
            if base_os == "debian:bookworm-slim": self.rad_debian.setChecked(True)
            elif base_os == "ubuntu:22.04": self.rad_ubuntu.setChecked(True)
            else:
                self.rad_custom.setChecked(True)
                self.custom_os_edit.setText(base_os)
        if "packages" in config: self.packages_edit.setText(text("packages"))
        if "cpu_flags" in config: self.cpu_flags.setText(text("cpu_flags"))
        if "cmake_flags" in config: self.cmake_flags.setText(text("cmake_flags"))
        # setPlainText: AI output is code, not rich text.
        if "quantization_logic" in config: self.quant_logic.setPlainText(text("quantization_logic"))
        if "setup_commands" in config: self.setup_commands.setPlainText(text("setup_commands"))
        
        from orchestrator.Core.ditto_manager import proposal_lines
        message = ui_text("bld.wizard.ai_filled") + "\n\n" + lines_text(proposal_lines(config))
        if formats_proposal is not None:
            self.on_formats_proposed(formats_proposal)
            message += "\n\n" + ui_text("bld.wizard.formats_proposed") + "\n" + lines_text(formats_proposal.lines())
        if warnings:
            message += "\n\n" + "\n".join(warnings)
        box = QMessageBox(QMessageBox.Icon.Information, "Ditto", message, QMessageBox.StandardButton.Ok, self)
        box.setTextFormat(Qt.TextFormat.PlainText)  # AI text is never rendered as rich text
        box.exec()
        self.next()

    def _ai_chose_base_image(self) -> bool:
        """Whether the base image field holds an AI's value now (Ditto or an AI app through the GUI tools)."""
        form = getattr(self, "gui_form", None)
        field = form.field("base_image") if form is not None else None
        return bool(field is not None and field.filled_by_ai())

    def _unpinned_ai_image(self) -> Optional[str]:
        """The base image an AI filled in through the GUI tools while it has no digest yet (None otherwise, and once
        the person accepted its pinned form). Ditto's own proposal is pinned before the person sees it."""
        if not self._ai_chose_base_image():
            return None
        image = str(self.gui_form.field("base_image").get() or "").strip()
        if not image or "@sha256:" in image or (self._pinned_image and self._pinned_image[0] == image):
            return None
        return image

    def _offline(self) -> bool:
        ditto = self._ditto()
        if ditto is not None:
            return bool(getattr(ditto, "offline_mode", False))
        try:
            from orchestrator.utils.locality import offline_mode   # the one offline check
            return offline_mode(getattr(self.framework_manager, "config", None))
        except Exception:  # noqa: BLE001 - no settings: the registry is asked
            return False

    def _start_pin(self, image: str) -> None:
        """Looks up the digest the AI's base image points at now, as `llm-cli module generate-ai` pins Ditto's
        proposal (ditto_manager.pin_reference; the registry is asked off the GUI thread); the answer comes back to
        _on_pin_relay, which asks the person before anything is saved."""
        token = self._pin_request = object()
        relay, offline = worker_relay(), self._offline()
        config = getattr(self.framework_manager, "config", None)
        for which in (QWizard.WizardButton.FinishButton, QWizard.WizardButton.NextButton):
            button = self.button(which)
            if button is not None:
                button.setEnabled(False)   # one lookup at a time; Finish and Next come back with the answer

        def work() -> None:
            from orchestrator.Core.ditto_manager import pin_reference
            try:
                result = ("pinned", image, pin_reference(image, offline=offline, config=config), "")
            except Exception as e:  # noqa: BLE001 - ImageLookupError (offline, no registry, unknown tag) and others
                result = ("failed", image, error_text(e), next_text(e))
            relay.done.emit(token, result)

        threading.Thread(target=work, name="ai-image-pin", daemon=True).start()

    def _on_pin_relay(self, token: object, result: Any) -> None:
        if token is not self._pin_request or not isinstance(result, tuple) or len(result) != 4:
            return
        from orchestrator.gui.plain import ask, plain_box
        self._pin_request = None
        for which in (QWizard.WizardButton.FinishButton, QWizard.WizardButton.NextButton):
            button = self.button(which)
            if button is not None:
                button.setEnabled(True)
        kind, image, value, next_step = result
        title = ui_text("bld.wizard.pin_title")
        if kind != "pinned":   # as `module generate-ai` refuses a proposal whose image cannot be pinned
            plain_box(self, "critical", title, ui_text("bld.wizard.pin_not_saved", image=image, reason=value,
                                                       next=next_step))
            return
        if self._unpinned_ai_image() != image:   # the field changed meanwhile: Finish asks again
            return
        if not ask(self, title, ui_text("bld.wizard.pin_question", image=image, pinned=value)):
            return
        self._pinned_image = (image, value)
        if self.currentId() == self.summary_id:   # Next on the summary: the edit step makes the files with it
            self.next()
        else:
            self.accept()

    def _ditto_definition(self):
        """The definition an AI-made module is saved with: the pages' values over the proposal's (see
        _save_through_ditto), with the module name and the person's own description."""
        from orchestrator.Core.module_generator import AI_DEFINITION_FIELDS
        definition = {k: v for k, v in (self.ai_proposal or {}).items() if k in AI_DEFINITION_FIELDS}
        definition.update({k: self.module_data[k] for k in ("architecture", "sdk", "base_os", "packages", "cpu_flags",
                                                            "cmake_flags", "setup_commands", "quantization_logic",
                                                            "formats")})
        return definition, self.module_data["module_name"], self.person_description()

    def _audit_ditto_save(self, path) -> None:
        from orchestrator.Core.module_generator import generator_input, record_module_saved
        definition, name, lead = self._ditto_definition()
        record_module_saved(self.framework_manager, "gui", generator_input(definition, name, description=lead),
                            Path(path), "framework-gui")

    def _generator(self, targets_dir):
        """The module generator for `targets_dir`; in a scratch folder it renders the targets folder's template."""
        generator = ModuleGenerator(targets_dir)
        self._last_generator = generator   # what the latest module moved to the person's file (_saved says it)
        if self.other_roots:
            generator.other_roots = list(self.other_roots)
        if Path(targets_dir) != Path(self.targets_dir):
            try:
                generator.template_dir = template_for(self.targets_dir)
            except AttributeError:   # a generator without one
                pass
        return generator

    def _save_through_ditto(self, roots, profile, targets_dir=None, audit: bool = True) -> Path:
        """An AI-made module takes the path of `llm-cli module generate-ai`: DittoManager.save_module refuses a
        prebuilt nvidia/cuda image and an image that is not a Docker Official Image without the AI's reason, the
        module generator checks every value again, and the save is audited like the CLI's (record_module_saved). The
        values are the ones on the pages (the person may have changed Ditto's); the proposal's fields without a page
        of their own are passed on."""
        from orchestrator.Core.ditto_manager import DittoCoder
        definition, name, lead = self._ditto_definition()
        ditto = self._ditto() or DittoCoder(self.framework_manager)
        path = Path(ditto.save_module(definition, targets_dir or self.targets_dir, module_name=name, profile=profile,
                                      knowledge_roots=roots, generator=self._generator, description=lead))
        if audit:
            self._audit_ditto_save(path)
        return path

    def _check_created(self, folder) -> str:
        """The check of the new target (TargetManager.validate, as `llm-cli targets validate`); "" without a target
        manager."""
        tm = getattr(self.framework_manager, "target_manager", None) if self.framework_manager else None
        if tm is None or not hasattr(tm, "validate"):
            return ""
        try:
            tm.initialize()   # the new folder is read
            from orchestrator.gui.targets_window import target_check_text
            return target_check_text(tm.validate(Path(folder).name, reread=True))
        except Exception:  # noqa: BLE001 - the module exists; the check is information
            return ""

    def _collect_module_data(self) -> bool:
        """self.module_data from the pages (the pinned image the person accepted in place of an AI's tag); returns
        whether an AI helped (Ditto's proposal, or fields an AI filled through the GUI tools)."""
        # The board package's compilers come from the template's runtime stage (GCC for the module's system), not
        # from packages added here.
        packages_list = self.packages_edit.text().split()
        arch = self.arch_combo.currentText()

        from orchestrator.Core.ditto_manager import ai_module_description
        # A module Ditto helped with (its proposal, or fields it filled through the GUI tools) is AI-made: marked
        # untested, and its first build is shown to the person once.
        ai_made = bool(self.ai_proposal) or bool(getattr(self, "gui_form", None) and self.gui_form.ai_touched())
        self.module_data = {
            "module_name": self.name_edit.text(),
            "architecture": arch,
            "sdk": self.sdk_edit.text(),
            # A module from Ditto's proposal says it is untested and names Ditto's guesses, as generate-ai's does.
            # A module an AI helped with keeps the person's own description in front of that note.
            "description": (ai_module_description(self.name_edit.text(),
                                                  (self.ai_proposal or {}).get("assumptions") or [],
                                                  lead=self.person_description())
                            if ai_made else self.description()),
            "base_os": self.custom_os_edit.text() if self.rad_custom.isChecked() else ("debian:bookworm-slim" if self.rad_debian.isChecked() else "ubuntu:22.04"),
            "packages": packages_list,
            "cpu_flags": self.cpu_flags.text(),
            "supported_boards": [],
            "setup_commands": self.setup_commands.toPlainText(),
            "cmake_flags": self.cmake_flags.text(),
            "quantization_logic": self.quant_logic.toPlainText(),
            "detection_commands": "lscpu",
            "formats": self.formats_edit.toPlainText(),
            "dependencies": self.dependencies_edit.toPlainText(),
        }
        if self._pinned_image and self._ai_chose_base_image() and \
                self.module_data["base_os"].strip() == self._pinned_image[0]:
            self.module_data["base_os"] = self._pinned_image[1]   # the pinned image the person accepted
        if ai_made:
            # The proposal's fields without a widget of their own are passed on, never dropped (the person saw them
            # in the proposal's facts), and the module is marked AI-generated and untested.
            from orchestrator.Core.module_generator import AI_DEFINITION_FIELDS
            proposal = self.ai_proposal or {}
            for key in AI_DEFINITION_FIELDS:
                if key not in self.module_data and proposal.get(key):
                    self.module_data[key] = proposal[key]
            self.module_data["provenance"] = "ai-generated"
        return ai_made

    def _roots(self):
        return sorted(self.crawled_roots) if self.chk_knowledge.isChecked() else None

    def _via_ditto(self) -> bool:
        """Ditto's proposal (or a base image an AI filled in) is saved as `llm-cli module generate-ai` saves it."""
        return bool(self.ai_proposal or self._ai_chose_base_image())

    def _generate_into(self, targets_dir, roots, profile) -> Path:
        """Makes the module from self.module_data in `targets_dir` (the targets folder, or the edit step's scratch
        folder: then nothing is audited, the save is)."""
        if self._via_ditto():
            return self._save_through_ditto(roots, profile, targets_dir=targets_dir,
                                            audit=Path(targets_dir) == Path(self.targets_dir))
        generator = self._generator(targets_dir)
        if self.framework_manager:
            return generator.generate_module(self.module_data, self.framework_manager, knowledge_roots=roots,
                                             profile=profile)
        return generator.generate_module(self.module_data, profile=profile)

    def _stage_key(self) -> str:
        """The values the edit step's files are made from: when they change, the files are made again."""
        return json.dumps([self.module_data, self._roots(), self._via_ditto(), self.ai_proposal], sort_keys=True,
                          default=str)

    # --- the "edit all files" step -------------------------------------------------------------------------------

    def _leave_summary(self) -> bool:
        """Next on the summary: an AI's base image is pinned first (the answer comes back to _on_pin_relay)."""
        if self._crawl_running() or self._pin_request is not None:
            return False
        unpinned = self._unpinned_ai_image()
        if unpinned:
            self._start_pin(unpinned)
            return False
        return True

    def _discard_staging(self) -> None:
        if self._staged is not None:
            discard_staged(self._staged)
        self._staged = self._staged_key = None

    def _stage_module(self, note: str = "") -> None:
        """Makes the module in a scratch folder for the edit step, unless it was made from the same values already
        (then the edits made so far stay)."""
        self._collect_module_data()
        key = self._stage_key()
        if self._staged is not None and key == self._staged_key and self.edit_panel.edit is not None:
            return
        edit = self.edit_panel.edit
        had_edits = bool(edit is not None and edit.changed())
        self._discard_staging()
        self._stage_error = ""
        taken = name_taken([self.targets_dir, *self.other_roots], str(self.module_data.get("module_name") or ""))
        try:
            if taken:
                raise ValueError(say("module.gen.taken", taken=taken, name=self.module_data.get("module_name")))
            scratch = stage_folder()
            try:
                folder = Path(self._generate_into(scratch, self._roots(), self._target_profile()))
                edit = ModuleEdit(folder, template_dir=template_for(self.targets_dir))
            except Exception:
                discard_staged(scratch)
                raise
        except Exception as e:  # noqa: BLE001 - the reason is shown on the page; Finish says it again
            self._stage_error = error_text(e)
            self.edit_panel.show_error(ui_text("bld.edit.make_failed", reason=self._stage_error))
            return
        self._staged, self._staged_key = folder, key
        self.edit_panel.load(edit, note=note or (ui_text("bld.edit.remade") if had_edits else ""))

    def _finish_edited(self) -> None:
        """Finish on the edit step: the checks again, then the module moves into the targets folder."""
        ai_made = self._collect_module_data()
        if self._staged is None or self.edit_panel.edit is None or self._stage_key() != self._staged_key:
            # the files could not be made, or the values changed since (e.g. a crawl finished): made again, and the
            # person sees them before the next Finish
            self._stage_module(note=ui_text("bld.edit.remade_finish"))
            if self._staged is None:
                QMessageBox.critical(self, ui_text("status.error"),
                                     ui_text("bld.wizard.create_failed", reason=self._stage_error))
            else:
                from orchestrator.gui.plain import plain_box
                plain_box(self, "information", ui_text("bld.edit.page"), ui_text("bld.edit.remade_finish"))
            return
        if self.edit_panel.save() is None:   # a check failed: refused with the reasons, nothing saved
            return
        try:
            output_path = commit_staged(self._staged, self.targets_dir, self.other_roots)
        except Exception as e:  # noqa: BLE001 - e.g. a target of the same name appeared meanwhile
            QMessageBox.critical(self, ui_text("status.error"),
                                 ui_text("bld.wizard.create_failed", reason=error_text(e)))
            return
        self._staged = self._staged_key = None
        self.edit_panel.unload()
        if self._via_ditto():
            self._audit_ditto_save(output_path)
        self._saved(output_path, ai_made)

    def _saved(self, output_path, ai_made: bool) -> None:
        """After the module is in the targets folder: the audit of fields an AI filled, the result, the check, the
        export the person chose."""
        roots = self._roots()
        if ai_made and not self._via_ditto():
            # fields an AI filled through the GUI tools, saved by the person: audited (design 6.7)
            from orchestrator.Core.module_generator import record_module_saved
            record_module_saved(self.framework_manager, "gui", self.module_data, Path(output_path),
                                "framework-gui")
        message = f"{ui_text('msg.module_created')}\n{output_path}"
        if roots and not (Path(output_path) / KNOWLEDGE_SNAPSHOT).is_file():
            message += "\n\n" + ui_text("crawl.snapshot_missing")
        moved = getattr(getattr(self, "_last_generator", None), "last_moved", None)
        if moved:   # the values private to this computer are in modules_env/, never in the module
            from orchestrator.Core import modules_env
            message += "\n\n" + ui_text("bld.wizard.private_moved", count=len(moved),
                                         where=f"{modules_env.FOLDER}/{Path(output_path).name}{modules_env.FILE_SUFFIX}",
                                         names=", ".join(f"{m.name} ({m.kind})" for m in moved))
        checked = self._check_created(output_path)   # `llm-cli targets validate` on the new target
        if checked:
            message += "\n\n" + ui_text("bld.check.after_create") + "\n" + checked
        QMessageBox.information(self, ui_text("msg.success"), message)
        if self.chk_export.isChecked():
            from orchestrator.gui.community_hub import CommunityExportDialog
            CommunityExportDialog(self.framework_manager, "target", Path(output_path).name, self).exec()
        super().accept()

    def accept(self):
        if self._crawl_running():  # Finish is disabled meanwhile; the snapshot must hold every crawled page
            return
        if self._pin_request is not None:   # the digest of the AI's base image is being looked up
            return
        if self.currentId() == self.edit_id:   # Finish on the edit step: the edited module is saved
            self._finish_edited()
            return
        unpinned = self._unpinned_ai_image()
        if unpinned:   # an AI's base image is written with its digest, as `module generate-ai` writes it
            self._start_pin(unpinned)
            return
        # Without the edit step (Finish is only on it; a caller that accepts on another page): the module is made
        # straight in the targets folder, the generator's own checks deciding.
        ai_made = self._collect_module_data()
        try:
            if not self.targets_dir.exists(): self.targets_dir.mkdir(parents=True, exist_ok=True)
            output_path = self._generate_into(self.targets_dir, self._roots(), self._target_profile())
        except Exception as e:
            QMessageBox.critical(self, ui_text("status.error"),
                                 ui_text("bld.wizard.create_failed", reason=error_text(e)))
            return
        try:
            self._saved(output_path, ai_made)
        except Exception as e:
            QMessageBox.critical(self, ui_text("status.error"),
                                 ui_text("bld.wizard.create_failed", reason=error_text(e)))
