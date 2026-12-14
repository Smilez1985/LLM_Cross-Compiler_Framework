#!/usr/bin/env python3
"""
Every tool name of this framework's catalogue (DESIGN, MCP server, tools and permissions; design section 2.1: the core,
optional and later tools; pinned by tests/test_tool_catalogue.py). A new tool joins this set and the test, so the
catalogue stays one deliberate list.

A leaf module of the kernel layer: it imports nothing, so the tool sets (tool_sets.py) check their tool names without
importing the tool definitions; framework_tools.KNOWN_TOOLS is the same set.
"""

from typing import FrozenSet

KNOWN_TOOLS: FrozenSet[str] = frozenset({
    # core
    "list_build_requests", "get_build_status", "read_build_log", "list_artifacts", "get_artifact_details",
    "check_build_request", "start_build", "cancel_build", "resolve_healing", "propose_healing_fix",
    "get_job_status", "cancel_job", "search_hf_models", "get_hf_model_info", "download_hf_file", "list_local_files",
    "search_knowledge", "list_knowledge_sources", "read_knowledge_source", "crawl_docs_site", "index_framework_docs",
    "list_targets", "get_target_capabilities", "get_hardware_probe", "probe_local_hardware", "create_target_module",
    "list_devices", "create_deploy_package", "deploy_to_device",
    "list_packs", "add_pack_from_index", "export_pack", "start_recipe_build",
    "run_mojo_oracle", "run_mojo_miracle", "get_status", "get_settings", "update_settings", "report_cannot_do",
    # the AI's hands in the open window (DESIGN round 8, W4): one tool with an action field, the same for Ditto and
    # MCP clients (orchestrator/tools/tools_gui.py)
    "gui",
    # hidden: the 3.0.0 name of run_mojo_oracle, callable but never listed
    "run_doctor",
    # optional (default deny until the person enables them)
    "delete_artifact", "restore_knowledge_snapshot", "build_local_runtime", "start_local_runtime",
    "stop_local_runtime", "run_benchmark", "deploy_device_runtime", "list_trash", "restore_from_trash",
    "remove_pack", "bundle_plan", "bundle_deploy", "harness_report", "propose_bundle_block",
    "read_framework_log",
    "start_tuning", "get_tuning_report", "web_search", "propose_archive_claim", "search_upstream",
    "upstream_pull_request", "propose_knowledge_correction",
    # later
    "probe_remote_device", "run_device_benchmark",
})


__all__ = ["KNOWN_TOOLS"]
