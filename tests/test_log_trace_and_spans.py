"""
Step 8 of "One log the person and Ditto read" (DESIGN, the row of the one log; decision round 143, 2026-12-11).

The logger's own methods are typed and used: the framework's logger class (FrameworkLogger) declares trace, start_perf
and end_perf; a step whose start and end lie in different places writes the same duration entry as log_step (every job
of the job service, a board session); TRACE is a level a part can have, the reader ranks it below DEBUG, and trace
entries hold only closed words (a board session's operations, the registry's tool calls, a job's state changes).
"""

import json
import logging
import time

import pytest
from pydantic import BaseModel

from orchestrator.remote.transport import Transport
from orchestrator.utils.logging import (FrameworkLogger, LogLevel, PART_LEVELS, PerfSpan, apply_part_levels,
                                        framework_logger, get_logger, part_levels_of)

PERFORMANCE = LogLevel.PERFORMANCE.value
TRACE = LogLevel.TRACE.value
PARTS = ("PartT", "JobService", "orchestrator.remote.session", "ToolRegistry")


@pytest.fixture
def records(caplog):
    caplog.set_level(1)
    yield caplog


@pytest.fixture
def traced():
    """The parts of these tests at TRACE (the finest level); no part keeps its level afterwards."""
    apply_part_levels({part: "TRACE" for part in PARTS})
    yield
    apply_part_levels({})


def of_level(records, level, name=None):
    return [r for r in records.records if r.levelno == level and (name is None or r.name == name)]


# --- the logger class -------------------------------------------------------------------------------------------------

class TestTheLoggerClass:

    def test_every_logger_the_framework_hands_out_is_its_own_class(self):
        assert isinstance(get_logger("PartT"), FrameworkLogger)
        assert isinstance(logging.getLogger("made.after.the.import"), FrameworkLogger)

    def test_a_logger_made_before_the_import_becomes_one_and_keeps_its_handlers(self):
        plain = logging.Logger("made.before")
        handler = logging.NullHandler()
        plain.addHandler(handler)
        made = framework_logger(plain)
        assert made is plain and isinstance(made, FrameworkLogger) and made.handlers == [handler]

    def test_nothing_is_attached_at_run_time_any_more(self):
        logger = get_logger("PartT")
        assert not {"start_perf", "end_perf", "trace"} & set(vars(logger))


# --- the spans --------------------------------------------------------------------------------------------------------

class TestSpans:

    def test_a_span_writes_the_same_entry_as_log_step(self, records, traced):
        logger = get_logger("PartT")
        span = logger.start_perf("step across places")
        assert isinstance(span, PerfSpan) and span.part == "PartT"
        took = logger.end_perf(span)
        [entry] = of_level(records, PERFORMANCE, "PartT")
        assert entry.step == "step across places" and entry.part == "PartT" and entry.duration_ms >= 0
        assert entry.getMessage().startswith("step across places took ") and took >= 0

    def test_a_failed_span_says_so_and_a_quick_one_under_its_threshold_writes_nothing(self, records, traced):
        logger = get_logger("PartT")
        logger.end_perf(logger.start_perf("broke"), failed=True)
        logger.end_perf(logger.start_perf("quick", threshold_ms=60_000))
        [entry] = of_level(records, PERFORMANCE, "PartT")
        assert entry.step == "broke" and entry.getMessage().endswith("and failed")

    def test_a_span_that_never_ends_leaves_nothing_behind(self):
        """The span is the caller's: there is no table of open operations that would keep it."""
        from orchestrator.utils import logging as fw_logging
        get_logger("PartT").start_perf("never ends")
        assert not hasattr(fw_logging, "PerformanceTracker")
        assert not hasattr(fw_logging._logging_manager, "performance_tracker")

    def test_every_job_gets_its_duration_whichever_way_it_ends(self, records, traced):
        from orchestrator.Core.job_service import JobService
        jobs = JobService()
        done = jobs.start("crawl", "mcp", lambda handle: {"ok": True})
        failed = jobs.start("crawl", "mcp", lambda handle: (_ for _ in ()).throw(ValueError("refused")))
        cancelled = jobs.create("crawl", "mcp")
        jobs.cancel(cancelled.job_id)
        for job in (done, failed):
            ends = time.monotonic() + 10
            while not jobs.wait(job.job_id, timeout=1).finished and time.monotonic() < ends:
                pass
            assert job.finished
        # a waiter wakes when the state changes; the job's own thread writes the entry right after (outside the lock)
        ends = time.monotonic() + 10
        while len(of_level(records, PERFORMANCE, "JobService")) < 3 and time.monotonic() < ends:
            time.sleep(0.01)
        entries = [r.getMessage() for r in of_level(records, PERFORMANCE, "JobService")]
        assert len(entries) == 3 and all(m.startswith("job crawl took ") for m in entries)
        assert sum(m.endswith("and failed") for m in entries) == 2   # failed and cancelled; done is no failure
        assert all(job.span is None for job in (done, failed, cancelled))

    def test_a_board_session_gets_its_duration_from_its_login_to_its_close(self, records, traced):
        from orchestrator.remote.session import RemoteSession
        session = RemoteSession.attached(object(), transport_factory=lambda client: Board())
        time.sleep(0.01)
        session.close()
        session.close()   # a second close writes nothing more
        [entry] = of_level(records, PERFORMANCE, "orchestrator.remote.session")
        assert entry.step == "board session" and entry.duration_ms > 0


# --- the level TRACE --------------------------------------------------------------------------------------------------

class TestTheTraceLevel:

    def test_trace_is_written_only_where_a_parts_level_is_trace(self, records):
        logger = get_logger("PartT")
        apply_part_levels({"PartT": "DEBUG"})
        logger.trace("not at debug")
        apply_part_levels({"PartT": "TRACE"})
        logger.trace("at trace")
        apply_part_levels({})
        assert [r.getMessage() for r in of_level(records, TRACE, "PartT")] == ["at trace"]

    def test_trace_is_a_level_a_part_can_have(self):
        assert PART_LEVELS[0] == "TRACE"
        assert part_levels_of({"BuildEngine": "trace"}) == {"BuildEngine": "TRACE"}

    def test_the_reader_ranks_trace_below_debug(self, tmp_path):
        from orchestrator.utils.framework_log import LEVELS, read_entries
        lines = [{"timestamp": "2026-12-11T10:00:00", "level": "TRACE", "logger_name": "x", "message": "t"},
                 {"timestamp": "2026-12-11T10:00:01", "level": "DEBUG", "logger_name": "x", "message": "d"}]
        (tmp_path / "framework.log").write_text("\n".join(json.dumps(e) for e in lines) + "\n", encoding="utf-8")
        assert LEVELS[0] == "TRACE"
        assert [e["level"] for e in read_entries(tmp_path, level="debug")] == ["DEBUG"]
        assert [e["level"] for e in read_entries(tmp_path, level="trace")] == ["TRACE", "DEBUG"]
        # "everything" (the reader's default, LoggingManager.export_logs) still means everything
        assert [e["level"] for e in read_entries(tmp_path)] == ["TRACE", "DEBUG"]

    def test_an_export_holds_everything_by_default(self):
        from orchestrator import cli
        level = next(p for p in cli.logs.commands["export"].params if p.name == "level")
        assert level.default == "trace"

    def test_the_cli_the_window_and_the_ai_tool_offer_trace(self):
        from orchestrator import cli
        from orchestrator.tools.tools_mojo import ReadFrameworkLogIn
        assert "trace" in cli.LOG_LEVEL_CHOICE.choices and "trace" in cli.PART_LEVEL_CHOICE.choices
        assert ReadFrameworkLogIn(level="trace").level == "trace"
        from orchestrator.utils.l10n_logs import TEXTS
        assert TEXTS["en"]["logs.level.trace"] and TEXTS["de"]["logs.level.trace"]

    def test_the_log_window_lists_trace(self, qapp, tmp_path):
        pytest.importorskip("PySide6")
        from orchestrator.gui import log_window
        assert "trace" in log_window.LEVELS and log_window.PART_LEVELS[0] == "TRACE"


# --- the trace entries: closed words only -----------------------------------------------------------------------------

class Board(Transport):
    """A board's connection: every command answers, nothing else happens."""

    def __init__(self):
        self.sent = []

    def run(self, script, *, stdin=None, timeout=0.0, limit=0):
        from orchestrator.remote.transport import Result
        self.sent.append(script)
        return Result(0, "", "")

    def alive(self):
        return True

    def close(self):
        pass


class In(BaseModel):
    secret_text: str = ""


class Out(BaseModel):
    text: str = ""


class TestTraceEntries:

    def test_a_board_operation_is_traced_by_its_verb_never_its_arguments(self, records, traced):
        from orchestrator.remote import gate
        from orchestrator.remote.session import RemoteSession
        session = RemoteSession.attached(object(), transport_factory=lambda client: Board())
        session.run(gate.script("file-size", "/home/radxa/llmcf/private-model.gguf"))
        session.run("echo a script with words")
        session.close()
        traced_words = [r.getMessage() for r in of_level(records, TRACE, "orchestrator.remote.session")]
        assert traced_words == ["board operation file-size", "board command"]

    def test_a_tool_call_is_traced_by_its_name_and_the_callers_kind(self, tmp_path, records, traced):
        from orchestrator.tools.audit import AuditLog
        from orchestrator.tools.policy import PolicyStore, ToolTier
        from orchestrator.tools.registry import ToolContext, ToolRegistry, ToolSpec
        reg = ToolRegistry(PolicyStore(tmp_path), AuditLog(tmp_path / "audit.db"))
        reg.register(ToolSpec("probe", "Probe", "", ToolTier.READ, In, Out, lambda inp: Out(text="ok")))
        reg.call("probe", {"secret_text": "do not log me"}, ToolContext("mcp"))
        traced_words = [r.getMessage() for r in of_level(records, TRACE, "ToolRegistry")]
        assert traced_words == ["tool probe called by mcp"]

    def test_a_jobs_state_changes_are_traced_by_id_kind_and_state(self, records, traced):
        from orchestrator.Core.job_service import JobService
        jobs = JobService()
        job = jobs.create("crawl", "mcp")
        jobs.update(job.job_id, progress=(1, 2, "a page with private words"))
        jobs.cancel(job.job_id, reason="the person's own reason")
        traced_words = [r.getMessage() for r in of_level(records, TRACE, "JobService")]
        assert traced_words == [f"job {job.job_id} (crawl): queued", f"job {job.job_id} (crawl): cancelled"]
