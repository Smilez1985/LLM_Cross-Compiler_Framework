"""The forwarder of the store service llmcf-store, part (3b) of step 3 of the account llmcf (docs/DESIGN.md, Secrets,
sign-in and accounts; decision round 159): a call over HTTP is sent by the service with the secret added, only to the
host the secret was stored for, only to checked addresses, never following a redirect; the answer streams back with
the secret taken out; a sign-in is renewed in the service; the uses are recorded as a summary per secret, process and
hour."""

import base64
import gzip
import json
import os
import socket
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from orchestrator.store_service import client, protocol
from orchestrator.store_service.channel import Caller
from orchestrator.store_service.forward_client import ForwardFailed, forward, service_transport
from orchestrator.store_service.forwarder import (REDACTED, Forwarder, Scrubber, UseRecord, bound, placement, target,
                                                  vet_addresses)
from orchestrator.store_service.secret_store import AUDIT_FILE, BadRequest, SecretHost
from orchestrator.store_service.secrets_client import ServiceSecrets
from tests.audit_double import taken

ALICE = Caller("alice", "4242", "uid", pid=4711)
# Made by concatenation: nothing key-shaped stands in the repository.
TOKEN = "hf_" + "a" * 34


class Upstream(BaseHTTPRequestHandler):
    """The host a secret goes to: answers what it saw (path, headers, body), and a few fixed answers."""
    seen: list = []

    def log_message(self, format, *args):
        pass

    def _answer(self):
        length = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(length) if length else b""
        Upstream.seen.append({"path": self.path, "headers": dict(self.headers), "body": body})
        if self.path.startswith("/redirect"):
            self.send_response(302)
            self.send_header("Location", "http://elsewhere.example.org/")
            self.end_headers()
            return
        if self.path.startswith("/gzip"):
            data = gzip.compress(b"x" * 5000)
            self.send_response(200)
            self.send_header("Content-Encoding", "gzip")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return
        if self.path.startswith("/big"):
            data = b"0123456789" * 50000
            self.send_response(200)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return
        echo = json.dumps({"path": self.path, "headers": dict(self.headers),
                           "body": body.decode("utf-8", "replace")}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        # A header that holds the secret, as a host that echoes the request would send it: the test's own token,
        # never a value taken from the request (no request text goes into a response header).
        self.send_header("X-Echo", f"Bearer {TOKEN}")
        self.send_header("Content-Length", str(len(echo)))
        self.end_headers()
        self.wfile.write(echo)

    do_GET = do_POST = do_PUT = _answer


@pytest.fixture
def upstream():
    server = ThreadingHTTPServer(("127.0.0.1", 0), Upstream)
    Upstream.seen = []
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield f"127.0.0.1:{server.server_address[1]}"
    server.shutdown()
    server.server_close()


def call_for(host, folder, caller=ALICE):
    """client.call against the host in this process, with the progress frames, the way the channel reaches it."""
    folder.mkdir(parents=True, exist_ok=True)

    def call(op, *, address=None, timeout=None, on_progress=None, **fields):
        def progress(**frame):
            if on_progress is not None:
                on_progress(frame)
            return True
        reply = host.handle(caller, folder, protocol.request(op, **fields), progress)
        if not reply.get("ok"):
            raise client.StoreRefused(str(reply.get("error")), str(reply.get("message")))
        return reply
    return call


@pytest.fixture
def served(tmp_path, upstream):
    host = SecretHost(tmp_path / "data")
    call = call_for(host, tmp_path / "data" / "alice")
    secrets = ServiceSecrets(call=call)
    assert secrets.set_secret("hf_token", TOKEN, hosts=[upstream])
    yield host, call, upstream, tmp_path / "data" / "alice"
    host.close()


def records(folder):
    from orchestrator.tools.audit import AuditLog
    return [(e["tool"], e["outcome"], e["detail"]) for e in reversed(AuditLog(folder / AUDIT_FILE).entries(limit=100))]


def test_the_service_adds_the_secret_and_the_answer_comes_back_without_it(served):
    _, call, upstream, _ = served
    response = forward("hf_token", "GET", f"http://{upstream}/models?x=1", headers={"Accept": "application/json"},
                       call=call)
    body = response.read()
    assert response.status == 200
    assert Upstream.seen[-1]["headers"]["Authorization"] == f"Bearer {TOKEN}"   # the host got the secret
    assert TOKEN.encode() not in body and REDACTED in body                       # the person's process does not
    assert dict(response.headers)["X-Echo"] == "Bearer [REDACTED]"
    assert json.loads(body)["path"] == "/models?x=1"


def test_a_body_is_sent_and_a_long_answer_streams_in_chunks(served):
    _, call, upstream, _ = served
    response = forward("hf_token", "POST", f"http://{upstream}/echo", body=b'{"q": 1}', call=call)
    assert json.loads(response.read())["body"] == '{"q": 1}'
    big = forward("hf_token", "GET", f"http://{upstream}/big", call=call)
    parts = list(big.iter_bytes())
    assert b"".join(parts) == b"0123456789" * 50000 and len(parts) >= 2


def test_a_compressed_answer_comes_back_decoded_without_its_encoding(served):
    _, call, upstream, _ = served
    response = forward("hf_token", "GET", f"http://{upstream}/gzip", call=call)
    assert response.read() == b"x" * 5000
    assert not {k.lower() for k, _ in response.headers} & {"content-encoding", "content-length"}


def test_the_secret_goes_into_a_query_parameter_when_asked(served):
    _, call, upstream, _ = served
    response = forward("hf_token", "GET", f"http://{upstream}/q?key=old&a=b", put={"query": "key"}, call=call)
    response.read()
    seen = Upstream.seen[-1]
    assert seen["path"] == f"/q?a=b&key={TOKEN}" and "Authorization" not in seen["headers"]


def test_a_redirect_is_never_followed(served):
    _, call, upstream, _ = served
    response = forward("hf_token", "GET", f"http://{upstream}/redirect", call=call)
    response.read()
    assert response.status == 302 and dict(response.headers)["Location"] == "http://elsewhere.example.org/"
    assert len(Upstream.seen) == 1


def test_a_host_the_secret_was_not_stored_for_never_gets_it(served, tmp_path):
    host, call, upstream, folder = served
    port = int(upstream.rpartition(":")[2])
    with pytest.raises(ForwardFailed, match="not stored for 127.0.0.1"):
        forward("hf_token", "GET", f"http://127.0.0.1:{port + 1}/", call=call)
    ServiceSecrets(call=call).set_secret("github_token", TOKEN)   # stored without hosts
    with pytest.raises(ForwardFailed, match="store it again with this host"):
        forward("github_token", "GET", f"http://{upstream}/", call=call)
    with pytest.raises(ForwardFailed, match="no secret 'never' is stored"):
        forward("never", "GET", f"http://{upstream}/", call=call)
    assert Upstream.seen == []
    assert [r[2] for r in records(folder) if r[0] == "secrets.http"] == ["host not bound", "host not bound",
                                                                         "no such secret"]


@pytest.mark.parametrize("addresses, scheme, reason", [
    (["93.184.216.34"], "http", "over https only"),
    (["169.254.169.254"], "https", "where no secret is sent"),
    (["fd00:ec2::254"], "https", "where no secret is sent"),
    (["224.0.0.1"], "https", "where no secret is sent"),
    (["0.0.0.0"], "https", "where no secret is sent"),
    ([], "https", "has no address"),
])
def test_the_connection_goes_only_to_checked_addresses(addresses, scheme, reason):
    with pytest.raises(PermissionError, match=reason):
        vet_addresses(addresses, "api.example.org", scheme)


def test_public_addresses_over_https_and_local_ones_over_http_are_taken():
    assert vet_addresses(["93.184.216.34"], "api.example.org", "https") == ["93.184.216.34"]
    assert vet_addresses(["127.0.0.1", "192.168.0.10", "::1"], "qdrant.lan", "http") == ["127.0.0.1",
                                                                                          "192.168.0.10", "::1"]


def test_a_name_that_resolves_where_no_secret_goes_is_refused_before_any_byte_is_sent(tmp_path):
    forwarder = Forwarder(resolver=lambda host, port: ["169.254.169.254"])
    host = SecretHost(tmp_path / "data", forwarder=forwarder)
    call = call_for(host, tmp_path / "data" / "alice")
    ServiceSecrets(call=call).set_secret("hf_token", TOKEN, hosts=["metadata.example.org"])
    with pytest.raises(ForwardFailed, match="where no secret is sent") as caught:
        forward("hf_token", "GET", "https://metadata.example.org/latest", call=call)
    assert caught.value.code == protocol.E_REFUSED and TOKEN not in str(caught.value)


@pytest.mark.parametrize("fields, reason", [
    ({"url": "ftp://example.org/"}, "http or https"),
    ({"url": "https://user:pw@example.org/"}, "no user, password or fragment"),
    ({"url": "https://example.org/#top"}, "no user, password or fragment"),
    ({"url": "https://[::1]/"}, "host name"),
    ({"method": "TRACE"}, "method must be"),
    ({"headers": {"Authorization": "Bearer mine"}}, "set by the service itself"),
    ({"headers": {"Host": "elsewhere.example.org"}}, "set by the service itself"),
    ({"headers": {"X-A": "one\r\nX-B: two"}}, "one line"),
    ({"put": {"header": "Content-Length"}}, "does not use itself"),
    ({"put": {"query": "a b"}}, "parameter name"),
    ({"body": "not base64!"}, "base64"),
    ({"seconds": 0}, "seconds must be"),
])
def test_a_request_the_forwarder_does_not_take_is_refused(served, fields, reason):
    _, call, upstream, _ = served
    request = {"secret": "hf_token", "method": "GET", "url": f"http://{upstream}/", **fields}
    with pytest.raises(client.StoreRefused, match=reason):
        call("secrets.http", **request)
    assert Upstream.seen == []


def test_the_url_binding_and_placement_rules():
    assert target("https://API.example.org/v1") == ("https", "api.example.org", 443)
    assert target("http://qdrant.lan:6333/x") == ("http", "qdrant.lan", 6333)
    assert bound(["api.example.org"], "https", "api.example.org", 443)
    assert not bound(["api.example.org"], "https", "api.example.org", 8443)
    assert bound(["api.example.org:8443"], "https", "api.example.org", 8443)
    assert not bound(["example.org"], "https", "api.example.org", 443)
    assert placement(None) == ("header", "Authorization", "Bearer ")
    assert placement({"header": "x-api-key"}) == ("header", "x-api-key", "")
    with pytest.raises(BadRequest):
        placement({"header": "x", "query": "y"})


def test_the_value_is_taken_out_also_across_two_chunks():
    scrubber = Scrubber(b"SECRET")
    out = scrubber.feed(b"aaSEC") + scrubber.feed(b"RETbbSE") + scrubber.feed(b"CRET") + scrubber.end()
    assert out == b"aa" + REDACTED + b"bb" + REDACTED
    single = Scrubber(b"S")
    assert single.feed(b"aSb") + single.end() == b"a" + REDACTED + b"b"


class Audit:
    def __init__(self):
        self.entries = []

    def record(self, actor, tool, tier, decision, outcome, arguments=None, detail=""):
        taken(actor, tool, tier, decision, outcome, arguments=arguments, detail=detail)
        self.entries.append((tool, arguments, detail))


def test_the_uses_are_one_entry_at_the_first_then_a_count_per_hour_and_per_process():
    now = [7200.0]
    uses, audit = UseRecord(lambda: now[0]), Audit()
    for _ in range(3):
        uses.used("f", audit, "alice", "hf_token", 10, "huggingface.co:443")
    uses.used("f", audit, "alice", "hf_token", 11, "huggingface.co:443")     # another process: its own first use
    assert [(t, a["pid"]) for t, a, _ in audit.entries] == [("secrets.use", 10), ("secrets.use", 11)]
    now[0] += 3600
    uses.used("f", audit, "alice", "hf_token", 10, "huggingface.co:443")     # the next hour: the count of the last
    assert audit.entries[-1][0] == "secrets.use_count" and audit.entries[-1][1]["count"] == 2
    assert audit.entries[-1][1]["hour"] == "1970-01-01T02:00Z"
    uses.flush()                                                              # the service stops
    assert audit.entries[-1][0] == "secrets.use_count" and audit.entries[-1][1]["count"] == 1
    assert len([e for e in audit.entries if e[0] == "secrets.use_count"]) == 2   # process 11 had no more uses


def test_the_first_use_is_recorded_in_the_persons_record_without_the_value(served):
    _, call, upstream, folder = served
    for _ in range(2):
        forward("hf_token", "GET", f"http://{upstream}/", call=call).read()
    uses = [r for r in records(folder) if r[0].startswith("secrets.use")]
    assert uses == [("secrets.use", "ok", "first use")]
    assert TOKEN not in (folder / AUDIT_FILE).read_bytes().decode("latin-1")


def test_a_sign_in_is_renewed_in_the_service_before_its_token_is_sent(tmp_path, upstream):
    asked = []

    def refresher(record):
        asked.append(record["refresh_token"])
        return {"access_token": "new-" + "t" * 20, "expires_in": 3600}
    host = SecretHost(tmp_path / "data", forwarder=Forwarder(refreshers={("acme", "oauth_login"): refresher}))
    call = call_for(host, tmp_path / "data" / "alice")
    secrets = ServiceSecrets(call=call)
    assert secrets.set_record("cred/acme/oauth_login", {"kind": "oauth", "access_token": "old-" + "t" * 20,
                                                         "refresh_token": "r" * 20, "expires_at": 1},
                              hosts=[upstream])
    forward("cred/acme/oauth_login", "GET", f"http://{upstream}/", call=call).read()
    assert asked == ["r" * 20] and Upstream.seen[-1]["headers"]["Authorization"] == "Bearer new-" + "t" * 20
    forward("cred/acme/oauth_login", "GET", f"http://{upstream}/", call=call).read()
    assert len(asked) == 1, "the renewed token is kept and used again"
    assert ("secrets.renew", "ok", "renewed") in records(tmp_path / "data" / "alice")


def test_a_sign_in_without_its_renewal_or_one_that_needs_signing_is_not_sent(tmp_path, upstream):
    host = SecretHost(tmp_path / "data", forwarder=Forwarder(refreshers={}))
    call = call_for(host, tmp_path / "data" / "alice")
    secrets = ServiceSecrets(call=call)
    secrets.set_record("cred/acme/oauth_login", {"kind": "oauth", "access_token": "a" * 20, "refresh_token": "r" * 20,
                                                  "expires_at": 1}, hosts=[upstream])
    secrets.set_record("cred/bedrock/aws", {"kind": "aws_static", "access_key_id": "A" * 20,
                                            "secret_access_key": "s" * 40}, hosts=[upstream])
    with pytest.raises(ForwardFailed, match="renewal of the sign-in acme/oauth_login is not built"):
        forward("cred/acme/oauth_login", "GET", f"http://{upstream}/", call=call)
    with pytest.raises(ForwardFailed, match="no provider of the framework does yet"):
        forward("cred/bedrock/aws", "GET", f"http://{upstream}/", call=call)
    assert Upstream.seen == []


def test_an_api_key_record_is_sent_as_its_key(served):
    _, call, upstream, _ = served
    ServiceSecrets(call=call).set_record("cred/openai/api_key", {"kind": "api_key", "secret": TOKEN},
                                         hosts=[upstream])
    forward("cred/openai/api_key", "GET", f"http://{upstream}/", put={"header": "x-api-key"}, call=call).read()
    assert Upstream.seen[-1]["headers"]["x-api-key"] == TOKEN


def test_a_caller_that_goes_away_stops_the_transfer(served):
    host, _, upstream, folder = served
    frames = []

    def progress(**frame):
        frames.append(frame)
        return "head" in frame   # gone after the head
    reply = host.handle(ALICE, folder, protocol.request("secrets.http", secret="hf_token", method="GET",
                                                        url=f"http://{upstream}/big"), progress)
    assert reply["ok"] is False and "went away" in reply["message"] and len(frames) == 2


def test_an_ai_sdk_client_sends_through_the_service_unchanged(served):
    import httpx2
    _, call, upstream, _ = served
    with httpx2.Client(transport=service_transport(httpx2, "hf_token", call=call)) as http:
        response = http.post(f"http://{upstream}/v1/chat", json={"m": 1},
                             headers={"Authorization": "Bearer placeholder"})
    assert response.status_code == 200
    seen = Upstream.seen[-1]
    assert seen["headers"]["Authorization"] == f"Bearer {TOKEN}" and json.loads(seen["body"]) == {"m": 1}
    assert TOKEN not in response.text


def test_the_transport_reports_a_refusal_as_a_connection_error(served):
    import httpx2
    _, call, upstream, _ = served
    port = int(upstream.rpartition(":")[2])
    with httpx2.Client(transport=service_transport(httpx2, "hf_token", call=call)) as http:
        with pytest.raises(httpx2.ConnectError, match="not stored for"):
            http.get(f"http://127.0.0.1:{port + 1}/")


@pytest.mark.skipif(not hasattr(socket, "SO_PEERCRED"), reason="SO_PEERCRED is Linux's")
def test_the_channel_names_the_calling_process():
    from orchestrator.store_service.channel import _peer_caller
    one, two = socket.socketpair(socket.AF_UNIX, socket.SOCK_STREAM)
    try:
        caller = _peer_caller(one)
        assert caller is not None and caller.pid == os.getpid() and caller.id == str(os.geteuid())
    finally:
        one.close()
        two.close()


def test_the_service_routes_the_forwarding_with_its_progress(tmp_path, upstream, monkeypatch):
    from orchestrator.store_service.folders import FolderState
    from orchestrator.store_service.knowledge import KnowledgeHost
    from orchestrator.store_service.service import StoreService
    service = StoreService(tmp_path / "data", knowledge=KnowledgeHost(tmp_path / "data"),
                           secrets=SecretHost(tmp_path / "data"))

    def folder(caller):
        path = tmp_path / "data" / caller.name
        path.mkdir(parents=True, exist_ok=True)
        return FolderState(path)
    monkeypatch.setattr(service, "_folder", folder)
    service.handle(ALICE, protocol.request("secrets.set", name="hf_token", value=TOKEN, hosts=[upstream], actor="cli"))
    frames = []
    reply = service.handle(ALICE, protocol.request("secrets.http", secret="hf_token", method="GET",
                                                   url=f"http://{upstream}/x"),
                           lambda **frame: frames.append(frame) or True)
    assert reply["ok"] and reply["status"] == 200 and frames[0]["head"]["status"] == 200
    body = b"".join(base64.b64decode(f["chunk"]) for f in frames if "chunk" in f)
    assert json.loads(body)["path"] == "/x" and TOKEN.encode() not in body
