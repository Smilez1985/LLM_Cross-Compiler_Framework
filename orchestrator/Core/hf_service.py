#!/usr/bin/env python3
"""
Hugging Face with the token kept in the store service llmcf-store, part (3e-2b) of step 3 of the account llmcf
(docs/DESIGN.md, Secrets, sign-in and accounts; decision round 160). Once the person's vault moved into the service,
the framework never holds the Hugging Face token: where it would pass the token on (Core/hf_hub.py: HubClient,
hub_api, HubFetcher, and every caller that takes the token from there), it passes SERVICE_TOKEN, a stand-in that is no
secret. A request that carries the stand-in goes through the service's forwarder, which puts the stored `hf_token` in
its place and sends it only to the host the token was stored for (huggingface.co, Core/secret_hosts.py):

- huggingface_hub's own client (the one httpx2 client of every HfApi): `hub_client()`, installed once by
  hf_hub.install_hub_client, lets a request with the stand-in go through the forwarding transport
  (store_service/forward_client.service_transport) and every other request through the library's client unchanged;
- the framework's fetcher (hf_hub.HubFetcher, requests): `mount_fetcher(session)` puts ServiceAdapter in front of the
  session's adapter for huggingface.co.

The forwarder never follows a redirect: the redirect comes back as it is, and the client follows it the way it follows
any other. A redirect to another host (the Hub's file storage) drops the Authorization header (httpx and requests do
so across hosts), so it goes out over the person's own connection without the stand-in and without the token; one
within huggingface.co keeps it and goes through the service again.
"""

from typing import Any, Iterator, Optional

SERVICE_TOKEN = "llmcf-store:hf_token"   # the stand-in for the token kept in the service (not a secret)
SECRET = "hf_token"
HUB_PREFIX = "https://huggingface.co/"
MAX_HOPS = 10   # redirects followed within the service's calls, as httpx's own limit is 20

def carries_stand_in(value: Optional[str]) -> bool:
    """Whether an Authorization header names the stand-in."""
    return str(value or "").strip() == f"Bearer {SERVICE_TOKEN}"


# --- huggingface_hub's client -----------------------------------------------------------------------------------------

def routed_send(client: Any, service_client: Any) -> Any:
    """`client.send` with every request that carries the stand-in sent by `service_client` (the forwarding transport,
    no redirect followed by it); its redirects are followed here: within the stand-in by the service again, across
    hosts (no Authorization left) by `client` itself."""
    original = client.send

    def send(request: Any, **kwargs: Any) -> Any:
        if not carries_stand_in(request.headers.get("authorization")):
            return original(request, **kwargs)   # exactly as the library sent it
        stream = bool(kwargs.get("stream", False))
        asked = kwargs.get("follow_redirects")
        # USE_CLIENT_DEFAULT (what Client.request passes on) means the client's own setting
        follow = asked if isinstance(asked, bool) else bool(client.follow_redirects)
        response = service_client.send(request, stream=stream, follow_redirects=False)
        for _ in range(MAX_HOPS):
            following = response.next_request if follow and response.has_redirect_location else None
            if following is None:
                return response
            response.close()
            if not carries_stand_in(following.headers.get("authorization")):
                return original(following, stream=stream, follow_redirects=True)
            response = service_client.send(following, stream=stream, follow_redirects=False)
        response.close()
        import httpx2
        raise httpx2.TooManyRedirects("Hugging Face moved the call too often.", request=request)
    return send


def hub_client(default: Any) -> Any:
    """huggingface_hub's client factory around its own `default` factory: the library's client, with routed_send for
    requests that carry the stand-in (module text). Requests without it are sent exactly as before. hf_hub.hub_api
    installs it, the one module that speaks to huggingface_hub (tests/test_hf_online.py)."""
    import httpx2
    from orchestrator.store_service.forward_client import service_transport

    def factory() -> Any:
        client = default()
        service_client = httpx2.Client(transport=service_transport(httpx2, SECRET), follow_redirects=False,
                                       timeout=None, event_hooks=client.event_hooks)
        client.send = routed_send(client, service_client)
        return client
    return factory


# --- the framework's fetcher (requests) -------------------------------------------------------------------------------

class _Body:
    """The forwarded body as urllib3's response object to requests: read in pieces while it arrives."""

    def __init__(self, forwarded: Any):
        self._forwarded = forwarded
        self._chunks: Iterator[bytes] = forwarded.iter_bytes()
        self._rest = b""

    def stream(self, amt: int = 65536, decode_content: Any = None) -> Iterator[bytes]:
        while True:
            data = self.read(amt)
            if not data:
                return
            yield data

    def read(self, amt: Optional[int] = None, decode_content: Any = None, cache_content: bool = False) -> bytes:
        out = bytearray(self._rest)
        self._rest = b""
        while amt is None or len(out) < amt:
            try:
                out.extend(next(self._chunks))
            except StopIteration:
                break
        if amt is not None and len(out) > amt:
            self._rest = bytes(out[amt:])
            del out[amt:]
        return bytes(out)

    def close(self) -> None:
        self._forwarded.close()

    def release_conn(self) -> None:
        self.close()


def service_response(request: Any, forwarded: Any) -> Any:
    """A requests Response of a forwarded call (its status, headers, and its body streamed)."""
    import requests
    from requests.structures import CaseInsensitiveDict
    response = requests.Response()
    response.status_code = forwarded.status
    response.reason = forwarded.reason
    response.headers = CaseInsensitiveDict(dict(forwarded.headers))
    response.raw = _Body(forwarded)
    response.url = request.url
    response.request = request
    response.encoding = requests.utils.get_encoding_from_headers(response.headers)
    return response


def _adapter_base() -> Any:
    import requests.adapters
    return requests.adapters.BaseAdapter


class ServiceAdapter(_adapter_base()):
    """The session's adapter for huggingface.co with the stand-in's requests sent by the service (module text)."""

    def __init__(self, inner: Any, forward: Any = None):
        super().__init__()
        self.inner = inner
        self._forward = forward

    def send(self, request: Any, stream: bool = False, timeout: Any = None, verify: Any = True, cert: Any = None,
             proxies: Any = None) -> Any:
        if not carries_stand_in(request.headers.get("Authorization")):
            return self.inner.send(request, stream=stream, timeout=timeout, verify=verify, cert=cert, proxies=proxies)
        import requests
        from orchestrator.store_service import forward_client
        headers = {k: v for k, v in request.headers.items() if k.lower() != "authorization"}
        seconds = max(t for t in (timeout if isinstance(timeout, tuple) else (timeout,)) if t) if timeout else 60.0
        body = request.body.encode("utf-8") if isinstance(request.body, str) else request.body
        try:
            forwarded = (self._forward or forward_client.forward)(SECRET, request.method, request.url, headers=headers,
                                                                  body=body or None, timeout=float(seconds))
        except forward_client.ForwardFailed as e:
            raise requests.ConnectionError(f"the call through the store service failed: {e}",
                                           request=request) from None
        return service_response(request, forwarded)

    def close(self) -> None:
        self.inner.close()


def mount_fetcher(session: Any) -> None:
    """ServiceAdapter in front of `session`'s adapter for huggingface.co (module text)."""
    current = session.get_adapter(HUB_PREFIX)
    if not isinstance(current, ServiceAdapter):
        session.mount(HUB_PREFIX, ServiceAdapter(current))


__all__ = ["HUB_PREFIX", "SECRET", "SERVICE_TOKEN", "ServiceAdapter", "carries_stand_in", "hub_client",
           "mount_fetcher", "routed_send", "service_response"]
