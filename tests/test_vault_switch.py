"""
The switch of the person's vault to the store service, part 3e-2a (docs/DESIGN.md, Secrets, sign-in and accounts;
decision round 160): store_service/vault_switch.py chooses the vault object from the marker, Core/secret_send.py sends a
secret's call through the service's forwarder (or adds the key itself for the own vault), and the first readers use it:
GitHub, the web search, the model ranking, the balance check, the presence checks and the person's keys. No value of a
vault in the service ever comes into the framework's process here.
"""

import queue
import threading
from types import SimpleNamespace

import pytest

from orchestrator.Core import account_balance, github_pull_request as pr, github_upstream as gh, model_ranking
from orchestrator.Core import secret_send, web_search
from orchestrator.Core.secret_send import Sent, SendFailed
from orchestrator.store_service import forward_client
from orchestrator.store_service.forward_client import ForwardedResponse, ForwardFailed
from orchestrator.store_service.marker import OWN, SERVICE, UNKNOWN, Where
from orchestrator.store_service.secrets_client import SecretStaysInService, ServiceSecrets
from orchestrator.store_service.vault_switch import framework_vault, in_service

TOKEN = "ghp_" + "a" * 36
OTHER = "tvly-" + "b" * 32


class ServiceVault:
    """The service's side of `secrets.list` for ServiceSecrets: names, hosts and tags, never a value."""

    def __init__(self, entries):
        self.entries = dict(entries)   # name -> tag
        self.calls = []

    def __call__(self, op, **fields):
        self.calls.append(op)
        if op == "secrets.list":
            return {"secrets": [{"name": n, "hosts": [], "tag": t} for n, t in self.entries.items()]}
        raise AssertionError(f"unexpected request {op}")


def service_secrets(entries):
    return ServiceSecrets(call=ServiceVault(entries))


def answer(status=200, body=b"{}", headers=(), failure=None):
    frames: "queue.Queue" = queue.Queue()
    if body:
        frames.put(("chunk", body))
    frames.put(("error", failure) if failure is not None else ("end", None))
    return ForwardedResponse(status, "", list(headers), frames, threading.Event())


@pytest.fixture
def forwarded(monkeypatch):
    """The forwarder stand-in: records each call and answers from `replies` (a list, first one first)."""
    calls, replies = [], []

    def forward(secret, method, url, *, headers=None, body=None, put=None, timeout=60.0, call=None):
        calls.append({"secret": secret, "method": method, "url": url, "headers": dict(headers or {}), "body": body,
                      "put": put, "timeout": timeout})
        reply = replies.pop(0) if replies else answer()
        if isinstance(reply, Exception):
            raise reply
        return reply
    monkeypatch.setattr(forward_client, "forward", forward)
    return SimpleNamespace(calls=calls, replies=replies)


class OwnVault:
    def __init__(self, values):
        self.values = dict(values)

    def get_secret(self, name):
        return self.values.get(name)


# --- the switch -------------------------------------------------------------------------------------------------------

class TestTheSwitch:
    def test_the_vault_is_the_services_client_once_it_moved_and_when_its_place_is_unknown(self):
        assert isinstance(framework_vault(None, where=lambda: Where(SERVICE, "moved")), ServiceSecrets)
        assert isinstance(framework_vault(None, where=lambda: Where(UNKNOWN, "no answer")), ServiceSecrets)

    def test_before_the_move_the_vault_stays_the_persons_own(self, tmp_path):
        from orchestrator.Core.secrets_manager import SecretsManager
        assert isinstance(framework_vault(tmp_path, where=lambda: Where(OWN, "not moved")), SecretsManager)

    def test_the_gui_names_itself_as_the_actor(self):
        vault = framework_vault(None, actor="gui", where=lambda: Where(SERVICE, "moved"))
        assert vault.actor == "gui"

    def test_the_services_client_starts_like_the_own_vault_and_never_gives_a_value(self):
        vault = service_secrets({"github_token": "t1"})
        assert vault.initialize() is True and vault.storage_error is None and in_service(vault)
        with pytest.raises(SecretStaysInService):
            vault.get_secret("github_token")
        assert not in_service(OwnVault({})) and not in_service(None)

    def test_the_vault_marker_is_its_own_file_next_to_the_knowledge_bases(self, tmp_path, monkeypatch):
        from orchestrator.store_service import marker
        monkeypatch.setattr(marker.client, "supported_here", lambda: True)
        monkeypatch.setattr(marker, "_is_root", lambda: False)
        folder = tmp_path / marker.own_name()
        folder.mkdir()
        (folder / marker.MARKER).write_text('{"moved": "2026-12-26"}', encoding="utf-8")
        assert marker.vault_where(root=tmp_path, set_up=lambda: True).place == OWN
        (folder / marker.VAULT_MARKER).write_text('{"moved": "2026-12-26"}', encoding="utf-8")
        assert marker.vault_where(root=tmp_path, set_up=lambda: True).place == SERVICE

    def test_the_move_writes_the_marker_the_switch_reads(self):
        from orchestrator.store_service import marker, vault_move
        assert vault_move.MARKER == marker.VAULT_MARKER


# --- sending with a secret --------------------------------------------------------------------------------------------

class TestSending:
    def test_the_own_vault_adds_the_key_and_the_callers_request_sends_it(self):
        seen = []

        def request(method, url, headers, body):
            seen.append((method, url, headers, body))
            return Sent(200, {}, b"ok")
        sent = secret_send.send(OwnVault({"k": TOKEN}), "k", "POST", "https://api.example.org/x", request=request,
                                headers={"Accept": "application/json"}, body=b"{}")
        assert sent is not None and sent.body == b"ok"
        assert seen == [("POST", "https://api.example.org/x", {"Accept": "application/json",
                                                               "Authorization": f"Bearer {TOKEN}"}, b"{}")]

    def test_the_own_vault_puts_the_key_in_a_header_of_its_own_or_the_query(self):
        seen = []

        def request(method, url, headers, body):
            seen.append((url, headers))
            return Sent(200)
        vault = OwnVault({"k": TOKEN})
        secret_send.send(vault, "k", "GET", "https://api.example.org/x", request=request,
                         put={"header": "x-api-key", "prefix": ""})
        secret_send.send(vault, "k", "GET", "https://api.example.org/x?a=1", request=request, put={"query": "key"})
        assert seen[0] == ("https://api.example.org/x", {"x-api-key": TOKEN})
        assert seen[1] == (f"https://api.example.org/x?a=1&key={TOKEN}", {})

    def test_a_secret_that_is_not_stored_sends_nothing(self, forwarded):
        def request(*_args):
            raise AssertionError("nothing is sent without the secret")
        assert secret_send.send(OwnVault({}), "k", "GET", "https://api.example.org", request=request) is None
        assert secret_send.send(service_secrets({}), "k", "GET", "https://api.example.org", request=request) is None
        assert secret_send.send(None, "k", "GET", "https://api.example.org", request=request) is None
        assert forwarded.calls == []

    def test_the_vault_in_the_service_sends_through_its_forwarder(self, forwarded):
        forwarded.replies.append(answer(201, b'{"a": 1}', [("Content-Type", "application/json")]))

        def request(*_args):
            raise AssertionError("the caller's own request is not used for the vault in the service")
        sent = secret_send.send(service_secrets({"k": "t"}), "k", "POST", "https://api.example.org/x",
                                request=request, headers={"Accept": "application/json"}, body=b"{}",
                                put={"header": "x-api-key", "prefix": ""}, seconds=12)
        assert sent is not None
        assert (sent.status, sent.headers, sent.json()) == (201, {"content-type": "application/json"}, {"a": 1})
        assert forwarded.calls == [{"secret": "k", "method": "POST", "url": "https://api.example.org/x",
                                    "headers": {"Accept": "application/json"}, "body": b"{}",
                                    "put": {"header": "x-api-key", "prefix": ""}, "timeout": 12}]

    def test_a_refusal_of_the_service_is_said_with_its_code(self, forwarded):
        forwarded.replies.append(ForwardFailed("the host is not one the secret was stored for", "host_not_bound"))
        with pytest.raises(SendFailed) as e:
            secret_send.send(service_secrets({"k": "t"}), "k", "GET", "https://elsewhere.example.org",
                             request=lambda *a: Sent(200))
        assert e.value.code == "host_not_bound"

    def test_an_answer_larger_than_the_limit_is_refused(self, forwarded):
        forwarded.replies.append(answer(200, b"x" * 100))
        with pytest.raises(SendFailed, match="larger"):
            secret_send.send(service_secrets({"k": "t"}), "k", "GET", "https://api.example.org",
                             request=lambda *a: Sent(200), limit=10)

    def test_stored_asks_the_service_without_reading_a_value(self):
        vault = service_secrets({"k": "t"})
        assert secret_send.stored(vault, "k") and not secret_send.stored(vault, "other")
        assert vault._call.calls and set(vault._call.calls) == {"secrets.list"}
        assert secret_send.stored(OwnVault({"k": TOKEN}), "k") and not secret_send.stored(OwnVault({}), "k")
        assert not secret_send.stored(None, "k")

    def test_the_persons_keys_are_the_services_once_the_vault_moved(self):
        from orchestrator.Core.community_pack import UserKeys
        from orchestrator.store_service.keys_client import ServiceKeys
        from orchestrator.Core.person_keys import user_keys
        assert isinstance(user_keys(service_secrets({})), ServiceKeys)
        assert isinstance(user_keys(OwnVault({})), UserKeys)


# --- the readers ------------------------------------------------------------------------------------------------------

class Config(dict):
    def get(self, key, default=None):
        return dict.get(self, key, default)


@pytest.fixture(autouse=True)
def no_waits():
    gh._LIMITS.clear()
    yield
    gh._LIMITS.clear()


def framework(vault, **config):
    return SimpleNamespace(config=Config(offline_mode=False, **config), secrets_manager=vault)


class TestGitHub:
    def test_the_reader_names_the_secret_and_the_service_sends_it(self, forwarded):
        forwarded.replies.append(answer(200, b'{"number": 7, "title": "t", "state": "open", "body": ""}'))
        fw = framework(service_secrets({"github_token": "t1"}))
        reader = gh.reader_for(fw)
        assert (reader.token, reader.secret) == ("", "github_token") and reader.has_token()
        reader._call("core", "GET", "/repos/ggml-org/llama.cpp/issues/7")
        call = forwarded.calls[0]
        assert call["secret"] == "github_token" and call["url"] == gh.API + "/repos/ggml-org/llama.cpp/issues/7"
        assert "Authorization" not in call["headers"]

    def test_a_move_within_githubs_api_is_followed_and_one_elsewhere_is_not(self, forwarded):
        moved = gh.API + "/repositories/1/issues/7"
        forwarded.replies.extend([answer(301, b"", [("Location", moved)]), answer(200, b"{}")])
        reader = gh.reader_for(framework(service_secrets({"github_token": "t1"})))
        reader._call("core", "GET", "/repos/old/name/issues/7")
        assert [c["url"] for c in forwarded.calls] == [gh.API + "/repos/old/name/issues/7", moved]
        forwarded.replies.append(answer(302, b"", [("Location", "https://elsewhere.example.org/x")]))
        with pytest.raises(gh.UpstreamError):
            reader._call("core", "GET", "/repos/a/b")
        assert len(forwarded.calls) == 3

    def test_a_refusal_of_the_service_is_said_as_githubs_error(self, forwarded):
        forwarded.replies.append(ForwardFailed("the host is not one the secret was stored for", "host_not_bound"))
        reader = gh.reader_for(framework(service_secrets({"github_token": "t1"})))
        with pytest.raises(gh.UpstreamError, match="store service failed: the host is not one"):
            reader._call("core", "GET", "/repos/a/b")

    def test_without_a_stored_token_the_reader_reads_anonymously(self, forwarded):
        reader = gh.reader_for(framework(service_secrets({})))
        assert reader.secret == "" and not reader.has_token()

    def test_the_read_token_falls_back_to_the_pull_request_token_in_the_service(self):
        assert gh.read_secret(framework(service_secrets({"github_pr_token": "t"}))) == "github_pr_token"

    def test_a_token_that_may_write_is_chosen_by_name_in_the_service(self):
        assert pr.pr_secret(framework(service_secrets({"github_pr_token": "a", "github_token": "b"}))) == \
            "github_pr_token"
        assert pr.pr_secret(framework(service_secrets({"github_token": "b"}))) == "github_token"
        assert pr.pr_secret(framework(service_secrets({}))) == ""
        writer = pr.writer_for(framework(service_secrets({"github_token": "b"})))
        assert writer.secret == "github_token" and writer.token == ""


class TestWebSearch:
    def test_an_apis_key_is_put_in_by_the_service_and_never_built_into_the_request(self, forwarded):
        forwarded.replies.append(answer(200, b'{"results": [{"url": "https://a.example.org", "title": "A", '
                                             b'"content": "x"}]}'))
        search = web_search.for_framework(framework(service_secrets({"web_search_tavily_key": "t"})))
        assert search.has_secret("web_search_tavily_key") and not search.has_secret("web_search_exa_key")
        rows = search._api("tavily", "rk3588 npu", 3)
        assert rows and rows[0][0] == "https://a.example.org"
        call = forwarded.calls[0]
        assert call["secret"] == "web_search_tavily_key" and call["url"] == "https://api.tavily.com/search"
        assert call["put"] == {"header": "Authorization", "prefix": "Bearer "}
        assert "Authorization" not in call["headers"] and b"rk3588 npu" in call["body"]

    def test_a_key_in_a_header_of_its_own_is_put_there(self, forwarded):
        forwarded.replies.append(answer(200, b'{"results": []}'))
        search = web_search.for_framework(framework(service_secrets({"web_search_exa_key": "t"})))
        search._api("exa", "q", 3)
        assert forwarded.calls[0]["put"] == {"header": "x-api-key", "prefix": ""}
        assert all(k.lower() != "x-api-key" for k in forwarded.calls[0]["headers"])

    def test_every_provider_names_the_header_its_build_puts_the_key_into(self):
        for provider in web_search.PROVIDERS.values():
            request = provider.build("q", 3, OTHER, {k: "zone" for k in provider.needs})
            header, prefix = provider.put
            assert request.headers.get(header) == prefix + OTHER, provider.name

    def test_the_status_says_whether_a_key_is_saved_without_reading_it(self):
        status = web_search.status(web_search.for_framework(framework(service_secrets({"web_search_brave_key": "t"}))))
        saved = {a["name"]: a["key_saved"] for a in status["apis"]}
        assert saved["brave"] is True and saved["tavily"] is False


class TestModelRanking:
    def test_the_rankings_key_is_put_in_by_the_service(self, forwarded):
        forwarded.replies.append(answer(200, b'{"data": []}'))
        get = model_ranking._service_get(service_secrets({model_ranking.SECRET: "t"}), "ranking")
        assert get("https://artificialanalysis.ai/api/x?page=1", {"x-api-key": model_ranking.IN_SERVICE}) == \
            b'{"data": []}'
        call = forwarded.calls[0]
        assert call["put"] == {"header": "x-api-key", "prefix": ""} and call["headers"] == {}

    def test_a_refusal_is_said_as_the_rankings(self, forwarded):
        forwarded.replies.append(answer(401, b""))
        get = model_ranking._service_get(service_secrets({model_ranking.SECRET: "t"}), "ranking")
        with pytest.raises(model_ranking.RankingError, match="HTTP 401"):
            get("https://artificialanalysis.ai/api/x", {})


class TestBalance:
    def test_a_key_in_the_service_is_known_by_its_tag(self):
        fw = framework(service_secrets({"openrouter_management_key": "t1"}))
        assert account_balance._secret(fw, "openrouter_management_key") == account_balance.SERVICE_KEY + "t1"
        assert account_balance._secret(fw, "other") == ""

    def test_a_changed_key_in_the_service_reads_the_balance_again(self, tmp_path):
        way = next(w for w in account_balance.WAYS if w.id == "deepseek")
        raw = b'{"balance_infos": [{"currency": "USD", "total_balance": "5"}]}'
        reads = []

        def get(url, key):
            reads.append(key)
            return raw
        key = account_balance.SERVICE_KEY + "t1"
        assert account_balance.read_way(tmp_path, way, key, get=get).state == "ok"
        account_balance.read_way(tmp_path, way, key, get=get)
        assert len(reads) == 1, "the same tag: the kept balance"
        account_balance.read_way(tmp_path, way, account_balance.SERVICE_KEY + "t2", get=get)
        assert len(reads) == 2, "another tag: another key, read again"

    def test_the_balance_is_read_through_the_service(self, forwarded):
        forwarded.replies.append(answer(200, b"{}"))
        get = account_balance._service_get(service_secrets({"k": "t"}), "k")
        assert get("https://openrouter.ai/api/v1/credits", account_balance.SERVICE_KEY + "t") == b"{}"
        assert forwarded.calls[0]["secret"] == "k" and "Authorization" not in forwarded.calls[0]["headers"]

    def test_a_refused_read_keeps_its_status_and_wait(self, forwarded):
        from orchestrator.utils.download import DownloadError
        forwarded.replies.append(answer(429, b"", [("Retry-After", "30")]))
        get = account_balance._service_get(service_secrets({"k": "t"}), "k")
        with pytest.raises(DownloadError) as e:
            get("https://openrouter.ai/api/v1/credits", "")
        assert (e.value.status, e.value.retry_after) == (429, "30")


class TestPresenceAndKeys:
    def test_the_status_tool_sees_a_hugging_face_token_in_the_service(self):
        from orchestrator.tools.tools_status import ai_access_section
        fw = SimpleNamespace(secrets_manager=service_secrets({"hf_token": "t"}), ditto_manager=None)
        assert ai_access_section(fw, lambda: None).hf_token_stored is True

    def test_the_board_signer_and_the_archives_key_come_from_the_service(self, monkeypatch):
        from orchestrator.Core import community_pack, model_archive
        from orchestrator.store_service import keys_client

        class Key:
            def public_key(self):
                return "public"
        monkeypatch.setattr(keys_client.ServiceKeys, "signing_key", lambda self: Key())
        vault = service_secrets({community_pack.UserKeys.SIGNING_SECRET: "t"})
        from orchestrator.Core.person_keys import board_signer
        assert isinstance(board_signer(vault).private_key, Key)
        monkeypatch.setattr(model_archive, "_secrets", lambda fw: vault)
        assert model_archive.own_public_key(None) == "public"
        monkeypatch.setattr(model_archive, "_secrets", lambda fw: service_secrets({}))
        assert model_archive.own_public_key(None) is None, "no key is made in the service only to compare it"


class TestStoringAfterTheMove:
    def test_a_secret_stored_without_hosts_gets_the_hosts_its_use_sends_it_to(self):
        seen = []

        def call(op, **fields):
            seen.append((op, fields))
            return {}
        from orchestrator.Core.secret_hosts import hosts_for
        config = Config(qdrant_url="https://qdrant.example.org:6333")
        vault = ServiceSecrets(call=call, actor="gui", hosts_of=lambda name: hosts_for(name, config=config))
        assert vault.set_secret("hf_token", "t") and vault.set_secret("qdrant_api_key", "t")
        assert vault.set_secret("my_own_note", "t") and vault.set_secret("hf_token", "t", hosts=["other.example.org"])
        hosts = [fields["hosts"] for _op, fields in seen]
        from orchestrator.Core.hf_hub import HUB_HOST
        assert hosts == [[HUB_HOST], ["qdrant.example.org:6333"], [], ["other.example.org"]]
        assert {fields["actor"] for _op, fields in seen} == {"gui"}

    def test_the_vault_object_carries_the_host_rule_and_the_interface(self):
        def rule(name):
            return ["q.example.org"]
        vault = framework_vault(None, actor="gui", where=lambda: Where(SERVICE, "moved"), hosts_of=rule)
        assert vault.hosts_of is rule and vault.actor == "gui"
        assert ServiceSecrets(call=lambda op, **f: {}).hosts_of is None, "without the rule: no hosts"

    def test_the_framework_gives_the_rule_of_the_move(self):
        from pathlib import Path
        source = (Path(__file__).resolve().parents[1] / "orchestrator" / "Core" / "framework.py").read_text(
            encoding="utf-8")
        assert "hosts_of=framework_hosts(self.config)" in source
        cli = (Path(__file__).resolve().parents[1] / "orchestrator" / "cli.py").read_text(encoding="utf-8")
        assert "hosts_of=framework_hosts(config)" in cli

    def test_the_gui_starts_the_framework_as_the_gui(self):
        from pathlib import Path
        source = (Path(__file__).resolve().parents[1] / "orchestrator" / "gui" / "main_window.py").read_text(
            encoding="utf-8")
        assert "FrameworkManager()" not in source and source.count('FrameworkManager(interface="gui")') == 2
