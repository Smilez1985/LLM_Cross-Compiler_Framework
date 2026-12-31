#!/usr/bin/env python3
"""
The proof that the framework's key opens an SSH server of a board: a login with the key alone whose session answers as
llmcf's gate. Used after every step that changes the way in (runtime/device/own_sign_in.py, the switch of the SSH
server in remote/pairing.py), before the earlier way in is touched.
"""

import logging
import time
from pathlib import Path
from typing import Callable

from orchestrator.remote import gate, own_account
from orchestrator.remote.transport import ParamikoTransport
from orchestrator.utils import ssh_trust

logger = logging.getLogger(__name__)

SIGN_IN_TRIES, SIGN_IN_PAUSE = 5, 2.0   # sshd reads its new configuration within seconds


def signs_in(host: str, port: int, state_dir: Path, sleep: Callable[[float], None] = time.sleep,
             user: str = own_account.ACCOUNT) -> bool:
    """Whether the framework's key signs in as `user` (llmcf's own account by default) and the board answers there as
    llmcf's gate."""
    for attempt in range(SIGN_IN_TRIES):
        if attempt:
            sleep(SIGN_IN_PAUSE)
        try:
            client = ssh_trust.connect(host, user, state_dir, port=port)
        except Exception as e:  # noqa: BLE001 - refused or not reachable yet: tried again, then taken back
            logger.info("The first sign-in with the framework's key did not work yet (%s).", type(e).__name__)
            continue
        try:
            # a key that is held to the gate runs nothing but a gate call: its answer proves both
            answer = ParamikoTransport(client).run(gate.gate_call(gate.script("status"))).out.split()
            if "restricted=yes" in answer:
                return True
            logger.info("The board did not answer as llmcf's gate.")
        except (OSError, EOFError) as e:
            logger.info("The board ended the first sign-in (%s).", type(e).__name__)
        finally:
            client.close()
    return False


__all__ = ["SIGN_IN_PAUSE", "SIGN_IN_TRIES", "signs_in"]
