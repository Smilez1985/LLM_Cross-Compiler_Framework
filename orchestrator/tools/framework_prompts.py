#!/usr/bin/env python3
"""
The framework's MCP prompts (design 4.3): Ditto's tasks for an external client in Ditto's role, with the same task
text (orchestrator/llm/task_prompts.py) and the same knowledge context Ditto gets (DESIGN round 1 item 5).

A prompt grants nothing: every step still goes through the tools and their permissions. Each prompt is two user
messages: first its instructions, a constant written by the framework (no argument value, no external text), then
the context the server put together, where every value from outside the framework (the arguments, target texts,
build logs, probes, knowledge excerpts) is inside a wrap_untrusted block. Every prompt carries the honest-"cannot"
rule. A prompt is listed only when every tool it leads to is registered, so it never sends a model to a tool that
does not exist (add_board waits for create_target_module, deploy_to_board for the deploy tools). Like a resource, a
prompt shows nothing a read tool may not: one whose context holds what a read tool returns (PromptSpec.reads) follows
that tool's permission, and knowledge excerpts come only while search_knowledge is allowed for the caller.
"""

import json
from typing import Any, Dict, List, Optional, Tuple

from orchestrator.llm.task_prompts import (CANNOT_RULE, FRAMEWORK, HEALING_TASK, MODULE_TASK, OPTIMIZER_TASK,
                                           format_listing, healing_parts, healing_query, knowledge_excerpts,
                                           module_parts, module_query, optimizer_parts)
from orchestrator.tools.framework_resources import existing_docs
from orchestrator.tools.policy import Decision
from orchestrator.tools.registry import PromptArg, PromptSpec, ResourceUnknown, ToolContext, ToolError, ToolRegistry
from orchestrator.utils.untrusted import UNTRUSTED_RULE, wrap_untrusted

CLIENT_ROLE = ("You are connected to the LLM Cross-Compiler Framework over MCP and do this task for the user, as the "
               f"framework's own assistant Ditto does it. {FRAMEWORK} ")
CLOSING = "\n\n" + CANNOT_RULE + "\n\n" + UNTRUSTED_RULE

ASK_INSTRUCTIONS = (
    CLIENT_ROLE + "Answer the user's question about the framework. For facts about targets, boards, builds, built "
    "models and this installation, call the framework's read tools (list_targets, get_target_capabilities, "
    "list_build_requests, get_build_status, read_build_log, list_artifacts, run_mojo_oracle, search_knowledge, "
    "get_status) "
    "instead of answering from memory, and use the documentation resources listed below. The knowledge base Ditto "
    "uses is yours too: search_knowledge gives excerpts with their source, list_knowledge_sources what it holds, "
    "read_knowledge_source more of one source. You may add your own "
    "knowledge; say which part comes from the framework. Answer in the language of the question, concisely."
    + CLOSING)
CHECK_INSTRUCTIONS = (
    CLIENT_ROLE + "Check the framework's installation with run_mojo_oracle (Mojo Oracle, read-only). Tell the user in "
    "plain words what it found: for each warning and error what it is, where (its label), why it matters and what Mojo "
    "Miracle can do about it (repair.how and repair.summary). Leave nothing out. Call run_mojo_miracle only for a "
    "problem whose repair.how is 'miracle', and only when the user asked for the repair; the framework shows them the "
    "plan first. When a deletion is needed, say that the user chooses what is deleted in the framework (no tool "
    "deletes); when the user or an administrator must act, give the fix hint and say who; when nothing repairs it "
    "automatically, say so honestly. Never say a problem is repaired unless run_mojo_miracle returned the outcome "
    "'repaired'; for any other outcome give its reason."
    + CLOSING)
CHECK_CONTEXT = ("Mojo Oracle checks Python, Docker and buildx, free disk space, the targets, the state folder, the "
                 "secrets store and keyring, the tool permissions, MCP tokens and audit log, the chat feed, the "
                 "calibration data, community packs, knowledge snapshots and the local llama.cpp runtime.")
CONVERT_INSTRUCTIONS = (
    CLIENT_ROLE + "Convert a model for a board. 1. Use only the formats, boards and quantization types the target's "
    "capabilities below list (get_target_capabilities shows them again; list_targets shows the other targets). "
    "2. The model is a Hugging Face repo id (owner/name), or a local model the person put into a folder the AI may "
    "use: list_local_files shows them with an id and a <label>:<relative path> reference; never a path. To find a "
    "Hugging Face model use search_hf_models, which by default (gated: free) lists only models that download without "
    "accepting conditions; use gated=any only when the user wants a gated model. get_hf_model_info shows licence, "
    "gating, size and files; for a single file (a GGUF-only repository) use download_hf_file and build the "
    "downloaded file by its id. 3. Tell the user what you will build "
    "(model, target, format, board, quantization), then call start_build; the person confirms it if their "
    "permissions ask. 4. Follow the build with get_build_status and wait_seconds=50 until it ends; if it waits for a "
    "self-healing decision, show the proposal to the user and call resolve_healing only with their decision. "
    "5. Show the result with list_artifacts. Deploy only when the user asks for it (create_deploy_package, then "
    "deploy_to_device to a device the person trusted and paired; list_devices shows them). A board nobody has "
    "measured is no reason to refuse: say that its fit is unknown."
    + CLOSING)
RECOMMEND_INSTRUCTIONS = (
    CLIENT_ROLE + OPTIMIZER_TASK + " Give the format, the quantization type, an optimization level (balanced, "
    "speed, size, aggressive or fast) and your reason. Check your recommendation with check_build_request: it shows "
    "the download size, whether the disk holds the build and an estimate of whether this computer and the board can "
    "take it (an unmeasured board is no reason to refuse; say that its fit is unknown). Start the build with "
    "start_build only when the user agrees; check the target with get_target_capabilities if anything is unclear."
    + CLOSING)
DIAGNOSE_INSTRUCTIONS = (
    CLIENT_ROLE + HEALING_TASK + " Give the user what went wrong, the cause, one fix as a manual step for them and "
    "how sure you are, and hand the same to the framework with propose_healing_fix (summary, root_cause, "
    "manual_step, confidence), which shows it to the person as a manual step written by you. Never run the fix and "
    "never present it as something the framework runs. More of the log comes "
    "from read_build_log, the state from get_build_status. If the build waits for a self-healing decision "
    "(pending_healing in get_build_status), show that proposal to the user and call resolve_healing only with their "
    "explicit decision." + CLOSING)
ADD_BOARD_INSTRUCTIONS = (
    CLIENT_ROLE + MODULE_TASK + " Show the user the whole definition with base_image_reason and assumptions, then "
    "create it with create_target_module; the person confirms every module. If information about the hardware is "
    "missing, read the framework's documentation links for it (lcf://knowledge/doc-sources/<probe id>, or "
    "lcf://knowledge/doc-sources) and offer the user to add them with crawl_docs_site, which the person confirms."
    + CLOSING)
DEPLOY_INSTRUCTIONS = (
    CLIENT_ROLE + "Deploy a built model to a device. A device must be trusted and paired by the person in the "
    "framework's GUI or CLI first; you can never trust a device or its host key. list_devices shows the devices "
    "(use the label the person gave when you talk about one). Create the package with create_deploy_package and wait "
    "for its job with get_job_status; then deploy it with deploy_to_device and follow that job too. The person "
    "confirms each deploy and sees the device's host key and the package's hash. If a device is not usable "
    "(not paired, or its host key changed), tell the user what the person has to do in the GUI or the CLI." + CLOSING)

OFFLINE_INSTRUCTIONS = (
    CLIENT_ROLE + "Set up Ditto's offline assistant on this computer: the framework's self-built llama.cpp server with "
    "a catalog model. 1. Look at the hardware, the planned builds and the recommended model tier below (get_status "
    "with the local_runtime and host sections shows them again). 2. Build the server with build_local_runtime "
    "(backend auto unless the user wants another; model_tier: the recommended tier) and follow its job with "
    "get_job_status. If it is refused because a toolchain part is missing, tell the user the command the refusal names: "
    "only the person installs toolchains and accepts licences. 3. Start the server with start_local_runtime. 4. If the "
    "user wants numbers, run_benchmark (kind: the tier speed) measures the tier's speed. These tools are optional: if one "
    "is not available, say that the person enables it in the tool permissions. Never ask for a prebuilt download: the "
    "server is always built from the pinned source." + CLOSING)


def _block(label: str, text: str, source: str, max_len: int = 4000) -> str:
    return f"{label}:\n" + wrap_untrusted(text, source, max_len=max_len)


# Said instead of the excerpts when the caller may not search the knowledge base without a question: a prompt shows
# nothing the read tool search_knowledge may not (framework text, outside any untrusted block).
NO_KNOWLEDGE = ("Knowledge-base excerpts are left out: your tool permissions do not allow search_knowledge without a "
                "question.")
NO_MODEL = ("Knowledge-base excerpts are left out: the knowledge base's search model is not on this computer yet, and "
            "a prompt never downloads it (about a gigabyte).")


def _knowledge_enabled(framework) -> bool:
    config = getattr(framework, "config", None)
    try:
        return bool(config.get("enable_rag_knowledge", False)) if config is not None else False
    except Exception:
        return False


def _knowledge_on(framework) -> Any:
    """The knowledge base Ditto would use (None when the person switched it off)."""
    if not _knowledge_enabled(framework):
        return None
    ensure = getattr(framework, "ensure_rag_manager", None)
    try:
        return ensure() if callable(ensure) else getattr(framework, "rag_manager", None)
    except Exception:
        return None


def _yes(value: Optional[str]) -> bool:
    return str(value or "").strip().lower() in ("yes", "true", "1", "y", "ja")


def register_framework_prompts(registry: ToolRegistry, framework,
                               probe_text=None) -> ToolRegistry:
    """`probe_text(probe_id)`: the scrubbed text of an imported probe (the probe store, design T5); None until then."""
    service = getattr(framework, "build_service", None)

    def builds() -> Any:
        """The framework's build service, which every prompt about a target or a build asks."""
        if service is None:
            raise ToolError("The build service is not available.", code="failed",
                            next="Tell the person; run_mojo_oracle shows why.", steps=("mojo.oracle",))
        return service

    def capabilities(target: str):
        builder = builds()
        try:
            tid = builder.resolve_target(target)
            return tid, builder.capabilities(tid)
        except Exception as e:  # an unknown target: the prompt says so with the targets there are
            raise ResourceUnknown(str(e), next="Call list_targets for the targets you can use.") from None

    def caps_text(caps) -> str:
        return json.dumps(caps.model_dump(mode="json"), ensure_ascii=False)

    def knowledge(ctx: ToolContext, query: str, **kwargs: Any) -> Tuple[str, str]:
        """(excerpts, note): the knowledge context Ditto gets, only while this caller may use search_knowledge
        without a question; otherwise no excerpts and a note that says why."""
        if not _knowledge_enabled(framework):
            return "", ""
        try:
            allowed = registry.decide(registry.get("search_knowledge"), None, ctx) == Decision.ALLOW
        except ToolError:  # no such tool in this registry: nothing to follow, so nothing is shown
            allowed = False
        if not allowed:
            return "", NO_KNOWLEDGE
        # A prompt never starts the one-time download of the knowledge base's models (about a gigabyte, next-fixes
        # 119): like search_knowledge it reads with the models on this computer only, and says so when they are not.
        from orchestrator.Core.rag_manager import local_models_only
        with local_models_only():
            rag = _knowledge_on(framework)
            excerpts = knowledge_excerpts(rag, query, **kwargs)
        if not excerpts and rag is not None:
            check = getattr(rag, "embedding_download", None)
            if callable(check) and check()[0]:
                return "", NO_MODEL
        return excerpts, ""

    def with_note(parts: List[str], note: str) -> str:
        return "\n\n".join(parts + ([note] if note else []))

    def ask(args: Dict[str, str], ctx: ToolContext) -> str:
        docs = ", ".join(f"lcf://docs/{name}" for name in existing_docs(framework)) or "none in this installation"
        parts = [_block("The user's question", args["question"], "question", 2000),
                 f"Documentation resources of this installation: {docs}"]
        known, note = knowledge(ctx, args["question"])
        if known:
            parts.append("Knowledge-base excerpts:\n" + known)
        return with_note(parts, note)

    def convert(args: Dict[str, str], ctx: ToolContext) -> str:
        tid, caps = capabilities(args["target"])
        parts = [_block("Model", args["model"], "model name", 500),
                 _block("Target and board", f"{tid}" + (f", board {args['board']}" if args.get("board") else ""),
                        "target", 500),
                 _block("The target's capabilities", caps_text(caps), "target capabilities", 12000)]
        return "\n\n".join(parts)

    def recommend(args: Dict[str, str], ctx: ToolContext) -> str:
        tid, caps = capabilities(args["target"])
        board = args.get("board") or None
        options = {fmt: cap.quantizations_for(board) for fmt, cap in caps.formats.items()
                   if not board or board in caps.boards_for(fmt)}
        notes = {fmt: f"{cap.label}; input: {', '.join(cap.input)}" + (f"; {cap.notes}" if cap.notes else "")
                 for fmt, cap in caps.formats.items()}
        known, note = "", ""
        if _yes(args.get("use_knowledge")):
            known, note = knowledge(ctx, f"{tid} {board or ''} {args['model']} quantization performance", rerank=True)
        return with_note(optimizer_parts(args["model"], tid, board, format_listing(options, notes), known), note)

    def diagnose(args: Dict[str, str], ctx: ToolContext) -> str:
        builder = builds()
        status = builder.get_status(args["request_id"])
        log = "\n".join(builder.log_tail(args["request_id"], 2000).lines)
        context = json.dumps({k: v for k, v in status.model_dump(mode="json").items()
                              if k in ("request_id", "status", "stage", "errors", "warnings", "pending_healing")},
                             ensure_ascii=False)
        known, note = knowledge(ctx, healing_query(log), limit=3, rerank=False)
        return with_note(healing_parts(log, context, known), note)

    def add_board(args: Dict[str, str], ctx: ToolContext) -> str:
        probe = ""
        if args.get("probe_id"):
            probe = probe_text(args["probe_id"]) if probe_text is not None else None
            if probe is None:
                raise ResourceUnknown(f"There is no probe '{args['probe_id']}'.",
                                      next="Import the board's probe with 'llm-cli scan --import FILE' or in the GUI, "
                                           "or name the board and its SoC.")
        # As Ditto's generate_module: never reranked (the cross-encoder dropped the relevant excerpts for this query).
        known, note = knowledge(ctx, module_query(probe, args.get("board", "")), rerank=False)
        return with_note(module_parts(probe, args.get("board", ""), known), note)

    def deploy(args: Dict[str, str], ctx: ToolContext) -> str:
        parts = [_block("Built model", args["artifact_id"], "artifact id", 200)]
        if args.get("device_id"):
            parts.append(_block("Device", args["device_id"], "device id", 200))
        parts.append(_block("Trusted devices (list_devices)", trusted_devices(ctx), "device list", 4000))
        return "\n\n".join(parts)

    def trusted_devices(ctx: ToolContext) -> str:
        """The trusted devices by id and label, only while this caller may read list_devices without a question."""
        try:
            allowed = registry.decide(registry.get("list_devices"), None, ctx) == Decision.ALLOW
        except ToolError:
            allowed = False
        if not allowed:
            return "not shown: call list_devices"
        from orchestrator.runtime.device.trusted import TrustedDevices
        try:
            rows = TrustedDevices.for_framework(framework).list()
        except Exception:  # noqa: BLE001
            rows = []
        return "\n".join(f"{d.device_id}: {d.label}" + ("" if d.paired else " (not paired)") for d in rows) or \
            "none yet: the person trusts and pairs a device in the GUI or the CLI"

    def offline(_args: Dict[str, str], ctx: ToolContext) -> str:
        from orchestrator.runtime.llama_server import LocalLLMRuntime
        try:
            rt = LocalLLMRuntime.from_framework(framework)
            hardware = rt.hardware().summary()
            backend, reason = rt.recommend_backend()
            advice = rt.tier_advice()   # the one advice of every surface (runtime/tier_advice.py)
            model = advice.model
            installed = rt.installed()
            heading = {"recommended": "Recommended model tier", "usable": "Model tier offered as usable",
                       "candidate": "Model tier to evaluate first (not offered to Ditto yet)",
                       "failed": "Model tier that failed here (not offered to Ditto)"}[advice.state]
            facts = [f"Hardware: {hardware}", f"Planned builds: CPU build, then {backend} ({reason})",
                     f"{heading}: {model.tier} ({model.file}): {advice.text()}",
                     "Built already: " + (f"{installed.name} ({installed.backend}, {installed.label})"
                                          if installed is not None else "nothing yet")]
        except Exception as e:  # noqa: BLE001 - a probe that fails: the client asks get_status
            facts = [f"The hardware could not be read here ({e.__class__.__name__}); call get_status."]
        return _block("This computer", "\n".join(facts), "hardware probe", 4000)

    def targets(_args: Dict[str, str], _ctx: ToolContext) -> List[str]:
        try:
            return list(builds().target_choices()[0])
        except Exception:
            return []

    def boards(args: Dict[str, str], _ctx: ToolContext) -> List[str]:
        try:
            found = capabilities(args.get("target", ""))[1]
            return list(found.boards) + list(found.variants)
        except Exception:
            return []

    def own_builds(_args: Dict[str, str], ctx: ToolContext) -> List[str]:
        try:
            return [b.request_id for b in builds().list_requests().builds if b.owner == ctx.actor]
        except Exception:
            return []

    model = PromptArg("model", "Hugging Face repo id (owner/name) or a local model as <label>:<relative path>",
                      required=True, max_chars=512)
    target = PromptArg("target", "Target id, e.g. Rockchip", required=True, max_chars=64)
    board = PromptArg("board", "Board within the target, e.g. rk3588 (optional)", max_chars=64)
    specs = [
        PromptSpec("ask_about_framework", "Ask about the framework",
                   "Answers a question about the framework with its knowledge base, documentation and read tools.",
                   ASK_INSTRUCTIONS, (PromptArg("question", "Your question (free text)", required=True,
                                                max_chars=2000),), ask,
                   tools=("list_targets", "get_target_capabilities", "list_build_requests", "get_build_status",
                          "read_build_log", "list_artifacts", "run_mojo_oracle", "search_knowledge", "get_status",
                          "list_knowledge_sources", "read_knowledge_source")),
        PromptSpec("check_installation", "Check the installation",
                   "Runs Mojo Oracle, explains every problem it found and repairs a harmless one with Mojo Miracle "
                   "when you ask.", CHECK_INSTRUCTIONS, (), lambda _args, _ctx: CHECK_CONTEXT,
                   tools=("run_mojo_oracle", "run_mojo_miracle")),
        PromptSpec("convert_model_for_board", "Convert a model for a board",
                   "Checks the target, starts the build, follows it and shows the result.", CONVERT_INSTRUCTIONS,
                   (model, target, board), convert,
                   tools=("list_targets", "get_target_capabilities", "start_build", "get_build_status",
                          "resolve_healing", "list_artifacts", "list_local_files", "search_hf_models",
                          "get_hf_model_info", "download_hf_file"),
                   completions={"target": targets, "board": boards}, reads=("get_target_capabilities",)),
        PromptSpec("recommend_build_settings", "Recommend build settings",
                   "Recommends format, quantization and optimization for a model on a target (Ditto's optimizer task).",
                   RECOMMEND_INSTRUCTIONS,
                   (model, target, board, PromptArg("use_knowledge", "yes to add knowledge-base excerpts (default no)",
                                                    max_chars=8)), recommend,
                   tools=("get_target_capabilities", "check_build_request", "start_build"),
                   completions={"target": targets, "board": boards, "use_knowledge": lambda a, c: ["yes", "no"]},
                   reads=("get_target_capabilities",)),
        PromptSpec("diagnose_build_failure", "Diagnose a failed build",
                   "Analyzes a failed build with its log and knowledge excerpts and proposes one fix as a manual step "
                   "(Ditto's self-healing task).", DIAGNOSE_INSTRUCTIONS,
                   (PromptArg("request_id", "The build request, e.g. req_1a2b3c4d", required=True, max_chars=64),),
                   diagnose, tools=("get_build_status", "read_build_log", "resolve_healing", "propose_healing_fix"),
                   completions={"request_id": own_builds}, reads=("get_build_status", "read_build_log")),
        PromptSpec("add_board", "Add a board",
                   "Proposes a target module for a board from its probe or from its name and SoC (Ditto's module "
                   "task).", ADD_BOARD_INSTRUCTIONS,
                   (PromptArg("probe_id", "An imported probe of the board (optional)", max_chars=64),
                    PromptArg("board", "The board and its SoC, when there is no probe (free text, last)",
                              max_chars=1000)), add_board, tools=("create_target_module",)),
        PromptSpec("deploy_to_board", "Deploy to a board",
                   "Packages a built model and deploys it to a device the person trusted and paired.",
                   DEPLOY_INSTRUCTIONS,
                   (PromptArg("artifact_id", "The built model", required=True, max_chars=64),
                    PromptArg("device_id", "A paired device (optional)", max_chars=64)), deploy,
                   tools=("create_deploy_package", "deploy_to_device")),
        PromptSpec("set_up_offline_assistant", "Set up the offline assistant",
                   "Builds and starts Ditto's self-built local model server on this computer with a catalog model "
                   "(the optional local runtime tools).", OFFLINE_INSTRUCTIONS, (), offline,
                   tools=("build_local_runtime", "start_local_runtime", "run_benchmark", "get_status",
                          "get_job_status")),
    ]
    for spec in specs:
        registry.register_prompt(spec)
    return registry
