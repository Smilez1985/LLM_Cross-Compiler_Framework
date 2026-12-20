#!/usr/bin/env python3
"""
LLM Cross-Compiler Framework - Mojo check: the account llmcf and the store service llmcf-store
(orchestrator/store_service; docs/DESIGN.md, Secrets, sign-in and accounts)

Whether the installer set the account and the service up on this computer, whether the service answers and whom it
takes the caller for, whether its version is the framework's, the rights of the person's folder (readable for the
person, written only by the service), and whether the person's knowledge base moved into the service
(store_service/move.py). Reads only; the calls to the service are `hello`, which creates the person's folder at the
first call (the service's own data, never the person's files), and `knowledge.move_state`, which reads the marker.
"""

import os
import stat
from pathlib import Path
from typing import List

from orchestrator.Core.mojo.findings import Finding, Severity, _ok
from orchestrator.store_service.protocol import ACCOUNT, SERVICE_NAME

WHY = ("Only llmcf-store may write what an AI reads and learns from; without it a program of your own account could "
       "change it.")


def _restart_hint() -> str:
    if os.name == "nt":
        return ("As an administrator, start the service llmcf-store (Services, or Start-Service llmcf-store); its log "
                "is in %ProgramData%\\llmcf-service\\logs. Running install.bat again sets it up anew.")
    return ("Start it: sudo systemctl restart llmcf-store (its log: journalctl -u llmcf-store). Running install.sh "
            "again sets it up anew.")


def _own_account() -> str:
    if os.name == "nt":
        return os.environ.get("USERNAME", "")
    import pwd
    try:
        return pwd.getpwuid(os.geteuid()).pw_name
    except KeyError:
        return ""


def _data_root_findings() -> List[Finding]:
    """Linux: the data root belongs to llmcf and no group or other account may write it."""
    if os.name == "nt":
        return []
    from orchestrator.store_service import protocol
    root = protocol.default_data_root()
    try:
        import pwd
        uid = pwd.getpwnam(protocol.ACCOUNT).pw_uid
        info = os.stat(root)
    except (ImportError, KeyError, OSError):
        return [Finding("security", "store.account", Severity.WARN,
                        f"The data folder {root} of the account {ACCOUNT} is missing.", _restart_hint(),
                        where=str(root), why=WHY, cannot="admin")]
    if info.st_uid != uid or stat.S_IMODE(info.st_mode) & 0o022:
        return [Finding("security", "store.account", Severity.WARN,
                        f"The data folder {root} does not belong to the account {ACCOUNT} alone (owner or rights were "
                        "changed).", "Run install.sh again: it sets the owner and the rights anew.",
                        where=str(root), why=WHY, cannot="admin")]
    return []


def check_store_service(framework) -> List[Finding]:
    from orchestrator import __version__
    from orchestrator.store_service import client, protocol
    found = client.state()
    if not found.supported:
        return [Finding("security", "store.service", Severity.INFO,
                        "This system keeps the knowledge base, Ditto's archive, the secrets and the logs in your own "
                        f"account (the account {ACCOUNT} and {SERVICE_NAME} exist on Linux and Windows).")]
    if not found.set_up and not found.answering:
        return [Finding("security", "store.service", Severity.INFO,
                        f"The account {ACCOUNT} and {SERVICE_NAME} are not set up on this computer: the knowledge "
                        "base, "
                        "Ditto's archive, the secrets and the logs stay in your own account, as before. The installer "
                        "sets them up (install.sh, install.bat).")]
    address = protocol.default_address()
    if not found.answering:
        return [Finding("security", "store.service", Severity.WARN,
                        f"The account {ACCOUNT} is set up, but {SERVICE_NAME} does not answer: {found.problem}.",
                        _restart_hint(), where=address, why=WHY, cannot="admin")]
    if not found.hello and found.refused == protocol.E_PROTOCOL:
        # A service of another version (the framework was updated, the service not restarted): not the person's to fix.
        return [Finding("security", "store.version", Severity.WARN,
                        f"llmcf-store speaks another protocol than this framework: {found.problem}.",
                        _restart_hint(), where=address, why=WHY, cannot="admin")]
    if not found.hello:
        return [Finding("security", "store.service", Severity.WARN,
                        f"llmcf-store answers, but does not serve this account: {found.problem}.",
                        "Use the framework from your own account (not root).", where=address, why=WHY,
                        cannot="person")]
    hello = found.hello
    findings: List[Finding] = _data_root_findings()
    own = _own_account()
    person = str(hello.get("person") or "")
    if own and person.rsplit("\\", 1)[-1].lower() != own.lower():
        findings.append(Finding("security", "store.identity", Severity.WARN,
                                f"llmcf-store takes this process for {person!r}, not {own!r}.",
                                "Start the framework as yourself (not through sudo or another account).",
                                where=address, why=WHY, cannot="person"))
    version = str(hello.get("service_version") or "")
    if version != __version__:
        findings.append(Finding("security", "store.version", Severity.WARN,
                                f"llmcf-store runs version {version or '?'}, the framework is {__version__}.",
                                _restart_hint(), where=address, why=WHY, cannot="admin"))
    folder = Path(str(hello.get("folder") or ""))
    if not hello.get("folder_readable", True):
        findings.append(Finding("security", "store.folder", Severity.WARN,
                                f"Your folder {folder} cannot be made readable for you: {hello.get('problem') or '?'}.",
                                "Keep the data folder on a file system with ACLs (ext4, XFS, Btrfs; NTFS on "
                                "Windows), then run the installer again.", where=str(folder), why=WHY,
                                cannot="admin"))
    elif os.name != "nt" and folder.is_dir() and os.access(folder, os.W_OK) and os.geteuid() != 0:
        findings.append(Finding("security", "store.folder", Severity.WARN,
                                f"Your account can write your folder {folder}: only llmcf-store should.",
                                "Run install.sh again: it sets the rights anew.", where=str(folder), why=WHY,
                                cannot="admin"))
    if not any(f.severity in (Severity.WARN, Severity.ERROR) for f in findings):
        findings.append(_ok("security", "store.service",
                            f"llmcf-store {version} answers; your folder {folder} is readable for you and written "
                            "only by the service."))
    findings += _move_findings()
    return findings


def move_lines(state: dict) -> List[str]:
    """What the service's marker of the move says (store_service/move.py), line by line; nothing while it did not
    happen."""
    marker = state.get("moved") if isinstance(state, dict) else None
    if not isinstance(marker, dict):
        return []
    points = marker.get("points") if isinstance(marker.get("points"), dict) else {}
    sample = marker.get("sample") if isinstance(marker.get("sample"), dict) else {}
    vectors = {"kept": f"the vectors handed over were kept ({sample.get('matched', 0)} of {sample.get('points', 0)} "
                       "computed again by the service matched)",
               "computed": f"every vector was computed by the service (only {sample.get('matched', 0)} of "
                           f"{sample.get('points', 0)} drawn matched the ones handed over)",
               "none": "the Markdown vault keeps no vectors"}.get(str(marker.get("vectors")), "")
    when = str(marker.get("moved_at") or "")[:16].replace("T", " ")
    lines = [f"Your knowledge base moved into {SERVICE_NAME} on {when}: "
             f"{sum(int(v) for v in points.values() if isinstance(v, int))} point(s); {vectors}; its first snapshot "
             f"there is {marker.get('snapshot') or 'none (it was empty)'}."]
    moved = marker.get("snapshots") if isinstance(marker.get("snapshots"), dict) else {}
    if moved:
        as_is = sorted(name for name, how in moved.items() if isinstance(how, dict) and how.get("way") == "as_is")
        lines.append(f"{len(moved)} old snapshot(s) moved with it" + (
            f"; moved as they were (their vectors from your own account): {', '.join(as_is)}." if as_is else "."))
    return lines


def _move_findings() -> List[Finding]:
    """Whether the person's knowledge base moved into the service: its marker, or that it is still in the person's
    own account (the move comes with the part that switches over). A service that cannot say is not reported."""
    from orchestrator.store_service import client
    try:
        state = client.call("knowledge.move_state")
    except (client.StoreUnavailable, client.ChannelError, client.StoreRefused):
        return []
    lines = move_lines(state)
    if lines:
        return [_ok("security", "store.move", " ".join(lines))]
    staged = state.get("staged") if isinstance(state.get("staged"), dict) else None
    if staged:
        return [Finding("security", "store.move", Severity.INFO,
                        f"A move of your knowledge base into {SERVICE_NAME} began on "
                        f"{str(staged.get('started') or '')[:16].replace('T', ' ')} and did not finish; it starts "
                        "afresh next time, and your data stay in your own account until it is done.")]
    return [Finding("security", "store.move", Severity.INFO,
                    "Your knowledge base, Ditto's archive and their records are still in your own account; they move "
                    f"into {SERVICE_NAME} with the update that switches over to it. Nothing to do now.")]
