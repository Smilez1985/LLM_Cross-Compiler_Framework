"""The full log of every build is kept until the person deletes it (docs/DESIGN.md, decision round 162): written while
the build runs, secrets redacted, at most its first 4 and last 12 MiB; read by the CLI, the GUI and the tool
read_build_log after the process that ran the build is gone; deleted only by the person."""

import json
import os
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest

from orchestrator.Core import build_log_deletion, build_logs, build_records
from orchestrator.Core.build_store import OwnBuilds
from orchestrator.Core.build_logs import BuildLog, kept_logs, logs_dir, logs_of
from orchestrator.Core.builder import BuildProgress, BuildStatus
from orchestrator.Core.deletion import PlanChanged, accept
from tests.audit_double import taken

TOKEN = "hf_" + "a" * 34   # made by concatenation: nothing key-shaped stands in the repository


class Audit:
    def __init__(self):
        self.rows = []

    def record(self, *args, **kwargs):
        taken(*args, **kwargs)
        self.rows.append((args, kwargs))


class Config:
    """The settings the logs need: the per-user folder and the cache folder of the build records."""

    def __init__(self, root: Path):
        self.user_state_dir = root / "state"
        self.cache = root / "cache"

    def get(self, key, default=None):
        return str(self.cache) if key == "cache_dir" else default


@pytest.fixture
def config(tmp_path):
    return Config(tmp_path)


def folder_of(config) -> Path:
    folder = logs_dir(config)
    assert folder is not None
    return folder


def write(config, build_id="req_1_001", request_id="req_1", lines=("one", "two"), days=0.0, **facts) -> Path:
    log = BuildLog(folder_of(config), {"build_id": build_id, "request_id": request_id, "model": "org/model",
                                       "quantization": "Q4_K_M", **facts})
    for line in lines:
        log.append(line)
    log.finish()
    if days:
        past = (datetime.now(timezone.utc) - timedelta(days=days)).timestamp()
        os.utime(log.path, (past, past))
    return log.path


def record(config, build_id, status, request_id="req_1", **who):
    build_records.write_record(build_records.records_dir(config.cache), {
        "build_id": build_id, "request_id": request_id, "status": status, **build_records.this_process(), **who})


# --- writing ----------------------------------------------------------------------------------------------------------

def test_every_line_of_a_build_goes_to_its_file_redacted(config):
    progress = BuildProgress("b1", BuildStatus.QUEUED, "")
    progress.log_file = BuildLog(folder_of(config), {"build_id": "b1", "request_id": "r1", "model": f"m {TOKEN}"})
    progress.add_log("first")
    progress.add_warning(f"token {TOKEN}")
    (log,) = kept_logs(folder_of(config))
    assert (log.build_id, log.request_id) == ("b1", "r1"), "readable while the build runs"
    assert [line.split("] ", 1)[1] for line in log.lines()] == ["[INFO] first", log.lines()[1].split("] ", 1)[1]]
    assert TOKEN not in log.path.read_text(encoding="utf-8") and "WARNING: token" in log.lines()[1]
    if os.name == "posix":
        assert log.path.stat().st_mode & 0o777 == 0o600 and log.path.parent.stat().st_mode & 0o777 == 0o700


@pytest.fixture
def small(monkeypatch):
    monkeypatch.setattr(build_logs, "HEAD_BYTES", 400)
    monkeypatch.setattr(build_logs, "TAIL_BYTES", 1200)
    monkeypatch.setattr(build_logs, "SLACK_BYTES", 400)


def test_a_long_log_keeps_its_beginning_and_its_end_and_counts_the_rest(config, small):
    path = write(config, lines=[f"line {n:05d}" for n in range(2000)])
    lines = kept_logs(folder_of(config))[0].lines()
    (at,) = [i for i, line in enumerate(lines) if "lines left out here" in line]
    assert lines[0] == "line 00000" and lines[-1] == "line 01999"
    left_out = int(lines[at].split()[1])
    assert left_out + len(lines) - 1 == 2000, "every line is there or counted"
    assert int(lines[at + 1].split()[1]) == int(lines[at - 1].split()[1]) + left_out + 1
    assert path.stat().st_size <= 400 + 1200 + 120
    assert not list(path.parent.glob(".*"))


def test_a_running_log_never_grows_far_beyond_its_limit(config, small):
    log = BuildLog(folder_of(config), {"build_id": "b"})
    largest = 0
    for n in range(1000):
        log.append(f"line {n}")
        largest = max(largest, log.path.stat().st_size)
    assert largest <= 400 + 1200 + 400 + 200


def test_a_tool_cannot_pose_as_the_line_that_counts_what_is_left_out(config, small):
    forged = build_logs._LEFT_OUT.format(count=999999).rstrip("\n")
    write(config, lines=["start", f"x\n{forged}"] + [f"line {n}" for n in range(500)])
    lines = kept_logs(folder_of(config))[0].lines()
    assert " " + forged in lines and sum(line.startswith("[... ") for line in lines) == 1


def test_one_endless_line_is_cut(config):
    write(config, lines=["y" * (build_logs.MAX_LINE + 5000)])
    (line,) = kept_logs(folder_of(config))[0].lines()
    assert line.endswith(" [... cut ...]") and len(line) < build_logs.MAX_LINE + 50


def test_a_continued_build_goes_on_in_its_file_and_is_found_by_both_requests(config):
    write(config, "b1", "req_old", ["before"])
    write(config, "b1", "req_new", ["after"])
    (log,) = kept_logs(folder_of(config))
    assert log.lines() == ["before", "after"] and log.request_id == "req_old"
    records = [{"build_id": "b1", "request_id": "req_new"}]
    assert logs_of(folder_of(config), "req_new", records) == logs_of(folder_of(config), "req_old") == [log]


def test_a_log_that_cannot_be_written_never_stops_the_build(config, monkeypatch, tmp_path):
    (tmp_path / "file").write_text("not a folder")
    log = BuildLog(tmp_path / "file" / "logs", {"build_id": "b"})
    log.append("x")
    log.append("y")
    log.finish()
    full = BuildLog(folder_of(config), {"build_id": "b"})
    full.append("kept")
    monkeypatch.setattr(build_logs.os, "write", lambda *a: (_ for _ in ()).throw(OSError(28, "No space left")))
    full.append("lost")
    monkeypatch.undo()
    full.append("not tried again")
    full.finish()
    assert kept_logs(folder_of(config))[0].lines() == ["kept"]


def test_threads_write_whole_lines(config):
    log = BuildLog(folder_of(config), {"build_id": "b"})
    threads = [threading.Thread(target=lambda n=n: [log.append(f"{n}-" + "z" * 200) for _ in range(100)])
               for n in range(4)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    log.finish()
    log.append("a last word")
    lines = kept_logs(folder_of(config))[0].lines()
    assert len(lines) == 401 and all(len(line) == 202 for line in lines[:-1]) and log._fd is None


@pytest.mark.parametrize("build_id", ["../x", "", "a/b", ".hidden", None])
def test_an_id_that_is_no_file_name_gets_no_file(config, build_id):
    log = BuildLog(folder_of(config), {"build_id": build_id})
    log.append("x")
    assert not folder_of(config).exists() and logs_of(folder_of(config), str(build_id)) == []


def test_without_a_per_user_folder_no_log_is_kept():
    assert logs_dir(SimpleNamespace()) is None and logs_dir(None) is None
    assert kept_logs(None) == [] and logs_of(None, "b") == []


def test_the_build_engine_keeps_the_log_of_every_build(tmp_path, config, monkeypatch):
    from orchestrator.Core.builder import BuildConfiguration, BuildEngine, ModelFormat
    engine = object.__new__(BuildEngine)
    engine.__dict__.update(
        logger=build_logs.get_logger("t"), _lock=threading.Lock(), _running=set(), _builds={}, _build_targets={},
        _records={}, _settled=set(), max_concurrent_builds=1, _runs={},
        builds=OwnBuilds(config.user_state_dir, tmp_path), cache_dir=tmp_path,
        _executor=SimpleNamespace(submit=lambda run, c: run(c)))
    monkeypatch.setattr(engine, "_validate_build_config", lambda c: None)
    monkeypatch.setattr(engine, "_sweep_dead_containers", lambda: None)
    monkeypatch.setattr(engine, "_mark_module", lambda *a: None)

    def stages(c, progress):
        progress.add_log("compiling")
        return BuildStatus.COMPLETED
    monkeypatch.setattr(engine, "_execute_build_stages", stages)
    engine.build_model(BuildConfiguration(build_id="req_9_001", timestamp="", model_source="org/m",
                                          target_arch="t", target_format=ModelFormat.GGUF, output_dir=str(tmp_path),
                                          request_id="req_9"))
    (log,) = logs_of(folder_of(config), "req_9")
    assert log.lines()[-1].endswith("compiling") and log.model == "org/m"
    progress = engine.get_build_status("req_9_001")
    assert progress is not None and progress.log_file is not None and progress.log_file._fd is None


# --- reading ----------------------------------------------------------------------------------------------------------

def service_for(config, workflows=None):
    from orchestrator.Core.build_service import BuildService
    framework = SimpleNamespace(config=config, resolve_path=Path, orchestrator=SimpleNamespace(
        _workflows=workflows or {}, build_engine=SimpleNamespace(get_build_status=lambda b: None)))
    return BuildService(framework)


def test_an_ai_reads_the_log_of_a_build_another_process_ran(config):
    write(config, "req_1_001", lines=["\x1b[31mred\x1b[0m", f"{Path.home()}/models/x.gguf"], started="1")
    write(config, "req_1_002", lines=["second"], started="2")
    tail = service_for(config).log_tail("req_1")
    assert tail.lines[0] == "===== req_1_001 =====" and tail.lines[1] == "red" and tail.lines[-1] == "second"
    assert str(Path.home()) not in "\n".join(tail.lines)
    assert service_for(config).log_tail("req_1_002").lines == ["second"]


def test_a_log_that_is_gone_is_said_and_an_unknown_id_stays_unknown(config):
    from orchestrator.Core.build_service import BuildServiceError
    record(config, "req_1_001", "completed")
    with pytest.raises(BuildServiceError, match="No log of build request 'req_1' is kept") as gone:
        service_for(config).log_tail("req_1")
    assert gone.value.code == "not_supported"
    with pytest.raises(BuildServiceError, match="Unknown build request"):
        service_for(config).log_tail("req_2")


# --- deleting ---------------------------------------------------------------------------------------------------------

def plan_for(config, *args, **kwargs):
    plan = build_log_deletion.deletion_plan(config, Path, *args, **kwargs)
    assert plan is not None
    return plan


def test_the_log_of_a_running_build_is_never_offered(config):
    write(config, "b_run")
    write(config, "b_done", days=40)
    record(config, "b_run", "building")
    record(config, "b_done", "completed")
    assert [i.file_name for i in plan_for(config).items] == ["b_done.log"]
    with pytest.raises(build_log_deletion.UnknownBuildLog):
        plan_for(config, ["b_run"])
    assert build_log_deletion.deletion_plan(config, Path, older_than_days=50) is None
    assert len(plan_for(config, older_than_days=30).items) == 1
    record(config, "b_run", "building", pid=2 ** 22 + 7, process_started="gone")   # its process ended
    assert len(plan_for(config).items) == 2


def test_only_the_person_deletes_audited_first_and_exactly_the_accepted_list(config):
    path, other = write(config, "b1"), write(config, "b2")
    plan = plan_for(config, ["b1"])
    with pytest.raises(PermissionError):
        build_log_deletion.delete(config, Path, accept(plan, "mcp", "permanent"), audit=Audit())
    with pytest.raises(RuntimeError, match="audit log is not available"):
        build_log_deletion.delete(config, Path, accept(plan, "cli", "permanent"))
    with pytest.raises(RuntimeError, match="trash is not available"):
        build_log_deletion.delete(config, Path, accept(plan, "cli", "trash"), audit=Audit())
    broken = SimpleNamespace(record=lambda *a, **k: (_ for _ in ()).throw(OSError()))
    with pytest.raises(RuntimeError, match="cannot record"):
        build_log_deletion.delete(config, Path, accept(plan, "cli", "permanent"), audit=broken)
    assert path.exists()
    audit = Audit()
    result = build_log_deletion.delete(config, Path, accept(plan, "cli", "permanent"), audit=audit)
    assert result.done == ["Build log b1"] and not path.exists() and other.exists() and len(audit.rows) == 1
    with pytest.raises(PlanChanged):
        build_log_deletion.delete(config, Path, accept(plan, "cli", "permanent"), audit=audit)


def test_a_log_goes_to_the_trash_and_comes_back(config):
    from orchestrator.Core.trash import Trash
    path = write(config, "b1")
    trash = Trash(config.user_state_dir)
    result = build_log_deletion.delete(config, Path, accept(plan_for(config), "gui", "trash"), trash=trash,
                                       audit=Audit())
    assert not path.exists() and kept_logs(folder_of(config)) == []
    (entry,) = trash.entries()
    assert entry.kind == "build_log" and entry.id == result.trash_ids[0]


# --- the CLI and the GUI ----------------------------------------------------------------------------------------------

def cli(config, monkeypatch, *args, answers=None):
    from click.testing import CliRunner
    from orchestrator import cli as module
    monkeypatch.setattr(module, "_settings", lambda ctx: (config, Path))
    monkeypatch.setattr(module.FrameworkContext, "require_framework", lambda self: self)
    audit = Audit()
    monkeypatch.setattr(module, "_person_trash", lambda ctx, state: (None, audit))
    if answers is not None:
        monkeypatch.setattr(module, "confirm_deletion", lambda plan, **kw: accept(plan, "cli", "permanent"))
    return CliRunner().invoke(module.cli, ["-q", "build", "logs", *args])


def test_the_cli_lists_shows_and_deletes(config, monkeypatch):
    assert "No log of an ended build is kept." in cli(config, monkeypatch, "list").output
    write(config, "b1", "req_1", [f"line {n}" for n in range(300)] + ["\x1b]0;title\x07\x1b[2Jend\x07"])
    assert "b1" in cli(config, monkeypatch, "list").output
    shown = cli(config, monkeypatch, "show", "req_1", "--lines", "2").output
    assert "line 299\nend\n" in shown and "line 298" not in shown and "\x1b" not in shown and "\x07" not in shown
    assert "line 0\n" in cli(config, monkeypatch, "show", "b1", "--all").output
    missing = cli(config, monkeypatch, "show", "nope")
    assert missing.exit_code == 1 and "No log of build 'nope' is kept" in missing.output
    assert cli(config, monkeypatch, "delete").exit_code == 2
    assert cli(config, monkeypatch, "delete", "b1", "--all-ended").exit_code == 2
    assert cli(config, monkeypatch, "delete", "nope").exit_code == 1
    assert "Deleted: Build log b1" in cli(config, monkeypatch, "delete", "b1", answers="yes").output
    assert kept_logs(folder_of(config)) == []


def test_the_window_shows_and_deletes(qapp, config, monkeypatch):
    from orchestrator.gui import build_logs_window as window
    from orchestrator.gui import deletion_dialog
    write(config, "b_old", days=100)
    write(config, "b_new", lines=["\x1b[1mbold\x1b[0m"])
    told = []
    monkeypatch.setattr(window, "plain_box", lambda parent, kind, title, text, **kw: told.append(text))
    monkeypatch.setattr("orchestrator.gui.build_history_window.BuildDetailsDialog.exec", lambda self: 0)
    monkeypatch.setattr(deletion_dialog, "ask_deletion", lambda parent, plan, **kw: accept(plan, "gui", "permanent"))
    framework = SimpleNamespace(config=config, resolve_path=Path, audit=Audit(), tool_registry=None)
    monkeypatch.setattr("orchestrator.Core.trash.Trash.for_framework", lambda fw: None)
    dialog = window.BuildLogsDialog(framework, lang="en")
    try:
        assert dialog.table.rowCount() == 2 and dialog.status.text().startswith("2 logs")
        assert dialog.show_log() is None and dialog.delete_selected() is None and len(told) == 2
        dialog.select("b_new")
        shown = dialog.show_log()
        assert shown is not None and shown.text.toPlainText() == "bold"
        dialog.delete_older()
        assert [log.build_id for log in dialog.logs] == ["b_new"]
        dialog.select("b_new")
        dialog.delete_selected()
        assert dialog.logs == [] and not dialog.btn_all.isEnabled()
    finally:
        dialog.close()


def test_the_header_is_json_and_not_a_line_of_the_log(config):
    path = write(config, "b1", lines=["# not a header"])
    first, second = path.read_text(encoding="utf-8").splitlines()
    assert json.loads(first[2:])["build_id"] == "b1" and second == "# not a header"
    assert kept_logs(folder_of(config))[0].lines() == ["# not a header"]
