#!/usr/bin/env python3
"""
What the store service llmcf-store and its clients say when something does not work, in English and German: the way to
the service, the vault, the forwarder, the audit log, the runs and the moves (orchestrator/store_service/). Sentences of
utils/said.py: the service answers with the key beside the English text (protocol.failure), a window reads its own
language.
"""

TEXTS = {
    "en": {
        "storesvc.slow": "{service} did not answer in time",
        "storesvc.broke": "the connection to {service} broke ({error})",
        "storesvc.not_running": "{service} does not answer (it does not run)",
        "storesvc.windows": "{service} cannot be reached (Windows error {code})",
        "storesvc.busy": "{service} is busy",
        "storesvc.no_answer": "{service} does not answer ({error})",
        "storesvc.not_in_group": (
            "this account may not reach {service} (it is not in the group {group}, or the membership is not active "
            "yet: sign out and in again)"),
        "storesvc.serve_failed": "the service could not serve this call ({error})",
        "storesvc.other_protocol": "{service} speaks another protocol ({spoken}); update the framework or the service",
        "storesvc.no_protocol": "{service} sent no answer of this protocol ({error})",
        "storesvc.folder_name": "this account's name cannot name a folder of the store service",
        "storesvc.root": "root is no person here: use the framework from your own account",
        "storesvc.folder_owner": "another account with the same name owns this folder",
        "storesvc.folder_place": "the place of this person's folder holds something else",
        "storesvc.vault_refused": "the vault refused the name or the value, or could not be written",
        "storesvc.hosts_unread": "the record of the secrets' hosts cannot be read ({error})",
        "storesvc.hosts_unwritten": "the record of the secrets' hosts cannot be written ({error})",
        "storesvc.vault_unchanged": "the vault did not take the change",
        "storesvc.secret_unread": "the secret could not be read",
        "storesvc.upload_space": "the service has not enough disk space for this upload",
        "storesvc.upload_incomplete": "the staged upload is not complete",
        "storesvc.upload_sha": "the staged upload does not match its sha256; upload it again",
        "storesvc.upload_none": "no upload has begun; start it at offset 0",
        "storesvc.upload_offset": "the upload holds {there} bytes, not {offset}; go on from {there}",
        "storesvc.upload_big": "the upload is larger than {max} bytes",
        "storesvc.pack_key": "this pack is not encrypted to your key",
        "storesvc.host_no_address": "{host} has no address",
        "storesvc.host_refused": "{host} resolves to {address}, where no secret is sent",
        "storesvc.host_https": "{host} resolves to {address}, a public address: a secret goes there over https only",
        "storesvc.signin_no_key": "the sign-in '{name}' holds no key the service can send",
        "storesvc.signin_none": "no sign-in '{name}' is stored",
        "storesvc.signin_signed": (
            "a sign-in of the kind {kind} needs each request signed, which no provider of the framework does yet; "
            "its signing comes into the service with the provider that needs it"),
        "storesvc.signin_address": "only a sign-in at the provider's own address is renewed in the service",
        "storesvc.signin_renewal": "the renewal of the sign-in {provider}/{method} is not built",
        "storesvc.secret_none": "no secret '{name}' is stored",
        "storesvc.secret_host":
            "the secret '{name}' was not stored for {host}:{port}; store it again with this host to send it there",
        "storesvc.signin_unusable": "the sign-in {provider}/{method} cannot be used ({code})",
        "storesvc.forward_unreached": "the host could not be reached ({error})",
        "storesvc.forward_broke": "the answer broke off ({error})",
        "storesvc.key_stays": "The signing key is kept in the store service llmcf-store and never leaves it.",
        "storesvc.key_none": "The store service named no signing key.",
        "storesvc.key_id": "The store service named a signing key that does not match its key id.",
        "storesvc.pack_bytes": "The pack's decrypted bytes did not arrive whole; try again.",
        "storesvc.pack_closed": "The pack cannot be opened: {why}",
        "storesvc.archive_answer": "The store service answered something about a snapshot the framework cannot read.",
        "storesvc.archive_entry": "The store service answered an archive entry the framework cannot read.",
        "storesvc.archive_off":
            "The knowledge base is switched off (setting enable_rag_knowledge), so the archive cannot be opened.",
        "storesvc.store_person": "Only the person changes the store, in the GUI or at a terminal.",
        "storesvc.switch_model": "The embedding model for {target} could not be fetched; {source} stays in use.",
        "storesvc.switch_setting": "The setting {setting} cannot be set to {target}; {before} stays in use.",
        "storesvc.switch_unsaved": "The setting could not be saved to config.yml; {before} stays in use.",
        "storesvc.correction_off":
            "The knowledge base is switched off (setting enable_rag_knowledge); nothing can be corrected in it.",
        "storesvc.correction_unchecked":
            "The store service answered without the checked proposal; nothing was changed.",
        "storesvc.snapshot_sha": "the store service did not hand over the snapshot's sha256",
        "storesvc.snapshot_part": "the store service handed over a part that is no base64",
        "storesvc.snapshot_kept": "the store service did not hand it over: {why}",
        "storesvc.not_answering": (
            "The store service llmcf-store did not answer for {seconds} seconds ({why}); this did not run. The "
            "system starts the service again by itself; try once more in a moment, and Mojo Oracle says what it "
            "finds."),
        "storesvc.run_unopened": "the store service {service} did not open the record of {kind} {name} ({why})",
        "storesvc.run_unkept": "{service} did not keep {kind} {name} ({why})",
        "storesvc.runs_unreached": "the records in {service} could not be reached ({why})",
        "storesvc.audit_untaken": "the store service {service} did not take the audit entry ({why})",
        "storesvc.audit_refused": "the store service {service} refused the audit entry ({why})",
        "storesvc.audit_unreached": "the audit log in {service} could not be reached ({why})",
        "storesvc.audit_key": "the service cannot keep a key for this audit log",
        "storesvc.audit_key_gone":
            "the service's key of this audit log is gone, so the log cannot be continued; it was not changed",
        "storesvc.records_unusable": "the records cannot be used ({error})",
        "storesvc.move.none": "No move with this token is under way; start it again.",
        "storesvc.move.space": (
            "Not enough disk space for {what}: it needs about {need} and {reserve} left free, {free} are free. "
            "Nothing was moved."),
        "storesvc.move.no_snapshot": "{name} is no knowledge snapshot this framework reads; it stays where it is.",
        "storesvc.move.other_model":
            "{name} was made with {made}, the service uses {used}: it can move as it is or stay where it is.",
        "storesvc.move.upload_none": "The upload of {name} has not begun; start it from its beginning.",
        "storesvc.move.upload_offset": "The upload of {name} holds {there} bytes, not {offset}; go on from {there}.",
        "storesvc.move.record_big": "The record {name} is larger than a move takes.",
        "storesvc.move.record_changed": "The record {name} did not arrive as it was sent; nothing was moved.",
        "storesvc.move.record_foreign": "The record {name} is no record of the framework; nothing was moved.",
        "storesvc.move.stopped": "The move was stopped before anything was written; nothing was moved.",
        "storesvc.move.broken_point": "{name} holds a broken point; it stays where it is.",
        "storesvc.move.person": "Only the person chooses how an old snapshot moves, in the GUI or at a terminal.",
        "storesvc.move.done": "Your data moved into llmcf-store already.",
        "storesvc.move.other_store":
            "Your knowledge base is kept in {store}, the request names {named}; nothing was moved.",
        "storesvc.move.other_base_model":
            "Your knowledge base was built with {built}, the service uses {used}; nothing was moved.",
        "storesvc.move.left_over": (
            "What an earlier move staged could not be cleared away; nothing was moved. The service's log names "
            "what stays."),
        "storesvc.move.no_first_snapshot":
            "The service's first snapshot could not be made ({why}); nothing counts as moved.",
        "storesvc.move.first_base": "Your knowledge base moves into llmcf-store first; then its old snapshots.",
        "storesvc.move.snapshot_changed": "The snapshot {name} did not arrive as it was sent; it stays where it is.",
        "storesvc.move.points_changed": (
            "The points of {alias} did not arrive as they were sent ({there} of {wanted}); nothing was moved. "
            "Start the move again."),
        "storesvc.move.written_only": (
            "{why} The data are written in the service, but nothing counts as moved until its first snapshot is "
            "made."),
        "storesvc.move.store_changed": (
            "The store or the embedding model changed while the move was under way; nothing was moved. Start the "
            "move again."),
        "storesvc.move.again": "{why} Nothing counts as moved; start the move again.",
        "storesvc.move.snapshot_none": "No such knowledge snapshot in your folder: {name}.",
        "storesvc.move.base_not_yet":
            "Your knowledge base did not move into llmcf-store yet; an old snapshot moves after it.",
        "storesvc.old.person": "Only the person deletes {name}, in the GUI or at a terminal.",
        "storesvc.old.no_trash": "The trash is not available; nothing was deleted.",
        "storesvc.old.no_audit": "The audit log is not available, so nothing was deleted.",
        "storesvc.old.audit_failed": "The audit log cannot record the deletion; nothing was deleted.",
        "storesvc.old.not_part": "Not part of {name}: {count} item(s).",
        "storesvc.old.base_open": (
            "Your old knowledge base is still open in another framework program; nothing was deleted. Close it, or "
            "start it again, and try once more."),
        "storesvc.move.base_done": "Your knowledge base moved into the store service llmcf-store already.",
        "storesvc.vault.done": "your vault moved into the store service already",
        "storesvc.vault.none": "no such move is under way; begin it again",
        "storesvc.vault.more": "more entries than the {count} the move began with",
        "storesvc.vault.received": "the service received {there} entries, not {sent}",
        "storesvc.vault.sha": "the entries the service received do not match their sha256",
        "storesvc.vault.twice": "a name is in the move twice",
        "storesvc.vault.hosts": "the hosts of {name}: {why}",
        "storesvc.vault.untaken": "the vault in the service did not take {name}",
        "storesvc.vault.differs": "{name} reads back differently in the service; nothing counts as moved",
        "storesvc.vault.no_vault": "There is no vault in this process to move.",
        "storesvc.vault.elsewhere": "This vault is not kept on this computer's disk; there is nothing to move.",
        "storesvc.vault.signin_unread": "The sign-in {name} cannot be read from your vault; nothing was moved.",
        "storesvc.vault.secret_unread": "The secret {name} cannot be read from your vault; nothing was moved.",
        "storesvc.vault.catalogue": "The provider catalogue cannot be read ({error}); nothing was moved.",
        "storesvc.vault.in_use": (
            "Your old vault is still in use by another framework program; nothing was deleted. Close it, or start "
            "it again, and try once more."),
        "storesvc.vault.done_yours": "Your vault moved into the store service llmcf-store already.",
        "storesvc.vault.closed": "Your vault cannot be opened now, so it cannot move; it stays in your own account.",
        "storesvc.records.left_over": (
            "what an earlier move staged could not be cleared away; nothing was moved. The service's log names "
            "what stays"),
        "storesvc.records.log_big": "the log is larger than a build log may be; the rest stays in the old copy",
        "storesvc.records.done": "your records moved into the store service already",
        "storesvc.records.busy": (
            "Your records were written to again and again while they moved; nothing counts as moved. Try again "
            "when nothing works in the framework."),
        "storesvc.records.build_runs": "A build still runs ({builds}); your records move after its end.",
        "storesvc.records.changed": "The service received something else than was sent; nothing counts as moved.",
        "storesvc.records.other": "Your records are being moved by another window or command already.",
        "storesvc.records.unread": "Your records cannot be read ({error}); nothing counts as moved.",
        "storesvc.records.in_use": (
            "Your old records are still in use by another framework program; nothing was deleted. Close it, or "
            "start it again, and try once more."),
        "storesvc.records.done_yours": "Your records moved into the store service llmcf-store already.",
        "storesvc.records.build_still": "A build still runs; your records can move after its end.",
        "storesvc.not_served": "{service} did not serve the call",
        "storesvc.secret_stays": (
            "The secret '{name}' is kept in the store service llmcf-store and never leaves it; the service uses it "
            "itself."),
        "storesvc.vault_closed": "the vault cannot be opened",
        "storesvc.switch_unrecorded": "The change of store is made, but the service could not record it: {why}",
        "storesvc.crawler_unstarted": "The crawler could not start: {why}",
        "storesvc.proposal_unkept": "{service} did not keep the fix proposal ({why})",
        "storesvc.log_unreached": "the framework's log in {service} could not be reached ({why})",
        "storesvc.key.unread_vault": "The service's key file of this vault cannot be read ({error}).",
        "storesvc.key.closed_vault":
            "The service's key file of this vault cannot be opened ({error}); it was not changed.",
        "storesvc.key.unprotected_vault":
            "The service cannot protect the key of this vault ({error}); nothing was stored.",
        "storesvc.key.unread_audit": "The service's key file of this audit log cannot be read ({error}).",
        "storesvc.key.closed_audit":
            "The service's key file of this audit log cannot be opened ({error}); it was not changed.",
        "storesvc.key.unprotected_audit":
            "The service cannot protect the key of this audit log ({error}); nothing was stored.",
        "storesvc.move.the_snapshot": "the snapshot {name}",
        "storesvc.move.the_base": "the move of your knowledge base",
        "storesvc.phase.send": "Handing your knowledge base over",
        "storesvc.phase.read": "The service reads what arrived",
        "storesvc.phase.sample": "Checking the vectors by a sample",
        "storesvc.phase.compute": "Computing the vectors in the service",
        "storesvc.phase.write": "Writing your knowledge base in the service",
        "storesvc.phase.index": "Indexing the framework's own documents",
        "storesvc.phase.snapshot": "Taking the service's first snapshot",
        "storesvc.phase.vault_send": "Handing your secrets over",
        "storesvc.phase.vault_write": "Writing your secrets in the service",
        "storesvc.phase.vault_check": "Reading them back in the service",
        "storesvc.phase.counted": "{what}: {done} of {total}",
        "storesvc.phase.running": "{what}...",
        "storesvc.phase.moving": "Moving",
        "storesvc.phase.done": "{what}: {done}",
        "storesvc.phase.records": "Handing over {what}",
        "storesvc.records.not_taken": "{counts} [{named}]",
        "storesvc.kind.records": "your records",
        "storesvc.kind.request": "your build requests",
        "storesvc.kind.build": "your builds with their logs",
        "storesvc.kind.job": "your jobs",
        "storesvc.kind.proposal": "the fix proposals of AI apps",
        "storesvc.kind.benchmark": "your benchmark results",
        "storesvc.kind.audit": "the audit log",
        "storesvc.kind.framework": "the framework's log",
        "storesvc.move.untold_base": "It cannot be told whether your knowledge base moved: {why}.",
        "storesvc.move.stays_base": "Your knowledge base stays in your own account: {why}.",
        "storesvc.move.silent_base": (
            "The store service llmcf-store does not answer now; your knowledge base stays in your own account "
            "until it does."),
        "storesvc.move.untold_vault": "It cannot be told whether your vault moved: {why}.",
        "storesvc.move.stays_vault": "Your vault stays in your own account: {why}.",
        "storesvc.move.silent_vault":
            "The store service llmcf-store does not answer now; your vault stays in your own account until it does.",
        "storesvc.move.untold_records": "It cannot be told whether your records moved: {why}.",
        "storesvc.move.stays_records": "Your records stay in your own account: {why}.",
        "storesvc.move.silent_records": (
            "The store service llmcf-store does not answer now; your records stay in your own account until it "
            "does."),
        "storesvc.vault.ephemeral": (
            "Your secrets are kept in memory for this run only (secret_storage: ephemeral); there is nothing to "
            "move."),
        "storesvc.where.not_moved": "your data did not move into the store service",
        "storesvc.where.vault_not_moved": "your vault did not move into the store service",
        "storesvc.where.records_not_moved": "your records did not move into the store service",
        "storesvc.where.moved": "your data moved into the store service",
        "storesvc.where.vault_moved": "your vault moved into the store service",
        "storesvc.where.records_moved": "your records moved into the store service",
        "storesvc.where.server": "the knowledge base is kept on a Qdrant server, which stays in your own process",
        "storesvc.where.no_service": "the store service does not exist on this system",
        "storesvc.where.not_set_up": "the store service is not set up on this computer",
        "storesvc.where.root": "root is no person for the store service",
        "storesvc.where.no_folder": "this account's name names no folder of the store service",
        "storesvc.where.unread": "the marker of the move cannot be read",
        "storesvc.where.silent": "your folder at the store service cannot be read and the service does not answer",
        "storesvc.vault.old_copy": "Your vault moved into the store service llmcf-store; the old copy is not changed.",
        "storesvc.vault.untold_change": "It cannot be told whether your vault moved ({why}); nothing was changed.",
        "storesvc.records.old_copy":
            "Your records moved into the store service llmcf-store; the old copy is not changed.",
        "storesvc.model_not_ready": "the service's embedding model is not ready",
        "storesvc.base_unwritten": "the knowledge base could not be written",
        "storesvc.snapshot_unread": "the snapshot {name} cannot be read ({error})",
        "storesvc.record_refused": "The record of changes cannot take this action ({error}); nothing was changed.",
        "storesvc.excerpt_changed": "The excerpt's text changed since it was shown; nothing was corrected.",
        "storesvc.entry_changed": "The archive entry changed since it was shown; nothing was changed.",
        "storesvc.switch_person": "Only the person changes the store, in the GUI or at a terminal.",
        "storesvc.no_change_waiting": "No change to {store} is waiting for the setting.",
        "storesvc.no_snapshot": "No such knowledge snapshot: {name}.",
        "storesvc.crawler_ended": "The crawler ended unexpectedly (exit code {code}); the pages it stored stay",
        "storesvc.crawler_ended_with":
            "The crawler ended unexpectedly (exit code {code}); the pages it stored stay: {tail}",
        "storesvc.move.the_record": "the record {name}",
    },
    "de": {
        "storesvc.slow": "{service} hat nicht rechtzeitig geantwortet",
        "storesvc.broke": "die Verbindung zu {service} ist abgebrochen ({error})",
        "storesvc.not_running": "{service} antwortet nicht (er läuft nicht)",
        "storesvc.windows": "{service} ist nicht erreichbar (Windows-Fehler {code})",
        "storesvc.busy": "{service} ist beschäftigt",
        "storesvc.no_answer": "{service} antwortet nicht ({error})",
        "storesvc.not_in_group": (
            "dieses Konto darf {service} nicht erreichen (es ist nicht in der Gruppe {group}, oder die "
            "Mitgliedschaft gilt noch nicht: ab- und wieder anmelden)"),
        "storesvc.serve_failed": "der Dienst konnte diesen Aufruf nicht bedienen ({error})",
        "storesvc.other_protocol":
            "{service} spricht ein anderes Protokoll ({spoken}); das Framework oder den Dienst aktualisieren",
        "storesvc.no_protocol": "{service} hat keine Antwort dieses Protokolls geschickt ({error})",
        "storesvc.folder_name": "der Name dieses Kontos kann keinen Ordner des Speicherdienstes benennen",
        "storesvc.root": "root ist hier keine Person: das Framework aus dem eigenen Konto nutzen",
        "storesvc.folder_owner": "ein anderes Konto mit demselben Namen besitzt diesen Ordner",
        "storesvc.folder_place": "am Platz des Ordners dieser Person liegt etwas anderes",
        "storesvc.vault_refused": "der Tresor hat den Namen oder den Wert abgelehnt oder ließ sich nicht schreiben",
        "storesvc.hosts_unread": "die Aufzeichnung der Hosts der Geheimnisse ist nicht lesbar ({error})",
        "storesvc.hosts_unwritten": "die Aufzeichnung der Hosts der Geheimnisse ließ sich nicht schreiben ({error})",
        "storesvc.vault_unchanged": "der Tresor hat die Änderung nicht übernommen",
        "storesvc.secret_unread": "das Geheimnis ließ sich nicht lesen",
        "storesvc.upload_space": "der Dienst hat nicht genug Speicherplatz für diesen Upload",
        "storesvc.upload_incomplete": "der Upload ist nicht vollständig",
        "storesvc.upload_sha": "der Upload passt nicht zu seinem sha256; noch einmal hochladen",
        "storesvc.upload_none": "es hat kein Upload begonnen; bei Offset 0 beginnen",
        "storesvc.upload_offset": "der Upload hat {there} Bytes, nicht {offset}; ab {there} weitermachen",
        "storesvc.upload_big": "der Upload ist größer als {max} Bytes",
        "storesvc.pack_key": "dieses Paket ist nicht für deinen Schlüssel verschlüsselt",
        "storesvc.host_no_address": "{host} hat keine Adresse",
        "storesvc.host_refused": "{host} führt zu {address}; dorthin geht kein Geheimnis",
        "storesvc.host_https":
            "{host} führt zu {address}, einer öffentlichen Adresse: Ein Geheimnis geht dorthin nur über https",
        "storesvc.signin_no_key": "die Anmeldung '{name}' enthält keinen Schlüssel, den der Dienst senden kann",
        "storesvc.signin_none": "es ist keine Anmeldung '{name}' gespeichert",
        "storesvc.signin_signed": (
            "bei einer Anmeldung der Art {kind} muss jede Anfrage signiert werden, was noch kein Anbieter des "
            "Frameworks tut; das Signieren kommt in den Dienst mit dem Anbieter, der es braucht"),
        "storesvc.signin_address": "nur eine Anmeldung an der eigenen Adresse des Anbieters wird im Dienst erneuert",
        "storesvc.signin_renewal": "die Erneuerung der Anmeldung {provider}/{method} ist nicht gebaut",
        "storesvc.secret_none": "es ist kein Geheimnis '{name}' gespeichert",
        "storesvc.secret_host": (
            "das Geheimnis '{name}' wurde nicht für {host}:{port} gespeichert; mit diesem Host neu speichern, um "
            "es dorthin zu senden"),
        "storesvc.signin_unusable": "die Anmeldung {provider}/{method} ist nicht nutzbar ({code})",
        "storesvc.forward_unreached": "der Host war nicht erreichbar ({error})",
        "storesvc.forward_broke": "die Antwort ist abgebrochen ({error})",
        "storesvc.key_stays": "Der Signierschlüssel liegt im Speicherdienst llmcf-store und verlässt ihn nie.",
        "storesvc.key_none": "Der Speicherdienst hat keinen Signierschlüssel genannt.",
        "storesvc.key_id":
            "Der Speicherdienst hat einen Signierschlüssel genannt, der nicht zu seiner Schlüssel-ID passt.",
        "storesvc.pack_bytes":
            "Die entschlüsselten Bytes des Pakets kamen nicht vollständig an; noch einmal versuchen.",
        "storesvc.pack_closed": "Das Paket lässt sich nicht öffnen: {why}",
        "storesvc.archive_answer":
            "Der Speicherdienst hat zu einem Schnappschuss etwas geantwortet, das das Framework nicht lesen kann.",
        "storesvc.archive_entry":
            "Der Speicherdienst hat mit einem Archiveintrag geantwortet, den das Framework nicht lesen kann.",
        "storesvc.archive_off": (
            "Die Wissensbasis ist abgeschaltet (Einstellung enable_rag_knowledge), das Archiv lässt sich deshalb "
            "nicht öffnen."),
        "storesvc.store_person": "Nur die Person wechselt den Speicher, in der GUI oder an einem Terminal.",
        "storesvc.switch_model":
            "Das Embedding-Modell für {target} ließ sich nicht holen; {source} bleibt in Gebrauch.",
        "storesvc.switch_setting":
            "Die Einstellung {setting} lässt sich nicht auf {target} setzen; {before} bleibt in Gebrauch.",
        "storesvc.switch_unsaved":
            "Die Einstellung ließ sich nicht in config.yml speichern; {before} bleibt in Gebrauch.",
        "storesvc.correction_off": (
            "Die Wissensbasis ist abgeschaltet (Einstellung enable_rag_knowledge); darin lässt sich nichts "
            "korrigieren."),
        "storesvc.correction_unchecked":
            "Der Speicherdienst hat ohne den geprüften Vorschlag geantwortet; nichts wurde geändert.",
        "storesvc.snapshot_sha": "der Speicherdienst hat den sha256 des Schnappschusses nicht herausgegeben",
        "storesvc.snapshot_part": "der Speicherdienst hat einen Teil herausgegeben, der kein base64 ist",
        "storesvc.snapshot_kept": "der Speicherdienst hat ihn nicht herausgegeben: {why}",
        "storesvc.not_answering": (
            "Der Speicherdienst llmcf-store hat {seconds} Sekunden lang nicht geantwortet ({why}); das lief nicht. "
            "Das System startet den Dienst von selbst neu; gleich noch einmal versuchen, und Mojo Oracle sagt, was "
            "es findet."),
        "storesvc.run_unopened":
            "der Speicherdienst {service} hat den Eintrag von {kind} {name} nicht eröffnet ({why})",
        "storesvc.run_unkept": "{service} hat {kind} {name} nicht behalten ({why})",
        "storesvc.runs_unreached": "die Einträge in {service} waren nicht erreichbar ({why})",
        "storesvc.audit_untaken": "der Speicherdienst {service} hat den Audit-Eintrag nicht angenommen ({why})",
        "storesvc.audit_refused": "der Speicherdienst {service} hat den Audit-Eintrag abgelehnt ({why})",
        "storesvc.audit_unreached": "das Audit-Log in {service} war nicht erreichbar ({why})",
        "storesvc.audit_key": "der Dienst kann für dieses Audit-Log keinen Schlüssel behalten",
        "storesvc.audit_key_gone": (
            "der Schlüssel des Dienstes für dieses Audit-Log ist weg, das Log lässt sich deshalb nicht fortsetzen; "
            "es wurde nicht geändert"),
        "storesvc.records_unusable": "die Aufzeichnungen sind nicht nutzbar ({error})",
        "storesvc.move.none": "Es läuft kein Umzug mit diesem Kennzeichen; neu beginnen.",
        "storesvc.move.space": (
            "Zu wenig Speicherplatz für {what}: Er braucht etwa {need} und {reserve} müssen frei bleiben, {free} "
            "sind frei. Nichts wurde umgezogen."),
        "storesvc.move.no_snapshot":
            "{name} ist kein Schnappschuss der Wissensbasis, den dieses Framework liest; er bleibt, wo er ist.",
        "storesvc.move.other_model": (
            "{name} entstand mit {made}, der Dienst nutzt {used}: Er kann umziehen, wie er ist, oder bleiben, wo "
            "er ist."),
        "storesvc.move.upload_none": "Der Upload von {name} hat nicht begonnen; am Anfang beginnen.",
        "storesvc.move.upload_offset":
            "Der Upload von {name} hat {there} Bytes, nicht {offset}; ab {there} weitermachen.",
        "storesvc.move.record_big": "Der Eintrag {name} ist größer, als ein Umzug annimmt.",
        "storesvc.move.record_changed":
            "Der Eintrag {name} kam nicht so an, wie er geschickt wurde; nichts wurde umgezogen.",
        "storesvc.move.record_foreign": "Der Eintrag {name} ist kein Eintrag des Frameworks; nichts wurde umgezogen.",
        "storesvc.move.stopped": "Der Umzug wurde angehalten, bevor etwas geschrieben war; nichts wurde umgezogen.",
        "storesvc.move.broken_point": "{name} enthält einen kaputten Punkt; er bleibt, wo er ist.",
        "storesvc.move.person":
            "Nur die Person wählt, wie ein alter Schnappschuss umzieht, in der GUI oder an einem Terminal.",
        "storesvc.move.done": "Deine Daten sind schon nach llmcf-store umgezogen.",
        "storesvc.move.other_store":
            "Deine Wissensbasis liegt in {store}, die Anfrage nennt {named}; nichts wurde umgezogen.",
        "storesvc.move.other_base_model":
            "Deine Wissensbasis entstand mit {built}, der Dienst nutzt {used}; nichts wurde umgezogen.",
        "storesvc.move.left_over": (
            "Was ein früherer Umzug bereitgelegt hat, ließ sich nicht wegräumen; nichts wurde umgezogen. Das Log "
            "des Dienstes nennt, was bleibt."),
        "storesvc.move.no_first_snapshot":
            "Der erste Schnappschuss des Dienstes ließ sich nicht erstellen ({why}); nichts gilt als umgezogen.",
        "storesvc.move.first_base":
            "Zuerst zieht deine Wissensbasis nach llmcf-store um, danach ihre alten Schnappschüsse.",
        "storesvc.move.snapshot_changed":
            "Der Schnappschuss {name} kam nicht so an, wie er geschickt wurde; er bleibt, wo er ist.",
        "storesvc.move.points_changed": (
            "Die Punkte von {alias} kamen nicht so an, wie sie geschickt wurden ({there} von {wanted}); nichts "
            "wurde umgezogen. Den Umzug neu beginnen."),
        "storesvc.move.written_only": (
            "{why} Die Daten stehen im Dienst, aber nichts gilt als umgezogen, bis sein erster Schnappschuss "
            "erstellt ist."),
        "storesvc.move.store_changed": (
            "Der Speicher oder das Embedding-Modell hat sich während des Umzugs geändert; nichts wurde umgezogen. "
            "Den Umzug neu beginnen."),
        "storesvc.move.again": "{why} Nichts gilt als umgezogen; den Umzug neu beginnen.",
        "storesvc.move.snapshot_none":
            "In deinem Ordner gibt es keinen Schnappschuss der Wissensbasis mit diesem Namen: {name}.",
        "storesvc.move.base_not_yet": (
            "Deine Wissensbasis ist noch nicht nach llmcf-store umgezogen; ein alter Schnappschuss zieht nach ihr "
            "um."),
        "storesvc.old.person": "Nur die Person löscht {name}, in der GUI oder an einem Terminal.",
        "storesvc.old.no_trash": "Der Papierkorb ist nicht verfügbar; nichts wurde gelöscht.",
        "storesvc.old.no_audit": "Das Audit-Log ist nicht verfügbar, deshalb wurde nichts gelöscht.",
        "storesvc.old.audit_failed": "Das Audit-Log kann das Löschen nicht festhalten; nichts wurde gelöscht.",
        "storesvc.old.not_part": "Nicht Teil von {name}: {count} Einträge.",
        "storesvc.old.base_open": (
            "Deine alte Wissensbasis ist noch in einem anderen Programm des Frameworks offen; nichts wurde "
            "gelöscht. Es schließen oder neu starten und noch einmal versuchen."),
        "storesvc.move.base_done": "Deine Wissensbasis ist schon in den Speicherdienst llmcf-store umgezogen.",
        "storesvc.vault.done": "dein Tresor ist schon in den Speicherdienst umgezogen",
        "storesvc.vault.none": "dieser Umzug läuft nicht; ihn neu beginnen",
        "storesvc.vault.more": "mehr Einträge als die {count}, mit denen der Umzug begann",
        "storesvc.vault.received": "der Dienst hat {there} Einträge bekommen, nicht {sent}",
        "storesvc.vault.sha": "die Einträge, die der Dienst bekommen hat, passen nicht zu ihrem sha256",
        "storesvc.vault.twice": "ein Name steht zweimal im Umzug",
        "storesvc.vault.hosts": "die Hosts von {name}: {why}",
        "storesvc.vault.untaken": "der Tresor im Dienst hat {name} nicht angenommen",
        "storesvc.vault.differs": "{name} liest sich im Dienst anders zurück; nichts gilt als umgezogen",
        "storesvc.vault.no_vault": "In diesem Programm ist kein Tresor zum Umziehen.",
        "storesvc.vault.elsewhere":
            "Dieser Tresor liegt nicht auf der Platte dieses Computers; es gibt nichts umzuziehen.",
        "storesvc.vault.signin_unread":
            "Die Anmeldung {name} ist aus deinem Tresor nicht lesbar; nichts wurde umgezogen.",
        "storesvc.vault.secret_unread":
            "Das Geheimnis {name} ist aus deinem Tresor nicht lesbar; nichts wurde umgezogen.",
        "storesvc.vault.catalogue": "Der Anbieter-Katalog ist nicht lesbar ({error}); nichts wurde umgezogen.",
        "storesvc.vault.in_use": (
            "Dein alter Tresor wird noch von einem anderen Programm des Frameworks benutzt; nichts wurde gelöscht. "
            "Es schließen oder neu starten und noch einmal versuchen."),
        "storesvc.vault.done_yours": "Dein Tresor ist schon in den Speicherdienst llmcf-store umgezogen.",
        "storesvc.vault.closed": (
            "Dein Tresor lässt sich jetzt nicht öffnen und kann deshalb nicht umziehen; er bleibt in deinem "
            "eigenen Konto."),
        "storesvc.records.left_over": (
            "was ein früherer Umzug bereitgelegt hat, ließ sich nicht wegräumen; nichts wurde umgezogen. Das Log "
            "des Dienstes nennt, was bleibt"),
        "storesvc.records.log_big":
            "das Log ist größer, als ein Build-Log sein darf; der Rest bleibt in der alten Kopie",
        "storesvc.records.done": "deine Aufzeichnungen sind schon in den Speicherdienst umgezogen",
        "storesvc.records.busy": (
            "Deine Aufzeichnungen wurden während des Umzugs immer wieder beschrieben; nichts gilt als umgezogen. "
            "Noch einmal versuchen, wenn im Framework nichts läuft."),
        "storesvc.records.build_runs":
            "Ein Build läuft noch ({builds}); deine Aufzeichnungen ziehen nach seinem Ende um.",
        "storesvc.records.changed":
            "Der Dienst hat etwas anderes bekommen, als geschickt wurde; nichts gilt als umgezogen.",
        "storesvc.records.other": "Deine Aufzeichnungen werden schon von einem anderen Fenster oder Befehl umgezogen.",
        "storesvc.records.unread": "Deine Aufzeichnungen sind nicht lesbar ({error}); nichts gilt als umgezogen.",
        "storesvc.records.in_use": (
            "Deine alten Aufzeichnungen werden noch von einem anderen Programm des Frameworks benutzt; nichts "
            "wurde gelöscht. Es schließen oder neu starten und noch einmal versuchen."),
        "storesvc.records.done_yours": "Deine Aufzeichnungen sind schon in den Speicherdienst llmcf-store umgezogen.",
        "storesvc.records.build_still": "Ein Build läuft noch; deine Aufzeichnungen können nach seinem Ende umziehen.",
        "storesvc.not_served": "{service} hat den Aufruf nicht bedient",
        "storesvc.secret_stays": (
            "Das Geheimnis '{name}' liegt im Speicherdienst llmcf-store und verlässt ihn nie; der Dienst benutzt "
            "es selbst."),
        "storesvc.vault_closed": "der Tresor lässt sich nicht öffnen",
        "storesvc.switch_unrecorded": "Der Speicher ist gewechselt, aber der Dienst konnte es nicht festhalten: {why}",
        "storesvc.crawler_unstarted": "Der Crawler ließ sich nicht starten: {why}",
        "storesvc.proposal_unkept": "{service} hat den Lösungsvorschlag nicht behalten ({why})",
        "storesvc.log_unreached": "das Log des Frameworks in {service} war nicht erreichbar ({why})",
        "storesvc.key.unread_vault":
            "Die Schlüsseldatei des Dienstes für den Schlüssel dieses Tresors ist nicht lesbar ({error}).",
        "storesvc.key.closed_vault": (
            "Die Schlüsseldatei des Dienstes für den Schlüssel dieses Tresors lässt sich nicht öffnen ({error}); "
            "sie wurde nicht geändert."),
        "storesvc.key.unprotected_vault":
            "Der Dienst kann den Schlüssel dieses Tresors nicht schützen ({error}); nichts wurde gespeichert.",
        "storesvc.key.unread_audit":
            "Die Schlüsseldatei des Dienstes für den Schlüssel dieses Audit-Logs ist nicht lesbar ({error}).",
        "storesvc.key.closed_audit": (
            "Die Schlüsseldatei des Dienstes für den Schlüssel dieses Audit-Logs lässt sich nicht öffnen "
            "({error}); sie wurde nicht geändert."),
        "storesvc.key.unprotected_audit":
            "Der Dienst kann den Schlüssel dieses Audit-Logs nicht schützen ({error}); nichts wurde gespeichert.",
        "storesvc.move.the_snapshot": "den Schnappschuss {name}",
        "storesvc.move.the_base": "den Umzug deiner Wissensbasis",
        "storesvc.phase.send": "Deine Wissensbasis wird übergeben",
        "storesvc.phase.read": "Der Dienst liest, was angekommen ist",
        "storesvc.phase.sample": "Die Vektoren werden an einer Stichprobe geprüft",
        "storesvc.phase.compute": "Die Vektoren werden im Dienst berechnet",
        "storesvc.phase.write": "Deine Wissensbasis wird im Dienst geschrieben",
        "storesvc.phase.index": "Die eigenen Dokumente des Frameworks werden aufgenommen",
        "storesvc.phase.snapshot": "Der erste Schnappschuss des Dienstes entsteht",
        "storesvc.phase.vault_send": "Deine Geheimnisse werden übergeben",
        "storesvc.phase.vault_write": "Deine Geheimnisse werden im Dienst geschrieben",
        "storesvc.phase.vault_check": "Sie werden im Dienst zurückgelesen",
        "storesvc.phase.counted": "{what}: {done} von {total}",
        "storesvc.phase.running": "{what}...",
        "storesvc.phase.moving": "Der Umzug läuft",
        "storesvc.phase.done": "{what}: {done}",
        "storesvc.phase.records": "Übergeben werden: {what}",
        "storesvc.records.not_taken": "{counts} [{named}]",
        "storesvc.kind.records": "deine Aufzeichnungen",
        "storesvc.kind.request": "deine Build-Aufträge",
        "storesvc.kind.build": "deine Builds mit ihren Logs",
        "storesvc.kind.job": "deine Jobs",
        "storesvc.kind.proposal": "die Lösungsvorschläge von KI-Apps",
        "storesvc.kind.benchmark": "deine Benchmark-Ergebnisse",
        "storesvc.kind.audit": "das Audit-Log",
        "storesvc.kind.framework": "das Log des Frameworks",
        "storesvc.move.untold_base": "Es lässt sich nicht sagen, ob deine Wissensbasis umgezogen ist: {why}.",
        "storesvc.move.stays_base": "Deine Wissensbasis bleibt in deinem eigenen Konto: {why}.",
        "storesvc.move.silent_base": (
            "Der Speicherdienst llmcf-store antwortet gerade nicht; deine Wissensbasis bleibt in deinem eigenen "
            "Konto, bis er es tut."),
        "storesvc.move.untold_vault": "Es lässt sich nicht sagen, ob dein Tresor umgezogen ist: {why}.",
        "storesvc.move.stays_vault": "Dein Tresor bleibt in deinem eigenen Konto: {why}.",
        "storesvc.move.silent_vault": (
            "Der Speicherdienst llmcf-store antwortet gerade nicht; dein Tresor bleibt in deinem eigenen Konto, "
            "bis er es tut."),
        "storesvc.move.untold_records": "Es lässt sich nicht sagen, ob deine Aufzeichnungen umgezogen sind: {why}.",
        "storesvc.move.stays_records": "Deine Aufzeichnungen bleiben in deinem eigenen Konto: {why}.",
        "storesvc.move.silent_records": (
            "Der Speicherdienst llmcf-store antwortet gerade nicht; deine Aufzeichnungen bleiben in deinem eigenen "
            "Konto, bis er es tut."),
        "storesvc.vault.ephemeral": (
            "Deine Geheimnisse liegen nur für diesen Lauf im Speicher (secret_storage: ephemeral); es gibt nichts "
            "umzuziehen."),
        "storesvc.where.not_moved": "deine Daten sind nicht in den Speicherdienst umgezogen",
        "storesvc.where.vault_not_moved": "dein Tresor ist nicht in den Speicherdienst umgezogen",
        "storesvc.where.records_not_moved": "deine Aufzeichnungen sind nicht in den Speicherdienst umgezogen",
        "storesvc.where.moved": "deine Daten sind in den Speicherdienst umgezogen",
        "storesvc.where.vault_moved": "dein Tresor ist in den Speicherdienst umgezogen",
        "storesvc.where.records_moved": "deine Aufzeichnungen sind in den Speicherdienst umgezogen",
        "storesvc.where.server": "die Wissensbasis liegt auf einem Qdrant-Server, der in deinem eigenen Prozess bleibt",
        "storesvc.where.no_service": "den Speicherdienst gibt es auf diesem System nicht",
        "storesvc.where.not_set_up": "der Speicherdienst ist auf diesem Computer nicht eingerichtet",
        "storesvc.where.root": "root ist für den Speicherdienst keine Person",
        "storesvc.where.no_folder": "der Name dieses Kontos benennt keinen Ordner des Speicherdienstes",
        "storesvc.where.unread": "die Markierung des Umzugs ist nicht lesbar",
        "storesvc.where.silent": "dein Ordner im Speicherdienst ist nicht lesbar, und der Dienst antwortet nicht",
        "storesvc.vault.old_copy":
            "Dein Tresor ist in den Speicherdienst llmcf-store umgezogen; die alte Kopie wird nicht geändert.",
        "storesvc.vault.untold_change":
            "Es lässt sich nicht sagen, ob dein Tresor umgezogen ist ({why}); nichts wurde geändert.",
        "storesvc.records.old_copy": (
            "Deine Aufzeichnungen sind in den Speicherdienst llmcf-store umgezogen; die alte Kopie wird nicht "
            "geändert."),
        "storesvc.model_not_ready": "das Embedding-Modell des Dienstes ist nicht bereit",
        "storesvc.base_unwritten": "die Wissensbasis ließ sich nicht schreiben",
        "storesvc.snapshot_unread": "der Schnappschuss {name} ist nicht lesbar ({error})",
        "storesvc.record_refused":
            "Die Aufzeichnung der Änderungen kann diese Aktion nicht aufnehmen ({error}); nichts wurde geändert.",
        "storesvc.excerpt_changed":
            "Der Text des Auszugs hat sich geändert, seit er gezeigt wurde; nichts wurde korrigiert.",
        "storesvc.entry_changed": "Der Archiv-Eintrag hat sich geändert, seit er gezeigt wurde; nichts wurde geändert.",
        "storesvc.switch_person": "Nur die Person wechselt den Speicher, in der GUI oder an einem Terminal.",
        "storesvc.no_change_waiting": "Kein Wechsel des Speichers wartet auf die Einstellung (Ziel: {store}).",
        "storesvc.no_snapshot": "Diesen Schnappschuss der Wissensbasis gibt es nicht: {name}.",
        "storesvc.crawler_ended":
            "Der Crawler endete unerwartet (Rückgabewert {code}); die gespeicherten Seiten bleiben",
        "storesvc.crawler_ended_with":
            "Der Crawler endete unerwartet (Rückgabewert {code}); die gespeicherten Seiten bleiben: {tail}",
        "storesvc.move.the_record": "die Aufzeichnung {name}",
    },
}

__all__ = ["TEXTS"]
