"""The manifest of the external projects Ditto reads (DESIGN, the source catalogue; decision round 134).

Two guards keep it complete: every GitHub repository the framework's code, targets, configs, scripts, Rust workspace
and workflows name is in the hand-written catalogue (or the developer reference), and the generated part lists exactly
what uv.lock, rust/Cargo.lock, the target templates' Dockerfiles and the workflows hold. The rest checks the readers,
the search, the script's registry facts (with a fake network) and the way Ditto and an MCP client read it."""

import subprocess
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
import yaml

from orchestrator.Core import project_manifest as pm
from orchestrator.tools.audit import AuditLog
from orchestrator.tools.framework_tools import register_framework_tools
from orchestrator.tools.policy import PolicyStore, ToolPolicy
from orchestrator.tools.registry import ToolContext, ToolRegistry

REPO_ROOT = Path(__file__).resolve().parents[1]
SCANNED = ("orchestrator", "targets", "configs", "scripts", "rust", ".github")
SCANNED_SUFFIXES = (".py", ".yml", ".yaml", ".toml", ".sh", ".json", ".md", ".txt", ".cfg", ".ini")
# Not a project the framework uses: its own repository, and the index behind crates.io that cargo-deny names as the
# registry (each crate of it is listed in the generated part).
NOT_PROJECTS = {"smilez1985/llm_cross-compiler_framework", "rust-lang/crates.io-index"}


def _tracked_files():
    out = subprocess.run(["git", "ls-files", *SCANNED], cwd=REPO_ROOT, capture_output=True, text=True, check=True)
    for rel in out.stdout.split():
        if rel == "configs/project_dependencies.yml":
            continue
        if rel.endswith(SCANNED_SUFFIXES) or "Dockerfile" in Path(rel).name:
            yield rel


class TestTheManifestIsComplete:

    def test_every_github_repository_the_framework_names_is_in_the_catalogue(self):
        known = pm.catalogue_repositories()
        missing = {}
        for rel in _tracked_files():
            text = (REPO_ROOT / rel).read_text(encoding="utf-8", errors="ignore")
            for match in pm._GITHUB.finditer(text):
                key = pm.repo_key(match.group(0))
                if key and key not in known and key not in NOT_PROJECTS:
                    missing.setdefault(key, set()).add(rel)
        assert not missing, ("GitHub repositories named in the framework but missing from configs/project_sources.yml "
                             f"(add each with repo_url and license): {missing}")

    def test_the_generated_part_lists_exactly_what_the_locks_and_the_workflows_hold(self):
        expected, listed = pm.expected(), pm.listed()
        for key in pm.GENERATED_PARTS:
            assert listed[key] == expected[key], (
                f"configs/project_dependencies.yml is out of date for {key}: run "
                f"`python scripts/dependency_manifest.py` (missing {sorted(expected[key] - listed[key])[:5]}, "
                f"stale {sorted(listed[key] - expected[key])[:5]})")

    def test_every_catalogue_repository_states_its_licence(self):
        unstated = [p.name for p in pm.load_catalogue() if p.repository and not p.license]
        assert unstated == [], f"catalogue entries with a repository but no license line: {unstated}"

    def test_the_real_manifest_reads_and_finds_the_known_projects(self):
        projects = pm.all_projects()
        assert {p.part for p in projects} == set(pm.PARTS)
        llama = pm.entry("llama.cpp".replace(".", "_"), projects)
        assert llama and llama.repository == "https://github.com/ggml-org/llama.cpp" and llama.license == "MIT"
        assert pm.search("rockchip npu", 3, projects)[0].name == "rkllm_toolkit"
        assert any(p.part == "github action" and p.name == "actions/checkout" for p in projects)


CATALOGUE = {
    "metadata": {"version": "1", "repo_url": "https://github.com/not/a-project"},
    "notes": {"x": {"repo_url": "https://github.com/not/a-note"}},
    "inference_backends": {
        "llama_cpp": {"repo_url": "https://github.com/ggml-org/llama.cpp", "commit": "b1", "license": "MIT",
                      "integration_status": "ACTIVE", "note": "Universal CPU inference.",
                      "docs_workflow": "https://github.com/ggml-org/llama.cpp/blob/master/docs/build.md",
                      "client_repo": "https://github.com/abetlen/llama-cpp-python", "features": ["a"]},
        "no_address": {"note": "nothing to link"},
    },
    "hardware_targets": {
        "rockchip": {"rkllm_toolkit": {"repo_url": "https://github.com/airockchip/rknn-llm", "license": "Rockchip",
                                       "note": "The NPU toolkit for language models."}},
    },
    "package_managers": {"uv": {"url": "https://github.com/astral-sh/uv"}},
}
REFERENCE = {
    "hailo_ai": {"tappas": {"repo_url": "https://github.com/hailo-ai/tappas"},
                 "same": {"repo_url": "https://github.com/ggml-org/llama.cpp"}},
    "inference_backends": {"llama_cpp": {"repo_url": "https://github.com/ggml-org/llama.cpp"}},
    "model_formats": {"spec": {"docs_spec": "https://github.com/ggml-org/llama.cpp/blob/master/docs/build.md"}},
}


@pytest.fixture
def files(tmp_path):
    catalogue, reference = tmp_path / "project_sources.yml", tmp_path / "detailed.yml"
    catalogue.write_text(yaml.safe_dump(CATALOGUE), encoding="utf-8")
    reference.write_text(yaml.safe_dump(REFERENCE), encoding="utf-8")
    deps = tmp_path / "deps.yml"
    deps.write_text(yaml.safe_dump({"python": [{"name": "qdrant-client", "version": "1.0", "source": "uv.lock",
                                                "registry": "https://pypi.org/project/qdrant-client/1.0/",
                                                "repository": "https://github.com/qdrant/qdrant-client",
                                                "license": "Apache-2.0"}],
                                    "rust": [{"name": "sha2", "version": "0.11.3"}]}), encoding="utf-8")
    return catalogue, reference, deps


class TestReading:

    def test_the_catalogue_with_nested_vendors_links_and_skipped_sections(self, files):
        catalogue, _reference, _deps = files
        projects = {p.name: p for p in pm.load_catalogue(catalogue)}
        assert set(projects) == {"llama_cpp", "rkllm_toolkit", "uv"}
        llama = projects["llama_cpp"]
        assert (llama.part, llama.section, llama.version, llama.license, llama.status) == (
            "catalogue", "inference_backends", "b1", "MIT", "ACTIVE")
        assert llama.links == {"docs_workflow": "https://github.com/ggml-org/llama.cpp/blob/master/docs/build.md",
                               "client_repo": "https://github.com/abetlen/llama-cpp-python"}
        assert projects["rkllm_toolkit"].section == "hardware_targets.rockchip"
        assert projects["uv"].repository == "https://github.com/astral-sh/uv"

    def test_a_url_counts_as_the_repository_only_on_github_itself(self, tmp_path):
        catalogue = tmp_path / "sources.yml"
        catalogue.write_text(yaml.safe_dump({"tools": {
            "real": {"url": "https://github.com/a/real"},
            "mirror": {"url": "https://mirror.example/github.com/a/mirror"},
            "lookalike": {"url": "https://github.com.example/a/lookalike"}}}), encoding="utf-8")
        projects = {p.name: p for p in pm.load_catalogue(catalogue)}
        assert projects["real"].repository == "https://github.com/a/real"
        assert projects["mirror"].repository == "" and projects["lookalike"].repository == ""
        assert projects["mirror"].links == {"url": "https://mirror.example/github.com/a/mirror"}, "kept as a link"
        assert pm.on_github("https://www.github.com/x/y") and not pm.on_github("https://[broken")

    def test_the_reference_adds_only_what_the_catalogue_lacks(self, files):
        catalogue, reference, _deps = files
        added = pm.load_reference(reference, pm.load_catalogue(catalogue))
        assert [(p.name, p.section) for p in added] == [("tappas", "reference.hailo_ai")]

    def test_the_repositories_count_links_too(self, files):
        catalogue, reference, _deps = files
        assert pm.catalogue_repositories(catalogue, reference) == {
            "ggml-org/llama.cpp", "abetlen/llama-cpp-python", "airockchip/rknn-llm", "astral-sh/uv",
            "hailo-ai/tappas"}

    def test_the_generated_part_and_the_whole(self, files):
        catalogue, reference, deps = files
        (client, crate) = pm.load_dependencies(deps)
        assert (client.part, client.repository, client.license, client.registry) == (
            "python", "https://github.com/qdrant/qdrant-client", "Apache-2.0",
            "https://pypi.org/project/qdrant-client/1.0/")
        assert (crate.part, crate.version, crate.license) == ("rust", "0.11.3", "")
        everything = pm.all_projects(catalogue, deps, reference)
        assert [p.part for p in everything] == ["catalogue"] * 4 + ["python", "rust"]

    def test_a_missing_or_broken_file_reads_as_empty(self, tmp_path):
        broken = tmp_path / "broken.yml"
        broken.write_text("a: [", encoding="utf-8")
        assert pm.load_catalogue(tmp_path / "none.yml") == [] and pm.load_catalogue(broken) == []
        assert pm.load_dependencies(broken) == [] and pm.listed(broken) == {k: set() for k in pm.GENERATED_PARTS}

    def test_repo_key(self):
        assert pm.repo_key("https://github.com/Owner/Name.git") == "owner/name"
        assert pm.repo_key("https://github.com/ggml-org/llama.cpp/blob/master/x.md") == "ggml-org/llama.cpp"
        assert pm.repo_key("https://docs.github.com/en/rest") == "" and pm.repo_key("") == ""


class TestSearch:

    def test_the_name_counts_most_and_the_catalogue_wins_a_tie(self, files):
        catalogue, reference, deps = files
        projects = pm.all_projects(catalogue, deps, reference)
        assert [p.name for p in pm.search("qdrant", 5, projects)] == ["qdrant-client"]
        assert pm.search("rockchip npu", 5, projects)[0].name == "rkllm_toolkit"
        assert pm.search("llama", 1, projects)[0].name == "llama_cpp"
        tie = [pm.Project("x", "python", note="npu"), pm.Project("y", "catalogue", note="npu")]
        assert [p.name for p in pm.search("npu", 5, tie)] == ["y", "x"]

    def test_no_word_finds_nothing(self, files):
        catalogue, reference, deps = files
        projects = pm.all_projects(catalogue, deps, reference)
        assert pm.search("", 5, projects) == [] and pm.search("?!", 5, projects) == []
        assert pm.search("nothing-like-it", 5, projects) == []

    def test_entry_ignores_case_and_the_separator(self, files):
        catalogue, reference, deps = files
        projects = pm.all_projects(catalogue, deps, reference)
        llama = pm.entry("LLAMA-CPP", projects)
        assert llama is not None and llama.name == "llama_cpp" and pm.entry("nope", projects) is None

    def test_the_lines_name_every_fact(self, files):
        catalogue, _reference, _deps = files
        (llama,) = [p for p in pm.load_catalogue(catalogue) if p.name == "llama_cpp"]
        text = pm.text_of([llama])
        for part in ("llama_cpp (catalogue, inference_backends)", "repository: https://github.com/ggml-org/llama.cpp",
                     "version: b1", "licence: MIT", "docs_workflow: ", "status: ACTIVE", "note: Universal"):
            assert part in text
        assert pm.Project("z", "rust").lines()[3] == "  licence: not stated"


UV_LOCK = """
version = 1
[[package]]
name = "llmcf"
version = "3.4.0"
source = { editable = "." }
[[package]]
name = "pyyaml"
version = "6.0.2"
source = { registry = "https://pypi.org/simple" }
"""
CARGO_LOCK = """
version = 4
[[package]]
name = "llmcf-core"
version = "0.1.0"
[[package]]
name = "sha2"
version = "0.11.3"
source = "registry+https://github.com/rust-lang/crates.io-index"
"""
DOCKERFILE = """FROM debian
RUN pip install --no-cache-dir numpy \\
    sentencepiece && echo done
RUN pip install -r /opt/llama.cpp/requirements.txt
RUN pip install --upgrade pip setuptools wheel
"""
WORKFLOW = """jobs:
  a:
    steps:
      - uses: actions/checkout@0123456789abcdef0123456789abcdef01234567 # v6.0.1
      - uses: github/codeql-action/init@89abcdef0123456789abcdef0123456789abcdef
"""


@pytest.fixture
def checkout(tmp_path):
    (tmp_path / "rust").mkdir()
    (tmp_path / "targets" / "_template").mkdir(parents=True)
    (tmp_path / ".github" / "workflows").mkdir(parents=True)
    (tmp_path / "uv.lock").write_text(UV_LOCK, encoding="utf-8")
    (tmp_path / "rust" / "Cargo.lock").write_text(CARGO_LOCK, encoding="utf-8")
    (tmp_path / "targets" / "_template" / "Dockerfile").write_text(DOCKERFILE, encoding="utf-8")
    (tmp_path / "targets" / "_template" / "Dockerfile.gpu").write_text("RUN pip install numpy\n", encoding="utf-8")
    (tmp_path / ".github" / "workflows" / "ci.yml").write_text(WORKFLOW, encoding="utf-8")
    return tmp_path


class TestInventory:

    def test_the_locks_hold_only_registry_packages(self, checkout):
        assert pm.python_lock(checkout) == [("pyyaml", "6.0.2")]
        assert pm.rust_lock(checkout) == [("sha2", "0.11.3")]

    def test_the_dockerfiles_name_packages_without_requirements_or_pip_itself(self, checkout):
        assert pm.target_image_packages(checkout) == [
            ("numpy", "targets/_template/Dockerfile, targets/_template/Dockerfile.gpu"),
            ("sentencepiece", "targets/_template/Dockerfile")]

    def test_the_workflows_name_each_action_by_repository_with_version_and_commit(self, checkout):
        assert pm.github_actions(checkout) == [
            ("actions/checkout", "v6.0.1", "0123456789abcdef0123456789abcdef01234567"),
            ("github/codeql-action", "", "89abcdef0123456789abcdef0123456789abcdef")]

    def test_expected_uses_the_commit_where_no_version_is_given(self, checkout):
        expected = pm.expected(checkout)
        assert expected["github_actions"] == {("actions/checkout", "v6.0.1"),
                                              ("github/codeql-action", "89abcdef0123456789abcdef0123456789abcdef")}
        assert expected["target_images"] == {("numpy", "unpinned"), ("sentencepiece", "unpinned")}


@pytest.fixture
def script():
    import importlib.util
    spec = importlib.util.spec_from_file_location("dependency_manifest", REPO_ROOT / "scripts" / "dependency_manifest.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class TestTheScript:

    def test_pypi_facts_prefer_the_github_source_and_the_licence_expression(self, script):
        data = {"info": {"project_urls": {"Homepage": "https://example.org", "Source": "https://github.com/a/b"},
                         "license_expression": "MIT", "license": "long text\nhere"}}
        asked = []
        assert script.pypi_facts("b", "1.0", lambda url: asked.append(url) or data) == {
            "repository": "https://github.com/a/b", "license": "MIT"}
        assert asked == ["https://pypi.org/pypi/b/1.0/json"]
        classic = {"info": {"home_page": "https://example.org", "license": "",
                            "classifiers": ["License :: OSI Approved :: BSD License", "Programming Language :: C"]}}
        assert script.pypi_facts("c", "unpinned", lambda url: classic) == {
            "repository": "https://example.org", "license": "BSD License"}
        assert script.pypi_facts("d", "1", lambda url: None) == {"repository": "", "license": ""}
        # github.com only as the address's host: a path or a longer host name that contains it is another site
        posing = {"info": {"project_urls": {"Source": "https://mirror.example/github.com/a/b",
                                            "Repository": "https://github.com.example/a/b",
                                            "Code": "https://www.github.com/a/b"}}}
        assert script.pypi_facts("e", "1", lambda url: posing)["repository"] == "https://www.github.com/a/b"
        assert script.on_github("https://github.com/a/b") and not script.on_github("https://x.example/github.com/a")
        assert not script.on_github("http://[broken") and not script.on_github("")

    def test_crates_facts_take_the_licence_of_the_locked_version_and_pause(self, script):
        data = {"crate": {"repository": "https://github.com/RustCrypto/hashes"},
                "versions": [{"num": "0.11.4", "license": "X"}, {"num": "0.11.3", "license": "MIT OR Apache-2.0"}]}
        pauses = []
        assert script.crates_facts("sha2", "0.11.3", lambda url: data, pauses.append) == {
            "repository": "https://github.com/RustCrypto/hashes", "license": "MIT OR Apache-2.0"}
        assert pauses == [1.0]

    def test_action_facts_leave_an_unknown_licence_empty(self, script):
        assert script.action_facts("a/b", lambda url: {"license": {"spdx_id": "NOASSERTION"}}) == {
            "repository": "https://github.com/a/b", "license": ""}
        assert script.action_facts("a/b", lambda url: None)["license"] == ""

    def test_build_offline_keeps_known_facts_and_never_asks(self, script, checkout, tmp_path):
        old = tmp_path / "old.yml"
        old.write_text(yaml.safe_dump({"python": [{"name": "pyyaml", "version": "6.0.2", "license": "MIT",
                                                   "repository": "https://github.com/yaml/pyyaml"}],
                                       "rust": [{"name": "sha2", "version": "0.11.2", "license": "old"}]}),
                       encoding="utf-8")
        out = script.build(True, checkout, old, get=Mock(side_effect=AssertionError("no network offline")),
                           pause=Mock())
        assert out["python"][0]["license"] == "MIT" and out["python"][0]["repository"].endswith("yaml/pyyaml")
        assert out["rust"][0]["license"] == ""          # another version: the old fact is not carried over
        assert out["github_actions"][1]["version"] == "89abcdef0123456789abcdef0123456789abcdef"

    def test_build_online_asks_the_registry_for_new_entries_and_writes_a_header(self, script, checkout, tmp_path):
        get = Mock(return_value={"info": {"license_expression": "MIT"}, "crate": {}, "versions": []})
        out = script.build(False, checkout, tmp_path / "none.yml", get=get, pause=Mock())
        assert out["python"][0]["license"] == "MIT" and get.call_count == 6   # a package, a crate, 2 Docker, 2 actions
        target = tmp_path / "deps.yml"
        script.write(out, target)
        text = target.read_text(encoding="utf-8")
        assert text.startswith(script.HEADER) and yaml.safe_load(text)["rust"][0]["name"] == "sha2"

    def test_check_passes_on_the_repository(self, script):
        assert script.main(["--check"]) == 0


def _registry(tmp_path):
    def no_knowledge_base():
        raise AssertionError("the manifest needs no knowledge base")
    framework = SimpleNamespace(build_service=Mock(), ensure_rag_manager=no_knowledge_base,
                                community_manager=SimpleNamespace(installed=lambda: []))
    registry = register_framework_tools(ToolRegistry(PolicyStore(tmp_path / "policy"), AuditLog(tmp_path / "a.db")),
                                        framework)
    registry.policy_store.replace(ToolPolicy(configured=True, reviewed=[s.name for s in registry.list()]))
    return registry, framework


class TestDittoReadsIt:

    def test_scope_projects_searches_the_manifest_without_the_knowledge_base(self, tmp_path):
        registry, _framework = _registry(tmp_path)
        out = registry.call("search_knowledge", {"query": "rockchip npu", "scope": "projects", "limit": 3},
                            ToolContext("ditto"))
        assert out.results == [] and out.archive == [] and len(out.projects) == 3
        hit = out.projects[0]
        assert (hit.name, hit.part, hit.repository) == ("rkllm_toolkit", "catalogue",
                                                        "https://github.com/airockchip/rknn-llm")
        assert hit.license and any(link.startswith("docs_") for link in hit.links)
        assert "3 projects of the manifest" in registry.get("search_knowledge").summary(out)

    def test_a_package_of_the_generated_part_is_found_too(self, tmp_path):
        registry, _framework = _registry(tmp_path)
        out = registry.call("search_knowledge", {"query": "qdrant-client", "scope": "projects"}, ToolContext("mcp"))
        assert any(p.part == "python" and p.name == "qdrant-client" and p.registry for p in out.projects)

    def test_nothing_found_says_how_to_search(self, tmp_path):
        registry, _framework = _registry(tmp_path)
        out = registry.call("search_knowledge", {"query": "zzzzqqq", "scope": "projects"}, ToolContext("mcp"))
        assert out.projects == [] and any("project's or the package's name" in n for n in out.notes)
        assert "0 projects" in registry.get("search_knowledge").summary(out)

    def test_a_client_reads_the_whole_manifest_as_a_resource(self, tmp_path):
        from orchestrator.tools.framework_resources import register_framework_resources
        registry, framework = _registry(tmp_path)
        register_framework_resources(registry, framework)
        text, _external = registry.read_resource("lcf://knowledge/projects", {}, ToolContext("mcp"))
        assert "scope projects" in text and "llama_cpp (catalogue, inference_backends)" in text
        assert "actions/checkout (github action)" in text and "sha2 (rust)" in text
