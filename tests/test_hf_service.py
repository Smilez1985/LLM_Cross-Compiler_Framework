"""
Hugging Face with the token kept in the store service, part 3e-2b (docs/DESIGN.md, Secrets, sign-in and accounts;
decision round 160): the framework passes a stand-in instead of the token (Core/hf_service.SERVICE_TOKEN), the requests
that carry it go through the service's forwarder (huggingface_hub's client and the framework's fetcher), and a redirect
to the Hub's file storage goes out over the person's own connection without it.
"""

import io
import queue
import threading
from types import SimpleNamespace

import httpx2
import pytest
import requests
from requests.adapters import BaseAdapter

from orchestrator.Core import hf_hub, hf_service
from orchestrator.Core.hf_service import SERVICE_TOKEN, ServiceAdapter, carries_stand_in, routed_send
from orchestrator.store_service import forward_client
from orchestrator.store_service.forward_client import ForwardedResponse, ForwardFailed
from orchestrator.store_service.secrets_client import ServiceSecrets

TOKEN = "hf_" + "a" * 34
STAND_IN = f"Bearer {SERVICE_TOKEN}"
CDN = "https://cas-bridge.xethub.hf.co/xet-bridge/abc?sig=1"


def service_secrets(names):
    def call(op, **fields):
        assert op == "secrets.list"
        return {"secrets": [{"name": n, "hosts": [], "tag": "t"} for n in names]}
    return ServiceSecrets(call=call)


def answer(status=200, body=b"", headers=()):
    frames: "queue.Queue" = queue.Queue()
    if body:
        frames.put(("chunk", body[: len(body) // 2]))
        frames.put(("chunk", body[len(body) // 2:]))
    frames.put(("end", None))
    return ForwardedResponse(status, "OK" if status == 200 else "", list(headers), frames, threading.Event())


@pytest.fixture
def forwarded(monkeypatch):
    calls, replies = [], []

    def forward(secret, method, url, *, headers=None, body=None, put=None, timeout=60.0, call=None):
        calls.append({"secret": secret, "method": method, "url": url, "headers": dict(headers or {}), "body": body})
        reply = replies.pop(0) if replies else answer()
        if isinstance(reply, Exception):
            raise reply
        return reply
    monkeypatch.setattr(forward_client, "forward", forward)
    return SimpleNamespace(calls=calls, replies=replies)


# --- the stand-in -----------------------------------------------------------------------------------------------------

class TestTheStandIn:
    def test_the_own_vault_gives_its_token_and_the_service_the_stand_in(self):
        own = SimpleNamespace(get_secret=lambda name: TOKEN if name == "hf_token" else None)
        assert hf_hub.stored_token(own) == TOKEN
        assert hf_hub.stored_token(service_secrets(["hf_token"])) == SERVICE_TOKEN
        assert hf_hub.stored_token(service_secrets([])) is None
        assert hf_hub.stored_token(None) is None
        assert hf_hub.stored_token(SimpleNamespace(get_secret=lambda name: "  ")) is None

    def test_the_stand_in_is_no_secret_and_is_recognised_only_as_itself(self):
        from orchestrator.security.secret_patterns import redact
        assert redact(SERVICE_TOKEN) == SERVICE_TOKEN, "the secret patterns see nothing to hide in it"
        assert carries_stand_in(STAND_IN) and carries_stand_in(f"  {STAND_IN} ")
        assert not carries_stand_in(f"Bearer {TOKEN}") and not carries_stand_in(None)

    def test_every_reader_of_the_token_gets_the_stand_in(self):
        from orchestrator.Core.build_service import BuildService
        from orchestrator.Core.builder import BuildEngine
        vault = service_secrets(["hf_token"])
        framework = SimpleNamespace(secrets_manager=vault)
        assert hf_hub.HubClient(framework).token() == SERVICE_TOKEN
        assert hf_hub.HubClient(framework).token_arg() == SERVICE_TOKEN
        service = BuildService.__new__(BuildService)
        service.framework = framework
        assert service.hf_token() == SERVICE_TOKEN
        engine = BuildEngine.__new__(BuildEngine)
        engine.secrets_manager, engine.framework = vault, None
        assert engine._hf_token() == SERVICE_TOKEN

    def test_hub_api_with_the_stand_in_installs_the_routed_client(self, monkeypatch):
        installed = []
        monkeypatch.setattr(hf_hub, "install_hub_client", lambda: installed.append(True))
        api = hf_hub.hub_api(SERVICE_TOKEN)
        assert api.token == SERVICE_TOKEN and api.endpoint == hf_hub.HUB_URL and installed == [True]
        hf_hub.hub_api(False)
        assert installed == [True], "without the stand-in nothing is installed"


# --- huggingface_hub's client -----------------------------------------------------------------------------------------

class Recorder:
    def __init__(self, replies):
        self.replies, self.seen = list(replies), []

    def __call__(self, request):
        self.seen.append((str(request.url), request.headers.get("authorization")))
        return self.replies.pop(0)


def clients(own_replies, service_replies):
    own, service = Recorder(own_replies), Recorder(service_replies)
    client = httpx2.Client(transport=httpx2.MockTransport(own), follow_redirects=True)
    service_client = httpx2.Client(transport=httpx2.MockTransport(service), follow_redirects=False)
    client.send = routed_send(client, service_client)
    return client, own, service


class TestTheHubClient:
    def test_a_request_with_the_stand_in_goes_to_the_service_and_the_file_storage_without_it(self):
        client, own, service = clients([httpx2.Response(200, content=b"file")],
                                       [httpx2.Response(302, headers={"Location": CDN})])
        response = client.get("https://huggingface.co/org/m/resolve/main/x.gguf", headers={"Authorization": STAND_IN})
        assert response.content == b"file"
        assert service.seen == [("https://huggingface.co/org/m/resolve/main/x.gguf", STAND_IN)]
        assert own.seen == [(CDN, None)], "across hosts the Authorization header is dropped"

    def test_a_move_within_huggingface_goes_through_the_service_again(self):
        moved = "https://huggingface.co/api/models/new/name"
        client, own, service = clients([], [httpx2.Response(307, headers={"Location": moved}),
                                            httpx2.Response(200, json={"id": "new/name"})])
        response = client.get("https://huggingface.co/api/models/old/name", headers={"Authorization": STAND_IN})
        assert response.json() == {"id": "new/name"}
        assert [url for url, _ in service.seen] == ["https://huggingface.co/api/models/old/name", moved]
        assert own.seen == []

    def test_a_request_without_the_stand_in_is_sent_as_before(self):
        client, own, service = clients([httpx2.Response(200, json={}), httpx2.Response(200, json={})], [])
        client.get("https://huggingface.co/api/models", headers={"Authorization": f"Bearer {TOKEN}"})
        client.get("https://huggingface.co/api/models")
        assert service.seen == [] and [auth for _, auth in own.seen] == [f"Bearer {TOKEN}", None]

    def test_without_following_the_redirect_comes_back(self):
        client, own, service = clients([], [httpx2.Response(302, headers={"Location": CDN})])
        response = client.get("https://huggingface.co/x", headers={"Authorization": STAND_IN}, follow_redirects=False)
        assert response.status_code == 302 and own.seen == []

    def test_endless_moves_stop(self):
        loop = "https://huggingface.co/a"
        client, _, _ = clients([], [httpx2.Response(307, headers={"Location": loop})] * (hf_service.MAX_HOPS + 1))
        with pytest.raises(httpx2.TooManyRedirects):
            client.get(loop, headers={"Authorization": STAND_IN})

    def test_the_installed_factory_routes_through_the_forwarder(self, monkeypatch, forwarded):
        from huggingface_hub import utils as hub_utils
        made = []
        monkeypatch.setattr(hub_utils, "set_client_factory", made.append)
        monkeypatch.setitem(hf_hub._HUB_CLIENT, "installed", False)
        hf_hub.install_hub_client()
        hf_hub.install_hub_client()
        assert len(made) == 1, "installed once per process"
        forwarded.replies.append(answer(200, b'{"id": "org/m"}', [("Content-Type", "application/json")]))
        client = made[0]()
        response = client.get("https://huggingface.co/api/models/org/m", headers={"Authorization": STAND_IN})
        assert response.json() == {"id": "org/m"}
        call = forwarded.calls[0]
        assert call["secret"] == "hf_token" and call["url"] == "https://huggingface.co/api/models/org/m"
        assert all(k.lower() != "authorization" for k in call["headers"]), "the stand-in is not sent on"


# --- the framework's fetcher ------------------------------------------------------------------------------------------

class Inner(BaseAdapter):
    def __init__(self):
        super().__init__()
        self.seen = []

    def send(self, request, stream=False, timeout=None, verify=True, cert=None, proxies=None):
        self.seen.append((request.url, request.headers.get("Authorization")))
        response = requests.Response()
        response.status_code, response.url, response.request = 200, request.url, request
        response.raw = io.BytesIO(b"from the storage")
        return response

    def close(self):
        pass


def fetcher_session():
    session = requests.Session()
    inner = Inner()
    session.mount(hf_service.HUB_PREFIX, inner)
    session.mount("https://", inner)
    return session, inner


class TestTheFetcher:
    def test_the_fetcher_with_the_stand_in_mounts_the_service_once(self):
        session, inner = fetcher_session()
        fetcher = hf_hub.HubFetcher(token=SERVICE_TOKEN, session=session)
        adapter = fetcher.session.get_adapter(hf_hub.HubFetcher.url("org/m", "a" * 40, "x"))
        assert isinstance(adapter, ServiceAdapter) and adapter.inner is inner
        hf_service.mount_fetcher(session)
        assert session.get_adapter(hf_service.HUB_PREFIX).inner is inner
        assert not isinstance(hf_hub.HubFetcher(token=TOKEN, session=fetcher_session()[0]).session.get_adapter(
            hf_service.HUB_PREFIX), ServiceAdapter)

    def test_the_redirect_to_the_file_storage_goes_out_without_the_stand_in(self, forwarded):
        session, inner = fetcher_session()
        hf_service.mount_fetcher(session)
        forwarded.replies.append(answer(302, b"", [("Location", CDN)]))
        response = session.get("https://huggingface.co/org/m/resolve/" + "a" * 40 + "/x.gguf",
                               headers={"Authorization": STAND_IN, "Range": "bytes=10-"}, stream=True)
        assert response.content == b"from the storage"
        assert forwarded.calls[0]["headers"].get("Range") == "bytes=10-"
        assert "Authorization" not in forwarded.calls[0]["headers"]
        assert inner.seen == [(CDN, None)]

    def test_a_small_file_comes_through_the_service_in_pieces(self, forwarded):
        session, _ = fetcher_session()
        hf_service.mount_fetcher(session)
        forwarded.replies.append(answer(200, b'{"architectures": ["X"]}', [("Content-Type", "application/json")]))
        response = session.get("https://huggingface.co/org/m/resolve/main/config.json",
                               headers={"Authorization": STAND_IN}, stream=True)
        assert b"".join(response.iter_content(chunk_size=5)) == b'{"architectures": ["X"]}'
        assert response.status_code == 200 and response.headers["content-type"] == "application/json"

    def test_a_refusal_of_the_service_is_a_connection_error(self, forwarded):
        session, _ = fetcher_session()
        hf_service.mount_fetcher(session)
        forwarded.replies.append(ForwardFailed("the host is not one the secret was stored for", "host_not_bound"))
        with pytest.raises(requests.ConnectionError, match="store service failed"):
            session.get("https://huggingface.co/org/m/resolve/main/x", headers={"Authorization": STAND_IN})

    def test_requests_without_the_stand_in_use_the_sessions_own_adapter(self, forwarded):
        session, inner = fetcher_session()
        hf_service.mount_fetcher(session)
        session.get("https://huggingface.co/org/m/resolve/main/x")
        assert forwarded.calls == [] and inner.seen == [("https://huggingface.co/org/m/resolve/main/x", None)]
