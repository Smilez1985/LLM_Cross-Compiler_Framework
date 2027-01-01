#!/usr/bin/env python3
"""
The facts catalogue (delegation design 4.1-4.3, work package WP4): every hard blocker and every warning the framework
can find before a question, with its fixed kind, and which of them belong to which tool.

Three kinds of findings decide who answers a question (DESIGN round 5 a):
- **Blockers** refuse the call before any question, for the AI and the person alike. Each has a reason code
  (normalize.REASON_CODES), separate texts for the AI (`next`) and for the person (`person_action`, what they can do,
  GUI place first), and, when an AI tool clears it, that tool (`resolved_by`; the reason code is then
  missing_information, never needs_person).
- **Situation warnings** (disk tight but enough, slow hardware, a long build, a large download): an AI with a
  delegation may decide them itself; each has a rule for when to answer yes, no or ask_person.
- **Security and legal warnings** (pickle files, a base image from outside Docker's official collection, more vendor
  downloads than the soft cap, facts that could not be checked, gated models, licences): always the person. An AI
  never accepts a licence.

The kind of a code lives here only, never in a tool (CallWarning.kind reads it). A code the catalogue does not know
counts as a security warning: unknown is never "no problem". A snapshot test of SECURITY_LEGAL turns every
reclassification into a reviewed change and bumps DELEGATION_RULES_VERSION, which outdates every delegation made
under the old rules (WP11).

The person's texts are localized (orchestrator/utils/l10n_facts.py: `warning.<code>`, `blocker.<code>`, the
`action.*` and `safer.*` keys); the AI keeps the English templates below, filled only with closed numbers, never with
external text.
"""

from dataclasses import dataclass
from typing import Any, Dict, FrozenSet, List, Literal, Mapping, Optional, Tuple

from orchestrator.tools.spec import CallWarning

# Raised whenever SECURITY_LEGAL or a blocker's reason code changes (the snapshot test pins it): every delegation made
# under an older version is outdated and must be renewed by the person. 2: the remote mode's codes are gone
# (artifact_from_other_computer, transfer_unsupported; DESIGN round 8). 3: snapshot_no_room (eighth round, answer
# 2) and why a board cannot be reached (device_host_down, device_port_closed, device_auth_failed,
# device_host_key_changed instead of device_unreachable and host_key_changed; N6). 4: gui_not_open (W4: the GUI tool of an
# AI app when no framework window is open). 5: module_flags_undecided. 6: runtime_other_line (a model whose runtime
# line is not the board's; DESIGN round 175). 7: model_not_for_board (an NPU model for a board without that NPU
# or with a chip its format does not run on; the same round).
DELEGATION_RULES_VERSION = 7

# Starting values (design [A7]), tuned with the evals.
GB = 1000 ** 3
LARGE_DOWNLOAD_BYTES = 20 * GB
MANY_PAGES = 100          # pages a crawl may store in all, from which it says so
SIZE_CLASSES = (5, 20, 50, 200)


@dataclass(frozen=True)
class BlockerSpec:
    """A hard fact that refuses a call before any question. `reason_code` is the code the refusal carries; `also`
    lists the other reason codes a site may use for the same fact (today's offline refusals of packs and crawls say
    not_supported, a build's needs_person). `resolved_by`: a registered tool the AI may call to clear it (then the
    reason code is missing_information). `person_action`: the ui_text key of what the person can do. `step`: the
    same as a next step of the catalogue (orchestrator/utils/next_steps, wave 6): blocked() puts it on the refusal,
    so the GUI shows the place with [Open] and the AI gets the tool or the place for its channel."""
    reason_code: str
    resolved_by: Optional[str] = None
    person_action: str = ""
    also: Tuple[str, ...] = ()
    step: str = ""


@dataclass(frozen=True)
class WarningSpec:
    """A warning before a question. `kind` decides who may answer (situation: an AI with a delegation; security and
    legal: always the person). `ai_template`: the English text an AI gets, filled with the warning's numbers only.
    `ai_rule`: when an AI with a delegation answers yes, no or ask_person (situation warnings). `safer`: the ui_text
    key of a safer alternative for the person. `if_unsure`: what an AI does when it cannot tell."""
    kind: Literal["situation", "security", "legal"]
    ai_template: str
    ai_rule: str = ""
    safer: str = ""
    if_unsure: Literal["no", "ask_person"] = "ask_person"


# --- blockers (design 4.2) -------------------------------------------------------------------------------------------

_PAIR = "action.pair_device"
BLOCKERS: Dict[str, BlockerSpec] = {
    "disk_full": BlockerSpec("insufficient_resources", person_action="action.free_disk", step="images.free"),
    # the knowledge snapshot taken before a change does not fit (eighth round, answer 2): no snapshot, no change
    "snapshot_no_room": BlockerSpec("insufficient_resources", person_action="action.free_snapshots",
                                    step="snapshots.free"),
    "offline_mode": BlockerSpec("needs_person", person_action="action.offline_off", also=("not_supported",),
                                step="settings.offline_off"),
    "sandbox_off": BlockerSpec("needs_person", person_action="action.sandbox_on", step="settings.sandbox_on"),
    # a module's CMake options outside the allowlist: only the person decides (DESIGN round 25 Q6)
    "module_flags_undecided": BlockerSpec("needs_person", person_action="action.decide_module_flags",
                                          step="build.decide_flags"),
    "knowledge_off": BlockerSpec("not_supported", person_action="action.knowledge_on", also=("needs_person",),
                                 step="settings.knowledge_on"),
    "target_revoked": BlockerSpec("not_supported", person_action="action.remove_target", step="hub.open"),
    "pack_revoked": BlockerSpec("not_supported"),
    "pack_rejected": BlockerSpec("not_supported"),
    "no_convertible_weights": BlockerSpec("not_supported"),
    "not_gguf": BlockerSpec("not_supported"),
    "model_unpinned": BlockerSpec("not_supported"),
    "unsafe_filename": BlockerSpec("not_supported"),
    "size_unknown": BlockerSpec("not_supported"),
    "image_problem": BlockerSpec("not_supported", person_action="action.pin_image", step="settings.pin_image"),
    # a .rkllm model for a board whose probe names the other line of the RKLLM runtime (Core/rkllm_models.py)
    "runtime_other_line": BlockerSpec("not_supported", person_action="action.fit_runtime", step="board.probe"),
    # a model for an NPU the board's probe does not show, or for a chip its format does not run on (Core/npu_fit.py)
    "model_not_for_board": BlockerSpec("not_supported", person_action="action.build_gguf", step="board.probe"),
    "gated_no_access": BlockerSpec("needs_person", person_action="action.hf_access", also=("permission_denied",),
                                   step="hf.access"),
    "unknown_repository": BlockerSpec("unknown_id", also=("invalid_value",)),
    "pack_unknown": BlockerSpec("unknown_id"),
    "artifact_unknown": BlockerSpec("unknown_id"),
    "snapshot_unknown": BlockerSpec("unknown_id"),
    "trash_unknown": BlockerSpec("unknown_id"),
    "proposal_missing": BlockerSpec("unknown_id", also=("failed",)),
    "file_not_in_repo": BlockerSpec("invalid_value"),
    "url_not_public": BlockerSpec("invalid_value"),
    "crawl_caps": BlockerSpec("invalid_value"),
    "setting_invalid": BlockerSpec("invalid_value"),
    "index_stale": BlockerSpec("failed", person_action="action.update_index", step="hub.open"),
    "ingest_notice_unread": BlockerSpec("needs_person", person_action="action.ingest_notice", step="crawl.notice"),
    "crawl_quota": BlockerSpec("limit_reached"),
    "crawl_running": BlockerSpec("limit_reached"),
    "device_busy": BlockerSpec("limit_reached"),
    "artifact_busy": BlockerSpec("limit_reached"),
    "device_not_trusted": BlockerSpec("needs_person", person_action=_PAIR, step="board.trust"),
    "host_key_unknown": BlockerSpec("needs_person", person_action=_PAIR, step="board.trust"),
    # why a board cannot be reached over SSH (eighth round N6; orchestrator/remote/reasons.py)
    "device_host_key_changed": BlockerSpec("needs_person", person_action="action.check_device",
                                           step="board.forget_key"),
    "device_host_down": BlockerSpec("hardware_unavailable", person_action="action.device_on", step="board.power_on"),
    "device_port_closed": BlockerSpec("needs_person", person_action="action.device_ssh", step="board.ssh_enable"),
    "device_auth_failed": BlockerSpec("needs_person", person_action="action.device_login", step="board.login"),
    "toolchain_missing": BlockerSpec("needs_person", person_action="action.install_tools",
                                     step="runtime.install_tools"),
    "runtime_not_built": BlockerSpec("missing_information", resolved_by="build_local_runtime",
                                     step="runtime.install"),
    # The catalog model of a tier is fetched by build_local_runtime(model_tier=...) (the design named
    # download_hf_file; the local runtime fetches its pinned catalog models itself).
    "model_not_downloaded": BlockerSpec("missing_information", resolved_by="build_local_runtime",
                                        step="models.download"),
    "no_device_runtime": BlockerSpec("missing_information", resolved_by="deploy_device_runtime",
                                     step="board.runtime_deploy"),
    "no_device_model": BlockerSpec("missing_information", resolved_by="deploy_to_device"),
    # NEW: the deploy settings name no model for a board benchmark; only the person sets them.
    "device_model_unset": BlockerSpec("needs_person", person_action="action.device_settings", step="board.settings"),
    "setting_loosens": BlockerSpec("permission_denied"),
    "no_signing_key": BlockerSpec("needs_person", person_action="action.signing_key", step="keys.show"),
    "commit_required": BlockerSpec("needs_person", person_action="action.commit_required"),
    "trash_not_yours": BlockerSpec("needs_person", person_action="action.restore_yourself", step="trash.restore"),
    "file_outside_folders": BlockerSpec("needs_person", person_action="action.add_folder", step="folders.add"),
    "file_changed": BlockerSpec("unknown_id"),
    # the GUI tool when no framework window of the person is open (W4): only the person opens it
    "gui_not_open": BlockerSpec("needs_person", person_action="action.open_window", step="window.open"),
}


# --- warnings (design 4.2) -------------------------------------------------------------------------------------------

_ASKED = "yes when the person asked for this"
WARNINGS: Dict[str, WarningSpec] = {
    # situation: an AI with a delegation may decide these itself
    "disk_tight": WarningSpec(
        "situation", "Disk: enough, but tight: {free_after_gb} GB left after this, {reserve_gb} GB must stay free.",
        _ASKED),
    "download_large": WarningSpec(
        "situation", "Large download: about {download_gb} GB from huggingface.co.",
        "yes when the person asked for this model"),
    "host_fit_tight": WarningSpec(
        "situation", "Conversion on this computer: tight ({needed_gb} GB needed, {usable_gb} GB usable; estimate).",
        _ASKED),
    "host_fit_does_not_fit": WarningSpec(
        "situation", "Conversion on this computer: does not fit ({needed_gb} GB needed, {usable_gb} GB usable): it "
                     "will probably swap or be stopped.", "ask_person", safer="safer.smaller_model"),
    "target_fit_tight": WarningSpec(
        "situation", "On the board: tight ({needed_gb} GB needed, {usable_gb} GB).",
        "yes when the person asked for this board"),
    "target_fit_does_not_fit": WarningSpec(
        "situation", "On the board: does not fit ({needed_gb} GB needed, {usable_gb} GB; estimate): the model will "
                     "run there only with swap and much slower, if at all.",
        "no, unless the person said to build anyway; suggest a smaller quantization",
        safer="safer.smaller_quantization", if_unsure="no"),
    "image_build_needed": WarningSpec(
        "situation", "First build for this target: its image is built first from Docker Official Images (network).",
        _ASKED),
    "long_build": WarningSpec(
        "situation", "About {minutes} minutes (median of {n} earlier builds of this kind).", _ASKED),
    "embedding_model_download": WarningSpec(
        "situation", "The embedding model (about {size_gb} GB) is downloaded once.",
        "yes when the person asked for Deep Ingest"),
    "many_pages": WarningSpec(
        "situation", "Up to {max_pages} pages from {sites} sites.", "yes when the person named these sites"),
    "device_runtime_replaced": WarningSpec(
        "situation", "Replaces the runtime on the board; the previous one stays as fallback.",
        "yes when the person asked for this board"),
    "device_model_replaced": WarningSpec(
        "situation", "Replaces the model on the board.", _ASKED),
    "untested_module": WarningSpec(
        "situation", "Nobody has run this module on the board yet; its builds say so.", "yes"),
    # security: always the person
    "pickle_weights": WarningSpec(
        "security", "The weights are PyTorch pickle files (.bin/.pt): loading them can run code.",
        safer="safer.safetensors"),
    "base_image_unofficial": WarningSpec(
        "security", "A base image comes from another registry ({registry}): a prebuilt image, not checked; its image "
                    "build runs with network.", safer="safer.official_image"),
    "base_image_unpinned": WarningSpec("security", "A base image is not pinned by digest."),
    "vendor_soft_cap_exceeded": WarningSpec(
        "security",
        "{what}: {count} entries, more than the usual {cap} (soft limit; only the person can override it)."),
    "target_unreviewed": WarningSpec(
        "security", "The target's scripts were not reviewed (imported from a file)."),
    "target_pack_community": WarningSpec(
        "security", "Community target pack: scripts reviewed, not reproduced independently."),
    "first_build_unconfirmed": WarningSpec(
        "security", "First build of a target, recipe or module an AI created or installed: its build steps run with "
                    "network; the person sees it once."),
    "preflight_error": WarningSpec(
        "security", "The pre-flight check found an error ({check}); building anyway overrides it."),
    "untrusted_model_native": WarningSpec(
        "security", "Runs a model that is not a catalog model natively on a board, as the device account, or in "
                    "the Docker sandbox of this computer the person has not allowed for AIs.",
        safer="safer.sandbox"),
    "signs_as_you": WarningSpec("security", "The pack is signed with the person's community key."),
    "facts_unknown": WarningSpec(
        "security", "Could not be checked: {unknown} (for example Hugging Face did not answer); licence, gating or "
                    "file format may be unsafe, so only the person decides."),
    # legal: always the person; an AI never accepts a licence
    "gated_model": WarningSpec(
        "legal", "Gated model: its conditions were accepted on huggingface.co with the person's account."),
    "base_model_gated": WarningSpec("legal", "Its base model is gated."),
    "license_restrictive": WarningSpec("legal", "The licence restricts use (see 'Licence', repository text)."),
    "license_unknown": WarningSpec("legal", "The licence is not on the permissive list."),
    "vendor_licence": WarningSpec(
        "legal", "Installing the vendor tools means accepting the vendor's licence."),
}

SECURITY_LEGAL: FrozenSet[str] = frozenset(c for c, w in WARNINGS.items() if w.kind != "situation")

# Names a warning's number may not have: the person's text is filled by ui_text(key, lang, **numbers).
RESERVED_NUMBERS = frozenset({"code", "key", "lang", "values"})

# What facts_unknown names (a closed list: the AI text never carries free words).
UNKNOWN_FACTS = ("huggingface", "licence", "base_model", "weights_format")


# --- numbers per tool (design 4.4): (stable keys, volatile keys) ----------------------------------------------------

_BUILD_NUMBERS = (frozenset({"size_class", "host_fit", "target_fit", "parameters"}),
                  frozenset({"download_bytes", "cached_bytes", "needed_bytes", "free_after_bytes", "reserve_bytes",
                             "host_needed_bytes", "host_usable_bytes", "target_needed_bytes", "target_usable_bytes",
                             "est_minutes"}))
NUMBER_KEYS: Dict[str, Tuple[FrozenSet[str], FrozenSet[str]]] = {
    "start_build": _BUILD_NUMBERS,
    "start_recipe_build": _BUILD_NUMBERS,
    "start_tuning": _BUILD_NUMBERS,
    "download_hf_file": (frozenset({"size_class"}), frozenset({"size_bytes", "free_after_bytes", "reserve_bytes"})),
    "crawl_docs_site": (frozenset({"start_urls", "max_pages", "max_depth"}), frozenset()),
    "add_pack_from_index": (frozenset({"size_class"}), frozenset({"size_bytes", "free_after_bytes", "reserve_bytes"})),
    "create_deploy_package": (frozenset({"size_class"}),
                              frozenset({"needed_bytes", "free_after_bytes", "reserve_bytes"})),
    "build_local_runtime": (frozenset({"builds"}), frozenset({"needed_bytes", "free_after_bytes"})),
    "update_settings": (frozenset({"changes"}), frozenset()),
}


# --- the per-tool classification (design 4.3) -----------------------------------------------------------------------

@dataclass(frozen=True)
class ToolFacts:
    """One row of the per-tool classification: the blockers, situation warnings and security or legal warnings a
    tool's look-up may raise, whether a delegation may cover it (a group, "never", "not_needed" for calls that never
    ask, "own_work" for stopping one's own work) and what undo the chat offers. "Delegable" always means: only without
    a security or legal warning and with a live delegation of that group (design 3.2 step 6)."""
    blockers: FrozenSet[str] = frozenset()
    situation: FrozenSet[str] = frozenset()
    security: FrozenSet[str] = frozenset()
    delegable: str = "never"
    undo: str = ""
    deletes: bool = False          # its facts can carry a deletion plan (the person only, design 3.10)

    def codes(self) -> FrozenSet[str]:
        return self.blockers | self.situation | self.security


_FS = frozenset
_DEVICE = _FS({"device_not_trusted", "host_key_unknown", "device_host_key_changed", "device_host_down",
               "device_port_closed", "device_auth_failed", "device_busy"})
_BUILD_BLOCKERS = _FS({"target_revoked", "sandbox_off", "module_flags_undecided", "offline_mode", "gated_no_access", "unknown_repository",
                       "no_convertible_weights", "disk_full", "commit_required"})
_BUILD_SITUATION = _FS({"disk_tight", "download_large", "host_fit_tight", "host_fit_does_not_fit", "target_fit_tight",
                        "target_fit_does_not_fit", "image_build_needed", "long_build"})
_BUILD_SECURITY = _FS({"pickle_weights", "base_image_unofficial", "base_image_unpinned", "target_unreviewed",
                       "first_build_unconfirmed", "preflight_error", "facts_unknown", "gated_model", "base_model_gated",
                       "license_restrictive", "license_unknown"})
TOOL_FACTS: Dict[str, ToolFacts] = {
    "start_build": ToolFacts(_BUILD_BLOCKERS, _BUILD_SITUATION, _BUILD_SECURITY, "builds",
                             "running: stop the build; done: move the result to the trash"),
    "start_recipe_build": ToolFacts(_BUILD_BLOCKERS, _BUILD_SITUATION, _BUILD_SECURITY, "builds",
                                    "as start_build"),
    # a tuning run is a build (its look-up is start_build's plan) and the person's alone: never under a delegation
    "start_tuning": ToolFacts(_BUILD_BLOCKERS, _BUILD_SITUATION, _BUILD_SECURITY, "never",
                              "running: stop the run; done: move its report to the trash"),
    "get_tuning_report": ToolFacts(delegable="not_needed", undo="nothing to undo"),
    "download_hf_file": ToolFacts(
        _FS({"gated_no_access", "file_not_in_repo", "unsafe_filename", "size_unknown", "disk_full", "offline_mode",
             "commit_required", "unknown_repository"}),
        _FS({"disk_tight", "download_large"}),
        _FS({"pickle_weights", "facts_unknown", "gated_model", "base_model_gated", "license_restrictive",
             "license_unknown"}), "downloads", "running: stop; done: move the file to the trash"),
    "add_pack_from_index": ToolFacts(
        _FS({"offline_mode", "index_stale", "pack_unknown", "pack_revoked", "pack_rejected", "disk_full",
             "snapshot_no_room"}),
        _FS({"disk_tight", "embedding_model_download"}),
        _FS({"target_pack_community", "base_image_unofficial", "base_image_unpinned", "vendor_soft_cap_exceeded"}),
        "downloads", "remove the pack (deletion dialog)"),
    "export_pack": ToolFacts(_FS({"no_signing_key"}), _FS(), _FS({"signs_as_you"}), "never",
                             "delete the exported file (deletion dialog)"),
    # the web search asks each time and is no delegation's business: the question leaves the computer; nothing to undo
    "web_search": ToolFacts(delegable="never", undo="nothing to undo"),
    # reading GitHub's issues of the manifest's projects: the question leaves the computer, nothing is written
    "search_upstream": ToolFacts(delegable="never", undo="nothing to undo"),
    # a pull request upstream: public, in the person's GitHub account; asked every call, never delegated
    "upstream_pull_request": ToolFacts(delegable="never",
                                       undo="the person deletes the branch or closes the pull request on GitHub"),
    # a stored page's claim needs no question; an issue or pull request is read from GitHub first (offline: not at all)
    "propose_archive_claim": ToolFacts(_FS({"offline_mode", "ingest_notice_unread"}), delegable="not_needed",
                                       undo="the person deletes the entry in the archive window"),
    # a correction of the knowledge base or the archive: the person decides each one in the framework's own window
    "propose_knowledge_correction": ToolFacts(delegable="never",
                                              undo="the person undoes it in the list of corrections"),
    "crawl_docs_site": ToolFacts(
        _FS({"ingest_notice_unread", "offline_mode", "knowledge_off", "url_not_public", "crawl_caps", "crawl_quota",
             "crawl_running", "snapshot_no_room"}),
        # no warning counts knowledge snapshots: they have no limit and none is deleted by itself (sixth round); the
        # disk room of the snapshot taken first is checked (eighth round, answer 2)
        _FS({"embedding_model_download", "many_pages", "disk_tight"}), _FS(), "knowledge",
        "running: stop; done: restore the snapshot taken before (backup first)"),
    "restore_knowledge_snapshot": ToolFacts(_FS({"snapshot_unknown", "knowledge_off", "disk_full",
                                                 "snapshot_no_room"}), _FS({"disk_tight"}), _FS(),
                                            "knowledge", "restore the backup snapshot"),
    "index_framework_docs": ToolFacts(_FS({"knowledge_off", "snapshot_no_room"}),
                                      _FS({"disk_tight", "embedding_model_download"}), _FS(),
                                      "knowledge",
                                      "running: stop; done: restore the snapshot taken before (backup first)"),
    "create_deploy_package": ToolFacts(_FS({"disk_full", "image_problem", "artifact_unknown"}), _FS({"disk_tight"}),
                                       _FS(), "builds",
                                       "delete the package (deletion dialog)"),
    "deploy_to_device": ToolFacts(_DEVICE | {"runtime_other_line", "model_not_for_board"},
                                  _FS({"device_model_replaced"}), _FS(),
                                  "devices", "cannot: the files are on the board; remove them there"),
    "probe_local_hardware": ToolFacts(delegable="hardware", undo="nothing to undo"),
    "probe_remote_device": ToolFacts(_DEVICE, delegable="devices", undo="nothing to undo"),
    "create_target_module": ToolFacts(_FS(), _FS({"untested_module"}),
                                      _FS({"base_image_unofficial", "base_image_unpinned",
                                           "vendor_soft_cap_exceeded"}), "hardware",
                                      "move the module to the trash"),
    "propose_healing_fix": ToolFacts(delegable="builds"),
    # no healing strategy deletes anything: a full Docker disk (docker_prune) is a manual step that points to the
    # person's list in 'llm-cli doctor --fix --tier 2' (framework_tools.DESTRUCTIVE_STRATEGIES is empty)
    "resolve_healing": ToolFacts(_FS({"proposal_missing"}), delegable="builds",
                                 undo="config_adjustment: set the setting back"),
    "cancel_build": ToolFacts(delegable="own_work"),
    "cancel_job": ToolFacts(delegable="own_work"),
    "update_settings": ToolFacts(_FS({"setting_loosens", "setting_invalid"}), delegable="settings",
                                 undo="set the old value back"),
    "delete_artifact": ToolFacts(_FS({"artifact_unknown", "artifact_busy"}), deletes=True, delegable="never",
                                 undo="restore from the trash"),
    "remove_pack": ToolFacts(_FS({"pack_unknown"}), deletes=True, delegable="never",
                                undo="restore from the trash"),
    "restore_from_trash": ToolFacts(_FS({"trash_unknown", "trash_not_yours"}), delegable="trash",
                                    undo="move it back (deletion dialog)"),
    "build_local_runtime": ToolFacts(_FS({"toolchain_missing", "offline_mode", "disk_full", "model_unpinned"}),
                                     _FS({"long_build", "download_large"}), _FS(), "runtime"),
    "start_local_runtime": ToolFacts(_FS({"runtime_not_built", "model_not_downloaded"}), delegable="runtime",
                                     undo="stop it again"),
    "stop_local_runtime": ToolFacts(delegable="runtime", undo="start it again"),
    "run_benchmark": ToolFacts(_FS({"not_gguf", "artifact_unknown", "model_not_downloaded"}), _FS(),
                               _FS({"untrusted_model_native"}), "runtime"),
    "deploy_device_runtime": ToolFacts(_DEVICE | {"offline_mode"}, _FS({"device_runtime_replaced"}), _FS(),
                                       "devices", "switch back to the previous runtime"),
    "run_device_benchmark": ToolFacts(_DEVICE | {"no_device_runtime", "no_device_model", "device_model_unset"}, _FS(),
                                      _FS({"untrusted_model_native"}), "devices"),
    # the board bundle: the plan reads only; every deploy is the person's in the framework's own window
    "bundle_plan": ToolFacts(_FS({"device_not_trusted", "host_key_unknown", "device_host_key_changed"}),
                             delegable="not_needed", undo="nothing to undo"),
    "bundle_deploy": ToolFacts(_DEVICE, delegable="never",
                               undo="roll back or uninstall it in the Board bundle window"),
    # the person's harness runs: read only, scrubbed; starting, answering and stopping are the person's
    "harness_report": ToolFacts(delegable="not_needed", undo="nothing to undo"),
    # the framework's log: read only, by labels, every text untrusted
    "read_framework_log": ToolFacts(delegable="not_needed", undo="nothing to undo"),
    # a block proposed from a model: read only (a note is kept as AI text for the person); the person writes it
    "propose_bundle_block": ToolFacts(_FS({"offline_mode"}), delegable="not_needed", undo="nothing to undo"),
    "answer_approval": ToolFacts(delegable="never"),
    # Only harmless repairs, every call asked. Extension point M3a/M6 (with WP11): the blockers repair_manual,
    # repair_needs_person and wrong_account, and the delegation group "repairs" for harmless repairs only.
    "run_mojo_miracle": ToolFacts(delegable="never", undo="set the folder's mode or the active build back"),
    # The window's forms (W4): the person is at the window, so a fill is asked or allowed by their own setting for the
    # caller; whether a delegation group covers it is decided with the delegation package (WP11).
    "gui": ToolFacts(_FS({"gui_not_open"}), delegable="never", undo="Undo the AI changes above the form (one click)"),
}


# --- helpers for the tools' look-ups ---------------------------------------------------------------------------------

def warn(code: str, **numbers: Any) -> CallWarning:
    """A warning of the catalogue with its numbers (closed values only). A code the catalogue does not know is a
    programming error: it is refused here, so it can never slip through as a warning of no kind."""
    if code not in WARNINGS:
        raise ValueError(f"unknown warning code {code!r}: add it to orchestrator/tools/facts_catalog.py first")
    clash = sorted(set(numbers) & RESERVED_NUMBERS)
    if clash:  # they would collide with the text lookup's own parameters (ui_text(key, lang, **values))
        raise ValueError(f"warning {code}: {', '.join(clash)} cannot be a number's name")
    return CallWarning(code, dict(numbers))


def gb_number(value: Optional[float]) -> float:
    """Bytes as decimal gigabytes with one decimal, for a warning's numbers."""
    return round(float(value or 0) / GB, 1)


def size_class(size_bytes: Optional[int]) -> str:
    """The smallest size class that holds `size_bytes` ("5gb" ... "200gb", "any" above, "unknown" without a size): a
    stable number for the decision digest, so a cache that grows never makes a question new."""
    if not isinstance(size_bytes, int) or isinstance(size_bytes, bool) or size_bytes < 0:
        return "unknown"
    for limit in SIZE_CLASSES:
        if size_bytes <= limit * GB:
            return f"{limit}gb"
    return "any"


def person_action_text(code: str, lang: Optional[str] = None) -> str:
    """What the person can do about a blocker, in their language ("" when nothing but waiting helps)."""
    spec = BLOCKERS.get(code)
    if spec is None or not spec.person_action:
        return ""
    from orchestrator.utils.localization import ui_text
    text = ui_text(spec.person_action, lang)
    return "" if text == spec.person_action else text


def blocked(code: str, message: str, next: str = "", *, reason: str = "", field: str = "", quoted: str = "",
            details: Optional[Mapping[str, Any]] = None):
    """The refusal of a blocker (a ToolError): the catalogue's reason code (or one of its `also` codes for a site that
    has always said so), the blocker code, the AI's next step and the person's action (English framework text; the
    chat localizes it from the code). A resolving tool makes the next step name it."""
    from orchestrator.tools.registry import ToolError
    spec = BLOCKERS.get(code)
    if spec is None:
        raise ValueError(f"unknown blocker code {code!r}: add it to orchestrator/tools/facts_catalog.py first")
    if reason and reason != spec.reason_code and reason not in spec.also:
        raise ValueError(f"blocker {code} is refused with {spec.reason_code}, not {reason}")
    if spec.resolved_by and spec.resolved_by not in next:
        next = (next + " " if next else "") + f"Call {spec.resolved_by} first."
    error = ToolError(message, code=reason or spec.reason_code, next=next, field=field, quoted=quoted,
                      blocker=code, person_action=person_action_text(code, "en"),
                      details=dict(details) if details is not None else None, steps=blocker_steps(code))
    return error


def with_blocker(error: Any, code: str) -> Any:
    """An existing refusal marked as the blocker `code` (its message and next step stay; the person's action is added).
    Returns the error."""
    if code not in BLOCKERS:
        raise ValueError(f"unknown blocker code {code!r}")
    error.blocker = code
    error.person_action = person_action_text(code, "en")
    if blocker_steps(code) and not getattr(error, "steps", ()):
        from orchestrator.utils.next_steps import as_next_steps
        error.steps = as_next_steps(blocker_steps(code))
    return error


def blocker_steps(code: str) -> Tuple[str, ...]:
    """The next step of a blocker as catalogue ids (empty when nothing but waiting helps)."""
    spec = BLOCKERS.get(code)
    return (spec.step,) if spec is not None and spec.step else ()


def warnings_of(facts: Any) -> Tuple[List[CallWarning], List[CallWarning]]:
    """(situation warnings, security and legal warnings) of a call's facts."""
    situation, person = [], []
    for w in getattr(facts, "warnings", ()) or ():
        (situation if w.kind == "situation" else person).append(w)
    return situation, person


def facts_unknown(*what: str) -> CallWarning:
    """The security warning for facts a security or legal check needs and could not get (design 4.6): `what` from
    UNKNOWN_FACTS (Hugging Face did not answer, no licence, unknown weight format, base model unknown)."""
    names = [w for w in UNKNOWN_FACTS if w in what]
    if not names or len(names) != len(set(what)):
        raise ValueError(f"facts_unknown names one or more of {', '.join(UNKNOWN_FACTS)}")
    if "huggingface" in names:  # the Hub did not answer: its licence and base model are unknown with it
        names = [w for w in names if w not in ("licence", "base_model")]
    return warn("facts_unknown", unknown="+".join(names))


# Closed words in a warning's numbers and the text keys the person reads instead (orchestrator/utils/l10n_facts.py):
# the AI keeps the word ("base_model+licence", "pip_packages"), the person never sees a code.
PERSON_WORDS: Dict[str, Tuple[str, str]] = {"facts_unknown": ("unknown", "unknown."),
                                            "vendor_soft_cap_exceeded": ("what", "vendor_list.")}


def person_words(code: str, numbers: Mapping[str, Any], lang: Optional[str] = None) -> Dict[str, str]:
    """The person's words for the closed words of a warning's numbers (CallWarning.person_text uses them): each word
    of a '+'-joined value by its localized text, a word without one as "something else"; {} for every other code."""
    entry = PERSON_WORDS.get(code)
    if entry is None:
        return {}
    value = numbers.get(entry[0])
    if not isinstance(value, str) or not value:
        return {}
    from orchestrator.utils.localization import ui_text
    name, prefix = entry
    words = []
    for word in value.split("+"):
        text = ui_text(prefix + word, lang)
        words.append(text if text != prefix + word else ui_text(prefix + "other", lang))
    return {name: ", ".join(dict.fromkeys(words))}


__all__ = ["BLOCKERS", "BlockerSpec", "DELEGATION_RULES_VERSION", "LARGE_DOWNLOAD_BYTES",
           "MANY_PAGES", "NUMBER_KEYS", "PERSON_WORDS", "SECURITY_LEGAL", "TOOL_FACTS", "ToolFacts", "UNKNOWN_FACTS",
           "WARNINGS", "WarningSpec", "blocked", "blocker_steps", "facts_unknown", "gb_number", "person_action_text",
           "person_words", "size_class", "warn", "warnings_of", "with_blocker"]
