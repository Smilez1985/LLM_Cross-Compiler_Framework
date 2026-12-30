#!/usr/bin/env python3
"""
Calls over HTTP with a secret kept in the store service `llmcf-store`, seen from the framework (part (3b) of step 3 of
the account llmcf, docs/DESIGN.md, Secrets, sign-in and accounts; decision round 159; the service's side:
forwarder.py).

The person's process sends the request without the secret and names it; the service adds it, sends it only to the
host the secret was stored for, and streams the answer back. `forward()` gives a ForwardedResponse whose body is read
while it arrives (`iter_bytes`), and `service_transport(httpx)` is a transport for an httpx client (the AI SDKs' httpx2,
or httpx itself), so a library that takes an http client sends its calls this way unchanged; its own key is left out
and the service's takes its place.

Until the move of the person's vault (part 3e) the framework sends its calls itself, with its own vault; nothing
switches to these before that.
"""

import base64
import queue
import threading
from typing import Any, Callable, Dict, Iterator, List, Optional, Tuple

from orchestrator.store_service import client
from orchestrator.store_service.channel import ChannelError, StoreUnavailable
from orchestrator.utils.said import said_of

OP = "secrets.http"
QUEUE_FRAMES = 32       # the answer's frames waiting for the reader; the service waits while the reader is slower
# Left out of what a library sends: the connection's own headers (the service's connection sets them).
CONNECTION_HEADERS = frozenset(("host", "content-length", "transfer-encoding", "connection", "keep-alive", "te",
                                "trailer", "upgrade", "proxy-authorization", "proxy-connection", "expect"))

Call = Callable[..., Dict[str, Any]]


class ForwardFailed(Exception):
    """The service did not send the call, or it broke off (`code`: the service's error code, "" when it was not
    reached)."""

    def __init__(self, message: str, code: str = ""):
        super().__init__(message)
        self.code = code


class _Stopped(Exception):
    """The reader closed the answer before its end: the connection to the service is closed, so the service stops."""


class ForwardedResponse:
    """The answer of a forwarded call: status, reason and headers at once, the body while it arrives."""

    def __init__(self, status: int, reason: str, headers: List[Tuple[str, str]], frames: "queue.Queue[Any]",
                 stop: threading.Event):
        self.status = status
        self.reason = reason
        self.headers = headers
        self._frames = frames
        self._stop = stop
        self._done = False

    def iter_bytes(self) -> Iterator[bytes]:
        while not self._done:
            kind, value = self._frames.get()
            if kind == "chunk":
                yield value
            elif kind == "end":
                self._done = True
            else:
                self._done = True
                raise value

    def read(self) -> bytes:
        return b"".join(self.iter_bytes())

    def close(self) -> None:
        if not self._done:
            self._stop.set()
            self._done = True


def forward(secret: str, method: str, url: str, *, headers: Optional[Dict[str, str]] = None,
            body: Optional[bytes] = None, put: Optional[Dict[str, str]] = None, timeout: float = 60.0,
            call: Optional[Call] = None) -> ForwardedResponse:
    """Sends `method url` through the service with the secret `secret` in `put` (default: Authorization: Bearer).
    ForwardFailed when the service refused it or the host could not be reached."""
    frames: "queue.Queue[Any]" = queue.Queue(QUEUE_FRAMES)
    stop = threading.Event()
    head: "queue.Queue[Any]" = queue.Queue(1)
    fields: Dict[str, Any] = {"secret": secret, "method": method, "url": url, "seconds": timeout}
    if headers:
        fields["headers"] = dict(headers)
    if body:
        fields["body"] = base64.b64encode(body).decode("ascii")
    if put is not None:
        fields["put"] = dict(put)
    send = call or client.call

    def put_frame(item: Tuple[str, Any]) -> None:
        while True:
            if stop.is_set():
                raise _Stopped()
            try:
                frames.put(item, timeout=0.5)
                return
            except queue.Full:
                continue

    def on_progress(frame: Dict[str, Any]) -> None:
        if "head" in frame:
            head.put(frame["head"])
        elif "chunk" in frame:
            put_frame(("chunk", base64.b64decode(frame["chunk"])))

    def run() -> None:
        try:
            send(OP, on_progress=on_progress, timeout=timeout + 30.0, **fields)
        except _Stopped:
            return
        except client.StoreRefused as e:
            failure: Exception = ForwardFailed(said_of(e), e.code)
        except (StoreUnavailable, ChannelError) as e:
            failure = ForwardFailed(said_of(e))
        except Exception as e:  # noqa: BLE001 - the reader waits for this thread: it must hear of every end
            failure = ForwardFailed(f"the call through the service failed ({type(e).__name__})")
        else:
            if head.empty():
                head.put(ForwardFailed("the service answered without the call's answer"))
            try:
                put_frame(("end", None))
            except _Stopped:
                pass
            return
        if head.empty():
            head.put(failure)
        else:
            try:
                put_frame(("error", failure))
            except _Stopped:
                pass

    threading.Thread(target=run, name="llmcf-forward", daemon=True).start()
    first = head.get()
    if isinstance(first, Exception):
        raise first
    pairs = [(str(k), str(v)) for k, v in first.get("headers") or []]
    return ForwardedResponse(int(first.get("status") or 0), str(first.get("reason") or ""), pairs, frames, stop)


def service_transport(httpx: Any, secret: str, *, put: Optional[Dict[str, str]] = None, call: Optional[Call] = None,
                      timeout: float = 60.0) -> Any:
    """A transport for an httpx client (the module given: httpx2 of the AI SDKs, or httpx) that sends every call
    through the service with `secret` in `put`; the header the secret goes into is left out of what the library sends
    (its own placeholder key), and so are the connection's own headers."""
    secret_header = (put or {}).get("header", "Authorization") if not (put or {}).get("query") else ""

    class Stream(httpx.SyncByteStream):
        def __init__(self, response: ForwardedResponse):
            self._response = response

        def __iter__(self) -> Iterator[bytes]:
            yield from self._response.iter_bytes()

        def close(self) -> None:
            self._response.close()

    class ServiceTransport(httpx.BaseTransport):
        def handle_request(self, request: Any) -> Any:
            headers = {k: v for k, v in request.headers.items()
                       if k.lower() not in CONNECTION_HEADERS and k.lower() != secret_header.lower()}
            try:
                response = forward(secret, request.method, str(request.url), headers=headers,
                                   body=request.read() or None, put=put, timeout=timeout, call=call)
            except ForwardFailed as e:
                raise httpx.ConnectError(str(e), request=request) from None
            return httpx.Response(response.status, headers=response.headers, stream=Stream(response),
                                  request=request)

    return ServiceTransport()


__all__ = ["ForwardFailed", "ForwardedResponse", "forward", "service_transport"]
