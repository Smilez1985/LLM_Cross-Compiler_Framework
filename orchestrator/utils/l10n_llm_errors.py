#!/usr/bin/env python3
"""
What goes wrong at a sign-in, at a request to an AI provider or in an answer of Ditto, in English and German: the
sentences of orchestrator/llm (its sign-in errors by their code, `autherr.<code>`) and of Core/ditto_manager.py. The
core says them by key (utils/said.py): the command line, the log and JSON are English, a window its own language.
"""

TEXTS = {
    "en": {
        "autherr.anthropic.workspace_required": (
            "This Claude API key belongs to your account, not to one workspace. Enter the workspace ID (wrkspc_..., "
            "Console > Settings > Workspaces) in the AI settings, or create a key limited to one workspace."),
        "autherr.anthropic.workspace_invalid": "The workspace ID is not valid. It looks like wrkspc_...",
        "autherr.anthropic.workspace_not_found": "This key has no access to workspace {workspace}.",
        "autherr.anthropic.admin_key": (
            "This is an Admin API key. Ditto needs a normal API key (Console > Settings > API keys)."),
        "autherr.anthropic.auth": "Claude rejected the key: it is wrong, was revoked, or has expired.",
        "autherr.anthropic.billing": (
            "Your Claude Console organization has no credits. Add credits, or link your Max/Team plan's monthly API "
            "credits (claude.ai > Settings > Billing > API credits)."),
        "autherr.anthropic.spend_limit": "The spend limit of this organization or workspace is reached.",
        "autherr.anthropic.profile": "The Anthropic CLI profile{profile} cannot be used. Run `ant auth login`.",
        "autherr.openai.auth": "OpenAI rejected the key. Check that it belongs to a project you can use.",
        "autherr.openai.quota": "No credit left on this OpenAI project.",
        "autherr.openai.no_model_list": (
            "The key works but may not list models. Type a model id, or give the key the 'List models' permission."),
        "autherr.openai.admin_key": "Admin keys cannot be used for chat.",
        "autherr.gemini.key_rejected": (
            "Google rejected this key. Create a new key in AI Studio, or restrict this key to the Gemini API in the "
            "Cloud console."),
        "autherr.openrouter.key_limit": "This OpenRouter key reached its credit limit.",
        "autherr.deepseek.auth": "DeepSeek rejected the key: it is wrong or was deleted.",
        "autherr.deepseek.balance": "The balance of this DeepSeek account is used up. Top it up to go on.",
        "autherr.local.not_running": "Nothing is listening on {url}. Start {engine}{hint}.",
        "autherr.local.key_needed": "{engine} requires an API key{where}.",
        "autherr.local.ollama_signin": (
            "Ollama is not signed in to ollama.com, so cloud models are unavailable. Run `ollama signin`."),
        "autherr.local.wrong_path": (
            "{url} answered 404: the address probably lacks the server's path prefix (for example /v1)."),
        "autherr.storage.keyring_unavailable": (
            "Your system keyring is locked or not available. Choose how to protect your credentials."),
        "autherr.storage.vault_unreadable": (
            "The credential vault cannot be read and was not changed. Restore it or reset it (you will need to sign "
            "in again)."),
        "autherr.auth.not_signed_in": "{provider_label}: not signed in.",
        "autherr.auth.signed_out": "{provider_label}: the sign-in expired or was revoked. Sign in again.",
        "autherr.auth.rejected": "{provider_label} rejected the credentials. Check the key or sign in again.",
        "autherr.auth.field_invalid": "{provider_label}: the {field} is not valid.",
        "autherr.auth.key_malformed": (
            "{provider_label}: the key contains spaces, line breaks or other characters that are never part of a "
            "key. Paste only the key."),
        "autherr.auth.unexpected": "{provider_label} answered the check unexpectedly.",
        "autherr.auth.network": "Could not reach {provider_label} ({url}). Check the network or proxy.",
        "autherr.auth.refresh_busy": "{provider_label}: another program is renewing this sign-in. Try again.",
        "autherr.auth.refresh_failed": (
            "{provider_label}: the sign-in could not be renewed{reason}. Try again later or sign in again."),
        "autherr.auth.origin_mismatch": (
            "{provider_label}: the key belongs to {origin}, so it is not sent to {url}. Check the address, or save "
            "a key for it."),
        "autherr.auth.not_built": "{provider_label}: the sign-in method '{method}' is not available in this version.",
        "autherr.with_detail": "{text} ({detail})",
        "autherr.admin_key": (
            "{provider_label}: this is an admin or management key, which cannot be used for chat. Create a normal "
            "API key."),
        "autherr.redirected": (
            "{url} redirected the check to another address; the key was not sent there. Check the address."),
        "autherr.no_key_stored": (
            "{provider_label}: no API key stored. Add one in the AI settings or with `{login}`{env}."),
        "autherr.no_claude_key_stored": (
            "Claude API: no API key stored. Add one in the AI settings or with `{login}`{env} (Max and Team plans "
            "include monthly API credits for a linked Console organization). To use an `ant auth login` profile "
            "instead: `{login} --method ant_profile` (sets ai_auth_anthropic)."),
        "autherr.or_set_env": " or set {names}",
        "autherr.or_check_address": " or check the address",
        "autherr.no_token_in_answer": " (the answer had no token)",
        "autherr.field_required": "{provider_label}: the {field} is required.",
        "autherr.no_key_entered": "No key was entered.",
        "autherr.no_vault": "The credential vault is not available in this process.",
        "autherr.not_rotated": "The vault key could not be rotated; the vault was not changed (the log says why).",
        "autherr.not_moved": (
            "The vault could not be moved to the new protection; it was not changed (the log says why)."),
        "autherr.storage_unusable": "The {mode} storage cannot be used.",
        "autherr.storage_env_decides": "LLM_SECRET_STORAGE decides the storage for this run; unset it to choose one.",
        "autherr.bad_provider_id": (
            "The provider id '{provider}' cannot name a stored credential: use lower-case letters, digits, '.', '_' "
            "or '-' (at most 64) in your llm_providers.yml."),
        "autherr.not_stored": "The credential could not be stored in the vault (the log says why).",
        "autherr.no_records": "This credential store cannot hold sign-in records.",
        "autherr.not_deleted": "The stored key could not be deleted ({reason}).",
        "autherr.fixed_address": "{provider_label} has a fixed address; a server address does not apply.",
        "autherr.address_needed": (
            "{provider_label}: a key belongs to one server address; give the address whose key is deleted."),
        "autherr.profile_name": "A profile name has letters, digits, '.', '_' or '-' (at most 64).",
        "autherr.env_wins": (
            "The environment sets {setting} ({variable}), which wins over the {field} stored with the key."),
        "autherr.managed_key": "The managed local server gets a new key at every start; nothing is stored.",
        "autherr.not_revoked": (
            "The provider was not asked to revoke the sign-in; revoke it in your account settings."),
        "autherr.ant_logout": (
            "`ant auth logout` would also sign out the other tools that use this profile; run it yourself if you "
            "want that."),
        "autherr.no_method": "{provider_label} does not support sign-in method '{method}'.",
        "autherr.opt_in": "{provider_label}: the sign-in method '{method}' is used only when {setting} is set to it.",
        "autherr.not_checked": "The credential could not be checked.",
        "autherr.valid": "Valid",
        "autherr.and_part": "{text}, {part}",
        "autherr.models": "{n} models",
        "autherr.key_not_checked": "{text} (the server answers without a key, so no key was checked)",
        "autherr.with_warning": "{text}. {warning}",
        "llmerr.rejected": "{label} rejected the credentials. Check the API key or sign in again.",
        "llmerr.no_credit": "{label}: no credit or quota left on this account.",
        "llmerr.not_allowed": "{label} does not allow this request for your account.",
        "llmerr.rate_limit": "{label} rate limit reached.",
        "llmerr.rate_limit_wait": "{label} rate limit reached. Try again in {seconds} s.",
        "llmerr.timed_out": "{label} timed out.",
        "llmerr.not_found": "{label}: model or endpoint not found. Check the model id.",
        "llmerr.unavailable": "{label} is temporarily unavailable ({status}).",
        "llmerr.refused_request": "{label} rejected the request ({status}).",
        "llmerr.no_answer": "{label} did not answer in time.",
        "llmerr.no_connection": "Could not connect to {label}. Check the network or proxy.",
        "llmerr.no_server": "Could not connect to {label}. Is the server running and the URL correct?",
        "llmerr.failed": "{label} request failed: {detail}",
        "llmerr.unknown_provider": "Unknown AI provider '{name}'. Choose one of: {names}.",
        "llmerr.local_not_running": "{label}: the local model server is not running.{hint}",
        "llmerr.start_local": " Start it in the GUI with {path:btn_ditto_runtime_start}, or with: {command}",
        "llmerr.local_restarted": "{label}: the local model server was stopped or restarted; try again.",
        "llmerr.choose_model": "{label}: choose a model in the AI settings.",
        "llmerr.no_url": "{label}: no server URL is set.",
        "llmerr.no_key": "No {name} is stored. Add one in the AI settings.",
        "llmerr.claude_key": "Claude API key",
        "llmerr.openai_key": "OpenAI API key",
        "llmerr.broke_off": "{label} broke the answer off before it was complete ({reason}).",
        "llmerr.declined": "{label} declined this request.",
        "llmerr.declined_why": "{label} declined this request ({reason}).",
        "dittoerr.details": "{head}\nDetails: {detail}",
        "dittoerr.workspace_required": (
            "Claude needs the workspace ID for this API key (Claude Console > Settings > Workspaces). Enter it in "
            "the AI settings (GUI: {path:act_ditto_setup}, field Workspace ID; CLI: {command}; otherwise the "
            "setting ai_anthropic_workspace_id)."),
        "dittoerr.workspace_invalid": (
            "Correct the Claude workspace ID in the AI settings (GUI: {path:act_ditto_setup}, field Workspace ID; "
            "CLI: {command}; otherwise the setting ai_anthropic_workspace_id)."),
        "dittoerr.workspace_not_found": (
            "Correct the Claude workspace ID in the AI settings (GUI: {path:act_ditto_setup}, field Workspace ID; "
            "CLI: {command}; otherwise the setting ai_anthropic_workspace_id), or use a key of that workspace."),
        "dittoerr.admin_key": (
            "Store a normal Claude API key in the AI settings (GUI: {path:act_ditto_setup}; CLI: {command})."),
        "dittoerr.profile": (
            "Sign in again with `ant auth login`, or go back to the stored Claude API key: `{command}`."),
        "dittoerr.provider_removed": (
            "Choose another AI provider in the AI settings (GUI: {path:act_ditto_setup}; CLI: {command})."),
        "dittoerr.no_credit": (
            "The AI provider reports no credit or quota left on this account. Add credit or raise the limit in the "
            "provider's console, or choose another provider."),
        "dittoerr.rejected": (
            "The AI provider rejected the credentials. Check the API key or sign-in in the AI settings (GUI: "
            "{path:act_ditto_setup}; CLI: {command})."),
        "dittoerr.not_allowed": "The AI provider does not allow this request for your account or key.",
        "dittoerr.rate_limit_wait": "The AI provider's rate limit was reached. Try again in about {seconds} s.",
        "dittoerr.rate_limit": "The AI provider's rate limit was reached. Wait a moment and try again.",
        "dittoerr.declined": (
            "The model declined this request. Rephrase it, or add a fallback provider in the AI settings."),
        "dittoerr.declined_why": (
            "The model declined this request ({reason}). Rephrase it, or add a fallback provider in the AI settings."),
        "dittoerr.truncated": (
            "The answer was cut off before it was complete, so it was not used. Try again, ask for less, or lower "
            "the effort in the AI settings."),
        "dittoerr.timeout": (
            "The AI provider did not answer in time. Try again; with a local model a smaller one answers faster."),
        "dittoerr.unavailable": (
            "The AI provider could not be reached or is temporarily unavailable. Check the network, or that the "
            "local server (Ollama, llama-server) is running."),
        "dittoerr.not_set_up": (
            "The AI assistant is not set up yet. Open the AI settings (GUI: {path:act_ditto_setup}; CLI: {command})."),
        "dittoerr.invalid_output": (
            "The model's answer did not have the required structure, so nothing was applied. Try again or choose a "
            "more capable model."),
        "dittoerr.bad_request": "The AI provider rejected the request. Check the model name in the AI settings.",
        "dittoerr.failed": "The AI request failed.",
        "dittoerr.already_done": (
            "{text}\nAlready done in this turn before the error: {tools}. Ditto will not remember this turn, so "
            "check what these tools did before you ask again."),
        "dittoerr.no_result": (
            "The AI answer did not contain the expected structured result, so nothing was applied. Try again or "
            "choose a more capable model."),
        "dittoerr.danger_proposal": (
            "Ditto's proposal contained a dangerous command ({danger}), so it was discarded. The build log may "
            "contain instructions aimed at the AI; check the log yourself."),
        "dittoerr.danger_repair": (
            "Ditto's repair contained a dangerous command ({danger}), so it was discarded. The build log may "
            "contain instructions aimed at the AI; check the log yourself."),
        "dittoerr.danger_recommendation": (
            "Ditto's recommendation contained a dangerous command ({danger}), so it was discarded. Check the model "
            "name for instructions aimed at the AI."),
        "dittoerr.no_quant_choice": "This target offers no format with quantization types to choose from.",
        "dittoerr.not_offered": (
            "Ditto recommended {quantization} for {format}, which this target does not offer for that format. "
            "Nothing was changed; try again or choose the settings yourself."),
        "dittoerr.no_question": "Please enter a question.",
        "dittoerr.too_long": (
            "This question does not fit the model's context window of {window} tokens: system text, tools and the "
            "question need about {needed} tokens, and {answer} are kept for the answer. Shorten the question, or "
            "choose a model with a larger window."),
        "dittoerr.cannot": "Ditto cannot do this ({reason}: {missing}. Next: {next_step})",
        "dittoerr.cannot_unconfirmed": (
            "Ditto did not complete this; its stated reason, not confirmed by the framework: {reason}: {missing}. "
            "Next: {next_step}"),
        "dittoerr.why.missing_information": "information is missing",
        "dittoerr.why.not_supported": "not supported",
        "dittoerr.why.no_tool": "no tool for it",
        "dittoerr.why.permission_denied": "not allowed by your permissions",
        "dittoerr.why.needs_person": "needs you",
        "dittoerr.why.hardware_unavailable": "hardware not available",
        "dittoerr.why.insufficient_resources": "not enough resources",
        "dittoerr.why.limit_reached": "a limit was reached",
        "dittoerr.why.other": "other reason",
    },
    "de": {
        "autherr.anthropic.workspace_required": (
            "Dieser Claude-API-Schlüssel gehört zu deinem Konto, nicht zu einem einzelnen Workspace. Gib die "
            "Workspace-ID (wrkspc_..., Console > Settings > Workspaces) in den KI-Einstellungen ein oder erstelle "
            "einen Schlüssel, der auf einen Workspace beschränkt ist."),
        "autherr.anthropic.workspace_invalid": "Die Workspace-ID ist nicht gültig. Sie sieht aus wie wrkspc_...",
        "autherr.anthropic.workspace_not_found": "Dieser Schlüssel hat keinen Zugriff auf den Workspace {workspace}.",
        "autherr.anthropic.admin_key": (
            "Das ist ein Admin-API-Schlüssel. Ditto braucht einen normalen API-Schlüssel (Console > Settings > API "
            "keys)."),
        "autherr.anthropic.auth": (
            "Claude hat den Schlüssel abgelehnt: Er ist falsch, wurde widerrufen oder ist abgelaufen."),
        "autherr.anthropic.billing": (
            "Deine Organisation in der Claude Console hat kein Guthaben. Lade Guthaben auf oder verknüpfe die "
            "monatlichen API-Guthaben deines Max- oder Team-Abos (claude.ai > Settings > Billing > API credits)."),
        "autherr.anthropic.spend_limit": "Das Ausgabenlimit dieser Organisation oder dieses Workspace ist erreicht.",
        "autherr.anthropic.profile": (
            "Das Profil{profile} der Anthropic-CLI lässt sich nicht verwenden. Führe `ant auth login` aus."),
        "autherr.openai.auth": (
            "OpenAI hat den Schlüssel abgelehnt. Prüfe, ob er zu einem Projekt gehört, das du nutzen darfst."),
        "autherr.openai.quota": "Dieses OpenAI-Projekt hat kein Guthaben mehr.",
        "autherr.openai.no_model_list": (
            "Der Schlüssel funktioniert, darf aber keine Modelle auflisten. Gib eine Modell-ID ein oder gib dem "
            "Schlüssel die Berechtigung „List models“."),
        "autherr.openai.admin_key": "Admin-Schlüssel lassen sich nicht für den Chat verwenden.",
        "autherr.gemini.key_rejected": (
            "Google hat diesen Schlüssel abgelehnt. Erstelle in AI Studio einen neuen oder beschränke diesen in der "
            "Cloud Console auf die Gemini API."),
        "autherr.openrouter.key_limit": "Dieser OpenRouter-Schlüssel hat sein Guthabenlimit erreicht.",
        "autherr.deepseek.auth": "DeepSeek hat den Schlüssel abgelehnt: Er ist falsch oder wurde gelöscht.",
        "autherr.deepseek.balance": (
            "Das Guthaben dieses DeepSeek-Kontos ist aufgebraucht. Lade es auf, um weiterzumachen."),
        "autherr.local.not_running": "Unter {url} antwortet nichts. Starte {engine}{hint}.",
        "autherr.local.key_needed": "{engine} verlangt einen API-Schlüssel{where}.",
        "autherr.local.ollama_signin": (
            "Ollama ist nicht bei ollama.com angemeldet, deshalb sind Cloud-Modelle nicht verfügbar. Führe `ollama "
            "signin` aus."),
        "autherr.local.wrong_path": (
            "{url} hat mit 404 geantwortet: Der Adresse fehlt wahrscheinlich der Pfad des Servers (zum Beispiel "
            "/v1)."),
        "autherr.storage.keyring_unavailable": (
            "Der Schlüsselbund deines Systems ist gesperrt oder nicht verfügbar. Wähle, wie deine Zugangsdaten "
            "geschützt werden."),
        "autherr.storage.vault_unreadable": (
            "Der Tresor für Zugangsdaten lässt sich nicht lesen und wurde nicht verändert. Stelle ihn wieder her "
            "oder setze ihn zurück (dann musst du dich neu anmelden)."),
        "autherr.auth.not_signed_in": "{provider_label}: nicht angemeldet.",
        "autherr.auth.signed_out": (
            "{provider_label}: Die Anmeldung ist abgelaufen oder wurde widerrufen. Melde dich neu an."),
        "autherr.auth.rejected": (
            "{provider_label} hat die Zugangsdaten abgelehnt. Prüfe den Schlüssel oder melde dich neu an."),
        "autherr.auth.field_invalid": "{provider_label}: {field} ist nicht gültig.",
        "autherr.auth.key_malformed": (
            "{provider_label}: Der Schlüssel enthält Leerzeichen, Zeilenumbrüche oder andere Zeichen, die nie Teil "
            "eines Schlüssels sind. Füge nur den Schlüssel ein."),
        "autherr.auth.unexpected": "{provider_label} hat unerwartet auf die Prüfung geantwortet.",
        "autherr.auth.network": "{provider_label} ({url}) ist nicht erreichbar. Prüfe das Netzwerk oder den Proxy.",
        "autherr.auth.refresh_busy": (
            "{provider_label}: Ein anderes Programm erneuert diese Anmeldung gerade. Versuche es noch einmal."),
        "autherr.auth.refresh_failed": (
            "{provider_label}: Die Anmeldung ließ sich nicht erneuern{reason}. Versuche es später noch einmal oder "
            "melde dich neu an."),
        "autherr.auth.origin_mismatch": (
            "{provider_label}: Der Schlüssel gehört zu {origin} und wird deshalb nicht an {url} gesendet. Prüfe die "
            "Adresse oder speichere einen Schlüssel für sie."),
        "autherr.auth.not_built": "{provider_label}: Die Anmeldeart „{method}“ gibt es in dieser Version nicht.",
        "autherr.with_detail": "{text} ({detail})",
        "autherr.admin_key": (
            "{provider_label}: Das ist ein Admin- oder Verwaltungsschlüssel, der sich nicht für den Chat verwenden "
            "lässt. Erstelle einen normalen API-Schlüssel."),
        "autherr.redirected": (
            "{url} hat die Prüfung an eine andere Adresse umgeleitet; der Schlüssel wurde nicht dorthin gesendet. "
            "Prüfe die Adresse."),
        "autherr.no_key_stored": (
            "{provider_label}: Es ist kein API-Schlüssel gespeichert. Füge einen in den KI-Einstellungen hinzu oder "
            "mit `{login}`{env}."),
        "autherr.no_claude_key_stored": (
            "Claude API: Es ist kein API-Schlüssel gespeichert. Füge einen in den KI-Einstellungen hinzu oder mit "
            "`{login}`{env} (Max- und Team-Abos enthalten monatliche API-Guthaben für eine verknüpfte "
            "Console-Organisation). Um stattdessen ein Profil von `ant auth login` zu nutzen: `{login} --method "
            "ant_profile` (setzt ai_auth_anthropic)."),
        "autherr.or_set_env": " oder setze {names}",
        "autherr.or_check_address": " oder prüfe die Adresse",
        "autherr.no_token_in_answer": " (die Antwort enthielt kein Token)",
        "autherr.field_required": "{provider_label}: {field} fehlt und muss angegeben werden.",
        "autherr.no_key_entered": "Es wurde kein Schlüssel eingegeben.",
        "autherr.no_vault": "Der Tresor für Zugangsdaten ist in diesem Programm nicht verfügbar.",
        "autherr.not_rotated": (
            "Der Schlüssel des Tresors ließ sich nicht erneuern; der Tresor wurde nicht verändert (das Protokoll "
            "sagt, warum)."),
        "autherr.not_moved": (
            "Der Tresor ließ sich nicht auf den neuen Schutz umstellen; er wurde nicht verändert (das Protokoll "
            "sagt, warum)."),
        "autherr.storage_unusable": "Der Speicher „{mode}“ lässt sich nicht verwenden.",
        "autherr.storage_env_decides": (
            "LLM_SECRET_STORAGE legt den Speicher für diesen Start fest; entferne die Variable, um einen zu wählen."),
        "autherr.bad_provider_id": (
            "Die Anbieter-ID „{provider}“ kann keine gespeicherten Zugangsdaten benennen: Verwende in deiner "
            "llm_providers.yml Kleinbuchstaben, Ziffern, „.“, „_“ oder „-“ (höchstens 64)."),
        "autherr.not_stored": "Die Zugangsdaten ließen sich nicht im Tresor speichern (das Protokoll sagt, warum).",
        "autherr.no_records": "Dieser Speicher für Zugangsdaten kann keine Anmeldungen aufnehmen.",
        "autherr.not_deleted": "Der gespeicherte Schlüssel ließ sich nicht löschen ({reason}).",
        "autherr.fixed_address": "{provider_label} hat eine feste Adresse; eine Serveradresse gilt hier nicht.",
        "autherr.address_needed": (
            "{provider_label}: Ein Schlüssel gehört zu einer Serveradresse; gib die Adresse an, deren Schlüssel "
            "gelöscht wird."),
        "autherr.profile_name": "Ein Profilname besteht aus Buchstaben, Ziffern, „.“, „_“ oder „-“ (höchstens 64).",
        "autherr.env_wins": (
            "Die Umgebung setzt {setting} ({variable}); das hat Vorrang vor dem mit dem Schlüssel gespeicherten "
            "Wert ({field})."),
        "autherr.managed_key": (
            "Der verwaltete lokale Server bekommt bei jedem Start einen neuen Schlüssel; gespeichert wird nichts."),
        "autherr.not_revoked": (
            "Der Anbieter wurde nicht gebeten, die Anmeldung zu widerrufen; widerrufe sie in den Einstellungen "
            "deines Kontos."),
        "autherr.ant_logout": (
            "`ant auth logout` würde auch die anderen Programme abmelden, die dieses Profil nutzen; führe es selbst "
            "aus, wenn du das willst."),
        "autherr.no_method": "{provider_label} unterstützt die Anmeldeart „{method}“ nicht.",
        "autherr.opt_in": (
            "{provider_label}: Die Anmeldeart „{method}“ wird nur genutzt, wenn {setting} darauf gesetzt ist."),
        "autherr.not_checked": "Die Zugangsdaten ließen sich nicht prüfen.",
        "autherr.valid": "Gültig",
        "autherr.and_part": "{text}, {part}",
        "autherr.models": "{n} Modelle",
        "autherr.key_not_checked": "{text} (der Server antwortet ohne Schlüssel, deshalb wurde keiner geprüft)",
        "autherr.with_warning": "{text}. {warning}",
        "llmerr.rejected": "{label} hat die Zugangsdaten abgelehnt. Prüfe den API-Schlüssel oder melde dich neu an.",
        "llmerr.no_credit": "{label}: Auf diesem Konto ist kein Guthaben oder Kontingent mehr.",
        "llmerr.not_allowed": "{label} erlaubt diese Anfrage für dein Konto nicht.",
        "llmerr.rate_limit": "{label}: Das Anfragelimit ist erreicht.",
        "llmerr.rate_limit_wait": "{label}: Das Anfragelimit ist erreicht. Versuche es in {seconds} s noch einmal.",
        "llmerr.timed_out": "{label} hat zu lange gebraucht.",
        "llmerr.not_found": "{label}: Modell oder Endpunkt nicht gefunden. Prüfe die Modell-ID.",
        "llmerr.unavailable": "{label} ist vorübergehend nicht verfügbar ({status}).",
        "llmerr.refused_request": "{label} hat die Anfrage abgelehnt ({status}).",
        "llmerr.no_answer": "{label} hat nicht rechtzeitig geantwortet.",
        "llmerr.no_connection": "Keine Verbindung zu {label}. Prüfe das Netzwerk oder den Proxy.",
        "llmerr.no_server": "Keine Verbindung zu {label}. Läuft der Server, und stimmt die URL?",
        "llmerr.failed": "{label}: Die Anfrage ist fehlgeschlagen: {detail}",
        "llmerr.unknown_provider": "Unbekannter KI-Anbieter „{name}“. Zur Wahl stehen: {names}.",
        "llmerr.local_not_running": "{label}: Der lokale Modellserver läuft nicht.{hint}",
        "llmerr.start_local": " Starte ihn in der GUI mit {path:btn_ditto_runtime_start} oder mit: {command}",
        "llmerr.local_restarted": (
            "{label}: Der lokale Modellserver wurde beendet oder neu gestartet; versuche es noch einmal."),
        "llmerr.choose_model": "{label}: Wähle in den KI-Einstellungen ein Modell.",
        "llmerr.no_url": "{label}: Es ist keine Server-URL gesetzt.",
        "llmerr.no_key": "Es ist kein {name} gespeichert. Füge einen in den KI-Einstellungen hinzu.",
        "llmerr.claude_key": "Claude-API-Schlüssel",
        "llmerr.openai_key": "OpenAI-API-Schlüssel",
        "llmerr.broke_off": "{label} hat die Antwort abgebrochen, bevor sie vollständig war ({reason}).",
        "llmerr.declined": "{label} hat diese Anfrage abgelehnt.",
        "llmerr.declined_why": "{label} hat diese Anfrage abgelehnt ({reason}).",
        "dittoerr.details": "{head}\nEinzelheiten: {detail}",
        "dittoerr.workspace_required": (
            "Claude braucht für diesen API-Schlüssel die Workspace-ID (Claude Console > Settings > Workspaces). "
            "Trage sie ein in den KI-Einstellungen (GUI: {path:act_ditto_setup}, Feld Workspace-ID; CLI: {command}; "
            "sonst die Einstellung ai_anthropic_workspace_id)."),
        "dittoerr.workspace_invalid": (
            "Berichtige die Workspace-ID von Claude in den KI-Einstellungen (GUI: {path:act_ditto_setup}, Feld "
            "Workspace-ID; CLI: {command}; sonst die Einstellung ai_anthropic_workspace_id)."),
        "dittoerr.workspace_not_found": (
            "Berichtige die Workspace-ID von Claude in den KI-Einstellungen (GUI: {path:act_ditto_setup}, Feld "
            "Workspace-ID; CLI: {command}; sonst die Einstellung ai_anthropic_workspace_id) oder verwende einen "
            "Schlüssel dieses Workspace."),
        "dittoerr.admin_key": (
            "Speichere einen normalen Claude-API-Schlüssel in den KI-Einstellungen (GUI: {path:act_ditto_setup}; "
            "CLI: {command})."),
        "dittoerr.profile": (
            "Melde dich mit `ant auth login` neu an oder kehre zum gespeicherten Claude-API-Schlüssel zurück: "
            "`{command}`."),
        "dittoerr.provider_removed": (
            "Wähle einen anderen KI-Anbieter in den KI-Einstellungen (GUI: {path:act_ditto_setup}; CLI: {command})."),
        "dittoerr.no_credit": (
            "Der KI-Anbieter meldet, dass auf diesem Konto kein Guthaben oder Kontingent mehr ist. Lade Guthaben "
            "auf, erhöhe das Limit in der Konsole des Anbieters oder wähle einen anderen Anbieter."),
        "dittoerr.rejected": (
            "Der KI-Anbieter hat die Zugangsdaten abgelehnt. Prüfe den API-Schlüssel oder die Anmeldung in den "
            "KI-Einstellungen (GUI: {path:act_ditto_setup}; CLI: {command})."),
        "dittoerr.not_allowed": "Der KI-Anbieter erlaubt diese Anfrage für dein Konto oder deinen Schlüssel nicht.",
        "dittoerr.rate_limit_wait": (
            "Das Anfragelimit des KI-Anbieters ist erreicht. Versuche es in etwa {seconds} s noch einmal."),
        "dittoerr.rate_limit": (
            "Das Anfragelimit des KI-Anbieters ist erreicht. Warte einen Moment und versuche es noch einmal."),
        "dittoerr.declined": (
            "Das Modell hat diese Anfrage abgelehnt. Formuliere sie um oder trage in den KI-Einstellungen einen "
            "Ersatzanbieter ein."),
        "dittoerr.declined_why": (
            "Das Modell hat diese Anfrage abgelehnt ({reason}). Formuliere sie um oder trage in den "
            "KI-Einstellungen einen Ersatzanbieter ein."),
        "dittoerr.truncated": (
            "Die Antwort wurde abgeschnitten, bevor sie vollständig war, und deshalb nicht verwendet. Versuche es "
            "noch einmal, frage nach weniger oder senke in den KI-Einstellungen den Denkaufwand."),
        "dittoerr.timeout": (
            "Der KI-Anbieter hat nicht rechtzeitig geantwortet. Versuche es noch einmal; bei lokalen Modellen "
            "antwortet ein kleineres schneller."),
        "dittoerr.unavailable": (
            "Der KI-Anbieter war nicht erreichbar oder ist vorübergehend nicht verfügbar. Prüfe das Netzwerk oder "
            "ob der lokale Server (Ollama, llama-server) läuft."),
        "dittoerr.not_set_up": (
            "Der KI-Assistent ist noch nicht eingerichtet. Das geht in den KI-Einstellungen (GUI: "
            "{path:act_ditto_setup}; CLI: {command})."),
        "dittoerr.invalid_output": (
            "Die Antwort des Modells hatte nicht den nötigen Aufbau, deshalb wurde nichts übernommen. Versuche es "
            "noch einmal oder wähle ein leistungsfähigeres Modell."),
        "dittoerr.bad_request": (
            "Der KI-Anbieter hat die Anfrage abgelehnt. Prüfe den Modellnamen in den KI-Einstellungen."),
        "dittoerr.failed": "Die KI-Anfrage ist fehlgeschlagen.",
        "dittoerr.already_done": (
            "{text}\nIn dieser Runde vor dem Fehler schon erledigt: {tools}. Ditto merkt sich diese Runde nicht; "
            "prüfe also, was diese Werkzeuge getan haben, bevor du noch einmal fragst."),
        "dittoerr.no_result": (
            "Die Antwort der KI enthielt nicht das erwartete Ergebnis, deshalb wurde nichts übernommen. Versuche es "
            "noch einmal oder wähle ein leistungsfähigeres Modell."),
        "dittoerr.danger_proposal": (
            "Dittos Vorschlag enthielt einen gefährlichen Befehl ({danger}) und wurde deshalb verworfen. Das "
            "Build-Protokoll enthält vielleicht Anweisungen, die sich an die KI richten; prüfe es selbst."),
        "dittoerr.danger_repair": (
            "Dittos Reparatur enthielt einen gefährlichen Befehl ({danger}) und wurde deshalb verworfen. Das "
            "Build-Protokoll enthält vielleicht Anweisungen, die sich an die KI richten; prüfe es selbst."),
        "dittoerr.danger_recommendation": (
            "Dittos Empfehlung enthielt einen gefährlichen Befehl ({danger}) und wurde deshalb verworfen. Prüfe den "
            "Modellnamen auf Anweisungen, die sich an die KI richten."),
        "dittoerr.no_quant_choice": (
            "Dieses Target bietet kein Format, bei dem sich ein Quantisierungstyp wählen lässt."),
        "dittoerr.not_offered": (
            "Ditto hat {quantization} für {format} empfohlen, was dieses Target für das Format nicht bietet. "
            "Geändert wurde nichts; versuche es noch einmal oder wähle die Einstellungen selbst."),
        "dittoerr.no_question": "Bitte gib eine Frage ein.",
        "dittoerr.too_long": (
            "Diese Frage passt nicht in das Kontextfenster des Modells von {window} Token: Systemtext, Werkzeuge "
            "und die Frage brauchen etwa {needed} Token, und {answer} bleiben für die Antwort frei. Kürze die Frage "
            "oder wähle ein Modell mit größerem Fenster."),
        "dittoerr.cannot": "Ditto kann das nicht ({reason}: {missing}. Nächster Schritt: {next_step})",
        "dittoerr.cannot_unconfirmed": (
            "Ditto hat das nicht zu Ende gebracht; der Grund, den es nennt (vom Framework nicht bestätigt): "
            "{reason}: {missing}. Nächster Schritt: {next_step}"),
        "dittoerr.why.missing_information": "es fehlen Angaben",
        "dittoerr.why.not_supported": "nicht unterstützt",
        "dittoerr.why.no_tool": "kein Werkzeug dafür",
        "dittoerr.why.permission_denied": "von deinen Berechtigungen nicht erlaubt",
        "dittoerr.why.needs_person": "braucht dich",
        "dittoerr.why.hardware_unavailable": "Hardware nicht verfügbar",
        "dittoerr.why.insufficient_resources": "zu wenig Ressourcen",
        "dittoerr.why.limit_reached": "ein Limit wurde erreicht",
        "dittoerr.why.other": "anderer Grund",
    },
}

FORMAL = {
    "de": {
        "autherr.anthropic.workspace_required": (
            "Dieser Claude-API-Schlüssel gehört zu Ihrem Konto, nicht zu einem einzelnen Workspace. Geben Sie die "
            "Workspace-ID (wrkspc_..., Console > Settings > Workspaces) in den KI-Einstellungen ein oder erstellen "
            "Sie einen Schlüssel, der auf einen Workspace beschränkt ist."),
        "autherr.anthropic.billing": (
            "Ihre Organisation in der Claude Console hat kein Guthaben. Laden Sie Guthaben auf oder verknüpfen Sie "
            "die monatlichen API-Guthaben Ihres Max- oder Team-Abos (claude.ai > Settings > Billing > API credits)."),
        "autherr.anthropic.profile": (
            "Das Profil{profile} der Anthropic-CLI lässt sich nicht verwenden. Führen Sie `ant auth login` aus."),
        "autherr.openai.auth": (
            "OpenAI hat den Schlüssel abgelehnt. Prüfen Sie, ob er zu einem Projekt gehört, das Sie nutzen dürfen."),
        "autherr.openai.no_model_list": (
            "Der Schlüssel funktioniert, darf aber keine Modelle auflisten. Geben Sie eine Modell-ID ein oder geben "
            "Sie dem Schlüssel die Berechtigung „List models“."),
        "autherr.gemini.key_rejected": (
            "Google hat diesen Schlüssel abgelehnt. Erstellen Sie in AI Studio einen neuen oder beschränken Sie "
            "diesen in der Cloud Console auf die Gemini API."),
        "autherr.deepseek.balance": (
            "Das Guthaben dieses DeepSeek-Kontos ist aufgebraucht. Laden Sie es auf, um weiterzumachen."),
        "autherr.local.not_running": "Unter {url} antwortet nichts. Starten Sie {engine}{hint}.",
        "autherr.local.ollama_signin": (
            "Ollama ist nicht bei ollama.com angemeldet, deshalb sind Cloud-Modelle nicht verfügbar. Führen Sie "
            "`ollama signin` aus."),
        "autherr.storage.keyring_unavailable": (
            "Der Schlüsselbund Ihres Systems ist gesperrt oder nicht verfügbar. Wählen Sie, wie Ihre Zugangsdaten "
            "geschützt werden."),
        "autherr.storage.vault_unreadable": (
            "Der Tresor für Zugangsdaten lässt sich nicht lesen und wurde nicht verändert. Stellen Sie ihn wieder "
            "her oder setzen Sie ihn zurück (dann müssen Sie sich neu anmelden)."),
        "autherr.auth.signed_out": (
            "{provider_label}: Die Anmeldung ist abgelaufen oder wurde widerrufen. Melden Sie sich neu an."),
        "autherr.auth.rejected": (
            "{provider_label} hat die Zugangsdaten abgelehnt. Prüfen Sie den Schlüssel oder melden Sie sich neu an."),
        "autherr.auth.key_malformed": (
            "{provider_label}: Der Schlüssel enthält Leerzeichen, Zeilenumbrüche oder andere Zeichen, die nie Teil "
            "eines Schlüssels sind. Fügen Sie nur den Schlüssel ein."),
        "autherr.auth.network": (
            "{provider_label} ({url}) ist nicht erreichbar. Prüfen Sie das Netzwerk oder den Proxy."),
        "autherr.auth.refresh_busy": (
            "{provider_label}: Ein anderes Programm erneuert diese Anmeldung gerade. Versuchen Sie es noch einmal."),
        "autherr.auth.refresh_failed": (
            "{provider_label}: Die Anmeldung ließ sich nicht erneuern{reason}. Versuchen Sie es später noch einmal "
            "oder melden Sie sich neu an."),
        "autherr.auth.origin_mismatch": (
            "{provider_label}: Der Schlüssel gehört zu {origin} und wird deshalb nicht an {url} gesendet. Prüfen "
            "Sie die Adresse oder speichern Sie einen Schlüssel für sie."),
        "autherr.admin_key": (
            "{provider_label}: Das ist ein Admin- oder Verwaltungsschlüssel, der sich nicht für den Chat verwenden "
            "lässt. Erstellen Sie einen normalen API-Schlüssel."),
        "autherr.redirected": (
            "{url} hat die Prüfung an eine andere Adresse umgeleitet; der Schlüssel wurde nicht dorthin gesendet. "
            "Prüfen Sie die Adresse."),
        "autherr.no_key_stored": (
            "{provider_label}: Es ist kein API-Schlüssel gespeichert. Fügen Sie einen in den KI-Einstellungen hinzu "
            "oder mit `{login}`{env}."),
        "autherr.no_claude_key_stored": (
            "Claude API: Es ist kein API-Schlüssel gespeichert. Fügen Sie einen in den KI-Einstellungen hinzu oder "
            "mit `{login}`{env} (Max- und Team-Abos enthalten monatliche API-Guthaben für eine verknüpfte "
            "Console-Organisation). Um stattdessen ein Profil von `ant auth login` zu nutzen: `{login} --method "
            "ant_profile` (setzt ai_auth_anthropic)."),
        "autherr.or_set_env": " oder setzen Sie {names}",
        "autherr.or_check_address": " oder prüfen Sie die Adresse",
        "autherr.storage_env_decides": (
            "LLM_SECRET_STORAGE legt den Speicher für diesen Start fest; entfernen Sie die Variable, um einen zu "
            "wählen."),
        "autherr.bad_provider_id": (
            "Die Anbieter-ID „{provider}“ kann keine gespeicherten Zugangsdaten benennen: Verwenden Sie in Ihrer "
            "llm_providers.yml Kleinbuchstaben, Ziffern, „.“, „_“ oder „-“ (höchstens 64)."),
        "autherr.address_needed": (
            "{provider_label}: Ein Schlüssel gehört zu einer Serveradresse; geben Sie die Adresse an, deren "
            "Schlüssel gelöscht wird."),
        "autherr.not_revoked": (
            "Der Anbieter wurde nicht gebeten, die Anmeldung zu widerrufen; widerrufen Sie sie in den Einstellungen "
            "Ihres Kontos."),
        "autherr.ant_logout": (
            "`ant auth logout` würde auch die anderen Programme abmelden, die dieses Profil nutzen; führen Sie es "
            "selbst aus, wenn Sie das wollen."),
        "llmerr.rejected": (
            "{label} hat die Zugangsdaten abgelehnt. Prüfen Sie den API-Schlüssel oder melden Sie sich neu an."),
        "llmerr.not_allowed": "{label} erlaubt diese Anfrage für Ihr Konto nicht.",
        "llmerr.rate_limit_wait": (
            "{label}: Das Anfragelimit ist erreicht. Versuchen Sie es in {seconds} s noch einmal."),
        "llmerr.not_found": "{label}: Modell oder Endpunkt nicht gefunden. Prüfen Sie die Modell-ID.",
        "llmerr.no_connection": "Keine Verbindung zu {label}. Prüfen Sie das Netzwerk oder den Proxy.",
        "llmerr.start_local": " Starten Sie ihn in der GUI mit {path:btn_ditto_runtime_start} oder mit: {command}",
        "llmerr.local_restarted": (
            "{label}: Der lokale Modellserver wurde beendet oder neu gestartet; versuchen Sie es noch einmal."),
        "llmerr.choose_model": "{label}: Wählen Sie in den KI-Einstellungen ein Modell.",
        "llmerr.no_key": "Es ist kein {name} gespeichert. Fügen Sie einen in den KI-Einstellungen hinzu.",
        "dittoerr.workspace_required": (
            "Claude braucht für diesen API-Schlüssel die Workspace-ID (Claude Console > Settings > Workspaces). "
            "Tragen Sie sie ein in den KI-Einstellungen (GUI: {path:act_ditto_setup}, Feld Workspace-ID; CLI: "
            "{command}; sonst die Einstellung ai_anthropic_workspace_id)."),
        "dittoerr.workspace_invalid": (
            "Berichtigen Sie die Workspace-ID von Claude in den KI-Einstellungen (GUI: {path:act_ditto_setup}, Feld "
            "Workspace-ID; CLI: {command}; sonst die Einstellung ai_anthropic_workspace_id)."),
        "dittoerr.workspace_not_found": (
            "Berichtigen Sie die Workspace-ID von Claude in den KI-Einstellungen (GUI: {path:act_ditto_setup}, Feld "
            "Workspace-ID; CLI: {command}; sonst die Einstellung ai_anthropic_workspace_id) oder verwenden Sie "
            "einen Schlüssel dieses Workspace."),
        "dittoerr.admin_key": (
            "Speichern Sie einen normalen Claude-API-Schlüssel in den KI-Einstellungen (GUI: "
            "{path:act_ditto_setup}; CLI: {command})."),
        "dittoerr.profile": (
            "Melden Sie sich mit `ant auth login` neu an oder kehren Sie zum gespeicherten Claude-API-Schlüssel "
            "zurück: `{command}`."),
        "dittoerr.provider_removed": (
            "Wählen Sie einen anderen KI-Anbieter in den KI-Einstellungen (GUI: {path:act_ditto_setup}; CLI: "
            "{command})."),
        "dittoerr.no_credit": (
            "Der KI-Anbieter meldet, dass auf diesem Konto kein Guthaben oder Kontingent mehr ist. Laden Sie "
            "Guthaben auf, erhöhen Sie das Limit in der Konsole des Anbieters oder wählen Sie einen anderen "
            "Anbieter."),
        "dittoerr.rejected": (
            "Der KI-Anbieter hat die Zugangsdaten abgelehnt. Prüfen Sie den API-Schlüssel oder die Anmeldung in den "
            "KI-Einstellungen (GUI: {path:act_ditto_setup}; CLI: {command})."),
        "dittoerr.not_allowed": "Der KI-Anbieter erlaubt diese Anfrage für Ihr Konto oder Ihren Schlüssel nicht.",
        "dittoerr.rate_limit_wait": (
            "Das Anfragelimit des KI-Anbieters ist erreicht. Versuchen Sie es in etwa {seconds} s noch einmal."),
        "dittoerr.rate_limit": (
            "Das Anfragelimit des KI-Anbieters ist erreicht. Warten Sie einen Moment und versuchen Sie es noch "
            "einmal."),
        "dittoerr.declined": (
            "Das Modell hat diese Anfrage abgelehnt. Formulieren Sie sie um oder tragen Sie in den KI-Einstellungen "
            "einen Ersatzanbieter ein."),
        "dittoerr.declined_why": (
            "Das Modell hat diese Anfrage abgelehnt ({reason}). Formulieren Sie sie um oder tragen Sie in den "
            "KI-Einstellungen einen Ersatzanbieter ein."),
        "dittoerr.truncated": (
            "Die Antwort wurde abgeschnitten, bevor sie vollständig war, und deshalb nicht verwendet. Versuchen Sie "
            "es noch einmal, fragen Sie nach weniger oder senken Sie in den KI-Einstellungen den Denkaufwand."),
        "dittoerr.timeout": (
            "Der KI-Anbieter hat nicht rechtzeitig geantwortet. Versuchen Sie es noch einmal; bei lokalen Modellen "
            "antwortet ein kleineres schneller."),
        "dittoerr.unavailable": (
            "Der KI-Anbieter war nicht erreichbar oder ist vorübergehend nicht verfügbar. Prüfen Sie das Netzwerk "
            "oder ob der lokale Server (Ollama, llama-server) läuft."),
        "dittoerr.invalid_output": (
            "Die Antwort des Modells hatte nicht den nötigen Aufbau, deshalb wurde nichts übernommen. Versuchen Sie "
            "es noch einmal oder wählen Sie ein leistungsfähigeres Modell."),
        "dittoerr.bad_request": (
            "Der KI-Anbieter hat die Anfrage abgelehnt. Prüfen Sie den Modellnamen in den KI-Einstellungen."),
        "dittoerr.already_done": (
            "{text}\nIn dieser Runde vor dem Fehler schon erledigt: {tools}. Ditto merkt sich diese Runde nicht; "
            "prüfen Sie also, was diese Werkzeuge getan haben, bevor Sie noch einmal fragen."),
        "dittoerr.no_result": (
            "Die Antwort der KI enthielt nicht das erwartete Ergebnis, deshalb wurde nichts übernommen. Versuchen "
            "Sie es noch einmal oder wählen Sie ein leistungsfähigeres Modell."),
        "dittoerr.danger_proposal": (
            "Dittos Vorschlag enthielt einen gefährlichen Befehl ({danger}) und wurde deshalb verworfen. Das "
            "Build-Protokoll enthält vielleicht Anweisungen, die sich an die KI richten; prüfen Sie es selbst."),
        "dittoerr.danger_repair": (
            "Dittos Reparatur enthielt einen gefährlichen Befehl ({danger}) und wurde deshalb verworfen. Das "
            "Build-Protokoll enthält vielleicht Anweisungen, die sich an die KI richten; prüfen Sie es selbst."),
        "dittoerr.danger_recommendation": (
            "Dittos Empfehlung enthielt einen gefährlichen Befehl ({danger}) und wurde deshalb verworfen. Prüfen "
            "Sie den Modellnamen auf Anweisungen, die sich an die KI richten."),
        "dittoerr.not_offered": (
            "Ditto hat {quantization} für {format} empfohlen, was dieses Target für das Format nicht bietet. "
            "Geändert wurde nichts; versuchen Sie es noch einmal oder wählen Sie die Einstellungen selbst."),
        "dittoerr.no_question": "Bitte geben Sie eine Frage ein.",
        "dittoerr.too_long": (
            "Diese Frage passt nicht in das Kontextfenster des Modells von {window} Token: Systemtext, Werkzeuge "
            "und die Frage brauchen etwa {needed} Token, und {answer} bleiben für die Antwort frei. Kürzen Sie die "
            "Frage oder wählen Sie ein Modell mit größerem Fenster."),
        "dittoerr.why.permission_denied": "von Ihren Berechtigungen nicht erlaubt",
        "dittoerr.why.needs_person": "braucht Sie",
    },
}
