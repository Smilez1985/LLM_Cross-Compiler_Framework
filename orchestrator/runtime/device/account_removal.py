#!/usr/bin/env python3
"""
The person's removal of llmcf's accounts from a board (DESIGN, decision round 166), for the CLI and the Boards window:
`llmcf-deploy`, `llmcf-engine` with the single runtime it runs, or models. Only the person's channels call this module;
no module an AI can reach names its steps (tests/test_deploy_flow.py).

Each of the three is one act: BoardRemoval.look() reads what is there as a deletion plan, the person answers it ("No"
is the default, a board has no trash), and BoardRemoval.remove() reads the board again, refuses when the list changed,
writes the start to the audit log and only then changes anything. All of it runs over a login with the person's own
account and password, used for these logins and their sudo only and never stored.

`llmcf-deploy` goes last of all: the framework first pairs with the person's account as on a new board, proves that its
key signs in there, writes that account into the board's record, and only then removes its own account and at the very
end the password in the vault. Whatever fails before leaves the account as it is.
"""

import logging
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, List, Mapping, Optional, Tuple

from orchestrator.remote import gate, own_account
from orchestrator.remote.transport import ParamikoTransport
from orchestrator.runtime.device import account_removal_sh as steps
from orchestrator.runtime.device import board_accounts, own_sign_in
from orchestrator.runtime.device.engine_place import ENGINE, MODELS as MODELS_FOLDER
from orchestrator.utils import ssh_trust
from orchestrator.utils.actors import require_person
from orchestrator.utils.localization import ui_text
from orchestrator.utils.said import said_of, say

logger = logging.getLogger(__name__)
ACCOUNT = own_account.ACCOUNT
DEPLOY, ENGINE_ACCOUNT, MODELS = "deploy", "engine", "models"
WHAT = (DEPLOY, ENGINE_ACCOUNT, MODELS)
AUDIT_TOOL = "board_accounts_remove"
# This module's own refusals; the board's words are account_removal_sh.REASONS, and pairing's gate.SETUP_REASONS.
KINDS = ("user", "none", "login", "pairing", "sign-in", "record", "audit")
_USER = re.compile(r"[A-Za-z0-9_][A-Za-z0-9._-]{0,63}")
_PIECE = re.compile(r"piece=([a-z-]{1,32}) ([0-9]{1,15})")
_MODEL = re.compile(r"model=([0-9]{1,18}) (.+)")
_GONE = re.compile(r"model=([0-9]{1,6}) ([a-z]{1,10})")


class RemovalRefused(Exception):
    """The step stopped; `kind` is one of KINDS or a reason word of the board. text() is the person's sentence."""

    def __init__(self, kind: str, *, reason: str = "", user: str = "", bundles: Tuple[str, ...] = ()):
        super().__init__(kind)
        self.kind, self.reason, self.user, self.bundles = kind, reason, user, bundles

    def text(self, lang: Optional[str] = None) -> str:
        if self.kind in KINDS or self.kind in steps.REASONS:
            return ui_text(f"boards.accounts.refused.{self.kind}", lang, account=ACCOUNT, engine=ENGINE,
                           user=self.user, bundles=", ".join(self.bundles), reason=self.reason)
        return ui_text("boards.accounts.refused.board", lang,
                       reason=gate.reason_text(self.kind))


@dataclass(frozen=True)
class RemovalFacts:
    """What removal-facts read: the accounts, the size in bytes of every piece that is there, the models (path below
    the folder of the models, size)."""
    accounts: board_accounts.BoardAccounts
    pieces: Mapping[str, int] = field(default_factory=dict)
    models: Tuple[Tuple[str, int], ...] = ()


def parse(text: str) -> Optional[RemovalFacts]:
    """The board's answer checked again; None when it does not say which accounts there are."""
    accounts = board_accounts.parse(text)
    if accounts is None:
        return None
    pieces: Dict[str, int] = {}
    models: List[Tuple[str, int]] = []
    for line in (text or "").split("\n"):
        piece, model = _PIECE.fullmatch(line), _MODEL.fullmatch(line)
        if piece is not None and piece.group(1) in steps.PIECES:
            pieces[piece.group(1)] = int(piece.group(2)) * 1024
        elif model is not None and _plain(model.group(2)) and len(models) < steps.MODELS_MAX:
            models.append((model.group(2), int(model.group(1))))
    return RemovalFacts(accounts, pieces, tuple(sorted(models)))


def _plain(name: str) -> bool:
    """A path below the folder of the models: nothing that leaves it, nothing that does not print."""
    return name.isprintable() and not name.startswith("/") and all(p not in ("", ".", "..") for p in name.split("/"))


def plan_for(what: str, facts: RemovalFacts, lang: Optional[str] = None) -> Any:
    """The deletion plan of `what` in the person's words (None: nothing of it is there). RemovalRefused when llmcf did
    not make the account or a bundle uses it."""
    from orchestrator.Core.deletion import plan_of
    from orchestrator.tools.spec import DeletionItem
    if what == MODELS:
        return plan_of([DeletionItem(
            kind="model_file", speaking_name=name[-300:], full_path=f"{MODELS_FOLDER}/{name}",
            file_name=name.rsplit("/", 1)[-1], size_bytes=size, what=ui_text("boards.accounts.goes.model", lang))
            for name, size in facts.models], ("permanent",))
    state = facts.accounts.deploy if what == DEPLOY else facts.accounts.engine
    if state == board_accounts.FOREIGN:
        raise RemovalRefused("own-foreign" if what == DEPLOY else "engine-foreign")
    if what == ENGINE_ACCOUNT and facts.accounts.bundles:
        raise RemovalRefused("engine-used", bundles=tuple(facts.accounts.bundles))
    items = []
    for piece, path in steps.PIECES.items():
        if piece.startswith(what) and piece in facts.pieces:
            items.append(DeletionItem(
                kind="board_account", speaking_name=ui_text(f"boards.accounts.piece.{piece}", lang), full_path=path,
                file_name=path.rsplit("/", 1)[-1], size_bytes=facts.pieces[piece],
                what=ui_text(f"boards.accounts.goes.{piece}", lang)))
    if state == board_accounts.OURS and not any(i.full_path == _home(what) for i in items):
        items.insert(0, DeletionItem(   # an account whose home is gone is an account all the same
            kind="board_account", speaking_name=ui_text(f"boards.accounts.piece.{what}-home", lang),
            full_path=_home(what), file_name=_home(what).rsplit("/", 1)[-1], size_bytes=0,
            what=ui_text(f"boards.accounts.goes.{what}-home", lang)))
    return plan_of(items, ("permanent",))


def _home(what: str) -> str:
    return steps.PIECES[f"{what}-home"]


@dataclass
class RemovalResult:
    """`result`: the deletion.DeletionResult; `notes`: what else the person should know, in their language."""
    result: Any
    notes: List[str] = field(default_factory=list)


def check_user(user: str) -> str:
    """The person's own account name on the board; RemovalRefused for root, one of llmcf's accounts or no name."""
    user = (user or "").strip()
    if not _USER.fullmatch(user) or user in ("root", ACCOUNT, ENGINE):
        raise RemovalRefused("user", user=user)
    return user


def person_client(state_dir: Path, device_id: str, host: str, port: int, user: str, password: str, *,
                  on_client: Optional[Callable[[Any], None]] = None) -> Any:
    """A login of the person's account with the password alone, on exactly this board; the step of the board's SSH
    server (ssh_switch_step.py) starts with it too. RemovalRefused "login" when the board does not take the password,
    person_steps.BoardStepError when it is not reached or is another one."""
    from orchestrator.remote import reasons
    from orchestrator.runtime.device.person_steps import BoardStepError, unreachable_error
    from orchestrator.runtime.profile import device_id_for_host_key
    try:
        client = own_sign_in.person_login(host, port, user, state_dir, password)
    except Exception as e:
        code = reasons.reach_code(e)
        if code == reasons.AUTH_FAILED:
            raise RemovalRefused("login", user=user) from None
        if code == reasons.HOST_KEY_CHANGED:
            raise BoardStepError(str(ssh_trust.HostKeyChanged(host, port)), "host_key_changed", reason=code) from None
        if isinstance(e, ssh_trust.HostKeyError):
            raise BoardStepError(said_of(e), "not_trusted") from None
        raise unreachable_error(e, host, port) from None
    key = client.get_transport().get_remote_server_key()
    if device_id_for_host_key(ssh_trust.fingerprint(key)) != device_id:
        client.close()
        raise BoardStepError(say("brd.other_device_short", host=host, port=port, device=device_id), "other_device")
    if on_client is not None:
        on_client(client)
    return client


class BoardRemoval:
    """The removals on one stored board over the person's login (`user` with `password`). `signer` is the framework's
    board signer (board_ops.resolve_signer), `chooser` the person's pairing.TierChooser, `mode` the framework mode;
    only the removal of llmcf-deploy needs them, to pair with the person's account. `on_client` gets each login, so a
    Cancel can close it."""

    def __init__(self, state_dir: Path, device_id: str, host: str, port: int, user: str, password: str, *, via: str,
                 audit: Any, lang: Optional[str] = None, mode: str = "private", signer: Any = None,
                 chooser: Any = None, on_client: Optional[Callable[[Any], None]] = None):
        require_person(via, "Removing the framework's accounts from a board")
        self.state_dir, self.device_id, self.host, self.port = Path(state_dir), device_id, host, int(port)
        self.user, self._password = check_user(user), password
        self.via, self.audit, self.lang, self.mode = via, audit, lang, mode
        self.signer, self.chooser, self.on_client = signer, chooser, on_client

    # --- the login ----------------------------------------------------------------------------------------------------

    def _login(self) -> Any:
        return person_client(self.state_dir, self.device_id, self.host, self.port, self.user, self._password,
                             on_client=self.on_client)

    def _facts(self, client: Any) -> RemovalFacts:
        done, reason, text = gate.person_root_step(ParamikoTransport(client).run, steps.FACTS, steps.facts_sh(),
                                                   self._password)
        found = parse(text) if done else None
        if found is None:
            raise RemovalRefused(reason or "unknown")
        return found

    # --- look and remove ----------------------------------------------------------------------------------------------

    def look(self, what: str) -> Any:
        """The deletion plan of `what` (one of WHAT) as the board is now; RemovalRefused "none" when nothing is
        there."""
        client = self._login()
        try:
            return self._plan(what, self._facts(client))
        finally:
            client.close()

    def _plan(self, what: str, facts: RemovalFacts) -> Any:
        if what not in WHAT:
            raise ValueError(f"nothing of the framework on a board: {what!r}")
        plan = plan_for(what, facts, self.lang)
        if plan is None:
            raise RemovalRefused("none")
        return plan

    def remove(self, what: str, accepted: Any) -> RemovalResult:
        """Removes exactly the plan of look() the person accepted (for the models: the ticked part of it). PlanChanged
        when the board changed meanwhile, RemovalRefused (or a person_steps.BoardStepError when the board does not
        answer) when the step stopped."""
        from orchestrator.Core import deletion
        accepted = deletion.require_person(accepted)
        require_person(accepted.actor, "Removing the framework's accounts from a board")
        client = self._login()
        try:
            plan = self._plan(what, self._facts(client))
            if what == MODELS:
                deletion.require_same(accepted, deletion.same_items(plan, accepted.plan), say("kb.del.list_models"))
            elif [deletion.item_key(i) for i in plan.items] != [deletion.item_key(i) for i in accepted.plan.items]:
                # a running engine changes the size of its folder all the time: the pieces count, not their sizes
                raise deletion.PlanChanged(say("kb.del.list_board"))
            self._record(what, accepted, "started")
            run = ParamikoTransport(client).run
            act = {DEPLOY: self._remove_deploy, ENGINE_ACCOUNT: self._remove_engine, MODELS: self._remove_models}[what]
            try:
                done = act(client, run, accepted)
            except Exception as e:
                self._record(what, accepted, "error", getattr(e, "kind", "") or type(e).__name__)
                raise
            self._record(what, accepted, "error" if done.result.failed else "ok")
            self._note_accounts(client)
            return done
        finally:
            client.close()

    def _record(self, what: str, accepted: Any, outcome: str, reason: str = "") -> None:
        """The audit log's entry, without an account's, a host's or a file's name. Without the entry of the start
        nothing is removed."""
        audit = self.audit() if callable(self.audit) and not hasattr(self.audit, "record") else self.audit
        self.audit = audit
        try:
            audit.record(accepted.actor, AUDIT_TOOL, "external", "person", outcome, approved=True,
                         arguments={"device_id": self.device_id, "what": what, "items": len(accepted.plan.items),
                                    "bytes": accepted.plan.total_bytes},
                         detail=reason, extra=accepted.audit_extra())
        except Exception:  # noqa: BLE001 - the reason could name a path
            if outcome == "started":
                raise RemovalRefused("audit") from None
            logger.warning("The end of a removal on board %s was not written to the audit log.", self.device_id)

    def _note_accounts(self, client: Any) -> None:
        """What is left goes into the board's record, as at a contact; it never fails what is done."""
        from orchestrator.runtime.device.trusted import TrustedDevices
        try:
            TrustedDevices(self.state_dir).note_accounts(self.device_id, self._facts(client).accounts.as_dict())
        except Exception as e:  # noqa: BLE001 - the next contact reads it
            logger.info("The accounts were not read again after a removal (%s).", type(e).__name__)

    @staticmethod
    def _all_done(accepted: Any) -> RemovalResult:
        from orchestrator.Core.deletion import DeletionResult
        return RemovalResult(DeletionResult(done=[i.speaking_name for i in accepted.plan.items],
                                            freed_bytes=accepted.plan.total_bytes))

    # --- llmcf-deploy -------------------------------------------------------------------------------------------------

    def _pair_with_person(self, client: Any, run: Callable[..., Any]) -> str:
        """The framework's way in through the person's account, proved by a login; its key tier. A way that does not
        work is taken back, and nothing else has changed then."""
        from orchestrator.remote import pairing
        from orchestrator.runtime.device import board_ops
        from orchestrator.runtime.profile import stored_access
        try:
            paired = pairing.pair(client, self.state_dir, board_ops.pairing_bundle(self.signer, self.state_dir),
                                  password=self._password, chooser=self.chooser, mode=self.mode, audit=self.audit,
                                  via=self.via, host=self.host, port=self.port, user=self.user, switch=False,
                                  access=stored_access(self.state_dir, self.device_id))
        except ssh_trust.HostKeyError as e:
            raise RemovalRefused("pairing", reason=said_of(e)) from None
        if paired.tier not in own_sign_in.TIERS:
            raise RemovalRefused("pairing", reason=gate.reason_text("declined"))
        if not own_sign_in.signs_in(self.host, self.port, self.state_dir, user=self.user):
            self._take_back(run)
            raise RemovalRefused("sign-in", user=self.user)
        return paired.tier

    def _take_back(self, run: Callable[..., Any]) -> None:
        """Takes the way in through the person's account back, but only while the framework signs in as its own one:
        after an earlier try that broke off it is the only way in."""
        from orchestrator.runtime.device import own_pairing
        if not own_pairing.in_use(self.state_dir, self.device_id):
            return
        try:
            gate.finish_own_account(run, ssh_trust.client_key(self.state_dir)[1], self._password)
        except Exception as e:  # noqa: BLE001 - the refusal is what the person must read
            logger.warning("The framework's way in through the person's account was not taken back (%s).",
                           type(e).__name__)

    def _remove_deploy(self, client: Any, run: Callable[..., Any], accepted: Any) -> RemovalResult:
        from orchestrator.runtime.device import own_pairing
        from orchestrator.runtime.device.trusted import record_key_tier
        tier = self._pair_with_person(client, run)
        try:
            own_pairing.keep(self.state_dir, self.host, self.port, client.get_transport().get_remote_server_key(),
                             self.user, via=self.via, audit=self.audit)
        except Exception as e:
            logger.warning("The board's record did not take the person's account (%s).", type(e).__name__)
            self._take_back(run)
            raise RemovalRefused("record") from None
        record_key_tier(self.state_dir, self.device_id, tier)
        done, reason = gate.remove_own_account(run, self._password)
        if not done:   # the record names the person's account already, and the password stays for the next try
            raise RemovalRefused(reason or "unknown")
        self._runtime_record(own_account=False)
        out = self._all_done(accepted)
        out.notes.append(ui_text("boards.accounts.removed_deploy", self.lang, user=self.user, account=ACCOUNT))
        try:
            from orchestrator.Core import board_passwords
            from orchestrator.runtime.device import board_root
            board_passwords.forget(board_root.vault_of(self.state_dir), self.device_id)
        except Exception as e:  # noqa: BLE001 - said to the person: the password opens nothing any more
            logger.info("The board's password stayed in the vault (%s).", type(e).__name__)
            out.notes.append(ui_text("boards.accounts.removed_password_stays", self.lang, account=ACCOUNT))
        return out

    # --- llmcf-engine and the models ----------------------------------------------------------------------------------

    def _runtime_record(self, own_account: Optional[bool] = None) -> bool:
        """The deployed runtime's record: `own_account` written into it, or (None) the record removed with the
        root-owned runtime it names. False when it could not be changed."""
        from orchestrator.runtime.device.package import DeviceRuntimeStore
        try:
            store = DeviceRuntimeStore(self.state_dir, self.device_id)
            record = store.record()
            if not record or record.get("board_place") is not True:
                return True
            if own_account is None:
                return store.forget_record()
            store.save_record({**record, "own_account": own_account})
            return True
        except Exception as e:  # noqa: BLE001 - bookkeeping: the board is changed already
            logger.warning("The record of the deployed runtime was not changed (%s).", type(e).__name__)
            return False

    def _remove_engine(self, _client: Any, run: Callable[..., Any], accepted: Any) -> RemovalResult:
        done, reason, _text = gate.person_root_step(run, steps.ENGINE_REMOVE, steps.engine_remove_sh(),
                                                    self._password)
        if not done:
            raise RemovalRefused(reason or "unknown")
        out = self._all_done(accepted)
        out.notes.append(ui_text("boards.accounts.removed_engine", self.lang, engine=ENGINE))
        if not self._runtime_record():
            out.notes.append(ui_text("boards.accounts.removed_record_stays", self.lang))
        return out

    def _remove_models(self, _client: Any, run: Callable[..., Any], accepted: Any) -> RemovalResult:
        from orchestrator.Core.deletion import DeletionResult
        items = accepted.plan.items
        names = tuple(i.full_path[len(MODELS_FOLDER) + 1:] for i in items)
        done, reason, text = gate.person_root_step(run, steps.MODELS_REMOVE, steps.models_remove_sh(),
                                                   self._password, names)
        if not done:
            raise RemovalRefused(reason or "unknown")
        said = {int(m.group(1)): m.group(2) for m in map(_GONE.fullmatch, text.splitlines()) if m is not None}
        result = DeletionResult()
        for number, item in enumerate(items, 1):
            word = said.get(number, "kept")
            if word == "removed":
                result.done.append(item.speaking_name)
                result.freed_bytes += item.size_bytes
            else:
                word = word if word in ("gone", "inuse") else "kept"
                result.failed.append((item.speaking_name, ui_text(f"boards.accounts.model_{word}", self.lang)))
        return RemovalResult(result)


__all__ = ["AUDIT_TOOL", "BoardRemoval", "DEPLOY", "ENGINE_ACCOUNT", "KINDS", "MODELS", "RemovalFacts",
           "RemovalRefused", "RemovalResult", "WHAT", "check_user", "parse", "plan_for"]
