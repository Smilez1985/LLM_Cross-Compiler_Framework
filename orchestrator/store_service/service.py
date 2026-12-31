#!/usr/bin/env python3
"""
The store service `llmcf-store` (docs/DESIGN.md, Secrets, sign-in and accounts: the account llmcf).

It runs as the account llmcf (a systemd unit on Linux, a service through NSSM on Windows; install.sh and install.bat
set it up) and serves each person through the channel (channel.py), which names the caller. Step 1 served the account,
the channel and each person's folder; step 2a adds reading the person's knowledge base (knowledge.py), with the
service's own embedding models in `.models` under its data root, 2b writing, 2c Ditto's archive (archive.py), 2d-1 the
move of the person's existing data into the service (move.py), 2d-2 the switch to it. Step 3a adds each person's
vault of secrets (secret_store.py), whose key the service keeps outside every person's folder (service_key.py); until
the move of the vault (3e) the framework keeps its secrets in the person's own account (ROADMAP row "An own account
llmcf on the host and on boards").

Requests (protocol.py):

- `ping`: whether the service answers.
- `hello`: who the service takes the caller for, its version and protocol, and the caller's folder (created at the
  first call, its rights set again on every call): {"person", "service_version", "protocol", "folder",
  "folder_created", "folder_readable", "problem", "vault_settings_problem"} (the last: why the person cannot write
  the vault's `.obsidian/` folder, folders.py; "" when they can or there is no vault).
- `knowledge.*`: the person's knowledge base (knowledge.py), in the caller's folder.
- `archive.*`: Ditto's archive in the person's knowledge base (archive.py), served by the same knowledge host.
- `knowledge.move_*`: the move of the person's data from their own account into the service (move.py), served by the
  same knowledge host.
- `secrets.*`: the person's vault of secrets (secret_store.py), in the caller's folder; no request returns a value;
  `secrets.http` sends a call with a secret to the host it was stored for (forwarder.py, part 3b).
  `secrets.public_keys`, `sign`, `decrypt` and `upload` use the person's own keys in the service (crypto.py, 3c).
  `secrets.handout` hands out a secret for one named use only, each time recorded (secret_store.py, 3d).
  `secrets.move_*` takes over the person's own vault with its checks and the marker (vault_move.py, 3e-1).
- `records.*`: the records an AI reads and learns from (record_store.py, step 4), in the caller's folder: the audit
  log of the tool calls (part 4a), which only takes new entries, and the build requests and builds with their logs
  (run_store.py, part 4b-2), the jobs, the fix proposals of AI apps and the benchmark results (part 4c), and
  the framework's log of every program (log_store.py, part 4d);
  `records.move_*` takes over the person's earlier records (records_move.py, part 4e-1).

A request that made the person's vault (a move or a change of store into the Markdown vault) has the vault's
`.obsidian/` folder made for the person before it answers, so Obsidian can open the vault at once.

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
from orchestrator.store_service.channel import Caller, ChannelServer, Progress
from orchestrator.store_service.folders import FolderRefused, FolderState, ensure_own_settings, ensure_person_folder
from orchestrator.store_service.archive import OPS as ARCHIVE_OPS
from orchestrator.store_service.knowledge import OPS as KNOWLEDGE_OPS, KnowledgeHost, prepare_models_folder
from orchestrator.store_service.move import OPS as MOVE_OPS
from orchestrator.store_service.record_store import OPS as RECORD_OPS, RecordHost
from orchestrator.store_service.secret_store import OPS as SECRET_OPS, SecretHost
from orchestrator.utils.said import said_of

logger = logging.getLogger("llmcf-store")


def service_version() -> str:
    from orchestrator import __version__
    return __version__


class StoreService:
    """The requests of the service, for the caller the channel named."""

    def __init__(self, data_root: Path, knowledge: Optional[KnowledgeHost] = None,
                 secrets: Optional[SecretHost] = None, records: Optional[RecordHost] = None):
        self.data_root = Path(data_root)
        self._folders = threading.Lock()   # two first calls of one person create the folder once
        self.knowledge = knowledge if knowledge is not None else KnowledgeHost(self.data_root)
        self.secrets = secrets if secrets is not None else SecretHost(self.data_root)
        self.records = records if records is not None else RecordHost(self.data_root)
        self.knowledge.own_key = self.secrets.own_key

    def handle(self, caller: Caller, request: Dict[str, Any], progress: Optional[Progress] = None) -> Dict[str, Any]:
        if request.get("protocol") != protocol.PROTOCOL:
            return protocol.failure(protocol.E_PROTOCOL, f"{protocol.SERVICE_NAME} speaks protocol "
                                                         f"{protocol.PROTOCOL}; update the framework or the service")
        op = request.get("op")
        if op == "ping":
            return protocol.answer(pong=True)
        if op == "hello":
            return self.hello(caller)
        if op in KNOWLEDGE_OPS or op in ARCHIVE_OPS or op in MOVE_OPS:
            state = self._folder(caller)
            if isinstance(state, dict):
                return state
            reply = self.knowledge.handle(caller, state.path, request, progress or (lambda **_fields: True))
            self._own_settings(caller, state.path)
            return reply
        if op in SECRET_OPS:
            state = self._folder(caller)
            if isinstance(state, dict):
                return state
            return self.secrets.handle(caller, state.path, request, progress)
        if op in RECORD_OPS:
            state = self._folder(caller)
            if isinstance(state, dict):
                return state
            return self.records.handle(caller, state.path, request)
        return protocol.failure(protocol.E_UNKNOWN_OP, f"{protocol.SERVICE_NAME} knows no request {str(op)[:40]!r}")

    def _folder(self, caller: Caller) -> Any:
        """The caller's folder (created at the first call, its rights set again), or the answer that refuses it."""
        try:
            with self._folders:
                state = ensure_person_folder(self.data_root, caller)
        except FolderRefused as e:
            logger.warning(f"A call of account {caller.id} was refused: {e}.")
            return protocol.failure(protocol.E_REFUSED, said_of(e))
        if state.created:
            logger.info(f"The folder of {caller.name} was created.")
        if state.problem:
            logger.warning(f"The folder of {caller.name} is not readable for that person: {state.problem}.")
        if state.settings_problem:
            logger.warning(f"The vault of {caller.name} keeps no settings folder writable for that person: "
                           f"{state.settings_problem}.")
        return state

    def _own_settings(self, caller: Caller, folder: Path) -> None:
        """The vault's .obsidian/ for the person when the request made the vault (module text)."""
        try:
            with self._folders:
                problem = ensure_own_settings(folder, caller, only_missing=True)
        except OSError as e:   # the answer stands; the next call sets the rights again
            problem = str(e)
        if problem:
            logger.warning(f"The vault of {caller.name} keeps no settings folder writable for that person: {problem}.")

    def hello(self, caller: Caller) -> Dict[str, Any]:
        state = self._folder(caller)
        if not isinstance(state, FolderState):
            return state
        return protocol.answer(person=caller.name, service_version=service_version(), folder=str(state.path),
                               folder_created=state.created, folder_readable=state.readable_by_person,
                               problem=state.problem, vault_settings_problem=state.settings_problem)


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
    try:
        prepare_models_folder(data_root)
    except OSError as e:
        logger.error(f"The models folder under {data_root} cannot be made: {e}")
        return 2
    try:
        from orchestrator.store_service.service_key import keys_folder
        keys_folder(data_root)
    except OSError as e:
        logger.error(f"The folder of the vaults' keys under {data_root} cannot be made: {e}")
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
    service.knowledge.close()
    service.secrets.close()
    logger.info(f"{protocol.SERVICE_NAME} stopped.")
    return 0


__all__ = ["StoreService", "main", "service_version"]
