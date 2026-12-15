#!/usr/bin/env python3
"""
The protocol of the store service `llmcf-store` (docs/DESIGN.md, Secrets, sign-in and accounts: the account llmcf).

The service runs as the account `llmcf` and owns what an AI reads and learns from; the person's processes (GUI, CLI,
MCP server, Ditto) reach it only through this protocol. It follows the GUI bridge (orchestrator/tools/gui_bridge.py):
JSON messages (never pickle), one request per connection, a size limit. Unlike the bridge there is no shared key:
the caller is another account, and the operating system tells the service who calls (SO_PEERCRED on Linux, the pipe
client's token on Windows; orchestrator/store_service/channel.py).

A message is a 4-byte big-endian length, then that many bytes of UTF-8 JSON: an object. A request carries
`protocol` and `op`; an answer carries `protocol` and `ok`, and when `ok` is false an `error` code and a `message`
for the person (it names no secret and no other person's data).
"""

import json
import os
import struct
from pathlib import Path
from typing import Any, Callable, Dict

PROTOCOL = 1
SERVICE_NAME = "llmcf-store"
ACCOUNT = "llmcf"
MAX_MESSAGE = 1024 * 1024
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
    """Reads one message with `read_exact(n)`, which returns exactly n bytes or raises (EOFError, OSError)."""
    (length,) = _LENGTH.unpack(read_exact(_LENGTH.size))
    if length > MAX_MESSAGE:
        raise ProtocolError("the message is larger than the protocol allows")
    return decode(read_exact(length)) if length else decode(b"")


def request(op: str, **fields: Any) -> Dict[str, Any]:
    """A request of this protocol's version."""
    return {"protocol": PROTOCOL, "op": op, **fields}


def answer(**fields: Any) -> Dict[str, Any]:
    """A successful answer."""
    return {"protocol": PROTOCOL, "ok": True, **fields}


def failure(error: str, message: str) -> Dict[str, Any]:
    """An answer that says why the request was not served."""
    return {"protocol": PROTOCOL, "ok": False, "error": error, "message": message}


__all__ = ["ACCOUNT", "E_FAILED", "E_PROTOCOL", "E_REFUSED", "E_UNKNOWN_OP", "LINUX_DATA", "LINUX_SOCKET",
           "MAX_MESSAGE", "PROTOCOL", "ProtocolError", "SERVICE_NAME", "WINDOWS_DATA_FOLDER", "WINDOWS_PIPE", "answer",
           "decode", "default_address", "default_data_root", "encode", "failure", "read_message", "request"]
