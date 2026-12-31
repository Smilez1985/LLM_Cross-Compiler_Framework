"""Ditto's archive, phase 2, part 3, step 3b (DESIGN, Ditto; decision round 138): a value that differs from the entry's
is a variant with its reason, what it applies to and whether it still works, each checked against a stored page; it is
confirmed on its own, survives a newer value, gives the research a question while its reason is unknown, and shows in
the tools, the command line and the window. Real embedded storage with the fake embedders; documentation addresses
only."""

import json

import pytest

from orchestrator.Core import archive_variants as av
from orchestrator.Core.archive_claims import check_fact
from orchestrator.Core.archive_variants import FactOffer, built, lines
from orchestrator.Core.ditto_archive import ArchiveError, Candidate, DittoArchive, set_level
from orchestrator.Core.research_questions import QUESTIONS_MAX, research_questions, variant_question
from orchestrator.schemas.archive import APPLIES_MAX, ArchiveEntry, CompetingClaim, VariantFact
from orchestrator.tools.registry import ToolContext, ToolError
from test_archive_claims import enable
from test_archive_origins import KEY, claim, world  # noqa: F401 - the fixture
from test_knowledge_tools import make_rag, tools_for  # noqa: F401 - the fixture
from test_store_crawl import ALICE, records, service  # noqa: F401 - the fixture

MAKER = "https://www.chipmaker.com/rk3588"
FORUM = "https://site1.org/rk3588"
NOTES = "https://site2.org/notes"
PAGE = ("The value of 8 TOPS was measured with the overclocked NPU of the Example Board 5. "
        "It stopped working with kernel 6.12.4 because the driver was removed there.")
WHY = "was measured with the overclocked NPU of the Example Board 5"
BROKEN = "It stopped working with kernel 6.12.4 because the driver was removed"


def fact(about="reason", **change):
    base = {"key": KEY, "value_type": "number", "value": "8 TOPS", "about": about, "address": NOTES,
            "text": "The value belongs to an overclocked NPU.", "words": "overclocked NPU", "quote": WHY}
    if about == "applies_to":
        base.update(text="It holds for the Example Board 5.", words="Example Board 5", scope="board")
    if about == "state":
        base.update(text="It is broken since kernel 6.12.4.", words="6.12.4", quote=BROKEN, state="broken")
    return FactOffer(**{**base, **change})


@pytest.fixture
def deviating(world):  # noqa: F811
    """An entry with the manufacturer's 6 TOPS and the variant 8 TOPS of another page; the page NOTES is stored."""
    rag, archive = world
    claim(world, MAKER, 6, 1)
    claim(world, FORUM, 8, 2)
    assert rag.ingest_document(NOTES, "# Notes\n\n" + PAGE, {"content_type": "html", "title": "Notes"})
    return rag, archive


def variant(archive):
    entry, = archive.entries()
    found, = entry.competing
    return found


class TestTheFacts:

    def test_a_variant_starts_with_nothing_known(self, deviating):
        found = variant(deviating[1])
        assert (found.reason, found.applies_to, found.state, found.state_fact, found.status) == (
            None, [], "unknown", None, "unconfirmed")

    def test_the_reason_the_scope_and_the_state_join_the_variant_with_their_origin(self, deviating):
        rag, archive = deviating
        for about in av.ABOUT:
            ready, why = check_fact(rag, fact(about))
            assert why == ""
            assert archive.describe(ready).outcome == "described"
        again = DittoArchive(lambda: rag, rag.config, table=archive.table)   # read back from the storage
        found = variant(again)
        assert found.reason.words == "overclocked NPU" and found.reason.origin == "other"
        assert [(f.scope, f.words) for f in found.applies_to] == [("board", "Example Board 5")]
        assert found.state == "broken" and av.state_word(found) == "broken since 6.12.4"
        assert found.value == "8 tops" and archive.entries()[0].value == "6 tops"   # neither value changed

    @pytest.mark.parametrize("change, reason", [
        (dict(quote="was measured with a normal NPU of the Example Board 5"), "not on the stored page"),
        (dict(words="undervolted"), "not in the quote"),
        (dict(words="lock"), "not in the quote"),                       # a part of a word is not the word
        (dict(words=""), "missing"),
        (dict(about="colour"), "a fact is about"),
        (dict(address="https://site9.org/x"), "not in the knowledge base"),
        (dict(address="http://site2.org/notes"), "public https address"),
        (dict(about="applies_to", scope="planet"), "what a variant applies to is one of"),
        (dict(about="state", state="fine"), "works or broken"),
        (dict(about="state", state="broken", words=""), "names the version"),
        (dict(about="state", state="broken", words="driver"), "has a number"),
    ])
    def test_a_fact_that_breaks_a_rule_is_refused(self, deviating, change, reason):
        ready, why = check_fact(deviating[0], fact(**change))
        assert ready is None and reason in why

    @pytest.mark.parametrize("change, reason", [
        (dict(key="nonsense"), "kind:subject/property"),
        (dict(value="many"), "not a value of its type"),
        (dict(value="6 TOPS"), "the entry's own"),
        (dict(value="7 TOPS"), "no variant with this value"),
        (dict(key="chip:other/npu_tops"), "no entry for this key"),
        (dict(text="It is on admin@secretbox.example.net."), "address"),
        (dict(text=""), "empty or too long"),
        (dict(text="x" * 301), "empty or too long"),
        (dict(words="undervolted"), "not in the quote"),
    ])
    def test_the_archive_checks_every_fact_itself(self, deviating, change, reason):
        archive = deviating[1]
        before = archive.entries()
        result = archive.describe(fact(**change))
        assert result.outcome == "dropped" and reason in str(result.reason)
        assert archive.entries() == before

    def test_the_same_fact_changes_nothing_and_the_number_of_scopes_is_limited(self, deviating):
        archive = deviating[1]
        assert archive.describe(fact("applies_to")).outcome == "described"
        assert archive.describe(fact("applies_to", words="example board  5")).outcome == "unchanged"
        for word in ("NPU", "Board", "the", "of")[:APPLIES_MAX - 1]:
            assert archive.describe(fact("applies_to", words=word)).outcome == "described"
        full = archive.describe(fact("applies_to", words="measured"))
        assert full.outcome == "dropped" and "at most" in str(full.reason)

    def test_a_newer_state_and_reason_take_the_place_but_not_of_a_confirmed_reason(self, deviating):
        archive = deviating[1]
        archive.describe(fact())
        archive.describe(fact(words="Example Board 5"))
        entry, = archive.entries()
        assert variant(archive).reason.words == "Example Board 5"
        archive.confirm_variant(entry.id, "8 TOPS")
        kept = archive.describe(fact())
        assert kept.outcome == "dropped" and "stays" in str(kept.reason)
        assert archive.describe(fact("state", state="works", words="")).outcome == "described"
        assert archive.describe(fact("state")).outcome == "described" and variant(archive).state == "broken"
        assert variant(archive).confirmed_by == "person"

    def test_an_archive_that_is_off_answers_unavailable(self):
        assert DittoArchive(lambda: None).describe(fact()).outcome == "unavailable"


class TestTheConfirmation:

    def test_ditto_confirms_a_variant_beside_the_manufacturer_s_value_with_enough_sources(self, world):  # noqa: F811
        rag, archive = world
        set_level(rag.config, "low", save=False)
        claim(world, MAKER, 6, 1)
        for i in (2, 3):
            claim(world, f"https://site{i}.org/rk3588", 8, i)
        assert variant(archive).status == "unconfirmed"
        claim(world, "https://site4.org/rk3588", 8, 4)
        found = variant(archive)
        assert (found.status, found.confirmed_by, found.independent_sources) == ("confirmed", "ditto", 3)

    def test_without_the_manufacturer_s_value_or_against_it_ditto_confirms_no_variant(self, world):  # noqa: F811
        rag, archive = world
        set_level(rag.config, "low", save=False)
        claim(world, "https://site1.org/rk3588", 6, 1)
        for i in (2, 3, 4):
            claim(world, f"https://site{i}.org/rk3588", 8, i)
        assert variant(archive).status == "unconfirmed"      # nobody can say which one deviates
        claim(world, MAKER, 6, 5)                            # now the manufacturer does
        assert variant(archive).confirmed_by == "ditto"
        claim(world, "https://boardmaker.com/rk3588", 8, 6)  # a manufacturer says the other value too
        assert variant(archive).status == "unconfirmed"

    def test_the_person_confirms_takes_back_and_removes_a_variant(self, deviating):
        archive = deviating[1]
        entry, = archive.entries()
        done = archive.confirm_variant(entry.id, "8 TOPS")
        assert done.competing[0].confirmed_by == "person" and done.status == entry.status
        assert archive.unconfirm_variant(entry.id, "8 tops").competing[0].status == "unconfirmed"
        with pytest.raises(ArchiveError, match="no variant"):
            archive.confirm_variant(entry.id, "9 TOPS")
        assert archive.delete_variant(entry.id, "8 tops").competing == []
        assert archive.entries()[0].value == "6 tops"

    def test_a_person_s_value_the_manufacturer_replaces_stays_confirmed_as_a_variant(self, world):  # noqa: F811
        _, archive = world
        archive.confirm(claim(world, FORUM, 8, 1).entry.id)
        claim(world, MAKER, 6, 2)
        assert variant(archive).confirmed_by == "person"

    def test_the_variants_stay_when_a_build_or_the_expert_gives_the_key_another_value(self, deviating):
        archive = deviating[1]
        archive.describe(fact())
        archive.record(Candidate(KEY, "The NPU was measured at 5 TOPS.", "tested", ["build:a_0123456789abcdef"],
                                 "number", "5 TOPS"))
        entry, = archive.entries()
        assert entry.value == "5 tops" and variant(archive).reason.words == "overclocked NPU"
        archive.accept_expert(entry.id, [MAKER], "6 TOPS", "The NPU of the RK3588 has 6 TOPS.")
        assert archive.entries()[0].value == "6 tops" and variant(archive).value == "8 tops"
        archive.accept_expert(entry.id, [FORUM], "8 TOPS", "The NPU of the RK3588 has 8 TOPS.")
        assert archive.entries()[0].competing == []          # the variant's value is the entry's now


class TestTheQuestions:

    def entry(self, key="chip:rk3588/npu_tops", value="8 tops", evidence=("https://www.site1.org/a",), **more):
        found = CompetingClaim(value_type="text", value=value, text="A sentence.", evidence=list(evidence), **more)
        return ArchiveEntry(id="x", key=key, text="A sentence.", ground="sources", competing=[found])

    def test_a_variant_without_a_reason_is_a_question(self):
        entry = self.entry()
        assert variant_question(entry, entry.competing[0]) == "why does site1.org use 8 tops for rk3588 npu tops"
        build = self.entry(evidence=["build:a_0123456789abcdef"], value="`rm -rf`; other things")
        assert variant_question(build, build.competing[0]) == "why does a build use another value for rk3588 npu tops"
        known = VariantFact(text="Because.", words="because", quote="because it was measured", address=FORUM)
        entry = self.entry(reason=known)
        assert variant_question(entry, entry.competing[0]) == ""

    def test_the_questions_follow_the_probe_s_the_probed_chip_first_within_the_limit(self):
        far, near = self.entry("chip:hailo-8/tops"), self.entry()
        asked = research_questions({"SOC_MODEL": "RK3588"}, [far, near])
        assert asked == ["RK3588 datasheet", "RK3588 llama.cpp performance",
                         "why does site1.org use 8 tops for rk3588 npu tops",
                         "why does site1.org use 8 tops for hailo-8 tops"]
        many = [self.entry(f"chip:c{i}/tops") for i in range(20)]
        assert len(research_questions({"SOC_MODEL": "RK3588"}, many)) == QUESTIONS_MAX


class TestABuild:
    PORT = {"key": KEY, "value_type": "number", "value": "8 tops", "version": "b11429"}

    def test_a_build_with_the_variant_s_changes_makes_it_work_with_that_version(self, deviating):
        _rag, archive = deviating
        assert archive.describe(fact("state")).entry.competing[0].state == "broken"
        result = archive.describe(built(self.PORT, "my_board", "build_1"))
        assert result.outcome == "described"
        found = variant(archive)
        assert (found.state, found.state_fact.words, found.state_fact.address, found.state_fact.origin,
                found.state_fact.quote) == ("works", "b11429", "build:build_1", "build", "")
        assert "says nothing about how they run on the board" in found.state_fact.text
        assert any(line.startswith("State: works with b11429: The hardware module my_board was built")
                   for line in lines(found))
        assert archive.describe(built(self.PORT, "my_board", "build_1")).outcome == "unchanged"
        assert archive.describe(fact("state")).entry.competing[0].state == "broken", "a newer page says otherwise"

    def test_a_variant_the_archive_no_longer_has_is_dropped(self, deviating):
        result = deviating[1].describe(built({**self.PORT, "value": "5 tops"}, "my_board", "build_1"))
        assert result.outcome == "dropped" and "no variant" in result.reason


class TestTheTool:
    ARGS = {"key": KEY, "value_type": "number", "value": "8 TOPS",
            "sentence": "The value belongs to an overclocked NPU.",
            "address": NOTES, "quote": WHY, "about": "reason", "words": "overclocked NPU"}

    @pytest.fixture
    def tool(self, deviating, tmp_path):
        rag, archive = deviating
        registry = tools_for(tmp_path, rag)
        enable(registry)
        return registry

    def test_a_fact_is_recorded_and_the_search_shows_the_variant_in_full(self, tool):
        out = tool.call("propose_archive_claim", self.ARGS, ToolContext("ditto"))
        assert out.outcome == "described" and out.open_questions == []
        found = tool.call("search_knowledge", {"query": "rk3588 npu tops", "scope": "archive"}, ToolContext("ditto"))
        shown, = found.archive[0].variants
        assert shown.value == "8 tops" and shown.reason.words == "overclocked NPU" and shown.state == "unknown"
        assert found.archive[0].competing_values == ["8 tops"]

    def test_a_refused_fact_says_why(self, tool):
        for change, why in (({"words": "undervolted"}, "not in the quote"), ({"value": "7 TOPS"}, "no variant"),
                            ({"about": "applies_to"}, "one of board")):
            with pytest.raises(ToolError, match=why) as refused:
                tool.call("propose_archive_claim", {**self.ARGS, **change}, ToolContext("ditto"))
            assert refused.value.code == "invalid_value"

    def test_a_new_variant_brings_its_question(self, tool, deviating):
        rag, _ = deviating
        page = "https://site5.org/rk3588"
        assert rag.ingest_document(page, "# X\n\nThis chip has an NPU with up to 9 TOPS of compute.",
                                   {"content_type": "html", "title": "X"})
        out = tool.call("propose_archive_claim", {
            "key": KEY, "value_type": "number", "value": "9 TOPS", "sentence": "The NPU has 9 TOPS.", "address": page,
            "quote": "an NPU with up to 9 TOPS of compute"}, ToolContext("ditto"))
        assert out.outcome == "contested" and "why does site5.org use 9 tops for rk3588 npu tops" in out.open_questions


class TestTheStoreService:
    """The same through llmcf-store: Ditto offers, only the person acts on a variant."""

    def archive(self, service, actor="gui"):  # noqa: F811
        from orchestrator.store_service.archive_client import ServiceArchive
        return ServiceArchive(service.kb(), actor=actor)

    def stored(self, service):  # noqa: F811
        archive = self.archive(service)
        for value, host in (("6 TOPS", "a"), ("8 TOPS", "b")):
            result = archive.record(Candidate(KEY, f"The NPU has {value}.", "sources",
                                              [f"https://{host}.example.org/x"], "number", value, "web"))
            assert result.outcome in ("created", "contested"), result
        return archive, archive.entries()[0]

    def test_a_fact_and_the_person_s_actions_go_through_the_service(self, service):  # noqa: F811
        archive, entry = self.stored(service)
        result = archive.describe(fact())
        assert result.outcome == "described" and result.entry.competing[0].reason.words == "overclocked NPU"
        assert records(service)[-1] == ("archive.describe", "ok")
        assert archive.describe(fact(value="7 TOPS")).outcome == "dropped"
        assert archive.confirm_variant(entry.id, "8 TOPS").competing[0].confirmed_by == "person"
        assert archive.unconfirm_variant(entry.id, "8 TOPS").competing[0].status == "unconfirmed"
        assert records(service)[-2:] == [("archive.variant", "started"), ("archive.variant", "ok")]
        assert archive.delete_variant(entry.id, "8 TOPS").competing == []

    def test_a_build_marks_a_variant_only_when_the_service_s_records_show_it(self, service):  # noqa: F811
        from orchestrator.store_service.run_store import RECORDS_MARKER
        archive, _entry = self.stored(service)
        port = {"key": KEY, "value_type": "number", "value": "8 tops", "version": "b11429"}
        offer = built(port, "my_board", "b1")
        assert archive.describe(offer).outcome == "described", "the records are the person's own until they moved"
        (service.folder / RECORDS_MARKER).write_text("{}")
        assert "do not show this" in archive.describe(offer).reason
        assert archive.describe(fact()).outcome == "described", "a page's fact needs no build"

    @pytest.mark.parametrize("actor", ["", "ditto", "mcp"])
    def test_only_the_person_acts_on_a_variant(self, service, actor):  # noqa: F811
        archive, entry = self.stored(service)
        other = self.archive(service, actor)
        for act in (other.confirm_variant, other.unconfirm_variant, other.delete_variant):
            with pytest.raises(PermissionError, match="person's own action"):
                act(entry.id, "8 TOPS")
        assert archive.get(entry.id) == entry and records(service)[-1] == ("archive.variant", "error")

    def test_an_unknown_action_is_refused(self, service):  # noqa: F811
        from orchestrator.store_service import protocol
        answer = service.host.handle(ALICE, service.folder, protocol.request(
            "archive.variant", id="x", value="8 TOPS", action="burn", actor="gui"), lambda **f: True)
        assert answer["ok"] is False and answer["error"] == protocol.E_PROTOCOL


class TestTheCommandLine:

    @pytest.fixture
    def run(self, deviating, monkeypatch):
        from click.testing import CliRunner

        from orchestrator import cli
        monkeypatch.setattr(cli, "_archive", lambda ctx: deviating[1])
        return lambda *args, **more: CliRunner().invoke(cli.ditto_archive, list(args), obj=cli.FrameworkContext(),
                                                       **more)

    def test_show_confirm_and_delete_a_variant(self, run, deviating):
        archive = deviating[1]
        archive.describe(fact())
        archive.describe(fact("state"))
        entry, = archive.entries()
        shown = " ".join(run("show", entry.id).output.split())
        assert "Variant, kept apart: 8 tops (1 independent source(s), unconfirmed)" in shown
        assert "Why it differs: The value belongs to an overclocked NPU. (other: https://site2.org/notes)" in shown
        assert "State: broken since 6.12.4" in shown
        assert run("confirm", entry.id, "--variant", "8 TOPS").exit_code == 0
        assert variant(archive).confirmed_by == "person" and archive.entries()[0].status == "unconfirmed"
        assert run("unconfirm", entry.id, "--variant", "8 TOPS").exit_code == 0
        assert run("confirm", entry.id, "--variant", "9 TOPS").exit_code == 1
        assert run("delete", entry.id, "--variant", "9 TOPS", "--yes").exit_code == 1
        assert "Nothing was changed" in run("delete", entry.id, "--variant", "8 TOPS", input="n\n").output
        assert run("delete", entry.id, "--variant", "8 TOPS", "--yes").exit_code == 0
        assert archive.entries()[0].competing == []
        assert json.loads(run("show", entry.id, "--json").output)["competing"] == []
