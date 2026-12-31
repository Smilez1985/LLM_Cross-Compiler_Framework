#!/usr/bin/env python3
"""
Programs and services outside the framework that the person connects to it: a coding agent (Core/acp_hosts.py,
Core/acp_client.py), GitHub's issues and pull requests (Core/github_upstream.py, Core/github_pull_request.py,
utils/unified_diff.py), and who may use the framework's tools: MCP tokens, tool permissions, tool sets and their
signatures (tools/mcp_tokens.py, tools/policy.py, tools/tool_sets.py, tools/signing.py).
"""

TEXTS = {
    "en": {
        "agents.registry.no_json": "The ACP registry could not be read (it is not JSON).",
        "agents.registry.no_list": "The ACP registry has no list of agents.",
        "agents.registry.version": "The ACP registry has version {version}; this framework reads version 1.",
        "agents.args.list": "The agent's arguments are not a short list of words.",
        "agents.args.word": "An argument of the agent is not one printable word.",
        "agents.env.list": "The agent's settings are not a short list of names and values.",
        "agents.env.name": "The agent may not set the variable '{name}'.",
        "agents.env.value": "The value of {name} is not one printable line.",
        "agents.unknown": "There is no agent named '{name}'. Add it first.",
        "agents.offline": (
            "Offline mode is on, and {name} needs the internet (it talks to its AI service). Only an agent you "
            "marked as local starts in offline mode."),
        "agents.registry.not_fetched": "The ACP registry was not fetched yet. Fetch it first (search with refresh).",
        "agents.registry.unknown": "The ACP registry has no agent '{name}'.",
        "agents.not_offered": "{name} is not offered as {kind} (offered: {offered}).",
        "agents.no_distribution": "{name} offers no distribution this framework can run.",
        "agents.no_download": "{name} has no download for this computer ({platform}).",
        "agents.no_https": "The download of {name} is not offered over HTTPS; it is not fetched.",
        "agents.no_checksum": (
            "The ACP registry gives no checksum for the download of {name} for this computer, so the framework does "
            "not download it. Install it yourself and add it as your own command."),
        "agents.no_archive": "The download of {name} is no archive the framework unpacks (.zip, .tar.gz, .tgz, .tar).",
        "agents.no_program": "The registry names no program inside the download of {name}.",
        "agents.needs_name": "The agent needs a name.",
        "agents.program.missing": "The program was not found; give its full path.",
        "agents.program.not_executable": "The program cannot be run (it is not executable).",
        "agents.key.name": "'{name}' is no variable name an agent's key may use.",
        "agents.no_audit": "The audit log is not available, so nothing was changed.",
        "agents.audit": "The audit log cannot record this, so nothing was changed.",
        "agents.exists": "An agent named {name} exists already.",
        "agents.unpack": "The download of {name} could not be unpacked ({error}).",
        "agents.unpacked.no_program": "The download of {name} does not hold the program the registry names.",
        "agents.key.empty": "The key is empty.",
        "agents.key.not_stored": "The key could not be stored ({why}).",
        "agents.not_pinned": "{name} is not pinned to one exact version.",
        "agents.program.gone": "The program of {name} is missing. Remove the agent and add it again.",
        "agents.key.stayed": "its key {variable} stayed in the credential vault",
        "agents.declined": (
            "The agent asked for something in a form that the framework does not ask for (a secret, or a sign-in "
            "page): declined."),
        "agents.not_offered.method": (
            "The agent asked for {method}, which the framework does not offer; it works through the framework's own "
            "tools."),
        "agents.stopped": "{name} was stopped. Start it again.",
        "agents.timeout": "{name} did not answer in time.",
        "agents.not_started": "{name} could not be started ({error}).",
        "agents.version": "{name} speaks ACP version {version}; this framework speaks version {ours}.",
        "agents.login_failed": "The sign-in of {name} did not finish ({error}).",
        "agents.sign_in": "{name} wants you to sign in first.",
        "agents.no_session": "{name} did not open a session ({error}).",
        "agents.turn_failed": "{name} ended the turn with an error ({error}).",
        "agents.no_terminal": "No terminal program was found on this computer to show the agent's own sign-in.",
        "agents.no_protocol": "{name} did not start the Agent Client Protocol ({error}).",
        "agents.runner.npx": "Node.js (npx) is not installed on this computer.",
        "agents.runner.uvx": "uv (uvx) is not installed on this computer.",
        "agents.package": (
            "The registry names {package} for {name}, not one exact version; the framework runs only an exact "
            "version."),
        "agents.package.none": "The registry names no package for {name}; the framework runs only an exact version.",
        "agents.what.registry": "The ACP registry",
        "agents.what.download": "The download of {name}",
        "agents.last_words": "{message} Its last words: {text}",
        "github.community": (
            "{repository} is the framework's community repository; packs go there only through your own signed "
            "export, never through a pull request."),
        "github.refused_by_project": "{stance} Nothing was sent; show the person the local solution instead.",
        "github.sha": "The upstream commit is a full commit id: 40 hexadecimal characters.",
        "github.branch":
            "'{name}' is no branch name the framework writes (letters, digits, '.', '_', '-' and '/', at most 100).",
        "github.assistant":
            "The assistant's name holds letters, digits, spaces and . _ : / ( ) + - only, at most {count}.",
        "github.empty": "The {what} is empty.",
        "github.long": "The {what} is longer than {count} characters.",
        "github.nul": "The {what} holds a NUL character.",
        "github.diff.long": "The diff is longer than {count} characters; a pull request upstream stays small.",
        "github.diff.unreadable": "The diff cannot be read: {why}.",
        "github.diff.empty": "The diff changes no file (no '--- a/...' and '+++ b/...' lines with hunks).",
        "github.diff.files": "The diff changes more than {count} files.",
        "github.diff.renamed": "{old} -> {new}: a renamed file is not written; change it in place.",
        "github.diff.twice": "{path} is twice in the diff.",
        "github.path": "'{path}' is no path inside the repository.",
        "github.workflow": (
            "{path}: a workflow file is not written (GitHub needs another token scope for it, and a project reviews "
            "such changes by hand)."),
        "github.coauthor": (
            "The commit message names a co-author; an AI is named with 'Assisted-by:' instead (the framework adds "
            "it)."),
        "github.offline": "Offline mode: GitHub is not asked.",
        "github.no_token": (
            "No token that may write is stored: a pull request needs a classic GitHub token with public_repo under "
            "the name {name} (or a classic token in {other}) in the framework's key management."),
        "github.no_json": "GitHub's answer is no JSON.",
        "github.no_account": "GitHub did not name the token's account.",
        "github.no_fork_of":
            "{login}/{name} exists and is no fork of {repository}; the framework does not write into it.",
        "github.fork.unnamed": "GitHub did not name the fork.",
        "github.file.large": "{path} is larger than the framework writes ({count} bytes).",
        "github.file.binary": "{path} is no UTF-8 text; a binary file is not written.",
        "github.fork.missing": "There is no fork of {repository} for {login} yet; the step fork makes it.",
        "github.no_tree": "GitHub did not name the tree of {commit}.",
        "github.file.exists": "{path} exists at {commit}; the diff adds it.",
        "github.file.missing": "{path} is not in {repository} at {commit}.",
        "github.file.not_plain": "{path} is no plain file (a link or a submodule is not written).",
        "github.diff.apply": "The diff does not apply: {why} (at {commit}).",
        "github.diff.leaves": "{path}: the diff deletes the file but leaves text in it.",
        "github.branch.exists":
            "The branch {branch} exists in {fork}; the framework never moves a branch. Name another.",
        "github.title.line": "The title is one line.",
        "github.open_already":
            "{login} has an open pull request in {repository} already (#{number}, {address}); one at a time.",
        "github.answer.large": "GitHub's answer is larger than the framework reads.",
        "github.moved": "GitHub moved the call more than twice.",
        "github.not_in_manifest": "'{name}' is no GitHub repository of the manifest; only those are read.",
        "github.private": "'{name}' is a private repository on GitHub; only public pages become a source.",
        "github.not_a_fork": "'{name}' is no GitHub repository of the manifest and no fork of one; it is not read.",
        "github.item_moved": "GitHub leads {name}#{number} to another repository; name the issue by its new address.",
        "github.fork.none": "'{name}' is no fork: GitHub names no repository it comes from.",
        "github.fork.stranger": "'{name}' is a fork of {source}, which is no project of the manifest; it is not read.",
        "github.fork.form": "'{name}' names no fork: give owner/name, or its address on github.com.",
        "github.fork.branch": "GitHub names no branch of '{name}' that can be compared with its upstream.",
        "github.service": "The call through the store service failed: {why}",
        "github.wait": "GitHub asked to wait; the next call is possible in {seconds} seconds.",
        "github.unreachable": "GitHub could not be reached: {error}.",
        "github.limit": "GitHub's limit is reached; it allows the next call in {seconds} seconds.",
        "github.no_match": "No GitHub repository of the manifest fits the question; name one.",
        "github.stance.allowed": "{repository} accepts pull requests written with AI, disclosed",
        "github.stance.refused": "{repository} does not accept pull requests written predominantly by AI",
        "github.stance.not_stated": "{repository} does not say whether it accepts pull requests written with AI",
        "github.stance.from": "{said} ({source}).",
        "github.stance.said": "{said}.",
        "github.what.message": "commit message",
        "github.what.body": "pull request's text",
        "github.what.title": "title",
        "github.limit.hint": "{said} A GitHub token in the key management raises the limit.",
        "github.http.401": "the token is wrong, expired or revoked",
        "github.http.403": "GitHub refused it",
        "github.http.404": "it does not exist or is not readable",
        "github.http.422": "GitHub could not take the request",
        "github.http.other": "GitHub answered {status}",
        "github.http": "{reason} (HTTP {status})",
        "github.http.message": "{reason} (HTTP {status}): {message}",
        "github.hunk.header": "not a hunk header: {line}",
        "github.hunk.short": "the hunk at line {line} of {file} is cut short",
        "github.hunk.no_match": "{file}: the diff does not match the file's current text near line {line}",
        "access.token.link": "{path} is a link to a missing file; no MCP token is accepted until it is back.",
        "access.token.unreadable": "{path} cannot be read ({why}); no MCP token is accepted.",
        "access.token.large": (
            "{path} is larger than any token store ({size} KiB); no MCP token is accepted. Remove the file and "
            "create the tokens again."),
        "access.token.damaged":
            "{path} is damaged ({why}); no MCP token is accepted. Remove the file and create the tokens again.",
        "access.token.name": (
            "'{name}' is not a valid token name: 1-32 lower-case letters, digits and hyphens, starting and ending "
            "with a letter or digit (for example ditto-laptop)."),
        "access.token.link_to": "A token can only be linked to: {targets}.",
        "access.token.link_or_own": "A token is either linked to another caller's policy or has its own, not both.",
        "access.token.exists": "A token named '{name}' exists already; rotate or revoke it.",
        "access.token.caller": "Unknown caller '{name}': use mcp, ditto or a token name.",
        "access.set.unknown": "There is no tool set named '{name}' (the sets: {sets}).",
        "access.policy.conflict": (
            "The tool permissions were changed elsewhere (now revision {now}; this change was based on revision "
            "{based}). Nothing was saved: open them again and repeat the change."),
        "access.signed.no_object": "it is not a JSON object",
        "access.signed.none":
            "it carries no signature (edited by hand, or written by a framework version before signing)",
        "access.signed.malformed": "its signature is malformed",
        "access.signed.unkeyed": (
            "it carries only an unkeyed signature, but this computer has a signing key (it was edited by hand or "
            "written without the keyring)"),
        "access.signed.other_key":
            "it was signed with another key (the keyring was reset, or the file comes from another user or computer)",
        "access.signed.no_key":
            "it was signed with a key from the OS keyring, which this process cannot reach (keyring unavailable)",
        "access.signed.unkeyed_audit": (
            "it carries only an unkeyed signature, while the audit log is kept with a key (this process cannot reach "
            "the keyring)"),
        "access.signed.unchecked": "its content cannot be checked ({why})",
        "access.signed.mismatch": "its signature does not match its content (edited by hand or damaged)",
        "access.set.name":
            "A tool set's name has 1 to 32 characters: lower-case letters, digits and '-' (not at the start or end).",
        "access.set.no_mapping": "The tool set '{name}' is not a mapping.",
        "access.set.fields": "The tool set '{name}' has unknown fields: {fields}.",
        "access.set.tools": "The tool set '{name}' names tools the framework does not have: {tools}.",
        "access.set.needs_tools": "The tool set '{name}' needs tools: a list of tool names, or 'all'.",
        "access.set.window_list": "The windows of the tool set '{name}' are a list of window names.",
        "access.set.windows": "The tool set '{name}' names windows the framework does not have: {windows}.",
        "access.set.large": "{file} is larger than {size} KiB.",
        "access.set.version": "The tool sets file is not of version 1.",
        "access.set.many": "The tool sets file has more than {count} sets.",
        "access.set.clash": "{file} redefines the framework's sets {sets}",
        "access.set.own_problem": "Your tool sets cannot be changed: {problem}. Fix or remove {path}.",
        "access.set.most": "At most {count} own tool sets.",
        "access.set.builtin_change": (
            "'{name}' is one of the framework's tool sets; it cannot be changed. Create a set of your own under "
            "another name."),
        "access.set.exists": "A tool set named '{name}' exists already; edit it.",
        "access.set.no_own": "There is no tool set of yours named '{name}'.",
        "access.set.builtin_delete": "'{name}' is one of the framework's tool sets; it cannot be deleted.",
        "access.set.none": "Tool sets are not available (no tool registry).",
        "access.set.missing": "the tool set '{name}' does not exist",
        "access.policy.why.capped": "capped at {decision} for this tool",
        "access.token.file.check": (
            "{said} No MCP token is accepted and the MCP server does not start until it is fixed; check {command} "
            "afterwards: another user could have added a token or changed its permissions."),
        "access.token.file.open": "{path} is open to other users (mode {mode}). Run {command}.",
        "access.token.file.owner": "{path} belongs to another user (uid {uid}).",
        "access.token.per_tool": "{tiers} (+{count} per tool)",
        "access.set.missing_why": "{why} ({problem})",
        "access.token.untrusted": (
            "{path} cannot be trusted: {why}. No MCP token is accepted. Remove the file and create the tokens again "
            "({command})."),
        "access.token.older": (
            "{path} cannot be trusted: it is an older copy (revision {revision}; the framework saved revision "
            "{saved} last). No MCP token is accepted. Remove the file and create the tokens again ({command})."),
        "access.token.unknown": "There is no token named '{name}' (the token list shows them).",
        "access.token.one_of": "Use either {first} or {second}.",
        "access.policy.link": "{path} is a link to a missing file ({why}); all tools are denied until it is back.",
        "access.policy.removed": (
            "{path} was removed after the framework had saved revision {revision} of it; all tools are denied until "
            "you set the permissions up again with {command} or in the GUI (Tool Permissions)."),
        "access.policy.unreadable": "{path} cannot be read ({why}); all tools are denied until it can.",
        "access.policy.untrusted": (
            "{path} cannot be trusted: {why}. All tools are denied. A copy was kept as {copy}; set the permissions "
            "up again with {command} or in the GUI (Tool Permissions)."),
        "access.policy.older": (
            "{path} cannot be trusted: it is an older copy (revision {revision}; the framework saved revision "
            "{saved} last). All tools are denied. A copy was kept as {copy}; set the permissions up again with "
            "{command} or in the GUI (Tool Permissions)."),
        "access.policy.damaged": (
            "{path} is damaged ({why}); all tools are denied. A copy was kept as {copy}; set the permissions up "
            "again."),
        "access.policy.audit": (
            "The audit log cannot record the change ({why}); the tool permissions were not changed. Run {command} to "
            "find the cause."),
        "access.policy.why.forbidden": "tools in the forbidden tier never run",
        "access.policy.why.new_token": "a new token may only read until you set its permissions",
        "access.policy.why.token_reads": "a new token may read",
        "access.policy.why.default": "the tool's own default",
        "access.policy.why.shared": "your shared setting for this tool",
        "access.policy.why.yours": "your setting for this tool",
        "access.policy.why.denied": "you denied the tier {tier}",
        "access.policy.why.tier": "your setting for the tier {tier}",
        "access.policy.why.new_tool": "new tool: the recommended setting for {tier} until you review it",
        "access.policy.why.renamed": "your setting for {name} (another name of this tool)",
        "access.set.unreadable": "{file} cannot be read ({error})",
        "access.set.sets": "'sets' of the tool sets file is not a mapping.",
    },
    "de": {
        "agents.registry.no_json": "Die ACP-Registry ließ sich nicht lesen (sie ist kein JSON).",
        "agents.registry.no_list": "Die ACP-Registry enthält keine Liste von Agenten.",
        "agents.registry.version": "Die ACP-Registry hat Version {version}; dieses Framework liest Version 1.",
        "agents.args.list": "Die Argumente des Agenten sind keine kurze Liste von Wörtern.",
        "agents.args.word": "Ein Argument des Agenten ist nicht ein einzelnes druckbares Wort.",
        "agents.env.list": "Die Einstellungen des Agenten sind keine kurze Liste von Namen und Werten.",
        "agents.env.name": "Der Agent darf die Variable „{name}“ nicht setzen.",
        "agents.env.value": "Der Wert von {name} ist nicht eine druckbare Zeile.",
        "agents.unknown": "Es gibt keinen Agenten namens „{name}“. Füge ihn zuerst hinzu.",
        "agents.offline": (
            "Der Offline-Modus ist an, und {name} braucht das Internet (er spricht mit seinem KI-Dienst). Im "
            "Offline-Modus startet nur ein Agent, den du als lokal markiert hast."),
        "agents.registry.not_fetched":
            "Die ACP-Registry wurde noch nicht geholt. Hole sie zuerst (Suche mit Aktualisieren).",
        "agents.registry.unknown": "In der ACP-Registry gibt es keinen Agenten „{name}“.",
        "agents.not_offered": "{name} wird nicht als {kind} angeboten (angeboten: {offered}).",
        "agents.no_distribution": "{name} bietet keine Verteilung an, die dieses Framework starten kann.",
        "agents.no_download": "{name} hat keinen Download für diesen Rechner ({platform}).",
        "agents.no_https": "Der Download von {name} wird nicht über HTTPS angeboten; er wird nicht geholt.",
        "agents.no_checksum": (
            "Die ACP-Registry nennt für den Download von {name} für diesen Rechner keine Prüfsumme, deshalb lädt das "
            "Framework ihn nicht herunter. Installiere ihn selbst und füge ihn als eigenen Befehl hinzu."),
        "agents.no_archive":
            "Der Download von {name} ist kein Archiv, das das Framework entpackt (.zip, .tar.gz, .tgz, .tar).",
        "agents.no_program": "Die Registry nennt kein Programm im Download von {name}.",
        "agents.needs_name": "Der Agent braucht einen Namen.",
        "agents.program.missing": "Das Programm wurde nicht gefunden; gib seinen vollständigen Pfad an.",
        "agents.program.not_executable": "Das Programm lässt sich nicht starten (es ist nicht ausführbar).",
        "agents.key.name": "„{name}“ ist kein Variablenname, den der Schlüssel eines Agenten nutzen darf.",
        "agents.no_audit": "Das Audit-Protokoll ist nicht verfügbar, deshalb wurde nichts geändert.",
        "agents.audit": "Das Audit-Protokoll kann das nicht aufzeichnen, deshalb wurde nichts geändert.",
        "agents.exists": "Einen Agenten namens {name} gibt es schon.",
        "agents.unpack": "Der Download von {name} ließ sich nicht entpacken ({error}).",
        "agents.unpacked.no_program": "Der Download von {name} enthält das Programm nicht, das die Registry nennt.",
        "agents.key.empty": "Der Schlüssel ist leer.",
        "agents.key.not_stored": "Der Schlüssel ließ sich nicht speichern ({why}).",
        "agents.not_pinned": "{name} ist nicht auf genau eine Version festgelegt.",
        "agents.program.gone": "Das Programm von {name} fehlt. Entferne den Agenten und füge ihn neu hinzu.",
        "agents.key.stayed": "sein Schlüssel {variable} blieb im Tresor",
        "agents.declined": (
            "Der Agent fragte in einer Form nach etwas, in der das Framework nicht fragt (ein Geheimnis oder eine "
            "Anmeldeseite): abgelehnt."),
        "agents.not_offered.method": (
            "Der Agent verlangte {method}; das bietet das Framework nicht an, es arbeitet über seine eigenen "
            "Werkzeuge."),
        "agents.stopped": "{name} wurde beendet. Starte ihn neu.",
        "agents.timeout": "{name} antwortete nicht rechtzeitig.",
        "agents.not_started": "{name} ließ sich nicht starten ({error}).",
        "agents.version": "{name} spricht ACP-Version {version}; dieses Framework spricht Version {ours}.",
        "agents.login_failed": "Die Anmeldung bei {name} wurde nicht abgeschlossen ({error}).",
        "agents.sign_in": "{name} verlangt, dass du dich zuerst anmeldest.",
        "agents.no_session": "{name} öffnete keine Sitzung ({error}).",
        "agents.turn_failed": "{name} beendete den Durchgang mit einem Fehler ({error}).",
        "agents.no_terminal":
            "Auf diesem Rechner wurde kein Terminalprogramm gefunden, das die Anmeldung des Agenten zeigen kann.",
        "agents.no_protocol": "{name} startete das Agent Client Protocol nicht ({error}).",
        "agents.runner.npx": "Node.js (npx) ist auf diesem Rechner nicht installiert.",
        "agents.runner.uvx": "uv (uvx) ist auf diesem Rechner nicht installiert.",
        "agents.package": (
            "Die Registry nennt für {name} {package}, nicht genau eine Version; das Framework startet nur eine "
            "genaue Version."),
        "agents.package.none":
            "Die Registry nennt für {name} kein Paket; das Framework startet nur eine genaue Version.",
        "agents.what.registry": "Die ACP-Registry",
        "agents.what.download": "Der Download von {name}",
        "agents.last_words": "{message} Seine letzten Worte: {text}",
        "github.community": (
            "{repository} ist das Community-Repository des Frameworks; Packs kommen dort nur über deinen eigenen "
            "signierten Export hin, nie über einen Pull Request."),
        "github.refused_by_project":
            "{stance} Es wurde nichts gesendet; zeige der Person stattdessen die lokale Lösung.",
        "github.sha": "Der Upstream-Commit ist eine vollständige Commit-ID: 40 hexadezimale Zeichen.",
        "github.branch": (
            "„{name}“ ist kein Branch-Name, den das Framework schreibt (Buchstaben, Ziffern, „.“, „_“, „-“ und „/“, "
            "höchstens 100)."),
        "github.assistant": (
            "Der Name des Assistenten besteht nur aus Buchstaben, Ziffern, Leerzeichen und . _ : / ( ) + -, "
            "höchstens {count} Zeichen."),
        "github.empty": "Dieses Feld ist leer: {what}.",
        "github.long": "Dieses Feld ist länger als {count} Zeichen: {what}.",
        "github.nul": "Dieses Feld enthält ein NUL-Zeichen: {what}.",
        "github.diff.long":
            "Der Diff ist länger als {count} Zeichen; ein Pull Request ans Upstream-Projekt bleibt klein.",
        "github.diff.unreadable": "Der Diff ist nicht lesbar: {why}.",
        "github.diff.empty": "Der Diff ändert keine Datei (keine Zeilen „--- a/...“ und „+++ b/...“ mit Hunks).",
        "github.diff.files": "Der Diff ändert mehr als {count} Dateien.",
        "github.diff.renamed":
            "{old} -> {new}: Eine umbenannte Datei wird nicht geschrieben; ändere sie an Ort und Stelle.",
        "github.diff.twice": "{path} steht zweimal im Diff.",
        "github.path": "„{path}“ ist kein Pfad im Repository.",
        "github.workflow": (
            "{path}: Eine Workflow-Datei wird nicht geschrieben (GitHub verlangt dafür einen anderen Token-Scope, "
            "und ein Projekt prüft solche Änderungen von Hand)."),
        "github.coauthor": (
            "Die Commit-Nachricht nennt einen Mitautor; eine KI wird stattdessen mit „Assisted-by:“ genannt (das "
            "Framework ergänzt es)."),
        "github.offline": "Offline-Modus: GitHub wird nicht gefragt.",
        "github.no_token": (
            "Es ist kein Token gespeichert, das schreiben darf: Ein Pull Request braucht ein klassisches "
            "GitHub-Token mit public_repo unter dem Namen {name} (oder ein klassisches Token in {other}) in der "
            "Schlüsselverwaltung des Frameworks."),
        "github.no_json": "Die Antwort von GitHub ist kein JSON.",
        "github.no_account": "GitHub nannte das Konto des Tokens nicht.",
        "github.no_fork_of": (
            "{login}/{name} gibt es schon, und es ist kein Fork von {repository}; das Framework schreibt nicht "
            "hinein."),
        "github.fork.unnamed": "GitHub nannte den Fork nicht.",
        "github.file.large": "{path} ist größer, als das Framework schreibt ({count} Bytes).",
        "github.file.binary": "{path} ist kein UTF-8-Text; eine Binärdatei wird nicht geschrieben.",
        "github.fork.missing":
            "Von {repository} gibt es für {login} noch keinen Fork; der Schritt „Fork“ legt ihn an.",
        "github.no_tree": "GitHub nannte den Tree von {commit} nicht.",
        "github.file.exists": "{path} gibt es bei {commit} schon; der Diff fügt es hinzu.",
        "github.file.missing": "{path} gibt es in {repository} bei {commit} nicht.",
        "github.file.not_plain":
            "{path} ist keine einfache Datei (ein Link oder ein Submodul wird nicht geschrieben).",
        "github.diff.apply": "Der Diff passt nicht: {why} (bei {commit}).",
        "github.diff.leaves": "{path}: Der Diff löscht die Datei, lässt aber Text darin stehen.",
        "github.branch.exists": (
            "Den Branch {branch} gibt es in {fork} schon; das Framework verschiebt nie einen Branch. Nenne einen "
            "anderen."),
        "github.title.line": "Der Titel ist eine einzige Zeile.",
        "github.open_already": (
            "{login} hat in {repository} schon einen offenen Pull Request (#{number}, {address}); immer nur einer "
            "zur Zeit."),
        "github.answer.large": "Die Antwort von GitHub ist größer, als das Framework liest.",
        "github.moved": "GitHub leitete den Aufruf mehr als zweimal weiter.",
        "github.not_in_manifest": "„{name}“ ist kein GitHub-Repository des Manifests; nur diese werden gelesen.",
        "github.private": "„{name}“ ist auf GitHub ein privates Repository; nur öffentliche Seiten werden zur Quelle.",
        "github.not_a_fork":
            "„{name}“ ist kein GitHub-Repository des Manifests und kein Fork davon; es wird nicht gelesen.",
        "github.item_moved":
            "GitHub leitet {name}#{number} zu einem anderen Repository; nenne das Issue mit seiner neuen Adresse.",
        "github.fork.none": "„{name}“ ist kein Fork: GitHub nennt kein Repository, von dem es stammt.",
        "github.fork.stranger":
            "„{name}“ ist ein Fork von {source}; das ist kein Projekt des Manifests, deshalb wird er nicht gelesen.",
        "github.fork.form": "„{name}“ nennt keinen Fork: Gib Besitzer/Name an oder seine Adresse auf github.com.",
        "github.fork.branch": "GitHub nennt keinen Branch von „{name}“, der sich mit dem Original vergleichen lässt.",
        "github.service": "Der Aufruf über den Speicherdienst schlug fehl: {why}",
        "github.wait": "GitHub bat um Geduld; der nächste Aufruf ist in {seconds} Sekunden möglich.",
        "github.unreachable": "GitHub war nicht erreichbar: {error}.",
        "github.limit": "Das Limit von GitHub ist erreicht; der nächste Aufruf ist in {seconds} Sekunden erlaubt.",
        "github.no_match": "Kein GitHub-Repository des Manifests passt zur Frage; nenne eines.",
        "github.stance.allowed": "{repository} nimmt mit KI geschriebene Pull Requests an, wenn das offengelegt ist",
        "github.stance.refused": "{repository} nimmt keine Pull Requests an, die überwiegend von KI geschrieben sind",
        "github.stance.not_stated": "{repository} sagt nicht, ob es mit KI geschriebene Pull Requests annimmt",
        "github.stance.from": "{said} ({source}).",
        "github.stance.said": "{said}.",
        "github.what.message": "Commit-Nachricht",
        "github.what.body": "Text des Pull Requests",
        "github.what.title": "Titel",
        "github.limit.hint": "{said} Ein GitHub-Token in der Schlüsselverwaltung hebt das Limit an.",
        "github.http.401": "das Token ist falsch, abgelaufen oder widerrufen",
        "github.http.403": "GitHub lehnte es ab",
        "github.http.404": "es existiert nicht oder ist nicht lesbar",
        "github.http.422": "GitHub konnte die Anfrage nicht annehmen",
        "github.http.other": "GitHub antwortete {status}",
        "github.http": "{reason} (HTTP {status})",
        "github.http.message": "{reason} (HTTP {status}): {message}",
        "github.hunk.header": "keine Hunk-Kopfzeile: {line}",
        "github.hunk.short": "der Hunk in Zeile {line} von {file} ist abgeschnitten",
        "github.hunk.no_match": "{file}: Der Diff passt nahe Zeile {line} nicht zum aktuellen Text der Datei",
        "access.token.link":
            "{path} ist ein Link auf eine fehlende Datei; kein MCP-Token wird angenommen, bis sie zurück ist.",
        "access.token.unreadable": "{path} ist nicht lesbar ({why}); kein MCP-Token wird angenommen.",
        "access.token.large": (
            "{path} ist größer als jeder Token-Speicher ({size} KiB); kein MCP-Token wird angenommen. Entferne die "
            "Datei und lege die Token neu an."),
        "access.token.damaged": (
            "{path} ist beschädigt ({why}); kein MCP-Token wird angenommen. Entferne die Datei und lege die Token "
            "neu an."),
        "access.token.name": (
            "„{name}“ ist kein gültiger Token-Name: 1 bis 32 Kleinbuchstaben, Ziffern und Bindestriche, mit einem "
            "Buchstaben oder einer Ziffer am Anfang und Ende (zum Beispiel ditto-laptop)."),
        "access.token.link_to": "Ein Token lässt sich nur hiermit verknüpfen: {targets}.",
        "access.token.link_or_own": (
            "Ein Token ist entweder mit den Berechtigungen eines anderen Aufrufers verknüpft oder hat eigene, nicht "
            "beides."),
        "access.token.exists": "Ein Token namens „{name}“ gibt es schon; erneuere oder widerrufe es.",
        "access.token.caller": "Unbekannter Aufrufer „{name}“: nimm mcp, ditto oder einen Token-Namen.",
        "access.set.unknown": "Es gibt keinen Werkzeugsatz namens „{name}“ (die Sätze: {sets}).",
        "access.policy.conflict": (
            "Die Werkzeug-Berechtigungen wurden an anderer Stelle geändert (jetzt Revision {now}; diese Änderung "
            "beruhte auf Revision {based}). Es wurde nichts gespeichert: Öffne sie erneut und wiederhole die "
            "Änderung."),
        "access.signed.no_object": "sie ist kein JSON-Objekt",
        "access.signed.none": (
            "sie trägt keine Signatur (von Hand bearbeitet oder von einer Framework-Version vor dem Signieren "
            "geschrieben)"),
        "access.signed.malformed": "ihre Signatur hat nicht die richtige Form",
        "access.signed.unkeyed": (
            "sie trägt nur eine Signatur ohne Schlüssel, dieser Rechner hat aber einen Signaturschlüssel (sie wurde "
            "von Hand bearbeitet oder ohne den Schlüsselbund geschrieben)"),
        "access.signed.other_key": (
            "sie wurde mit einem anderen Schlüssel signiert (der Schlüsselbund wurde zurückgesetzt, oder die Datei "
            "stammt von einem anderen Benutzer oder Rechner)"),
        "access.signed.no_key": (
            "sie wurde mit einem Schlüssel aus dem Schlüsselbund des Betriebssystems signiert, den dieser Prozess "
            "nicht erreicht (Schlüsselbund nicht verfügbar)"),
        "access.signed.unkeyed_audit": (
            "sie trägt nur eine Signatur ohne Schlüssel, während das Audit-Protokoll mit einem Schlüssel geführt "
            "wird (dieser Prozess erreicht den Schlüsselbund nicht)"),
        "access.signed.unchecked": "ihr Inhalt lässt sich nicht prüfen ({why})",
        "access.signed.mismatch": "ihre Signatur passt nicht zu ihrem Inhalt (von Hand bearbeitet oder beschädigt)",
        "access.set.name": (
            "Der Name eines Werkzeugsatzes hat 1 bis 32 Zeichen: Kleinbuchstaben, Ziffern und „-“ (nicht am Anfang "
            "oder Ende)."),
        "access.set.no_mapping": "Der Werkzeugsatz „{name}“ ist keine Zuordnung (Schlüssel und Werte).",
        "access.set.fields": "Der Werkzeugsatz „{name}“ hat unbekannte Felder: {fields}.",
        "access.set.tools": "Der Werkzeugsatz „{name}“ nennt Werkzeuge, die das Framework nicht hat: {tools}.",
        "access.set.needs_tools":
            "Der Werkzeugsatz „{name}“ braucht Werkzeuge: eine Liste von Werkzeugnamen oder 'all'.",
        "access.set.window_list": "Die Fenster des Werkzeugsatzes „{name}“ sind eine Liste von Fensternamen.",
        "access.set.windows": "Der Werkzeugsatz „{name}“ nennt Fenster, die das Framework nicht hat: {windows}.",
        "access.set.large": "{file} ist größer als {size} KiB.",
        "access.set.version": "Die Datei der Werkzeugsätze hat nicht Version 1.",
        "access.set.many": "Die Datei der Werkzeugsätze enthält mehr als {count} Sätze.",
        "access.set.clash": "{file} definiert Sätze des Frameworks neu: {sets}",
        "access.set.own_problem":
            "Deine Werkzeugsätze lassen sich nicht ändern: {problem}. Korrigiere oder entferne {path}.",
        "access.set.most": "Höchstens {count} eigene Werkzeugsätze.",
        "access.set.builtin_change": (
            "„{name}“ ist ein Werkzeugsatz des Frameworks; er lässt sich nicht ändern. Lege unter einem anderen "
            "Namen einen eigenen an."),
        "access.set.exists": "Einen Werkzeugsatz namens „{name}“ gibt es schon; bearbeite ihn.",
        "access.set.no_own": "Du hast keinen Werkzeugsatz namens „{name}“.",
        "access.set.builtin_delete": "„{name}“ ist ein Werkzeugsatz des Frameworks; er lässt sich nicht löschen.",
        "access.set.none": "Werkzeugsätze sind nicht verfügbar (keine Werkzeug-Registry).",
        "access.set.missing": "den Werkzeugsatz „{name}“ gibt es nicht",
        "access.policy.why.capped": "für dieses Werkzeug höchstens {decision}",
        "access.token.file.check": (
            "{said} Kein MCP-Token wird angenommen, und der MCP-Server startet nicht, bis das behoben ist; prüfe "
            "danach {command}: Ein anderer Benutzer könnte ein Token hinzugefügt oder seine Berechtigungen geändert "
            "haben."),
        "access.token.file.open": "{path} ist für andere Benutzer offen (Modus {mode}). Führe {command} aus.",
        "access.token.file.owner": "{path} gehört einem anderen Benutzer (UID {uid}).",
        "access.token.per_tool": "{tiers} (+{count} pro Werkzeug)",
        "access.set.missing_why": "{why} ({problem})",
        "access.token.untrusted": (
            "{path} ist nicht vertrauenswürdig: {why}. Kein MCP-Token wird angenommen. Entferne die Datei und lege "
            "die Token neu an ({command})."),
        "access.token.older": (
            "{path} ist nicht vertrauenswürdig: Es ist eine ältere Kopie (Revision {revision}; das Framework "
            "speicherte zuletzt Revision {saved}). Kein MCP-Token wird angenommen. Entferne die Datei und lege die "
            "Token neu an ({command})."),
        "access.token.unknown": "Es gibt kein Token namens „{name}“ (die Token-Liste zeigt sie).",
        "access.token.one_of": "Nimm entweder {first} oder {second}.",
        "access.policy.link":
            "{path} ist ein Link auf eine fehlende Datei ({why}); alle Werkzeuge sind verboten, bis sie zurück ist.",
        "access.policy.removed": (
            "{path} wurde entfernt, nachdem das Framework Revision {revision} davon gespeichert hatte; alle "
            "Werkzeuge sind verboten, bis du die Berechtigungen neu einrichtest, mit {command} oder im Fenster "
            "„Werkzeug-Berechtigungen“."),
        "access.policy.unreadable":
            "{path} ist nicht lesbar ({why}); alle Werkzeuge sind verboten, bis es wieder geht.",
        "access.policy.untrusted": (
            "{path} ist nicht vertrauenswürdig: {why}. Alle Werkzeuge sind verboten. Eine Kopie liegt als {copy} "
            "daneben; richte die Berechtigungen neu ein, mit {command} oder im Fenster „Werkzeug-Berechtigungen“."),
        "access.policy.older": (
            "{path} ist nicht vertrauenswürdig: Es ist eine ältere Kopie (Revision {revision}; das Framework "
            "speicherte zuletzt Revision {saved}). Alle Werkzeuge sind verboten. Eine Kopie liegt als {copy} "
            "daneben; richte die Berechtigungen neu ein, mit {command} oder im Fenster „Werkzeug-Berechtigungen“."),
        "access.policy.damaged": (
            "{path} ist beschädigt ({why}); alle Werkzeuge sind verboten. Eine Kopie liegt als {copy} daneben; "
            "richte die Berechtigungen neu ein."),
        "access.policy.audit": (
            "Das Audit-Protokoll kann die Änderung nicht aufzeichnen ({why}); die Werkzeug-Berechtigungen wurden "
            "nicht geändert. {command} findet die Ursache."),
        "access.policy.why.forbidden": "Werkzeuge der verbotenen Stufe laufen nie",
        "access.policy.why.new_token": "ein neues Token darf nur lesen, bis du seine Berechtigungen setzt",
        "access.policy.why.token_reads": "ein neues Token darf lesen",
        "access.policy.why.default": "die eigene Voreinstellung des Werkzeugs",
        "access.policy.why.shared": "deine gemeinsame Einstellung für dieses Werkzeug",
        "access.policy.why.yours": "deine Einstellung für dieses Werkzeug",
        "access.policy.why.denied": "du hast die Stufe {tier} verboten",
        "access.policy.why.tier": "deine Einstellung für die Stufe {tier}",
        "access.policy.why.new_tool":
            "neues Werkzeug: die empfohlene Einstellung für {tier}, bis du es durchgesehen hast",
        "access.policy.why.renamed": "deine Einstellung für {name} (ein anderer Name dieses Werkzeugs)",
        "access.set.unreadable": "{file} ist nicht lesbar ({error})",
        "access.set.sets": "„sets“ in der Datei der Werkzeugsätze ist keine Zuordnung (Schlüssel und Werte).",
    },
}
