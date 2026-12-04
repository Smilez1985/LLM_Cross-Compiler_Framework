"""
Texts of the tool sets (Ditto > Tool Sets..., which opens File > Settings..., page Ditto, tab Tool sets;
`llm-cli tools sets`, `llm-cli mcp token set`), English and German. LocalizationManager merges them
(localization.TEXT_MODULES); a key that exists already is refused there. Every key has the same {placeholders} in both
languages. No German text addresses the person with "du", so there is no FORMAL table. Imports nothing.
"""

TEXTS = {
    "en": {
        "bld.settings.section.tool_sets": "Tool sets",
        "tsets.intro": "A tool set is a named list of tools. An AI app connected over MCP lists only the tools of its "
                       "set that its permissions list: a set narrows what the app sees, it never allows a tool. "
                       "get_status and report_cannot_do are in every set. Ditto keeps every tool.",
        "tsets.cursor": "Cursor takes at most {n} tools over all its servers: give it the set compact.",
        "tsets.problem": "Your own tool sets are not used: {reason}",
        "tsets.col.name": "Name",
        "tsets.col.kind": "Kind",
        "tsets.col.title": "Title",
        "tsets.col.tools": "Tools",
        "tsets.col.windows": "Windows",
        "tsets.col.tokens": "Tokens",
        "tsets.kind.framework": "framework",
        "tsets.kind.own": "own",
        "tsets.all": "all",
        "tsets.none": "-",
        "tsets.details": "{title} ({name}): {tools}",
        "tsets.new": "New set...",
        "tsets.edit": "Edit...",
        "tsets.delete": "Delete...",
        "tsets.edit.title": "Tool set",
        "tsets.edit.name": "Name:",
        "tsets.edit.set_title": "Title:",
        "tsets.edit.description": "Description:",
        "tsets.edit.tools": "Tools of the set:",
        "tsets.edit.windows": "Windows whose set this is (for apps that follow the open window):",
        "tsets.edit.builtin": "The framework's sets cannot be changed; make a new set from this one.",
        "tsets.delete.question": "Delete your tool set '{name}'?",
        "tsets.delete.tokens": "Delete your tool set '{name}'? The tokens {tokens} chose it: their apps then list only "
                               "get_status and report_cannot_do until you choose another set for them.",
        "tsets.saved": "Tool set '{name}' saved.",
        "tsets.deleted": "Tool set '{name}' deleted.",
        "tsets.failed": "The tool set could not be saved: {reason}",
        "tsets.choice.box": "Which set an AI app lists",
        "tsets.choice.token": "Token:",
        "tsets.choice.set": "Tool set:",
        "tsets.choice.follow": "Follow the window I have open (e.g. the module wizard)",
        "tsets.choice.apply": "Apply",
        "tsets.choice.none": "No named token yet: {path:act_tools_mcp_connections} makes one. A local app without a "
                             "token gets its set from its launch line (the entries there take a set).",
        "tsets.choice.done": "Token '{name}' lists the tool set {set} now. An app that acts on list_changed sees it at "
                             "once, any other at its next start.",
        "tsets.choice.failed": "The choice could not be saved: {reason}",
        "tsets.audit_problem": "Done, but the audit log could not record it: {reason}",
        "tsets.token.col": "Tool set",
        "tsets.token.follows": "{set}, follows the open window",
        "tsets.listed_warning": "{n} tools are listed for this AI app; Cursor takes at most {limit} over all its "
                                "servers. Give it the tool set compact: {path:act_tools_sets}.",
    },
    "de": {
        "bld.settings.section.tool_sets": "Werkzeugsätze",
        "tsets.intro": "Ein Werkzeugsatz ist eine benannte Liste von Tools. Eine über MCP verbundene KI-App listet nur "
                       "die Tools ihres Satzes, die ihre Berechtigungen listen: Ein Satz schränkt ein, was die App "
                       "sieht, er erlaubt nie ein Tool. get_status und report_cannot_do sind in jedem Satz. Ditto "
                       "behält alle Tools.",
        "tsets.cursor": "Cursor nimmt höchstens {n} Tools über alle seine Server: Geben Sie ihm den Satz compact.",
        "tsets.problem": "Ihre eigenen Werkzeugsätze werden nicht verwendet: {reason}",
        "tsets.col.name": "Name",
        "tsets.col.kind": "Art",
        "tsets.col.title": "Titel",
        "tsets.col.tools": "Tools",
        "tsets.col.windows": "Fenster",
        "tsets.col.tokens": "Tokens",
        "tsets.kind.framework": "Framework",
        "tsets.kind.own": "eigener",
        "tsets.all": "alle",
        "tsets.none": "-",
        "tsets.details": "{title} ({name}): {tools}",
        "tsets.new": "Neuer Satz...",
        "tsets.edit": "Bearbeiten...",
        "tsets.delete": "Löschen...",
        "tsets.edit.title": "Werkzeugsatz",
        "tsets.edit.name": "Name:",
        "tsets.edit.set_title": "Titel:",
        "tsets.edit.description": "Beschreibung:",
        "tsets.edit.tools": "Tools des Satzes:",
        "tsets.edit.windows": "Fenster, deren Satz dies ist (für Apps, die dem offenen Fenster folgen):",
        "tsets.edit.builtin": "Die Sätze des Frameworks lassen sich nicht ändern; machen Sie aus diesem einen neuen "
                              "Satz.",
        "tsets.delete.question": "Ihren Werkzeugsatz '{name}' löschen?",
        "tsets.delete.tokens": "Ihren Werkzeugsatz '{name}' löschen? Die Tokens {tokens} haben ihn gewählt: Ihre Apps "
                               "listen dann nur get_status und report_cannot_do, bis Sie ihnen einen anderen Satz "
                               "wählen.",
        "tsets.saved": "Werkzeugsatz '{name}' gespeichert.",
        "tsets.deleted": "Werkzeugsatz '{name}' gelöscht.",
        "tsets.failed": "Der Werkzeugsatz konnte nicht gespeichert werden: {reason}",
        "tsets.choice.box": "Welchen Satz eine KI-App listet",
        "tsets.choice.token": "Token:",
        "tsets.choice.set": "Werkzeugsatz:",
        "tsets.choice.follow": "Dem Fenster folgen, das ich offen habe (z. B. dem Modul-Assistenten)",
        "tsets.choice.apply": "Übernehmen",
        "tsets.choice.none": "Noch kein benanntes Token: {path:act_tools_mcp_connections} legt eines an. Eine lokale "
                             "App ohne Token bekommt ihren Satz aus ihrer Startzeile (die Einträge dort nehmen einen "
                             "Satz).",
        "tsets.choice.done": "Token '{name}' listet jetzt den Werkzeugsatz {set}. Eine App, die auf list_changed "
                             "reagiert, sieht ihn sofort, jede andere bei ihrem nächsten Start.",
        "tsets.choice.failed": "Die Wahl konnte nicht gespeichert werden: {reason}",
        "tsets.audit_problem": "Erledigt, aber das Audit-Log konnte es nicht festhalten: {reason}",
        "tsets.token.col": "Werkzeugsatz",
        "tsets.token.follows": "{set}, folgt dem offenen Fenster",
        "tsets.listed_warning": "Für diese KI-App sind {n} Tools gelistet; Cursor nimmt höchstens {limit} über alle "
                                "seine Server. Geben Sie ihr den Satz compact: {path:act_tools_sets}.",
    },
}
