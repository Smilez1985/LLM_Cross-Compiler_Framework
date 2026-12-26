#!/usr/bin/env python3
"""
The person's own keys in the store service `llmcf-store`, seen from the framework (part (3c) of step 3 of the account
llmcf, docs/DESIGN.md, Secrets, sign-in and accounts; decision round 159; the service's side: crypto.py).

`ServiceKeys` has what Core/community_pack.UserKeys gives the framework, with the private keys kept in the service:
`signing_key()` is a ServiceSigningKey whose `sign(data)` the service answers and whose `public_key()` is the real
public key (so _sign, sshsig_sign, BoardSigner and sign_model_archive work on it unchanged); `export_public()` is the
same text as before; `decrypt(age)` opens the age payload of a pack encrypted to the person (community_pack.decrypt_pack
takes it as its `opener`, after it checked the sender's signature). Data larger than INLINE goes up in parts first.

Until the move of the person's vault (part 3e) the framework uses its keys in its own vault; nothing switches to these
before that.
"""

import base64
import hashlib
from typing import Any, Callable, Dict, Optional

from orchestrator.store_service import client
from orchestrator.store_service.channel import ChannelError, StoreUnavailable

INLINE = 16 * 1024 * 1024        # crypto.INLINE: given in the request itself
UPLOAD_PART = 512 * 1024         # crypto.UPLOAD_PART

Call = Callable[..., Dict[str, Any]]


class KeysUnavailable(Exception):
    """The service did not use the key (`code`: its error code, "" when it was not reached), with the reason."""

    def __init__(self, message: str, code: str = ""):
        super().__init__(message)
        self.code = code


def _ask(call: Call, op: str, **fields: Any) -> Dict[str, Any]:
    try:
        return call(op, **fields)
    except client.StoreRefused as e:
        raise KeysUnavailable(str(e), e.code) from None
    except (StoreUnavailable, ChannelError) as e:
        raise KeysUnavailable(str(e)) from None


def _given(call: Call, data: bytes, **extra: Any) -> Dict[str, Any]:
    """The fields that hand `data` to the service: in the request itself, or uploaded before in parts."""
    if len(data) <= INLINE:
        return {"data": base64.b64encode(data).decode("ascii"), **extra}
    for offset in range(0, len(data), UPLOAD_PART):
        part = base64.b64encode(data[offset:offset + UPLOAD_PART]).decode("ascii")
        fields: Dict[str, Any] = {"offset": offset, "data": part}
        if offset == 0:
            fields["size"] = len(data)
        _ask(call, "secrets.upload", **fields)
    return {"staged": {"size": len(data), "sha256": hashlib.sha256(data).hexdigest()}, **extra}


class ServiceSigningKey:
    """The person's Ed25519 key in the service: `sign` and `public_key` as cryptography's Ed25519PrivateKey has
    them; the private bytes never come here."""

    def __init__(self, call: Call, public: Any):
        self._call = call
        self._public = public

    def public_key(self) -> Any:
        return self._public

    def sign(self, data: bytes) -> bytes:
        reply = _ask(self._call, "secrets.sign", **_given(self._call, bytes(data)))
        signature = base64.b64decode(str(reply.get("signature") or ""))
        self._public.verify(signature, bytes(data))   # the service signed with the key it named, and these bytes
        return signature

    def private_bytes_raw(self) -> bytes:
        raise KeysUnavailable("The signing key is kept in the store service llmcf-store and never leaves it.")


class ServiceKeys:
    """The person's keys in the service (module text); `call` is client.call (the tests give their own)."""

    def __init__(self, *, call: Optional[Call] = None):
        self._call: Call = call or client.call
        self._public: Optional[Dict[str, Any]] = None

    def public(self) -> Dict[str, Any]:
        """{key_id, signing_public, age_recipient} (the keys are made in the service on first use)."""
        if self._public is None:
            self._public = _ask(self._call, "secrets.public_keys")
        return self._public

    def signing_key(self) -> ServiceSigningKey:
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

        from orchestrator.Core.community_pack import _b64d, key_id
        known = self.public()
        text = str(known.get("signing_public") or "")
        if not text.startswith("ed25519:"):
            raise KeysUnavailable("The store service named no signing key.")
        public = Ed25519PublicKey.from_public_bytes(_b64d(text[len("ed25519:"):], 32))
        if key_id(public) != known.get("key_id"):
            raise KeysUnavailable("The store service named a signing key that does not match its key id.")
        return ServiceSigningKey(self._call, public)

    def age_recipient(self) -> str:
        return str(self.public().get("age_recipient") or "")

    def export_public(self) -> str:
        """The public keys as text to give to others, as UserKeys.export_public writes them."""
        from orchestrator.Core.community_pack import public_keys_export
        return public_keys_export(self.signing_key().public_key(), self.age_recipient())

    def decrypt(self, age: bytes) -> bytes:
        """The plain bytes of an age payload encrypted to the person's key (community_pack.PackError when the
        service cannot open it, in the words decrypt_pack uses)."""
        from orchestrator.Core.community_pack import PackError
        chunks: list = []
        try:
            reply = _ask(self._call, "secrets.decrypt", on_progress=lambda frame: chunks.append(
                base64.b64decode(frame["chunk"])) if "chunk" in frame else None, **_given(self._call, bytes(age)))
        except KeysUnavailable as e:
            raise PackError(f"The pack cannot be opened: {e}") from None
        plain = b"".join(chunks)
        if len(plain) != reply.get("bytes") or hashlib.sha256(plain).hexdigest() != reply.get("sha256"):
            raise PackError("The pack's decrypted bytes did not arrive whole; try again.")
        return plain


__all__ = ["KeysUnavailable", "ServiceKeys", "ServiceSigningKey"]
