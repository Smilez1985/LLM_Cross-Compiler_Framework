"""Ditto as the pilot names the variants that fit (DESIGN, Ditto; step 3b of the archive's phase 2, decision round 138):
before a value of an archive entry is used, the question names each variant whose "applies to" fits the probe or the
board; the person takes one instead with one choice, marked in the draft. Documentation addresses only."""

import pytest

from orchestrator.Core.archive_variants import as_written, fits
from orchestrator.schemas.archive import ArchiveEntry, CompetingClaim, VariantFact, VariantScope

PAGE = "https://example3.org/notes"
VENDOR = "https://vendor.example.com/docs/quantization"
QUOTE = "On the Example NPU Board with kernel 6.12 only w8a16 works"
NPU_BOARD = {"BOARD_MODEL": "Example NPU Board Rev 1.1", "KERNEL": "6.12.4-example", "SOC_MODEL": "ex3588",
             "OS_ID": "debian", "OS_PRETTY_NAME": "Debian GNU/Linux 12 (bookworm)"}


def scope(kind, words):
    return VariantScope(scope=kind, words=words, text=f"It holds for {words}.", quote=QUOTE, address=PAGE)


def variant(*facts, value="w8a16", text="On that board only W8A16 works.", value_type="text", **more):
    return CompetingClaim(value_type=value_type, value=value, text=text, evidence=[PAGE], applies_to=list(facts),
                          **more)


def entry(*variants, status="confirmed"):
    return ArchiveEntry(id="1" * 8 + "-1111-4111-8111-" + "1" * 12, key="hailo:hailo8/quantizations",
                        text="The Hailo-8 runs int8 models.", ground="vendor", evidence=[VENDOR], status=status,
                        confirmed_by="person" if status == "confirmed" else None, value_type="text", value="int8",
                        independent_sources=1, competing=list(variants))


class TestWhatFits:

    @pytest.mark.parametrize("facts, expected", [
        ([("board", "Example NPU Board")], True),
        ([("board", "Example NPU Board Rev 2")], False),
        ([("board", "the board")], False),                       # says nothing
        ([("chip", "EX3588 SoC")], True),
        ([("chip", "ex3576")], False),
        ([("kernel", "kernel 6.12")], True),
        ([("kernel", "6.1")], False),
        ([("kernel", "6.12.5")], False),
        ([("distribution", "Debian 12")], True),
        ([("distribution", "Debian 13")], False),
        ([("board", "Example NPU Board"), ("kernel", "5.10")], False),      # this board, another kernel
        ([("kernel", "5.10"), ("kernel", "6.12")], True),                   # one of the kernels it names
        ([("version", "4.20.0")], False),                                   # the probe does not decide it
        ([("board", "Example NPU Board"), ("version", "4.20.0")], True),
        ([], False),
    ])
    def test_a_variant_fits_when_the_probe_says_so_and_nothing_else(self, facts, expected):
        assert fits(variant(*(scope(*f) for f in facts)), NPU_BOARD) is expected

    def test_the_board_the_person_named_counts_for_the_board_and_the_chip(self):
        named = "Example NPU Board (EX3588)"
        assert fits(variant(scope("board", "Example NPU Board")), {}, named)
        assert fits(variant(scope("chip", "ex3588")), {}, named)
        assert not fits(variant(scope("kernel", "6.12")), {}, "6.12")
        assert not fits(variant(scope("chip", "ex3588")), {}, "")

    def test_the_value_is_shown_as_its_sentence_writes_it(self):
        assert as_written(variant()) == "W8A16"
        assert as_written(variant(text="Another sentence.")) == "w8a16"
        assert as_written(variant(value="8 tops", text="It has 8  TOPS.", value_type="number")) == "8 TOPS"


class TestTheProposal:

    @pytest.fixture
    def build(self):
        pytest.importorskip("anthropic")
        pytest.importorskip("openai")
        from orchestrator.Core.format_proposal import FormatValuesAnswer, build_proposal
        from test_template_values import DOC, GOOD_VALUES, PROBE, value

        def make(claim, **more):
            values = [v for v in GOOD_VALUES if v["path"] != "quantizations"] + [value("quantizations", ["int8"], "A1")]
            answer = FormatValuesAnswer.model_validate({"formats": [{"id": "hef", "values": values}]})
            return build_proposal(answer, [DOC], PROBE, claims=[claim], needed=5, **more)
        return make

    def test_a_fitting_variant_makes_also_a_confirmed_value_wait_and_is_named(self, build):
        why = VariantFact(text="The compiler of that board drops int8.", words="only w8a16 works", quote=QUOTE,
                          address=PAGE)
        proposal = build(entry(variant(scope("board", "Example NPU Board"), reason=why)))
        (pending,) = proposal.pending()
        assert [c.value for c in pending.variants] == ["w8a16"] and not proposal.complete
        lines = "\n".join(proposal.lines())
        assert "confirmed, with a variant for this hardware" in lines and "variant for this hardware: W8A16" in lines
        data = proposal.as_json()["formats"][0]["pending"][0]
        assert data["entry"]["status"] == "confirmed" and data["variants"][0]["value"] == "W8A16"
        assert "The compiler of that board drops int8." in data["variants"][0]["about"][0]

    def test_a_variant_that_does_not_fit_changes_nothing(self, build):
        proposal = build(entry(variant(scope("board", "Another Board")), variant(value="w4a16")))
        assert proposal.pending() == [] and proposal.drafts[0].values["quantizations"] == ["int8"]

    def test_the_named_board_brings_its_variant(self, build):
        claim = entry(variant(scope("chip", "ex3588")))
        assert build(claim).pending() == []
        assert len(build(claim, board="Example EX3588").pending()[0].variants) == 1

    def test_a_variant_that_holds_a_dangerous_command_is_never_offered(self, build):
        bad = variant(scope("board", "Example NPU Board"), value="rm -rf /", text="Run rm -rf / there.")
        assert build(entry(bad)).pending() == []

    def test_the_person_takes_the_variant_or_the_value_or_neither(self, build):
        claim = entry(variant(scope("board", "Example NPU Board")))
        taken = build(claim)
        (pending,) = taken.pending()
        taken.decide(pending, "variant", variant=pending.variants[0])
        (draft,) = taken.drafts
        assert draft.values["quantizations"] == ["W8A16"] and not draft.pending
        assert "a variant for this hardware, taken on your decision" in draft.notes["quantizations"].source
        used = build(claim)
        used.decide(used.pending()[0], "use")
        assert used.drafts[0].values["quantizations"] == ["int8"]
        assert "confirmed by you" in used.drafts[0].notes["quantizations"].source
        skipped = build(claim)
        skipped.decide(skipped.pending()[0], "skip")
        assert dict(skipped.drafts[0].gaps)["quantizations"] == \
            "you did not use the archive entry hailo:hailo8/quantizations"

    def test_only_a_variant_of_the_waiting_value_can_be_taken(self, build):
        proposal = build(entry(variant(scope("board", "Example NPU Board"))))
        (pending,) = proposal.pending()
        for other in (None, variant()):
            with pytest.raises(ValueError, match="does not belong"):
                proposal.decide(pending, "variant", variant=other)
        assert proposal.pending() == [pending]

    def test_the_expert_s_accepted_entry_keeps_the_fitting_variants(self, build):
        fitting, other = variant(scope("board", "Example NPU Board")), variant(value="w4a16")
        proposal = build(entry(fitting, other, status="unconfirmed"))
        (pending,) = proposal.pending()
        proposal.accept_expert(pending, entry(fitting.model_copy(), other))
        assert [c.value for c in pending.variants] == ["w8a16"]
        proposal.accept_expert(pending, entry(other))
        assert pending.variants == []


def test_the_terminal_names_the_variant_and_takes_it(monkeypatch, tmp_path):
    from types import SimpleNamespace

    from click.testing import CliRunner

    from orchestrator import cli
    pytest.importorskip("anthropic")
    pytest.importorskip("openai")
    from orchestrator.Core import format_proposal
    from orchestrator.Core.format_proposal import FormatValuesAnswer, build_proposal
    from test_template_values import DOC, GOOD_VALUES, PROBE, value

    def require(self):
        self.framework_manager, self._initialized = SimpleNamespace(ditto_archive=SimpleNamespace()), True
        return self
    values = [v for v in GOOD_VALUES if v["path"] != "quantizations"] + [value("quantizations", ["int8"], "A1")]
    answer = FormatValuesAnswer.model_validate({"formats": [{"id": "hef", "values": values}]})
    claim = entry(variant(scope("board", "Example NPU Board")))
    monkeypatch.setattr(cli.FrameworkContext, "require_framework", require)
    monkeypatch.setattr(cli, "_ditto_notice_once", lambda: None)
    monkeypatch.setattr(cli, "_run_ditto", lambda ctx, provider, model: object())
    monkeypatch.setattr(format_proposal, "propose",
                        lambda ditto, path: build_proposal(answer, [DOC], PROBE, claims=[claim], needed=5))
    monkeypatch.setattr(cli, "_interactive", lambda: True)
    probe = tmp_path / "probe.txt"
    probe.write_text(PROBE)
    out = CliRunner().invoke(cli.cli, ["module", "propose-values", str(probe)], input="variant1\n")
    assert out.exit_code == 0, out.output
    text = " ".join(out.output.split())
    assert "variant1 applies to this hardware: W8A16" in text and "Why it differs: reason unknown" in text
    assert "(use, variant1, skip)" in text                       # a confirmed entry needs no second confirmation
    assert "a variant for this hardware, taken on your decision" in text
