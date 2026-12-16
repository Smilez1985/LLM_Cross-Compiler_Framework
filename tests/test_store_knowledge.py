"""The knowledge base inside the store service llmcf-store, step 2a of the account llmcf (docs/DESIGN.md, Secrets,
sign-in and accounts, step (2)): protocol 2 (long messages as parts, progress frames and the heartbeat), the knowledge
requests the service serves for each person (one RAGManager each, in that person's folder, the service's own models
folder, every setting checked), and the person's client with RAGManager's methods."""

import json
import os
import stat
import sys
import tempfile
import threading
import time
from pathlib import Path

import pytest

from orchestrator.rag.errors import EmbeddingModelNotCached, KnowledgeBaseError
from orchestrator.store_service import channel, client, knowledge, protocol
from orchestrator.store_service.channel import Caller, ChannelServer
from orchestrator.store_service.folders import FolderState
from orchestrator.store_service.knowledge import (BadRequest, KnowledgeHost, PersonConfig, check_settings, plain,
                                                  prepare_models_folder)
from orchestrator.store_service.knowledge_client import MODELS_SECONDS, ServiceKnowledge, settings_of
from orchestrator.store_service.service import StoreService

linux_only = pytest.mark.skipif(not sys.platform.startswith("linux"), reason="SO_PEERCRED: Linux")
ALICE = Caller("alice", "1000", "uid")
BOB = Caller("bob", "1001", "uid")


def reader(data: bytes):
    view = {"at": 0}

    def read_exact(n):
        chunk = data[view["at"]:view["at"] + n]
        if len(chunk) < n:
            raise EOFError
        view["at"] += n
        return chunk
    return read_exact


def frames_of(*messages) -> bytes:
    return b"".join(protocol.encode(m) for m in messages)


# --- protocol 2 -------------------------------------------------------------------------------------------------------

def test_a_short_message_is_one_frame_and_a_long_one_comes_as_parts_that_each_fit_a_frame():
    short = protocol.request("ping")
    assert protocol.encode_frames(short) == [protocol.encode(short)]
    # The worst case for a part: control characters (6 bytes each in JSON, one more for the escaped backslash in the
    # part's own JSON), quotes and characters of 4 bytes.
    text = ("\x01\"\\" * 200_000) + ("\U0001F600" * 300_000) + ("ä" * 500_000)
    message = protocol.answer(text=text)
    frames = protocol.encode_frames(message)
    assert len(frames) > 1
    assert all(len(frame) - 4 <= protocol.MAX_MESSAGE for frame in frames)
    first = protocol.read_message(reader(frames[0]))
    assert first["part"] == 1 and first["of"] == len(frames) and "ok" not in first
    assert protocol.read_long(reader(b"".join(frames))) == message


def test_a_long_message_is_read_only_whole_and_in_order():
    frames = protocol.encode_frames({"protocol": 2, "text": "x" * (protocol.MAX_MESSAGE + 10)})
    parts = [protocol.read_message(reader(f)) for f in frames]
    with pytest.raises(protocol.ProtocolError, match="not in order"):
        protocol.read_long(reader(frames_of(parts[0], parts[0])))
    with pytest.raises(protocol.ProtocolError, match="part 1"):
        protocol.read_long(reader(frames_of(*parts[1:])))
    with pytest.raises(protocol.ProtocolError, match="part 1"):
        protocol.read_long(reader(frames_of({"protocol": 2, "part": 1, "of": 10 ** 9, "text": ""})))
    with pytest.raises(EOFError):
        protocol.read_long(reader(b"".join(frames[:-1])))
    bad = dict(parts[1], text=7)
    with pytest.raises(protocol.ProtocolError, match="not in order"):
        protocol.read_long(reader(frames_of(parts[0], bad)))


def test_a_message_larger_than_the_long_limit_is_neither_sent_nor_read(monkeypatch):
    monkeypatch.setattr(protocol, "MAX_LONG", protocol.MAX_MESSAGE + 100)
    with pytest.raises(protocol.ProtocolError, match="larger"):
        protocol.encode_frames({"text": "x" * (protocol.MAX_MESSAGE + 200)})
    pieces = [{"protocol": 2, "part": n, "of": 9, "text": "y" * protocol.PART_CHARS} for n in range(1, 10)]
    with pytest.raises(protocol.ProtocolError, match="larger"):
        protocol.read_long(reader(frames_of(*pieces)))


def test_progress_comes_before_the_answer_to_a_caller_and_never_in_a_request():
    data = frames_of(protocol.progress(phase="models"), protocol.progress(alive=True), protocol.answer(ready=True))
    seen = []
    assert protocol.read_long(reader(data), seen.append) == protocol.answer(ready=True)
    assert seen == [{"phase": "models"}, {"alive": True}]
    with pytest.raises(protocol.ProtocolError, match="no progress"):
        protocol.read_long(reader(data))
    assert not protocol.is_progress(protocol.request("ping")) and not protocol.is_progress(protocol.answer())


# --- the channel with protocol 2 --------------------------------------------------------------------------------------

class Running:
    def __init__(self, handler):
        self.folder = Path(tempfile.mkdtemp(prefix="sk-"))
        self.address = str(self.folder / "s.sock")
        self.server = ChannelServer(self.address, handler)
        self.server.start()
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def close(self):
        self.server.stop()
        self.thread.join(timeout=5)
        import shutil
        shutil.rmtree(self.folder, ignore_errors=True)


@pytest.fixture
def running():
    started = []

    def start(handler):
        started.append(Running(handler))
        return started[-1]
    yield start
    for each in started:
        each.close()


@linux_only
def test_long_requests_and_long_answers_cross_the_channel_as_parts(running):
    def echo(caller, request, progress):
        return protocol.answer(size=len(request["text"]), text=request["text"][::-1])
    run = running(echo)
    text = "abcä" * (protocol.MAX_MESSAGE // 2)
    reply = client.call("echo", address=run.address, text=text)
    assert reply["size"] == len(text) and reply["text"] == text[::-1]


@linux_only
def test_progress_reaches_the_caller_and_the_heartbeat_keeps_a_long_call_alive(running, monkeypatch):
    monkeypatch.setattr(protocol, "HEARTBEAT_SECONDS", 0.05)

    def slow(caller, request, progress):
        progress(phase="models", done=1)
        time.sleep(0.6)
        return protocol.answer(ready=True)
    run = running(slow)
    seen = []
    reply = client.call("slow", address=run.address, timeout=0.3, on_progress=seen.append)
    assert reply["ready"] is True
    assert seen[0] == {"phase": "models", "done": 1} and {"alive": True} in seen
    # Without the heartbeat the same call runs out of time: the limit counts from the last frame.
    monkeypatch.setattr(protocol, "HEARTBEAT_SECONDS", 60.0)
    with pytest.raises(channel.ChannelError, match="in time"):
        client.call("slow", address=run.address, timeout=0.3)


@linux_only
def test_an_answer_larger_than_the_protocol_allows_is_a_failure_not_a_cut(running, monkeypatch):
    monkeypatch.setattr(protocol, "MAX_LONG", protocol.MAX_MESSAGE * 2)
    run = running(lambda caller, request, progress: protocol.answer(text="z" * (protocol.MAX_MESSAGE * 3)))
    with pytest.raises(client.StoreRefused, match="larger") as refused:
        client.call("big", address=run.address)
    assert refused.value.code == protocol.E_FAILED


@linux_only
def test_a_request_with_progress_is_refused(running):
    import socket
    run = running(lambda caller, request, progress: protocol.answer())
    conn = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    conn.settimeout(5)
    conn.connect(run.address)
    conn.sendall(protocol.encode(protocol.progress(alive=True)))
    reply = protocol.read_message(channel._socket_reader(conn))
    conn.close()
    assert reply["error"] == protocol.E_PROTOCOL and "no progress" in reply["message"]


def test_the_watchdog_counts_from_the_last_kick():
    fired = threading.Event()
    dog = channel._Watchdog(0.2, fired.set)
    for _ in range(4):
        dog.kick()
        time.sleep(0.1)
    assert not fired.is_set() and not dog.expired
    assert fired.wait(2) and dog.expired
    dog.stop()


# --- the settings a request carries ----------------------------------------------------------------------------------

def test_only_the_knowledge_bases_own_settings_with_their_types_and_values_are_taken():
    assert check_settings(None) == {}
    good = {"knowledge_store": "vault", "rag_embedding_model": "intfloat/multilingual-e5-small",
            "rag_reranker": "auto", "rag_rerank_default": True, "rag_rerank_min_score": 0, "rag_model_idle_minutes": 10,
            "offline_mode": False, "rag_rerank_min_score_unused": None}
    with pytest.raises(BadRequest, match="not one of the knowledge base"):
        check_settings(good)
    good.pop("rag_rerank_min_score_unused")
    assert check_settings(dict(good, rag_reranker=None)) == {k: v for k, v in good.items() if k != "rag_reranker"}
    for bad, words in (([], "object"), ({"qdrant_url": "http://x"}, "not one of"), ({"hf_token": "x"}, "not one of"),
                       ({"offline_mode": 1}, "wrong type"), ({"rag_model_idle_minutes": True}, "wrong type"),
                       ({"rag_model_idle_minutes": 5.0}, "wrong type"), ({"rag_rerank_min_score": float("nan")},
                                                                         "not a number"),
                       ({"knowledge_store": "server"}, "qdrant-edge or vault"),
                       ({"rag_model_idle_minutes": 2000}, "0 to 1440"), ({"rag_reranker": "a\nb"}, "takes"),
                       ({"rag_embedding_model": "m" * 201}, "takes")):
        with pytest.raises(BadRequest, match=words):
            check_settings(bad)


def test_a_persons_config_counts_each_change_of_a_setting(tmp_path):
    config = PersonConfig(tmp_path / "alice", tmp_path / ".models")
    assert config["models_dir"] == str(tmp_path / ".models") and config.user_state_dir == tmp_path / "alice"
    config.take({"rag_reranker": "auto"})
    config.take({"rag_reranker": "auto"})
    assert config.revision("rag_reranker") == 1 and config.get("rag_reranker") == "auto"
    config.take({})
    assert config.revision("rag_reranker") == 2 and "rag_reranker" not in config
    assert config["models_dir"] == str(tmp_path / ".models")   # never a person's to set


def test_plain_makes_every_answer_json():
    value = plain({"path": Path("/x"), "nan": float("nan"), "list": (1, 2)})
    assert value == {"path": str(Path("/x")), "nan": None, "list": [1, 2]}
    json.dumps(value, allow_nan=False)


def test_the_services_models_folder_is_its_own(tmp_path, monkeypatch):
    monkeypatch.delenv("HF_HOME", raising=False)
    monkeypatch.delenv("XDG_CACHE_HOME", raising=False)
    folder = prepare_models_folder(tmp_path)
    assert folder == tmp_path / knowledge.MODELS_FOLDER and folder.is_dir()
    if os.name != "nt":
        assert stat.S_IMODE(folder.stat().st_mode) == 0o700
    assert os.environ["HF_HOME"] == str(folder / "huggingface")
    assert os.environ["XDG_CACHE_HOME"] == str(folder / "cache")
    assert prepare_models_folder(tmp_path) == folder


# --- the requests, with a stand-in RAGManager -------------------------------------------------------------------------

class Hit:
    def __init__(self, score, content, source, metadata):
        self.score, self.content, self.source, self.metadata = score, content, source, metadata


class FakeManager:
    def __init__(self, framework):
        self.framework = framework
        self.calls = []
        self.closed = False
        self.fail = None

    def _note(self, name, *args, **kwargs):
        self.calls.append((name, args, kwargs))
        if self.fail is not None:
            raise self.fail

    def get_status(self):
        self._note("get_status")
        return {"storage": Path("/s"), "points": 3}

    def search(self, query, limit=3, score_threshold=None, strict=False, rerank=None):
        self._note("search", query, limit=limit, score_threshold=score_threshold, strict=strict, rerank=rerank)
        return [Hit(0.5, "text", "src", {"title": "T", "when": float("inf")})]

    def list_sources(self):
        self._note("list_sources")
        return [{"source": "src", "chunks": 2}]

    def read_source(self, source, start=0, count=5):
        self._note("read_source", source, start=start, count=count)
        return [{"chunk_index": start, "text": "a"}], 9

    def list_snapshots(self):
        self._note("list_snapshots")
        return ["one", "two"]

    def chunk_count(self):
        self._note("chunk_count")
        return 12

    def embedding_download(self):
        self._note("embedding_download")
        return True, 1.25

    def prepare_models(self):
        self._note("prepare_models")
        return True

    def close(self):
        self.closed = True
        raise RuntimeError("a storage that will not close does not stop the service")


class Host(KnowledgeHost):
    """A KnowledgeHost with stand-in managers; `made` holds them in the order they were made."""

    def __init__(self, data_root: Path):
        self.made: list = []
        super().__init__(data_root, factory=self._make, installation=data_root / "install")

    def _make(self, framework):
        self.made.append(FakeManager(framework))
        return self.made[-1]


@pytest.fixture
def host(tmp_path):
    return Host(tmp_path)


def ask(host, caller, folder, op, progress=None, **fields):
    return host.handle(caller, folder, protocol.request(op, **fields), progress or (lambda **_f: None))


def test_each_person_has_one_manager_in_that_persons_folder_with_the_services_models(host, tmp_path):
    alice, bob = tmp_path / "alice", tmp_path / "bob"
    assert ask(host, ALICE, alice, "knowledge.count", settings={"rag_reranker": "auto"}) == protocol.answer(count=12)
    assert ask(host, ALICE, alice, "knowledge.count")["count"] == 12
    assert ask(host, BOB, bob, "knowledge.count")["count"] == 12
    assert len(host.made) == 2
    framework = host.made[0].framework
    assert framework.config.user_state_dir == alice and framework.config["models_dir"] == str(host.models_dir)
    assert framework.info.installation_path == str(tmp_path / "install")
    assert framework.resolve_path(str(host.models_dir)) == host.models_dir
    assert framework.config.revision("rag_reranker") == 2   # set by the first request, unset by the second
    assert host.made[1].framework.config.user_state_dir == bob
    ask(host, ALICE, tmp_path / "alice2", "knowledge.count")
    assert len(host.made) == 3   # another folder for the same person: another manager
    host.close()
    assert all(m.closed for m in host.made[1:]) and host._managers == {}


def test_the_requests_answer_what_the_manager_answers_as_json(host, tmp_path):
    folder = tmp_path / "alice"
    status = ask(host, ALICE, folder, "knowledge.status")["status"]
    assert status == {"storage": str(Path("/s")), "points": 3}
    hits = ask(host, ALICE, folder, "knowledge.search", query="npu", limit=5, score_threshold=0.2, strict=True,
               rerank=None)["hits"]
    assert hits == [{"score": 0.5, "content": "text", "source": "src", "metadata": {"title": "T", "when": None}}]
    manager = host.made[0]
    assert manager.calls[-1] == ("search", ("npu",), {"limit": 5, "score_threshold": 0.2, "strict": True,
                                                       "rerank": None})
    assert ask(host, ALICE, folder, "knowledge.sources")["sources"] == [{"source": "src", "chunks": 2}]
    reply = ask(host, ALICE, folder, "knowledge.read_source", source="src", start=4, count=2)
    assert reply["chunks"] == [{"chunk_index": 4, "text": "a"}] and reply["total"] == 9
    assert ask(host, ALICE, folder, "knowledge.snapshots")["snapshots"] == ["one", "two"]
    assert ask(host, ALICE, folder, "knowledge.models") == protocol.answer(needed=True, gb=1.25)
    seen = []
    reply = ask(host, ALICE, folder, "knowledge.models", progress=lambda **f: seen.append(f), download=True)
    assert reply == protocol.answer(ready=True) and seen == [{"phase": "models"}]
    assert manager.calls[-1][0] == "prepare_models"


@pytest.mark.parametrize("fields, words", [
    ({"op": "knowledge.search"}, "query"),
    ({"op": "knowledge.search", "query": "   "}, "query"),
    ({"op": "knowledge.search", "query": "x" * 4001}, "query"),
    ({"op": "knowledge.search", "query": "x", "limit": 51}, "limit"),
    ({"op": "knowledge.search", "query": "x", "limit": True}, "limit"),
    ({"op": "knowledge.search", "query": "x", "score_threshold": "high"}, "score_threshold"),
    ({"op": "knowledge.search", "query": "x", "score_threshold": float("inf")}, "score_threshold"),
    ({"op": "knowledge.search", "query": "x", "strict": "yes"}, "strict"),
    ({"op": "knowledge.read_source", "source": "s", "count": 201}, "count"),
    ({"op": "knowledge.read_source", "source": "s", "start": -1}, "start"),
    ({"op": "knowledge.models", "download": "yes"}, "download"),
    ({"op": "knowledge.status", "settings": {"qdrant_url": "http://x"}}, "not one of"),
    ({"op": "knowledge.write"}, "knows no request"),
])
def test_a_field_the_service_does_not_take_is_refused_before_the_manager_sees_it(host, tmp_path, fields, words):
    reply = host.handle(ALICE, tmp_path / "alice", {"protocol": 2, **fields}, lambda **_f: None)
    assert reply["ok"] is False and reply["error"] == protocol.E_PROTOCOL and words in reply["message"]
    assert all(m.calls == [] for m in host.made)


def test_a_failure_of_the_knowledge_base_answers_its_own_code_and_names_no_secret(host, tmp_path):
    folder = tmp_path / "alice"
    ask(host, ALICE, folder, "knowledge.count")
    manager = host.made[0]
    manager.fail = EmbeddingModelNotCached("the model is not on this computer yet")
    reply = ask(host, ALICE, folder, "knowledge.count")
    assert reply["error"] == knowledge.E_MODEL_MISSING and "not on this computer" in reply["message"]
    token = "hf_" + "a" * 34
    manager.fail = KnowledgeBaseError(f"the storage broke with {token}")
    reply = ask(host, ALICE, folder, "knowledge.count")
    assert reply["error"] == knowledge.E_KNOWLEDGE and "storage broke" in reply["message"]
    assert token not in reply["message"]
    manager.fail = RuntimeError("unexpected")
    with pytest.raises(RuntimeError):   # the channel answers "failed" without its text (test_store_service)
        ask(host, ALICE, folder, "knowledge.count")


def test_the_service_serves_knowledge_in_the_callers_folder_only(host, tmp_path, monkeypatch):
    service = StoreService(tmp_path, knowledge=host)
    monkeypatch.setattr(service, "_folder", lambda caller: FolderState(tmp_path / caller.name))
    assert service.handle(ALICE, protocol.request("knowledge.count"))["count"] == 12
    assert host.made[0].framework.config.user_state_dir == tmp_path / "alice"
    refusal = protocol.failure(protocol.E_REFUSED, "not for you")
    monkeypatch.setattr(service, "_folder", lambda caller: refusal)
    assert service.handle(BOB, protocol.request("knowledge.count")) == refusal
    assert len(host.made) == 1


def test_the_service_makes_its_own_knowledge_host_for_its_data_root(tmp_path):
    service = StoreService(tmp_path)
    assert service.knowledge.data_root == tmp_path
    assert service.knowledge.models_dir == tmp_path / knowledge.MODELS_FOLDER
    assert service.knowledge.installation == Path(knowledge.__file__).resolve().parents[2]


# --- a real RAGManager inside the service -----------------------------------------------------------------------------

def test_a_real_knowledge_base_lives_in_the_persons_folder_and_its_models_in_the_services(tmp_path, monkeypatch):
    from orchestrator.Core.rag_manager import RAGManager
    from tests.test_rag import FakeEmbedder, FakeSparse
    monkeypatch.setenv("LLM_FRAMEWORK_HOME", str(tmp_path / "nobody"))   # never used: the person's folder is

    def factory(framework):
        rag = RAGManager(framework, embedder=FakeEmbedder(), sparse_embedder=FakeSparse())
        rag.idle_close_seconds = 0
        return rag
    host = KnowledgeHost(tmp_path / "data", factory=factory)
    folder = tmp_path / "data" / "alice"
    folder.mkdir(parents=True)
    rag = host.manager(ALICE, folder, {})
    assert rag.storage_dir.parent == folder and rag.vault_dir.parent == folder
    assert rag.models_cache_dir == tmp_path / "data" / knowledge.MODELS_FOLDER / "embeddings"
    assert rag.ingest_document("https://docs.example/npu", "# NPU usage\n\nAccelerate model execution with the NPU.")
    try:
        reply = ask(host, ALICE, folder, "knowledge.search", query="npu accelerator")
        assert reply["ok"] and reply["hits"][0]["source"] == "https://docs.example/npu"
        assert ask(host, ALICE, folder, "knowledge.count")["count"] >= 1
        assert ask(host, ALICE, folder, "knowledge.status")["ok"]
        sources = ask(host, ALICE, folder, "knowledge.sources")["sources"]
        assert [s["source"] for s in sources] == ["https://docs.example/npu"]
        json.dumps(sources, allow_nan=False)
        assert not (tmp_path / "nobody").exists() or not any((tmp_path / "nobody").iterdir())
    finally:
        host.close()


# --- the person's client ----------------------------------------------------------------------------------------------

class FakeCall:
    def __init__(self, replies=None, refuse=None):
        self.replies = replies or {}
        self.refuse = refuse
        self.calls = []

    def __call__(self, op, **fields):
        self.calls.append((op, fields))
        if self.refuse is not None:
            raise self.refuse
        return protocol.answer(**self.replies.get(op, {}))


def test_the_client_offers_ragmanagers_methods_and_sends_the_persons_settings():
    from orchestrator.Core.rag_manager import SearchResult
    config = {"knowledge_store": "vault", "rag_reranker": "auto", "qdrant_url": "http://never-sent", "hf_token": "x"}
    framework = type("F", (), {"config": config})()
    fake = FakeCall({"knowledge.search": {"hits": [{"score": 0.5, "content": "c", "source": "s", "metadata": {}}]},
                     "knowledge.status": {"status": {"points": 1}}, "knowledge.sources": {"sources": [{"a": 1}]},
                     "knowledge.read_source": {"chunks": [{"t": 1}], "total": 4},
                     "knowledge.snapshots": {"snapshots": ["s1"]}, "knowledge.count": {"count": 7}})
    kb = ServiceKnowledge(framework, address="/run/x.sock", call=fake)
    assert kb.search("npu", limit=4, rerank=True) == [SearchResult(score=0.5, content="c", source="s", metadata={})]
    op, fields = fake.calls[-1]
    assert op == "knowledge.search" and fields["address"] == "/run/x.sock"
    assert fields["settings"] == {"knowledge_store": "vault", "rag_reranker": "auto"}
    assert (fields["query"], fields["limit"], fields["rerank"], fields["strict"]) == ("npu", 4, True, False)
    assert kb.get_status() == {"points": 1}
    assert kb.list_sources() == [{"a": 1}]
    assert kb.read_source("s", start=2) == ([{"t": 1}], 4)
    assert kb.list_snapshots() == ["s1"]
    assert kb.chunk_count() == 7


def test_the_client_asks_for_the_models_with_progress_and_a_longer_limit():
    fake = FakeCall({"knowledge.models": {"needed": None, "gb": 0.5, "ready": True}})
    kb = ServiceKnowledge(None, call=fake)
    assert kb.embedding_download() == (None, 0.5)
    assert fake.calls[-1][1]["download"] is False and "timeout" not in fake.calls[-1][1]
    seen = []
    assert kb.prepare_models(seen.append) is True
    fields = fake.calls[-1][1]
    assert fields["download"] is True and fields["timeout"] == MODELS_SECONDS and fields["on_progress"] == seen.append
    assert fields["settings"] == {}


def test_the_client_turns_the_services_refusals_into_the_knowledge_bases_errors():
    kb = ServiceKnowledge(None, call=FakeCall(refuse=client.StoreRefused(knowledge.E_MODEL_MISSING, "not here")))
    with pytest.raises(EmbeddingModelNotCached, match="not here"):
        kb.chunk_count()
    kb = ServiceKnowledge(None, call=FakeCall(refuse=client.StoreRefused(knowledge.E_KNOWLEDGE, "broke")))
    with pytest.raises(KnowledgeBaseError, match="broke"):
        kb.list_sources()
    kb = ServiceKnowledge(None, call=FakeCall(refuse=client.StoreRefused(protocol.E_REFUSED, "no")))
    with pytest.raises(client.StoreRefused):
        kb.get_status()


def test_settings_of_reads_what_it_can_and_leaves_out_what_is_not_set():
    class Broken:
        def get(self, key, default=None):
            if key == "rag_reranker":
                raise AttributeError(key)
            return {"offline_mode": True}.get(key, default)
    assert settings_of(Broken()) == {"offline_mode": True}
    assert settings_of(None) == {} and settings_of(object()) == {}


@linux_only
def test_the_client_and_the_service_through_the_channel(running, host, tmp_path):
    folder = tmp_path / "person"

    def handler(caller, request, progress):
        return host.handle(caller, folder, request, progress)
    run = running(handler)
    kb = ServiceKnowledge(type("F", (), {"config": {"rag_reranker": "auto"}})(), address=run.address)
    assert kb.chunk_count() == 12
    assert kb.search("npu")[0].source == "src"
    seen = []
    assert kb.prepare_models(seen.append) is True and {"phase": "models"} in seen
    assert host.made[0].framework.config.get("rag_reranker") == "auto"
    with pytest.raises(client.StoreRefused, match="query"):
        kb.search("")
