"""Deep Ingest through the store service llmcf-store, part (2b) of step 2 of the account llmcf (docs/DESIGN.md, Secrets,
sign-in and accounts): the crawler runs in a child process of the person's GUI or CLI and hands each page to the
service; the one Deep Ingest (Core/rag_manager.deep_ingest) serves RAGManager and the service's client alike; the
snapshot before it is the service's; a stop ends it after the current page; a crash of the crawler is a failure and
the pages stored stay."""

import io
import json
import subprocess
import sys
import textwrap
import threading
from types import SimpleNamespace

import pytest

from orchestrator.Core import rag_manager as rm
from orchestrator.store_service import client, crawl_child, knowledge_client, protocol
from orchestrator.store_service.channel import Caller
from orchestrator.store_service.knowledge import AUDIT_FILE, KnowledgeHost
from orchestrator.store_service.knowledge_client import ServiceKnowledge, ServiceSnapshotNoRoom

ALICE = Caller("alice", "1000", "uid")
ROOT = "https://docs.example.com/"
TEXT = {"https://docs.example.com/": "Start page of the guide about the NPU.",
        "https://docs.example.com/a": "Page a: install the runtime on the board.",
        "https://docs.example.com/b": "Page b: quantize the model before converting it."}


class SiteCrawler:
    """Serves SiteCrawler.pages in order; a set stop ends the crawl after the current page, as the real crawler."""
    pages = list(TEXT)
    complete = True

    def __init__(self, framework, options=None, **kwargs):
        self.framework, self.options, self.kwargs = framework, options, kwargs
        self.skipped, self.failed, self.stopped, self.visited = [], [], False, set()

    def iter_crawl(self, url, stop=None, progress=None):
        pages = type(self).pages
        for n, source in enumerate(pages, 1):
            if stop is not None and stop.is_set():
                self.stopped = True
                return
            self.visited.add(source)
            if progress is not None:
                progress(n, len(pages), source)
            yield SimpleNamespace(page_content=TEXT[source], metadata={"source": source, "title": source},
                                  hidden_removed=None)
        self.complete = type(self).complete and not self.stopped


@pytest.fixture
def site(monkeypatch):
    monkeypatch.setattr(rm, "CrawlerManager", SiteCrawler, raising=False)
    monkeypatch.setattr(SiteCrawler, "pages", list(TEXT))
    monkeypatch.setattr(SiteCrawler, "complete", True)
    return SiteCrawler


@pytest.fixture
def service(tmp_path, monkeypatch):
    """A knowledge host over a real RAGManager (the test embedders) and a client that reaches it in this process,
    the way client.call does through the channel."""
    from orchestrator.Core.rag_manager import RAGManager
    from tests.test_rag import FakeEmbedder, FakeSparse
    monkeypatch.setenv("LLM_FRAMEWORK_HOME", str(tmp_path / "nobody"))

    def factory(framework):
        rag = RAGManager(framework, embedder=FakeEmbedder(), sparse_embedder=FakeSparse())
        rag.idle_close_seconds = 0
        return rag
    host = KnowledgeHost(tmp_path / "data", factory=factory, installation=tmp_path / "install")
    folder = tmp_path / "data" / "alice"
    folder.mkdir(parents=True)

    def call(op, *, address=None, timeout=None, on_progress=None, **fields):
        reply = host.handle(ALICE, folder, protocol.request(op, **fields),
                            lambda **f: (on_progress or (lambda _f: None))(f) or True)
        if not reply.get("ok"):
            raise client.StoreRefused(str(reply.get("error")), str(reply.get("message")))
        return reply
    yield SimpleNamespace(host=host, folder=folder, call=call,
                          kb=lambda config=None: ServiceKnowledge(SimpleNamespace(config=config or {}), call=call))
    host.close()


def records(service):
    from orchestrator.tools.audit import AuditLog
    return [(e["tool"], e["outcome"]) for e in reversed(AuditLog(service.folder / AUDIT_FILE).entries(limit=1000))]


# --- the one Deep Ingest, through the service's client ----------------------------------------------------------------

def test_deep_ingest_stores_each_page_through_the_service_with_its_snapshot_first(service, site):
    kb = service.kb()
    seen = []
    result = rm.deep_ingest(kb, SimpleNamespace(config={}), ROOT, {}, None, lambda *a: seen.append(a), actor="gui")
    assert result["outcome"] == "success" and result["documents"] == 3 and result["snapshot"] is None   # was empty
    assert [step[2] for step in seen] == list(TEXT)
    assert {s["source"] for s in kb.list_sources()} == set(TEXT)
    # Again: now there is something to back up first, and a page that is gone is let go of.
    site.pages = list(TEXT)[:2]
    result = rm.deep_ingest(kb, SimpleNamespace(config={}), ROOT, {}, actor="gui")
    assert result["snapshot"].startswith("pre_ingest_") and result["removed"] == ["https://docs.example.com/b"]
    assert result["snapshot"] in kb.list_snapshots()
    tools = [tool for tool, _ in records(service)]
    assert tools.count("knowledge.snapshot_create") == 2 and tools.count("knowledge.ingest_page") == 5
    assert tools[-1] == "knowledge.release"


def test_a_snapshot_that_does_not_fit_stops_the_crawl_before_it_starts(service, site, monkeypatch):
    from orchestrator.Core.knowledge_snapshots import SnapshotNoRoom, SnapshotRoom
    kb = service.kb()
    rm.deep_ingest(kb, SimpleNamespace(config={}), ROOT)
    manager = service.host.manager(ALICE, service.folder, {})

    def no_room(name, before="the change"):
        raise SnapshotNoRoom(SnapshotRoom(estimate=10 ** 12, folder_bytes=0, check=None), before)
    monkeypatch.setattr(manager, "create_snapshot", no_room)
    with pytest.raises(ServiceSnapshotNoRoom) as refused:
        kb.create_snapshot("pre_ingest_1", "a Deep Ingest")
    assert isinstance(refused.value, SnapshotNoRoom) and refused.value.blocker == "snapshot_no_room"
    result = rm.deep_ingest(kb, SimpleNamespace(config={}), ROOT)
    assert result["outcome"] == "failure" and result["blocker"] == "snapshot_no_room"
    assert "Not enough disk space" in result["message"]
    assert records(service)[-1] == ("knowledge.snapshot_create", "error")


def test_a_snapshot_request_names_and_reasons_are_checked(service):
    for fields in ({"before": "x"}, {"name": "n" * 101, "before": "x"}, {"name": "n"}):
        reply = service.host.handle(ALICE, service.folder, protocol.request("knowledge.snapshot_create", **fields),
                                    lambda **f: True)
        assert reply["error"] == protocol.E_PROTOCOL
    kb = service.kb()
    assert kb.create_snapshot("empty", "the change") is None and kb.last_error == ""


def test_a_knowledge_base_the_service_cannot_open_ends_deep_ingest_at_once(site):
    def refuse(op, **fields):
        raise client.StoreUnavailable("llmcf-store does not run")
    result = rm.deep_ingest(ServiceKnowledge(None, call=refuse), SimpleNamespace(config={}), ROOT)
    assert result["outcome"] == "failure" and "llmcf-store does not run" in result["message"]


# --- the child process ------------------------------------------------------------------------------------------------

def child_run(service, monkeypatch, lines, stdin=None):
    monkeypatch.setattr(knowledge_client, "ServiceKnowledge",
                        lambda framework, address=None: ServiceKnowledge(framework, call=service.call))
    out = io.StringIO()
    code = crawl_child.run(stdin or io.StringIO("".join(lines)), out)
    return code, [json.loads(line) for line in out.getvalue().splitlines()]


def test_the_child_crawls_its_job_and_writes_progress_and_its_result_only(service, site, monkeypatch):
    job = {"url": ROOT, "options": {"max_depth": 1}, "actor": "cli", "topic": "npu-guide", "address": None,
           "config": {"values": {"crawler_max_pages": 5}}}
    code, out = child_run(service, monkeypatch, [json.dumps(job) + "\n"])
    assert code == 0
    assert [m["progress"] for m in out[:-1]] == [[n, 3, url] for n, url in enumerate(TEXT, 1)]
    result = out[-1]["result"]
    assert result["outcome"] == "success" and result["documents"] == 3
    assert {s["topic"] for s in service.kb().list_sources()} == {"npu-guide"}


def test_a_stop_line_ends_the_childs_crawl_after_the_current_page(service, site, monkeypatch):
    import os
    job = {"url": ROOT, "config": {}}
    started = threading.Event()
    original = SiteCrawler.iter_crawl

    def slow(self, url, stop=None, progress=None):
        for doc in original(self, url, stop, progress):
            started.set()
            assert stop is not None and stop.wait(5)   # the stop line arrives while the first page is read
            yield doc
    monkeypatch.setattr(SiteCrawler, "iter_crawl", slow)
    read, write = os.pipe()
    stdin, feed = os.fdopen(read, "r"), os.fdopen(write, "w")

    def parent():
        feed.write(json.dumps(job) + "\n")
        feed.flush()
        started.wait(5)
        feed.write("stop\n")
        feed.close()
    threading.Thread(target=parent, daemon=True).start()
    code, out = child_run(service, monkeypatch, [], stdin=stdin)
    stdin.close()
    result = out[-1]["result"]
    assert code == 0 and result["stopped"] is True and result["outcome"] == "partial" and result["documents"] == 1


@pytest.mark.parametrize("line", ["not json\n", "[]\n", json.dumps({"url": ""}) + "\n",
                                  json.dumps({"url": ROOT, "options": []}) + "\n"])
def test_the_child_refuses_a_job_that_is_none(service, monkeypatch, line):
    code, out = child_run(service, monkeypatch, [line])
    assert code == 2 and out[-1]["result"]["outcome"] == "failure" and "no job" in out[-1]["result"]["message"]


def test_the_child_module_runs_as_its_own_process():
    root = knowledge_client.Path(knowledge_client.__file__).resolve().parents[2]   # where the parent starts it
    found = subprocess.run([sys.executable, "-m", "orchestrator.store_service.crawl_child"], input="{}\n",
                           capture_output=True, text=True, timeout=120, cwd=str(root))
    assert found.returncode == 2
    assert json.loads(found.stdout.strip().splitlines()[-1])["result"]["outcome"] == "failure"


def test_the_childs_settings_are_the_persons_folder_or_values(tmp_path):
    from orchestrator.Core.config_manager import ConfigManager
    config = ConfigManager(tmp_path / "configs")
    assert knowledge_client._config_of(config) == {"folder": str(config.config_dir)}
    assert knowledge_client._config_of({"a": 1}) == {"values": {"a": 1}}
    assert knowledge_client._config_of(None) == {}
    assert isinstance(crawl_child._config({"folder": str(config.config_dir)}), ConfigManager)
    assert crawl_child._config({"values": {"a": 1}}) == {"a": 1} and crawl_child._config(None) == {}


# --- the parent: a real child process ---------------------------------------------------------------------------------

class Scripted(ServiceKnowledge):
    """A client whose child is a small script (the parent's handling of a real process: its lines, a stop, a crash)."""

    def __init__(self, script):
        super().__init__(None, call=lambda *a, **k: protocol.answer())
        self.script = textwrap.dedent(script)

    def child_command(self):
        return [sys.executable, "-c", self.script]


def test_the_parent_passes_progress_on_and_returns_the_childs_result():
    kb = Scripted("""
        import json, sys
        job = json.loads(sys.stdin.readline())
        print("a line of the log that is no protocol", flush=True)
        print(json.dumps({"progress": [1, 2, job["url"]]}), flush=True)
        print(json.dumps({"result": {"outcome": "success", "documents": 1, "url": job["url"],
                                     "topic": job["topic"], "actor": job["actor"]}}), flush=True)
    """)
    seen = []
    result = kb.ingest_url(ROOT, {"max_pages": 2}, progress=lambda *a: seen.append(a), actor="gui", topic="t")
    assert seen == [(1, 2, ROOT)]
    assert result == {"outcome": "success", "documents": 1, "url": ROOT, "topic": "t", "actor": "gui"}


def test_the_parent_asks_its_child_to_stop():
    kb = Scripted("""
        import json, sys
        sys.stdin.readline()
        print(json.dumps({"progress": [1, 9, "u"]}), flush=True)
        line = sys.stdin.readline()
        print(json.dumps({"result": {"outcome": "partial", "stopped": line.strip() == "stop"}}), flush=True)
    """)
    stop = threading.Event()
    result = kb.ingest_url(ROOT, stop=stop, progress=lambda *a: stop.set())
    assert result == {"outcome": "partial", "stopped": True}


def test_a_child_that_crashes_is_a_failure_that_names_why_without_a_secret():
    token = "ghp_" + "a" * 36
    kb = Scripted(f"""
        import sys
        sys.stdin.readline()
        sys.stderr.write("Traceback: the crawler broke with {token}\\n")
        sys.exit(3)
    """)
    result = kb.ingest_url(ROOT)
    assert result["outcome"] == "failure" and result["success"] is False
    assert "exit code 3" in result["message"] and "the crawler broke" in result["message"]
    assert token not in result["message"] and "stay" in result["message"]


def test_a_child_that_cannot_start_is_a_failure(monkeypatch):
    kb = Scripted("")
    monkeypatch.setattr(kb, "child_command", lambda: [str(knowledge_client.Path("/nonexistent/python"))])
    result = kb.ingest_url(ROOT)
    assert result["outcome"] == "failure" and "could not start" in result["message"]
