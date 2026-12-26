#!/usr/bin/env python3
"""
The hosts each secret of the credential vault is sent to, for the move of the vault into the store service
llmcf-store (part (3e-1) of step 3 of the account llmcf, docs/DESIGN.md, Secrets, sign-in and accounts; decision
rounds 159 and 160): a secret in the service is bound to the hosts it may be sent to, at the time it is stored, and the
move is that storing, so each secret gets the hosts its use sends it to at the move.

Nothing here is a list of its own: each host is read from the table of the part of the framework that sends the
secret, so a changed address there changes the binding of the next move too:

- `hf_token`: Hugging Face's API (hf_hub.HUB_HOST; never the host of HF_ENDPOINT);
- `github_token`, `github_pr_token`: GitHub's API (github_upstream.API);
- `artificial_analysis_api_key`: the Artificial Analysis source of the model ranking (model_ranking.SOURCES);
- `web_search_<api>_key`: the host the search API's request goes to (web_search.PROVIDERS, built as for a search);
- the balance keys of their own (`openrouter_management_key`, ...): the hosts of the balance ways that take them
  (account_balance.WAYS);
- `qdrant_api_key`: the host of the Qdrant server of the setting `qdrant_url` at the move (none without one);
- a sign-in record `cred/<provider>/<method>[@<origin>]`: the origin it was stored for (CredentialStore's metadata),
  else its preset's address (llm/catalog), with the hosts of the provider's balance ways that take the call's key.

After the move, a secret stored without hosts gets them by the same rule (framework_hosts, the vault client's
`hosts_of`; part 3e-2): a sign-in record for the origin it is stored for, else for its preset's address.

Every other name gets no hosts: the names handed out (secret_entries.HANDOUTS), the community pack keys (used inside
the service, crypto.py) and the person's own names, which the service keeps and nothing sends.
"""

from typing import Any, Callable, Dict, List, Optional
from urllib.parse import urlsplit

Origins = Callable[[str], Optional[str]]
CRED_PREFIX = "cred/"


def binding(url: Optional[str]) -> str:
    """`host` or `host:port` of an http(s) address as the service binds it (lower case; the port only when the address
    names one that is not the scheme's own); "" for anything else."""
    try:
        parts = urlsplit(str(url or "").strip())
        host, port = (parts.hostname or "").lower(), parts.port
    except ValueError:
        return ""
    if parts.scheme not in ("http", "https") or not host or ":" in host:
        return ""
    default = 443 if parts.scheme == "https" else 80
    return host if port in (None, default) else f"{host}:{port}"


def _unique(hosts: List[str]) -> List[str]:
    from orchestrator.store_service.secret_store import HOST, MAX_HOSTS
    out: List[str] = []
    for host in hosts:
        if host and HOST.fullmatch(host) and host not in out:
            out.append(host)
    return out[:MAX_HOSTS]


def _fixed() -> Dict[str, List[str]]:
    """The known names whose hosts are fixed in the framework."""
    from orchestrator.Core import account_balance, github_upstream, model_ranking, web_search
    from orchestrator.Core.hf_hub import HUB_HOST
    hosts: Dict[str, List[str]] = {
        "hf_token": [HUB_HOST],
        "github_token": [binding(github_upstream.API)],
        "github_pr_token": [binding(github_upstream.API)],
        model_ranking.SECRET: [binding(model_ranking.SOURCES["artificial_analysis"].url)],
    }
    for provider in web_search.PROVIDERS.values():
        try:
            request = provider.build("query", 1, "key", {"zone": "zone"})
        except Exception:  # noqa: BLE001 - a request that cannot be built here: its key moves without hosts
            continue
        hosts[provider.secret] = [binding(getattr(request, "url", ""))]
    for way in account_balance.WAYS:
        if way.key:
            hosts.setdefault(way.key, []).append(binding(way.url))
    return hosts


def _record_hosts(name: str, origins: Origins, catalog: Any) -> List[str]:
    from orchestrator.Core import account_balance
    provider = name[len(CRED_PREFIX):].split("/", 1)[0]
    origin = origins(name)
    preset = catalog.get(provider) if catalog is not None else None
    address = origin or (getattr(preset, "base_url", None) if preset is not None else None)
    hosts = [binding(address)]
    for way in account_balance.ways_for(provider, address):
        if not way.key:   # the balance ways that take the call's own key
            hosts.append(binding(way.url))
    return hosts


def hosts_for(name: str, *, config: Any = None, origins: Optional[Origins] = None, catalog: Any = None) -> List[str]:
    """The hosts the secret `name` is bound to at the move (module text); [] when nothing sends it."""
    if name.startswith(CRED_PREFIX):
        return _unique(_record_hosts(name, origins or (lambda _name: None), catalog))
    if name == "qdrant_api_key":
        get = getattr(config, "get", None)
        return _unique([binding(get("qdrant_url", "") if callable(get) else "")])
    return _unique(_fixed().get(name, []))


def origins_of(credentials: Any) -> Origins:
    """The origin each sign-in record was stored for, from CredentialStore's metadata (never a secret)."""
    try:
        metadata = credentials.all_metadata() if credentials is not None else {}
    except Exception:  # noqa: BLE001 - metadata that cannot be read: the preset's address is used
        metadata = {}

    def origin(name: str) -> Optional[str]:
        provider, _, entry = name[len(CRED_PREFIX):].partition("/")
        value = (metadata.get(provider) or {}).get(entry, {}).get("origin")
        return str(value) if value else None
    return origin


def framework_hosts(config: Any) -> Callable[..., List[str]]:
    """The vault client's `hosts_of` (store_service/secrets_client.ServiceSecrets) for the framework with `config`:
    hosts_for with its settings, the provider catalog of its config folder (read once, when a sign-in record is first
    stored) and the origin a record is stored for."""
    catalogs: List[Any] = []

    def catalog() -> Any:
        if not catalogs:
            from orchestrator.llm.catalog import load_catalog
            try:
                catalogs.append(load_catalog(user_dir=getattr(config, "config_dir", None)))
            except Exception:  # noqa: BLE001 - a catalog that cannot be read: a record without an origin gets none
                catalogs.append(None)
        return catalogs[0]

    def hosts_of(name: str, origin: Optional[str] = None) -> List[str]:
        if not name.startswith(CRED_PREFIX):
            return hosts_for(name, config=config)
        return hosts_for(name, config=config, origins=lambda _name: origin, catalog=catalog())
    return hosts_of


__all__ = ["binding", "framework_hosts", "hosts_for", "origins_of"]
