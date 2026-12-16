#!/usr/bin/env python3
"""
LLM Cross-Compiler Framework - Mojo check: the account llmcf and the store service llmcf-store
(orchestrator/store_service; docs/DESIGN.md, Secrets, sign-in and accounts)

Whether the installer set the account and the service up on this computer, whether the service answers and whom it
takes the caller for, whether its version is the framework's, and the rights of the person's folder: readable for the
person, written only by the service. Reads only; the one call to the service is `hello`, which creates the person's
folder at the first call (the service's own data, never the person's files).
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
    return findings
