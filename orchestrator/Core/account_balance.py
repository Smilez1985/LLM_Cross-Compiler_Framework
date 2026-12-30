#!/usr/bin/env python3
"""
The balance of a provider's account: of the account the expert's call is billed to (balances_for), and of every provider
the person is signed in to (signed_in_balances; DESIGN, decision round 169). First built for the expert
(DESIGN, Ditto as the pilot in the module wizard, step 3d;
decisions of 2026-11-23 and 2026-12-02; research: docs/recherche/Balance.md).

Every provider whose documentation has a balance endpoint is read the way its page says, matched by the expert's
provider and, for `custom`, by the host of its address: WAYS names each with its address, the key it takes (the call's
own, or a secret the person stores in Security > Secrets... if they want it), its unit and its page. A provider the
research found without an endpoint is NO_ENDPOINT, with the page that shows it: the person decides whether to ask the
expert anyway, without a balance check. A host the table does not know is "unknown"; a local provider needs no balance.
A number whose unit or sign the page does not state is shown with that reason and never counts as a checked balance.

The states are kept in `account_balance.json` of the per-user folder (no key in it; atomic, 0600) by the rules of the
maintainer's project chimera: fresh for 600 seconds, a fresh one on the person's request, after a failed fetch the next
one waits at least 60 seconds (and the provider's Retry-After), a failure is named (401: the key is wrong, expired or
blocked) and shown instead of a 0, an old state is shown as old with its time. In offline mode nothing is fetched.
"""

from __future__ import annotations

import hmac
import json
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple
from urllib.parse import urlparse

from orchestrator.utils.actors import require_person
from orchestrator.utils.fields import dict_field
from orchestrator.utils.localization import ui_text
from orchestrator.utils.said import in_language, pack, said_of, say, unpack

BALANCE_FILE = "account_balance.json"
FRESH = timedelta(seconds=600)
RETRY_AFTER_FAILURE = timedelta(seconds=60)
MAX_BYTES = 512 * 1024
XAI_TEAM_SETTING = "balance_xai_team_id"
STATES = ("ok", "no_endpoint", "unknown", "needs_key", "failed", "local", "offline")
CALL_KEY = ""   # a way that takes the call's own API key


@dataclass
class Amount:
    """One number of a balance, in `currency` (already converted from cents or 1/10,000)."""
    currency: str
    value: Decimal
    label: str
    spendable: bool = True     # it says what the account can still spend (compared with the estimate)
    uncertain: str = ""        # why the number is not a checked balance ("" when it is)


@dataclass
class Balance:
    state: str
    provider: str              # the provider as the person knows it
    amounts: List[Amount] = field(default_factory=list)
    source: str = ""           # "GET <address>"
    docs: str = ""             # the provider's page that documents it (or shows that there is none)
    reason: str = ""           # why there is no number, or why it is old
    fetched: str = ""          # when the numbers were fetched (ISO, UTC)
    old: bool = False
    notes: List[str] = field(default_factory=list)

    def as_json(self) -> Dict[str, Any]:
        return {"state": self.state, "provider": self.provider, "source": self.source, "docs": self.docs,
                "reason": self.reason, "fetched": self.fetched, "old": self.old, "notes": list(self.notes),
                "amounts": [{"currency": a.currency, "value": str(a.value), "label": a.label,
                             "spendable": a.spendable, "uncertain": a.uncertain} for a in self.amounts]}


class BalanceRefused(RuntimeError):
    def __init__(self, message: str, retry_after: Optional[str] = None):
        super().__init__(message)
        self.retry_after = retry_after


def _dec(value: Any) -> Optional[Decimal]:
    if value is None or isinstance(value, bool):
        return None
    try:
        number = Decimal(str(value).strip())
    except (InvalidOperation, ValueError):
        return None
    return number if number.is_finite() else None


def _data(raw: bytes) -> Dict[str, Any]:
    try:
        data = json.loads(raw.decode("utf-8", errors="replace"))
    except ValueError:
        raise BalanceRefused(say("balance.said.no_json")) from None
    if not isinstance(data, dict):
        raise BalanceRefused(say("balance.said.no_json_object"))
    return data


def _need(value: Optional[Decimal], what: str) -> Decimal:
    if value is None:
        raise BalanceRefused(say("balance.said.no_field", what=what))
    return value


# --- the parsers, one per documented answer (docs/recherche/Balance.md) ----------------------------------------------

def _deepseek(raw: bytes) -> List[Amount]:
    data, out = _data(raw), []
    for info in data.get("balance_infos") or []:
        if not isinstance(info, dict) or info.get("currency") not in ("CNY", "USD"):
            continue
        total = _need(_dec(info.get("total_balance")), "total_balance")
        out.append(Amount(info["currency"], total, say("balance.said.total_granted")))
        for key, label in (("granted_balance", say("balance.said.granted")),
                           ("topped_up_balance", say("balance.said.topped_up"))):
            part = _dec(info.get(key))
            if part is not None:
                out.append(Amount(info["currency"], part, label, spendable=False))
    if not out:
        raise BalanceRefused(say("balance.said.names_none"))
    return out


def _openrouter_key(raw: bytes) -> List[Amount]:
    data = _data(raw).get("data") or {}
    budget = data.get("effective_budget") if isinstance(data.get("effective_budget"), dict) else None
    out = []
    if budget and (remaining := _dec(budget.get("remaining_usd"))) is not None:
        out.append(Amount("USD", remaining, say("balance.said.key_budget", scope=str(budget.get("scope")))))
    elif (left := _dec(data.get("limit_remaining"))) is not None:
        out.append(Amount("USD", left, say("balance.said.key_limit")))
    usage = _dec(data.get("usage"))
    if usage is not None:
        out.append(Amount("USD", usage, say("balance.said.key_usage"), spendable=False))
    if not any(a.spendable for a in out):
        out.append(Amount("USD", Decimal(0), say("balance.said.key_no_limit"), spendable=False,
                          uncertain=say("balance.said.key_no_limit_why")))
    return out


def _openrouter_account(raw: bytes) -> List[Amount]:
    data = _data(raw).get("data") or {}
    total = _need(_dec(data.get("total_credits")), "total_credits")
    used = _need(_dec(data.get("total_usage")), "total_usage")
    return [Amount("USD", total - used, say("balance.said.credits_less_usage"), spendable=False,
                   uncertain=say("balance.said.openrouter_unit"))]


def _moonshot(raw: bytes) -> List[Amount]:
    data = _data(raw).get("data") or {}
    out = [Amount("USD", _need(_dec(data.get("available_balance")), "available_balance"),
                  say("balance.said.available"))]
    for key, label in (("cash_balance", say("balance.said.cash")), ("voucher_balance", say("balance.said.vouchers"))):
        if (part := _dec(data.get(key))) is not None:
            out.append(Amount("USD", part, label, spendable=False))
    return out


def _siliconflow(raw: bytes) -> List[Amount]:
    data = _data(raw).get("data") or {}
    total = _need(_dec(data.get("totalBalance")), "totalBalance")
    out = [Amount("", total, say("balance.said.total"), spendable=False,
                  uncertain=say("balance.said.siliconflow_total"))]
    if (charged := _dec(data.get("chargeBalance"))) is not None:
        out.append(Amount("", charged, say("balance.said.charged"), spendable=False,
                          uncertain=say("balance.said.siliconflow_charged")))
    return out


def _novita(raw: bytes) -> List[Amount]:
    credit = _need(_dec(_data(raw).get("credit_balance")), "credit_balance")
    return [Amount("USD", credit / Decimal(10_000), say("balance.said.credit"))]


def _venice(raw: bytes) -> List[Amount]:
    data = _data(raw)
    balances = data.get("balances") or {}
    out = []
    if (usd := _dec(balances.get("usd"))) is not None:
        out.append(Amount("USD", usd, say("balance.said.usd_net")))
    for key, label in (("diem", "DIEM"), ("bundledCredits", say("balance.said.bundled_credits")),
                       ("earnedCredits", say("balance.said.earned_credits"))):
        if (part := _dec(balances.get(key))) is not None:
            out.append(Amount(label, part, label, spendable=False))
    if not out:
        raise BalanceRefused(say("balance.said.names_none"))
    return out


def _aimlapi(raw: bytes) -> List[Amount]:
    data = _data(raw)
    if str(data.get("currency") or "USD") != "USD":
        raise BalanceRefused(say("balance.said.other_currency"))
    return [Amount("USD", _need(_dec(data.get("current_balance")), "current_balance"), say("balance.said.current"))]


def _hyperbolic(raw: bytes) -> List[Amount]:
    cents = _need(_dec(_data(raw).get("balanceCents")), "balanceCents")
    return [Amount("USD", cents / 100, say("balance.said.plain"))]


def _deepinfra(raw: bytes) -> List[Amount]:
    stripe = _need(_dec(_data(raw).get("stripe_balance")), "stripe_balance")
    return [Amount("USD", -stripe, say("balance.said.deepinfra_ready"), spendable=False,
                   uncertain=say("balance.said.deepinfra_unit"))]


def _xai(raw: bytes) -> List[Amount]:
    total = (_data(raw).get("total") or {})
    cents = _need(_dec(total.get("val") if isinstance(total, dict) else None), "total.val")
    return [Amount("USD", cents / 100, say("balance.said.prepaid"), spendable=False,
                   uncertain=say("balance.said.xai_sign"))]


def _cloudflare(raw: bytes) -> List[Amount]:
    result = _data(raw).get("result") or {}
    cents = _need(_dec(result.get(say("balance.said.plain")) if isinstance(result, dict) else None), "result.balance")
    return [Amount("USD", cents / 100, say("balance.said.credit"))]


@dataclass(frozen=True)
class Way:
    """One documented way to read a balance."""
    id: str
    provider: str
    hosts: Tuple[str, ...]
    url: str                      # may hold {account} (from the call's address) or {team} (a setting)
    parse: Callable[[bytes], List[Amount]]
    docs: str
    key: str = CALL_KEY           # CALL_KEY, or the name of a secret of its own
    optional_key: bool = False    # the secret may be missing: the call's key is tried instead
    refused_hint: str = ""        # the key of the text that says what a 401/403 most likely means for this way
    whole_account: bool = False   # beside the way of the call's own key: named as the whole account

    @property
    def name(self) -> str:
        return say("balance.said.whole_account", provider=self.provider) if self.whole_account else self.provider


WAYS: Tuple[Way, ...] = (
    Way("deepseek", "DeepSeek", ("api.deepseek.com",), "https://api.deepseek.com/user/balance", _deepseek,
        "https://api-docs.deepseek.com/api/get-user-balance"),
    Way("openrouter_key", "OpenRouter", ("openrouter.ai",), "https://openrouter.ai/api/v1/key", _openrouter_key,
        "https://openrouter.ai/docs/api/api-reference/api-keys/get-current-api-key"),
    Way("openrouter_account", "OpenRouter", ("openrouter.ai",),
        "https://openrouter.ai/api/v1/credits", _openrouter_account,
        "https://openrouter.ai/docs/api/api-reference/credits/get-credits", key="openrouter_management_key",
        refused_hint="balance.said.hint_openrouter", whole_account=True),
    Way("moonshot", "Moonshot / Kimi", ("api.moonshot.ai",), "https://api.moonshot.ai/v1/users/me/balance", _moonshot,
        "https://platform.kimi.ai/docs/api/balance"),
    Way("siliconflow", "SiliconFlow", ("api.siliconflow.com",), "https://api.siliconflow.com/v1/user/info",
        _siliconflow, "https://docs.siliconflow.com/en/api-reference/userinfo/get-user-info"),
    Way("siliconflow_cn", "SiliconFlow (China)", ("api.siliconflow.cn",), "https://api.siliconflow.cn/v1/user/info",
        _siliconflow, "https://docs.siliconflow.com/en/api-reference/userinfo/get-user-info"),
    Way("novita", "Novita", ("api.novita.ai",), "https://api.novita.ai/v3/user", _novita,
        "https://novita.ai/docs/api-reference/basic-get-user-info"),
    Way("venice", "Venice", ("api.venice.ai",), "https://api.venice.ai/api/v1/billing/balance", _venice,
        "https://docs.venice.ai/api-reference/endpoint/billing/balance.md"),
    Way("aimlapi", "AI/ML API", ("api.aimlapi.com",), "https://api.aimlapi.com/v2/billing", _aimlapi,
        "https://docs.aimlapi.com/api-references/service-endpoints/account-balance"),
    Way("hyperbolic", "Hyperbolic", ("api.hyperbolic.ai", "api.hyperbolic.xyz"),
        "https://api.hyperbolic.ai/v2/customer/balance", _hyperbolic,
        "https://hyperbolic.ai/docs/api-reference/balances/get-the-current-user-or-organization-accounts-balance.md"),
    Way("deepinfra", "DeepInfra", ("api.deepinfra.com",), "https://api.deepinfra.com/payment/checklist", _deepinfra,
        "https://docs.deepinfra.com/api-reference/billing/get-checklist.md", key="deepinfra_billing_token",
        optional_key=True, refused_hint="balance.said.hint_deepinfra"),
    Way("xai", "xAI", ("api.x.ai",), "https://management-api.x.ai/v1/billing/teams/{team}/prepaid/balance", _xai,
        "https://docs.grok.com/developers/rest-api-reference/management/billing", key="xai_management_key",
        refused_hint="balance.said.hint_xai"),
    Way("cloudflare", "Cloudflare AI Gateway", ("gateway.ai.cloudflare.com",),
        "https://api.cloudflare.com/client/v4/accounts/{account}/ai-gateway/billing/credit-balance", _cloudflare,
        "https://developers.cloudflare.com/api/resources/ai_gateway/subresources/billing/methods/credit_balance",
        key="cloudflare_api_token",
        refused_hint="balance.said.hint_cloudflare"),
)

SECRETS = tuple(sorted({w.key for w in WAYS if w.key}))

# Providers whose documentation shows the balance in the web console only (docs/recherche/Balance.md, section 3).
NO_ENDPOINT: Dict[str, Tuple[str, str]] = {
    "anthropic": ("Anthropic", "https://platform.claude.com/docs/en/manage-claude/usage-cost-api"),
    "api.anthropic.com": ("Anthropic", "https://platform.claude.com/docs/en/manage-claude/usage-cost-api"),
    "openai": ("OpenAI", "https://help.openai.com/en/articles/8264644"),
    "api.openai.com": ("OpenAI", "https://help.openai.com/en/articles/8264644"),
    "google": ("Google Gemini", "https://aistudio.google.com/docs/billing"),
    "generativelanguage.googleapis.com": ("Google Gemini", "https://aistudio.google.com/docs/billing"),
    "api.mistral.ai": ("Mistral", "https://docs.mistral.ai/admin/billing-usage/billing"),
    "api.groq.com": ("Groq", "https://console.groq.com/docs/billing-faqs"),
    "api.together.xyz": ("Together AI", "https://docs.together.ai/reference/billing-usage.md"),
    "api.together.ai": ("Together AI", "https://docs.together.ai/reference/billing-usage.md"),
    "api.fireworks.ai": ("Fireworks", "https://docs.fireworks.ai/faq/billing-pricing-usage/billing/credit-system"),
    "api.perplexity.ai": ("Perplexity", "https://docs.perplexity.ai/"),
    "api.cohere.ai": ("Cohere", "https://docs.cohere.com/v2/reference/check-api-key.md"),
    "api.cohere.com": ("Cohere", "https://docs.cohere.com/v2/reference/check-api-key.md"),
    "api.z.ai": ("Z.ai", "https://docs.z.ai/"),
    "open.bigmodel.cn": ("Z.ai (BigModel)", "https://docs.z.ai/"),
    "router.huggingface.co": ("Hugging Face", "https://huggingface.co/docs/inference-providers/pricing"),
    "router.requesty.ai": ("Requesty", "https://docs.requesty.ai/features/billing"),
}


def host_of(url: Optional[str]) -> str:
    return (urlparse(url or "").hostname or "").lower()


def ways_for(provider: str, base_url: Optional[str]) -> List[Way]:
    """The documented ways for the expert's provider (`provider` the preset id, `base_url` its address)."""
    host = host_of(base_url) or ("openrouter.ai" if provider == "openrouter" else "")
    return [w for w in WAYS if host in w.hosts]


def no_endpoint_of(provider: str, base_url: Optional[str]) -> Optional[Tuple[str, str]]:
    return NO_ENDPOINT.get(host_of(base_url)) or NO_ENDPOINT.get(provider)


# --- the kept states and the rules ------------------------------------------------------------------------------------

def balance_file(state_dir: Path) -> Path:
    return Path(state_dir) / BALANCE_FILE


def _load(state_dir: Path) -> Dict[str, Any]:
    """The kept states, one per way and address. An entry an earlier version named by a short hash of the key is
    dropped here, and so off the disk at the next save: nothing derived from a key is kept."""
    try:
        data = json.loads(balance_file(state_dir).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(data, dict):
        return {}
    return {slot: kept for slot, kept in data.items() if "://" in str(slot)}


# The key each state of this process was read with, compared in constant time and never written anywhere: another key
# for the same way and address (the person stored a new one) reads the balance again at once instead of showing the
# one read with the old key. Another process learns of a new key only when the kept balance is due (FRESH).
_READ_WITH: Dict[Tuple[str, str], str] = {}


def _same_key(where: Tuple[str, str], key: str) -> bool:
    known = _READ_WITH.get(where)
    return known is None or hmac.compare_digest(known.encode("utf-8"), key.encode("utf-8"))


def _save(state_dir: Path, data: Dict[str, Any]) -> None:
    from orchestrator.utils.atomic import write_private
    write_private(balance_file(state_dir), json.dumps(data, indent=1, sort_keys=True))


def _when(text: Any) -> Optional[datetime]:
    try:
        moment = datetime.fromisoformat(str(text))
    except ValueError:
        return None
    return moment if moment.tzinfo else moment.replace(tzinfo=timezone.utc)


def _amounts_of(items: Any) -> List[Amount]:
    out = []
    for item in items or []:
        value = _dec(item.get("value")) if isinstance(item, dict) else None
        if value is not None:
            out.append(Amount(unpack(item.get("currency")), value, unpack(item.get("label")),
                              bool(item.get("spendable")), unpack(item.get("uncertain"))))
    return out


def _wait_of(retry_after: Optional[str]) -> timedelta:
    try:
        seconds = int(str(retry_after).strip())
    except (TypeError, ValueError):
        return RETRY_AFTER_FAILURE
    return max(RETRY_AFTER_FAILURE, timedelta(seconds=min(seconds, 86_400)))


def _refusal(way: Way, error: Exception) -> str:
    status = getattr(error, "status", None)
    if status in (401, 403):
        what = say("balance.said.http_401" if status == 401 else "balance.said.http_403")
        return say("balance.said.with_hint", what=what, hint=say(way.refused_hint)) if way.refused_hint else what
    if status == 429:
        return say("balance.said.http_429")
    return said_of(error)


def _download(url: str, key: str) -> bytes:
    from orchestrator.Core.ecb_rates import user_agent
    from orchestrator.utils.download import DownloadError, PinnedDownloader
    try:
        return PinnedDownloader().get_bytes(url, MAX_BYTES, "the balance",
                                            headers={"Authorization": f"Bearer {key}", "User-Agent": user_agent(),
                                                     "Accept": "application/json"})
    except DownloadError as e:
        raise e from None


def read_way(state_dir: Path, way: Way, key: str, *, account: str = "", team: str = "", refresh: bool = False,
             now: Optional[datetime] = None, get: Optional[Callable[[str, str], bytes]] = None) -> Balance:
    """One way read by the rules above (`key`: the key it takes; `account`/`team`: the parts of its address)."""
    now = now or datetime.now(timezone.utc)
    url = way.url.format(account=account, team=team)
    source = f"GET {url}"
    if not key:
        missing = say("balance.said.the_secret", name=way.key) if way.key else say("balance.said.the_call_key")
        return Balance("needs_key", way.name, source=source, docs=way.docs,
                       reason=say("balance.said.not_stored", what=missing))
    slot = f"{way.id}:{url}"   # the way and its address; nothing of the key (DESIGN, Secrets)
    data = _load(state_dir)
    kept = dict_field(data, slot)
    where = (str(Path(state_dir).resolve()), slot)
    other_key = not _same_key(where, key)
    if other_key:
        kept = {}   # neither the balance nor the waiting time of the earlier key
    fetched, retry_at = _when(kept.get("fetched")), _when(kept.get("retry_at"))
    amounts = _amounts_of(kept.get("amounts"))
    due = fetched is None or refresh or other_key or now - fetched >= FRESH
    problem = unpack(kept.get("problem"))
    if due and (retry_at is None or now >= retry_at):
        kept["tried"] = now.isoformat(timespec="seconds")
        _READ_WITH[where] = key
        try:
            amounts = way.parse((get or _download)(url, key))
        except Exception as e:  # noqa: BLE001 - a download error or a refused answer: named, never a 0
            problem = say("balance.said.not_read_now", reason=_refusal(way, e))
            kept["retry_at"] = (now + _wait_of(getattr(e, "retry_after", None))).isoformat(timespec="seconds")
        else:
            fetched, problem = now, ""
            kept.update({"fetched": now.isoformat(timespec="seconds"), "retry_at": "",
                         "amounts": [{"currency": pack(a.currency), "value": str(a.value), "label": pack(a.label),
                                      "spendable": a.spendable, "uncertain": pack(a.uncertain)} for a in amounts]})
        kept["problem"] = pack(problem)
        data[slot] = kept
        _save(state_dir, data)
    elif due and retry_at is not None:
        problem = problem or say("balance.said.not_read_before")
    if not amounts:
        return Balance("failed", way.name, source=source, docs=way.docs,
                       reason=problem or say("balance.said.none_read"))
    old = bool(problem) or fetched is None or now - fetched >= FRESH
    return Balance("ok", way.name, amounts, source, way.docs, problem,
                   fetched.isoformat(timespec="seconds") if fetched else "", old)


SERVICE_KEY = "service-tag:"   # a key kept in the store service: this, then the tag of `secrets.list` (part 3e-2)


def _secret(framework: Any, name: str) -> str:
    """The key `name` as read_way takes it: its value from the own vault, or SERVICE_KEY with the service's tag for a
    key kept in the store service (the tag changes with the key, so a new key is noticed; the value stays there)."""
    from orchestrator.Core.secret_send import in_service
    secrets = getattr(framework, "secrets_manager", None)
    try:
        if secrets is not None and in_service(secrets):
            tag = secrets.tag(name)
            return SERVICE_KEY + tag if tag else ""
        return str(secrets.get_secret(name) or "") if secrets is not None else ""
    except Exception:  # noqa: BLE001 - a vault that cannot be read: the secret counts as not stored
        return ""


def _service_get(secrets: Any, name: str) -> Callable[[str, str], bytes]:
    """read_way's `get` for a key kept in the store service: the call goes through its forwarder, which puts the key
    in as Bearer (Core/secret_send.py); a refusal of the provider as the download's would be."""
    from orchestrator.Core.ecb_rates import user_agent
    from orchestrator.Core.secret_send import SendFailed, send
    from orchestrator.utils.download import DownloadError

    def never(*_args: Any) -> Any:
        raise DownloadError("the key is kept in the store service")

    def get(url: str, _key: str) -> bytes:
        try:
            sent = send(secrets, name, "GET", url, request=never,
                        headers={"User-Agent": user_agent(), "Accept": "application/json"}, limit=MAX_BYTES)
        except SendFailed as e:
            raise DownloadError(f"the call through the store service failed: {e}") from None
        if sent is None:
            raise DownloadError(f"the secret {name} is not stored")
        if sent.status != 200:
            failure = DownloadError(f"the balance: HTTP {sent.status}")
            failure.status = sent.status
            failure.retry_after = sent.headers.get("retry-after")   # the server's wait, as it sent it
            raise failure
        return sent.body
    return get


def balances_for(framework: Any, actor: str, *, refresh: bool = False, now: Optional[datetime] = None,
                 get: Optional[Callable[[str, str], bytes]] = None) -> List[Balance]:
    """The balances of the expert's account, the person's request (`actor` gui or cli): one per documented way (two
    for OpenRouter: the key's own limit, and the account with a management key), or one that says why there is none."""
    require_person(actor, "Reading the expert's balance")
    from orchestrator.Core import archive_expert
    from orchestrator.Core.archive_expert_call import _expert_client
    check = archive_expert.check_for(framework)
    if not check.expert:
        return [Balance("unknown", "", reason=say("balance.said.no_expert"))]
    provider, model = check.expert.split(":", 1)
    config = getattr(framework, "config", None)
    try:
        client = _expert_client(framework, provider, model)
        target = client.resolve("json")
    except Exception as e:  # noqa: BLE001 - offline mode or a provider not set up: said as such
        from orchestrator.utils.locality import offline_mode
        state = "offline" if offline_mode(config) else "failed"
        return [Balance(state, provider, reason=say("balance.said.expert_unreachable", reason=said_of(e)))]
    balances = _balances_of(framework, client, target, refresh=refresh, now=now, get=get)
    for balance in balances:
        if balance.state == "no_endpoint":
            balance.reason = say("balance.said.ask_anyway", what=balance.reason)
    return balances


def signed_in_balances(framework: Any, actor: str, signin: Any, provider: Optional[str] = None, *,
                       refresh: bool = False, now: Optional[datetime] = None,
                       get: Optional[Callable[[str, str], bytes]] = None) -> List[Balance]:
    """The balances of the providers the person is signed in to, their request (`actor` gui or cli): every cloud
    provider of the catalog with a credential, or only `provider` (its preset id; then also the reason why there is no
    number). `signin` is the sign-in service (llm/auth/signin.SignIn), whose method and address a call would use."""
    require_person(actor, "Reading a provider's balance")
    from orchestrator.llm.auth.signin import SIGNED_IN, STORAGE
    from orchestrator.llm.client import Target
    presets = [signin.catalog.get(provider)] if provider else list(signin.catalog.providers.values())
    out: List[Balance] = []
    for preset in presets:
        if preset is None:
            raise ValueError(f"Unknown AI provider '{provider}'.")
        try:
            status = signin.status(preset)
            url = signin.endpoint(preset)
            local = preset.is_local(url)
            if provider is None and (local or status.state != SIGNED_IN):
                continue
            if status.state == STORAGE:
                raise ValueError(str(status.error))
            target = Target(preset=preset, model="", base_url=url, auth=status.method or "", local=local)
        except Exception as e:  # noqa: BLE001 - one provider that cannot be read never hides the others
            if provider is not None:
                out.append(Balance("failed", preset.label, reason=say("balance.said.sign_in_unreadable",
                                                                      reason=said_of(e))))
            continue
        out += _balances_of(framework, signin.client, target, refresh=refresh, now=now, get=get)
    return out


def _balances_of(framework: Any, client: Any, target: Any, *, refresh: bool, now: Optional[datetime],
                 get: Optional[Callable[[str, str], bytes]]) -> List[Balance]:
    """The balances of the account a call to `target` is billed to: one per documented way, or one that says why there
    is none."""
    from orchestrator.Core.model_ranking import state_dir_of
    config = getattr(framework, "config", None)
    if target.local:
        return [Balance("local", target.preset.label, reason=say("balance.said.local"))]
    from orchestrator.utils.locality import offline_mode
    if offline_mode(config):
        return [Balance("offline", target.preset.label, reason=say("balance.said.offline"))]
    ways = ways_for(target.provider, target.base_url)
    if not ways:
        none = no_endpoint_of(target.provider, target.base_url)
        if none is not None:
            return [Balance("no_endpoint", none[0], docs=none[1],
                            reason=say("balance.said.no_endpoint", provider=none[0]))]
        where = host_of(target.base_url) or target.provider
        return [Balance("unknown", target.preset.label, reason=say("balance.said.unknown", where=where))]
    from orchestrator.security.redaction import reveal
    call_secret = ""   # the name in the store service of the call's own key when it is kept there (part 3e-2c)
    try:
        credential = client.credential(target)
        call_secret = getattr(credential, "service_secret", None) or ""
        call_key = _secret(framework, call_secret) if call_secret else (reveal(credential.api_key) or "")
    except Exception:  # noqa: BLE001 - no key stored: the way says so
        call_key = ""
    state_dir = state_dir_of(framework)
    account = urlparse(target.base_url or "").path.strip("/").split("/")[1:2]
    getter = getattr(config, "get", None)
    team = str(getter(XAI_TEAM_SETTING, "") or "") if callable(getter) else ""
    out = []
    for way in ways:
        key, name = (_secret(framework, way.key), way.key) if way.key else (call_key, call_secret)
        if way.key and not key and way.optional_key:
            key, name = call_key, call_secret
        if way.id == "openrouter_account" and not key:
            continue   # optional: only with the person's management key
        if "{team}" in way.url and not team:
            out.append(Balance("needs_key", way.name, docs=way.docs,
                               reason=say("balance.said.no_team", setting=XAI_TEAM_SETTING)))
            continue
        way_get = get
        if get is None and key.startswith(SERVICE_KEY):
            way_get = _service_get(getattr(framework, "secrets_manager", None), name)
        out.append(read_way(state_dir, way, key, account=account[0] if account else "", team=team,
                            refresh=refresh, now=now, get=way_get))
    return out


# --- what the dialog and the commands show ----------------------------------------------------------------------------

def _money(value: Decimal, lang: str = "en") -> str:
    text = f"{value.quantize(Decimal('0.01'))}" if abs(value) >= Decimal("0.01") or value == 0 else f"{value:.6f}"
    return text.replace(".", ",") if lang == "de" else text


def _moment(iso: str, lang: str) -> str:
    """When a balance was read: as kept (ISO, UTC), in German the local date and time of this computer."""
    when = _when(iso) if lang == "de" else None
    return when.astimezone().strftime("%d.%m.%Y, %H:%M Uhr") if when else iso


def lines(balances: List[Balance], rates: Any = None, lang: str = "en") -> List[str]:
    """The balances as the person reads them, in `lang` (the commands: English): the amount in its currency, the euro in
    brackets from the ECB's rate, the source of every number, an old state as old, and a provider without an endpoint
    with its page."""
    def text(key: str, **values: Any) -> str:
        return ui_text(f"balance.said.{key}", lang, **values)

    out: List[str] = []
    euro_sum, summed = Decimal(0), False
    for b in balances:
        provider = in_language(b.provider, lang) or text("the_expert")
        if b.state != "ok":
            out.append(text("line_without", provider=provider, reason=in_language(b.reason, lang))
                       + (text("line_source", docs=b.docs) if b.docs else ""))
            continue
        out.append(text("line_head", provider=provider, source=b.source, docs=b.docs)
                   + (text("line_as_of", when=_moment(b.fetched, lang)) if b.fetched else "")
                   + (text("old") if b.old else "") + ":")
        for a in b.amounts:
            euro = rates.to_euro(a.value, a.currency) if rates is not None and a.currency else None
            line = f"  {in_language(a.label, lang)}: {_money(a.value, lang)} "
            line += in_language(a.currency, lang) or text("no_currency")
            if euro is not None and a.currency != "EUR":
                line += text("about_euro", amount=_money(euro, lang))
            if a.uncertain:
                line += text("uncertain", reason=in_language(a.uncertain, lang))
            out.append(line)
            if a.spendable and not a.uncertain and euro is not None:
                euro_sum, summed = euro_sum + euro, True
        if b.reason:
            out.append(f"  {in_language(b.reason, lang)}")
    if summed and rates is not None:
        out.append(text("spendable", amount=_money(euro_sum, lang)))
    if rates is not None:
        out += sorted({rates.note(a.currency, lang) for b in balances for a in b.amounts if a.currency} - {""})
        if getattr(rates, "problem", ""):
            out.append(in_language(rates.problem, lang))
    return out


def currencies_of(balances: List[Balance]) -> List[str]:
    return sorted({a.currency for b in balances for a in b.amounts if len(a.currency) == 3 and a.currency.isupper()})


def coverage(balances: List[Balance], estimate_usd: Optional[float], rates: Any = None) -> Tuple[str, str]:
    """("covers" | "short" | "unknown", the line that says why): only spendable, certain amounts in US dollars or
    convertible through the ECB's rates are compared with the most the call can cost; the smallest one binds."""
    if estimate_usd is None:
        return "unknown", "The most the call can cost is not known, so the balance cannot be compared with it."
    known: List[Tuple[Decimal, str]] = []
    for b in balances:
        if b.state != "ok" or b.old:
            continue
        for a in b.amounts:
            if not a.spendable or a.uncertain:
                continue
            usd = a.value if a.currency == "USD" else (rates.convert(a.value, a.currency, "USD")
                                                       if rates is not None and a.currency else None)
            if usd is not None:
                known.append((usd, f"{b.provider}: {a.label}"))
    if not known:
        return "unknown", "No checked balance can be compared with the most the call can cost."
    usd, what = min(known, key=lambda item: item[0])
    need = Decimal(str(estimate_usd))
    if usd >= need:
        return "covers", f"The balance covers the most the call can cost ({what}: about {_money(usd)} USD)."
    return "short", (f"The balance may not cover the most the call can cost ({what}: about {_money(usd)} USD, the call "
                     f"up to {_money(need)} USD).")


__all__ = ["Amount", "BALANCE_FILE", "Balance", "NO_ENDPOINT", "SECRETS", "STATES", "WAYS", "Way", "XAI_TEAM_SETTING",
           "balance_file", "balances_for", "coverage", "currencies_of", "host_of", "lines", "no_endpoint_of",
           "read_way", "signed_in_balances", "ways_for"]
