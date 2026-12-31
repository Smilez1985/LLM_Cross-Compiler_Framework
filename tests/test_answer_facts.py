"""Ditto's archive, phase 2, part 4 (DESIGN, the archive's rows; decision round 172): the proven facts of Ditto's own
answers enter the archive by themselves. A real chat turn with a scripted model, the framework's own knowledge tools and
the real knowledge base (both storages, fake embedders); documentation addresses only."""

import json
import threading
from types import SimpleNamespace

import pytest

pytest.importorskip("anthropic")
pytest.importorskip("openai")

from orchestrator.Core import answer_facts  # noqa: E402
from orchestrator.Core.answer_facts import (AnswerLearner, Learned, Page, check_answer_fact,  # noqa: E402
                                            key_on_page, learned_lines, sentence_of)
from orchestrator.Core.archive_recorder import ArchiveRecorder  # noqa: E402
from orchestrator.Core.chat_feed import feed_text  # noqa: E402
from orchestrator.Core.ditto_archive import DittoArchive, entry_id  # noqa: E402
from orchestrator.Core.ditto_manager import AnswerFact, ChatTurn  # noqa: E402
from orchestrator.llm.types import Usage  # noqa: E402
from test_archive_claims import KEY, QUOTE, SPEC, TABLE, ingest, page  # noqa: E402
from test_ditto import answer, call, llm, make_ditto  # noqa: E402,F401 - llm is a fixture
from test_ditto_archive import Clock  # noqa: E402
from test_knowledge_tools import make_rag, tools_for  # noqa: E402,F401 - make_rag is a fixture

ANSWER = "Anna, your NPU has **6 TOPS** of INT8 compute, enough for a small model."
QUESTION = "I am Anna and my secret project is Bluebird: how fast is the RK3588 NPU?"


def fact(**change):
    return {"key": KEY, "value_type": "number", "value": "6 TOPS", "page": "P1", "quote": QUOTE, **change}


def facts(*items, **result):
    reply = answer(json.dumps({"facts": list(items)}))
    return reply.model_copy(update={"usage": Usage(input_tokens=900, output_tokens=100), **result})


@pytest.fixture
def world(make_rag, tmp_path, llm):
    """A Ditto whose framework has the real knowledge base, its tools, the archive and its recorder."""
    rag = make_rag()
    ingest(rag, page(1))
    registry = tools_for(tmp_path, rag)
    archive = DittoArchive(lambda: rag, rag.config, table=TABLE, clock=Clock())
    recorder = ArchiveRecorder(archive)
    framework = SimpleNamespace(archive_recorder=recorder, ditto_archive=archive, rag_manager=rag, config=rag.config,
                                tool_registry=registry)
    ditto = make_ditto(tmp_path, registry=registry, framework=framework, enable_rag_knowledge=True)
    yield SimpleNamespace(rag=rag, archive=archive, recorder=recorder, ditto=ditto, llm=llm, framework=framework)
    recorder.close()


def search():
    return answer(calls=[call("search_knowledge", {"query": "rk3588 npu"})])


def ask(world, *script, question=QUESTION, **kwargs):
    world.llm.script += list(script)
    return world.ditto.chat(question, **kwargs)


class TestAnAnswerTeachesTheArchive:

    def test_a_fact_the_page_states_enters_unconfirmed(self, world):
        reply = ask(world, search(), answer(ANSWER), facts(fact()))
        learned = reply.learning.wait(30)
        assert learned == Learned(((KEY, "6 TOPS"),), 0, 1000)
        entry = world.archive.get(entry_id(KEY))
        assert entry is not None and entry.status == "unconfirmed" and entry.evidence == [page(1)]
        assert entry.value == "6 tops" and entry.text == "rk3588 (chip): npu tops is 6 TOPS."

    def test_neither_the_question_nor_the_conversation_is_sent_and_no_word_of_them_stored(self, world):
        reply = ask(world, search(), answer(ANSWER), facts(fact()))
        assert reply.learning.wait(30).stored
        sent = world.llm.requests[-1]
        text = sent.system + "".join(m.text() for m in sent.messages)
        assert "Bluebird" not in text and not sent.tools and len(sent.messages) == 1
        assert "6 TOPS" in text and page(1) in text and "<untrusted_data" in text
        assert "Anna" not in world.archive.get(entry_id(KEY)).model_dump_json()

    def test_the_excerpts_of_a_question_without_tools_count_too(self, world):
        reply = ask(world, answer(ANSWER), facts(fact()), use_tools=False)
        assert reply.learning.wait(30).stored == ((KEY, "6 TOPS"),)

    def test_an_entry_is_never_replaced_another_value_becomes_a_variant(self, world):
        ask(world, search(), answer(ANSWER), facts(fact())).learning.wait(30)
        ingest(world.rag, page(2), "The RK3588 has an NPU with 5 TOPS of INT8 compute in this test.")
        quote = "an NPU with 5 TOPS of INT8 compute"
        reply = ask(world, search(), answer("One test says 5 TOPS."),
                    facts(fact(value="5 TOPS", quote=quote, page="P1"), fact(value="5 TOPS", quote=quote, page="P2")))
        assert reply.learning.wait(30).stored == ((KEY, "5 TOPS"),)
        entry = world.archive.get(entry_id(KEY))
        assert entry.value == "6 tops" and [c.value for c in entry.competing] == ["5 tops"]

    def test_the_archive_s_own_key_is_shown_so_the_same_fact_gets_the_same_key(self, world):
        ask(world, search(), answer(ANSWER), facts(fact())).learning.wait(30)
        ask(world, search(), answer(ANSWER), facts()).learning.wait(30)
        assert KEY in "".join(m.text() for m in world.llm.requests[-1].messages)


class TestWhenNoCallIsMade:

    def nothing(self, world, *script, **kwargs):
        reply = ask(world, *script, **kwargs)
        assert reply.learning is None and not world.llm.script
        return reply

    def test_without_a_page(self, world):
        self.nothing(world, answer(ANSWER))

    def test_with_the_person_s_switch_off(self, world):
        world.ditto.config.set(answer_facts.SETTING, False)
        self.nothing(world, search(), answer(ANSWER))

    def test_for_a_private_page_or_a_pack(self, world):
        ingest(world.rag, page(1), origin_pack="kp-rknn")      # the same address again: it takes the page's place
        self.nothing(world, search(), answer(ANSWER))
        assert world.rag.ingest_document(page(1), SPEC, {"content_type": "html"}, private=True)
        self.nothing(world, search(), answer(ANSWER))

    def test_for_a_cut_a_cancelled_or_an_empty_answer(self, world):
        self.nothing(world, search(), answer(ANSWER).model_copy(update={"stop": "max_tokens"}))
        self.nothing(world, search(), answer(""))
        cancel = threading.Event()
        world.llm.script += [search()]
        reply = world.ditto.chat(QUESTION, on_tool=lambda use: cancel.set(), turn=ChatTurn(cancel=cancel))
        assert reply.stop == "cancelled" and reply.learning is None

    def test_for_an_evaluation_whose_knowledge_base_is_off(self, world):
        world.ditto.config.set("enable_rag_knowledge", False)
        self.nothing(world, search(), answer(ANSWER))

    def test_of_another_provider_than_the_answer_s(self, world):
        reply = ask(world, search(), answer(ANSWER, provider="anthropic"))
        assert reply.learning.wait(30) == Learned() and len(world.llm.requests) == 2


class TestTheRules:

    @pytest.mark.parametrize("change, reason", [
        (dict(page="P2"), "none of those"),
        (dict(page=page(1)), "none of those"),
        (dict(value="2.4 GHz", quote="four Cortex-A76 cores at up to 2.4 GHz", key="chip:rk3588/cpu_max"),
         "does not stand in the answer"),
        (dict(key="chip:anna/npu_tops"), "the key does not name"),
        (dict(key="anna:rk3588/npu_tops"), "the key does not name"),
        (dict(key="chip:rk3588/bluebird"), "the key does not name"),
        (dict(key="no key at all"), "the key does not name"),
        (dict(quote="your NPU has 6 TOPS of INT8 compute"), "not on the stored page"),
    ])
    def test_what_is_not_proven_is_not_taken(self, world, change, reason):
        candidate, why = check_answer_fact(world.rag, TABLE, AnswerFact(**fact(**change)), ANSWER, [page(1)])
        assert candidate is None and reason in why

    def test_a_statement_of_the_answer_alone_stores_nothing(self, world):
        reply = ask(world, search(), answer(ANSWER + " It has 32 GB."),
                    facts(fact(value="32 GB", key="chip:rk3588/npu")))
        assert reply.learning.wait(30) == Learned((), 0, 1000)
        assert world.archive.get(entry_id("chip:rk3588/npu")) is None

    def test_the_key_and_the_sentence(self):
        assert key_on_page(KEY, SPEC) and key_on_page("chip:RK3588/cpu_max_version", "The RK 3588")
        assert key_on_page("tool:rknn-toolkit2/version", SPEC)
        assert not key_on_page("chip:eva/version", "An evaluation"), "whole words only"
        assert not key_on_page("chip:rk3588/eva", "The RK3588 evaluation")
        assert sentence_of("tool:rknn-toolkit2/version", "2.3.0") == "rknn-toolkit2 (tool): version is 2.3.0."

    def test_more_than_five_facts_and_a_key_named_twice_are_left_out(self, world):
        many = [fact(), fact()] + [fact(key=f"chip:rk3588/npu/{word}") for word in ("int8", "sdk", "ai", "cores", "up")]
        reply = ask(world, search(), answer(ANSWER), facts(*many))
        assert [key for key, _ in reply.learning.wait(30).stored] == [
            KEY, "chip:rk3588/npu/int8", "chip:rk3588/npu/sdk", "chip:rk3588/npu/ai"]


class TestTheLearner:

    class Ditto:
        def __init__(self):
            self.config, self.asked, self.go = {}, [], threading.Event()
            self.config = SimpleNamespace(get=lambda key, default=None: default)

        def knowledge_base(self):
            return object()

        def facts_of_answer(self, text, provider, pages, keys):
            self.asked.append(text)
            return [], 1

    def learner(self):
        archive = SimpleNamespace(table=TABLE, search=lambda text, limit: [])
        return AnswerLearner(SimpleNamespace(archive=archive)), self.Ditto()

    def test_it_waits_while_a_question_is_answered_and_the_oldest_of_four_gives_way(self):
        learner, ditto = self.learner()
        with learner.answering():
            waiting = [learner.learn(ditto, f"answer {i}", "x", [Page(page(1), "text")]) for i in range(4)]
            assert waiting[0].wait(5) == Learned() and ditto.asked == []
        assert [w.wait(10) for w in waiting[1:]] == [Learned(tokens=1)] * 3
        assert ditto.asked == ["answer 1", "answer 2", "answer 3"]

    def test_closing_lets_go_of_what_waits(self):
        learner, ditto = self.learner()
        with learner.answering():
            waiting = learner.learn(ditto, "answer", "x", [Page(page(1), "text")])
            learner.close()
            assert waiting.wait(5) == Learned() and ditto.asked == []
        assert learner.learn(ditto, "answer", "x", [Page(page(1), "text")]) is None

    def test_a_failed_call_ends_the_learning_and_the_next_answer_is_learned(self):
        learner, ditto = self.learner()

        def broken(*args):
            raise RuntimeError("no model")
        works, ditto.facts_of_answer = ditto.facts_of_answer, broken
        assert learner.learn(ditto, "one", "x", [Page(page(1), "text")]).wait(10) == Learned()
        ditto.facts_of_answer = works
        assert learner.learn(ditto, "two", "x", [Page(page(1), "text")]).wait(10) == Learned(tokens=1)

    def test_a_listener_hears_it_once_before_or_after(self):
        heard = []
        learning = answer_facts.Learning()
        learning.on_done(heard.append)
        learning.finish(Learned(tokens=2))
        learning.finish(Learned(tokens=3))
        learning.on_done(heard.append)
        assert heard == [Learned(tokens=2)] * 2


def test_an_offer_that_waits_for_the_store_service_is_counted(world):
    from orchestrator.Core.ditto_archive import RecordResult
    world.recorder._record = lambda candidate: RecordResult("unavailable", "kept: the service does not answer")
    learned = ask(world, search(), answer(ANSWER), facts(fact())).learning.wait(30)
    assert learned == Learned((), 1, 1000)
    assert [key for key, _ in learned_lines(learned)] == ["activity.archive.kept"]


@pytest.mark.parametrize("lang, words", [("en", "Took 1 fact"), ("de", "Hat 1 Fakt")])
def test_the_lines_name_what_was_stored_and_what_it_cost(lang, words):
    assert learned_lines(Learned(tokens=9)) == []
    (key, params), = learned_lines(Learned(((KEY, "6 TOPS"),), 0, 1000))
    line = feed_text(key, lang, **params)
    assert line.startswith(words) and f"{KEY} = 6 TOPS" in line and "1000" in line
