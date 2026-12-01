#!/usr/bin/env python3
"""
Provider-neutral request/response types of the LLM layer.

Conversations are append-only: a ChatResult carries the provider's own assistant message (`native`), which
goes back into the history unchanged. Claude binds its thinking blocks to the exact conversation prefix, and
every provider's prompt cache is a prefix match, so earlier turns must never be rebuilt or edited.
"""

import json
import re
from typing import Any, Dict, List, Literal, Optional, Type, Union

from pydantic import BaseModel, ConfigDict, Field, field_validator

Role = Literal["user", "assistant", "tool", "system"]
Effort = Literal["low", "medium", "high", "xhigh", "max"]
Task = Literal["chat", "tools", "json", "healing"]
StopReason = Literal["end", "tool_use", "max_tokens", "refusal"]

TASKS: tuple = ("chat", "tools", "json", "healing")
EFFORTS: tuple = ("low", "medium", "high", "xhigh", "max")


class NativeMessage(BaseModel):
    """A provider's assistant turn exactly as returned (thinking blocks, reasoning items, ids).
    Only the adapter family that produced it reads `payload`; others fall back to the neutral fields."""
    model_config = ConfigDict(frozen=True)

    family: str
    payload: Dict[str, Any]

    def __repr__(self) -> str:  # payloads can be large; keep logs readable
        return f"NativeMessage(family={self.family!r})"


class ToolCall(BaseModel):
    id: str
    name: str
    arguments: Dict[str, Any] = Field(default_factory=dict)
    parse_error: Optional[str] = None  # the model sent arguments that are not a JSON object


class Message(BaseModel):
    """One turn. `content` is plain text or a list of neutral blocks:
    {"type": "text", "text": ...} or {"type": "image", "media_type": "image/png", "data": <base64>}."""
    role: Role
    content: Union[str, List[Dict[str, Any]]] = ""
    tool_call_id: Optional[str] = None   # role == "tool": the call this result answers
    is_error: bool = False               # role == "tool": the tool failed
    tool_calls: List[ToolCall] = Field(default_factory=list)  # role == "assistant"
    native: Optional[NativeMessage] = None                    # role == "assistant"

    @field_validator("content")
    @classmethod
    def _blocks_have_type(cls, value):
        if isinstance(value, list):
            for block in value:
                if not isinstance(block, dict) or block.get("type") not in ("text", "image"):
                    raise ValueError("content blocks must be {'type': 'text'|'image', ...}")
        return value

    def text(self) -> str:
        if isinstance(self.content, str):
            return self.content
        return "".join(b.get("text", "") for b in self.content if b.get("type") == "text")

    @classmethod
    def user(cls, text: str) -> "Message":
        return cls(role="user", content=text)

    @classmethod
    def tool_result(cls, call_id: str, content: str, is_error: bool = False) -> "Message":
        return cls(role="tool", tool_call_id=call_id, content=content, is_error=is_error)


class ToolSpecLLM(BaseModel):
    """A tool as the model sees it. `input_schema` is a JSON schema of an object."""
    name: str = Field(pattern=r"^[A-Za-z0-9_-]{1,64}$")
    description: str = ""
    input_schema: Dict[str, Any] = Field(default_factory=lambda: {"type": "object", "properties": {}})
    strict: bool = True

    @classmethod
    def from_model(cls, name: str, description: str, input_model: Type[BaseModel],
                   strict: bool = True) -> "ToolSpecLLM":
        return cls(name=name, description=description, input_schema=input_model.model_json_schema(), strict=strict)

    @classmethod
    def from_tool_spec(cls, spec) -> "ToolSpecLLM":
        """From an orchestrator.tools.registry.ToolSpec."""
        return cls.from_model(spec.name, spec.description, spec.input_model)


class CacheProbe(BaseModel):
    """Evaluation only (orchestrator/evals/ditto_eval.py, the `tokens` and `openai_paid` kinds): what a measuring call
    asks the provider for besides the answer. Product code never sets it. Anthropic: `diagnostics` with the previous
    response's id, so the answer names why the prompt cache missed (ChatResult.cache_miss_reason). OpenAI Responses:
    `prompt_cache_options.ttl`, sent through extra_body because the pinned SDK types only "30m"."""
    model_config = ConfigDict(frozen=True)

    anthropic_diagnostics: bool = False
    previous_message_id: Optional[str] = Field(default=None, max_length=200)
    openai_cache_ttl: Optional[str] = Field(default=None, pattern=r"^\d{1,3}[mh]$")


class ServerSearch(BaseModel):
    """The provider's own web search for one call (DESIGN, Ditto as the pilot, step 3c-4b): `tool` as the catalogue
    names it (llm/catalog.WebSearchSpec.tool) and `max_uses`, the most searches the person allows for this call. Only
    the adapters that can switch it on take it (ProviderAdapter.server_search); every other adapter refuses it."""
    model_config = ConfigDict(frozen=True)

    tool: str = Field(min_length=1, max_length=80)
    max_uses: int = Field(ge=1, le=50)


class ChatRequest(BaseModel):
    model_config = ConfigDict(arbitrary_types_allowed=True)

    system: str = ""
    messages: List[Message]
    tools: List[ToolSpecLLM] = Field(default_factory=list)
    output_model: Optional[Type[BaseModel]] = None  # forces a JSON answer validated into this model
    max_tokens: Optional[int] = Field(default=None, ge=1)
    effort: Optional[Effort] = None
    task: Task = "chat"
    cache: bool = True
    # The cache lifetime of Claude's cache points (llm/cloud_cache.py); None: the person's ai_cache_ttl (LLMClient.chat)
    cache_ttl: Optional[Literal["5m", "1h"]] = None
    model: Optional[str] = None  # overrides the configured model for this one call
    cache_probe: Optional[CacheProbe] = None  # evaluation only (CacheProbe)
    server_search: Optional[ServerSearch] = None  # the provider's own web search for this call (ServerSearch)


class Usage(BaseModel):
    input_tokens: int = 0       # uncached input
    output_tokens: int = 0
    cache_read_tokens: int = 0
    cache_write_tokens: int = 0
    cache_write_1h_tokens: int = 0   # the part of cache_write_tokens written for 1 hour (Anthropic's cache_creation)

    def __add__(self, other: "Usage") -> "Usage":
        return Usage(**{k: getattr(self, k) + getattr(other, k) for k in type(self).model_fields})


class ChatResult(BaseModel):
    model_config = ConfigDict(arbitrary_types_allowed=True)

    text: str = ""
    tool_calls: List[ToolCall] = Field(default_factory=list)
    parsed: Optional[BaseModel] = None
    stop: StopReason = "end"
    usage: Usage = Field(default_factory=Usage)
    model: str = ""
    provider: str = ""
    message: Message                      # the final assistant turn
    new_messages: List[Message] = Field(default_factory=list)  # everything to append, in order (see repair retry)
    refusal_category: Optional[str] = None
    refusal_explanation: Optional[str] = None
    response_id: str = ""                     # the provider's id of this answer (msg_..., resp_...), "" when none
    # With ChatRequest.server_search: the searches the provider reports for this answer (billed per search) and the
    # addresses its results returned (the only sources a search of this call found).
    searches: int = 0
    found_urls: List[str] = Field(default_factory=list)
    # Only with a CacheProbe asking for Anthropic's diagnostics: why the prompt cache missed against the previous
    # response ("system_changed", "tools_changed", "messages_changed", ...), "none" when it found no divergence,
    # "pending" when the comparison was not finished; None when not asked.
    cache_miss_reason: Optional[str] = None
    cache_missed_tokens: Optional[int] = None  # the provider's estimate of what the miss cost, when it names one
    # What the prompt filter replaced in this call's request, by place and kind, and what was put back in the answer
    # (llm/filter_report.FilterReport); None for a local model (nothing leaves) and when nothing was replaced.
    filter: Optional[Any] = Field(default=None, exclude=True, repr=False)

    def model_post_init(self, __context: Any) -> None:
        if not self.new_messages:
            self.new_messages = [self.message]


class TokenCount(BaseModel):
    """A provider's own count of a request's input tokens (LLMClient.count_input_tokens). `response_fields` are the
    names of the fields the count's answer carried (to see whether it names a charge), never their values."""
    input_tokens: int = Field(ge=0)
    response_fields: List[str] = Field(default_factory=list)


class ModelInfo(BaseModel):
    id: str
    display_name: str = ""
    max_input_tokens: Optional[int] = None
    max_tokens: Optional[int] = None
    capabilities: Dict[str, Any] = Field(default_factory=dict)


def json_dumps(value: Any) -> str:
    """Deterministic JSON for anything that becomes part of a prompt (stable prefix = cache hits): sorted keys, no
    spaces, non-ASCII text as it is (fewer tokens than \\u escapes). The provider adapters serialize tool call
    arguments with it on every request, so its output for a given value never changes (append-only rule above)."""
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=str)


# DEL and the C1 controls: JSON escapes only C0 by itself, and ensure_ascii=False would let these through raw. A lone
# surrogate too (a POSIX file name that is not UTF-8, as os.fsdecode gives it): written raw, the request to the provider
# cannot be encoded; escaped, it is valid JSON that reads back as the same value.
_CONTROLS = re.compile("[\x7f-\x9f\ud800-\udfff]")


def tool_result_text(value: Any) -> str:
    """Tool outputs as text for the model: text as it is; pydantic models and dicts as json_dumps (compact, sorted
    keys; a list keeps its order), with every control character escaped. Only new tool results are made this way: a
    stored turn keeps the bytes it was sent with."""
    if isinstance(value, str):
        return value
    if isinstance(value, BaseModel):
        value = value.model_dump(mode="json")
    return _CONTROLS.sub(lambda m: f"\\u{ord(m.group()):04x}", json_dumps(value))
