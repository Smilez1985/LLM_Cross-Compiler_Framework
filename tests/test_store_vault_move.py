"""The move of the person's vault into the store service llmcf-store, part (3e-1) of step 3 of the account llmcf
(docs/DESIGN.md, Secrets, sign-in and accounts; decision rounds 159 and 160): every entry moves with the hosts its use
sends it to at the move, checked by count and sha256, written, read back and only then marked as moved; nothing in the
person's own vault changes; each moved name is an entry of its own in the audit, never a value."""

import json

import pytest

from orchestrator.Core.secret_hosts import binding, hosts_for, origins_of
from orchestrator.store_service import client, protocol
from orchestrator.store_service.channel import Caller
from orchestrator.store_service.secret_store import AUDIT_FILE, HOSTS_FILE, SecretHost
from orchestrator.store_service.vault_move import MARKER, lines_sha256
from orchestrator.store_service.vault_move_client import ServiceVaultMove, VaultMoveFailed

ALICE = Caller("alice", "4242", "uid", pid=4711)
HF = "hf_" + "a" * 34
GH = "ghp_" + "b" * 36
RECORD = {"kind": "api_key", "secret": "sk-" + "c" * 40}


def call_for(host, folder, caller=ALICE, answers=None, tamper=None):
    folder.mkdir(parents=True, exist_ok=True)

    def call(op, *, address=None, timeout=None, on_progress=None, **fields):
        if tamper is not None:
            fields = tamper(op, fields)

        def progress(**frame):
            if on_progress is not None:
                on_progress(frame)
            return True
        reply = host.handle(caller, folder, protocol.request(op, **fields), progress)
        if answers is not None:
            answers.append((op, fields))
        if not reply.get("ok"):
            raise client.StoreRefused(str(reply.get("error")), str(reply.get("message")))
        return reply
    return call


@pytest.fixture
def own(tmp_path, memory_keyring):
    from orchestrator.Core.secrets_manager import SecretsManager
    vault = SecretsManager(tmp_path / "state")
    assert vault.initialize(), vault.storage_error
    assert vault.set_secret("hf_token", HF) and vault.set_secret("github_token", GH)
    assert vault.set_secret("mqtt_password", "broker-pass") and vault.set_secret("my_own_note", "own text")
    assert vault.set_record("cred/openai/api_key", RECORD)
    return vault


@pytest.fixture
def service(tmp_path):
    host = SecretHost(tmp_path / "data")
    yield host, tmp_path / "data" / "alice"
    host.close()


def moved_vault(host):
    return next(iter(host._vaults.values()))


def test_the_hosts_come_from_the_tables_of_the_parts_that_send_them():
    from orchestrator.Core import github_upstream
    from orchestrator.Core.hf_hub import HUB_HOST
    from orchestrator.llm.catalog import load_catalog
    assert hosts_for("hf_token") == [HUB_HOST]
    assert hosts_for("github_pr_token") == [binding(github_upstream.API)]
    assert hosts_for("web_search_tavily_key") == ["api.tavily.com"]
    assert hosts_for("xai_management_key") == ["management-api.x.ai"]
    assert hosts_for("qdrant_api_key", config={"qdrant_url": "https://q.example.com:6333"}) == ["q.example.com:6333"]
    assert hosts_for("qdrant_api_key", config={"qdrant_url": ""}) == []
    assert hosts_for("cred/openai/api_key", catalog=load_catalog()) == ["api.openai.com"]
    stored_for = {"cred/custom/api_key@0123456789abcdef": "http://inference.example.com:8000"}
    assert hosts_for("cred/custom/api_key@0123456789abcdef", origins=stored_for.get,
                     catalog=load_catalog()) == ["inference.example.com:8000"]
    for nothing_sends_it in ("mqtt_password", "acp/agent-1/OPENAI_API_KEY", "community_signing_key", "my_note"):
        assert hosts_for(nothing_sends_it) == []


@pytest.mark.parametrize("url,expected", [
    ("https://api.example.com/v1", "api.example.com"), ("https://api.example.com:443/", "api.example.com"),
    ("http://h.example.com:8080", "h.example.com:8080"), ("ftp://h.example.com", ""), ("not a url", ""),
    ("https://[::1]:8000", ""), (None, "")])
def test_binding_is_the_host_with_a_port_only_when_it_is_not_the_schemes(url, expected):
    assert binding(url) == expected


def test_the_origins_come_from_the_sign_in_metadata():
    class Credentials:
        def all_metadata(self):
            return {"custom": {"api_key@0123456789abcdef": {"origin": "http://h.example.com:8000"}}}
    origin = origins_of(Credentials())
    assert origin("cred/custom/api_key@0123456789abcdef") == "http://h.example.com:8000"
    assert origin("cred/openai/api_key") is None
    assert origins_of(None)("cred/openai/api_key") is None


def test_the_vault_moves_whole_with_its_hosts_and_the_marker_comes_last(own, service, monkeypatch):
    from orchestrator.llm.catalog import load_catalog
    from orchestrator.store_service import vault_move_client
    monkeypatch.setattr(vault_move_client, "PART_BYTES", 200)   # several parts
    host, folder = service
    answers: list = []
    frames: list = []
    move = ServiceVaultMove(own, catalog=load_catalog(), call=call_for(host, folder, answers=answers))
    before = {name: own.get_record(name) or own.get_secret(name) for name in own.list_secrets()}
    done = move.run(frames.append)
    assert done["count"] == 5 and done["marker"]["count"] == 5
    assert json.loads((folder / MARKER).read_text())["sha256"] == done["marker"]["sha256"]
    assert len([op for op, _ in answers if op == "secrets.move_part"]) > 1
    assert {f["phase"] for f in frames} == {"send", "write", "check"}
    service_vault = moved_vault(host)
    assert service_vault.manager.get_secret("hf_token") == HF
    assert service_vault.manager.get_record("cred/openai/api_key") == own.get_record("cred/openai/api_key")
    assert service_vault.manager.get_secret("my_own_note") == "own text"
    bindings = json.loads((folder / HOSTS_FILE).read_text())
    assert bindings["hf_token"] == ["huggingface.co"] and bindings["cred/openai/api_key"] == ["api.openai.com"]
    assert "mqtt_password" not in bindings and "my_own_note" not in bindings
    assert {name: own.get_record(name) or own.get_secret(name) for name in own.list_secrets()} == before
    from orchestrator.tools.audit import AuditLog
    entries = AuditLog(folder / AUDIT_FILE).entries(limit=100)
    assert sorted(json.loads(e["args_preview"])["name"] for e in entries if e["tool"] == "secrets.move") == sorted(
        before)
    raw = (folder / AUDIT_FILE).read_bytes()
    assert HF.encode() not in raw and b"broker-pass" not in raw
    assert move.state()["moved"]["count"] == 5


def test_a_moved_vault_is_not_moved_again(own, service):
    host, folder = service
    move = ServiceVaultMove(own, call=call_for(host, folder))
    move.run()
    with pytest.raises(VaultMoveFailed) as raised:
        move.run()
    assert raised.value.code == "already_moved"


def test_entries_changed_on_the_way_are_refused_and_nothing_counts_as_moved(own, service):
    host, folder = service

    def tamper(op, fields):
        if op == "secrets.move_part":
            fields = {**fields, "entries": [dict(e, hosts=["elsewhere.example.com"]) if e["name"] == "hf_token" else e
                                            for e in fields["entries"]]}
        return fields
    move = ServiceVaultMove(own, call=call_for(host, folder, tamper=tamper))
    with pytest.raises(VaultMoveFailed, match="do not match their sha256") as raised:
        move.run()
    assert raised.value.code == "move_failed" and not (folder / MARKER).exists()
    assert moved_vault(host).manager.list_secrets() == []


def test_a_missing_entry_is_refused(own, service):
    host, folder = service

    def tamper(op, fields):
        if op == "secrets.move_part":
            fields = {**fields, "entries": fields["entries"][1:]}
        return fields
    with pytest.raises(VaultMoveFailed, match="received 4 entries, not 5"):
        ServiceVaultMove(own, call=call_for(host, folder, tamper=tamper)).run()
    assert not (folder / MARKER).exists()


def test_a_read_back_that_differs_writes_no_marker_and_a_new_move_starts_afresh(own, service, monkeypatch):
    host, folder = service
    move = ServiceVaultMove(own, call=call_for(host, folder))
    move.state()   # opens the vault in the service
    manager = moved_vault(host).manager
    real = manager.get_secret
    monkeypatch.setattr(manager, "get_secret", lambda name: "changed" if name == "hf_token" else real(name))
    with pytest.raises(VaultMoveFailed, match="reads back differently"):
        move.run()
    assert not (folder / MARKER).exists()
    monkeypatch.setattr(manager, "get_secret", real)
    assert move.run()["count"] == 5


def test_a_value_that_cannot_be_read_stops_the_move_before_anything_is_sent(own, service, monkeypatch):
    host, folder = service
    answers: list = []
    monkeypatch.setattr(own, "get_secret", lambda name: None)
    with pytest.raises(VaultMoveFailed, match="cannot be read from your vault"):
        ServiceVaultMove(own, call=call_for(host, folder, answers=answers)).run()
    assert answers == []


def test_a_vault_that_is_not_on_disk_is_not_moved(service):
    host, folder = service

    class Memory:
        storage_mode = "ephemeral"
    with pytest.raises(VaultMoveFailed, match="nothing to move"):
        ServiceVaultMove(Memory(), call=call_for(host, folder)).run()
    with pytest.raises(VaultMoveFailed, match="no vault"):
        ServiceVaultMove(None, call=call_for(host, folder)).run()


def test_the_service_checks_what_secrets_set_checks(service):
    host, folder = service
    call = call_for(host, folder)
    entries = [{"name": "x", "value": "", "hosts": []}]
    move = call("secrets.move_begin", count=1)["move"]
    call("secrets.move_part", move=move, entries=entries)
    with pytest.raises(client.StoreRefused, match="must be a text"):
        call("secrets.move_finish", move=move, count=1, sha256=lines_sha256(entries))
    bad_hosts = [{"name": "x", "value": "v", "hosts": ["Not A Host"]}]
    move = call("secrets.move_begin", count=1)["move"]
    call("secrets.move_part", move=move, entries=bad_hosts)
    with pytest.raises(client.StoreRefused, match="the hosts of 'x'"):
        call("secrets.move_finish", move=move, count=1, sha256=lines_sha256(bad_hosts))
    with pytest.raises(client.StoreRefused, match="no such move"):
        call("secrets.move_part", move="0" * 32, entries=[])
    with pytest.raises(client.StoreRefused, match="count must be"):
        call("secrets.move_begin", count=-1)
    move = call("secrets.move_begin", count=1)["move"]
    with pytest.raises(client.StoreRefused, match="more entries than"):
        call("secrets.move_part", move=move, entries=entries * 2)
