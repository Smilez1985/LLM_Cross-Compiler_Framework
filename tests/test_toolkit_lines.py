"""A format whose toolkit has more than one version in the target's image (RKLLM 1.x and 2.x, DESIGN round 175): a
model runs only with a runtime of its own line, so the person picks the line, the types of a board follow it, and it
reaches the build, its folder, its record, a recipe and every surface. A format with one version has nothing to
choose, and everything about it stays as it was."""

import importlib.util
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml
from pydantic import ValidationError

from orchestrator.schemas.targets import SdkNeeds, TargetCapabilities, toolkit_line, toolkit_name
from test_recipe_templates import make_recipe, recipe_cli, service, tab  # noqa: F401 - the fixtures
from test_recipes import build_info
from test_review_capabilities_paths import (build_in, build_start, cli, gui_messages, select,  # noqa: F401
                                            submit)

REPO_ROOT = Path(__file__).resolve().parents[1]
RK3588_1X = ["w8a8", "w8a8_g128", "w8a8_g256", "w8a8_g512"]


@pytest.fixture(scope="module")
def rockchip():
    data = yaml.safe_load((REPO_ROOT / "targets/Rockchip/target.yml").read_text(encoding="utf-8"))
    return TargetCapabilities.model_validate(data["capabilities"])


# --- the declaration --------------------------------------------------------------------------------------------------

def test_a_format_names_its_lines_the_default_one_first(rockchip):
    rkllm = rockchip.formats["rkllm"]
    assert rkllm.toolkits() == ["2.x", "1.x"]
    assert rockchip.formats["gguf"].toolkits() == rockchip.formats["rknn"].toolkits() == []
    assert toolkit_line("2.0.0") == "2.x" and toolkit_name(None) is None
    for spelling in ("1.x", "1", "1.3.1"):
        assert rkllm.toolkit_for(spelling) == "1.x", spelling
    assert rkllm.toolkit_for(None) == "2.x" and rkllm.toolkit_for("3") is None
    assert rkllm.toolkit_for("1.2.3") is None, "a version the image does not have"


def test_the_types_of_a_board_follow_the_line(rockchip):
    rkllm = rockchip.formats["rkllm"]
    assert rkllm.quantizations_for("rk3588", "1.x") == RK3588_1X
    newer = [*RK3588_1X, "w4a8", "w4a16"]
    assert rkllm.quantizations_for("rk3588") == rkllm.quantizations_for("rk3588", "2.x") == newer
    assert rkllm.quantizations_for("rk3576", "1.x") == rkllm.quantizations_for("rk3576", "2.x")
    assert rockchip.check_request("rkllm", "rk3588", "w4a8", toolkit="1.x") and \
        rockchip.check_request("rkllm", "rk3588", "w4a8", toolkit="2.x") == []


def test_two_versions_of_one_line_are_refused():
    with pytest.raises(ValidationError):
        SdkNeeds.model_validate({"toolkit": "RKLLM-Toolkit", "version": "2.0.0", "also": [{"version": "2.1.0"}]})


# --- the build --------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("wanted, version, line", [(None, "2.0.0", "2.x"), ("1.3.1", "1.3.1", "1.x")])
def test_the_service_carries_the_line_and_its_version_to_the_build(service, wanted, version, line):
    service.start_build(build_in(format="rkllm", board="rk3588", toolkit=wanted), local_paths=True)
    (request,) = service.framework.orchestrator.submitted
    assert request.toolkit == {"name": "RKLLM-Toolkit", "line": line, "version": version}


def test_a_format_without_a_choice_carries_none(service):
    service.start_build(build_in(format="gguf", board="rk3588"), local_paths=True)
    (request,) = service.framework.orchestrator.submitted
    assert request.toolkit is None


def test_the_container_gets_the_version_and_the_record_names_it(tmp_path):
    from orchestrator.Core import build_identity as bi
    from orchestrator.Core.builder import BuildConfiguration, BuildEngine, ModelFormat
    engine = BuildEngine.__new__(BuildEngine)
    (tmp_path / "m.rkllm").write_bytes(b"w")

    def config(toolkit):
        return BuildConfiguration(build_id="b1", timestamp="t", model_source="Qwen/Qwen2.5-7B-Instruct",
                                  target_arch="Rockchip", target_format=ModelFormat.RKLLM, output_dir=str(tmp_path),
                                  quantization="w8a8", target_board="rk3588", model_revision="a" * 40, toolkit=toolkit)

    def recorded(toolkit):
        return engine._write_build_manifest(config(toolkit), tmp_path)

    older = recorded({"name": "RKLLM-Toolkit", "line": "1.x", "version": "1.3.1"})
    newer = recorded({"name": "RKLLM-Toolkit", "line": "2.x", "version": "2.0.0"})
    none = recorded(None)
    assert older["toolkit"]["version"] == "1.3.1" and older[bi.MANIFEST_KEY]["toolkit"] == "1.x"
    assert older[bi.DIGEST_KEY] != newer[bi.DIGEST_KEY], "builds of two lines are never identical"
    assert "toolkit" not in none[bi.MANIFEST_KEY], "a format without a choice records what it always did"


# --- a recipe ---------------------------------------------------------------------------------------------------------

def rkllm_recipe(**options):
    return make_recipe(format="rkllm", quantization="w8a8", schema_version=4 if "toolkit" in options else 1,
                       options={"use_imatrix": False, **options})


def test_a_recipe_from_a_build_names_the_line_as_format_4():
    from orchestrator.Core.recipe_optimization import from_build_info, read
    recipe = from_build_info(build_info(toolkit={"name": "RKLLM-Toolkit", "line": "1.x",
                                                "version": "1.3.1"}), author="alice")
    assert recipe.schema_version == 4 and recipe.options.toolkit == "1.x"
    assert read(yaml.safe_load(recipe.to_yaml())).options.toolkit == "1.x"


def test_a_recipes_line_builds_and_yours_is_a_changed_variable(service):
    from orchestrator.schemas.recipes import RecipeChoices
    service.installed = rkllm_recipe(toolkit="1.x")
    service.start_recipe("r", local_paths=True)
    service.start_recipe("r", local_paths=True, choices=RecipeChoices(toolkit="2.x"))
    same, mine = service.framework.orchestrator.submitted
    assert same.toolkit["version"] == "1.3.1" and same.recipe["changed"] == []
    assert mine.toolkit["version"] == "2.0.0" and mine.recipe["changed"] == ["toolkit"]


def test_a_recipe_whose_type_its_line_has_not_is_refused(service, rockchip):
    recipe = make_recipe(format="rkllm", quantization="w4a8", schema_version=4,
                         options={"use_imatrix": False, "toolkit": "1.x"})
    assert any("2.x" in str(p) for p in recipe.check_target(rockchip))


# --- the command line -------------------------------------------------------------------------------------------------

def test_build_start_takes_the_line(cli):
    result = build_start(cli, "-f", "rkllm", "-b", "rk3588", "--toolkit", "1.x")
    assert result.code == 0, result.out
    assert cli.submitted[0].toolkit["version"] == "1.3.1"


def test_build_start_with_a_recipe_takes_your_line(recipe_cli):
    recipe_cli.recipe = rkllm_recipe(toolkit="1.x")
    result = recipe_cli.invoke("build", "start", "--recipe", "r", "--toolkit", "2.x", "-o", "-", quiet=False)
    assert result.code == 0, result.out
    assert recipe_cli.submitted[0].toolkit["line"] == "2.x"


# --- the Builder ------------------------------------------------------------------------------------------------------

def types_of(tab):
    return [tab.quant_combo.itemText(i) for i in range(tab.quant_combo.count())]


def shown(tab):
    return tab._build_form.isRowVisible(tab.toolkit_combo)


def test_the_builder_shows_the_choice_only_where_there_is_one(tab):
    select(tab.format_combo, "gguf")
    assert not shown(tab) and tab._selected_toolkit() is None
    select(tab.format_combo, "rkllm")
    assert shown(tab) and tab._selected_toolkit() == "2.x"
    assert tab.toolkit_combo.currentText() == "2.x (RKLLM-Toolkit 2.0.0)"


def test_the_builders_types_follow_the_line_and_the_build_gets_it(tab):
    select(tab.format_combo, "rkllm")
    select(tab.board_combo, "rk3588")
    assert "w4a8" in types_of(tab)
    select(tab.toolkit_combo, "1.x")
    assert set(types_of(tab)) == set(RK3588_1X)
    request = submit(tab)
    assert request is not None and request.toolkit["version"] == "1.3.1"


def test_the_builder_takes_a_recipes_line(tab):
    tab.recipe = rkllm_recipe(toolkit="1.x")
    tab.apply_recipe(tab.recipe)
    assert tab._selected_toolkit() == "1.x"
    assert submit(tab).recipe["changed"] == []
    select(tab.toolkit_combo, "2.x")
    assert submit(tab).recipe["changed"] == ["toolkit"]


# --- the tools --------------------------------------------------------------------------------------------------------

def test_an_ai_picks_only_a_line_the_format_has(service):
    from orchestrator.tools.framework_tools import build_fields
    field = build_fields(service)["toolkit"]
    choices = field.choices_from({"target": "Rockchip", "format": "rkllm"})
    assert choices.values == ("2.x", "1.x") and choices.aliases["1.3.1"] == "1.x"
    assert field.choices_from({"target": "Rockchip", "format": "gguf"}) is None


# --- the converter ----------------------------------------------------------------------------------------------------

def exporter(monkeypatch, build):
    """export_rkllm.py with a stand-in toolkit whose build() has the parameters of one version."""
    path = REPO_ROOT / "targets/Rockchip/scripts/export_rkllm.py"
    monkeypatch.setattr(sys, "dont_write_bytecode", True)   # no __pycache__ in the target's folder
    spec = importlib.util.spec_from_file_location("export_rkllm_lines", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    class RKLLM:
        def load_huggingface(self, **kwargs):
            return 0

        def export_rkllm(self, path):
            Path(path).write_bytes(b"model")
            return 0
    setattr(RKLLM, "build", build)
    monkeypatch.setitem(sys.modules, "rkllm", SimpleNamespace())
    monkeypatch.setitem(sys.modules, "rkllm.api", SimpleNamespace(RKLLM=RKLLM))
    return module


@pytest.mark.parametrize("line", ["1.x", "2.x"])
def test_the_context_length_goes_only_to_a_toolkit_that_stores_it(monkeypatch, tmp_path, capsys, line):
    """RKLLM-Toolkit 1.x builds the context length into the model; 2.x has no such parameter (the runtime takes it)."""
    got = {}

    def build_1x(self, do_quantization=True, optimization_level=1, quantized_dtype="w8a8", quantized_algorithm="normal",
                 target_platform="rk3588", num_npu_core=3, extra_qparams=None, dataset=None, hybrid_rate=0,
                 max_context=4096):
        got.update(max_context=max_context, dtype=quantized_dtype)
        return 0

    def build_2x(self, do_quantization=True, optimization_level=1, quantized_dtype="w8a8", quantized_algorithm="normal",
                 target_platform="rk3588", num_npu_core=3, extra_qparams=None, dataset=None, hybrid_rate=0,
                 calib_batch_size=None):
        got.update(dtype=quantized_dtype)
        return 0

    model = tmp_path / "model"
    model.mkdir()
    (model / "config.json").write_text(json.dumps({"architectures": ["Qwen2ForCausalLM"]}))
    module = exporter(monkeypatch, build_1x if line == "1.x" else build_2x)
    monkeypatch.setattr("sys.argv", ["export_rkllm.py", "--model", str(model), "--output", str(tmp_path / "m.rkllm"),
                                     "--quant", "w8a8", "--target", "rk3588", "--max-context", "8192"])
    assert not module.main()
    assert got["dtype"] == "w8a8" and got.get("max_context") == (8192 if line == "1.x" else None)
    assert ("does not store it in the model" in capsys.readouterr().out) is (line == "2.x")
