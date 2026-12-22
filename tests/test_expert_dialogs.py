"""
Asking the expert from the terminal and the expert's own tool permissions (DESIGN, Ditto as the pilot in the module
wizard, step 3c-4c, decision round 130): `llm-cli ditto archive ask-expert` runs only in a terminal, shows the plan,
sends nothing without the person's yes (No by default) and accepts nothing without it; `module propose-values` offers
the expert while one is usable and asks the question again after an acceptance, with the entry as accepted; the
expert's framework search is the caller `expert` with permissions of its own, apart from Ditto's.
"""

import json
from types import SimpleNamespace

import pytest

from orchestrator.Core import archive_expert, archive_expert_call as expert_call
from orchestrator.llm.model_prices import Cost
from orchestrator.tools.policy import (CALLER_EXPERT, PERSON_CALLERS, Decision, ToolPolicy, reset_policy,
                                       with_section)
from test_pilot_claims import answer_of, entry, without
from test_template_values import DOC, PROBE, value
from test_web_search_tool import env, yes  # noqa: F401 - the fixture and its helper
from tests.hosts import names_host

pytest.importorskip("anthropic")
pytest.importorskip("openai")


class TestTheExpertsOwnPermissions:

    def test_the_expert_is_a_caller_of_its_own(self):
        assert CALLER_EXPERT == "expert" and CALLER_EXPERT in PERSON_CALLERS
        policy = with_section(ToolPolicy(), "expert", overrides={"web_search": Decision.ASK})
        assert policy.callers["expert"].overrides["web_search"] == Decision.ASK
        assert ToolPolicy.model_validate(policy.model_dump()).callers["expert"] is not None
        assert "expert" not in reset_policy(policy, "expert").callers
        with pytest.raises(ValueError, match="ditto, mcp or expert"):
            with_section(ToolPolicy(), "nobody", overrides={})

    def test_its_search_runs_as_the_expert_with_its_own_decision(self, env):  # noqa: F811
        registry = env.registry
        shared = ToolPolicy(configured=True, overrides={"web_search": Decision.ASK},
                            reviewed=[s.name for s in registry.list()])
        registry.policy_store.replace(shared)
        framework = SimpleNamespace(config=SimpleNamespace(get=env.settings.get), tool_registry=registry)
        assert expert_call.framework_search_refusal(framework) == "", "no own section: the shared permissions"
        registry.policy_store.replace(with_section(shared, "expert", overrides={"web_search": Decision.DENY}))
        assert "deny web_search" in expert_call.framework_search_refusal(framework)
        assert registry.decide(registry.get("web_search"), None, "ditto") == Decision.ASK, "Ditto's stays apart"
        registry.policy_store.replace(with_section(shared, "expert", overrides={"web_search": Decision.ASK}))
        asked = []
        output = expert_call.framework_searcher(framework, yes(asked))("web_search", {"query": "RK3588 NPU TOPS"})
        assert names_host(output, "docs.radxa.com") and len(asked) == 1 and "RK3588 NPU TOPS" in asked[0]
        newest = registry.audit.entries(limit=1)[0]
        assert newest["actor"] == "expert" and newest["tool"] == "web_search"


def pending_proposal():
    """A proposal whose quantizations rest on an unconfirmed archive entry (as test_pilot_claims builds it)."""
    from orchestrator.Core.format_proposal import build_proposal
    values = without("quantizations") + [value("quantizations", ["int8", "int16"], "A1")]
    return build_proposal(answer_of(values), [DOC], PROBE, claims=[entry()], needed=5)


def confirmed(claim):
    return claim.model_copy(update={"status": "confirmed", "confirmed_by": "person"})


class TestTheProposalAfterTheExpert:

    def test_an_accepted_verdict_waits_for_the_person_again(self):
        proposal = pending_proposal()
        (pending,) = proposal.pending()
        with pytest.raises(ValueError, match="not the one"):
            proposal.accept_expert(pending, entry(key="hailo:hailo8/other"))
        proposal.accept_expert(pending, confirmed(entry()), ["int8"])
        assert pending in proposal.pending(), "nothing is filled by the acceptance itself"
        assert pending.value == ["int8"] and pending.entry.status == "confirmed"
        proposal.decide(pending, "use")
        draft, = proposal.drafts
        assert draft.values["quantizations"] == ["int8"]
        assert "confirmed by you" in draft.notes["quantizations"].source
        with pytest.raises(ValueError, match="does not wait"):
            proposal.accept_expert(pending, confirmed(entry()))


def check(usable=True):
    from orchestrator.llm.catalog import load_catalog
    return archive_expert.ExpertCheck("ok" if usable else "none", "anthropic:claude-opus-5-5" if usable else "",
                                      "anthropic:claude-haiku-5-5",
                                      web_search=load_catalog().providers["anthropic"].web_search)


def plan_of(claim, web=expert_call.WEB_NONE):
    return expert_call.ExpertPlan(claim, check(), "system", "prompt", "SENT TEXT", web, 1_000,
                                  Cost(0.02, ["Estimated cost: at most $0.0200."]))


VERDICT = expert_call.ExpertVerdict(verdict="doubtful", reasons=["The datasheet says int8 only."],
                                    corrected_value="int8", corrected_sentence="The Hailo-8 runs int8 models.")


@pytest.fixture
def terminal(monkeypatch):
    """The CLI with a framework whose archive holds one entry, the expert usable, plan/ask/accept recorded."""
    from orchestrator import cli
    claim = entry()
    calls = []
    archive = SimpleNamespace(resolve_id=lambda text: claim.id, get=lambda entry_id: claim, confirm=calls.append)
    framework = SimpleNamespace(ditto_archive=archive)

    def require(self):
        self.framework_manager, self._initialized = framework, True
        return self
    monkeypatch.setattr(cli.FrameworkContext, "require_framework", require)
    monkeypatch.setattr(cli, "_interactive", lambda: True)
    monkeypatch.setattr(archive_expert, "check_for", lambda fw, *a, **k: check())
    monkeypatch.setattr(expert_call, "web_mode", lambda fw, c: expert_call.WEB_NONE)

    def plan(fw, the_entry, max_output, max_searches=0, expert_check=None, actor=None, refresh_balance=False):
        calls.append(("plan", the_entry.id, max_output, max_searches, actor))
        return plan_of(the_entry)

    def ask(fw, the_plan, actor, execute_tool=None, cancelled=None, without_balance=False):
        calls.append(("ask", actor, without_balance))
        return expert_call.ExpertResult(VERDICT, Cost(0.01, ["Cost: $0.0100."]))

    def accept(fw, entry_id, result, actor, use_corrected=False):
        calls.append(("accept", entry_id, actor, use_corrected))
        return confirmed(claim)
    monkeypatch.setattr(expert_call, "plan", plan)
    monkeypatch.setattr(expert_call, "ask", ask)
    monkeypatch.setattr(expert_call, "accept", accept)
    return SimpleNamespace(cli=cli, claim=claim, calls=calls)


def invoke(terminal, *args, input=""):
    from click.testing import CliRunner
    return CliRunner().invoke(terminal.cli.cli, ["ditto", "archive", "ask-expert", *args], input=input)


class TestTheCommand:

    def test_it_needs_a_terminal(self, terminal, monkeypatch):
        monkeypatch.setattr(terminal.cli, "_interactive", lambda: False)
        out = invoke(terminal, "11111111", "--max-output", "1000")
        assert out.exit_code == 1 and "needs a terminal" in out.output and terminal.calls == []

    def test_the_output_limit_is_required(self, terminal):
        out = invoke(terminal, "11111111")
        assert out.exit_code == 2 and "--max-output" in out.output

    def test_nothing_is_sent_without_the_yes(self, terminal):
        out = invoke(terminal, "11111111", "--max-output", "1000", input="\n")
        assert out.exit_code == 0, out.output
        assert "SENT TEXT" in out.output and "at most $0.0200" in out.output and "Nothing was sent" in out.output
        assert [c[0] for c in terminal.calls] == ["plan"]

    def test_the_verdict_and_the_corrected_value_on_the_person_s_answer(self, terminal):
        out = invoke(terminal, "11111111", "--max-output", "1000", input="y\ny\ncorrected\n")
        assert out.exit_code == 0, out.output
        assert "Ask without a confirmed balance?" in out.output, "no balance read: the person's explicit yes"
        assert "Verdict: doubtful" in out.output and "Corrected value: int8" in out.output
        assert ("ask", "cli", True) in terminal.calls
        assert ("plan", terminal.claim.id, 1000, 0, "cli") in terminal.calls, "the balance is read for the person"
        assert ("accept", terminal.claim.id, "cli", True) in terminal.calls and "Accepted:" in out.output

    def test_no_is_the_default_after_the_verdict(self, terminal):
        out = invoke(terminal, "11111111", "--max-output", "1000", input="y\ny\n\n")
        assert out.exit_code == 0, out.output
        assert not any(c[0] == "accept" for c in terminal.calls)


def test_propose_values_offers_the_expert_and_asks_again(terminal, monkeypatch, tmp_path):
    from click.testing import CliRunner
    from orchestrator.Core import format_proposal
    cli = terminal.cli
    proposal = pending_proposal()
    monkeypatch.setattr(cli, "_ditto_notice_once", lambda: None)
    monkeypatch.setattr(cli, "_run_ditto", lambda ctx, provider, model: object())
    monkeypatch.setattr(format_proposal, "propose", lambda ditto, path: proposal)
    probe = tmp_path / "probe.txt"
    probe.write_text(PROBE)
    out = CliRunner().invoke(cli.cli, ["module", "propose-values", str(probe)],
                             input="expert\n1000\ny\ny\ncorrected\nuse\n")
    assert out.exit_code == 0, out.output
    assert "ask the expert" in out.output and "An unconfirmed claim" in out.output
    assert "A confirmed claim of Ditto's archive" in out.output, "asked again with the entry as accepted"
    assert ("accept", terminal.claim.id, "cli", True) in terminal.calls
    draft, = proposal.drafts
    assert draft.values["quantizations"] == "int8" and "confirmed by you" in draft.notes["quantizations"].source


def test_the_balance_command_shows_the_expert_s_account(terminal, monkeypatch):
    from click.testing import CliRunner
    from decimal import Decimal
    from orchestrator.Core import account_balance, ecb_rates, model_ranking
    from orchestrator.Core.ecb_rates import Rate, Rates
    asked = []

    def balances_for(fw, actor, refresh=False, **_):
        asked.append((actor, refresh))
        return [account_balance.Balance("ok", "DeepSeek", [account_balance.Amount("CNY", Decimal("110"), "total")],
                                        "GET https://api.deepseek.com/user/balance",
                                        "https://api-docs.deepseek.com/api/get-user-balance")]
    monkeypatch.setattr(account_balance, "balances_for", balances_for)
    monkeypatch.setattr(ecb_rates, "rates_for", lambda *a, **k: Rates({"CNY": Rate("CNY", Decimal("7.2306"),
                                                                                   "2026-12-02")}))
    monkeypatch.setattr(model_ranking, "state_dir_of", lambda fw: ".")
    runner = CliRunner()
    out = runner.invoke(terminal.cli.cli, ["ditto", "archive", "balance", "--refresh"])
    assert out.exit_code == 0, out.output
    assert "total: 110.00 CNY (about 15.21 EUR)" in out.output and asked == [("cli", True)]
    data = json.loads(runner.invoke(terminal.cli.cli, ["ditto", "archive", "balance", "--json"]).stdout)
    assert data["balances"][0]["amounts"][0]["value"] == "110" and data["rates"]["CNY"]["per_euro"] == "7.2306"
