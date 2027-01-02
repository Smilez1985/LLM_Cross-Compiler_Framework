#!/usr/bin/env python3
"""
The protocol of the store service `llmcf-store` (docs/DESIGN.md, Secrets, sign-in and accounts: the account llmcf).

The service runs as the account `llmcf` and owns what an AI reads and learns from; the person's processes (GUI, CLI,
MCP server, Ditto) reach it only through this protocol. It follows the GUI bridge (orchestrator/tools/gui_bridge.py):
JSON messages (never pickle), one request per connection, a size limit. Unlike the bridge there is no shared key:
the caller is another account, and the operating system tells the service who calls (SO_PEERCRED on Linux, the pipe
client's token on Windows; orchestrator/store_service/channel.py).

A frame is a 4-byte big-endian length, then at most MAX_MESSAGE (1 MiB) bytes of UTF-8 JSON: an object. A request
carries `protocol` and `op`; an answer carries `protocol` and `ok`, and when `ok` is false an `error` code and a
`message` for the person (it names no secret and no other person's data).

Protocol 2 (step 2a of the account llmcf, DESIGN decision round 149) adds two kinds of frame:

- A long message (a long text, a snapshot's lines) whose JSON is larger than one frame is sent as parts: frames
  {"protocol", "part": 1..n, "of": n, "text": a piece of the message's JSON}, in order; the reader joins the pieces and
  reads the joined JSON as the message. A whole message holds at most MAX_LONG (64 MiB).
- Before its answer the service may send progress frames {"protocol", "progress": {...}}: what a long call does now,
  and at least every HEARTBEAT_SECONDS a frame that says it is still at work, so the caller's time limit counts from
  the last frame, not from the request. A request never carries progress.
"""

import json
import os
import struct
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from orchestrator.utils.said import Said, pack, unpack

PROTOCOL = 2
SERVICE_NAME = "llmcf-store"
ACCOUNT = "llmcf"
# The account's names: the installers take the second when an account llmcf is there that they did not create.
ACCOUNTS = (ACCOUNT, "llmccf")
# How install.sh marks the account as its own (STORE_ACCOUNT_COMMENT: the first field of the account's comment). An
# account of that name without it belongs to somebody else: no service runs there, and nothing of it is changed.
ACCOUNT_COMMENT = f"{ACCOUNT} store service"
MAX_MESSAGE = 1024 * 1024
MAX_LONG = 64 * 1024 * 1024
# The characters of a long message's JSON in one part: even a piece of nothing but escaped control characters
# (6 bytes each) stays below one frame with its envelope.
PART_CHARS = 128 * 1024
HEARTBEAT_SECONDS = 5.0
_LENGTH = struct.Struct(">I")

# Where the service listens and keeps its data (fixed by the installers: install.sh, install.bat).
LINUX_SOCKET = "/run/llmcf/store.sock"
LINUX_DATA = "/var/lib/llmcf"
WINDOWS_PIPE = "\\\\.\\pipe\\llmcf-store"
WINDOWS_DATA_FOLDER = "llmcf"   # under %ProgramData%

# The error codes of an answer with ok false.
E_PROTOCOL = "protocol"
E_UNKNOWN_OP = "unknown_op"
E_REFUSED = "refused"
E_FAILED = "failed"


class ProtocolError(Exception):
    """A message that is no message of this protocol (too large, not JSON, not an object, cut off)."""


def default_address() -> str:
    """The service's address on this system: the socket on Linux and other POSIX systems, the pipe on Windows."""
    return WINDOWS_PIPE if os.name == "nt" else LINUX_SOCKET


def default_data_root() -> Path:
    """The folder of the persons' data the service owns: /var/lib/llmcf, or %ProgramData%\\llmcf on Windows."""
    if os.name == "nt":
        return Path(os.environ.get("ProgramData") or "C:\\ProgramData") / WINDOWS_DATA_FOLDER
    return Path(LINUX_DATA)


def encode(message: Dict[str, Any]) -> bytes:
    """One message: its length, then its JSON."""
    data = json.dumps(message, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    if len(data) > MAX_MESSAGE:
        raise ProtocolError("the message is larger than the protocol allows")
    return _LENGTH.pack(len(data)) + data


def decode(data: bytes) -> Dict[str, Any]:
    """The object in a message's body."""
    try:
        message = json.loads(data.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        raise ProtocolError("the message is not JSON") from None
    if not isinstance(message, dict):
        raise ProtocolError("a message is a JSON object")
    return message


def read_message(read_exact: Callable[[int], bytes]) -> Dict[str, Any]:
    """Reads one frame with `read_exact(n)`, which returns exactly n bytes or raises (EOFError, OSError)."""
    (length,) = _LENGTH.unpack(read_exact(_LENGTH.size))
    if length > MAX_MESSAGE:
        raise ProtocolError("the message is larger than the protocol allows")
    return decode(read_exact(length)) if length else decode(b"")


def encode_frames(message: Dict[str, Any]) -> List[bytes]:
    """The frames of one message: the message itself when it fits one frame, else its parts (the module text)."""
    text = json.dumps(message, ensure_ascii=False, separators=(",", ":"))
    data = text.encode("utf-8")
    if len(data) <= MAX_MESSAGE:
        return [_LENGTH.pack(len(data)) + data]
    if len(data) > MAX_LONG:
        raise ProtocolError("the message is larger than the protocol allows")
    pieces = [text[i:i + PART_CHARS] for i in range(0, len(text), PART_CHARS)]
    return [encode({"protocol": PROTOCOL, "part": n, "of": len(pieces), "text": piece})
            for n, piece in enumerate(pieces, 1)]


def is_progress(frame: Dict[str, Any]) -> bool:
    return "progress" in frame and "ok" not in frame and "op" not in frame


def read_long(read_exact: Callable[[int], bytes],
              on_progress: Optional[Callable[[Dict[str, Any]], None]] = None) -> Dict[str, Any]:
    """Reads one message, joined from its parts when it came as parts. With `on_progress` (a caller reading an answer)
    each progress frame before it is handed to it; without, a progress frame is no message of this protocol."""
    first = read_message(read_exact)
    while is_progress(first):
        if on_progress is None:
            raise ProtocolError("a request carries no progress")
        progress = first.get("progress")
        on_progress(progress if isinstance(progress, dict) else {})
        first = read_message(read_exact)
    if "part" not in first:
        return first
    total = first.get("of")
    if first.get("part") != 1 or not isinstance(total, int) or not 1 < total <= MAX_LONG // PART_CHARS + 1:
        raise ProtocolError("a long message's first part is not part 1 of its parts")
    pieces, size = [], 0
    frame = first
    for n in range(1, total + 1):
        if n > 1:
            frame = read_message(read_exact)
        piece = frame.get("text")
        if frame.get("part") != n or frame.get("of") != total or not isinstance(piece, str):
            raise ProtocolError("a long message's parts are not in order")
        size += len(piece)
        if size > MAX_LONG:
            raise ProtocolError("the message is larger than the protocol allows")
        pieces.append(piece)
    joined = "".join(pieces)
    if len(joined.encode("utf-8")) > MAX_LONG:
        raise ProtocolError("the message is larger than the protocol allows")
    return decode(joined.encode("utf-8"))


def progress(**fields: Any) -> Dict[str, Any]:
    """A progress frame (what a long call does now); `alive` alone says it is still at work."""
    return {"protocol": PROTOCOL, "progress": fields}


def request(op: str, **fields: Any) -> Dict[str, Any]:
    """A request of this protocol's version."""
    return {"protocol": PROTOCOL, "op": op, **fields}


def answer(**fields: Any) -> Dict[str, Any]:
    """A successful answer."""
    return {"protocol": PROTOCOL, "ok": True, **fields}


def failure(error: str, message: str, **fields: Any) -> Dict[str, Any]:
    """An answer that says why the request was not served. A sentence of utils/said.py goes along with its key
    ("said"), so the person's window shows it in its own language (told)."""
    said = {"said": pack(message)} if isinstance(message, Said) else {}
    return {"protocol": PROTOCOL, "ok": False, "error": error, "message": str(message), **said, **fields}


def why(problem: Any, field: str = "problem") -> Dict[str, Any]:
    """The field `problem` (or `field`) of an answer that is no failure, with the sentence's key ("said") when it has
    one."""
    text = problem or ""
    return {field: str(text), **({"said": pack(text)} if isinstance(text, Said) else {})}


def why_told(reply: Dict[str, Any], field: str = "problem") -> str:
    """What why() put into an answer, as a sentence in either language ("" for no problem)."""
    return told(reply.get(field), reply.get("said"))


def told(message: Any, said: Any) -> str:
    """A reason of the service as a sentence in either language: what `said` packs (utils/said.py), when it says in
    English exactly what `message` says; else the message."""
    text = str(message or "")
    sentence = unpack(said) if said is not None else ""
    return sentence if isinstance(sentence, Said) and str(sentence) == text else text


__all__ = ["ACCOUNT", "ACCOUNTS", "ACCOUNT_COMMENT", "E_FAILED", "E_PROTOCOL", "E_REFUSED", "E_UNKNOWN_OP",
           "HEARTBEAT_SECONDS", "LINUX_DATA", "LINUX_SOCKET", "MAX_LONG", "MAX_MESSAGE", "PART_CHARS",
           "PROTOCOL", "ProtocolError", "SERVICE_NAME",
           "WINDOWS_DATA_FOLDER", "WINDOWS_PIPE", "answer", "decode", "default_address", "default_data_root", "encode",
           "encode_frames", "failure", "is_progress", "progress", "read_long", "read_message", "request", "told",
           "why", "why_told"]
