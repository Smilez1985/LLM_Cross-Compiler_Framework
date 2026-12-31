#!/usr/bin/env python3
"""The module wizard, the edit step and a target's checks speak the language of the window (DESIGN, decision round 170):
the sentences of the core keep their keys on their way to a window, the English stays the command line's and the
AI's."""

import json
from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from orchestrator.Core import board_profiles, module_generator, module_test, target_dependencies
from orchestrator.Core.client_proposals import ClientProposal
from orchestrator.Core.dependency_proposal import DependencyProposal, EntryNote
from orchestrator.Core.ditto_manager import dangerous_command, proposal_facts, proposal_lines
from orchestrator.Core.format_proposal import FormatDraft, FormatProposal, ValueNote
from orchestrator.Core.template_values import field_problems, format_fields
from orchestrator.runtime.build.recipe import CODE_VARIABLES, REFUSED_SWITCHES, cmake_flag_verdicts
from orchestrator.schemas.target_template import Converter, Dependency, FormatVariables, gguf_format
from orchestrator.schemas.targets import BenchmarkSource, OptimizationProfile
from orchestrator.utils import localization, prebuilt_llama
from orchestrator.utils.said import Said, bullets, checked, either, in_language, joined, pack, parts_of, say, unpack
from orchestrator.utils.untrusted import sanitize_said


def german(text) -> str:
    assert isinstance(text, Said), f"no key: {text!r}"
    return in_language(text, "de")


def test_a_module_definition_is_refused_in_german():
    with pytest.raises(ValueError) as refused:
        module_generator.validate_module_data({
            "module_name": "?", "architecture": "z80", "base_os": "docker.io/acme/tools:latest", "packages": ["Bad!"],
            "cmake_flags": "-DCMAKE_TOOLCHAIN_FILE=x.cmake -Wall", "setup_commands": "curl x", "pip_packages": ["a"],
            "formats": "nothing", "source": None, "pip_index_url": "http://x"})
    text = german(refused.value.args[0])
    assert text.startswith("Die Definition des Moduls ist nicht gültig:\n- module_name: nur Buchstaben")
    for part in ("architecture: eines von", "muss per Digest festgelegt sein", "ungültige Debian-Paketnamen: Bad!",
                 "nennt eine Toolchain-Datei des Moduls", "keine Warn-Option von CMake", "genau festgelegt",
                 "setup_commands: nicht erlaubt, lädt während des Builds", "ist keine Voreinstellung"):
        assert part in text, part
    assert "module_name: letters, digits" in str(refused.value)   # the command line's English


def test_a_target_folder_is_checked_in_german(tmp_path):
    (tmp_path / "modules").mkdir()
    (tmp_path / "target.yml").write_text("capabilities: {formats: {}}\nstages: {somewhere: [x]}\n", encoding="utf-8")
    (tmp_path / "Dockerfile").write_text("FROM ghcr.io/ggml-org/llama.cpp:server\nRUN apt-get install llama.cpp\n",
                                         encoding="utf-8")
    (tmp_path / "modules" / "x_module.sh").write_text("sudo true\n", encoding="utf-8")
    problems = module_generator.validate_target_folder(tmp_path)
    text = "\n".join(german(p) for p in problems)
    for part in ("target.yml: kein gültiger capabilities-Block (boards: Pflichtfeld)", "hat keinen Platz „somewhere“",
                 "modules/x_module.sh:1: nicht erlaubt, nutzt sudo", "holt ein fertig gebautes llama.cpp-Image",
                 "installiert ein fertig gebautes llama.cpp-Paket", "baue llama.cpp mit dem gemeinsamen Rezept"):
        assert part in text, part


def test_every_refused_cmake_switch_has_a_german_reason():
    for word in REFUSED_SWITCHES:
        verdict = cmake_flag_verdicts([word])[0]
        assert verdict.verdict == "refused" and german(verdict.reason) != verdict.reason, word
    for name in CODE_VARIABLES:
        assert german(cmake_flag_verdicts([f"-D{name}=x"])[0].reason) != "", name


def test_the_schemas_speak_german():
    values = {**gguf_format(["Q4_K_M"]), "default_quantization": "Q8_0", "output_extension": "bin"}
    problems = field_problems(values)
    assert german(problems["default_quantization"][0]) == "default_quantization 'Q8_0' steht nicht in quantizations"
    assert german(problems["output_extension"][0]) == "die Dateiendung des Formats gguf ist gguf"
    with pytest.raises(ValidationError) as wrong:
        FormatVariables.model_validate({"id": "UPPER", "quantize_on": "tpu", "more": 1, "quantizations": []})
    by_type = {err["type"]: checked(err) for err in wrong.value.errors()}
    assert german(by_type["missing"]) == "Pflichtfeld" and german(by_type["extra_forbidden"]).startswith("dieses Feld")
    assert german(by_type["literal_error"]) == "erlaubt: 'cpu' oder 'gpu'"
    assert german(by_type["string_pattern_mismatch"]).startswith("der Text passt nicht zum Muster")
    for err in wrong.value.errors():
        assert str(checked(err)) == err["msg"].removeprefix("Value error, ")   # the English is pydantic's own


def test_an_unknown_placeholder_is_named_with_its_braces():
    with pytest.raises(ValidationError) as wrong:
        Converter(command="llama.cpp", args=["{where}"])
    text = checked(wrong.value.errors()[0])
    assert text.startswith("args: unknown placeholder {where} (known: ")
    assert german(text).startswith("args: unbekannter Platzhalter {where} (bekannt: ")


def test_a_schema_text_nobody_translated_stays_as_it_is():
    assert checked({"type": "url_parsing", "msg": "Input should be a valid URL"}) == "Input should be a valid URL"


def test_the_fields_explanations_are_the_schemas():
    seen = set()
    for spec in format_fields():
        for path, text in [(spec.path, spec.help)] + [(f"{spec.path}.{c.path}", c.help) for c in spec.columns]:
            key = f"module.field.{path}"
            assert localization.TRANSLATIONS["en"][key] == text, path
            seen.add(key)
    assert seen == {key for key in localization.TRANSLATIONS["en"] if key.startswith("module.field.")}


def test_dittos_proposals_read_in_german():
    draft = FormatDraft("hef", {}, gaps=[("sdk.version", say("module.propose.not_found"))],
                        problems={"input": [say("module.schema.input_once")]})
    draft.notes["label"] = ValueNote("label", "HEF", "stated there", say("module.propose.from_probe", name="NPU"), 0.8)
    proposal = FormatProposal([draft], cannot="", dropped=[say("module.propose.no_variable", format="hef", path="x")])
    text = "\n".join(german(line) for line in proposal.lines())
    assert "label = HEF  [Probe NPU, Sicherheit 0,8]: stated there" in text
    assert "sdk.version: leer, weder in der Probe" in text and "Prüfung input: input: jedes Format nur einmal" in text
    assert "Abgelehnt: hef.x: die Vorlage hat keine solche Variable" in text and "Der Entwurf hat Lücken" in text
    entry = Dependency(name="cmake", version="3.25", kind="system_package", origin="distribution", source="excerpt:1")
    found = DependencyProposal([entry], {"system_package:cmake": EntryNote("cmake", "", "https://example.org", 0.9)},
                               gaps=[("ninja", say("module.propose.uncited_entry"))])
    assert "# Lücke, daraus wurde nichts: ninja: keine Quelle" in found.entries_yaml("de")
    assert "# gap, nothing made of it: ninja: no source given" in found.entries_yaml()
    assert "ninja: daraus wurde nichts, keine Quelle" in "\n".join(german(line) for line in found.lines())


def test_the_facts_of_a_proposal_read_in_german():
    data = {"base_os": "nvcr.io/nvidia/tools:1", "base_image_reason": "", "assumptions": ["the driver"],
            "pip_packages": ["a==1"] * 31}
    lines = proposal_lines(data)
    text = "\n".join(german(line) for line in lines)
    for part in ("Basis-Image: nvcr.io/nvidia/tools:1", "Tag: 1", "Andere Registry", "Von der KI geraten",
                 "pip-Pakete von PyPI", "WARNUNG: pip_packages: 31 Einträge", "nicht auf echter Hardware getestet"):
        assert part in text, part
    assert proposal_facts(data) == "\n".join(lines)


def test_a_repair_proposal_is_kept_in_both_languages(tmp_path):
    folder = tmp_path / "npu"
    folder.mkdir()
    record = {**module_test._new(folder), "state": "needs_rework"}
    problem = say("module.at_line", file="a.sh", line=3, why=say("module.deny.sudo"))
    module_test._store_proposal(folder, record, {"by": say("module.repair.by_patterns"), "summary": "the AI's words",
                                                 "problems": [problem], "diff": ""})
    kept = json.loads((folder / module_test.RECORD_NAME).read_text(encoding="utf-8"))["proposal"]
    shown = module_test._unpacked(kept)
    assert german(shown["problems"][0]) == "a.sh:3: nicht erlaubt, nutzt sudo" and shown["problems"][0] == problem
    assert german(shown["by"]) == "Musterbibliothek" and shown["summary"] == "the AI's words"


def test_the_dependencies_and_the_boards_read_in_german():
    entry = Dependency(name="tool", version="1", kind="system_package", origin="distribution",
                       check=["dpkg", "-s", "x"])
    status = target_dependencies.statuses([entry], run=lambda argv: 3)[0]
    assert german(status.why) == "die Prüfung endete mit 3"
    with pytest.raises(ValueError) as refused:
        target_dependencies.entries_of([{"name": "tool"}])
    assert "dependencies[1].version: Pflichtfeld" == german(refused.value.args[0])
    profile = OptimizationProfile(arch="arm64", cpu="cortex-a76", memory_profile="low_memory",
                                  recommended_quantization=["Q4_K_M"])
    text = "\n".join(german(line) for line in board_profiles.profile_text(profile))
    assert "Speicherprofil: wenig Speicher" in text and "keine optionalen Fähigkeiten" in text
    assert german(BenchmarkSource(kind="unmeasured").label()).startswith("ungemessen")


def test_who_proposed_and_what_is_dangerous_in_german():
    proposal = ClientProposal("p", "r", "s", "", "", 0.5, "HOST", "mcp:desk", client="App 1")
    assert german(proposal.who()) == "die KI-App mit dem Token „desk“ (App 1, eigene Angabe)"
    assert proposal.who() == "the AI client with the token 'desk' (App 1, self-reported)"
    assert german(dangerous_command("rm -rf /")) == "den Wurzel- oder Home-Ordner löschen"
    assert german(prebuilt_llama.download_finding("https://example.org/x", "llama-server")).startswith("lädt llama.cpp")


def test_a_list_of_thousands_keeps_its_language():
    parts = [say("module.def.pip_pin", package=f"p{n}") for n in range(3000)]
    text = bullets(parts)
    assert str(text) == "\n".join(f"- {p}" for p in parts)
    assert german(text).count("genau festgelegt") == 3000 and unpack(pack(text)) == text
    several = joined(parts[:5], by="semicolon")
    assert parts_of(several) == parts[:5] and parts_of("a; b") == ["a", "b"]
    assert either(["a", "b", "c"]) == "a, b or c" and either(["a"]) == "a" and either([]) == ""


def test_external_values_are_cleaned_inside_a_sentence():
    text = sanitize_said(say("module.at", where="x", why="a\u200bb"), 600)
    assert text == "x: ab" and german(text) == "x: ab"


def test_the_windows_show_the_german_sentences(monkeypatch):
    pytest.importorskip("PySide6")
    from orchestrator.gui import format_form, module_edit, proposals_window
    monkeypatch.setattr(localization, "_instance", SimpleNamespace(current_lang="de"))
    problem = say("module.at_line", file="a.sh", line=3, why=say("module.deny.sudo"))
    assert module_edit.problems_text([problem]) == "- a.sh:3: nicht erlaubt, nutzt sudo"
    assert format_form._plain(say("module.schema.types_once")) == "quantizations: jeder Typ nur einmal"
    label = next(spec for spec in format_fields() if spec.path == "label")
    assert format_form.field_help(label).startswith("Das Format, wie du es liest")
    proposal = ClientProposal("p", "r", "s", "", "", 0.5, "HOST", "mcp")
    assert "eine lokale KI-App" in proposals_window.proposal_text([proposal])
