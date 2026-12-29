#!/usr/bin/env python3
"""
llmcf's own accounts on a board, as the board shows them (DESIGN, decision round 166): `llmcf-deploy`, which the
framework signs in with, and `llmcf-engine`, which runs the engines.

- show_sh: the action `accounts-show` of llmcf's root helper (board_ops.render_root_helper). It only reads: which of
  the two accounts are there, whether llmcf made them, whether their files still belong to whom they should, and which
  bundles use the engines' account. Fixed words only; a file's name or an owner's name never leaves the board.
- on_contact: what every contact with a stored board does about them, after the login: it brings a password the person
  changed to the board (Core/board_passwords.py apply_change; that only carries out what they decided before) and keeps
  the board's short answer in its record (trusted.TrustedDevices note_accounts), so the CLI, the Boards window and
  Mojo show it without contacting the board. It never fails the caller's work.
- overview and lines: that record in the person's words.

Reading and changing the password are the person's own steps and live in own_password.py; nothing here returns one.
"""

import logging
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Tuple

from orchestrator.remote import gate, own_account
from orchestrator.runtime.device.engine_place import ENGINE, ENGINE_COMMENT, KEY_REL, EnginePaths
from orchestrator.utils.actors import confirm_channel

logger = logging.getLogger(__name__)
ACTION = "accounts-show"
AUDIT_TOOL = "board_password_set"
OURS, FOREIGN, NONE = "ours", "foreign", "none"
RIGHT, WRONG, MISSING = "right", "wrong", "missing"
# What the board looks at. The first group must be there when llmcf-deploy is; the others only once they were made.
DEPLOY_PLACES = ("deploy-home", "deploy-work", "deploy-key", "deploy-sudo", "deploy-person")
ENGINE_PLACES = ("engine-home", "engine-key", "engine-program", "runtime")
PLACES = (*DEPLOY_PLACES, *ENGINE_PLACES, "models")
RUNTIME_USE = "llmcf-runtime"      # the runtime's name among the users of the engines' account (engine_place.JOURNAL)
_USE = re.compile(r"[a-z0-9][a-z0-9._-]{0,63}")
_LINE = re.compile(r"(account|place|use)=([a-z0-9][a-z0-9._-]{0,63})(?: ([a-z]{1,8}))?")


def show_sh(p: EnginePaths = EnginePaths(), board: gate.BoardPaths = gate.BoardPaths()) -> str:
    """The root helper's function accounts_show (`$person` is the person's account, "" when the board does not say)."""
    install = p.journal.rsplit("/", 1)[0]
    work = "\n".join(f'  belongs deploy-work {board.own_home}/{d} "$(uid_of {own_account.ACCOUNT})" no'
                     for d in own_account.WORK_DIRS)
    return f"""uid_of() {{ awk -F: -v u="$1" '$1 == u {{ print $3; exit }}' {p.passwd}; }}
made_by_llmcf() {{
  awk -F: -v u="$1" -v h="$2" -v c="$3" \\
    '$1 == u {{ s = ($5 == c && $6 == h && $3 != 0) ? "{OURS}" : "{FOREIGN}"; exit }}
     END {{ print (s ? s : "{NONE}") }}' \\
    {p.passwd}
}}
# belongs WHAT PATH UID SHARED: whether PATH is that account's and nobody else may change it (SHARED yes: its group may)
belongs() {{
  [ -n "$3" ] || return 0
  if [ ! -e "$2" ] && [ ! -L "$2" ]; then echo "place=$1 {MISSING}"; return 0; fi
  row=$(ls -ldn "$2" 2>/dev/null | awk '{{ print $1, $3 }}'); state={RIGHT}
  [ "${{row##* }}" = "$3" ] || state={WRONG}
  case $row in l*|????????w*) state={WRONG} ;; ?????w*) [ "$4" = yes ] || state={WRONG} ;; esac
  echo "place=$1 $state"
}}
# who uses the engines' account: a bundle by its name, or the runtime on its own
engine_uses() {{
  for f in {install}/*/journal; do
    grep -E "[[:blank:]]user-(created|used)[[:blank:]]{ENGINE}([[:blank:]]|\\$)" "$f" >/dev/null 2>&1 || continue
    f=${{f%/journal}}; f=${{f##*/}}
    case $f in ""|*[!a-z0-9._-]*) ;; *) echo "use=$f" ;; esac
  done
}}
accounts_show() {{
  deploy=$(made_by_llmcf {own_account.ACCOUNT} {board.own_home} '{own_account.COMMENT}')
  engine=$(made_by_llmcf {ENGINE} {p.engine_home} '{ENGINE_COMMENT}')
  echo "account={own_account.ACCOUNT} $deploy"; echo "account={ENGINE} $engine"
  if [ "$deploy" = {OURS} ]; then
    belongs deploy-home {board.own_home} {p.root_uid} no
{work}
    key={board.keys_dir}/{own_account.ACCOUNT}; [ -e "$key" ] || key={board.own_home}/.ssh/authorized_keys
    belongs deploy-key "$key" {p.root_uid} no
    belongs deploy-sudo {board.sudoers_dir}/{gate.sudoers_name(own_account.ACCOUNT)} {p.root_uid} no
    belongs deploy-person {board.person} {p.root_uid} no
  fi
  if [ "$engine" = {OURS} ]; then
    belongs engine-home {p.engine_home} "$(uid_of {ENGINE})" no
    belongs engine-key {p.engine_home}/{KEY_REL} "$(uid_of {ENGINE})" no
    belongs engine-program {p.run} {p.root_uid} no
    engine_uses
  fi
  if [ -d {p.root} ]; then
    strange=$(find {p.root} ! -type l \\( ! -user {p.root_uid} -o -perm -020 -o -perm -002 \\) 2>/dev/null | head -n 1)
    if [ -z "$strange" ]; then echo "place=runtime {RIGHT}"; else echo "place=runtime {WRONG}"; fi
  fi
  [ -z "$person" ] || [ ! -e {p.models} ] || belongs models {p.models} "$(uid_of "$person")" yes
}}"""


CASE_SH = f"""  {ACTION})
    [ $# -eq 1 ] || fail "wrong arguments"
    accounts_show
    exit 0 ;;"""


@dataclass(frozen=True)
class BoardAccounts:
    """A board's answer: the state of the two accounts (OURS, FOREIGN or NONE), the state of each place it looked at,
    who uses the engines' account, and when it was read."""
    deploy: str = NONE
    engine: str = NONE
    places: Mapping[str, str] = field(default_factory=dict)
    uses: Tuple[str, ...] = ()
    read_at: str = ""

    @property
    def wrong(self) -> List[str]:
        """The places that belong to somebody else than they should, or that llmcf-deploy needs and are gone."""
        return [p for p in PLACES if self.places.get(p) == WRONG
                or (p in DEPLOY_PLACES and self.places.get(p) == MISSING)]

    @property
    def bundles(self) -> List[str]:
        """The bundles that use the engines' account (never the single runtime)."""
        return [u for u in self.uses if u != RUNTIME_USE]

    def as_dict(self) -> Dict[str, Any]:
        return {"deploy": self.deploy, "engine": self.engine, "places": dict(self.places), "uses": list(self.uses)}

    @classmethod
    def of(cls, row: Any) -> Optional["BoardAccounts"]:
        """The record's row checked again; None when there is none or it is damaged."""
        if not isinstance(row, dict) or row.get("deploy") not in _STATES or row.get("engine") not in _STATES:
            return None
        places, uses = row.get("places"), row.get("uses")
        return cls(row["deploy"], row["engine"],
                   {k: v for k, v in places.items() if k in PLACES and v in _FOUND} if isinstance(places, dict) else {},
                   tuple(u for u in uses if isinstance(u, str) and _USE.fullmatch(u)) if isinstance(uses, list) else (),
                   str(row.get("at") or "")[:32])


_STATES, _FOUND = (OURS, FOREIGN, NONE), (RIGHT, WRONG, MISSING)


def parse(text: str) -> Optional[BoardAccounts]:
    """The answer of accounts-show; None when it is none (an older root helper, a board without one)."""
    states: Dict[str, str] = {}
    places: Dict[str, str] = {}
    uses: List[str] = []
    for line in (text or "").splitlines()[:300]:
        found = _LINE.fullmatch(line.strip())
        if found is None:
            continue
        what, name, state = found.groups()
        if what == "account" and state in _STATES:
            states[name] = state
        elif what == "place" and name in PLACES and state in _FOUND:
            # one place may be several folders: the worst of them counts
            places[name] = max(places.get(name, RIGHT), state, key=(RIGHT, MISSING, WRONG).index)
        elif what == "use" and state is None and name not in uses:
            uses.append(name)
    if own_account.ACCOUNT not in states or ENGINE not in states:
        return None
    return BoardAccounts(states[own_account.ACCOUNT], states[ENGINE], places, tuple(uses))


def read(run: Any) -> Optional[BoardAccounts]:
    """What the board says about llmcf's accounts, over `run` of a session; None when it cannot say it."""
    result = run(gate.script("accounts-show"), timeout=60)
    return parse(getattr(result, "out", "")) if getattr(result, "status", 1) == 0 else None


def _bring_password(session: Any, state_dir: Path, device_id: str, *, via: str, audit: Any) -> str:
    """A waiting password change brought to the board: "set", "refused" (the board takes neither password), or ""
    when none waits. Audited without a password."""
    from orchestrator.Core import board_passwords
    from orchestrator.runtime.device import board_clock, board_root
    vault = board_root.vault_of(Path(state_dir))
    if not board_passwords.change_waits(vault, device_id):
        return ""
    done = board_passwords.apply_change(session.run, vault, device_id)
    if audit is None:
        audit = board_clock.default_audit(Path(state_dir))
    elif callable(audit) and not hasattr(audit, "record"):
        audit = audit()
    if callable(getattr(audit, "record", None)):
        audit.record("framework", AUDIT_TOOL, "external", "ask", "ok" if done else "error",
                     arguments={"device_id": device_id}, approved=True,
                     detail="the changed password of the framework's own account on the board",
                     extra={"confirm_channel": confirm_channel(via), "answer": "accepted"})
    if not done:
        logger.warning("Board %s took neither the new nor the old password of the framework's own account.", device_id)
    return "set" if done else "refused"


def on_contact(session: Any, state_dir: Path, device_id: str, *, via: str, audit: Any = None) -> None:
    """At a contact with the stored board `device_id` over the logged-in `session`: see the module docstring. `audit`
    is the audit log or a function that opens it (None: the per-user one). Never raises."""
    from orchestrator.runtime.device.board_root import signs_in_as_own
    from orchestrator.runtime.device.trusted import TrustedDevices
    if not device_id or session is None:
        return
    password = ""
    store = TrustedDevices(Path(state_dir))
    # a change the board refused rests until the person changes the password again or sets the account up again: every
    # further try would be a wrong password to the board's sudo
    if signs_in_as_own(session) and store.accounts(device_id).get("password") != "refused":
        try:
            password = _bring_password(session, state_dir, device_id, via=via, audit=audit)
        except Exception as e:  # noqa: BLE001 - the change stays stored and waits for the next contact
            logger.warning("The changed password of board %s was not brought there (%s); it still waits.", device_id,
                           type(e).__name__)
    try:
        found = read(session.run)
        store.note_accounts(device_id, found.as_dict() if found is not None else None, password)
    except Exception as e:  # noqa: BLE001 - a contact never fails on what it only notes
        logger.debug("The accounts of board %s were not read: %s", device_id, type(e).__name__)


# --- what the person reads ------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Overview:
    """What the framework knows about a board's accounts without contacting it. `user`: the account it signs in with
    ("" for a board that is not trusted); `password`: whether the vault holds one (None: the vault is not open);
    `waits`: a change waits; `refused`: the board took neither password at the last try."""
    user: str
    found: Optional[BoardAccounts]
    password: Optional[bool]
    waits: bool
    refused: bool

    @property
    def own(self) -> bool:
        return self.user == own_account.ACCOUNT


def recorded(state_dir: Path, device_id: str) -> Overview:
    """The board's Overview from the records alone: the vault is not opened and nothing is said about the password."""
    from orchestrator.runtime.device.trusted import TrustedDevices
    store = TrustedDevices(Path(state_dir))
    device = store.get(device_id)
    return Overview(device.user if device is not None else "", BoardAccounts.of(store.accounts(device_id)),
                    None, False, False)


def overview(state_dir: Path, device_id: str, vault: Any = None) -> Overview:
    """The board's Overview from the records and the names in the vault (`vault`: an open one; None opens it only for a
    board with an account of the framework). Reads no password."""
    from orchestrator.Core import board_passwords
    from orchestrator.runtime.device import board_root
    from orchestrator.runtime.device.trusted import TrustedDevices
    store = TrustedDevices(Path(state_dir))
    device, row = store.get(device_id), store.accounts(device_id)
    user, found = device.user if device is not None else "", BoardAccounts.of(row)
    password: Optional[bool] = None
    waits = False
    if user == own_account.ACCOUNT or (found is not None and found.deploy == OURS):
        try:
            vault = vault if vault is not None else board_root.vault_of(Path(state_dir))
            password, waits = board_passwords.has(vault, device_id), board_passwords.change_waits(vault, device_id)
        except Exception as e:  # noqa: BLE001 - a vault that does not open is said, not hidden
            logger.info("The vault was not open for the board's accounts (%s).", type(e).__name__)
    return Overview(user, found, password, waits, waits and row.get("password") == "refused")


def lines(view: Overview, lang: Optional[str] = None) -> List[str]:
    """The overview in the person's words (`lang` None: the language in use)."""
    from orchestrator.utils.localization import ui_text

    def t(key: str, **values: Any) -> str:
        return ui_text(f"boards.accounts.{key}", lang, **values)

    deploy, engine = own_account.ACCOUNT, ENGINE
    out = [t("signs_in_own", account=deploy) if view.own else
           t("signs_in_person", user=view.user) if view.user else t("not_trusted")]
    if view.password is not None:
        out.append(t("password_there" if view.password else "password_gone", account=deploy))
    if view.refused:
        out.append(t("password_refused", account=deploy))
    elif view.waits:
        out.append(t("password_waits", account=deploy))
    if view.found is None:
        return out + [t("not_read")]
    found = view.found
    out.append(t("read_at", at=found.read_at))
    for name, state in ((deploy, found.deploy), (engine, found.engine)):
        out.append(t(f"state_{state}", account=name))
    if found.engine == OURS:
        out.append(t("used_by", account=engine, uses=", ".join(
            t("the_runtime") if use == RUNTIME_USE else use for use in found.uses) or t("nobody")))
    if found.wrong or (found.places and OURS in (found.deploy, found.engine)):
        out += [t("place_" + found.places[p], place=t(f"place.{p}")) for p in found.wrong] or [t("all_right")]
    return out


__all__ = ["ACTION", "AUDIT_TOOL", "BoardAccounts", "CASE_SH", "Overview", "lines", "on_contact", "overview", "parse",
           "read", "show_sh"]
