"""Ditto's offers kept while the store service does not answer, part (2d-2b) of the account llmcf (docs/DESIGN.md,
Secrets, sign-in and accounts, step (2d); decision rounds 153 and 155): an offer made in the background that the
service did not answer is kept in the person's own state folder and handed in once the service answers again, oldest
first, each checked by the service then; the person's own actions and an AI's calls are never kept.

The service is a knowledge host reached in this process (tests/test_store_crawl.service) behind a switch that lets it
stop answering; the clock and the sleep of the 30 seconds are the test's."""

import os
import time
from types import SimpleNamespace

import pytest

from orchestrator.Core.ditto_archive import Candidate
from orchestrator.store_service import client, waiting
from orchestrator.store_service.archive_client import ServiceArchive
from orchestrator.store_service.knowledge_client import ServiceKnowledge, StoreNotAnswering
from orchestrator.store_service.waiting import UNREADABLE, WaitingOffers
from tests.test_store_crawl import ALICE, records, service  # noqa: F401 - the fixture

PAGES = [f"https://example{i}.org/npu" for i in range(1, 9)]


class Config(dict):
    """The framework's settings with the person's state folder, as ConfigManager gives them."""

    def __init__(self, state, **values):
        super().__init__(enable_rag_knowledge=True, **values)
        self.user_state_dir = str(state)

    def get(self, key, default=None):
        return super().get(key, default)


class Switch:
    """The service behind a switch: `down` makes it not answer (nobody listens), as while the system restarts it."""

    def __init__(self, service, monkeypatch):
        self.service, self.down, self.sent = service, False, []
        self.now = [0.0]
        monkeypatch.setattr(client, "state", lambda address=None: SimpleNamespace(answering=not self.down))

    def call(self, op, **fields):
        if self.down:
            raise client.StoreUnavailable("llmcf-store does not run")
        self.sent.append(op)
        return self.service.call(op, **fields)

    def sleep(self, seconds):
        self.now[0] += seconds

    def archive(self, config) -> ServiceArchive:
        kb = ServiceKnowledge(SimpleNamespace(config=config), call=self.call, sleep=self.sleep,
                              clock=lambda: self.now[0])
        kb.follows_setting = True
        return ServiceArchive(kb)


def candidate(n: int) -> Candidate:
    return Candidate(f"target:rk3588/npu{n}", f"The NPU of the RK3588 runs quantized models ({n}).", "sources",
                     PAGES[:2])


@pytest.fixture
def switch(service, monkeypatch):  # noqa: F811
    return Switch(service, monkeypatch)


def test_an_offer_the_service_does_not_answer_is_kept_and_handed_in_first_once_it_answers(switch, tmp_path):
    archive = switch.archive(Config(tmp_path / "state"))
    switch.down = True
    kept = archive.record_or_keep(candidate(1))
    assert kept.outcome == "unavailable" and kept.reason.startswith("kept")
    assert switch.now[0] >= 30   # the first one waited the 30 seconds of a request
    waited = switch.now[0]
    assert archive.record_or_keep(candidate(2)).reason.startswith("kept")
    assert switch.now[0] == waited, "while offers wait, a new one asks once and is kept without the 30 seconds"
    folder = waiting.offers_folder(tmp_path / "state")
    files = sorted(folder.glob("*.json"))
    assert len(files) == 2 and archive.waiting_offers() == 2
    if os.name != "nt":
        assert oct(folder.stat().st_mode & 0o777) == "0o700" and {oct(f.stat().st_mode & 0o777) for f in files} == {
            "0o600"}
    switch.down = False
    result = archive.record_or_keep(candidate(3))
    assert result.outcome == "created" and archive.waiting_offers() == 0
    assert [e.key for e in archive.entries()][::-1] == ["target:rk3588/npu1", "target:rk3588/npu2",
                                                        "target:rk3588/npu3"]   # oldest first, then the new one
    assert [r for r in records(switch.service) if r[0] == "archive.record"] == [("archive.record", "ok")] * 3


def test_the_hand_in_stops_where_the_service_stops_again_and_the_rest_wait_on(tmp_path):
    offers = WaitingOffers(tmp_path)
    for n in range(3):
        assert offers.keep({"key": f"k{n}"})
    seen = []

    def send(fields):
        if len(seen) == 1:
            raise StoreNotAnswering("did not answer")
        seen.append(fields["key"])
    done = offers.hand_in(send, stop=(StoreNotAnswering,))
    assert (done.handed, done.waiting, seen) == (1, 2, ["k0"])
    done = offers.hand_in(lambda fields: seen.append(fields["key"]))
    assert (done.handed, done.waiting, seen) == (2, 0, ["k0", "k1", "k2"])


def test_only_one_process_hands_the_offers_in(tmp_path):
    from filelock import FileLock
    offers = WaitingOffers(tmp_path)
    offers.keep({"key": "k"})
    other = FileLock(str(offers.folder / ".lock"), thread_local=False)
    other.acquire()
    try:
        done = offers.hand_in(lambda fields: pytest.fail("another process hands them in"))
        assert done.busy and done.waiting == 1
    finally:
        other.release()
    assert offers.hand_in(lambda fields: None).handed == 1


def test_a_kept_offer_that_cannot_be_read_is_set_aside_never_deleted_or_handed_in(tmp_path):
    offers = WaitingOffers(tmp_path)
    offers.keep({"key": "good"})
    broken = offers.folder / "00000000000000000001-0000.json"
    broken.write_text("{not json", encoding="utf-8")
    sent = []
    done = offers.hand_in(lambda fields: sent.append(fields["key"]))
    assert (done.handed, done.unreadable, sent) == (1, 1, ["good"])
    assert (offers.folder / (broken.name + UNREADABLE)).read_text(encoding="utf-8") == "{not json"
    assert offers.count() == 0 and offers.unreadable() == 1


def test_what_a_build_showed_of_a_variant_is_kept_and_handed_in_as_such(switch, tmp_path):
    from orchestrator.Core.archive_variants import built
    archive = switch.archive(Config(tmp_path / "state"))
    key = "chip:rk3588/npu_tops"
    for value, host in (("6 TOPS", "a"), ("8 TOPS", "b")):
        assert archive.record(Candidate(key, f"The NPU has {value}.", "sources", [f"https://{host}.example.org/x"],
                                        "number", value, "web")).entry is not None
    port = {"key": key, "value_type": "number", "value": "8 tops", "version": "b11429"}
    switch.down = True
    assert archive.describe_or_keep(built(port, "my_board", "b1")).reason.startswith("kept")
    archive.record_or_keep(candidate(1))
    switch.down = False
    assert archive.hand_in().handed == 2 and archive.waiting_offers() == 0
    entry, = archive.read_keys([key])
    assert entry.competing[0].state == "works" and entry.competing[0].state_fact.address == "build:b1"
    assert archive.read_keys([candidate(1).key])
    port["version"] = "b11430"
    assert archive.describe_or_keep(built(port, "my_board", "b2")).outcome == "described"


def test_at_most_so_many_offers_are_kept(switch, tmp_path, monkeypatch):
    monkeypatch.setattr(waiting, "MAX_WAITING", 2)
    archive = switch.archive(Config(tmp_path / "state"))
    switch.down = True
    reasons = [archive.record_or_keep(candidate(n)).reason for n in range(3)]
    assert [r.split(":")[0] for r in reasons] == ["kept", "kept", "not kept"] and archive.waiting_offers() == 2


def test_nothing_is_kept_for_the_persons_own_or_an_ais_call_nor_while_the_knowledge_base_is_off(switch, tmp_path):
    config = Config(tmp_path / "state")
    archive = switch.archive(config)
    switch.down = True
    result = archive.record(candidate(1))   # the call an AI's tool and the person's own actions use
    assert result.outcome == "unavailable" and "did not answer for 30 seconds" in result.reason
    config["enable_rag_knowledge"] = False
    assert "switched off" in archive.record_or_keep(candidate(2)).reason
    assert archive.waiting_offers() == 0
    config["enable_rag_knowledge"] = True
    archive.record_or_keep(candidate(3))
    config["enable_rag_knowledge"] = False
    switch.down = False
    assert archive.hand_in().waiting == 1   # kept while the person switched it off: handed in once it is on
    config["enable_rag_knowledge"] = True
    assert archive.hand_in().handed == 1


def test_the_recorder_hands_the_kept_offers_in_after_the_start_and_once_the_service_answers(switch, tmp_path):
    from orchestrator.Core.archive_recorder import ArchiveRecorder
    archive = switch.archive(Config(tmp_path / "state"))
    archive.waiting.keep(archive._fields(candidate(1)))
    switch.down = True
    recorder = ArchiveRecorder(archive)
    recorder.check_seconds = 0.05
    try:
        recorder.hand_in_soon()   # as attach_archive does: the service does not answer yet
        time.sleep(0.2)
        assert archive.waiting_offers() == 1
        switch.down = False
        deadline = time.monotonic() + 10
        while archive.waiting_offers() and time.monotonic() < deadline:
            time.sleep(0.05)
        assert archive.waiting_offers() == 0 and [e.key for e in archive.entries()] == ["target:rk3588/npu1"]
    finally:
        recorder.close()


def test_the_recorder_offers_through_the_keeping_archive(switch, tmp_path, monkeypatch):
    from orchestrator.Core import archive_recorder
    archive = switch.archive(Config(tmp_path / "state"))
    recorder = archive_recorder.ArchiveRecorder(archive)
    monkeypatch.setattr(archive_recorder, "extract", lambda tool, result, context: [candidate(1)])
    switch.down = True
    try:
        recorder._offer("get_artifact_details", object())   # what a tool result teaches, while the service is down
        assert recorder.offered == 1 and recorder.stored == 0 and recorder._waiting() == 1
    finally:
        recorder.close()


def test_mojo_says_how_many_offers_wait_and_which_were_set_aside(tmp_path):
    from orchestrator.Core.mojo.checks.store_service import waiting_findings
    from orchestrator.Core.mojo.findings import Severity
    framework = SimpleNamespace(config=Config(tmp_path))
    assert waiting_findings(framework) == []
    offers = WaitingOffers(tmp_path)
    offers.keep({"key": "a"})
    offers.keep({"key": "b"})
    (offers.folder / ("x.json" + UNREADABLE)).write_text("?", encoding="utf-8")
    info, warn = waiting_findings(framework)
    assert info.severity == Severity.INFO and info.message.startswith("2 of Ditto's offers") and \
        info.where == str(offers.folder)
    assert warn.severity == Severity.WARN and "1 kept offer(s)" in warn.message and warn.cannot == "person"
