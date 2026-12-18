"""The change of store through the store service llmcf-store, part (2b) of step 2 of the account llmcf (docs/DESIGN.md,
Secrets, sign-in and accounts): the service takes the knowledge base over into the other store and checks it
(Core/store_switch.switch, settle=False), keeps the record pending, the person's process changes and saves the setting
knowledge_store (it stays the person's), and the next request that carries the new store records the change. A request
that names another store than the last one makes the service let go of the store it has open.

A real knowledge base (Qdrant Edge or the vault, the fake embedders of test_rag) behind a knowledge host reached in this
process."""

import shutil

import pytest

from orchestrator.Core import store_switch
from orchestrator.Core.store_switch import STORE_EDGE, STORE_VAULT, SwitchFailed
from orchestrator.store_service import protocol
from tests.test_store_crawl import ALICE, records, service  # noqa: F401 - the fixture

PAGE = "https://docs.example.com/npu"
OTHER = "https://docs.example.com/power"
FIRST = "The NPU of the board runs RKNN models converted with rknn-toolkit2."
SECOND = "The board's power supply takes 5 V over USB-C and at least 3 A."


class PersonSettings(dict):
    """The person's settings as ConfigManager offers them to the client: get, set, and saving to config.yml."""

    def __init__(self, store=STORE_EDGE, saves=True):
        super().__init__(knowledge_store=store)
        self.saves, self.saved = saves, 0

    def set(self, key, value):
        self[key] = value
        return True

    def save_user_config(self):
        self.saved += 1
        return self.saves


def filled(service, config):  # noqa: F811
    kb = service.kb(config)
    assert kb.ingest_document(PAGE, FIRST, {"title": "NPU"}, replace=True)
    assert kb.ingest_document(OTHER, SECOND, {"title": "Power"}, replace=True)
    return kb


def texts(kb):
    return {source: " ".join(c["content"] for c in kb.read_source(source, 0, 50)[0]) for source in (PAGE, OTHER)}


def test_a_change_to_the_vault_is_taken_over_checked_saved_and_recorded(service):  # noqa: F811
    config = PersonSettings()
    kb = filled(service, config)
    before = texts(kb)
    plan = kb.store_plan(STORE_VAULT)
    assert plan.refusal == "" and plan.source == STORE_EDGE and plan.target == STORE_VAULT
    assert sum(plan.points.values()) == 2 and plan.lines()[0] == "From Qdrant Edge to the Markdown vault."
    steps = []
    record = kb.store_switch(STORE_VAULT, actor="gui", progress=lambda *a: steps.append(a))
    assert record["from"] == STORE_EDGE and record["to"] == STORE_VAULT and record["recorded"] is True
    assert sum(record["points"].values()) == 2 and record["checked"]["points"] == 2
    assert steps and steps[-1][0] == "write" and steps[-1][1] == steps[-1][2] == 2
    assert config["knowledge_store"] == STORE_VAULT and config.saved == 1   # the person's setting, saved here
    # The record of the last change is the service's, in the person's folder; nothing is pending any more.
    assert store_switch.read_record(service.folder)["to"] == STORE_VAULT
    assert not store_switch.pending_path(service.folder).exists()
    assert (service.folder / "vault").is_dir()
    assert texts(kb) == before   # read from the vault now
    assert records(service)[-2:] == [("knowledge.store_switch", "ok"), ("knowledge.store_switched", "ok")]


def test_the_change_back_to_qdrant_edge_embeds_every_point_again(service):  # noqa: F811
    config = PersonSettings()
    kb = filled(service, config)
    before = texts(kb)
    kb.store_switch(STORE_VAULT, actor="cli")
    plan = kb.store_plan(STORE_EDGE)
    assert plan.target_points and plan.model and plan.model_download_gb == 0.0
    record = kb.store_switch(STORE_EDGE, actor="cli")
    assert record["to"] == STORE_EDGE and record["checked"]["searched"] == 2
    assert config["knowledge_store"] == STORE_EDGE and texts(kb) == before


def test_a_setting_that_cannot_be_saved_leaves_the_store_in_use(service):  # noqa: F811
    config = PersonSettings(saves=False)
    kb = filled(service, config)
    with pytest.raises(SwitchFailed, match="could not be saved to config.yml; Qdrant Edge stays in use"):
        kb.store_switch(STORE_VAULT, actor="gui")
    assert config["knowledge_store"] == STORE_EDGE
    assert store_switch.read_record(service.folder) == {}   # no change is recorded
    assert store_switch.pending_path(service.folder).exists()   # only the service's pending record
    assert kb.chunk_count() == 2 and store_switch.unused_store_plan(service.host.manager(ALICE, service.folder, {
        "knowledge_store": STORE_EDGE})) is None
    with pytest.raises(ValueError, match="No change to Qdrant Edge is waiting"):
        kb._request("knowledge.store_switched", to=STORE_EDGE, actor="gui")


def test_only_the_person_changes_the_store(service):  # noqa: F811
    kb = filled(service, PersonSettings())
    for actor in ("ditto", "mcp", "agent"):
        with pytest.raises(PermissionError):
            kb.store_switch(STORE_VAULT, actor=actor)   # refused before anything is asked
        reply = service.host.handle(ALICE, service.folder, protocol.request(
            "knowledge.store_switch", target=STORE_VAULT, actor=actor), lambda **f: True)
        assert reply["error"] == "not_person"   # and by the service itself
    assert not store_switch.pending_path(service.folder).exists() and not (service.folder / "vault").exists()
    assert records(service)[-1] == ("knowledge.store_switch", "error") and kb.chunk_count() == 2


def test_what_the_plan_refuses_is_said_and_nothing_changes(service):  # noqa: F811
    kb = filled(service, PersonSettings())
    assert kb.store_plan(STORE_EDGE).refusal == "The knowledge base is kept in Qdrant Edge already."
    with pytest.raises(SwitchFailed, match="kept in Qdrant Edge already"):
        kb.store_switch(STORE_EDGE, actor="gui")
    assert "no store of the knowledge base" in kb.store_plan("s3").refusal


def test_without_room_on_the_disk_nothing_changes(service, monkeypatch):  # noqa: F811
    config = PersonSettings()
    kb = filled(service, config)
    monkeypatch.setattr(shutil, "disk_usage", lambda path: shutil._ntuple_diskusage(10 ** 12, 10 ** 12 - 10 ** 6,
                                                                                    10 ** 6))
    with pytest.raises(SwitchFailed, match="Not enough disk space for the change of store"):
        kb.store_switch(STORE_VAULT, actor="gui")
    monkeypatch.undo()
    assert config["knowledge_store"] == STORE_EDGE and kb.chunk_count() == 2
    assert not store_switch.pending_path(service.folder).exists()


def test_a_request_for_the_other_store_lets_go_of_the_one_open(service):  # noqa: F811
    config = PersonSettings()
    kb = filled(service, config)
    kb.store_switch(STORE_VAULT, actor="gui")
    kb.ingest_document(PAGE, "Only in the vault now.", {"title": "NPU"}, replace=True)
    # A process of the person that still has the old setting reads Qdrant Edge, as its setting says.
    old = service.kb(PersonSettings(STORE_EDGE))
    assert FIRST in " ".join(c["content"] for c in old.read_source(PAGE, 0, 50)[0])
    assert "Only in the vault now." in " ".join(c["content"] for c in kb.read_source(PAGE, 0, 50)[0])


@pytest.mark.parametrize("op, fields", [
    ("knowledge.store_switch", {"target": "s3", "actor": "gui"}),
    ("knowledge.store_switch", {"target": "vault"}),
    ("knowledge.store_switched", {"to": "vault", "actor": "gui"}),   # the request carries qdrant-edge
    ("knowledge.store_plan", {"target": 5}),
])
def test_a_store_request_s_fields_are_checked(service, op, fields):  # noqa: F811
    reply = service.host.handle(ALICE, service.folder, protocol.request(op, **fields), lambda **f: True)
    assert reply["ok"] is False and reply["error"] == protocol.E_PROTOCOL
