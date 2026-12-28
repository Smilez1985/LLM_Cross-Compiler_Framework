#!/usr/bin/env python3
"""
Texts of the knowledge windows in the GUI, English and German: the knowledge base's storage and whether the next
snapshot fits (Tools > Knowledge Snapshots...: Qdrant Edge, the conversion of the storage of earlier versions and its
old folder, which only the person deletes; DESIGN RG5, round 5 f), Tools > Knowledge Sources..., and the Community
Hub's details, checks, import, export and public keys (DESIGN W1': every `llmcf knowledge` and `llmcf zoo` action
also by mouse). LocalizationManager merges them (localization.TEXT_MODULES); a key that exists already is refused
there, so these never replace another text. Every key has the same {placeholders} in both languages
(tests/test_edge_store.py). This module imports nothing from the framework.
"""

TEXTS = {
    "en": {
        "storage.used.edge": "The knowledge base is stored in Qdrant Edge in {folder}.",
        "storage.used.old": "The knowledge base uses the storage of earlier versions (qdrant-client's local mode) in "
                            "{folder}.",
        "storage.used.server": "The knowledge base uses a Qdrant server (setting qdrant_url); the local storage is "
                               "not used.",
        "storage.used.none": "The knowledge base cannot be opened: {reason}",
        "storage.reason.engine_missing": "Qdrant Edge is not available on this computer (the package qdrant-edge-py "
                                         "has no build for it, for example Windows on ARM), so the knowledge base "
                                         "stays in the older local storage; nothing can be converted.",
        "storage.reason.not_converted": "It has not been converted to Qdrant Edge yet; that happens the next time the "
                                        "knowledge base is opened.",
        "storage.reason.edge_unavailable": "it is stored in Qdrant Edge, but Qdrant Edge cannot be loaded on this "
                                           "computer (the package qdrant-edge-py is missing or broken). Nothing was "
                                           "changed, and the storage of earlier versions is not used in its place: "
                                           "it lacks what was added since the conversion. Install the framework's "
                                           "requirements again (the installer, or pip install --require-hashes --no-deps -r requirements.txt).",
        "storage.convert.offer": "[Convert now] converts it now: the texts and vectors are copied and checked, nothing "
                                 "is embedded again, and the old folder is kept.",
        "storage.converted": "It was converted from the storage of earlier versions on {when} ({points} excerpts; "
                             "counts and sample searches were checked).",
        "storage.old.folder.kept": "The old folder {folder} ({size}) is kept until you delete it.",
        "storage.old.folder": "Old storage folder: {folder} ({size}).",
        "storage.convert.now": "Convert now",
        "snapshots.next.no_room": "The next snapshot (about {size}) does not fit: Deep Ingest, restoring a snapshot "
                                  "and importing a knowledge pack are refused until there is room.",
        "snapshots.next.tight": "The next snapshot (about {size}) still fits, but leaves little free space.",
        "snapshots.next.step": "Free space first: delete or export the knowledge snapshots you no longer need "
                               "({path:act_knowledge_snapshots}), or free space on that disk otherwise. Nothing is "
                               "deleted by itself.",
        "storage.old.failed": "The knowledge base still uses the storage of earlier versions: its conversion to "
                              "Qdrant Edge failed ({reason}). It keeps working. It is tried again {retry}.",
        "storage.old.delete": "Delete the old storage...",
        "knowledge.clear": "Empty Knowledge Base...",
        "knowledge.clear.title": "Empty the knowledge base",
        "knowledge.clear.intro": "Every collection of the knowledge base goes. The active one is saved as a snapshot "
                                 "first, so this window can bring it back; Ditto's archive stays.",
        "knowledge.clear.none": "The knowledge base is empty; there is nothing to empty.",
        "knowledge.clear.done": "The knowledge base is empty. Snapshot taken first: {snapshot}.",
        "knowledge.clear.failed": "The knowledge base was not emptied: {reason}",
        "storage.old.title": "Old knowledge base storage",
        "storage.old.none": "There is no old storage folder to delete.",
        "storage.old.done.trash": "Moved to the trash: the old knowledge base storage. You can restore it from the "
                                  "trash; its space stays used until you empty the trash.",
        "storage.old.done.permanent": "Deleted: the old knowledge base storage.",
        "storage.old.kept": "Kept: the old knowledge base storage ({reason}).",
        "storage.retry.start": "on the next start, or now with [Try the conversion again]",
        "storage.retry.person": "only when you ask, because it would fail the same way: here with [Try the conversion "
                                "again]",
        "storage.convert": "Try the conversion again",
        "storage.converting": "Converting the knowledge base to Qdrant Edge: the texts and vectors are copied and "
                              "checked. With a large knowledge base this takes minutes. The old storage stays as it "
                              "is.",
        "storage.convert.done": "The knowledge base was converted to Qdrant Edge ({points} excerpts; counts and sample "
                                "searches were checked). The old folder is kept until you delete it.",
        "storage.convert.failed": "The knowledge base was not converted. It keeps working in the storage of earlier "
                                  "versions. Reason: {reason}",
        "storage.convert.off": "The knowledge base is off. Switch it on in {path:act_ditto_settings} first.",
        "store.name.qdrant-edge": "Qdrant Edge",
        "store.name.vault": "the Markdown vault",
        "store.used": "The knowledge base and Ditto's archive are kept in {store} ({folder}).",
        "store.last": "Last change of store: {when}, from {source} to {target}; {points} point(s) taken over, "
                      "{checked} checked, {found} found again by their own text.",
        "store.unused.kept": "The store not in use is kept until you delete it: {folder}.",
        "store.unreadable": "{count} file(s) of the vault cannot be read; their pages are left out of searches and "
                            "nothing is written into them:",
        "store.unreadable.more": "and {count} more.",
        "store.switch": "Change store...",
        "store.switch.title": "Change the store of the knowledge base",
        "store.switch.question": "Change the store to {target}?",
        "store.switching": "Looking at both stores, or taking everything over and checking it. With a large "
                           "knowledge base this takes minutes. The store in use stays as it is until the check "
                           "passed.",
        "store.switch.done": "The knowledge base and Ditto's archive are kept in {target} now ({points} point(s) "
                             "taken over and checked).",
        "store.switch.failed": "The store was not changed: {reason}",
        "store.service": "The knowledge base and Ditto's archive are kept in the store service llmcf-store, in "
                         "{store}; your data moved there on {when}. Its snapshots are listed here from the service.",
        "store.service.old": "The old copy in your own folder stays as it is until you delete it ([Delete the old "
                             "copy...]); converting the old storage and deleting a store not in use are not offered "
                             "after the move.",
        "store.service.problem": "The snapshots in llmcf-store cannot be listed: {reason}",
        "move.button": "Move into llmcf-store...",
        "move.title": "Move into llmcf-store",
        "move.at_start": "Offered at start after the update: your knowledge base can move into the store service "
                         "llmcf-store now. If you close this window without starting the move, it is not asked at "
                         "start again; {path:btn_knowledge_move} offers it at any time.",
        "move.intro": "Your knowledge base and Ditto's archive ({store}, {size} in your own folder) move into the "
                      "store service llmcf-store: everything is handed over, counted and checked there, and the "
                      "service takes its first snapshot. Your old copy stays as it is until you delete it.",
        "move.model": "Download the service's embedding model first (about {gb} GB)",
        "move.model_needed": "The move needs the service's embedding model: tick its download first.",
        "move.model.preparing": "The service downloads its embedding model...",
        "move.snapshots": "Snapshots in your own folder: choose for each whether it moves too. One you keep stays in "
                          "your folder; you can move or delete it later.",
        "move.way.keep": "Keep in my folder",
        "move.way.recompute": "Recompute in the service",
        "move.way.as_is": "Take over as it is",
        "move.start": "Start the move",
        "move.start.snapshots": "Move the snapshots",
        "move.done": "Moved: your knowledge base and Ditto's archive are kept in llmcf-store now ({points} point(s) "
                     "checked; first snapshot {snapshot}).",
        "move.failed": "Nothing was moved: {reason}",
        "move.settings": "Obsidian's settings of your own vault were taken along ({files} file(s)).",
        "move.snapshot.done": "Moved into llmcf-store: {name} as {moved_as}; it stays in your own folder until you "
                              "delete it.",
        "move.snapshot.failed": "Not moved: {name}: {reason}",
        "move.old_copy.offer": "Your old copy stays in your own folder. [Delete the old copy...] shows its deletion "
                               "plan, now or later in {path:btn_knowledge_storage_delete_old}.",
        "move.at_start.several": "Offered at start after the update: what is ticked below can move into the store "
                                 "service llmcf-store now. A move you do not start here is not asked at start again; "
                                 "{path:btn_knowledge_move}, {path:btn_secrets_move} and {path:btn_logs_move} offer "
                                 "them at any time.",
        "move.tick.knowledge": "Move my knowledge base",
        "move.tick.vault": "Move my vault",
        "move.tick.records": "Move my records",
        "move.nothing_ticked": "Tick what should move first.",
        "vault.move.button": "Move into llmcf-store...",
        "vault.move.at_start": "Offered at start after the update: your vault can move into the store service "
                               "llmcf-store now. If you close this window without starting the move, it is not asked "
                               "at start again; {path:btn_secrets_move} offers it at any time.",
        "vault.move.intro": "Your vault ({n} secret(s) in {file}) moves into the store service llmcf-store: every secret "
                            "is handed over with the hosts it may be sent to, then written and read back there. After "
                            "it no program of your account reads a value back; the service uses your keys itself. Your "
                            "old vault stays as it is until you delete it.",
        "vault.move.done": "Moved: your vault is kept in llmcf-store now ({n} secret(s) checked).",
        "vault.move.failed": "Your vault was not moved: {reason}",
        "vault.move.old.offer": "Your old vault stays in your own folder. [Delete the old vault...] shows its deletion "
                                "plan, now or later in {path:btn_secrets_delete_old}.",
        "old.vault.delete": "Delete the old vault...",
        "old.vault.title": "Your old vault",
        "old.vault.none": "There is no old vault in your own folder (it is deleted already).",
        "old.copy.delete": "Delete the old copy...",
        "old.copy.title": "The old copy of your knowledge base",
        "old.copy.none": "There is no old copy of your knowledge base in your own folder (it is deleted already).",
        "old.copy.kept": "Kept: {name} ({reason})",
        "old.snapshots.intro": "Still in your own folder ({n}, {size}), kept at the move: tick them to move them into "
                               "llmcf-store or to delete them.",
        "old.snapshots.move": "Move ticked into llmcf-store...",
        "old.snapshots.delete": "Delete ticked old snapshots...",
        "old.snapshots.way": "How should the ticked snapshots move into llmcf-store?",
        "store.plan.from_to": "From {source} to {target}.",
        "store.plan.taken": "Taken over: {excerpts} excerpt(s) of the knowledge base and {entries} archive "
                            "entr(y/ies).",
        "store.plan.replaced": "There are still {points} point(s) from an earlier time in {target}; they are "
                               "replaced by the ones taken over.",
        "store.plan.fetch": "Every point is embedded with {model}; it is fetched first (about {size}).",
        "store.plan.local": "Every point is embedded with {model}; it is on this computer.",
        "store.plan.edge": "Qdrant Edge searches by meaning and by words.",
        "store.plan.vault": "The vault searches by words only: a question in other words than the page's finds less "
                            "than with Qdrant Edge. No model is used, and Obsidian or any editor can read it.",
        "store.plan.private": "Private pages lie under knowledge/private/; a vault you sync (Obsidian Sync, a cloud "
                              "folder) takes them along.",
        "store.plan.kept": "What lies in {source} stays as it is until you delete it (Delete the store not in "
                           "use...).",
        "store.unused.delete": "Delete the store not in use...",
        "store.unused.title": "Knowledge base store not in use",
        "store.unused.none": "There is no store not in use to delete.",
        "store.unused.done.trash": "Moved to the trash: the knowledge base store not in use. You can restore it from "
                                   "the trash; its space stays used until you empty the trash.",
        "store.unused.done.permanent": "Deleted: the knowledge base store not in use.",
        "store.unused.kept.reason": "Kept: the knowledge base store not in use ({reason}).",
        # Tools > Knowledge Sources...
        "knowledge.menu.sources": "Knowledge Sources...",
        "sources.title": "Knowledge Sources",
        "sources.intro": "Every source of the knowledge base with the licence and copyright notice it shows, and what "
                         "a knowledge pack would carry of it: its full text (its licence allows passing it on), only "
                         "its address and short facts, or nothing (a page of an installed pack, the framework's own "
                         "documents), and why. Nothing is changed here.",
        "sources.kind": "Kind:",
        "sources.filter.any": "Any kind",
        "sources.filter.web": "Web pages",
        "sources.filter.pack": "Knowledge pack pages",
        "sources.filter.docs": "Framework documents",
        "sources.filter.other": "Other",
        "sources.filter.private": "Private pages",
        "sources.private.add": "Add a Saved Page...",
        "sources.private.remove": "Remove Private Page...",
        "sources.private.address": "Page address (optional)",
        "sources.private.address.hint": "https://... where the saved file came from",
        "sources.private.pick": "Choose the saved page",
        "sources.private.filter": "Saved pages (*.pdf *.html *.htm *.xhtml)",
        "sources.private.drop": "A page that could not be crawled is given as a link. Save it as a PDF or as HTML and "
                                "drag the file onto this window, or choose it with the button: it becomes a private "
                                "page, marked private, kept on this computer and never shared.",
        "sources.private.added": "Added as a private page: {source}",
        "sources.private.failed": "The file was not added: {reason}",
        "sources.private.select": "Select a private page first.",
        "sources.private.remove.ask": "Remove this private page from the knowledge base?\n\n{source}\n\nThe file that "
                                      "was saved is not touched.",
        "sources.private.removed": "Removed: {source}",
        "corrections.title": "Corrections",
        "corrections.intro": "To change what is stored, tell Ditto what is wrong: it proposes the correction and you "
                             "decide. The corrections you accepted, newest first. An excerpt keeps its source's own "
                             "words beside the correction and is shown as your correction wherever it is read. "
                             "Outdated: the excerpt no longer carries it (its source's text changed, or it was "
                             "removed).",
        "corrections.col.id": "ID",
        "corrections.col.state": "State",
        "corrections.col.where": "Where",
        "corrections.col.wrong": "Was",
        "corrections.col.corrected": "Corrected to",
        "corrections.col.ground": "Ground",
        "corrections.col.decided": "Decided (UTC)",
        "corrections.state.applied": "applied",
        "corrections.state.undone": "undone",
        "corrections.state.outdated": "outdated",
        "corrections.where.archive": "Archive: {key}",
        "corrections.where.excerpt": "{source}, excerpt {index}",
        "corrections.deleted": "(entry deleted)",
        "corrections.refresh": "Refresh",
        "corrections.undo": "Undo Correction...",
        "corrections.undo.ask": "Undo this correction?\n\n{where}\n{corrected}\n\nThe text before it comes "
                                "back:\n{wrong}",
        "corrections.undone": "Undone: {id}",
        "corrections.failed": "The correction was not undone: {reason}",
        "corrections.select": "Select an applied correction first.",
        "corrections.loading": "Reading the corrections...",
        "corrections.unreadable": "The corrections cannot be read: {reason}",
        "corrections.empty": "No correction yet. Tell Ditto what is wrong; it proposes the change and you decide.",
        "sources.refresh": "Refresh",
        "sources.col.source": "Source",
        "sources.col.kind": "Kind",
        "sources.col.removed": "Hidden text left out",
        "sources.col.licence": "Licence",
        "sources.col.copyright": "Copyright notice",
        "sources.col.carried": "In a pack",
        "sources.col.why": "Why",
        "sources.loading": "Reading the knowledge base...",
        "sources.off": "The knowledge base is off. Switch it on in {path:act_ditto_settings} first.",
        "sources.unreadable": "The knowledge base cannot be read: {reason}",
        "sources.carried.full_text": "full text",
        "sources.carried.link_and_facts": "link and short facts",
        "sources.carried.not_exported": "not exported",
        # What was left out of outside text before it was stored (the words of knowledge_sources.REMOVED)
        "sources.removed.none": "none",
        "sources.removed.template": "template",
        "sources.removed.noscript": "noscript",
        "sources.removed.hidden_attribute": "hidden attribute",
        "sources.removed.aria_hidden": "aria-hidden",
        "sources.removed.display_none": "display:none",
        "sources.removed.visibility_hidden": "visibility:hidden",
        "sources.removed.font_size_zero": "font size 0",
        "sources.removed.opacity_zero": "opacity 0",
        "sources.removed.off_screen": "off-screen",
        "sources.removed.clipped": "clipped away",
        "sources.removed.same_colour": "text in its background colour",
        "sources.removed.invisible_characters": "invisible characters",
        "sources.removed.html_comments": "HTML comments",
        "sources.empty": "The knowledge base holds no source.",
        "sources.empty.kind": "The knowledge base holds no source of the kind {kind}.",
        "sources.totals": "{n} source(s): a knowledge pack would carry {full} with their full text and {facts} only as "
                          "their address and short facts.",
        # Tools > Community Hub: the new buttons
        "zoo.details": "Details...",
        "zoo.details.tip": "Licence, trust, installed folder, download address, size and sha256 of the selected pack, "
                           "and an installed recipe's recipe.yml",
        "zoo.verify_installed": "Check installed packs",
        "zoo.verify_installed.tip": "Checks every installed pack: revoked, changed since it was installed, licence "
                                    "files that do not match its pages",
        "zoo.verify_file": "Check a pack file...",
        "zoo.verify_file.tip": "Checks a pack file before you install or share it: format, hashes, validators and the "
                               "privacy scrub. Nothing is installed.",
        "zoo.export": "Export...",
        "zoo.refresh": "Refresh",
        "zoo.export.tip": "Export a target, a finished build (recipe) or your knowledge base as a scrubbed pack signed "
                          "with your key, plain for the community or encrypted for private sharing",
        "zoo.keys": "My public keys...",
        "zoo.keys.tip": "Your public keys, to give to people who send you encrypted packs or check your signed packs",
        "zoo.choose_first": "Choose a pack in the list first.",
        "zoo.uninstall": "Uninstall...",
        "zoo.uninstall.tip": "Uninstalls the selected installed pack: the exact list first (its folder, its import "
                             "notes, the excerpts only it holds), to the trash or for good; excerpts another pack "
                             "still holds stay",
        "zoo.uninstall.title": "Uninstall {kind} pack {id}",
        "zoo.uninstall.not_installed": "{id} is not installed; there is nothing to uninstall.",
        "zoo.uninstall.running": "Uninstalling {kind} {id}...",
        "zoo.details.loading": "Reading the details of {kind} {id}...",
        "zoo.details.title": "Pack details",
        "zoo.details.none": "{id} is neither in the cached index nor installed; Refresh downloads the index again.",
        "zoo.field.pack": "Pack",
        "zoo.field.licence": "Licence",
        "zoo.field.trust": "Trust",
        "zoo.field.installed": "Installed",
        "zoo.field.folder": "Installed folder",
        "zoo.field.download": "Download address",
        "zoo.field.size": "Size",
        "zoo.field.sha256": "sha256",
        "zoo.field.description": "Description",
        "zoo.field.belongs": "Belongs to",
        "zoo.value.belongs.none": "no topic or target named (made before topics: installs under its id)",
        "zoo.field.recipe": "recipe.yml",
        "zoo.value.pack": "{kind} {id} {version} by {author}",
        "zoo.value.unknown_licence": "licence unknown",
        "zoo.value.not_installed": "no",
        "zoo.value.revoked": "{trust} - revoked: {reason}",
        "zoo.value.bytes": "{size} bytes",
        "zoo.verify.checking": "Checking the installed packs...",
        "zoo.verify.title": "Installed community packs",
        "zoo.verify.col.kind": "Kind",
        "zoo.verify.col.id": "ID",
        "zoo.verify.col.version": "Version",
        "zoo.verify.col.folder": "Folder",
        "zoo.verify.col.result": "Result",
        "zoo.verify.ok": "OK ({trust})",
        "zoo.verify.ok_plain": "OK",
        "zoo.verify.summary": "{n} installed pack(s) checked: {bad} with problems. Nothing was changed.",
        "zoo.verify.none": "No community packs installed.",
        "zoo.verify_file.choose": "Check a pack file",
        "zoo.verify_file.checking": "Checking {name}...",
        "zoo.verify_file.ok": "{kind} {id} {version}: acceptable (format, hashes, validators and privacy scrub). "
                              "Nothing was installed.",
        "zoo.verify_file.bad": "{kind} {id} {version} would be rejected:\n{problems}\nNothing was installed.",
        "zoo.import.title": "Import a pack file",
        "zoo.import.intro": "A pack file someone gave you, or an encrypted pack (.lcfpack) sent to your key or "
                            "protected with a passphrase. Its summary is shown before anything is installed, and you "
                            "decide (\"No\" is the default).",
        "zoo.import.file": "Pack file:",
        "zoo.import.browse": "Choose file...",
        "zoo.import.passphrase": "Passphrase:",
        "zoo.import.passphrase.hint": "only for a pack protected with a passphrase; it is never stored or shown",
        "zoo.import.senders": "Only accept these senders:",
        "zoo.import.senders.choose": "Choose key files...",
        "zoo.import.senders.clear": "Clear",
        "zoo.import.senders.none": "any sender (the summary names the sender's key)",
        "zoo.import.ok": "Check and continue",
        "zoo.import.no_file": "Choose a pack file first.",
        "zoo.import.needs_passphrase": "This pack is protected with a passphrase: enter it.",
        "zoo.import.not_encrypted": "Only accept these senders applies only to encrypted packs (.lcfpack); this pack "
                                    "is not encrypted (its author signature is shown in the summary).",
        "zoo.import.checking": "Checking {name}...",
        "zoo.keyfile.not_text": "{file} is not a text file with public keys (My public keys... shows what one looks "
                                "like).",
        "zoo.keyfile.no_keys": "The key files contain no usable public key (My public keys... shows what one looks "
                               "like).",
        "zoo.keyfile.choose": "Choose key files",
        "zoo.keys.title": "My public keys",
        "zoo.keys.intro": "These are not secret: give them to people who send you encrypted packs (they choose this "
                          "file as a key file when they export) or who check your signed packs. Your private keys "
                          "stay in the encrypted secrets store and are never shown.",
        "zoo.keys.loading": "Reading your public keys...",
        "zoo.keys.copy": "Copy",
        "zoo.keys.save": "Save...",
        "zoo.keys.copied": "Copied to the clipboard.",
        "zoo.keys.saved": "Saved: {path}",
        "zoo.keys.not_saved": "Not saved: {reason}",
        "zoo.export.title": "Export a pack",
        "zoo.export.what": "What:",
        "zoo.export.kind.target": "A target (hardware module)",
        "zoo.export.kind.recipe": "A finished build (recipe)",
        "zoo.export.kind.knowledge": "My knowledge base",
        "zoo.export.kind.block": "A board bundle building block of my own",
        "zoo.export.block": "Block:",
        "zoo.export.no_blocks": "There is no block of your own to export yet; make one with New block... in "
                                 "{path:act_boards_bundle}.",
        "zoo.export.choose_block": "Choose a block first.",
        "zoo.export.target": "Target:",
        "zoo.export.no_targets": "There is no target folder to export.",
        "zoo.export.build": "Build:",
        "zoo.export.build.choose": "Choose build_info.json...",
        "zoo.export.build.none": "no build chosen",
        "zoo.export.build.title": "Choose the build_info.json of a finished build",
        "zoo.export.knowledge.note": "Your own pages of the knowledge base (not those of installed knowledge packs, "
                                     "not the framework's documents): each keeps its source address and licence, and "
                                     "a page goes in with its full text only where its licence allows it; the pack "
                                     "ships the licence texts and NOTICE they ask for. {path:act_knowledge_sources} "
                                     "shows what each page would carry.",
        "zoo.export.next": "Continue...",
        "zoo.export.choose_target": "Choose a target first.",
        "zoo.export.choose_build": "Choose the build_info.json of a finished build first.",
        "zoo.export.id": "Pack id:",
        "zoo.export.id.hint": "empty: knowledge-<today's date>",
        "zoo.export.encrypt": "Private sharing:",
        "zoo.export.encrypt.none": "No: a plain pack for the community",
        "zoo.export.encrypt.keys": "Encrypt to the keys in key files",
        "zoo.export.encrypt.passphrase": "Encrypt with a passphrase",
        "zoo.export.recipients": "Key files:",
        "zoo.export.recipients.choose": "Choose key files...",
        "zoo.export.recipients.none": "none chosen",
        "zoo.export.passphrase": "Passphrase:",
        "zoo.export.passphrase2": "Repeat:",
        "zoo.export.folder": "Folder:",
        "zoo.export.folder.choose": "Choose folder...",
        "zoo.export.folder.title": "Folder for the pack",
        "zoo.export.no_recipients": "Choose the key files of the people you share the pack with (they get them from "
                                    "My public keys... in their Community Hub).",
        "zoo.export.passphrase_empty": "Enter the passphrase twice.",
        "zoo.export.passphrase_differs": "The two passphrases differ.",
        "zoo.export.creating": "Creating the pack on this computer: scrubbing, signing and, for private sharing, "
                               "encrypting it...",
        "zoo.export.encrypted_no_pr": "This pack is encrypted for private sharing: give the file to the people it is "
                                      "meant for. It is not submitted to the community.",
        "zoo.export.accept": "Accept the proposed replacements",
        "zoo.export.accept.tip": "A target, recipe or block that holds data private to this computer (a path on a "
                                 "network drive, an internal domain, an SSH configuration line) stops the export with "
                                 "a proposed replacement for each place. Tick this to take them all; nothing private "
                                 "is ever kept in a pack.",
        "zoo.export.submit.title": "Open pull request",
        "zoo.export.submit.ask": "Submit this pack to the public community repository?",
        "zoo.export.submit.no": "Not submitted; the pack is ready at {path}.",
        "zoo.install.installing": "Installing {kind} {id}...",
        "zoo.install.snapshot": "The knowledge base was saved first as the snapshot {name} "
                                "({path:act_knowledge_snapshots} lists it).",
        "zoo.install.waiting": "Not imported into the knowledge base yet: {why}",
        "zoo.sort": "Sort loose knowledge...",
        "zoo.sort.tip": "Knowledge always belongs to a topic or a target: a loose knowledge file is never imported. "
                        "Sort it into a topic or target folder; it is checked like a knowledge pack first.",
        "zoo.sort.title": "Sort loose knowledge",
        "zoo.sort.intro": "These files lie loose in the knowledge folder and are not in the knowledge base. Choose one "
                          "and the topic or target it belongs to: it is checked like a knowledge pack (quarantine, its "
                          "pages, the licence files), you see the summary, and after your Yes it is moved into that "
                          "folder and imported (a snapshot of the knowledge base first).",
        "zoo.sort.none": "No loose knowledge file: every knowledge file belongs to a topic or a target.",
        "zoo.sort.check": "Check and sort...",
        "zoo.sort.choose_file": "Choose a file first.",
        "zoo.sort.checking": "Checking {name}...",
        "zoo.sort.done": "Sorted {name} into {folder}.",
        "knowledge.scope": "Belongs to:",
        "knowledge.scope.topic": "A topic",
        "knowledge.scope.target": "A target",
        "knowledge.scope.name": "Topic or target:",
        "knowledge.scope.topic.hint": "e.g. llama.cpp (a new name makes a new topic folder)",
        "knowledge.scope.missing": "Knowledge always belongs to a topic or a target: choose a target or name a topic.",
        "sources.col.topic": "Topic or target",
        "sources.topic": "Topic or target:",
        "sources.topic.hint": "all",
        "sources.topic.topic": "topic {name}",
        "sources.topic.target": "target {name}",
        "storage.reason.server": "The knowledge base uses the Qdrant server (setting qdrant_url), so the local storage "
                                 "is not converted while it is set.",
    },
    "de": {
        "storage.used.edge": "Die Wissensdatenbank liegt in Qdrant Edge in {folder}.",
        "storage.used.old": "Die Wissensdatenbank nutzt den Speicher früherer Versionen (den lokalen Modus von "
                            "qdrant-client) in {folder}.",
        "storage.used.server": "Die Wissensdatenbank nutzt einen Qdrant-Server (Einstellung qdrant_url); der lokale "
                               "Speicher wird nicht genutzt.",
        "storage.used.none": "Die Wissensdatenbank kann nicht geöffnet werden: {reason}",
        "storage.reason.engine_missing": "Qdrant Edge ist auf diesem Computer nicht verfügbar (das Paket "
                                         "qdrant-edge-py hat keinen Build für ihn, zum Beispiel Windows auf ARM), "
                                         "daher bleibt die Wissensdatenbank im älteren lokalen Speicher; es kann "
                                         "nichts umgewandelt werden.",
        "storage.reason.not_converted": "Sie wurde noch nicht in Qdrant Edge umgewandelt; das geschieht, wenn die "
                                        "Wissensdatenbank das nächste Mal geöffnet wird.",
        "storage.reason.edge_unavailable": "sie liegt in Qdrant Edge, aber Qdrant Edge kann auf diesem Computer nicht "
                                           "geladen werden (das Paket qdrant-edge-py fehlt oder ist beschädigt). Es "
                                           "wurde nichts geändert, und der Speicher früherer Versionen springt nicht "
                                           "ein: ihm fehlt, was seit der Umwandlung dazukam. Installiere die "
                                           "Abhängigkeiten des Frameworks erneut (der Installer, oder pip install "
                                           "--require-hashes --no-deps -r requirements.txt).",
        "storage.convert.offer": "[Jetzt umwandeln] wandelt sie jetzt um: Texte und Vektoren werden kopiert und "
                                 "geprüft, nichts wird neu eingebettet, und der alte Ordner bleibt.",
        "storage.converted": "Sie wurde am {when} aus dem Speicher früherer Versionen umgewandelt ({points} Auszüge; "
                             "Anzahl und Stichproben-Suchen wurden geprüft).",
        "storage.old.folder.kept": "Der alte Ordner {folder} ({size}) bleibt, bis du ihn löschst.",
        "storage.old.folder": "Alter Speicherordner: {folder} ({size}).",
        "storage.convert.now": "Jetzt umwandeln",
        "snapshots.next.no_room": "Der nächste Snapshot (etwa {size}) passt nicht: Deep Ingest, das Wiederherstellen "
                                  "eines Snapshots und der Import eines Wissenspakets werden abgelehnt, bis Platz "
                                  "ist.",
        "snapshots.next.tight": "Der nächste Snapshot (etwa {size}) passt noch, lässt aber wenig freien Platz.",
        "snapshots.next.step": "Schaffe zuerst Platz: lösche oder exportiere die Wissens-Snapshots, die du nicht mehr "
                               "brauchst ({path:act_knowledge_snapshots}), oder schaffe auf andere Weise Platz auf "
                               "dieser Festplatte. Es wird nichts von selbst gelöscht.",
        "storage.old.failed": "Die Wissensdatenbank nutzt noch den Speicher früherer Versionen: die Umwandlung in "
                              "Qdrant Edge ist fehlgeschlagen ({reason}). Sie funktioniert weiter. Ein neuer Versuch "
                              "läuft {retry}.",
        "storage.old.delete": "Alten Speicher löschen...",
        "knowledge.clear": "Wissensdatenbank leeren...",
        "knowledge.clear.title": "Die Wissensdatenbank leeren",
        "knowledge.clear.intro": "Jede Sammlung der Wissensdatenbank geht. Die aktive wird zuerst als Snapshot "
                                 "gesichert, also kann dieses Fenster sie zurückholen; Dittos Archiv bleibt.",
        "knowledge.clear.none": "Die Wissensdatenbank ist leer; es gibt nichts zu leeren.",
        "knowledge.clear.done": "Die Wissensdatenbank ist leer. Zuerst gesicherter Snapshot: {snapshot}.",
        "knowledge.clear.failed": "Die Wissensdatenbank wurde nicht geleert: {reason}",
        "storage.old.title": "Alter Speicher der Wissensdatenbank",
        "storage.old.none": "Es gibt keinen alten Speicherordner zum Löschen.",
        "storage.old.done.trash": "In den Papierkorb verschoben: der alte Speicher der Wissensdatenbank. Du kannst "
                                  "ihn aus dem Papierkorb wiederherstellen; sein Platz bleibt belegt, bis du den "
                                  "Papierkorb leerst.",
        "storage.old.done.permanent": "Gelöscht: der alte Speicher der Wissensdatenbank.",
        "storage.old.kept": "Behalten: der alte Speicher der Wissensdatenbank ({reason}).",
        "storage.retry.start": "beim nächsten Start, oder jetzt mit [Umwandlung erneut versuchen]",
        "storage.retry.person": "nur, wenn du es willst, weil er genauso scheitern würde: hier mit [Umwandlung erneut "
                                "versuchen]",
        "storage.convert": "Umwandlung erneut versuchen",
        "storage.converting": "Die Wissensdatenbank wird in Qdrant Edge umgewandelt: Texte und Vektoren werden "
                              "kopiert und geprüft. Bei einer großen Wissensdatenbank dauert das Minuten. Der alte "
                              "Speicher bleibt, wie er ist.",
        "storage.convert.done": "Die Wissensdatenbank wurde in Qdrant Edge umgewandelt ({points} Auszüge; Anzahl und "
                                "Stichproben-Suchen wurden geprüft). Der alte Ordner bleibt, bis du ihn löschst.",
        "storage.convert.failed": "Die Wissensdatenbank wurde nicht umgewandelt. Sie funktioniert weiter im Speicher "
                                  "früherer Versionen. Grund: {reason}",
        "storage.convert.off": "Die Wissensdatenbank ist aus. Schalte sie zuerst unter {path:act_ditto_settings} ein.",
        "store.name.qdrant-edge": "Qdrant Edge",
        "store.name.vault": "dem Markdown-Vault",
        "store.used": "Die Wissensdatenbank und Dittos Archiv liegen in {store} ({folder}).",
        "store.last": "Letzter Speicherwechsel: {when}, von {source} zu {target}; {points} Punkt(e) übernommen, "
                      "{checked} geprüft, {found} über ihren eigenen Text wiedergefunden.",
        "store.unused.kept": "Der ungenutzte Speicher bleibt, bis du ihn löschst: {folder}.",
        "store.unreadable": "{count} Datei(en) des Vaults können nicht gelesen werden; ihre Seiten fehlen in Suchen, "
                            "und nichts wird in sie geschrieben:",
        "store.unreadable.more": "und {count} weitere.",
        "store.switch": "Speicher wechseln...",
        "store.switch.title": "Speicher der Wissensdatenbank wechseln",
        "store.switch.question": "Zu {target} wechseln?",
        "store.switching": "Beide Speicher werden angesehen, oder alles wird übernommen und geprüft. Bei einer "
                           "großen Wissensdatenbank dauert das Minuten. Der genutzte Speicher bleibt, wie er ist, "
                           "bis die Prüfung bestanden ist.",
        "store.switch.done": "Die Wissensdatenbank und Dittos Archiv liegen jetzt in {target} ({points} Punkt(e) "
                             "übernommen und geprüft).",
        "store.switch.failed": "Der Speicher wurde nicht gewechselt: {reason}",
        "store.service": "Die Wissensdatenbank und Dittos Archiv liegen im Speicherdienst llmcf-store, in {store}; "
                         "deine Daten sind am {when} dorthin umgezogen. Ihre Snapshots werden hier vom Dienst "
                         "aufgelistet.",
        "store.service.old": "Die alte Kopie in deinem eigenen Ordner bleibt, wie sie ist, bis du sie löschst "
                             "([Alte Kopie löschen...]); das Umwandeln des alten Speichers und das Löschen eines "
                             "ungenutzten Speichers werden nach dem Umzug nicht angeboten.",
        "store.service.problem": "Die Snapshots in llmcf-store können nicht aufgelistet werden: {reason}",
        "move.button": "In llmcf-store umziehen...",
        "move.title": "Umzug in llmcf-store",
        "move.at_start": "Nach dem Update beim Start angeboten: Deine Wissensdatenbank kann jetzt in den Speicherdienst "
                         "llmcf-store umziehen. Schließt du dieses Fenster, ohne den Umzug zu starten, wird beim Start "
                         "nicht mehr gefragt; {path:btn_knowledge_move} bietet ihn jederzeit "
                         "an.",
        "move.intro": "Deine Wissensdatenbank und Dittos Archiv ({store}, {size} in deinem eigenen Ordner) ziehen in "
                      "den Speicherdienst llmcf-store um: Alles wird übergeben, dort gezählt und geprüft, und der "
                      "Dienst legt seinen ersten Snapshot an. Deine alte Kopie bleibt, wie sie ist, bis du sie "
                      "löschst.",
        "move.model": "Zuerst das Embedding-Modell des Dienstes herunterladen (etwa {gb} GB)",
        "move.model_needed": "Der Umzug braucht das Embedding-Modell des Dienstes: Hake zuerst seinen Download an.",
        "move.model.preparing": "Der Dienst lädt sein Embedding-Modell herunter...",
        "move.snapshots": "Snapshots in deinem eigenen Ordner: Wähle für jeden, ob er mit umzieht. Einer, den du "
                          "behältst, bleibt in deinem Ordner; du kannst ihn später umziehen oder löschen.",
        "move.way.keep": "In meinem Ordner behalten",
        "move.way.recompute": "Im Dienst neu berechnen",
        "move.way.as_is": "So übernehmen, wie er ist",
        "move.start": "Umzug starten",
        "move.start.snapshots": "Snapshots umziehen",
        "move.done": "Umgezogen: Deine Wissensdatenbank und Dittos Archiv liegen jetzt in llmcf-store ({points} "
                     "Punkt(e) geprüft; erster Snapshot {snapshot}).",
        "move.failed": "Es wurde nichts umgezogen: {reason}",
        "move.settings": "Die Obsidian-Einstellungen deines eigenen Vaults wurden mitgenommen ({files} Datei(en)).",
        "move.snapshot.done": "In llmcf-store umgezogen: {name} als {moved_as}; er bleibt in deinem eigenen Ordner, "
                              "bis du ihn löschst.",
        "move.snapshot.failed": "Nicht umgezogen: {name}: {reason}",
        "move.old_copy.offer": "Deine alte Kopie bleibt in deinem eigenen Ordner. [Alte Kopie löschen...] zeigt ihren "
                               "Löschplan, jetzt oder später unter {path:btn_knowledge_storage_delete_old}.",
        "move.at_start.several": "Nach dem Update beim Start angeboten: Was unten angehakt ist, kann jetzt in den "
                                 "Speicherdienst llmcf-store umziehen. Nach einem Umzug, den du hier nicht startest, "
                                 "wird beim Start nicht mehr gefragt; {path:btn_knowledge_move}, "
                                 "{path:btn_secrets_move} und {path:btn_logs_move} bieten sie jederzeit an.",
        "move.tick.knowledge": "Meine Wissensdatenbank umziehen",
        "move.tick.vault": "Meinen Tresor umziehen",
        "move.tick.records": "Meine Aufzeichnungen umziehen",
        "move.nothing_ticked": "Hake zuerst an, was umziehen soll.",
        "vault.move.button": "In llmcf-store umziehen...",
        "vault.move.at_start": "Nach dem Update beim Start angeboten: Dein Tresor kann jetzt in den Speicherdienst "
                               "llmcf-store umziehen. Schließt du dieses Fenster, ohne den Umzug zu starten, wird beim "
                               "Start nicht mehr gefragt; {path:btn_secrets_move} bietet ihn jederzeit an.",
        "vault.move.intro": "Dein Tresor ({n} Geheimnis(se) in {file}) zieht in den Speicherdienst llmcf-store um: Jedes "
                            "Geheimnis wird mit den Hosts übergeben, an die es gesendet werden darf, dort geschrieben "
                            "und zurückgelesen. Danach liest kein Programm deines Kontos einen Wert zurück; der Dienst "
                            "benutzt deine Schlüssel selbst. Dein alter Tresor bleibt, wie er ist, bis du ihn löschst.",
        "vault.move.done": "Umgezogen: Dein Tresor liegt jetzt in llmcf-store ({n} Geheimnis(se) geprüft).",
        "vault.move.failed": "Dein Tresor ist nicht umgezogen: {reason}",
        "vault.move.old.offer": "Dein alter Tresor bleibt in deinem eigenen Ordner. [Alten Tresor löschen...] zeigt "
                                "seinen Löschplan, jetzt oder später unter {path:btn_secrets_delete_old}.",
        "old.vault.delete": "Alten Tresor löschen...",
        "old.vault.title": "Dein alter Tresor",
        "old.vault.none": "In deinem eigenen Ordner gibt es keinen alten Tresor (er ist schon gelöscht).",
        "old.copy.delete": "Alte Kopie löschen...",
        "old.copy.title": "Die alte Kopie deiner Wissensdatenbank",
        "old.copy.none": "Es gibt keine alte Kopie deiner Wissensdatenbank in deinem eigenen Ordner (sie ist schon "
                         "gelöscht).",
        "old.copy.kept": "Behalten: {name} ({reason})",
        "old.snapshots.intro": "Noch in deinem eigenen Ordner ({n}, {size}), beim Umzug behalten: Hake sie an, um sie "
                               "in llmcf-store umzuziehen oder zu löschen.",
        "old.snapshots.move": "Angehakte in llmcf-store umziehen...",
        "old.snapshots.delete": "Angehakte alte Snapshots löschen...",
        "old.snapshots.way": "Wie sollen die angehakten Snapshots in llmcf-store umziehen?",
        "store.plan.from_to": "Von {source} zu {target}.",
        "store.plan.taken": "Übernommen werden: {excerpts} Auszug/Auszüge der Wissensdatenbank und {entries} "
                            "Archiveintrag/-einträge.",
        "store.plan.replaced": "In {target} liegen noch {points} Punkt(e) von früher; sie werden durch die "
                               "übernommenen ersetzt.",
        "store.plan.fetch": "Jeder Punkt wird mit {model} eingebettet; das Modell wird zuerst geladen (etwa {size}).",
        "store.plan.local": "Jeder Punkt wird mit {model} eingebettet; es liegt auf diesem Computer.",
        "store.plan.edge": "Qdrant Edge sucht nach Bedeutung und nach Wörtern.",
        "store.plan.vault": "Der Vault sucht nur nach Wörtern: eine Frage mit anderen Wörtern als die Seite findet "
                            "weniger als mit Qdrant Edge. Es wird kein Modell genutzt, und Obsidian oder jeder Editor "
                            "kann ihn lesen.",
        "store.plan.private": "Private Seiten liegen unter knowledge/private/; ein Vault, den du synchronisierst "
                              "(Obsidian Sync, ein Cloud-Ordner), nimmt sie mit.",
        "store.plan.kept": "Was in {source} liegt, bleibt, wie es ist, bis du es löschst (Ungenutzten Speicher "
                           "löschen...).",
        "store.unused.delete": "Ungenutzten Speicher löschen...",
        "store.unused.title": "Ungenutzter Speicher der Wissensdatenbank",
        "store.unused.none": "Es gibt keinen ungenutzten Speicher zum Löschen.",
        "store.unused.done.trash": "In den Papierkorb verschoben: der ungenutzte Speicher der Wissensdatenbank. Du "
                                   "kannst ihn aus dem Papierkorb wiederherstellen; sein Platz bleibt belegt, bis du "
                                   "den Papierkorb leerst.",
        "store.unused.done.permanent": "Gelöscht: der ungenutzte Speicher der Wissensdatenbank.",
        "store.unused.kept.reason": "Behalten: der ungenutzte Speicher der Wissensdatenbank ({reason}).",
        # Tools > Knowledge Sources...
        "knowledge.menu.sources": "Wissensquellen...",
        "sources.title": "Wissensquellen",
        "sources.intro": "Jede Quelle der Wissensdatenbank mit der Lizenz und dem Urheberrechtsvermerk, die sie "
                         "zeigt, und was ein Wissenspaket von ihr mitnehmen würde: ihren vollen Text (ihre Lizenz "
                         "erlaubt die Weitergabe), nur ihre Adresse und kurze Fakten, oder nichts (eine Seite eines "
                         "installierten Pakets, die eigenen Dokumente des Frameworks), und warum. Hier wird nichts "
                         "geändert.",
        "sources.kind": "Art:",
        "sources.filter.any": "Jede Art",
        "sources.filter.web": "Webseiten",
        "sources.filter.pack": "Seiten aus Wissenspaketen",
        "sources.filter.docs": "Dokumente des Frameworks",
        "sources.filter.other": "Sonstige",
        "sources.filter.private": "Private Seiten",
        "sources.private.add": "Gespeicherte Seite hinzufügen ...",
        "sources.private.remove": "Private Seite entfernen ...",
        "sources.private.address": "Adresse der Seite (optional)",
        "sources.private.address.hint": "https://... woher die gespeicherte Datei stammt",
        "sources.private.pick": "Gespeicherte Seite wählen",
        "sources.private.filter": "Gespeicherte Seiten (*.pdf *.html *.htm *.xhtml)",
        "sources.private.drop": "Eine Seite, die sich nicht crawlen ließ, wird als Link gegeben. Sie als PDF oder als HTML "
                                "speichern und die Datei auf dieses Fenster ziehen oder mit dem Knopf wählen: Sie wird "
                                "eine private Seite, als privat markiert, auf diesem Computer behalten und nie geteilt.",
        "sources.private.added": "Als private Seite hinzugefügt: {source}",
        "sources.private.failed": "Die Datei wurde nicht hinzugefügt: {reason}",
        "sources.private.select": "Zuerst eine private Seite auswählen.",
        "sources.private.remove.ask": "Diese private Seite aus der Wissensbasis entfernen?\n\n{source}\n\nDie "
                                      "gespeicherte Datei bleibt unberührt.",
        "sources.private.removed": "Entfernt: {source}",
        "corrections.title": "Korrekturen",
        "corrections.intro": "Um zu ändern, was gespeichert ist, sag Ditto, was falsch ist: Es schlägt die Korrektur "
                             "vor, und du entscheidest. Die Korrekturen, die du angenommen hast, die neueste zuerst. "
                             "Ein Auszug behält die Worte seiner Quelle neben der Korrektur und wird überall, wo er "
                             "gelesen wird, als deine Korrektur gezeigt. Veraltet: Der Auszug trägt sie nicht mehr "
                             "(der Text seiner Quelle hat sich geändert, oder er wurde entfernt).",
        "corrections.col.id": "ID",
        "corrections.col.state": "Stand",
        "corrections.col.where": "Wo",
        "corrections.col.wrong": "War",
        "corrections.col.corrected": "Korrigiert zu",
        "corrections.col.ground": "Begründung",
        "corrections.col.decided": "Entschieden (UTC)",
        "corrections.state.applied": "angewendet",
        "corrections.state.undone": "rückgängig gemacht",
        "corrections.state.outdated": "veraltet",
        "corrections.where.archive": "Archiv: {key}",
        "corrections.where.excerpt": "{source}, Auszug {index}",
        "corrections.deleted": "(Eintrag gelöscht)",
        "corrections.refresh": "Aktualisieren",
        "corrections.undo": "Korrektur rückgängig machen ...",
        "corrections.undo.ask": "Diese Korrektur rückgängig machen?\n\n{where}\n{corrected}\n\nDer Text davor "
                                "kommt zurück:\n{wrong}",
        "corrections.undone": "Rückgängig gemacht: {id}",
        "corrections.failed": "Die Korrektur wurde nicht rückgängig gemacht: {reason}",
        "corrections.select": "Wähle zuerst eine angewendete Korrektur.",
        "corrections.loading": "Die Korrekturen werden gelesen ...",
        "corrections.unreadable": "Die Korrekturen können nicht gelesen werden: {reason}",
        "corrections.empty": "Noch keine Korrektur. Sag Ditto, was falsch ist; es schlägt die Änderung vor, und du "
                             "entscheidest.",
        "sources.refresh": "Aktualisieren",
        "sources.col.source": "Quelle",
        "sources.col.kind": "Art",
        "sources.col.removed": "Ausgelassener versteckter Text",
        "sources.col.licence": "Lizenz",
        "sources.col.copyright": "Urheberrechtsvermerk",
        "sources.col.carried": "Im Paket",
        "sources.col.why": "Warum",
        "sources.loading": "Die Wissensdatenbank wird gelesen...",
        "sources.off": "Die Wissensdatenbank ist aus. Schalte sie zuerst unter {path:act_ditto_settings} ein.",
        "sources.unreadable": "Die Wissensdatenbank kann nicht gelesen werden: {reason}",
        "sources.carried.full_text": "voller Text",
        "sources.carried.link_and_facts": "Link und kurze Fakten",
        "sources.carried.not_exported": "nicht exportiert",
        # Was vor dem Speichern aus Text von außen ausgelassen wurde (die Wörter von knowledge_sources.REMOVED)
        "sources.removed.none": "nichts",
        "sources.removed.template": "template",
        "sources.removed.noscript": "noscript",
        "sources.removed.hidden_attribute": "Attribut hidden",
        "sources.removed.aria_hidden": "aria-hidden",
        "sources.removed.display_none": "display:none",
        "sources.removed.visibility_hidden": "visibility:hidden",
        "sources.removed.font_size_zero": "Schriftgröße 0",
        "sources.removed.opacity_zero": "Deckkraft 0",
        "sources.removed.off_screen": "außerhalb des Bildschirms",
        "sources.removed.clipped": "weggeschnitten",
        "sources.removed.same_colour": "Text in seiner Hintergrundfarbe",
        "sources.removed.invisible_characters": "unsichtbare Zeichen",
        "sources.removed.html_comments": "HTML-Kommentare",
        "sources.empty": "Die Wissensdatenbank enthält keine Quelle.",
        "sources.empty.kind": "Die Wissensdatenbank enthält keine Quelle der Art {kind}.",
        "sources.totals": "{n} Quelle(n): ein Wissenspaket würde {full} mit ihrem vollen Text und {facts} nur als ihre "
                          "Adresse und kurze Fakten mitnehmen.",
        # Tools > Community Hub: die neuen Schaltflächen
        "zoo.details": "Details...",
        "zoo.details.tip": "Lizenz, Vertrauen, installierter Ordner, Download-Adresse, Größe und sha256 des gewählten "
                           "Pakets, und die recipe.yml eines installierten Rezepts",
        "zoo.verify_installed": "Installierte Pakete prüfen",
        "zoo.verify_installed.tip": "Prüft jedes installierte Paket: zurückgezogen, seit der Installation verändert, "
                                    "Lizenzdateien, die nicht zu seinen Seiten passen",
        "zoo.verify_file": "Paketdatei prüfen...",
        "zoo.verify_file.tip": "Prüft eine Paketdatei, bevor du sie installierst oder weitergibst: Format, Prüfsummen, "
                               "Validatoren und die Datenschutz-Bereinigung. Es wird nichts installiert.",
        "zoo.export": "Exportieren...",
        "zoo.refresh": "Aktualisieren",
        "zoo.export.tip": "Ein Target, einen fertigen Build (Rezept) oder deine Wissensdatenbank als bereinigtes, mit "
                          "deinem Schlüssel signiertes Paket exportieren, offen für die Community oder verschlüsselt "
                          "zum privaten Teilen",
        "zoo.keys": "Meine öffentlichen Schlüssel...",
        "zoo.keys.tip": "Deine öffentlichen Schlüssel, für Leute, die dir verschlüsselte Pakete schicken oder deine "
                        "signierten Pakete prüfen",
        "zoo.choose_first": "Wähle zuerst ein Paket in der Liste.",
        "zoo.uninstall": "Deinstallieren...",
        "zoo.uninstall.tip": "Deinstalliert das gewählte installierte Paket: zuerst die genaue Liste (sein Ordner, "
                             "seine Import-Notizen, die Auszüge, die nur es hält), in den Papierkorb oder endgültig; "
                             "Auszüge, die ein anderes Paket noch hält, bleiben",
        "zoo.uninstall.title": "{kind}-Paket {id} deinstallieren",
        "zoo.uninstall.not_installed": "{id} ist nicht installiert; es gibt nichts zu deinstallieren.",
        "zoo.uninstall.running": "{kind} {id} wird deinstalliert...",
        "zoo.details.loading": "Die Details von {kind} {id} werden gelesen...",
        "zoo.details.title": "Paket-Details",
        "zoo.details.none": "{id} ist weder im zwischengespeicherten Index noch installiert; Refresh lädt den Index "
                            "neu.",
        "zoo.field.pack": "Paket",
        "zoo.field.licence": "Lizenz",
        "zoo.field.trust": "Vertrauen",
        "zoo.field.installed": "Installiert",
        "zoo.field.folder": "Installierter Ordner",
        "zoo.field.download": "Download-Adresse",
        "zoo.field.size": "Größe",
        "zoo.field.sha256": "sha256",
        "zoo.field.description": "Beschreibung",
        "zoo.field.belongs": "Gehört zu",
        "zoo.value.belongs.none": "kein Thema oder Target genannt (vor den Themen erstellt: wird unter seiner ID "
                                  "installiert)",
        "zoo.field.recipe": "recipe.yml",
        "zoo.value.pack": "{kind} {id} {version} von {author}",
        "zoo.value.unknown_licence": "Lizenz unbekannt",
        "zoo.value.not_installed": "nein",
        "zoo.value.revoked": "{trust} - zurückgezogen: {reason}",
        "zoo.value.bytes": "{size} Bytes",
        "zoo.verify.checking": "Die installierten Pakete werden geprüft...",
        "zoo.verify.title": "Installierte Community-Pakete",
        "zoo.verify.col.kind": "Art",
        "zoo.verify.col.id": "ID",
        "zoo.verify.col.version": "Version",
        "zoo.verify.col.folder": "Ordner",
        "zoo.verify.col.result": "Ergebnis",
        "zoo.verify.ok": "OK ({trust})",
        "zoo.verify.ok_plain": "OK",
        "zoo.verify.summary": "{n} installierte(s) Paket(e) geprüft: {bad} mit Problemen. Es wurde nichts geändert.",
        "zoo.verify.none": "Keine Community-Pakete installiert.",
        "zoo.verify_file.choose": "Paketdatei prüfen",
        "zoo.verify_file.checking": "{name} wird geprüft...",
        "zoo.verify_file.ok": "{kind} {id} {version}: annehmbar (Format, Prüfsummen, Validatoren und "
                              "Datenschutz-Bereinigung). Es wurde nichts installiert.",
        "zoo.verify_file.bad": "{kind} {id} {version} würde abgelehnt:\n{problems}\nEs wurde nichts installiert.",
        "zoo.import.title": "Paketdatei importieren",
        "zoo.import.intro": "Eine Paketdatei, die dir jemand gegeben hat, oder ein verschlüsseltes Paket (.lcfpack), "
                            "das an deinen Schlüssel geschickt oder mit einer Passphrase geschützt wurde. Seine "
                            "Zusammenfassung wird gezeigt, bevor etwas installiert wird, und du entscheidest („Nein“ "
                            "ist die Vorgabe).",
        "zoo.import.file": "Paketdatei:",
        "zoo.import.browse": "Datei wählen...",
        "zoo.import.passphrase": "Passphrase:",
        "zoo.import.passphrase.hint": "nur für ein mit Passphrase geschütztes Paket; sie wird nie gespeichert oder "
                                      "angezeigt",
        "zoo.import.senders": "Nur diese Absender annehmen:",
        "zoo.import.senders.choose": "Schlüsseldateien wählen...",
        "zoo.import.senders.clear": "Leeren",
        "zoo.import.senders.none": "jeder Absender (die Zusammenfassung nennt den Schlüssel des Absenders)",
        "zoo.import.ok": "Prüfen und weiter",
        "zoo.import.no_file": "Wähle zuerst eine Paketdatei.",
        "zoo.import.needs_passphrase": "Dieses Paket ist mit einer Passphrase geschützt: gib sie ein.",
        "zoo.import.not_encrypted": "„Nur diese Absender annehmen“ gilt nur für verschlüsselte Pakete (.lcfpack); "
                                    "dieses Paket ist nicht verschlüsselt (seine Autoren-Signatur steht in der "
                                    "Zusammenfassung).",
        "zoo.import.checking": "{name} wird geprüft...",
        "zoo.keyfile.not_text": "{file} ist keine Textdatei mit öffentlichen Schlüsseln (Meine öffentlichen "
                                "Schlüssel... zeigt, wie eine aussieht).",
        "zoo.keyfile.no_keys": "Die Schlüsseldateien enthalten keinen brauchbaren öffentlichen Schlüssel (Meine "
                               "öffentlichen Schlüssel... zeigt, wie einer aussieht).",
        "zoo.keyfile.choose": "Schlüsseldateien wählen",
        "zoo.keys.title": "Meine öffentlichen Schlüssel",
        "zoo.keys.intro": "Diese sind nicht geheim: gib sie Leuten, die dir verschlüsselte Pakete schicken (sie wählen "
                          "diese Datei beim Export als Schlüsseldatei) oder deine signierten Pakete prüfen. Deine "
                          "privaten Schlüssel bleiben im verschlüsselten Geheimnisspeicher und werden nie angezeigt.",
        "zoo.keys.loading": "Deine öffentlichen Schlüssel werden gelesen...",
        "zoo.keys.copy": "Kopieren",
        "zoo.keys.save": "Speichern...",
        "zoo.keys.copied": "In die Zwischenablage kopiert.",
        "zoo.keys.saved": "Gespeichert: {path}",
        "zoo.keys.not_saved": "Nicht gespeichert: {reason}",
        "zoo.export.title": "Ein Paket exportieren",
        "zoo.export.what": "Was:",
        "zoo.export.kind.target": "Ein Target (Hardware-Modul)",
        "zoo.export.kind.recipe": "Ein fertiger Build (Rezept)",
        "zoo.export.kind.knowledge": "Meine Wissensdatenbank",
        "zoo.export.kind.block": "Ein eigener Baustein für das Board-Bundle",
        "zoo.export.block": "Baustein:",
        "zoo.export.no_blocks": "Es gibt noch keinen eigenen Baustein zum Exportieren; lege einen mit Neuer "
                                 "Baustein... in {path:act_boards_bundle} an.",
        "zoo.export.choose_block": "Wähle zuerst einen Baustein.",
        "zoo.export.target": "Target:",
        "zoo.export.no_targets": "Es gibt keinen Target-Ordner zum Exportieren.",
        "zoo.export.build": "Build:",
        "zoo.export.build.choose": "build_info.json wählen...",
        "zoo.export.build.none": "kein Build gewählt",
        "zoo.export.build.title": "Die build_info.json eines fertigen Builds wählen",
        "zoo.export.knowledge.note": "Deine eigenen Seiten der Wissensdatenbank (nicht die installierter "
                                     "Wissenspakete, nicht die Dokumente des Frameworks): jede behält ihre "
                                     "Quelladresse und Lizenz, und eine Seite kommt nur dort mit vollem Text hinein, "
                                     "wo ihre Lizenz es erlaubt; das Paket liefert die Lizenztexte und die NOTICE "
                                     "mit, die sie verlangen. {path:act_knowledge_sources} zeigt, was jede Seite "
                                     "mitnehmen würde.",
        "zoo.export.next": "Weiter...",
        "zoo.export.choose_target": "Wähle zuerst ein Target.",
        "zoo.export.choose_build": "Wähle zuerst die build_info.json eines fertigen Builds.",
        "zoo.export.id": "Paket-ID:",
        "zoo.export.id.hint": "leer: knowledge-<heutiges Datum>",
        "zoo.export.encrypt": "Privat teilen:",
        "zoo.export.encrypt.none": "Nein: ein offenes Paket für die Community",
        "zoo.export.encrypt.keys": "An die Schlüssel in Schlüsseldateien verschlüsseln",
        "zoo.export.encrypt.passphrase": "Mit einer Passphrase verschlüsseln",
        "zoo.export.recipients": "Schlüsseldateien:",
        "zoo.export.recipients.choose": "Schlüsseldateien wählen...",
        "zoo.export.recipients.none": "keine gewählt",
        "zoo.export.passphrase": "Passphrase:",
        "zoo.export.passphrase2": "Wiederholen:",
        "zoo.export.folder": "Ordner:",
        "zoo.export.folder.choose": "Ordner wählen...",
        "zoo.export.folder.title": "Ordner für das Paket",
        "zoo.export.no_recipients": "Wähle die Schlüsseldateien der Leute, mit denen du das Paket teilst (sie "
                                    "bekommen sie über Meine öffentlichen Schlüssel... in ihrem Community Hub).",
        "zoo.export.passphrase_empty": "Gib die Passphrase zweimal ein.",
        "zoo.export.passphrase_differs": "Die beiden Passphrasen sind verschieden.",
        "zoo.export.creating": "Das Paket wird auf diesem Computer erstellt: bereinigt, signiert und, zum privaten "
                               "Teilen, verschlüsselt...",
        "zoo.export.encrypted_no_pr": "Dieses Paket ist zum privaten Teilen verschlüsselt: gib die Datei den Leuten, "
                                      "für die sie bestimmt ist. Es wird nicht bei der Community eingereicht.",
        "zoo.export.accept": "Die vorgeschlagenen Ersetzungen annehmen",
        "zoo.export.accept.tip": "Ein Target, Rezept oder Block mit Daten, die nur zu diesem Computer gehören (ein "
                                 "Pfad auf einem Netzlaufwerk, eine interne Domain, eine Zeile einer "
                                 "SSH-Konfiguration), hält den Export mit einem Ersetzungsvorschlag je Stelle an. "
                                 "Das Häkchen nimmt alle an; nichts Privates bleibt je in einem Paket.",
        "zoo.export.submit.title": "Pull Request öffnen",
        "zoo.export.submit.ask": "Dieses Paket beim öffentlichen Community-Repository einreichen?",
        "zoo.export.submit.no": "Nicht eingereicht; das Paket liegt bereit unter {path}.",
        "zoo.install.installing": "{kind} {id} wird installiert...",
        "zoo.install.snapshot": "Die Wissensdatenbank wurde zuerst als Snapshot {name} gesichert "
                                "({path:act_knowledge_snapshots} listet ihn).",
        "zoo.install.waiting": "Noch nicht in die Wissensdatenbank importiert: {why}",
        "zoo.sort": "Lose Wissensdateien einsortieren...",
        "zoo.sort.tip": "Wissen gehört immer zu einem Thema oder einem Target: eine lose Wissensdatei wird nie "
                        "importiert. Sortiere sie in einen Themen- oder Target-Ordner; vorher wird sie wie ein "
                        "Wissenspaket geprüft.",
        "zoo.sort.title": "Lose Wissensdateien einsortieren",
        "zoo.sort.intro": "Diese Dateien liegen lose im Wissensordner und sind nicht in der Wissensdatenbank. Wähle "
                          "eine und das Thema oder Target, zu dem sie gehört: sie wird wie ein Wissenspaket geprüft "
                          "(Quarantäne, ihre Seiten, die Lizenzdateien), du siehst die Zusammenfassung, und nach "
                          "deinem Ja wird sie in diesen Ordner verschoben und importiert (vorher ein Snapshot der "
                          "Wissensdatenbank).",
        "zoo.sort.none": "Keine lose Wissensdatei: jede Wissensdatei gehört zu einem Thema oder einem Target.",
        "zoo.sort.check": "Prüfen und einsortieren...",
        "zoo.sort.choose_file": "Wähle zuerst eine Datei.",
        "zoo.sort.checking": "{name} wird geprüft...",
        "zoo.sort.done": "{name} wurde in {folder} einsortiert.",
        "knowledge.scope": "Gehört zu:",
        "knowledge.scope.topic": "Einem Thema",
        "knowledge.scope.target": "Einem Target",
        "knowledge.scope.name": "Thema oder Target:",
        "knowledge.scope.topic.hint": "z. B. llama.cpp (ein neuer Name legt einen neuen Themenordner an)",
        "knowledge.scope.missing": "Wissen gehört immer zu einem Thema oder einem Target: wähle ein Target oder "
                                   "nenne ein Thema.",
        "sources.col.topic": "Thema oder Target",
        "sources.topic": "Thema oder Target:",
        "sources.topic.hint": "alle",
        "sources.topic.topic": "Thema {name}",
        "sources.topic.target": "Target {name}",
        "storage.reason.server": "Die Wissensdatenbank nutzt den Qdrant-Server (Einstellung qdrant_url), daher wird "
                                 "der lokale Speicher nicht umgewandelt, solange sie gesetzt ist.",
    },
}
