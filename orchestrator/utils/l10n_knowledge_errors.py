#!/usr/bin/env python3
"""
What the knowledge base says when something does not work, in English and German: its storage and models, its snapshots,
corrections and the change of store, a crawl, Ditto's archive, a deletion and the trash (orchestrator/rag/ and
orchestrator/Core/). Sentences of utils/said.py: a window reads them in its own language, the command line and the log
in English.
"""

TEXTS = {
    "en": {
        "kb.embed.unknown": (
            "Unknown embedding model '{model}'. Use one of {known} or a model listed by "
            "fastembed.TextEmbedding.list_supported_models()."),
        "kb.embed.count": "{model} returned {got} vectors for {expected} texts.",
        "kb.embed.shape": "{model} returned a vector of shape {shape}, expected ({dim},).",
        "kb.embed.nan": "{model} returned a vector with NaN or infinite values.",
        "kb.embed.package": "Local embeddings need the 'fastembed' package.",
        "kb.embed.load": "Could not load the {kind} {model}: {why}",
        "kb.embed.offline": (
            "The {kind} {model} is not in {folder} and offline mode is on. Turn offline mode off once to download "
            "it (about {size} GB)."),
        "kb.rerank.unknown": (
            "Unknown reranker '{model}'. Use auto, off, one of {known} or a model listed by "
            "fastembed.TextCrossEncoder.list_supported_models()."),
        "kb.rerank.scores": "{model} returned unusable rerank scores.",
        "kb.rerank.failed": "The reranking model {model} failed: {why}",
        "kb.convert.count": "The converted collection {name} holds {count} points, the old one {expected}.",
        "kb.convert.half": (
            "The half-built copy of an earlier conversion could not be removed (a file in it is still open); the "
            "old store stays in use."),
        "kb.old.person": "Only the person deletes the old knowledge base storage, in the GUI or at a terminal.",
        "kb.del.no_trash": "The trash is not available; nothing was deleted.",
        "kb.del.no_audit": "The audit log is not available, so nothing was deleted.",
        "kb.del.unrecorded": "The audit log cannot record the deletion; nothing was deleted.",
        "kb.convert.package":
            "Reading the old knowledge base storage needs the package qdrant-client, which is not installed.",
        "kb.convert.foreign": (
            "The old collection {name} has no '{vector}' vector; it was not made by this framework and cannot be "
            "converted."),
        "kb.convert.point":
            "The converted collection {name} does not hold point {point} exactly as the old store does.",
        "kb.convert.search":
            "A search in the converted collection {name} did not give the same results as in the old store.",
        "kb.convert.keywords":
            "A keyword search in the converted collection {name} did not give the same results as in the old store.",
        "kb.convert.engine": "The Qdrant Edge engine (package qdrant-edge-py) is not installed.",
        "kb.convert.failed": "Converting the knowledge base failed: {kind}: {why}",
        "kb.old.busy":
            "The knowledge base is in use by another framework process; nothing was deleted. Try again shortly.",
        "kb.convert.busy": (
            "The old knowledge base storage is in use by another program (an older framework version?); the "
            "conversion is tried again on the next start."),
        "kb.convert.no_vector": "A point of the old collection {name} has no vector.",
        "kb.convert.there": "The Qdrant Edge storage already holds {name}.",
        "kb.not_folder": "not a plain folder",
        "kb.switch.setting": "The setting {setting} cannot be set to {store}.",
        "kb.switch.space": (
            "Not enough disk space for the change of store: it needs about {need} beside the store in use and "
            "{reserve} left free, {free} are free. Nothing was changed."),
        "kb.switch.person": "Only the person deletes the store not in use, in the GUI or at a terminal.",
        "kb.switch.unknown": "{store} is no store of the knowledge base (qdrant-edge or vault).",
        "kb.switch.there":
            "The knowledge base has a store here already; a change of store takes everything over and checks it.",
        "kb.switch.unsaved": "The setting could not be saved to config.yml.",
        "kb.switch.unsaved_stays": "The setting could not be saved to config.yml; {store} stays in use.",
        "kb.switch.busy": "The store is in use by another framework process; nothing was deleted.",
        "kb.switch.count": "{store} holds {count} points of {name}, not {wanted}.",
        "kb.switch.failed": "The change to {store} failed: {why}. {old} stays in use.",
        "kb.switch.broke": "The change to {store} failed ({kind}: {why}). {old} stays in use.",
        "kb.switch.point": "The point {point} of {name} was not taken over as it was.",
        "kb.switch.found": "The point {point} of {name} is not found again by its own text in {store}.",
        "kb.coll.no_vector": (
            "Collection {name} has no '{vector}' vector, so it was not created by this framework version. Clear "
            "the knowledge base to rebuild it."),
        "kb.coll.no_sparse":
            "Collection {name} lacks the BM25 sparse vector with IDF. Clear the knowledge base to rebuild it.",
        "kb.coll.open": (
            "The stored vectors of {name} could not be deleted (a file in their folder is still open, for example "
            "by another program). Close it and try again."),
        "kb.coll.name": "'{name}' is not a collection name of this framework.",
        "kb.coll.exists": "Collection {name} exists already.",
        "kb.coll.none": "Collection {name} does not exist.",
        "kb.busy": (
            "The knowledge base storage {folder} is in use by another framework process (GUI, CLI or MCP server). "
            "Try again shortly."),
        "kb.vault.foreign": "it is not a file of the framework's vault (its first lines)",
        "kb.vault.last": "the last fields have no text",
        "kb.vault.block": "a block opened in line {line} is not closed",
        "kb.vault.follow": "the fields in line {line} follow fields without their text",
        "kb.vault.no_id": "the fields in line {line} have no id",
        "kb.vault.no_fields": "the text in line {line} has no fields before it",
        "kb.vault.none": "The vault holds no collection {name}.",
        "kb.vault.words": "The vault searches by words: it holds no vectors of an embedding model.",
        "kb.vault.unread": (
            "The vault file {file} cannot be read ({why}), so nothing is written into it. Repair or move it, then "
            "try again."),
        "kb.vault.left": (
            "The vault's folder {folder} could not be removed completely ({count} file(s) left); close the program "
            "that holds them and try again."),
        "kb.coll.dim": (
            "Collection {name} stores {there}-dimensional vectors, but {model} produces {dim}. Choose the model "
            "the knowledge base was built with or clear it."),
        "kb.coll.model": "Collection {name} was built with {there}, not {model}.",
        "kb.snap.foreign": "{name} is not a knowledge base snapshot.",
        "kb.snap.newer": (
            "{name} was written by a newer framework version (snapshot format {format}); update the framework to "
            "restore it."),
        "kb.snap.vault": (
            "{name} is a snapshot of the Markdown vault and holds no vectors; it restores into the vault only. "
            "Change the store to take its points over into Qdrant Edge."),
        "kb.snap.no_vector": "{name} contains a point without its vector.",
        "kb.snap.dim": "{name} contains a vector of the wrong dimension.",
        "kb.snap.sparse": "{name} contains a broken keyword vector.",
        "kb.snap.model": "{name} was made with {there}, the active model is {model}.",
        "kb.snap.point": "{name} contains a broken point.",
        "kb.snap.collection": "{name} holds the collection {there}, not {here}.",
        "kb.url.form": "qdrant_url must be an http(s) URL such as https://qdrant.example:6333.",
        "kb.url.credentials":
            "qdrant_url must not contain credentials; store the API key as the secret 'qdrant_api_key'.",
        "kb.url.listen": "qdrant_url must name the server, not the listen address 0.0.0.0 / ::.",
        "kb.url.port": "qdrant_url has an invalid port.",
        "kb.url.key": (
            "The Qdrant server at {host} needs an API key: store it as the secret 'qdrant_api_key'. Only a server "
            "on this machine is used without one."),
        "kb.url.https": "Use https for the Qdrant server at {host}, so the API key is not sent in clear text.",
        "kb.fix.words": "A correction needs the wrong words and other, corrected words.",
        "kb.clear.person": "Only the person empties the knowledge base, in the GUI or at a terminal.",
        "kb.clear.no_audit": "The audit log is not available, so the knowledge base was not emptied.",
        "kb.clear.unrecorded": "The audit log cannot record the emptying; the knowledge base was not emptied.",
        "kb.fix.gone": "The excerpt is not in the knowledge base any more.",
        "kb.fix.there": "The excerpt carries a correction already ({id}); undo it first.",
        "kb.fix.changed": "The excerpt's text changed since it was shown; nothing was corrected.",
        "kb.fix.absent": "The excerpt does not hold the wrong words; nothing was corrected.",
        "kb.fix.other": "The excerpt does not carry this correction; nothing was undone.",
        "kb.open.package": "The knowledge base needs the '{package}' package.",
        "kb.open.failed": "Could not open the knowledge base: {why}",
        "kb.open.prepare": "Could not prepare the knowledge base: {why}",
        "kb.open.operation": "Knowledge base operation failed: {why}",
        "kb.open.old":
            "The knowledge base is in the storage of earlier versions, which needs the 'qdrant-client' package.",
        "kb.open.collection": "Could not open the collection {name}: {why}",
        "kb.fix.private":
            "The {what} cannot be stored: {why}; nothing is stored that names this computer, a person or a secret.",
        "kb.fix.wrong_empty": "The wrong words are empty: copy them exactly from the excerpt.",
        "kb.fix.right_empty": "The corrected words are empty.",
        "kb.fix.same": "The corrected words are the same as the wrong ones.",
        "kb.fix.wrong_long": "The wrong words are longer than {max} characters: name the one wrong statement.",
        "kb.fix.right_long": "The corrected words are longer than {max} characters.",
        "kb.fix.ground": "A correction needs its ground: why the statement is wrong.",
        "kb.fix.ground_long": "The ground is longer than {max} characters: one or two sentences.",
        "kb.fix.off":
            "The knowledge base is switched off (setting enable_rag_knowledge); nothing can be corrected in it.",
        "kb.fix.no_archive": "Ditto's archive is not available.",
        "kb.fix.no_source": "There is no knowledge source '{id}'.",
        "kb.fix.no_excerpt": "The source has no excerpt {index}; read it with read_knowledge_source.",
        "kb.fix.there_person": (
            "This excerpt carries a correction already ({id}); the person undoes it first, then propose the whole "
            "correction."),
        "kb.fix.not_exact": (
            "The excerpt does not hold the wrong words exactly as given: copy them from the excerpt "
            "(read_knowledge_source)."),
        "kb.fix.action": "An archive entry is deleted or corrected (action delete or correct).",
        "kb.fix.ground_entry": "A correction needs its ground: why the entry is wrong.",
        "kb.fix.no_entry": (
            "There is no archive entry '{id}' (a copy is not corrected; the person undoes a replacement in the "
            "archive window)."),
        "kb.fix.value": "A corrected entry needs its value and one plain sentence that states it.",
        "kb.fix.source": "A corrected entry needs at least one public https source for its value.",
        "kb.fix.entry_changed": "The archive entry changed since it was shown; nothing was changed.",
        "kb.fix.undo_person": "Only the person undoes a correction, in the GUI or at a terminal.",
        "kb.fix.none": "There is no correction '{id}'.",
        "kb.fix.state": "The correction is {state}: there is nothing to undo.",
        "kb.fix.undo_no_audit": "The audit log is not available, so the correction was not undone.",
        "kb.fix.list": "The list of corrections cannot be read ({error}); nothing changed.",
        "kb.fix.archive_unread": "The archive cannot be read: {why}",
        "kb.fix.undo_unrecorded": "The audit log cannot record the undo; the correction was not undone.",
        "kb.snap.none": "No such knowledge snapshot: {names}.",
        "kb.snap.person": "Only the person deletes knowledge snapshots, in the GUI or at a terminal.",
        "kb.snap.no_trash": "The trash is not available; no snapshot was deleted.",
        "kb.snap.no_audit": "The audit log is not available, so no snapshot was deleted.",
        "kb.snap.unrecorded": "The audit log cannot record the deletion; no snapshot was deleted.",
        "kb.snap.choose": "Choose at least one snapshot to export.",
        "kb.no_folder": "{folder} is not a folder.",
        "kb.snap.own_folder": "Choose a folder other than the snapshots' own folder.",
        "kb.snap.copy": "the copy does not match the original (sha256); it was removed again",
        "kb.not_file": "not a plain file",
        "kb.sources.kind": "Unknown kind {kind}; one of {known}.",
        "kb.offer.key": "the key is not kind:subject/property",
        "kb.offer.ground": "an entry needs one of the three grounds",
        "kb.offer.sentence": "the sentence is empty or too long",
        "kb.offer.cleaning": "the sentence needed cleaning",
        "kb.offer.evidence": "the evidence is not a public https address or a build or test label",
        "kb.offer.evidence_private": "the evidence holds private data",
        "kb.offer.vendor": "no evidence is a listed manufacturer's website",
        "kb.offer.tested": "the ground 'tested' needs the label of the build or test",
        "kb.offer.type": "the value's type is not text, number, version or flag",
        "kb.offer.origin": "an offer comes from a tool or a web page",
        "kb.offer.typed": "a claim of a web page needs a typed value",
        "kb.offer.passage": "a passage's fingerprint belongs to no evidence address",
        "kb.offer.value": "the value is not a {type}",
        "kb.offer.value_private": "the value cannot be kept: {why}",
        "kb.room.import": "the file is taken in",
        "kb.room.removal": "the removal",
        "kb.snap.what_archive_import": "backup of Ditto's archive taken before a file was taken in",
        "kb.snap.what_archive_remove": "backup of Ditto's archive taken before what a file brought was removed",
        "kb.file.exists": "{path} is there already; nothing was overwritten.",
        "kb.file.too_large": "The file of the archive is larger than such a file may be.",
        "kb.file.unread": "{path} cannot be read ({why}).",
        "kb.file.other": "This is no file of Ditto's archive.",
        "kb.file.newer": (
            "A newer version of the framework wrote this file (format {format}); update the framework here first."),
        "kb.file.damaged": "The file of the archive is damaged or was changed; nothing was taken in.",
        "kb.file.signature": (
            "The signature does not fit the file: it was changed after it was signed. Nothing was taken in."),
        "kb.file.no_entry": "a line of the file is no archive entry",
        "kb.file.full": "the entry has {max} variants already, as many as it can keep",
        "kb.file.no_value": "another sentence stands here, and without a typed value it cannot be a variant",
        "kb.file.not_here": "The archive holds nothing unchecked of {name}.",
        "kb.file.broke": (
            "The archive could not be written completely: {why}. What it held before is in the snapshot "
            "{backup}."),
        "kb.file.broke_empty": "The archive could not be written completely: {why}. It was empty before.",
        "kb.arch.level": "{setting} is low, mid or high, not '{level}'.",
        "kb.arch.level_unset": "{setting} cannot be '{level}'.",
        "kb.arch.answers_unset": "{setting} could not be set.",
        "kb.upstream.not_stored": "The issue or pull request could not be stored in the knowledge base.",
        "kb.arch.off":
            "The knowledge base is switched off (setting enable_rag_knowledge), so the archive cannot be opened.",
        "kb.arch.moved":
            "The knowledge base moved into the store service llmcf-store; Ditto's archive is kept there now.",
        "kb.arch.id_short": "An id is at least six characters long (the first ones of the id the list shows).",
        "kb.arch.id_none": "There is no archive entry or copy whose id begins with {id}.",
        "kb.arch.id_many": "{count} archive entries begin with {id}; give more characters of the id.",
        "kb.arch.restore_own": "Only an entry under its own id can be restored; nothing changed.",
        "kb.arch.none": "There is no archive entry {id}.",
        "kb.arch.copy": "A copy cannot be confirmed; undo the replacement to bring its text back.",
        "kb.arch.copy_undo": "A copy has no confirmation to take back.",
        "kb.arch.type": "The corrected value is no {type} value.",
        "kb.arch.invalid": "The entry to restore is not a valid archive entry; nothing changed.",
        "kb.arch.no_variant": "The entry {entry} has no variant with the value {value}.",
        "kb.arch.no_undo": "There is nothing to undo for {entry}.",
        "kb.arch.snap_none": "There is no snapshot {name}.",
        "kb.arch.snap_other": "{name} is a snapshot of the knowledge base, not of Ditto's archive.",
        "kb.arch.snap_empty": "The archive is empty; there is nothing to save.",
        "kb.arch.snap_failed": "The snapshot of the archive could not be made ({why}); nothing was changed.",
        "kb.arch.snap_broke": (
            "The snapshot {name} could not be put back: {why}. What the archive held before is in the snapshot "
            "{backup}."),
        "kb.arch.snap_broke_empty": "The snapshot {name} could not be put back: {why}. The archive was empty before.",
        "kb.arch.source": "A corrected value needs at least one public https source; nothing changed.",
        "kb.del.whole_list":
            "Nothing is deleted without the person's yes to the full list in the framework's own window.",
        "kb.del.not_listed": "a ticked item is not on the list",
        "kb.del.person": "Only the person accepts a deletion, in the GUI or at a terminal.",
        "kb.del.mode": "the mode {mode} was not offered for this plan",
        "kb.del.window": "Only the person accepts a deletion, in the framework's own window.",
        "kb.trash.for_good": "The person chose to delete for good, not to move to the trash.",
        "kb.trash.kind": "The trash does not take a {kind}.",
        "kb.trash.outside": "{label} does not lie inside its data folder; it is not moved.",
        "kb.trash.there": "{label} is in the trash already.",
        "kb.trash.reminders": "Only the person changes the trash's reminders.",
        "kb.trash.person": "Only the person empties the trash, in the trash window or at a terminal.",
        "kb.trash.link": "it is a symbolic link",
        "kb.trash.no_links": "{label} is a link; links are not moved to the trash.",
        "kb.trash.gone": "{label} is no longer there; nothing was moved.",
        "kb.trash.gone_folder": "{label} or its folder is no longer there; nothing was moved.",
        "kb.trash.full": "The trash is full (too many entries); empty it first.",
        "kb.trash.not_plain": "The trash folder is not a plain folder; nothing was moved.",
        "kb.trash.none": "There is no such item in the trash.",
        "kb.trash.left": "{label} is no longer in the trash folder.",
        "kb.trash.place": "The place of {label} is not inside its data folder; nothing was restored.",
        "kb.trash.no_audit": "The audit log is not available, so the trash was not emptied.",
        "kb.trash.unmoved": "{label} could not be moved to the trash ({error}).",
        "kb.trash.list": "The trash's list cannot be written; nothing was moved.",
        "kb.trash.now_link": "The data folder of {label} changed (it is a link now); nothing was restored.",
        "kb.trash.unrestored": "{label} could not be restored ({error}).",
        "kb.trash.unrecorded": "The audit log cannot record the emptying; nothing was deleted.",
        "kb.trash.disk": (
            "{label} lies on another disk than its trash; it is not copied. Delete it for good instead, or move it "
            "yourself."),
        "kb.trash.taken": "The place of {label} is taken; try again in a second.",
        "kb.trash.entry_link": "the entry's folder is a link",
        "kb.trash.place_link": "The place of {label} is a link or not a folder now; nothing was restored.",
        "kb.embed.kind": "embedding model",
        "kb.rerank.kind": "reranking model",
        "kb.crawl.module": "Crawler module missing",
        "kb.open.unavailable": "Knowledge base unavailable: {why}",
        "kb.docs.no_folder": "The framework's folder was not found.",
        "kb.docs.none": "No documentation was found in the framework's folder.",
        "kb.docs.no_snapshot": (
            "The snapshot of the knowledge base taken first could not be made, so nothing was indexed ({why}). "
            "Free disk space and try again."),
        "kb.see_log": "see the log",
        "kb.restore.none": "the snapshot does not exist",
        "kb.restore.archive": "it is a snapshot of Ditto's archive, not of the knowledge base",
        "kb.restore.unread": "the knowledge base could not be read",
        "kb.restore.backup": "the backup of the current knowledge base could not be written",
        "kb.restore.cancelled": "cancelled before the knowledge base was replaced",
        "kb.restore.snapshot": "the snapshot could not be read into the knowledge base",
        "kb.open.moved_on": (
            "Your knowledge base moved into the store service llmcf-store on {when}; your old copy in {folder} is "
            "not opened any more. Start this program again to use the knowledge base there."),
        "kb.open.moved": (
            "Your knowledge base moved into the store service llmcf-store; your old copy in {folder} is not opened "
            "any more. Start this program again to use the knowledge base there."),
        "kb.crawl.removed": "{result}; {count} page(s) no longer on the site were removed",
        "kb.crawl.stopped_first": "Stopped before a page was stored",
        "kb.crawl.none": "No documents found",
        "kb.crawl.pages": "Ingested {pages} pages ({chunks} chunks)",
        "kb.crawl.skipped_failed": "{result}, {skipped} pages skipped, {failed} failed (see the log)",
        "kb.crawl.skipped": "{result}, {count} pages skipped (see the log)",
        "kb.crawl.failed": "{result}, {count} failed (see the log)",
        "kb.crawl.stopped": "{result}, stopped on request",
        "kb.crawl.then": "{result}; then: {why}",
        "kb.docs.indexed": "Indexed {stored} of {files} documentation files ({chunks} excerpts)",
        "kb.docs.indexed_code": "Indexed {stored} of {files} documentation and code files ({chunks} excerpts)",
        "kb.docs.left": "{result}; not indexed: {shown}",
        "kb.docs.left_more": "{result}; not indexed: {shown} and {more} more",
        "kb.docs.stopped": "{result}; then stopped, {count} files were not read",
        "kb.docs.sentence": "{result}.",
        "kb.convert.reserved": "{free} are free, {reserved} of them reserved by running builds or downloads",
        "kb.convert.space_free": "{free} are free",
        "kb.convert.space": (
            "Not enough disk space to convert the knowledge base to Qdrant Edge: it needs about {need} beside the "
            "old storage and {reserve} left free, {free}. It keeps working in the old storage; the conversion is "
            "tried again on the next start."),
        "kb.vault.twice": "it holds the point {point}, which another file holds too",
        "kb.vault.manifest": "The vault's {file} cannot be read ({why}).",
        "kb.vault.not_ours": "{folder} is not a vault of the framework ({file}).",
        "kb.vault.version": "The vault's {file} names no version this framework reads.",
        "kb.vault.newer": (
            "The vault {folder} was written by a newer framework version (vault format {format}); update the "
            "framework to open it."),
        "kb.store.vault": "the Markdown vault",
        "kb.switch.same": "The knowledge base is kept in {store} already.",
        "kb.switch.server": (
            "The knowledge base uses a Qdrant server (setting qdrant_url); a change of store is made for the local "
            "storage only. Remove qdrant_url first."),
        "kb.switch.closed": "{store} cannot be opened: {why}",
        "kb.snap.room_free": "{free} free",
        "kb.snap.room_reserved": "{free} free, {reserved} of it reserved by running builds or downloads",
        "kb.snap.export_room": "{folder} has {free}; the export needs {need} and {reserve} must stay free there.",
        "kb.snap.what_ingest": "backup of the knowledge base taken before a Deep Ingest",
        "kb.snap.what_docs": "backup of the knowledge base taken before the framework's own documents were indexed",
        "kb.snap.what_restore": "backup of the knowledge base taken before an earlier snapshot was restored",
        "kb.snap.what_pack": "backup of the knowledge base taken before a knowledge pack was imported",
        "kb.snap.what": "snapshot of the knowledge base",
        "kb.snap.what_archive": "snapshot of Ditto's archive",
        "kb.snap.what_archive_restore": "backup of Ditto's archive taken before an earlier snapshot of it was restored",
        "kb.room.estimate": "the snapshot needs about {need} (estimate)",
        "kb.room.free": "{free} free on that disk",
        "kb.room.trash": "{free}, {size} of it in the trash",
        "kb.room.reserved": "{free}, {size} reserved by other calls",
        "kb.room.enough": "enough",
        "kb.room.tight": "enough, but tight",
        "kb.room.not_enough": "not enough",
        "kb.room.sentence": (
            "the snapshot needs about {need} (estimate); {free}, {reserve} must stay free: {verdict}. The "
            "snapshots there use {used}"),
        "kb.room.none": (
            "Not enough disk space for the knowledge snapshot taken before {what}: {room}. No snapshot was made "
            "and nothing was changed. {step}"),
        "kb.room.none_asked": "Not enough disk space for the snapshot: {room}. No snapshot was made. {step}",
        "kb.room.place": "{path:act_knowledge_snapshots}",
        "kb.room.step": (
            "Free space first: delete or export the knowledge snapshots you no longer need ({place} in the GUI, or "
            "'{command} prune' and '{command} export NAME --to FOLDER'), or free space on that disk otherwise. "
            "Nothing is deleted by itself."),
        "kb.room.change": "the change",
        "kb.room.restore": "the restore",
        "kb.room.pack": "the knowledge pack is imported",
        "kb.room.ingest": "a Deep Ingest",
        "kb.room.the_ingest": "the Deep Ingest",
        "kb.room.docs": "the framework's own documents are indexed",
        "kb.fix.what_corrected": "corrected text",
        "kb.fix.what_ground": "ground",
        "kb.fix.what_sentence": "sentence",
        "kb.private.address": "it holds an address, an e-mail address or a home folder",
        "kb.private.secret": "it holds a secret",
        "kb.private.path": "it holds a path",
        "kb.arch.sentence_private": "The corrected sentence cannot be stored: {why}; nothing changed.",
        "kb.arch.sentence_empty": "The corrected sentence is empty; nothing changed.",
        "kb.arch.markdown": (
            "The archive is kept in the Markdown vault, which is Markdown already: read it in {folder} (Obsidian "
            "or any editor). A copy of it is a copy of that folder."),
        "kb.del.list": "the list",
        "kb.del.changed": (
            "What would be deleted changed since it was shown ({what}); nothing was deleted. Look at the new list "
            "and confirm it again."),
        "kb.del.itself": "the item itself",
        "kb.del.kept": "kept: could not remove {count} items ({shown})",
        "kb.del.kept_one": "kept: could not remove {count} item ({shown})",
        "kb.del.list_archives": "the list of model archives",
        "kb.del.list_f16": "the list of F16 intermediates",
        "kb.del.list_board": "the list of what goes from the board",
        "kb.del.list_models": "the list of models",
        "kb.del.list_downloads": "the list of downloaded models",
        "kb.del.list_trash": "the trash",
        "kb.del.list_snapshots": "the list of knowledge snapshots",
        "kb.del.list_collections": "the list of the knowledge base's collections",
        "kb.trash.window": "{path:act_file_trash}",
        "kb.trash.not_yours": "The person deleted this, so only the person restores it ({place} or '{command}').",
        "kb.trash.unusable": (
            "The trash's list ({file}) cannot be used ({why}); nothing is restored or emptied from it. The moved "
            "items are still in the .trash folders."),
        "kb.sources.not_removed": "It could not be removed.",
    },
    "de": {
        "kb.embed.unknown": (
            "Unbekanntes Embedding-Modell '{model}'. Möglich sind {known} oder ein Modell, das "
            "fastembed.TextEmbedding.list_supported_models() nennt."),
        "kb.embed.count": "{model} hat {got} Vektoren für {expected} Texte geliefert.",
        "kb.embed.shape": "{model} hat einen Vektor der Form {shape} geliefert, erwartet war ({dim},).",
        "kb.embed.nan": "{model} hat einen Vektor mit NaN oder unendlichen Werten geliefert.",
        "kb.embed.package": "Lokale Embeddings brauchen das Paket 'fastembed'.",
        "kb.embed.load": "{kind} {model} ließ sich nicht laden: {why}",
        "kb.embed.offline": (
            "{kind} {model} liegt nicht in {folder}, und der Offline-Modus ist an. Schalte den Offline-Modus "
            "einmal aus, um es herunterzuladen (etwa {size} GB)."),
        "kb.rerank.unknown": (
            "Unbekannter Reranker '{model}'. Möglich sind auto, off, {known} oder ein Modell, das "
            "fastembed.TextCrossEncoder.list_supported_models() nennt."),
        "kb.rerank.scores": "{model} hat unbrauchbare Bewertungen geliefert.",
        "kb.rerank.failed": "Das Reranking-Modell {model} ist gescheitert: {why}",
        "kb.convert.count": "Die umgewandelte Sammlung {name} enthält {count} Punkte, die alte {expected}.",
        "kb.convert.half": (
            "Die halbfertige Kopie einer früheren Umwandlung ließ sich nicht entfernen (eine Datei darin ist noch "
            "offen); der alte Speicher bleibt in Benutzung."),
        "kb.old.person":
            "Nur die Person löscht den alten Speicher der Wissensbasis, in der GUI oder an einem Terminal.",
        "kb.del.no_trash": "Der Papierkorb ist nicht verfügbar; nichts wurde gelöscht.",
        "kb.del.no_audit": "Das Audit-Log ist nicht verfügbar, deshalb wurde nichts gelöscht.",
        "kb.del.unrecorded": "Das Audit-Log kann die Löschung nicht aufnehmen; nichts wurde gelöscht.",
        "kb.convert.package": (
            "Um den alten Speicher der Wissensbasis zu lesen, wird das Paket qdrant-client gebraucht; es ist nicht "
            "installiert."),
        "kb.convert.foreign": (
            "Die alte Sammlung {name} hat keinen Vektor '{vector}'; sie stammt nicht von diesem Framework und "
            "lässt sich nicht umwandeln."),
        "kb.convert.point":
            "Die umgewandelte Sammlung {name} enthält den Punkt {point} nicht genau so wie der alte Speicher.",
        "kb.convert.search":
            "Eine Suche in der umgewandelten Sammlung {name} ergab nicht dasselbe wie im alten Speicher.",
        "kb.convert.keywords":
            "Eine Stichwortsuche in der umgewandelten Sammlung {name} ergab nicht dasselbe wie im alten Speicher.",
        "kb.convert.engine": "Die Engine Qdrant Edge (Paket qdrant-edge-py) ist nicht installiert.",
        "kb.convert.failed": "Die Umwandlung der Wissensbasis ist gescheitert: {kind}: {why}",
        "kb.old.busy": (
            "Die Wissensbasis wird von einem anderen Prozess des Frameworks benutzt; nichts wurde gelöscht. "
            "Versuche es gleich noch einmal."),
        "kb.convert.busy": (
            "Der alte Speicher der Wissensbasis wird von einem anderen Programm benutzt (einer älteren Version des "
            "Frameworks?); die Umwandlung wird beim nächsten Start wieder versucht."),
        "kb.convert.no_vector": "Ein Punkt der alten Sammlung {name} hat keinen Vektor.",
        "kb.convert.there": "Der Speicher von Qdrant Edge enthält {name} schon.",
        "kb.not_folder": "kein gewöhnlicher Ordner",
        "kb.switch.setting": "Die Einstellung {setting} lässt sich nicht auf {store} setzen.",
        "kb.switch.space": (
            "Nicht genug Speicherplatz für den Wechsel des Speichers: Er braucht etwa {need} neben dem benutzten "
            "Speicher, {reserve} müssen frei bleiben, und {free} sind frei. Nichts wurde geändert."),
        "kb.switch.person": "Nur die Person löscht den nicht benutzten Speicher, in der GUI oder an einem Terminal.",
        "kb.switch.unknown": "{store} ist kein Speicher der Wissensbasis (qdrant-edge oder vault).",
        "kb.switch.there": (
            "Die Wissensbasis hat hier schon einen Speicher; ein Wechsel des Speichers übernimmt alles und prüft "
            "es."),
        "kb.switch.unsaved": "Die Einstellung ließ sich nicht in config.yml speichern.",
        "kb.switch.unsaved_stays":
            "Die Einstellung ließ sich nicht in config.yml speichern; in Benutzung bleibt {store}.",
        "kb.switch.busy": "Der Speicher wird von einem anderen Prozess des Frameworks benutzt; nichts wurde gelöscht.",
        "kb.switch.count": "Der neue Speicher ({store}) enthält {count} Punkte von {name}, nicht {wanted}.",
        "kb.switch.failed":
            "Der Wechsel des Speichers ist gescheitert (Ziel: {store}): {why}. In Benutzung bleibt {old}.",
        "kb.switch.broke":
            "Der Wechsel des Speichers ist gescheitert (Ziel: {store}; {kind}: {why}). In Benutzung bleibt {old}.",
        "kb.switch.point": "Der Punkt {point} von {name} wurde nicht so übernommen, wie er war.",
        "kb.switch.found":
            "Der Punkt {point} von {name} wird über seinen eigenen Text nicht wiedergefunden (Speicher: {store}).",
        "kb.coll.no_vector": (
            "Die Sammlung {name} hat keinen Vektor '{vector}', sie wurde also nicht von dieser Version des "
            "Frameworks angelegt. Leere die Wissensbasis, um sie neu aufzubauen."),
        "kb.coll.no_sparse": (
            "Der Sammlung {name} fehlt der BM25-Stichwortvektor mit IDF. Leere die Wissensbasis, um sie neu "
            "aufzubauen."),
        "kb.coll.open": (
            "Die gespeicherten Vektoren von {name} ließen sich nicht löschen (eine Datei in ihrem Ordner ist noch "
            "offen, zum Beispiel in einem anderen Programm). Schließe sie und versuche es noch einmal."),
        "kb.coll.name": "'{name}' ist kein Name einer Sammlung dieses Frameworks.",
        "kb.coll.exists": "Die Sammlung {name} gibt es schon.",
        "kb.coll.none": "Die Sammlung {name} gibt es nicht.",
        "kb.busy": (
            "Der Speicher der Wissensbasis {folder} wird von einem anderen Prozess des Frameworks benutzt (GUI, "
            "CLI oder MCP-Server). Versuche es gleich noch einmal."),
        "kb.vault.foreign": "sie ist keine Datei des Vaults des Frameworks (ihre ersten Zeilen)",
        "kb.vault.last": "die letzten Felder haben keinen Text",
        "kb.vault.block": "ein Block, der in Zeile {line} beginnt, ist nicht geschlossen",
        "kb.vault.follow": "die Felder in Zeile {line} folgen auf Felder ohne ihren Text",
        "kb.vault.no_id": "die Felder in Zeile {line} haben keine id",
        "kb.vault.no_fields": "vor dem Text in Zeile {line} stehen keine Felder",
        "kb.vault.none": "Der Vault enthält keine Sammlung {name}.",
        "kb.vault.words": "Der Vault sucht nach Wörtern: Er enthält keine Vektoren eines Embedding-Modells.",
        "kb.vault.unread": (
            "Die Datei {file} des Vaults ist nicht lesbar ({why}), deshalb wird nichts hineingeschrieben. "
            "Repariere oder verschiebe sie und versuche es noch einmal."),
        "kb.vault.left": (
            "Der Ordner {folder} des Vaults ließ sich nicht vollständig entfernen (übrige Dateien: {count}); "
            "schließe das Programm, das sie offen hält, und versuche es noch einmal."),
        "kb.coll.dim": (
            "Die Sammlung {name} speichert Vektoren mit {there} Dimensionen, {model} erzeugt aber {dim}. Wähle das "
            "Modell, mit dem die Wissensbasis aufgebaut wurde, oder leere sie."),
        "kb.coll.model": "Die Sammlung {name} wurde mit {there} aufgebaut, nicht mit {model}.",
        "kb.snap.foreign": "{name} ist kein Schnappschuss der Wissensbasis.",
        "kb.snap.newer": (
            "{name} stammt von einer neueren Version des Frameworks (Schnappschuss-Format {format}); aktualisiere "
            "das Framework, um ihn wiederherzustellen."),
        "kb.snap.vault": (
            "{name} ist ein Schnappschuss des Markdown-Vaults und enthält keine Vektoren; er lässt sich nur in den "
            "Vault wiederherstellen. Wechsle den Speicher, um seine Punkte nach Qdrant Edge zu übernehmen."),
        "kb.snap.no_vector": "{name} enthält einen Punkt ohne seinen Vektor.",
        "kb.snap.dim": "{name} enthält einen Vektor mit falscher Dimension.",
        "kb.snap.sparse": "{name} enthält einen kaputten Stichwortvektor.",
        "kb.snap.model": "{name} wurde mit {there} erzeugt, das aktive Modell ist {model}.",
        "kb.snap.point": "{name} enthält einen kaputten Punkt.",
        "kb.snap.collection": "{name} enthält die Sammlung {there}, nicht {here}.",
        "kb.url.form": "qdrant_url muss eine http(s)-Adresse sein, etwa https://qdrant.example:6333.",
        "kb.url.credentials":
            "qdrant_url darf keine Zugangsdaten enthalten; speichere den API-Key als Geheimnis 'qdrant_api_key'.",
        "kb.url.listen": "qdrant_url muss den Server nennen, nicht die Lausch-Adresse 0.0.0.0 / ::.",
        "kb.url.port": "qdrant_url hat einen ungültigen Port.",
        "kb.url.key": (
            "Der Qdrant-Server auf {host} braucht einen API-Key: Speichere ihn als Geheimnis 'qdrant_api_key'. Nur "
            "ein Server auf diesem Rechner wird ohne Key benutzt."),
        "kb.url.https":
            "Nutze https für den Qdrant-Server auf {host}, damit der API-Key nicht im Klartext gesendet wird.",
        "kb.fix.words": "Eine Korrektur braucht die falschen Wörter und andere, richtige Wörter.",
        "kb.clear.person": "Nur die Person leert die Wissensbasis, in der GUI oder an einem Terminal.",
        "kb.clear.no_audit": "Das Audit-Log ist nicht verfügbar, deshalb wurde die Wissensbasis nicht geleert.",
        "kb.clear.unrecorded": "Das Audit-Log kann das Leeren nicht aufnehmen; die Wissensbasis wurde nicht geleert.",
        "kb.fix.gone": "Der Auszug ist nicht mehr in der Wissensbasis.",
        "kb.fix.there": "Der Auszug trägt schon eine Korrektur ({id}); mache sie zuerst rückgängig.",
        "kb.fix.changed": "Der Text des Auszugs hat sich geändert, seit er gezeigt wurde; nichts wurde korrigiert.",
        "kb.fix.absent": "Der Auszug enthält die falschen Wörter nicht; nichts wurde korrigiert.",
        "kb.fix.other": "Der Auszug trägt diese Korrektur nicht; nichts wurde rückgängig gemacht.",
        "kb.open.package": "Die Wissensbasis braucht das Paket '{package}'.",
        "kb.open.failed": "Die Wissensbasis ließ sich nicht öffnen: {why}",
        "kb.open.prepare": "Die Wissensbasis ließ sich nicht vorbereiten: {why}",
        "kb.open.operation": "Ein Vorgang der Wissensbasis ist gescheitert: {why}",
        "kb.open.old": "Die Wissensbasis liegt im Speicher früherer Versionen, der das Paket 'qdrant-client' braucht.",
        "kb.open.collection": "Die Sammlung {name} ließ sich nicht öffnen: {why}",
        "kb.fix.private":
            "{what}: {why}; nichts wird gespeichert, das diesen Rechner, eine Person oder ein Geheimnis nennt.",
        "kb.fix.wrong_empty": "Die falschen Wörter sind leer: Kopiere sie genau aus dem Auszug.",
        "kb.fix.right_empty": "Die richtigen Wörter sind leer.",
        "kb.fix.same": "Die richtigen Wörter sind dieselben wie die falschen.",
        "kb.fix.wrong_long": "Die falschen Wörter sind länger als {max} Zeichen: Nenne die eine falsche Aussage.",
        "kb.fix.right_long": "Die richtigen Wörter sind länger als {max} Zeichen.",
        "kb.fix.ground": "Eine Korrektur braucht ihren Grund: warum die Aussage falsch ist.",
        "kb.fix.ground_long": "Der Grund ist länger als {max} Zeichen: ein oder zwei Sätze.",
        "kb.fix.off": (
            "Die Wissensbasis ist ausgeschaltet (Einstellung enable_rag_knowledge); in ihr lässt sich nichts "
            "korrigieren."),
        "kb.fix.no_archive": "Dittos Archiv ist nicht verfügbar.",
        "kb.fix.no_source": "Eine Wissensquelle '{id}' gibt es nicht.",
        "kb.fix.no_excerpt": "Die Quelle hat keinen Auszug {index}; lies sie mit read_knowledge_source.",
        "kb.fix.there_person": (
            "Dieser Auszug trägt schon eine Korrektur ({id}); die Person macht sie zuerst rückgängig, dann wird "
            "die ganze Korrektur vorgeschlagen."),
        "kb.fix.not_exact": (
            "Der Auszug enthält die falschen Wörter nicht genau so: Kopiere sie aus dem Auszug "
            "(read_knowledge_source)."),
        "kb.fix.action": "Ein Archiv-Eintrag wird gelöscht oder korrigiert (action delete oder correct).",
        "kb.fix.ground_entry": "Eine Korrektur braucht ihren Grund: warum der Eintrag falsch ist.",
        "kb.fix.no_entry": (
            "Einen Archiv-Eintrag '{id}' gibt es nicht (eine Kopie wird nicht korrigiert; die Person macht eine "
            "Ersetzung im Archiv-Fenster rückgängig)."),
        "kb.fix.value": "Ein korrigierter Eintrag braucht seinen Wert und einen einfachen Satz, der ihn nennt.",
        "kb.fix.source": "Ein korrigierter Eintrag braucht mindestens eine öffentliche https-Quelle für seinen Wert.",
        "kb.fix.entry_changed": "Der Archiv-Eintrag hat sich geändert, seit er gezeigt wurde; nichts wurde geändert.",
        "kb.fix.undo_person": "Nur die Person macht eine Korrektur rückgängig, in der GUI oder an einem Terminal.",
        "kb.fix.none": "Eine Korrektur '{id}' gibt es nicht.",
        "kb.fix.state": "Die Korrektur hat den Zustand {state}: Es gibt nichts rückgängig zu machen.",
        "kb.fix.undo_no_audit":
            "Das Audit-Log ist nicht verfügbar, deshalb wurde die Korrektur nicht rückgängig gemacht.",
        "kb.fix.list": "Die Liste der Korrekturen ist nicht lesbar ({error}); nichts wurde geändert.",
        "kb.fix.archive_unread": "Das Archiv ist nicht lesbar: {why}",
        "kb.fix.undo_unrecorded": "Das Audit-Log kann das Rückgängigmachen nicht aufnehmen; die Korrektur bleibt.",
        "kb.snap.none": "Diesen Schnappschuss der Wissensbasis gibt es nicht: {names}.",
        "kb.snap.person": "Nur die Person löscht Schnappschüsse der Wissensbasis, in der GUI oder an einem Terminal.",
        "kb.snap.no_trash": "Der Papierkorb ist nicht verfügbar; kein Schnappschuss wurde gelöscht.",
        "kb.snap.no_audit": "Das Audit-Log ist nicht verfügbar, deshalb wurde kein Schnappschuss gelöscht.",
        "kb.snap.unrecorded": "Das Audit-Log kann die Löschung nicht aufnehmen; kein Schnappschuss wurde gelöscht.",
        "kb.snap.choose": "Wähle mindestens einen Schnappschuss zum Exportieren.",
        "kb.no_folder": "{folder} ist kein Ordner.",
        "kb.snap.own_folder": "Wähle einen anderen Ordner als den eigenen der Schnappschüsse.",
        "kb.snap.copy": "die Kopie passt nicht zum Original (sha256); sie wurde wieder entfernt",
        "kb.not_file": "keine gewöhnliche Datei",
        "kb.sources.kind": "Unbekannte Art {kind}; möglich sind {known}.",
        "kb.offer.key": "der Schlüssel hat nicht die Form Art:Gegenstand/Eigenschaft",
        "kb.offer.ground": "ein Eintrag braucht einen der drei Gründe",
        "kb.offer.sentence": "der Satz ist leer oder zu lang",
        "kb.offer.cleaning": "der Satz hätte bereinigt werden müssen",
        "kb.offer.evidence": (
            "der Beleg ist weder eine öffentliche https-Adresse noch das Kennzeichen eines Builds oder Tests"),
        "kb.offer.evidence_private": "der Beleg enthält private Daten",
        "kb.offer.vendor": "kein Beleg ist die Website eines gelisteten Herstellers",
        "kb.offer.tested": "der Grund „getestet“ braucht das Kennzeichen des Builds oder Tests",
        "kb.offer.type": "die Art des Werts ist nicht text, number, version oder flag",
        "kb.offer.origin": "ein Angebot kommt von einem Tool oder einer Webseite",
        "kb.offer.typed": "eine Aussage einer Webseite braucht einen Wert mit seiner Art",
        "kb.offer.passage": "der Fingerabdruck einer Textstelle gehört zu keinem Beleg",
        "kb.offer.value": "der Wert ist kein Wert der Art {type}",
        "kb.offer.value_private": "der Wert lässt sich nicht aufbewahren: {why}",
        "kb.room.import": "das Aufnehmen der Datei",
        "kb.room.removal": "das Entfernen",
        "kb.snap.what_archive_import": "Sicherung von Dittos Archiv vor dem Aufnehmen einer Datei",
        "kb.snap.what_archive_remove": "Sicherung von Dittos Archiv vor dem Entfernen der Einträge einer Datei",
        "kb.file.exists": "{path} gibt es schon; nichts wurde überschrieben.",
        "kb.file.too_large": "Die Datei des Archivs ist größer, als eine solche Datei sein darf.",
        "kb.file.unread": "{path} lässt sich nicht lesen ({why}).",
        "kb.file.other": "Das ist keine Datei von Dittos Archiv.",
        "kb.file.newer": (
            "Eine neuere Version des Frameworks hat diese Datei geschrieben (Format {format}); aktualisiere zuerst das "
            "Framework auf diesem Rechner."),
        "kb.file.damaged": "Die Datei des Archivs ist beschädigt oder wurde verändert; nichts wurde aufgenommen.",
        "kb.file.signature": (
            "Die Signatur passt nicht zur Datei: Sie wurde nach dem Signieren verändert. Nichts wurde "
            "aufgenommen."),
        "kb.file.no_entry": "eine Zeile der Datei ist kein Archiv-Eintrag",
        "kb.file.full": "der Eintrag hat schon {max} Varianten, mehr kann er nicht behalten",
        "kb.file.no_value": (
            "hier steht ein anderer Satz, und ohne einen Wert mit seiner Art kann er keine Variante sein"),
        "kb.file.not_here": "Das Archiv enthält nichts Ungeprüftes aus {name}.",
        "kb.file.broke": (
            "Das Archiv ließ sich nicht vollständig schreiben: {why}. Der vorherige Inhalt liegt im "
            "Schnappschuss {backup}."),
        "kb.file.broke_empty": "Das Archiv ließ sich nicht vollständig schreiben: {why}. Es war vorher leer.",
        "kb.arch.level": "{setting} ist low, mid oder high, nicht '{level}'.",
        "kb.arch.level_unset": "{setting} lässt sich nicht auf '{level}' setzen.",
        "kb.arch.answers_unset": "{setting} ließ sich nicht setzen.",
        "kb.upstream.not_stored":
            "Das Issue oder der Pull Request ließ sich nicht in der Wissensbasis speichern.",
        "kb.arch.off": (
            "Die Wissensbasis ist ausgeschaltet (Einstellung enable_rag_knowledge), deshalb lässt sich das Archiv "
            "nicht öffnen."),
        "kb.arch.moved":
            "Die Wissensbasis ist in den Speicherdienst llmcf-store umgezogen; Dittos Archiv liegt jetzt dort.",
        "kb.arch.id_short": "Eine id ist mindestens sechs Zeichen lang (die ersten der id, die die Liste zeigt).",
        "kb.arch.id_none": "Es gibt keinen Archiv-Eintrag und keine Kopie, deren id mit {id} beginnt.",
        "kb.arch.id_many": "{count} Archiv-Einträge beginnen mit {id}; gib mehr Zeichen der id an.",
        "kb.arch.restore_own":
            "Nur ein Eintrag unter seiner eigenen id lässt sich wiederherstellen; nichts wurde geändert.",
        "kb.arch.none": "Den Archiv-Eintrag {id} gibt es nicht.",
        "kb.arch.copy":
            "Eine Kopie lässt sich nicht bestätigen; mache die Ersetzung rückgängig, um ihren Text zurückzuholen.",
        "kb.arch.copy_undo": "Eine Kopie hat keine Bestätigung, die sich zurückziehen ließe.",
        "kb.arch.type": "Der korrigierte Wert ist kein Wert der Art {type}.",
        "kb.arch.invalid": (
            "Der Eintrag, der wiederhergestellt werden soll, ist kein gültiger Archiv-Eintrag; nichts wurde "
            "geändert."),
        "kb.arch.no_variant": "Der Eintrag {entry} hat keine Variante mit dem Wert {value}.",
        "kb.arch.no_undo": "Für {entry} gibt es nichts rückgängig zu machen.",
        "kb.arch.snap_none": "Den Schnappschuss {name} gibt es nicht.",
        "kb.arch.snap_other": "{name} ist ein Schnappschuss der Wissensbasis, nicht von Dittos Archiv.",
        "kb.arch.snap_empty": "Das Archiv ist leer; es gibt nichts zu sichern.",
        "kb.arch.snap_failed":
            "Der Schnappschuss des Archivs ist nicht entstanden ({why}); nichts wurde geändert.",
        "kb.arch.snap_broke": (
            "Der Schnappschuss {name} ließ sich nicht zurückspielen: {why}. Was das Archiv vorher enthielt, liegt im "
            "Schnappschuss {backup}."),
        "kb.arch.snap_broke_empty":
            "Der Schnappschuss {name} ließ sich nicht zurückspielen: {why}. Das Archiv war vorher leer.",
        "kb.arch.source":
            "Ein korrigierter Wert braucht mindestens eine öffentliche https-Quelle; nichts wurde geändert.",
        "kb.del.whole_list":
            "Nichts wird ohne das Ja der Person zur vollständigen Liste im eigenen Fenster des Frameworks gelöscht.",
        "kb.del.not_listed": "ein angehakter Eintrag steht nicht auf der Liste",
        "kb.del.person": "Nur die Person nimmt eine Löschung an, in der GUI oder an einem Terminal.",
        "kb.del.mode": "die Art {mode} wurde für diese Liste nicht angeboten",
        "kb.del.window": "Nur die Person nimmt eine Löschung an, im eigenen Fenster des Frameworks.",
        "kb.trash.for_good": "Die Person hat das endgültige Löschen gewählt, nicht den Papierkorb.",
        "kb.trash.kind": "Der Papierkorb nimmt die Art {kind} nicht auf.",
        "kb.trash.outside": "{label} liegt nicht in seinem Datenordner und wird nicht verschoben.",
        "kb.trash.there": "{label} liegt schon im Papierkorb.",
        "kb.trash.reminders": "Nur die Person ändert die Erinnerungen des Papierkorbs.",
        "kb.trash.person": "Nur die Person leert den Papierkorb, im Papierkorb-Fenster oder an einem Terminal.",
        "kb.trash.link": "es ist ein symbolischer Link",
        "kb.trash.no_links": "{label} ist ein Link; Links kommen nicht in den Papierkorb.",
        "kb.trash.gone": "{label} ist nicht mehr da; nichts wurde verschoben.",
        "kb.trash.gone_folder": "{label} oder der Ordner dazu ist nicht mehr da; nichts wurde verschoben.",
        "kb.trash.full": "Der Papierkorb ist voll (zu viele Einträge); leere ihn zuerst.",
        "kb.trash.not_plain": "Der Ordner des Papierkorbs ist kein gewöhnlicher Ordner; nichts wurde verschoben.",
        "kb.trash.none": "Diesen Eintrag gibt es im Papierkorb nicht.",
        "kb.trash.left": "{label} liegt nicht mehr im Ordner des Papierkorbs.",
        "kb.trash.place": "Der Platz von {label} liegt nicht in seinem Datenordner; nichts wurde wiederhergestellt.",
        "kb.trash.no_audit": "Das Audit-Log ist nicht verfügbar, deshalb wurde der Papierkorb nicht geleert.",
        "kb.trash.unmoved": "{label} ließ sich nicht in den Papierkorb verschieben ({error}).",
        "kb.trash.list": "Die Liste des Papierkorbs lässt sich nicht schreiben; nichts wurde verschoben.",
        "kb.trash.now_link":
            "Der Datenordner von {label} hat sich geändert (er ist jetzt ein Link); nichts wurde wiederhergestellt.",
        "kb.trash.unrestored": "{label} ließ sich nicht wiederherstellen ({error}).",
        "kb.trash.unrecorded": "Das Audit-Log kann das Leeren nicht aufnehmen; nichts wurde gelöscht.",
        "kb.trash.disk": (
            "{label} liegt auf einem anderen Datenträger als sein Papierkorb und wird nicht kopiert. Lösche es "
            "stattdessen endgültig oder verschiebe es selbst."),
        "kb.trash.taken": "Der Platz von {label} ist belegt; versuche es in einer Sekunde noch einmal.",
        "kb.trash.entry_link": "der Ordner des Eintrags ist ein Link",
        "kb.trash.place_link":
            "Der Platz von {label} ist jetzt ein Link oder kein Ordner; nichts wurde wiederhergestellt.",
        "kb.embed.kind": "Embedding-Modell",
        "kb.rerank.kind": "Reranking-Modell",
        "kb.crawl.module": "Das Modul des Crawlers fehlt",
        "kb.open.unavailable": "Die Wissensbasis ist nicht verfügbar: {why}",
        "kb.docs.no_folder": "Der Ordner des Frameworks wurde nicht gefunden.",
        "kb.docs.none": "Im Ordner des Frameworks wurde keine Dokumentation gefunden.",
        "kb.docs.no_snapshot": (
            "Der Schnappschuss der Wissensbasis, der zuerst entsteht, ließ sich nicht anlegen, deshalb wurde "
            "nichts aufgenommen ({why}). Gib Speicherplatz frei und versuche es noch einmal."),
        "kb.see_log": "siehe das Log",
        "kb.restore.none": "den Schnappschuss gibt es nicht",
        "kb.restore.archive": "es ist ein Schnappschuss von Dittos Archiv, nicht der Wissensbasis",
        "kb.restore.unread": "die Wissensbasis ließ sich nicht lesen",
        "kb.restore.backup": "die Sicherung der jetzigen Wissensbasis ließ sich nicht schreiben",
        "kb.restore.cancelled": "abgebrochen, bevor die Wissensbasis ersetzt wurde",
        "kb.restore.snapshot": "der Schnappschuss ließ sich nicht in die Wissensbasis einlesen",
        "kb.open.moved_on": (
            "Deine Wissensbasis ist am {when} in den Speicherdienst llmcf-store umgezogen; deine alte Kopie in "
            "{folder} wird nicht mehr geöffnet. Starte dieses Programm neu, um die Wissensbasis dort zu nutzen."),
        "kb.open.moved": (
            "Deine Wissensbasis ist in den Speicherdienst llmcf-store umgezogen; deine alte Kopie in {folder} wird "
            "nicht mehr geöffnet. Starte dieses Programm neu, um die Wissensbasis dort zu nutzen."),
        "kb.crawl.removed": "{result}; entfernt, weil nicht mehr auf der Website: {count} Seite(n)",
        "kb.crawl.stopped_first": "Angehalten, bevor eine Seite gespeichert war",
        "kb.crawl.none": "Keine Dokumente gefunden",
        "kb.crawl.pages": "{pages} Seiten aufgenommen ({chunks} Auszüge)",
        "kb.crawl.skipped_failed": "{result}, {skipped} Seiten übersprungen, {failed} gescheitert (siehe das Log)",
        "kb.crawl.skipped": "{result}, {count} Seiten übersprungen (siehe das Log)",
        "kb.crawl.failed": "{result}, {count} gescheitert (siehe das Log)",
        "kb.crawl.stopped": "{result}, auf Wunsch angehalten",
        "kb.crawl.then": "{result}; dann: {why}",
        "kb.docs.indexed": "{stored} von {files} Dokumentationsdateien aufgenommen ({chunks} Auszüge)",
        "kb.docs.indexed_code": "{stored} von {files} Dokumentations- und Code-Dateien aufgenommen ({chunks} Auszüge)",
        "kb.docs.left": "{result}; nicht aufgenommen: {shown}",
        "kb.docs.left_more": "{result}; nicht aufgenommen: {shown} und {more} weitere",
        "kb.docs.stopped": "{result}; dann angehalten, {count} Dateien wurden nicht gelesen",
        "kb.docs.sentence": "{result}.",
        "kb.convert.reserved": "{free} sind frei, davon {reserved} für laufende Builds oder Downloads reserviert",
        "kb.convert.space_free": "{free} sind frei",
        "kb.convert.space": (
            "Nicht genug Speicherplatz, um die Wissensbasis in Qdrant Edge umzuwandeln: Es braucht etwa {need} "
            "neben dem alten Speicher, {reserve} müssen frei bleiben, und {free}. Sie arbeitet im alten Speicher "
            "weiter; die Umwandlung wird beim nächsten Start wieder versucht."),
        "kb.vault.twice": "sie enthält den Punkt {point}, den auch eine andere Datei enthält",
        "kb.vault.manifest": "Die Datei {file} des Vaults ist nicht lesbar ({why}).",
        "kb.vault.not_ours": "{folder} ist kein Vault des Frameworks ({file}).",
        "kb.vault.version": "Die Datei {file} des Vaults nennt keine Version, die dieses Framework liest.",
        "kb.vault.newer": (
            "Der Vault {folder} stammt von einer neueren Version des Frameworks (Vault-Format {format}); "
            "aktualisiere das Framework, um ihn zu öffnen."),
        "kb.store.vault": "der Markdown-Vault",
        "kb.switch.same": "Die Wissensbasis benutzt diesen Speicher schon ({store}).",
        "kb.switch.server": (
            "Die Wissensbasis benutzt einen Qdrant-Server (Einstellung qdrant_url); der Speicher lässt sich nur "
            "auf diesem Rechner wechseln. Entferne zuerst qdrant_url."),
        "kb.switch.closed": "Der Speicher lässt sich nicht öffnen ({store}): {why}",
        "kb.snap.room_free": "{free} frei",
        "kb.snap.room_reserved": "{free} frei, davon {reserved} für laufende Builds oder Downloads reserviert",
        "kb.snap.export_room":
            "{folder} hat {free}; der Export braucht {need}, und {reserve} müssen dort frei bleiben.",
        "kb.snap.what_ingest": "Sicherung der Wissensbasis vor einem Deep Ingest",
        "kb.snap.what_docs": "Sicherung der Wissensbasis vor der Aufnahme der eigenen Dokumente des Frameworks",
        "kb.snap.what_restore": "Sicherung der Wissensbasis vor der Wiederherstellung eines früheren Schnappschusses",
        "kb.snap.what_pack": "Sicherung der Wissensbasis vor dem Import eines Wissenspakets",
        "kb.snap.what": "Schnappschuss der Wissensbasis",
        "kb.snap.what_archive": "Schnappschuss von Dittos Archiv",
        "kb.snap.what_archive_restore":
            "Sicherung von Dittos Archiv vor der Wiederherstellung eines früheren Schnappschusses",
        "kb.room.estimate": "der Schnappschuss braucht etwa {need} (Schätzung)",
        "kb.room.free": "{free} auf diesem Datenträger frei",
        "kb.room.trash": "{free}, davon {size} im Papierkorb",
        "kb.room.reserved": "{free}, {size} von anderen Aufrufen reserviert",
        "kb.room.enough": "genug",
        "kb.room.tight": "genug, aber knapp",
        "kb.room.not_enough": "nicht genug",
        "kb.room.sentence": (
            "der Schnappschuss braucht etwa {need} (Schätzung); {free}, {reserve} müssen frei bleiben: {verdict}. "
            "Die Schnappschüsse dort belegen {used}"),
        "kb.room.none": (
            "Nicht genug Speicherplatz für den Schnappschuss der Wissensbasis vor diesem Schritt ({what}): {room}. "
            "Kein Schnappschuss ist entstanden, und nichts wurde geändert. {step}"),
        "kb.room.none_asked":
            "Nicht genug Speicherplatz für den Schnappschuss: {room}. Kein Schnappschuss ist entstanden. {step}",
        "kb.room.place": "{path:act_knowledge_snapshots}",
        "kb.room.step": (
            "Gib zuerst Speicherplatz frei: Lösche oder exportiere die Schnappschüsse der Wissensbasis, die du "
            "nicht mehr brauchst ({place} in der GUI, oder '{command} prune' und '{command} export NAME --to "
            "FOLDER'), oder schaffe auf diesem Datenträger anders Platz. Nichts wird von selbst gelöscht."),
        "kb.room.change": "die Änderung",
        "kb.room.restore": "die Wiederherstellung",
        "kb.room.pack": "der Import des Wissenspakets",
        "kb.room.ingest": "ein Deep Ingest",
        "kb.room.the_ingest": "der Deep Ingest",
        "kb.room.docs": "die Aufnahme der eigenen Dokumente des Frameworks",
        "kb.fix.what_corrected": "Der richtige Text",
        "kb.fix.what_ground": "Der Grund",
        "kb.fix.what_sentence": "Der Satz",
        "kb.private.address": "es steht eine Adresse, eine E-Mail-Adresse oder ein persönlicher Ordner darin",
        "kb.private.secret": "es steht ein Geheimnis darin",
        "kb.private.path": "es steht ein Pfad darin",
        "kb.arch.sentence_private": "Der korrigierte Satz lässt sich nicht speichern: {why}; nichts wurde geändert.",
        "kb.arch.sentence_empty": "Der korrigierte Satz ist leer; nichts wurde geändert.",
        "kb.arch.markdown": (
            "Das Archiv liegt im Markdown-Vault, der schon Markdown ist: Lies es in {folder} (Obsidian oder jeder "
            "Editor). Eine Kopie davon ist eine Kopie dieses Ordners."),
        "kb.del.list": "die Liste",
        "kb.del.changed": (
            "Was gelöscht würde, hat sich geändert, seit es gezeigt wurde ({what}); nichts wurde gelöscht. Sieh "
            "dir die neue Liste an und bestätige sie noch einmal."),
        "kb.del.itself": "der Eintrag selbst",
        "kb.del.kept": "behalten: {count} Einträge ließen sich nicht entfernen ({shown})",
        "kb.del.kept_one": "behalten: {count} Eintrag ließ sich nicht entfernen ({shown})",
        "kb.del.list_archives": "die Liste der Modell-Archive",
        "kb.del.list_f16": "die Liste der F16-Zwischenstände",
        "kb.del.list_board": "die Liste dessen, was vom Board entfernt wird",
        "kb.del.list_models": "die Liste der Modelle",
        "kb.del.list_downloads": "die Liste der heruntergeladenen Modelle",
        "kb.del.list_trash": "der Papierkorb",
        "kb.del.list_snapshots": "die Liste der Schnappschüsse der Wissensbasis",
        "kb.del.list_collections": "die Liste der Sammlungen der Wissensbasis",
        "kb.trash.window": "{path:act_file_trash}",
        "kb.trash.not_yours":
            "Die Person hat das gelöscht, deshalb stellt nur die Person es wieder her ({place} oder '{command}').",
        "kb.trash.unusable": (
            "Die Liste des Papierkorbs ({file}) ist nicht nutzbar ({why}); aus ihr wird nichts wiederhergestellt "
            "oder geleert. Die verschobenen Einträge liegen noch in den .trash-Ordnern."),
        "kb.sources.not_removed": "Sie ließ sich nicht entfernen.",
    },
}

__all__ = ["TEXTS"]
