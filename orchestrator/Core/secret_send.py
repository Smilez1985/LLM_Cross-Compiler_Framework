#!/usr/bin/env python3
"""
Calls with a secret for both kinds of vault, part (3e-2) of step 3 of the account llmcf (docs/DESIGN.md, Secrets,
sign-in and accounts; decision rounds 159 and 160). A part of the framework that sends a secret over HTTP asks here
instead of reading the value itself:

- `send(secrets, name, method, url, ...)`: with the person's own vault the value is read here and placed as `put`
  says (a header with its prefix, or a query parameter), and the caller's own request function sends it (its pinned
  or vetted connection, unchanged); with the vault in the store service llmcf-store the service's forwarder sends it
  (store_service/forward_client.forward: only to the hosts the secret was stored for, no redirect followed, the answer
  streamed back with the value taken out). Both give a Sent: status, headers (lower case), the body read up to
  `limit`.
- `stored(secrets, name)`: whether a value is stored, without reading it from the service.

It imports nothing of the framework's Core and of the service's only the forwarding client, so every reader can use
it without closing an import cycle (the person's keys are chosen in Core/person_keys.py).

A secret that is not stored sends nothing: `send` answers None, and the caller says what is missing as before.
"""

from dataclasses import dataclass, field
from typing import Any, Callable, Dict, Optional
from urllib.parse import urlencode, urlsplit, urlunsplit

DEFAULT_LIMIT = 16 * 1024 * 1024


class SendFailed(Exception):
    """The call was not made (`code`: the service's error code, "" otherwise), with the reason; never a value."""

    def __init__(self, message: str, code: str = ""):
        super().__init__(message)
        self.code = code


@dataclass
class Sent:
    status: int
    headers: Dict[str, str] = field(default_factory=dict)
    body: bytes = b""

    def json(self) -> Any:
        import json
        return json.loads(self.body.decode("utf-8"))


def in_service(secrets: Any) -> bool:
    """Whether `secrets` is the vault in the store service (store_service/secrets_client.ServiceSecrets, whose
    storage_mode is "service"; vault_switch.in_service says the same)."""
    return getattr(secrets, "storage_mode", None) == "service"


def stored(secrets: Any, name: str) -> bool:
    """Whether `name` holds a value (the vault in the service lists it; the own vault reads it)."""
    if secrets is None:
        return False
    try:
        if in_service(secrets):
            return name in secrets.list_secrets()
        return bool(secrets.get_secret(name))
    except Exception:  # noqa: BLE001 - a vault that cannot be read: not stored
        return False


def _with_query(url: str, name: str, value: str) -> str:
    parts = urlsplit(url)
    query = (parts.query + "&" if parts.query else "") + urlencode({name: value})
    return urlunsplit((parts.scheme, parts.netloc, parts.path, query, parts.fragment))


Request = Callable[[str, str, Dict[str, str], Optional[bytes]], Sent]


def send(secrets: Any, name: str, method: str, url: str, *, request: Request, headers: Optional[Dict[str, str]] = None,
         body: Optional[bytes] = None, put: Optional[Dict[str, str]] = None, seconds: float = 30,
         limit: int = DEFAULT_LIMIT) -> Optional[Sent]:
    """The call with the secret `name` (module text); None when it is not stored. `request(method, url, headers,
    body)` is the caller's own sending for the own vault; `put` is {header, prefix} (default Authorization, "Bearer ")
    or {query}."""
    headers = dict(headers or {})
    put = dict(put or {"header": "Authorization", "prefix": "Bearer "})
    if secrets is None:
        return None
    if not in_service(secrets):
        try:
            value = secrets.get_secret(name)
        except Exception:  # noqa: BLE001 - a vault that cannot be read: nothing is sent
            value = None
        if not value:
            return None
        if "query" in put:
            return request(method, _with_query(url, put["query"], value), headers, body)
        headers[put.get("header") or "Authorization"] = f"{put.get('prefix', 'Bearer ')}{value}"
        return request(method, url, headers, body)
    if not stored(secrets, name):
        return None
    from orchestrator.store_service.forward_client import ForwardFailed, forward
    try:
        response = forward(name, method, url, headers=headers, body=body, put=put, timeout=seconds)
    except ForwardFailed as e:
        raise SendFailed(str(e), e.code) from None
    data = bytearray()
    try:
        for chunk in response.iter_bytes():
            data.extend(chunk)
            if len(data) > limit:
                raise SendFailed("The answer is larger than the framework reads.")
    except ForwardFailed as e:
        raise SendFailed(str(e), e.code) from None
    finally:
        response.close()
    return Sent(response.status, {k.lower(): v for k, v in response.headers}, bytes(data))


__all__ = ["DEFAULT_LIMIT", "SendFailed", "Sent", "in_service", "send", "stored"]
