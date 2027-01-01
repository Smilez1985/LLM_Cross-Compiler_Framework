#!/usr/bin/env python3
"""
LLMClient: picks provider and model per task from the settings, builds the adapter, keeps personal data away
from cloud providers, retries what is worth retrying and falls back along ai_fallback_chain.

Settings (all optional except ai_provider):
  ai_provider            preset id from configs/llm_providers.yml (old values such as "OpenAI" still work)
  ai_model               model for every task; ai_model_<task> (chat, tools, json, healing) wins over it
  ai_base_url            endpoint for presets that allow one (Ollama, custom); ai_base_url_<provider> per provider
  ai_auth / ai_auth_<provider>   a sign-in method id of the preset (api_key, ant_profile, none, ...; default:
                         the first usable method in the catalog's order; opt-in methods such as ant_profile only
                         through ai_auth_<provider>). Keys come from the vault, else from the environment variables
                         the catalog lists for the method (shown as the source); see orchestrator/llm/auth/.
  ai_oauth_profile       `ant auth login` profile for Claude when ai_auth_anthropic is ant_profile (default: the
                         CLI's active profile)
  ai_anthropic_workspace_id   wrkspc_... for Claude API keys that are valid in every workspace of the organization
                         (sent with the API key to the Claude API only; an `ant` profile keeps its own workspace).
                         While set it wins over the workspace ID stored with the key.
  ai_effort / ai_effort_<task>   low | medium | high | xhigh | max
  ai_fallback_chain      e.g. ["local"] or ["ollama:qwen3.5:4b"]; tried on refusals and outages
  ai_security_level      STRICT | BALANCED | OFF for cloud providers (local ones are never filtered)
  ai_timeout             seconds per request (default 600)
  ai_max_retry_wait      longest Retry-After the client waits for (default 30 s); longer waits are raised
  offline_mode           only local providers are used

The "local" provider talks to the managed llama-server (orchestrator.runtime): base_url, the per-start API key
and the loaded model are read from the running server's state for every call, so a server started or
restarted by the CLI or the GUI is picked up without configuration. set_runtime_endpoint() overrides that.
"""

import ipaddress
import os
import random
import secrets
import tempfile
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple, Union
from urllib.parse import urlparse

from orchestrator.llm.auth.resolver import CredentialResolver, ResolvedCredential
from orchestrator.llm.auth.store import CredentialStore
from orchestrator.llm.catalog import Catalog, ProviderPreset, load_catalog
from orchestrator.llm.errors import LLMError, NotConfigured, ProviderUnavailable, Refused
from orchestrator.llm.filter_report import FilterReport
from orchestrator.llm.privacy import PrivacyFilter, normalize_level, restore, restore_obj, without_secrets
from orchestrator.llm.providers import adapter_class
from orchestrator.llm.types import EFFORTS, TASKS, ChatRequest, ChatResult, Message, ModelInfo, TokenCount
from orchestrator.security.redaction import SecretStr, reveal
from orchestrator.utils.locality import offline_mode
from orchestrator.utils.logging import get_logger
from orchestrator.utils.said import catalog_said, say

MAX_RETRIES = 2  # the SDKs' own retries are switched off (max_retries=0), so attempts never multiply
MANAGED_RUNTIME_PROVIDER = "local"  # preset served by the managed llama-server

# (base_url, api_key, model) of a running local server
RuntimeEndpoint = Tuple[str, Union[str, SecretStr, None], Optional[str]]


def is_loopback_url(url: Optional[str]) -> bool:
    host = (urlparse(url or "").hostname or "").lower()
    if host == "localhost" or host.endswith(".localhost"):
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def offline_http_client(config: Any, *, offline: bool = True):
    """The pinned SDK client (openai_compat servers: Ollama, the managed local model, a custom server): no proxy from
    the environment, and every connection goes only to the local addresses the network-locality rule checked for its
    host (utils/locality.connect_addresses, from the cache, so a DNS answer that changes after the check cannot reach a
    public host, also not through a redirect; a name with local and public addresses only to its local ones, round 26
    Q4), tried in turn as the system's own connection would (a name with an IPv6 and an IPv4 address in the own
    network, a server that listens on one of them only); when every one failed, the lookup is dropped
    (locality.forget), so the next try asks the resolver again. A localhost name goes to the loopback addresses: a
    system that asks a DNS server for *.localhost never decides where it goes. A host that is not local is refused
    when the connection is opened (LocalityRefused, which map_openai_error turns into the plain refusal).

    In offline mode (`offline` True) `config` holds the person's opt-outs (offline mode's reach); online, a server
    labelled local by its address (location "auto": ProviderPreset.is_local) gets this client with `config` None and
    `offline` False: the label without the opt-outs (check_location) then holds for the connection too, so prompts
    sent without the privacy filter never reach a public address."""
    import httpcore2
    import httpx2
    import openai
    from orchestrator.security.http import pinned_transport
    transport = pinned_transport(config, "the AI provider's server", httpx=httpx2, httpcore=httpcore2, offline=offline)
    return openai.DefaultHttpxClient(trust_env=False, transport=transport)


@dataclass(frozen=True)
class Target:
    """A resolved provider + model + endpoint for one call (never contains the key)."""
    preset: ProviderPreset
    model: str
    base_url: Optional[str]
    auth: str
    local: bool

    @property
    def provider(self) -> str:
        return self.preset.id


# Where the store service puts a provider's key (store_service/forwarder.placement), per adapter family: the header its
# SDK sends the key in; every other family sends it as Authorization: Bearer (the forwarder's default).
SERVICE_PUT: Dict[str, Dict[str, str]] = {"anthropic": {"header": "x-api-key", "prefix": ""}}
SERVICE_MAX_SECONDS = 600.0   # the forwarder's own limit (forwarder.MAX_TIMEOUT)


def service_http_client(secret: str, adapter: str, seconds: float):
    """The SDK client of a call whose credential is kept in the store service llmcf-store (part 3e-2c): every request
    goes through its forwarder, which puts the key `secret` in (SERVICE_PUT) and sends it only to the hosts it was
    stored for, at the addresses it checks when it connects; the SDK's own placeholder header is not sent on."""
    import httpx2

    from orchestrator.store_service.forward_client import service_transport
    transport = service_transport(httpx2, secret, put=SERVICE_PUT.get(adapter),
                                  timeout=min(float(seconds), SERVICE_MAX_SECONDS))
    return httpx2.Client(transport=transport, follow_redirects=False, trust_env=False)


class LLMClient:
    def __init__(self, config_manager: Any, secrets_manager: Any = None, *, catalog: Optional[Catalog] = None,
                 state_dir: Optional[Path] = None, http_client: Any = None,
                 sleep: Callable[[float], None] = time.sleep, adapter_options: Optional[Dict[str, Dict]] = None,
                 runtime_resolver: Optional[Callable[[str], Optional[RuntimeEndpoint]]] = None):
        self.logger = get_logger("LLMClient")
        self.config = config_manager
        self.secrets = secrets_manager
        self.catalog = catalog or load_catalog(user_dir=getattr(config_manager, "config_dir", None))
        self._state_dir = Path(state_dir) if state_dir else None
        self.http_client = http_client          # tests and proxies: an httpx2.Client for both SDKs
        self.sleep = sleep
        self.adapter_options = adapter_options or {}  # extra constructor arguments per adapter family
        self._runtime: Dict[str, RuntimeEndpoint] = {}
        # Looks up the endpoint of a running local server per call; default: the managed llama-server.
        self.runtime_resolver = runtime_resolver or self._managed_runtime_endpoint
        self._loopback_http = None
        self._offline_http = None
        self._located_http = None   # online: the pinned client of a server labelled local by its address
        self._service_http: Dict[Tuple[str, str], Any] = {}   # (secret, adapter) -> service_http_client
        self._adapters: Dict[tuple, Tuple[Any, Any]] = {}   # cache key -> (adapter, the credential it was made for)
        self._state_cache: Dict[str, SecretStr] = {}
        self._lock = threading.Lock()
        # Credentials: vault records and their metadata (next to the vault), resolved per call.
        self.credentials = CredentialStore(secrets_manager, state_dir=lambda: self._state_path(""))
        self.resolver = CredentialResolver(self.credentials, setting=self._setting, runtime_key=self._runtime_key)

    # --- settings ---------------------------------------------------------------------------------------------
    def _setting(self, key: str, default: Any = None) -> Any:
        """A value the user set (file, environment, GUI). Schema defaults do not count: the default ai_model
        belongs to the default provider and would be wrong for any other."""
        values = getattr(self.config, "config_values", None)
        if isinstance(values, dict):
            entry = values.get(key)
            if entry is None or getattr(getattr(entry, "source", None), "source_type", "") == "default":
                return default
            value = entry.value
        else:
            try:
                value = self.config.get(key, None)
            except Exception:
                value = None
        return default if value in (None, "", []) else value

    def _flag(self, key: str) -> bool:
        try:
            return bool(self.config.get(key, False))
        except Exception:
            return False

    def primary_provider(self) -> ProviderPreset:
        name = self._setting("ai_provider")
        if name is None:
            try:
                name = self.config.get("ai_provider", None)
            except Exception:
                name = None
        preset = self.catalog.get(name)
        if preset is None:
            raise self._unknown_provider(name)
        return preset

    def is_primary(self, preset: ProviderPreset) -> bool:
        """Whether `preset` is the provider in ai_provider (False while that setting names no provider)."""
        try:
            return self.primary_provider().id == preset.id
        except LLMError:
            return False

    def _unknown_provider(self, name: Any) -> NotConfigured:
        removed = self.catalog.removed_message(name)
        if removed:
            return NotConfigured(removed, code="provider.removed")
        return NotConfigured(say("llmerr.unknown_provider", name=name, names=", ".join(self.catalog.ids())))

    def set_runtime_endpoint(self, provider: str, base_url: Optional[str], api_key: Optional[str] = None,
                             model: Optional[str] = None) -> None:
        """Endpoint (and loaded model) of a running local server, e.g. the managed llama-server; base_url None
        removes it. Kept in memory only, the key as a SecretStr."""
        pid = self.catalog.resolve_id(provider) or provider
        with self._lock:
            if base_url:
                self._runtime[pid] = (base_url, SecretStr.wrap(api_key), model)
            else:
                self._runtime.pop(pid, None)

    def _managed_runtime_endpoint(self, provider: str) -> Optional[RuntimeEndpoint]:
        """The managed llama-server of this user (started by `llm-cli ditto runtime start` or the GUI)."""
        if provider != MANAGED_RUNTIME_PROVIDER:
            return None
        from orchestrator.runtime.llama_server import managed_endpoint
        endpoint = managed_endpoint(self._state_path(""))
        return (endpoint.base_url, endpoint.api_key, endpoint.model) if endpoint else None

    def _runtime_endpoint(self, preset: ProviderPreset) -> Optional[RuntimeEndpoint]:
        with self._lock:
            endpoint = self._runtime.get(preset.id)
        if endpoint:
            return endpoint
        try:
            return self.runtime_resolver(preset.id)
        except Exception as e:  # a broken state file must not break the other providers
            self.logger.warning(f"Could not read the local server state for {preset.id}: {e.__class__.__name__}")
            return None

    def _base_url(self, preset: ProviderPreset, primary: bool) -> Optional[str]:
        if preset.runtime_endpoint:
            endpoint = self._runtime_endpoint(preset)
            if not endpoint:
                hint = (say("llmerr.start_local", command="llm-cli ditto runtime start")
                        if preset.id == MANAGED_RUNTIME_PROVIDER else "")
                raise NotConfigured(say("llmerr.local_not_running", label=catalog_said(preset.label), hint=hint),
                                    provider=preset.id)
            return endpoint[0]
        if preset.base_url_configurable:
            return (self._setting(f"ai_base_url_{preset.id}") or (self._setting("ai_base_url") if primary else None)
                    or preset.base_url)
        return preset.base_url  # cloud endpoints are fixed: a leftover custom URL must never receive their key

    def endpoint(self, preset: ProviderPreset) -> Optional[str]:
        """The base URL a call to `preset` uses; raises NotConfigured for a local server that is not running."""
        return self._base_url(preset, self.is_primary(preset))

    def _runtime_key(self, preset: ProviderPreset) -> Optional[str]:
        """The per-start key of the running local server of a runtime_endpoint preset."""
        if not preset.runtime_endpoint:
            return None
        return reveal((self._runtime_endpoint(preset) or (None, None, None))[1])

    def chosen_method(self, preset: ProviderPreset, primary: Optional[bool] = None) -> Tuple[Optional[str], bool]:
        """The sign-in method the user chose (ai_auth_<provider>, or ai_auth for the primary provider) and whether
        it names this provider (only then may it be an opt-in method such as an `ant` profile)."""
        own = self._setting(f"ai_auth_{preset.id}")
        if own:
            return str(own).strip(), True
        if primary is None:
            primary = self.is_primary(preset)
        shared = self._setting("ai_auth") if primary else None
        return (str(shared).strip() if shared else None), False

    def _auth(self, preset: ProviderPreset, primary: bool, base_url: Optional[str]) -> str:
        """The sign-in method: the one the user chose, else the first usable one in the catalog's order. Opt-in
        methods (an `ant` profile) are never picked automatically, so a profile on disk cannot switch the billed
        account."""
        chosen, explicit = self.chosen_method(preset, primary)
        return self.resolver.select(preset, chosen=chosen, explicit=explicit, base_url=base_url).id

    def _model(self, preset: ProviderPreset, task: str, primary: bool, explicit: Optional[str]) -> str:
        if explicit:
            return explicit
        if preset.runtime_endpoint:
            loaded = (self._runtime_endpoint(preset) or (None, None, None))[2]
            if loaded:
                return loaded  # the model the local server has loaded is the only one it serves
        if primary:
            for key in (f"ai_model_{task}", "ai_model"):
                value = self._setting(key)
                if value and not self._foreign_model(preset, str(value)):
                    return str(value)
        model = preset.model_for(task)
        if not model:
            raise NotConfigured(say("llmerr.choose_model", label=catalog_said(preset.label)), provider=preset.id)
        return model

    def _foreign_model(self, preset: ProviderPreset, model: str) -> bool:
        """A model id that is a known default of another fixed-catalog provider (left over after switching)."""
        if preset.adapter == "openai_compat" and preset.id not in ("google", "deepseek"):
            return False  # routers and local servers take any id
        if model in preset.suggested_models or model in preset.models.values():
            return False
        for other in self.catalog.providers.values():
            if other.id != preset.id and (model in other.suggested_models or model in other.models.values()):
                self.logger.warning(f"Model '{model}' belongs to {other.label}; using the {preset.label} default.")
                return True
        return False

    def resolve(self, task: str = "chat", provider: Optional[str] = None, model: Optional[str] = None) -> Target:
        """Provider, model, endpoint and sign-in method for a task (or for an explicit provider[:model])."""
        primary_preset = self.primary_provider()
        preset = self.catalog.get(provider) if provider else primary_preset
        if preset is None:
            raise self._unknown_provider(provider)
        primary = preset.id == primary_preset.id
        base_url = self._base_url(preset, primary)
        local = preset.is_local(base_url)   # where the server stands: the privacy filter, never the opt-outs (Q3)
        if offline_mode(self.config):
            # the one network-locality rule (utils/locality.py): a cloud provider never, Ollama and a custom server
            # only at an address on this computer or in the person's own network (or one the person counts as local)
            refusal = preset.offline_refusal(base_url, self.config)
            if refusal is not None:
                raise NotConfigured(refusal.text, provider=preset.id).with_steps(*refusal.steps)
        return Target(preset=preset, model=self._model(preset, task, primary, model), base_url=base_url,
                      auth=self._auth(preset, primary, base_url), local=local)

    def fallback_targets(self, task: str) -> List[Tuple[str, Optional[str]]]:
        chain = self._setting("ai_fallback_chain") or []
        if isinstance(chain, str):
            chain = [c.strip() for c in chain.split(",") if c.strip()]
        out = []
        for entry in chain:
            provider, _, model = str(entry).partition(":")
            out.append((provider, model or None))
        return out

    # --- adapters ---------------------------------------------------------------------------------------------
    def credential(self, target: Target) -> ResolvedCredential:
        """The credential for the target's sign-in method (key, profile, token provider); repr shows no value."""
        return self.resolver.resolve(target.preset, target.auth, target.base_url)

    def adapter(self, target: Target):
        """The adapter for a resolved target. For a running local server (runtime_endpoint presets) URL and key are
        read again, together: a server restarted since resolve() has a new port and a new key, and the new key must
        never go to the old port (another program may hold it now), so a changed URL is refused (ProviderUnavailable,
        which chat() treats like an outage)."""
        if target.preset.runtime_endpoint:
            endpoint = self._runtime_endpoint(target.preset)
            if not endpoint or endpoint[0] != target.base_url:
                raise ProviderUnavailable(say("llmerr.local_restarted", label=catalog_said(target.preset.label)),
                                          provider=target.provider)
            credential = self.resolver.resolve(target.preset, target.auth, target.base_url, runtime_key=endpoint[1])
        else:
            credential = self.credential(target)  # raises before any request: no key, admin key, bad workspace ID
        # the location resolve() judged: the privacy filter of this call (_call) and its client come from one check
        return self.adapter_for(target.preset, target.base_url, credential, local=target.local)

    def adapter_for(self, preset: ProviderPreset, base_url: Optional[str], credential: ResolvedCredential, *,
                    local: Optional[bool] = None):
        """The adapter for an explicit credential (also one that is not stored yet: the sign-in check). `local`: where
        the server stands as the caller judged it for the privacy filter (adapter() passes the target's), so a call
        without the filter always gets the pinned client of a server labelled local by its address, also when the
        name's answer changed since (the pinned client judges it again when it connects); None judges it here."""
        options = dict(self.adapter_options.get(preset.adapter, {}))
        if preset.adapter == "anthropic":
            options.update(auth="ant_profile" if credential.kind == "anthropic_profile" else "api_key",
                           oauth_profile=credential.profile, workspace_id=credential.workspace_id)
        elif preset.adapter == "openai_responses":
            options.update(prompt_cache_key=self.install_id())
        offline = offline_mode(self.config)   # an adapter made online is never reused offline (its client differs)
        target = Target(preset=preset, model="", base_url=base_url, auth=credential.method,
                        local=preset.is_local(base_url) if local is None else bool(local))
        # nor one made while the address counted as local, once it does not (its client differs too)
        key = (preset.id, base_url, credential.method, credential.fingerprint, repr(sorted(options.items(), key=str)),
               offline, target.local)
        # The API key is no part of the cache key (nothing derived from it is kept): an adapter is reused only for the
        # same API key, compared with the credential it was made for, and one made for another API key is replaced.
        with self._lock:
            cached = self._adapters.get(key)
            adapter = cached[0] if cached is not None and credential.same_key(cached[1]) else None
            if adapter is None:
                cls = adapter_class(preset.adapter)
                adapter = cls(preset, base_url=base_url, api_key=credential.api_key, credential=credential,
                              http_client=self._http_client_for(target, credential),
                              timeout=float(self._setting("ai_timeout", 600)), **options)
                self._adapters[key] = (adapter, credential)
        return adapter

    def _http_client_for(self, target: Target, credential: Optional[ResolvedCredential] = None):
        """Loopback servers are reached directly: an HTTP(S)_PROXY from the environment would otherwise receive
        the prompts and the local server's key (the SDKs' default clients honour those variables). In offline mode
        every server is reached directly and only at the addresses the locality rule checked, with the person's
        opt-outs (offline_http_client: a DNS answer that changes between the check and the connection cannot reach a
        public host). Online, a server labelled local by its address (a custom server; its prompts go without the
        privacy filter) is reached the same way without the opt-outs, so the label holds for the connection: a name
        with local and public addresses only at its local ones (round 26 Q3, Q4). A credential kept in the store service
        (its stand-in) is always sent through the service (service_http_client), which checks the addresses itself."""
        secret = credential.service_secret if credential is not None else None
        if secret:   # adapter_for holds self._lock while it asks
            key = (secret, target.preset.adapter)
            if key not in self._service_http:
                self._service_http[key] = service_http_client(secret, target.preset.adapter,
                                                              float(self._setting("ai_timeout", 600)))
            return self._service_http[key]
        if self.http_client is not None or target.preset.adapter != "openai_compat":
            return self.http_client
        if offline_mode(self.config) and target.base_url:
            if self._offline_http is None:
                self._offline_http = offline_http_client(self.config)
            return self._offline_http
        # labelled local by its address (location "auto": ProviderPreset.is_local), as `target` says; not
        # judged a second time here, so the client always fits the privacy filter the caller decided with target.local
        if target.local and target.base_url and not is_loopback_url(target.base_url) \
                and getattr(target.preset, "location", "") == "auto":
            if self._located_http is None:
                self._located_http = offline_http_client(None, offline=False)
            return self._located_http
        if not is_loopback_url(target.base_url):
            return self.http_client
        if self._loopback_http is None:
            import openai
            self._loopback_http = openai.DefaultHttpxClient(trust_env=False)
        return self._loopback_http

    def list_models(self, provider: Optional[str] = None) -> List[ModelInfo]:
        """Live model list of a provider (the preset's suggestions where there is no list endpoint)."""
        return self.adapter(self.resolve("chat", provider=provider)).list_models()

    # --- per-install state ------------------------------------------------------------------------------------
    def _state_path(self, name: str) -> Path:
        base = self._state_dir or getattr(self.config, "user_state_dir", None)
        if base is None:
            base = os.environ.get("LLM_FRAMEWORK_HOME") or Path.home() / ".llm-framework"
        return Path(base) / name

    def _state_secret(self, name: str) -> str:
        """A random value created on first use and kept in the per-user state directory (mode 0600)."""
        cached = self._state_cache.get(name)
        if cached:
            return cached.get_secret_value()
        path = self._state_path(name)
        try:
            value = path.read_text(encoding="utf-8").strip()
        except OSError:
            value = ""
        if len(value) < 64:
            value = secrets.token_hex(32)
            path.parent.mkdir(parents=True, exist_ok=True)
            fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=f".{name}.")
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                f.write(value)
            os.replace(tmp, path)
        self._state_cache[name] = SecretStr(value)  # the privacy key is an HMAC key
        return value

    def install_id(self) -> str:
        """Random per-install id for prompt_cache_key; says nothing about the user."""
        return self._state_secret("llm_install_id")[:32]

    def _privacy_key(self) -> bytes:
        return bytes.fromhex(self._state_secret("llm_privacy_key"))

    # --- privacy ----------------------------------------------------------------------------------------------
    def privacy_level(self) -> str:
        try:
            return normalize_level(self.config.get("ai_security_level", "STRICT"))
        except Exception:
            return "STRICT"

    # The text block that Ditto puts the knowledge-base excerpts in (core/ditto_manager.py): a place of its own in the
    # filter's report.
    KNOWLEDGE_BLOCK = "Possibly relevant knowledge-base excerpts:"

    def _sanitize(self, request: ChatRequest) -> Tuple[ChatRequest, Dict[str, str], FilterReport]:
        """The request as it may leave (every personal value and every secret a placeholder), the mapping that puts
        the values back locally, and the report of what was replaced where (llm/filter_report.py)."""
        privacy = PrivacyFilter(self.privacy_level(), self._privacy_key())
        mapping: Dict[str, str] = {}
        report = FilterReport()

        def clean(text: str, place: str) -> str:
            out, found = privacy.sanitize(text, place, report)
            mapping.update(found)
            return out

        def clean_obj(value, place: str):
            if isinstance(value, str):
                return clean(value, place)
            if isinstance(value, list):
                return [clean_obj(v, place) for v in value]
            if isinstance(value, dict):
                return {k: clean_obj(v, place) for k, v in value.items()}
            return value

        last_user = max((i for i, m in enumerate(request.messages) if m.role == "user"), default=-1)
        messages = []
        for index, msg in enumerate(request.messages):
            update: Dict[str, Any] = {}
            place = "tool_results" if msg.role == "tool" else "input" if index == last_user else "history"
            if isinstance(msg.content, str):
                update["content"] = clean(msg.content, place)
            else:
                update["content"] = [
                    {**b, "text": clean(b.get("text", ""), "knowledge" if place == "input" and
                                        b.get("text", "").startswith(self.KNOWLEDGE_BLOCK) else place)}
                    if b["type"] == "text" else b for b in msg.content]
            if msg.tool_calls:
                update["tool_calls"] = [c.model_copy(update={"arguments": clean_obj(c.arguments, "tool_arguments")})
                                        for c in msg.tool_calls]
            messages.append(msg.model_copy(update=update))  # `native` stays untouched
        return request.model_copy(update={"system": clean(request.system, "system"), "messages": messages}), \
            mapping, report

    def filter_preview(self, text: str, task: str = "chat") -> Optional[FilterReport]:
        """What the prompt filter would replace in `text` if it went to the provider of `task` as the person's input:
        the report (llm/filter_report.py), or None when the provider is a local one (nothing leaves this computer),
        when there is no provider set up, or when nothing would be replaced. Nothing is sent and nothing is kept."""
        try:
            target = self.resolve(task)
        except LLMError:
            return None
        if target.local:
            return None
        report = FilterReport()
        PrivacyFilter(self.privacy_level(), self._privacy_key()).sanitize(text or "", "input", report)
        return None if report.empty else report

    @staticmethod
    def _restore(result: ChatResult, mapping: Dict[str, str], report: Optional[FilterReport] = None) -> ChatResult:
        """Puts the values back locally. A secret comes back in the answer's text only, the words the person reads;
        the history, a tool's arguments and the structured result keep its placeholder (without_secrets), so a
        secret never travels on through them. A tool that needs it takes a credential by name."""
        if report is not None and not report.empty:
            report.note_restored(result.text, mapping)
            report.note_calls([c.arguments for c in result.tool_calls], without_secrets(mapping))
            result = result.model_copy(update={"filter": report})
        if not mapping:
            return result
        kept = without_secrets(mapping)

        def fix(msg: Message) -> Message:
            if msg.role != "assistant":
                return msg
            content = restore(msg.content, kept) if isinstance(msg.content, str) else msg.content
            calls = [c.model_copy(update={"arguments": restore_obj(c.arguments, kept)}) for c in msg.tool_calls]
            return msg.model_copy(update={"content": content, "tool_calls": calls})

        new_messages = [fix(m) for m in result.new_messages]
        parsed = result.parsed
        if parsed is not None:
            parsed = type(parsed).model_validate(restore_obj(parsed.model_dump(mode="json"), kept))
        return result.model_copy(update={
            "text": restore(result.text, mapping),
            "tool_calls": [c.model_copy(update={"arguments": restore_obj(c.arguments, kept)})
                           for c in result.tool_calls],
            "parsed": parsed, "new_messages": new_messages,
            "message": new_messages[-1] if new_messages else result.message,
        })

    # --- calls ------------------------------------------------------------------------------------------------
    def _effort(self, request: ChatRequest) -> Optional[str]:
        if request.effort:
            return request.effort
        for key in (f"ai_effort_{request.task}", "ai_effort"):
            value = self._setting(key)
            if value in EFFORTS:
                return value
            if value:
                self.logger.warning(f"Ignoring {key}={value!r}; expected one of {', '.join(EFFORTS)}.")
        return None

    def _backoff(self, attempt: int) -> float:
        return min(0.5 * (2 ** attempt), 8.0) * (1 - 0.25 * random.random())  # noqa: S311 - jitter only

    def _call(self, target: Target, request: ChatRequest) -> ChatResult:
        adapter = self.adapter(target)
        mapping: Dict[str, str] = {}
        report: Optional[FilterReport] = None
        if not target.local:
            request, mapping, report = self._sanitize(request)
        max_wait = float(self._setting("ai_max_retry_wait", 30))
        attempt = 0
        while True:
            try:
                result = adapter.chat(request, target.model)
                self._calibrate(target, request, result)
                return self._restore(result, mapping, report)
            except Refused as e:
                if e.result is not None:
                    e.result = self._restore(e.result, mapping, report)
                raise
            except LLMError as e:
                if not e.retryable:   # the error says whether a retry can help (llm/errors.py: the one list)
                    raise
                retry_after = getattr(e, "retry_after", None)
                wait = retry_after if retry_after is not None else self._backoff(attempt)
                if attempt >= MAX_RETRIES or wait > max_wait:
                    raise
                attempt += 1
                self.logger.info(f"{target.provider}: {type(e).__name__}, retry {attempt}/{MAX_RETRIES} in {wait:.1f}s")
                self.sleep(wait)

    def cache_ttl(self) -> str:
        """The person's ai_cache_ttl for Claude's cache points (llm/cloud_cache.py): "5m" (the default) or "1h"."""
        from orchestrator.llm.cloud_cache import DEFAULT_TTL, TTL_SETTING, TTLS
        value = str(self._setting(TTL_SETTING, DEFAULT_TTL) or DEFAULT_TTL).strip().lower()
        return value if value in TTLS else DEFAULT_TTL

    def token_calibration(self):
        """The calibration of the token estimate (llm/token_count.Calibration), kept in this user's state folder."""
        if getattr(self, "_calibration", None) is None:
            from orchestrator.llm.token_count import calibration_for
            self._calibration = calibration_for(self)
        return self._calibration

    def _calibrate(self, target: Target, request: ChatRequest, result: ChatResult) -> None:
        """The provider's own input tokens of this call against the estimate of the same request, for the calibration
        of later estimates (llm/token_count.py). Never fails a call."""
        usage = getattr(result, "usage", None)
        actual = (usage.input_tokens + usage.cache_read_tokens + usage.cache_write_tokens) if usage else 0
        if actual <= 0:
            return
        try:
            from orchestrator.llm.token_count import estimate, family_of, request_text
            estimated = estimate(request_text(request), family_of(target.model))
            self.token_calibration().record(target.provider, target.model, estimated, actual)
        except Exception as e:  # noqa: BLE001 - the calibration never stops an answer
            self.logger.info(f"Token calibration skipped ({e.__class__.__name__}).")

    def chat(self, request: ChatRequest, *, fallback: bool = True) -> ChatResult:
        """One model turn. Refusals and outages move on along ai_fallback_chain; other errors are raised.
        fallback=False: only the configured provider of the task, for a measurement of that provider (the evaluation's
        tokens and openai_paid kinds: another provider's answer, bill and Usage would not belong to it)."""
        if request.task not in TASKS:
            raise NotConfigured(f"Unknown task profile '{request.task}'.")
        effort = self._effort(request)
        if effort and effort != request.effort:
            request = request.model_copy(update={"effort": effort})
        if request.cache_ttl is None:
            request = request.model_copy(update={"cache_ttl": self.cache_ttl()})
        primary = self.resolve(request.task, model=request.model)
        targets: List[Any] = [primary, *(self.fallback_targets(request.task) if fallback else ())]
        last_error: Optional[LLMError] = None
        for index, target in enumerate(targets):
            if not isinstance(target, Target):
                provider, model = target
                try:
                    target = self.resolve(request.task, provider=provider, model=model)
                except NotConfigured as e:
                    self.logger.info(f"Fallback {provider} skipped: {e}")
                    continue
            if index > 0:
                self.logger.warning(f"Falling back to {target.provider} ({target.model}) after "
                                    f"{type(last_error).__name__}.")
            try:
                return self._call(target, request)
            except (Refused, ProviderUnavailable) as e:
                last_error = e
        assert last_error is not None
        raise last_error

    def count_input_tokens(self, request: ChatRequest) -> TokenCount:
        """The provider's own count of `request`'s input tokens, for the configured provider of its task (no
        fallback: a count from another provider would not say anything about this one). The request goes out exactly
        as a call would: through the privacy filter for every provider that is not local, with the adapter's one SDK
        client. NotConfigured when the provider has no count endpoint: OpenAI's Responses API (used by the paid OpenAI
        test of the evaluation, `ditto eval --kind openai_paid`), Anthropic's free messages.count_tokens and a
        llama.cpp server's /apply-template and /tokenize (both used by llm/token_count.py when a turn nears the
        window) have one."""
        effort = self._effort(request)
        if effort and effort != request.effort:
            request = request.model_copy(update={"effort": effort})
        target = self.resolve(request.task, model=request.model)
        adapter = self.adapter(target)
        counter = getattr(adapter, "count_input_tokens", None)
        if counter is None:
            raise NotConfigured(f"{target.preset.label} has no token count endpoint in this framework.",
                                provider=target.provider)
        if not target.local:
            request, _, _ = self._sanitize(request)
        return counter(request, target.model)

    def describe(self, task: str = "chat") -> Dict[str, Any]:
        """What a call for `task` would use, for the settings dialog and Ditto's header (no secrets). `source`
        says where the credential comes from: vault, env:<VARIABLE>, runtime, profile:<name> or none."""
        target = self.resolve(task)
        spec = target.preset.method(target.auth)
        try:
            credential = self.credential(target)
        except LLMError:
            credential = None
        return {"provider": target.provider, "label": target.preset.label, "model": target.model,
                "base_url": target.base_url, "auth": target.auth, "auth_label": spec.label if spec else target.auth,
                "auth_type": spec.type if spec else None, "auth_source": credential.source if credential else "none",
                "workspace_id": credential.workspace_id if credential else None,
                "profile": credential.profile if credential else None, "local": target.local,
                "privacy": "off (local)" if target.local else self.privacy_level()}
