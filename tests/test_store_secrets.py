"""Each person's vault of secrets in the store service llmcf-store, part (3a) of step 3 of the account llmcf
(docs/DESIGN.md, Secrets, sign-in and accounts; decision round 159): the secrets are stored, bound to their hosts,
listed and deleted through the protocol, and no answer ever carries a value; the vault lies encrypted in the person's
folder, its key in the service's own folder (0600 in 0700 on POSIX, DPAPI-wrapped on Windows), never beside it; every
change is recorded without its value; the protection is never a person's setting."""

import json
import os
from pathlib import Path

import pytest

from orchestrator.Core import vault_key
from orchestrator.Core.secrets_manager import SecretsManager
from orchestrator.Core.vault_key import StorageError
from orchestrator.store_service import client, protocol
from orchestrator.store_service.channel import Caller, StoreUnavailable
from orchestrator.store_service.secret_store import (AUDIT_FILE, HOSTS_FILE, MAX_HOSTS, VAULT_FILE, SecretHost,
                                                     check_hosts)
from orchestrator.store_service.secrets_client import SecretStaysInService, ServiceSecrets
from orchestrator.store_service.service import StoreService
from orchestrator.store_service.service_key import KEYS_FOLDER, ServiceKeyHolder

ALICE = Caller("alice", "4242", "uid")
BOB = Caller("bob", "4243", "uid")
# Made by concatenation: nothing key-shaped stands in the repository.
TOKEN = "hf_" + "a" * 34
OTHER = "sk-" + "b" * 40


def call_for(host, folder, caller=ALICE):
    """client.call against the host in this process, the way the channel reaches it."""
    folder.mkdir(parents=True, exist_ok=True)
    replies = ANSWERS.setdefault(str(folder), [])

    def call(op, *, address=None, timeout=None, on_progress=None, **fields):
        reply = host.handle(caller, folder, protocol.request(op, **fields))
        replies.append(reply)
        if not reply.get("ok"):
            raise client.StoreRefused(str(reply.get("error")), str(reply.get("message")))
        return reply
    return call


# Every answer the host gave, per folder: the tests look into all of them for a value.
ANSWERS: dict = {}


def answers(folder):
    return json.dumps(ANSWERS.get(str(folder), []))


@pytest.fixture
def vaults(tmp_path):
    host = SecretHost(tmp_path / "data")
    folder = tmp_path / "data" / "alice"
    call = call_for(host, folder)
    return host, folder, call, ServiceSecrets(actor="gui", call=call)


def test_secrets_are_stored_bound_listed_and_deleted_and_no_answer_carries_a_value(vaults):
    host, folder, call, secrets = vaults
    assert secrets.status() == {"protection": "service", "count": 0, "problem": ""}
    assert secrets.set_secret("hf_token", TOKEN, hosts=["huggingface.co"])
    assert secrets.set_secret("qdrant_api_key", OTHER, hosts=["qdrant.example.org:6333", "qdrant.example.org:6333"])
    assert [{k: e[k] for k in ("name", "hosts")} for e in secrets.entries()] == [
        {"name": "hf_token", "hosts": ["huggingface.co"]}, {"name": "qdrant_api_key", "hosts": ["qdrant.example.org:6333"]}]
    assert secrets.hosts("hf_token") == ["huggingface.co"] and secrets.status()["count"] == 2
    assert secrets.set_secret("hf_token", TOKEN, hosts=[])   # stored again without hosts: the binding is dropped
    assert secrets.hosts("hf_token") == []
    assert secrets.delete_secret("qdrant_api_key") and secrets.list_secrets() == ["hf_token"]
    assert not (folder / HOSTS_FILE).exists(), "no binding left: the record of hosts goes"
    reply = call("secrets.delete", name="never-stored", actor="cli")
    assert reply["deleted"] is False
    every_answer = answers(folder)
    assert TOKEN not in every_answer and OTHER not in every_answer


def test_the_tag_changes_with_the_value_and_says_nothing_of_it(vaults):
    _, _, _, secrets = vaults
    assert secrets.tag("hf_token") == ""
    secrets.set_secret("hf_token", TOKEN)
    first = secrets.tag("hf_token")
    assert len(first) == 32 and TOKEN not in first
    secrets.set_secret("hf_token", TOKEN, hosts=["huggingface.co"])
    assert secrets.tag("hf_token") == first, "the same value, the same tag"
    secrets.set_secret("hf_token", OTHER)
    assert secrets.tag("hf_token") not in ("", first)
    secrets.set_secret("other_name", OTHER)
    assert secrets.tag("other_name") != secrets.tag("hf_token"), "the name is part of the tag"


def test_a_value_is_never_read_back_into_the_persons_process(vaults):
    _, _, _, secrets = vaults
    secrets.set_secret("hf_token", TOKEN)
    with pytest.raises(SecretStaysInService, match="never leaves it"):
        secrets.get_secret("hf_token")
    with pytest.raises(SecretStaysInService):
        secrets.get_record("cred/openai/api_key")
    assert secrets.storage_mode == "service"


def test_the_vault_is_encrypted_in_the_persons_folder_and_its_key_lies_only_in_the_services_folder(vaults, tmp_path):
    _, folder, _, secrets = vaults
    secrets.set_secret("hf_token", TOKEN)
    vault = folder / VAULT_FILE
    assert vault.is_file() and TOKEN.encode() not in vault.read_bytes()
    assert json.loads(vault.read_text(encoding="utf-8"))["protection"] == vault_key.SERVICE_MODE
    keys = tmp_path / "data" / KEYS_FOLDER
    assert [p.name for p in keys.iterdir()] == ["alice.key"]
    assert not any(p.name.endswith((".key", "insecure-key")) for p in folder.iterdir()), "never beside the vault"
    assert not (folder / "secrets-audit.log").exists(), "the service records changes itself"
    if os.name != "nt":
        assert oct(keys.stat().st_mode & 0o777) == "0o700"
        assert oct((keys / "alice.key").stat().st_mode & 0o777) == "0o600"


def test_each_person_has_a_vault_and_a_key_of_their_own(tmp_path):
    host = SecretHost(tmp_path / "data")
    alice = ServiceSecrets(call=call_for(host, tmp_path / "data" / "alice", ALICE))
    bob = ServiceSecrets(call=call_for(host, tmp_path / "data" / "bob", BOB))
    alice.set_secret("hf_token", TOKEN)
    bob.set_secret("github_token", OTHER)
    assert alice.list_secrets() == ["hf_token"] and bob.list_secrets() == ["github_token"]
    alice_key = (tmp_path / "data" / KEYS_FOLDER / "alice.key").read_text(encoding="utf-8")
    bob_key = (tmp_path / "data" / KEYS_FOLDER / "bob.key").read_text(encoding="utf-8")
    assert alice_key != bob_key


def test_the_vault_opens_again_in_a_new_service_with_the_same_key(vaults, tmp_path):
    _, folder, _, secrets = vaults
    secrets.set_secret("hf_token", TOKEN, hosts=["huggingface.co"])
    again = ServiceSecrets(call=call_for(SecretHost(tmp_path / "data"), folder))
    assert [{k: e[k] for k in ("name", "hosts")} for e in again.entries()] == [
        {"name": "hf_token", "hosts": ["huggingface.co"]}]
    holder = ServiceKeyHolder.for_person(tmp_path / "data", "alice")
    manager = SecretsManager(folder, key_holder=holder)
    assert manager.initialize() and manager.get_secret("hf_token") == TOKEN   # inside the service only


def test_a_sign_in_record_is_stored_under_its_credential_name(vaults):
    _, folder, call, secrets = vaults
    assert secrets.set_record("cred/openai/api_key", {"kind": "api_key", "secret": OTHER}, hosts=["api.openai.com"])
    assert secrets.hosts("cred/openai/api_key") == ["api.openai.com"]
    assert not secrets.set_record("not-a-credential-name", {"kind": "api_key", "secret": OTHER})
    assert "refused the name or the value" in secrets.problem
    assert OTHER not in answers(folder)


@pytest.mark.parametrize("hosts, reason", [
    ("huggingface.co", "a list"),
    (["Huggingface.co"], "lowercase host name"),
    (["https://huggingface.co"], "lowercase host name"),
    (["example.org:0"], "between 1 and 65535"),
    (["example.org:70000"], "between 1 and 65535"),
    ([f"h{n}.example.org" for n in range(MAX_HOSTS + 1)], f"at most {MAX_HOSTS}"),
])
def test_a_binding_that_names_no_plain_host_is_refused_and_nothing_is_stored(vaults, hosts, reason):
    _, _, call, secrets = vaults
    with pytest.raises(client.StoreRefused, match=reason):
        call("secrets.set", name="hf_token", value=TOKEN, hosts=hosts, actor="cli")
    assert secrets.list_secrets() == []


def test_the_hosts_are_checked_in_order_and_each_once():
    assert check_hosts(None) == [] and check_hosts([]) == []
    assert check_hosts(["b.example.org", "a.example.org:8443", "b.example.org"]) == ["b.example.org",
                                                                                     "a.example.org:8443"]


@pytest.mark.parametrize("fields, reason", [
    ({"name": "", "value": TOKEN, "actor": "cli"}, "name must be"),
    ({"name": "hf_token", "value": "", "actor": "cli"}, "value must be"),
    ({"name": "hf_token", "value": "x" * (64 * 1024 + 1), "actor": "cli"}, "value must be"),
    ({"name": "hf_token", "value": TOKEN}, "actor must be"),
])
def test_a_request_without_its_fields_is_refused(vaults, fields, reason):
    _, _, call, _ = vaults
    with pytest.raises(client.StoreRefused, match=reason):
        call("secrets.set", **fields)


def test_every_change_is_recorded_with_its_caller_and_actor_and_never_its_value(vaults):
    from orchestrator.tools.audit import AuditLog
    _, folder, call, secrets = vaults
    secrets.set_secret("hf_token", TOKEN, hosts=["huggingface.co"])
    secrets.delete_secret("hf_token")
    with pytest.raises(client.StoreRefused):
        call("secrets.set", name="hf_token", value=TOKEN, hosts=["Bad"], actor="cli")   # refused before the record
    entries = list(reversed(AuditLog(folder / AUDIT_FILE).entries(limit=100)))
    assert [(e["actor"], e["tool"], e["outcome"]) for e in entries] == [("alice", "secrets.set", "ok"),
                                                                       ("alice", "secrets.delete", "ok")]
    assert '"actor": "gui"' in entries[0]["args_preview"] and "huggingface.co" in entries[0]["args_preview"]
    assert TOKEN not in (folder / AUDIT_FILE).read_bytes().decode("latin-1")


def test_a_vault_that_did_not_take_a_change_records_it_as_an_error(vaults):
    from orchestrator.tools.audit import AuditLog
    host, folder, call, secrets = vaults
    secrets.list_secrets()   # the vault is open
    vault = next(iter(host._vaults.values()))
    vault.manager.set_secret = lambda name, value: False
    assert not secrets.set_secret("hf_token", TOKEN) and "could not be written" in secrets.problem
    entries = AuditLog(folder / AUDIT_FILE).entries(limit=10)
    assert entries[0]["tool"] == "secrets.set" and entries[0]["outcome"] == "error"


def test_the_key_file_is_wrapped_by_the_given_protection(tmp_path):
    """Windows wraps the file with DPAPI for the service's account; the holder calls the protection on every write
    and its inverse on every read, and a file the protection cannot open is never replaced."""
    wrapped = []

    def protect(data):
        wrapped.append(data)
        return bytes(reversed(data))

    holder = ServiceKeyHolder(tmp_path / "k.key", protect=protect, unprotect=lambda data: bytes(reversed(data)))
    holder.set("first")
    assert holder.get() == "first" and wrapped and b"first" not in (tmp_path / "k.key").read_bytes()
    holder.set("older", previous=True)
    assert holder.get(previous=True) == "older" and holder.get() == "first"
    holder.delete(previous=True)
    holder.delete()
    assert not (tmp_path / "k.key").exists()
    (tmp_path / "k.key").write_text("not base64 of anything", encoding="utf-8")
    with pytest.raises(StorageError, match="cannot be opened"):
        holder.set("third")
    assert (tmp_path / "k.key").read_text(encoding="utf-8") == "not base64 of anything"


def test_a_protection_that_refuses_stores_nothing(tmp_path):
    def refuse(data):
        raise OSError(5, "refused")
    holder = ServiceKeyHolder(tmp_path / "k.key", protect=refuse, unprotect=refuse)
    with pytest.raises(vault_key.StorageUnavailable, match="cannot protect"):
        holder.set("first")
    assert not (tmp_path / "k.key").exists()


def test_a_vault_whose_key_cannot_be_opened_answers_why_and_changes_nothing(tmp_path):
    def refuse(data):
        raise OSError(5, "refused")
    host = SecretHost(tmp_path / "data", key_wrap={"protect": refuse, "unprotect": refuse})
    secrets = ServiceSecrets(call=call_for(host, tmp_path / "data" / "alice"))
    status = secrets.status()
    assert status["protection"] == "service" and status["count"] == 0 and "cannot protect" in status["problem"]
    assert not secrets.set_secret("hf_token", TOKEN) and "cannot protect" in secrets.problem
    assert not (tmp_path / "data" / "alice" / VAULT_FILE).exists()


def test_the_services_protection_is_never_a_persons_setting_and_cannot_be_changed(tmp_path, monkeypatch):
    assert vault_key.SERVICE_MODE not in vault_key.STORAGE_MODES
    monkeypatch.setenv("LLM_SECRET_STORAGE", vault_key.SERVICE_MODE)
    manager = SecretsManager(tmp_path / "own")
    assert not manager.initialize() and manager.storage_error is not None
    assert manager.storage_error.code == "storage.invalid_mode"
    monkeypatch.delenv("LLM_SECRET_STORAGE")
    served = SecretsManager(tmp_path / "served", key_holder=ServiceKeyHolder(tmp_path / "keys" / "alice.key"))
    assert served.initialize() and served.storage_mode == vault_key.SERVICE_MODE
    with pytest.raises(StorageError, match="protects this vault itself"):
        served.change_storage("insecure")


def test_the_service_routes_the_requests_to_the_callers_folder(tmp_path, monkeypatch):
    from orchestrator.store_service import service as service_module
    from orchestrator.store_service.folders import FolderState
    from orchestrator.store_service.knowledge import KnowledgeHost
    service = StoreService(tmp_path / "data", knowledge=KnowledgeHost(tmp_path / "data"),
                           secrets=SecretHost(tmp_path / "data"))

    def folder(caller):
        path = tmp_path / "data" / caller.name
        path.mkdir(parents=True, exist_ok=True)
        return FolderState(path)
    monkeypatch.setattr(service, "_folder", folder)
    reply = service.handle(ALICE, protocol.request("secrets.set", name="hf_token", value=TOKEN, actor="cli"))
    assert reply == {"protocol": protocol.PROTOCOL, "ok": True, "stored": True, "hosts": []}
    assert service.handle(BOB, protocol.request("secrets.list"))["secrets"] == []
    listed = service.handle(ALICE, protocol.request("secrets.list"))["secrets"]
    assert [{k: e[k] for k in ("name", "hosts")} for e in listed] == [{"name": "hf_token", "hosts": []}]
    assert service.handle(ALICE, protocol.request("secrets.read", name="hf_token"))["error"] == protocol.E_UNKNOWN_OP
    assert "secrets.*" in (service_module.__doc__ or "")


def test_a_service_that_cannot_be_reached_says_why(tmp_path):
    def unreachable(op, **fields):
        raise StoreUnavailable("nobody listens at the service's address")
    secrets = ServiceSecrets(call=unreachable)
    assert not secrets.set_secret("hf_token", TOKEN) and secrets.problem == "nobody listens at the service's address"
    assert secrets.list_secrets() == [] and secrets.status()["problem"] == secrets.problem


def test_the_service_makes_its_keys_folder_before_it_serves(tmp_path, monkeypatch):
    from orchestrator.store_service import service as service_module
    (tmp_path / "data").mkdir()
    served = []

    class Server:
        def __init__(self, address, handler):
            pass

        def start(self):
            served.append((tmp_path / "data" / KEYS_FOLDER).is_dir())

        def serve_forever(self):
            pass

        def stop(self):
            pass
    monkeypatch.setattr(service_module, "ChannelServer", Server)
    monkeypatch.setattr(service_module, "prepare_models_folder", lambda root: Path(root) / ".models")
    assert service_module.main(["--address", str(tmp_path / "sock"), "--data", str(tmp_path / "data")]) == 0
    assert served == [True]
