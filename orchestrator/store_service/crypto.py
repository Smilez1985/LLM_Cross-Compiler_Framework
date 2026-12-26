#!/usr/bin/env python3
"""
The cryptography of the store service `llmcf-store`: the person's own keys are used inside the service, and only their
public halves leave it (part (3c) of step 3 of the account llmcf, docs/DESIGN.md, Secrets, sign-in and accounts;
decision round 159).

The keys are the framework's own (Core/community_pack.UserKeys: the Ed25519 key that signs the person's packs, the
runtimes and packages sent to boards and the model archives; the age identity that receives packs encrypted to the
person), kept in the person's vault in the service (secret_store.py) and made there on first use under the same rules
as before: a stored key that cannot be read or is damaged is never replaced by a new one.

Requests (none returns a private key):

- `secrets.public_keys`: {key_id, signing_public, age_recipient}: the key id, the signing key's public text
  (`ed25519:<base64>`) and the age recipient (`age1...`).
- `secrets.sign` {data} or {staged: {size, sha256}}: {signature, key_id}: the Ed25519 signature (base64) of the bytes,
  given in the request (at most INLINE bytes, base64) or uploaded before in parts.
- `secrets.decrypt` {data} or {staged: {size, sha256}}: the age payload of a pack encrypted to the person's key (its
  sender's signature checked by the person's process first, Core/community_pack.decrypt_pack), decrypted in the
  service; the plain bytes stream back as progress frames {chunk} of at most CHUNK bytes, the answer is {bytes,
  sha256}. A payload encrypted to a passphrase is opened by the person's process itself (no secret of the vault is
  needed for it).
- `secrets.upload` {offset, data, size?}: a part of at most UPLOAD_PART bytes of what is to be signed or decrypted, in
  order (offset 0 starts it again, with the whole size), into the service's own staging folder (`.secrets/staging`
  under the data root, 0700, one file per person); at most MAX_STAGED bytes. `secrets.sign` and `secrets.decrypt` take
  the staged bytes only when their size and sha256 match, and remove them.

Each signature and each decryption is a use of its key, in the summary of the uses (forwarder.UseRecord: the first use
of a key by a process is an entry of its own, then a count per hour); a key made on first use is a change and an entry
of its own. Never a key, the data or the plain text.
"""

import base64
import binascii
import os
import threading
from pathlib import Path
from typing import Any, Callable, Dict, Optional

from orchestrator.store_service import protocol
from orchestrator.store_service.secret_store import BadRequest, VaultFailed

OPS = ("secrets.public_keys", "secrets.sign", "secrets.decrypt", "secrets.upload")
SIGNING_SECRET = "community_signing_key"
AGE_SECRET = "community_age_identity"
INLINE = 16 * 1024 * 1024                 # bytes given in the request itself (base64 in protocol 2's long message)
UPLOAD_PART = 512 * 1024                  # bytes of one `secrets.upload` (as the move's parts)
MAX_STAGED = 513 * 1024 * 1024            # a pack's limit with age's own overhead (community_pack._MAX_ENCRYPTED)
CHUNK = 192 * 1024
STAGING = "staging"
E_CRYPTO = "crypto"                       # a key that cannot be used, or data it does not open (the reason)


class _Gone(Exception):
    """The caller went away while the plain bytes streamed back."""


def staging_folder(keys_folder: Path) -> Path:
    folder = Path(keys_folder) / STAGING
    folder.mkdir(mode=0o700, exist_ok=True)
    if os.name != "nt":
        os.chmod(folder, 0o700)
    return folder


def _decode(value: Any, limit: int, name: str) -> bytes:
    if not isinstance(value, str) or len(value) > (limit // 3 + 1) * 4:
        raise BadRequest(f"{name} must be base64 of at most {limit} bytes")
    try:
        return base64.b64decode(value, validate=True)
    except (binascii.Error, ValueError):
        raise BadRequest(f"{name} must be base64") from None


class KeyRoom:
    """The person's keys in the service and their staged data (module text). `staged_path(caller_folder_name)` is
    the staging file of one person; `uses` is the forwarder's summary of the uses."""

    def __init__(self, keys_folder: Path, uses: Any):
        self.keys_folder = Path(keys_folder)
        self.uses = uses
        self._locks: Dict[str, threading.Lock] = {}
        self._guard = threading.Lock()

    def _lock(self, person: str) -> threading.Lock:
        with self._guard:
            return self._locks.setdefault(person, threading.Lock())

    def _staged(self, person: str) -> Path:
        return staging_folder(self.keys_folder) / f"{person}.part"

    # --- the keys ---------------------------------------------------------------------------------------------

    @staticmethod
    def _keys(vault: Any) -> Any:
        """UserKeys over the person's vault in the service (it makes a key on first use)."""
        from orchestrator.Core.community_pack import UserKeys
        return UserKeys(vault.manager)

    @staticmethod
    def _record_made(vault: Any, who: str, before: set) -> None:
        """A key made since `before` (the vault's names then) is a change, recorded as its own entry."""
        from orchestrator.store_service.forwarder import _write
        now = set(vault.manager.list_secrets())
        for name in (SIGNING_SECRET, AGE_SECRET):
            if name in now and name not in before:
                _write(vault.audit(), who, "secrets.key_made", {"name": name}, "ok", "made on first use")

    def _use(self, vault: Any, who: str, name: str, pid: int, what: str) -> None:
        self.uses.used(str(vault.folder), vault.audit(), who, name, pid, what)

    @staticmethod
    def _pack_error(e: Exception) -> VaultFailed:
        return VaultFailed(str(e))

    def public_keys(self, caller: Any, vault: Any) -> Dict[str, Any]:
        from orchestrator.Core.community_pack import PackError, key_id, public_key_text
        before, keys = set(vault.manager.list_secrets()), self._keys(vault)
        try:
            public = keys.signing_key().public_key()
            recipient = str(keys.age_identity().to_public())
        except PackError as e:
            raise self._pack_error(e) from None
        finally:
            self._record_made(vault, caller.name, before)
        return protocol.answer(key_id=key_id(public), signing_public=public_key_text(public), age_recipient=recipient)

    # --- staged data ------------------------------------------------------------------------------------------

    def upload(self, person: str, request: Dict[str, Any]) -> Dict[str, Any]:
        offset = request.get("offset")
        if isinstance(offset, bool) or not isinstance(offset, int) or not 0 <= offset <= MAX_STAGED:
            raise BadRequest("offset must be a byte position")
        chunk = _decode(request.get("data"), UPLOAD_PART, "data")
        path = self._staged(person)
        with self._lock(person):
            if offset == 0:
                size = request.get("size")
                if isinstance(size, bool) or not isinstance(size, int) or not 0 < size <= MAX_STAGED:
                    raise BadRequest(f"size must be the whole size, at most {MAX_STAGED} bytes")
                self._room(size)
                path.unlink(missing_ok=True)
                with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0),
                                       0o600), "wb") as f:
                    f.write(chunk)
                return protocol.answer(staged=len(chunk))
            if not path.is_file():
                raise VaultFailed("no upload has begun; start it at offset 0")
            staged = path.stat().st_size
            if offset != staged:
                raise VaultFailed(f"the upload holds {staged} bytes, not {offset}; go on from {staged}")
            if staged + len(chunk) > MAX_STAGED:
                raise VaultFailed(f"the upload is larger than {MAX_STAGED} bytes")
            with open(path, "ab") as f:
                f.write(chunk)
            return protocol.answer(staged=staged + len(chunk))

    def _room(self, size: int) -> None:
        import shutil
        try:
            free = shutil.disk_usage(self.keys_folder).free
        except OSError:
            return
        if free < size * 2 + 64 * 1024 * 1024:
            raise VaultFailed("the service has not enough disk space for this upload")

    def _take(self, person: str, request: Dict[str, Any]) -> Path:
        """The staged file when its size and sha256 are the ones named, else VaultFailed (it stays for a retry)."""
        staged = request.get("staged")
        if not isinstance(staged, dict):
            raise BadRequest("staged must be {size, sha256}")
        size, digest = staged.get("size"), staged.get("sha256")
        if isinstance(size, bool) or not isinstance(size, int) or not isinstance(digest, str) or len(digest) != 64:
            raise BadRequest("staged must be {size, sha256}")
        path = self._staged(person)
        if not path.is_file() or path.stat().st_size != size:
            raise VaultFailed("the staged upload is not complete")
        from orchestrator.utils.helpers import sha256_file
        if sha256_file(path) != digest.lower():
                raise VaultFailed("the staged upload does not match its sha256; upload it again")
        return path

    @staticmethod
    def _drop(path: Path) -> None:
        try:
            path.unlink()
        except FileNotFoundError:
            pass

    # --- signing and decrypting -------------------------------------------------------------------------------

    def sign(self, caller: Any, vault: Any, person: str, request: Dict[str, Any]) -> Dict[str, Any]:
        from orchestrator.Core.community_pack import PackError, key_id
        with self._lock(person):
            path: Optional[Path] = None
            if "staged" in request:
                path = self._take(person, request)
                data = path.read_bytes()
            else:
                data = _decode(request.get("data"), INLINE, "data")
            before, keys = set(vault.manager.list_secrets()), self._keys(vault)
            try:
                private = keys.signing_key()
                signature = private.sign(data)
            except PackError as e:
                raise self._pack_error(e) from None
            finally:
                self._record_made(vault, caller.name, before)
            if path is not None:
                self._drop(path)
        self._use(vault, caller.name, SIGNING_SECRET, int(getattr(caller, "pid", 0) or 0), "sign")
        return protocol.answer(signature=base64.b64encode(signature).decode("ascii"),
                               key_id=key_id(private.public_key()))

    def decrypt(self, caller: Any, vault: Any, person: str, request: Dict[str, Any],
                progress: Optional[Callable[..., bool]]) -> Dict[str, Any]:
        import pyrage

        from orchestrator.Core.community_pack import PackError
        with self._lock(person):
            staged = self._take(person, request) if "staged" in request else None
            source = staged
            if source is None:
                source = self._staged(person).with_suffix(".inline")
                data = _decode(request.get("data"), INLINE, "data")
                source.unlink(missing_ok=True)
                with os.fdopen(os.open(source, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0),
                                       0o600), "wb") as f:
                    f.write(data)
            plain = source.with_suffix(".plain")
            before, keys = set(vault.manager.list_secrets()), self._keys(vault)
            try:
                try:
                    identity = keys.age_identity()
                except PackError as e:
                    raise self._pack_error(e) from None
                finally:
                    self._record_made(vault, caller.name, before)
                try:
                    pyrage.decrypt_file(str(source), str(plain), [identity])
                except pyrage.DecryptError:
                    raise VaultFailed("this pack is not encrypted to your key") from None
                self._use(vault, caller.name, AGE_SECRET, int(getattr(caller, "pid", 0) or 0), "decrypt")
                from orchestrator.utils.helpers import hash_stream

                def send(data: bytes) -> None:
                    if progress is not None and progress(chunk=base64.b64encode(data).decode("ascii")) is False:
                        raise _Gone()
                try:
                    with open(plain, "rb") as f:
                        digest = hash_stream(iter(lambda: f.read(CHUNK), b""), sink=send)
                except _Gone:
                    return protocol.failure(E_CRYPTO, "the caller went away")
                return protocol.answer(bytes=plain.stat().st_size, sha256=digest)
            finally:
                self._drop(plain)
                self._drop(source)


__all__ = ["AGE_SECRET", "CHUNK", "E_CRYPTO", "INLINE", "KeyRoom", "MAX_STAGED", "OPS", "SIGNING_SECRET",
           "UPLOAD_PART", "staging_folder"]
