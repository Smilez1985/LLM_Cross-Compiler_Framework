#!/usr/bin/env python3
"""
Root on a board where the framework signs in as its own account `llmcf-deploy` (DESIGN, decision rounds 164 and 165):
the one place every root step takes it from.

`with root_on(session) as password:` opens the board's root window (Core/board_passwords.py RootWindow) with the
account's password from the vault and closes it at the end, also after an error. Inside, the fixed actions of llmcf's
two root programs run with `sudo -n`, as they do for a person's account after its pairing; a step that installs something
else gives `password` to sudo on stdin. Only the outermost block opens and closes. On a board where the framework signs
in as the person's account it does nothing and gives "".

It is entered only after the person's yes for the steps inside: their answer in the CLI or the GUI, an approved deploy
or their standing yes for the board's clock. No tool of an AI names it.
"""

import weakref
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Dict, Generator, Optional

from orchestrator.Core.board_passwords import WINDOW_MINUTES, RootWindow, RootWindowClosed
from orchestrator.remote.own_account import ACCOUNT
from orchestrator.remote.trust import device_id_for

SHORT_MINUTES = 10      # one short step: the clock, the start of a harness run
_VAULTS: Dict[str, Any] = {}   # state folder -> a weak reference to the framework that has its vault open


def use_vault_of(framework: Any, state_dir: Any) -> None:
    """The vault of `framework` (its secrets_manager, opened as the person's settings say) opens the root windows of
    the sessions of `state_dir`. The framework is not kept alive by this."""
    _VAULTS[str(Path(state_dir))] = weakref.ref(framework)


def vault_of(state_dir: Path) -> Any:
    """The open vault of `state_dir`: the running framework's, else the folder's own."""
    known = _VAULTS.get(str(state_dir))
    framework = known() if known is not None else None
    vault = getattr(framework, "secrets_manager", None)
    if vault is not None:
        return vault
    # no framework runs here: the store of the state folder, as board_ops.framework_signer opens it
    from orchestrator.store_service.vault_switch import framework_vault
    vault = framework_vault(state_dir)
    vault.initialize()
    return vault


def signs_in_as_own(target: Any) -> bool:
    """Whether the session (or RemoteShell) `target` is one of llmcf's own account."""
    return getattr(getattr(target, "session", target), "user", None) == ACCOUNT


@contextmanager
def root_on(target: Any, minutes: int = WINDOW_MINUTES) -> Generator[str, None, None]:
    """Root for the steps of this block (see the module docstring); gives what they hand to sudo on stdin ("" on a
    board of the person's account). RemoteError when the window does not open; nothing was changed then."""
    from orchestrator.runtime.device.remote import RemoteError
    session = getattr(target, "session", target)
    if not signs_in_as_own(session):
        yield ""
        return
    inner: Optional[RootWindow] = getattr(session, "root_window", None)
    if inner is not None:
        yield inner.password
        return
    window = RootWindow(target.run, vault_of(session.state_dir), device_id_for(session.fingerprint), minutes)
    try:
        window.__enter__()
    except RootWindowClosed as e:
        raise RemoteError(f"the board did not open root for the framework's own account: {e}. Nothing was changed",
                          "root_window", e.reason) from None
    except RemoteError:
        raise
    except (OSError, RuntimeError) as e:   # the vault, or a session without a RemoteShell around it
        raise RemoteError(f"the root window could not be opened ({type(e).__name__}): the vault or the board did not "
                          "answer. Nothing was changed", "root_window") from None
    session.root_window = window
    try:
        yield window.password
    finally:
        session.root_window = None
        window.__exit__()


__all__ = ["SHORT_MINUTES", "root_on", "signs_in_as_own", "use_vault_of", "vault_of"]
