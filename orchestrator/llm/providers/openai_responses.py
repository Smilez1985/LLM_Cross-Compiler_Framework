#!/usr/bin/env python3
"""
OpenAI's own API through the Responses API.

The current models (gpt-6.1-sol, gpt-6-luna, gpt-6-astra) call tools only there: the model pages say
"Chat Completions is supported without tool calling. Use the Responses API for tool calling."

- input items, function tools (strict), tool_choice "auto", JSON answers via text.format json_schema (strict),
  reasoning.effort from the request, no temperature.
- store=false: nothing is kept on OpenAI's side; the output items (reasoning items carry encrypted_content in
  stateless mode) are replayed unchanged as the next request's input.
- prompt_cache_key is a random per-install id, never derived from the user's identity.
- key and base_url are explicit, Authorization is set explicitly (OPENAI_CUSTOM_HEADERS cannot replace it), and
  organization and project are cleared (no OPENAI_ORG_ID / OPENAI_PROJECT_ID from the environment).
"""

from typing import Any, Dict, List, Optional

from orchestrator.llm.errors import NotConfigured, Refused, map_openai_error
from orchestrator.llm.providers.base import DEFAULT_MAX_TOKENS, ProviderAdapter, json_dumps, schema_name
from orchestrator.llm.providers.openai_compat import parse_arguments, prepare_schema
from orchestrator.llm.types import (ChatRequest, ChatResult, Message, ModelInfo, NativeMessage, TokenCount, ToolCall,
                                    Usage)
from orchestrator.utils.said import say


class OpenAIResponsesAdapter(ProviderAdapter):
    family = "openai_responses"
    server_search = True   # the hosted tool web_search (ChatRequest.server_search)

    def __init__(self, preset, *, prompt_cache_key: Optional[str] = None, **kw):
        super().__init__(preset, **kw)
        self.base_url = self.base_url or preset.base_url or "https://api.openai.com/v1"
        self.prompt_cache_key = prompt_cache_key
        self._client = None

    def client(self):
        if self._client is None:
            if not self._api_key:
                raise NotConfigured(say("llmerr.no_key", name=say("llmerr.openai_key")), provider=self.provider)
            self.check_credential_kind()
            import openai
            # http_client None is the SDK's own default client
            self._client = openai.OpenAI(api_key=self._api_key, base_url=self.base_url, max_retries=0,
                                         timeout=self.timeout,
                                         default_headers={**self.preset.headers,
                                                          **self.credential_headers("Authorization"),
                                                          "Authorization": f"Bearer {self._api_key}"},
                                         http_client=self.http_client)
            self._client.organization = None
            self._client.project = None
        return self._client

    def build_params(self, request: ChatRequest, model: str, effort: Optional[str]) -> Dict[str, Any]:
        params: Dict[str, Any] = {
            "model": model,
            "input": render_input(request.messages, self.family),
            "max_output_tokens": request.max_tokens or DEFAULT_MAX_TOKENS,
            "store": False,
        }
        instructions = [request.system] if request.system else []
        instructions += [m.text() for m in _leading_system(request.messages)]
        if instructions:
            params["instructions"] = "\n\n".join(instructions)
        search = request.server_search
        if request.tools or search is not None:
            tools = []
            for t in request.tools:
                schema, strict = prepare_schema(t.input_schema, t.strict)
                tools.append({"type": "function", "name": t.name, "description": t.description,
                              "parameters": schema, "strict": strict})
            if search is not None:
                # The hosted tool runs on OpenAI's side: its calls capped by the person's max_uses (max_tool_calls
                # counts every built-in tool call of the response), the addresses it consulted asked for.
                tools.append({"type": search.tool})
                params["max_tool_calls"] = search.max_uses
                params["include"] = ["web_search_call.action.sources"]
            params["tools"] = tools
            params["tool_choice"] = "auto"
        if request.output_model is not None:
            schema, strict = prepare_schema(request.output_model.model_json_schema(), True)
            params["text"] = {"format": {"type": "json_schema", "name": schema_name(request.output_model),
                                         "schema": schema, "strict": strict}}
        if effort:
            params["reasoning"] = {"effort": effort}
        if request.cache and self.prompt_cache_key:
            params["prompt_cache_key"] = self.prompt_cache_key
        probe = request.cache_probe
        if probe is not None and probe.openai_cache_ttl:
            # Evaluation only (the paid OpenAI test): the pinned SDK types prompt_cache_options.ttl as "30m" only, so
            # the value goes as a plain body field; whether OpenAI accepts it is what the test records.
            params["extra_body"] = {"prompt_cache_options": {"ttl": probe.openai_cache_ttl}}
        return params

    # The fields of a request that responses.input_tokens.count takes (the rest only shapes the answer).
    COUNT_FIELDS = ("model", "input", "instructions", "tools", "tool_choice", "reasoning", "text")

    def count_input_tokens(self, request: ChatRequest, model: str) -> TokenCount:
        """OpenAI's own count of this request's input tokens (responses.input_tokens.count), through this adapter's
        one SDK client. The caller (LLMClient.count_input_tokens) has sanitized the request like a call."""
        effort = self.preset.map_effort(request.effort or self.preset.efforts.get(request.task))
        params = self.build_params(request, model, effort)
        client = self.client()
        try:
            answer = client.responses.input_tokens.count(**{k: params[k] for k in self.COUNT_FIELDS if k in params})
        except Exception as e:
            raise map_openai_error(e, label="OpenAI", provider=self.provider, preset=self.preset,
                                   base_url=self.base_url, secret=self._api_key) from None
        fields = sorted(answer.to_dict()) if hasattr(answer, "to_dict") else []
        return TokenCount(input_tokens=int(getattr(answer, "input_tokens", 0) or 0), response_fields=fields)

    def _complete(self, request: ChatRequest, model: str) -> ChatResult:
        effort = self.preset.map_effort(request.effort or self.preset.efforts.get(request.task))
        params = self.build_params(request, model, effort)
        client = self.client()
        try:
            response = client.responses.create(**params)
        except Exception as e:
            raise map_openai_error(e, label="OpenAI", provider=self.provider, preset=self.preset,
                                   base_url=self.base_url, secret=self._api_key) from None
        return self.to_result(response, model)

    def to_result(self, response: Any, requested_model: str) -> ChatResult:
        items = [item.to_dict() for item in (response.output or [])]
        texts, refusals, calls, found = [], [], [], []
        searches = 0
        for item in items:
            kind = item.get("type")
            if kind == "message":
                for part in item.get("content") or []:
                    if part.get("type") == "output_text":
                        texts.append(part.get("text") or "")
                        found += [a.get("url") for a in part.get("annotations") or []
                                  if isinstance(a, dict) and a.get("type") == "url_citation"]
                    elif part.get("type") == "refusal":
                        refusals.append(part.get("refusal") or "")
            elif kind == "web_search_call":
                action = item.get("action") or {}
                if action.get("type") == "search":
                    searches += 1      # the search actions are the billed calls (OpenAI's pricing page)
                found += [src.get("url") for src in action.get("sources") or [] if isinstance(src, dict)]
                if isinstance(action.get("url"), str):
                    found.append(action["url"])   # open_page and find_in_page name the page they read
            elif kind == "function_call":
                args, problem = parse_arguments(item.get("arguments"))
                calls.append(ToolCall(id=item.get("call_id") or item.get("id"), name=item.get("name", ""),
                                      arguments=args, parse_error=problem))
        text = "".join(texts)
        incomplete = getattr(getattr(response, "incomplete_details", None), "reason", None)
        if calls:
            stop = "tool_use"
        elif incomplete == "max_output_tokens":
            stop = "max_tokens"
        elif incomplete == "content_filter" or refusals:
            stop = "refusal"
        else:
            stop = "end"
        usage = getattr(response, "usage", None)
        details = getattr(usage, "input_tokens_details", None) if usage else None
        cached = getattr(details, "cached_tokens", 0) or 0
        result = ChatResult(
            text=text, tool_calls=calls, stop=stop, model=getattr(response, "model", None) or requested_model,
            provider=self.provider,
            usage=Usage(input_tokens=max(0, (getattr(usage, "input_tokens", 0) or 0) - cached),
                        output_tokens=getattr(usage, "output_tokens", 0) or 0, cache_read_tokens=cached,
                        cache_write_tokens=getattr(details, "cache_write_tokens", 0) or 0),
            message=Message(role="assistant", content=text, tool_calls=calls,
                            native=NativeMessage(family=self.family, payload={"items": items})),
            response_id=str(getattr(response, "id", "") or ""),
            searches=searches,
            found_urls=list(dict.fromkeys(u for u in found if isinstance(u, str) and u)),
        )
        if stop == "refusal":
            result.refusal_category = "content_filter" if incomplete == "content_filter" else "refusal"
            result.refusal_explanation = " ".join(refusals) or None
            raise Refused(say("llmerr.declined", label="OpenAI"), category=result.refusal_category,
                          explanation=result.refusal_explanation, result=result, provider=self.provider)
        return result

    def list_models(self) -> List[ModelInfo]:
        try:
            return [ModelInfo(id=m.id, display_name=m.id) for m in self.client().models.list()]
        except Exception as e:
            raise map_openai_error(e, label="OpenAI", provider=self.provider, preset=self.preset,
                                   base_url=self.base_url, during="models", secret=self._api_key) from None


def _leading_system(messages: List[Message]) -> List[Message]:
    lead = []
    for m in messages:
        if m.role != "system":
            break
        lead.append(m)
    return lead


def _input_content(content) -> Any:
    if isinstance(content, str):
        return content
    parts = []
    for b in content:
        if b["type"] == "text":
            parts.append({"type": "input_text", "text": b.get("text", "")})
        elif b["type"] == "image":
            parts.append({"type": "input_image",
                          "image_url": f"data:{b.get('media_type', 'image/png')};base64,{b.get('data', '')}"})
    return parts


def render_input(messages: List[Message], family: str) -> List[Dict[str, Any]]:
    items: List[Dict[str, Any]] = []
    skip = len(_leading_system(messages))  # those go into `instructions`
    for msg in messages[skip:]:
        if msg.role == "system":
            items.append({"role": "developer", "content": msg.text()})
        elif msg.role == "user":
            items.append({"role": "user", "content": _input_content(msg.content)})
        elif msg.role == "assistant":
            if msg.native is not None and msg.native.family == family:
                items.extend(msg.native.payload.get("items", []))
            else:
                if msg.text():
                    items.append({"role": "assistant", "content": msg.text()})
                items += [{"type": "function_call", "call_id": c.id, "name": c.name,
                           "arguments": json_dumps(c.arguments)} for c in msg.tool_calls]
        elif msg.role == "tool":
            text = msg.text()
            items.append({"type": "function_call_output", "call_id": msg.tool_call_id,
                          "output": f"Error: {text}" if msg.is_error else text})
    return items
