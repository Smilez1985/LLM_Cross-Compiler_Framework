"""Exporting snapshots through the store service llmcf-store, part (2b) of step 2 of the account llmcf (docs/DESIGN.md,
Secrets, sign-in and accounts): the service hands each snapshot over in parts (`knowledge.snapshot_read`) with what the
copy is checked against (`knowledge.snapshot_check`: its sha256, its size and its count of private excerpts); the
person's process writes the copy through the framework's one export (Core/knowledge_snapshots.export_snapshots with
the client's ServiceSnapshotSource), checks it by sha256 and counts the person's own reservation ledger at the
destination.

A real knowledge base (Qdrant Edge, the fake embedders of test_rag) behind a knowledge host reached in this process."""

import gzip
import hashlib
import json
import shutil
from pathlib import Path
from types import SimpleNamespace

import pytest

from orchestrator.Core import knowledge_snapshots as ks
from orchestrator.Core.disk_plan import DiskNeed, ReservationLedger, device_of
from orchestrator.store_service import client, knowledge_client
from orchestrator.store_service.knowledge import SNAPSHOT_PART
from orchestrator.store_service.knowledge_client import ServiceKnowledge, ServiceSnapshotSource
from tests.test_store_crawl import records, service  # noqa: F401 - the fixture

GIB = 1024 ** 3
PAGE = "https://docs.example.com/npu"
TEXT = "The NPU of the board runs RKNN models converted with rknn-toolkit2."


def one_snapshot(service):  # noqa: F811
    kb = service.kb()
    assert kb.ingest_document(PAGE, TEXT, {"title": "NPU"}, replace=True)
    name = kb.create_snapshot("first", "the test")
    return kb, name, service.folder / ks.FOLDER / f"{name}{ks.SUFFIX}"


def counting(service):  # noqa: F811
    """Counts the requests the client sends, by name."""
    seen = []
    call = service.call

    def counted(op, **fields):
        seen.append(op)
        return call(op, **fields)
    return counted, seen


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_an_export_writes_each_copy_from_the_services_parts_and_checks_it(service, tmp_path,  # noqa: F811
                                                                         monkeypatch):
    _, name, original = one_snapshot(service)
    target = tmp_path / "usb"
    target.mkdir()
    part = 100
    monkeypatch.setattr(knowledge_client, "SNAPSHOT_PART", part)
    call, seen = counting(service)
    kb = ServiceKnowledge(SimpleNamespace(config={}), call=call)
    before = records(service)
    (result,) = kb.export_snapshots([name], target)
    copy = target / original.name
    assert result.ok and result.problem == "" and result.copy == str(copy) and result.private == 0
    assert copy.read_bytes() == original.read_bytes() and result.sha256 == sha(original)
    parts = -(-original.stat().st_size // part)
    assert original.stat().st_size > 3 * part and seen.count("knowledge.snapshot_read") == parts + 1   # and the end
    assert seen.count("knowledge.snapshot_check") == 1 and seen.count("knowledge.snapshot_files") == 1
    assert not any(p.name.endswith(".part") for p in target.iterdir())
    assert records(service) == before   # reading is not a change: nothing is recorded


def test_a_file_already_at_the_destination_is_never_overwritten(service, tmp_path):  # noqa: F811
    kb, name, original = one_snapshot(service)
    target = tmp_path / "usb"
    target.mkdir()
    shutil.copyfile(original, target / original.name)
    (result,) = kb.export_snapshots([name], target)
    assert result.ok and result.problem == "already there with the same content"
    (target / original.name).write_bytes(b"something else")
    (result,) = kb.export_snapshots([name], target)
    assert not result.ok and "nothing was overwritten" in result.problem
    assert (target / original.name).read_bytes() == b"something else"


def test_what_the_export_refuses_before_it_copies_anything(service, tmp_path):  # noqa: F811
    kb, name, original = one_snapshot(service)
    target = tmp_path / "usb"
    target.mkdir()
    with pytest.raises(ValueError, match="No such knowledge snapshot: nope"):
        kb.export_snapshots(["nope"], target)
    with pytest.raises(ValueError, match="at least one"):
        kb.export_snapshots([], target)
    with pytest.raises(ValueError, match="is not a folder"):
        kb.export_snapshots([name], tmp_path / "missing")
    with pytest.raises(ValueError, match="other than the snapshots' own folder"):
        kb.export_snapshots([name], original.parent)
    assert list(target.iterdir()) == []


def test_the_room_at_the_destination_counts_the_persons_own_ledger(service, tmp_path, monkeypatch):  # noqa: F811
    _, name, _ = one_snapshot(service)
    target = tmp_path / "usb"
    target.mkdir()
    state = tmp_path / "state"
    state.mkdir()
    real = shutil.disk_usage
    free = 3 * GIB

    def usage(path):
        return shutil._ntuple_diskusage(100 * GIB, 100 * GIB - free, free) if str(path).startswith(str(target)) \
            else real(path)
    monkeypatch.setattr(shutil, "disk_usage", usage)
    framework = SimpleNamespace(config=SimpleNamespace(user_state_dir=str(state)))
    kb = ServiceKnowledge(framework, call=service.call)
    assert ServiceSnapshotSource(kb).ledger_dir() == state
    # A running build of the person reserved most of what is free there.
    plenty = lambda path: shutil._ntuple_diskusage(100 * GIB, 0, 100 * GIB)  # noqa: E731
    ReservationLedger(state).reserve([DiskNeed("output", target, 2 * GIB, "a build")], "build", "a build",
                                     disk_usage=plenty)
    assert ReservationLedger(state).outstanding(device_of(target)) == 2 * GIB
    with pytest.raises(ValueError, match="reserved by running builds or downloads"):
        kb.export_snapshots([name], target)
    assert list(target.iterdir()) == []
    # Without the person's folder no ledger counts (never the service's folder of the person).
    (result,) = service.kb().export_snapshots([name], target)
    assert result.ok


def test_a_part_the_service_does_not_hand_over_leaves_no_copy(service, tmp_path):  # noqa: F811
    _, name, _ = one_snapshot(service)
    target = tmp_path / "usb"
    target.mkdir()

    def broken(op, **fields):
        if op == "knowledge.snapshot_read" and fields.get("offset"):   # the first part comes, the next does not
            raise client.StoreUnavailable("the service stopped")
        return service.call(op, **fields)
    (result,) = ServiceKnowledge(SimpleNamespace(config={}), call=broken).export_snapshots([name], target)
    assert not result.ok and result.problem.startswith("could not be copied (OSError: the store service did not hand")
    assert list(target.iterdir()) == []


def test_a_copy_that_does_not_match_the_services_sha256_is_removed(service, tmp_path):  # noqa: F811
    _, name, _ = one_snapshot(service)
    target = tmp_path / "usb"
    target.mkdir()

    def other(op, **fields):
        reply = service.call(op, **fields)
        if op == "knowledge.snapshot_check":
            reply = {**reply, "sha256": "0" * 64}
        return reply
    (result,) = ServiceKnowledge(SimpleNamespace(config={}), call=other).export_snapshots([name], target)
    assert not result.ok and "does not match the original (sha256)" in result.problem
    assert list(target.iterdir()) == []


def test_the_count_of_private_excerpts_comes_from_the_service(service, tmp_path):  # noqa: F811
    kb, _, original = one_snapshot(service)
    handmade = original.parent / f"handmade{ks.SUFFIX}"
    with gzip.open(handmade, "wt", encoding="utf-8") as f:
        f.write(json.dumps({"private": 2}) + "\n")
    target = tmp_path / "usb"
    target.mkdir()
    (result,) = kb.export_snapshots(["handmade"], target)
    assert result.ok and result.private == 2 and "do not pass the file on" in result.private_note


def test_the_services_reading_requests_and_their_checks(service):  # noqa: F811
    _, name, original = one_snapshot(service)
    check = service.call("knowledge.snapshot_check", name=name)
    assert check["sha256"] == sha(original) and check["size_bytes"] == original.stat().st_size
    assert check["private"] == 0
    first = service.call("knowledge.snapshot_read", name=name, offset=0, length=10)
    assert first["size_bytes"] == original.stat().st_size
    import base64
    assert base64.b64decode(first["data"]) == original.read_bytes()[:10]
    end = service.call("knowledge.snapshot_read", name=name, offset=original.stat().st_size + 5, length=10)
    assert end["data"] == ""
    for fields, code in (({"name": "nope"}, "not_found"), ({"name": "../alice"}, "not_found"),
                         ({"name": name, "length": SNAPSHOT_PART + 1}, "protocol"),
                         ({"name": name, "length": 0}, "protocol"), ({"name": name, "offset": -1}, "protocol"),
                         ({"name": name, "offset": True}, "protocol"), ({"name": 5}, "protocol")):
        with pytest.raises(client.StoreRefused) as e:
            service.call("knowledge.snapshot_read", **fields)
        assert e.value.code == code, fields
    with pytest.raises(client.StoreRefused) as e:
        service.call("knowledge.snapshot_check", name="nope")
    assert e.value.code == "not_found"
    # A part fits in one message of the channel, as base64.
    from orchestrator.store_service import protocol
    assert -(-SNAPSHOT_PART // 3) * 4 < protocol.MAX_MESSAGE - 4096


def test_a_link_in_the_snapshot_folder_is_not_followed(service, tmp_path):  # noqa: F811
    if not hasattr(Path, "symlink_to") or __import__("os").name == "nt":
        pytest.skip("a link needs a privilege on Windows")
    _, _, original = one_snapshot(service)
    secret = tmp_path / "elsewhere.bin"
    secret.write_bytes(b"not a snapshot")
    (original.parent / f"linked{ks.SUFFIX}").symlink_to(secret)
    for op in ("knowledge.snapshot_read", "knowledge.snapshot_check"):
        with pytest.raises(client.StoreRefused) as e:
            service.call(op, name="linked")
        assert e.value.code == "not_found"
