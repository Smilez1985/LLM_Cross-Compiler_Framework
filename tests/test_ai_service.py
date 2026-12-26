"""
The AI providers' keys and sign-in records, the expert's balance and the Qdrant server's key kept in the store service,
part 3e-2c (docs/DESIGN.md, Secrets, sign-in and accounts; decision round 160): with the vault in the service nothing
is read in the person's process; a stored credential is its stand-in (llm/auth/store.service_key), the call goes
through the service's forwarder, and a credential stored from here gets the hosts its use sends it to.
"""

import json
import queue
import threading
from types import SimpleNamespace

import pytest

httpx2 = pytest.importorskip("httpx2")
pytest.importorskip("anthropic")
pytest.importorskip("openai")

from orchestrator.Core import secret_hosts  # noqa: E402
from orchestrator.llm import LLMClient, load_catalog  # noqa: E402
from orchestrator.llm.auth.resolver import CredentialResolver  # noqa: E402
from orchestrator.llm.auth.store import (SERVICE_RECORD, CredentialStore, service_key, service_name,  # noqa: E402
                                         vault_name)
from orchestrator.security.redaction import SecretStr  # noqa: E402
from orchestrator.store_service import forward_client  # noqa: E402
from orchestrator.store_service.forward_client import ForwardedResponse  # noqa: E402
from orchestrator.store_service.secrets_client import SecretStaysInService, ServiceSecrets  # noqa: E402

KEY = "sk-" + "proj-" + "O" * 40
MODELS = {"data": [{"id": "m1", "object": "model", "created": 0, "owned_by": "x", "type": "model",
                    "display_name": "M1", "created_at": "2026-01-01T00:00:00Z"}], "object": "list",
          "has_more": False, "first_id": "m1", "last_id": "m1"}


class Vault:
    """The service's side of the vault for ServiceSecrets: what is stored and with which hosts."""

    def __init__(self, names=(), hosts_of=None):
        self.entries = {name: [] for name in names}
        self.calls = []
        self.secrets = ServiceSecrets(call=self.call, hosts_of=hosts_of)

    def call(self, op, **fields):
        self.calls.append((op, fields))
        if op == "secrets.list":
            return {"secrets": [{"name": n, "hosts": h, "tag": "t-" + n} for n, h in self.entries.items()]}
        if op in ("secrets.set", "secrets.set_record"):
            self.entries[fields["name"]] = list(fields["hosts"])
            return {}
        if op == "secrets.delete":
            self.entries.pop(fields["name"], None)
            return {}
        raise AssertionError(op)


def answer(body: bytes, status=200, headers=(("Content-Type", "application/json"),)):
    frames: "queue.Queue" = queue.Queue()
    frames.put(("chunk", body))
    frames.put(("end", None))
    return ForwardedResponse(status, "OK", list(headers), frames, threading.Event())


@pytest.fixture
def forwarded(monkeypatch):
    calls, replies = [], []

    def forward(secret, method, url, *, headers=None, body=None, put=None, timeout=60.0, call=None):
        calls.append({"secret": secret, "method": method, "url": url, "headers": dict(headers or {}), "put": put,
                      "timeout": timeout})
        return replies.pop(0) if replies else answer(json.dumps(MODELS).encode())
    monkeypatch.setattr(forward_client, "forward", forward)
    return SimpleNamespace(calls=calls, replies=replies)


@pytest.fixture
def catalog():
    return load_catalog()


class Config:
    def __init__(self, **values):
        self.values = {"ai_security_level": "STRICT", **values}
        self.config_dir = None

    def get(self, key, default=None):
        return self.values.get(key, default)


# --- the stand-in -----------------------------------------------------------------------------------------------------

class TestTheStandIn:
    def test_a_stand_in_names_its_credential_and_nothing_else(self):
        assert service_key("cred/openai/api_key") == "llmcf-store:cred/openai/api_key"
        assert service_name(service_key("cred/openai/api_key")) == "cred/openai/api_key"
        assert service_name(SecretStr(service_key("qdrant_api_key"))) == "qdrant_api_key"
        assert service_name(KEY) is None and service_name(None) is None and service_name("llmcf-store:") is None

    def test_only_the_services_client_counts_as_the_service(self, tmp_path):
        assert CredentialStore(Vault().secrets).in_service
        own = SimpleNamespace(storage_mode="service", get_secret=lambda name: KEY)   # the service's own vault
        assert not CredentialStore(own).in_service, "the forwarder's renewal reads the service's own vault"


# --- the credential store ---------------------------------------------------------------------------------------------

class TestTheCredentialStore:
    def test_a_stored_key_is_found_as_its_stand_in_and_nothing_is_read(self, catalog):
        vault = Vault(["cred/openai/api_key"])
        store = CredentialStore(vault.secrets, environ={"OPENAI_API_KEY": KEY})
        preset = catalog.get("openai")
        found = store.find_secret(preset, preset.method("api_key"))
        assert found is not None and found.source == "vault" and found.name == "cred/openai/api_key"
        assert found.value.get_secret_value() == service_key("cred/openai/api_key")
        with pytest.raises(SecretStaysInService):
            vault.secrets.get_secret("cred/openai/api_key")
        assert all(op == "secrets.list" for op, _ in vault.calls)

    def test_nothing_stored_falls_back_to_the_variable_as_before(self, catalog):
        store = CredentialStore(Vault().secrets, environ={"OPENAI_API_KEY": KEY})
        preset = catalog.get("openai")
        found = store.find_secret(preset, preset.method("api_key"))
        assert found is not None and found.source == "env:OPENAI_API_KEY"

    def test_a_key_bound_to_its_origin_comes_first_and_an_unbound_one_is_never_rebound(self, catalog):
        preset, origin = catalog.get("custom"), "https://llm.example.org:443"
        spec = preset.method("api_key")
        bound = vault_name("custom", "api_key", origin)
        vault = Vault([bound, "cred/custom/api_key"])
        store = CredentialStore(vault.secrets, environ={})
        first = store.find_secret(preset, spec, "https://llm.example.org/v1")
        assert first is not None and first.name == bound
        found = store.find_secret(preset, spec, "https://other.example.org/v1")
        assert found is not None and found.name == "cred/custom/api_key", \
            "the service sends it only to the hosts it was stored for"
        assert [op for op, _ in vault.calls if op != "secrets.list"] == [], "nothing is moved or rebound"

    def test_a_record_is_known_by_the_list_only(self):
        vault = Vault(["cred/acme/oauth_login"])
        store = CredentialStore(vault.secrets)
        assert store.get_record("acme", "oauth_login") == {"kind": SERVICE_RECORD}
        assert store.get_record("acme", "other") is None

    def test_a_key_stored_from_here_gets_the_hosts_of_its_origin_or_its_preset(self, catalog, tmp_path):
        vault = Vault(hosts_of=secret_hosts.framework_hosts(Config()))
        store = CredentialStore(vault.secrets, state_dir=tmp_path)
        custom = catalog.get("custom")
        store.save_api_key(custom, custom.method("api_key"), KEY, base_url="https://llm.example.org:8443/v1")
        assert vault.entries[vault_name("custom", "api_key", "https://llm.example.org:8443")] == \
            ["llm.example.org:8443"]
        openrouter = catalog.get("openrouter")
        store.save_api_key(openrouter, openrouter.method("api_key"), KEY)
        assert vault.entries["cred/openrouter/api_key"] == ["openrouter.ai"]
        stored = [f for op, f in vault.calls if op == "secrets.set_record"]
        assert all(f["record"] == {"kind": "api_key", "secret": KEY} for f in stored)

    def test_the_host_rule_of_the_framework(self):
        rule = secret_hosts.framework_hosts(Config(qdrant_url="https://q.example.org:6333"))
        assert rule("cred/openai/api_key") == ["api.openai.com"]
        assert rule(vault_name("custom", "api_key", "http://10.0.0.5:8080"), "http://10.0.0.5:8080") == \
            ["10.0.0.5:8080"]
        assert rule("qdrant_api_key") == ["q.example.org:6333"]
        assert rule("my_own_name") == []


# --- the resolver -----------------------------------------------------------------------------------------------------

class TestTheResolver:
    def test_a_key_resolves_to_its_stand_in(self, catalog):
        vault = Vault(["cred/anthropic/api_key"])
        resolver = CredentialResolver(CredentialStore(vault.secrets, environ={}))
        credential = resolver.resolve(catalog.get("anthropic"), "api_key")
        assert credential.kind == "api_key" and credential.service_secret == "cred/anthropic/api_key"
        assert "llmcf-store" not in repr(credential)

    def test_a_sign_in_record_resolves_to_its_stand_in(self, catalog):
        preset = catalog.get("openrouter").model_copy(update={"auth": [{"id": "oauth_pkce", "type": "oauth_pkce"}]})
        spec = preset.methods[0]
        resolver = CredentialResolver(CredentialStore(Vault([vault_name("openrouter", spec.id)]).secrets))
        assert resolver.available(preset, spec)
        credential = resolver.resolve(preset, spec)
        assert credential.service_secret == vault_name("openrouter", spec.id) and credential.token_provider is None
        assert not CredentialResolver(CredentialStore(Vault().secrets)).available(preset, spec)


# --- the call ---------------------------------------------------------------------------------------------------------

def client_with(tmp_path, names, **settings):
    vault = Vault(names)
    return LLMClient(Config(**settings), vault.secrets, state_dir=tmp_path / "s", sleep=lambda s: None)


class TestTheCall:
    def test_an_anthropic_call_goes_through_the_service_with_the_key_as_x_api_key(self, tmp_path, forwarded,
                                                                                  catalog):
        client = client_with(tmp_path, ["cred/anthropic/api_key"], ai_timeout=900)
        preset = catalog.get("anthropic")
        credential = client.resolver.resolve(preset, "api_key")
        adapter = client.adapter_for(preset, preset.base_url, credential)
        assert adapter.http_client is client.adapter_for(preset, preset.base_url, credential).http_client
        list(adapter.client().models.list())
        call = forwarded.calls[0]
        assert call["secret"] == "cred/anthropic/api_key" and call["put"] == {"header": "x-api-key", "prefix": ""}
        assert call["url"].startswith("https://api.anthropic.com/v1/models")
        assert "x-api-key" not in {k.lower() for k in call["headers"]}, "the stand-in is not sent on"
        assert call["timeout"] == 600.0, "at most the forwarder's own limit"

    def test_an_openai_compatible_call_sends_the_key_as_bearer(self, tmp_path, forwarded, catalog):
        client = client_with(tmp_path, ["cred/openrouter/api_key"])
        preset = catalog.get("openrouter")
        adapter = client.adapter_for(preset, preset.base_url, client.resolver.resolve(preset, "api_key"))
        list(adapter.client().models.list())
        call = forwarded.calls[0]
        assert call["secret"] == "cred/openrouter/api_key" and call["put"] is None
        assert call["url"] == "https://openrouter.ai/api/v1/models"
        assert "authorization" not in {k.lower() for k in call["headers"]}

    def test_a_typed_key_is_still_checked_over_the_own_connection(self, tmp_path, forwarded, catalog):
        from orchestrator.llm.auth.resolver import ResolvedCredential
        client = client_with(tmp_path, [])
        preset = catalog.get("openrouter")
        typed = ResolvedCredential(kind="api_key", method="api_key", type="api_key", api_key=SecretStr(KEY))
        assert client.adapter_for(preset, preset.base_url, typed).http_client is None
        assert forwarded.calls == []


# --- the balance and Qdrant -------------------------------------------------------------------------------------------

class TestTheBalance:
    def test_the_calls_own_key_in_the_service_reads_the_balance_through_it(self, monkeypatch, tmp_path, forwarded):
        from orchestrator.Core import account_balance as ab
        from orchestrator.Core import archive_expert, archive_expert_call, model_ranking
        vault = Vault(["cred/custom/api_key"])
        target = SimpleNamespace(provider="custom", base_url="https://api.deepseek.com/v1", local=False,
                                 preset=SimpleNamespace(label="Custom"))
        credential = SimpleNamespace(api_key=SecretStr(service_key("cred/custom/api_key")),
                                     service_secret="cred/custom/api_key")
        client = SimpleNamespace(resolve=lambda *a, **k: target, credential=lambda t: credential)
        monkeypatch.setattr(archive_expert, "check_for", lambda fw, *a, **k: SimpleNamespace(expert="custom:m"))
        monkeypatch.setattr(archive_expert_call, "_expert_client", lambda fw, p, m: client)
        monkeypatch.setattr(model_ranking, "state_dir_of", lambda fw: tmp_path)
        forwarded.replies.append(answer(json.dumps({"is_available": True, "balance_infos": [
            {"currency": "USD", "total_balance": "3.50", "granted_balance": "0", "topped_up_balance": "3.50"}]})
            .encode()))
        fw = SimpleNamespace(secrets_manager=vault.secrets, config=Config())
        (balance,) = ab.balances_for(fw, "gui")
        assert balance.state == "ok", balance.reason
        assert forwarded.calls[0]["secret"] == "cred/custom/api_key"
        assert forwarded.calls[0]["url"] == "https://api.deepseek.com/user/balance"


class TestQdrant:
    def manager(self, tmp_path, names):
        from orchestrator.Core.rag_manager import RAGManager
        manager = RAGManager.__new__(RAGManager)
        manager.framework = SimpleNamespace(secrets_manager=Vault(names).secrets)
        manager.config = Config()
        return manager

    def test_the_key_in_the_service_is_its_stand_in_and_its_requests_go_through_it(self, tmp_path, forwarded):
        from orchestrator.Core.rag_manager import QDRANT_SERVICE_KEY
        manager = self.manager(tmp_path, ["qdrant_api_key"])
        url = "https://q.example.org:6333"
        key = manager._server_api_key(url)
        assert key == QDRANT_SERVICE_KEY
        options = manager._server_options(url, key)
        assert options["check_compatibility"] is False and options["trust_env"] is False
        import httpx
        forwarded.replies.append(answer(b'{"result": {"collections": []}, "status": "ok", "time": 0.0}'))
        with httpx.Client(transport=options["transport"], headers={"api-key": key}) as http:
            assert http.get(url + "/collections").json()["status"] == "ok"
        call = forwarded.calls[0]
        assert call["secret"] == "qdrant_api_key" and call["put"] == {"header": "api-key", "prefix": ""}
        assert "api-key" not in {k.lower() for k in call["headers"]}

    def test_without_a_key_in_the_service_a_remote_server_is_refused_as_before(self, tmp_path):
        from orchestrator.Core.rag_manager import KnowledgeBaseError
        with pytest.raises(KnowledgeBaseError, match="needs an API key"):
            self.manager(tmp_path, [])._server_api_key("https://q.example.org:6333")
        manager = self.manager(tmp_path, [])
        assert manager._server_api_key("http://localhost:6333") is None
        assert manager._server_options("http://localhost:6333", None) == {}
