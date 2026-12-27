#!/usr/bin/env python3
"""
The person's way through the move of their vault into the store service llmcf-store, part (3e-3) of step 3 of the
account llmcf (docs/DESIGN.md, Secrets, sign-in and accounts; decision round 160). The twin of move_flow.py (the
knowledge base's move), whose deletion and whose record of the person's no it uses. What the move's window in the GUI
and `llm-cli secrets move` show and do, without a window of its own:

- `offer`: whether the move is offered here (the vault did not move, the service is set up and answers, the vault is
  open and kept on this computer's disk) and how many secrets it holds;
- `run_move`: the move itself (vault_move_client.ServiceVaultMove). The person's own vault is held for the whole move,
  under its lock, so a change made meanwhile by another part or program waits; once the marker is written the own vault
  takes no change any more, and the waiting one goes to the service (vault_switch.FollowingVault);
- `due_at_start` and `decline_at_start`: the move begins by itself at the start of the GUI or the first `llm-cli`
  command at a terminal until the person answers no; that no is kept apart from the knowledge base's
  (START_RECORD in the person's state folder). A move that began and failed is no answer;
- `old_copy_plan` and `delete_old_copy`: the deletion plan of the old vault in the person's own folder, offered only
  after the move: the vault file, the key file next to it (protection insecure) and its record of uses; to the trash or
  for good as the person chooses, audited first, nothing without the person's yes. Its key in the operating system's
  keyring is removed when the vault file was deleted for good, and stays while the file lies in the trash, so a restored
  one still opens. The lock files stay (they hold nothing); auth.json (accounts, never a secret) is still in use.
"""

from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Dict, Generator, List, Optional, Sequence

from orchestrator.store_service import move_flow
from orchestrator.store_service.marker import OWN, SERVICE, VAULT_NOT_MOVED, vault_where
from orchestrator.store_service.move_flow import NoMove, OldCopyDeletion
from orchestrator.store_service.vault_move_client import ServiceVaultMove, VaultMoveFailed

Progress = Optional[Callable[[str, int, int], None]]

OLD_COPY_NAME = "your old vault"
KIND = "credential_vault"                  # the trash's kind of the old vault's files
START_RECORD = "secrets_move_offer.json"   # the person's no to the move begun at start
# The phases as the person reads them (vault_move_client.ServiceVaultMove and the service's vault_move.py report them).
PHASES = {"send": "Handing your secrets over", "write": "Writing your secrets in the service",
          "check": "Reading them back in the service"}


@dataclass(frozen=True)
class VaultOffer:
    """The move as it is offered: how many secrets the person's own vault holds and its file."""
    count: int
    file: str


def phase_text(phase: str, done: int, total: int) -> str:
    """One line of the move's progress for the person: the phase and, when it counts, how far it is."""
    words = PHASES.get(phase, phase or "Moving")
    return f"{words}: {done} of {total}" if total else f"{words}..."


def moved(framework: Any = None) -> bool:
    """Whether the person's vault moved into the service (the marker is in their folder there)."""
    return vault_where().place == SERVICE


def why_not(framework: Any) -> str:
    """Why the move is not offered here ("" when it is)."""
    place = vault_where()
    if place.place == SERVICE:
        return "Your vault moved into the store service llmcf-store already."
    if place.place != OWN:
        return f"It cannot be told whether your vault moved: {place.reason}."
    if place.reason != VAULT_NOT_MOVED:
        return f"Your vault stays in your own account: {place.reason}."
    secrets = getattr(framework, "secrets_manager", None)
    if secrets is None or getattr(secrets, "storage_error", None) is not None \
            or getattr(secrets, "load_error", None):
        return "Your vault cannot be opened now, so it cannot move; it stays in your own account."
    if getattr(secrets, "storage_mode", None) == "ephemeral":
        return ("Your secrets are kept in memory for this run only (secret_storage: ephemeral); there is nothing to "
                "move.")
    if not move_flow.service_answers("secrets.move_state"):
        return ("The store service llmcf-store does not answer now; your vault stays in your own account until it "
                "does.")
    return ""


def offer(framework: Any) -> Optional[VaultOffer]:
    """The move as it is offered here (module text), or None when it is not (`why_not` says why)."""
    if why_not(framework):
        return None
    secrets = framework.secrets_manager
    return VaultOffer(count=len(secrets.list_secrets()), file=str(getattr(secrets, "secrets_file", "") or ""))


def _credentials(framework: Any) -> Any:
    from orchestrator.llm.auth.store import CredentialStore
    return CredentialStore(framework.secrets_manager)


def run_move(framework: Any, progress: Progress = None) -> Dict[str, Any]:
    """Moves the person's vault into the service (module text); the service's marker {moved_at, count, sha256}. NoMove
    when it is not offered here, VaultMoveFailed when it did not happen: the own vault is then used as before."""
    reason = why_not(framework)
    if reason:
        raise NoMove(reason)
    from orchestrator.llm.catalog import load_catalog
    from orchestrator.utils.file_lock import LockTimeout
    config = getattr(framework, "config", None)
    try:
        catalog = load_catalog(user_dir=getattr(config, "config_dir", None))
    except Exception as e:  # noqa: BLE001 - without it a sign-in would move without the hosts it is sent to
        raise VaultMoveFailed(f"The provider catalogue cannot be read ({type(e).__name__}); nothing was moved.") \
            from None
    secrets = framework.secrets_manager
    move = ServiceVaultMove(secrets, config=config, credentials=_credentials(framework), catalog=catalog)

    def report(frame: Dict[str, Any]) -> None:
        if progress is not None:
            progress(str(frame.get("phase") or ""), int(frame.get("done") or 0), int(frame.get("total") or 0))
    try:
        with secrets.held():
            return dict(move.run(report)["marker"] or {})
    except LockTimeout as e:
        raise VaultMoveFailed(str(e)) from None


def declined_at_start() -> bool:
    """Whether the person answered no to the vault's move begun at start."""
    return move_flow.declined_at_start(START_RECORD)


def decline_at_start() -> None:
    """Keeps the person's no: the vault's move is not begun at start again; Security > Secrets... and
    `llm-cli secrets move` still offer it."""
    move_flow.decline_at_start(START_RECORD)


def due_at_start(framework: Any) -> bool:
    """Whether the vault's move begins by itself now (the caller checks the terminal)."""
    return move_flow.due(START_RECORD, lambda: why_not(framework))


@dataclass(frozen=True)
class _OwnVault:
    """The files of the person's own vault in their state folder."""
    state_dir: Path

    @property
    def vault(self) -> Path:
        return self.state_dir / "secrets.store"

    @property
    def key_file(self) -> Path:
        return self.state_dir / "secrets.store.insecure-key"

    @property
    def uses(self) -> Path:
        return self.state_dir / "secrets-audit.log"

    @property
    def lock(self) -> Path:
        return self.state_dir / "secrets.store.lock"

    @classmethod
    def of(cls, framework: Any) -> "_OwnVault":
        return cls(Path(framework.config.user_state_dir))


def _keyring_id(own: _OwnVault) -> str:
    """The id of the old vault whose key lies in the operating system's keyring, "" for any other protection or a file
    that cannot be read."""
    from orchestrator.Core.secrets_manager import vault_header
    header = vault_header(own.vault) or {}
    return str(header.get("vault_id") or "") if header.get("protection") == "keyring" else ""


def _items(own: _OwnVault) -> List[Any]:
    from orchestrator.tools.spec import DeletionItem
    vault = "your secrets, encrypted, as they were before the move"
    if _keyring_id(own):
        vault += "; deleted for good, its key in the system's keyring goes too"
    what = {own.vault: vault,
            own.key_file: "the key of your old vault, not encrypted (protection insecure)",
            own.uses: "the record of the uses of your old vault: names and times, never a value"}
    return [DeletionItem(kind=KIND, speaking_name=f"{path.name} (old vault)", full_path=str(path),
                         file_name=path.name, size_bytes=path.stat().st_size, what=text)
            for path, text in what.items() if path.is_file() and not path.is_symlink()]


def old_copy_plan(framework: Any, paths: Optional[Sequence[str]] = None):
    """The deletion plan of the old vault in the person's own folder (module text): only after the move, None when
    there is nothing to list. `paths` narrows it to those items; a path that is not in it is refused (ValueError)."""
    if not moved(framework):
        return None
    return move_flow.plan_of_items(_items(_OwnVault.of(framework)), paths, OLD_COPY_NAME)


def delete_old_copy(framework: Any, accepted: Any, trash: Any = None, audit: Any = None,
                    lock_wait: float = move_flow.LOCK_WAIT) -> OldCopyDeletion:
    """Deletes exactly the items of the old vault the person accepted (move_flow.delete_accepted), then, for good only,
    its key in the operating system's keyring."""
    own = _OwnVault.of(framework)
    keyring_id = _keyring_id(own)

    @contextmanager
    def hold() -> Generator[None, None, None]:
        from orchestrator.utils.file_lock import LockTimeout, file_lock
        try:
            with file_lock(own.lock, timeout=lock_wait):
                yield
        except LockTimeout:
            raise RuntimeError("Your old vault is still in use by another framework program; nothing was deleted. "
                               "Close it, or start it again, and try once more.") from None
    result = move_flow.delete_accepted(
        accepted, lambda paths: old_copy_plan(framework, paths), hold, name=OLD_COPY_NAME, tool="secrets", kind=KIND,
        state_dir=own.state_dir, trash=trash, audit=audit)
    if keyring_id and accepted.mode == "permanent" and not own.vault.exists():
        from orchestrator.Core.vault_key import forget_keyring_key
        if not forget_keyring_key(keyring_id):
            result.problems["the key in the system's keyring"] = ("it could not be removed; without the vault file it "
                                                                  "opens nothing")
            result.done = False
    return result


__all__ = ["KIND", "NoMove", "OLD_COPY_NAME", "OldCopyDeletion", "PHASES", "START_RECORD", "VaultMoveFailed",
           "VaultOffer", "decline_at_start", "declined_at_start", "delete_old_copy", "due_at_start", "moved", "offer",
           "old_copy_plan", "phase_text", "run_move", "why_not"]
