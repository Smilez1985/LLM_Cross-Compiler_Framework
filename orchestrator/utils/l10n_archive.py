"""
Texts of Ditto's archive window (Ditto > Ditto's Archive...; `llm-cli ditto archive`), English and German.
LocalizationManager merges them (localization.TEXT_MODULES); a key that exists already is refused there. Every key has
the same {placeholders} in both languages. German addresses the person with "du" in two texts; FORMAL has their "Sie"
form. Imports nothing.
"""

TEXTS = {
    "en": {
        "archive.menu": "Ditto's Archive...",
        "archive.title": "Ditto's archive",
        "archive.intro": "What Ditto learned from tool results: builds that passed their functional test and pages of "
                         "manufacturers. An entry is a claim until it is confirmed. The person confirms at will; "
                         "Ditto confirms by itself only when enough independent sources (different domains) say the "
                         "same.",
        "archive.loading": "Reading the archive ...",
        "archive.failed": "The archive could not be read: {reason}",
        "archive.overview": "{entries} entries, {confirmed} confirmed, {copies} copies kept. Level {level}: Ditto "
                            "confirms an entry by itself with {needed} independent sources.",
        "archive.empty": "Nothing here yet. A build that passed its functional test, or a manufacturer's own page "
                         "found in the knowledge base, teaches the archive.",
        "archive.search.placeholder": "Search the archive",
        "archive.search": "Search",
        "archive.confirmed_only": "Confirmed only",
        "archive.show_copies": "Show the copies of replaced entries",
        "archive.status.all": "All entries",
        "archive.status.unconfirmed": "Not confirmed",
        "archive.status.confirmed": "Confirmed",
        "archive.col.status": "Status",
        "archive.col.ground": "Ground",
        "archive.col.sources": "Sources",
        "archive.col.key": "Key",
        "archive.col.text": "Sentence",
        "archive.col.updated": "Updated",
        "archive.state.unconfirmed": "not confirmed",
        "archive.state.confirmed": "confirmed by {who}",
        "archive.state.copy": "copy",
        "archive.who.person": "the person",
        "archive.who.ditto": "Ditto",
        "archive.ground.sources": "several sources",
        "archive.ground.vendor": "manufacturer's page",
        "archive.ground.tested": "passed a test",
        "archive.confirm": "Confirm",
        "archive.unconfirm": "Take Confirmation Back",
        "archive.delete": "Delete...",
        "archive.undo": "Undo Replacement...",
        "archive.refresh": "Refresh",
        "archive.close": "Close",
        "archive.level.label": "Level:",
        "archive.level.low": "Low: 3 sources",
        "archive.level.mid": "Mid: 5 sources",
        "archive.level.high": "High: 7 sources",
        "archive.level.apply": "Set Level",
        "archive.level.saved": "Level: {level}",
        "archive.level.not_saved": "The level holds for this run but could not be saved.",
        "archive.answers": "Take proven facts from Ditto's answers",
        "archive.answers.tip": "After an answer that rested on public web pages of the knowledge base, Ditto's model "
                               "is asked once more which facts those pages state. The framework checks each one "
                               "against the stored page and takes it in unconfirmed.",
        "archive.answers.on": "Proven facts of Ditto's answers enter the archive, unconfirmed.",
        "archive.answers.off": "Ditto's answers teach the archive nothing; tool results still do.",
        "archive.answers.not_saved": "The choice holds for this run but could not be saved.",
        "archive.detail.empty": "Select an entry to see it in full.",
        "archive.detail": "{entry}\n{text}\nGround: {ground}; {sources} independent source(s)\n"
                          "Confirmed by: {who}\nEvidence:\n{evidence}",
        "archive.detail.copy": "Kept when a newer entry replaced it ({when}); undoing the replacement brings it back.",
        "archive.detail.nothing": "none",
        "archive.detail.maker": "The value is the manufacturer's own: {maker}",
        # the variants of an entry (Core/archive_variants.py): deviations with their reason
        "archive.variant.label": "Variant of the entry:",
        "archive.variant.confirm": "Confirm Variant",
        "archive.variant.unconfirm": "Take Back",
        "archive.variant.delete": "Remove Variant...",
        "archive.variant.none": "Select an entry with a variant first.",
        "archive.variant.delete.ask": "Remove this variant? The entry itself stays.\n\n{entry}\n{value}\n{text}",
        "archive.variant.head": "Variant, kept apart: {value} ({sources} independent source(s), {status})",
        "archive.variant.reason": "Why it differs: {why}",
        "archive.variant.no_reason": "reason unknown",
        "archive.variant.applies": "Applies to {scope} {name}: {fact}",
        "archive.variant.scope.board": "the board",
        "archive.variant.scope.chip": "the chip",
        "archive.variant.scope.kernel": "the kernel",
        "archive.variant.scope.distribution": "the distribution",
        "archive.variant.scope.version": "the version",
        "archive.variant.scope.other": "the case",
        "archive.variant.state": "State: {state}",
        "archive.variant.state_fact": "State: {state}: {fact}",
        "archive.variant.state.unknown": "unknown",
        "archive.variant.state.works": "works",
        "archive.variant.state.works.since": "works with {version}",
        "archive.variant.state.broken": "broken",
        "archive.variant.state.broken.since": "broken since {version}",
        "archive.variant.fact": "{text} ({origin}: {address})",
        # how a fork a variant comes from differs from its upstream (Core/upstream_forks.py)
        "archive.fork.head": "Fork {fork} (branch {branch}) of {upstream}, read on {day}: {address}",
        "archive.fork.base": "Made on the upstream commit {commit}, of {day}; {ahead} commits of its own, {behind} "
                             "upstream commits behind",
        "archive.fork.older": "Made for an older version: the framework's version {version} has {count} commits it was "
                              "made without",
        "archive.fork.newer": "Made on a version newer than the framework's {version}, by {count} commits",
        "archive.fork.same": "Made on the framework's version {version}",
        "archive.fork.files": "Changed files ({count}): {items}",
        "archive.fork.files.least": "Changed files (at least {count}): {items}",
        "archive.fork.commits": "Its newest commits (of {count}): {items}",
        "archive.fork.more": "; and {count} more",
        "archive.origin.vendor": "manufacturer",
        "archive.origin.repository": "repository",
        "archive.origin.issue": "issue",
        "archive.origin.pull_request": "pull request",
        "archive.origin.forum": "forum",
        "archive.origin.other": "other page",
        "archive.origin.build": "build",
        "archive.origin.test": "test",
        "archive.origin.taken": "{origin}, {state} when read on {day}",
        "archive.origin.state.open": "open",
        "archive.origin.state.closed": "closed",
        "archive.origin.state.merged": "merged",
        "archive.select_first": "Select an entry first.",
        "archive.undo.none": "There is nothing to undo for this entry.",
        "archive.delete.ask": "Delete this entry?\n\n{entry}\n{text}",
        "archive.undo.ask": "Undo the replacement of {entry}? The earlier, confirmed text becomes the entry again, and "
                            "the newer text becomes the copy.",
        "archive.done": "Done: {entry}",
        "archive.deleted": "Deleted: {entry}",
        # the archive's export in its Markdown form (Core/archive_markdown.py)
        "archive.export": "Export as Markdown...",
        "archive.export.to": "Choose the folder for the export",
        "archive.export.running": "Exporting the archive as Markdown...",
        "archive.export.done": "Exported to {folder} (entries: {entries}, topics: {topics}). Open index.md there in "
                               "any editor, or open the folder as a vault in Obsidian. The archive itself is "
                               "unchanged.",
        "archive.export.copies": "Copies kept for undoing a replacement are not in the export: {copies}.",
        "archive.export.failed": "The export could not be written: {reason}",
        # snapshots of the whole archive (Core/archive_snapshots.py)
        "archive.snap.make": "Make Snapshot",
        "archive.snap.making": "Making a snapshot of the archive...",
        "archive.snap.made": "Snapshot made: {name}",
        "archive.snap.restore": "Restore Snapshot...",
        "archive.snap.none": "There is no snapshot of the archive yet.",
        "archive.snap.choose": "Snapshot to restore:",
        "archive.snap.item": "{taken}, {size}: {name} ({what})",
        "archive.snap.reading": "Reading the snapshot...",
        "archive.snap.ask": "Restore the archive from {name}?\n\nIn the snapshot: entries {entries}, confirmed "
                            "{confirmed}, copies {copies}\nIn the archive now: entries {now}, confirmed "
                            "{now_confirmed}, copies {now_copies}\n\nThe snapshot replaces the whole archive. What "
                            "it holds now is saved as a snapshot first.",
        "archive.snap.again": "It was made with other search data, so every text is embedded again; this can take "
                              "a while.",
        "archive.snap.restoring": "Restoring the archive...",
        "archive.snap.restored": "Restored from {name}: entries {entries}, copies {copies}.",
        "archive.snap.backup": "What it held before is in the snapshot {backup}.",
        "archive.snap.failed": "The snapshot step did not work: {reason}",
        # the model ranking of the expert (Core/model_ranking.py)
        "archive.ranking.label": "Model ranking:",
        "archive.ranking.source.lmarena": "LMArena (CC BY 4.0)",
        "archive.ranking.source.epoch": "Epoch AI (CC BY 4.0)",
        "archive.ranking.source.artificial_analysis": "Artificial Analysis (your own key)",
        "archive.ranking.fetch": "Fetch",
        "archive.ranking.fetching": "Fetching the model ranking...",
        # the archive as a file (Core/archive_file.py, gui/archive_import_dialog.py)
        "archive.origin.unchecked": "{origin}, unchecked, from {file}",
        "archive.foreign": "It rests on another computer's file alone, unchecked here: {file}",
        "pilot.claim.foreign": (
            "The entry comes from another computer's file ({file}). Its sources are unchecked here and count "
            "as none."),
        "archive.file.export": "Export as File...",
        "archive.file.import": "Import File...",
        "archive.file.remove": "Remove a File's Entries...",
        "archive.file.export.to": "Choose the folder for the file",
        "archive.file.exporting": "Writing the archive's file...",
        "archive.file.exported": (
            "Exported to {path}: entries {entries}, copies {copies}, signed with your own key. The file is for "
            "another computer of yours or a backup; it can name your own modules."),
        "archive.file.choose": "Choose the file of the archive",
        "archive.file.kind": "File of Ditto's archive",
        "archive.file.reading": "Checking the file...",
        "archive.file.title": "Import a file into Ditto's archive",
        "archive.file.head": "{name}, written {created} by version {version}",
        "archive.file.own": (
            "Signed with your own key ({signer}): your confirmations, the builds and tests, and the copies "
            "come with it."),
        "archive.file.foreign": (
            "Signed with another key ({signer}): every entry comes in unconfirmed, and its sources count for "
            "nothing until this computer finds them itself. If it is your own file from another computer, this "
            "computer's vault needs the same signing key."),
        "archive.file.unsigned": (
            "Not signed: every entry comes in unconfirmed, and its sources count for nothing until this "
            "computer finds them itself."),
        "archive.file.count": "{action}: {count}",
        "archive.file.confirmed": "Your confirmations that hold here: {count}",
        "archive.file.copies": "Copies for undoing left out: {count}",
        "archive.file.col.action": "What it does",
        "archive.file.col.key": "Key",
        "archive.file.col.text": "Sentence",
        "archive.file.col.why": "Why",
        "archive.file.action.new": "New entry",
        "archive.file.action.joins": "Joins an entry",
        "archive.file.action.variant": "New variant",
        "archive.file.action.known": "Known already",
        "archive.file.action.copy": "Copy for undoing",
        "archive.file.action.no_place": "No place here",
        "archive.file.action.refused": "Refused by the checks",
        "archive.file.ask": (
            "Take these entries into the archive? What it holds now is saved as a snapshot first, and no entry "
            "is replaced."),
        "archive.file.nothing": "The file brings nothing new.",
        "archive.file.take": "Import",
        "archive.file.cancel": "Cancel",
        "archive.file.taking": "Taking the entries in...",
        "archive.file.taken": "Taken in: {name}",
        "archive.file.none": "The archive holds nothing unchecked from a file.",
        "archive.file.which": "File whose entries are removed:",
        "archive.file.item": "{name} (entries that rest on it alone: {alone}, others it adds to: {beside})",
        "archive.file.remove.ask": (
            "Remove what {name} brought?\n\nEntries that rest on it alone and are removed: {alone}, confirmed "
            "by you: {confirmed}\nOther entries that lose what it added: {beside}\n\nWhat the archive holds "
            "now is saved as a snapshot first."),
        "archive.file.removing": "Removing what the file brought...",
        "archive.file.removed": "Removed {name}: entries and copies removed {removed}, changed {changed}.",
        "archive.file.failed": "The step with the file did not work: {reason}",
        "archive.ranking.failed": "The model ranking could not be fetched: {reason}",
        "archive.expert.label": "Expert (provider:model):",
        "archive.expert.effort": "The expert's effort",
        "archive.expert.effort_default": "medium (default)",
        "archive.expert.set": "Set Expert",
        "archive.expert.refused": "This model cannot be the expert: {reason}",
        # the question before a value of an unconfirmed entry is used (gui/claim_question.py)
        "pilot.claim.title": "An unconfirmed claim of Ditto's archive",
        "pilot.claim.title_variant": "Ditto's archive knows a variant for this hardware",
        "pilot.claim.text_confirmed": "Ditto would fill {field} of the format {format} with:\n{value}\n\nThe value "
                                      "rests on a confirmed entry of Ditto's archive.\n\nThe entry ({entry}):\n{text}"
                                      "\n\nIts sources:\n{evidence}\n\nUse it, or leave the field empty.",
        "pilot.claim.variant": "A variant applies to this hardware: {value}\n{text}",
        "pilot.claim.use_variant": "Take the variant {value}",
        "pilot.claim.text": "Ditto would fill {field} of the format {format} with:\n{value}\n\nThe value rests on an "
                            "entry of Ditto's archive that is not confirmed: {have} of {needed} independent domains "
                            "say it.{competing}\n\nThe entry ({entry}):\n{text}\n\nIts sources:\n{evidence}\n\n"
                            "Use it as it is, confirm it once you have checked its sources, or leave the field empty.",
        "pilot.claim.competing": " Other values were found for it as well ({count}).",
        "pilot.claim.no_evidence": "(none)",
        "pilot.claim.use": "Use it",
        "pilot.claim.confirm": "Checked: confirm and use",
        "pilot.claim.skip": "Do not use it",
        "pilot.claim.failed": "The entry could not be confirmed: {reason}",
        "pilot.claim.expert": "Ask the Expert...",
        "pilot.claim.after_expert": "The expert's verdict, accepted by you:\n{verdict}\n\n",
        "archive.ask_expert": "Ask the Expert...",
        "expert.title": "Ask the expert",
        "expert.entry": "The entry ({entry}):\n{text}\nValue: {value}\n\nIts sources:\n{evidence}",
        "expert.checking": "Checking the expert ...",
        "expert.max_output": "The most output tokens for this call:",
        "expert.max_searches": "The most web searches for this call:",
        "expert.not_set": "not set",
        "expert.plan.waiting": "Enter the numbers for this call to see what is sent and the most it can cost.",
        "expert.plan.building": "Preparing the call ...",
        "expert.plan.failed": "The expert cannot be asked: {reason}",
        "expert.ask": "Ask the Expert",
        "expert.asking": "The expert is answering ...",
        "expert.failed": "The expert's call failed: {reason}",
        "expert.accept": "Accept",
        "expert.accept_corrected": "Accept the Corrected Value",
        "expert.accepted": "Accepted: {entry}, confirmed by you.",
        "expert.accept_failed": "The verdict could not be accepted: {reason}",
        "expert.close": "Close",
        "expert.without_balance": "Ask without a confirmed balance",
        "archive.balance.label": "Balance of the expert's account:",
        "archive.balance.refresh": "Refresh",
        "archive.balance.reading": "Reading the balance ...",
        "archive.balance.failed": "The balance could not be read: {reason}",
    },
    "de": {
        "archive.menu": "Dittos Archiv ...",
        "archive.title": "Dittos Archiv",
        "archive.intro": "Was Ditto aus Tool-Ergebnissen gelernt hat: Builds, die ihren Funktionstest bestanden haben, "
                         "und Seiten von Herstellern. Ein Eintrag ist eine Behauptung, bis er bestätigt ist. Die "
                         "Person bestätigt nach Belieben; Ditto bestätigt nur von selbst, wenn genug unabhängige "
                         "Quellen (verschiedene Domains) dasselbe sagen.",
        "archive.loading": "Das Archiv wird gelesen ...",
        "archive.failed": "Das Archiv konnte nicht gelesen werden: {reason}",
        "archive.overview": "{entries} Einträge, {confirmed} bestätigt, {copies} Kopien aufbewahrt. Stufe {level}: "
                            "Ditto bestätigt einen Eintrag von selbst mit {needed} unabhängigen Quellen.",
        "archive.empty": "Noch nichts hier. Ein Build, der seinen Funktionstest bestanden hat, oder eine Herstellerseite "
                         "aus der Wissensbasis lehrt das Archiv.",
        "archive.search.placeholder": "Im Archiv suchen",
        "archive.search": "Suchen",
        "archive.confirmed_only": "Nur bestätigte",
        "archive.show_copies": "Die Kopien ersetzter Einträge zeigen",
        "archive.status.all": "Alle Einträge",
        "archive.status.unconfirmed": "Nicht bestätigt",
        "archive.status.confirmed": "Bestätigt",
        "archive.col.status": "Status",
        "archive.col.ground": "Grundlage",
        "archive.col.sources": "Quellen",
        "archive.col.key": "Schlüssel",
        "archive.col.text": "Satz",
        "archive.col.updated": "Geändert",
        "archive.state.unconfirmed": "nicht bestätigt",
        "archive.state.confirmed": "bestätigt von {who}",
        "archive.state.copy": "Kopie",
        "archive.who.person": "der Person",
        "archive.who.ditto": "Ditto",
        "archive.ground.sources": "mehrere Quellen",
        "archive.ground.vendor": "Herstellerseite",
        "archive.ground.tested": "Test bestanden",
        "archive.confirm": "Bestätigen",
        "archive.unconfirm": "Bestätigung zurücknehmen",
        "archive.delete": "Löschen ...",
        "archive.undo": "Ersetzung rückgängig ...",
        "archive.refresh": "Aktualisieren",
        "archive.close": "Schließen",
        "archive.level.label": "Stufe:",
        "archive.level.low": "Niedrig: 3 Quellen",
        "archive.level.mid": "Mittel: 5 Quellen",
        "archive.level.high": "Hoch: 7 Quellen",
        "archive.level.apply": "Stufe setzen",
        "archive.level.saved": "Stufe: {level}",
        "archive.level.not_saved": "Die Stufe gilt für diesen Lauf, konnte aber nicht gespeichert werden.",
        "archive.answers": "Belegte Fakten aus Dittos Antworten übernehmen",
        "archive.answers.tip": "Nach einer Antwort, die sich auf öffentliche Webseiten der Wissensbasis stützte, wird "
                               "Dittos Modell noch einmal gefragt, welche Fakten diese Seiten aussagen. Das Framework "
                               "prüft jeden an der gespeicherten Seite und nimmt ihn unbestätigt auf.",
        "archive.answers.on": "Belegte Fakten aus Dittos Antworten kommen ins Archiv, unbestätigt.",
        "archive.answers.off": "Dittos Antworten lehren das Archiv nichts; Werkzeug-Ergebnisse weiterhin.",
        "archive.answers.not_saved": "Die Wahl gilt für diesen Lauf, ließ sich aber nicht speichern.",
        "archive.detail.empty": "Wähle einen Eintrag, um ihn ganz zu sehen.",
        "archive.detail": "{entry}\n{text}\nGrundlage: {ground}; {sources} unabhängige Quelle(n)\n"
                          "Bestätigt von: {who}\nBelege:\n{evidence}",
        "archive.detail.copy": "Aufbewahrt, als ein neuerer Eintrag ihn ersetzt hat ({when}); die Ersetzung rückgängig "
                               "zu machen bringt ihn zurück.",
        "archive.detail.nothing": "keine",
        "archive.detail.maker": "Der Wert ist der eigene des Herstellers: {maker}",
        # die Varianten eines Eintrags (Core/archive_variants.py): Abweichungen mit ihrem Grund
        "archive.variant.label": "Variante des Eintrags:",
        "archive.variant.confirm": "Variante bestätigen",
        "archive.variant.unconfirm": "Zurücknehmen",
        "archive.variant.delete": "Variante entfernen ...",
        "archive.variant.none": "Wähle zuerst einen Eintrag mit einer Variante aus.",
        "archive.variant.delete.ask":
            "Diese Variante entfernen? Der Eintrag selbst bleibt.\n\n{entry}\n{value}\n{text}",
        "archive.variant.head": "Variante, getrennt aufbewahrt: {value} ({sources} unabhängige Quelle(n), {status})",
        "archive.variant.reason": "Warum sie abweicht: {why}",
        "archive.variant.no_reason": "Grund unbekannt",
        "archive.variant.applies": "Gilt für {scope} {name}: {fact}",
        "archive.variant.scope.board": "das Board",
        "archive.variant.scope.chip": "den Chip",
        "archive.variant.scope.kernel": "den Kernel",
        "archive.variant.scope.distribution": "die Distribution",
        "archive.variant.scope.version": "die Version",
        "archive.variant.scope.other": "den Fall",
        "archive.variant.state": "Stand: {state}",
        "archive.variant.state_fact": "Stand: {state}: {fact}",
        "archive.variant.state.unknown": "unbekannt",
        "archive.variant.state.works": "funktioniert",
        "archive.variant.state.works.since": "funktioniert mit {version}",
        "archive.variant.state.broken": "funktioniert nicht mehr",
        "archive.variant.state.broken.since": "funktioniert nicht mehr seit {version}",
        "archive.variant.fact": "{text} ({origin}: {address})",
        "archive.fork.head": "Fork {fork} (Branch {branch}) von {upstream}, gelesen am {day}: {address}",
        "archive.fork.base": "Gebaut auf dem Upstream-Commit {commit}, vom {day}; {ahead} eigene Commits, {behind} "
                             "Upstream-Commits zurück",
        "archive.fork.older": "Für eine ältere Version gebaut: Der Version {version} des Frameworks gehören {count} "
                              "Commits an, die dem Fork fehlen",
        "archive.fork.newer": "Auf einer neueren Version gebaut als der des Frameworks ({version}), {count} Commits "
                              "weiter",
        "archive.fork.same": "Auf der Version {version} des Frameworks gebaut",
        "archive.fork.files": "Geänderte Dateien ({count}): {items}",
        "archive.fork.files.least": "Geänderte Dateien (mindestens {count}): {items}",
        "archive.fork.commits": "Seine neuesten Commits (von {count}): {items}",
        "archive.fork.more": "; und {count} weitere",
        "archive.origin.vendor": "Hersteller",
        "archive.origin.repository": "Repository",
        "archive.origin.issue": "Issue",
        "archive.origin.pull_request": "Pull Request",
        "archive.origin.forum": "Forum",
        "archive.origin.other": "andere Seite",
        "archive.origin.build": "Build",
        "archive.origin.test": "Test",
        "archive.origin.taken": "{origin}, {state} beim Lesen am {day}",
        "archive.origin.state.open": "offen",
        "archive.origin.state.closed": "geschlossen",
        "archive.origin.state.merged": "übernommen",
        "archive.select_first": "Wähle zuerst einen Eintrag.",
        "archive.undo.none": "Für diesen Eintrag gibt es nichts rückgängig zu machen.",
        "archive.delete.ask": "Diesen Eintrag löschen?\n\n{entry}\n{text}",
        "archive.undo.ask": "Die Ersetzung von {entry} rückgängig machen? Der frühere, bestätigte Text wird wieder der "
                            "Eintrag, und der neuere Text wird die Kopie.",
        "archive.done": "Erledigt: {entry}",
        "archive.deleted": "Gelöscht: {entry}",
        "archive.export": "Als Markdown exportieren ...",
        "archive.export.to": "Wähle den Ordner für den Export",
        "archive.export.running": "Das Archiv wird als Markdown exportiert ...",
        "archive.export.done": "Exportiert nach {folder} (Einträge: {entries}, Themen: {topics}). Öffne dort "
                               "index.md in einem beliebigen Editor, oder öffne den Ordner in Obsidian als Vault. "
                               "Das Archiv selbst ist unverändert.",
        "archive.export.copies": "Kopien, die zum Rückgängigmachen einer Ersetzung aufbewahrt sind, "
                                 "sind nicht im Export: {copies}.",
        "archive.export.failed": "Der Export konnte nicht geschrieben werden: {reason}",
        "archive.snap.make": "Schnappschuss machen",
        "archive.snap.making": "Das Archiv wird als Schnappschuss gesichert ...",
        "archive.snap.made": "Schnappschuss gemacht: {name}",
        "archive.snap.restore": "Schnappschuss wiederherstellen ...",
        "archive.snap.none": "Es gibt noch keinen Schnappschuss des Archivs.",
        "archive.snap.choose": "Schnappschuss, der wiederhergestellt wird:",
        "archive.snap.item": "{taken}, {size}: {name} ({what})",
        "archive.snap.reading": "Der Schnappschuss wird gelesen ...",
        "archive.snap.ask": "Das Archiv aus {name} wiederherstellen?\n\nIm Schnappschuss: Einträge {entries}, "
                            "bestätigt {confirmed}, Kopien {copies}\nJetzt im Archiv: Einträge {now}, bestätigt "
                            "{now_confirmed}, Kopien {now_copies}\n\nDer Schnappschuss ersetzt das ganze Archiv. "
                            "Sein jetziger Inhalt wird vorher als Schnappschuss gesichert.",
        "archive.snap.again": "Er entstand mit anderen Suchdaten, deshalb wird jeder Text neu eingebettet; das kann "
                              "eine Weile dauern.",
        "archive.snap.restoring": "Das Archiv wird wiederhergestellt ...",
        "archive.snap.restored": "Wiederhergestellt aus {name}: Einträge {entries}, Kopien {copies}.",
        "archive.snap.backup": "Der vorherige Inhalt liegt im Schnappschuss {backup}.",
        "archive.snap.failed": "Das hat mit dem Schnappschuss nicht geklappt: {reason}",
        "archive.ranking.label": "Rangliste der Modelle:",
        "archive.ranking.source.lmarena": "LMArena (CC BY 4.0)",
        "archive.ranking.source.epoch": "Epoch AI (CC BY 4.0)",
        "archive.ranking.source.artificial_analysis": "Artificial Analysis (dein eigener Key)",
        "archive.ranking.fetch": "Holen",
        "archive.ranking.fetching": "Die Rangliste der Modelle wird geholt ...",
        "archive.origin.unchecked": "{origin}, ungeprüft, aus {file}",
        "archive.foreign": "Beruht allein auf der Datei eines anderen Rechners, hier ungeprüft: {file}",
        "pilot.claim.foreign": (
            "Der Eintrag stammt aus der Datei eines anderen Rechners ({file}). Seine Quellen sind hier "
            "ungeprüft und zählen nicht."),
        "archive.file.export": "Als Datei exportieren ...",
        "archive.file.import": "Datei importieren ...",
        "archive.file.remove": "Einträge einer Datei entfernen ...",
        "archive.file.export.to": "Ordner für die Datei",
        "archive.file.exporting": "Die Datei des Archivs wird geschrieben ...",
        "archive.file.exported": (
            "Exportiert nach {path}: Einträge {entries}, Kopien {copies}, signiert mit deinem eigenen "
            "Schlüssel. Die Datei ist für einen anderen Rechner von dir oder als Sicherung; sie kann deine "
            "eigenen Module nennen."),
        "archive.file.choose": "Datei des Archivs auswählen",
        "archive.file.kind": "Datei von Dittos Archiv",
        "archive.file.reading": "Die Datei wird geprüft ...",
        "archive.file.title": "Eine Datei in Dittos Archiv importieren",
        "archive.file.head": "{name}, geschrieben {created} von Version {version}",
        "archive.file.own": (
            "Signiert mit deinem eigenen Schlüssel ({signer}): Deine Bestätigungen, die Builds und Tests und "
            "die Kopien kommen mit."),
        "archive.file.foreign": (
            "Signiert mit einem anderen Schlüssel ({signer}): Jeder Eintrag kommt unbestätigt, und seine "
            "Quellen zählen nicht, bis dieser Rechner sie selbst findet. Ist es deine eigene Datei von einem "
            "anderen Rechner, braucht der Tresor hier denselben Signaturschlüssel."),
        "archive.file.unsigned": (
            "Nicht signiert: Jeder Eintrag kommt unbestätigt, und seine Quellen zählen nicht, bis dieser "
            "Rechner sie selbst findet."),
        "archive.file.count": "{action}: {count}",
        "archive.file.confirmed": "Deine Bestätigungen, die hier gelten: {count}",
        "archive.file.copies": "Kopien zum Rückgängigmachen, die wegbleiben: {count}",
        "archive.file.col.action": "Was er tut",
        "archive.file.col.key": "Schlüssel",
        "archive.file.col.text": "Satz",
        "archive.file.col.why": "Warum",
        "archive.file.action.new": "Neuer Eintrag",
        "archive.file.action.joins": "Ergänzt einen Eintrag",
        "archive.file.action.variant": "Neue Variante",
        "archive.file.action.known": "Schon bekannt",
        "archive.file.action.copy": "Kopie zum Rückgängigmachen",
        "archive.file.action.no_place": "Kein Platz hier",
        "archive.file.action.refused": "Von den Prüfungen abgelehnt",
        "archive.file.ask": (
            "Diese Einträge ins Archiv aufnehmen? Der jetzige Inhalt wird vorher als Schnappschuss gesichert, "
            "und kein Eintrag wird ersetzt."),
        "archive.file.nothing": "Die Datei bringt nichts Neues.",
        "archive.file.take": "Importieren",
        "archive.file.cancel": "Abbrechen",
        "archive.file.taking": "Die Einträge werden aufgenommen ...",
        "archive.file.taken": "Aufgenommen: {name}",
        "archive.file.none": "Das Archiv enthält nichts Ungeprüftes aus einer Datei.",
        "archive.file.which": "Datei, deren Einträge entfernt werden:",
        "archive.file.item": (
            "{name} (Einträge, die allein darauf beruhen: {alone}, andere, die sie ergänzt: {beside})"),
        "archive.file.remove.ask": (
            "Entfernen, was {name} gebracht hat?\n\nEinträge, die allein darauf beruhen und entfernt werden: "
            "{alone}, von dir bestätigt: {confirmed}\nAndere Einträge, die das Ergänzte verlieren: "
            "{beside}\n\nDer jetzige Inhalt des Archivs wird vorher als Schnappschuss gesichert."),
        "archive.file.removing": "Was die Datei gebracht hat, wird entfernt ...",
        "archive.file.removed": "{name} entfernt: Einträge und Kopien entfernt {removed}, geändert {changed}.",
        "archive.file.failed": "Das hat mit der Datei nicht geklappt: {reason}",
        "archive.ranking.failed": "Die Rangliste der Modelle konnte nicht geholt werden: {reason}",
        "archive.expert.label": "Experte (provider:model):",
        "archive.expert.effort": "Aufwand des Experten",
        "archive.expert.effort_default": "medium (Vorgabe)",
        "archive.expert.set": "Experten setzen",
        "archive.expert.refused": "Dieses Modell kann nicht der Experte sein: {reason}",
        "pilot.claim.title": "Eine unbestätigte Aussage aus Dittos Archiv",
        "pilot.claim.title_variant": "Dittos Archiv kennt eine Variante für diese Hardware",
        "pilot.claim.text_confirmed": "Ditto würde {field} des Formats {format} so füllen:\n{value}\n\nDer Wert beruht "
                                      "auf einem bestätigten Eintrag in Dittos Archiv.\n\nDer Eintrag ({entry}):\n"
                                      "{text}\n\nSeine Quellen:\n{evidence}\n\nVerwenden, oder das Feld leer lassen.",
        "pilot.claim.variant": "Für diese Hardware gilt eine Variante: {value}\n{text}",
        "pilot.claim.use_variant": "Variante {value} nehmen",
        "pilot.claim.text": "Ditto würde {field} des Formats {format} so füllen:\n{value}\n\nDer Wert beruht auf "
                            "einem Eintrag in Dittos Archiv, der nicht bestätigt ist: {have} von {needed} unabhängigen "
                            "Domains sagen es.{competing}\n\nDer Eintrag ({entry}):\n{text}\n\nSeine Quellen:\n"
                            "{evidence}\n\nSo verwenden, nach dem Prüfen der Quellen bestätigen, oder das Feld leer "
                            "lassen.",
        "pilot.claim.competing": " Dafür wurden auch andere Werte gefunden ({count}).",
        "pilot.claim.no_evidence": "(keine)",
        "pilot.claim.use": "Verwenden",
        "pilot.claim.confirm": "Geprüft: bestätigen und verwenden",
        "pilot.claim.skip": "Nicht verwenden",
        "pilot.claim.failed": "Der Eintrag konnte nicht bestätigt werden: {reason}",
        "pilot.claim.expert": "Experten fragen ...",
        "pilot.claim.after_expert": "Das Urteil des Experten, angenommen:\n{verdict}\n\n",
        "archive.ask_expert": "Experten fragen ...",
        "expert.title": "Den Experten fragen",
        "expert.entry": "Der Eintrag ({entry}):\n{text}\nWert: {value}\n\nSeine Quellen:\n{evidence}",
        "expert.checking": "Der Experte wird geprüft ...",
        "expert.max_output": "Höchstens so viele Ausgabe-Token für diesen Aufruf:",
        "expert.max_searches": "Höchstens so viele Websuchen für diesen Aufruf:",
        "expert.not_set": "nicht gesetzt",
        "expert.plan.waiting": "Die Zahlen für diesen Aufruf eintragen, um zu sehen, was gesendet wird und was es "
                               "höchstens kostet.",
        "expert.plan.building": "Der Aufruf wird vorbereitet ...",
        "expert.plan.failed": "Der Experte kann nicht gefragt werden: {reason}",
        "expert.ask": "Experten fragen",
        "expert.asking": "Der Experte antwortet ...",
        "expert.failed": "Der Aufruf des Experten ist fehlgeschlagen: {reason}",
        "expert.accept": "Annehmen",
        "expert.accept_corrected": "Korrigierten Wert annehmen",
        "expert.accepted": "Angenommen: {entry}, von dir bestätigt.",
        "expert.accept_failed": "Das Urteil konnte nicht angenommen werden: {reason}",
        "expert.close": "Schließen",
        "expert.without_balance": "Ohne bestätigtes Guthaben fragen",
        "archive.balance.label": "Guthaben des Kontos des Experten:",
        "archive.balance.refresh": "Aktualisieren",
        "archive.balance.reading": "Das Guthaben wird gelesen ...",
        "archive.balance.failed": "Das Guthaben konnte nicht gelesen werden: {reason}",
    },
}

# A text that addresses the person with "du" needs a "Sie" form here.
FORMAL = {
    "de": {
        "expert.accepted": "Angenommen: {entry}, von Ihnen bestätigt.",
        "archive.detail.empty": "Wählen Sie einen Eintrag, um ihn ganz zu sehen.",
        "archive.select_first": "Wählen Sie zuerst einen Eintrag.",
        "archive.file.exported": (
            "Exportiert nach {path}: Einträge {entries}, Kopien {copies}, signiert mit Ihrem eigenen "
            "Schlüssel. Die Datei ist für einen anderen Rechner von Ihnen oder als Sicherung; sie kann Ihre "
            "eigenen Module nennen."),
        "archive.file.own": (
            "Signiert mit Ihrem eigenen Schlüssel ({signer}): Ihre Bestätigungen, die Builds und Tests und die "
            "Kopien kommen mit."),
        "archive.file.foreign": (
            "Signiert mit einem anderen Schlüssel ({signer}): Jeder Eintrag kommt unbestätigt, und seine "
            "Quellen zählen nicht, bis dieser Rechner sie selbst findet. Ist es Ihre eigene Datei von einem "
            "anderen Rechner, braucht der Tresor hier denselben Signaturschlüssel."),
        "archive.file.confirmed": "Ihre Bestätigungen, die hier gelten: {count}",
        "archive.file.remove.ask": (
            "Entfernen, was {name} gebracht hat?\n\nEinträge, die allein darauf beruhen und entfernt werden: "
            "{alone}, von Ihnen bestätigt: {confirmed}\nAndere Einträge, die das Ergänzte verlieren: "
            "{beside}\n\nDer jetzige Inhalt des Archivs wird vorher als Schnappschuss gesichert."),
    },
}
