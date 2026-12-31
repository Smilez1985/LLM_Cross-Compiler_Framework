#!/usr/bin/env python3
"""
Ditto's archive, phase 2, part 4: the proven facts of Ditto's own answers (DESIGN, Ditto, the archive's rows; round
172).

What a tool reports is learned from its typed result already (Core/archive_recorder.py). This module adds the facts of
an answer that rest on a page: when a chat turn ended with a complete answer and a public web page of the knowledge base
came up in it, Ditto is asked once more, in the background, which facts of that answer those pages state. The model
proposes; the framework decides (`check_answer_fact`):

- the page is one of those the answer rested on, and the rules of Core/archive_claims.py hold (the quote is on the
  stored page, the value is in the quote);
- the value stands in the answer itself, so nothing else of a page comes in this way;
- the words of the key stand on the page, and the stored sentence is written here from the key and the value. So no
  word of a conversation reaches the archive.

What passes goes the recorder's way into the archive as a web page's claim: unconfirmed, never in the place of an
entry, a differing value as a variant. The model is given the answer and the pages' excerpts, never the person's
question or the conversation, and only through the provider that gave the answer.

One thread asks, only while no question is being answered in this process; at most MAX_WAITING answers wait, in memory
only. The person switches it with the setting `archive_from_answers` (on by default); no tool of an AI does.
"""

import re
import threading
from collections import deque
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import Any, Callable, Deque, Dict, Generator, List, Optional, Sequence, Tuple

from orchestrator.Core.archive_claims import ClaimOffer, check_claim, page_text, value_in_quote
from orchestrator.Core.ditto_archive import Candidate
from orchestrator.rag.corrections import note
from orchestrator.rag.reading import local_models_only, source_kind
from orchestrator.schemas.archive import KEY_PATTERN, normalize_value
from orchestrator.utils.helpers import redact_secrets
from orchestrator.utils.logging import get_logger
from orchestrator.utils.said import say

SETTING = "archive_from_answers"
MAX_FACTS = 5             # facts taken from one answer
MAX_WAITING = 3           # answers that wait for their turn; the oldest one gives way
KNOWN_KEYS = 8            # keys of the archive shown to the model, so the same fact gets the same key
STORED = ("created", "merged", "replaced", "contested")
# What a key from an answer may be about. A closed list: the kind is a free word otherwise, and no word of a
# conversation may reach the archive.
KEY_KINDS = ("chip", "board", "target", "tool", "library", "sdk", "driver", "kernel", "runtime", "engine", "format",
             "model", "project")
# Technical words a property may use although the page does not: a unit, a bound, a sort of value, a part of a computer.
GENERIC_WORDS = frozenset((
    "max", "min", "maximum", "minimum", "type", "version", "count", "size", "speed", "support", "supported", "default",
    "name", "number", "rate", "width", "value", "total", "latest", "required", "tops", "ghz", "mhz", "gb", "mb", "bits",
    "bit", "cores", "of", "per", "cpu", "gpu", "npu", "ram", "dram", "memory", "storage", "clock", "frequency",
    "compute", "performance", "bandwidth", "context", "length", "format", "quantization", "license", "architecture",
    "interface", "power", "release"))
_KEY = re.compile(KEY_PATTERN)
_WORDS = re.compile(r"[a-z0-9]+")


@dataclass(frozen=True)
class Page:
    """An excerpt of a public web page of the knowledge base an answer rested on."""
    address: str
    text: str


@dataclass(frozen=True)
class Learned:
    """What one answer taught the archive: `stored` as (key, value) in their order, `kept` the offers that wait for the
    store service, `tokens` what the extra call used."""
    stored: Tuple[Tuple[str, str], ...] = ()
    kept: int = 0
    tokens: int = 0


class Learning:
    """An answer's learning while it is under way: wait for it or be told (in the thread that finished it)."""

    def __init__(self) -> None:
        self._done = threading.Event()
        self._lock = threading.Lock()
        self._listeners: List[Callable[[Learned], None]] = []
        self.result = Learned()

    def wait(self, timeout: Optional[float] = None) -> Optional[Learned]:
        """The result, or None when it is not there within `timeout` seconds."""
        return self.result if self._done.wait(timeout) else None

    def on_done(self, listener: Callable[[Learned], None]) -> None:
        """Calls `listener` with the result once, at once when it is there already."""
        with self._lock:
            if not self._done.is_set():
                self._listeners.append(listener)
                return
        listener(self.result)

    def finish(self, result: Learned) -> None:
        with self._lock:
            if self._done.is_set():
                return
            self.result = result
            self._done.set()
            listeners, self._listeners = self._listeners, []
        for listener in listeners:
            try:
                listener(result)
            except Exception as e:  # noqa: BLE001 - a listener never stops the learning
                get_logger("AnswerFacts").warning(f"A listener failed: {e.__class__.__name__}")


# --- the pages of an answer -------------------------------------------------------------------------------------------

def pages_of(tool: str, result: Any) -> List[Page]:
    """The public web pages a knowledge tool's typed result showed. An excerpt the person corrected is left out: it
    holds the person's words, not the page's."""
    if tool == "search_knowledge":
        return [Page(str(hit.source), str(hit.content)) for hit in getattr(result, "results", None) or ()
                if getattr(hit, "kind", "") == "web" and not getattr(hit, "correction", "")]
    if tool == "read_knowledge_source":
        source = getattr(result, "source", None)
        if getattr(source, "kind", "") != "web":
            return []
        return [Page(str(getattr(source, "source", "")), str(chunk.content))
                for chunk in getattr(result, "chunks", None) or () if not getattr(chunk, "correction", "")]
    return []


def pages_of_hits(hits: Sequence[Any]) -> List[Page]:
    """The same for the excerpts that come along with a question asked without tools (RAGManager.search's hits)."""
    pages = []
    for hit in hits:
        meta = {**dict(getattr(hit, "metadata", None) or {}), "source": str(hit.source)}
        if source_kind(meta) == "web" and not note(meta):
            pages.append(Page(str(hit.source), str(hit.content)))
    return pages


# --- the rules --------------------------------------------------------------------------------------------------------

def _words(text: str) -> List[str]:
    return _WORDS.findall(text.casefold())


def _names(words: Sequence[str], name: str) -> bool:
    """Whether whole words of the page, one after the other, make up `name` ("RK 3588" names rk3588, "evaluation" does
    not name eva)."""
    for start in range(len(words)):
        joined = ""
        for word in words[start:]:
            joined += word
            if joined == name:
                return True
            if not name.startswith(joined):
                break
    return False


def sentence_of(key: str, value: str) -> str:
    """The stored sentence, written from the key and the value only."""
    subject, prop = key.split("/", 1)
    kind, name = subject.split(":", 1)
    return f"{name} ({kind}): {re.sub(r'[_/]+', ' ', prop).strip()} is {value}."


def key_on_page(key: str, page: str) -> bool:
    """Whether the key names things of the page: its kind is one of KEY_KINDS, and its subject and each word of its
    property (but a generic one) stand there as whole words, compared by letters and digits."""
    if not _KEY.match(key):
        return False
    kind, rest = key.split(":", 1)
    subject, prop = rest.split("/", 1)
    words = _words(page)
    return kind in KEY_KINDS and _names(words, "".join(_words(subject))) and all(
        word in GENERIC_WORDS or word in words for word in _words(prop))


def check_answer_fact(rag: Any, table: Dict[str, Any], fact: Any, answer: str,
                      addresses: Sequence[str]) -> Tuple[Optional[Candidate], str]:
    """(the candidate for the archive, "") or (None, why the fact is not proven)."""
    number = re.fullmatch(r"[Pp]?(\d{1,3})", str(fact.page).strip())
    if number is None or not 1 <= int(number.group(1)) <= len(addresses):
        return None, "the page is none of those the answer rested on"
    address = addresses[int(number.group(1)) - 1]
    key, raw = str(fact.key).strip(), " ".join(str(fact.value).split())
    value = normalize_value(fact.value_type, raw)
    if not value or not value_in_quote(fact.value_type, value, answer):
        return None, "the value does not stand in the answer"
    if not key_on_page(key, page_text(rag, address)[1]):
        return None, "the key does not name what the page is about"
    return check_claim(rag, table, ClaimOffer(key, fact.value_type, raw, sentence_of(key, raw), address, fact.quote))


# --- the learner ------------------------------------------------------------------------------------------------------

@dataclass
class _Job:
    ditto: Any
    answer: str
    provider: str
    pages: List[Page]
    learning: Learning = field(default_factory=Learning)


class AnswerLearner:
    """Asks for the facts of finished answers, one after the other, and hands the proven ones to the recorder."""

    def __init__(self, recorder: Any):
        self.recorder = recorder
        self.logger = get_logger("AnswerFacts")
        self._changed = threading.Condition()
        self._answering = 0
        self._jobs: Deque[_Job] = deque()
        self._worker: Optional[threading.Thread] = None
        self._closed = False

    @contextmanager
    def answering(self) -> Generator[None, None, None]:
        """While a question is being answered no learning call starts."""
        with self._changed:
            self._answering += 1
        try:
            yield
        finally:
            with self._changed:
                self._answering -= 1
                self._changed.notify_all()

    def learn(self, ditto: Any, answer: str, provider: str, pages: Sequence[Page]) -> Optional[Learning]:
        """Queues an answer; None when there is nothing to learn from it: no page, the person's switch is off, or no
        knowledge base."""
        if not pages or not answer.strip() or not enabled(ditto.config) or ditto.knowledge_base() is None:
            return None
        job = _Job(ditto, answer, provider, list(dict.fromkeys(pages)))
        dropped: List[_Job] = []
        with self._changed:
            if self._closed:
                return None
            self._jobs.append(job)
            while len(self._jobs) > MAX_WAITING:
                dropped.append(self._jobs.popleft())
            if self._worker is None:
                self._worker = threading.Thread(target=self._work, name="answer-facts", daemon=True)
                self._worker.start()
            self._changed.notify_all()
        for old in dropped:
            old.learning.finish(Learned())
        return job.learning

    def _work(self) -> None:
        while True:
            with self._changed:
                while self._jobs and self._answering and not self._closed:
                    self._changed.wait()
                if self._closed or not self._jobs:
                    self._worker = None    # decided under the lock: the next answer starts a new thread
                    return
                job = self._jobs.popleft()
            try:
                self._learn(job)
            except Exception as e:  # noqa: BLE001 - the archive never fails an answer
                self.logger.warning(f"An answer taught the archive nothing: {redact_secrets(str(e))[:300]}")
                job.learning.finish(Learned())

    def _known_keys(self, answer: str) -> List[str]:
        try:
            return [hit.entry.key for hit in self.recorder.archive.search(answer[:500], limit=KNOWN_KEYS)]
        except Exception as e:  # noqa: BLE001 - only a help for the same fact to get the same key
            self.logger.debug(f"The archive's keys could not be read: {e.__class__.__name__}")
            return []

    def _learn(self, job: _Job) -> None:
        with local_models_only():
            keys = self._known_keys(job.answer)
        addresses = list(dict.fromkeys(page.address for page in job.pages))
        facts, tokens = job.ditto.facts_of_answer(
            job.answer, job.provider, [(addresses.index(p.address) + 1, p.address, p.text) for p in job.pages], keys)
        rag, table = job.ditto.knowledge_base(), self.recorder.archive.table
        ready: List[Candidate] = []
        for fact in facts[:MAX_FACTS] if rag is not None else ():
            candidate, why = check_answer_fact(rag, table, fact, job.answer, addresses)
            if candidate is None:
                self.logger.debug(f"A fact of an answer was not taken: {why}")
            elif candidate.key not in [other.key for other in ready]:
                ready.append(candidate)

        def done(outcomes: Sequence[Any]) -> None:
            stored = tuple((candidate.key, candidate.value) for candidate, outcome in zip(ready, outcomes)
                           if outcome.outcome in STORED)
            kept = sum(1 for o in outcomes if o.outcome == "unavailable" and str(o.reason).startswith("kept"))
            self.logger.info(f"An answer taught the archive {len(stored)} fact(s) ({tokens} tokens).")
            job.learning.finish(Learned(stored, kept, tokens))
        if ready:
            self.recorder.offer_claims(ready, done)
        else:
            done(())

    def close(self) -> None:
        """No further call starts; what waited is let go (one that is under way ends with the process)."""
        with self._changed:
            self._closed = True
            jobs, self._jobs = list(self._jobs), deque()
            self._changed.notify_all()
        for job in jobs:
            job.learning.finish(Learned())


# --- the person's switch, and what is said ----------------------------------------------------------------------------

def enabled(config: Any) -> bool:
    value = config.get(SETTING, True) if config is not None else True
    return value is None or bool(value)


def set_enabled(config: Any, on: bool) -> bool:
    """The one writer of the setting (`llm-cli ditto archive answers`, the archive window); ValueError when it cannot
    be set, False when it holds for this run but could not be saved. The person's alone: no tool of an AI calls it."""
    if config.set(SETTING, bool(on)) is False:
        raise ValueError(say("kb.arch.answers_unset", setting=SETTING))
    saver = getattr(config, "save_user_config", None)
    return bool(saver()) if callable(saver) else True


def learned_lines(learned: Learned) -> List[Tuple[str, Dict[str, str]]]:
    """What the chat's console and the terminal say, as text keys with their values; nothing when nothing was stored."""
    lines = []
    if learned.stored:
        facts = "; ".join(f"{key} = {value}" for key, value in learned.stored)
        lines.append(("activity.archive.learned", {"count": str(len(learned.stored)), "facts": facts,
                                                   "tokens": str(learned.tokens)}))
    if learned.kept:
        lines.append(("activity.archive.kept", {"count": str(learned.kept)}))
    return lines


__all__ = ["AnswerLearner", "Learned", "Learning", "MAX_FACTS", "Page", "SETTING", "check_answer_fact", "enabled",
           "learned_lines", "pages_of", "pages_of_hits", "sentence_of", "set_enabled"]
