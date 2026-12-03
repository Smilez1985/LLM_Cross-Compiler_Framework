Version 3.4.0 · Zuletzt aktualisiert 2026-12-03

# Werkzeugsätze für MCP-Clients statt eines zweiten Servers: Recherche

[English version](MCP_Tool_Sets.md)

Recherchedatum: 2026-12-03. Alle Quellen wurden an diesem Tag abgerufen. Sie stehen am Ende und werden als [n] zitiert.
Fakten stammen aus der zitierten Quelle. Mit **[Schlussfolgerung]** markierter Text ist unser eigener Schluss. Mit
**[Unbestätigt]** markierter Text ließ sich nicht an einer Primärquelle prüfen.

Der Maintainer fragte, ob der Modul-Wizard einen eigenen MCP-Server bekommen soll, weil die 40 gelisteten Werkzeuge
des Frameworks voll sind: Dieser Server böte nur, was der Wizard braucht, und falls ein Client höchstens 40 Werkzeuge
über alle seine Server nimmt, hinge das Framework beim Start und Ende des Wizards den einen Server aus und den anderen
ein. Der Maintainer wollte zuerst die Recherche; die Entscheidung steht in Abschnitt 6.

## 1. Woher die 40 kommt, und die Grenzen der Clients heute

- **Cursor.** Die Zahl geht auf Cursors Dokumentation von 2025 zurück, zitiert in seinem Forum: „Cursor will only send
  the first 40 tools to the Agent“; ein Forumsnutzer meldete im März 2025 „an effective limit of 40 tools that can be
  enabled in total across all MCP servers“ [1]. **[Unbestätigt]** Ob die Grenze noch gilt: Die Adresse von Cursors
  MCP-Dokumentation antwortete mit einer dauerhaften Weiterleitung auf einen anderen Host und Produktnamen
  (docs.grok.com) und wurde nicht gelesen; eine Sekundärquelle vom November 2026 sagt, die aktuelle Seite „gives no
  number“ und Cursor lade Werkzeugdetails inzwischen bei Bedarf („dynamic context discovery“, Januar 2026) [1]. Viele
  Anleitungen von 2026 wiederholen die 40 ohne Primärquelle.
- **VS Code (Copilot).** „Cannot have more than 128 tools per request“ im Local-Harness, mit der experimentellen
  Einstellung `github.copilot.chat.virtualTools.threshold`, die Werkzeuge „for on-demand discovery“ gruppiert; das
  Local-Harness ist abgekündigt und soll im Februar 2027 entfallen; für das Copilot-Harness wird keine solche Grenze
  genannt [2].
- **Claude Code.** „Claude Code doesn't impose a fixed per-server tool cap; the practical limit is your context window
  budget“; die Werkzeugsuche hält Werkzeugdefinitionen zurück, „until Claude needs them“ [3].
- Das Framework führt `MAX_LISTED_TOOLS = 40` mit dem Kommentar „some clients cap the number of tools (Cursor: 40)“
  und warnt in `get_status`, wenn für einen Client mehr als 40 Werkzeuge gelistet sind.

**[Schlussfolgerung]** Die 40 ist die Grenze eines Clients (Cursor), gezählt über alle seine Server zusammen. Ein zweiter
Server des Frameworks höbe sie in Cursor nicht an; er hülfe nur, wenn der erste Server gleichzeitig abgeschaltet würde.

## 2. Kann das Framework Server bei einem Client ein- und aushängen?

- Welche Server ein Client nutzt, steht in dessen eigener Konfiguration (Cursors `mcp.json`, Claude Codes `/mcp` und
  seine Einstellungen, die MCP-Konfiguration von VS Code) [2][3]. Keine Quelle beschreibt eine Protokollnachricht, mit
  der ein Server einen Client bittet, einen anderen Server zu verbinden oder zu trennen.
- **[Schlussfolgerung]** Automatisches Ein- und Aushängen hieße, dass das Framework die Konfigurationsdateien der
  Clients umschreibt; die meisten Clients lesen sie beim Start, die Änderung wirkte also erst nach einem Neustart, und
  das Framework schriebe in die Dateien eines anderen Programms. Das ist das Gegenteil dessen, wie das Framework bisher
  mit anderen Programmen umgeht.

## 3. Der Weg des Protokolls: eine wechselnde Werkzeugliste in einem Server

- Ein Server mit Werkzeugen erklärt die Fähigkeit `tools` mit `listChanged`; „`listChanged` indicates whether the server
  will emit notifications when the list of available tools changes“ [4].
- Revision 2026-07-28: „When the list of available tools changes, servers that declared the `listChanged` capability
  SHOULD send a notification to clients that have opened a `subscriptions/listen` stream with `toolsListChanged: true`“
  [4]; der HTTP-GET-Endpunkt und `resources/subscribe` werden durch `subscriptions/listen` ersetzt, Sitzungen auf
  Protokollebene und der Header `Mcp-Session-Id` entfallen [5].
- Wovon die Liste abhängen darf: `tools/list` liefert „the set of tools currently available to the requesting client“;
  sie „MUST NOT vary per-connection or as a side effect of other requests on the connection“, „MAY vary by the
  authorization presented on the request — for example, returning only the tools the caller's granted scopes permit“
  [4]; „List endpoints (`tools/list`, `resources/list`, `prompts/list`) no longer vary per-connection“ [5].
- **[Schlussfolgerung]** Ein Werkzeugsatz, der wechselt, weil die Person im Framework den Wizard gestartet hat, ist eine
  Änderung am Zustand des Servers, nicht an einer Verbindung, und ein Werkzeugsatz pro Client-Token ist eine Variation
  nach Autorisierung: Beides passt zur Revision. Ein Werkzeugsatz, der wechselt, weil die KI auf derselben Verbindung
  ein Werkzeug aufgerufen hat („öffne den Wizard, dann siehst du die Wizard-Werkzeuge“), ist eine Nebenwirkung einer
  Anfrage auf der Verbindung und passt nicht.
- Ein Server kann nicht immer nur einen Client benachrichtigen: Das Go-SDK konnte `list_changed` bis zu einem Issue vom
  Oktober 2026, geschlossen im November 2026, nur an alle Sitzungen senden [6]. **[Schlussfolgerung]** Für das
  Framework ist ein Rundruf harmlos: Jeder Client holt dann seine eigene Liste neu.

## 4. Reagieren die Clients auf `list_changed`?

| Client | Was die Quellen sagen |
|---|---|
| Claude Code | Doku: in einer interaktiven Sitzung „Claude Code fetches the updated list from that server“; mit `-p` und im Agent SDK wird nur die Werkzeugliste aufgefrischt; auf der 2026-07-28-Laufzeit über einen offen gehaltenen Stream, sonst „reconnect the server from `/mcp`“ [3]. Ein Issue vom Mai 2026 meldete, die Benachrichtigung werde ignoriert; es wurde als Duplikat eines anderen Issues geschlossen, dessen Stand nicht geprüft wurde [7]. |
| Cursor | Forum, Mai 2026: „When an MCP server sends notifications/tools/list_changed mid-session, Cursor CLI ignores it“; keine Antwort des Herstellers, kein Fix genannt [8]. Ein Tracker eines Dritten führt Cursor als nicht unterstützt (Version 0.47, sein Quellenlink sieht nach Platzhalter aus) [9]. |
| VS Code | Seine MCP- und Werkzeugseiten erwähnen `list_changed` nicht [2]; der Tracker führt es als unterstützt, „Supports dynamic tool discovery at runtime“ (von Hand geprüft, Juli 2026) [9]. |
| Windsurf, Cline, opencode | Laut Tracker unterstützt, nur durch automatische Prüfungen vom Februar 2026 [9]. |
| Claude Desktop, Copilot CLI, Zed, Codex, Gemini CLI, JetBrains, Continue und andere | Im Tracker nicht geführt oder „unknown“ [9]. |

**[Schlussfolgerung]** Nur Claude Code dokumentiert das Verhalten selbst. Cursor, der Client, von dem die 40 stammt,
reagiert nach den einzigen gefundenen Quellen nicht auf die Benachrichtigung. Eine wechselnde Werkzeugliste müsste also
auch ohne sie funktionieren: mit dem Satz, den der Client bei seinem nächsten Start oder Neuverbinden sieht.

## 5. Was das Framework schon hat

- Der Modul-Wizard ist keine Gruppe von Werkzeugen: Er wird über das eine Werkzeug `gui` mit den Aktionen
  `wizard_state`, `wizard_open`, `wizard_fill`, `wizard_next`, `wizard_back` und `wizard_docs` erreicht
  (`orchestrator/tools/tools_gui.py`), dazu `create_target_module` und `get_target_capabilities`. Er belegt einen bis
  drei der 40 Plätze.
- Der gelistete Satz hängt schon vom Aufrufer ab: Ein Werkzeug, das die Rechte eines Tokens verweigern, und jedes
  optionale Werkzeug, das die Person nicht eingeschaltet hat, wird nicht gelistet; `permissions(caller)` zählt, was pro
  Token gelistet ist.
- Der Server sendet `ToolsListChanged` schon (`orchestrator/mcp_server.py`, `changes()`): wenn sich die
  Werkzeugrechte oder die Tokens auf der Platte ändern, zusammen mit `PromptsListChanged` und `ResourcesListChanged`.
  Das verwendete SDK ist `mcp` 2.3.0, das `send_tool_list_changed` und den Stream `subscriptions/listen` mit
  `tools_list_changed` hat.

## 6. Möglichkeiten

1. **Ein zweiter MCP-Server für den Wizard (die Frage, wie gestellt).** Macht höchstens drei Plätze frei; in Cursor
   zählen beide Server zusammen; Ein- und Aushängen heißt Client-Konfiguration umschreiben. **[Schlussfolgerung]** Nicht
   empfohlen.
2. **Werkzeugsätze pro Client-Token, von der Person gewählt.** Die Person gibt einem Client in den Werkzeugrechten einen
   benannten Satz (Kern, Wizard, Upstream, Board, ...); jeder Satz hat höchstens 40; die Liste wechselt nach
   Autorisierung, wie die Revision es erlaubt; der vorhandene Beobachter sendet `list_changed`, wenn sich die Wahl
   ändert, und ein Client ohne Unterstützung sieht den Satz bei seinem nächsten Start. Funktioniert mit jedem Client.
3. **Ein Satz, der dem offenen Fenster folgt.** Öffnet die Person den Wizard (oder ein anderes Fenster mit eigenen
   Werkzeugen), wird der Satz des Servers für die Clients, die das gewählt haben, zum Satz dieses Fensters, und
   `list_changed` geht hinaus; schließt es, kommt der Kernsatz zurück. Passt zur Revision (eine Änderung am Zustand des
   Servers, nicht an einer Verbindung) und geschieht automatisch, wie der Maintainer es wollte, aber nur bei Clients,
   die auf die Benachrichtigung reagieren (heute nur für Claude Code dokumentiert); bei Cursor wirkte es frühestens
   beim nächsten Start. **[Schlussfolgerung]** Als Ergänzung zu Möglichkeit 2, nie als einziger Weg.

Möglichkeit 2, wahlweise mit 3, beendete auch die Regel, dass jede neue Funktion ein optionales Werkzeug werden muss,
sobald die 40 voll sind: Ein Satz hat eigenen Platz.

**Entschieden am 2026-12-03** ([Entscheidung](../DESIGN_DE.md#decision-round-137)): kein zweiter Server; Möglichkeit 2
mit Möglichkeit 3 als Opt-in pro Aufrufer; `MAX_LISTED_TOOLS = 40` bleibt nur als Schwelle einer Warnung für Cursor,
und der Katalog darf darüber wachsen. Cursors eigene Grenze wird als Cursors Sache hingenommen.

## 7. Offene Punkte

- Cursors aktuelle Dokumentation zur Grenze und zu `list_changed` (die Adresse leitet auf ein anderes Produkt um; nicht
  gelesen). Ein Test mit einem echten Client klärte beides.
- Der Stand des Claude-Code-Issues, zugunsten dessen die Meldung vom Mai 2026 geschlossen wurde [7].
- Ob das Copilot-Harness von VS Code auf `list_changed` reagiert (der Tracker sagt ja, die Doku schweigt).
- Welche Fenster außer dem Wizard einen eigenen Satz bekämen.

## 8. Quellen

1. eSEOspace, „Too Many MCP Tools Warning: How to Fix It (VS Code, Cursor, Claude Code)“, November 2026 (Sekundärquelle; zitiert Cursors Doku und Forum von 2025), https://eseospace.com/blog/fix-mcp-too-many-tools-warning/
2. Visual Studio Code Docs, „Add and use MCP servers“, https://code.visualstudio.com/docs/copilot/chat/mcp-servers, und „Use tools with agents“, https://code.visualstudio.com/docs/agents/run/tools
3. Claude Code Docs, „Connect Claude Code to tools via MCP“, https://code.claude.com/docs/en/mcp
4. Model Context Protocol, Spezifikation, „Tools“, https://modelcontextprotocol.io/specification/latest/server/tools
5. Model Context Protocol, Spezifikation 2026-07-28, „Key Changes“, https://modelcontextprotocol.io/specification/2026-07-28/changelog
6. modelcontextprotocol/go-sdk, Issue 1480, „list_changed can only be broadcast; a server cannot notify one session“, https://github.com/modelcontextprotocol/go-sdk/issues/1480
7. anthropics/claude-code, Issue 62058, „MCP: notifications/tools/list_changed not acted on mid-session“, https://github.com/anthropics/claude-code/issues/62058
8. Cursor Community Forum, „MCP: notifications/tools/list_changed not acted on mid-session“, Mai 2026, https://forum.cursor.com/t/mcp-notifications-tools-list-changed-not-acted-on-mid-session/161459
9. canimcp.dev, „list_changed notifications — MCP client support“ (Tracker eines Dritten), https://canimcp.dev/feature/tools.listChanged/
