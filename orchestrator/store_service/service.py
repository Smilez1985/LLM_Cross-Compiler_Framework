#!/usr/bin/env python3
"""
The store service `llmcf-store` (docs/DESIGN.md, Secrets, sign-in and accounts: the account llmcf).

It runs as the account llmcf (a systemd unit on Linux, a service through NSSM on Windows; install.sh and install.bat
set it up) and serves each person through the channel (channel.py), which names the caller. This first step serves
the account, the channel and each person's folder; the knowledge base, Ditto's archive, the secrets and the logs move
in with the next steps (ROADMAP row "An own account llmcf on the host and on boards").

Requests (protocol.py):

- `ping`: whether the service answers.
- `hello`: who the service takes the caller for, its version and protocol, and the caller's folder (created at the
  first call, its rights set again on every call): {"person", "service_version", "protocol", "folder",
  "folder_created", "folder_readable", "problem"}.

    python -m orchestrator.store_service [--address ADDRESS] [--data FOLDER]

The service writes its log to its standard error (the journal on Linux; NSSM's log file on Windows): when it started
and stopped, and each refused call with its reason. It never logs a request's content.
"""

import argparse
import logging
import signal
import sys
import threading
from pathlib import Path
from typing import Any, Dict, List, Optional

from orchestrator.store_service import protocol
from orchestrator.store_service.channel import Caller, ChannelServer
from orchestrator.store_service.folders import FolderRefused, ensure_person_folder

logger = logging.getLogger("llmcf-store")


def service_version() -> str:
    from orchestrator import __version__
    return __version__


class StoreService:
    """The requests of the service, for the caller the channel named."""

    def __init__(self, data_root: Path):
        self.data_root = Path(data_root)
        self._folders = threading.Lock()   # two first calls of one person create the folder once

    def handle(self, caller: Caller, request: Dict[str, Any]) -> Dict[str, Any]:
        if request.get("protocol") != protocol.PROTOCOL:
            return protocol.failure(protocol.E_PROTOCOL, f"{protocol.SERVICE_NAME} speaks protocol "
                                                         f"{protocol.PROTOCOL}; update the framework or the service")
        op = request.get("op")
        if op == "ping":
            return protocol.answer(pong=True)
        if op == "hello":
            return self.hello(caller)
        return protocol.failure(protocol.E_UNKNOWN_OP, f"{protocol.SERVICE_NAME} knows no request {str(op)[:40]!r}")

    def hello(self, caller: Caller) -> Dict[str, Any]:
        try:
            with self._folders:
                state = ensure_person_folder(self.data_root, caller)
        except FolderRefused as e:
            logger.warning(f"A call of account {caller.id} was refused: {e}.")
            return protocol.failure(protocol.E_REFUSED, str(e))
        if state.created:
            logger.info(f"The folder of {caller.name} was created.")
        if state.problem:
            logger.warning(f"The folder of {caller.name} is not readable for that person: {state.problem}.")
        return protocol.answer(person=caller.name, service_version=service_version(), folder=str(state.path),
                               folder_created=state.created, folder_readable=state.readable_by_person,
                               problem=state.problem)


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m orchestrator.store_service",
                                     description=f"The store service {protocol.SERVICE_NAME} (runs as the account "
                                                 f"{protocol.ACCOUNT}).")
    parser.add_argument("--address", default=protocol.default_address(),
                        help="where it listens (the socket on Linux, the pipe on Windows)")
    parser.add_argument("--data", default=str(protocol.default_data_root()), help="the folder of the persons' data")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s", stream=sys.stderr)
    data_root = Path(args.data)
    if not data_root.is_dir():
        logger.error(f"The data folder {data_root} is missing; the installer creates it.")
        return 2
    service = StoreService(data_root)
    server = ChannelServer(args.address, service.handle)
    try:
        server.start()
    except OSError as e:
        logger.error(f"{protocol.SERVICE_NAME} cannot listen at {args.address}: {e}")
        return 3

    def stop(_signum: int, _frame: Any) -> None:
        threading.Thread(target=server.stop, daemon=True).start()
    for name in ("SIGTERM", "SIGINT"):
        if hasattr(signal, name):
            signal.signal(getattr(signal, name), stop)
    logger.info(f"{protocol.SERVICE_NAME} {service_version()} serves at {args.address} (data: {data_root}).")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.stop()
    logger.info(f"{protocol.SERVICE_NAME} stopped.")
    return 0


__all__ = ["StoreService", "main", "service_version"]
