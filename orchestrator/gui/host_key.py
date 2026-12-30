#!/usr/bin/env python3
"""
Trust on first use in the GUI, never silently (MCP design 2.7): the board's host key is read, its fingerprint shown
for the person to compare, and stored only after their "Yes" ("No" is the default); a changed key is refused.

`HostKeyCheck` reads the key in a plain worker thread (a board that does not answer holds the network for up to ten
seconds, never the window) and asks on the GUI thread through gui/worker_relay.py (the key of a check that went on
stays in `HostKeyCheck.key`, so the deploy needs no second read). The question uses the words of
the CLI's (`llmcf deploy run`, `llmcf scan --device`): compare with ssh-keygen on the board, then trust it.

A board that cannot be reached says why and what to do (its SSH reason code, orchestrator/runtime/device/
reasons.py); that and a changed key are recorded for Mojo with the trusted board at that address (W1), as the CLI
records them. Every text is plain text.
"""

import threading
from pathlib import Path
from typing import Any, Callable, Optional, Tuple

from PySide6.QtCore import QObject, Qt

from orchestrator.utils.localization import ui_text
from orchestrator.utils.said import in_language, said_of


def state_dir(framework: Any) -> Path:
    """The framework's per-user folder (where known_hosts lives): Core/disk_plan.state_dir, the one reader of the
    setting, ~/.llm-framework for a framework without one."""
    from orchestrator.Core.disk_plan import state_dir as per_user_folder
    return per_user_folder(framework) or Path.home() / ".llm-framework"


def read_host_key(folder: Path, host: str, port: int) -> Tuple[Any, str]:
    """(the key the board presents, its state in the framework's known_hosts: known, unknown or changed): one
    connection to the board's SSH port, no login (remote/trust.py TrustStore.check). Network: call it off the GUI
    thread."""
    from orchestrator.remote.address import Endpoint
    from orchestrator.remote.trust import TrustStore
    check = TrustStore(Path(folder)).check(Endpoint(host, int(port)))
    return check.key, check.status


def _note(folder: Path, host: str, port: int, step: str, code: str) -> None:
    """Mojo's record of a problem of this contact (W1; reading a key is no login, so it ends no problem); never fails
    the question (trusted.record_reach)."""
    if not code:
        return
    from orchestrator.remote.address import Endpoint
    from orchestrator.runtime.device.trusted import record_reach
    record_reach(folder, step, code, endpoint=Endpoint(host, port))


def unreachable_text(host: str, port: int, error: BaseException, lang: Optional[str] = None) -> str:
    """Why the board's key could not be read: its reason code's title and next step, else the error itself."""
    from orchestrator.remote import reasons
    code = reasons.reach_code(error)
    if code in reasons.CODES:   # a local problem also names what failed on this computer (the file's name)
        return reasons.person_text(code, lang, address=host, port=port, error=error)
    return ui_text("deploy.hostkey.unreachable", lang, address=host, port=port, error=in_language(said_of(error), lang))


def question_text(host: str, port: int, key: Any, lang: Optional[str] = None) -> str:
    from orchestrator.utils import ssh_trust
    return ui_text("deploy.hostkey.question", lang, address=host, port=port, key_type=key.get_name(),
                   fingerprint=ssh_trust.fingerprint(key))


def ask_trust(parent: Any, framework: Any, host: str, port: int, key: Any, status: str, *, step: str = "",
              lang: Optional[str] = None, manager: Any = None) -> bool:
    """The question part on the GUI thread: True for a known key, the person's "Yes" for an unknown one (then the key
    is stored and the trust written to the audit log the CLI writes it to: remote/pairing.py first_use; with the
    deploy's `manager`, through its trust_host and the GUI's PersonChannel), False for a changed key (refused,
    recorded for Mojo) or "No"."""
    from orchestrator.gui.plain import ask, plain_box
    from orchestrator.remote import pairing
    from orchestrator.remote.address import Endpoint
    from orchestrator.remote.trust import KeyCheck, TrustStore
    from orchestrator.remote import reasons
    from orchestrator.utils import ssh_trust
    if status == "known":
        return True
    folder = state_dir(framework)
    check = KeyCheck.of(Endpoint(host, int(port)), key, status)

    def audit():
        """The audit log the CLI writes the trust to (person_steps.device_audit: the registry's, else the per-user
        one); opened only when the person trusted the key."""
        from orchestrator.runtime.device.person_steps import device_audit
        return device_audit(framework, folder)

    writer = None
    if callable(getattr(manager, "trust_host", None)):
        person = pairing.PersonChannel("gui", audit=audit, actor="gui")
        writer = lambda _store, endpoint, k, pinned: manager.trust_host(endpoint.host, k, endpoint.port,  # noqa: E731
                                                                        person=person, pinned=pinned)
    outcome = pairing.first_use(TrustStore(folder), check, via="gui", audit=audit, actor="gui", writer=writer,
                                ask=lambda c: ask(parent, ui_text("deploy.hostkey.title", lang),
                                                  question_text(host, port, key, lang)))
    if outcome.verdict == "changed":
        _note(folder, host, port, step, reasons.HOST_KEY_CHANGED)
        plain_box(parent, "critical", ui_text("deploy.hostkey.changed_title", lang),
                  str(ssh_trust.HostKeyChanged(host, port)))
    return outcome.trusted


def show_unreachable(parent: Any, framework: Any, host: str, port: int, error: BaseException, *, step: str = "",
                     lang: Optional[str] = None) -> None:
    from orchestrator.gui.plain import plain_box
    from orchestrator.remote import reasons
    _note(state_dir(framework), host, port, step, reasons.reach_code(error))
    plain_box(parent, "critical", ui_text("deploy.hostkey.title", lang), unreachable_text(host, port, error, lang))


class HostKeyCheck(QObject):
    """The host-key step of one window: `start(host, port, then)` reads the key off the GUI thread, then asks on the
    GUI thread and calls `then(trusted)`. One check at a time; a result for an older check is dropped. `manager`: a
    function giving the deploy's DeploymentManager (the Deployment tab): the key is then read with its
    host_key_status and a trusted one stored with its trust_host, as `llmcf deploy run` does; without it (the probe)
    read_host_key and first_use's own writer."""

    def __init__(self, parent: Any, framework: Any, lang: Optional[str] = None,
                 manager: Optional[Callable[[], Any]] = None):
        super().__init__(parent)
        from orchestrator.gui.worker_relay import worker_relay
        self.window, self.framework, self.lang, self.manager = parent, framework, lang, manager
        self._token: Optional[object] = None
        self._pending: Optional[tuple] = None
        self.worker_thread: Optional[threading.Thread] = None
        self.key: Any = None   # the key of the last check that went on (known or trusted now), else None
        worker_relay().done.connect(self._done, Qt.ConnectionType.QueuedConnection)

    @property
    def running(self) -> bool:
        return self._token is not None

    def start(self, host: str, port: int, then: Callable[[bool], None], *, step: str = "") -> None:
        from orchestrator.gui.worker_relay import worker_relay
        token, relay, folder = object(), worker_relay(), state_dir(self.framework)
        manager = self._manager()
        self._token, self._pending, self.key = token, (host, int(port), then, step, manager), None

        def run() -> None:
            try:
                if manager is not None:
                    status, key = manager.host_key_status(host, int(port))
                    result: Any = ("ok", (key, status))
                else:
                    result = ("ok", read_host_key(folder, host, int(port)))
            except Exception as e:  # noqa: BLE001 - unreachable, no SSH server, a broken known_hosts file
                result = ("error", e)
            relay.done.emit(token, result)

        self.worker_thread = threading.Thread(target=run, name="host-key", daemon=True)
        self.worker_thread.start()

    def _manager(self) -> Any:
        """The deploy's manager when the window gives one that reads and trusts keys, else None."""
        try:
            manager = self.manager() if callable(self.manager) else None
        except Exception:  # noqa: BLE001 - a framework without the component: the plain path
            return None
        ok = callable(getattr(manager, "host_key_status", None)) and callable(getattr(manager, "trust_host", None))
        return manager if ok else None

    def _done(self, token: object, result: Any) -> None:
        if token is not self._token or self._pending is None:
            return
        host, port, then, step, manager = self._pending
        self._token, self._pending = None, None
        kind, value = result
        if kind == "error":
            show_unreachable(self.window, self.framework, host, port, value, step=step, lang=self.lang)
            then(False)
            return
        key, status = value
        trusted = ask_trust(self.window, self.framework, host, port, key, status, step=step, lang=self.lang,
                            manager=manager)
        self.key = key if trusted else None
        then(trusted)


__all__ = ["HostKeyCheck", "ask_trust", "question_text", "read_host_key", "show_unreachable", "state_dir",
           "unreachable_text"]
