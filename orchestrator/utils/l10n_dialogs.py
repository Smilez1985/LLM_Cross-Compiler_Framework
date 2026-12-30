"""The texts of gui/dialogs.py: a fix proposal's question, the AI settings, Deep Ingest's addresses, the MCP token shown
once, the tool permissions and the folders the AI may use (DESIGN round 170). English and German with the same
{placeholders}; imports nothing from the framework."""

TEXTS = {
    "en": {
        "healing.title": "Self-Healing Proposal",
        "healing.issue": "Issue: {summary}",
        "healing.cause": "Root cause: {cause}",
        "healing.origin.ai": "AI suggestion",
        "healing.origin.known": "Known issue",
        "healing.heading.automatic": "What the framework will do before retrying the build:",
        "healing.heading.manual": "Suggested manual step (the framework does not run it):",
        "ais.title": "Configure AI Agent (Ditto)",
        "ais.provider": "AI Provider:",
        "ais.models.refresh": "Refresh",
        "ais.models.refresh.tip": "Load the models this provider offers for your account",
        "ais.model": "Model:",
        "ais.key": "API Key:",
        "ais.workspace.hint": "wrkspc_... (only for keys valid in every workspace)",
        "ais.workspace.tip": (
            "Claude Console > Settings > Workspaces. Needed when the API key belongs to the whole organization "
            "instead of one workspace."),
        "ais.workspace": "Workspace ID:",
        "ais.base_url": "Base URL:",
        "ais.effort.tip": "How much the model thinks before answering; providers without effort control ignore it.",
        "ais.effort": "Effort:",
        "ais.privacy.tip": (
            "Personal data removed before text goes to a cloud provider (answers are restored locally). Local "
            "providers are never filtered."),
        "ais.privacy": "Privacy (cloud):",
        "ais.fallback.hint": "e.g. local, ollama:qwen3.5:4b",
        "ais.fallback.tip": (
            "Providers tried in order when the model declines or the provider is unavailable: provider or "
            "provider:model, separated by commas."),
        "ais.fallback": "Fallback chain:",
        "ais.rag": "Enable Local Knowledge Base (RAG, local embeddings; downloads a ~0.5 GB model once)",
        "ais.offline": (
            "Offline Mode (only local providers: Ollama, the managed local model, a custom server on your network)"),
        "ais.models.loading": "Loading the provider's models...",
        "ais.models.count": "{n} models available.",
        "ingest.title": "Deep Ingest: Add Documentation URLs",
        "ingest.intro": (
            "Enter documentation URLs to crawl into the Knowledge Base.\nOne URL per line. Example: "
            "https://docs.radxa.com/"),
        "ingest.recent": "&Recent:",
        "ingest.recent.name": "Recent URLs",
        "ingest.add": "&Add",
        "ingest.options": "Crawl Options",
        "ingest.depth.tip": "How many levels deep to follow links (0: only the entered pages)",
        "ingest.depth": "Max Depth:",
        "ingest.pdfs": "Download and parse PDF files",
        "ingest.delay.tip": "Delay between requests (be polite!)",
        "ingest.delay": "Request Delay:",
        "ingest.topic.hint": "from the site's name",
        "ingest.topic.tip": (
            "The topic every page of this crawl belongs to (a name such as llama.cpp or rk3588-npu); empty: the "
            "site's name. A crawl of the same site again replaces its pages."),
        "ingest.topic": "Topic:",
        "token_once.title": "MCP token for '{name}'",
        "token_once.text": (
            "The token for '{name}' is shown only now; the framework keeps only its hash.\nOver HTTP the client "
            "sends it as 'Authorization: Bearer <token>'. Over stdio, put it into the client's server entry as "
            "the environment variable LCF_MCP_TOKEN."),
        "token_once.copy": "Copy",
        "tool_perms.tiers": "Per category",
        "tool_perms.grants.revoke": "Revoke selected standing approval",
        "ai_folders.title": "Folders the AI may use",
        "ai_folders.intro": (
            "Ditto and AI clients connected over MCP never name a path: they use a model or dataset file as "
            "<label>:<relative path> inside one of these folders. Keys, credentials and the framework's own "
            "folder are refused even inside them."),
        "ai_folders.remove": "Remove",
        "ai_folders.choose": "Folder the AI may use",
        "ai_folders.col.label": "Label",
        "ai_folders.label.ask": "Short name AI clients use for this folder (lowercase):",
        "healing.apply": "Apply and retry",
        "healing.dismiss": "Dismiss",
        "healing.close": "Close",
        "ais.key.not_needed": "Not needed for this provider",
        "ais.models.unavailable": "Live model list unavailable ({reason}). Type the model id.",
        "ais.models.none": "The provider listed no models. Type the model id.",
        "ais.removed.title": "AI Provider Removed",
        "ais.not_saved.title": "Settings Not Saved",
        "ais.not_saved": (
            "The AI settings apply until the program ends, but they could not be saved to config.yml. See the log."),
        "ais.plain_http.title": "Unencrypted connection",
        "ais.plain_http": (
            "{address} uses plain http://, so the key travels unencrypted to another computer. Save it for this "
            "address anyway?"),
        "ingest.urls": "URLs:",
        "ingest.none.title": "No URLs",
        "ingest.none": "Please enter at least one URL.",
        "ingest.invalid.title": "Invalid URLs",
        "tool_perms.title.token": "Tool permissions - MCP token '{name}'",
        "tool_perms.tools": "Per tool (optional, overrides the category):",
        "tool_perms.col.tool": "Tool",
        "tool_perms.col.category": "Category",
        "tool_perms.col.limits": "Default / max / standing approval",
        "tool_perms.col.permission": "Permission",
        "tool_perms.col.framework": "Ask in the framework",
        "tool_perms.category_default": "Category default",
        "tool_perms.grants": "Standing approvals (\"do not ask again\"), with their uses from the audit log:",
        "tool_perms.grants.col.id": "Id",
        "tool_perms.grants.col.caller": "Caller",
        "tool_perms.grants.col.covers": "Covers",
        "tool_perms.grants.col.state": "State",
        "tool_perms.grants.col.uses": "Uses / last use",
        "tool_perms.grant.possible": "standing approval possible",
        "tool_perms.grant.none": "no standing approval",
        "ai_folders.col.kind": "Kind",
        "ai_folders.col.folder": "Folder",
        "ai_folders.col.status": "Status",
        "ai_folders.added": "added",
        "ai_folders.is_builtin": (
            "'{label}' is a built-in folder; change it in the settings (models_dir, datasets_dir)."),
        "ais.key.env": "Using the key from the variable {name}",
        "tool_perms.title.first": "Ditto setup - tool permissions",
        "tool_perms.title": "Tool permissions",
        "tool_perms.framework.tip": (
            "Always put this tool's questions to you in the framework's approval window, never in the AI client's "
            "own dialog"),
        "tool_perms.grants.failed": "Could not revoke the standing approval:\n{reason}",
        "tool_perms.not_saved": "Could not save the permissions:\n{reason}",
        "ai_folders.builtin": "built-in (setting)",
        "ai_folders.not_recorded": "The audit log could not record the change ({reason}); the folder was not added.",
        "ais.key.stored": "******** (Stored in the vault)",
        "ingest.topic.title": "Topic",
        "tool_perms.not_recorded": "Saved, but the audit log could not record it: {reason}",
        "ais.key.paste": "Paste API key",
        "ais.key.optional": "Optional API key",
        "healing.confidence": "Confidence:",
        "ais.intro": "Configure the AI Agent for chat, hardware analysis, module generation and build advice.",
        "ais.effort.default": "Provider default",
        "ais.effort.low": "Low",
        "ais.effort.medium": "Medium",
        "ais.effort.high": "High",
        "ais.effort.xhigh": "Extra high",
        "ais.effort.max": "Maximum",
        "ais.privacy.strict": "Strict: also hide host names, serial numbers, UUIDs and directories",
        "ais.privacy.balanced": "Balanced: hide IP/MAC/e-mail addresses, logins and user names",
        "ais.privacy.off": "Off: only API keys and tokens are removed",
        "ingest.invalid": "The following URLs are invalid:\n{urls}",
        "tool_perms.intro.token": (
            "What the client with the MCP token '{name}' (audit actor {actor}) may do on its own. A new token "
            "could only read; what you save here are its own permissions."),
        "tool_perms.intro.shared": (
            "Ditto and AI clients connected over MCP (e.g. Claude Desktop) use the framework through tools."),
        "tool_perms.intro": (
            "Decide once what they may do on their own, what needs your confirmation and what is never allowed. "
            "Tools that reach other devices or delete data always ask; you can deny them, never allow them "
            "unasked. Tools marked new use their own default until you save here."),
        "tool_perms.tier.read": "Read information (targets, builds, logs, knowledge base)",
        "tool_perms.tier.local_write": "Change things on this computer (start or cancel builds)",
        "tool_perms.tier.external": "Reach other devices or delete data (deploy over SSH, uploads)",
        "tool_perms.tier.short.read": "read",
        "tool_perms.tier.short.local_write": "local_write",
        "tool_perms.tier.short.external": "external",
        "tool_perms.word.allow": "allow",
        "tool_perms.word.ask": "ask",
        "tool_perms.word.deny": "deny",
        "tool_perms.word.tier_setting": "tier setting",
        "tool_perms.word.depends_on_the_call": "depends on the call",
        "tool_perms.col.new": "New",
        "tool_perms.new": "new",
        "ai_folders.warning": (
            "Files in this folder can be mounted into builds that run community or AI-written code, and can reach "
            "AI clients through build logs."),
        "ai_folders.ask": (
            "Folder: {folder}\nLabel: {label}\nKind: {kind}\n\n{warning}\n\nLet AI clients and Ditto use the "
            "files in this folder?"),
    },
    "de": {
        "healing.title": "Lösungsvorschlag",
        "healing.issue": "Problem: {summary}",
        "healing.cause": "Ursache: {cause}",
        "healing.origin.ai": "KI-Vorschlag",
        "healing.origin.known": "Bekanntes Problem",
        "healing.heading.automatic": "Was das Framework tut, bevor es den Build wiederholt:",
        "healing.heading.manual": "Vorgeschlagener Schritt von Hand (das Framework führt ihn nicht aus):",
        "ais.title": "KI-Agent einrichten (Ditto)",
        "ais.provider": "KI-Anbieter:",
        "ais.models.refresh": "Aktualisieren",
        "ais.models.refresh.tip": "Die Modelle laden, die dieser Anbieter für dein Konto anbietet",
        "ais.model": "Modell:",
        "ais.key": "API-Schlüssel:",
        "ais.workspace.hint": "wrkspc_... (nur für Schlüssel, die in jedem Workspace gelten)",
        "ais.workspace.tip": (
            "Claude Console > Settings > Workspaces. Nötig, wenn der API-Schlüssel zur ganzen Organisation gehört "
            "statt zu einem Workspace."),
        "ais.workspace": "Workspace-ID:",
        "ais.base_url": "Basis-URL:",
        "ais.effort.tip": (
            "Wie lange das Modell nachdenkt, bevor es antwortet; Anbieter ohne diese Einstellung ignorieren sie."),
        "ais.effort": "Denkaufwand:",
        "ais.privacy.tip": (
            "Persönliche Daten, die entfernt werden, bevor Text an einen Cloud-Anbieter geht (in den Antworten "
            "werden sie lokal wieder eingesetzt). Lokale Anbieter werden nie gefiltert."),
        "ais.privacy": "Datenschutz (Cloud):",
        "ais.fallback.hint": "z. B. local, ollama:qwen3.5:4b",
        "ais.fallback.tip": (
            "Anbieter, die der Reihe nach versucht werden, wenn das Modell ablehnt oder der Anbieter nicht "
            "erreichbar ist: anbieter oder anbieter:modell, durch Kommas getrennt."),
        "ais.fallback": "Ersatzkette:",
        "ais.rag": (
            "Lokale Wissensbasis einschalten (RAG, lokale Embeddings; lädt einmalig ein Modell von etwa 0,5 GB)"),
        "ais.offline": (
            "Offline-Modus (nur lokale Anbieter: Ollama, das verwaltete lokale Modell, ein eigener Server in "
            "deinem Netzwerk)"),
        "ais.models.loading": "Die Modelle des Anbieters werden geladen...",
        "ais.models.count": "{n} Modelle verfügbar.",
        "ingest.title": "Deep Ingest: Adressen von Dokumentation hinzufügen",
        "ingest.intro": (
            "Adressen von Dokumentation, die in die Wissensbasis eingelesen werden sollen.\nEine Adresse pro "
            "Zeile. Beispiel: https://docs.radxa.com/"),
        "ingest.recent": "&Zuletzt:",
        "ingest.recent.name": "Zuletzt verwendete Adressen",
        "ingest.add": "&Hinzufügen",
        "ingest.options": "Einstellungen zum Einlesen",
        "ingest.depth.tip": "Wie viele Ebenen tief Links verfolgt werden (0: nur die eingegebenen Seiten)",
        "ingest.depth": "Größte Tiefe:",
        "ingest.pdfs": "PDF-Dateien herunterladen und auswerten",
        "ingest.delay.tip": "Pause zwischen den Anfragen (aus Rücksicht auf den Server)",
        "ingest.delay": "Pause je Anfrage:",
        "ingest.topic.hint": "aus dem Namen der Website",
        "ingest.topic.tip": (
            "Das Thema, zu dem jede eingelesene Seite gehört (ein Name wie llama.cpp oder rk3588-npu); leer: der "
            "Name der Website. Wird dieselbe Website noch einmal eingelesen, ersetzt das ihre Seiten."),
        "ingest.topic": "Thema:",
        "token_once.title": "MCP-Token für „{name}“",
        "token_once.text": (
            "Das Token für „{name}“ wird nur jetzt gezeigt; das Framework behält nur seinen Hash.\nÜber HTTP "
            "schickt es der Client als „Authorization: Bearer <Token>“. Über stdio gehört es als "
            "Umgebungsvariable LCF_MCP_TOKEN in den Server-Eintrag des Clients."),
        "token_once.copy": "Kopieren",
        "tool_perms.tiers": "Je Kategorie",
        "tool_perms.grants.revoke": "Ausgewählte Dauerfreigabe widerrufen",
        "ai_folders.title": "Ordner, die die KI nutzen darf",
        "ai_folders.intro": (
            "Ditto und über MCP verbundene KI-Clients nennen nie einen Pfad: Sie nutzen eine Modell- oder "
            "Datensatzdatei als <Kürzel>:<relativer Pfad> in einem dieser Ordner. Schlüssel, Zugangsdaten und der "
            "eigene Ordner des Frameworks werden auch darin verweigert."),
        "ai_folders.remove": "Entfernen",
        "ai_folders.choose": "Ordner, den die KI nutzen darf",
        "ai_folders.col.label": "Kürzel",
        "ai_folders.label.ask": "Kurzname, mit dem KI-Clients diesen Ordner nennen (Kleinbuchstaben):",
        "healing.apply": "Anwenden und wiederholen",
        "healing.dismiss": "Verwerfen",
        "healing.close": "Schließen",
        "ais.key.not_needed": "Bei diesem Anbieter nicht nötig",
        "ais.models.unavailable": "Aktuelle Modellliste nicht verfügbar ({reason}). Bitte die Modell-ID eintippen.",
        "ais.models.none": "Der Anbieter hat keine Modelle aufgelistet. Bitte die Modell-ID eintippen.",
        "ais.removed.title": "KI-Anbieter entfernt",
        "ais.not_saved.title": "Einstellungen nicht gespeichert",
        "ais.not_saved": (
            "Die KI-Einstellungen gelten, bis das Programm endet, konnten aber nicht in config.yml gespeichert "
            "werden. Näheres steht im Protokoll."),
        "ais.plain_http.title": "Unverschlüsselte Verbindung",
        "ais.plain_http": (
            "{address} nutzt unverschlüsseltes http://, der Schlüssel geht also unverschlüsselt an einen anderen "
            "Computer. Trotzdem für diese Adresse speichern?"),
        "ingest.urls": "Adressen (URLs):",
        "ingest.none.title": "Keine Adressen",
        "ingest.none": "Bitte mindestens eine Adresse eingeben.",
        "ingest.invalid.title": "Ungültige Adressen",
        "tool_perms.title.token": "Werkzeug-Berechtigungen - MCP-Token „{name}“",
        "tool_perms.tools": "Je Werkzeug (optional, geht der Kategorie vor):",
        "tool_perms.col.tool": "Werkzeug",
        "tool_perms.col.category": "Kategorie",
        "tool_perms.col.limits": "Standard / Höchstes / Dauerfreigabe",
        "tool_perms.col.permission": "Berechtigung",
        "tool_perms.col.framework": "Im Framework fragen",
        "tool_perms.category_default": "Wie die Kategorie",
        "tool_perms.grants": "Dauerfreigaben („nicht mehr fragen“), mit ihren Nutzungen aus dem Prüfprotokoll:",
        "tool_perms.grants.col.id": "ID",
        "tool_perms.grants.col.caller": "Aufrufer",
        "tool_perms.grants.col.covers": "Gilt für",
        "tool_perms.grants.col.state": "Zustand",
        "tool_perms.grants.col.uses": "Nutzungen / zuletzt",
        "tool_perms.grant.possible": "Dauerfreigabe möglich",
        "tool_perms.grant.none": "keine Dauerfreigabe",
        "ai_folders.col.kind": "Art",
        "ai_folders.col.folder": "Ordner",
        "ai_folders.col.status": "Status",
        "ai_folders.added": "hinzugefügt",
        "ai_folders.is_builtin": (
            "„{label}“ ist ein eingebauter Ordner; er wird in den Einstellungen geändert (models_dir, "
            "datasets_dir)."),
        "ais.key.env": "Nutzt den Schlüssel aus der Variable {name}",
        "tool_perms.title.first": "Ditto einrichten - Werkzeug-Berechtigungen",
        "tool_perms.title": "Werkzeug-Berechtigungen",
        "tool_perms.framework.tip": (
            "Die Fragen dieses Werkzeugs immer im Freigabe-Fenster des Frameworks stellen, nie im eigenen Dialog "
            "des KI-Clients"),
        "tool_perms.grants.failed": "Die Dauerfreigabe konnte nicht widerrufen werden:\n{reason}",
        "tool_perms.not_saved": "Die Berechtigungen konnten nicht gespeichert werden:\n{reason}",
        "ai_folders.builtin": "eingebaut (Einstellung)",
        "ai_folders.not_recorded": (
            "Das Prüfprotokoll konnte die Änderung nicht festhalten ({reason}); der Ordner wurde nicht "
            "hinzugefügt."),
        "ais.key.stored": "******** (im Tresor gespeichert)",
        "ingest.topic.title": "Thema",
        "tool_perms.not_recorded": "Gespeichert, aber das Prüfprotokoll konnte es nicht festhalten: {reason}",
        "ais.key.paste": "API-Schlüssel einfügen",
        "ais.key.optional": "API-Schlüssel (optional)",
        "healing.confidence": "Sicherheit:",
        "ais.intro": "Den KI-Agenten für Chat, Hardware-Analyse, Modul-Erstellung und Build-Beratung einrichten.",
        "ais.effort.default": "Standard des Anbieters",
        "ais.effort.low": "Niedrig",
        "ais.effort.medium": "Mittel",
        "ais.effort.high": "Hoch",
        "ais.effort.xhigh": "Sehr hoch",
        "ais.effort.max": "Maximal",
        "ais.privacy.strict": "Streng: auch Rechnernamen, Seriennummern, UUIDs und Verzeichnisse verbergen",
        "ais.privacy.balanced": "Ausgewogen: IP-, MAC- und E-Mail-Adressen, Logins und Benutzernamen verbergen",
        "ais.privacy.off": "Aus: nur API-Schlüssel und Tokens werden entfernt",
        "ingest.invalid": "Diese Adressen sind ungültig:\n{urls}",
        "tool_perms.intro.token": (
            "Was der Client mit dem MCP-Token „{name}“ (im Prüfprotokoll: {actor}) von sich aus darf. Ein neues "
            "Token durfte nur lesen; was du hier speicherst, sind seine eigenen Berechtigungen."),
        "tool_perms.intro.shared": (
            "Ditto und über MCP verbundene KI-Clients (z. B. Claude Desktop) nutzen das Framework über Werkzeuge."),
        "tool_perms.intro": (
            "Entscheide einmal, was sie von sich aus dürfen, was deine Bestätigung braucht und was nie erlaubt "
            "ist. Werkzeuge, die andere Geräte erreichen oder Daten löschen, fragen immer; du kannst sie "
            "verweigern, aber nie ungefragt erlauben. Als neu markierte Werkzeuge nutzen ihren eigenen Standard, "
            "bis du hier speicherst."),
        "tool_perms.tier.read": "Informationen lesen (Targets, Builds, Protokolle, Wissensbasis)",
        "tool_perms.tier.local_write": "Auf diesem Computer etwas ändern (Builds starten oder abbrechen)",
        "tool_perms.tier.external": "Andere Geräte erreichen oder Daten löschen (Deployment über SSH, Uploads)",
        "tool_perms.tier.short.read": "lesen",
        "tool_perms.tier.short.local_write": "lokal ändern",
        "tool_perms.tier.short.external": "nach außen",
        "tool_perms.word.allow": "erlauben",
        "tool_perms.word.ask": "fragen",
        "tool_perms.word.deny": "verweigern",
        "tool_perms.word.tier_setting": "wie die Kategorie",
        "tool_perms.word.depends_on_the_call": "je nach Aufruf",
        "tool_perms.col.new": "Neu",
        "tool_perms.new": "neu",
        "ai_folders.warning": (
            "Dateien in diesem Ordner können in Builds eingebunden werden, die Code aus der Community oder von "
            "einer KI ausführen, und über Build-Protokolle zu KI-Clients gelangen."),
        "ai_folders.ask": (
            "Ordner: {folder}\nKürzel: {label}\nArt: {kind}\n\n{warning}\n\nDürfen KI-Clients und Ditto die "
            "Dateien in diesem Ordner nutzen?"),
    },
}

FORMAL = {
    "de": {
        "ais.models.refresh.tip": "Die Modelle laden, die dieser Anbieter für Ihr Konto anbietet",
        "ais.offline": (
            "Offline-Modus (nur lokale Anbieter: Ollama, das verwaltete lokale Modell, ein eigener Server in "
            "Ihrem Netzwerk)"),
        "tool_perms.intro.token": (
            "Was der Client mit dem MCP-Token „{name}“ (im Prüfprotokoll: {actor}) von sich aus darf. Ein neues "
            "Token durfte nur lesen; was Sie hier speichern, sind seine eigenen Berechtigungen."),
        "tool_perms.intro": (
            "Entscheiden Sie einmal, was sie von sich aus dürfen, was Ihre Bestätigung braucht und was nie "
            "erlaubt ist. Werkzeuge, die andere Geräte erreichen oder Daten löschen, fragen immer; Sie können sie "
            "verweigern, aber nie ungefragt erlauben. Als neu markierte Werkzeuge nutzen ihren eigenen Standard, "
            "bis Sie hier speichern."),
    },
}
