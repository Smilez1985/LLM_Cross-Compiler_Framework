#!/usr/bin/env python3
"""
Errors of the LLM layer. str(error) is a user-facing message: it never contains an API key, and provider
text is passed through redact_secrets before it is shown. Errors with a known cause carry `code` and `actions`
and are AuthErrors (orchestrator/llm/auth/errors.py), which also recognizes the causes.
"""

import email.utils
import time
from typing import TYPE_CHECKING, Any, Optional, Sequence, TypedDict

from orchestrator.utils.helpers import redact_secrets
from orchestrator.utils.next_steps import WithSteps
from orchestrator.utils.said import catalog_said, redacted, say

if TYPE_CHECKING:   # auth.errors imports this module: the name only, for the type checker
    from orchestrator.llm.auth.errors import AuthError


class LLMError(WithSteps, Exception):
    # Whether the client tries the request again after a pause (llm/client.py, with retry_after when the provider
    # names one): the one list of what is retried is the classes that set it (RateLimited, ProviderUnavailable).
    retryable = False

    def __init__(self, message: str, *, provider: str = "", status: Optional[int] = None,
                 request_id: Optional[str] = None, code: Optional[str] = None, actions: Sequence[Any] = ()):
        super().__init__(redacted(message))   # a Said stays one: a window shows it in its own language
        self.provider = provider
        self.status = status
        self.request_id = request_id
        self.code = code  # a known cause, e.g. "anthropic.workspace_required"; None for the generic mapping
        self.actions = tuple(actions)  # AuthAction: what the user can do next (GUI buttons, CLI "Next:" lines)


class NotConfigured(LLMError):
    """Provider, model, endpoint or credentials are missing."""


class AuthFailed(LLMError):
    """The credentials were rejected (401)."""


class PermissionDenied(LLMError):
    """The credentials are valid but not allowed to do this (403)."""


class BillingError(PermissionDenied):
    """No credit or quota left on the account (402, OpenAI insufficient_quota, Anthropic credit balance)."""


class RateLimited(LLMError):
    retryable = True

    def __init__(self, message: str, *, retry_after: Optional[float] = None, **kw):
        super().__init__(message, **kw)
        self.retry_after = retry_after


class ProviderTimeout(LLMError):
    """The request took too long. Not retried automatically: a retry would make the user wait twice."""


class ProviderUnavailable(LLMError):
    """5xx, overload or no connection."""
    retryable = True

    def __init__(self, message: str, *, retry_after: Optional[float] = None, **kw):
        super().__init__(message, **kw)
        self.retry_after = retry_after


class BadRequest(LLMError):
    """The provider rejected the request (400/404/413/422): wrong model id, unsupported parameter, ..."""


class Refused(LLMError):
    """The model or a safety classifier declined. `result` holds the partial ChatResult, if any."""

    def __init__(self, message: str, *, category: Optional[str] = None, explanation: Optional[str] = None,
                 result: Any = None, **kw):
        super().__init__(message, **kw)
        self.category = category
        self.explanation = explanation
        self.result = result


class Truncated(LLMError):
    """The answer hit max_tokens before it was complete (a JSON answer or tool call cannot be used)."""

    def __init__(self, message: str, *, result: Any = None, **kw):
        super().__init__(message, **kw)
        self.result = result


class InvalidOutput(LLMError):
    """The answer did not match the requested JSON schema, also after one repair attempt."""


def rejected_key_error(preset: Any) -> "AuthError":
    """The key in use is of a kind the provider refuses for chat (an admin key, the method's reject_prefixes)."""
    from orchestrator.llm.auth.errors import auth_error
    if preset.adapter == "anthropic":
        return auth_error("anthropic.admin_key", provider=preset.id)
    if preset.id == "openai":
        return auth_error("openai.admin_key", provider=preset.id)
    return auth_error(f"{preset.id}.admin_key", provider=preset.id,
                      message=say("autherr.admin_key", provider_label=catalog_said(preset.label)))


def parse_retry_after(headers: Any) -> Optional[float]:
    """Seconds from retry-after-ms / retry-after (seconds or HTTP date), like the SDKs read them."""
    if headers is None:
        return None
    try:
        ms = headers.get("retry-after-ms")
        if ms is not None:
            return max(0.0, float(ms) / 1000)
    except (TypeError, ValueError):
        pass
    value = headers.get("retry-after")
    if value is None:
        return None
    try:
        return max(0.0, float(value))
    except (TypeError, ValueError):
        pass
    parsed = email.utils.parsedate_tz(value)
    if parsed is None:
        return None
    return max(0.0, float(email.utils.mktime_tz(parsed) - time.time()))


def without_secret(text: str, secret: Optional[str]) -> str:
    """`text` without the credential itself: a server may repeat a key in its error text whose format no pattern
    knows (a custom server's "invalid key <key>")."""
    if text and secret and len(secret) >= 8:
        return text.replace(secret, "REDACTED")
    return text


def _detail(err: Any, secret: Optional[str] = None) -> str:
    """The provider's own error message (redacted, shortened)."""
    body = getattr(err, "body", None)
    if isinstance(body, list) and body and isinstance(body[0], dict):
        # Gemini's OpenAI-compatible endpoint wraps its error in a list; openai 3.40 and later no longer put such a
        # body into the exception's message ("Error code: 400" only), so the text is taken from the body itself.
        body = body[0]
    message = None
    if isinstance(body, dict):
        inner = body.get("error", body)
        if isinstance(inner, dict):
            message = inner.get("message")
    message = message or getattr(err, "message", None) or str(err)
    message = redact_secrets(without_secret(str(message), secret)).strip()
    return message[:500]


class _ErrorFacts(TypedDict, total=False):
    """What every error of one request states (LLMError's keywords of the same names)."""
    provider: str
    status: int
    request_id: Optional[str]


def _status_error(status: int, detail: str, label: str, *, retry_after: Optional[float], code: Optional[str],
                  kw: _ErrorFacts) -> LLMError:
    lowered, who = detail.lower(), catalog_said(label)

    def text(key: str, **values: Any) -> str:
        return say("autherr.with_detail", text=say(key, label=who, **values), detail=detail)

    if status == 401:
        return AuthFailed(text("llmerr.rejected"), **kw)
    if status == 402 or code == "insufficient_quota" or "credit balance" in lowered:
        return BillingError(text("llmerr.no_credit"), **kw)
    if status == 403:
        return PermissionDenied(text("llmerr.not_allowed"), **kw)
    if status == 429:
        waiting = (text("llmerr.rate_limit_wait", seconds=int(retry_after) + 1) if retry_after
                   else text("llmerr.rate_limit"))
        return RateLimited(waiting, retry_after=retry_after, **kw)
    if status == 408:
        return ProviderTimeout(text("llmerr.timed_out"), **kw)
    if status == 404:
        return BadRequest(text("llmerr.not_found"), **kw)
    if status >= 500 or status == 409:
        return ProviderUnavailable(text("llmerr.unavailable", status=status), retry_after=retry_after, **kw)
    return BadRequest(text("llmerr.refused_request", status=status), **kw)


status_error = _status_error  # the generic class and message for an HTTP status (also used by the credential check)


def _known_cause(err: Any, detail: str, label: str, kw: _ErrorFacts, generic: LLMError, *, preset: Any, base_url: Any,
                 profile: Optional[str] = None, error_type: Optional[str] = None, error_code: Optional[str] = None,
                 retry_after: Optional[float] = None, during: str = "request") -> LLMError:
    """The generic error, or an AuthError with code and actions when the answer has a known cause. `during` is
    "models" for a model list (a 403 there means the key works but may not list models)."""
    if preset is None:
        return generic
    from orchestrator.llm.auth.errors import auth_error, classify, engine_name
    try:
        body = err.response.json()  # the whole answer: the SDKs keep only its "error" part as err.body
    except Exception:
        body = getattr(err, "body", None)
    found = classify(preset, err.status_code, detail, body, headers=err.response.headers, base_url=base_url,
                     profile=profile is not None, error_type=error_type, error_code=error_code, during=during)
    if found is None:
        return generic
    code, values = found
    kind = None  # the table row decides the class: a spend cap is not a rate limit to retry
    if code == "anthropic.profile":
        values["profile"] = f" '{profile}'" if profile else ""
        kind = "auth_failed"  # the profile's token was rejected (401); a profile that cannot be read is not
    from orchestrator.llm.auth.store import display_origin
    return auth_error(code, detail=detail, kind=kind, retry_after=retry_after, provider_label=label,
                      engine=engine_name(preset), url=display_origin(base_url), **values, **kw)


def map_anthropic_error(err: BaseException, label: str = "Claude API", provider: str = "anthropic", *,
                        profile: Optional[str] = None, preset: Any = None, base_url: Optional[str] = None,
                        secret: Optional[str] = None) -> LLMError:
    """Maps anthropic SDK exceptions, most specific class first. `profile` is set (the profile name, or "" when
    unknown) when the request was signed in with an `ant auth login` profile instead of an API key. With `preset`,
    answers with a known cause become AuthErrors (code, plain message, actions). `secret` (the key the request
    was sent with) never appears in the message."""
    import anthropic

    if isinstance(err, LLMError):
        return err
    kw = _ErrorFacts(provider=provider)
    if isinstance(err, anthropic.APITimeoutError):
        return ProviderTimeout(say("llmerr.no_answer", label=catalog_said(label)), **kw)
    if isinstance(err, anthropic.APIConnectionError):
        return ProviderUnavailable(say("llmerr.no_connection", label=catalog_said(label)), **kw)
    if isinstance(err, anthropic.APIStatusError):
        kw["status"], kw["request_id"] = err.status_code, getattr(err, "request_id", None)
        retry_after = parse_retry_after(err.response.headers)
        detail = _detail(err, secret)
        error_type = getattr(err, "type", None)
        generic = _status_error(err.status_code, detail, label, retry_after=retry_after,
                                code="insufficient_quota" if error_type == "billing_error" else None, kw=kw)
        return _known_cause(err, detail, label, kw, generic, preset=preset if preset is not None else _CLAUDE,
                            base_url=base_url, profile=profile, error_type=error_type, retry_after=retry_after)
    credentials_error = getattr(anthropic, "CredentialsError", None)
    if credentials_error is not None and isinstance(err, credentials_error):
        from orchestrator.llm.auth.errors import auth_error
        return auth_error("anthropic.profile", detail=redact_secrets(str(err))[:300],
                          profile=f" '{profile}'" if profile else "", **kw)
    return LLMError(say("llmerr.failed", label=catalog_said(label),
                        detail=redact_secrets(without_secret(str(err), secret))[:300]), **kw)


def _locality_refusal(err: BaseException):
    """The LocalityRefused behind an SDK connection error (offline mode refused the address when the connection was
    opened), None otherwise."""
    from orchestrator.utils.locality import LocalityRefused
    seen, current = 0, err
    while current is not None and seen < 8:
        if isinstance(current, LocalityRefused):
            return current
        current = current.__cause__ or current.__context__
        seen += 1
    return None


class _ClaudeAPI:
    """Stands in for the preset when a caller passes none: the Claude API's own causes still apply."""
    adapter = "anthropic"
    id = "anthropic"
    label = "Claude API"
    base_url = "https://api.anthropic.com"

    @staticmethod
    def is_local(url=None) -> bool:
        return False


_CLAUDE = _ClaudeAPI()


def map_openai_error(err: BaseException, label: str = "OpenAI-compatible server", provider: str = "", *,
                     preset: Any = None, base_url: Optional[str] = None, during: str = "request",
                     secret: Optional[str] = None) -> LLMError:
    """Maps openai SDK exceptions, most specific class first. With `preset`, answers with a known cause become
    AuthErrors (code, plain message, actions), and a local server that is not running says so. `during` is
    "models" for the model list. `secret` (the key the request was sent with) never appears in the message."""
    import openai

    if isinstance(err, LLMError):
        return err
    kw = _ErrorFacts(provider=provider)
    if isinstance(err, openai.APITimeoutError):
        return ProviderTimeout(say("llmerr.no_answer", label=catalog_said(label)), **kw)
    if isinstance(err, openai.APIConnectionError):
        refused = _locality_refusal(err)
        if refused is not None:   # offline mode: the connection was not to a checked local address
            return NotConfigured(str(refused), **kw).with_steps(*refused.steps)
        if preset is not None and preset.is_local(base_url):
            from orchestrator.llm.auth.errors import auth_error, engine_name
            from orchestrator.llm.auth.store import display_origin
            return auth_error("local.not_running", engine=engine_name(preset), url=display_origin(base_url),
                              hint=say("autherr.or_check_address"), **kw)
        return ProviderUnavailable(say("llmerr.no_server", label=catalog_said(label)), **kw)
    if isinstance(err, openai.APIStatusError):
        kw["status"], kw["request_id"] = err.status_code, getattr(err, "request_id", None)
        retry_after = parse_retry_after(err.response.headers)
        code = getattr(err, "code", None)
        detail = _detail(err, secret)
        generic = _status_error(err.status_code, detail, label, retry_after=retry_after, code=code, kw=kw)
        return _known_cause(err, detail, label, kw, generic, preset=preset, base_url=base_url, error_code=code,
                            retry_after=retry_after, during=during)
    return LLMError(say("llmerr.failed", label=catalog_said(label),
                        detail=redact_secrets(without_secret(str(err), secret))[:300]), **kw)
