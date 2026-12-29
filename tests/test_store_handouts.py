"""The handouts of the store service llmcf-store, part (3d) of step 3 of the account llmcf (docs/DESIGN.md, Secrets,
sign-in and accounts; decision round 159): the one request that returns a secret's value, for the named exceptions
only (an ACP agent's keys for its environment, the doorbell's MQTT password), never a secret bound to hosts, and every
handout an entry of its own in the person's audit, never with the value."""

import json
from types import SimpleNamespace

import pytest

from orchestrator.Core.secret_entries import (HANDOUTS, USE_ACP_AGENT, USE_BOARD_ROOT, USE_DOORBELL, USE_PERSON,
                                              handed_out, handout_allowed)
from orchestrator.store_service import client, protocol
from orchestrator.store_service.channel import Caller
from orchestrator.store_service.secret_store import AUDIT_FILE, SecretHost
from orchestrator.store_service.secrets_client import SecretStaysInService, ServiceSecrets

ALICE = Caller("alice", "4242", "uid", pid=4711)
AGENT_KEY = "acp/agent-1/OPENAI_API_KEY"
VALUE = "sk-" + "a" * 40


def call_for(host, folder, caller=ALICE):
    folder.mkdir(parents=True, exist_ok=True)

    def call(op, *, address=None, timeout=None, on_progress=None, **fields):
        reply = host.handle(caller, folder, protocol.request(op, **fields))
        if not reply.get("ok"):
            raise client.StoreRefused(str(reply.get("error")), str(reply.get("message")))
        return reply
    return call


@pytest.fixture
def vault(tmp_path):
    host = SecretHost(tmp_path / "data")
    folder = tmp_path / "data" / "alice"
    secrets = ServiceSecrets(actor="gui", call=call_for(host, folder))
    yield host, secrets, folder
    host.close()


def records(folder):
    from orchestrator.tools.audit import AuditLog
    return [(e["tool"], e["outcome"] if e["outcome"] != "ok" or not e.get("detail") else e["detail"],
             json.loads(e["args_preview"])) for e in
            reversed(AuditLog(folder / AUDIT_FILE).entries(limit=100)) if e["tool"] == "secrets.handout"]


def test_the_rules_match_the_names_the_framework_uses():
    from orchestrator.Core.acp_hosts import SECRET_PREFIX
    from orchestrator.Core.doorbell import PASSWORD_SECRET
    assert HANDOUTS == {USE_ACP_AGENT: SECRET_PREFIX, USE_DOORBELL: PASSWORD_SECRET,
                        USE_PERSON: "board/",       # ... and for the person's eyes (round 166)
                        USE_BOARD_ROOT: "board/"}   # the password of llmcf's own account on a board (round 164)


@pytest.mark.parametrize("use,name,allowed", [
    (USE_ACP_AGENT, AGENT_KEY, True),
    (USE_ACP_AGENT, "acp/", False),
    (USE_ACP_AGENT, "acp/../hf_token", False),
    (USE_ACP_AGENT, "hf_token", False),
    (USE_ACP_AGENT, "mqtt_password", False),
    (USE_DOORBELL, "mqtt_password", True),
    (USE_DOORBELL, "mqtt_password2", False),
    (USE_DOORBELL, AGENT_KEY, False),
    ("anything", "hf_token", False),
])
def test_each_use_hands_out_only_its_own_names(use, name, allowed):
    assert handout_allowed(use, name) is allowed


def test_an_agents_key_and_the_doorbell_password_are_handed_out_and_each_recorded(vault):
    host, secrets, folder = vault
    assert secrets.set_secret(AGENT_KEY, VALUE) and secrets.set_secret("mqtt_password", "broker-pass")
    assert secrets.handout(AGENT_KEY, USE_ACP_AGENT) == VALUE
    assert secrets.handout(AGENT_KEY, USE_ACP_AGENT) == VALUE
    assert secrets.handout("mqtt_password", USE_DOORBELL) == "broker-pass"
    entries = records(folder)
    assert [(tool, outcome, args["name"], args["use"]) for tool, outcome, args in entries] == [
        ("secrets.handout", "ok", AGENT_KEY, USE_ACP_AGENT),
        ("secrets.handout", "ok", AGENT_KEY, USE_ACP_AGENT),
        ("secrets.handout", "ok", "mqtt_password", USE_DOORBELL)]
    assert all(args["pid"] == 4711 and args["actor"] == "gui" for _, _, args in entries)
    raw = (folder / AUDIT_FILE).read_bytes()
    assert VALUE.encode() not in raw and b"broker-pass" not in raw


def test_a_name_that_is_not_stored_gives_nothing_and_is_recorded(vault):
    _, secrets, folder = vault
    assert secrets.handout("mqtt_password", USE_DOORBELL) is None
    assert [(outcome, args["name"]) for _, outcome, args in records(folder)] == [("not stored", "mqtt_password")]


def test_other_secrets_never_leave_the_service(vault):
    _, secrets, folder = vault
    assert secrets.set_secret("hf_token", "hf_" + "a" * 34)
    assert secrets.handout("hf_token", USE_ACP_AGENT) is None
    assert "is not handed out for acp_agent" in secrets.problem
    assert secrets.handout("hf_token", "export") is None
    assert "use must be one of" in secrets.problem
    assert [outcome for _, outcome, _ in records(folder)] == ["denied", "denied"]
    with pytest.raises(SecretStaysInService):
        secrets.get_secret("hf_token")


def test_a_secret_bound_to_hosts_leaves_only_through_the_forwarder(vault):
    _, secrets, folder = vault
    assert secrets.set_secret(AGENT_KEY, VALUE, hosts=["api.example.com"])
    assert secrets.handout(AGENT_KEY, USE_ACP_AGENT) is None
    assert "bound to hosts" in secrets.problem
    assert [(outcome, args["name"]) for _, outcome, args in records(folder)] == [("denied", AGENT_KEY)]


def test_handed_out_reads_the_vault_of_the_process_and_the_one_in_the_service(vault):
    _, secrets, _ = vault
    assert secrets.set_secret("mqtt_password", "broker-pass")
    assert handed_out(secrets, "mqtt_password", USE_DOORBELL) == "broker-pass"
    local = SimpleNamespace(get_secret={"mqtt_password": "local-pass", "hf_token": "x"}.get)
    assert handed_out(local, "mqtt_password", USE_DOORBELL) == "local-pass"
    assert handed_out(local, "hf_token", USE_DOORBELL) is None, "the rules hold for the process's own vault too"
    assert handed_out(None, "mqtt_password", USE_DOORBELL) is None


def test_the_agents_environment_and_the_doorbell_take_their_secret_from_the_service(vault, tmp_path):
    from orchestrator.Core.acp_hosts import AgentEntry, AgentStore
    from orchestrator.Core.doorbell import password_of
    _, secrets, _ = vault
    assert secrets.set_secret("mqtt_password", "broker-pass")
    assert password_of(SimpleNamespace(secrets_manager=secrets)) == "broker-pass"
    entry = AgentEntry(id="agent-1", name="Agent", kind="command", keys=["OPENAI_API_KEY"])
    assert secrets.set_secret(entry.secret_name("OPENAI_API_KEY"), VALUE)
    store = AgentStore(tmp_path / "agents", secrets=secrets, environ={"PATH": "/usr/bin"})
    assert store.clean_environment(entry)["OPENAI_API_KEY"] == VALUE
