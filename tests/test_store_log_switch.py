"""The framework's log after the person's records moved into the store service llmcf-store, part (4e-2) of step 4 of the
account llmcf (docs/DESIGN.md, Secrets, sign-in and accounts; decision round 162): a process writes to framework.log
until the marker is there and to the service from then on, also when it runs meanwhile; every reader finds the log
where it is, and says so when only what waits on this disk could be read."""

import json
import logging
import time
from datetime import datetime
from types import SimpleNamespace

import pytest

from orchestrator.store_service import log_switch
from orchestrator.store_service.log_client import ServiceLog, ServiceLogHandler
from orchestrator.store_service.marker import OWN, SERVICE, UNKNOWN, Where
from orchestrator.utils import crash_report, framework_log
from orchestrator.utils.framework_log import FRAMEWORK_LOG
from tests.test_store_runs import Service


class Person:
    """A person's log folder, a service in this process and the marker of the move."""

    def __init__(self, root, monkeypatch):
        self.state, self.service, self.place, self.marked = root / "state", Service(root / "data"), OWN, None
        self.folder = self.state / "logs"
        self.config = SimpleNamespace(user_state_dir=self.state, get=lambda key, default=None: default)
        monkeypatch.setattr("orchestrator.store_service.client.call", self.service)
        monkeypatch.setattr(log_switch, "records_where", lambda: Where(self.place, "for the test"))
        monkeypatch.setattr(log_switch, "CHECK_SECONDS", 0.0)

    def move(self):
        self.place, self.marked = SERVICE, time.time()

    def own(self):
        return [e["message"] for e in framework_log.read_entries(self.folder)]

    def there(self):
        return [e["message"] for e in ServiceLog(self.state, call=self.service).entries()]


@pytest.fixture
def person(tmp_path, monkeypatch):
    return Person(tmp_path, monkeypatch)


@pytest.fixture
def program(person):
    """A process that logs: its logger; every handler is closed at the end."""
    made = []

    def make():
        handler = crash_report.framework_log_file(person.folder) if person.place == OWN else None
        following = log_switch.FollowingLogHandler(
            handler, lambda: ServiceLogHandler(person.state, call=person.service, sender=False),
            log_switch.PersonLog(person.folder, person.state), marker=lambda: person.marked)
        from orchestrator.utils.logging import LogFormat, StructuredFormatter
        following.setFormatter(StructuredFormatter(LogFormat.JSON))
        logger = logging.Logger(f"Part{len(made)}", logging.DEBUG)
        logger.addHandler(following)
        made.append(following)
        return logger, following
    yield make
    for handler in made:
        handler.close()


def test_a_running_process_follows_the_move(person, program):
    logger, handler = program()
    logger.info("before")
    person.move()
    logger.info("after")
    handler.service.send()
    assert person.own() == ["before"] and person.there() == ["after"]


def test_what_was_written_between_the_marker_and_the_next_look_goes_to_the_service(person, program, monkeypatch):
    logger, handler = program()
    logger.info("before")
    monkeypatch.setattr(log_switch, "CHECK_SECONDS", 3600.0)
    logger.info("known as own")   # the last look before the marker
    time.sleep(0.02)
    person.move()
    time.sleep(0.02)
    logger.info("into the old file")
    handler._due = 0.0
    logger.info("after")
    handler.service.send()
    assert person.there() == ["into the old file", "after"]


def test_a_process_that_starts_after_the_move_never_touches_the_old_folder(person, program):
    person.move()
    logger, handler = program()
    logger.error("no room")
    handler.service.send()
    assert person.there() == ["no room"] and not person.folder.exists()


def test_the_framework_starts_its_log_where_the_records_are(person, tmp_path):
    root, before = logging.getLogger(), logging.getLogger().handlers[:]
    old = crash_report.framework_log_handler()
    if old is not None:
        root.removeHandler(old)
    try:
        for place in (OWN, SERVICE, UNKNOWN):
            person.place = place
            handler = log_switch.add_framework_log(person.config)
            assert isinstance(handler, log_switch.FollowingLogHandler)
            assert log_switch.add_framework_log(person.config) is handler, "once per process"
            assert (handler._own is not None) == (place == OWN)
            root.removeHandler(handler)
            handler.close()
        blocked = tmp_path / "blocked"
        blocked.write_text("a file")
        person.place, person.config.user_state_dir = OWN, blocked
        assert log_switch.add_framework_log(person.config) is None
    finally:
        root.handlers[:] = before


def test_a_reader_finds_the_log_where_it_is_and_what_waits_when_the_service_is_away(person, program):
    log = log_switch.person_log(person.config)
    assert log.place == str(person.folder / FRAMEWORK_LOG)
    logger, _handler = program()
    logger.info("own")
    assert [e["message"] for e in log.read().entries] == ["own"]
    person.move()
    logger, handler = program()
    logger.warning("there")
    handler.service.send()
    assert log.place == "llmcf-store" and [e["message"] for e in log.read(level="warning").entries] == ["there"]
    person.service.down = True
    logger.error("the disk is full")
    found = log.read(level="error")
    assert [e["message"] for e in found.entries] == ["the disk is full"] and "could not be reached" in found.problem
    assert handler.read_entries()[-1]["message"] == "the disk is full"


def test_mojo_and_the_command_line_say_when_the_log_cannot_be_read(person, monkeypatch):
    from click.testing import CliRunner

    from orchestrator import cli
    from orchestrator.Core.mojo.checks import check_logs
    framework = SimpleNamespace(config=person.config)
    person.move()
    assert [f.code for f in check_logs(framework)] == ["logs.errors"]
    person.service.down = True
    (found,) = check_logs(framework)
    assert found.code == "logs.unread" and "could not be reached" in found.message and found.fix_hint
    monkeypatch.setattr(cli, "_settings", lambda ctx: (person.config, None))
    shown = CliRunner().invoke(cli.logs_show, ["--json"], obj=SimpleNamespace())
    assert shown.exit_code == 0 and json.loads(shown.stdout) == [] and "still waits on this computer" in shown.stderr


def test_the_window_says_when_the_log_cannot_be_read(person, qapp):
    from orchestrator.gui.log_window import FrameworkLogWindow
    person.move()
    person.service.down = True
    window = FrameworkLogWindow(log_switch.person_log(person.config), lang="en")
    try:
        deadline = datetime.now().timestamp() + 20
        while window.reading and datetime.now().timestamp() < deadline:
            qapp.processEvents()
        assert "Only what still waits on this computer" in window.lbl_log_status.text()
    finally:
        window.close()
