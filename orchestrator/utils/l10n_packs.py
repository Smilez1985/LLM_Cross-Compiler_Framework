#!/usr/bin/env python3
"""
Community packs: what a pack file, its signature and its encryption say, the community index, installing, sorting,
uninstalling and exporting a pack, the data that stays on this computer, and why a page goes out in full or as a link
(Core/community_pack.py, Core/community_manager.py, security/export_review.py, rag/licences.py, rag/pack_licences.py).
"""

TEXTS = {
    "en": {
        "packs.age.protected": "This pack is protected with a passphrase ({command}).",
        "packs.age.slow": (
            "This computer is too slow for the scrypt work factor of the passphrase; ask the sender to encrypt the "
            "pack to your key ({command}) instead."),
        "packs.own.damaged": (
            "The stored key '{name}' is damaged. Restore the secrets store from a backup, or start over with a new "
            "key (packs signed or encrypted for the old one then no longer match): {command}"),
        "packs.age.work": (
            "The passphrase of this pack uses the scrypt work factor 2^{factor}; at most 2^{most} (1 GiB of memory) "
            "is accepted."),
        "packs.not_allowed": "Not allowed in a pack:\n{problems}",
        "packs.mismatch": "The pack does not match its manifest:\n{problems}",
        "packs.file": "{file}: {why}",
        "packs.file.missing": "{file}: missing",
        "packs.signed.pack": "pack",
        "packs.signed.index": "community index",
        "packs.signed.archive": "model archive",
        "packs.signed.ditto": "file of Ditto's archive",
        "packs.signed.encrypted": "encrypted pack",
        "packs.path.length": "path must be 1-1024 characters",
        "packs.path.plain": "not a plain relative path: {path}",
        "packs.topic.name": (
            "not a topic or target name: {name} (letters, digits, '.', '_' and '-', up to 64 characters, starting "
            "with a letter or digit and not ending in '.')"),
        "packs.root.no_folder": "{path} is not a folder (a link to a folder is not accepted).",
        "packs.root.missing": "{path} does not exist.",
        "packs.file.link": "{file}: symbolic link",
        "packs.file.special": "{file}: special file",
        "packs.too_many": "More than {count} files.",
        "packs.invalid": "Invalid pack: {why}",
        "packs.file.unlisted": "{file}: not in the manifest",
        "packs.file.differs": "{file}: content differs from the manifest",
        "packs.file.size": "{file}: size differs from the manifest",
        "packs.key.invalid": "Not a valid public key: {start}...",
        "packs.key.other": "The signature names key {signer} but carries another public key.",
        "packs.trusted.unread": "Cannot read the trusted keys in {path}: {why}",
        "packs.trusted.invalid": "The trusted keys in {path} are invalid: {why}",
        "packs.signature.expired": "The {what} is signed with key {signer}, which expired on {until}.",
        "packs.signature.wrong": "The signature of key {signer} does not match: the {what} was changed.",
        "packs.signature.unknown": "The {what} is signed with key {signer}, which is not one of the trusted keys.",
        "packs.board.damaged": "The board signature is damaged.",
        "packs.board.other_key": "The board signature was made with another key.",
        "packs.board.purpose": "The board signature was made for another purpose.",
        "packs.board.wrong": "The board signature does not match: the file was changed.",
        "packs.file.changed": "{file} changed while the pack was written.",
        "packs.dest.not_empty": "{path} must be a new or empty folder.",
        "packs.no_zip": "Not a pack (zip file): {why}",
        "packs.listed_twice": "The pack lists a file twice.",
        "packs.no_manifest": "The pack has no {name}.",
        "packs.not_signed": "The pack is not signed.",
        "packs.not_extracted": "The pack cannot be extracted: {why}",
        "packs.member.large": "{name} is too large.",
        "packs.member.invalid": "{name} is invalid: {why}",
        "packs.member.unread": "{name} cannot be read: {why}",
        "packs.no_pack": "Not a community pack: {why}",
        "packs.no_pack.manifest": "Not a community pack: it has no {name}.",
        "packs.age.header": "The encrypted pack is damaged (no age header).",
        "packs.age.stanzas": "The encrypted pack is damaged (too many recipient stanzas; at most {most} recipients).",
        "packs.age.alone": "The encrypted pack is damaged (a passphrase stanza must be the only one).",
        "packs.age.one_of": "Encrypt to recipient keys or to a passphrase (one of the two; age does not mix them).",
        "packs.age.recipients": "At most {most} recipients.",
        "packs.age.short": "The passphrase needs at least {least} characters.",
        "packs.too_large": "The pack is larger than a pack may be.",
        "packs.age.failed": "The pack cannot be encrypted: {why}",
        "packs.age.old": (
            "This encrypted pack was made by a development version in a format that is no longer read; ask the "
            "sender to export it again."),
        "packs.age.no_pack": "Not an encrypted pack.",
        "packs.age.unread": "The encrypted pack cannot be read: {why}",
        "packs.age.no_sender": "The encrypted pack does not include its sender's public key.",
        "packs.age.sender": "The pack was sent by key {signer}, which is not one of the trusted senders.",
        "packs.age.keys": "This pack is encrypted to keys, not to a passphrase.",
        "packs.age.wrong": "This pack is not encrypted to your key, or the passphrase is wrong.",
        "packs.own.no_store": "The secrets store is not available, so keys cannot be kept safely.",
        "packs.own.unreadable": "The stored key '{name}' cannot be decrypted; it is not replaced automatically.",
        "packs.own.unsaved": "The new key could not be saved in the secrets store.",
        "packs.own.unverified": "The new key could not be read back from the secrets store.",
        "packs.image.argument": (
            "{image}: names a build argument; the image is decided when the target is built. The image build runs "
            "with network access on this computer, outside the build sandbox."),
        "packs.image.tagged": "{image}: registry {registry}, image {repository}, tag {tag}",
        "packs.image.named": "{image}: registry {registry}, image {repository}",
        "packs.image.digest": "digest {digest}",
        "packs.image.unpinned": "not pinned by digest: its publisher can later point the tag at another image",
        "packs.image.official": "Docker Official Image",
        "packs.image.other":
            "other registry: {registry}; prebuilt image made by its publisher, not checked by the framework",
        "packs.image.network": "the image build runs with network access on this computer, outside the build sandbox.",
        "packs.sum.loose": (
            "WARNING: a loose file of the knowledge folder; nobody reviewed it. Sort it only if you trust where it "
            "came from."),
        "packs.sum.local": (
            "WARNING: this pack is not in the signed community index. Nobody reviewed it; install it only if you "
            "trust where it came from. Every build of it shows a warning."),
        "packs.sum.pack": "{kind} {id} {version} by {author} (licence {licence})",
        "packs.sum.trust": "Trust: {trust}",
        "packs.sum.source": "Source: {source}",
        "packs.sum.files": "Files: {count} ({size} bytes)",
        "packs.sum.target": "Target: {target} (its pages are found under this target)",
        "packs.sum.topic": "Topic: {topic}",
        "packs.sum.topic_from_id": (
            "Topic: {topic} (taken from the pack id: this pack was made before packs named their topic; installing "
            "confirms it)"),
        "packs.sum.moves": "Moves the file {file} to: {folder}",
        "packs.sum.installs": "Installs to: {folder}",
        "packs.sum.note": "Note: {note}",
        "packs.page.full": "{source}: full text ({why})",
        "packs.page.full.licence": "{source}: full text, licence {licence} ({why})",
        "packs.page.link": "{source}: link and short facts ({why})",
        "packs.page.link.licence": "{source}: link and short facts, licence {licence} ({why})",
        "packs.shares": (
            "{full} page(s) with their full text (their licence allows passing it on), {link} page(s) only as their "
            "address and short facts (no licence that allows passing the text on)"),
        "packs.review.more": "... and {count} more",
        "packs.review": (
            "The export stopped: {count} place(s) hold data that is private to this computer, which a replacement "
            "would change in a script or a file. Proposed replacements:\n{places}\nAccept the proposals ({option}, or "
            "the tick in the export dialog), or edit or remove these lines and export again."),
        "packs.out.encrypted": "Encrypted pack: {path}",
        "packs.out.contribution": "Contribution: {path}",
        "packs.out.pack":
            "{kind} {id} {version} by {author} (licence {licence}), {count} files, signed with key {signer}",
        "packs.out.scrubbed": "Privacy scrub changed {count} file(s):",
        "packs.out.clean": "Privacy scrub: nothing to change.",
        "packs.out.shares": "What the pack carries of each page, and why:",
        "packs.out.texts": "Licence texts in the pack (unchanged from the SPDX License List {version}), and why:",
        "packs.out.notice": (
            "NOTICE (next to them) lists every page with its source address, its copyright line as found and its "
            "licence."),
        "packs.out.no_texts":
            "Licence texts in the pack: none; no page carried in full is under a licence that asks for its text.",
        "packs.changed": "changed since it was installed",
        "packs.changed.target": (
            "its files are no longer the ones that were signed and checked, so its knowledge snapshot is not "
            "imported and its builds are not the signed target. To undo the edits, uninstall it and install it "
            "again; to keep them, copy the target folder under a name of your own and export that as a new pack"),
        "packs.changed.knowledge": (
            "its files are no longer the ones that were signed and checked, so its pages are not imported. To undo "
            "the edits, uninstall it and install it again; to share your version, export it as a new knowledge pack"),
        "packs.changed.pack": (
            "its files are no longer the ones that were signed and checked, so it is not used as the signed pack. "
            "Uninstall it and install it again"),
        "packs.index.no_url": "community_index_url is empty",
        "packs.links.folder": "community/knowledge is a link",
        "packs.links.some": "{count} link(s) in community/knowledge ({names})",
        "packs.links": (
            "{what}: ignored, so the packs and files behind it are neither listed nor imported; the framework never "
            "follows a link out of its own folders: what is installed and checked must stay where it was checked, "
            "and a link can point anywhere. Move the folder there instead of linking it."),
        "packs.group.taken": (
            "The folder of the {group} is taken by the {kind} pack {id} {version}, installed before knowledge was "
            "sorted into topic folders ({folder}). Uninstall that pack, or install it again (it then moves into its "
            "own topic folder), and then install this one."),
        "packs.group.taken_choose": (
            "The folder of the {group} is taken by the {kind} pack {id} {version}, installed before knowledge was "
            "sorted into topic folders ({folder}). Uninstall that pack, or install it again (it then moves into its "
            "own topic folder), and then install this one; or choose another topic name."),
        "packs.sort.rejected":
            "{file} cannot be sorted: it is not a knowledge file the framework imports:\n{problems}",
        "packs.sort.pages": (
            "{count} page(s); the knowledge base is saved as a snapshot first, then they are imported under the "
            "{group}"),
        "packs.index.none": "No community index: {why}",
        "packs.index.version": "Signed index version {version} ({source}).",
        "packs.index.fetched": "fetched",
        "packs.index.cached": "cached",
        "packs.rejected": "The {kind} pack {id} was rejected and removed:\n{problems}",
        "packs.author.sent": "sent by key {signer} (encrypted pack)",
        "packs.author.signed": "signed by author key {signer}",
        "packs.author.first": "signed by author key {signer} (first pack seen from this author)",
        "packs.file.invalid": "{file}: invalid ({why})",
        "packs.recipe.id": "{file}: id {id} differs from the pack id",
        "packs.file.is_link": "{file}: a link, not a file",
        "packs.file.no_pages": "{file}: expected a list of {fields} entries, each with its source",
        "packs.excerpts": "the excerpts of {kind} pack {id}",
        "packs.excerpts.no_base": "not removed: the knowledge base is not available",
        "packs.excerpts.unwritten": "not removed: the knowledge base could not be written",
        "packs.is_revoked": "revoked: {why}",
        "packs.note.belongs": "its pages belong to the {group}: a recipient finds them under it",
        "packs.would_reject": "The pack would be rejected:\n{problems}",
        "packs.note.stale": "{names} left out: there is no knowledge snapshot ({snapshot}) they belong to",
        "packs.note.own_target":
            "target {target} is your own: export it too ({command}), or others cannot build this recipe",
        "packs.sync.changed": (
            "{pack}: its files changed since it was installed, so it is not imported (the check of the installed "
            "packs shows it): {why}"),
        "packs.sync.failed": "{pack}: not imported ({why})",
        "packs.sync.not_again": "{pack} was not imported again",
        "packs.label.knowledge": "knowledge pack {name}",
        "packs.label.target": "the knowledge of target pack {name}",
        "packs.sync.no_list": "{pack}: not a list of pages",
        "packs.sync.some":
            "{pack}: {count} page(s) not imported yet; tried again when the knowledge base starts next time",
        "packs.sync.older": (
            "{pack}: the excerpts of its older version could not be removed yet; tried again when the knowledge base "
            "starts next time"),
        "packs.pr.ditto":
            "{name} is a file of Ditto's archive, your own and no pack: it is never handed to the community.",
        "packs.pr.login": "The GitHub CLI is not logged in ('{command}').",
        "packs.pr.failed": "The GitHub CLI could not open the pull request ({why}).",
        "packs.pr.browser": (
            "Opened {url} in your browser: drop {file} (in {folder}) onto the page and propose the change; GitHub "
            "forks the repository for you."),
        "packs.pr.opened": "Pull request opened: {url}",
        "packs.kind.unknown": "Unknown pack kind {kind}.",
        "packs.id.invalid": "Invalid {kind} id {id}.",
        "packs.export.stale": (
            "{folder}/{name} could not be removed from the export's copy; the export stops so no stale licence file "
            "goes out."),
        "packs.revoked.target":
            "Target {target} was revoked by the community index ({why}); it is not built. Remove the folder {folder}.",
        "packs.trust.local": (
            "Target {target} was imported from a file that is not in the signed community index (trust: local); "
            "nobody reviewed its scripts."),
        "packs.trust.ai": (
            "Target {target} was created by an AI and is untested on real hardware (support level community); its "
            "build image is built with network access on this computer, from the base image and vendor sources its "
            "Dockerfile names."),
        "packs.index.sig": "index.json.sig is not a valid signature file.",
        "packs.index.invalid": "The community index is invalid: {why}",
        "packs.index.unset": "No community index is configured (setting community_index_url).",
        "packs.index.no_keys": (
            "This version ships no trusted community keys (configs/community_keys.yml), so no community index can be "
            "verified."),
        "packs.index.older": (
            "The downloaded community index (version {version}) is older than the cached one (version {cached}); it "
            "was refused."),
        "packs.exists.knowledge":
            "{folder} already exists (the knowledge pack {name}); remove it first to install {id} again.",
        "packs.exists": "{folder} already exists; remove it first to install {id}.",
        "packs.belongs.one": (
            "Knowledge always belongs to a topic or a target: name one of them (a topic such as llama.cpp, or a "
            "target such as Rockchip), not both."),
        "packs.belongs.no_target":
            "There is no target '{target}' on this computer; give a topic instead, or install the target first.",
        "packs.sort.unknown": "There is no loose knowledge file '{file}'.",
        "packs.sort.large": "{file} is larger than a knowledge pack may be.",
        "packs.sort.swarm": (
            "{file} is in the old 'swarm' format, which is no longer read (no real encryption, no authenticity); ask "
            "for a signed knowledge pack instead."),
        "packs.index.not_updated": "The community index could not be updated ({why}); nothing was installed.",
        "packs.index.no_pack": "There is no {kind} '{id}' in the community index.",
        "packs.revoked.pack": "{kind} {id} {version} was revoked: {why}",
        "packs.index.belongs":
            "The pack does not match its index entry: the entry says it belongs to {entry}, the pack to {pack}.",
        "packs.file.large": "{file} is larger than a pack may be.",
        "packs.senders.plain": (
            "Trusted senders apply only to encrypted packs; this pack is not encrypted (its author signature is "
            "shown in the summary)."),
        "packs.index.differs": "The pack does not match its index entry (kind, id or version differ).",
        "packs.note.target_missing":
            "target {target} is not installed here; its pages are found under that target anyway",
        "packs.exists.version": "{folder} already exists; remove it first to install {id} {version}.",
        "packs.note.snapshot": (
            "its knowledge snapshot ({count} page(s)) is imported into your knowledge base under the target "
            "{target}; the knowledge base is saved as a snapshot first"),
        "packs.target.taken": (
            "The target pack {id} has the same name as the existing target {existing} (ignoring case and "
            "separators); it is not installed."),
        "packs.revoked.not_installed": "The pack {id} is revoked; it is not installed.",
        "packs.author.none": "not signed by its author",
        "packs.author.unchecked": "signed by author key {signer} (public key not included, not checked)",
        "packs.author.store": (
            "WARNING: signed by key {signer}, but the store of pinned author keys is damaged (kept as {file}.bad), "
            "so this key could not be compared with the one '{author}' used before"),
        "packs.author.other": "WARNING: signed by key {signer}, but '{author}' signed with another key before",
        "packs.file.not_allowed": "{file}: not allowed in a {kind} pack",
        "packs.note.recipe_target": "target {target} is not installed; install it before building this recipe",
        "packs.note.recipe_unchecked": "target {target} declares no valid capabilities; the recipe was not checked",
        "packs.note.recipe_differs":
            "your copy of target {target} differs from the one the recipe was built with; results may differ",
        "packs.file.no_json": "{file}: not valid JSON",
        "packs.exists.dest": "{folder} already exists.",
        "packs.not_installed": "There is no installed {kind} pack '{id}'.",
        "packs.base.off": (
            "The knowledge base is off, so the excerpts of {kind} pack {id} could not be removed with it; switch the "
            "knowledge base on first."),
        "packs.base.unread": "The knowledge base cannot be read now ({why}); nothing is uninstalled.",
        "packs.un.no_trash": "The trash is not available; nothing was uninstalled.",
        "packs.un.no_audit": "The audit log is not available, so nothing was uninstalled.",
        "packs.un.unrecorded": "The audit log cannot record the uninstall; nothing was uninstalled.",
        "packs.file.personal": "{file}: contains personal data the privacy scrub would remove",
        "packs.file.private":
            "{file}: contains data that is private to the computer it came from ({kinds}), line {line}",
        "packs.belongs.kind": "Only a knowledge pack names a topic or target, not a {kind} pack.",
        "packs.note.left_out": (
            "{count} page(s) imported from installed community knowledge packs were left out; they are shared by "
            "their authors already"),
        "packs.base.nothing": "The knowledge base has nothing to export.",
        "packs.note.sources": "every page keeps its source address; the pages stay under their owners' terms",
        "packs.block.unknown":
            "No block of your own named '{id}' in {folder} (an installed block pack is shared by its author already).",
        "packs.block.failed": "The block {id} cannot be exported: {why}",
        "packs.note.block": "a block holds no program and no model: its guide names what the person picks for it",
        "packs.target.unknown": "Target '{target}' not found in {folder}.",
        "packs.target.foreign": (
            "Target {target} is {author}'s community pack (from {source}) and is shared already; a target of your "
            "own made from it keeps its author and licence."),
        "packs.note.web": (
            "knowledge/ holds pages from the web: each keeps its source address, and the pack licence does not cover "
            "them"),
        "packs.snapshot.unread": "{file} cannot be read; repair or remove it before the export.",
        "packs.snapshot.no_list": "{file} is not a list of pages; repair or remove it before the export.",
        "packs.recipe.failed": "No recipe from {file}: {why}",
        "packs.file.binary": "{file} is a binary file; packs carry text only.",
        "packs.sync.no_service": (
            "The store service llmcf-store does not answer; the knowledge packs are imported once it does (at the "
            "next start)."),
        "packs.sync.gone": "{folder} is no installed pack with knowledge any more.",
        "packs.sync.off": "The knowledge base is off or not open, so nothing was imported.",
        "packs.pr.unset":
            "No community repository is configured (setting community_repo, owner/name); the pack is ready at {path}.",
        "packs.private.mount": "a path on a network drive or an external volume",
        "packs.private.win_path": "a Windows drive path",
        "packs.private.share": "a Windows network share",
        "packs.private.domain": "an internal domain",
        "packs.private.ssh_line": "a line of an SSH configuration",
        "packs.private.ssh_file": "the key file of an ssh command",
        "packs.private.serial": "a serial number",
        "packs.private.machine": "a machine id or UUID",
        "packs.private.host": "a host name",
        "packs.private.known_host": "a known_hosts entry",
        "packs.finding": "{file}:{line}: {kind}: `{proposal}`",
        "packs.finding.original": "{file}:{line}: {kind}: `{original}` -> `{proposal}`",
        "packs.asks.notice": "{licence} asks that the copyright notice and this permission notice go with every copy",
        "packs.asks.bsd":
            "{licence} asks that copies keep the copyright notice, the list of conditions and the disclaimer",
        "packs.asks.apache":
            "{licence} asks that recipients get a copy of the licence, and the notices of the work's NOTICE file",
        "packs.asks.mpl": "{licence} asks that recipients learn that the text is under it and how to get a copy of it",
        "packs.asks.cc": "{licence} asks that copies include the licence or its address; the pack includes the text",
        "packs.text.line": "{file}: {count} page(s) under {licence}; {why}",
        "packs.text.included": (
            "licence texts included (LICENSES/, unchanged from the SPDX License List {version}): {texts}; NOTICE "
            "lists every page with its source address, copyright line and licence id"),
        "packs.text.pages": "{licence} for {count} page(s)",
        "packs.text.kept": "licence texts kept with the pack: {licences} ({folder})",
        "packs.text.kept_notice": "licence texts kept with the pack: {licences} ({folder}) and {notice}",
        "packs.text.no_licence": "{file}: not a licence text ({pattern})",
        "packs.text.not_shipped": "{file}: {licence} is not a licence whose canonical text this framework ships",
        "packs.text.differs": "{file}: differs from the canonical text of {licence} (SPDX License List {version})",
        "packs.text.missing": "{count} page(s) carry their full text under {licence}, but {file} is missing",
        "packs.notice.missing": (
            "{file}: missing, or not text; it must list every page carried in full under a licence that asks for its "
            "text"),
        "packs.notice.unlisted":
            "{file} does not list {count} page(s) carried in full under a licence that asks for its text",
        "packs.text.linked": (
            "{count} page(s) under {licence} only as their address and short facts: the licence asks for its text "
            "with every copy, and the framework has no canonical text of it"),
        "packs.why.repo_page": (
            "a page of a GitHub repository that is not its code (an issue, a pull request, a discussion, the wiki, a "
            "release): the repository's licence does not cover it"),
        "packs.why.no_text": (
            "the licence {licence} asks for its text with every copy, and the framework has no canonical text of it "
            "to ship with the page"),
        "packs.why.open": "the licence {licence} allows passing the text on",
        "packs.why.open.credit": "the licence {licence} allows passing the text on, with attribution",
        "packs.why.open.text": "the licence {licence} allows passing the text on and its licence text",
        "packs.why.open.both":
            "the licence {licence} allows passing the text on, with attribution and its licence text",
        "packs.why.copyleft": (
            "the licence {licence} needs the whole licence text and the source with every copy, which a pack of "
            "excerpts does not promise"),
        "packs.why.restricted": "the licence {licence} does not allow passing changed or commercial copies on",
        "packs.why.other_file": "the repository's licence file names a licence the framework does not recognise",
        "packs.why.other_page": "the page names a licence the framework does not recognise",
        "packs.why.code": (
            "code whose repository licence file was not part of the crawl; without a licence it is all rights "
            "reserved"),
        "packs.why.copyright": "a copyright notice and no licence that allows passing the text on",
        "packs.why.unknown": "no licence found, so the terms are unknown",
        "packs.why.private": (
            "your own saved copy of a page that could not be crawled: private, it stays on this computer and is "
            "never shared"),
        "packs.why.pack": "a page of an installed knowledge pack: its author shares it, it is not exported again",
        "packs.why.docs": "the framework's own documents: every installation indexes them itself",
        "packs.why.linked": "shared as its link and short facts",
        "packs.installed_in": "Installed {kind} {id} in {folder}.",
    },
    "de": {
        "packs.age.protected": "Dieses Pack ist mit einer Passphrase geschützt ({command}).",
        "packs.age.slow": (
            "Dieser Rechner ist zu langsam für den scrypt-Aufwand der Passphrase; bitte den Absender, das Pack "
            "stattdessen für deinen Schlüssel zu verschlüsseln ({command})."),
        "packs.own.damaged": (
            "Der gespeicherte Schlüssel „{name}“ ist beschädigt. Stelle den Tresor aus einer Sicherung wieder her "
            "oder fang mit einem neuen Schlüssel an (Packs, die für den alten signiert oder verschlüsselt sind, "
            "passen dann nicht mehr): {command}"),
        "packs.age.work": (
            "Die Passphrase dieses Packs nutzt den scrypt-Aufwand 2^{factor}; höchstens 2^{most} (1 GiB "
            "Arbeitsspeicher) wird angenommen."),
        "packs.not_allowed": "In einem Pack nicht erlaubt:\n{problems}",
        "packs.mismatch": "Das Pack passt nicht zu seinem Manifest:\n{problems}",
        "packs.file": "{file}: {why}",
        "packs.file.missing": "{file}: fehlt",
        "packs.signed.pack": "Pack",
        "packs.signed.index": "Community-Index",
        "packs.signed.archive": "Modell-Archiv",
        "packs.signed.ditto": "Datei von Dittos Archiv",
        "packs.signed.encrypted": "verschlüsseltes Pack",
        "packs.path.length": "Der Pfad muss 1 bis 1024 Zeichen haben",
        "packs.path.plain": "kein einfacher relativer Pfad: {path}",
        "packs.topic.name": (
            "kein Name für ein Thema oder Target: {name} (Buchstaben, Ziffern, „.“, „_“ und „-“, bis zu 64 Zeichen, "
            "am Anfang ein Buchstabe oder eine Ziffer, am Ende kein „.“)"),
        "packs.root.no_folder": "{path} ist kein Ordner (ein Link auf einen Ordner wird nicht angenommen).",
        "packs.root.missing": "{path} gibt es nicht.",
        "packs.file.link": "{file}: symbolischer Link",
        "packs.file.special": "{file}: Spezialdatei",
        "packs.too_many": "Mehr als {count} Dateien.",
        "packs.invalid": "Ungültiges Pack: {why}",
        "packs.file.unlisted": "{file}: nicht im Manifest",
        "packs.file.differs": "{file}: Der Inhalt weicht vom Manifest ab",
        "packs.file.size": "{file}: Die Größe weicht vom Manifest ab",
        "packs.key.invalid": "Kein gültiger öffentlicher Schlüssel: {start}...",
        "packs.key.other":
            "Die Signatur nennt den Schlüssel {signer}, trägt aber einen anderen öffentlichen Schlüssel.",
        "packs.trusted.unread": "Die vertrauenswürdigen Schlüssel in {path} lassen sich nicht lesen: {why}",
        "packs.trusted.invalid": "Die vertrauenswürdigen Schlüssel in {path} sind ungültig: {why}",
        "packs.signature.expired": "{what}: signiert mit dem Schlüssel {signer}, der am {until} ablief.",
        "packs.signature.wrong":
            "Die Signatur des Schlüssels {signer} passt nicht ({what}): Der Inhalt wurde geändert.",
        "packs.signature.unknown":
            "{what}: signiert mit dem Schlüssel {signer}, der keiner der vertrauenswürdigen Schlüssel ist.",
        "packs.board.damaged": "Die Board-Signatur ist beschädigt.",
        "packs.board.other_key": "Die Board-Signatur wurde mit einem anderen Schlüssel gemacht.",
        "packs.board.purpose": "Die Board-Signatur wurde für einen anderen Zweck gemacht.",
        "packs.board.wrong": "Die Board-Signatur passt nicht: Die Datei wurde geändert.",
        "packs.file.changed": "{file} hat sich geändert, während das Pack geschrieben wurde.",
        "packs.dest.not_empty": "{path} muss ein neuer oder leerer Ordner sein.",
        "packs.no_zip": "Kein Pack (ZIP-Datei): {why}",
        "packs.listed_twice": "Das Pack führt eine Datei doppelt.",
        "packs.no_manifest": "Das Pack hat keine {name}.",
        "packs.not_signed": "Das Pack ist nicht signiert.",
        "packs.not_extracted": "Das Pack lässt sich nicht entpacken: {why}",
        "packs.member.large": "{name} ist zu groß.",
        "packs.member.invalid": "{name} ist ungültig: {why}",
        "packs.member.unread": "{name} lässt sich nicht lesen: {why}",
        "packs.no_pack": "Kein Community-Pack: {why}",
        "packs.no_pack.manifest": "Kein Community-Pack: Es hat keine {name}.",
        "packs.age.header": "Das verschlüsselte Pack ist beschädigt (kein age-Kopf).",
        "packs.age.stanzas":
            "Das verschlüsselte Pack ist beschädigt (zu viele Empfänger-Abschnitte; höchstens {most} Empfänger).",
        "packs.age.alone": "Das verschlüsselte Pack ist beschädigt (ein Passphrase-Abschnitt muss der einzige sein).",
        "packs.age.one_of": (
            "Verschlüssele für Empfänger-Schlüssel oder mit einer Passphrase (eines von beiden; age mischt sie "
            "nicht)."),
        "packs.age.recipients": "Höchstens {most} Empfänger.",
        "packs.age.short": "Die Passphrase braucht mindestens {least} Zeichen.",
        "packs.too_large": "Das Pack ist größer, als ein Pack sein darf.",
        "packs.age.failed": "Das Pack lässt sich nicht verschlüsseln: {why}",
        "packs.age.old": (
            "Dieses verschlüsselte Pack stammt von einer Entwicklungsversion in einem Format, das nicht mehr gelesen "
            "wird; bitte den Absender, es noch einmal zu exportieren."),
        "packs.age.no_pack": "Kein verschlüsseltes Pack.",
        "packs.age.unread": "Das verschlüsselte Pack lässt sich nicht lesen: {why}",
        "packs.age.no_sender": "Das verschlüsselte Pack enthält den öffentlichen Schlüssel seines Absenders nicht.",
        "packs.age.sender": "Das Pack kommt vom Schlüssel {signer}, der keiner der vertrauenswürdigen Absender ist.",
        "packs.age.keys": "Dieses Pack ist für Schlüssel verschlüsselt, nicht mit einer Passphrase.",
        "packs.age.wrong": "Dieses Pack ist nicht für deinen Schlüssel verschlüsselt, oder die Passphrase ist falsch.",
        "packs.own.no_store":
            "Der Tresor ist nicht verfügbar, deshalb lassen sich Schlüssel nicht sicher aufbewahren.",
        "packs.own.unreadable":
            "Der gespeicherte Schlüssel „{name}“ lässt sich nicht entschlüsseln; er wird nicht von selbst ersetzt.",
        "packs.own.unsaved": "Der neue Schlüssel ließ sich nicht im Tresor speichern.",
        "packs.own.unverified": "Der neue Schlüssel ließ sich nicht aus dem Tresor zurücklesen.",
        "packs.image.argument": (
            "{image}: nennt ein Build-Argument; das Image steht erst fest, wenn das Target gebaut wird. Der "
            "Image-Build läuft mit Netzzugang auf diesem Rechner, außerhalb der Build-Sandbox."),
        "packs.image.tagged": "{image}: Registry {registry}, Image {repository}, Tag {tag}",
        "packs.image.named": "{image}: Registry {registry}, Image {repository}",
        "packs.image.digest": "Digest {digest}",
        "packs.image.unpinned":
            "nicht per Digest festgelegt: Der Herausgeber kann den Tag später auf ein anderes Image zeigen lassen",
        "packs.image.official": "Docker Official Image",
        "packs.image.other":
            "andere Registry: {registry}; fertiges Image seines Herausgebers, vom Framework nicht geprüft",
        "packs.image.network": "der Image-Build läuft mit Netzzugang auf diesem Rechner, außerhalb der Build-Sandbox.",
        "packs.sum.loose": (
            "WARNUNG: eine lose Datei des Wissensordners; niemand hat sie geprüft. Sortiere sie nur ein, wenn du "
            "ihrer Herkunft vertraust."),
        "packs.sum.local": (
            "WARNUNG: Dieses Pack steht nicht im signierten Community-Index. Niemand hat es geprüft; installiere es "
            "nur, wenn du seiner Herkunft vertraust. Jeder Build davon zeigt eine Warnung."),
        "packs.sum.pack": "{kind} {id} {version} von {author} (Lizenz {licence})",
        "packs.sum.trust": "Vertrauen: {trust}",
        "packs.sum.source": "Quelle: {source}",
        "packs.sum.files": "Dateien: {count} ({size} Bytes)",
        "packs.sum.target": "Target: {target} (seine Seiten findest du unter diesem Target)",
        "packs.sum.topic": "Thema: {topic}",
        "packs.sum.topic_from_id": (
            "Thema: {topic} (aus der Pack-ID übernommen: Dieses Pack entstand, bevor Packs ihr Thema nannten; mit "
            "dem Installieren bestätigst du es)"),
        "packs.sum.moves": "Verschiebt die Datei {file} nach: {folder}",
        "packs.sum.installs": "Wird installiert in: {folder}",
        "packs.sum.note": "Hinweis: {note}",
        "packs.page.full": "{source}: vollständiger Text ({why})",
        "packs.page.full.licence": "{source}: vollständiger Text, Lizenz {licence} ({why})",
        "packs.page.link": "{source}: Link und kurze Fakten ({why})",
        "packs.page.link.licence": "{source}: Link und kurze Fakten, Lizenz {licence} ({why})",
        "packs.shares": (
            "Seiten mit vollständigem Text (ihre Lizenz erlaubt die Weitergabe): {full}, Seiten nur als Adresse und "
            "kurze Fakten (keine Lizenz, die die Weitergabe des Textes erlaubt): {link}"),
        "packs.review.more": "... und {count} weitere",
        "packs.review": (
            "Der Export hielt an: An {count} Stelle(n) stehen Daten, die nur diesen Rechner etwas angehen und deren "
            "Ersetzung ein Skript oder eine Datei ändern würde. Vorgeschlagene Ersetzungen:\n{places}\nNimm die "
            "Vorschläge an ({option} oder das Häkchen im Export-Dialog), oder ändere oder entferne diese Zeilen und "
            "exportiere noch einmal."),
        "packs.out.encrypted": "Verschlüsseltes Pack: {path}",
        "packs.out.contribution": "Beitrag: {path}",
        "packs.out.pack": (
            "{kind} {id} {version} von {author} (Lizenz {licence}), {count} Dateien, signiert mit dem Schlüssel "
            "{signer}"),
        "packs.out.scrubbed": "Die Datenschutz-Bereinigung hat {count} Datei(en) geändert:",
        "packs.out.clean": "Datenschutz-Bereinigung: nichts zu ändern.",
        "packs.out.shares": "Was das Pack von jeder Seite enthält und warum:",
        "packs.out.texts": "Lizenztexte im Pack (unverändert aus der SPDX License List {version}) und warum:",
        "packs.out.notice": (
            "NOTICE (daneben) führt jede Seite mit ihrer Quelladresse, ihrer gefundenen Copyright-Zeile und ihrer "
            "Lizenz auf."),
        "packs.out.no_texts": (
            "Lizenztexte im Pack: keine; keine vollständig enthaltene Seite steht unter einer Lizenz, die ihren Text "
            "verlangt."),
        "packs.changed": "seit der Installation geändert",
        "packs.changed.target": (
            "seine Dateien sind nicht mehr die signierten und geprüften, deshalb wird sein Wissens-Schnappschuss "
            "nicht importiert, und seine Builds sind nicht die des signierten Targets. Um die Änderungen rückgängig "
            "zu machen, deinstalliere es und installiere es neu; um sie zu behalten, kopiere den Target-Ordner unter "
            "einem eigenen Namen und exportiere ihn als neues Pack"),
        "packs.changed.knowledge": (
            "seine Dateien sind nicht mehr die signierten und geprüften, deshalb werden seine Seiten nicht "
            "importiert. Um die Änderungen rückgängig zu machen, deinstalliere es und installiere es neu; um deine "
            "Fassung zu teilen, exportiere sie als neues Wissens-Pack"),
        "packs.changed.pack": (
            "seine Dateien sind nicht mehr die signierten und geprüften, deshalb gilt es nicht als das signierte "
            "Pack. Deinstalliere es und installiere es neu"),
        "packs.index.no_url": "community_index_url ist leer",
        "packs.links.folder": "community/knowledge ist ein Link",
        "packs.links.some": "{count} Link(s) in community/knowledge ({names})",
        "packs.links": (
            "{what}: übergangen, deshalb werden die Packs und Dateien dahinter weder gelistet noch importiert; das "
            "Framework folgt nie einem Link aus seinen eigenen Ordnern heraus: Was installiert und geprüft ist, muss "
            "bleiben, wo es geprüft wurde, und ein Link kann überallhin zeigen. Verschiebe den Ordner dorthin, statt "
            "ihn zu verlinken."),
        "packs.group.taken": (
            "Den Ordner „{group}“ belegt das Pack {id} {version} ({kind}), installiert, bevor Wissen in Themenordner "
            "sortiert wurde ({folder}). Deinstalliere dieses Pack oder installiere es neu (es zieht dann in seinen "
            "eigenen Themenordner), und installiere danach dieses hier."),
        "packs.group.taken_choose": (
            "Den Ordner „{group}“ belegt das Pack {id} {version} ({kind}), installiert, bevor Wissen in Themenordner "
            "sortiert wurde ({folder}). Deinstalliere dieses Pack oder installiere es neu (es zieht dann in seinen "
            "eigenen Themenordner), und installiere danach dieses hier; oder wähle einen anderen Themennamen."),
        "packs.sort.rejected": (
            "{file} lässt sich nicht einsortieren: Es ist keine Wissensdatei, die das Framework "
            "importiert:\n{problems}"),
        "packs.sort.pages": (
            "{count} Seite(n); zuerst wird die Wissensbasis als Schnappschuss gesichert, dann werden sie importiert "
            "({group})"),
        "packs.index.none": "Kein Community-Index: {why}",
        "packs.index.version": "Signierter Index, Version {version} ({source}).",
        "packs.index.fetched": "geholt",
        "packs.index.cached": "zwischengespeichert",
        "packs.rejected": "Das Pack {id} ({kind}) wurde abgelehnt und entfernt:\n{problems}",
        "packs.author.sent": "gesendet vom Schlüssel {signer} (verschlüsseltes Pack)",
        "packs.author.signed": "signiert mit dem Autorenschlüssel {signer}",
        "packs.author.first": "signiert mit dem Autorenschlüssel {signer} (erstes Pack dieses Autors hier)",
        "packs.file.invalid": "{file}: ungültig ({why})",
        "packs.recipe.id": "{file}: Die ID {id} weicht von der Pack-ID ab",
        "packs.file.is_link": "{file}: ein Link, keine Datei",
        "packs.file.no_pages": "{file}: erwartet wird eine Liste von Einträgen {fields}, jeder mit seiner Quelle",
        "packs.excerpts": "die Auszüge des Packs {id} ({kind})",
        "packs.excerpts.no_base": "nicht entfernt: Die Wissensbasis ist nicht verfügbar",
        "packs.excerpts.unwritten": "nicht entfernt: Die Wissensbasis ließ sich nicht beschreiben",
        "packs.is_revoked": "zurückgezogen: {why}",
        "packs.note.belongs": "wohin seine Seiten gehören: {group}; ein Empfänger findet sie dort",
        "packs.would_reject": "Das Pack würde abgelehnt:\n{problems}",
        "packs.note.stale":
            "{names} weggelassen: Es gibt keinen Wissens-Schnappschuss ({snapshot}), zu dem sie gehören",
        "packs.note.own_target": (
            "das Target {target} ist dein eigenes: Exportiere es auch ({command}), sonst können andere dieses Rezept "
            "nicht bauen"),
        "packs.sync.changed": (
            "{pack}: Seine Dateien haben sich seit der Installation geändert, deshalb wird es nicht importiert (die "
            "Prüfung der installierten Packs zeigt es): {why}"),
        "packs.sync.failed": "{pack}: nicht importiert ({why})",
        "packs.sync.not_again": "{pack}: nicht noch einmal importiert",
        "packs.label.knowledge": "Wissens-Pack {name}",
        "packs.label.target": "das Wissen des Target-Packs {name}",
        "packs.sync.no_list": "{pack}: keine Liste von Seiten",
        "packs.sync.some": (
            "{pack}: {count} Seite(n) noch nicht importiert; beim nächsten Start der Wissensbasis wird es wieder "
            "versucht"),
        "packs.sync.older": (
            "{pack}: Die Auszüge seiner älteren Version ließen sich noch nicht entfernen; beim nächsten Start der "
            "Wissensbasis wird es wieder versucht"),
        "packs.pr.ditto":
            "{name} ist eine Datei von Dittos Archiv, deine eigene und kein Paket: Sie geht nie an die Community.",
        "packs.pr.login": "Die GitHub CLI ist nicht angemeldet („{command}“).",
        "packs.pr.failed": "Die GitHub CLI konnte den Pull Request nicht öffnen ({why}).",
        "packs.pr.browser": (
            "{url} ist in deinem Browser geöffnet: Zieh {file} (in {folder}) auf die Seite und schlage die Änderung "
            "vor; GitHub forkt das Repository für dich."),
        "packs.pr.opened": "Pull Request geöffnet: {url}",
        "packs.kind.unknown": "Unbekannte Pack-Art {kind}.",
        "packs.id.invalid": "Ungültige ID {id} ({kind}).",
        "packs.export.stale": (
            "{folder}/{name} ließ sich nicht aus der Kopie für den Export entfernen; der Export hält an, damit keine "
            "veraltete Lizenzdatei hinausgeht."),
        "packs.revoked.target": (
            "Das Target {target} wurde vom Community-Index zurückgezogen ({why}); es wird nicht gebaut. Entferne den "
            "Ordner {folder}."),
        "packs.trust.local": (
            "Das Target {target} wurde aus einer Datei importiert, die nicht im signierten Community-Index steht "
            "(Vertrauen: lokal); niemand hat seine Skripte geprüft."),
        "packs.trust.ai": (
            "Das Target {target} wurde von einer KI erstellt und ist auf echter Hardware ungetestet "
            "(Unterstützungsgrad Community); sein Build-Image wird mit Netzzugang auf diesem Rechner gebaut, aus dem "
            "Basis-Image und den Hersteller-Quellen, die sein Dockerfile nennt."),
        "packs.index.sig": "index.json.sig ist keine gültige Signaturdatei.",
        "packs.index.invalid": "Der Community-Index ist ungültig: {why}",
        "packs.index.unset": "Kein Community-Index eingerichtet (Einstellung community_index_url).",
        "packs.index.no_keys": (
            "Diese Version liefert keine vertrauenswürdigen Community-Schlüssel mit (configs/community_keys.yml), "
            "deshalb lässt sich kein Community-Index prüfen."),
        "packs.index.older": (
            "Der geladene Community-Index (Version {version}) ist älter als der zwischengespeicherte (Version "
            "{cached}); er wurde abgelehnt."),
        "packs.exists.knowledge": (
            "{folder} gibt es schon (das Wissens-Pack {name}); entferne es zuerst, um {id} noch einmal zu "
            "installieren."),
        "packs.exists": "{folder} gibt es schon; entferne es zuerst, um {id} zu installieren.",
        "packs.belongs.one": (
            "Wissen gehört immer zu einem Thema oder einem Target: Nenne eines davon (ein Thema wie llama.cpp oder "
            "ein Target wie Rockchip), nicht beide."),
        "packs.belongs.no_target": (
            "Auf diesem Rechner gibt es kein Target „{target}“; nenne stattdessen ein Thema oder installiere zuerst "
            "das Target."),
        "packs.sort.unknown": "Es gibt keine lose Wissensdatei „{file}“.",
        "packs.sort.large": "{file} ist größer, als ein Wissens-Pack sein darf.",
        "packs.sort.swarm": (
            "{file} hat das alte Format „swarm“, das nicht mehr gelesen wird (keine echte Verschlüsselung, keine "
            "Echtheit); bitte stattdessen um ein signiertes Wissens-Pack."),
        "packs.index.not_updated":
            "Der Community-Index ließ sich nicht aktualisieren ({why}); nichts wurde installiert.",
        "packs.index.no_pack": "Im Community-Index gibt es kein Pack „{id}“ ({kind}).",
        "packs.revoked.pack": "{kind} {id} {version} wurde zurückgezogen: {why}",
        "packs.index.belongs": (
            "Das Pack passt nicht zu seinem Eintrag im Index: Laut Eintrag gehört es hierhin: {entry}; laut Pack "
            "hierhin: {pack}."),
        "packs.file.large": "{file} ist größer, als ein Pack sein darf.",
        "packs.senders.plain": (
            "Vertrauenswürdige Absender gelten nur für verschlüsselte Packs; dieses Pack ist nicht verschlüsselt "
            "(die Signatur seines Autors steht in der Zusammenfassung)."),
        "packs.index.differs": "Das Pack passt nicht zu seinem Eintrag im Index (Art, ID oder Version weichen ab).",
        "packs.note.target_missing":
            "das Target {target} ist hier nicht installiert; seine Seiten findest du trotzdem unter diesem Target",
        "packs.exists.version": "{folder} gibt es schon; entferne es zuerst, um {id} {version} zu installieren.",
        "packs.note.snapshot": (
            "sein Wissens-Schnappschuss ({count} Seite(n)) wird in deine Wissensbasis unter dem Target {target} "
            "importiert; vorher wird sie als Schnappschuss gesichert"),
        "packs.target.taken": (
            "Das Target-Pack {id} hat denselben Namen wie das vorhandene Target {existing} (Groß-/Kleinschreibung "
            "und Trennzeichen zählen nicht); es wird nicht installiert."),
        "packs.revoked.not_installed": "Das Pack {id} ist zurückgezogen; es wird nicht installiert.",
        "packs.author.none": "von seinem Autor nicht signiert",
        "packs.author.unchecked":
            "signiert mit dem Autorenschlüssel {signer} (öffentlicher Schlüssel nicht dabei, nicht geprüft)",
        "packs.author.store": (
            "WARNUNG: signiert mit dem Schlüssel {signer}, aber der Speicher der gemerkten Autorenschlüssel ist "
            "beschädigt (aufgehoben als {file}.bad), deshalb ließ sich dieser Schlüssel nicht mit dem vergleichen, "
            "den „{author}“ früher benutzt hat"),
        "packs.author.other": (
            "WARNUNG: signiert mit dem Schlüssel {signer}, aber „{author}“ hat früher mit einem anderen Schlüssel "
            "signiert"),
        "packs.file.not_allowed": "{file}: in einem Pack dieser Art ({kind}) nicht erlaubt",
        "packs.note.recipe_target":
            "das Target {target} ist nicht installiert; installiere es, bevor du dieses Rezept baust",
        "packs.note.recipe_unchecked":
            "das Target {target} nennt keine gültigen Fähigkeiten; das Rezept wurde nicht geprüft",
        "packs.note.recipe_differs":
            "dein Target {target} weicht von dem ab, mit dem das Rezept gebaut wurde; die Ergebnisse können abweichen",
        "packs.file.no_json": "{file}: kein gültiges JSON",
        "packs.exists.dest": "{folder} gibt es schon.",
        "packs.not_installed": "Es ist kein Pack „{id}“ ({kind}) installiert.",
        "packs.base.off": (
            "Die Wissensbasis ist aus, deshalb ließen sich die Auszüge des Packs {id} ({kind}) nicht mit ihm "
            "entfernen; schalte sie zuerst ein."),
        "packs.base.unread": "Die Wissensbasis lässt sich gerade nicht lesen ({why}); nichts wird deinstalliert.",
        "packs.un.no_trash": "Der Papierkorb ist nicht verfügbar; nichts wurde deinstalliert.",
        "packs.un.no_audit": "Das Audit-Log ist nicht verfügbar, deshalb wurde nichts deinstalliert.",
        "packs.un.unrecorded": "Das Audit-Log kann die Deinstallation nicht festhalten; nichts wurde deinstalliert.",
        "packs.file.personal":
            "{file}: enthält personenbezogene Daten, die die Datenschutz-Bereinigung entfernen würde",
        "packs.file.private":
            "{file}: enthält Daten, die nur den Rechner angehen, von dem es kommt ({kinds}), Zeile {line}",
        "packs.belongs.kind": "Nur ein Wissens-Pack nennt ein Thema oder Target, kein Pack der Art {kind}.",
        "packs.note.left_out": (
            "{count} Seite(n) aus installierten Wissens-Packs der Community weggelassen; ihre Autoren teilen sie "
            "schon"),
        "packs.base.nothing": "Die Wissensbasis hat nichts zu exportieren.",
        "packs.note.sources":
            "jede Seite behält ihre Quelladresse; für die Seiten gelten weiter die Bedingungen ihrer Eigentümer",
        "packs.block.unknown": (
            "In {folder} gibt es keinen eigenen Baustein „{id}“ (ein installiertes Baustein-Pack teilt sein Autor "
            "schon)."),
        "packs.block.failed": "Der Baustein {id} lässt sich nicht exportieren: {why}",
        "packs.note.block":
            "ein Baustein enthält kein Programm und kein Modell: Seine Anleitung nennt, was die Person dafür auswählt",
        "packs.target.unknown": "Das Target „{target}“ gibt es nicht in {folder}.",
        "packs.target.foreign": (
            "Das Target {target} ist das Community-Pack von {author} (aus {source}) und wird schon geteilt; ein "
            "eigenes Target, das daraus entstand, behält dessen Autor und Lizenz."),
        "packs.note.web": (
            "knowledge/ enthält Seiten aus dem Web: Jede behält ihre Quelladresse, und die Lizenz des Packs gilt "
            "nicht für sie"),
        "packs.snapshot.unread": "{file} lässt sich nicht lesen; repariere oder entferne es vor dem Export.",
        "packs.snapshot.no_list": "{file} ist keine Liste von Seiten; repariere oder entferne es vor dem Export.",
        "packs.recipe.failed": "Aus {file} entsteht kein Rezept: {why}",
        "packs.file.binary": "{file} ist eine Binärdatei; Packs enthalten nur Text.",
        "packs.sync.no_service": (
            "Der Speicherdienst llmcf-store antwortet nicht; die Wissens-Packs werden importiert, sobald er es tut "
            "(beim nächsten Start)."),
        "packs.sync.gone": "{folder} ist kein installiertes Pack mit Wissen mehr.",
        "packs.sync.off": "Die Wissensbasis ist aus oder nicht offen, deshalb wurde nichts importiert.",
        "packs.pr.unset": (
            "Kein Community-Repository eingerichtet (Einstellung community_repo, owner/name); das Pack liegt fertig "
            "unter {path}."),
        "packs.private.mount": "ein Pfad auf einem Netzlaufwerk oder externen Datenträger",
        "packs.private.win_path": "ein Windows-Laufwerkspfad",
        "packs.private.share": "eine Windows-Netzwerkfreigabe",
        "packs.private.domain": "eine interne Domain",
        "packs.private.ssh_line": "eine Zeile einer SSH-Konfiguration",
        "packs.private.ssh_file": "die Schlüsseldatei eines ssh-Befehls",
        "packs.private.serial": "eine Seriennummer",
        "packs.private.machine": "eine Maschinen-ID oder UUID",
        "packs.private.host": "ein Rechnername",
        "packs.private.known_host": "ein Eintrag aus known_hosts",
        "packs.finding": "{file}:{line}: {kind}: `{proposal}`",
        "packs.finding.original": "{file}:{line}: {kind}: `{original}` -> `{proposal}`",
        "packs.asks.notice":
            "{licence} verlangt, dass der Copyright-Vermerk und dieser Erlaubnisvermerk jeder Kopie beiliegen",
        "packs.asks.bsd": (
            "{licence} verlangt, dass Kopien den Copyright-Vermerk, die Liste der Bedingungen und den "
            "Haftungsausschluss behalten"),
        "packs.asks.apache": (
            "{licence} verlangt, dass Empfänger eine Kopie der Lizenz bekommen und die Vermerke der NOTICE-Datei des "
            "Werks"),
        "packs.asks.mpl": (
            "{licence} verlangt, dass Empfänger erfahren, dass der Text unter ihr steht und wo sie eine Kopie "
            "bekommen"),
        "packs.asks.cc":
            "{licence} verlangt, dass Kopien die Lizenz oder ihre Adresse enthalten; das Pack enthält den Text",
        "packs.text.line": "{file}: {count} Seite(n) unter {licence}; {why}",
        "packs.text.included": (
            "Lizenztexte enthalten (LICENSES/, unverändert aus der SPDX License List {version}): {texts}; NOTICE "
            "führt jede Seite mit Quelladresse, Copyright-Zeile und Lizenz-ID auf"),
        "packs.text.pages": "{licence} für {count} Seite(n)",
        "packs.text.kept": "Lizenztexte beim Pack: {licences} ({folder})",
        "packs.text.kept_notice": "Lizenztexte beim Pack: {licences} ({folder}) und {notice}",
        "packs.text.no_licence": "{file}: kein Lizenztext ({pattern})",
        "packs.text.not_shipped":
            "{file}: {licence} ist keine Lizenz, deren kanonischen Text dieses Framework mitliefert",
        "packs.text.differs": "{file}: weicht vom kanonischen Text von {licence} ab (SPDX License List {version})",
        "packs.text.missing":
            "{count} Seite(n) stehen mit vollständigem Text unter {licence} im Pack, aber {file} fehlt",
        "packs.notice.missing": (
            "{file}: fehlt oder ist kein Text; sie muss jede vollständig enthaltene Seite unter einer Lizenz "
            "aufführen, die ihren Text verlangt"),
        "packs.notice.unlisted": (
            "{file} führt {count} vollständig enthaltene Seite(n) unter einer Lizenz nicht auf, die ihren Text "
            "verlangt"),
        "packs.text.linked": (
            "{count} Seite(n) unter {licence} nur als Adresse und kurze Fakten: Die Lizenz verlangt ihren Text bei "
            "jeder Kopie, und das Framework hat keinen kanonischen Text davon"),
        "packs.why.repo_page": (
            "eine Seite eines GitHub-Repositorys, die nicht sein Code ist (ein Issue, ein Pull Request, eine "
            "Diskussion, das Wiki, ein Release): Die Lizenz des Repositorys gilt nicht für sie"),
        "packs.why.no_text": (
            "die Lizenz {licence} verlangt ihren Text bei jeder Kopie, und das Framework hat keinen kanonischen Text "
            "davon, den es der Seite beilegen könnte"),
        "packs.why.open": "die Lizenz {licence} erlaubt die Weitergabe des Textes",
        "packs.why.open.credit": "die Lizenz {licence} erlaubt die Weitergabe des Textes mit Namensnennung",
        "packs.why.open.text": "die Lizenz {licence} erlaubt die Weitergabe des Textes und ihres Lizenztextes",
        "packs.why.open.both":
            "die Lizenz {licence} erlaubt die Weitergabe des Textes mit Namensnennung und ihrem Lizenztext",
        "packs.why.copyleft": (
            "die Lizenz {licence} braucht den ganzen Lizenztext und die Quelle bei jeder Kopie, was ein Pack aus "
            "Auszügen nicht zusagt"),
        "packs.why.restricted":
            "die Lizenz {licence} erlaubt die Weitergabe geänderter oder kommerzieller Kopien nicht",
        "packs.why.other_file": "die Lizenzdatei des Repositorys nennt eine Lizenz, die das Framework nicht kennt",
        "packs.why.other_page": "die Seite nennt eine Lizenz, die das Framework nicht kennt",
        "packs.why.code": (
            "Code, dessen Lizenzdatei im Repository nicht Teil des Crawls war; ohne Lizenz sind alle Rechte "
            "vorbehalten"),
        "packs.why.copyright": "ein Copyright-Vermerk und keine Lizenz, die die Weitergabe des Textes erlaubt",
        "packs.why.unknown": "keine Lizenz gefunden, die Bedingungen sind also unbekannt",
        "packs.why.private": (
            "deine eigene gespeicherte Kopie einer Seite, die sich nicht crawlen ließ: privat, sie bleibt auf diesem "
            "Rechner und wird nie geteilt"),
        "packs.why.pack":
            "eine Seite eines installierten Wissens-Packs: Ihr Autor teilt sie, sie wird nicht noch einmal exportiert",
        "packs.why.docs": "die eigenen Dokumente des Frameworks: Jede Installation indexiert sie selbst",
        "packs.why.linked": "als Link und kurze Fakten geteilt",
        "packs.installed_in": "{kind} {id} installiert in {folder}.",
    },
}
