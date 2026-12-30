#!/usr/bin/env python3
"""
OpenAI-compatible servers through the openai SDK (Chat Completions): llama-server, Ollama (/v1), vLLM,
LM Studio, OpenRouter, DeepSeek and Google Gemini's OpenAI-compatible endpoint.

- tools in function format with tool_choice "auto"; JSON answers via response_format json_schema (strict when
  the schema allows it), validated locally with one repair attempt.
- effort is sent only where the preset says the server understands it (llama-server: reasoning_effort, where
  "none" turns thinking off; Ollama and Gemini: reasoning_effort; OpenRouter: the reasoning object).
- prompt caching through OpenRouter (llm/cloud_cache.py): for an anthropic/ model the system message carries a
  cache_control block and the request the top-level cache_control, as OpenRouter documents for Anthropic; every other
  upstream and server gets nothing (they cache by themselves or not at all). Cached and written tokens are read from
  usage.prompt_tokens_details (cached_tokens, cache_write_tokens) and taken out of prompt_tokens.
- llama-server takes the schema branch when tools and response_format arrive together and ignores the tools,
  so for presets with no_tools_with_response_format the schema moves into the system prompt while tools are on.
- DeepSeek (preset fields, DESIGN decision round 169): json_object_only (the schema goes into the system prompt, and
  json_object is asked for without tools only: DeepSeek replaces an answer that is no JSON with spaces), strict_tools
  off, reasoning_passback (with tools an earlier answer without reasoning_content is refused, so one that has none,
  from another provider for example, gets an empty one), and an answer it broke off is an error that is tried again.
- the SDK's environment fallbacks (OPENAI_API_KEY, OPENAI_ORG_ID, OPENAI_PROJECT_ID, OPENAI_BASE_URL) never
  reach third-party servers: key and URL are passed explicitly, organization and project are cleared, and the
  Authorization header is set explicitly, so an Authorization line in OPENAI_CUSTOM_HEADERS cannot replace it.
"""

import ast
import json
import re
from typing import Any, Dict, List, Optional

from orchestrator.llm.errors import NotConfigured, ProviderUnavailable, Refused, map_openai_error
from orchestrator.llm.providers.base import (DEFAULT_MAX_TOKENS, ProviderAdapter, json_dumps, schema_name,
                                             strict_object_schema)
from orchestrator.llm.types import (ChatRequest, ChatResult, Message, ModelInfo, NativeMessage, StopReason, TokenCount,
                                    ToolCall, Usage)
from orchestrator.utils.fields import dict_field
from orchestrator.utils.said import catalog_said, say

_STOP: Dict[str, StopReason] = {"stop": "end", "tool_calls": "tool_use", "function_call": "tool_use",
                                "length": "max_tokens", "content_filter": "refusal"}
_BROKEN_OFF = ("insufficient_system_resource", "aborted")   # DeepSeek: the answer ended before it was complete
_PASSTHROUGH = ("reasoning_content", "reasoning_details")  # reasoning some servers want back (llama-server, OpenRouter)
NO_KEY = "not-needed"  # local servers ignore the key, but the SDK requires a value


def is_strict_compatible(schema: Any) -> bool:
    """Strict mode needs closed objects everywhere (no free-form dicts)."""
    if isinstance(schema, dict):
        if schema.get("type") == "object" and schema.get("additionalProperties", False) is not False:
            return False
        return all(is_strict_compatible(v) for v in schema.values())
    if isinstance(schema, list):
        return all(is_strict_compatible(v) for v in schema)
    return True


def prepare_schema(schema: Dict[str, Any], want_strict: bool):
    strict = strict_object_schema(schema)
    if want_strict and is_strict_compatible(strict):
        return strict, True
    return schema, False


_REPAIR_LIMIT = 100_000  # characters; longer argument text is never repaired
_FENCE = re.compile(r"^```(?:json)?\s*(.*?)\s*```$", re.DOTALL)


def _repaired(raw: Optional[str]) -> Optional[Any]:
    """One cautious syntax repair of tool arguments a model sent, as structured answers already allow: a code
    fence around them, or a Python-style object (single quotes, True/False/None, a trailing comma), read with
    ast.literal_eval (it evaluates literals only, never code). Anything else stays an error."""
    if not isinstance(raw, str) or len(raw) > _REPAIR_LIMIT:
        return None
    text = raw.strip()
    fenced = _FENCE.match(text)
    if fenced:
        text = fenced.group(1)
        try:
            return json.loads(text)
        except ValueError:
            pass
    try:
        return ast.literal_eval(text)
    except (ValueError, SyntaxError, TypeError, MemoryError, RecursionError):
        return None


def parse_arguments(raw: Optional[str]):
    try:
        value = json.loads(raw or "{}")
    except (TypeError, ValueError) as e:
        value = _repaired(raw)
        if not isinstance(value, dict):
            return {}, f"arguments are not valid JSON ({e.__class__.__name__})"
    if not isinstance(value, dict):
        return {}, "arguments must be a JSON object"
    return value, None


class OpenAICompatAdapter(ProviderAdapter):
    family = "openai_compat"

    def __init__(self, preset, **kw):
        super().__init__(preset, **kw)
        self._client = None

    @property
    def label(self) -> str:
        return self.preset.label

    def client(self):
        if self._client is None:
            if not self.base_url:
                raise NotConfigured(say("llmerr.no_url", label=catalog_said(self.label)), provider=self.provider)
            self.check_credential_kind()
            import openai
            api_key = self._api_key or NO_KEY
            # http_client None is the SDK's own default client
            self._client = openai.OpenAI(api_key=api_key, base_url=self.base_url, max_retries=0,
                                         timeout=self.timeout,
                                         default_headers={**self.preset.headers,
                                                          **self.credential_headers("Authorization"),
                                                          "Authorization": f"Bearer {api_key}"},
                                         http_client=self.http_client)
            self._client.organization = None  # read from OPENAI_ORG_ID otherwise and sent to this server
            self._client.project = None
        return self._client

    # --- request ------------------------------------------------------------------------------------------
    def build_params(self, request: ChatRequest, model: str, effort: Optional[str]) -> Dict[str, Any]:
        system = request.system
        schema_param = None
        if request.output_model is not None:
            schema, strict = prepare_schema(request.output_model.model_json_schema(), True)
            if self.preset.json_object_only or (request.tools and self.preset.no_tools_with_response_format):
                system = (system + "\n\n" if system else "") + (
                    "When you give your final answer (after any tool calls), reply with only JSON that matches "
                    f"this JSON schema, nothing else:\n{json_dumps(schema)}")
                if self.preset.json_object_only and not request.tools:
                    schema_param = {"type": "json_object"}
            else:
                schema_param = {"type": "json_schema",
                                "json_schema": {"name": schema_name(request.output_model), "schema": schema,
                                                "strict": strict}}
        params: Dict[str, Any] = {
            "model": model,
            "messages": render_messages(system, request.messages, self.family),
            "max_tokens": request.max_tokens or DEFAULT_MAX_TOKENS,
        }
        if request.tools and self.preset.reasoning_passback:
            params["messages"] = [{**m, "reasoning_content": ""} if m["role"] == "assistant"
                                  and not isinstance(m.get("reasoning_content"), str) else m
                                  for m in params["messages"]]   # a copy: the kept message stays as it was
        if request.tools:
            tools = []
            for t in request.tools:
                schema, strict = prepare_schema(t.input_schema, t.strict and self.preset.strict_tools)
                fn: Dict[str, Any] = {"name": t.name, "description": t.description, "parameters": schema}
                if strict:
                    fn["strict"] = True
                tools.append({"type": "function", "function": fn})
            params["tools"] = tools
            params["tool_choice"] = "auto"
        if schema_param:
            params["response_format"] = schema_param
        if effort:
            if self.preset.reasoning == "reasoning_effort":
                params["reasoning_effort"] = effort
            elif self.preset.reasoning == "reasoning_object":
                params["extra_body"] = {"reasoning": {"effort": effort}}
        from orchestrator.llm.cloud_cache import cache_way
        from orchestrator.llm.providers.anthropic import cache_point
        point = cache_point(request)
        if point and cache_way(self.preset, model) == "openrouter_breakpoints":
            first = params["messages"][0] if params["messages"] else None
            if first and first.get("role") == "system" and isinstance(first.get("content"), str) and first["content"]:
                # the stable prefix ends with the system text (the tools come before it on Anthropic's side)
                params["messages"][0] = {"role": "system", "content": [{"type": "text", "text": first["content"],
                                                                        "cache_control": dict(point)}]}
            params["extra_body"] = {**params.get("extra_body", {}), "cache_control": point}  # the moving tail
        return params

    def _complete(self, request: ChatRequest, model: str) -> ChatResult:
        effort = self.preset.map_effort(request.effort or self.preset.efforts.get(request.task))
        params = self.build_params(request, model, effort)
        client = self.client()
        try:
            response = client.chat.completions.create(**params)
        except Exception as e:
            raise map_openai_error(e, label=self.label, provider=self.provider, preset=self.preset,
                                   base_url=self.base_url, secret=self._api_key) from None
        return self.to_result(response, model)

    def to_result(self, response: Any, requested_model: str) -> ChatResult:
        if not getattr(response, "choices", None):
            raise map_openai_error(RuntimeError("the server returned no answer"), label=self.label,
                                   provider=self.provider)
        choice = response.choices[0]
        if choice.finish_reason in _BROKEN_OFF:
            raise ProviderUnavailable(say("llmerr.broke_off", label=catalog_said(self.label),
                                          reason=choice.finish_reason), provider=self.provider)
        msg = choice.message
        text = msg.content or ""
        calls: List[ToolCall] = []
        native_calls = []
        for tc in msg.tool_calls or []:
            fn = getattr(tc, "function", None)
            if fn is None:
                continue
            args, problem = parse_arguments(fn.arguments)
            calls.append(ToolCall(id=tc.id, name=fn.name, arguments=args, parse_error=problem))
            native_calls.append({"id": tc.id, "type": "function",
                                 "function": {"name": fn.name, "arguments": fn.arguments or "{}"}})
        payload: Dict[str, Any] = {"role": "assistant", "content": msg.content}
        if native_calls:
            payload["tool_calls"] = native_calls
        extra = msg.model_extra or {}
        for key in _PASSTHROUGH:
            if extra.get(key):
                payload[key] = extra[key]
        stop: StopReason = _STOP.get(choice.finish_reason or "stop", "end")
        if calls and stop == "end":
            stop = "tool_use"  # some servers report "stop" together with tool calls
        usage = getattr(response, "usage", None)
        details = getattr(usage, "prompt_tokens_details", None) if usage else None
        hits = getattr(details, "cached_tokens", None)
        if hits is None:   # DeepSeek documents both fields as the same number
            hits = getattr(usage, "prompt_cache_hit_tokens", None)
        cached = _count(hits)
        # OpenRouter names the tokens written to the cache (only where the upstream charges for writes); the SDK keeps
        # the field it does not type among the extras
        written = _count(getattr(details, "cache_write_tokens", None)
                         if details is not None and not isinstance(details, dict) else None)
        if not written and details is not None:
            extra = details if isinstance(details, dict) else (getattr(details, "model_extra", None) or {})
            written = _count(extra.get("cache_write_tokens"))
        result = ChatResult(
            text=text, tool_calls=calls, stop=stop, model=getattr(response, "model", None) or requested_model,
            provider=self.provider,
            usage=Usage(input_tokens=max(0, (getattr(usage, "prompt_tokens", 0) or 0) - cached - written),
                        output_tokens=getattr(usage, "completion_tokens", 0) or 0, cache_read_tokens=cached,
                        cache_write_tokens=written),
            message=Message(role="assistant", content=text, tool_calls=calls,
                            native=NativeMessage(family=self.family, payload=payload)),
        )
        refusal = getattr(msg, "refusal", None)
        if refusal or stop == "refusal":
            result.stop = "refusal"
            result.refusal_category = "content_filter" if stop == "refusal" else "refusal"
            result.refusal_explanation = refusal or None
            raise Refused(say("llmerr.declined", label=catalog_said(self.label)), category=result.refusal_category,
                          explanation=refusal or None, result=result, provider=self.provider)
        return result

    # --- the context window and the count of a llama.cpp server (llm/context_window.py, llm/token_count.py) --------
    PROBE_TIMEOUT = 5.0

    def _root(self) -> str:
        """The server's address without its OpenAI path (http://host:port/v1 -> http://host:port)."""
        from urllib.parse import urlsplit, urlunsplit
        parts = urlsplit(str(self.base_url or ""))
        path = parts.path.rstrip("/")
        for suffix in ("/v1", "/api/v1", "/v1beta/openai"):
            if path.endswith(suffix):
                path = path[:-len(suffix)]
                break
        return urlunsplit((parts.scheme, parts.netloc, path, "", ""))

    def _get(self, url: str) -> Any:
        return self.client().get(url, cast_to=object, options={"timeout": self.PROBE_TIMEOUT})

    def _post(self, url: str, body: Dict[str, Any]) -> Any:
        return self.client().post(url, cast_to=object, body=body, options={"timeout": self.PROBE_TIMEOUT})

    @staticmethod
    def _int(value: Any) -> Optional[int]:
        return value if isinstance(value, int) and not isinstance(value, bool) and value > 0 else None

    def _llama_props(self) -> Optional[int]:
        """llama.cpp's GET /props: the slot's context (default_generation_settings.n_ctx), or None."""
        try:
            data = self._get(self._root() + "/props")
        except Exception:  # noqa: BLE001 - not a llama.cpp server
            return None
        settings = data.get("default_generation_settings") if isinstance(data, dict) else None
        return self._int(settings.get("n_ctx")) if isinstance(settings, dict) else None

    def _ollama(self, model: str):
        """Ollama: /api/ps names the loaded model's context_length; before it is loaded, Ollama's documented default
        of 4096, at most the model's own <architecture>.context_length of /api/show (asked again next time)."""
        from orchestrator.llm.context_window import ServerWindow
        try:
            running = self._get(self._root() + "/api/ps")
        except Exception:  # noqa: BLE001 - not Ollama
            return None
        if not isinstance(running, dict) or not isinstance(running.get("models"), list):
            return None
        for entry in running["models"]:
            if isinstance(entry, dict) and model in (entry.get("name"), entry.get("model")):
                tokens = self._int(entry.get("context_length"))
                if tokens:
                    return ServerWindow(tokens=tokens, how="Ollama GET /api/ps context_length (the loaded model)")
        trained = None
        try:
            shown = self._post(self._root() + "/api/show", {"model": model})
            info = shown.get("model_info") if isinstance(shown, dict) else None
            if isinstance(info, dict):
                trained = next((self._int(v) for k, v in info.items() if str(k).endswith(".context_length")
                                and self._int(v)), None)
        except Exception:  # noqa: BLE001 - the model is unknown to Ollama: its default only
            trained = None
        tokens = min(4096, trained) if trained else 4096
        return ServerWindow(tokens=tokens, cache=False, how="Ollama's documented default of 4096 tokens (the model is "
                                                            "not loaded yet; /api/ps is asked again next time)")

    def _lm_studio(self, model: str):
        """LM Studio's GET /api/v1/models: the loaded instance's context_length, else max_context_length."""
        from orchestrator.llm.context_window import ServerWindow
        try:
            data = self._get(self._root() + "/api/v1/models")
        except Exception:  # noqa: BLE001 - not LM Studio
            return None
        items = data.get("models") if isinstance(data, dict) else None
        if not isinstance(items, list):
            items = data.get("data") if isinstance(data, dict) else None
        for item in items if isinstance(items, list) else []:
            if not isinstance(item, dict) or model not in (item.get("key"), item.get("id")):
                continue
            for instance in item.get("loaded_instances") or []:
                config = instance.get("config") if isinstance(instance, dict) else None
                tokens = self._int(config.get("context_length")) if isinstance(config, dict) else None
                if tokens:
                    return ServerWindow(tokens=tokens, how="LM Studio GET /api/v1/models, the loaded instance's "
                                                           "context_length")
            tokens = self._int(item.get("max_context_length"))
            if tokens:
                return ServerWindow(tokens=tokens, how="LM Studio GET /api/v1/models max_context_length")
        return None

    def _model_list(self, model: str):
        """The /models list's context_length (OpenRouter) or max_model_len (vLLM), when the server sends one."""
        from orchestrator.llm.context_window import ServerWindow
        try:
            listed = self.list_models()
        except Exception:  # noqa: BLE001 - no list: nothing told
            return None
        for info in listed:
            if info.id == model and info.max_input_tokens:
                field = info.capabilities.get("length_field", "context_length")
                return ServerWindow(tokens=int(info.max_input_tokens), max_output=info.max_tokens,
                                    how=f"{self.label} GET /models {field}")
        return None

    def context_window(self, model: str):
        """What this server says about `model`'s window: a local engine is recognised by its answers (llama.cpp
        /props, Ollama /api/ps, LM Studio /api/v1/models); every server's /models list is read last."""
        from orchestrator.llm.context_window import ServerWindow
        if self.preset.category == "local_engine" or self.preset.runtime_endpoint:
            n_ctx = self._llama_props()
            if n_ctx:
                return ServerWindow(tokens=n_ctx, how="llama.cpp GET /props default_generation_settings.n_ctx")
            for probe in (self._ollama, self._lm_studio):
                told = probe(model)
                if told is not None:
                    return told
        return self._model_list(model)

    def count_input_tokens(self, request: ChatRequest, model: str) -> TokenCount:
        """A llama.cpp server's exact count: the request rendered with the server's own chat template
        (POST /apply-template with messages and tools), then POST /tokenize of that text. NotConfigured for a server
        that is not llama.cpp, and for a cloud server before any request."""
        if not (self.preset.category == "local_engine" or self.preset.runtime_endpoint):
            raise NotConfigured(f"{self.label} has no token count endpoint in this framework.", provider=self.provider)
        params = self.build_params(request, model, None)
        body = {"messages": params["messages"]}
        if "tools" in params:
            body["tools"] = params["tools"]
        try:
            rendered = self._post(self._root() + "/apply-template", body)
            prompt = rendered.get("prompt") if isinstance(rendered, dict) else None
            if not isinstance(prompt, str):
                raise ValueError("no prompt")
            counted = self._post(self._root() + "/tokenize", {"content": prompt, "add_special": True})
            tokens = counted.get("tokens") if isinstance(counted, dict) else None
            if not isinstance(tokens, list):
                raise ValueError("no tokens")
        except Exception as e:  # noqa: BLE001 - not a llama.cpp server
            raise NotConfigured(f"{self.label}: this server has no token count ({e.__class__.__name__}).",
                                provider=self.provider) from None
        return TokenCount(input_tokens=len(tokens), response_fields=["tokens"])

    def list_models(self) -> List[ModelInfo]:
        try:
            page = self.client().models.list()
            models = []
            for m in page:
                extra = m.model_extra or {}
                model_id = m.id[len("models/"):] if m.id.startswith("models/") else m.id  # Gemini lists models/<id>
                # OpenRouter, vLLM (when it sends it), DeepSeek
                field = next((f for f in ("context_length", "max_model_len", "context_window")
                              if self._int(extra.get(f))), "")
                length = self._int(extra.get(field)) if field else None
                most = self._int(dict_field(extra, "top_provider").get("max_completion_tokens")) \
                    or self._int(extra.get("max_output_tokens"))
                caps = {k: extra[k] for k in ("supported_parameters",) if k in extra}
                if field:
                    caps["length_field"] = field
                models.append(ModelInfo(id=model_id, display_name=str(extra.get("name") or model_id),
                                        max_input_tokens=length, capabilities=caps,
                                        max_tokens=most))
            return models
        except Exception as e:
            raise map_openai_error(e, label=self.label, provider=self.provider, preset=self.preset,
                                   base_url=self.base_url, during="models", secret=self._api_key) from None


def _count(value: Any) -> int:
    return value if isinstance(value, int) and not isinstance(value, bool) and value > 0 else 0


def _content(content) -> Any:
    if isinstance(content, str):
        return content
    parts = []
    for b in content:
        if b["type"] == "text":
            parts.append({"type": "text", "text": b.get("text", "")})
        elif b["type"] == "image":
            url = f"data:{b.get('media_type', 'image/png')};base64,{b.get('data', '')}"
            parts.append({"type": "image_url", "image_url": {"url": url}})
    return parts


def render_messages(system: str, messages: List[Message], family: str) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    leading_system = [system] if system else []
    started = False
    for msg in messages:
        if msg.role == "system":
            if not started:
                leading_system.append(msg.text())
            else:
                # Many chat templates accept a system message only at the start.
                out.append({"role": "user", "content": f"[System note] {msg.text()}"})
            continue
        started = True
        if msg.role == "user":
            out.append({"role": "user", "content": _content(msg.content)})
        elif msg.role == "assistant":
            if msg.native is not None and msg.native.family == family:
                out.append(msg.native.payload)
            else:
                entry: Dict[str, Any] = {"role": "assistant", "content": msg.text() or None}
                if msg.tool_calls:
                    entry["tool_calls"] = [{"id": c.id, "type": "function",
                                            "function": {"name": c.name, "arguments": json_dumps(c.arguments)}}
                                           for c in msg.tool_calls]
                out.append(entry)
        elif msg.role == "tool":
            text = msg.text()
            out.append({"role": "tool", "tool_call_id": msg.tool_call_id,
                        "content": f"Error: {text}" if msg.is_error else text})
    if leading_system:
        out.insert(0, {"role": "system", "content": "\n\n".join(leading_system)})
    return out
