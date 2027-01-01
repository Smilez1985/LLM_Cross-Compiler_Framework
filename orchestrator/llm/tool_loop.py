#!/usr/bin/env python3
"""
A thin tool loop on top of LLMClient.chat().

The history only grows: assistant turns are appended exactly as the provider returned them, the tools array is
the same object on every step, and each step's tool results go back together (one user turn on Claude).
That keeps the prompt cache warm and Claude's preserved thinking valid across the loop.

An early honest stop (MCP design 6.11 D8): after `stop_after` failed tool calls in a row without progress (the same
tool, reason code and field as the failure before it) or a `repeat_refused`, one instruction is appended telling the
model to stop calling tools and answer the user with what it tried, what failed and why; tool calls after it are
answered without running, and the loop ends at most two turns later. A model that fixes one input error after another makes progress and is not stopped, and
while the last result is an input error it is fixing, the step budget grows by up to `extra_steps`.

A repeated result (decision: smaller tool results): a call whose result is byte for byte what an earlier call of the same
tool with the same arguments returned, while that earlier result is still in the request, is answered with
DUPLICATE_TEXT ("same result as tool call #<id>") instead of the bytes again (ResultIndex). Only results that went
through without an error count; old turns are never rewritten, and a result no longer in the request (a conversation
summarized and continued) is never pointed at. The random id of an untrusted-data block is not part of the bytes.

A call that waits for a decision (reason code waiting_for_approval or question_changed, delegation design 3.5) has not
failed: its result goes back as a plain result (not an error) and never counts toward the failure streak.

Tool calls and results pair up (every provider rejects a conversation that goes on after an unanswered call; Claude
also a result whose call is not in the assistant turn before it):
- conversation_is_consistent(messages): every result answers a call of the assistant turn before it, and every call is
  answered before the conversation goes on (open calls at the very end are allowed: the next turn closes them);
- open_tool_calls(messages) / close_open_calls(messages): the calls of the last assistant turn that no result answers
  yet, and an error result (CALL_NOT_RUN) for each, to append (nothing earlier is rebuilt). The loop closes the calls of
  an answer cut off at the length limit itself; Ditto closes those of a history saved by an earlier version before the
  next question.
"""

import hashlib
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

from orchestrator.llm.errors import Refused
from orchestrator.llm.filter_report import NO_CALL, calling
from orchestrator.llm.types import (ChatRequest, ChatResult, Message, ToolCall, ToolSpecLLM, Usage, json_dumps,
                                    tool_result_text)
from orchestrator.tools.normalize import PENDING_CODES as _PENDING
from orchestrator.utils.helpers import redact_secrets
from orchestrator.utils.untrusted import without_boundary_ids, wrap_untrusted

ExecuteTool = Callable[[str, dict], Any]

STOP_TEXT = ("Several tool calls failed. Do not call more tools. Answer the user now: what you tried, what failed and "
             "why, and what they can do.")
NOT_RUN_TEXT = "Not run: several tool calls failed before. Answer the user now without calling more tools."
# Errors the model removes by changing its call (a missing, unknown or invalid argument).
INPUT_ERROR_CODES = frozenset({"unknown_argument", "missing_argument", "invalid_value"})
# A call that waits for a decision: not a failure (normalize.PENDING_CODES, the one list of them).
PENDING_CODES = frozenset(_PENDING)
# The result of a call that never ran because the answer ended before it was complete (length limit).
CALL_NOT_RUN = "Not run: the answer was cut off before this tool call was complete."
# The result of a call that never ran because the person cancelled the turn (run_tool_loop's `cancelled`).
CALL_CANCELLED = "Not run: the person cancelled this turn before this tool call ran."
# The answer to a call whose result is byte for byte one still in the request (ResultIndex).
DUPLICATE_TEXT = "same result as tool call #{call_id}"


def result_key(name: str, arguments: Any, text: str) -> Tuple[str, str, str]:
    """What makes two tool results the same: the tool, its arguments (as json_dumps writes them, so their order does
    not matter) and the sha256 of the result text without the random ids of its untrusted-data blocks."""
    digest = hashlib.sha256(without_boundary_ids(text).encode("utf-8", "surrogatepass")).hexdigest()
    return str(name), json_dumps(arguments if arguments is not None else {}), digest


class ResultIndex:
    """The successful text results in a request, by result_key, each with the id of the call that first returned it.
    `sent(call, text)` is what goes to the model for a new result: DUPLICATE_TEXT naming that call when the same result
    is still in the request, else the text itself (which is then indexed)."""

    def __init__(self, messages: Sequence[Message] = ()):
        self._seen: Dict[Tuple[str, str, str], str] = {}
        calls: Dict[str, ToolCall] = {}
        for msg in messages:
            if msg.role == "assistant":
                calls.update({c.id: c for c in msg.tool_calls})
            elif msg.role == "tool" and not msg.is_error and isinstance(msg.content, str):
                call = calls.get(msg.tool_call_id or "")
                if call is not None and not call.parse_error:
                    self._seen.setdefault(result_key(call.name, call.arguments, msg.content), call.id)

    def sent(self, call: ToolCall, text: str) -> str:
        key = result_key(call.name, call.arguments, text)
        original = self._seen.get(key)
        if original is not None and original != call.id:
            return DUPLICATE_TEXT.format(call_id=original)
        self._seen.setdefault(key, call.id)
        return text

    def forget(self, call_id: str) -> None:
        """A result that no longer stands whole in the request (the turn budget cut it or made it a note): a later
        equal result is sent in full, never as a pointer to it."""
        self._seen = {k: v for k, v in self._seen.items() if v != call_id}


def open_tool_calls(messages: Sequence[Message]) -> List[ToolCall]:
    """The calls of the last assistant turn that no tool result after it answers (only at the end of a conversation:
    a message other than a tool result after that turn means there is nothing open to close here)."""
    for index in range(len(messages) - 1, -1, -1):
        msg = messages[index]
        if msg.role == "assistant":
            answered = {m.tool_call_id for m in messages[index + 1:] if m.role == "tool"}
            return [c for c in msg.tool_calls if c.id not in answered]
        if msg.role != "tool":
            return []
    return []


def close_open_calls(messages: Sequence[Message]) -> List[Message]:
    """An error result (CALL_NOT_RUN) for every open call at the end of `messages`, to append to them."""
    return [Message.tool_result(c.id, CALL_NOT_RUN, is_error=True) for c in open_tool_calls(messages)]


def conversation_is_consistent(messages: Sequence[Message]) -> bool:
    """Every tool result answers a call of the assistant turn before it (once), and every call is answered before the
    conversation goes on. Open calls at the very end are allowed: the next turn closes them (close_open_calls)."""
    pending: set = set()
    for msg in messages:
        if msg.role == "tool":
            if msg.tool_call_id not in pending:
                return False
            pending.discard(msg.tool_call_id)
            continue
        if pending:
            return False
        if msg.role == "assistant":
            pending = {c.id for c in msg.tool_calls}
    return True


@dataclass
class ToolLoopResult:
    text: str
    stop: str                      # end | max_tokens | refusal | max_steps | cancelled
    steps: int
    new_messages: List[Message] = field(default_factory=list)  # append these to the conversation
    results: List[ChatResult] = field(default_factory=list)
    usage: Usage = field(default_factory=Usage)
    refusal: Optional[Refused] = None
    parsed: Any = None


def run_tool_loop(client: Any, request: ChatRequest, execute_tool: ExecuteTool, max_steps: int = 8,
                  extra_steps: int = 0, stop_after: int = 3, cancelled: Optional[Callable[[], bool]] = None,
                  on_text: Optional[Callable[[str], None]] = None,
                  fit: Optional[Callable[[List[Message]], None]] = None) -> ToolLoopResult:
    """Runs model turns and tool calls until the model answers, refuses, or the step budget is used up (max_steps
    model turns, plus up to `extra_steps` while the model fixes an input error, plus the one answer turn after an
    early stop). `execute_tool(name, arguments)` returns the result (text, dict or pydantic model) or raises on
    failure; an exception's `code` and `field` (ToolError) tell progress from a repeat.

    `cancelled()` (read before every model turn and every tool call): once true, no further call runs and no further
    model turn starts; the open calls are answered with CALL_CANCELLED and the loop ends with stop "cancelled" (the
    pairs stay consistent). `on_text(text)`: the text of a model turn that also calls tools (what the model says
    between its calls), for a caller that shows it as it comes; its failure never stops the loop. `fit(messages)`:
    called before every follow-up request with the request's messages, which it may change in place (the turn budget
    of llm/context_budget.fit_turn: a result too large for the window is cut or becomes a note); what it changed is
    also what this turn keeps."""
    history = list(request.messages)
    seen = ResultIndex(history)  # results still in this request (a summarized conversation's are not)
    new: List[Message] = []
    results: List[ChatResult] = []
    usage = Usage()
    tools = request.tools  # the very same list on every step
    budget, extended, step = max_steps, 0, 0
    previous: Optional[tuple] = None  # (tool, code, field) of the failure before
    streak = 0                        # failures in a row without progress
    stopped = noted = was_fixing = False

    def is_cancelled() -> bool:
        try:
            return bool(cancelled is not None and cancelled())
        except Exception:  # noqa: BLE001 - a broken check never cancels
            return False

    while step < budget:
        if is_cancelled():
            last = results[-1] if results else None
            return ToolLoopResult(text=last.text if last else "", stop="cancelled", steps=step, new_messages=new,
                                  results=results, usage=usage)
        step += 1
        if fit is not None and step > 1:
            before = list(history)
            try:
                fit(history)
            except Exception:  # noqa: BLE001 - a failed fit sends the request as it is
                history[:] = before
            for old_message, new_message in zip(before, history):
                if old_message is not new_message:   # the same change in what this turn keeps
                    new[:] = [new_message if m is old_message else m for m in new]
                    seen.forget(new_message.tool_call_id or "")
        step_request = request.model_copy(update={"messages": list(history), "tools": tools})
        try:
            result = client.chat(step_request)
        except Refused as e:
            return ToolLoopResult(text="", stop="refusal", steps=step, new_messages=new, results=results,
                                  usage=usage, refusal=e)
        results.append(result)
        usage = usage + result.usage
        history.extend(result.new_messages)
        new.extend(result.new_messages)
        if result.stop != "tool_use" or not result.tool_calls:
            # Cut off at the length limit while calling a tool: the call never runs, but it is answered, or every
            # later request with this history would be rejected.
            new.extend(close_open_calls(new))
            return ToolLoopResult(text=result.text, stop=result.stop, steps=step, new_messages=new,
                                  results=results, usage=usage, parsed=result.parsed)
        if on_text is not None and (result.text or "").strip():
            try:
                on_text(result.text)
            except Exception:  # noqa: BLE001 - showing the text never stops the loop
                pass
        fixing = fixed = False
        for index, call in enumerate(result.tool_calls):
            failure = None
            if is_cancelled():  # answered, never run: the pairs stay consistent
                outcome = Message.tool_result(call.id, CALL_CANCELLED, is_error=True)
                history.append(outcome)
                new.append(outcome)
                continue
            if stopped:  # every call is answered, none runs after the stop instruction
                outcome = Message.tool_result(call.id, NOT_RUN_TEXT, is_error=True)
            elif call.parse_error:
                outcome = Message.tool_result(call.id, f"Invalid arguments for {call.name}: {call.parse_error}",
                                              is_error=True)
                failure = (call.name, "invalid_value", "")
            else:
                waiting = False
                try:
                    with calling(result.filter.call(index) if result.filter is not None else NO_CALL):
                        text = tool_result_text(execute_tool(call.name, call.arguments))
                    outcome = Message.tool_result(call.id, seen.sent(call, text))
                except Exception as e:  # the model sees the failure and can adapt
                    code = str(getattr(e, "code", "") or "failed")
                    waiting = code in PENDING_CODES
                    outcome = Message.tool_result(call.id, redact_secrets(str(e)) or type(e).__name__,
                                                  is_error=not waiting)
                    if not waiting:
                        failure = (call.name, code, str(getattr(e, "field", "") or ""))
                if waiting:  # waits for a decision: neither a failure nor progress for the streak
                    history.append(outcome)
                    new.append(outcome)
                    continue
            history.append(outcome)
            new.append(outcome)
            if stopped:
                continue
            if failure is None:
                fixed = fixing or was_fixing  # a fix that went through gets its turn to answer
                streak, previous, fixing = 0, None, False
                continue
            streak = streak + 1 if failure == previous else 1
            previous = failure
            fixing, fixed = failure[1] in INPUT_ERROR_CODES, False
            if failure[1] == "repeat_refused" or streak >= stop_after:
                stopped = True
        if stopped and not noted:
            note = Message(role="system", content=STOP_TEXT)  # a framework instruction, never tool output
            history.append(note)
            new.append(note)
            noted = True
            # One turn to answer, and one more for a model that still called a tool; never the rest of the budget
            # in "Not run" answers.
            budget = min(max(budget, step + 1), step + 2)
        elif (fixing or fixed) and step == budget and extended < extra_steps:
            budget, extended = budget + 1, extended + 1
        was_fixing = fixing
    last = results[-1] if results else None
    return ToolLoopResult(text=last.text if last else "", stop="max_steps", steps=step, new_messages=new,
                          results=results, usage=usage)


def tool_specs_from_registry(registry: Any, names: Optional[List[str]] = None) -> List[ToolSpecLLM]:
    """The registry's tools as model tool definitions, in a stable order (sorted by name)."""
    specs = [s for s in registry.list() if names is None or s.name in names]
    return [ToolSpecLLM.from_tool_spec(s) for s in sorted(specs, key=lambda s: s.name)]


def make_registry_executor(registry: Any, ctx: Any, wrap: bool = True,
                           on_result: Optional[Callable[[str, Any], None]] = None) -> ExecuteTool:
    """execute_tool for run_tool_loop that goes through ToolRegistry.call (validation, permissions, audit).
    Tool output can carry external text (logs, crawled pages), so it is wrapped as untrusted data. `on_result` hears
    the typed result of each call that ended ok (it must not raise)."""
    def execute(name: str, arguments: dict) -> str:
        result = registry.call(name, arguments, ctx)
        if on_result is not None:
            on_result(name, result)
        output = tool_result_text(result)
        return wrap_untrusted(output, source=f"tool:{name}") if wrap else output
    return execute
