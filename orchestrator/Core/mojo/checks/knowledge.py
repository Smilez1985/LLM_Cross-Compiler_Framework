#!/usr/bin/env python3
"""
LLM Cross-Compiler Framework - Mojo check: the knowledge base's snapshots and its storage
"""

from typing import List

from orchestrator.Core.mojo.findings import Finding, Severity, _ok

SNAPSHOT_WHY = ("A snapshot is taken before every Deep Ingest, restore, index of the framework's own documents and "
                "knowledge pack import, so the change can be undone; when it does not fit on the disk, that change "
                "does not run (there is no \"continue anyway\").")
STORAGE_WHY = ("The knowledge base is stored in Qdrant Edge (the Rust engine of Qdrant in the framework's process). A "
               "knowledge base in the storage of earlier versions is converted on first use and checked; the old "
               "folder stays until you delete it, and while a conversion failed the old storage keeps working.")
VAULT_WHY = ("With the store the person chose, the Markdown vault, each page of the knowledge base and each topic of "
             "Ditto's archive is one file the framework wrote. A file it cannot read is left out of searches, and "
             "nothing is written into it, so a page or entry is never lost over it; it stays so until the file is "
             "readable again.")
VAULT_NAMED = 5   # file names a finding names; the rest are counted
OLD_FOLDER_LIST = ("'llm-cli knowledge storage delete-old' in a terminal, or Tools > Knowledge Snapshots... > Delete "
                   "the old storage... in the GUI; both list it with its full path and size and ask you first")


def _edge_findings(state_dir, info: dict, folder: str) -> List[Finding]:
    """Qdrant Edge's engine and the conversion to it: an engine that cannot be loaded, or a conversion that failed."""
    from orchestrator.rag import migration
    if not migration.engine_available() and migration.edge_in_use(state_dir):
        # The knowledge base is in Qdrant Edge, which cannot be loaded now: it cannot be opened, and the old folder
        # never stands in for it (it lacks what was added since the conversion).
        return [Finding("knowledge", "knowledge.storage", Severity.ERROR, migration.EDGE_UNAVAILABLE + ".",
                        "Install the framework's requirements again (run the installer, or pip install "
                        "--require-hashes --no-deps -r requirements.txt); the knowledge base opens again as it was.",
                        where=str(migration.edge_folder(state_dir)), why=STORAGE_WHY, cannot="person")]
    if not migration.engine_available():
        return [Finding("knowledge", "knowledge.storage", Severity.INFO,
                        migration.ENGINE_MISSING + ". It works, but searches are slower and it needs more memory.",
                        "Nothing to do; it is converted to Qdrant Edge once the engine is available for this computer.",
                        where=folder, why=STORAGE_WHY)]
    if info.get("state") == "failed" and info.get("old_store"):
        return [Finding("knowledge", "knowledge.storage", Severity.WARN,
                        "The knowledge base still uses the storage of earlier versions: its conversion to Qdrant Edge "
                        f"failed ({info.get('reason', '')}). It keeps working.",
                        "Free what the reason names. " + migration.retry_sentence(str(info.get("code") or "")),
                        where=folder, why=STORAGE_WHY, cannot="person")]
    return []


def check_storage(state_dir, vault: bool = False) -> List[Finding]:
    """The storage of the local knowledge base, from the conversion record only (nothing is opened): a conversion
    that failed (a warning: the old storage is still in use, with the reason and how to try again), or the old folder
    kept after a conversion (information: only the person deletes it, through the deletion list; round 5 f). With
    the vault (`vault`) neither Qdrant Edge's engine nor a conversion to it concerns the knowledge base: only the old
    folder kept after a conversion is named."""
    from orchestrator.Core.deletion import size_text
    from orchestrator.rag import migration
    try:
        info = migration.summary(state_dir)
    except OSError:
        return []
    folder = str(info.get("old_folder") or migration.old_folder(state_dir))
    edge = [] if vault else _edge_findings(state_dir, info, folder)
    if edge:
        return edge
    if info.get("state") == "converted" and info.get("old_folder_kept"):
        size = size_text(int(info.get("old_folder_bytes") or 0))
        return [Finding("knowledge", "knowledge.storage", Severity.INFO,
                        f"The knowledge base was converted to Qdrant Edge on {info.get('converted_at', '')}; the old "
                        f"storage folder {folder} ({size}) is kept until you delete it, nothing deletes it by itself.",
                        f"If you no longer need it: {OLD_FOLDER_LIST}.", where=folder, why=STORAGE_WHY,
                        cannot="deletion_list")]
    return []


def check_vault(state_dir) -> List[Finding]:
    """The Markdown vault (the person's choice of store): a manifest that refuses the folder (an error: the knowledge
    base and the archive cannot be opened), or files the framework cannot read (a warning naming them: their pages or
    archive topics are left out of searches and never written over). Reads the files afresh and writes nothing
    (rag/vault_store.unreadable_files), beside a process that has the vault open."""
    from orchestrator.rag.vault_store import VaultStorage, unreadable_files, vault_dir
    root = vault_dir(state_dir)
    if not root.is_dir():
        return []
    problem = VaultStorage(root).manifest_problem()
    if problem:
        text = problem.replace(f"The vault {root}", "The vault").replace(str(root), "The vault folder")
        return [Finding("knowledge", "knowledge.vault", Severity.ERROR, text,
                        "If a newer framework version wrote it, update the framework; otherwise restore the vault's "
                        "vault.json from a backup or change the store back to Qdrant Edge.",
                        where=str(root), why=VAULT_WHY, cannot="person")]
    try:
        unreadable = unreadable_files(root)
    except OSError:
        return []
    if not unreadable:
        return []
    names = sorted(unreadable)
    shown = "; ".join(f"{name} ({unreadable[name].replace(str(root), 'the vault')[:160]})"
                      for name in names[:VAULT_NAMED])
    more = f"; and {len(names) - VAULT_NAMED} more" if len(names) > VAULT_NAMED else ""
    return [Finding("knowledge", "knowledge.vault", Severity.WARN,
                    f"{len(names)} file(s) of the vault cannot be read: {shown}{more}. Their pages are left out of "
                    "searches and nothing is written into them.",
                    "Make each file readable again: undo a change made to it outside the framework, or move it out of "
                    "the vault and add its page again (Deep Ingest, or import its knowledge pack again); restoring a "
                    "knowledge snapshot also brings its pages back. The framework never writes over it.",
                    where=str(root), why=VAULT_WHY, cannot="person")]


def check_knowledge(framework) -> List[Finding]:
    """Knowledge-base snapshots: how many there are, their size against the free space of their disk and where, for
    the person's overview. There is no limit (DESIGN round 6: as many as the disk holds), so no count of them
    is a finding, a reminder or a warning, and none is deleted by itself (round 5 f). What matters is the disk (eighth
    round, answer 2): when the next snapshot (about the size of the newest) would not fit, Deep Ingest, restores and
    knowledge pack imports are refused until there is room, which is a warning with the person's list; when it fits
    but leaves little free space, that is information. Reads the folder only, never opens the knowledge base."""
    from orchestrator.Core.deletion import size_text
    from orchestrator.Core.knowledge_snapshots import FREE_SPACE_STEP, list_snapshots, room_before, snapshot_folder
    config = getattr(framework, "config", None)
    state_dir = getattr(config, "user_state_dir", None)
    if state_dir is None:
        return []
    from orchestrator.Core.store_switch import STORE_VAULT, current_store
    vault = current_store(config) == STORE_VAULT
    storage = check_storage(state_dir, vault=vault) + (check_vault(state_dir) if vault else [])
    folder = snapshot_folder(state_dir)
    snapshots = list_snapshots(folder)
    if not snapshots:
        return storage
    total = size_text(sum(s.size_bytes for s in snapshots))
    try:
        room = room_before(state_dir)
    except OSError:
        room = None
    free = f"; {size_text(room.free)} free on that disk" if room is not None and room.check is not None else ""
    line = (f"{len(snapshots)} knowledge snapshots ({total}) in {folder}{free}; no limit, none is deleted by itself "
            "('llm-cli knowledge snapshots' lists them)")
    if room is None or room.verdict == "enough":
        return storage + [_ok("knowledge", "knowledge.snapshots", line)]
    if room.verdict == "tight":
        return storage + [Finding(
            "knowledge", "knowledge.snapshots", Severity.INFO,
            f"{line}. The next snapshot (about {size_text(room.estimate)}) still fits, but leaves little free space.",
            FREE_SPACE_STEP, where=str(folder), why=SNAPSHOT_WHY)]
    # Freeing the room means deleting or exporting snapshots: only what the person ticks in the snapshot list.
    return storage + [Finding(
        "knowledge", "knowledge.snapshots", Severity.WARN,
        f"{line}. The next snapshot (about {size_text(room.estimate)}) does not fit: Deep Ingest, restoring a snapshot "
        "and importing a knowledge pack are refused until there is room.",
        FREE_SPACE_STEP, where=str(folder), why=SNAPSHOT_WHY, cannot="deletion_list")]
