"""Every run cleans up after itself (DESIGN round 144): what a run leaves that nothing uses again, needs any more or
that would block the next run goes; what can be used again stays."""

import os
import time

import pytest

from orchestrator.Core import job_service
from orchestrator.Core.job_service import HOLD_SECONDS, OUTCOMES, JobError, JobService


class Clock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now


def service(tmp_path=None, keep=200):
    jobs = JobService(tmp_path, keep=keep)
    jobs._clock = clock = Clock()
    return jobs, clock


def answer(job):
    """What get_job_status answers from (framework_tools._job_out reads these)."""
    return (job.job_id, job.kind, job.owner, job.state, job.done, job.total, job.message, job.result, job.error,
            job.note, job.end_reason, job.finished)


# --- (2) finished jobs in memory: only the memory goes, never the data ---------------------------------------------

class TestFinishedJobsInMemory:

    def test_a_job_let_go_from_memory_answers_exactly_as_before(self, tmp_path):
        jobs, clock = service(tmp_path)
        job = jobs.create("crawl", "mcp#s1")
        jobs.update(job.job_id, progress=(3, 4, "pages"))
        jobs.update(job.job_id, state="done", result={"pages": ["a"] * 1000, "external_text": ["board said x"]})
        before = answer(jobs.get(job.job_id))
        assert (tmp_path / OUTCOMES / f"{job.job_id}.json").is_file(), "written when it ended, before any let-go"
        clock.now += HOLD_SECONDS
        jobs.create("crawl", "mcp#s1")
        assert job.job_id not in jobs._jobs, "the memory is let go"
        assert answer(jobs.get(job.job_id)) == before, "the same answer, read back from disk"
        assert jobs.owner_of(job.job_id) == "mcp#s1", "the owner check still knows its own caller"

    def test_the_record_is_private(self, tmp_path):
        if os.name == "nt":
            pytest.skip("POSIX file modes")
        jobs, _clock = service(tmp_path)
        job = jobs.create("crawl", "mcp#s1")
        jobs.update(job.job_id, state="failed", error={"code": "failed", "message": "no"})
        assert (tmp_path / OUTCOMES / f"{job.job_id}.json").stat().st_mode & 0o777 == 0o600
        assert (tmp_path / OUTCOMES).stat().st_mode & 0o777 == 0o700

    def test_without_a_folder_nothing_is_let_go(self):
        jobs, clock = service(None, keep=1)
        ids = []
        for _ in range(3):
            job = jobs.create("crawl", "mcp#s1")
            jobs.update(job.job_id, state="done", result={"n": 1})
            ids.append(job.job_id)
        clock.now += 10 * HOLD_SECONDS
        jobs.create("crawl", "mcp#s1")
        assert all(jobs.get(i).result == {"n": 1} for i in ids), "the data would be lost: the memory keeps it"

    def test_a_result_that_cannot_be_written_stays_in_memory(self, tmp_path):
        jobs, clock = service(tmp_path)
        job = jobs.create("crawl", "mcp#s1")
        jobs.update(job.job_id, state="done", result={"not json": object()})
        clock.now += HOLD_SECONDS
        jobs.create("crawl", "mcp#s1")
        assert job.job_id in jobs._jobs

    def test_a_late_result_or_a_cancel_of_a_job_let_go_changes_nothing(self, tmp_path):
        jobs, clock = service(tmp_path)
        job = jobs.create("crawl", "mcp#s1")
        jobs.cancel(job.job_id)
        clock.now += HOLD_SECONDS
        jobs.create("crawl", "mcp#s1")
        late = jobs.update(job.job_id, state="done", result={"late": True})
        assert late.state == "cancelled" and late.result is None and late.cancel_event.is_set()
        assert jobs.cancel(job.job_id).state == "cancelled"
        assert jobs.get(job.job_id).result is None

    def test_a_running_job_is_never_let_go(self, tmp_path):
        jobs, clock = service(tmp_path)
        job = jobs.create("crawl", "mcp#s1", state="running")
        clock.now += 10 * HOLD_SECONDS
        jobs.create("crawl", "mcp#s1")
        assert job.job_id in jobs._jobs and jobs.get(job.job_id).state == "running"

    def test_beyond_keep_the_oldest_finished_leave_memory_at_once_and_still_answer(self, tmp_path):
        jobs, clock = service(tmp_path, keep=3)
        ids = []
        for _ in range(6):
            job = jobs.create("crawl", "mcp#s1")
            jobs.update(job.job_id, state="done", result={"i": len(ids)})
            ids.append(job.job_id)
            clock.now += 1
        assert [i for i in ids if i in jobs._jobs] == ids[-3:]
        assert jobs.get(ids[3]).result == {"i": 3}

    def test_a_record_goes_only_together_with_its_kept_summary(self, tmp_path):
        jobs, _clock = service(tmp_path, keep=2)
        ids = []
        for _ in range(3):
            job = jobs.create("crawl", "mcp#s1")
            jobs.update(job.job_id, state="done")
            ids.append(job.job_id)
            time.sleep(0.02)   # distinct file times
        kept = {s["job_id"] for s in jobs.summaries()}
        for job_id in ids:
            assert (tmp_path / OUTCOMES / f"{job_id}.json").exists() == (job_id in kept)

    def test_an_id_with_no_record_is_unknown(self, tmp_path):
        jobs, _clock = service(tmp_path)
        with pytest.raises(JobError) as unknown:
            jobs.get("job_0123456789abcdef")
        assert unknown.value.code == "unknown_id"


# --- (3) temporary files of the job summaries ------------------------------------------------------------------------

class TestJobTemporaryFiles:

    def test_a_temporary_file_a_dead_process_left_is_removed_and_a_fresh_one_stays(self, tmp_path):
        tmp_path.mkdir(exist_ok=True)
        old = tmp_path / ".job_0123456789abcdef.x1.tmp"
        fresh = tmp_path / ".job_0123456789abcdef.x2.tmp"
        other = tmp_path / "notes.tmp"
        for path in (old, fresh, other):
            path.write_text("{}", encoding="utf-8")
        stale = time.time() - job_service.TMP_STALE_SECONDS - 60
        os.utime(old, (stale, stale))
        os.utime(other, (stale, stale))
        jobs, _clock = service(tmp_path)
        jobs.create("crawl", "mcp#s1")                     # writing a summary prunes
        assert not old.exists(), "a half-written summary of a process that died"
        assert fresh.exists(), "possibly being written by another process right now"
        assert other.exists(), "never a file that is not a summary's"


# --- the one answer to "is this still the same process?" (utils/process_identity) ----------------------------------

def _ended_pid():
    import subprocess
    import sys
    proc = subprocess.Popen([sys.executable, "-c", "pass"])
    proc.wait()
    return proc.pid


class TestProcessIdentity:

    def test_this_process_runs_and_a_finished_one_or_another_start_does_not(self):
        from orchestrator.utils.process_identity import STARTED_TOLERANCE, is_running, this_process
        pid, started = this_process()
        assert started is not None and is_running(pid, started) and is_running(pid)
        assert not is_running(pid, started - 10 * STARTED_TOLERANCE), "a reused pid: another start time"
        assert not is_running(_ended_pid(), started)
        assert not is_running(0) and not is_running("x")

    def test_a_process_that_cannot_be_inspected_counts_as_running(self, monkeypatch):
        import psutil
        from orchestrator.utils import process_identity

        def refused(_pid):
            raise psutil.AccessDenied(_pid)
        monkeypatch.setattr(psutil, "Process", refused)
        assert process_identity.is_running(12345, 1.0), "never removed, taken over or marked ended on a guess"

    def test_a_build_whose_process_cannot_be_inspected_is_not_offered_as_interrupted(self, monkeypatch):
        import psutil
        from orchestrator.Core import build_records

        def refused(_pid):
            raise psutil.AccessDenied(_pid)
        monkeypatch.setattr(psutil, "Process", refused)
        assert build_records.is_alive({"pid": 12345, "process_started": 1.0})

    def test_every_place_asks_the_one_module(self):
        """build records, disk reservations, the download lock, container labels and Ditto's server compare start
        times only through utils/process_identity (no copy of its own)."""
        import inspect

        from orchestrator.Core import build_records, disk_plan
        from orchestrator.runtime import llama_server
        from orchestrator.utils import docker_engine, download
        for module in (build_records, disk_plan, download, docker_engine, llama_server):
            text = inspect.getsource(module)
            assert "create_time() -" not in text and "- created)" not in text, module.__name__
            assert "process_identity" in text, module.__name__


# --- (1) containers of a dead process --------------------------------------------------------------------------------

class FakeContainer:
    def __init__(self, cid, labels):
        self.id, self.short_id, self.labels, self.removed = cid, cid[:12], labels, False

    def remove(self, force=False):
        assert force
        self.removed = True


class FakeClient:
    def __init__(self, containers):
        self.found = containers
        self.created = []
        self.containers = self

    def list(self, all=False, filters=None):
        from orchestrator.utils.docker_engine import PROCESS_LABEL
        assert all and filters == {"label": PROCESS_LABEL}, "only the framework's own process label is looked at"
        return list(self.found)

    def create(self, **kwargs):
        self.created.append(kwargs)
        return FakeContainer("new000000000", kwargs.get("labels") or {})

    def version(self):
        return {"Components": [{"Name": "Engine"}]}

    def info(self):
        return {"SecurityOptions": []}


class TestContainersOfADeadProcess:

    def test_a_container_that_ends_with_its_process_names_it_and_a_service_does_not(self, monkeypatch):
        from orchestrator.utils import docker_engine
        monkeypatch.setattr(docker_engine, "rootless_podman", lambda _c: False)
        monkeypatch.setattr(docker_engine, "rootless_docker", lambda _c: False)
        client = FakeClient([])
        docker_engine.create_container(client, image="x", labels={"org.llm-framework.target": "rk3566"})
        docker_engine.create_container(client, image="x", ends_with_process=False)
        first, service = client.created
        assert first["labels"] == {"org.llm-framework.target": "rk3566",
                                   docker_engine.PROCESS_LABEL: docker_engine.process_label()}
        assert "labels" not in service and "ends_with_process" not in service

    def test_only_containers_of_a_provably_gone_process_of_this_host_are_removed(self):
        import socket

        from orchestrator.utils import docker_engine
        from orchestrator.utils.process_identity import this_process
        host = socket.gethostname()
        pid, started = this_process()
        label = docker_engine.PROCESS_LABEL
        dead = FakeContainer("dead00000000a", {label: f"{host}|{_ended_pid()}|{started}"})
        mine = FakeContainer("mine00000000b", {label: f"{host}|{pid}|{started}"})
        other_host = FakeContainer("othr00000000c", {label: f"not-{host}|{_ended_pid()}|1.0"})
        garbage = FakeContainer("junk00000000d", {label: "rm -rf /"})
        logged = []
        removed = docker_engine.sweep_dead_containers(FakeClient([dead, mine, other_host, garbage]), log=logged.append)
        assert removed == ["dead00000000"] and dead.removed
        assert not (mine.removed or other_host.removed or garbage.removed)
        assert len(logged) == 1 and "dead00000000" in logged[0]

    def test_no_engine_sweeps_nothing_and_never_fails(self):
        from orchestrator.utils import docker_engine

        class Down:
            class containers:
                @staticmethod
                def list(**_kw):
                    raise ConnectionError("no daemon")
        assert docker_engine.sweep_dead_containers(Down()) == []

    def test_dittos_server_and_the_search_engine_outlive_their_process(self):
        """Ditto accompanies every step, before and after a job: its server (and the search engine) carry no
        process label, so no sweep ever removes them."""
        import inspect

        from orchestrator.Core import searxng_setup
        from orchestrator.runtime import container_server
        assert inspect.getsource(container_server).count("ends_with_process=False") == 1   # start_container
        assert "ends_with_process=False" in inspect.getsource(searxng_setup)

    def test_a_build_sweeps_before_its_first_container(self, monkeypatch):
        from orchestrator.runtime.build import executor
        from orchestrator.utils import docker_engine
        calls = []
        monkeypatch.setattr(docker_engine, "sweep_dead_containers", lambda client, log=None: calls.append(client))
        engine = executor.DockerEngine(client="the-client")
        engine.sweep_once()
        engine.sweep_once()
        assert calls == ["the-client"], "once per engine, before its first container"
