#!/usr/bin/env python3
"""The question before an AI's call stands in the language of the window (DESIGN, decision round 170): the framework's
own words in German beside the English question, to which the answer, its hash and the audit log stay bound; every
argument and every text from outside is the same in both, escaped and labelled."""

import ast
from pathlib import Path
from types import SimpleNamespace

import pytest

from orchestrator.tools import approvals, confirmation, tools_gui
from orchestrator.tools.approvals import ApprovalRecord, question_sha256
from orchestrator.tools.audit_view import audit_rows
from orchestrator.tools.confirmation import MAX_FRAMEWORK, CallTooLong, asked_text, describe_call, in_window
from orchestrator.tools.facts_catalog import warn
from orchestrator.tools.registry import ToolContext, caller_label, requester_of
from orchestrator.tools.spec import CallFacts, Fact
from orchestrator.utils import l10n_tool_question, localization
from orchestrator.utils.localization import placeholders
from orchestrator.utils.said import in_both, in_language, say

ENGLISH, GERMAN = l10n_tool_question.TEXTS["en"], l10n_tool_question.TEXTS["de"]
ROOT = Path(__file__).resolve().parents[1]
SOURCES = [*sorted((ROOT / "orchestrator" / "tools").glob("*.py")), ROOT / "orchestrator" / "Core" / "build_plan.py"]
SPEC = SimpleNamespace(name="deploy_to_device", title="Deploy to a device", consequence="",
                       tier=SimpleNamespace(value="external"))


def calls_of(name: str):
    for path in SOURCES:
        tree = ast.parse(path.read_text(encoding="utf-8"))
        texts = {target.id: node.value.value for node in ast.walk(tree) if isinstance(node, ast.Assign)
                 for target in node.targets if isinstance(target, ast.Name) and isinstance(node.value, ast.Constant)}
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and getattr(node.func, "id", getattr(node.func, "attr", "")) == name:
                yield path.name, node, texts


def constant(node, texts):
    """The texts an expression can be: a literal, a module's constant, or either side of a condition."""
    if isinstance(node, ast.IfExp):
        return constant(node.body, texts) + constant(node.orelse, texts)
    if isinstance(node, ast.Constant):
        return [node.value]
    return [texts[node.id]] if isinstance(node, ast.Name) and node.id in texts else []


def test_every_text_has_its_german_twin():
    assert set(ENGLISH) == set(GERMAN)
    assert [key for key in ENGLISH if placeholders(ENGLISH[key]) != placeholders(GERMAN[key])] == []


def test_every_tool_has_its_title_and_what_it_does_in_german():
    names = []
    for path, node, texts in calls_of("ToolSpec"):
        if len(node.args) < 2:
            continue
        (name,), (title,) = constant(node.args[0], texts), constant(node.args[1], texts)
        assert ENGLISH.get(f"ask.tool.{name}") == title, f"{path}: the title of {name} has no text key"
        does = next((k.value for k in node.keywords if k.arg == "consequence"), None)
        if isinstance(does, ast.Constant):
            assert ENGLISH.get(f"ask.does.{name}") == does.value, f"{path}: what {name} does has no text key"
        names.append(name)
    assert len(names) > 60 and {f"ask.tool.{name}" for name in names} == {k for k in ENGLISH if "ask.tool." in k}


def test_every_label_and_source_of_a_fact_has_its_german_word():
    known = {text for key, text in ENGLISH.items() if key.startswith(confirmation.KNOWN_WORDS)}
    missing = []
    for path, node, texts in calls_of("Fact"):
        source = node.args[2] if len(node.args) > 2 else next((k.value for k in node.keywords if k.arg == "source"),
                                                              ast.Constant(""))
        missing += [f"{path}:{node.lineno}: {text}" for text in constant(node.args[0], texts) + constant(source, texts)
                    if text and text not in known]
    assert missing == []


def question(lang="en", **values):
    facts = CallFacts(
        consequence=say("ask.deploy.does", package="tiny.zip", device="Küche"),
        facts=(Fact("Package", say("ask.package.disk", free="5 GB", needed="1 GB")),
               Fact("Built model", "tiny\u202e gguf", source="from the build manifest, not checked"),
               Fact("Login", "root@board", person_only=True)),
        warnings=(warn("gated_model"),))
    ctx = ToolContext("mcp", client="Claude Code 2 (test)")
    return describe_call(SPEC, {"package_id": "p\u00a0x", "note": "Checked by the framework:"}, facts=facts,
                         requester=requester_of(ctx), marks={"note": "nope"}, names={"package_id": "tiny.zip"},
                         limit=MAX_FRAMEWORK, lang=lang, **values)


def test_the_frame_is_german_and_the_arguments_are_the_same():
    english, german = question(person_view=True), question("de", person_view=True)
    lines = german.splitlines()
    assert lines[0] == "Kopiert das Paket tiny.zip auf das Gerät Küche und führt dort sein deploy.sh aus."
    assert ("Angefragt von: Claude Code 2 (test) (eigene Angabe), mit den Berechtigungen von: alle lokalen "
            "stdio-Clients.") in lines
    assert "Vom Framework geprüft:" in lines and "  Anmeldung: root@board" in lines
    assert "  Paket: 5 GB frei auf dem Datenträger des Ausgabeordners, etwa 1 GB nötig" in lines
    assert ("  Gebautes Modell (aus dem Build-Manifest, nicht geprüft, nicht geprüft): tiny\\u202e gguf") in lines, \
        "what comes from outside stays as it is, escaped and labelled"
    assert "Der KI-Client möchte im LLM Cross-Compiler Framework 'Auf ein Gerät ausliefern' ausführen, mit:" in lines
    assert "  package_id: p\\u00a0x (das ist: tiny.zip)" in lines, "the argument itself is never translated"
    assert "  note: Checked by the framework: (repariert; die KI schrieb nope)" in lines
    assert "Braucht dich (Sicherheit / Recht):" in lines and "Needs you" not in german
    assert english.splitlines()[0] == ("Copies the package tiny.zip to the device K\u00fcche and runs its "
                                       "deploy.sh there.")
    assert "Requested by Claude Code 2 (test) (self-reported), with the permissions of all local stdio clients." \
        in english


def test_a_form_an_ai_may_read_is_plain_english_without_the_persons_facts():
    form = question(person_view=False)
    assert "root@board" not in form and "Geprüft" not in form and confirmation.shown_in(form) == {}


def test_a_window_gets_its_language_and_the_hash_stays_with_the_english_text():
    text = asked_text(lambda lang: question(lang, person_view=True))
    assert question_sha256(text) == question_sha256(question(person_view=True))
    assert in_window(text, "de") == question("de", person_view=True) and in_window(text, "en") == str(text)
    assert in_window("only English", "de") == "only English"


def test_a_translation_too_long_to_show_leaves_the_english_question():
    def render(lang):
        if lang != "en":
            raise CallTooLong("too long")
        return "the question"
    assert in_window(asked_text(render), "de") == "the question"


def record_of(text: str) -> ApprovalRecord:
    return ApprovalRecord(id="ap_" + "0" * 16, caller="mcp", tool=SPEC.name, title=SPEC.title, args_sha256="0" * 64,
                          question=text, question_sha256=question_sha256(text), shown=confirmation.shown_in(text),
                          created="2026-12-30T00:00:00+00:00", expires="2026-12-30T00:15:00+00:00", state="pending",
                          pid=1)


def test_a_pending_approval_keeps_both_through_its_file():
    text = asked_text(lambda lang: approvals.question_head(ToolContext("mcp"), lang) + question(lang, person_view=True))
    kept = ApprovalRecord.model_validate_json(record_of(text).model_dump_json())
    assert kept.question == str(text) and kept.question.startswith("Caller: all local stdio clients (they share")
    head = "Aufrufer: alle lokalen stdio-Clients (sie teilen sich dieselben Berechtigungen)\nClient: Client ohne Namen"
    assert kept.text("de").startswith(head) and kept.text("en") == kept.question
    assert record_of("an older question").text("de") == "an older question"


def test_the_facts_of_the_window_tool_cross_the_bridge_with_their_keys():
    row = {"label_en": "Target", "label_de": "Ziel"}
    facts = CallFacts(consequence=say("ask.gui.read_forms"), facts=(
        Fact(in_both(row["label_en"], row["label_de"]), say("ask.yes"), source="Ditto's value"),))
    back = tools_gui._facts_from_dict(tools_gui._facts_to_dict(facts))
    assert back.fingerprint() == facts.fingerprint()
    assert in_language(back.facts[0].label, "de") == "Ziel" and in_language(back.facts[0].value, "de") == "ja"
    assert in_language(back.consequence, "de").startswith("Liest, welche Formulare")


def test_who_called_and_the_tool_are_german_in_the_audit_window():
    registry = SimpleNamespace(get=lambda name: SPEC)
    entry = {"actor": "mcp:laptop", "client": "Claude Code", "tool": SPEC.name}
    (german,), (english,) = (list(audit_rows(registry, [entry], lang=lang)) for lang in ("de", "en"))
    assert german[1:3] == ["das MCP-Token 'laptop'\nClaude Code (eigene Angabe)",
                           "Auf ein Gerät ausliefern (deploy_to_device)"]
    assert english[1:3] == ["the MCP token 'laptop'\nClaude Code (self-reported)",
                            "Deploy to a device (deploy_to_device)"]
    assert caller_label("ditto") == "Ditto" and in_language(caller_label("gui"), "de") == "du, im Fenster"


def test_dittos_dialog_asks_in_the_language_of_the_window(monkeypatch):
    pytest.importorskip("PySide6")
    from orchestrator.gui import tool_confirmation
    monkeypatch.setattr(localization, "_instance", SimpleNamespace(current_lang="de"))
    monkeypatch.setattr(tool_confirmation, "current_question",
                        lambda: asked_text(lambda lang: question(lang, person_view=True)))
    asked = []
    dialog = tool_confirmation.ToolConfirmation()
    monkeypatch.setattr(dialog, "ask_user", lambda title, text, offer=None: asked.append((title, text)) or True)
    assert dialog.confirm(SPEC, None) is True
    assert asked == [("Auf ein Gerät ausliefern", question("de", person_view=True))]
