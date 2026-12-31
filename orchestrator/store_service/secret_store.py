#!/usr/bin/env python3
"""
Each person's vault in the store service `llmcf-store`, part (3a) of step 3 of the account llmcf (docs/DESIGN.md,
Secrets, sign-in and accounts; decision round 159): the secrets are kept in the service and never leave it over the
protocol.

The vault is the framework's one credential vault (Core/secrets_manager.SecretsManager, format v3), in the person's
folder in the service's data (`secrets.store`, written 0600 by the service), with the service's own protection of its
key (vault_key.SERVICE_MODE; the key in store_service/service_key.py, outside every person's folder). Requests:

- `secrets.status`: {protection, count, problem}: the protection ("service"), how many secrets are stored, and why
  the vault cannot be used ("" when it can). Never a name's value.
- `secrets.list`: {secrets: [{name, hosts, tag}]}: the stored names, each with the hosts it was stored for (empty when
  none were given) and a tag that changes with the value (part 3e-2: HMAC-SHA256 of the name and the value under a key
  the service draws at its start and never gives out, so a changed key is noticed without the value, e.g. by the
  balance check of Core/account_balance.py; it says nothing of the value and is new after each start of the service).
  Never a value.
- `secrets.set` {name, value, hosts?, actor}: stores a value under a name. `hosts` binds the secret to the hosts it
  may be sent to (decision round 159: the host at the time of storing; a changed host needs the secret again), each
  a lowercase host name with an optional port, at most MAX_HOSTS; without `hosts` an earlier binding of the name is
  dropped.
- `secrets.set_record` {name, record, hosts?, actor}: a sign-in record under `cred/<provider>/<method>[@<origin>]`
  (SecretsManager.set_record's rules), with the same binding.
- `secrets.delete` {name, actor}: removes a secret and its binding; {deleted}: whether it was there.
- `secrets.move_state`, `move_begin`, `move_part`, `move_finish`: the move of the person's own vault into the
  service (part 3e-1, vault_move.py), with its checks and the marker.
- `secrets.handout` {name, use, actor}: {value, found}: the one request that returns a value, for the named
  exceptions only (part 3d; Core/secret_entries.HANDOUTS: an ACP agent's keys `acp/<agent>/<VARIABLE>` for its
  environment, the doorbell's `mqtt_password` for its broker). A name outside its use's rule is refused, and so is a
  secret bound to hosts: it was stored for the forwarder and leaves the service only through it. Every handout is
  recorded as an entry of its own (the name, the use, the caller's process, how it ended; the value never), also one
  of a name that is not stored.

Apart from the handouts, no request returns a value: the forwarder for calls over HTTP (`secrets.http`,
forwarder.py, part 3b) and the service's own cryptography (`secrets.public_keys`, `sign`, `decrypt`, `upload`;
crypto.py, part 3c) are the uses inside the service. Each change is recorded in the person's
AUDIT_FILE (tools/audit.AuditLog, a hash chain) with the caller, the request's actor, the name and the hosts, and how
it ended; a value never.

Until the move of the person's vault (part 3e), the framework keeps its vault in the person's own account; this part
serves the requests only.
"""

import hashlib
import hmac
import json
import logging
import re
import secrets
import threading
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from orchestrator.store_service import protocol
from orchestrator.store_service.channel import Caller
from orchestrator.store_service.folders import folder_name
from orchestrator.utils.said import said_of, say

logger = logging.getLogger("llmcf-store")

OPS = ("secrets.status", "secrets.list", "secrets.set", "secrets.set_record", "secrets.delete", "secrets.http",
       "secrets.public_keys", "secrets.sign", "secrets.decrypt", "secrets.upload", "secrets.handout",
       "secrets.move_state", "secrets.move_begin", "secrets.move_part", "secrets.move_finish")
MOVE_OPS = ("secrets.move_state", "secrets.move_begin", "secrets.move_part", "secrets.move_finish")   # vault_move.py
CRYPTO_OPS = ("secrets.public_keys", "secrets.sign", "secrets.decrypt", "secrets.upload")   # crypto.py, part 3c
CHANGE_OPS = ("secrets.set", "secrets.set_record", "secrets.delete")
VAULT_FILE = "secrets.store"
HOSTS_FILE = "secret-hosts.json"
AUDIT_FILE = "secrets-audit.sqlite"
MAX_HOSTS = 8
MAX_VALUE = 64 * 1024     # as a sign-in record (secrets_manager.MAX_RECORD_BYTES)
E_SECRETS = "secrets"     # the vault cannot be used or refused the change (its reason)
_LABEL = r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?"
HOST = re.compile(rf"{_LABEL}(?:\.{_LABEL})*(?::[0-9]{{1,5}})?")


class BadRequest(Exception):
    """A request whose fields the service does not take (answered as refused, with the reason)."""


class VaultFailed(Exception):
    """The vault cannot be used or did not take the change (its reason; never a value)."""


def check_hosts(value: Any) -> List[str]:
    """The hosts a secret is bound to, checked (BadRequest names what is wrong): lowercase host names with an optional
    port, at most MAX_HOSTS, each once, in the given order."""
    if value is None:
        return []
    if not isinstance(value, list) or len(value) > MAX_HOSTS:
        raise BadRequest(f"hosts must be a list of at most {MAX_HOSTS} host names")
    hosts: List[str] = []
    for host in value:
        if not isinstance(host, str) or len(host) > 260 or not HOST.fullmatch(host):
            raise BadRequest("a host is a lowercase host name with an optional port (example.org or example.org:8443)")
        port = host.rpartition(":")[2] if ":" in host else ""
        if port and not 0 < int(port) < 65536:
            raise BadRequest("a host's port lies between 1 and 65535")
        if host not in hosts:
            hosts.append(host)
    return hosts


def _text(request: Dict[str, Any], key: str, limit: int) -> str:
    value = request.get(key)
    if not isinstance(value, str) or not value or len(value) > limit:
        raise BadRequest(f"{key} must be a text of 1 to {limit} characters")
    return value


class _Vault:
    """One person's vault, its bindings and its record of changes."""

    def __init__(self, folder: Path, manager: Any):
        self.folder = Path(folder)
        self.manager = manager
        self.lock = threading.Lock()
        self._audit: Any = None

    def audit(self) -> Any:
        if self._audit is None:
            from orchestrator.tools.audit import AuditLog
            self._audit = AuditLog(self.folder / AUDIT_FILE)
        return self._audit

    def hosts(self) -> Dict[str, List[str]]:
        try:
            data = json.loads((self.folder / HOSTS_FILE).read_text(encoding="utf-8"))
        except FileNotFoundError:
            return {}
        except (OSError, ValueError) as e:
            raise VaultFailed(say("storesvc.hosts_unread", error=type(e).__name__)) from None
        if not isinstance(data, dict):
            return {}
        return {str(k): [str(h) for h in v] for k, v in data.items() if isinstance(v, list)}

    def save_hosts(self, hosts: Dict[str, List[str]]) -> None:
        from orchestrator.utils.atomic import write_private
        path = self.folder / HOSTS_FILE
        if not hosts:
            try:
                path.unlink()
            except FileNotFoundError:
                pass
            return
        try:
            write_private(path, json.dumps(hosts, indent=2, sort_keys=True) + "\n")
        except OSError as e:
            raise VaultFailed(say("storesvc.hosts_unwritten", error=type(e).__name__)) from None


class SecretHost:
    """The vaults of the persons the service serves (module text). `key_wrap` (protect, unprotect) is for the tests;
    the service uses its own (service_key.ServiceKeyHolder)."""

    def __init__(self, data_root: Path, *, key_wrap: Optional[Dict[str, Any]] = None, forwarder: Any = None):
        self.data_root = Path(data_root)
        self._key_wrap = dict(key_wrap or {})
        self._forwarder = forwarder   # forwarder.Forwarder, made at the first `secrets.http` (part 3b)
        self._key_room: Any = None    # crypto.KeyRoom, made at the first use of the person's keys (part 3c)
        from orchestrator.store_service.vault_move import VaultMoves
        self.moves = VaultMoves()     # the moves of the persons' own vaults into the service (part 3e-1)
        self._vaults: Dict[str, _Vault] = {}
        self._lock = threading.Lock()
        self._tag_key = secrets.token_bytes(32)   # the tags of `secrets.list`; never leaves the service

    def _vault(self, caller: Caller, folder: Path) -> _Vault:
        from orchestrator.Core.secrets_manager import SecretsManager
        from orchestrator.store_service.service_key import ServiceKeyHolder
        key = str(folder)
        with self._lock:
            known = self._vaults.get(key)
            if known is None:
                holder = ServiceKeyHolder.for_person(self.data_root, folder_name(caller), **self._key_wrap)
                manager = SecretsManager(Path(folder), key_holder=holder)
                if not manager.initialize():
                    error = manager.storage_error
                    raise VaultFailed(said_of(error) if error is not None else say("storesvc.vault_closed"))
                known = self._vaults[key] = _Vault(Path(folder), manager)
            return known

    def own_key(self, caller: Caller, folder: Path) -> Any:
        """The public half of the person's signing key in this vault, None without one (none is made): whether a file of
        Ditto's archive is the person's own."""
        from orchestrator.Core.person_keys import own_public_key
        try:
            return own_public_key(self._vault(caller, folder).manager)
        except VaultFailed:
            return None

    def key_room(self) -> Any:
        with self._lock:
            if self._key_room is None:
                from orchestrator.store_service.crypto import KeyRoom
                from orchestrator.store_service.service_key import keys_folder
                self._key_room = KeyRoom(keys_folder(self.data_root), None)
        room = self._key_room
        room.uses = self.forwarder().uses   # one summary of the uses for every kind of use
        return room

    def forwarder(self) -> Any:
        with self._lock:
            if self._forwarder is None:
                from orchestrator.store_service.forwarder import Forwarder
                self._forwarder = Forwarder()
            return self._forwarder

    def close(self) -> None:
        """Writes the audit's open counts of uses (the service stops)."""
        if self._forwarder is not None:
            self._forwarder.close()

    def handle(self, caller: Caller, folder: Path, request: Dict[str, Any],
               progress: Optional[Callable[..., bool]] = None) -> Dict[str, Any]:
        op = str(request.get("op"))
        try:
            vault = self._vault(caller, folder)
            if op == "secrets.http":
                return self.forwarder().forward(caller, vault, request, progress)
            if op in CRYPTO_OPS:
                return self._crypto(caller, vault, op, request, progress)
            if op == "secrets.status":
                return protocol.answer(protection="service", count=len(vault.manager.list_secrets()), problem="")
            if op == "secrets.list":
                hosts = vault.hosts()
                return protocol.answer(secrets=[{"name": name, "hosts": hosts.get(name, []),
                                                 "tag": self._tag(vault, name)}
                                                for name in vault.manager.list_secrets()])
            if op in CHANGE_OPS:
                return self._change(caller, vault, op, request)
            if op == "secrets.handout":
                return self._handout(caller, vault, request)
            if op in MOVE_OPS:
                return self._move(caller, vault, op, request, progress)
        except BadRequest as e:
            return protocol.failure(protocol.E_REFUSED, said_of(e))
        except VaultFailed as e:
            if op == "secrets.status":
                return protocol.answer(protection="service", count=0, **protocol.why(said_of(e)))
            return protocol.failure(E_SECRETS, said_of(e))
        return protocol.failure(protocol.E_UNKNOWN_OP, f"{protocol.SERVICE_NAME} knows no request {op[:40]!r}")

    def _tag(self, vault: _Vault, name: str) -> str:
        """The tag of `secrets.list` (module text): "" when the value cannot be read."""
        try:
            record = vault.manager.get_record(name)   # a sign-in record: all of it (its renewals included)
            value = json.dumps(record, sort_keys=True) if record is not None else vault.manager.get_secret(name)
        except Exception:  # noqa: BLE001 - an entry that cannot be read has no tag
            return ""
        if value is None:
            return ""
        return hmac.new(self._tag_key, name.encode("utf-8") + b"\0" + str(value).encode("utf-8"),
                        hashlib.sha256).hexdigest()[:32]

    def _crypto(self, caller: Caller, vault: _Vault, op: str, request: Dict[str, Any],
                progress: Optional[Callable[..., bool]]) -> Dict[str, Any]:
        room, person = self.key_room(), folder_name(caller)
        if op == "secrets.public_keys":
            return room.public_keys(caller, vault)
        if op == "secrets.upload":
            return room.upload(person, request)
        if op == "secrets.sign":
            return room.sign(caller, vault, person, request)
        return room.decrypt(caller, vault, person, request, progress)

    def _change(self, caller: Caller, vault: _Vault, op: str, request: Dict[str, Any]) -> Dict[str, Any]:
        """A change of the person's vault, checked before anything changes and recorded however it ended."""
        name = _text(request, "name", 256)
        actor = _text(request, "actor", 32)
        hosts = [] if op == "secrets.delete" else check_hosts(request.get("hosts"))
        arguments = {"name": name, "hosts": hosts, "actor": actor}
        with vault.lock:
            try:
                reply = self._apply(vault, op, name, hosts, request)
            except (BadRequest, VaultFailed) as e:
                self._record(caller, vault, op, arguments, "error", str(e))
                raise
            self._record(caller, vault, op, arguments, "ok", "")
            return reply

    def _move(self, caller: Caller, vault: _Vault, op: str, request: Dict[str, Any],
              progress: Optional[Callable[..., bool]]) -> Dict[str, Any]:
        from orchestrator.store_service.vault_move import MoveFailed
        person = folder_name(caller)
        try:
            if op == "secrets.move_state":
                return self.moves.state(person, vault.folder)
            if op == "secrets.move_begin":
                return self.moves.begin(person, vault.folder, request)
            if op == "secrets.move_part":
                return self.moves.part(person, request)
            return self.moves.finish(person, vault, request,
                                     lambda o, a, outcome, detail: self._record(caller, vault, o, a, outcome, detail),
                                     progress)
        except MoveFailed as e:
            return protocol.failure(e.code, said_of(e))

    def _handout(self, caller: Caller, vault: _Vault, request: Dict[str, Any]) -> Dict[str, Any]:
        """A secret handed out for one named use (module text), recorded however it ended."""
        from orchestrator.Core.secret_entries import HANDOUTS, handout_allowed
        name = _text(request, "name", 256)
        use = _text(request, "use", 32)
        arguments = {"name": name, "use": use, "actor": _text(request, "actor", 32),
                     "pid": int(getattr(caller, "pid", 0) or 0)}
        op = "secrets.handout"
        if use not in HANDOUTS:
            self._record(caller, vault, op, arguments, "denied", "no such use")
            raise BadRequest(f"use must be one of {', '.join(sorted(HANDOUTS))}")
        if not handout_allowed(use, name):
            self._record(caller, vault, op, arguments, "denied", "the name is not one this use hands out")
            raise BadRequest(f"the secret {name!r} is not handed out for {use}")
        with vault.lock:
            if vault.hosts().get(name):
                self._record(caller, vault, op, arguments, "denied", "bound to hosts")
                raise BadRequest(f"the secret {name!r} is bound to hosts and leaves the service only through its "
                                 "forwarder")
            try:
                value = vault.manager.get_secret(name)
            except Exception as e:  # noqa: BLE001 - a vault that cannot be read: its reason, never a value
                self._record(caller, vault, op, arguments, "error", type(e).__name__)
                raise VaultFailed(say("storesvc.secret_unread")) from None
            found = isinstance(value, str) and bool(value)
            self._record(caller, vault, op, arguments, "ok", "" if found else "not stored")
        return protocol.answer(value=value if found else "", found=found)

    @staticmethod
    def _apply(vault: _Vault, op: str, name: str, hosts: List[str], request: Dict[str, Any]) -> Dict[str, Any]:
        bindings = vault.hosts()
        if op == "secrets.delete":
            known = name in vault.manager.list_secrets()
            if known and not vault.manager.delete_secret(name):
                raise VaultFailed(say("storesvc.vault_unchanged"))
            if bindings.pop(name, None) is not None:
                vault.save_hosts(bindings)
            return protocol.answer(deleted=known)
        if op == "secrets.set":
            value = request.get("value")
            if not isinstance(value, str) or not value or len(value) > MAX_VALUE:
                raise BadRequest(f"value must be a text of 1 to {MAX_VALUE} characters")
            stored = vault.manager.set_secret(name, value)
        else:
            record = request.get("record")
            if not isinstance(record, dict):
                raise BadRequest("record must be an object")
            stored = vault.manager.set_record(name, record)
        if not stored:
            raise VaultFailed(say("storesvc.vault_refused"))
        if hosts:
            bindings[name] = hosts
        else:
            bindings.pop(name, None)
        vault.save_hosts(bindings)
        return protocol.answer(stored=True, hosts=hosts)

    @staticmethod
    def _record(caller: Caller, vault: _Vault, op: str, arguments: Dict[str, Any], outcome: str, detail: str) -> None:
        try:
            vault.audit().record(caller.name, op, "secrets", "person", outcome, arguments=arguments, detail=detail)
        except Exception as e:  # noqa: BLE001 - the change stands; a record that cannot be written is logged
            logger.warning(f"The record of {op} for {caller.name} could not be written ({type(e).__name__}).")


__all__ = ["AUDIT_FILE", "BadRequest", "CHANGE_OPS", "E_SECRETS", "HOSTS_FILE", "MAX_HOSTS", "MAX_VALUE", "OPS",
           "SecretHost", "VAULT_FILE", "VaultFailed", "check_hosts"]
