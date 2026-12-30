#!/usr/bin/env python3
"""
The forwarder of the store service `llmcf-store`: a call over HTTP that needs a secret is sent by the service, which
adds the secret, so the secret never reaches the person's process (part (3b) of step 3 of the account llmcf,
docs/DESIGN.md, Secrets, sign-in and accounts; decision round 159).

`secrets.http` {secret, method, url, headers?, body?, put?, seconds?}:

- `secret`: the name in the person's vault (secret_store.py); a sign-in record `cred/<provider>/<method>` gives its
  key (`api_key`) or its access token (`oauth`, renewed here before it runs out, through the vendor's refresher of
  llm/auth: TokenProvider, with the same cross-process lock and the new record stored before it is used). Records that
  need each request signed (`aws_static`, `google_sa`) are refused: no provider of the framework signs in with them
  yet, and their signing comes into the service with the provider that needs it (decided in part 3c).
- `url`: http or https, without user or fragment. Its host and port must be one the secret was bound to when it was
  stored (decision round 159: the host at the time of storing); a binding without a port stands for the scheme's own
  port. A secret stored without hosts is never sent.
- `put`: where the secret goes: {"header": name, "prefix": text} (default Authorization with "Bearer ") or
  {"query": name}. The caller's own headers may not name that header, nor the connection's own (Host, Content-Length,
  Transfer-Encoding, Connection, the proxy's).
- `body`: the request's body, base64, at most MAX_BODY bytes.
- `seconds`: the time limit for the connection and for each read from the host (DEFAULT_TIMEOUT, at most
  MAX_TIMEOUT).

The connection goes only to the addresses checked when it is opened (security/http.vetted_session: a DNS answer that
changes after the check cannot move it): never a link-local address (cloud metadata services), a multicast, reserved
or unspecified one; over plain http only an address on this computer or in the own network, so a secret never crosses
the internet unencrypted. TLS is checked against the host name. A redirect is never followed (it could lead the
secret elsewhere): its answer goes back as it is, and the caller asks again, for a host the secret is bound to.

The answer streams back as progress frames: first {head: {status, reason, headers}}, then {chunk: base64} of at most
CHUNK bytes each; the last frame is the answer {status, bytes}. The secret's value is taken out of the answer's headers
and body (replaced by REDACTED), so a host that echoes the request cannot hand it to the person's process. A caller
that goes away stops the transfer.

The audit (decision round 159, a summary): the first use of a secret by a process is an entry of its own in the
person's record of the secrets (secret_store.AUDIT_FILE), then the uses of that hour are counted and written as one
entry when the hour is over (or when the service stops); a refused request and a renewal of a sign-in are entries of
their own. Never a value, a header's content or a body.
"""

import base64
import binascii
import ipaddress
import re
import socket
import threading
import time
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from orchestrator.store_service import protocol
from orchestrator.store_service.secret_store import HOST, BadRequest, VaultFailed
from orchestrator.utils.said import said_of, say

OP = "secrets.http"
METHODS = ("GET", "HEAD", "POST", "PUT", "PATCH", "DELETE")
MAX_BODY = 32 * 1024 * 1024          # the request's body; the long message of protocol 2 carries it base64
CHUNK = 192 * 1024                   # bytes of the answer per progress frame (base64 fits one frame)
DEFAULT_TIMEOUT = 60.0
MAX_TIMEOUT = 600.0
REDACTED = b"[REDACTED]"
E_FORWARD = "forward"                # the host could not be reached, or answered nothing (the kind only)
CONNECTION_HEADERS = frozenset(("host", "content-length", "transfer-encoding", "connection", "keep-alive", "te",
                                "trailer", "upgrade", "proxy-authorization", "proxy-connection", "expect"))
HEADER_NAME = re.compile(r"[A-Za-z0-9!#$%&'*+.^_`|~-]{1,64}")
DEFAULT_PORTS = {"http": 80, "https": 443}
# Cloud metadata services that are not link-local (AWS's IPv6 address lies in the unique-local range).
METADATA_ADDRESSES = frozenset((ipaddress.ip_address("fd00:ec2::254"),))
SIGNED_KINDS = ("aws_static", "google_sa")
# Not passed back: the body comes decoded (gzip, deflate) and with the secret taken out, so its length and encoding
# are the service's, and the connection's own headers are its own.
ANSWER_DROPPED = frozenset(("content-length", "content-encoding", "transfer-encoding", "connection", "keep-alive"))

Resolver = Callable[[str, int], List[str]]
SessionFactory = Callable[[Callable[[str, int], Sequence[str]]], Any]


def _system_addresses(host: str, port: int) -> List[str]:
    infos = socket.getaddrinfo(host, port, proto=socket.IPPROTO_TCP)
    return [str(info[4][0]).split("%")[0] for info in infos]


def _local(address: Any) -> bool:
    return address.is_loopback or address.is_private


def vet_addresses(addresses: Sequence[str], host: str, scheme: str) -> List[str]:
    """The addresses a secret may be sent to (module text); PermissionError names why not."""
    if not addresses:
        raise PermissionError(say("storesvc.host_no_address", host=host))
    for text in addresses:
        address = ipaddress.ip_address(text)
        if isinstance(address, ipaddress.IPv6Address) and address.ipv4_mapped:
            address = address.ipv4_mapped
        reserved = address.is_reserved and not address.is_loopback   # ::1 lies in IPv6's reserved ::/8
        if (address.is_link_local or address.is_multicast or address.is_unspecified or reserved
                or address in METADATA_ADDRESSES):
            raise PermissionError(say("storesvc.host_refused", host=host, address=text))
        if scheme == "http" and not _local(address):
            raise PermissionError(say("storesvc.host_https", host=host, address=text))
    return list(addresses)


def target(url: Any) -> Tuple[str, str, int]:
    """(scheme, host, port) of a URL the forwarder takes; BadRequest names what is wrong."""
    if not isinstance(url, str) or not url or len(url) > 8192:
        raise BadRequest("url must be a text of 1 to 8192 characters")
    try:
        parts = urlsplit(url)
        port = parts.port
    except ValueError:
        raise BadRequest("url is no URL") from None
    scheme = parts.scheme.lower()
    if scheme not in DEFAULT_PORTS:
        raise BadRequest("url must be http or https")
    if parts.username is not None or parts.password is not None or parts.fragment:
        raise BadRequest("url must carry no user, password or fragment")
    host = (parts.hostname or "").lower()
    if not HOST.fullmatch(host):
        raise BadRequest("url's host must be a host name (as the secret was bound to)")
    return scheme, host, port or DEFAULT_PORTS[scheme]


def bound(hosts: Sequence[str], scheme: str, host: str, port: int) -> bool:
    """Whether a secret bound to `hosts` may go to host:port (a binding without a port: the scheme's own port)."""
    for entry in hosts:
        name, _, number = entry.partition(":")
        if name == host and (int(number) if number else DEFAULT_PORTS[scheme]) == port:
            return True
    return False


def placement(value: Any) -> Tuple[str, str, str]:
    """("header", name, prefix) or ("query", name, ""); BadRequest names what is wrong."""
    if value is None:
        return "header", "Authorization", "Bearer "
    if not isinstance(value, dict) or len(value) > 2:
        raise BadRequest("put must be {header, prefix} or {query}")
    if "query" in value:
        name = value.get("query")
        if len(value) != 1 or not isinstance(name, str) or not HEADER_NAME.fullmatch(name):
            raise BadRequest("put's query must be a parameter name")
        return "query", name, ""
    name, prefix = value.get("header", "Authorization"), value.get("prefix", "")
    if not isinstance(name, str) or not HEADER_NAME.fullmatch(name) or name.lower() in CONNECTION_HEADERS:
        raise BadRequest("put's header must be a header name the connection does not use itself")
    if not isinstance(prefix, str) or len(prefix) > 32 or not prefix.isprintable():
        raise BadRequest("put's prefix must be a printable text of at most 32 characters")
    return "header", name, prefix


def caller_headers(value: Any, secret_header: str) -> Dict[str, str]:
    if value is None:
        return {}
    if not isinstance(value, dict) or len(value) > 64:
        raise BadRequest("headers must be an object of at most 64 headers")
    headers: Dict[str, str] = {}
    for name, text in value.items():
        if not isinstance(name, str) or not HEADER_NAME.fullmatch(name):
            raise BadRequest("a header's name is no header name")
        if name.lower() in CONNECTION_HEADERS or name.lower() == secret_header.lower():
            raise BadRequest(f"the header {name} is set by the service itself")
        if not isinstance(text, str) or len(text) > 8192 or any(c in text for c in "\r\n\0"):
            raise BadRequest(f"the header {name} must be one line of at most 8192 characters")
        headers[name] = text
    return headers


class Scrubber:
    """Takes a value out of a stream of bytes, also where it falls across two chunks (the last len-1 bytes wait)."""

    def __init__(self, value: bytes):
        self.value = value
        self._held = b""

    def feed(self, data: bytes) -> bytes:
        if not self.value:
            return data
        data = (self._held + data).replace(self.value, REDACTED)
        keep = len(self.value) - 1
        if keep == 0:
            self._held = b""
            return data
        if len(data) <= keep:
            self._held = data
            return b""
        self._held = data[-keep:]
        return data[:-keep]

    def end(self) -> bytes:
        rest, self._held = self._held, b""
        return rest


class UseRecord:
    """The summary of the uses (module text): (secret, process) -> the hour and its count since the first entry."""

    def __init__(self, clock: Callable[[], float] = time.time):
        self._clock = clock
        self._lock = threading.Lock()
        self._uses: Dict[Tuple[str, str, int], List[Any]] = {}   # (folder, name, pid) -> [hour, count, audit, who]

    def used(self, folder: str, audit: Any, who: str, name: str, pid: int, host: str) -> None:
        hour = int(self._clock() // 3600)
        key = (folder, name, pid)
        due: Optional[Tuple[Any, str, int, int]] = None
        first = False
        with self._lock:
            known = self._uses.get(key)
            if known is None:
                self._uses[key] = [hour, 0, audit, who]
                first = True
            elif known[0] != hour:
                if known[1]:
                    due = (known[2], known[3], known[0], known[1])
                self._uses[key] = [hour, 1, audit, who]
            else:
                known[1] += 1
        if first:
            _write(audit, who, "secrets.use", {"name": name, "pid": pid, "host": host}, "ok", "first use")
        if due is not None:
            self._count(due, name, pid)

    def flush(self) -> None:
        """Writes the counts that are still open (the service stops)."""
        with self._lock:
            open_counts = [(key, entry) for key, entry in self._uses.items() if entry[1]]
            self._uses.clear()
        for (_folder, name, pid), (hour, count, audit, who) in open_counts:
            self._count((audit, who, hour, count), name, pid)

    @staticmethod
    def _count(due: Tuple[Any, str, int, int], name: str, pid: int) -> None:
        audit, who, hour, count = due
        start = time.strftime("%Y-%m-%dT%H:00Z", time.gmtime(hour * 3600))
        _write(audit, who, "secrets.use_count", {"name": name, "pid": pid, "hour": start, "count": count}, "ok",
               f"{count} more uses in the hour from {start}")


def _write(audit: Any, who: str, tool: str, arguments: Dict[str, Any], outcome: str, detail: str) -> None:
    import logging
    try:
        audit.record(who, tool, "secrets", "person", outcome, arguments=arguments, detail=detail)
    except Exception as e:  # noqa: BLE001 - a record that cannot be written is logged; the use stands
        logging.getLogger("llmcf-store").warning(f"The record of {tool} could not be written ({type(e).__name__}).")


class Forwarder:
    """Sends a person's calls with their secret (module text). `session_factory` (security/http.vetted_session) and
    `resolver` (the system's) are the tests' to replace; `refreshers` are llm/auth's (resolver.REFRESHERS)."""

    def __init__(self, *, session_factory: Optional[SessionFactory] = None, resolver: Optional[Resolver] = None,
                 refreshers: Optional[Dict[Tuple[str, str], Any]] = None, clock: Callable[[], float] = time.time):
        if session_factory is None:
            from orchestrator.security.http import vetted_session
            session_factory = vetted_session
        self._session_factory = session_factory
        self._resolver = resolver or _system_addresses
        self._refreshers = refreshers
        self.uses = UseRecord(clock)

    def close(self) -> None:
        self.uses.flush()

    # --- the secret --------------------------------------------------------------------------------------------

    def _value(self, vault: Any, name: str, who: str) -> str:
        manager = vault.manager
        if not name.startswith("cred/"):
            value = manager.get_secret(name)
            if not isinstance(value, str) or not value:
                raise VaultFailed(say("storesvc.secret_none", name=name))
            return value
        record = manager.get_record(name)
        if not isinstance(record, dict):
            raise VaultFailed(say("storesvc.signin_none", name=name))
        kind = record.get("kind")
        if kind == "api_key" and isinstance(record.get("secret"), str) and record["secret"]:
            return record["secret"].strip()
        if kind == "oauth":
            return self._token(vault, name, record, who)
        if kind in SIGNED_KINDS:
            raise VaultFailed(say("storesvc.signin_signed", kind=kind))
        raise VaultFailed(say("storesvc.signin_no_key", name=name))

    def _token(self, vault: Any, name: str, record: Dict[str, Any], who: str) -> str:
        """The access token of an OAuth sign-in, renewed first when it runs out (llm/auth/tokens.TokenProvider)."""
        from orchestrator.llm.auth.errors import AuthError
        from orchestrator.llm.auth.store import CredentialStore
        from orchestrator.llm.auth.tokens import TokenProvider
        parts = name.split("/")
        if len(parts) != 3 or "@" in parts[2]:
            raise VaultFailed(say("storesvc.signin_address"))
        provider, method = parts[1], parts[2]
        refreshers = self._refreshers
        if refreshers is None:
            from orchestrator.llm.auth.resolver import REFRESHERS
            refreshers = REFRESHERS
        refresher = refreshers.get((provider, method))
        if refresher is None:
            raise VaultFailed(say("storesvc.signin_renewal", provider=provider, method=method))
        before = record.get("access_token")
        try:
            token = TokenProvider(CredentialStore(vault.manager), provider, method, refresher).get()
        except AuthError as e:
            _write(vault.audit(), who, "secrets.renew", {"name": name}, "error", str(e.code))
            raise VaultFailed(say("storesvc.signin_unusable", provider=provider, method=method, code=e.code)) from None
        if token != before:
            _write(vault.audit(), who, "secrets.renew", {"name": name}, "ok", "renewed")
        return token

    # --- the call ----------------------------------------------------------------------------------------------

    def forward(self, caller: Any, vault: Any, request: Dict[str, Any],
                progress: Optional[Callable[..., bool]]) -> Dict[str, Any]:
        name = request.get("secret")
        if not isinstance(name, str) or not name or len(name) > 256:
            raise BadRequest("secret must be a text of 1 to 256 characters")
        method = request.get("method", "GET")
        if method not in METHODS:
            raise BadRequest(f"method must be one of {', '.join(METHODS)}")
        scheme, host, port = target(request.get("url"))
        where, put_name, prefix = placement(request.get("put"))
        headers = caller_headers(request.get("headers"), put_name if where == "header" else "")
        body = self._body(request.get("body"))
        timeout = request.get("seconds", DEFAULT_TIMEOUT)
        if isinstance(timeout, bool) or not isinstance(timeout, (int, float)) or not 0 < timeout <= MAX_TIMEOUT:
            raise BadRequest(f"seconds must be a time limit of up to {int(MAX_TIMEOUT)} seconds")
        who = caller.name
        pid = int(getattr(caller, "pid", 0) or 0)
        arguments = {"name": name, "method": method, "host": f"{host}:{port}", "pid": pid}
        if name not in vault.manager.list_secrets():
            _write(vault.audit(), who, OP, arguments, "error", "no such secret")
            raise VaultFailed(say("storesvc.secret_none", name=name))
        if not bound(vault.hosts().get(name, []), scheme, host, port):
            _write(vault.audit(), who, OP, arguments, "error", "host not bound")
            raise VaultFailed(say("storesvc.secret_host", name=name, host=host, port=port))
        value = self._value(vault, name, who)
        url = str(request["url"])
        if where == "query":
            parts = urlsplit(url)
            query = [(k, v) for k, v in parse_qsl(parts.query, keep_blank_values=True) if k != put_name]
            url = urlunsplit(parts._replace(query=urlencode(query + [(put_name, value)])))
        else:
            headers[put_name] = prefix + value
        self.uses.used(str(vault.folder), vault.audit(), who, name, pid, f"{host}:{port}")
        return self._send(method, url, headers, body, float(timeout), scheme, value, progress)

    @staticmethod
    def _body(value: Any) -> Optional[bytes]:
        if value is None or value == "":
            return None
        if not isinstance(value, str) or len(value) > (MAX_BODY // 3 + 1) * 4:
            raise BadRequest(f"body must be base64 of at most {MAX_BODY} bytes")
        try:
            return base64.b64decode(value, validate=True)
        except (binascii.Error, ValueError):
            raise BadRequest("body must be base64") from None

    def _send(self, method: str, url: str, headers: Dict[str, str], body: Optional[bytes], timeout: float,
              scheme: str, value: str, progress: Optional[Callable[..., bool]]) -> Dict[str, Any]:
        import requests
        resolver = self._resolver

        def vet(host: str, port: int) -> Sequence[str]:
            return vet_addresses(resolver(host, port), host, scheme)

        secret = value.encode("utf-8")
        session = self._session_factory(vet)
        try:
            try:
                response = session.request(method, url, headers=headers, data=body, timeout=timeout, stream=True,
                                           allow_redirects=False)
            except PermissionError as e:
                return protocol.failure(protocol.E_REFUSED, _told(e, value))
            except requests.RequestException as e:
                cause = _refusal(e)
                if cause is not None:
                    return protocol.failure(protocol.E_REFUSED, _told(cause, value))
                return protocol.failure(E_FORWARD, say("storesvc.forward_unreached", error=type(e).__name__))
            try:
                head = {"status": response.status_code, "reason": _clean(str(response.reason or ""), value),
                        "headers": [[k, _clean(v, value)] for k, v in response.raw.headers.items()
                                    if k.lower() not in ANSWER_DROPPED]}
                if progress is not None and progress(head=head) is False:
                    return protocol.failure(E_FORWARD, "the caller went away")
                scrubber = Scrubber(secret)
                sent = 0
                for data in response.iter_content(CHUNK):
                    out = scrubber.feed(data)
                    if out:
                        sent += len(out)
                        if progress is not None and progress(chunk=base64.b64encode(out).decode("ascii")) is False:
                            return protocol.failure(E_FORWARD, "the caller went away")
                rest = scrubber.end()
                if rest:
                    sent += len(rest)
                    if progress is not None and progress(chunk=base64.b64encode(rest).decode("ascii")) is False:
                        return protocol.failure(E_FORWARD, "the caller went away")
            except requests.RequestException as e:
                return protocol.failure(E_FORWARD, say("storesvc.forward_broke", error=type(e).__name__))
            finally:
                response.close()
            return protocol.answer(status=head["status"], bytes=sent)
        finally:
            session.close()


def _refusal(error: BaseException) -> Optional[PermissionError]:
    """The address check's refusal inside what requests and urllib3 made of it (their causes, contexts, reasons)."""
    seen: set = set()
    pending: List[BaseException] = [error]
    while pending:
        current = pending.pop()
        if id(current) in seen:
            continue
        seen.add(id(current))
        if isinstance(current, PermissionError):
            return current
        for linked in (current.__cause__, current.__context__, getattr(current, "reason", None)):
            if isinstance(linked, BaseException):
                pending.append(linked)
        pending.extend(arg for arg in getattr(current, "args", ()) if isinstance(arg, BaseException))
    return None


def _clean(text: str, value: str) -> str:
    return text.replace(value, REDACTED.decode("ascii")) if value else text


def _told(error: BaseException, value: str) -> str:
    """Why a request was refused, never with the secret's value: a sentence that does not hold it keeps its key."""
    text = said_of(error)
    clean = _clean(str(text), value)
    return text if clean == str(text) else clean


__all__ = ["CHUNK", "DEFAULT_TIMEOUT", "E_FORWARD", "Forwarder", "MAX_BODY", "METHODS", "OP", "REDACTED", "Scrubber",
           "UseRecord", "bound", "placement", "target", "vet_addresses"]
