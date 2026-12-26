"""The cryptography of the store service llmcf-store, part (3c) of step 3 of the account llmcf (docs/DESIGN.md,
Secrets, sign-in and accounts; decision round 159): the person's signing key and age identity are made and used in
the service, only their public halves leave it; what the framework signs with them verifies as before; a pack
encrypted to the person opens in the service; large data goes up in parts, checked by size and sha256; every use is in
the summary of the uses, every key made an entry of its own; a damaged key is never replaced."""

import base64
import json
import os

import pyrage
import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from orchestrator.Core.community_pack import (BoardSigner, PackError, _sign, _verify, decrypt_pack, encrypt_pack,
                                              key_id, sign_model_archive, sshsig_verify, verify_model_archive)
from orchestrator.store_service import client, keys_client, protocol
from orchestrator.store_service.channel import Caller
from orchestrator.store_service.crypto import AGE_SECRET, SIGNING_SECRET, STAGING
from orchestrator.store_service.keys_client import KeysUnavailable, ServiceKeys
from orchestrator.store_service.secret_store import AUDIT_FILE, SecretHost
from orchestrator.store_service.service_key import KEYS_FOLDER

ALICE = Caller("alice", "4242", "uid", pid=4711)


def call_for(host, folder, caller=ALICE, answers=None):
    """client.call against the host in this process, with the progress frames, the way the channel reaches it."""
    folder.mkdir(parents=True, exist_ok=True)

    def call(op, *, address=None, timeout=None, on_progress=None, **fields):
        def progress(**frame):
            if on_progress is not None:
                on_progress(frame)
            return True
        reply = host.handle(caller, folder, protocol.request(op, **fields), progress)
        if answers is not None:
            answers.append(reply)
        if not reply.get("ok"):
            raise client.StoreRefused(str(reply.get("error")), str(reply.get("message")))
        return reply
    return call


@pytest.fixture
def room(tmp_path):
    host = SecretHost(tmp_path / "data")
    answers: list = []
    folder = tmp_path / "data" / "alice"
    keys = ServiceKeys(call=call_for(host, folder, answers=answers))
    yield host, keys, folder, answers
    host.close()


def stored(host, name):
    """A key as the service's vault holds it (only the test looks inside the service)."""
    return next(iter(host._vaults.values())).manager.get_secret(name)


def records(folder):
    from orchestrator.tools.audit import AuditLog
    return [(e["tool"], e["outcome"], e["args_preview"]) for e in
            reversed(AuditLog(folder / AUDIT_FILE).entries(limit=100))]


def test_the_keys_are_made_in_the_service_on_first_use_and_only_their_public_halves_leave_it(room):
    host, keys, folder, answers = room
    public = keys.public()
    assert len(public["key_id"]) == 16 and public["signing_public"].startswith("ed25519:")
    assert public["age_recipient"].startswith("age1")
    made = [r for r in records(folder) if r[0] == "secrets.key_made"]
    assert [json.loads(r[2])["name"] for r in made] == [SIGNING_SECRET, AGE_SECRET]
    ServiceKeys(call=call_for(host, folder, answers=answers)).public()   # asked again: nothing new is made
    assert len([r for r in records(folder) if r[0] == "secrets.key_made"]) == 2
    every_answer = json.dumps(answers)
    assert stored(host, SIGNING_SECRET) not in every_answer and stored(host, AGE_SECRET) not in every_answer
    assert keys.export_public().splitlines()[2:] == [public["age_recipient"], public["signing_public"]]


def test_what_the_service_signs_verifies_with_the_persons_public_key(room):
    _, keys, _, _ = room
    signer = keys.signing_key()
    signature = _sign(b"a pack's manifest", signer)   # the framework's own signing, unchanged
    assert _verify(b"a pack's manifest", signature, [signer.public_key()], None, "pack") == signature.key_id
    archive = sign_model_archive(b"manifest", signer)
    assert verify_model_archive(b"manifest", archive, [signer.public_key()]) == key_id(signer.public_key())
    board = BoardSigner(signer)                       # what boards check (SSHSIG over the sha512)
    sshsig_verify(b"a runtime tarball", board.sign_bytes(b"a runtime tarball"), board.public_key)
    with pytest.raises(KeysUnavailable, match="never leaves it"):
        signer.private_bytes_raw()


def test_data_larger_than_one_request_goes_up_in_parts(room, monkeypatch, tmp_path):
    host, keys, folder, answers = room
    monkeypatch.setattr(keys_client, "INLINE", 1000)
    monkeypatch.setattr(keys_client, "UPLOAD_PART", 700)
    data = os.urandom(3000)
    signer = keys.signing_key()
    signer.public_key().verify(signer.sign(data), data)
    ops = [a for a in answers if "staged" in a]
    assert [a["staged"] for a in ops] == [700, 1400, 2100, 2800, 3000]
    assert list((tmp_path / "data" / KEYS_FOLDER / STAGING).iterdir()) == [], "the staged bytes are removed"
    if os.name != "nt":
        assert oct((tmp_path / "data" / KEYS_FOLDER / STAGING).stat().st_mode & 0o777) == "0o700"


def test_staged_bytes_are_taken_only_whole_and_unchanged(room):
    host, keys, folder, _ = room
    call = call_for(host, folder)
    data = b"x" * 2000
    call("secrets.upload", offset=0, size=2000, data=base64.b64encode(data[:1000]).decode())
    with pytest.raises(client.StoreRefused, match="holds 1000 bytes, not 1500"):
        call("secrets.upload", offset=1500, data=base64.b64encode(data[1000:]).decode())
    with pytest.raises(client.StoreRefused, match="not complete"):
        call("secrets.sign", staged={"size": 2000, "sha256": "0" * 64})
    call("secrets.upload", offset=1000, data=base64.b64encode(data[1000:]).decode())
    with pytest.raises(client.StoreRefused, match="does not match its sha256"):
        call("secrets.sign", staged={"size": 2000, "sha256": "0" * 64})
    with pytest.raises(client.StoreRefused, match="no upload has begun|holds"):
        call("secrets.upload", offset=5, data="")
    with pytest.raises(client.StoreRefused, match="size must be"):
        call("secrets.upload", offset=0, data="")
    with pytest.raises(client.StoreRefused, match="base64"):
        call("secrets.sign", data="not base64!")


def test_a_pack_encrypted_to_the_person_opens_in_the_service(room):
    _, keys, _, _ = room
    sender = Ed25519PrivateKey.generate()
    blob = encrypt_pack(b"the pack's bytes", sender=sender,
                        recipients=[pyrage.x25519.Recipient.from_str(keys.age_recipient())])
    data, sender_id = decrypt_pack(blob, opener=keys.decrypt)   # the sender's signature is checked here first
    assert data == b"the pack's bytes" and sender_id == key_id(sender.public_key())


def test_a_pack_for_someone_else_does_not_open(room):
    _, keys, _, _ = room
    other = pyrage.x25519.Identity.generate()
    blob = encrypt_pack(b"not yours", sender=Ed25519PrivateKey.generate(), recipients=[other.to_public()])
    with pytest.raises(PackError, match="not encrypted to your key"):
        decrypt_pack(blob, opener=keys.decrypt)


def test_a_large_pack_goes_up_in_parts_and_comes_back_whole(room, monkeypatch, tmp_path):
    _, keys, _, _ = room
    monkeypatch.setattr(keys_client, "INLINE", 4096)
    monkeypatch.setattr(keys_client, "UPLOAD_PART", 4096)
    payload = os.urandom(600 * 1024)
    blob = encrypt_pack(payload, sender=Ed25519PrivateKey.generate(),
                        recipients=[pyrage.x25519.Recipient.from_str(keys.age_recipient())])
    assert decrypt_pack(blob, opener=keys.decrypt)[0] == payload
    assert list((tmp_path / "data" / KEYS_FOLDER / STAGING).iterdir()) == []


def test_each_use_is_in_the_summary_and_never_the_data(room):
    _, keys, folder, _ = room
    signer = keys.signing_key()
    for _ in range(3):
        signer.sign(b"a secret text that is signed")
    uses = [r for r in records(folder) if r[0] == "secrets.use"]
    assert len(uses) == 1 and json.loads(uses[0][2])["name"] == SIGNING_SECRET
    assert json.loads(uses[0][2])["pid"] == 4711
    assert b"a secret text that is signed" not in (folder / AUDIT_FILE).read_bytes()


def test_a_damaged_key_is_never_replaced(room):
    host, keys, folder, _ = room
    secrets_call = call_for(host, folder)
    from orchestrator.store_service.secrets_client import ServiceSecrets
    assert ServiceSecrets(call=secrets_call).set_secret(SIGNING_SECRET, "damaged")
    with pytest.raises(KeysUnavailable, match="is damaged"):
        keys.signing_key()
    assert stored(host, SIGNING_SECRET) == "damaged"


def test_a_signature_the_service_made_with_another_key_is_refused(room):
    host, keys, folder, _ = room
    signer = keys.signing_key()
    real = host.handle
    other = Ed25519PrivateKey.generate()

    def forged(caller, folder_, request, progress=None):
        reply = real(caller, folder_, request, progress)
        if request.get("op") == "secrets.sign":
            reply["signature"] = base64.b64encode(other.sign(b"data")).decode()
        return reply
    host.handle = forged
    from cryptography.exceptions import InvalidSignature
    with pytest.raises(InvalidSignature):
        signer.sign(b"data")


def test_the_service_routes_the_key_requests(tmp_path, monkeypatch):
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
    reply = service.handle(ALICE, protocol.request("secrets.public_keys"))
    assert reply["ok"] and reply["signing_public"].startswith("ed25519:")
    signed = service.handle(ALICE, protocol.request("secrets.sign", data=base64.b64encode(b"x").decode()))
    assert signed["ok"] and signed["key_id"] == reply["key_id"]
    assert service.handle(ALICE, protocol.request("secrets.private_key"))["error"] == protocol.E_UNKNOWN_OP
