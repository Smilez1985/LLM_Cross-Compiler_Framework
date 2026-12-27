# Changelog

Alle nennenswerten Änderungen an diesem Projekt stehen in dieser Datei: nur fertige Arbeit, verdrahtet, getestet
und zusammen mit ihrem Code committet. Englische Fassung: [CHANGELOG.md](CHANGELOG.md).

Das Format basiert auf [Keep a Changelog 1.1.0](https://keepachangelog.com/de/1.1.0/),
und dieses Projekt hält sich an [Semantic Versioning 2.0.0](https://semver.org/lang/de/spec/v2.0.0.html). Ein Punkt
weicht bewusst ab: Es gibt keinen Abschnitt `[Unreleased]`. Jeder Eintrag beginnt mit Zeitstempel und Version
(`` `JJJJ-MM-TT HH:MM UTC` · `vX.Y.Z` ``) und steht unter der Version, in der er landet. Geplante Arbeiten stehen in
der [Roadmap](docs/ROADMAP_DE.md), nicht hier; wie das Framework gebaut ist und warum, steht im
[Design](docs/DESIGN_DE.md).

## [3.4.0] - 2026-12-27

### Hinzugefügt
- `2026-12-26 22:51 UTC` · `v3.4.0` **Sobald dein Tresor in `llmcf-store` umgezogen ist, werden deine KI-Anbieter und dein Qdrant-Server mit deinen Schlüsseln dort genutzt; der letzte Teil des Umschaltens** ([Design](docs/DESIGN_DE.md#secrets-anmeldung-und-konten), [Entscheidung](docs/DESIGN_DE.md#decision-round-160)): Dein Prozess liest deine KI-Anbieter-Schlüssel, deine Anmeldungen und deinen Qdrant-Schlüssel nicht mehr. Er gibt stattdessen einen Platzhalter weiter, der kein Secret ist, und der Dienst setzt deinen Schlüssel in jede Anfrage ein und schickt sie nur an die Hosts, für die er gespeichert wurde (`x-api-key` für Claude, Bearer für OpenAI-kompatible APIs, `api-key` für Qdrant). Eine Anmeldung wird im Dienst erneuert. Auch die Guthaben-Abfrage des Experten mit dem Schlüssel des Aufrufs geht über den Dienst. Ein Schlüssel, den du nach dem Umzug speicherst, bekommt die Hosts seiner Server-Adresse, sonst seines Anbieters. Das behebt auch, dass eine nach dem Umzug ohne Adresse gespeicherte Anmeldung gar keine Hosts bekam. Ein Schlüssel, den du in die Anmeldeprüfung tippst, wird weiterhin über deine eigene Verbindung geprüft. Mit deinem eigenen Tresor ändert sich nichts. Jeder Teil des Frameworks nutzt jetzt den Dienst, sobald dein Tresor umgezogen ist; der Umzug selbst beginnt noch nicht von selbst.
- `2026-12-26 20:07 UTC` · `v3.4.0` **Sobald dein Tresor in `llmcf-store` umgezogen ist, wird Hugging Face mit deinem Token dort genutzt; der Teil des Umschaltens für Hugging Face** ([Design](docs/DESIGN_DE.md#secrets-anmeldung-und-konten), [Entscheidung](docs/DESIGN_DE.md#decision-round-160)): Dein Prozess gibt statt deines Hugging-Face-Tokens einen Platzhalter weiter, der kein Secret ist. Die Modell-Abfragen, der Build-Plan, der Builder, die Downloads des Browsers, das Archiv und die KI-Werkzeuge nutzen ihn alle. Eine Anfrage mit dem Platzhalter geht über den Dienst, der dein Token an seine Stelle setzt und sie nur an huggingface.co schickt. Eine Umleitung in den Dateispeicher des Hubs geht über deine eigene Verbindung hinaus, ohne Platzhalter und ohne dein Token. Wann das Token mitgeht, bleibt wie bisher: nur für zugangsbeschränkte oder private Repositories oder nachdem Hugging Face eine Anfrage ohne Token abgelehnt hat. Mit deinem eigenen Tresor ändert sich nichts. Die KI-Anbieter und Qdrant folgen im nächsten Teil, und der Umzug beginnt erst danach.
- `2026-12-26 17:35 UTC` · `v3.4.0` **Sobald dein Tresor in `llmcf-store` umgezogen ist, nutzen ihn GitHub, die Websuche, das Modell-Ranking, die Guthaben-Abfrage und deine Schlüssel dort; die erste Hälfte des Umschaltens** ([Design](docs/DESIGN_DE.md#secrets-anmeldung-und-konten), [Entscheidung](docs/DESIGN_DE.md#decision-round-160)): Beim Start erkennt das Framework an der Markierung des Umzugs, ob dein Tresor im Dienst liegt, und nutzt ihn dann dort. Lässt sich der Ort nicht feststellen, nutzt es den Dienst, nie die alte Kopie. Ein Aufruf, der ein Secret braucht, nennt es, und der Dienst setzt es ein und schickt den Aufruf ab, sodass dein Prozess den Wert nie hat. Das gilt für den Leser von GitHub und den Schreiber für Pull Requests, die Such-APIs, den Schlüssel des Rankings und die eigenen Guthaben-Schlüssel. Dein Signierschlüssel und deine age-Identität werden im Dienst genutzt, für Pakete, Boards, Archive und `llm-cli zoo keys`. Der Status und der Hugging-Face-Dialog prüfen nur, ob ein Token gespeichert ist. Die Guthaben-Abfrage erkennt einen neuen Schlüssel an einer Kennung, die der Dienst in seiner Liste mitgibt, nie am Schlüssel selbst. Ein Secret, das du nach dem Umzug speicherst, bekommt die Hosts, an die seine Verwendung es schickt, wie beim Umzug. Mit deinem eigenen Tresor funktioniert alles wie bisher. Hugging Face, die KI-Anbieter und Qdrant folgen in den nächsten Teilen, und der Umzug beginnt erst danach.
- `2026-12-26 13:51 UTC` · `v3.4.0` **`llmcf-store` kann deinen Tresor übernehmen, jedes Secret an seine Hosts gebunden; der erste Teil des Tresor-Umzugs** ([Design](docs/DESIGN_DE.md#secrets-anmeldung-und-konten), [Entscheidung](docs/DESIGN_DE.md#decision-round-160)): Dein Prozess übergibt jedes Secret und jede Anmeldung deines Tresors in Teilen an den Dienst. Jedes ist an die Hosts gebunden, an die sein Zweck es beim Umzug schickt, abgelesen aus den Tabellen der Teile, die es verschicken (Hugging Face, GitHub, die APIs für Suche, Bewertung und Guthaben, dein Qdrant-Server, die Adresse jedes Anbieters oder die Adresse, für die eine Anmeldung gespeichert wurde). Die herausgegebenen Namen, die Paketschlüssel und deine eigenen Namen ziehen ohne Hosts um. Der Dienst vergleicht Anzahl und sha256, schreibt jeden Eintrag, liest jeden zurück und markiert den Tresor erst dann als umgezogen. Jeder umgezogene Name ist ein eigener Eintrag in deinem Audit, nie mit seinem Wert. Dein eigener Tresor bleibt, wie er ist. Noch startet nichts den Umzug von selbst, und nichts nutzt den umgezogenen Tresor vor dem Umschalten.
- `2026-12-26 11:20 UTC` · `v3.4.0` **`llmcf-store` gibt ein Secret nur für die Schlüssel eines ACP-Agenten und das Passwort der Türklingel heraus, jedes Mal protokolliert; der vierte Teil von Schritt (3)** ([Design](docs/DESIGN_DE.md#secrets-anmeldung-und-konten), [Entscheidung](docs/DESIGN_DE.md#decision-round-159)): Die einzige Anfrage, die den Wert eines Secrets zurückgibt, dient nur diesen zwei Zwecken und nur ihren Namen (`acp/<agent>/<VARIABLE>`, `mqtt_password`); jeder andere Name wird abgelehnt, ebenso ein an Hosts gebundenes Secret, das den Dienst nur über seine Weiterleitung verlässt. Jede Herausgabe, auch eine abgelehnte oder eine für einen nicht gespeicherten Namen, ist ein eigener Eintrag in deinem Audit, nie mit dem Wert. Das Starten eines Agenten und die Türklingel lesen ihr Secret über eine Funktion, die mit deinem eigenen Tresor und mit dem im Dienst funktioniert, nach denselben Regeln. Noch wechselt nichts: Das Framework nutzt seinen eigenen Tresor bis zum Umzug des Tresors (Teil 3e).
- `2026-12-26 03:33 UTC` · `v3.4.0` **`llmcf-store` signiert und entschlüsselt mit deinen Schlüsseln selbst, und nur ihre öffentlichen Hälften verlassen ihn; der dritte Teil von Schritt (3)** ([Design](docs/DESIGN_DE.md#secrets-anmeldung-und-konten), [Entscheidung](docs/DESIGN_DE.md#decision-round-159)): Dein Signaturschlüssel (Pakete, was an Boards geschickt wird, Modellarchive) und deine age-Identität (an dich verschlüsselte Pakete) liegen in deinem Tresor im Dienst und werden dort beim ersten Gebrauch erzeugt; ein beschädigter Schlüssel wird nie ersetzt. Der Dienst gibt deine öffentlichen Schlüssel heraus, signiert die übergebenen Bytes und öffnet die Nutzlast eines an dich verschlüsselten Pakets, nachdem dein Prozess die Signatur des Absenders geprüft hat; große Daten gehen in Teilen hoch und werden nur genommen, wenn Größe und sha256 stimmen. Jede Signatur und jede Entschlüsselung steht in der Zusammenfassung der Nutzungen, jeder erzeugte Schlüssel ist ein eigener Eintrag, nie ein Schlüssel oder die Daten. Das Signieren von Paketen, Boards und Modellarchiven funktioniert unverändert mit dem Schlüssel im Dienst. Noch wechselt nichts: Das Framework nutzt seinen eigenen Tresor bis zum Umzug des Tresors (Teil 3e).
- `2026-12-25 15:27 UTC` · `v3.4.0` **`llmcf-store` schickt Aufrufe über HTTP mit deinem Secret selbst, und nur an den Host, für den es gespeichert wurde; der zweite Teil von Schritt (3)** ([Design](docs/DESIGN_DE.md#secrets-anmeldung-und-konten), [Entscheidung](docs/DESIGN_DE.md#decision-round-159)): Ein Aufruf, der ein Secret braucht, nennt es, und der Dienst setzt es ein und schickt den Aufruf: nur an einen Host und Port, an den das Secret beim Speichern gebunden wurde, nur an Adressen, die beim Öffnen der Verbindung geprüft werden (nie ein Cloud-Metadatendienst; unverschlüsseltes http nur in deinem eigenen Netz), und ohne einer Weiterleitung zu folgen. Die Antwort kommt gestreamt zurück, während sie eintrifft, ohne das Secret, sodass ein Host, der die Anfrage zurückspiegelt, es nicht an deine Programme geben kann. Das Zugriffstoken einer Anmeldung wird im Dienst erneuert, bevor es abläuft. Das Protokoll deiner Secrets hält den ersten Gebrauch jedes Secrets durch jeden Prozess fest, danach eine Zählung je Stunde, und jeden abgelehnten Aufruf und jede Erneuerung, nie einen Wert. Anmeldungen, bei denen jede Anfrage signiert werden muss (AWS, Google-Dienstkonten), werden abgelehnt: Noch kein Anbieter des Frameworks nutzt sie, und ihre Signatur kommt mit dem Anbieter in den Dienst, der sie braucht. Noch wechselt nichts: Das Framework schickt seine Aufrufe selbst bis zum Umzug des Tresors (Teil 3e).
- `2026-12-25 08:08 UTC` · `v3.4.0` **`llmcf-store` führt für jede Person einen Tresor für Secrets, und keine seiner Antworten enthält einen Wert; der erste Teil von Schritt (3)** ([Design](docs/DESIGN_DE.md#secrets-anmeldung-und-konten), [Entscheidung](docs/DESIGN_DE.md#decision-round-159)): Der Dienst hält deinen Tresor verschlüsselt in deinem Ordner dort und seinen Schlüssel in einem eigenen Ordner, an den du nicht herankommst: unter Linux eine Datei, die nur das Konto `llmcf` liest, unter Windows eine Datei, die zusätzlich mit DPAPI dieses Kontos geschützt ist. Secrets werden über das Protokoll des Dienstes gespeichert, mit den Hosts aufgelistet, für die sie gespeichert wurden, gelöscht und nach ihrem Status gefragt; ein Wert kommt nie zurück. Ein Secret lässt sich beim Speichern an seine Hosts binden (ein geänderter Host braucht das Secret neu). Jede Änderung wird in deinem Ordner festgehalten, mit dem, der sie gemacht hat, dem Namen und den Hosts, nie dem Wert. Eine Schlüsseldatei, die sich nicht schützen oder öffnen lässt, wird nie durch eine ungeschützte ersetzt; der Dienst sagt, warum der Tresor nicht nutzbar ist. Noch wechselt nichts: Das Framework behält seinen Tresor in deinem eigenen Konto bis zum Umzug des Tresors (Teil 3e); die Weiterleitung für Aufrufe über HTTP, die Kryptografie im Dienst und die beiden Herausgaben kommen davor (Teile 3b bis 3d).
- `2026-12-25 03:14 UTC` · `v3.4.0` **Der Umzug in `llmcf-store` beginnt von selbst, wenn du die GUI oder die CLI startest; Teil (2d) und damit Schritt (2) sind fertig** ([CLI](docs/CLI_Usage_DE.md#knowledge-move), [Design](docs/DESIGN_DE.md#secrets-anmeldung-und-konten), [Entscheidung](docs/DESIGN_DE.md#decision-round-156)): Solange der Umzug angeboten wird, öffnet die GUI beim Start sein Fenster (nach dem Angebot, zu übernehmen, was eine frühere Version im Installationsordner ließ), mit einer Zeile, die sagt, dass es sich von selbst öffnete, und der erste `llm-cli`-Befehl an einem Terminal stellt die Fragen des Umzugs, bevor er läuft. Dein Nein (das Fenster schließen, ohne den Umzug zu starten, oder Nein am Terminal) wird in deinem Zustandsordner festgehalten, sodass beim Start nicht mehr gefragt wird; Tools > Knowledge Snapshots... > In llmcf-store umziehen... und `llm-cli knowledge move` bieten ihn weiter an. Ein misslungener Umzug oder Strg+C bei einer Frage ist keine Antwort und wird beim nächsten Start wieder gefragt. Der MCP-Server, der Agent für Editoren (`llm-cli acp`), Ditto, Skripte und eine in ein anderes Programm geleitete Ausgabe beginnen ihn nie.
- `2026-12-21 18:05 UTC` · `v3.4.0` **Obsidian behält seine Einstellungen in deinem Vault in `llmcf-store`; der zweite Teil des letzten Stücks von Teil (2d)** ([Design](docs/DESIGN_DE.md#secrets-anmeldung-und-konten), [Entscheidung](docs/DESIGN_DE.md#decision-round-156)): Sobald deine Wissensbasis im Markdown-Vault im Dienst liegt, ist der Ordner `.obsidian/` des Vaults dort der einzige Ort, an dem du schreibst. Der Dienst legt ihn an, sobald das Vault da ist, und setzt seine Rechte bei jedem Aufruf neu: Unter Linux gibt eine ACL dir und dem Dienst alles und der Gruppe `llmcf` und den anderen nichts; unter Windows bekommst du Ändern zu dem, was der Ordner erbt. Etwas anderes an seiner Stelle bleibt, wie es ist, und wird genannt, und der Dienst liest nie, was im Ordner liegt. Ein Umzug in das Vault (Tools > Knowledge Snapshots... > In llmcf-store umziehen... oder `llm-cli knowledge move`) nimmt die Obsidian-Einstellungen deines eigenen Vaults mit, nur in einen leeren Ordner und ohne Links, und sagt, wie viele Dateien mitgenommen wurden. Mojo Oracle warnt (`store.folder`), wenn sich der Ordner für dich nicht beschreibbar machen lässt.
- `2026-12-21 14:04 UTC` · `v3.4.0` **Zieh deine Wissensbasis selbst in `llmcf-store` um, und lösch die alte Kopie, wann du willst; der erste Teil des letzten Stücks von Teil (2d)** ([Design](docs/DESIGN_DE.md#secrets-anmeldung-und-konten), [Entscheidung](docs/DESIGN_DE.md#decision-round-156)): Tools > Knowledge Snapshots... > In llmcf-store umziehen... und `llm-cli knowledge move` bieten den Umzug überall an, wo der Dienst eingerichtet ist und antwortet und deine Daten noch nicht umgezogen sind. Sie sagen, was umzieht, fragen nach deinem Ja zum Umzug und zum Embedding-Modell des Dienstes, wenn es noch heruntergeladen werden muss („Nein“ ist die Vorgabe), zeigen jede Phase und fragen für jeden Snapshot in deinem eigenen Ordner, ob er behalten (die Vorgabe), im Dienst neu berechnet oder so übernommen wird, wie er ist. Deine eigene Wissensbasis wird für den ganzen Umzug gehalten, damit inzwischen nichts in sie geschrieben wird; sind die Daten umgezogen, öffnet sich die alte Kopie in keinem Programm mehr, und ein laufendes Framework wechselt bei der nächsten Nutzung zum Dienst. Ein behaltener Snapshot bleibt als noch in deinem eigenen Ordner aufgeführt und kann später umziehen (`llm-cli knowledge snapshots move-old`, Angehakte in llmcf-store umziehen...) oder gelöscht werden (`llm-cli knowledge snapshots delete-old`, Angehakte alte Snapshots löschen...). Die alte Kopie (der Qdrant-Edge-Speicher, der Vault, die Speicherform früherer Versionen und die umgezogenen Aufzeichnungen) hat ihren eigenen Löschplan, nach dem Umzug und jederzeit später von Alte Kopie löschen... und `llm-cli knowledge storage delete-old` angeboten: in den Papierkorb oder endgültig, zuerst protokolliert, und nichts wird gelöscht, solange ein anderes Framework-Programm sie noch hält.
- `2026-12-20 23:41 UTC` · `v3.4.0` **Dittos Angebote ans Archiv warten auf `llmcf-store`, statt verloren zu gehen** ([Design](docs/DESIGN_DE.md#secrets-anmeldung-und-konten), [Entscheidung](docs/DESIGN_DE.md#decision-round-155)): Sind deine Daten in den Dienst umgezogen, wird ein Angebot, das Dittos Archiv aus einem Werkzeug-Ergebnis oder dem Ende eines Builds lernt, in deinem eigenen Zustandsordner behalten, wenn der Dienst 30 Sekunden nicht antwortete, und nachgereicht, sobald er wieder antwortet: das älteste zuerst, jedes vom Dienst mit allen Regeln des Archivs geprüft, wie es sofort geprüft worden wäre. Solange Angebote warten, wird ein neues ohne die 30 Sekunden behalten; das Framework fragt den Dienst jede Minute und nach jedem Start erneut. Nur einer deiner Prozesse reicht sie zugleich nach, ein Angebot verlässt den Ordner erst, wenn der Dienst es angenommen hat, und höchstens 1000 werden behalten. Deine eigenen Handlungen und Aufrufe einer KI werden nie behalten: Sie sagen, dass sie nicht liefen. Mojo Oracle sagt, wie viele Angebote warten (`store.waiting`).
- `2026-12-20 21:00 UTC` · `v3.4.0` **Sind deine Daten umgezogen, nutzt das Framework `llmcf-store`; das zweite Stück von Teil (2d)** ([Design](docs/DESIGN_DE.md#secrets-anmeldung-und-konten), [Entscheidung](docs/DESIGN_DE.md#decision-round-155)): GUI, CLI, MCP-Server und Ditto nutzen die Wissensbasis, Dittos Archiv, die Korrekturen, die Schnappschüsse und ihren Papierkorb im Dienst, sobald die Markierung des Umzugs in deinem Ordner dort liegt. Dein eigener Prozess liest diese Markierung, so braucht die Entscheidung keinen laufenden Dienst; wo sie sich nicht lesen lässt und der Dienst nicht antwortet, fällt das Framework nie auf die alte Kopie in deinem Konto zurück. Tools > Knowledge Snapshots... und `llm-cli knowledge snapshots` listen, löschen und exportieren die Schnappschüsse des Dienstes mit seiner Zeile zur Festplatte, die Wiederherstellung durch eine KI misst die Platte des Dienstes, und File > Trash... und `llm-cli trash` zeigen deinen eigenen Papierkorb und den Papierkorb des Dienstes mit deinen gelöschten Schnappschüssen nebeneinander. Ein Wissenspaket, eine Quelle, die an ihrer ID gefunden wird, und deine Handlungen an Dittos Archiv (mit dem Kanal, aus dem sie kommen) funktionieren wie bisher. Antwortet der Dienst nicht, wartet eine Anfrage bis zu 30 Sekunden, während das System ihn neu startet, und sagt dann klar, dass sie nicht lief; ein Aufruf, der nach dem Senden abbrach, wird nie wiederholt. Wissenspakete werden beim Start nicht importiert, solange der Dienst nicht antwortet. Das Umwandeln der alten Speicherform und das Löschen eines nicht genutzten Speichers werden nach dem Umzug nicht angeboten: Die alte Kopie in deinem Ordner bleibt, wie sie ist, bis eine spätere Version ihr Entfernen anbietet. Noch startet nichts den Umzug.
- `2026-12-20 15:14 UTC` · `v3.4.0` **Deine Wissensbasis kann geprüft in `llmcf-store` umziehen; das erste Stück von Teil (2d)** ([Design](docs/DESIGN_DE.md#secrets-anmeldung-und-konten), [Entscheidung](docs/DESIGN_DE.md#decision-round-153)): Dein eigener Prozess übergibt dem Dienst in Teilen, was dein Konto hält: die Wissensbasis und Dittos Archiv mit ihren Vektoren, deinen Datensatz der Korrekturen und den deines letzten Speicherwechsels. Der Dienst vergleicht die Zahlen und Inhalts-Hashes mit dem Gesendeten und berechnet dann etwa 2 % der Vektoren selbst, zufällig gezogen, sodass der Absender nicht wissen kann, welche: Stimmen alle, behält er die übergebenen Vektoren, weicht einer ab, berechnet er alle. Er schreibt sie, prüft jeden Punkt an seiner ID und seinen Feldern und eine Stichprobe mit einer Suche nach ihrem eigenen Text, indexiert die eigenen Dokumente des Frameworks selbst aus seiner Installation (diese Punkte verlassen deinen Prozess nie), macht seinen ersten Schnappschuss und markiert erst dann deine Daten als umgezogen; was nicht stimmt, zieht nichts um, und ein neuer Umzug beginnt von vorn. Das Markdown-Vault zieht seine Seiten ohne Vektoren um. Deine alten Schnappschüsse ziehen einzeln nach deiner Wahl um: Sie bleiben in deinem Ordner, ziehen mit Vektoren um, die der Dienst berechnet, oder so, wie sie sind. In deinem eigenen Konto ändert sich nichts. Mojo Oracle sagt, ob deine Daten umgezogen sind, wann, wie und mit welchem ersten Schnappschuss. Noch startet nichts den Umzug, und das Framework nutzt bis zum Umschalten weiter die Wissensbasis in deinem eigenen Konto.
- `2026-12-19 18:42 UTC` · `v3.4.0` **Korrekturen und Markdown-Export von Dittos Archiv gehen über `llmcf-store`; Teil (2c), Dittos Archiv, ist fertig** ([Design](docs/DESIGN_DE.md#secrets-anmeldung-und-konten), [Entscheidung](docs/DESIGN_DE.md#decision-round-149)): das letzte Stück von Teil (2c). Eine Korrektur, die Ditto für einen Archiveintrag vorschlägt (ihn löschen, oder ihn mit seinem Wert, seinem Satz und öffentlichen https-Quellen korrigieren), wird im Dienst geprüft und nur an dem Eintrag ausgeführt, den du gezeigt bekommen und angenommen hast; hat sich der Eintrag inzwischen geändert, ändert sich nichts. Der Eintrag, wie er war, bleibt in deinem Datensatz der Korrekturen, also bringt dein Rückgängig ihn im Dienst zurück, und eine Kopie deines bestätigten Textes, die die Korrektur angelegt hat, verschwindet wieder. Den Markdown-Export des Archivs schreibt dein eigener Prozess in den Ordner, den du wählst, mit dem einen Markdown-Schreiber des Frameworks, aus den Einträgen, die der Dienst in Teilen übergibt, also schreibt der Dienst nie in einen Ordner von dir; mit dem Markdown-Vault wird er wie bisher abgelehnt (dort ist das Archiv schon Markdown). Bis zum Umschalten (2d) nutzt das Framework weiter das Archiv in deinem eigenen Konto.
- `2026-12-19 16:42 UTC` · `v3.4.0` **Deine Handlungen an Dittos Archiv gehen über `llmcf-store`** ([Design](docs/DESIGN_DE.md#secrets-anmeldung-und-konten), [Entscheidung](docs/DESIGN_DE.md#decision-round-149)): das zweite Stück von Teil (2c). Einen Eintrag bestätigen, eine Bestätigung zurücknehmen, einen Eintrag oder eine Kopie löschen, eine Ersetzung rückgängig machen und das Urteil des Experten annehmen erledigt der Dienst, mit den eigenen Regeln des Archivs (derselbe Wert führt die öffentlichen Quellen des Experten zusammen; ein anderer Wert mit seinem Satz ersetzt den Eintrag und behält deinen bestätigten als Kopie mit Rückgängig; ein Satz mit einer Adresse, einem Pfad oder einem Secret wird abgelehnt). Nur du tust das, im Fenster des Frameworks oder im Terminal: Jeder andere Aufrufer wird abgelehnt, und die Ablehnung wird eingetragen. Jede Handlung wird in deinem Datensatz der Änderungen eingetragen, bevor sich etwas ändert, also ändert eine Handlung, die der Datensatz nicht aufnehmen kann, nichts, und ihr Ergebnis wird danach eingetragen. Die Korrekturen des Archivs und der Markdown-Export folgen; bis zum Umschalten (2d) nutzt das Framework weiter das Archiv in deinem eigenen Konto.
- `2026-12-19 13:23 UTC` · `v3.4.0` **Dittos Archiv wird über `llmcf-store` gelesen und gefüllt** ([Design](docs/DESIGN_DE.md#secrets-anmeldung-und-konten), [Entscheidung](docs/DESIGN_DE.md#decision-round-149)): das erste Stück von Teil (2c). Der Dienst hält Dittos Archiv in deiner Wissensbasis im Dienst und prüft dort jede seiner Regeln: den Schlüssel, die drei Gründe, die Reiniger, nichts Privates, die unabhängigen Quellen nach deiner Stufe `ditto_archive_security` (low, mid oder high, mit jeder Anfrage geschickt und geprüft) und den Hersteller als die eine Quelle der Wahrheit. Du liest darüber die Übersicht, die Einträge (in Teilen), einen Eintrag, die Einträge zu Schlüsseln, die Kopien eines Schlüssels und die Suche, und eine ID aus ihren ersten Zeichen; Dittos Angebote gehen an den Dienst, der jedes speichert, zusammenführt, ersetzt, als konkurrierende Aussage behält oder mit seinem Grund verwirft und jedes in deinem Datensatz der Änderungen einträgt, mit dem Schlüssel und wie es ausging, den Satz nur mit seiner Länge und seinem sha256. Ein Archiv, das nicht erreichbar ist, ist für ein Angebot "unavailable", nie ein Fehler; jeder Eintrag wird mit den eigenen Prüfungen des Archivs zurückgelesen. Der Wechsel des Speichers im Dienst übernimmt das Archiv, das der Dienst hält, gleich mit. Deine Handlungen an Einträgen (Bestätigen, Zurücknehmen, Löschen, Rückgängig), die Annahme des Experten, die Korrekturen des Archivs und der Markdown-Export folgen; bis zum Umschalten (2d) nutzt das Framework weiter das Archiv in deinem eigenen Konto.
- `2026-12-18 17:26 UTC` · `v3.4.0` **Der Wechsel des Speichers geht über `llmcf-store`; Teil (2b), das Schreiben, ist fertig** ([Design](docs/DESIGN_DE.md#secrets-anmeldung-und-konten), [Entscheidung](docs/DESIGN_DE.md#decision-round-149)): das letzte Stück von Teil (2b). Der Dienst übernimmt deine Wissensbasis in den anderen Speicher (Qdrant Edge oder den Markdown-Vault), eins zu eins, und prüft sie wie bisher: jeden Punkt mit seinen Feldern und eine Stichprobe, die über ihren eigenen Text wiedergefunden wird. Die Einstellung `knowledge_store` bleibt deine, in deiner `config.yml`: Der Dienst ändert sie nie. Deine GUI oder dein CLI ändert und speichert sie, sobald der Dienst alles übernommen hat, und der Dienst trägt den Wechsel erst ein, wenn deine nächste Anfrage den neuen Speicher trägt; eine Einstellung, die sich nicht speichern lässt, lässt den Speicher in Gebrauch und trägt nichts ein. Nur du wechselst den Speicher, nie eine KI. Zu Qdrant Edge holt der Dienst zuerst sein Embedding-Modell, wenn der Plan das sagt. Eine Anfrage für einen anderen Speicher als die davor lässt den Dienst den Speicher loslassen, den er offen hat, also liest jede Anfrage den Speicher, den ihre Einstellung nennt. Dittos Archiv kommt mit Teil (2c) in den Dienst; das Umstellen deiner GUI, deines CLI und von Ditto auf den Dienst ist Teil (2d).
- `2026-12-18 13:42 UTC` · `v3.4.0` **Das Leeren der Wissensbasis geht über `llmcf-store`** ([Design](docs/DESIGN_DE.md#secrets-anmeldung-und-konten), [Entscheidung](docs/DESIGN_DE.md#decision-round-149)): das sechste Stück von Teil (2b). Der Dienst listet jede Sammlung, die das Leeren löschen würde, und leert genau die, die du im eigenen Fenster des Frameworks angenommen hast, nur wenn sie noch das sind, was du gesehen hast; nur du leerst sie, in der GUI oder am Terminal, nie eine KI oder eine stehende Freigabe. Die aktive Sammlung wird zuerst als Schnappschuss `pre_clear_<Zeit>` gesichert, der sie zurückbringt; ohne Platz für diesen Schnappschuss wird nichts geleert, mit demselben Text und demselben nächsten Schritt wie bisher. Das Leeren wird eingetragen, bevor etwas geht. `clear_plan` und `clear_knowledge_base` im Client haben dieselben Ergebnisse wie bisher, also brauchen die GUI und `llm-cli knowledge clear` keine Änderung, wenn sie umgestellt werden (Teil 2d). Offen von Teil (2b): der Wechsel des Speichers.
- `2026-12-18 09:05 UTC` · `v3.4.0` **Die Schnappschüsse der Wissensbasis werden aus `llmcf-store` als Datenstrom exportiert, jede Kopie per sha256 geprüft** ([Design](docs/DESIGN_DE.md#secrets-anmeldung-und-konten), [Entscheidung](docs/DESIGN_DE.md#decision-round-149)): das fünfte Stück von Teil (2b). Der Dienst gibt jeden Schnappschuss, den du exportierst, in Teilen heraus, mit seiner sha256; deine GUI oder dein CLI schreibt die Kopie in den Ordner, den du gewählt hast (auf diesem Rechner, auf einem USB-Stick, auf einer Netzwerkfreigabe), über den einen Export des Frameworks, prüft sie gegen die sha256 des Dienstes, entfernt eine Kopie, die nicht passt, und überschreibt nie eine Datei, die schon da ist. Der Platz am Ziel zählt, was deine laufenden Builds und Downloads reserviert haben, und ein Schnappschuss mit Auszügen privater Seiten wird wie bisher als nicht zur Weitergabe genannt. So geht der Export auch dort, wo du deinen Ordner unter dem Konto `llmcf` nicht lesen kannst (ein Dateisystem ohne ACLs). `ServiceKnowledge.export_snapshots` im Client nutzen das Schnappschuss-Fenster und `llm-cli knowledge snapshots export` mit der Umstellung (Teil 2d). Offen von Teil (2b): das Leeren und der Wechsel des Speichers.
- `2026-12-18 06:31 UTC` · `v3.4.0` **Die Schnappschüsse der Wissensbasis werden in `llmcf-store` aufgelistet, wiederhergestellt und gelöscht, mit einem eigenen Papierkorb** ([Design](docs/DESIGN_DE.md#secrets-anmeldung-und-konten), [Entscheidung](docs/DESIGN_DE.md#decision-round-151)): das vierte Stück von Teil (2b). Der Dienst listet deine Schnappschüsse mit ihrem Pfad in deinem Ordner, nennt den Platz für den nächsten in denselben Worten wie die Listen der Schnappschüsse und stellt einen wieder her, nach einer Sicherung dessen, was die Wissensbasis jetzt hält; ein Abbruch, bevor die Wissensbasis ersetzt wird, lässt sie, wie sie war, und ohne Platz für die Sicherung ändert sich nichts. Er löscht genau die Schnappschüsse, die du im eigenen Fenster des Frameworks angenommen hast, nur wenn sie noch das sind, was du gesehen hast, trägt das Löschen zuerst ein und verschiebt sie in seinen eigenen Papierkorb für dich (in deinem Ordner unter dem Konto `llmcf`, den nur llmcf schreibt) oder löscht sie endgültig; dieser Papierkorb wird über den Dienst aufgelistet, daraus wiederhergestellt und geleert, jeder Schritt eingetragen, und nur du stellst wieder her, was du gelöscht hast. `ServiceTrash` im Client hat die Methoden des Papierkorbs des Frameworks, also können das Papierkorb-Fenster und `llm-cli trash` ihn mit der Umstellung zeigen (Teil 2d). Offen bei den Schnappschüssen: der Export.
- `2026-12-17 22:15 UTC` · `v3.4.0` **Korrekturen der Wissensbasis gehen über `llmcf-store`, mit ihrem Datensatz und ihrem Rückgängig** ([Design](docs/DESIGN_DE.md#secrets-anmeldung-und-konten), [Entscheidung](docs/DESIGN_DE.md#decision-round-149)): das dritte Stück von Teil (2b). Der Dienst prüft eine Korrektur, die Ditto vorgeschlagen hat, erneut und führt sie nur auf dem Text des Auszugs aus, der dir gezeigt wurde und den du angenommen hast; ein Text, der sich seitdem geändert hat, wird abgelehnt, und nichts ändert sich. Den Datensatz deiner Korrekturen (`knowledge_corrections.json`) hält der Dienst in deinem Ordner, also schreibt ihn nur llmcf. Nur du machst eine Korrektur rückgängig, in der GUI oder am Terminal, nie eine KI; das Rückgängig wird im Datensatz der Änderungen eingetragen, bevor sich etwas ändert, und ohne diesen Datensatz wird nichts rückgängig gemacht. Der Client `ServiceCorrections` hat dieselben Methoden und Ergebnisse wie bisher, also brauchen das Korrekturfenster, das Terminal und Dittos Tool keine Änderung, wenn sie umgestellt werden (Teil 2d). Korrekturen von Dittos Archiv kommen mit dem Archiv in den Dienst (Teil 2c).
- `2026-12-16 12:06 UTC` · `v3.4.0` **Deep Ingest mit `llmcf-store` crawlt in einem Kindprozess deiner GUI oder CLI** ([Design](docs/DESIGN_DE.md#secrets-anmeldung-und-konten), [Entscheidung](docs/DESIGN_DE.md#decision-round-149)): das zweite Stück von Teil (2b). Der Client des Dienstes `ServiceKnowledge.ingest_url` startet den Crawler als eigenen Prozess unter deinem Konto (`python -m orchestrator.store_service.crawl_child`), der die Seiten liest und jede an den Dienst gibt; er meldet seinen Fortschritt je Seite, hält nach der aktuellen Seite an, wenn du ihn anhältst, und ein Absturz des Crawlers hält weder dein Fenster noch den Dienst an: Er ist ein Fehlschlag mit seinem Exit-Code und den letzten Zeilen seiner Fehlerausgabe ohne Secrets, und die gespeicherten Seiten bleiben. Den Schnappschuss vor dem Crawl macht der Dienst (`knowledge.snapshot_create`, abgelehnt mit demselben Text wie bisher, wenn er nicht auf die Platte passt). Deep Ingest selbst ist eine Funktion für beide Wege (`Core/rag_manager.deep_ingest`), so hat er mit und ohne Dienst denselben Schnappschuss vorher, dasselbe Ergebnis und dasselbe Entfernen von Seiten, die weg sind. Nichts nutzt den Weg über den Dienst vor dem Umzug deiner Daten (Teil 2d).
- `2026-12-16 09:30 UTC` · `v3.4.0` **`llmcf-store` speichert Dokumente, Seiten und die eigenen Dokumente des Frameworks und hält jede Änderung fest** ([Design](docs/DESIGN_DE.md#secrets-anmeldung-und-konten), [Entscheidung](docs/DESIGN_DE.md#decision-round-149)): das erste Stück von Teil (2b), dem Schreiben der Wissensbasis im Dienst. Ein Dokument oder die Seite eines Packs (`knowledge.ingest_document`) und eine Seite, die der Crawler gelesen hat (`knowledge.ingest_page`), kommen aus deinem Prozess und werden immer als Text von außen gespeichert, gereinigt, was die Anfrage auch sagt; keines davon kann als eines der eigenen Dokumente des Frameworks gelten, die der Dienst selbst aus der Installation liest, aus der er läuft (`knowledge.index_docs`, mit einem Schnappschuss vorher und Fortschritt je Datei). Ein Crawl oder ein Pack gibt seine Auszüge frei (`knowledge.release`, `knowledge.pack_leftovers`), und `knowledge.holding` und `knowledge.untagged` zählen, was er hält. Jede Änderung wird in deinem Ordner des Dienstes festgehalten (`knowledge-audit.sqlite`, das Audit-Log des Frameworks mit seiner Hash-Kette), mit dir, den Feldern der Anfrage und dem Ergebnis; ein Text nur mit seiner Länge und sha256. Ein langer Aufruf endet nach seinem aktuellen Schritt, wenn du ihn anhältst (`knowledge.stop`) oder dein Prozess wegbricht. Der Client `ServiceKnowledge` bietet das mit den Methoden und Ergebnissen von `RAGManager`; nichts im Framework nutzt ihn vor dem Umzug deiner Daten (Teil 2d).
- `2026-12-16 01:21 UTC` · `v3.4.0` **`llmcf-store` liest die Wissensbasis in seinen Ordnern, mit eigenen Embedding-Modellen** ([Funktionen](docs/Features_DE.md#wissensbasis-rag), [Mojo](docs/Mojo_DE.md#das-konto-llmcf-und-llmcf-store), [Design](docs/DESIGN_DE.md#secrets-anmeldung-und-konten), [Entscheidung](docs/DESIGN_DE.md#decision-round-149)): Teil (2a) des zweiten Schritts zu Daten, die kein Programm deines eigenen Kontos ändern kann. Der Dienst spricht Protokoll 2: Eine lange Anfrage oder Antwort kommt in Teilen von je höchstens 1 MiB (insgesamt höchstens 64 MiB), und solange ein Aufruf arbeitet, schickt der Dienst mindestens alle 5 Sekunden Fortschritt, so zählt die Zeitgrenze des Aufrufers ab der letzten Nachricht, und ein Download von Minuten wird nicht abgeschnitten. Er hält für jede Person eine Wissensbasis in deren Ordner und beantwortet die Suche, den Status, die Quellen, den Text einer Quelle, die Schnappschüsse und die Anzahl (`knowledge.*`). Seine Embedding-Modelle gehören ihm, in `.models` unter seinem Datenordner; er rechnet jeden Vektor selbst und lädt ein Modell selbst herunter, nur nach deinem Ja und über den eigenen Hugging-Face-Abruf des Frameworks, darum erlaubt die Linux-Unit jetzt neben ihrem Unix-Socket IP-Sockets (`RestrictAddressFamilies=AF_UNIX AF_INET AF_INET6`). Jede Anfrage trägt die Einstellungen der Wissensbasis, die du gewählt hast; der Dienst nimmt nur diese, jede geprüft, nie `qdrant_url` und nie ein Secret. Der Client `ServiceKnowledge` bietet die lesenden Methoden von `RAGManager`; kein Teil des Frameworks nutzt ihn vor dem Umzug deiner Daten (Teil 2d), bis dahin bleibt deine Wissensbasis in deinem eigenen Konto. Mojo Oracle nennt einen Dienst, der ein anderes Protokoll spricht (Framework aktualisiert, Dienst nicht neu gestartet), jetzt als Sache eines Administrators, ihn neu zu starten, statt dir zu raten, dein eigenes Konto zu nutzen.
- `2026-12-15 11:47 UTC` · `v3.4.0` **Die Installer richten das Konto `llmcf` und seinen Dienst `llmcf-store` ein und fragen einmal, wo die Wissensbasis liegt** ([Funktionen](docs/Features_DE.md#wissensbasis-rag), [Mojo](docs/Mojo_DE.md#das-konto-llmcf-und-llmcf-store), [CLI](docs/CLI_Usage_DE.md#knowledge-storage), [Design](docs/DESIGN_DE.md#secrets-anmeldung-und-konten), [Entscheidung](docs/DESIGN_DE.md#decision-round-146)): der erste von fünf Schritten zu Daten, die kein Programm deines eigenen Kontos ändern kann. Unter Linux legt `install.sh` ein Systemkonto `llmcf` ohne Anmeldung an (seine Hauptgruppe ist die vorhandene Gruppe `llmcf` der gemeinsamen Installation), den Ordner `/var/lib/llmcf` (0711, dem Konto) und einen gehärteten systemd-Dienst `llmcf-store` mit seinem Socket `/run/llmcf/store.sock` (0660, Gruppe `llmcf`). Unter Windows legt `install.bat` ein lokales Konto `llmcf` an, mit einem Zufallspasswort, das mit DPAPI in `%ProgramData%\llmcf-service` liegt (bei jedem Lauf wiederverwendet), dem Recht „Als Dienst anmelden“ und jeder anderen Anmeldung verweigert, den Ordner `%ProgramData%\llmcf` und den Dienst über NSSM (mit winget für den ganzen Rechner installiert, wenn es fehlt) an der Pipe `\\.\pipe\llmcf-store`; eine `.venv` auf dem Python einer Person bekommt keinen Dienst, mit dem Weg zur Abhilfe. Der Dienst erfährt vom Betriebssystem, wer ruft, und gibt jeder Person einen Ordner, den nur sie lesen kann (eine POSIX-ACL; `icacls`). In diesem Schritt beantwortet er, wer du bist, und seine Version; die Wissensbasis, Dittos Archiv, die Secrets und die Logs ziehen in den nächsten Schritten in ihn um, und bis dahin bleibt alles in deinem eigenen Konto. Danach führen die Installer `llm-cli knowledge storage choose` als du aus (nie als root oder als Administratorkonto): Qdrant Edge oder das Markdown-Vault, einmal gefragt mit Qdrant Edge als Vorgabe, `--knowledge-store=qdrant-edge|vault` oder `LCF_KNOWLEDGE_STORE` für einen unbeaufsichtigten Lauf; mit schon vorhandenen Daten ist die Wahl der Wechsel des Speichers mit seinem Plan und seiner Prüfung. Mojo Oracle prüft den Dienst, den Ordner des Kontos, für wen der Dienst dich hält, seine Version und deinen Ordner (`store.*`). Ein Fehler lässt eine Installation nie scheitern. Die Uninstaller entfernen den Dienst (er steht im Manifest der Installation) und nennen, was sie lassen: das Konto und die Daten.
- `2026-12-14 18:30 UTC` · `v3.4.0` **KI-Apps erreichen die Wissensbasis in beiden Speichern mit denselben Tools, und du siehst die Dateien des Vaults, die sich nicht lesen lassen** ([Funktionen](docs/Features_DE.md#wissensbasis-rag), [Mojo](docs/Mojo_DE.md#der-speicher-der-wissensbasis), [CLI](docs/CLI_Usage_DE.md#knowledge-storage), [Design](docs/DESIGN_DE.md#der-speicher-der-wissensbasis-qdrant-edge), [Entscheidung](docs/DESIGN_DE.md#decision-round-147)): Jedes Wissens-Tool über MCP (die Suche mit ihren Bereichen, die Quellen, das Lesen einer Quelle, das Archiv, Korrekturen, die Aufnahme der eigenen Dokumente des Frameworks, der Export eines Wissens-Packs und das Zurückspielen eines Schnappschusses) wird jetzt in Qdrant Edge und im Markdown-Vault getestet. Eine Datei des Vaults, die das Framework nicht lesen kann, in der Wissensbasis oder in Dittos Archiv, fehlt wie bisher in Suchen und wird nie überschrieben; jetzt warnt Mojo Oracle mit ihrem Namen und dem, was zu tun ist (`knowledge.vault`), und `llm-cli knowledge storage show` und Tools > Knowledge Snapshots... listen sie. Eine `vault.json` einer neueren Version ist ein Fehler in Mojo Oracle. Mit dem Vault spricht Mojo Oracle nicht mehr von der Engine von Qdrant Edge oder einer Umwandlung dorthin, und `get_status` nennt das Vault und zeigt dafür kein Embedding-Modell und keinen Reranker; eine KI bekommt nur die Anzahl der unlesbaren Dateien, nie ihre Namen.
- `2026-12-14 14:34 UTC` · `v3.4.0` **Du korrigierst die Wissensbasis und Dittos Archiv im Gespräch mit Ditto, und du entscheidest jede Änderung** ([Funktionen](docs/Features_DE.md#dittos-archiv), [CLI](docs/CLI_Usage_DE.md#knowledge-corrections), [Design](docs/DESIGN_DE.md#ditto-die-lokale-laufzeit-und-die-llm-schicht), [Entscheidung](docs/DESIGN_DE.md#decision-round-147)): Du sagst Ditto, was falsch ist, es findet die Aussage und schlägt die Korrektur mit dem neuen optionalen Werkzeug `propose_knowledge_correction` vor, und das eigene Fenster des Frameworks zeigt dir genau, was sich ändert, bevor du sie annimmst oder ablehnst; das eigene Formular einer KI-App, eine Dauerfreigabe oder eine Delegation entscheidet sie nie. Ein Auszug einer Seite wird an Ort und Stelle korrigiert: Nur die falschen Worte werden ersetzt und neu eingebettet, die eigenen Worte der Quelle bleiben neben der Korrektur im Auszug, und die anderen Auszüge der Seite und ihre Halter bleiben, wie sie waren; ein Archiv-Eintrag wird gelöscht oder durch den korrigierten Wert mit einer öffentlichen Quelle ersetzt, als deine Bestätigung. Suchergebnisse, `read_knowledge_source` und Dittos Kontext nennen einen korrigierten Auszug als deine Korrektur, ein Pack-Export trägt die eigenen Worte der Seite mit einem Hinweis darauf, ein neuer Crawl desselben Texts bekommt die Korrektur wieder, und einer, dessen Text sich geändert hat, zeigt sie als veraltet. `llm-cli knowledge corrections` und der Bereich Korrekturen in Tools > Wissensquellen... listen jede Korrektur mit ihrem Stand und machen eine rückgängig, zuvor im Audit-Log festgehalten. Dasselbe in Qdrant Edge und im Markdown-Vault.
- `2026-12-14 10:23 UTC` · `v3.4.0` **Die Wissensbasis und Dittos Archiv können statt in Qdrant Edge in einem Markdown-Vault liegen, und du wechselst den Speicher mit allem übernommen und geprüft** ([Features](docs/Features_DE.md#wissensbasis-rag), [CLI](docs/CLI_Usage_DE.md#knowledge-storage), [Design](docs/DESIGN_DE.md#der-speicher-der-wissensbasis-qdrant-edge), [Entscheidung](docs/DESIGN_DE.md#decision-round-147)): Wer weder Qdrant noch die Embedding-Modelle will, hatte keine Wissensbasis. Jetzt hat die Speicherschicht neben Qdrant Edge und einem Qdrant-Server ein drittes Backend, das Markdown-Vault (`rag/vault_store.py`, Ordner `vault/` im Ordner der Person, den Obsidian öffnet): eine Datei je Seite mit einem Abschnitt je Auszug (die Felder in einem Block `llmcf-point`, der Text in einem Block `text`, dessen Zaun kein Seitentext schließen kann), private Seiten unter `knowledge/private/`, das Archiv eine Datei je Thema unter `archive/`. Es sucht nur nach Wörtern (BM25 mit der Erweiterung der Bezeichner, `rag/words.py`), ohne Modell, Reranker oder Download. Eine Datei, die das Framework nicht geschrieben hat oder nicht lesen kann, wird im Status genannt und nie überschrieben; `.obsidian/` wird nie gelesen; ein Vault einer neueren Version wird abgelehnt. Schnappschüsse von Qdrant Edge lassen sich ins Vault zurückspielen; ein Vault-Schnappschuss (dieselbe portable Datei, ohne Vektoren) nur ins Vault. Die Einstellung `knowledge_store` gehört allein der Person. `llm-cli knowledge storage switch qdrant-edge|vault` und **Tools > Knowledge Snapshots... > Speicher wechseln...** zeigen den Plan, lesen auf dein Ja jeden Punkt der Wissensbasis und des Archivs, schreiben ihn in den anderen Speicher (für Qdrant Edge eingebettet) und prüfen Anzahl, IDs, Felder und eine Stichprobe von 16, über ihren eigenen Text wiedergefunden, bevor sich die Einstellung ändert und der Wechsel festgehalten wird (`knowledge_store_switch.json`); ein Fehler lässt den genutzten Speicher, wie er war. Der verlassene Speicher bleibt, bis du ihn löschst (`knowledge storage delete-unused`, **Ungenutzten Speicher löschen...**: die Löschliste, im Audit). Mit dem Vault wird der Markdown-Export des Archivs nicht angeboten, und die Umwandlung des alten Speichers lehnt ab. Noch geplant: das Korrigieren mit Ditto, MCP in beiden Speichern durch Tests geprüft, und das Konto `llmcf` mit `llmcf-store`. Tests: `tests/test_vault_store.py` (Wörter und BM25, das Dateiformat und seine Zäune, Pfade von Seiten und privaten Seiten, Suche ohne Modell, geänderte und kaputte Dateien, `.obsidian/`, das Manifest, Schnappschüsse in beide Richtungen, das Archiv im Vault, der Wechsel in beide Richtungen mit denselben IDs, eine gescheiterte Prüfung, Ablehnungen, das Löschen nur durch die Person, Terminal und Fenster in beiden Sprachen), `tests/test_deletion.py` (die neuen Löschstellen).
- `2026-12-13 17:31 UTC` · `v3.4.0` **Was nur der Datensatz eines Jobs hielt, bleibt bei der Arbeit, wo du es brauchst: die Probleme der Laufzeit-Installation und der Bericht des Bündels** ([Features](docs/Features_DE.md#das-board-bündel), [CLI](docs/CLI_Usage_DE.md#ditto-runtime-status), [Design](docs/DESIGN_DE.md#zweck-und-grundsätze), [Entscheidung](docs/DESIGN_DE.md#decision-round-145)): Was eine Installation der lokalen Laufzeit als Probleme nannte (ein GPU-Build nicht gebaut oder gescheitert, stattdessen der CPU-Build in Gebrauch), bleibt mit seiner Zeit beim aktiven Build der Laufzeit, und `ditto runtime status`, die Zeile **Letzte Installation** im Laufzeit-Fenster und der Tool-Status für KI-Apps zeigen es bis zur nächsten Installation; eine Installation ohne Probleme leert es. Ein Bündel-Lauf auf einem Board behält im Eintrag des Boards das Ergebnis seines Installer-Berichts und nur dessen nützliche Zeilen: die neben deinen Änderungen behaltenen Dateien, die gescheiterten Schritte und die, die Root brauchen (höchstens 30); `bundle list` und die gespeicherten Bündel im Fenster zeigen sie in Klammern hinter dem letzten Lauf. Der Rest eines Berichts bleibt im Protokoll des Installers auf dem Board, und alles andere, was ein Job-Datensatz hält, bleibt in diesem Datensatz.
- `2026-12-13 11:23 UTC` · `v3.4.0` **Dittos Archiv exportiert als Markdown, eine Datei je Thema** ([Features](docs/Features_DE.md#dittos-archiv), [CLI](docs/CLI_Usage_DE.md#ditto-archive), [Design](docs/DESIGN_DE.md#ditto-die-lokale-laufzeit-und-die-llm-schicht), [Entscheidung](docs/DESIGN_DE.md#decision-round-145)): `llm-cli ditto archive export --to ORDNER` und **Als Markdown exportieren ...** im Archiv-Fenster schreiben das Archiv in einen neuen Ordner `ditto-archive-<UTC-Zeit>`: `index.md` verlinkt jedes Thema, und jedes Thema (`target:rk3588`) ist eine Datei (`target/rk3588.md`) mit Satz, Status, Grundlage, Wert, Belegen mit Herkunft und den getrennt aufbewahrten anderen Werten jedes Eintrags, lesbar in jedem Editor oder als Obsidian-Vault. Das Archiv wird nur gelesen und bleibt der eine Speicher, ein früherer Export wird nie überschrieben, ein halb geschriebener Export wird entfernt, und die Kopien zum Rückgängigmachen bleiben draußen. Der Import und die Schnappschüsse des Archivs stehen noch auf der Roadmap.
- `2026-12-13 08:16 UTC` · `v3.4.0` **Ein gescheiterter Build lehrt, und der nächste hört es, bevor er startet** ([Features](docs/Features_DE.md#dittos-archiv), [Design](docs/DESIGN_DE.md#build-pipeline-und-target-module), [Entscheidung](docs/DESIGN_DE.md#decision-round-145)): Ein Build, der an einer Ursache scheitert, die die Muster der Selbstheilung kennen, behält seinen Fingerabdruck (Target, Format, Quantisierung und die Pins des Targets, ein Digest seines Ordners), in `get_build_status` als `failed_with` zu sehen, und Dittos Archiv lernt ihn als Lehre, wie auch immer der Build endet (vorher lehrte nur ein geheilter Build, der fertig endete). Die Vorabprüfung des nächsten Builds mit demselben Fingerabdruck nennt jede Lehre als Warnung mit dem Schritt der Muster und sagt, wenn dieser Schritt einen solchen Build geheilt hat; Ditto und KI-Apps lesen sie im Build-Plan. Sie hält den Build nie an, und ohne Archiv sagt die Prüfung, dass die Lehren nicht angesehen wurden (`Core/build_lessons.py`).
- `2026-12-13 06:01 UTC` · `v3.4.0` **Docker auf einem Board richtet sich nach seinem Arbeitsspeicher** ([Features](docs/Features_DE.md#übertragen-auf-das-board-deployment), [Design](docs/DESIGN_DE.md#deployment-auf-boards), [Entscheidung](docs/DESIGN_DE.md#decision-round-145)): Ein Board läuft bare metal, Docker gibt es nur, wenn du es wählst. Unter 2 GB Arbeitsspeicher bricht das `deploy.sh` eines Docker-Pakets ab, bevor es ein Image lädt, und sagt warum; von 2 bis unter 4 GB weist es darauf hin, dass der Speicher für eine Container-Engine neben dem Modell knapp ist; ab 4 GB läuft Docker, wird aber nie empfohlen. Der Speicher wird auf ganze GB aufgerundet, wie Boards verkauft werden (ein 2-GB-Board misst etwa 1,8 GiB). Ein Board, das schon untersucht wurde, wird auch auf deinem Rechner geprüft: `llm-cli deploy run` und der Deployment-Tab lehnen ein Docker-Paket dafür ab, bevor etwas hochgeladen wird, und der Tab nimmt den Haken seiner Docker-Gruppe weg und sperrt sie, mit dem Grund daneben (`Core/docker_offer.py`).
- `2026-12-13 03:48 UTC` · `v3.4.0` **Du löschst die Datensätze beendeter Jobs von Hand, in CLI und GUI** ([CLI](docs/CLI_Usage_DE.md#jobs), [Design](docs/DESIGN_DE.md#zweck-und-grundsätze), [Entscheidung](docs/DESIGN_DE.md#decision-round-145)): Der Datensatz eines Jobs (was `get_job_status` für einen Crawl, ein Deployment, einen Download, einen Laufzeit-Build und Ähnliches antwortet, und sein Eintrag in der Job-Liste) bleibt, bis du ihn löschst. `llm-cli jobs list` zeigt jeden Datensatz mit Art, wie und wann er endete und seiner Größe, die Summe zuerst; `llm-cli jobs delete` bietet sie nach ID an, älter als N Tage (`--older-than`) oder alle beendeten (`--all-ended`), mit der ganzen Liste, nichts angekreuzt, in den Papierkorb oder für immer und „Nein“ als Vorgabe. **Hilfe > Job-Datensätze...** macht dasselbe mit der Maus (Ausgewählte löschen..., Ältere löschen..., Alle beendeten löschen...). Der Datensatz eines laufenden Jobs wird nie angeboten, auch nicht der eines Jobs, den ein anderer Prozess ausführt, und ein gelöschter Datensatz antwortet auch nicht mehr aus dem Speicher. Der Papierkorb nimmt einen Job-Datensatz (Art `job_record`). Neue Tests in `tests/test_job_records.py`.
- `2026-12-13 03:48 UTC` · `v3.4.0` **Erneut installieren schreibt nur, was sich geändert hat, und behält, was du auf dem Board geändert hast** ([Features](docs/Features_DE.md#übertragen-auf-das-board-deployment), [Design](docs/DESIGN_DE.md#deployment-auf-boards), [Entscheidung](docs/DESIGN_DE.md#decision-round-145)): Der Installer des Board-Bündels liest aus seinem Journal, was er geschrieben hat. Eine Datei, die noch so ist, wie er sie schrieb, bekommt die neue Version; eine Datei, die du seitdem geändert hast (das Startskript, ein Modell), oder eine, die er nie schrieb, bleibt, und die neue Version kommt als `<name>.llmcf-new` daneben, mit einer `kept`-Zeile, die das sagt; ein nach dem Entpacken geänderter Laufzeit-Ordner ebenso. Sein Probelauf sagt `would-keep`, ein dritter Lauf ändert nichts und sendet keine Datei erneut, und das Rückgängigmachen (Zurückrollen, Deinstallieren) behält deine Datei und entfernt nur ihr `.llmcf-new`. Das `deploy.sh` eines Pakets kopiert das Modell nur, wenn die Kopie auf dem Board eine andere sha256 hat, lädt mit gewählten Docker-Images ein Image nur, wenn dem Docker des Boards seine ID fehlt (aus dem eigenen Manifest der Image-Datei gelesen), und ersetzt seinen eigenen Container `llm-node` (jetzt mit dem Label `org.llmcf.package`), statt beim zweiten Lauf zu scheitern; einen Container dieses Namens, den es nicht gestartet hat, entfernt es nie, `deploy.sh` hört auf und sagt es. Neue Tests in `tests/test_board_bundle.py` und `tests/test_deploy_docker_model.py` führen beides wirklich aus, Letzterer mit einem Docker-Ersatz, der seine Images und Container behält.
- `2026-12-13 01:35 UTC` · `v3.4.0` **Der Typprüfer ty ist ein CI-Gate über den ganzen Python-Code** ([Entscheidung](docs/DESIGN_DE.md#decision-round-140)): Nachdem die 3.196 eigenen Befunde der Tests behoben sind, meldet ty über `orchestrator`, `scripts`, `tests` und `targets` 0, und der CI-Job „Types (ty)“ hält das: `ty==1.2.0` in der Dev-Gruppe festgelegt (`uv.lock`, `requirements-dev.txt`), die Einstellungen in `pyproject.toml` `[tool.ty]` (Python 3.11, die Ordner, die über ihren Dateinamen importiert werden, die Importe, die es nur im Build-Container eines Targets gibt), die Abhängigkeiten so installiert, wie die Test-Jobs sie installieren, und jeder Befund, auch eine Warnung, lässt den Job scheitern. `tests/test_type_check_step.py` hält den Job, die exakte Festlegung und den ganzen Umfang (keine Regel abgeschaltet, keine Datei ausgelassen). Die Tests prüfen einen Wert, bevor sie ihn nutzen, und typisieren oder casten ein Stand-in mit Grund; sieben Zeilen, die absichtlich einen falschen Wert übergeben, um seine Ablehnung zu sehen, sagen das neben `# ty: ignore`. Wo ein Test eine Deklaration zeigte, die enger war als das, was der Code annimmt, wurde sie erweitert: Die MCP- und ACP-Startzeilen und das Argument der SSH-Einstellungen nehmen einen Windows-Pfad, `check_port` einen Port als Text, `format_size` eine fehlende Größe, `scrub` und die Leser von Image-Referenzen einen fehlenden Text, die Ablehnung eines Jobs als externen Text jeden Wert, der Quell-Abrufer den Pin von whisper.cpp, ein Tool-Handler ein schlichtes Dict, das sein Ausgabemodell prüft; ein Download-Fehler deklariert den Grund-Code und den nächsten Schritt, die er trägt. Wie man ihn ausführt: CONTRIBUTING, Abschnitt 5.
- `2026-12-12 00:59 UTC` · `v3.4.0` **Ein Deploy macht im Upload-Ordner desselben Pakets weiter; was frühere Läufe auf dem Board ließen, geht** ([Features](docs/Features_DE.md#übertragen-auf-das-board-deployment), [Design](docs/DESIGN_DE.md#zweck-und-grundsätze), [Entscheidung](docs/DESIGN_DE.md#decision-round-144)): Ein Deploy, der endet, bevor `deploy.sh` startete (abgebrochen nach dem Upload, die Verbindung aufgegeben, ein Fehler), lässt seinen Upload-Ordner auf dem Board; der nächste Deploy desselben Pakets (gleicher Name und sha256) macht darin weiter und sendet nichts erneut, wenn das ganze Paket ankam, ein halber Upload setzt bei dem fort, was ankam, und ein Deploy jedes anderen Pakets entfernt ihn zuerst. In einem Ordner, in dem die Installation begann, macht nie ein Deploy weiter. Der Upload-Ordner eines anderen Bündels auf dem Board geht, sobald sein Lauf nachweislich endete. Bevor ein Lauf auf dem Board seinen Ordner anlegt (ein Paket- oder Laufzeit-Deploy, ein Bündel-Lauf, ein Preload, ein Benchmark), werden die Ordner früherer Läufe von llmcf entfernt, in denen sich seit über vier Stunden nichts änderte (die eines Benchmarks nach sechzehn Minuten, wie bisher); ein Board, dessen Gate das noch nicht kennt, entfernt nichts, bis es neu gekoppelt wird. Der Datensatz eines beendeten Jobs wird nicht mehr entfernt, wenn die Job-Liste begrenzt wird: Er bleibt, bis je Job-Art geprüft ist, dass seine Antworten auch im Ergebnis der Arbeit selbst stehen ([Roadmap](docs/ROADMAP_DE.md)).
- `2026-12-11 23:02 UTC` · `v3.4.0` **Jeder Lauf räumt hinter sich auf: Container eines abgestürzten Prozesses, beendete Jobs im Speicher** ([Design](docs/DESIGN_DE.md#zweck-und-grundsätze), [Entscheidung](docs/DESIGN_DE.md#decision-round-144)): Ein Container eines Builds, den ein beendeter Framework-Prozess weiterlaufen ließ (er schrieb weiter in den Build-Ordner, den ein fortgesetzter Build nutzen würde), wird entfernt, wenn der nächste Build beginnt; jeder solche Container nennt seinen Prozess in einem Label, und nur der Container eines nachweislich beendeten Prozesses dieses Rechners geht. Dittos Server und die Suchmaschine überleben jeden Prozess und werden nie angefasst. Ein beendeter Job hält keinen Speicher mehr, solange der Prozess lebt: Sein ganzer Ausgang wird beim Ende in seinen privaten Datensatz geschrieben, sein Objekt verlässt den Speicher eine Stunde später, und `get_job_status` liest den Datensatz mit derselben Antwort zurück. Halb geschriebene Job-Dateien eines abgestürzten Prozesses werden entfernt. Ob ein Prozess noch läuft, beantwortet jetzt eine Stelle: Ein Build, dessen Prozess sich nicht prüfen lässt, wird nicht mehr als unterbrochen zum Löschen angeboten.
- `2026-12-11 21:12 UTC` · `v3.4.0` **Das Log des Frameworks bekommt die Stufe trace und die Dauer jedes Jobs und jeder Board-Sitzung** ([CLI](docs/CLI_Usage_DE.md#logs), [Design](docs/DESIGN_DE.md#mojo-der-gesundheitscheck), [Entscheidung](docs/DESIGN_DE.md#decision-round-143)): Jeder Job, von seinem Anlegen bis zu seinem Ende, wie auch immer er endet, und jede Board-Sitzung, von ihrer Anmeldung bis zu ihrem Schließen, bekommen einen Eintrag mit ihrer Dauer (Stufe `PERFORMANCE`, `and failed`, wenn ein Job nicht mit done endete). Unter `debug` hält die neue Stufe `trace` die feinsten Einträge, nur aus geschlossenen Wörtern: jede Operation, die eine Board-Sitzung sendet (ihr Verb, nie ihre Argumente), jeder Werkzeugaufruf (das Werkzeug und die Art des Aufrufers) und jeder Zustandswechsel eines Jobs. Ein Teil schreibt sie, wenn du ihn auf trace setzt (`llm-cli logs level TEIL trace` oder Hilfe > Framework-Log...), und `llm-cli logs show --level trace`, die Stufe „Alles (Trace)“ des Fensters und `read_framework_log` lesen sie. `llm-cli logs export` ohne `--level` beginnt jetzt bei `trace`, exportiert also weiterhin alles; `debug` enthält keine Trace-Einträge mehr. Die Logger des Frameworks sind jetzt eine eigene Klasse, die diese Methoden deklariert, statt sie zur Laufzeit angehängt zu bekommen, und eine Dauer, die an verschiedenen Stellen beginnt und endet, ist die eigene Spanne des Aufrufers, sodass nichts zurückbleibt, wenn sie nie endet.
- `2026-12-06 23:03 UTC` · `v3.4.0` **Dittos Archiv weiß, woher jede Quelle kommt, und nimmt den Hersteller als Standard** ([Features](docs/Features_DE.md#dittos-archiv), [CLI](docs/CLI_Usage_DE.md#ditto-archive), [Design](docs/DESIGN_DE.md#ditto-die-lokale-laufzeit-und-die-llm-schicht)): Jede Quelle eines Eintrags zeigt jetzt ihre Herkunft, die das Framework aus ihrer Adresse bestimmt: der Hersteller, ein Repository, ein Issue, ein Pull Request, ein Forum, eine andere Seite, ein Build oder ein Test. Der Hersteller eines Schlüssels über ein Projekt ist das Repository dieses Projekts im Projekt-Manifest; für einen Chip oder ein Target ist es der Hersteller aus `configs/archive_sources.yml`, dessen Chips oder Targets ihn nennen, mit seinen Websites und jetzt auch seinen GitHub-Ownern (`repositories:`, eingetragen für Rockchip, Hailo, Axelera AI, NVIDIA, AMD und Intel). Eine Herstellerseite über einen anderen Chip zählt als andere Seite. Gibt die eigene Seite des Herstellers einen Wert, wird er der Wert des Eintrags, und der ersetzte Wert wird getrennt aufbewahrt, nie verloren (ein Wert, den du bestätigt hattest, bleibt außerdem als Kopie mit **Ersetzung rückgängig ...**). Ein anderer Wert neben dem des Herstellers hält Dittos Bestätigung nicht mehr auf; zwei verschiedene Werte des Herstellers warten weiter auf dich. Das Archivfenster, `llm-cli ditto archive show` und `search_knowledge` zeigen die Herkünfte, ob der Wert der eigene des Herstellers ist, und die anderen Werte. Neue Tests in `tests/test_archive_origins.py`.
- `2026-12-04 17:08 UTC` · `v3.4.0` **Ditto schlägt einen Fix upstream als Pull Request vor, du bestätigst jeden Schritt** ([Features](docs/Features_DE.md#die-issues-und-pull-requests-der-projekte), [CLI](docs/CLI_Usage_DE.md#upstream-pr), [Recherche](docs/recherche/GitHub_Access_DE.md), [Design](docs/DESIGN_DE.md#ditto-die-lokale-laufzeit-und-die-llm-schicht)): Wo Ditto oder du hier ein Problem behoben habt, geht der Fix in drei Schritten zum Projekt zurück: Fork (dein Fork), Push (der Diff als ein Commit auf einem neuen Branch deines Forks, auf die Dateien bei einem genannten Upstream-Commit angewendet, über GitHubs Git-Data-API, ohne git und ohne Klon) und Öffnen (der Pull Request). Ditto tut es über das neue optionale Werkzeug `upstream_pull_request`, das bei jedem Aufruf im eigenen Fenster des Frameworks mit dem ganzen Diff und Text fragt und nie dauerhaft erlaubt oder delegiert wird; du tust es mit `llm-cli upstream pr fork|push|open` oder im neuen Reiter **Pull Request vorschlagen** von **Ditto > Upstream-Issues...**. Das Manifest nennt die Haltung jedes Projekts zu KI-Pull-Requests mit ihrer Quelle (llama.cpp nimmt sie offengelegt an, whisper.cpp lehnt sie ab, Rockchips Repositories sagen nichts, `scripts/validate_ssot.py` prüft es): Die Änderung einer KI an einem Projekt, das KI ablehnt, wird abgelehnt, bevor etwas hinausgeht, und eine Änderung, die eine KI schrieb, bekommt `Assisted-by: <Modell>` im Commit und die KI-Offenlegung mit `_Written with <Modell>_` im Text. Höchstens ein offener Pull Request von dir pro Repository; ein Diff, der nicht passt, eine Workflow-, Binär- oder verlinkte Datei wird abgelehnt, bevor etwas geschrieben wird, und ein Branch wird nie verschoben. Das neue Geheimnis `github_pr_token` nimmt ein klassisches Token mit `public_repo` (ein klassisches Token in `github_token` dient für beides). Der Parser für Unified Diffs des Bearbeitungsschritts der Module liegt jetzt in `utils/unified_diff.py` und dient beiden.
- `2026-12-04 16:20 UTC` · `v3.4.0` **Werkzeugsätze: Jede KI-App listet die Tools, die du für sie wählst** ([Features](docs/Features_DE.md#mcp-server), [CLI](docs/CLI_Usage_DE.md#tools-sets), [Recherche](docs/recherche/MCP_Tool_Sets_DE.md), [Design](docs/DESIGN_DE.md#mcp-server-tools-und-berechtigungen)): Eine über MCP verbundene KI-App listet nur die Tools ihres Werkzeugsatzes, die ihre Berechtigungen listen; ein Satz schränkt ein und erlaubt nie ein Tool, ein Aufruf außerhalb wird mit den Sätzen abgelehnt, die das Tool haben, und `get_status` und `report_cannot_do` sind in jedem Satz. Die Sätze des Frameworks sind `all` (der Standard), `compact` (die 40 Kern-Tools, für Cursor, das höchstens 40 Tools über alle seine Server nimmt), `wizard`, `upstream` und `board`; eigene legst du mit `llm-cli tools sets create|edit|delete` oder im neuen Reiter **Werkzeugsätze** der Einstellungen an, den **Ditto > Werkzeugsätze...** öffnet. Ein benanntes Token bekommt seinen Satz mit `llm-cli mcp token set NAME --tool-set SET` (die Token-Listen zeigen ihn), eine lokale App über ihre Startzeile: `llm-cli mcp serve --tool-set SET`, geschrieben von `llm-cli mcp config --tool-set SET` und von **Security > Verbindungen zu KI-Apps (MCP)...**, das jetzt auch einen Eintrag für Cursor mit `compact` ausgibt. Wenn du es einschaltest (`--follow-window`), folgt eine App dem Fenster, das du offen hast: Der Modul-Assistent bringt `wizard`, Upstream-Issues `upstream`, Boards, das Board-Bundle und der Reiter Deployment `board`, und der Server meldet es mit `tools/list_changed` (Claude Code reagiert sofort, andere Apps bei ihrem nächsten Start). Ditto behält alle Tools. 40 ist keine Grenze des Frameworks mehr: `get_status` und die Tool-Berechtigungen warnen nur, wenn eine App mehr listet, und nennen `compact`.
- `2026-12-03 23:30 UTC` · `v3.4.0` **Ditto und du lest die Issues und Pull Requests der vorgelagerten Projekte** ([Features](docs/Features_DE.md#die-issues-und-pull-requests-der-projekte), [CLI](docs/CLI_Usage_DE.md#upstream), [Recherche](docs/recherche/GitHub_Access_DE.md), [Design](docs/DESIGN_DE.md#ditto-die-lokale-laufzeit-und-die-llm-schicht)): `llm-cli upstream search|issue|pull|rules` und **Ditto > Upstream-Issues...** durchsuchen die Issues und Pull Requests der GitHub-Repositorys des Manifests (eines oder die drei, die das Manifest für die Frage zuerst nennt), zeigen ein Issue mit seinen Kommentaren, die Dateien und den Diff eines Pull Requests und die Beitragsregeln eines Repositorys. Gelesen werden nur die Repositorys des Manifests, nichts wird geschrieben oder gespeichert, die Frage geht durch den Datenschutzfilter, jeder Text stammt von Fremden, GitHubs Grenzen und seine Bitten zu warten werden eingehalten, und der Offline-Modus fragt niemanden. KI-Apps und Ditto erreichen es über das optionale Werkzeug `search_upstream` (verborgen, bis du es aktivierst, dann vor jedem Aufruf gefragt oder von dir dauerhaft erlaubt). Das optionale Geheimnis `github_token` hebt GitHubs Grenzen an. Einen Fix upstream als Pull Request vorzuschlagen bleibt geplant.
- `2026-12-03 23:15 UTC` · `v3.4.0` **Recherche: Werkzeugsätze für MCP-Clients statt eines zweiten Servers für den Wizard** ([Recherche](docs/recherche/MCP_Tool_Sets_DE.md)): woher die Grenze von 40 Werkzeugen kommt (Cursor, über alle Server) und die Grenzen von VS Code und Claude Code, dass ein Server bei einem Client keine Server ein- oder aushängen kann, wovon eine Werkzeugliste nach der MCP-Revision 2026-07-28 abhängen darf, welche Clients auf `tools/list_changed` reagieren, was das Framework schon hat, und drei Möglichkeiten. Nichts entschieden oder gebaut.
- `2026-12-03 18:35 UTC` · `v3.4.0` **Ditto kann jedes externe Projekt nachschlagen, das llmcf nutzt** ([Features](docs/Features_DE.md#die-projekte-die-ditto-nachschlagen-kann), [Design](docs/DESIGN_DE.md#build-pipeline-und-target-module)): `search_knowledge` mit `scope` `projects` findet ein Projekt nach Name, Repository, Abschnitt oder Notiz, ohne Wissensbasis, und liefert sein Repository, die Version, die llmcf nutzt, seine Links, Lizenz, Status und Notiz; KI-Apps lesen die ganze Liste als Ressource `lcf://knowledge/projects`. Die Liste ist der Quellenkatalog `configs/project_sources.yml`, der jetzt die Lizenz jedes Eintrags mit Repository nennt (aus der LICENSE-Datei oder der Paketseite des Projekts gelesen), einen Abschnitt `framework_tools` hat (ggml, KleidiAI, SearXNG, hadolint, die SPDX-Lizenzliste, chimera, rag4ll) und whisper.cpp unter seinem Repository bei `ggml-org` führt (v1.9.5), dazu die Einträge von `configs/detailed_project_sources.yml`, die ihm fehlen, und die neue erzeugte `configs/project_dependencies.yml`: die 129 Python-Pakete von `uv.lock`, die 141 Crates von `rust/Cargo.lock`, die 19 Python-Pakete der Target-Images und die 11 GitHub Actions der CI, jeweils mit Version, Seite der Paketquelle, Repository und Lizenz, wie PyPI und crates.io sie nennen (die Lizenzen der Actions bleiben leer, bis die API von GitHub erreichbar ist). `scripts/dependency_manifest.py` schreibt sie auf Anfrage (`--offline`, `--check`). `tests/test_project_manifest.py` schlägt fehl, wenn ein GitHub-Repository fehlt, das Code, Targets, Konfiguration, Skripte, Rust-Workspace oder Workflows nennen, ein Eintrag mit Repository keine Lizenz hat oder die erzeugte Liste von Lock-Dateien, Dockerfiles und Workflows abweicht. Die alten `ggerganov`-Adressen von llama.cpp, whisper.cpp und ggml zeigen in beiden Katalogen jetzt auf `ggml-org`. Der Secret-Scan liest die erzeugte Liste wie eine Lock-Datei: Ihre vierteiligen Versionsnummern sind Versionen, keine Adressen.
- `2026-12-03 16:40 UTC` · `v3.4.0` **Recherche: Ditto und die vorgelagerten Projekte auf GitHub** ([Recherche](docs/recherche/GitHub_Access_DE.md), [Design](docs/DESIGN_DE.md#ditto-die-lokale-laufzeit-und-die-llm-schicht)): wie Issues und Pull Requests über die REST-API von GitHub gelesen werden und an welchen Grenzen (auch ohne Token), welches Token Fork, Push und Pull Request brauchen (ein klassisches Token mit `public_repo` für ein Projekt, das dir nicht gehört), und was llama.cpp, whisper.cpp, die Toolkits von Rockchip und GitHub selbst für KI-gestützte Pull Requests erlauben (llama.cpp mit Offenlegung und dem Ja einer Person bei jedem Schritt, whisper.cpp nicht für überwiegend von KI geschriebene). Mit den Entscheidungen für Ditto: ein reines Lese-Werkzeug für die Projekte, die llmcf nutzt, gefragt oder dauerhaft erlaubt nach deiner Wahl; freiwillige Lese- und PR-Tokens in der Schlüsselverwaltung; ein Pull Request nur nach einer lokalen Lösung und wo das Projekt es erlaubt. In der Roadmap geplant.
- `2026-12-03 14:10 UTC` · `v3.4.0` **Recherche: LittleBit von Samsung Research für Boards mit wenig Speicher** ([Recherche](docs/recherche/LittleBit_DE.md), [Design](docs/DESIGN_DE.md#build-pipeline-und-target-module)): was das Verfahren tut (jede Gewichtsmatrix als zwei binarisierte Faktoren niedrigen Rangs mit Skalen, bis etwa 0,1 Bit je Gewicht; Llama2-13B unter 0,9 GB), wie ein Modell entsteht (quantisierungsbewusstes Training mit Destillation auf einer NVIDIA-GPU), seine Qualität gegenüber FP16 und anderen Verfahren mit wenigen Bits, und die Lücke zum Board: LittleBit läuft nur mit CUDA, ein Board braucht also eine eigene Laufzeit von llmcf, geschrieben nach dem Paper. Sein Code ist nicht-kommerziell (CC BY-NC 4.0), darum kopiert, forkt und liefert llmcf ihn nie; der Installer soll ihn nach deinem Ja zur Lizenz aus dem Repository von Samsung holen. Das Projekt steht jetzt im Quellenkatalog `configs/project_sources.yml` mit Repository, Papers und Lizenz, der erste Eintrag des Manifests jedes externen Projekts, das Ditto lesen soll; beides ist in der Roadmap geplant.
- `2026-12-02 23:50 UTC` · `v3.4.0` **Der Dialog des Experten zeigt das Guthaben seines Kontos, mit dem Euro nach der EZB** ([Features](docs/Features_DE.md#dittos-archiv), [CLI](docs/CLI_Usage_DE.md#ditto-archive), [Recherche](docs/recherche/Balance_DE.md), [Design](docs/DESIGN_DE.md#targets-hardware-und-vorlagen)): bevor du den Experten fragst, zeigt der Dialog das Guthaben des Kontos, auf das der Aufruf geht, wo der Anbieter es über seine API nennt, in seiner Währung mit dem Euro-Wert in Klammern nach dem Referenzkurs der Europäischen Zentralbank und dessen Datum, und ob es das Höchste deckt, was der Aufruf kosten kann. DeepSeek, OpenRouter, Moonshot/Kimi, SiliconFlow, Novita, Venice, AI/ML API und Hyperbolic werden mit dem eigenen Key des Experten gelesen; das ganze Konto bei OpenRouter, xAI, DeepInfra und Cloudflare AI Gateway mit einem eigenen Key, den du unter den Geheimnissen speicherst, wenn du willst (und die Team-ID von xAI als Einstellung `balance_xai_team_id`). Anthropic, OpenAI, Google, Mistral, Groq und andere bieten kein Guthaben über ihre API: Der Dialog sagt das, mit ihrer Seite als Quelle. Wo das Guthaben den Aufruf nicht deckt oder nicht bekannt ist, wartet **Experten fragen**, bis du **Ohne bestätigtes Guthaben fragen** ankreuzt, und das Terminal fragt dasselbe (Nein als Vorgabe). `llm-cli ditto archive balance [--refresh] [--json]` und die Zeile **Guthaben** mit **Aktualisieren** im Archiv-Fenster zeigen es jederzeit. Eine Zahl, deren Einheit oder Vorzeichen die Seite des Anbieters nicht nennt, ist als unsicher markiert und zählt nie; das Guthaben wird 10 Minuten gehalten und der Kurs 12 Stunden, nach einem Fehler wartet der nächste Versuch mindestens 60 Sekunden, und im Offline-Modus wird nichts geholt. Damit ist Ditto als Lotse im Modul-Wizard fertig.
- `2026-12-02 20:45 UTC` · `v3.4.0` **Recherche: welche KI-Anbieter das Guthaben eines Kontos über ihre API nennen, und die Kurse der EZB** ([Recherche](docs/recherche/Balance_DE.md), [Design](docs/DESIGN_DE.md#targets-hardware-und-vorlagen)): DeepSeek, OpenRouter (je Key), Moonshot/Kimi, SiliconFlow, Novita, Venice, AI/ML API und Hyperbolic dokumentieren einen Guthaben-Endpunkt für den normalen Key; das ganze Konto bei OpenRouter, DeepInfra, xAI und Cloudflare AI Gateway brauchen einen eigenen Key oder eine eigene Berechtigung; Anthropic, OpenAI, Google, Mistral, Groq, Together, Fireworks und andere dokumentieren keinen, nur Ausgaben- oder Kostenberichte, und zeigen das Guthaben in ihrer Web-Konsole. Jeweils mit Adresse, Antwort, Einheit und Quelle; was die Dokumentation offen lässt, ist so markiert. Das Data-Portal-API der EZB liefert die täglichen Referenzkurse (darunter USD und CNY); es antwortet nur den User-Agents von KI-Werkzeugen mit 503, darum sah eine erste Prüfung mit einem solchen wie ein Ausfall aus. Mit den Entscheidungen des Maintainers für den Dialog des Experten: jeder Anbieter mit dokumentiertem Endpunkt in einem Schritt, die anderen mit Quelle genannt, zusätzliche Keys nur als eigene Geheimnisse der Person.
- `2026-12-02 00:50 UTC` · `v3.4.0` **Den Experten zu einer unbestätigten Aussage fragen** ([Features](docs/Features_DE.md#dittos-archiv), [CLI](docs/CLI_Usage_DE.md#ditto-archive), [Design](docs/DESIGN_DE.md#targets-hardware-und-vorlagen)): **Experten fragen ...** im Archiv-Fenster von Ditto (für einen gewählten Eintrag, den niemand bestätigt hat) und in der Rückfrage des Modul-Wizards, bevor eine unbestätigte Aussage verwendet wird, `llm-cli ditto archive ask-expert ID --max-output N [--max-searches N]` im Terminal und die Wahl `expert` in der Rückfrage von `module propose-values`. Du trägst für jeden Aufruf die höchste Zahl der Ausgabe-Token und, wo der Experte suchen kann, der Websuchen ein (ohne Vorgabe); dann siehst du, was diesen Computer nach dem Datenschutzfilter verlässt, die Suche und das Höchste, was der Aufruf kosten kann, und erst dein Klick (oder dein Ja, Nein als Vorgabe) sendet ihn. Das Urteil kommt mit seinen Kosten; **Annehmen** bestätigt den Eintrag mit den neuen Quellen, **Korrigierten Wert annehmen** ersetzt seinen Wert (ein Wert, den du bestätigt hattest, bleibt als Kopie, die du zurückholen kannst). Im Modul-Wizard kommt danach die Rückfrage mit dem Urteil wieder, und du wählst, ob der Wert verwendet wird; die Annahme selbst trägt nichts ein. Die Suchen des Experten mit der Websuche des Frameworks laufen unter eigenen Berechtigungen: `llm-cli tools permissions --caller expert` und **Wessen Berechtigungen** im Dialog der Werkzeugrechte, getrennt von denen von Ditto.
- `2026-12-01 21:05 UTC` · `v3.4.0` **Der Experte kann mit der eigenen Websuche seines Anbieters suchen, so oft du es erlaubst** ([Features](docs/Features_DE.md#dittos-archiv), [Design](docs/DESIGN_DE.md#targets-hardware-und-vorlagen)): ein Experte von Anthropic oder OpenAI sucht für den Aufruf mit der eigenen Websuche des Anbieters (bei beiden 10 US-Dollar je 1.000 Suchen, geprüft am 2026-12-01); ein Experte bei OpenRouter behält die Websuche des Frameworks, weil die eigene von OpenRouter in der Beta ist und nur für einen Endpunkt dokumentiert, den das Framework nicht nutzt, und `llm-cli ditto archive expert` und das Archiv-Fenster sagen das jetzt. Du setzt für jeden Aufruf die meisten Suchen neben der Ausgabegrenze, und die Schätzung rechnet sie alle; die eigene Suche des Frameworks endet bei derselben Zahl. Eine Quelle, die der Experte nennt, zählt nur, wenn eine Suche dieses Aufrufs sie geliefert hat; jede andere Adresse wird verworfen und genannt, und ob er gesucht hat, ist das, was der Aufruf getan hat, nicht was das Modell sagt. Der Aufruf des Experten nutzt jetzt nur sein eigenes Modell: eine Ablehnung oder ein Ausfall beendet ihn mit dem Grund, statt zu einem anderen Modell weiterzugehen, dessen Urteil nicht das des Experten wäre. Der Dialog **Experten fragen...** und `llm-cli ditto archive ask-expert` kommen als Nächstes (siehe [Roadmap](docs/ROADMAP_DE.md)).
- `2026-12-01 01:35 UTC` · `v3.4.0` **Der Kern der Frage an den Experten zu einer Aussage des Archivs** ([Design](docs/DESIGN_DE.md#targets-hardware-und-vorlagen)): das Framework kann jetzt den Aufruf an den Experten, den du gewählt hast, für eine Aussage bauen, die zu wenige Quellen stützen, und ihn zeigen, bevor er geschieht: die Aussage mit ihren Quellen, genau das, was diesen Computer nach dem Datenschutzfilter verlässt, ob der Experte suchen kann (die Websuche des Frameworks, solange sie an ist, sonst nur aus seinem Wissen, was sein Urteil dann sagt) und das Höchste, was der Aufruf bei der Ausgabegrenze kosten kann, die du für ihn setzt. Nur du kannst den Aufruf machen; der Experte antwortet mit einem Urteil (brauchbar, zweifelhaft oder erfunden) mit seinen Gründen, was übereinstimmt, was abweicht und neuen öffentlichen Quellen, und die Kosten werden aus seiner Antwort berechnet. Ein Urteil anzunehmen ist deine Bestätigung des Eintrags: derselbe Wert nimmt die neuen Quellen in seine Belege, ein korrigierter Wert ersetzt ihn, und ein Wert, den du bestätigt hattest, bleibt als Kopie mit Rückgängig. Der Dialog **Experten fragen...** und `llm-cli ditto archive ask-expert`, die das nutzbar machen, kommen als Nächstes (siehe [Roadmap](docs/ROADMAP_DE.md)).
- `2026-11-30 00:31 UTC` · `v3.4.0` **Was der Experte kostet, nach den eigenen Preisen der Anbieter** ([Features](docs/Features_DE.md#dittos-archiv), [CLI](docs/CLI_Usage_DE.md#ditto-archive), [Design](docs/DESIGN_DE.md#targets-hardware-und-vorlagen)): `llm-cli ditto archive expert` und das Archiv-Fenster zeigen jetzt den Preis des gewählten Experten je Million Tokens mit Quelle und Prüfdatum. Die Preise kommen von der Preisseite jedes Anbieters (Anthropic, OpenAI, Google; geprüft am 2026-11-30, einschließlich der Änderung von Gemini 3.8 Flash am 2027-01-01 und des Preises von Claude Haiku 5.5 für Prompts über 100.000 Tokens) oder, für OpenRouter, aus seiner eigenen Modell-Liste, vor einem Aufruf gelesen und nie im Offline-Modus. Das Framework kann einen Aufruf jetzt vorher schätzen (der gezählte Prompt und die ganze Ausgabegrenze, dazu der Preis je Websuche) und danach seine Kosten berechnen; ein Modell ohne bekannten Preis sagt das, nie geraten.
- `2026-11-29 16:35 UTC` · `v3.4.0` **Den Experten von Dittos Archiv wählen** ([Features](docs/Features_DE.md#dittos-archiv), [CLI](docs/CLI_Usage_DE.md#ditto-archive), [Design](docs/DESIGN_DE.md#targets-hardware-und-vorlagen)): Das stärkere Modell, das zu einer Aussage gefragt wird, die zu wenige Quellen stützen, ist allein deine Einstellung, `archive_expert` (provider:model) mit `archive_expert_effort` (Vorgabe medium), gesetzt mit `llm-cli ditto archive expert PROVIDER:MODELL --effort STUFE` oder im Archiv-Fenster (**Experte** mit **Experten setzen**). Dittos eigenes Modell, ein Anbieter, den der Katalog nicht kennt, und ein Modell, das die geholte Rangliste gleich oder tiefer setzt als Dittos, werden abgelehnt, und nichts ändert sich; ein anderes Modell desselben Anbieters geht; ein Modell, das die Rangliste nicht führt, bekommt eine Warnung, und du entscheidest. Ob ein Anbieter eine eigene Websuche hat, steht jetzt je Anbieter mit Quelle, geprüft am 2026-11-29: Anthropic, OpenAI und OpenRouter haben eine über das Framework, die von Google gehört nur zu seiner eigenen API.
- `2026-11-29 05:48 UTC` · `v3.4.0` **Eine öffentliche Rangliste der Modelle, geholt, wenn du es willst** ([Features](docs/Features_DE.md#dittos-archiv), [CLI](docs/CLI_Usage_DE.md#ditto-archive), [Design](docs/DESIGN_DE.md#targets-hardware-und-vorlagen)): Ob ein Experte stärker ist als Dittos Modell, wird nie die eigene Meinung von llmcf sein. `llm-cli ditto archive ranking --fetch QUELLE` und im Archiv-Fenster das Feld **Rangliste der Modelle** mit **Holen** lesen die Text-Rangliste von LMArena oder den Capabilities Index von Epoch AI (beide CC BY 4.0), oder den Intelligence Index von Artificial Analysis mit deinem eigenen kostenlosen Key (das Geheimnis `artificial_analysis_api_key`, aufgeführt unter **Sicherheit > Geheimnisse...**). Sie wird nur auf deinen Wunsch geholt, nie im Offline-Modus und nie durch eine KI-App, bleibt nur auf diesem Computer (nie im Repository) und wird mit Quelle, Datum, Lizenz und Quellenangabe gezeigt; ein Modell wird dem Katalog nur über eine von Hand geschriebene Tabelle zugeordnet, also wird ein Modell, das sie nicht führt, als solches genannt, nie geraten.
- `2026-11-28 22:17 UTC` · `v3.4.0` **Der Modul-Assistent bietet an, diesen Computer zu prüfen, wenn er nicht sagen kann, wie groß ein Modell sein darf** ([Features](docs/Features_DE.md#hardware-probe-und-neue-targets), [Design](docs/DESIGN_DE.md#targets-hardware-und-vorlagen)): Wenn die Hardware-Probe dieses Computers nicht gelesen werden konnte, sagt die Zeile jedes Formats den Grund, und **Diesen Computer prüfen ...** bietet an, die Probe erneut auszuführen: Sie liest den Arbeitsspeicher und die GPUs mit ihren Treibern, installiert und ändert nichts, und nichts verlässt diesen Computer. Sie läuft erst nach deinem Ja („Nein“ ist die Vorgabe), danach wird jedes Format erneut geprüft.
- `2026-11-28 19:49 UTC` · `v3.4.0` **Der Modul-Assistent sagt, wie groß ein Modell sein darf, das dieser Computer in jedem Format bauen kann** ([Features](docs/Features_DE.md#hardware-probe-und-neue-targets), [Design](docs/DESIGN_DE.md#targets-hardware-und-vorlagen)): Im Assistenten ist noch kein Modell gewählt, also zeigt der Reiter jedes Formats das größte Modell, das dieser Computer darin bauen kann, bis etwa wie viele Milliarden Parameter, und was die Grenze setzt: der freie Speicherplatz, der Arbeitsspeicher für die Konvertierung oder der Grafikspeicher eines Formats, das auf der GPU quantisiert. Die Zahlen kommen aus derselben Prüfung, die ein Build macht, nach Größe durchsucht; ohne die Hardware-Probe dieses Computers sagt die Zeile unbekannt, und eine Kalibrierung Schicht für Schicht, deren Grafikspeicher der Schichtgröße des Modells folgt, wird vor dem Build geprüft, wie das genaue Modell.
- `2026-11-28 17:58 UTC` · `v3.4.0` **Dittos Archiv füllt die Formatwerte im Modul-Assistenten, und eine unbestätigte Aussage wartet auf dein Ja** ([Features](docs/Features_DE.md#hardware-probe-und-neue-targets), [CLI](docs/CLI_Usage_DE.md#module-propose-values), [Design](docs/DESIGN_DE.md#targets-hardware-und-vorlagen)): Wenn Ditto die Werte des Ausgabeformats eines Boards vorschlägt, ist das, was sein Archiv über die Hardware weiß, eine eigene Quelle neben den Seiten des Herstellers und der Probe, nur für die eigenen Werte des Formats (die Schlüsselnamen der Probe und die Pfade auf dem Board kommen nie aus dem Archiv), und ein Wert muss sein, was der Eintrag sagt. Ein Wert, der auf einem nicht bestätigten Eintrag beruht, wird nie von selbst eingetragen: Der Assistent fragt dich je solchem Wert, bevor das Formular den Vorschlag zeigt, mit dem Satz des Eintrags, seinen Quellen und wie viele unabhängige Domains es sagen: verwenden, nach dem Prüfen der Quellen bestätigen und verwenden, oder das Feld leer lassen (die Vorgabe). `llm-cli module propose-values` fragt dasselbe, wenn du es selbst ausführst; mit `--json`, in einer Reparatur oder für eine KI wartet der Wert weiter und wird genannt.
- `2026-11-27 20:47 UTC` · `v3.4.0` **Die Wissensdatenbank leeren und die Qualität schon gebauter Modelle vergleichen** ([CLI](docs/CLI_Usage_DE.md#knowledge-clear), [Features](docs/Features_DE.md#die-qualität-gebauter-modelle-vergleichen)): `llm-cli knowledge clear` und **Werkzeuge > Wissens-Snapshots... > Wissensdatenbank leeren...** leeren die Wissensdatenbank nach deinem Ja zur Liste ihrer Sammlungen (mit ihren Abschnitten und dem Ort, an dem sie gespeichert sind); die aktive wird zuerst als Snapshot gesichert, und ohne Platz dafür wird nichts geleert; Dittos Archiv bleibt. `llm-cli models compare NAME... [--base NAME]` und **Qualität vergleichen...** im Modelle-Tab reihen GGUF-Modelle nach ihrer Perplexity auf dem Bewertungstext des Auto-Tunings, jedes mit seinem Verhältnis zur Basis; Dittos Modelle laufen auf diesem Computer, jedes andere Modell nur in der Docker-Sandbox.
- `2026-11-27 17:07 UTC` · `v3.4.0` **Das Log des Frameworks sagt, wo ein Fehler geschah und wie lange ein Schritt dauerte, und ein Teil kann eine eigene Stufe haben** ([CLI](docs/CLI_Usage_DE.md#logs), [Design](docs/DESIGN_DE.md#mojo-der-gesundheitscheck)): Jeder Schritt eines Builds, ein Tool-Aufruf ab 2 Sekunden und eine Mojo-Prüfung ab 1 Sekunde bekommen einen Eintrag mit dem Schritt und seiner Dauer (Stufe `PERFORMANCE`, ab `info` gezeigt), und ein Fehler nennt einmal seinen Teil und seinen Schritt, mit seinem Verlauf; eine Mojo-Prüfung, die abstürzt, wird geloggt, bevor sie ihr Befund wird. `llm-cli logs level TEIL STUFE` (`--reset`, `llm-cli logs levels`) und die Zeile **Stufe eines Teils** unter **Hilfe > Framework-Log...** geben einem Teil des Frameworks eine eigene Stufe, gespeichert in deinen Einstellungen; ein Teil auf debug erreicht `framework.log`, während jeder andere Teil auf seiner Stufe bleibt. Nur du setzt sie; eine KI darf sie lesen.
- `2026-11-26 23:50 UTC` · `v3.4.0` **Dittos Archiv lernt, was einen bekannten Build-Fehler behob** ([Features](docs/Features_DE.md#dittos-archiv), [Design](docs/DESIGN_DE.md#mojo-der-gesundheitscheck)): Scheitert ein Build an einer Ursache, die die Muster der Selbstheilung kennen, und endet er danach mit done nach dem Schritt der Muster (dem automatischen Schritt des Frameworks im selben Lauf oder deinem, mit demselben Build innerhalb von 7 Tagen fertig), zeigt `get_build_status`, was ihn heilte (`healed`), und das Archiv behält einen Eintrag je Target und Ursache, mit dem Build als Beleg und nur den eigenen Wörtern der Muster. Builds, die du in der GUI oder mit `llm-cli` startest, lehren es ebenso, also findet Ditto die bekannte Lösung, wenn der Fehler das nächste Mal kommt.
- `2026-11-26 22:10 UTC` · `v3.4.0` **Mojo liest die Fehler im Log des Frameworks** ([Mojo](docs/Mojo_DE.md), [Design](docs/DESIGN_DE.md#mojo-der-gesundheitscheck)): Mojo Oracle hat jetzt eine Prüfung des Logs des Frameworks: Die Fehler der letzten 24 Stunden, die die Muster der Selbstheilung kennen (volle Platte, das Recht auf die Container-Engine, Speicher, Netzwerk, die Paketquellen eines Basis-Images), sind eine Warnung je Ursache, mit wie oft er kam, dem Schritt und wer ihn tut (du, deine Löschliste, ein Administrator); jeder andere Fehler wird in einer Information mit dem neuesten gezählt. Sie liest nur. Ditto und KI-Apps sehen diese Befunde über Mojo Oracle, auch ohne das optionale Log-Tool. Schritt 4 von „Ein Log, das die Person und Ditto lesen“. 5 neue Tests (`tests/test_mojo_logs_check.py`).
- `2026-11-26 21:40 UTC` · `v3.4.0` **Ditto und KI-Apps können das Log des Frameworks lesen, wenn du es freischaltest** ([Funktionen](docs/Features_DE.md#dittos-tools), [Design](docs/DESIGN_DE.md#mojo-der-gesundheitscheck)): Das optionale, nur lesende Tool `read_framework_log` gibt die neuesten Einträge von `framework.log` mit den Filtern von `llmcf logs show` (Stufe, letzte Minuten, Teil, wie viele; standardmäßig der letzte Tag ab Warnung), jeden mit Zeit, Stufe, Teil, Programm, Meldung und Typ und letzten Verlaufszeilen eines Fehlers. Pfade erreichen die KI nur als Ordner-Bezeichnungen des Frameworks oder Dateinamen, Geheimnisse werden geschwärzt, und jeder Text ist als nicht vertrauenswürdig markiert. Es ist verborgen, bis du es freischaltest (die Tool-Liste der Clients hält die 40 Kern-Tools); die bekannten Fehler des Logs erreichen Mojo Oracle künftig auch ohne es (Schritt 4). Schritt 3 von „Ein Log, das die Person und Ditto lesen“. 4 neue Tests (`tests/test_framework_log_tool.py`).
- `2026-11-26 19:50 UTC` · `v3.4.0` **Das Log des Frameworks lesen und exportieren** ([CLI](docs/CLI_Usage_DE.md#logs), [Design](docs/DESIGN_DE.md#mojo-der-gesundheitscheck)): `llm-cli logs show` gibt die neuesten Einträge von `framework.log` und seinen älteren Dateien aus (wähle die niedrigste Stufe, die letzten Minuten, einen Teil des Frameworks und wie viele; `--json` für Skripte), und `llm-cli logs export DATEI` schreibt sie in eine Datei, privat für dich und mit deinem Home-Ordner als `~USER`, zum Lesen oder als Anhang eines Fehlerberichts; beides geht, ohne das Framework zu starten. Mit der Maus: **Hilfe > Framework-Log...** mit derselben Auswahl, **Exportieren...** und **Log-Ordner öffnen**. Das ist Schritt 2 von „Ein Log, das die Person und Ditto lesen“. 7 neue Tests (`tests/test_framework_log_reading.py`).
- `2026-11-26 19:10 UTC` · `v3.4.0` **Ein Log jedes Prozesses: `framework.log`** ([CLI](docs/CLI_Usage_DE.md), [Design](docs/DESIGN_DE.md#mojo-der-gesundheitscheck)): Jeder Prozess, der das Framework startet (CLI, GUI, MCP-Server), schreibt jetzt in `framework.log` in `~/.llm-framework/logs` (oder in `logs_dir`, wenn du dort einen absoluten Ordner setzt; nie in den Ordner, aus dem du es startest), ein JSON-Objekt je Zeile mit der Zeit, der Stufe, dem Teil des Frameworks, der Meldung, Typ und Verlauf eines Fehlers und dem Programm und Prozess, der sie schrieb. Die Datei ist privat für dich (0600 vom ersten Byte an), jedes Geheimnis wird geschwärzt wie in jedem Log, und sie wird rotiert, wenn ein Prozess startet und die Datei über 5 MB groß ist (drei alte Dateien bleiben). `gui.log` bleibt das lesbare Log der GUI. Das ist Schritt 1 von „Ein Log, das die Person und Ditto lesen“ ([Roadmap](docs/ROADMAP_DE.md)). 8 neue Tests (`tests/test_framework_log.py`).
- `2026-11-24 19:35 UTC` · `v3.4.0` **Ein Selbstheilungs-Vorschlag sagt, wo sein Schritt läuft** ([Funktionen](docs/Features_DE.md#self-healing)): Der Heilungsdialog, die Frage der CLI und der Fix-Vorschlag eines KI-Clients nennen jetzt, wo der Schritt läuft, „dieser Computer“ oder „das Board“ (die Analyse lieferte es, gezeigt wurde es nicht, und der Vorschlag eines Clients zeigte das nackte Wort HOST oder DEVICE). 3 neue Tests (`tests/test_ai_safety.py`, `tests/test_client_proposals.py`).
- `2026-11-24 19:20 UTC` · `v3.4.0` **Einen unerwarteten Fehler aus dem Absturzdialog auf GitHub melden, wenn du zustimmst** ([Funktionen](docs/Features_DE.md#nächste-schritte-und-die-menüleiste), [CLI](docs/CLI_Usage_DE.md)): Mit der Einstellung `enable_telemetry` (standardmäßig aus; `llmcf config set enable_telemetry true`) hat der Absturzdialog **Auf GitHub melden...**: Nach deinem Ja öffnet sich das GitHub-Formular für ein neues Issue im Browser, gefüllt mit denselben Details wie **Details kopieren** (Geheimnisse entfernt, dein Home-Ordner als `~` geschrieben; ein langer Traceback behält sein Ende). Nichts wird gesendet, bevor du das Formular dort abschickst. Die Einstellung gab es, sie bewirkte nichts; der alte Berichtsbauer nutzt jetzt die Details und die Bereinigung des Absturzdialogs statt eigener. 4 neue Tests (`tests/test_start_without_terminal.py`).
- `2026-11-24 19:00 UTC` · `v3.4.0` **Auf einen Eintrag im Chat antworten** ([Funktionen](docs/Features_DE.md#der-chat-bereich)): „Darauf antworten“ im Kontextmenü eines gespeicherten Eintrags (auf seinem Text oder daneben) bezieht deine nächste Nachricht auf diesen Eintrag: Über dem Eingabefeld steht „Zu: <Absender>, <Zeit>“, Escape oder **Entfernen** nimmt den Bezug weg, und er wird mit deiner Nachricht gespeichert. Die Anzeige, der Bezug und sein Senden waren da; bisher setzte ihn nichts. 5 neue Tests (`tests/test_chat_reply.py`).
- `2026-11-24 17:35 UTC` · `v3.4.0` **Der Enterprise-Modus schaltet seine Vorarbeit ein** ([Design](docs/DESIGN_DE.md#installer-plattformen-und-abhängigkeiten), [Roadmap](docs/ROADMAP_DE.md)): Der erweiterte Modus von ConfigManager, die Vorarbeit des Enterprise-Modus aus der Zeit vor seiner Umbenennung, folgt jetzt `framework_mode` an einer Stelle (`advanced_mode_for`): Im Enterprise-Modus ist er vom Start an und sofort nach einem Wechsel des Modus an, also werden Einstellungen, die nur Enterprise setzen darf, gelesen und können gesetzt werden, die Historie geänderter Einstellungen wird geführt, und die Ordner `secrets`, `compliance` und `audit` werden privat für dich im Einstellungsordner angelegt; im Privatmodus bleibt er aus, und diese Einstellungen gehen auf ihre Vorgabe zurück. Seine Funktionen (Secrets-Verwaltung mit HashiCorp Vault und CyberArk Conjur, Compliance, Audit) werden einzeln angeschlossen, wenn der Enterprise-Modus sie braucht. 7 neue Tests (`tests/test_enterprise_groundwork.py`).
- `2026-11-24 15:20 UTC` · `v3.4.0` **Mojo prüft die Docker-Version und wie ausgelastet dein Computer ist** ([Mojo](docs/Mojo_DE.md), [Design](docs/DESIGN_DE.md#mojo-der-gesundheitscheck)): Mojo Oracle nennt jetzt die Version der Container-Engine, mit der das Framework baut (bei der Engine selbst erfragt, sonst beim docker-Befehl), und warnt vor einer Docker Engine älter als 20.10, mit dem Weg zu einer neueren oder zu rootless Podman; Podman wird mit seiner Version genannt. Eine neue Prüfung `load` sagt, wie ausgelastet CPU (eine halbe Sekunde gemessen) und Speicher gerade sind: Über 80 % oder 85 % belegt ist es eine Information, dass ein Build, der jetzt startet, länger dauert, mit dem freien Speicher; nichts wird abgelehnt oder geändert. Das sind die Prüfungen von 2025 in `utils/validation.py`, jetzt öffentlich und angeschlossen. 12 neue Tests (`tests/test_mojo_load_and_version.py`).
- `2026-11-24 14:30 UTC` · `v3.4.0` **Mojo Miracle macht dort weiter, wo eine abgebrochene Reparatur aufgehört hat** ([Design](docs/DESIGN_DE.md#mojo-der-gesundheitscheck)): Eine Reparatur, die unterwegs abbricht (ein Schritt, dessen Zustand sich inzwischen geändert hat, eine Datei, die nicht geschrieben werden konnte), merkt sich jetzt, wie viele Schritte ihres Plans sie erledigt hat, mit dem sha256 des Plans, in deinem Zustandsordner (`mojo/progress.json`, privat). Startest du Mojo Miracle wieder und der Plan des Problems ist derselbe, beginnt es nach diesen Schritten, statt sie noch einmal zu tun, und sagt das: die Startzeile des Audit-Logs („continues after 1 of 3 steps an earlier run did“), `llmcf mojo --miracle` (seine Zeile und `--json`), das Mojo-Fenster (eine Zeile „Schritte“) und `run_mojo_miracle` (`steps_done`, `steps_total`, `continued_after`). Ein Plan aus einem geänderten Zustand beginnt bei seinem ersten Schritt, und die Aufzeichnung geht, sobald das Problem repariert oder weg ist. 8 neue Tests (`tests/test_mojo_engine.py`, `tests/test_mojo_window.py`).
- `2026-11-24 11:20 UTC` · `v3.4.0` **Ein Format kann auf der GPU quantisieren, und die Prüfung vor einem Build vergleicht deinen Grafikspeicher** ([Modul-Entwicklerhandbuch](docs/Module_Developer_Guide_DE.md#38-die-allgemeine-vorlage-formate-als-variablen), [Design](docs/DESIGN_DE.md#targets-hardware-und-vorlagen)): Jedes Format der allgemeinen Vorlage und der Fähigkeiten eines Targets sagt jetzt, wo sein Konverter quantisiert, `quantize_on: cpu` (der Standard; llama.cpp, RKNN, RKLLM) oder `gpu`, und bei der GPU `gpu_memory: model` (das ganze Modell) oder `layer` (Schicht für Schicht kalibriert, wie AWQ, GPTQ und EXL3), damit der Wizard ein Target für so ein Format anlegen kann, bevor ein Target eines nutzt; sein Formular zeigt beide Felder, und Dittos Vorschlag kann sie aus den Seiten des Herstellers füllen. Für so ein Format ergänzt die Prüfung vor einem Build eine Zeile für den Grafikspeicher dieses Computers aus der Hardware-Probe (das ganze Modell mit 16 Bit, oder eine Schicht mit den Aktivierungen der Kalibrierung, geschätzt aus der config.json des Modells), und ohne GPU mit eigenem Speicher passt es nicht; der Builder zeigt die Zeile, und Dittos Warnung nennt den Grafikspeicher und ein Format des Targets, das auf der CPU quantisiert. Ein CPU-Format wird geprüft wie bisher.
- `2026-11-24 11:05 UTC` · `v3.4.0` **Ditto an- und ausschalten, überall oder in einem Fenster** ([Features](docs/Features_DE.md#experimentell), [Design](docs/DESIGN_DE.md#targets-hardware-und-vorlagen)): Ist Ditto eingerichtet, schaltet der Schalter „Ditto“ in der Werkzeugleiste ihn für alle Fenster an und aus, und der Builder und der Modul-Wizard haben je einen Schalter „Ditto in diesem Fenster“, der ihn dort allein ausschaltet. Aus sind die Ditto-Buttons des Fensters (Ask Ditto for Config, „Ditto fragen“ der Board-Empfehlung, der KI-Import des Wizards und seine Vorschläge der Format-Werte und der Abhängigkeiten) abgeschaltet und sagen, welcher Schalter aus ist, und eine Antwort, die später kommt, trägt nichts ein; ist der Hauptschalter aus, sagt der Chat, dass Ditto aus ist, und behält die Frage. Die Checkbox „Enable Ditto AI Optimization“ des Builders wurde zu seinem Schalter, also ist Ask Ditto for Config bereit, ohne dass sie zuerst angehakt wird. Beide Einstellungen (`ditto_enabled`, `ditto_off_in`) werden gemerkt, und nur du änderst sie; keine KI kann es. Ohne eingerichteten Ditto ändert sich nichts.
- `2026-11-24 08:55 UTC` · `v3.4.0` **Ein kleineres Modell, das Ditto vorschlägt, mit einem Klick übernehmen, und Ditto sagt, ob dieser Computer es bauen kann** ([Features](docs/Features_DE.md#ditto-der-assistent), [Design](docs/DESIGN_DE.md#targets-hardware-und-vorlagen)): Passt ein Modell in keinem Typ auf das Board, stehen die kleineren Modelle seiner Familie, die passen, jetzt unter „Ask Ditto for Config“ mit je einem Button (das Modell, sein Typ, sein Bedarf und der Speicher des Boards). Erst dein Klick trägt Modell und Typ ins Build-Formular ein, markiert wie jedes Ausfüllen durch Ditto, und Rückgängig bringt dein eigenes Modell als deine Wahl zurück; hast du das Modell seit Dittos Antwort geändert, trägt der Klick nichts ein und sagt das. Das Formular nimmt deinen Klick als deine Zustimmung für das Modell, das du gewählt hattest (`GuiForm.fill(..., consent=...)`, nur aus dem eigenen Code des Fensters, nie aus dem Aufruf einer KI). Ditto bekommt außerdem die Prüfung dieses Computers vor einem Build für jedes Format, das das Target anbietet (Platte, Speicher der Konvertierung und der Grafikspeicher, wenn der Build die GPU nutzt; `BuildService.host_for`, dieselbe Prüfung, die der Builder vor einem Build zeigt) als Fakt, und das Log zeigt die Prüfung des gewählten Builds; passt ein Teil nicht, sagt eine Warnung, was stattdessen geht, jeweils aus den Prüfungen des Frameworks: derselbe Build ohne Importance-Matrix, ein anderes Format, das dieser Computer bauen kann, sonst ein Computer mit mehr Speicher oder Platte oder ein kleineres Modell. Dafür wird nichts aus der Auswahl genommen: Du entscheidest beim Start des Builds, wie bisher. Das Framework hat noch kein Format, das auf der GPU quantisiert wird (seine Pipelines sind GGUF, RKLLM und RKNN), also kommt eine Prüfung des Grafikspeichers je Schicht mit dem ersten solchen Format.
- `2026-11-24 02:34 UTC` · `v3.4.0` **Ist ein Modell zu groß für das Board, nennt Ditto kleinere seiner Familie, die passen** ([Features](docs/Features_DE.md#ditto-der-assistent), [Design](docs/DESIGN_DE.md#targets-hardware-und-vorlagen)): Mit der Warnung von Ask Ditto for Config kommen bis zu drei kleinere Modelle desselben Herausgebers und derselben Reihe (für Qwen3.5-9B-Instruct das 4B, 2B, 0.8B), über die öffentliche Hugging-Face-Suche gefunden, jedes mit seiner eigenen config.json und derselben Speicherschätzung geprüft, und nur die, die passen, mit Typ und Bedarf. Ditto wechselt das Modell nie selbst; offline gibt es nur die Warnung. Zweiter Schritt von Ditto als Lotse; neue Tests in `tests/test_ditto.py` und `tests/test_memory_estimate.py`.
- `2026-11-24 01:29 UTC` · `v3.4.0` **Ask Ditto for Config schlägt nur vor, was aufs Board passt** ([Features](docs/Features_DE.md#ditto-der-assistent), [Design](docs/DESIGN_DE.md#targets-hardware-und-vorlagen)): Mit gewähltem Board bekommt Ditto zuerst die Speicherschätzung des Frameworks für jeden Typ, den das Board anbietet. Ein Typ, der nicht passt, wird ihm nicht angeboten, die Schätzungen der anderen bekommt es als Fakten, und das Builder-Log zeigt die Schätzung des gewählten Typs. Passt keiner, wird Ditto gar nicht gefragt: Du bekommst den kleinsten Typ mit einer Warnung, dass das Modell zu groß für das Board ist. Diese Zahlen kommen nur vom Framework, nie aus der Antwort des Modells. Erster Schritt von Ditto als Lotse; neue Tests in `tests/test_ditto.py` und `tests/test_memory_estimate.py`.
- `2026-11-24 00:04 UTC` · `v3.4.0` **Die Hardware-Probe sagt, wonach Ditto suchen soll** ([Design](docs/DESIGN_DE.md#ditto-die-lokale-laufzeit-und-die-llm-schicht)): `get_hardware_probe` gibt jetzt `research_questions` zurück, aus festen Vorlagen mit SoC, NPU, Board, Distribution und GPU der Probe gefüllt (zum Beispiel „rockchip rk3566 datasheet“, „Radxa ZERO 3 debian 12 kernel“, „NVIDIA GeForce RTX 3090 compute capability“). Nur diese Schlüssel werden gelesen, und jeder Wert muss einem strengen Muster entsprechen, sodass ein Hostname, eine Adresse oder eine Seriennummer nie Teil einer Frage werden kann; jede Suche fragt dich weiter wie bisher. Neue Tests in `tests/test_research_questions.py`.
- `2026-11-23 21:45 UTC` · `v3.4.0` **Ditto kann eine Aussage über eine gespeicherte Seite vorschlagen, und feste Regeln prüfen sie** ([Features](docs/Features_DE.md#dittos-archiv), [Design](docs/DESIGN_DE.md#ditto-die-lokale-laufzeit-und-die-llm-schicht)): Das optionale Werkzeug `propose_archive_claim` (verborgen, bis du es freischaltest, dann keine Frage je Aussage) nimmt einen Schlüssel, einen typisierten Wert, einen Satz, die Adresse einer Webseite, die schon in der Wissensbasis liegt, und ein Zitat. Das Framework prüft sie gegen die gespeicherte Seite: Das Zitat muss darauf stehen, der Wert im Zitat (eine Zahl mit ihrer Einheit, eine Version wie geschrieben), die Seite eine öffentliche Webseite; die Grundlage setzt es selbst. Eine Seite kommt unbestätigt hinein und wartet auf weitere; zwei Domains mit demselben Abschnitt zählen einmal. Ein anderer Wert für denselben Schlüssel von einer Seite ersetzt den Eintrag nie: Er wird als Gegenaussage gehalten, und solange es eine gibt, bestätigt Ditto keine der beiden. `search_knowledge` zeigt den Wert und die Gegenwerte. Dich zu fragen, bevor eine unbestätigte Aussage genutzt wird, und die Recherche ab der Hardware-Probe folgen. Neue Tests in `tests/test_archive_claims.py`.
- `2026-11-23 20:15 UTC` · `v3.4.0` **Dittos Archiv erkennt dieselbe Aussage in anderen Worten** ([Design](docs/DESIGN_DE.md#ditto-die-lokale-laufzeit-und-die-llm-schicht)): Ein Eintrag kann einen typisierten Wert tragen (Text, Zahl, Version oder Flag), so normalisiert, dass „6.0 TOPS“ und „6 tops“, „v1.09.5“ und „1.9.5“ oder „yes“ und „true“ gleich sind; Groß- und Kleinschreibung zählt nur in Code. Ein Angebot mit demselben Schlüssel und Wert wie ein gespeicherter Eintrag fügt ihm seine Quellen hinzu, statt ihn zu ersetzen, sodass dieselbe Aussage von 3, 5 oder 7 unabhängigen Domains Ditto den Eintrag von selbst bestätigen lässt; der erste Wortlaut bleibt. Ein Wert, der nicht von seinem Typ ist oder private Daten enthält, wird verworfen. Einträge der Phase 1 funktionieren ohne Wert weiter; die Aussage eines grün getesteten Builds ist das Flag `true`. Das ist Teil 1 der Phase 2 des Archivs; die Web-Recherche, die solche Aussagen anbietet, folgt. Neue Tests in `tests/test_ditto_archive.py`.
- `2026-11-23 16:31 UTC` · `v3.4.0` **Jede festgelegte Version des Repositorys in einer Liste, offline** ([Design](docs/DESIGN_DE.md#mojo-der-gesundheitscheck)): `python scripts/versions_report.py` (`--json`) listet das Basis-Image jedes `FROM` jedes Dockerfiles, jede GitHub-Action mit Commit-SHA und Version, die Werkzeuge der Workflows (zig, cargo-deny, cargo-zigbuild), die Rust-Toolchain, die Festlegungen von llama.cpp und whisper.cpp, das neueste CUDA-Toolkit und die Builder-Basen des Katalogs, jeweils mit der Angabe, ob es genau festgelegt ist; eine Debian- oder Ubuntu-Basis, die älter ist als die neueste Basis ihrer Distribution im Katalog, sagt es. Mojo Oracles neue Prüfung `versions` meldet eine solche Basis in deinem eigenen Targets-Ordner als Information; die Änderung ist deine, nach einem Build auf dem Board. Nichts wird geholt; die Online-Prüfung gegen Upstream-Versionen ist noch geplant. Sie zeigt, dass das Rockchip-Image, das ARM64-Target und die CPU-Vorlage `debian:bookworm-slim` ohne Digest nutzen. Neue Tests in `tests/test_versions_inventory.py`.
- `2026-11-23 17:00 UTC` · `v3.4.0` **Du erfährst, wenn dein NVIDIA-Treiber für das neueste CUDA zu alt ist** ([Features](docs/Features_DE.md#lokale-laufzeit-und-modellstufen), [Design](docs/DESIGN_DE.md#targets-hardware-und-vorlagen)): Drei Stellen verglichen den Treiber schon mit einer CUDA-Version, und jede sagt jetzt mit denselben Worten, dass du den NVIDIA-Treiber aktualisieren sollst, um das neuere CUDA zu nutzen. Der selbst gebaute Server warf den Grund weg, wenn ein älteres Toolkit passte, und lief so still auf dem älteren CUDA; sein Grund für das Backend und die Notizen des Plans sagen jetzt, welches neuere Toolkit der Treiber fernhielt. Der Grund der vorgebauten Archive bekommt dasselbe Ende, und die Vorab-Prüfung eines GPU-Builds nennt außerdem den anderen Weg: ein älteres Toolkit des Katalogs in den `docker.build_args` des Targets. Daneben wird nichts Neues gebaut: Verglichen werden weiter die Treiberwerte des Katalogs und das CUDA-Maximum der Probe. Neue Tests in `tests/test_build_recipe.py`, `tests/test_runtime.py` und `tests/test_preflight.py`.
- `2026-11-23 15:00 UTC` · `v3.4.0` **Mojo Miracle schreibt die fehlenden Schritte der Abhängigkeitsliste eines Moduls nach deinem Ja in sein Dockerfile** ([Leitfaden für Modulentwickler](docs/Module_Developer_Guide_DE.md#311-was-sdk-und-toolchain-brauchen-als-liste), [Design](docs/DESIGN_DE.md#targets-hardware-und-vorlagen)): Mojo Oracle findet jetzt auch ein gelistetes System- oder pip-Paket, das das Dockerfile eines Moduls nicht festgelegt nennt (`dependencies.<target>.steps`: ein Modul, das vor seiner Liste gemacht wurde, oder ein von Hand geändertes Dockerfile). Für ein Modul in deinem eigenen Targets-Ordner schreibt Mojo Miracle die fehlenden Schritte (die festgelegten apt-Pakete als ein Schritt, die pip-Pakete als den per Hash geprüften Wheel-Schritt, den der Modul-Generator schreibt) nach der Kommentarzeile der eigenen pip-Pakete des Moduls; es zeigt zuerst den Plan und schreibt erst nach deinem eigenen Ja (an einem Terminal oder im Mojo-Fenster, nie für eine KI). Die alte Datei wird vorher im Zustandsordner aufgehoben, das Schreiben ist ein Compare-and-Swap auf den sha256 der Datei und ersetzt die Datei ganz. Ein Dockerfile außerhalb deines eigenen Targets-Ordners oder ohne diesen Platz bleibt deine Sache. Auf deinem Computer wird nichts installiert, keine Lizenz angenommen, nichts gelöscht. 15 neue Tests (`tests/test_mojo_dependency_steps.py`). Die Abhängigkeitsliste als Ganzes ist jetzt gebaut; der Orange Pi 6 hat seine eigene Roadmap-Zeile.
- `2026-11-23 13:00 UTC` · `v3.4.0` **Mojo Oracle listet auf, was die Abhängigkeitsliste eines Targets noch braucht** ([Leitfaden für Modulentwickler](docs/Module_Developer_Guide_DE.md#311-was-sdk-und-toolchain-brauchen-als-liste), [Design](docs/DESIGN_DE.md#targets-hardware-und-vorlagen)): Eine neue Prüfung in jedem Oracle-Lauf (`orchestrator/Core/mojo/checks/dependencies.py`) liest die Liste jedes Targets und meldet eine ungültige Liste (`dependencies.<target>.invalid`, mit dem Schritt „Das Target prüfen“), eine Herstellerdatei, die auf dein Ja wartet (`dependencies.<target>.vendor`, eine Warnung mit einem Schritt „Die Herstellerdatei ... unter ihrer Lizenz holen“ je Datei: Der geführte Abruf bleibt deiner, also gibt es keine Reparatur), und einen Eintrag, den niemand gelesen hat (`dependencies.<target>.gaps`, Information). Sie liest nur und startet kein Programm und keinen Container; ob ein Paket in einem Build-Image ist, zeigt weiter `llm-cli module deps TARGET --in-image IMAGE`. 7 neue Tests (`tests/test_mojo_dependencies.py`). Die Reparatur eines fehlenden Pakets durch Miracle und der Orange Pi 6 stehen noch aus.
- `2026-11-23 12:00 UTC` · `v3.4.0` **Deep Ingest hält fest, was eine Seite als Anforderung eines SDK nennt, und Dittos Vorschlag der Abhängigkeits-Einträge zitiert es zuerst** ([Leitfaden für Modulentwickler](docs/Module_Developer_Guide_DE.md#311-was-sdk-und-toolchain-brauchen-als-liste), [Design](docs/DESIGN_DE.md#targets-hardware-und-vorlagen)): Wenn eine Seite gespeichert wird, werden die Sätze und Zeilen, die sagen, was ein SDK braucht („requires“, „prerequisites“, „depends on“, „must be installed“ und die Installationsbefehle eines Paketmanagers), neben dem Auszug festgehalten, der sie sagt, in den eigenen Worten der Seite in einer Zeile (höchstens 8 je Auszug), mit einfachen Regeln gefunden und ohne Modell. Der Vorschlag der Abhängigkeits-Einträge eines Targets stellt diese Aussagen an den Anfang jedes Auszugs, den er Ditto gibt, sodass sie immer ins Budget des Auszugs passen; ein Eintrag, der eine zitiert, wird weiter gegen den Text des Auszugs geprüft. Das Feld wird vom Framework abgeleitet: Kein Community-Paket kann es setzen, ein Export trägt es nie, und bei einer früher gespeicherten Seite oder der Seite eines Pakets leitet der Vorschlag die Aussagen neu aus dem Auszug ab. 17 neue Tests (`tests/test_requirement_facts.py`). Der Fund von Mojo und die Reparatur von Miracle für eine fehlende Abhängigkeit und der Orange Pi 6 stehen noch aus. Diese Änderung und die davor warten auf einen fertigen CI-Lauf, bevor sie gepusht werden: Jeder Push bricht den Lauf davor ab, und der Windows-Lauf dauert etwa eine Stunde.
- `2026-11-23 08:00 UTC` · `v3.4.0` **Eine Herstellerdatei der Abhängigkeitsliste ist da, sobald sie in Deinem Herstellerspeicher liegt** ([CLI](docs/CLI_Usage_DE.md#module-deps), [Design](docs/DESIGN_DE.md#targets-hardware-und-vorlagen)): Ein `vendor_file`-Eintrag trägt jetzt die Adresse seiner Lizenz (die Lizenz wird zuerst gelesen), optional den sha256 der Datei und den Ort, an dem das Build-Image sie bekommt, und geht durch denselben geführten Abruf wie die Herstellerdateien eines Formats, `llm-cli vendor` und das Herstellerdateien-Fenster arbeiten also damit. `llm-cli module deps` und der Kasten im Bearbeiten-Schritt zeigen sie als **da** („in Deinem Herstellerspeicher“), wenn Du die Lizenz angenommen hast und die Datei in Deinem Speicher liegt, der eine Datei erst nach diesem Ja behält, und sonst als **wartet auf Dein Ja**; der Speicher einer anderen Person zählt nicht. 7 neue Tests (`tests/test_target_dependencies.py`). Die CI der beiden früheren Commits war einmal in ihrem Windows-Lauf rot: Ein neuer Test benutzte einen Windows-Temp-Pfad als Wort einer Prüfung, das das Schema ablehnt (eine Prüfung nennt ein Programm des Linux-Build-Images); der Test hängt jetzt nicht mehr vom Host ab.
- `2026-11-22 23:30 UTC` · `v3.4.0` **Ditto schlägt vor, was SDK und Toolchain eines Boards brauchen, und ein Eintrag wird gelesen, nie geraten** ([CLI](docs/CLI_Usage_DE.md#module-propose-dependencies), [Design](docs/DESIGN_DE.md#targets-hardware-und-vorlagen)): `llm-cli module propose-dependencies PROBE_FILE` und der **Ditto: Abhängigkeiten vorschlagen** des Wizards lesen die Einträge aus der Hardware-Prüfdatei und den nummerierten Auszügen der gecrawlten Herstellerdokumentation, jeden mit Grund, Quelle und Zuversicht. Das Framework prüft die Antwort, bevor Du sie siehst: Ein Eintrag, dessen Quelle kein Auszug ist, den Ditto sah, und kein Schlüssel der Prüfdatei, einer, dessen Name oder Version die genannte Quelle nicht sagt, und ein pip-Paket, dessen sha256 der Auszug nicht nennt, werden als Lücken benannt und nie ein Eintrag, sodass kein geratenes Paket und kein geratener Hash in ein Dockerfile kommt; ein gefährlicher Befehl wird abgelehnt, und die Gründe des Schemas werden gezeigt. Das Ergebnis ist YAML, jeder Eintrag unter einem Kommentar mit Quelle, Zuversicht und Grund, das das Feld des Wizards nimmt (als Dittos markiert, mit Rückgängig) und `module create --dependencies` liest; daraus wird nichts gemacht und nichts installiert. Die Fakten über Anforderungen aus Deep Ingest und die Reparaturen durch Mojo stehen noch aus. 25 neue Tests (`tests/test_dependency_proposal.py`, `tests/test_dependency_proposal_gui.py`).
- `2026-11-22 23:00 UTC` · `v3.4.0` **Ein Modul listet, was SDK und Toolchain brauchen, und der Wizard zeigt, ob es da ist** ([CLI](docs/CLI_Usage_DE.md#module-deps), [Design](docs/DESIGN_DE.md#targets-hardware-und-vorlagen)): Die `target.yml` bekommt `template_variables.dependencies`, eine Liste von Einträgen mit Name, gepinnter Version, Art (Systempaket, pip-Paket, Herstellerdatei, Basis-Image, Board-Treiber), Herkunft, der Quelle der Aussage (ein Eintrag ohne sie ist eine benannte Lücke), einer Prüfung und der Angabe, ob die Lizenz die Weitergabe erlaubt. Ein Systempaket wird ein gepinntes apt-Paket und ein pip-Paket ein per Hash geprüftes Wheel (`--no-deps --require-hashes`, jedes Paket eines Baums ist also ein eigener Eintrag) im Dockerfile des Build-Images des Moduls, wird also vom Build installiert und nie auf Deinem Computer; eine Herstellerdatei wartet auf Deine eigene Lizenzannahme, ein Treiber des Boards wird nur für die Vorabprüfung aufgelistet. Eine Prüfung ist ein Programm aus einer kurzen Liste, das nur schaut, ohne Shell gestartet. `llm-cli module deps TARGET` listet jeden Eintrag als da, fehlt, wartet auf Dein Ja oder auf dem Board (`--in-image` fragt im Build-Image), `llm-cli module create --dependencies DATEI` und das Feld des Wizards machen die Liste, und der Bearbeiten-Schritt hat einen Kasten mit **Prüfen**. Dittos Vorschlag der Einträge, die Fakten über Anforderungen aus Deep Ingest und die Reparaturen durch Mojo stehen noch aus. 36 neue Tests (`tests/test_target_dependencies.py`).
- `2026-11-22 22:00 UTC` · `v3.4.0` **Der Scrub setzt in die Dateien eines Pakets Wörter, die ein Skript halten kann, nicht `<ip>` und `<user>@<host>`** ([Design](docs/DESIGN_DE.md#community-rezepte-und-pakete)): Die Markierungen, die der Datenschutz-Scrub hinterließ (`<ip>`, `<mac>`, `<email>`, `<jwt>`, `<host>`, `<user>`), sind in einem Shell-Skript Umleitungen, ein Export eines Skripts mit `ssh dev@board` ergab also ein Skript, das nicht lief. In den Dateien eines Target-, Rezept- oder Block-Pakets schreibt der Scrub jetzt `ip-removed`, `mac-removed`, `email-removed`, `jwt-removed`, `host-removed` und `user-removed`; der Export und `zoo verify` nutzen sie für diese Pakete, und sie sind Fixpunkte des Scrubs, ein Paket mit ihnen besteht also seine eigene Prüfung. Eine Wissensseite behält die lesbaren Markierungen. Damit sind die Freigabeprüfung für alles Geteilte und die lokale Ebene des Wizards abgeschlossen, und ihre Roadmap-Zeile entfällt. 6 neue Tests (`tests/test_scrub_words.py`, einer davon lässt `bash -n` über ein bereinigtes Skript laufen).
- `2026-11-22 21:00 UTC` · `v3.4.0` **Der Chat unterstreicht in Deiner gesendeten Frage und in der Antwort, was der Filter ersetzt hat** ([Design](docs/DESIGN_DE.md#ditto-die-lokale-laufzeit-und-die-llm-schicht)): Nach einer Antwort eines Cloud-Anbieters tragen die Stellen Deiner Frage und der Antwort (mit ihren wieder eingesetzten Werten), die der Prompt-Filter ersetzt hatte, die Wellenlinie, neben dem Symbol, das sie nach Ort und Art auflistet. Die Blasen bleiben einfacher Text: Eine Blase mit einer solchen Stelle bekommt ein schreibgeschütztes Plain-Text-Dokument anstelle ihres Labels, es wird also keine Rich-Text-API benutzt. Ein Wert, den der Chat in Deiner Blase schon als REDACTED zeigt, hat dort nichts zu markieren. Die Markierungen gehen mit dem Symbol (ein Klick, die nächste Frage). Die Markierungen in der Bestätigung eines Werkzeugs stehen noch aus. Die CI des früheren Commits scheiterte im Lauf ohne das GUI-Extra, weil eine neue Testdatei Qt importierte, bevor sie prüfte, ob es da ist; sie wird jetzt übersprungen. 4 neue Tests.
- `2026-11-22 19:00 UTC` · `v3.4.0` **Der Chat sagt Dir dezent, was der Filter ersetzt, bevor eine Frage Deinen Computer verlässt, und was er wieder eingesetzt hat** ([CLI](docs/CLI_Usage_DE.md#ditto-ask), [Design](docs/DESIGN_DE.md#ditto-die-lokale-laufzeit-und-die-llm-schicht)): bei einem Cloud-Anbieter ein kleines Symbol am Rand des Chat-Panels. Während Du tippst, werden die Stellen Deines Felds, die der Filter ersetzen wird, mit einer Wellenlinie unterstrichen, und der Mouse-over des Symbols listet sie nach Ort und Art mit Anzahl, Du siehst es also, bevor etwas gesendet wird; nach der Antwort listet das Symbol die ganze Anfrage nach Ort (Eingabe, Verlauf, Systemprompt, Werkzeug-Ergebnisse, Wissens-Auszüge, Werkzeug-Argumente) und was in der Antwort wieder eingesetzt wurde. Ein Secret heißt mit einem kurzen Etikett (SECRET_1), nie mit seinem Wert oder dem gesendeten Platzhalter; bei einem lokalen Modell oder wenn nichts ersetzt wird, erscheint nichts. Ein Klick, ein leeres Feld oder die nächste Frage blendet es aus. `llm-cli ditto ask` gibt eine gedämpfte Zeile auf der Standardfehlerausgabe mit derselben Liste aus. Die Markierungen in der gesendeten Nachricht, in der Antwort und in der Bestätigung eines Werkzeugs stehen noch aus (die Blasen sind einfache Text-Labels). 24 neue Tests (`tests/test_filter_report.py`, `tests/test_filter_notice.py`, `tests/test_llm.py`).
- `2026-11-22 17:30 UTC` · `v3.4.0` **Ein Secret in einem Prompt bekommt einen Platzhalter, der in der Antwort zurückkommt, die Du liest** ([Design](docs/DESIGN_DE.md#ditto-die-lokale-laufzeit-und-die-llm-schicht)): Bisher wurde jedes Secret endgültig geschwärzt, bevor ein Prompt zu einem Cloud-Anbieter ging, sodass eine Antwort, die den Wert braucht (eine Konfigurationsdatei, die Ditto schreibt), ihn nicht haben konnte. Jetzt ersetzt der Filter jedes Secret (ein Schlüsselformat und ein Passwort oder Token, das nur seine Stelle verrät) durch `<SECRET_...>`, gebaut wie die Platzhalter persönlicher Daten, sodass ein erneut gesendeter Verlauf gleich bleibt und zweimaliges Filtern nichts ändert. Die Anfrage, die hinausgeht, enthält keinen Wert; der Text der Antwort bekommt den Wert zurück; der Verlauf, die Argumente eines Werkzeugs und das strukturierte Ergebnis behalten den Platzhalter, sodass ein Secret nie durch sie weiterwandert. Anmelde-Header und Query-Parameter werden weiter endgültig verborgen, eine Web-Anfrage trägt nie ein Secret oder seinen Platzhalter, und der Scrub eines Pakets schwärzt weiter endgültig. Kein Werkzeug des Frameworks nimmt ein Secret aus den Argumenten des Modells (ein Board wird mit dem eigenen gepaarten Schlüssel des Frameworks erreicht), also wartet das Zugangsdatum mit Namen auf das erste Werkzeug, das eines braucht. 241 neue Tests (`tests/test_secret_placeholders.py` und `tests/test_llm.py`: jede Art der Mustertabelle in vier Kontexten, die Stabilität des Platzhalters, wo der Wert zurückkommt).
- `2026-11-22 16:00 UTC` · `v3.4.0` **Die lokale Ebene des Wizards für private Werte ist abgeschlossen: Die CPU- und CMake-Flags bleiben schlicht und öffentlich** ([Design](docs/DESIGN_DE.md#wissensbasis-und-deep-ingest)): Die Flags beschreiben die Hardware und das Target, gehören also zum Target, nicht zur Person, und sind kein Secret. Sie lehnen weiter `${...}` ab, werden von den Prüfungen beurteilt, in `target.yml` festgehalten und von einem Paket geteilt. Ein privater Pfad, den eine CMake-Option braucht, geht über die Setup-Befehle, die `${LOCAL_NAME}` nehmen. Mit dieser Entscheidung verlässt die Zeile der Ebene die Roadmap: die Datei, die Einhängung, der Export des Stufen-Runners, das Verschieben durch den Wizard, der Befehl `module local` und der Kasten im Bearbeiten-Schritt sind gebaut.
- `2026-11-22 15:10 UTC` · `v3.4.0` **Ein eigenes Modul lässt sich löschen: `llm-cli module delete TARGET` und der Knopf „Modul löschen...“ in Build > Targets...** ([CLI](docs/CLI_Usage_DE.md#module-delete), [Design](docs/DESIGN_DE.md#targets-hardware-und-vorlagen)): Bisher entfernte nichts im Framework ein Modul; wer eines von Hand im Dateimanager löschte, ließ auch die Datei mit seinen privaten Werten zurück und umging jeden Schutz der anderen Löschungen. Jetzt kommt zuerst die genaue Liste, dieselbe wie bei jeder Löschung: der Ordner des Moduls mit seiner Größe und die Datei seiner privaten Werte mit der Anzahl der Werte, nie ein Name oder ein Wert. „Nein“ ist die Vorgabe; das Modul geht in den Papierkorb (`llm-cli trash restore` holt Ordner und Werte zurück) oder endgültig, das Audit-Log hält es zuerst fest, und eine Liste, die sich inzwischen geändert hat, löscht nichts. Nur ein Modul des eigenen Targets-Ordners kann gehen: Ein Target, das das Framework mitliefert, und ein Modul aus einem Paket werden mit dem Grund abgelehnt (ein Paket geht durch sein Deinstallieren), ebenso ein Modul, das ein laufender Build dieses Programms benutzt. Der Knopf ist nur für eigene Module aktiv. Es ist allein Deine Sache: Kein Werkzeug einer KI, keine Delegation und keine Dauerfreigabe löscht ein Modul (ein Test liest dazu den Werkzeug-Ordner). Danach wird die Target-Registry neu gelesen, damit die Listen des Builders das Modul verlieren. Die Protokolle und Dateien von Builds bleiben (eigene Liste), ebenso der Herstellerspeicher. 24 Tests (`tests/test_module_delete.py`) decken die Liste, die Ablehnungen, Papierkorb und endgültig, das Wiederherstellen, jeden Akteur, eine geänderte Liste, das Audit zuerst, die Werte, die bei einem Modul bleiben, dessen Ordner nicht gehen kann, den Befehl und den Knopf ab.
- `2026-11-22 14:30 UTC` · `v3.4.0` **Die privaten Werte eines Moduls sehen und ändern: `llm-cli module local list|set|remove` und ein Kasten im Bearbeiten-Schritt** ([CLI](docs/CLI_Usage_DE.md#module-local), [Design](docs/DESIGN_DE.md#wissensbasis-und-deep-ingest)): `list TARGET` nennt die Werte und verbirgt sie (`--reveal` zeigt sie auf deinem eigenen Terminal); `set TARGET NAME` fragt den Wert verdeckt ab oder liest eine Zeile der Standardeingabe mit `--stdin` und hat keine Option, die ihn als Argument nimmt (die Shell würde ihn in ihrem Verlauf behalten); `remove TARGET NAME` entfernt einen Wert, `remove TARGET` alle nach einer Frage (Nein ist die Vorgabe). In der GUI ist es der Kasten „Private Werte dieses Moduls“ des bestehenden Bearbeiten-Schritts, der letzten Seite des Wizards und Build > Targets... > Dateien bearbeiten...: die Namen mit verborgenen Werten, Wert hinzufügen..., Wert ändern..., Wert zeigen und Wert entfernen (vorher gefragt, Nein ist die Vorgabe); der Kasten ist da, wenn das Modul Werte hat oder ein `${LOCAL_NAME}` enthält. Kein zweiter Wizard und kein neues Fenster. Die KI-Werkzeuge des Frameworks sehen weiter nur die Namen. Tests in `tests/test_modules_env.py`: die drei Teile des Befehls, kein Wert in einer Liste, die verdeckte Abfrage, kein `--value`, die Frage vor dem Entfernen, Hinzufügen, Ändern, Zeigen und Entfernen im Kasten, die Ablehnung eines Namens, der kein lokaler Name ist, und die Parität des Befehls mit seinem Mausweg. Kein Befehl entfernt die Datei eines Moduls, das von Hand gelöscht wurde (es gibt keinen Befehl, der ein Modul löscht); `module local remove TARGET` tut es.
- `2026-11-22 12:00 UTC` · `v3.4.0` **Der Modul-Wizard nimmt die Werte, die nur zu deinem Computer gehören, aus einem Modul und legt sie in deiner eigenen Datei ab** ([Design](docs/DESIGN_DE.md#wissensbasis-und-deep-ingest)): Wenn ein Modul gemacht wird (der Wizard, `llm-cli module create`, `create_target_module`, Dittos Modul), werden die Setup-Befehle und die Quantisierungslogik mit den Regeln durchsucht, die das Framework schon hat: ein Pfad auf einem Netzlaufwerk oder einem externen Datenträger, ein Windows-Pfad, eine interne Domain, die Schlüsseldatei von `ssh -i` und jedes Secret der Mustertabelle, auch die, die nur ihre Stelle verrät (`--password X`, `sshpass -p`, `DB_PASSWORD=...`, ein Passwort auf der Standardeingabe). Jeder Wert wird im Modul zu `${LOCAL_PATH_1}`, `${LOCAL_SSH_KEY_1}`, `${LOCAL_HOST_1}`, `${LOCAL_PASSWORD_1}` oder `${LOCAL_SECRET_1}` und geht nach `modules_env/<target>.env` deines Zustandsordners (Modus 0600); derselbe Wert behält einen Namen, ein benutzter Name wird nie vergeben, und ein längerer Pfad ist ein eigener Wert. Ein Wert in einfachen Anführungszeichen wird so geschrieben, dass die Variable trotzdem ausgewertet wird (`'dev:'"${LOCAL_PASSWORD_1}"''`); ein Skript mit den ersetzten Werten gibt aus, was das Original ausgab (mit bash getestet). Der Befehl, die letzte Meldung des Wizards und das Ergebnis des Werkzeugs nennen jede Variable und was sie ist, nie einen Wert. Die Datei wird zuletzt geschrieben, ein abgelehntes Modul hinterlässt also keine, und die Werte erreichen nie die Daten, aus denen die Vorlagen gefüllt werden. Was die Datei nicht halten kann, bleibt, wo es ist, damit der Export dort anhält (ein privater Schlüsselblock über mehrere Zeilen); die Flags und die Paketliste werden nicht geändert (sie lehnen `${...}` ab). Ein so gemachtes Modul hat also nichts mehr in seinen Dateien, wo die Export-Prüfung anhielte. Tests: `tests/test_private_values.py` (28: jede Art gefunden und ersetzt, der Bericht ohne Wert, nur die Shell-Felder, Namen behalten und nie wiederverwendet, die Bash-Probe, der Generator mit seiner Datei und einem Ordner ohne jeden Wert, keine Datei nach einer Ablehnung, die Export-Prüfung findet nichts). Noch nicht gebaut: ein Befehl und ein Fenster, um die Werte zu sehen und zu ändern, und das Entfernen der Datei, wenn ihr Modul gelöscht wird (ROADMAP).
- `2026-11-21 21:30 UTC` · `v3.4.0` **Ein Modul kann Werte, die nur zu diesem Computer gehören, in einer eigenen Datei halten, und ein Build gibt sie an die Stufen, ohne einen Wert ins Modul oder ins Image zu schreiben** ([Design](docs/DESIGN_DE.md#wissensbasis-und-deep-ingest)): Die Datei `modules_env/<target>.env` in deinem Zustandsordner (Modus 0600, nie in einem Modulordner, `modules_env/` in der `.gitignore`) enthält Zeilen `LOCAL_NAME=Wert` (`orchestrator/Core/modules_env.py`: Namen, einzeilige Werte, ein atomares privates Schreiben, die eigene Kopie eines Builds). Jeder Build-Container (der Build, der Importance-Matrix-Job und das Tuning) bekommt die Kopie schreibgeschützt unter `/build-cache/local`, benannt durch `LOCAL_ENV_FILE` (wie die Probe des Boards übergeben wird); der Stage-Runner liest sie Zeile für Zeile, ohne etwas auszuwerten, überspringt eine Zeile, die kein `LOCAL_NAME=Wert` ist, und einen Namen außerhalb von `LOCAL_[A-Z][A-Z0-9_]*`, und exportiert die Variablen an die Stage-Module; eine geänderte Datei ist eine Eingabe der Stufen (nur ihr Digest geht in deren ein), und eine fehlende Datei hält den Build mit dem Grund an. Ein Modul enthält in seinen Setup-Befehlen oder der Quantisierungslogik `${LOCAL_SDK_DIR}`, nie den Wert. Ein Wert wird nicht in den Text des Moduls gemischt, weil das Modul in die Image-Schichten kopiert wird, die zwischengespeichert und exportiert werden können. Das Log des Builds nennt die Variablen, nie einen Wert. Die Skripte der Laufzeit-Schicht haben sich geändert, ihr Manifest und die ausgelieferte Historie haben also den neuen Digest. Tests: `tests/test_modules_env.py` (die Datei, ihre Regeln, das Einhängen im Build und im Importance-Matrix-Container und keins ohne Werte, der Runner mit einem Wert voller Anführungszeichen, `$(...)` und Backticks, die nichts auswertet). Noch nicht gebaut: der Wizard, der einen gefundenen privaten Wert in die Datei verschiebt, und ein Befehl und ein Fenster, um die Werte zu sehen und zu ändern (ROADMAP).
- `2026-11-20 14:10 UTC` · `v3.4.0` **Daten, die nur zu diesem Computer gehören, kommen nicht mehr in ein Paket: Der Export hält an, mit einem Ersetzungsvorschlag** ([CLI](docs/CLI_Usage_DE.md#zoo-export), [Features](docs/Features_DE.md#export-für-die-community), [Design](docs/DESIGN_DE.md#community-rezepte-und-pakete)): Eine Messung pflanzte 19 lokale Daten in ein Modul, so wie der Modul-Wizard eins macht, und 15 überstanden den Paket-Scrub. Jetzt werden Seriennummer, Machine-ID, UUID und Hostname-Zeile einer Probe und ein known_hosts-Eintrag ohne Nachfrage ersetzt, und was privat ist, aber in einem Skript oder einer Datei steht, hält den Export eines Targets, Rezepts oder Blocks an: ein Pfad auf einem Netzlaufwerk oder einem externen Datenträger, ein Windows-Laufwerks- oder Freigabepfad, eine interne Domain (`nas.lan`, `git.firma.internal`), eine Zeile einer SSH-Konfiguration und die Schlüsseldatei von `ssh -i`. Der Fehler nennt jede Stelle mit einem Ersetzungsvorschlag, einem Beispiel wie `/path/to/example`, `host.example.com` oder `~/.ssh/id_example`, und nie das Original (auch eine KI liest Fehler; die Person bekommt die Originale im Terminal und im Dialog). Die Person nimmt die Vorschläge an (`zoo export --accept-proposals`, das Häkchen „Die vorgeschlagenen Ersetzungen annehmen“) oder bearbeitet die Zeilen; es gibt keine Option, die ein privates Original behält, und das Werkzeug `export_pack` einer KI hat auch keine. `zoo verify` und die Prüfung des Community-Repositorys wenden dieselbe Regel an, so dass ein Paket, das den Export besteht, die Prüfung besteht. Was die Form nicht verrät (ein Ordner unter `/opt`, `/srv` oder `/data`, ein Name in einem Kommentar), wird nicht geraten; das ist die lokale Ebene des Wizards (ROADMAP). Gecrawlte Seiten in einem Wissenspaket sind fremder öffentlicher Text und werden nicht geprüft. Von den Tests gefunden und behoben: Die ersten Vorschläge `<serial>` und `<host>` waren Syntaxfehler in einem Build-Skript (jetzt `serial-removed`, `host-removed`), und ein Pfad mit Leerzeichen (`C:\\Program Files`) wurde für einen privaten gehalten. Tests: `tests/test_export_review.py` (13 private Formen gefunden und nach ihrem Vorschlag weg, 5 sichere ersetzt, 21 harmlose Texte unberührt, keine Überlappung, nur die Standardbibliothek, lineare Zeit) und fünf Export-Tests in `tests/test_zoo.py` (Halt mit Vorschlägen und ohne Original in der Meldung, Annehmen, sichere Daten, die Prüfung eines Pakets, keine Prüfung von Wissen).
- `2026-11-20 11:20 UTC` · `v3.4.0` **Secrets, die nur ihre Stelle verrät, werden jetzt auch geschwärzt: Passwörter und Tokens in den Flags eines Befehls, in Konfiguration ohne Anführungszeichen und auf der Standardeingabe** ([Design](docs/DESIGN_DE.md#ditto-die-lokale-laufzeit-und-die-llm-schicht)): Eine erste Messung schickte 24 solche Proben durch die Schwärzung, den Datenschutz-Filter für Cloud-Anbieter und den Paket-Scrub; von 15 ersten Proben kamen 12 durch, während alle 19 Schlüsselformate der Mustertabelle in jedem Zusammenhang verschwanden (76 von 76). Fünfzehn Regeln in der einen Tabelle (`orchestrator/security/secret_patterns.py`), nur für die Schwärzung zur Laufzeit, der Scan des Repositorys meldet also nichts Neues: `--password`, `--token`, `--passphrase` und ähnliche, `sshpass -p`, `mysql -pSECRET`, `curl -u user:pass`, ein `.netrc`-Passwort, `SSHPASS=`, `PGPASSWORD=` und `MYSQL_PWD=`, `password:` in YAML, Properties und JSON (auch ein kurzes und eines in einer Zeichenkette), ein Token oder Schlüssel in YAML mit 12 Zeichen und einer Ziffer oder einem Großbuchstaben, `chpasswd`, `echo ... | sudo -S`, `wpa_passphrase` und `psk=`, `openssl -passin pass:` und das Passwort-Flag der Anmeldung an einer Container-Registry. Ein Verweis (`$VAR`, `<Platzhalter>`), ein Flag und Wörter wie `required` oder `null` bleiben, `max_token: 1024` auch, und ein Wert, den eine frühere Regel schon ersetzt hat, behält deren Markierung. Von den Tests gefunden und an der Wurzel behoben: Die erste Fassung zweier Regeln las für jedes `curl` oder `mysql` bis zum Zeilenende (8 Sekunden bei einer Zeile von 220 KB, jetzt auf 200 Zeichen begrenzt), und die erste Fassung der Schlüsselregel überschrieb das `AIza-REDACTED` der Google-Regel und hatte eine Prüfung auf Großbuchstabe oder Ziffer, die das Flag für Groß- und Kleinschreibung abschaltete. Tests: `tests/test_secret_by_place.py` (24 Secrets an ihren Stellen durch die Schwärzung, den Filter und den Paket-Scrub; 24 harmlose Texte unverändert; der Scan des Repositorys meldet keine davon; die Zeit bleibt linear) und eine Probe je Regel in `tests/test_secret_scan.py`. Noch nicht gebaut: die Platzhalter, die ein Secret dort zurückgeben, wo die Person hinsieht, und die privaten Daten im Paket-Export (beide auf der Roadmap).
- `2026-11-18 22:44 UTC` · `v3.4.0` **Der Speicher der Wissensbasis wird nach 1 Sekunde ohne Nutzung freigegeben, und ein zweiter Prozess wartet bis zu 2 Sekunden** ([Features](docs/Features_DE.md#wissensbasis-rag), [Design](docs/DESIGN_DE.md#wissensbasis-und-deep-ingest)): Die Zahlen waren 30 Sekunden Leerlauf und 5 Sekunden Warten, ein zweiter Prozess (die GUI, die CLI oder ein MCP-Server), der innerhalb von 30 Sekunden nach der letzten Nutzung des ersten fragte, wurde also mit „in use by another framework process“ abgewiesen, obwohl der erste nur im Leerlauf war. Die Prüfung fand keinen Grund dafür außer dem alten Speicher, der in 3 bis 19 Sekunden öffnete; Qdrant Edge öffnet in Hundertsteln einer Sekunde (mit der echten Engine gemessen: 22 ms bei 1 000 Auszügen, 63 ms bei 20 000, Schließen 5 bis 17 ms, `optimize()` unter 1 ms). Das Warten bleibt länger als die Leerlaufzeit, ein Prozess, der fragt, während der andere im Leerlauf ist, bekommt den Speicher also immer; er wird nur abgewiesen, wenn der andere ohne eine Pause von einer Sekunde benutzt wird, und die Meldung nennt die Leerlaufzeit. Ein Prozess nach dem anderen, die Sperrdatei und der klare Fehler bleiben. Tests: `tests/test_rag.py` (die beiden Werte und ihre Beziehung, der Fehlertext und ein zweiter Manager, der den Speicher durch Warten bekommt, während der erste im Leerlauf ist; mit zu kurzem Warten scheitert dieser Test mit dem Fehler, den ein Benutzer sähe).
- `2026-11-18 19:25 UTC` · `v3.4.0` **Linux schreibt auf, was der Installer installiert hat, und `scripts/uninstall.sh` entfernt genau das** ([README](README_DE.md#installation), [Design](docs/DESIGN_DE.md#installer-plattformen-und-abhängigkeiten)): Bisher wusste nur Windows, was sein Installer installiert hatte, und Linux hatte keinen Uninstaller. `install.sh` merkt sich jetzt jedes Paket, das es installiert, und schreibt sie in `install-manifest.json` im Installationsordner, einen Eintrag je Bauteil (Python, 7-Zip, Docker, Podman, rsync, git und GNU tar) mit der Paketverwaltung als Art (apt, dnf, zypper, pacman, apk): **nur ein Paket, das vor dem Aufruf nicht installiert war und danach installiert ist**, ein Paket, das vorher da war, wird also nie aufgeschrieben, auch nicht neben einem, das fehlte. Es schreibt auch, wenn der Lauf mit einem Fehler endet. `sudo ./scripts/uninstall.sh` (oder `--dry-run` ohne Root) zeigt die Einträge und fragt: was nur das Framework nutzt einmal, jedes Paket einzeln mit einer Warnung und Nein als Antwort. Ein Paket wird nur mit dem Werkzeug entfernt, das **ablehnt, wenn ein anderes Paket es braucht** (`dpkg -r`, `rpm -e`, `pacman -R`, und bei apk werden zuerst die Rückwärts-Abhängigkeiten gelesen), nie mit `apt-get remove`, `dnf remove` oder `apk del`, die die abhängigen Pakete mit entfernen; eine Ablehnung sagt, warum und wie es von Hand geht. Pakete, die nur als Abhängigkeit kamen, bleiben (das Skript nennt `apt autoremove` als eigene Entscheidung der Person). Der Installationsordner, der Starter, die Gruppe `llmcf`, der Menüeintrag und der Ordner der Person werden noch nicht entfernt; das Skript nennt sie, und die Roadmap hat eine Zeile dafür. Tests: `tests/test_install_manifest_linux.py` (Bash mit Attrappen für die Paketwerkzeuge), `tests/test_uninstall_packages.py`.
- `2026-11-18 16:33 UTC` · `v3.4.0` **Die Installer behalten eine Container-Engine, die schon antwortet, statt Podman daneben zu installieren** ([README](README_DE.md#installation), [Features](docs/Features_DE.md#podman-statt-docker), [Design](docs/DESIGN_DE.md#installer-plattformen-und-abhängigkeiten)): Bisher richtete `install.sh` rootless Podman ein, auch wo ein Docker-Dienst oder Docker Desktop funktionierte, und `install.bat` richtete Podman neben Docker Desktop ein. Jetzt fragen beide zuerst die Engine, so, wie das Framework selbst fragt (`docker --context default version`, unter Linux als die Person und innerhalb von 20 Sekunden): Eine Engine, die antwortet, bleibt, dafür wird nichts installiert, nichts ins Install-Manifest geschrieben (der Uninstaller rührt sie also nie an), und der Installer sagt, welche Engine er gefunden hat. Podman behält seinen eigenen Weg (Sub-IDs und der Dienst der Person), `--engine=podman` oder `--engine=docker` schaltet die Regel ab, und `--rootful` behält seine Bedeutung. Ein behaltener Docker-Dienst hinter der Gruppe `docker` wird mit dem, was das heißt, benannt und in keiner Weise geändert. Unter Windows bekommt ein `docker`, das installiert ist, aber nicht antwortet (Docker Desktop läuft nicht), den Hinweis, es zu starten, und kein Podman daneben; wo Podman da ist, wird seine Maschine wie bisher gestartet. Der Probelauf und die Offline-Prüfung folgen derselben Regel. Ein falsches `docker` in einer echten pwsh fand, dass `Select-Object -First 1` docker vorzeitig beendet und seinen Exit-Code unsicher lässt; die Ausgabe wird deshalb ganz gelesen. Tests: `tests/test_install_engine_kept.py`.
- `2026-11-18 16:20 UTC` · `v3.4.0` **SearXNG lässt sich auf den festgelegten Stand des Frameworks bringen: `ditto web setup --update`** ([CLI](docs/CLI_Usage_DE.md#ditto-web), [Features](docs/Features_DE.md#dittos-websuche), [Design](docs/DESIGN_DE.md#installer-plattformen-und-abhängigkeiten)): Die Suchmaschine im eigenen Python-Ordner ist auf einen Commit von SearXNG festgelegt, und bisher hieß ein neuer fester Stand, sie von Hand neu zu installieren. `llm-cli ditto web setup --update` (und **Aktualisieren...** im Fenster) vergleicht den im Ordner vermerkten Commit mit dem festgelegten, sagt, was sich ändert (beide Commits und einen Link auf das, was dazwischen geändert wurde), und fragt, mit Nein als Vorgabe. Es holt die neue Kopie in einen neuen Ordner neben der alten, startet sie einmal auf einem freien Port, um zu sehen, dass sie antwortet, und stellt erst dann den Vermerk auf sie um und entfernt die alte; ein Schritt, der scheitert, entfernt die neue Kopie und lässt die alte, wie sie war, die Suchmaschine funktioniert also weiter. Dafür liegt jeder Stand jetzt in einem eigenen Ordner `stands/<die ersten 12 Zeichen seines Commits>`, und `installed.json` nennt den, der gilt (eine virtuelle Umgebung lässt sich nicht verschieben, ein neuer Stand wird also nie an seinen Platz umbenannt); eine frühere Installation funktioniert, wie sie ist, und wird mit ihrem ersten Update umgezogen. Der Container-Weg zieht das Image neu, und der Container wird bei der nächsten Suche daraus neu angelegt. Die Einstellungsdatei und das Geheimnis bleiben, ein neueres SearXNG, als das Framework festlegt, wird nie von selbst aus dem Netz geholt, und der Offline-Modus lehnt den Befehl ab. Tests: `tests/test_searxng_native.py` (die Stände und das Update, mit jedem scheiternden Schritt), `test_searxng_engine.py`, `test_web_search_cli_gui.py`.
- `2026-11-18 16:40 UTC` · `v3.4.0` **Die Git-Hooks des Secret-Scans sind in jeder Claude-Code-Sitzung an** ([CONTRIBUTING](CONTRIBUTING_DE.md#6-secret-scan-und-git-hooks)): Die Hooks, die einen Commit oder Push mit einem Zugangsdatum aufhalten, wirken erst, wenn `core.hooksPath` gesetzt ist, was ein frischer Klon nicht hat, und eine Cloud-Sitzung startet in einem. Ein SessionStart-Hook (`.claude/hooks/session-start.sh`, eingetragen in `.claude/settings.json`) setzt es jetzt bei jedem Start, Fortsetzen, Leeren und Verdichten, leise, wenn es schon gesetzt ist, und installiert nichts. Der Grund: Testwerte in der Form eines Schlüssels (eine Schlüssel-Kopfzeile und erfundene Token-Formate, in den Tests der Websuche) kamen auf den öffentlichen Zweig `gate`, weil die Hooks dort aus waren; der Secret-Scan der CI hat sie gefunden, nichts davon war echt, und die Historie von `gate` wurde umgeschrieben, um sie zu entfernen. Tests: `tests/test_session_start_hook.py` (mit einem echten Commit, der abgelehnt wird).
- `2026-11-18 14:20 UTC` · `v3.4.0` **Der Installer schreibt auf, was er selbst installiert hat, und der Uninstaller entfernt genau das** ([README](README_DE.md#installation), [Design](docs/DESIGN_DE.md#tests-ci-und-die-windows-fallen)): Bisher kannte der Windows-Uninstaller nur die Installationsordner. `install.bat` schreibt jetzt `install-manifest.json` in den Ordner der Installation (in der Form, die rag4ll benutzt) für die Programme, die er mit winget installiert hat: Python, 7-Zip, Podman oder Docker Desktop, **nur wenn sie fehlten** (der Installer installiert „if not exist“). Ein Python oder 7-Zip, das schon da war, wird nie aufgeschrieben und so nie entfernt, weil andere Programme es brauchen können. Das Framework schreibt die Suchmaschine, die es einrichtet, in das eigene Manifest der Person und nimmt sie heraus, wenn sie entfernt wird. `scripts\Uninstall-LLM-Cross-Compiler-Framework.bat` ruft `orchestrator.Core.uninstall_components` auf, bevor es etwas entfernt: Es listet, was der Installer installiert hat, fragt einmal für das, was nur das Framework nutzt, und fragt für jedes System-Programm einzeln, mit Warnung und mit Nein als Antwort; `--dry-run` zeigt nur. Ein Manifest, das es nicht lesen kann, wird nie überschrieben, und nichts außerhalb dessen, was das Manifest nennt, wird entfernt. Der PowerShell-Teil von `install.bat` wird in der CI mit dem Parser von PowerShell und den Fehlern von PSScriptAnalyzer geprüft (`scripts/Check-PowerShell.ps1`). Tests: `tests/test_install_manifest.py`, `test_install_bat_manifest.py` (mit einem echten `pwsh`).
- `2026-11-18 12:10 UTC` · `v3.4.0` **Der Installer bietet die Suchmaschine für Dittos Websuche an, in seinem Ditto-Schritt** ([README](README_DE.md#installation), [Features](docs/Features_DE.md#dittos-websuche), [Design](docs/DESIGN_DE.md#wissensbasis-und-deep-ingest)): `install.sh` und `install.bat` nehmen `--searxng=ask|own|container|skip` (`LCF_SEARXNG` für einen unbeaufsichtigten Lauf). Die Vorgabe `ask` sagt, was die Suchmaschine installiert (etwa 200 MB in einem eigenen Ordner, kein Docker, keine Administratorrechte, sie läuft nur während einer Suche), und fragt, mit Nein als Vorgabe; ohne Terminal richtet sie nichts ein und sagt, wie man es später tut. Ein Ja führt `llm-cli ditto web setup --way own --yes` als die Person aus, nie als root; `container` ist nur für den, der Docker oder Podman will. Gefragt wird nie mit `--ditto=skip`, offline, im Container-Build des Frameworks oder für root, und ein Fehler hält die Installation nie an. Tests: `tests/test_runtime_mode.py`.
- `2026-11-18 10:30 UTC` · `v3.4.0` **Ditto und KI-Apps können die Websuche fragen: das optionale Werkzeug `web_search`** ([Features](docs/Features_DE.md#dittos-websuche), [CLI](docs/CLI_Usage_DE.md#ditto-web), [Design](docs/DESIGN_DE.md#wissensbasis-und-deep-ingest)): verborgen, bis du es aktivierst, und du beantwortest jede Suche mit den genauen Wörtern, die diesen Rechner verlassen (nach dem Datenschutzfilter, ohne Platzhalter darin), und wohin sie gehen; eine Frage mit einem Pfad dieses Rechners oder einem Geheimnis wird abgelehnt, bevor sie gezeigt wird, und nirgendwohin geschickt. Es liefert Adressen, Titel und kurze Texte von Fremden mit ihrer Herkunft (Hersteller, Repository, Forum, sonstige), nie eine Seite, als fremder Text markiert. Die Wege, die Anbieter und die Adresse sind deine Einstellungen, und keine Eingabe ändert sie. Höchstens 60 am Tag, keine Dauerfreigabe. Der Werkzeugkatalog hat jetzt 17 optionale Werkzeuge; die 40 Kernwerkzeuge bleiben unverändert. Tests: `tests/test_web_search_tool.py`, `test_tool_catalogue.py`.
- `2026-11-17 15:40 UTC` · `v3.4.0` **Die Suchmaschine für die Websuche ist deine Wahl: ein eigener Python-Ordner ohne Docker oder ein Container, und sie startet nur für eine Suche** ([CLI](docs/CLI_Usage_DE.md#ditto-web), [Features](docs/Features_DE.md#dittos-websuche), [Design](docs/DESIGN_DE.md#wissensbasis-und-deep-ingest)): `llm-cli ditto web setup` (und **Einrichten...** im Fenster) sagt jetzt, was installiert wird (rund 200 MB, mit deinen eigenen Rechten, kein Docker, keine Administratorrechte, kein WSL), wie es läuft und wie man es entfernt, und fragt, mit Nein als Vorgabe; `--yes` ist für Skripte. Der Standardweg installiert den festen Commit von SearXNG in einen eigenen Python-Ordner (er funktioniert auf Linux, macOS und Windows: `.github/workflows/searxng-native.yml` beweist es auf allen dreien; unter Windows beantwortet eine Ersatzdatei `pwd.py` das Linux-Modul, das SearXNG importiert, und das Archiv wird ohne vier Webserver-Vorlagen entpackt, die Windows nicht speichern kann); `--way container` ist das Opt-in dessen, der Docker oder Podman will. SearXNG startet für eine Suche (der erste Start wartet, bis es antwortet) und endet gleich nach der letzten Suche, die es brauchte; eines, das du selbst gestartet hast, wird nie beendet, und der Container wird nicht mehr von der Engine neu gestartet. `--remove` nimmt es wieder weg; die neue Einstellung `web_search_engine` (allein deine) hält den Weg fest. Tests: `tests/test_searxng_engine.py`, `test_searxng_native.py`, `test_searxng_setup.py`, `test_web_search.py`, `test_web_search_cli_gui.py`.
- `2026-11-15 22:20 UTC` · `v3.4.0` **Dittos Websuche: der Befehl und das Fenster, mit einer Suchmaschine, die für dich eingerichtet wird** ([CLI](docs/CLI_Usage_DE.md#ditto-web), [Features](docs/Features_DE.md#dittos-websuche), [Design](docs/DESIGN_DE.md#wissensbasis-und-deep-ingest)): `llm-cli ditto web` (und **Ditto > Websuche...**) sucht mit jedem Weg, den du eingeschaltet hast, zusammen und vereint: eine Suchmaschine auf diesem Rechner, Such-APIs mit deinen eigenen Schlüsseln (Tavily, Exa, Bright Data, Serper, SearchApi, Brave Search) und die HTML-Ergebnisse einer Suchseite. Ein Treffer ist eine Adresse, ein Titel und ein kurzer Text, nie eine Seite, und sagt, ob er von einem Hersteller, einem Repository, einem Forum oder sonst woher kommt. Die Frage geht durch den Datenschutzfilter (eine Anfrage mit einem Pfad oder einem Geheimnis wird abgelehnt), die robots.txt einer Website wird beachtet, der Offline-Modus erreicht nur eine Suchmaschine auf diesem Rechner oder in deinem Netz, und ein Weg, der scheitert, wird genannt, während die anderen antworten. `ditto web setup` kopiert die fertige SearXNG-Einstellungsdatei aus dem Repository (`configs/searxng/settings.yml`; nichts zu bearbeiten), erzeugt einmal ein Geheimnis für diesen Rechner und startet SearXNG mit Docker oder Podman nur auf diesem Rechner. Die Auswahl (`web_search_ways`, `web_search_apis`, `web_search_url`, `web_search_brightdata_zone`) ist allein deine; Schlüssel bleiben im Secrets-Speicher. Noch nicht: das Tool für Ditto und der Installer-Schritt. Tests: `tests/test_web_search.py`, `test_searxng_setup.py`, `test_web_search_cli_gui.py`.
- `2026-11-15 13:40 UTC` · `v3.4.0` **Die Testsuite warnt, wenn ein Test den Rechner verändern würde, auf dem er läuft** ([CONTRIBUTING](CONTRIBUTING_DE.md), [Design](docs/DESIGN_DE.md#tests-ci-und-die-windows-fallen)): `tests/host_guard.py` setzt eine Prüfung vor jedes Programm, das ein Test startet; ein echter Paketmanager, der installiert, entfernt oder aktualisiert, ein echter Dienstbefehl (`systemctl start`, `service ... restart`) oder ein Daemon wie `sshd` gibt eine `HostChangeWarning` aus, die den Test und den Befehl nennt und sagt, einen Stub auf den eigenen `PATH` des Tests zu legen. Der Test scheitert nie und der Befehl wird nie angehalten (warnen, nie abbrechen); ein Programm in einem temporären Ordner des Laufs gilt als Stub. Tests: `tests/test_host_guard.py`.
- `2026-11-15 09:10 UTC` · `v3.4.0` **Eine Seite, die ein Crawl ausgelassen hat, kommt als Link zurück, mit dem, was du tun kannst** ([Features](docs/Features_DE.md#nicht-crawlbare-seiten-bleiben-privat)): Das Ergebnis eines Crawls (`get_job_status`, `llm-cli`-Crawls, das Deep-Ingest-Fenster) listet jede übersprungene Seite mit Adresse und Grund und fügt jetzt einen Satz hinzu: Es wird nichts abgerufen oder umgangen; öffne die Adresse selbst, speichere sie als PDF oder HTML und füge die Datei als private Seite hinzu (`llm-cli knowledge add-private`). Ausgelassen wird nichts gesagt, wenn nichts ausgelassen wurde. Test: `tests/test_crawl_tool.py`.
- `2026-11-14 22:55 UTC` · `v3.4.0` **Nicht crawlbare Seiten bleiben privat** ([CLI](docs/CLI_Usage_DE.md#knowledge-add-private-und-knowledge-remove-private), [Features](docs/Features_DE.md#nicht-crawlbare-seiten-bleiben-privat), [Design](docs/DESIGN_DE.md#wissensbasis-und-deep-ingest)): Eine Seite, die der Crawler nicht abrufen darf, bekommst du als Link; speichere sie als PDF oder als HTML und füge die Datei mit `llm-cli knowledge add-private DATEI [--source ADRESSE]` oder per Drag & Drop in **Tools > Wissensquellen...** hinzu (Schaltfläche **Gespeicherte Seite hinzufügen...**, **Private Seite entfernen...**, Filter **Private Seiten**). Sie wird als private Seite gespeichert: in jeder Liste als privat markiert (Art und Vertrauen `private`, Bezeichnung `private:...`), von einem Crawl nie überschrieben, nie in ein Wissenspaket, einen Export, das Community- oder das globale Wissens-Wiki aufgenommen, nie von Dittos Archiv gelernt; eine Funktion, `shareable`, wird von jedem Weg nach draußen gefragt. Ein Snapshot behält sie, zählt sie in seinem Kopf und warnt beim Export. Dein eigenes KI-Modell, lokal oder in der Cloud, darf sie lesen. `llm-cli knowledge remove-private QUELLE [--yes]` entfernt eine und berührt deine Datei nie. Tests: `tests/test_private_pages.py`, `test_private_pages_cli.py`, `test_private_pages_gui.py`.
- `2026-11-14 20:03 UTC` · `v3.4.0` **Knerons Chips für Dittos Archiv, von seiner eigenen SoC-Seite** ([Features](docs/Features_DE.md#dittos-archiv), [Design](docs/DESIGN_DE.md#ditto-die-lokale-laufzeit-und-die-llm-schicht)): die KL520, KL530, KL630, KL720 und KL730, die Knerons SoC-Seite nennt, und seine Seiten `www.kneron.com` und `doc.kneron.com`, die der Maintainer als Knerons eigene bestätigt hat.
- `2026-11-14 19:24 UTC` · `v3.4.0` **Mehr Hersteller für Dittos Archiv, mit den Chips, die ihre Seiten nennen** ([Features](docs/Features_DE.md#dittos-archiv), [Design](docs/DESIGN_DE.md#ditto-die-lokale-laufzeit-und-die-llm-schicht)): `configs/archive_sources.yml` führt jetzt auch Qualcomm (Hexagon, Dragonwing), Intel (Core Ultra NPU), NXP (Neutron), Google Coral, Kneron, DeepX, MemryX, Amlogic und SpacemiT, und jedes Orange-Pi-Modell seiner Hardware-Seite mit seinen Chips (Rockchip RK3588, RK3566 und weitere, CIX CD8180, Allwinner A733 und T527, Ky X1, Sophgo BM1688, Ascend 310, H-Serie); eine Seite von einem von ihnen, die eine Suche der Wissensbasis liefert, lehrt das Archiv, dass die eigene Seite des Herstellers für diese Chips existiert. Der Satz eines Eintrags darf jetzt 600 Zeichen lang sein (vorher 400), weil ein Hersteller etwa zwanzig Chips nennt.
- `2026-11-13 22:45 UTC` · `v3.4.0` **Dittos Archiv: was Ditto aus Tool-Ergebnissen gelernt hat, mit seiner Grundlage, einer Stufe und Rückgängig** ([CLI](docs/CLI_Usage_DE.md#ditto-archive), [Features](docs/Features_DE.md#dittos-archiv), [Design](docs/DESIGN_DE.md#ditto-die-lokale-laufzeit-und-die-llm-schicht)): `llm-cli ditto archive` und **Ditto > Dittos Archiv ...** listen, suchen, bestätigen, nehmen zurück, löschen und machen rückgängig die Einträge eines durchsuchbaren Archivs, das in einer eigenen Collection im Speicher der Wissensbasis liegt; Ditto und KI-Apps lesen es über das neue Argument `scope` von `search_knowledge` (`knowledge`, `archive` oder `both`), sodass der Katalog bei seinen 40 gelisteten Tools bleibt. Jeder erfolgreiche Tool-Aufruf jedes Aufrufers kann es lehren: ein gebautes Modell, dessen Funktionstest bestanden wurde (nur Target, Board, Format und Quantisierung, die das Target nennt, machen einen Eintrag), und eine Seite der Website eines gelisteten Herstellers (Radxa, Rockchip, Orange Pi, CIX, Hailo, Axelera AI, SunFounder, NVIDIA, AMD, Apple, Banana Pi, je mit den Chips, die ihre Seiten nennen, in `configs/archive_sources.yml`). Ein Eintrag ist ein schlichter Satz aus typisierten Feldern, nie kopierter Text; alles mit einer Adresse, einer E-Mail-Adresse, einem Pfad oder einem Secret wird verworfen. Ein neuerer Eintrag ersetzt den älteren mit demselben Schlüssel; ein Text, den du bestätigt hast, bleibt als Kopie, die Rückgängig zurücktauscht. Ditto bestätigt einen Eintrag nur mit 3, 5 oder 7 unabhängigen Quellen (verschiedene Domains) nach deiner Einstellung `ditto_archive_security` (Vorgabe mittel; nur du änderst sie); dieselbe Aussage über Domains hinweg zu vergleichen steht noch aus.
- `2026-11-13 06:30 UTC` · `v3.4.0` **Cloud-Caching auf die Art des Anbieters: Claudes Cache-Punkte, eine Einstellung für die Lebensdauer und eine weiche Kostengrenze** ([CLI](docs/CLI_Usage_DE.md#ditto-context), [Funktionen](docs/Features_DE.md#das-kontextfenster-das-zählen-und-die-verdichtung), [Design](docs/DESIGN_DE.md#ditto-die-lokale-laufzeit-und-die-llm-schicht)): Dittos Anfragen an Claude tragen zwei Cache-Punkte dort, wo Anthropics Anleitung zum Prompt-Caching sie setzt (der Systemtext, der den stabilen Anfang aus Tools und System abschließt, und der automatische Punkt auf dem neuesten Block des Gesprächs), beide mit derselben Lebensdauer; über OpenRouter bekommt ein Modell `anthropic/...` dasselbe, jeder andere Upstream nichts zusätzlich; OpenAI und Google cachen von selbst, lokale Engines bekommen nichts. Die Tools bleiben sortiert und der Systemtext enthält keinen Zeitstempel, so bleibt der Anfang über die Turns Byte für Byte gleich. `ai_cache_ttl` ist als Vorgabe 5 Minuten oder 1 Stunde; `ai_cache_cost_limit` (Vorgabe 1,00 USD) ist eine weiche Obergrenze für die geschätzten Cache-Schreibvorgänge eines Gesprächs, bepreist aus einer festgehaltenen Tabelle mit ihren Quellen: Wird sie überschritten, kommen ein Hinweis und eine Konsolenzeile, einmal, und das Caching geht weiter. Die Cache-Zahlen jeder Antwort werden aus den eigenen Nutzungsfeldern jedes Anbieters gelesen (mit Anthropics 1-Stunden-Anteil und OpenRouters geschriebenen Token), als Tat-Zeile in der Ditto-Konsole und von `ditto ask` gezeigt, je Gespräch aufsummiert und von `llm-cli ditto context` (`ditto context cache --ttl --cost-limit`), dem neuen Kasten Cloud-Cache unter Einstellungen > Sprachmodell > Kontextfenster und `get_status` (nur lesend) gezeigt. `llmcf config set ai_cache_ttl` und `ai_cache_cost_limit` sind neue Schlüssel. Das eigene `cache_ttl` einer Anfrage folgt jetzt der Einstellung statt fest 5 Minuten.
- `2026-11-13 03:39 UTC` · `v3.4.0` **Die Werkzeuge der Laufzeit-Schicht aus dem Preload des Builds, auf einem Rechner, der nie ein Netz hatte** ([CLI](docs/CLI_Usage_DE.md#build-preload), [Funktionen](docs/Features_DE.md#aufrufe-wiederholungen-und-ersatzkette), [Design](docs/DESIGN_DE.md#build-pipeline-und-target-module)): Ein Offline-Build auf einem Rechner ohne das statische busybox und setpriv der Laufzeit-Schicht wurde verweigert, mit drei Wegen, die alle einmal das Netz brauchen. Jetzt trägt das Preload des Builds auch, was der Weg `build` braucht, wenn dieser Rechner weder die Werkzeuge noch ihre Quellen hat, auch wenn das Build-Container-Image schon hier ist: `preload.sh` und `preload.ps1` holen das Basis-Image des Builders über den Digest, den llmcf festlegt (mit seinen Dokumenten, jeder Blob geprüft), die Tarballs von util-linux, busybox und libcap-ng über ihr festgelegtes sha256 und die Distributionspakete des Builders, gegen die signierten Listen geprüft, und brauchen dort weder llmcf noch eine Container-Engine. `llm-cli build preload take` (und Ein Preload aufnehmen... in der GUI) prüft all das gegen die Festlegungen dieser Installation, nie gegen die eigenen Angaben des Archivs, lehnt eine manipulierte oder fehlende Datei ab und bewahrt den Rest in `build-preload/runtime-toolbox/` auf; der nächste Offline-Build lädt die geprüfte Basis, baut beide Werkzeuge im Builder-Image mit dem Netz `none` und trägt sie wie immer ein, und die Prüfung der Schicht besteht. Das Dockerfile des Builders nimmt seine Basis und die Pakete des Preloads als Build-Argumente. Das Preload eines Builds bringt jetzt auch die installierten Pakete mit, die apt zusammen mit einem Paket aus derselben Quelle aktualisiert (xz-utils nahm in debian:13-slim liblzma5 mit, und ohne dessen .deb schlug der Build fehl).
- `2026-11-12 16:02 UTC` · `v3.4.0` **Dittos echtes Kontextfenster je Modell, gezählte Token, ein Budget je Turn und eine Verdichtung, die sich rückgängig machen lässt** ([CLI](docs/CLI_Usage_DE.md#ditto-context), [Funktionen](docs/Features_DE.md#das-kontextfenster-das-zählen-und-die-verdichtung), [Design](docs/DESIGN_DE.md#ditto-die-lokale-laufzeit-und-die-llm-schicht)): jeder Chat-Turn passt jetzt ins echte Kontextfenster des Modells, mit dem Ditto spricht. Das Fenster kommt aus einer Funktion mit genannter Quelle: Dittos lokaler Server startet mit dem Kontext, den sein gemessener Speicher lässt (`-c`), und `/props` bestätigt ihn; gefragt werden die Models-API von Claude (`max_input_tokens`), die Modelllisten von OpenRouter (`context_length`) und vLLM (`max_model_len`), das geladene Modell von Ollama (`/api/ps`), LM Studio und llama.cpp-Server, eine Antwort 24 Stunden gemerkt; sonst eine Tabelle im Repository mit Quelle und Datum (die Modelle von Claude), sonst eine vorsichtige Vorgabe von 32768 Token (das Fenster, für das Dittos Chat mit seinen Tools gebaut ist), oder deine Einstellung `ai_context_window`. Token werden je Modellfamilie mit Verhältnissen geschätzt, die an den Tokenizern von llama.cpp gemessen wurden (`scripts/measure_token_ratio.py`), und von der eigenen Nutzung jeder Antwort kalibriert; nahe am Fenster wird die genaue Zahl gefragt, wo sie kostenlos ist (`/apply-template` und `/tokenize` des lokalen llama.cpp-Servers, `count_tokens` von Claude). Ausdrückliche Regeln entscheiden jeden Turn: Platz für die Antwort (die Anfrage verlangt nicht mehr), eine Reserve, Systemtext, Tools und Frage (eine Frage, die nicht passt, wird mit den Zahlen abgelehnt), Auszüge und Verlauf; über 75 % bleiben die neuesten Turns Wort für Wort, und die älteren werden zu einer Notiz aus Entscheidungen, offenen Aufgaben und Fakten zusammengefasst. Innerhalb eines Turns wird vor jeder Folgeanfrage der Tool-Schleife neu gezählt: ein Tool-Ergebnis, das zu groß für das Fenster ist, wird auf seinen Anteil gekürzt, mit einer Markierung, wie der Rest zu bekommen ist, dann werden ältere Ergebnisse des Turns zu kurzen Notizen, während die letzten ganz bleiben, jedes in der Konsole gesagt. Das Original bleibt in der Gesprächsdatei: Ditto > Erweitert > Kontextfenster... (Einstellungen > Sprachmodell > Kontextfenster) und `llm-cli ditto context` zeigen das Fenster, seine Quelle, das Zählen und die Verdichtungen, `ditto context original` das Original, `ditto context undo` holt es zurück; was verdichtet oder gekürzt wurde, ist eine Zeile von Ditto in der Ditto-Konsole. `chat_context_limit` ist jetzt standardmäßig 0 (automatisch) und bleibt, wenn gesetzt, deine Obergrenze. KI-Apps lesen das Fenster, nur lesend, in `get_status`.
- `2026-11-12 09:44 UTC` · `v3.4.0` **Herstellerdateien und Toolchains, die nicht weitergegeben werden dürfen: unter deiner eigenen Annahme der Lizenz geholt** ([CLI](docs/CLI_Usage_DE.md#vendor), [Modul-Entwicklerhandbuch](docs/Module_Developer_Guide_DE.md#39-von-ditto-vorgeschlagene-werte-ein-formular-je-wert-herstellerdateien-unter-ihrer-lizenz), [Design](docs/DESIGN_DE.md#targets-hardware-und-vorlagen)): Die `vendor_files` eines Formats nennen jetzt neben der Download-Seite des Herstellers und der Adresse der Lizenz den sha256 und die Größe der Datei, wenn der Hersteller sie veröffentlicht, wo das Build-Image sie bekommt (`dest`, `executable`), ob die Adresse die öffentliche Datei selbst ist (`direct`) und einen Lizenztext, den das Target mitbringt (`licence_file`). `llm-cli vendor fetch TARGET NAME` und **Build > Targets... > Herstellerdateien...** zeigen den ganzen Lizenztext; nur dein eigenes Ja nimmt ihn an (ein Häkchen und **Annehmen** oder ein getipptes Ja; keine Option überspringt es, ein Lauf ohne Terminal lehnt ab, eine KI nimmt nie an), aufgezeichnet mit Kanal, Konto, Zeit und dem sha256 des Texts. Die heruntergeladene Datei (`vendor add`, **Datei angeben...**) wird nach ihrem sha256 geprüft (eine Abweichung wird abgelehnt, und nichts bleibt; ohne veröffentlichten sha256 bestätigst du den der Datei) und in deinem eigenen Herstellerspeicher aufbewahrt, nie in einem Modul, Pack, Paket, Preload oder Bundle; eine direkte, gepinnte Datei lädt das Framework nach deinem Ja. Ein Build legt jede Datei mit einem `dest` aus dem Speicher in sein Image, erneut geprüft, und hält vor dem Bauen an, mit dem Holen als nächstem Schritt, solange eine fehlt; der Preload des Builds führt solche Dateien als nicht mitgenommen. `get_target_capabilities` gibt KIs die Fakten (`vendor_files`), kein Werkzeug nimmt an oder holt.
- `2026-11-12 09:44 UTC` · `v3.4.0` **Ditto schlägt die Werte eines Target-Formats aus der Probe und der Dokumentation des Herstellers vor, und der Assistent fragt sie als Formular je Wert ab** ([CLI](docs/CLI_Usage_DE.md#module-propose-values), [Funktionen](docs/Features_DE.md#hardware-probe-und-neue-targets), [Modul-Entwicklerhandbuch](docs/Module_Developer_Guide_DE.md#39-von-ditto-vorgeschlagene-werte-ein-formular-je-wert-herstellerdateien-unter-ihrer-lizenz), [Design](docs/DESIGN_DE.md#targets-hardware-und-vorlagen)): Für ein Board mit eigenem Beschleuniger schlägt Ditto die Variablen der allgemeinen Vorlage Wert für Wert aus der Hardware-Probe und den Auszügen der gecrawlten Herstellerdokumentation vor, jeden mit Grund, Quelle (der Adresse der Seite, einem Schlüssel der Probe oder der Vorlage) und Sicherheit; das Framework lässt einen Wert ohne eine solche Quelle leer und nennt ihn als Lücke, verwirft einen Pfad, den die Vorlage nicht hat, lehnt einen gefährlichen Befehl ab und prüft jeden Wert, sodass das Ergebnis ein Entwurf ist, den du vervollständigst. Die KI-Analyse des Assistenten schlägt sie vor, wenn die Probe einen Beschleuniger nennt, **Ditto: Werte vorschlagen** fragt erneut, `llm-cli module generate-ai` gibt sie aus (und nimmt sie nur vollständig und auf dein Ja; `--formats-out DATEI`), `llm-cli module propose-values PROBE [--out DATEI] [--json]` gibt sie als Daten, und die Reparatur-Analyse eines solchen Moduls schlägt aus dem Log des gescheiterten Builds geänderte Werte vor, vor einem Diff der Dateien. Die Flags-Seite des Assistenten und der Bearbeitungsschritt zeigen die Formate als Formular aus dem Schema (ein Reiter je Format, der Hilfetext, Pflichtfelder, der Grund einer scheiternden Prüfung unter seinem Feld, Dittos Vorschlag daneben, **YAML (erweitert)** für den Text); am Terminal fragt `module create|edit --ask-values` jeden Wert ab, `--set FORMAT.PFAD=WERT` setzt einen, und `llm-cli module fields --json` listet die Felder. Getestet mit einem Ersatzmodell auf der Provider-Schicht; noch kein anderes Format als GGUF wurde auf seiner Hardware gebaut.
- `2026-11-12 04:56 UTC` · `v3.4.0` **Ein portables Modell-Archiv für einen Computer ohne Netz** ([CLI](docs/CLI_Usage_DE.md#models), [Funktionen](docs/Features_DE.md#ein-modell-archiv-für-einen-computer-ohne-netz), [Design](docs/DESIGN_DE.md#hugging-face)): `llm-cli models archive write OWNER/NAME --to DATEI` (oder Modell-Archiv schreiben… im Fenster Modell-Archive… des Reiters Modelle) schreibt ein Hugging-Face-Modell in seinem genauen Commit in eine `.llmcfmodel`-Datei (`llmcf-model/1`): die Dateien, die ein Build davon bereitstellt (Gewichte, `config.json`, `generation_config.json`, die Tokenizer-Dateien, das Chat-Template, die Modellkarte; keine ONNX-, GGUF- oder versteckten Dateien), Lizenz und Gating des Modells und seiner Basismodelle, ein sha256 je Datei und einer über das Ganze, signiert mit dem eigenen Schlüssel mit einem eigenen Zweck-Präfix, geschrieben über eine `.part`-Datei. `llm-cli models archive take DATEI` (oder Modell-Archiv einlesen…) prüft es in Quarantäne, bevor irgendetwas es benutzt (der sha256 der Datei mit `--sha256`, der Aufbau des Zips, das Manifest, die Pflicht-Signatur, mit `--from` der Schlüssel des schreibenden Computers, der sha256 jeder Datei), und liest es erst nach deinem Ja zu seiner Lizenz ein, im Terminal oder im Fenster; von einer gescheiterten Prüfung bleibt nichts. Ein Build nennt das Modell als `OWNER/NAME@COMMIT` (oder mit dem neuen `build start --revision COMMIT`) und hängt die Dateien des Archivs in seine Sandbox ohne Netz ein, ohne jede Anfrage an Hugging Face, offline wie online; die Modellliste des Offline-Modus, der Reiter Modelle (Art `archive`) und `models archive list|delete` zeigen und entfernen sie. Ein Archiv wird nie hochgeladen, und kein KI-Werkzeug erreicht es. Das Preload des Builds ist als Werkzeugpaket festgehalten: keine zweite Struktur. Mit einem echten Modell getestet: ein Archiv von 272,6 MB eines Chat-Modells mit 135M Parametern online geschrieben, auf einer zweiten Installation im Offline-Modus eingelesen und aus den Dateien des Archivs in einem Prozess ohne Netz nach F16-GGUF konvertiert.
- `2026-11-12 01:00 UTC` · `v3.4.0` **Ein nur als Datei veröffentlichtes Hersteller-Image als Quell-Image** ([CLI](docs/CLI_Usage_DE.md#build-source-image), [Modul-Entwicklerhandbuch](docs/Module_Developer_Guide_DE.md#38-die-allgemeine-vorlage-formate-als-variablen), [Design](docs/DESIGN_DE.md#installer-plattformen-und-abhängigkeiten)): Die `source_images` eines Targets können ein Image, das sein Hersteller nur als Datei zum Herunterladen veröffentlicht (ein Archiv aus `docker save`, alt oder im OCI-Layout, das Docker ab Version 25 schreibt, oder ein Archiv im OCI-Image-Layout, auch gzip-komprimiert), mit `archive:` über den sha256 der Datei nennen (optional mit dem Digest der Image-Konfiguration und dem Namen der Datei) statt über einen Registry-Digest; nie über einen Pfad. Du gibst die Datei mit `llm-cli build source-image take DATEI --target TARGET` an, mit **Aus einer Image-Datei nehmen...** in **Build > Build-Container-Images...** (neben **Quell-Images**, der Liste der Quell-Images eines Targets und ihrer Dateien in deinem Cache) oder mit `--image-file DATEI` des Preload-Skripts des Builds (`-ImageFile` in PowerShell). Der Image-Leser prüft den sha256 der Datei, bevor irgendetwas darin gelesen wird, wählt das Image der Plattform (eine Datei ohne eines wird abgelehnt, mit dem, was sie hat; zwei brauchen den Digest der Konfiguration), prüft jedes Dokument und jede Schicht gegen ihren Digest und jede Schicht gegen die `diff_ids` der Konfiguration (gzip-komprimierte und unkomprimierte Schichten; zstd wird abgelehnt) und liest die Schichten dann mit demselben Code wie die eines Registry-Images: von oben nach unten, Whiteouts beachtet, nur genannte reguläre Dateien genommen, jede gegen ihren sha256, ein Pfad mit `..`, ein Link oder eine Gerätedatei abgelehnt. Nichts wird entpackt, in die Container-Engine geladen oder ausgeführt, und die Datei wird nicht aufbewahrt. Offline nennt der Plan eine fehlende Image-Datei als Quelle mit diesem Schritt; ein Build mit Netz ohne ihre Dateien hält vor allem Langsamen an. Außerdem behoben: Die Datei-Knöpfe von Build-Container-Images (**Ein Preload aufnehmen...**, **Aus Datei importieren...**, **In Datei exportieren...**) taten beim Klicken nichts.
- `2026-11-11 20:17 UTC` · `v3.4.0` **Die Distributionspakete des Build-Images im Preload des Builds** ([CLI](docs/CLI_Usage_DE.md#build-preload), [Funktionen](docs/Features_DE.md#aufrufe-wiederholungen-und-ersatzkette), [Design](docs/DESIGN_DE.md#installer-plattformen-und-abhängigkeiten)): ein Offline-Build, dessen Image Pakete mit apt installiert, braucht keinen Paketspiegel mehr. Die Preload-Skripte des Builds (`llm-cli build preload write`, der Dialog eines Offline-Starts, **Build > Build-Container-Images...**) holen jetzt auch die Pakete, die jede Stufe des Dockerfiles des Targets installiert, gelesen aus seinen `apt-get install`-Zeilen für die Architektur dieses Rechners (`orchestrator/Core/image_packages.py`; eine Zeile, die es nicht sicher lesen kann, etwa ein `case` oder eine unbekannte Variable, wird genannt, nie geraten), mit ihren Abhängigkeiten gegen das aufgelöst, was das Basis-Image der Stufe schon hat (seine os-release und sein dpkg-Status, aus den Schichten des Images gelesen, ohne es auszuführen, auf diesem Rechner oder aus dem Image, das das Preload holt), gegen die signierte `Release` und die Paketlisten der Distribution mit den über ihren Fingerabdruck festgelegten Archivschlüsseln geprüft, im Ordner `packages/` des Board-Preloads im Preload des Builds (`scripts/deb_preload.py` reist jetzt in den Skripten mit). `build preload take` prüft diesen Ordner, wie ein Board-Preload geprüft wird, und noch einmal mit `gpgv` gegen einen Schlüsselbund nur mit den festgelegten Schlüsseln, wenn dieser Rechner es hat; eine geänderte Liste oder `.deb` wird abgelehnt. Ein Offline-Build legt die Pakete dann als Datei-Repository in seinen Build-Kontext (`Signed-By` auf die festgelegten Schlüssel, nie `trusted=yes`), und die Dockerfiles von ARM64 und Rockchip nehmen es mit dem neuen Quell-Argument `APT_PRELOAD`: Die eigenen Quellen des Images werden beiseitegelegt, apt prüft jede Signatur, Liste und jedes Paket noch einmal, und danach bekommt das Image seine Quellen zurück. Echt ausprobiert: das Preload von ARM64 aus dem geschriebenen Skript (139 Pakete), übernommen, und die apt-Schritte beider Stufen mit `--network none` über BuildKit und den alten Builder gebaut; eine geänderte `.deb` im Build-Kontext lehnte apt ab. Die Dockerfiles der Vorlage haben dieselben Schritte, sodass auch jedes vom Modul-Assistenten erzeugte Target abgedeckt ist: Sie wählen die Cross-Compiler nun in einfachen Tests, die der Leser auswertet (dieselbe Wahl wie ihr früheres `case`, für jede Build-Architektur und jedes Triplet geprüft).
- `2026-11-11 18:44 UTC` · `v3.4.0` **Systempakete auf einem Board, aus seinem eigenen Netz oder einem Board-Preload** ([CLI](docs/CLI_Usage_DE.md#device-package), [Funktionen](docs/Features_DE.md#laufzeit-auf-dem-board-selbst-gebautes-llamacpp), [Design](docs/DESIGN_DE.md#deployment-auf-boards)): llmcf-install hat eine typisierte Root-Aktion `install_package`: Sie installiert Pakete der Distribution des Boards nur, wenn eine signierte Liste sie nennt (die Root-Aktion `install_package` eines Bündels, aus dem neuen Feld `system_packages` eines Bausteins gemacht und vor den Konten und Units ausgeführt; ohne Bündel nur den Uhrhalter `fake-hwclock`), über apt und dpkg, ohne Rückfragen, ohne die empfohlenen Pakete und ohne je eines zu entfernen (eine andere Paketverwaltung wird genannt, und nichts läuft). Zuerst kommt der Plan, dann das Ja der Person in `llm-cli device package install` oder in *Pakete des Boards...* im Boards-Fenster; jede Installation kommt ins Audit-Log, in den Paket-Eintrag des Boards und in das eigene Log von llmcf-install auf dem Board; eine KI liest nur die Fakten und einen Vorschlag in `list_devices`. In der Regel die eigenen Quellen des Boards; im Enterprise-Modus nur, wenn jede Quelle im eigenen Netz liegt (der interne Spiegel). Ohne Netz schreibt `llm-cli device package preload write` `preload.sh`/`preload.ps1` (darin `scripts/deb_preload.py`, nur die Standardbibliothek), die genau diese Pakete mit ihren Abhängigkeiten für Distribution, Release und Architektur des Boards holen, gegen das signierte `Release` und die Paketlisten der Distribution geprüft, mit per Fingerabdruck festgelegten Archivschlüsseln (eine eigene RSA-OpenPGP-Prüfung, so braucht Windows kein gpg); `preload take` prüft das Archiv und kopiert es per SSH (oder übernimmt eines, das per USB kam, `--on-board`), und llmcf-install prüft jedes `Release.gpg` erneut mit dem `gpgv` des Boards gegen dessen eigenen Archiv-Schlüsselbund, jede Liste und jedes `.deb`, bevor apt genau diese Dateien ohne Quelle installiert. Ein Board ohne funktionierende Uhr und ohne Zeithalter bekommt `fake-hwclock` vorgeschlagen (`device clock`, *Uhr des Boards...*). Die Root-Bereitschaft des Boards schreibt die sudo-Regel mit der neuen Aktion neu. Echt ausprobiert in Debian-12-Containern: `fake-hwclock` mit Netz, dann ohne Netz aus einem echten Preload (dazu `curl` mit 15 Abhängigkeiten aus dem Release und seiner Security-Suite aus der Liste eines signierten Bündels), und eine geänderte Liste, ein geändertes `.deb` und ein geändertes `Release` verweigert.
- `2026-11-11 14:14 UTC` · `v3.4.0` **Einen Befehl im Fenster zulassen: Ausführen..., die Frage und ihre Ausgabe in der Ditto-Konsole** ([Funktionen](docs/Features_DE.md#nächste-schritte-und-die-menüleiste), [Design](docs/DESIGN_DE.md#gui-und-der-weg-der-person)): ein nächster Schritt, den das Framework ausführen darf (ein Befehl des Frameworks, der kein Terminal braucht und nicht mehr tut, als seine Frage sagt), bekommt **Ausführen...** in den Zeilen nächster Schritte unter einer Meldung oder einem Fehler und unter Aufzeichnungen im Chat, die ihre Schritte nennen. Er fragt „`llmcf ...` zulassen? Was er tut. Warum jetzt.“ mit **Nein** als Vorgabe; Nein, Enter, Escape und Schließen führen nichts aus. **Ja** führt genau den Befehl des Katalogs in einem Arbeits-Thread aus; seine geschwärzte Ausgabe läuft in die Frage und in die Ditto-Konsole („Von dir zugelassen“, Filter „Befehle, die du zugelassen hast“), **Abbrechen** stoppt ihn, und am Ende steht der Exit-Status. Ein Passwort oder Schlüssel wird in einem verdeckten Feld erfragt, sofort geleert, nur über die Standardeingabe übergeben und in jeder Ausgabe durch `[verborgen]` ersetzt; ein geänderter Vorschlag wird abgelehnt; jede Entscheidung steht im Aktivitätsprotokoll. Ein löschender Schritt führt zu seiner eigenen Löschliste, und ein Schritt, der ein Terminal braucht, öffnet seinen Ort. Keine KI kann die Frage beantworten.
- `2026-11-11 13:51 UTC` · `v3.4.0` **Die Ditto-Konsole neben dem Chat: was Ditto und KI-Apps tippen und tun, live** ([CLI](docs/CLI_Usage_DE.md#ditto-console), [Funktionen](docs/Features_DE.md#die-ditto-konsole), [Design](docs/DESIGN_DE.md#gui-und-der-weg-der-person)): ein zweiter Bereich des Hauptfensters neben dem Chat zeigt in der Reihenfolge, was Ditto und externe KI-Apps tippen (Dittos Antworten, die Antworten einer App, festgehaltene Gründe, Werkzeug-Notizen) und tun (jeden Tool-Aufruf mit seinen Argumenten und wie er endete: gestartet, erledigt, fehlgeschlagen, eine Frage gestellt, bestätigt oder nicht, abgelehnt mit seinem Grund; die Aktivitätszeilen dessen, was eine KI geändert, gestartet und beendet hat), jede Zeile mit ihrer Zeit und ihrer Quelle. Sie liest den Chat-Feed und das Audit-Log, die es schon gibt, schreibt nie hinein, bereinigt Secrets, Argumente mit Schlüsselmaterial und den Home-Ordner und zeigt nie die Ausgabe eines Tools. **Ansicht > Ditto-Konsole** (Umschalt+F9) und der Knopf **Konsole** der Werkzeugleiste blenden sie ein und aus (beim ersten Start ausgeblendet); die Linie zwischen Chat und Konsole ändert per Ziehen beider Größe, und Größen und Sichtbarkeit stehen in `gui_state.json`. **Zeigen:** nach Quelle, **Suchen:**, **Mitlaufen anhalten**, **Ansicht leeren** (nur die Ansicht) und **Kopieren**; ein Schwall von Aufrufen kommt von einem Lese-Thread in Stapeln in einen Ringpuffer von 2.000 Zeilen. `llm-cli ditto console` druckt dieselben Zeilen (`--follow`, `--source`, `--search`, `--limit`, `--json`).
- `2026-11-11 10:00 UTC` · `v3.4.0` **Starten ohne Terminal: ein Eintrag im Anwendungsmenü unter Linux, eine Windows-Verknüpfung ohne Konsolenfenster und ein Absturzdialog** ([CLI](docs/CLI_Usage_DE.md#launcher), [Funktionen](docs/Features_DE.md#nächste-schritte-und-die-menüleiste), [Design](docs/DESIGN_DE.md#gui-und-der-weg-der-person)): Unter Linux schreibt der Installer jeder Person ihren eigenen Desktop-Eintrag (`~/.local/share/applications/llm-cross-compiler-framework.desktop`, `Terminal=false`, das Python der Installation und `orchestrator/main.py` über absolute Pfade, keine Shell, kein `PATH`, keine aktivierte Umgebung; `TryExec` blendet ihn aus, sobald die Installation weg ist), in jeder Art von Lauf und auch für eine zweite Person, nie mit `--headless`; ein Start der GUI schreibt einen Eintrag neu, der nicht mehr zu dieser Installation passt, legt aber nie einen an, den die Person entfernt hat, und eine gleichnamige Datei, die nicht vom Framework stammt, wird nie angefasst. Unter Windows kommt die Verknüpfung ins Startmenü aller Konten und, nach einer Frage, die Enter mit Ja beantwortet (`--no-desktop-shortcut`, `LCF_DESKTOP_SHORTCUT=0`), auf den öffentlichen Desktop; beide starten `pythonw.exe` statt einer Batch-Datei mit Konsole (`start_framework.bat` bleibt zur Fehlersuche), und der Deinstaller entfernt auch die Verknüpfungen im Startmenü. Ohne Konsole ersetzt die GUI fehlende Standardströme durch das Null-Gerät und startet Konsolenprogramme ohne Konsolenfenster. Ein Fehler, den niemand abgefangen hat, zeigt einen Absturzdialog zur Zeit (eine kurze, schlichte Meldung, Log-Ordner öffnen, Details kopieren mit Traceback, Version, Python und System ohne Geheimnisse und Home-Ordner, Schließen) und wird nach `gui.log` im Log-Ordner geloggt; ein Absturz, bevor es Qt gibt, landet dort in einer `crash-<Zeit>.txt` und unter Windows ohne Konsole in einem nativen Meldungsfenster. `llm-cli launcher status|install|remove` und Datei > Einstellungen…, Update, „Starteintrag“ zeigen, reparieren und entfernen den Eintrag ohne Neuinstallation.
- `2026-11-11 09:07 UTC` · `v3.4.0` **Der Reiter Modelle listet jedes heruntergeladene Modell und jeden Build, und das Benchmark-Fenster misst sie** ([CLI](docs/CLI_Usage_DE.md#models), [Funktionen](docs/Features_DE.md#der-reiter-modelle-jedes-modell-und-jeder-build-in-einer-liste), [Design](docs/DESIGN_DE.md#gui-und-der-weg-der-person)): Der Reiter Modelle, bisher ein Platzhalter, ist eine Tabelle der Downloads, Dittos Modelle, der Kopien des Builders, der Eingaben früherer Builds, der aufbewahrten F16-Zwischenstufen und der fertigen Builds, mit Format, Quantisierungstyp (aus dem Kopf einer GGUF-Datei gelesen), Größe, Ort, Datum, Target und Board, den Boards, auf denen ein Build getestet wurde, seiner Tokenizer-Prüfung und dem neuesten Benchmark hier; ein Filter nach Art, ein Suchfeld und Aktualisieren; Ordner öffnen, Build-Info…, Ausrollen…, Benchmark… und Löschen…, das über das eigene Löschen jedes Dings mit der genauen Liste und „Nein“ als Vorgabe löscht (ein Build über den Artefakt-Speicher, den vorher nur die Anfrage einer KI erreichte, ein Download des Modellordners, eine F16-Zwischenstufe). Build > Benchmark… ersetzt das unfertige Benchmark-Fenster: llama-bench auf diesem Rechner (Dittos Modelle nativ, jedes andere Modell nur in der Docker-Sandbox) oder auf einem gekoppelten Board, die Threads, Abbrechen, die Ergebnisse als Tabelle und die aufbewahrten Läufe darunter. `llm-cli models list|delete|bench|bench-results` tun dasselbe auf der Kommandozeile; eine KI liest dieselben Zeilen weiter über `list_artifacts` und `list_local_files`.
- `2026-11-11 04:56 UTC` · `v3.4.0` **Ein Einstellungsfenster: Datei > Einstellungen… hält jede Einstellung** ([CLI](docs/CLI_Usage_DE.md#config-set), [Funktionen](docs/Features_DE.md#nächste-schritte-und-die-menüleiste), [Design](docs/DESIGN_DE.md#gui-und-der-weg-der-person)): Die Seiten des Fensters stehen jetzt in einer Liste links: Allgemein (die Sprache, English oder Deutsch, neben der deutschen Anrede, sofort angewandt), Ditto (die KI-Einstellungen, die Tool-Berechtigungen, die Ordner, die die KI nutzen darf), Sprachmodell (die lokale Laufzeit, die Anmeldung mit den Schlüsseln, die Geheimnisse, der Schlüsselspeicher), Update (nach Updates suchen, nur den getesteten Abhängigkeitsstand, Framework aktualisieren...), danach die Seiten, die es schon hatte. Die vorhandenen Fenster sind als Seiten dorthin verschoben, nicht kopiert, und die alten Einträge öffnen ihre Seite: Ditto > KI-Einstellungen..., Tool-Berechtigungen..., Ordner, die die KI nutzen darf..., Sicherheit > Geheimnisse..., Anmeldeübersicht..., Schlüsselspeicher..., OpenAI-API-Key festlegen... (die Anmeldung mit OpenAI ausgewählt) und Extras > Wartung > Framework aktualisieren.... Eine neue Sprache schaltet die Menüs, die Reitertitel, das Chat-Panel, Qts Knöpfe, das Einstellungsfenster und jedes danach geöffnete Fenster sofort um; die Inhalte der Reiter Builder, Deployment und Auto-Tuning folgen beim nächsten Start, wie die Seite sagt. `llmcf config set` nimmt jetzt auch `language`, `form_of_address` und Dittos KI-Einstellungen (`ai_provider`, `ai_model`, `ai_base_url`, `ai_anthropic_workspace_id`, `ai_effort`, `ai_security_level`, `ai_fallback_chain`, `offline_mode`, `enable_rag_knowledge`), geprüft nach denselben Regeln wie das Fenster; Schlüssel bleiben bei `llm-cli ditto login`.
- `2026-11-11 03:45 UTC` · `v3.4.0` **Große Modelle: Platte und Speicher zuerst geprüft, eine F16 je Modell, GGUF als Eingabe, Rezepte je Tensor gemessen, die Importance Matrix aus einer Datei oder von Hugging Face, der Tokenizer nach jedem Build geprüft** ([CLI](docs/CLI_Usage_DE.md#build-start), [Features](docs/Features_DE.md#große-modelle-zuerst-platte-und-speicher-eine-f16-gguf-als-eingabe-rezepte-je-tensor-der-tokenizer-geprüft), [Design](docs/DESIGN_DE.md#build-pipeline-und-target-module)): Vor einem Build zeigen `llm-cli build start`, `build preflight` und der Builder die Platte dieses Rechners und den Speicher der Umwandlung gegen das, was der Build braucht, und ein Teil, der nicht passt, ist deine Entscheidung (`--accept-resource-risk` oder dein Ja); ein quantisierter GGUF-Build wandelt einmal nach F16 um für seinen Importance-Matrix- und seinen Build-Job und bewahrt diese F16 je Modell, Commit und llama.cpp-Festlegung für den nächsten Build auf (Einstellung `keep_f16_intermediates`; `llm-cli build f16 list|delete`, Build > F16-Zwischenstufen…); eine GGUF-Datei wird in ihrem eigenen Typ durchgereicht oder mit `--allow-requantize` und einer Warnung neu quantisiert (gemessen: Q4_K_M aus einer Q8_0-Datei 0,0904 KL-Divergenz gegen 0,0855 aus der F16); `--tensor-type MUSTER=TYP` setzt die Typen je Tensor von llama-quantize, von der Speicherschätzung gezählt und von einem Rezept getragen (Format 3), und Auto-Tuning misst ein solches Rezept (`--candidate`, gemessen: Q4_K_M mit `ffn_down=q6_k` 0,0665 gegen 0,0855); `--imatrix-file PFAD|hf:besitzer/name/pfad` nutzt eine vorgegebene Importance Matrix, mit den Tensoren des Modells verglichen; jeder GGUF-Build endet mit einer Prüfung von Tokenizer und Chat-Template gegen seine Quelle, gezeigt und in `build_info.json` festgehalten. `start_build` und `start_tuning` der KI nehmen dieselben Optionen, `get_status` zählt die aufbewahrten F16-Dateien, und nur die Person löscht sie.
- `2026-11-10 21:23 UTC` · `v3.4.0` **2-Bit-Modelle erst nach bestandener Messung** ([CLI](docs/CLI_Usage_DE.md#ditto-models-list), [Features](docs/Features_DE.md#welches-modell), [Design](docs/DESIGN_DE.md#ditto-die-lokale-laufzeit-und-die-llm-schicht)): Die 2-Bit-Stufen (`small-q2`, `default-q2`, `large-iq2`) werden Ditto erst angeboten, wenn `ditto eval --measure` mit ihnen auf diesem Rechner bestanden hat. Bei 3 GiB RAM oder weniger nennt die Empfehlung das 2B-Modell mit 2 Bit jetzt nur als Kandidaten zum Prüfen, mit dem Befehl (oder „Erst prüfen...“ in Ditto > Lokale Modelle...) und den Alternativen; ein einfaches `ditto runtime start` lädt es nicht, ein Start per Namen bekommt einen Hinweis, und eine nicht bestandene Messung wird klar mit ihren Zahlen gesagt. Die 4B und 9B mit 2 Bit werden weiter nie empfohlen und nur per Namen geladen. Die CLI, beide Fenster, `get_status` (`recommended_tier_state` und die Zahlen) und der MCP-Prompt über diesen Rechner zeigen dieselbe Empfehlung; eine KI kann eine 2-Bit-Stufe nicht starten, bevor sie bestanden hat, und kein Werkzeug kann eine als bestanden markieren.
- `2026-11-10 21:23 UTC` · `v3.4.0` **Dittos lokales Modell wird auf deinem Rechner gemessen: mindestens 8 Tokens pro Sekunde und nah am Original** ([CLI](docs/CLI_Usage_DE.md#messung-auf-diesem-rechner), [Features](docs/Features_DE.md#startschwellen-auf-diesem-rechner), [Design](docs/DESIGN_DE.md#ditto-die-lokale-laufzeit-und-die-llm-schicht)): `llm-cli ditto eval --measure --tier STUFE` (und `--measure-only`, `--chunks`, `--ctx`, `--again`, `--download-reference`) und die Gruppe „Auf diesem Computer messen“ in Ditto > Bewertung... messen jede Stufe mit dem selbst gebauten llama.cpp dieses Rechners: die erzeugten Tokens pro Sekunde (llama-bench) und die KL-Divergenz von der Referenz der Stufe auf dem festen Bewertungstext (llama-perplexity mit dem einen Aufruf des Auto-Tunings, jetzt in `Core/tuning.perplexity_args`). Die Referenz ist das 16-Bit-Original der Stufe oder ihr Q8_0, wenn das Original nicht in drei Viertel des RAM passt; beide sind je Stufe im Katalog mit Größe und SHA256 festgelegt und werden erst nach deinem Ja geladen. Bestanden: mindestens 8 Tokens/s und eine KLD von höchstens 0,05; brauchbar bis 0,10; sonst nicht bestanden, mit den Zahlen gesagt. Das Ergebnis bleibt je Stufe mit einem Fingerabdruck dieses Rechners, der Modelldatei und des llama.cpp-Builds, wird also erst wieder gemessen, wenn sich davon etwas ändert; die vorübergehende Logits-Datei wird danach gelöscht, auch bei Abbrechen. Hier gemessen: das 2B-Modell mit 4 Bit 13,9 Tokens/s und KLD 0,030 (bestanden), mit 2 Bit 14,1 Tokens/s und KLD 0,338 (nicht bestanden).
- `2026-11-10 20:02 UTC` · `v3.4.0` **Auto-Tuning: die beste Quantisierung eines Modells für ein Board, gemessen** ([CLI](docs/CLI_Usage_DE.md#build-tune), [Features](docs/Features_DE.md#auto-tuning-die-beste-quantisierung-für-ein-board-gemessen), [Design](docs/DESIGN_DE.md#targets-hardware-und-vorlagen)): Der Reiter Auto-Tuning (nicht mehr „kommt bald“), `llm-cli build tune start|list|show|build` und die optionalen KI-Werkzeuge `start_tuning` und `get_tuning_report` messen, welcher GGUF-Typ, und ob mit Importance Matrix, die beste Qualität ergibt, die noch auf das Board passt. Ein Tuning-Lauf ist ein Build: Das Modell wird nach F16 konvertiert, jeder Kandidat (die Typen des Board-Profils, die laut Speicherschätzung passen, dazu jeder Typ, den du nennst; nichts wird verweigert) wird mit dem gepinnten llama.cpp des Build-Images quantisiert, wie ein Build es tut, und mit dem Original über die KL-Divergenz und die Top-1-Übereinstimmung auf einem neuen festen, gemeinfreien Bewertungstext auf Englisch und Deutsch verglichen (`data/evaluation`, nie der Kalibrierungstext), in der Build-Sandbox; die Logits der Referenz werden einmal aufgezeichnet, eine Q8_0-Referenz wird genommen, wenn das F16 nicht in den Speicher dieses Computers passt, und der Platz, den der Lauf braucht, wird geprüft und reserviert. Der Bericht empfiehlt die niedrigste KL-Divergenz unter den Typen, die passen (höchstens 0,10; eine Geschwindigkeit, die ein Board-Test gemessen hat, muss mindestens 8 Tokens pro Sekunde sein), und zeigt die gemessene Board-Geschwindigkeit, wenn es eine gibt; **Das Empfohlene bauen** oder `llm-cli build tune build` startet den normalen Build dieses Typs, der den Lauf in seiner `build_info.json` nennt. Den Tuning-Lauf einer KI beantwortest du jedes Mal; keine stehende Freigabe deckt einen.
- `2026-11-10 18:45 UTC` · `v3.4.0` **Der Speicher, den ein Modell auf dem Board braucht, geschätzt bevor der Build startet** ([CLI](docs/CLI_Usage_DE.md#build-start), [Funktionen](docs/Features_DE.md#targets-und-capabilities), [Design](docs/DESIGN_DE.md#targets-hardware-und-vorlagen)): Der Builder (eine Zeile unter der Quantisierung, aktualisiert, wenn Modell, Board oder Typ wechseln), `llm-cli build start` (vor dem Build ausgegeben), `llm-cli build preflight --model MODELL [--quantization TYP]` (auch als `memory_estimate` in `--json`) und die Startfrage der KI (ein Fakt und die Einschätzung des Boards) zeigen jetzt, wie viel Speicher das Modell im gewählten Typ auf dem Board braucht, gegen den Speicher des Boards (seine Probe, sonst der größte Speicher, mit dem das Board kommt), bevor etwas heruntergeladen wird. Die Gewichte werden Tensor für Tensor aus der `config.json` des Modells mit den eigenen Regeln von llama.cpp für jeden Typ geschätzt (Embeddings und Ausgabe in 6 oder 8 Bit, die Schichten mit mehr Bits der _M-Mischungen, der Ersatztyp einer Zeile, die der Block nicht teilt): Gegen veröffentlichte GGUF-Dateien von fünf Modellen von 135M bis 8B Parametern liegen sie innerhalb von 1 %; ohne die Form des Modells ist die Schätzung die gröbere aus der Parameterzahl und sagt das. Dazu kommen etwa ein Zehntel für die Puffer des Servers und der KV-Cache eines Kontexts von 2048 Token (q8_0 auf einem Board mit wenig Platz). Das Urteil nimmt die Schwellen der Warnung nach dem Build, sodass beide übereinstimmen: über dem Speicher läuft es nur mit Swap, wenn überhaupt; über drei Vierteln ist es knapp. Es ist eine Warnung, nie eine Ablehnung: Du entscheidest. Der Build hält die Schätzung in `build_info.json` neben der echten Dateigröße fest, und die Warnung nach dem Build zählt denselben KV-Cache. In der Startfrage der KI heißt ein Board, das nicht passt, jetzt „nur mit Swap, wenn überhaupt“ statt „läuft nicht“. Eine Tabelle der Bits je Gewicht dient der Schätzung und der Speicherplatzregel.
- `2026-11-10 16:45 UTC` · `v3.4.0` **Ein Board ohne Uhr bekommt die Zeit von deinem PC** ([CLI](docs/CLI_Usage_DE.md#device-clock), [Design](docs/DESIGN_DE.md#installer-plattformen-und-abhängigkeiten)): Bei jedem Kontakt mit einem Board (ein Deploy, eine Bundle-Installation, eine Prüfung, eine Probe) liest llmcf die Zeit des Boards über den Login, den es schon hat, mit seiner eigenen Uhr (RTC) und dem, was seine Zeit über einen Neustart behält. Weicht sie um mehr als eine Minute ab, stellt es sie von der Zeit dieses Rechners, nur mit deinem dauerhaften Ja für dieses Board (einmal gefragt, nachdem du es in der CLI oder der GUI gepairt hast; `llm-cli device settings GERÄT --clock-from-pc yes|no` oder die Einstellungen des Boards im Boards-Fenster ändern es; keine KI gibt es), als root nur über die neue typisierte Aktion `clock` von llmcf-install mit einem geprüften UTC-Zeitstempel und ihrer sudo-Regel (`sudo -n`), ins Audit-Log geschrieben; ohne das Ja nennt eine Warnung die Abweichung. llmcf-install schreibt die Zeit auch in eine funktionierende RTC und sichert sie für den nächsten Start (fake-hwclock oder die Uhrdatei von systemd-timesyncd), und nach dem Root-Apply eines Bundles auf einem Board ohne funktionierende Uhr richtet es ein, dass die Zeit einen Neustart überdauert. `llm-cli device clock GERÄT [--set]` und *Uhr des Boards...* im Boards-Fenster zeigen den Stand und stellen sie einmal von Hand. Die Root-Bereitschaft des Boards nimmt die Uhr-Aktion; eine sudo-Regel von davor wird dort ersetzt.
- `2026-11-10 16:44 UTC` · `v3.4.0` **Ein Offline-Build schreibt sein eigenes Preload für genau das, was ihm fehlt, und nimmt aus Images von Herstellern nur die genannten Dateien** ([CLI](docs/CLI_Usage_DE.md#build-preload), [Modul-Entwicklerhandbuch](docs/Module_Developer_Guide_DE.md#38-die-allgemeine-vorlage-formate-als-variablen), [Design](docs/DESIGN_DE.md#installer-plattformen-und-abhängigkeiten)): Ist im Offline-Modus das Build-Container-Image eines Targets nicht auf diesem Rechner und nennt sein Offline-Plan Quellen, die nicht lokal sind, schreiben `llm-cli build start` und Start Build im Builder `preload.sh` und `preload.ps1` für genau diese nach `llmcf-preload-scripts/build-TARGET/` im Zustandsordner der Person, sagen, was sie holen, und warten auf den Pfad des Archivs (eine Abfrage im Terminal, ein Dialog in der GUI, `--preload DATEI`; ohne Terminal hält der Lauf mit den Schritten an, Exit-Code 2). Die Skripte laufen auf jedem Rechner mit Python 3 und pip (git für llama.cpp) und schreiben ein Archiv im Format des Preloads des Installers, der Art `build`: die fehlenden Basis-Images, über die HTTP-API der Registry ohne Container-Engine gelesen (jeder Blob gegen seinen Digest geprüft) und als `docker save`-Archive geschrieben; llama.cpp beim gepinnten Commit als Git-Bundle; die Python-Pakete des Build-Images, wie das Target sie in `target.yml` `build_preload` erklärt (Rockchip und ARM64 tun es, der Modul-Generator schreibt es für ein erzeugtes Modul), als Wheels für Python und Plattform des Images geholt; die gepinnten Downloads des Dockerfiles; und die aus Quell-Images genommenen Dateien. Was es nicht tragen kann (apt-Pakete, andere Paketverwaltungen, ein über seinen Digest gepinntes Basis-Image), wird mit seinem eigenen Weg genannt. `llm-cli build preload take DATEI` (auch Build > Build-Container-Images... und das neue Feld `preload` von `start_build` für eine KI, als Verweis auf eine lokale Datei) prüft das Archiv zuerst (die Prüfungen des Installers, dann Art, Target, Plattform, ein auf diesem Rechner geschriebenes Rezept, jedes Image-Archiv, das genau sein Basis-Image nennt, llama.cpp über seinen Commit, jedes gepinnte sha256), lädt die Images, legt llama.cpp in den Quellspeicher und behält die Wheels und Dateien für jeden späteren Offline-Build, der sie in den Build-Kontext legt (`PIP_FIND_LINKS` und `PIP_NO_INDEX`, neu in den Target-Dockerfiles; keine Eingaben des Images). Die neue Vorlagen-Variable `source_images` nennt ein über seinen Digest gepinntes Image eines Herstellers oder der Community und die Dateien, die genommen werden (Pfad, sha256, Ziel, ob sie weitergegeben werden darf): Das Image wird nie ausgeführt, seine Schichten werden von oben nach unten mit beachteten Whiteouts gelesen, bis jede genannte Datei gefunden ist, jede Kopie wird gegen ihr sha256 geprüft und der Rest verworfen, und das Dockerfile der Vorlage kopiert sie in das eigene Image von llmcf; eine Datei, die nicht weitergegeben werden darf, bleibt bei der Person (ihr Cache und ihr eigenes Preload, mit `personal=yes` markiert). `install.sh` lehnt das Preload eines Builds ab und der Build das eines Installers. Hier nicht geprüft: ein echter Offline-Build aus einem echten Preload (getestet mit einer Registry im Speicher und künstlichen Schichten).
- `2026-11-10 15:30 UTC` · `v3.4.0` **Der Installer nennt eine falsche Uhr statt eines Proxys und stellt sie mit deinem Ja** ([Installation](README_DE.md#wenn-https-scheitert-eine-falsche-uhr), [Design](docs/DESIGN_DE.md#installer-plattformen-und-abhängigkeiten)): Scheitert die Prüfung des Paketindex von `install.sh` oder sein Laden von Dockers Signaturschlüssel am Zertifikat oder am TLS-Handshake (curls Exit-Codes 35, 60 und ähnliche, wgets 5), wird die Uhr mit dem `Date`-Header des Servers verglichen, noch einmal ohne Zertifikatsprüfung geholt und nur auf sein Datum gelesen. Eine Uhr, die um mehr als fünf Minuten falsch geht, wird mit beiden Zeiten und der Behebung genannt (`timedatectl set-ntp true`; auf einem Rechner, der auch Windows startet, `timedatectl set-local-rtc 1` oder Windows auf UTC), und am Terminal bietet der Installer an, sie zu stellen (`timedatectl set-ntp true`, danach eine weitere Prüfung), nur nach deinem Ja; erst eine richtige Uhr führt zum Hinweis auf einen Proxy. `install.bat` bekommt die HTTPS-Prüfung des Paketindex, die es nicht hatte, vor jeder Installation, mit derselben Diagnose und dem Zeitdienst von Windows (`w32tm /resync`) als Angebot. Offline wird nichts geprüft.
- `2026-11-10 15:30 UTC` · `v3.4.0` **Ein Rechner ganz ohne Netz installiert llmcf aus einem Preload** ([Installation](README_DE.md#ein-rechner-ganz-ohne-netz-das-preload), [Design](docs/DESIGN_DE.md#installer-plattformen-und-abhängigkeiten)): `preload.sh` und `preload.ps1` schreiben auf einem Rechner mit Netz `llmcf-preload-VERSION-ZIEL-pyX.Y.tar.gz` mit den Paketen des Locks für ein gewähltes Ziel (`--target`, `--python`, `--glibc`; die Marker des Locks für das Ziel ausgewertet; ein Wheel, wo es eins gibt, sonst das per Hash festgelegte Quellarchiv mit setuptools und wheel, um es offline zu bauen), uv, der Liste der Systempakete, die der Installer dort installieren würde, und `SHA256SUMS`, und geben das sha256 des Archivs aus (`scripts/preload_lock.py`, nur Standardbibliothek und pip). `install.sh --offline` ohne Preload schreibt `preload.sh` und `preload.ps1` für genau diesen Rechner nach `llmcf-preload-scripts/` (sie laufen ohne den Checkout), sagt, was sie holen, und wartet auf den Pfad des Archivs; `--preload DATEI` und `--preload-sha256 HEX` geben es vorab (`install.bat --preload=DATEI`, `LCF_PRELOAD`). Das Archiv wird abgelehnt bei einem Link, einem Pfad außerhalb seines Ordners, einer Datei, die nicht zu `SHA256SUMS` passt, oder einer Plattform, glibc, einem Python oder Lock, die nicht passen, bevor sich etwas ändert; die Pakete werden mit `pip --no-index` gegen die Hashes des Locks installiert. Offline versuchen die Installer nie das Netz und rufen weder Paketverwaltung noch winget auf: Ein fehlendes Python oder rsync hält mit den genannten Paketen an, eine fehlende Container-Engine oder ein fehlendes 7-Zip wird genannt, und die Installation geht weiter, und Dittos Laufzeit bleibt für später. Das eigene Preload des Builds gehört nicht dazu.
- `2026-11-10 15:30 UTC` · `v3.4.0` **Eine zweite Person am Rechner bekommt nur ihren eigenen Teil der Installation** ([Installation](README_DE.md#mehrere-personen-an-einem-rechner), [Design](docs/DESIGN_DE.md#installer-plattformen-und-abhängigkeiten)): Die Installer halten fest, wer installiert hat (`.lcf-installed-by`) und was (`.lcf-installed-state`: die Version und ein sha256 über die ausgelieferten Dateien). Startet ein anderes Konto `install.sh` und sind beide die seines Checkouts, wird nichts kopiert und keine `.venv` gebaut: Das Konto kommt in die Gruppe `llmcf` (angelegt, wenn sie fehlt), bekommt sein eigenes `~/.llm-framework` (nur für sich), und Container-Engine, Framework-Modus und Ditto werden für es eingerichtet; eine andere Version ist ein Update des gemeinsamen Teils, das die Ordner aller lässt. Sobald das Framework des Checkouts erklärt, dass es nichts in den Installationsordner schreibt (`INSTALL_READ_ONLY = True` in `orchestrator/__init__.py`), übergibt `install.sh` den gemeinsamen Teil an `root:llmcf` (lesbar und ausführbar für die Gruppe, für niemanden beschreibbar, nichts für andere; persönliche Dateien einer früheren Version behalten ihren Besitzer); bis dahin bekommt das installierende Konto den Ordner wie bisher. Unter Windows bekommt ein zweites Konto ebenfalls keine neue Kopie, und die Verknüpfung zieht auf den öffentlichen Desktop.
- `2026-11-10 14:28 UTC` · `v3.4.0` **Eine allgemeine Target-Vorlage: Die Ausgabeformate eines Moduls sind Variablen, und die Stufen der Vorlage rufen den angegebenen Konverter auf** ([Leitfaden für Modulentwickler](docs/Module_Developer_Guide_DE.md#38-die-allgemeine-vorlage-formate-als-variablen), [CLI](docs/CLI_Usage_DE.md#module-create), [Design](docs/DESIGN_DE.md#targets-hardware-und-vorlagen)): Ein Modul gibt jedes Format an, das es baut (seinen Konverter des Herstellers mit seinen Argumenten als Wörter und den Platzhaltern `{input}`, `{output}`, `{quant}` und ähnlichen, die Eingabeformate, die Endung der Ausgabe, die Quantisierungstypen, die Runtime-Bibliotheken mit Version, Pfad im Build-Image und der Angabe, ob sie weitergegeben werden dürfen, die Pfade auf dem Board, die `sdk:`-Anforderungen des Formats und die Herstellerdateien, die nicht weitergegeben werden dürfen); kein Code der Stufen wird von Hand getippt. Die Werte stehen in `target.yml` unter `template_variables:` und werden als Daten in die Config-Stufe geschrieben; die Convert-Stufe prüft die Eingabe gegen die angegebenen Eingabeformate und startet den Konverter mit seinen Argumenten als ein Array, und die Target-Stufe packt das Modell mit den Bibliotheken, die der Hersteller weiterzugeben erlaubt, und `RUNTIME.txt`, `MANIFEST.json` und `SHA256SUMS`, die jede Bibliothek nennen, die übrigen mit dem Ort, wo du sie mit deiner eigenen Lizenzzustimmung holst. GGUF mit llama.cpp ist das eingebaute Format der Vorlage und baut wie bisher; die Rockchip-Helfer werden nur kopiert, wenn ein Format sie nennt. Jeder Wert wird wie die übrigen Felder geprüft (die Shell-Sperrmuster, https-Adressen, schlichte Wörter), und die Ordnerprüfung lehnt einen Config-Block ab, der nicht dem entspricht, was `target.yml` angibt. Die Formate gibst du mit `llm-cli module create --formats DATEI`, dem Feld `formats` von `create_target_module` (in seiner Frage gezeigt) oder dem Feld **Ausgabeformate** auf der Flags-Seite des Assistenten an; der Bearbeitungsschritt zeigt die Variablen eines Moduls zuerst (`llm-cli module edit --variables DATEI`, in der GUI über den Dateien), und eine Reparatur darf aus geänderten Variablenwerten bestehen (`llm-cli module repair --variables DATEI`, `module_variables` von `propose_healing_fix`), die zu einem Diff der Dateien werden, den nur dein Speichern schreibt.
- `2026-11-10 13:12 UTC` · `v3.4.0` **Ein erzeugtes Modul wird durch seinen Build getestet und nach einem gescheiterten von Hand oder aus seinem Fehlerlog repariert** ([Leitfaden für Modulentwickler](docs/Module_Developer_Guide_DE.md#37-durch-einen-build-getestet-nach-einem-gescheiterten-repariert), [CLI](docs/CLI_Usage_DE.md#module-repair), [Design](docs/DESIGN_DE.md#targets-hardware-und-vorlagen)): Jedes Target, das nicht mitgeliefert ist (vom Modul-Assistenten, von `llm-cli module create`, von einer KI oder aus einem installierten Paket), hat einen Build-Test. Ein Build, dessen Target-Stufe bestanden hat, markiert es als getestet (die ID des Builds, das Datum, die Framework-Version); ein Build, der im Teil des Moduls gescheitert ist (sein Build-Image, seine Stage-Module), markiert es zur Nacharbeit, mit dem Fehler und den letzten 400 Zeilen des Logs des gescheiterten Builds (Geheimnisse geschwärzt), außer die Musterbibliothek führt den Fehlschlag auf den Computer zurück (volle Platte, Berechtigung der Container-Engine, Netz, Speicher). Der Zustand liegt in `.lcf-module-test.json` neben der `target.yml`, einem reservierten Namen, der nie in ein Paket oder den Digest des Targets kommt, sodass ein festgehaltenes Ergebnis das Build-Image nicht neu baut, kein Rezept bricht und kein Paket als geändert markiert; `metadata.untested` bleibt bis zu einem Lauf auf dem Board. Ändern sich die Dateien des Moduls nach einem Build, ist es wieder ungetestet. `llm-cli targets list` (Spalte **Build test**, `build_test` in json), Build > Targets..., Tooltip und Build-Log des Builders und die KI-Tools `list_targets` und `get_target_capabilities` zeigen den Zustand. Die Reparatur: `llm-cli module repair TARGET` oder **Dateien bearbeiten...** zeigt Fehler und Log des gescheiterten Builds neben den Dateien; `--propose` oder **Reparatur aus dem Log vorschlagen** fragt die Musterbibliothek, dann Ditto (das Log bereinigt, geschwärzt und als nicht vertrauenswürdiger Text eingepackt, die Dateien des Moduls als nicht vertrauenswürdiger Text) nach einem Unified Diff, der abgelehnt wird, wenn er nicht auf die Dateien passt oder einen gefährlichen Befehl nennt; eine KI-App schlägt einen mit `propose_healing_fix` und seinem neuen Feld `module_diff` vor, nachdem sie Dateien und Log mit `get_target_capabilities` und `module_files` gelesen hat. Der Vorschlag wartet im Datensatz und wird im Bearbeitungsschritt angewendet, markiert, mit **Vorschlag zurücknehmen**; nur das Speichern der Person schreibt ihn, nach den Prüfungen, und die Reparatur kommt in den Verlauf des Moduls; danach wird der gescheiterte Build mit seinen Einstellungen erneut angeboten (die Frage des Builders, `--retry`). Nach einem gescheiterten Build bietet der Builder an, die Dateien des Moduls mit dem Fehler zu öffnen. Das Rückgängig eines KI-Vorschlags im Bearbeitungsschritt nimmt den Vorschlag jetzt zurück (es behielt den vorgeschlagenen Text).
- `2026-11-10 12:06 UTC` · `v3.4.0` **Alle Dateien eines Hardware-Moduls bearbeiten, mit Diff und Prüfungen, bevor es gespeichert wird** ([Leitfaden für Modulentwickler](docs/Module_Developer_Guide_DE.md#36-alle-dateien-bearbeiten-bevor-das-modul-gespeichert-wird), [CLI](docs/CLI_Usage_DE.md#module-edit), [Design](docs/DESIGN_DE.md#targets-hardware-und-vorlagen)): Der Modul-Assistent hat eine letzte Seite „Alle Dateien bearbeiten“: Das Modul wird in einem privaten Arbeitsordner erzeugt, seine vier Stage-Module, die Slot-Module der `target.yml`, die `target.yml` und das Dockerfile werden gelistet (nie der Stage-Runner des Frameworks, kein eigenes `build.sh` oder `stage_user.sh` eines Targets), jede Datei als reiner Text bearbeitbar mit ihrem Diff gegenüber der erzeugten Fassung, und Finish führt `validate_target_folder` erneut aus (Sperrmuster für Shell-Code, Platzhalter, gepinnte Images, Slots, `bash -n`) und verschiebt das Modul erst in den Targets-Ordner, wenn jede Prüfung besteht, sonst lehnt es mit den Gründen ab; eine Bearbeitung kann die Markierungen `untested` und `provenance` nicht entfernen. `llm-cli module create --edit` tut dasselbe mit `$EDITOR`, und `llm-cli module edit <target>` (`--file`, `--apply DIFF`) und Build > Targets... > Dateien bearbeiten... öffnen denselben Schritt für ein Modul des Targets-Ordners, den Ort einer Reparatur von Hand. Eine KI schlägt eine Änderung als Unified Diff im Feld „Vorschlag“ der GUI-Werkzeuge vor (im Schritt angewendet, markiert, mit Rückgängig, nie über eine Datei, die die Person bearbeitet hat) oder als Diff, den die Person anwendet; nur Finish, Speichern oder Ja der Person schreibt etwas.
- `2026-11-10 11:44 UTC` · `v3.4.0` **Recherche und Messung: Die Gewichte vor der Quantisierung zu rotieren (QuaRot, SpinQuant), macht GGUF-Modelle schlechter, darum baut llmcf es für GGUF nicht** ([Recherche](docs/recherche/Rotation_DE.md), [Design](docs/DESIGN_DE.md#build-pipeline-und-target-module)): welche Rotationen ohne Änderung der Laufzeit in die Gewichte eingehen (R1 und R2) und welche eine brauchen, was llama.cpp und RKLLM können (llama.cpp rotiert einen quantisierten KV-Cache am Pin schon selbst), die Zahlen der Papers und warum sie sich nicht auf blockweise k-Quants übertragen lassen, die nicht kommerzielle Lizenz von SpinQuant, und eine Messung mit dem llama.cpp des Build-Images: Llama 3.2 1B und SmolLM2-360M, rotiert (in Gleitkomma gleich dem Original) und mit einer auf dem rotierten Modell aus dem mitgelieferten Kalibriertext berechneten Importance-Matrix quantisiert, lagen bei Q4_K_M, IQ4_XS und Q4_0 1,4- bis 3,8-mal weiter vom F16-Modell entfernt (KL-Divergenz auf WikiText-2) und waren bis zu 27 % größer. Der Roadmap-Punkt ist auf RKLLM eingegrenzt, wo er mit einer Messung beginnt.
- `2026-11-10 10:03 UTC` · `v3.4.0` **Chips, die das Profil eines anderen Chips bedient, stehen in den Board-Listen, und das Profil des Zero 2 W sagt, welche Modellgrößen zu welchen Aufgaben passen** ([README](README_DE.md#allgemeine-arm64-cpu-raspberry-pi-orange-pi-banana-pi), [Funktionen](docs/Features_DE.md#targets-und-capabilities), [CLI](docs/CLI_Usage_DE.md#targets-boards), [Design](docs/DESIGN_DE.md#targets-hardware-und-vorlagen)): Ein Target kann Chips ohne eigenes Board angeben (`capabilities.variants` in `target.yml`: das Board, das jeder nutzt, der Grund und seine Quelle, vom Schema geprüft). Das Rockchip-Target nennt den RK3582 (Radxa gibt für RKNN und RKLLM auf ihm die Plattform rk3588 an), den RK3588S (die Kerne und die NPU des RK3588 in einem kleineren Gehäuse) und den RK3588J (der RK3588 für den Industrieeinsatz), jeder mit Verweis auf `rk3588`. Der Builder listet sie nach ihrem Board mit dem Grund als Tooltip des Eintrags, `llm-cli targets boards` gibt sie mit einer Hinweiszeile aus, und `list_targets` und `get_target_capabilities` führen sie als `variants`. Wer einen Chip wählt, wählt sein Board: `--board rk3582`, der Eintrag im Builder, die Anfrage einer KI und eine Probe, deren SoC der Chip ist, bauen `rk3588`, und die Hinweiszeile der CLI, das Log des Builders und die Startfrage an die KI sagen das. Ein Board-Profil kann `model_sizes` tragen, einen Hinweis, der nie etwas ablehnt: Auf dem Raspberry Pi Zero 2 W laufen Modelle von etwa 135M bis 360M Parametern flüssig und passen zu eng umrissenen Aufgaben (ein Licht oder die Bewässerung über einen MQTT-Trigger schalten, einen Befehl erkennen, ein fester Werkzeugaufruf), nicht zu Chat oder Code-Erstellung, und ab etwa 1B gilt die Speicherwarnung, und du entscheidest. Er erscheint als Tooltip des Boards im Builder, als Zeile von `targets boards` und als Fakt der Startfrage; ein Modell der 135M-Klasse wird für den Zero 2 W ohne Speicherwarnung gebaut.
- `2026-11-10 08:43 UTC` · `v3.4.0` **Der Speicher eines Boards ist eine Warnung, die du entscheidest, nie eine Grenze; Radxas ROCK-5-Boards finden ihr Board** ([README](README_DE.md#allgemeine-arm64-cpu-raspberry-pi-orange-pi-banana-pi), [CLI](docs/CLI_Usage_DE.md#bundle-plan), [Design](docs/DESIGN_DE.md#targets-hardware-und-vorlagen)): Das Profil eines Boards empfiehlt nur. Nach einem Build bekommt ein Modell, das größer als der Speicher des Boards ist (der seiner Probe, sonst der größte, mit dem das Board kommt), eine Warnung mit den Zahlen (es wird auslagern und viel langsamer laufen), nie einen Halt; das Startskript des Boards nennt `-c` als deinen Weg, ein Modell zu starten, das laut Messung nicht passt; und das Board-Bundle, das ein Bundle ablehnte, das der Speicher nicht fasste, nimmt es nach deinem eigenen `--accept-memory-risk` (`llm-cli bundle plan|build`) oder dem neuen Häkchen im Fenster Board-Bündel, als Warnung mit den Zahlen. Der Plan einer KI nimmt das nie an. Radxas ROCK 5B, 5B+, 5T, 5 ITX, 5A, 5C, CM5 und die RK3582-Boards ROCK 5C Lite, E52C und E54C stehen unter `rk3588` (ein RK3582 ist das Board `rk3588`, wie Radxa es für RKNN und RKLLM sagt), der ROCK 4D unter `rk3576`, und ihre Probes werden ihnen zugeordnet.
- `2026-11-10 07:53 UTC` · `v3.4.0` **Board-Profile für den Raspberry Pi Zero 2 W und die Boards von Orange Pi und Banana Pi** ([README](README_DE.md#allgemeine-arm64-cpu-raspberry-pi-orange-pi-banana-pi), [Funktionen](docs/Features_DE.md#targets-und-capabilities), [Design](docs/DESIGN_DE.md#targets-hardware-und-vorlagen)): Das allgemeine ARM64-Target bekommt vier Boards, jedes nach dem SoC benannt, den seine Probe meldet: `bcm2837` (Raspberry Pi Zero 2 W; der Raspberry Pi 3 meldet denselben SoC), `sun50i-h618` und `sun50i-h616` (Allwinner H618 und H616: Orange Pi Zero 3, Zero 2W, Zero 2, Banana Pi BPI-M4 Berry, BPI-M4 Zero) und `sm1` (Amlogic S905X3: Banana Pi BPI-M5, BPI-M2 Pro), jedes mit seinen Build-Flags (`-march=armv8-a` auf dem Cortex-A53, `-march=armv8.2-a+dotprod+fp16` auf dem Cortex-A55), seiner Reihenfolge der Quantisierungen und seinem Speicherprofil. Die 512 MB des Zero 2 W bekommen die kleinsten Typen zuerst (`IQ4_XS` als Standard, dann `IQ3_M`, `IQ2_M`, `Q4_0`) und die Stufe `size`; die Board-Messung entscheidet dort den Kontext und lehnt ein Modell ab, das nicht passt. Die Rockchip-Boards von Orange Pi und Banana Pi stehen bei den Rockchip-Boards ihres SoC, und eine Probe findet ihr Board jetzt auch, wenn der Kernel einen RK3588S nennt (`rk3588s` ist das Board `rk3588`) oder nur der Name des Boards bekannt ist: im Builder, in `llm-cli scan --import`, bei der gespeicherten Probe, die ein Build nimmt, und in den KI-Werkzeugen. Ausgelassen, bis ihre Fakten prüfbar sind: der Orange Pi 4A und Boards mit RK3399, Allwinner H6/A64/H5 und Amlogic G12B. Der Raspberry Pi Zero 3 W bleibt auf der Roadmap, bis er erscheint.
- `2026-11-10 07:02 UTC` · `v3.4.0` **Ein allgemeines ARM64-CPU-Target mit abgestimmten Board-Vorgaben für den Raspberry Pi 4 und 5** ([README](README_DE.md#allgemeine-arm64-cpu-raspberry-pi-orange-pi-banana-pi), [Funktionen](docs/Features_DE.md#targets-und-capabilities), [Design](docs/DESIGN_DE.md#targets-hardware-und-vorlagen)): Das Target `ARM64` baut GGUF-Modelle und baut `llama-cli` und `llama-server` cross für 64-Bit-ARM-Boards, die kein Hersteller-SDK brauchen. Seine Boards sind der SoC, den die Hardware-Probe des Boards meldet: `bcm2711` (Raspberry Pi 4, Pi 400, Compute Module 4: Cortex-A72, `-march=armv8-a`) und `bcm2712` (Raspberry Pi 5, Pi 500, Compute Module 5: Cortex-A76 mit Dot Product und FP16, `-march=armv8.2-a+dotprod+fp16`), jedes mit seinem Optimierungsprofil: den Optionen des Build-Rezepts (`GGML_NATIVE` OFF, nie `-mfpu`), den zuerst angebotenen Quantisierungen in der Reihenfolge, die zum Board passt (Raspberry Pi 5: `Q4_K_M`, `Q4_0`, `IQ4_NL`, `Q5_K_M`, `Q6_K`, `Q8_0`, alle für die Dot-Product-Kernel von llama.cpp umgepackt; Raspberry Pi 4: `Q4_K_M`, `Q4_0`, `IQ4_XS`, `Q5_K_M`), dem Speicherprofil und der Optimierungsstufe. Jeder Build macht auch das Board-Paket, aus der gespeicherten Probe des Boards oder, ohne eine, aus den CPU-Features, die jeder Chip des Boards hat; ein geprobter Raspberry Pi findet sein Target und Board von selbst, und die Vorabprüfung verlangt nichts vom Board. Der Builder, `llm-cli targets list`, `targets boards`, `build start -t ARM64` und die KI-Werkzeuge bieten es an.
- `2026-11-10 05:44 UTC` · `v3.4.0` **Ein Rezept hält die Optimierungsstufe des Builds fest, und die Stufe ist eine seiner Variablen** ([CLI](docs/CLI_Usage_DE.md#build-start), [Design](docs/DESIGN_DE.md#community-rezepte-und-pakete)): Ein Rezept aus einem fertigen Build behält jetzt die Stufe, mit der er gebaut wurde (`options.optimization`, aus `build_info.json`), und wird als Rezeptformat 2 geschrieben; ein Rezept ohne Stufe bleibt Format 1, Byte für Byte wie bisher, sodass ältere llmcf-Versionen es weiter lesen. Diese Version liest beide, und ein Rezept in einem späteren Format wird mit einem Satz abgelehnt, der die nötige llmcf-Version nennt. Ein Rezept-Build nimmt deine Stufe (`--optimization` mit `build start --recipe`, das Optimierungsfeld des Builders, `optimization` des Tools), sonst die des Rezepts, sonst die des Board-Profils; eine andere Stufe als die des Rezepts zählt als geänderte Variable, das Ergebnis wird dann nicht mit der Referenz des Rezepts verglichen. Der Builder beginnt mit der Stufe des Rezepts, und die Zusammenfassung der CLI und die Startfrage an die KI nennen die Stufe und ob sie die des Rezepts ist. Die ganze Regel ist ein Modul, `orchestrator/Core/recipe_optimization.py`.
- `2026-11-10 05:05 UTC` · `v3.4.0` **Rezepte sind Target-Vorlagen: Ihre Werte kannst du ändern, und der Build nutzt alles, was ein Rezept enthält** ([CLI](docs/CLI_Usage_DE.md#build-start), [Design](docs/DESIGN_DE.md#community-rezepte-und-pakete)): Das Target eines Community-Rezepts enthält den Build-Code, und Modell, Format, Board, Quantisierung, Importance-Matrix und Kalibrierdatei sind Variablen, die mit den getesteten Werten des Rezepts beginnen (die Kontextlänge bleibt die des Rezepts; Deployment war nie Teil eines Rezepts). Jeder Rezept-Build geht einen Weg, `BuildService.start_recipe`, mit der Regel der Build-Standards und dem Pre-Flight-Check: Der Builder behält ein Rezept aus dem Community Hub, solange sein Target gewählt ist, und baut deine Änderungen darüber (vorher ließ ein geändertes Modell das Rezept fallen, und jede andere Änderung baute ohne seine Festlegungen), `llm-cli build start --recipe ID` nimmt `--model`, `--format`, `--board`, `--quantization`, `--imatrix/--no-imatrix` und `--dataset/--no-dataset` als Variablen, und das Werkzeug `start_recipe_build` von MCP-Clients und Ditto nimmt `model`, `revision`, `format`, `board`, `quantization`, `use_imatrix` und `own_dataset_path`, mit den geänderten Variablen und der Referenz des Rezepts in seiner Frage. Nichts, was ein Rezept angibt, wird übergangen: Eine Kalibrierdatei mit dem sha256, den das Rezept festlegt, wird als die des Rezepts geprüft, jede andere Datei ist deine eigene Wahl (im Builder wurde sie abgelehnt); ein Target, dessen Dateien von denen des Rezepts abweichen, ist auf jedem Weg eine Warnung; und ein Build, der auf dem eigenen Target des Rezepts nichts ändert, wird mit dem Referenzergebnis des Rezepts verglichen: `build_info.json` vermerkt `recipe` (Id, Digest, geänderte Variablen, Target gleich oder anders, `reproduced`), und ein abweichendes Artefakt ist eine Warnung, die beide Framework-Versionen und Toolchain-Images nennt. Das Rezeptformat bleibt unverändert; jedes installierte Rezept funktioniert weiter.
- `2026-11-10 04:00 UTC` · `v3.4.0` **Ein Build, der nicht gelingen kann, stoppt, bevor er beginnt: die Prüfung vor dem Build** ([CLI](docs/CLI_Usage_DE.md#build-preflight), [Design](docs/DESIGN_DE.md#build-pipeline-und-target-module)): Jeder Build-Start (`llm-cli build start`, der Builder, der Build eines Rezepts, ein fortgesetzter unterbrochener Build sowie `start_build` und `start_recipe_build` der MCP-Clients und Dittos) vergleicht zuerst die Hardware-Probes mit dem, was der Build braucht. Bei einem GPU-Build den NVIDIA-Treiber dieses Computers mit der CUDA-Version des GPU-Images des Targets: Eine neuere CUDA-Hauptversion, als der Treiber kann, hält den Build an, eine neuere Nebenversion, keine NVIDIA-GPU oder ein Target ohne GPU-Image ist eine Warnung. Bei einem NPU-Format den NPU-Treiber und die Runtime des Boards mit dem, was das Toolkit des Formats braucht, aus einem neuen `sdk:`-Eintrag des Formats in den Fähigkeiten des Targets (Rockchip RKNN: ein Treiber unter 0.9.2 hält an, unter 0.9.8 warnt er, ein `librknnrt`, der älter als RKNN-Toolkit2 2.3.2 ist, warnt; RKLLM: ein `librkllmrt`, der älter als RKLLM-Toolkit 1.3.1 ist, warnt). Ein Wert, den eine Probe nicht hat, steht als nicht geprüft da, nie geraten. Nur du kannst trotzdem bauen, für diesen einen Build: `--ignore-preflight` oder dein Ja im Terminal (Nein ist die Vorgabe), **Trotzdem bauen** im Builder (Abbrechen ist die Vorgabe); ein KI-Client sieht einen Halt als Sicherheitswarnung seiner Start-Frage, die nur du beantwortest, und keine dauerhafte Freigabe und keine Delegation deckt ihn. Übergehen und Warnungen bleiben in den Warnungen des Builds. Neu: `llm-cli build preflight` (Exit 0, 1, wenn der Build anhalten würde, `--json`), der Knopf **Prüfung vor dem Build** im Builder und das Ergebnis der Prüfung in `check_build_request`. Die alte, ungenutzte Klasse `ConsistencyManager`, die Schlüssel las, die die Probe nicht mehr schreibt, und CUDA 11.8 annahm, ist durch die Prüfung ersetzt.
- `2026-11-10 03:53 UTC` · `v3.4.0` **Importance-Matrix und Kalibriertext sind Build-Vorgaben, im Builder, in der CLI und in den KI-Tools** ([Design](docs/DESIGN_DE.md#build-pipeline-und-target-module), [CLI](docs/CLI_Usage_DE.md#config-set)): Ein GGUF-Build eines Typs unter 5 Bit je Gewicht (`Q2_K` bis `Q4_K_M`, `Q4_0`, `Q4_1` und jeder `IQ`-Typ, also auch die Vorgabetypen der Boards) bekommt jetzt eine Importance-Matrix, wenn er nicht Nein sagt; `Q5_*`, `Q6_K`, `Q8_0` und die Gleitkommatypen nicht, und ein Typ, der eine braucht, bekommt sie immer. Die Einstellung `default_enable_imatrix` (jetzt `true`) schaltet die Vorgabe ab; `default_calibration_dataset` (jetzt leer: der mitgelieferte Text auf Deutsch, Englisch und mit Tool-Nutzung; vorher `wiki.train.raw`, eine Datei, die niemand hatte) nennt deine eigene Textdatei für die GGUF-Importance-Matrix und RKLLM, nie für RKNN. Eine Regel, `orchestrator/Core/build_defaults.py`, angewandt vom Build-Service auf jeden Auftrag, der sie weglässt: `llm-cli build start` (`--imatrix`, `--no-imatrix`, `--dataset` und das neue `--no-dataset` gewinnen), der Builder-Tab (sein Kästchen folgt Format und Quantisierung, bis du es anklickst, das leere Datensatz-Feld nennt die Vorgabe) sowie `start_build` und `check_build_request` für MCP-Clients und Ditto (die Prüfung und die Frage zeigen die aufgelösten Werte, deine Datei nur als `datasets:<Name>`; der Start nutzt die Importance-Matrix, die die Frage zeigte). Eine fehlende vorgegebene Datei lehnt den Build ab und nennt die Einstellung; ein Community-Rezept behält seine eigenen Festlegungen. Du änderst die Vorgaben mit `llmcf config set default_enable_imatrix|default_calibration_dataset|calibration_language` oder unter Datei > Einstellungen…, Allgemein, „Build-Vorgaben“.
- `2026-11-10 01:16 UTC` · `v3.4.0` **Die Vision-Engine des Boards führt RKNN-Erkennungsmodelle über eine Modellkarte auf der NPU aus, erreicht über das Gateway** ([Design](docs/DESIGN_DE.md#bauplan-die-vision-engine-llmcf-detect), [Baustein-Anleitung](orchestrator/runtime/bundle/blocks/vision-rknn-detect/README.md)): Schritt 1 der Vision-Engine. `llmcf-detect`, ein neues Programm des Rust-Workspace auf dem HTTP-Stack des Gateways, lädt Rockchips `librknnrt.so` beim Start über ihren absoluten Pfad (die eigene Kopie des Boards oder den festgelegten Download 2.5.0, an seinem SHA256 geprüft; nie mitgeliefert), prüft das Modell am SHA256 seiner Karte, bevor die Laufzeit es liest, den SoC des Boards, die Version der Laufzeit gegen das Toolkit, das das Modell umgewandelt hat, und die des Treibers (unter 0.9.2 abgelehnt, unter 0.9.8 eine Warnung), und jeden Ausgang gegen die Karte, und antwortet nur auf 127.0.0.1: `POST /api/detect` (ein Formular mit `image` und optionalen `options`), `POST /api/detect/image` und `GET /api/detect/events` über das Gateway, als JSON (`llmcf-vision-result/1`) in den Pixeln des Bildes. Die Modellkarte `llmcf-model-card/1` (`<name>.card.json` neben der `.rknn`) schreibt das Rockchip-Target-Modul bei der Umwandlung aus der eigenen Konfiguration des Modells; sie wird nach denselben Regeln in Python und Rust mit gemeinsamen Testvektoren geprüft, mit dem Build festgehalten und im Bündelplan mit dem Modell gepaart. Die sechs Erkennungsarten (YOLO mit Anchors, ohne Anchors, DFL, ohne NMS, NMS im Modell, SSD-Priors mit Landmarks) vergleichen ihre Schwellen im quantisierten Bereich und lesen NCHW und NHWC gleich; JPEG und PNG werden nach einer Prüfung des Kopfs in Rust dekodiert (mehr als 40 Megapixel abgelehnt); ein Ordner mit Standbildern neben dem Modell kann als Quelle der Engine laufen, nur das neueste Bild zählt. Der neue Framework-Baustein `vision-rknn-detect` (Port 8093, 96 MB plus das Doppelte des Modells) nimmt das Programm vom Framework, für aarch64 mit glibc 2.31 von zig über cargo-zigbuild gebaut, beide festgelegt; die CI baut es, prüft sein ELF und führt seine Tests auf x86_64 und auf einem arm64-Runner aus, gegen eine nachgebaute NPU, die nur Test-Builds haben. Die Kameras, der Download der Laufzeit und der erste Lauf auf einem echten Board kommen als Nächstes.
- `2026-11-09 22:49 UTC` · `v3.4.0` **Der Secret-Scan lehnt auch persönliche Daten in den Zeilen ab, die ein Commit hinzufügt** ([Mitwirken](CONTRIBUTING_DE.md#6-secret-scan-und-git-hooks), [Design](docs/DESIGN_DE.md#repository-schichten-und-konsolidierung)): vor einem Commit (`--staged`) und vor einem Push (`--push`) prüft `scripts/secret_scan.py` jede Zeile, die die Commits hinzufügen, und nur diese, auf Host-Adressen außerhalb der Dokumentations-, privaten und anderen nicht routbaren Bereiche, E-Mail-Adressen außerhalb der für Beispiele reservierten Domains, Home-Ordner eines Kontos, das kein Beispielname ist, und die Pfade der Sandbox einer KI-Sitzung, die immer gemeldet werden. Die Regeln sind ein Modul nur mit Standardbibliothek, `orchestrator/security/personal_data.py`, mit einer strengeren Stufe für den Bereinigungs-Test des Bauplans, der es jetzt ebenfalls nutzt. Token und Schlüssel werden wie bisher geprüft, die lokale `.git/info/secret-patterns` funktioniert weiter, Funde erscheinen geschwärzt, und der Modus für versionierte Dateien und `--history` prüfen keine persönlichen Daten. Die Tests erzeugen ihre Beispiele beim Lauf und schlagen fehl, wenn eine Regel eines verfehlt.
- `2026-11-09 13:44 UTC` · `v3.4.0` **Recherche zu Rockchips NPU-Runtime, Vision-Modellen und Kameras für die geplante Vision-Engine** ([Recherche](docs/recherche/RKNN_Vision_DE.md), [Design](docs/DESIGN_DE.md#auf-dem-board-gateway-sprache-und-mcp-geplant)): woher `librknnrt.so` kommt (rknn-toolkit2 2.5.0, festgelegt auf seinen Commit, mit der SHA256 jeder Datei; der Model Zoo, rknn-llm, das alte rknpu2 und Radxas apt-Pakete), ihre Lizenz (kein ausdrückliches Recht, die Binärdatei weiterzugeben, darum liefert das Framework sie nie mit), die Versionsregeln zwischen Toolkit, Runtime und Kernel-Treiber; die Vision-Modelle aus Rockchips Model Zoo und Hailos Beispielen mit ihren Ausgaben und ihrer Nachverarbeitung, und die Nachverarbeitungsarten, die sie alle abdecken; welche Kameras auf Rockchip-Boards funktionieren und wie (ISP, 3A-Dienst und IQ-Datei für CSI-Kameras, die Board-Overlays, USB und RTSP) und wie Bilder aufgenommen werden (V4L2, MPP, RGA). Die Recherchedokumente liegen jetzt in `docs/recherche/` (vorher: `docs/research/`).
- `2026-11-09 09:49 UTC` · `v3.4.0` **Das Framework aus der CLI und dem Menü aktualisieren** ([CLI](docs/CLI_Usage_DE.md#update)): `llm-cli update [--check] [--offline] [--yes]` und **Extras > Wartung > Framework aktualisieren...** spulen den Git-Checkout, aus dem du installiert hast, vor (nur Fast-Forward) und starten seinen Installer erneut; er installiert die neuesten passenden Abhängigkeiten, geprüft und mit einem Weg zurück. Die Installer schreiben jetzt den Checkout, aus dem sie liefen, in `.install_source` der installierten Kopie (die kein `.git` hat), und das Update startet von dort. Der Menüeintrag fragt mit „Nein“ als Vorgabe und startet das Update in einem Terminal, wo der Installer seine Fragen stellt und sudo das Passwort abfragt; unter Windows bekommt der Installer eine eigene Konsole und das Framework schließt sich, weil der Installer die Umgebung ersetzt, aus der es läuft. Eine KI startet nie ein Update.
- `2026-11-08 21:27 UTC` · `v3.4.0` **Jeder Installer-Lauf installiert die neuesten verträglichen Abhängigkeiten, geprüft, mit einem Rückweg** ([Installation](README_DE.md#installation), [Design](docs/DESIGN_DE.md#installer-plattformen-und-abhängigkeiten)): `install.sh` und `install.bat` lösen bei jeder Installation und jeder Aktualisierung die neuesten Versionen in den Bereichen aus `pyproject.toml` mit uv auf (nur Versionen, die seit mindestens 5 Tagen erschienen sind), prüfen sie mit pip-audit, installieren sie mit ihren Hashes und prüfen die neue Umgebung (`scripts/fresh_deps.py selfcheck`: pip check, jede Abhängigkeit und die Kernmodule importieren, `llm-cli --help`). Ist der Index nicht erreichbar, findet pip-audit eine bekannte Schwachstelle oder läuft nicht, oder scheitern Installation oder Prüfung, installieren sie stattdessen den getesteten Stand, den das Repository mitliefert (`uv.lock`), und sagen, warum; die bisherige `.venv` wartet daneben, bis die neue bestanden hat, und kommt unverändert zurück, wenn sogar der getestete Stand scheitert. `--offline` (oder `LCF_OFFLINE=1`) installiert den getesteten Stand ohne neue Auflösung. uv und pip-audit kommen per Hash festgelegt aus dem neuen Export `requirements-resolve.txt` in eine vorübergehende Werkzeug-Umgebung.
- `2026-11-08 21:27 UTC` · `v3.4.0` **Ein wöchentlicher Update-Lauf für die Abhängigkeiten** ([Mitwirken](CONTRIBUTING_DE.md#2-abhängigkeiten)): `.github/workflows/deps-update.yml` (dienstags und von Hand) führt `uv lock --upgrade` mit 5 Tagen Wartezeit aus, erzeugt die Exporte neu und lässt pip-audit und die ganze Testmatrix laufen; nur wenn alles grün ist, pusht er `deps/update` und öffnet einen Pull-Request nach `development`. Nichts wird automatisch gemergt.
- `2026-11-08 20:10 UTC` · `v3.4.0` **Ein Baustein für das Bündel aus einem Modell vorgeschlagen, von dir bestätigt** ([Features](docs/Features_DE.md#das-board-bündel), [Bausteine](docs/Module_Developer_Guide_DE.md#128-einen-baustein-aus-einem-modell-vorschlagen), [Design](docs/DESIGN_DE.md#auf-dem-board-gateway-sprache-und-mcp-geplant)): `llm-cli bundle block propose --hf BESITZER/NAME [--revision COMMIT]`, `--from-folder PFAD` oder `--task AUFGABE` und Aus Modell vorschlagen... im Fenster Board-Bündel lesen die Hugging-Face-Pipeline-Aufgabe, die Bibliothek, die Dateien und die Lizenz des Modells (eine Abfrage, Offline-Modus und Token-Regeln wie bei jedem Hugging-Face-Aufruf; ein lokaler Modellordner ohne Netz, aus seiner `config.json` und Modellkarte) und schlagen einen Baustein vor: seine Art, seine Dateien nach Rolle und wie das Gateway ihn erreicht (`reach`): Chats, Vision-Chats mit Bildern, Embeddings, Transkription und Sprache über die OpenAI-Adapter; Objekterkennung, Bildklassifikation, Segmentierung, Keypoints und Video als Formular mit JSON-Antwort und Kamera-Event-Stream; jede andere Aufgabe als allgemeine JSON-Route, die dich braucht. Die Grenzen kommen aus vorsichtigen Standardwerten, jedes Feld zeigt seinen Grund (die Aufgabe, die Bibliothek, ein Standardwert, die Modelldateien oder "needs the person"), und für ein Erkennungsmodell notiert der Entwurf, was die Engine wissen muss (Eingabegröße, Klassen, Vor- und Nachverarbeitung) und woher es kommen soll. Du prüfst ihn, darfst ihn ändern und speicherst ihn als deinen eigenen, nicht signierten Baustein (`--write` nach deinem Ja an einem Terminal oder Speichern im Prüfdialog); vorher wird nichts geschrieben. KI-Clients bekommen das optionale, nur lesende Werkzeug `propose_bundle_block` (die Fakten, den Entwurf und die Gründe; kein Pfad, kein Token) und dürfen eine Notiz hinzufügen, die du als KI-erzeugt markiert siehst; keine KI schreibt oder signiert einen Baustein.
- `2026-11-08 18:36 UTC` · `v3.4.0` **Das Gateway des Boards ist ein universeller Adapter: ein neues Programm braucht einen Baustein, kein neues Gateway** ([Design](docs/DESIGN_DE.md#auf-dem-board-gateway-sprache-und-mcp-geplant), [Bausteine](docs/Module_Developer_Guide_DE.md#127-wie-das-gateway-einen-baustein-erreicht-reach)): Ein Baustein kann in einem neuen Abschnitt `reach` sagen, wie das Gateway sein Programm erreicht: seine Routen (ein Pfad unter `/v1/` oder `/api/`, die Methode, das Protokoll, der eigene Pfad des Programms, eine Body-Grenze, ein Zeitlimit, ob die Antwort streamen darf, die Magic-Typen eines binären Bodys oder die Felder eines Formulars). Der Bündel-Generator erzeugt die Routentabelle des Gateways aus den gewählten Bausteinen, legt sie als `routes.json` in das signierte Bündel und gibt sie als ein Argument `--routes` mit; der Plan zeigt sie Zeile für Zeile. `llmcf-gateway` liest sie streng (jeder Schlüssel bekannt, höchstens 64 KiB, dieselben Regeln wie das Framework, gemeinsame Testvektoren) und bedient jede Route über ihr Protokoll: die OpenAI-Adapter, die es hatte (Chat, auch mit Bildern an das Bildprogramm, Completions, Models, Sprache zu Text), dazu neue strenge Prüfungen für Embeddings und Sprachausgabe, und ein generisches geprüftes Durchreichen: `http-json` (ein JSON-Objekt), `http-multipart` (nur die erklärten Felder, eine Datei an ihren Bytes erkannt und unter festem Namen weitergegeben), `http-sse` (ein Event-Stream, beendet, wenn das Programm länger als das Zeitlimit der Route schweigt) und `http-binary` (ein Body eines erklärten Typs wie jpeg oder wav). Jede Route geht durch dieselbe faire Warteschlange, denselben Speicherwächter und denselben Programm-Planer, wird in `/metrics` für sich gezählt und in `/health` gelistet; ihr Inhalt wird nie geloggt, und der Schlüssel der Laufzeit geht nur an ein Programm, dessen Baustein einen macht. Die Bausteine des Frameworks für Sprachmodell, whisper und Bild erklären genau die Routen, die sie hatten, ein Baustein ohne `reach` behält die Routen seiner Art, und zwei Bausteine, die dieselbe Route wollen, lassen den Plan scheitern. Gemessen (x86_64, Release-Build, erzeugte Routentabelle): 3,3 bis 3,6 MB belegt in Ruhe, im Rauschen der Messung dasselbe wie vorher.
- `2026-11-08 16:55 UTC` · `v3.4.0` **Sprache und Bilder über das Gateway des Boards** ([Funktionen](docs/Features_DE.md#das-board-bündel), [Design](docs/DESIGN_DE.md#auf-dem-board-gateway-sprache-und-mcp-geplant)): `llmcf-gateway` nimmt jetzt OpenAIs `POST /v1/audio/transcriptions` an und schickt es an den whisper.cpp-Server des Bündels (ein eigenes Formular an `/inference`, die Datei unter einem festen Namen), mit eigener Audio-Grenze (vorgegeben 25 MB, getrennt von der JSON-Grenze von 256 KB), einem begrenzten Multipart-Parser, der Art des Audios aus seinen Bytes (wav, mp3, flac, ogg Vorbis; webm, Opus und mp4 mit dem Grund abgelehnt, weil der whisper-server des Boards kein ffmpeg hat) und einer 501, die den Baustein nennt, wenn das Bündel keinen whisper-Server hat. Eine Chat-Anfrage, deren Nachricht des Nutzers Bilder als Teile `image_url` trägt, geht unverändert an den Bild-llama-server des Bündels: nur Data-URLs (eine Bildadresse wird abgelehnt: das Board holt nie etwas für einen Client aus dem Internet), png, jpeg oder gif nach ihren Bytes geprüft, begrenzt je Bild (2 MB), je Anfrage (4 MB) und in der Zahl (4), jedes Bild mit 768 Tokens gegen den Kontext des Bildmodells gezählt. Beide gehen durch dieselbe faire Warteschlange, denselben Speicherwächter und denselben Scheduler der Programme wie die Anfragen an das Sprachmodell; `/health` listet die Routen mit ihren Programmen, `/metrics` zählt Anfragen, Ablehnungen und Body-Bytes je Route, nie Inhalt.
- `2026-11-08 16:55 UTC` · `v3.4.0` **Nacheinander starten die Programme nicht mehr beim Systemstart** ([Design](docs/DESIGN_DE.md#deployment-auf-boards)): Mit den Programmen nacheinander werden ihre Units installiert, aber nicht aktiviert (die Root-Aktion `install_unit` mit `on_demand`, vom Framework und von llmcf-install gleich geprüft, gemeinsame Testvektoren); das Gateway startet das Sprachmodell bei seinem eigenen Start und jedes andere Programm, wenn eine Anfrage es braucht. Eine Unit, die ein früheres Bündel aktiviert hat, wird deaktiviert, ohne sie zu stoppen; eine Deinstallation stoppt eine Unit, die das Gateway gestartet hat, bevor sie sie entfernt. Zusammen startet jede Unit weiter beim Systemstart.
- `2026-11-08 15:33 UTC` · `v3.4.0` **Das Gateway des Boards lädt die Programme nacheinander, wenn sie nicht zusammen passen, wie du es wählst** ([Funktionen](docs/Features_DE.md#das-board-bündel), [Design](docs/DESIGN_DE.md#auf-dem-board-gateway-sprache-und-mcp-geplant), [CLI](docs/CLI_Usage_DE.md#bundle-plan)): Der Plan des Bündels zeigt immer, in seiner neuen Prüfung `engines` und in einer Zeile in deiner Sprache, ob Sprachmodell, Spracherkennung und Bild alle zusammen auf das Board passen (die Programme, der Rest des Bündels und die Reserve gegen den gemessenen freien Speicher des Boards) und ob sie nacheinander passen (das größte Programm mit dem Rest und der Reserve). Ob sie zusammen oder nacheinander laufen, wählst du: `llm-cli bundle plan|build --engines together|in-turn` oder das neue Kontrollkästchen in **Boards > Board-Bündel...**; der Plan einer KI wählt das nie. Nacheinander bekommt `llmcf-gateway` jedes Programm mit seiner Unit und seinem Speicher aus dem Plan (`--engine llm=llmcf-llm.service:MB`, `--engines in-turn`) und lässt, bevor eine Anfrage an ein Programm geht, das nicht läuft, die anderen ihre Anfragen beenden (nie wird eines mit einer laufenden Anfrage gestoppt), stoppt sie, startet dieses Programm und wartet auf seine Health (höchstens 120 Sekunden, dann 503 mit Retry-After); die Wechsel folgen der Reihenfolge der fairen Warteschlange, und ein Programm bleibt mindestens 30 Sekunden geladen. Der Plan lehnt nacheinander ab, wenn schon das größte Programm allein nicht passt. `/health` nennt die Programme und ihren Zustand, `/metrics` die Wechsel und die Zeit, die Anfragen auf sie gewartet haben. `idle_stop_minutes` des Bausteins erreicht jetzt das Gateway. Bisher gehen nur die Anfragen an das Sprachmodell durch das Gateway, nacheinander bleibt ein Sprach- oder Bildprogramm also gestoppt, während das Modell läuft, bis die Sprach- und Bildrouten des Gateways da sind.
- `2026-11-08 15:33 UTC` · `v3.4.0` **Das Gateway darf genau die Programme seines Bündels starten und stoppen** ([Design](docs/DESIGN_DE.md#deployment-auf-boards)): eine neue Root-Aktion des Manifests, `allow_unit_control`, vom Framework und von llmcf-install gleich geprüft (gemeinsame Testvektoren): Das Konto des Gateways darf genau die Units von llm, whisper und Bild seines eigenen Bündels starten, stoppen und neu starten, nichts sonst, kein Muster. llmcf-install schreibt sie als polkit-Regel, wo polkit des Boards Regeln liest (0.106 oder neuer), sonst als sudoers-Datei mit genau einer Zeile `systemctl start|stop|restart` je Unit, mit `visudo -c` geprüft, dazu `NoNewPrivileges=no` für die Unit des Gateways, das sudo braucht; ein Board mit keinem von beiden wird abgelehnt, bevor sich etwas ändert. Ein zweiter Lauf ändert nichts; Zurückrollen und Deinstallieren nehmen sie weg. Das Bündel fügt sie hinzu, wenn das Gateway und mindestens ein Programm Autostart haben.
- `2026-11-07 19:36 UTC` · `v3.4.0` **Der Server des Modells geht vor dem Gateway, und bekommt seinen Speicher aus der Messung** ([Design](docs/DESIGN_DE.md#auf-dem-board-gateway-sprache-und-mcp-geplant)): Mit Autostart schreibt llmcf-install jetzt `OOMScoreAdjust` in das Drop-in einer Unit (-500 für das Gateway, 500 für die Server von llm, whisper und Bild) und auf einem vermessenen Board `MemoryHigh` und `MemoryMax` der llm-Unit aus dem gemessenen Bedarf des Servers (Bedarf plus 5 % und plus 10 %) statt der 2048 MB des Bausteins. Die eigene Grenze des Gateways bleibt 64 MB, bis die Messung des Boards die Spitze des Gateways festhält; dann folgt sie aus dieser Spitze, der Warteschlange und den laufenden Bodys. Eine Grenze, die du setzt, gewinnt immer. `set_cgroup` im Manifest nimmt die beiden neuen Werte, vom Framework und von llmcf-install gleich geprüft; ein Drop-in ohne sie bleibt unverändert.
- `2026-11-07 19:36 UTC` · `v3.4.0` **Ein Speicherwächter im Gateway des Boards** ([Design](docs/DESIGN_DE.md#auf-dem-board-gateway-sprache-und-mcp-geplant)): Solange der freie Speicher des Boards (MemAvailable) unter einer Untergrenze oder sein Speicherdruck (`/proc/pressure/memory`, „some avg10“) über einer Grenze liegt, warten neue Anfragen in der Warteschlange des Gateways und gehen ans Modell, sobald der Speicher sich erholt; so wird der OOM-Killer des Kernels nicht über das Gateway erreicht; abgelehnt wird deshalb nichts, nur ein abgelaufenes Warten bekommt 503. Eine Logzeile je Wechsel, nur mit Zahlen. Das Bündel setzt die Untergrenze auf die Hälfte der gemessenen Reserve des Boards (64 MB ohne Messung); `memory_floor_mb` und `memory_psi_max` (50) sind Variablen des Bausteins, 0 schaltet eine Prüfung ab.
- `2026-11-07 19:36 UTC` · `v3.4.0` **Das Gateway des Boards lässt Anfragen warten, statt sie abzulehnen** ([Funktionen](docs/Features_DE.md#das-board-bündel), [Design](docs/DESIGN_DE.md#auf-dem-board-gateway-sprache-und-mcp-geplant)): Eine Anfrage, die das Modell beschäftigt findet (alle Plätze für laufende Anfragen belegt), wartet in `llmcf-gateway` in einer fairen Warteschlange, statt 429 zu bekommen: Die Clients kommen reihum dran (der eigene Bearer-Schlüssel eines Clients, sonst das Konto des Boards, das der Kernel für seine Verbindung nennt, sonst seine Adresse), höchstens `queue_wait_seconds` lang (120; dann 503 mit Retry-After) und höchstens `queue_max` wartende (32; dann 429 mit Retry-After). Ein Client, der beim Warten auflegt, gibt seinen Platz sofort frei; eine gestreamte Antwort hält ihren Platz bis zu ihrem Ende; der Body wird weiter innerhalb von 30 Sekunden gelesen, sobald der Platz genommen ist. `/metrics` zeigt die Wartenden, die Wartezeiten, Zeitabläufe und eine volle Schlange; `/health` zeigt die Warteschlange. Beide Einstellungen sind Variablen des Bausteins `gateway-llmcf`. Gemessen (x86_64, Release-Build): 3,1 MB belegt in Ruhe, 7,4 MB Spitze mit 64 gleichzeitigen Clients, die alle warten.
- `2026-11-07 17:29 UTC` · `v3.4.0` **Disk-Images an Ort und Stelle gelesen, verschlüsselte Archive mit deinem Passwort, harte Links in einem Harness** ([Funktionen](docs/Features_DE.md#dein-agent-harness-auf-dem-board), [Design](docs/DESIGN_DE.md#deployment-auf-boards), [CLI](docs/CLI_Usage_DE.md#bundle-harness)): Ein Disk-Image wird nicht mehr ganz ausgepackt. Eine ext2/3/4-Partition (das Rootfs eines Boards) liest der eigene schreibgeschützte Leser des Frameworks an Ort und Stelle (`orchestrator/utils/ext4_read.py`: MBR und GPT, Extents und die alte Block-Map, htree-Ordner, Symlinks, 64 Bit; ohne Root, ohne Loop-Gerät, ohne fremdes Paket): erst nur ihre Ordner, um den Installer zu finden, dann nur den Ordner des Harness, den das neue `--image-path` (und das Feld im Fenster) nennen kann; eine FAT- oder NTFS-Partition geht über 7-Zip, eine nach der anderen, nach der Plattenprüfung mit ihrer genauen Größe. Die Übernahme sagt, wie viel sie vom Image gelesen hat. Ein verschlüsseltes Archiv (7z mit oder ohne verschlüsselte Namen, zip) fragt dich nach seinem Passwort, im Terminal ohne Anzeige und in **Boards > Board-Harness...** in einem Passwortfeld, höchstens drei Versuche; es erreicht 7-Zip nur über seine Standardeingabe, nie über seine Befehlszeile, gilt nur für diese eine Übernahme und wird nie aufbewahrt, protokolliert, ins Audit geschrieben oder gezeigt; ohne Terminal und für eine KI wird es abgelehnt. Ein harter Link im Harness (tar oder 7-Zip) wird eine eigene Datei mit dem Inhalt seines Ziels, darum brauchen die Prüfsumme und llmcf-install nichts Neues; einer, der aus dem Baum oder ins Leere zeigt, wird abgelehnt.
- `2026-11-07 16:15 UTC` · `v3.4.0` **Ein Harness in jedem üblichen Format, erkannt am Inhalt; 7-Zip von den Installern eingerichtet** ([Funktionen](docs/Features_DE.md#dein-agent-harness-auf-dem-board), [Design](docs/DESIGN_DE.md#deployment-auf-boards), [CLI](docs/CLI_Usage_DE.md#bundle-harness)): `llm-cli bundle harness take-in --kind archive` und **Boards > Board-Harness...** lesen das Format aus den ersten Bytes der Datei, nie aus ihrem Namen: zip, tar, tar.gz/.tgz, tar.bz2, tar.xz, tar.zst (wo Python zstd liest) und eine einzelne .gz-, .bz2- oder .xz-Datei über Python selbst; 7z, rar, iso, cpio, SquashFS, sonst zstd und Disk-Images (.img oder .bin mit MBR- oder GPT-Partitionen mit ext4, FAT oder NTFS) über 7-Zip. Jedes 7-Zip-Archiv wird zuerst aufgelistet und jeder Eintrag geprüft (absolute Pfade, `..`, Links aus dem Baum, harte Links, Geräte, FIFOs, die Grenzen für Dateien und Größe, ein doppelt genanntes Feld in der Liste), dann unter der einen Plattenregel in einen Quarantäne-Ordner ausgepackt, nur mit einer Argumentliste, geschlossenem stdin und einem Zeitlimit; das Geschriebene wird mit der Liste verglichen und der Baum noch einmal geprüft. Ein Disk-Image nimmt die Partition, die den Installer enthält, oder die mit `--image-partition` genannte, wenn es mehrere sind. Eine .bin, die kein Archiv, sondern ein Skript oder ein Programm ist (ein makeself-Installer), ist ein Harness aus einer Datei, deren Installer die Datei selbst ist. Der Pin eines Archivs ist immer die sha256 seiner Datei. Wo 7-Zip gebraucht wird und fehlt, nennt die Ablehnung das Format und die Abhilfe. `install.sh` installiert 7-Zip aus der Paketverwaltung der Familie (`7zip`; apt und dnf versuchen danach `p7zip`), `install.bat` mit `winget install -e --id 7zip.7zip`, beide nur, wenn keins da ist, und ohne die Installation je anzuhalten; `install.sh --dry-run` nennt das Paket.
- `2026-11-07 12:42 UTC` · `v3.4.0` **Dein eigener Agent-Harness auf dem Board, als root über llmcf-install ausgeführt** ([Design](docs/DESIGN_DE.md#deployment-auf-boards)): `llm-cli bundle harness take-in` übernimmt deinen Harness an einem Pin (ein Commit, die sha256 eines Archivs oder der Baum eines Ordners) und bewahrt seinen Baum mit einer Prüfsumme auf; der Baustein `harness-agent` legt den Baum mit seiner Prüfsumme im signierten Manifest und der Root-Aktion `run_harness` in ein Bündel, und llmcf-install packt ihn auf dem Board in Root-Besitz aus und prüft die Prüfsumme (derselbe Algorithmus in Python und Rust, mit gemeinsamen Testvektoren). `bundle harness dry-run` und `run` starten den eigenen Installer des Harness nach deinem Ja als root über llmcf-install (zuerst der Probelauf, „Nein“ die Vorgabe), seine Ausgabe live als reiner Text, seine Fragen von dir eine nach der anderen beantwortet (nie aufbewahrt), abgekoppelt von der SSH-Sitzung: Strg+C oder eine abgebrochene Verbindung lassen ihn laufen, und `attach` liest ab dem zuletzt gelesenen Byte weiter; `stop` beendet ihn. Der Bericht sagt fertig, fertig mit Befunden oder fehlgeschlagen nach den Rückgabewerten des Harness, was sich geändert hat (Pakete, Konten, Ports, Dateien) und was markiert ist. Dasselbe mit der Maus unter **Boards > Board-Harness...**; eine KI liest mit dem optionalen MCP-Werkzeug `harness_report` nur den bereinigten Bericht und startet, beantwortet oder stoppt nie einen Lauf.
- `2026-11-07 08:21 UTC` · `v3.4.0` **Code-Scanning mit CodeQL** ([Design](docs/DESIGN_DE.md#tests-ci-und-die-windows-fallen)): `.github/workflows/codeql.yml` prüft Python, Rust und die Workflows bei jedem Push und Pull Request auf `main` und `development`, wöchentlich und auf Abruf, mit den Abfragen `security-extended` und ohne etwas zu kompilieren. Seine Actions sind per Commit gepinnt wie in jedem anderen Workflow, der Checkout behält keine Zugangsdaten, der Job hat nur `contents: read` und `security-events: write`, und eine laufende Analyse wird nie abgebrochen. Die Ergebnisse stehen im Security-Tab des Repositorys.
- `2026-11-07 08:16 UTC` · `v3.4.0` **Ein Dev-Container für GitHub Codespaces** ([Design](docs/DESIGN_DE.md#tests-ci-und-die-windows-fallen)): `.devcontainer/devcontainer.json` richtet Python 3.13 mit uv und den gesperrten Abhängigkeiten (dem GUI-Extra und der Dev-Gruppe), Rust und Docker ein, mit Qt ohne Bildschirm. Tests und Builds laufen dort ohne lokale Einrichtung; Boards, GPUs und NPUs bleiben auf deinem Rechner.

### Geändert
- `2026-12-23 00:49 UTC` · `v3.4.0` **Ein grünes Update der Abhängigkeiten landet per Fast-Forward auf `development`, ohne Branch und Pull-Request** ([Entscheidung](docs/DESIGN_DE.md#decision-round-158), [Mitwirken](CONTRIBUTING_DE.md)): Tests und pip-audit des wöchentlichen Laufs bestanden, aber GitHub lässt den Workflow keinen Pull-Request öffnen. Jetzt checkt jeder Job denselben Commit von `development` aus, und der letzte committet das Update darauf und pusht ohne Force, also landet es nur als Fast-Forward; danach startet er CI, CodeQL und Security auf `development`. Eine Ausnahme der Wartezeit, die der Lauf entfernt, nimmt ihren Kommentar mit. Damit kommen uv 0.13.17, anthropic 2.22.0, openai 3.72.0, huggingface-hub 2.8.0 und weitere Updates.
- `2026-12-19 22:31 UTC` · `v3.4.0` **Dependabots Updates auf `development` übernommen, mit den neuesten Versionen nach der Wartezeit von 5 Tagen und ty 1.5.0** ([Mitwirken](CONTRIBUTING_DE.md#2-abhängigkeiten), [Design](docs/DESIGN_DE.md#tests-ci-und-die-windows-fallen), [Entscheidung](docs/DESIGN_DE.md#decision-round-152)): Die zwei Pull Requests von Dependabot waren rot, weil sie Versionen anheben, aber lassen, was daraus folgt. Der Lock kommt jetzt aus `uv lock --upgrade`, die vier Exporte und das Abhängigkeits-Manifest neu erzeugt; unter anderem filelock 4.6.0 (die offenen Dependabot-Alarme zu filelock sind alle ab 4.3.0 behoben), huggingface_hub 2.7.0, fastembed 0.10.0 (`fastembed>=0.10.0,<0.11`; die Modelle, die die Wissensbasis nutzt, sind darin unverändert), anthropic 2.21.0, openai 3.69.0, pydantic 2.14.4, pypdf 7.4.0, PySide6 6.12.1 und das ACP-SDK 1.1.0. CI und Dev-Container nutzen uv 0.13.15, das uv der Resolve-Gruppe, und die Actions setup-uv 10.4.2 und CodeQL 4.39.7 (GHSA-r4rr-x8p7-qv2x). Der Typprüfer ist ty 1.5.0, die neueste Version, innerhalb seiner Wartezeit über einen datierten Eintrag in `exclude-newer-package` in `pyproject.toml` übernommen, der am 2026-12-22 endet. Er fand eine Lücke: Die Anmelde-Meldung eines Agenten aus ACPs instabilem Teil (`auth/status_update`) wird jetzt angenommen und ändert nichts, da sich das Framework bei keinem Agenten anmeldet. Das ACP-SDK 1.1.0 folgt ACPs Schema 1.35, dessen Client-Seite von MCP über ACP nur `mcp/message` behält: Die Antworten des Clients auf `mcp/connect`, `mcp/disconnect` und die MCP-Meldung, die niemand mehr sendet, sind entfernt; `mcp/message` wird wie bisher abgelehnt.
- `2026-12-15 15:14 UTC` · `v3.4.0` **Die Uninstaller entfernen auch das Konto `llmcf`, nach einem eigenen Ja; die Daten der Personen bleiben** ([Design](docs/DESIGN_DE.md#secrets-anmeldung-und-konten), [Entscheidung](docs/DESIGN_DE.md#decision-round-146)): Die Installer schreiben das Konto in das Manifest der Installation, wenn es ihr eigenes ist (unter Linux an seinem Kommentar erkannt, unter Windows an seiner Beschreibung; ein Konto `llmcf` ohne sie wird nie angerührt), und der Uninstaller fragt nach dem Dienst danach, mit Nein als Vorgabe, nie solange der Dienst noch da ist. Unter Linux wird es mit `userdel` entfernt; die Gruppe `llmcf` der gemeinsamen Installation, die `userdel` mitnimmt, wenn niemand sonst in ihr ist, kommt mit ihrer Nummer zurück, und `/var/lib/llmcf` gehört danach root, so besitzt ein später angelegtes Konto mit derselben Nummer nie die Daten. Unter Windows gehen seine Benutzerrechte in der lokalen Sicherheitsrichtlinie, seine SID in den Rechten der Daten, des Protokolls des Dienstes, der Installation und ihres Pythons, sein Eintrag für den Anmeldebildschirm und sein aufbewahrtes Passwort mit. Eine neue Installation legt das Konto wieder an: Unter Windows hat es eine neue SID, also gibt der Installer dem Konto jetzt bei jedem Lauf sein Recht auf den Ordner jeder Person (diese Ordner kappen die von der Wurzel geerbten Rechte, und ein neu angelegtes Konto hätte sie nicht mehr erreicht). Die Uninstaller nennen das Konto am Ende nur, solange es da ist. Zwei Tests des vorigen Eintrags scheiterten unter Windows, weil sie `os.name` änderten, das auch `pathlib` liest; sie wählen das System jetzt an der einen Stelle, an der der Code danach fragt.
- `2026-12-15 13:14 UTC` · `v3.4.0` **Die Uninstaller entfernen den Dienst `llmcf-store` immer, den die Installer jetzt in das Manifest der Installation schreiben** ([Design](docs/DESIGN_DE.md#secrets-anmeldung-und-konten), [Entscheidung](docs/DESIGN_DE.md#decision-round-146)): Der Dienst läuft mit dem Python der Installation, und eine neue Installation richtet ihn wieder ein, also geht er mit der Installation, zuerst und ohne eigene Frage (unter Linux seine systemd-Unit, unter Windows der NSSM-Dienst und seine Kopie von NSSM; `sc.exe`, wenn das Manifest nicht lesbar ist). Nur der eigene Dienst des Frameworks lässt sich in einem Manifest nennen. Das Konto `llmcf` und die Daten der Personen bleiben, und die Uninstaller sagen, wie man sie von Hand entfernt.
- `2026-12-15 08:26 UTC` · `v3.4.0` **filelock 4.4.2 und uv 0.13.13, die neuesten Versionen nach der 5-Tage-Frist; die CI prüft das Lock mit demselben uv, das es schreibt** ([Mitwirken](CONTRIBUTING_DE.md#2-abhängigkeiten)): Der Maintainer will, wo möglich, immer die neueste Version. `pyproject.toml` verlangt `filelock>=4.4.2,<5` (erlaubt war 4.2.8, mit 30 bekannten Schwachstellen, behoben in 4.3.0) und `uv>=0.13.13,<0.14` in der Resolve-Gruppe; das Lock, die vier Exporte und `configs/project_dependencies.yml` nehmen beide. `uv lock --check` in der CI und der Dev-Container nutzten uv 0.11.32, während der geplante Update-Lauf das Lock mit dem uv der Resolve-Gruppe schreibt (bisher 0.13.9), und die beiden schreiben das Lock in verschiedenen Formaten (Revision 3 und 5): Das Lock im Repository kam vom älteren uv, das jedes Update-Laufs vom neueren, also hing das getestete Lock davon ab, wer es zuletzt geschrieben hatte. CI und Dev-Container nutzen jetzt uv 0.13.13, die Version der Resolve-Gruppe, und ein Test hält die drei gleich. Die 5-Tage-Frist bleibt: filelock 4.5.x und 4.6.x und uv 0.13.14 und 0.13.15 sind jünger und kommen mit dem wöchentlichen Update-Lauf, sobald sie vorbei ist. pip-audit findet keine bekannte Schwachstelle; sonst ändert sich nichts im Lock.
- `2026-12-08 17:07 UTC` · `v3.4.0` **Die Quell-Tarballs der Laufzeit-Schicht haben eine zweite Adresse und stehen auf den neuesten Versionen** ([Design](docs/DESIGN_DE.md#build-pipeline-und-target-module), [Entscheidung](docs/DESIGN_DE.md#decision-round-141)): busybox und util-linux kommen von Debians Original-Tarballs auf deb.debian.org, wenn ihr eigener Server nicht antwortet (seit 2026-12-06 sind vier von sieben CI-Läufen nur gescheitert, weil busybox.net nicht antwortete); ein Mirror wird erst nach einem Byte-Vergleich eingetragen, und der eine sha256-Pin entscheidet für jede Adresse, also kann ein Mirror nie andere Bytes bringen. Gibt keine Adresse die Datei, nennt der Fehler jede Adresse und den Grund. Der Weg `build`, das `scripts/runtime_toolbox.py` der CI und die Quellen des Werkzeugsatzes im Vorrat eines Builds versuchen die Adressen alle der Reihe nach. busybox geht von 1.37.0 auf 1.38.0 und util-linux von 2.40.4 auf 2.42.4; libcap-ng 0.8.5 ist die neueste und hat keine zweite Quelle mit denselben Bytes. Die drei Pins stehen jetzt als `source-pin` in `python scripts/versions_report.py`. Ein Vorrat des Werkzeugsatzes von vor dieser Änderung fragt nach seinen Quellen neu, weil sich die Pins geändert haben.
- `2026-12-03 22:40 UTC` · `v3.4.0` **Die Vision-Engine ohne tokio** ([Design](docs/DESIGN_DE.md#auf-dem-board-gateway-sprache-und-mcp-geplant)): `llmcf-detect` bedient HTTP mit `tiny_http` 0.12 und den Threads der Standardbibliothek, wie das Projekt chimera des Maintainers: jede Anfrage in einem eigenen Thread, höchstens 16 zugleich (eine weitere bekommt 503), die Inferenz im Thread der Anfrage, die Quelle in einem eigenen Thread, das neueste Ergebnis über einen Mutex und eine Bedingungsvariable geteilt, und den Ereignisstrom schreibt die Engine selbst als Stücke, jedes sofort gesendet (der eigene Stück-Schreiber von tiny_http hält 8 KiB zurück, was jedes Ereignis verzögern würde). tokio, hyper, hyper-util, http-body-util und bytes haben die Engine verlassen; das Gateway behält sie, weil tiny_http TLS nur mit rustls 0.20 bietet. Antworten, Statuscodes, Grenzen und der Ereignisstrom sind wie vorher; die End-to-End-Tests durch das Gateway laufen unverändert durch. tiny_http setzt selbst keine Lese-Zeitgrenzen: Die Engine lauscht nur auf dem Loopback, und das Gateway, ihr einziger Client, behält seine Zeitgrenzen. Die erzeugte Abhängigkeitsliste nennt tiny_http und seine vier Crates.
- `2026-11-27 20:47 UTC` · `v3.4.0` **Das Entfernen des Vertrauens zu einem Board bietet auch seine gespeicherten Dateien an, und neuer toter Code lässt die CI scheitern** ([CLI](docs/CLI_Usage_DE.md#deploy-devices), [CONTRIBUTING](CONTRIBUTING_DE.md#5-lint--und-sicherheitsprüfungen)): Nach `llm-cli deploy devices remove` oder **Vertrauen entfernen...** werden die gespeicherte Probe, die Deploy-Einstellungen und die Messung des Boards gelistet und gehen nach deinem Ja, in den Papierkorb oder endgültig („Nein“ behält sie). Der Lint der CI führt `scripts/dead_code.py` aus (vulture über `orchestrator` und `scripts`): Eine ungenutzte Funktion, Methode oder Klasse lässt ihn scheitern, außer `configs/vulture_allowlist.py` führt sie mit ihrem Grund.
- `2026-11-27 14:08 UTC` · `v3.4.0` **Die Roadmap nennt nur noch, was offen ist** ([Roadmap](docs/ROADMAP_DE.md)): Jeder gebaute Teil hat seine Zeile verlassen, wie es die eigene Regel der Roadmap sagt; jeder steht in diesem Changelog unter der Version, in der er landete. Unter anderem das eine Log (Schritte 1 bis 5), das Abarbeiten von totem Code und zweiten Systemen, der Schalter des Enterprise-Modus, die Sprach- und Bildrouten und der Planer des Gateways, die Übernahme eines Harness, Ditto als Lotse (Schritte 1 bis 4), Teil 1 der Phase 2 des Archivs, die Platzhalter für Secrets und der Bericht des Filters. Was von einer Zeile fehlt, bleibt, mit seinem Design-Link.
- `2026-11-26 18:40 UTC` · `v3.4.0` **Jede Aufgabe an einer Stelle** ([Design](docs/DESIGN_DE.md#tests-ci-und-die-windows-fallen)): Was neben der ersten eine zweite Umsetzung hatte, geht jetzt über die erste: Größen über `utils/sizes.format_size` (die Wissens-Snapshots und der Chat-Bereich hatten eigene Formatierer: das Snapshot-Fenster, die Snapshot- und Export-Zeilen der CLI und Mojos Zeilen zur Wissensbasis zeigen jetzt kB, MB und GB wie überall sonst, in der Sprache des Fensters; „Chat leeren“ zeigt die genauen Bytes mit der Größe), der Ordner pro Benutzer über `disk_plan.state_dir`, Mojos Zeile zu Podman über `docker_engine.podman_note`, ein `one_line` im Kern (`feed_words`), die Download-Optionen, die ein Build auf OFF hält, über `recipe.download_options_off`, und was der LLM-Client wiederholt, über das eigene Merkmal `retryable` jedes Fehlers. 6 neue Tests (`tests/test_one_place_each.py`).
- `2026-11-24 16:55 UTC` · `v3.4.0` **Der Deploy vertraut dem Schlüssel eines Boards wieder über seinen Deployment-Manager** ([Design](docs/DESIGN_DE.md#ssh-host-schlüssel-und-das-paket-remote)): `llmcf deploy run` und der Deployment-Tab lesen den Host-Schlüssel des Boards mit `DeploymentManager.host_key_status` und speichern einen Schlüssel, dem du vertraut hast, mit `DeploymentManager.trust_host` und dem `PersonChannel` deines Kanals, den das Vertrauen bei der ersten Verbindung (`pairing.first_use`) jetzt als den Schreiber nimmt, den es aufruft; er endet im selben Schreiber mit derselben Audit-Zeile wie bisher, und ein Schlüssel, den eine Kopplung gepinnt hat, behält seine Antwort „pinned“. `trust_host` ist nicht mehr veraltet, und nur die CLI und der Host-Key-Schritt des GUI rufen es auf; die Probe des Builders liest und vertraut wie bisher. Was du siehst, ändert sich nicht. 8 neue Tests (`tests/test_deploy_trust_step.py`).
- `2026-11-24 11:32 UTC` · `v3.4.0` **Der Lint der CI lehnt auch ungenutzte Importe ab** ([CONTRIBUTING](CONTRIBUTING_DE.md#5-lint--und-sicherheitsprüfungen)): Ruff in `ci.yml` prüft neben Syntaxfehlern und undefinierten Namen auch `F401`, also kann ein Import, den nichts nutzt, nicht mehr bleiben. Die ungenutzten Importe in `orchestrator/` und `tests/` sind weg, jeder geprüft: Keiner stand für eine fehlende Prüfung (der Host-Key im Builder und beim Deploy wird über `gui/host_key.py` und `remote/trust.py` geprüft). Weg sind auch die acht Importe, die Module nur hielten, damit Tests `shutil.disk_usage`, `os.stat` oder `threading` über sie ersetzen konnten (`runtime/bench.py`, `gui/chat_window.py`, `Core/mojo/checks/disk.py`, `Core/self_healing_manager.py`, `Core/hf_hub.py`, `tools/tools_status.py`, und `runtime/llama_server.py`, wo es nicht markiert war): Die Tests ersetzen sie jetzt direkt.
- `2026-11-23 15:02 UTC` · `v3.4.0` **Ein Push auf `development` oder `main` bricht keinen laufenden Workflow-Lauf mehr ab, und der Sicherungszweig `gate` ist weg** ([CONTRIBUTING](CONTRIBUTING_DE.md#9-commits-und-pull-requests), [Design](docs/DESIGN_DE.md#repository-schichten-und-konsolidierung)): `ci.yml`, `security.yml`, `docker.yml`, `framework-container.yml` und `retrieval-eval.yml` setzen `cancel-in-progress` auf `development` und `main` auf false (Pull-Requests und andere Zweige brechen den älteren Lauf weiter ab), nachdem ein Push einen Lauf Minuten vor dem Ende seines Windows-Jobs abgebrochen hatte. GitHub hält je Gruppe weiter nur einen wartenden Lauf, darum wartet ein Push, bis kein Lauf des Repositorys mehr läuft oder wartet. `gate` wurde gelöscht: Fertige Arbeit geht gleich nach `development`, und auf GitHub gibt es nur noch `main`, `development` und `deps/update`.
- `2026-11-23 13:30 UTC` · `v3.4.0` **Die GPU-Vorlage und der Opt-in eines vorgebauten CUDA-Images funktionieren auch mit der nächsten CUDA- und Ubuntu-Version** ([Entwicklerhandbuch für Module](docs/Module_Developer_Guide_DE.md#52-cuda-in-der-gpu-vorlage), [Design](docs/DESIGN_DE.md#targets-hardware-und-vorlagen)): Der Opt-in nahm nur `-devel-ubuntu22.04`- und `-ubuntu24.04`-Images; jetzt nimmt er jedes per Digest festgelegte `nvidia/cuda:X.Y.Z-devel-ubuntuYY.MM`-Image (auch die Variante `-cudnn-devel`), für dessen Ubuntu-Version `configs/llama_runtime.yml` eine Basis festlegt, und eine Ablehnung nennt die Versionen, die der Katalog festlegt, statt einer festen Liste. Basis-Images, `CUDA_VERSION`, sha256 des Manifests, Komponenten, Redist-Adresse und Opt-in-Beispiel der GPU-Vorlage sind jetzt Festlegungsstellen neben der llama.cpp-Festlegung (`scripts/llama_cpp_pin.py check --local` listet sie): Jede muss das Neueste des Katalogs sein, das passt (die neueste Ubuntu-Basis; das neueste Toolkit für x86-64-Linux, dessen nvcc den gcc dieser Basis nimmt), sodass ein neueres im Katalog einen Test scheitern lässt, bis die Vorlage nachzieht. Neue Tests in `tests/test_build_recipe.py` und `tests/test_target_template.py`.
- `2026-11-23 16:00 UTC` · `v3.4.0` **Die GPU-Vorlage folgt den neuesten Versionen, die funktionieren: Ubuntu 26.04 und CUDA 13.4.2** ([Leitfaden für Modulentwickler](docs/Module_Developer_Guide_DE.md#52-cuda-in-der-gpu-vorlage), [Design](docs/DESIGN_DE.md#targets-hardware-und-vorlagen)): `targets/_template/Dockerfile.gpu` baut in beiden Stufen auf Ubuntu 26.04 (glibc 2.43, gcc 15.2, Python 3.14), per Digest festgelegt, und nimmt CUDA 13.4.2 aus den Redist-Archiven von NVIDIA (das neueste Toolkit des Katalogs), statt Ubuntu 22.04 und CUDA 12.9.1; `configs/llama_runtime.yml` bekommt die Build-Basis `ubuntu-26.04`, und der Pull Request von Dependabot dafür wird auf diesem Branch repariert, wie am 2026-11-09 entschieden. Der ausdrückliche Opt-in eines vorgebauten NVIDIA-Images nimmt jetzt `-devel-ubuntu22.04`- und `-devel-ubuntu24.04`-Images, per Digest festgelegt; der Generator setzt `CUDA_VERSION` aus dem Tag des Images und stellt die Laufzeitstufe auf dieselbe Ubuntu-Version (die Python-Umgebung wird kopiert und muss passen). CUDA 13 bedient GPUs unter Compute Capability 7.5 nicht (GTX-10er-Serie, Pascal, Volta): Ein älteres Toolkit kommt in die `docker.build_args` des Moduls. Nicht durch einen GPU-Build geprüft. Die Regel „das Neueste, das funktioniert“ gilt für alles, was eine Versionsnummer hat (ROADMAP-Zeile „Step 7“).
- `2026-11-23 14:00 UTC` · `v3.4.0` **Das Agent-Client-Protocol-SDK 1.0.0 (der Pull Request von Dependabot), so genutzt, wie seine Entwickler es vorsehen** ([Design](docs/DESIGN_DE.md#acp-agent-ditto-in-editoren)): Der Bereich von `agent-client-protocol` ist jetzt `>=1.0.0,<2`. Das SDK 1.0.0 hat seine Hilfsfunktionen (`acp.helpers`, `acp.text_block`) entfernt, weil seine Modelle die Typfelder selbst füllen; das Framework baut jede Nachricht jetzt direkt aus `acp.schema`, ohne Adapter. Die Anmeldemethoden folgen dem veröffentlichten ACP v1: `terminal` und `agent` (der Standard); die `env_var`-Methode des SDK 0.12 gehört nicht zu v1, darum fragt das Agenten-Fenster dafür nicht mehr nach Schlüsseln und die Kommandozeile fragt sie nicht mehr ab (**Schlüssel speichern...** und `llm-cli agents login NAME --variable VARIABLE` bleiben). Das SDK liest eine ohne `type` gesendete Methode auch als Terminal-Methode, darum zählt der Client `type` nur, wenn der Agent es gesendet hat: Es wird kein Anmeldebefehl gestartet, den niemand angeboten hat. Die ACP-Tests bestehen auf 1.0.0 (der Fake-Agent der Tests baut seine Nachrichten auf den Klassen des SDK); 4 neue Tests (`tests/test_acp_sign_in_methods.py`).
- `2026-11-23 13:30 UTC` · `v3.4.0` **Python-Abhängigkeiten: die Gruppe der Minor- und Patch-Versionen (der Pull Request von Dependabot, mit neu erzeugten Lock-Dateien)**: anthropic 2.10.0, click 8.5.1, paho-mqtt 2.2.0, pydantic 2.14.3, pydantic-core 2.50.4, ruff 0.17.5 und uv 0.13.9. Dependabot ändert nur `uv.lock`, woran die Lock-Prüfung scheitert; `uv.lock` wurde mit dem gepinnten uv neu erzeugt und die vier Requirements-Exporte daraus. Die volle Suite besteht mit diesen Versionen.
- `2026-11-10 16:02 UTC` · `v3.4.0` **Eine llmcf-Installation für mehrere Personen, jetzt eingeschaltet** ([Design](docs/DESIGN_DE.md#installer-plattformen-und-abhängigkeiten)): Das Framework erklärt, dass es nichts in eine installierte Kopie schreibt (`INSTALL_READ_ONLY = True` in `orchestrator/__init__.py`), also gibt `install.sh` die Installation an `root:llmcf`, für die Gruppe lesbar und ausführbar und für keines ihrer Mitglieder beschreibbar, und ein zweites Konto auf dem Rechner bekommt nur seinen eigenen Teil.
- `2026-11-10 15:17 UTC` · `v3.4.0` **Mehrere Personen können eine Installation nutzen: Das Framework schreibt nicht mehr in eine installierte Kopie** ([README](README_DE.md#wo-deine-dateien-liegen), [CLI](docs/CLI_Usage_DE.md#config-take-over), [Design](docs/DESIGN_DE.md#installer-plattformen-und-abhängigkeiten)): Eine installierte Kopie (ohne `.git`) teilen sich alle, die llmcf auf dem Rechner nutzen, und sie bleibt, wie der Installer sie hinterlassen hat, auch wenn dein Konto hineinschreiben könnte. Dein Einstellungsordner, der Build-Ordner des Frameworks, der Cache, Modelle, Datensätze und Logs liegen standardmäßig in `~/.llm-framework` (`LLM_FRAMEWORK_HOME`; unter Windows `%USERPROFILE%\.llm-framework`); Targets, die du anlegst (Modul-Assistent, `llm-cli module create`, Ditto, `create_target_module`), und Target-Packs, die du installierst, kommen in deinen eigenen Target-Ordner `~/.llm-framework/targets` (neue Einstellung `user_targets_dir`), Packs für Rezepte, Wissen und Bausteine und deine eigenen Bausteine nach `~/.llm-framework/community/`. Die Target-Verwaltung, der Builder, `llm-cli targets list`, Builds und die KI-Werkzeuge lesen deine Targets nach den mitgelieferten, und ein neues Target bekommt nie die ID oder den Namen eines mitgelieferten; die Targets einer anderen Person gehören ihr allein. Nur ein Git-Checkout, in den dein Konto schreiben darf (die Arbeitskopie beim Entwickeln), behält seine Daten wie bisher in sich. Was eine frühere Version im Installationsordner abgelegt hat (`configs/config.yml` und der alte Tresor, `output/`, `cache/`, `models/`, `datasets/`, `logs/`, Targets, die die Installation nicht mitliefert, `community/`), wird einmal angeboten: Die GUI fragt bei ihrem ersten Start (deine eigenen Dinge in einer Frage, Dinge, die vielleicht einem anderen Konto gehören, in einer zweiten, Nein als Vorgabe beider, ein Nein wird nicht erneut gefragt), der erste CLI-Befehl nennt `llm-cli config take-over` (`--yes`, `--others`), das sie jederzeit verschiebt. Nichts wird überschrieben (hast du einen Namen schon, kommt die Kopie nach `from-installation/`) und nichts gelöscht (jedes Ding wird zuerst kopiert; das Original bleibt, wenn die Installation schreibgeschützt ist). Das Container-Image hält deine Targets im Volume (`LLM_FRAMEWORK_USER_TARGETS_DIR=/data/targets`). Die Hälfte des Installers für eine geteilte Installation (die Gruppe `llmcf`, der gemeinsame Teil im Besitz von root) ist noch geplant.
- `2026-11-09 23:40 UTC` · `v3.4.0` **Die Dev-Werkzeuge enthalten pytest-xdist** ([Design](docs/DESIGN_DE.md#tests-ci-und-die-windows-fallen)): `python -m pytest -n auto` verteilt einen lokalen Lauf oder einen Codespace auf alle Kerne; es steht in `pyproject.toml`, `uv.lock` und `requirements-dev.txt` und ist darum nach jedem Neuaufbau aus dem Lock da. Die CI führt die Suite weiter einen Test nach dem anderen aus. Tests hängen nicht mehr davon ab, was vor ihnen im selben Prozess lief: Jeder bekommt die geteilte Konsole der CLI neu (breit, sofern er `COLUMNS` nicht setzt), denn eine von einem früheren Test gemachte behielt dessen Breite und schnitt die Tabelle eines späteren ab, und der Test der GUI-Brücke für einen veralteten Socket macht sich einen kurzen Ordner, denn unter einem langen temporären Pfad landete der Socket woanders, ebenso der Test, der einen GPG-Schlüssel erzeugt, dessen Agent-Socket sonst einen zu langen Pfad bekam; der GUI-Test des Framework-Doku-Index nimmt den Bericht seines Workers entgegen, bevor er endet, der sonst in einem späteren Wissens-Test auftauchte.
- `2026-11-09 22:54 UTC` · `v3.4.0` **Der Bauplan der Vision-Engine steht im Design** ([Design](docs/DESIGN_DE.md#bauplan-die-vision-engine-llmcf-detect), [Roadmap](docs/ROADMAP_DE.md)): Bevor `llmcf-detect` gebaut wird, sagt das Design, wie: ein Rust-Programm auf dem Board hinter dem Gateway, Rockchips NPU-Laufzeit über ihren absoluten Pfad geladen, hinter einem Trait mit einer nachgebauten NPU für die Tests, eine Modellkarte, vom Rockchip-Target-Modul geschrieben und in Python und Rust geprüft, die Auswertungsarten in Gruppen, die Bildquellen mit nur dem neuesten Bild, JSON, Ereignisse und MJPEG-Video über den Baustein `vision-rknn-detect`, die Einrichtung durch den Board-Installer als typisierte Root-Aktionen, der Build für aarch64 mit glibc 2.31 und die Tests ohne Board und die Sicherheit. Die Roadmap-Zeile „Vision auf der NPU“ ist jetzt vier Schritte und die Zeilen, die auf ein Board warten.
- `2026-11-09 20:23 UTC` · `v3.4.0` **Der Leser für Disk-Images bleibt als ungenutztes Feature** ([Design](docs/DESIGN_DE.md#deployment-auf-boards)): Ein Harness wird immer aus seinem Repository aufgesetzt, also nutzt heute nichts den Leser für Disk-Images; er funktioniert und bleibt, und das Design beschreibt, wie er einen Harness aus einem Image holen würde, falls das je gebraucht wird.
- `2026-11-09 19:25 UTC` · `v3.4.0` **Das Design beantwortet die offenen Fragen der Roadmap; CodeQL behält seine Funde als Dateien** ([Design](docs/DESIGN_DE.md#decision-round-69), [Roadmap](docs/ROADMAP_DE.md)): im Design geplant, jeweils bei seinem Baustein: ein Einstellungsfenster, Datei > Einstellungen..., für die Sprache, Dittos Optionen, das Sprachmodell mit seinen Schlüsseln und der Anmeldung und das Update, wobei die alten Menüeinträge seine Seiten öffnen und jede Einstellung weiter über die CLI möglich bleibt, weil alles in llmcf sowohl über die GUI als auch über die CLI geht; ein Harness aus einem Container-Image genommen und direkt auf dem Board installiert; der Leck-Scan als Skript des Repositorys, das selbst nichts enthält, was wie ein Geheimnis aussieht, und trotzdem nichts durchlässt; Kameramodule von Raspberry Pi auf Rockchip-Boards über das Kamera-Overlay des Board-Herstellers und die Raspberry Pi AI Camera (IMX500) auf Raspberry-Pi-Targets über den eigenen Stack von Raspberry Pi und auf Rockchip-Boards als zuerst geprüfte Portierung; unfertige Arbeit regelmäßig auf den vorübergehenden Zweig `gate` gesichert; die idempotenten Installer als Updater für alles, der Installer des Hosts für llmcf und seine Abhängigkeiten und der Installer des Bündels für das, was er auf einem Board installiert, wobei der geplante Update-Orchestrator entfällt (er wurde nie übernommen). Das Design sagt außerdem, dass Ditto und Mojo nur in llmcf leben und ein Board per SSH prüfen und reparieren dürfen, aber nie darauf laufen, dass das Gateway des Boards kein eigenes Verhalten für Sprache hinzufügt und Ströme als Ströme weiterreicht, dass Disk-Images keinen Anwendungsfall haben (ein Harness wird sauber aus seinem Repository aufgesetzt; der gebaute Leser bleibt, solange der Maintainer ihn nicht entfernt) und dass Qdrant Edge ein Versionsbereich bleibt. Die offenen Fragen der Roadmap sind beantwortet, eine neue fragt, ob der Leser für Disk-Images entfernt wird, und Zeilen für das Einstellungsfenster, den Harness aus einem Container-Image, den Leck-Scan und die AI Camera kamen dazu. Gebaut: CodeQL behält seine Funde außerdem 14 Tage als SARIF-Dateien im Workflow-Artefakt `codeql-sarif-<Sprache>`; die Log-Zeilen der Secret-Verwaltung nennen den gespeicherten Eintrag nicht mehr, was CodeQL als Loggen sensibler Daten im Klartext gefunden hatte; Docker in Docker des Dev-Containers nutzt `"moby": false` und installiert Docker CE aus dem eigenen Repository von Docker, weil Debian trixie keine moby-Pakete hat.
- `2026-11-09 19:00 UTC` · `v3.4.0` **Das Design beantwortet sechs frühe Fragen, und Entscheidungen werden als Erklärungen geschrieben** ([Design](docs/DESIGN_DE.md#decision-round-68), [Roadmap](docs/ROADMAP_DE.md)): Lizenz und Vorbehalt der Seite entscheiden, was von öffentlichen Inhalten behalten und geteilt wird, wie gebaut; das Wissen der Community ist als Download geplant, den die Person einschaltet, neben den signierten Paketen, mit einem signierten Feld des Community-Index, über das der Maintainer das Angebot jederzeit wählt; der Host behält Python 3.11 bis 3.14 ohne Festlegung auf 3.12; airllm ist als Option nach einer Evaluation geplant; jedes Modell behält sein eigenes Kontextfenster mit Verdichtung, ohne festen 1M-Standard; das 2B-Modell mit 2 Bit soll wie jede 2-Bit-Stufe erst nach bestandener Evaluation angeboten werden. Die sechs Fragen verließen die offenen Fragen der Roadmap, und ihre Zeilen für die 2-Bit-Sperre, airllm und das Herunterladen des Wissens kamen dazu oder wurden erweitert. Der Dokumentations-Baustein des Designs sagt jetzt, dass jede Entscheidung bei ihrem Baustein als zusammenhängender Text mit Was, Wie und Warum geschrieben wird, nie als Stichworte.
- `2026-11-09 18:47 UTC` · `v3.4.0` **Dependabot darf jede Ubuntu-Version vorschlagen** ([Design](docs/DESIGN_DE.md#tests-ci-und-die-windows-fallen)): `.github/dependabot.yml` ignoriert keine großen und kleinen Ubuntu-Sprünge mehr; ob LTS oder nicht, spielt keine Rolle mehr. Ein Sprung, der die Paarung der GPU-Vorlage mit CUDA bricht, macht die CI rot und wird auf seinem Zweig korrigiert, bevor er gemergt wird. Dazu geplant: Deep Ingest unter einer Delegation, nur für die Startadressen, die sie nennt.
- `2026-11-09 18:19 UTC` · `v3.4.0` **Die Entscheidungen vom 13. Dezember 2025 bis 11. Oktober 2026 stehen im Design, und das ganze Gespräch ist ausgewertet** ([Design](docs/DESIGN_DE.md#decision-before-rounds), [Roadmap](docs/ROADMAP_DE.md#offene-fragen-an-den-maintainer)): Jede Entscheidung vom Beginn des Gesprächs bis zu den nummerierten Runden, die `docs/DESIGN_DE.md` nicht oder nur teilweise nannte, steht jetzt an ihrem Baustein (was, wie, warum): darunter, dass die Person für Dittos Arbeit nie einen Prompt schreiben muss, ein 2-Bit-Modell erst nach bestandener Evaluation, ein großer Kontext und Prompt-Caching als Standard, wo der Anbieter sie bietet, nichts auf MCP-Sampling gebaut, die ersten Targets mit dem Ryzen Z1 Extreme unter Windows und Linux (ROCm auch über inoffizielle Umwege) und die NVIDIA-Extras (vLLM AWQ und GPTQ, EXL3, ein natives Windows-Deployment), neu recherchierte Formate als Kandidaten, LoRA-Adapter, ein eigener schlanker LoRA-Trainer mit Ideen von Unsloth nur im Rahmen seiner Lizenz, große Modelle, die Prüfung vor dem Build, Targets über ID oder Ordnernamen gefunden, die Shell-Rückfälle der Probe, die Anmeldung je Zugangsart mit Gerätecode, der Schlüssel eines eigenen Servers an seine Adresse gebunden, Heilungswissen über die Community geteilt ohne persönliche Daten, `docker.yml`, die adversariale Prüfung und die Arbeitsregeln (fremder Code nur gelesen, nie ausgeführt; nach Zugangsdaten fragen; kein Entfernen unfertigen Codes ohne Zustimmung; nummerierte Fragen; eine Pause nach einer Übergabe). Die Roadmap hat die neuen Zeilen und sechs offene Fragen, wo eine frühe Antwort und das heutige Design voneinander abweichen (öffentliche Inhalte und Lizenzen, ein selbst heruntergeladenes Community-Archiv, die alte Festlegung auf Python 3.12, airllm, ein fester 1M-Kontext, das 2B-Modell mit 2 Bit). Das Entscheidungsprotokoll hat einen Eintrag für die Zeit vor den Runden, der Eintrag der ersten Runde nennt ihre sechs Fragen und Antworten aus dem Gespräch, und die Einleitung des Protokolls sagt, dass das Gespräch vollständig ausgewertet ist, vom 13. Dezember 2025 bis zum 9. November 2026.
- `2026-11-09 17:55 UTC` · `v3.4.0` **Das Entscheidungsprotokoll ist aus dem Gespräch vom 11. Oktober bis 6. November neu aufgebaut** ([Design](docs/DESIGN_DE.md#entscheidungsprotokoll)): Das Entscheidungsprotokoll des Designs hatte die Runden dieser Wochen aus dem Repository rekonstruiert, ihre Fragen und Antworten als verloren bezeichnet und für viele keinen Eintrag. Jede Runde dieser Zeit hat jetzt ihren eigenen Eintrag aus dem Gespräch: das Datum, jede Frage mit ihren Möglichkeiten und der Empfehlung des Assistenten, die Antwort des Maintainers (kurze auf Deutsch zitiert), die Entscheidungen, die folgten, was der Assistent ohne Widerspruch entschied, und was eine spätere Runde ersetzte. Einträge, die eine Runde falsch beschrieben, sind berichtigt, Entscheidungen ohne Nummer stehen unter ihrem Datum, und die Einleitung des Protokolls sagt, dass das Gespräch bis zum 11. Oktober zurück ausgewertet ist und nur, was davor liegt, weiter aus dem Repository stammt.
- `2026-11-09 17:49 UTC` · `v3.4.0` **Die Bausteine nennen jede Entscheidung vom 11. Oktober bis 6. November** ([Design](docs/DESIGN_DE.md#bausteine-und-entscheidungen), [Roadmap](docs/ROADMAP_DE.md#offene-fragen-an-den-maintainer)): Jede Entscheidung dieser Zeit, die `docs/DESIGN_DE.md` nicht oder anders nannte, steht jetzt an ihrem Baustein (was, wie, warum): darunter die Container-Modi des Build-Images, das Angebot, wenn kein Target passt, der Ort der Board-Laufzeit als Deploy-Einstellung, die CUDA-Quellen und Build-Vorgaben der Laufzeit, die Regel des Secret-Scans zum genauen Format, Grenzen je Client, die Rückgängig-Kopie des Archivs, die Windows-Portierung der Board-Seite nach den Linux-Punkten, regelmäßige Board-Sicherungen, das Verhalten des Build-Dienstes zur Person und die Arbeitsregeln (Deutsch mit dem Maintainer, keine Kleinlichkeit bei Namen, vertrauliche Prüfung der Dokumente des Maintainers und Lizenzprüfung fremden Codes, kein `prune` über die ganze Engine, ein Testordner je Kette, die Grenzen der CI, Dependabot auf `development`, rote Läufe als Alarm, die Windows-Regeln für Ketten). Was das Design als gebaut nannte, der Code aber nicht hat, ist jetzt als geplant mit seiner Roadmap-Zeile markiert: Starten ohne Terminal, die Ditto-Konsole, der Reiter Modelle, Auto-Tuning und das fertig gebaute, signierte Gateway. Die Roadmap bekommt die Zeilen für das noch nicht Gebaute und zwei offene Fragen: Dependabots Regel für das Ubuntu der GPU-Vorlage und ob eine Delegation eine Frage von Deep Ingest beantworten darf.
- `2026-11-09 14:52 UTC` · `v3.4.0` **Das Design ist der Bauplan und hält jede Entscheidung vom 6. bis 9. November und die Arbeitsregeln fest** ([Design](docs/DESIGN_DE.md#dokumentation-und-der-bauplan), [Roadmap](docs/ROADMAP_DE.md#offene-fragen-an-den-maintainer)): `docs/DESIGN_DE.md` beschreibt jetzt das Zielsystem, auch was entschieden, aber noch nicht gebaut ist (als geplant markiert, mit seiner Roadmap-Zeile); was nicht darin steht, wurde nie entschieden. Neu darin: die Arbeitsregeln für Zweige, Commits, Pushes, CI, Lecks, Löschen, Testumgebungen und das neu angelegte Repository; main bewegt sich nur per Fast-Forward, auf das Wort des Maintainers; der Bauplan kommt vor dem Bau; die Kamera-Einrichtung der Vision-Engine nach den Anleitungen der Hersteller, ihre Ausgaben, ihr Bildweg ohne GStreamer und ihre Lieferschritte; die Ablehnungen bei der Übernahme eines Harness, seine saubere Umgebung und die Liste seines Berichts; der Updater. Die Roadmap führt die Tests auf echter Hardware als Zeilen und einen neuen Status „offene Frage“ für das, was der Maintainer noch nicht beantwortet hat. Verweise in Code und Tests nennen das Entscheidungsprotokoll des Designs („DESIGN round N“); der Changelog führt weiter nur fertige Arbeit.
- `2026-11-09 13:45 UTC` · `v3.4.0` **Die sechs Runden des Entscheidungsprotokolls vom 7. und 8. November aus dem Gespräch wiederhergestellt** ([Design](docs/DESIGN_DE.md#entscheidungsprotokoll)): Das Entscheidungsprotokoll des Designs hatte für diese Runden einen gemeinsamen, rekonstruierten Eintrag; jede hat jetzt ihren eigenen, mit den Fragen an den Maintainer, den Antworten und den Entscheidungen, die der Assistent selbst festhielt, und Design und Roadmap nennen, was fehlte: polkit als Abhängigkeit des Board-Installers, die gemeinsam gemessenen Programme mit der Aufteilung der Hardware und Lazy Loading auf kleinen Boards, die Größengrenze des KV-Stands auf der Platte, eigene Programme nur für selten genutzte Teile des Gateways und die Kamera nur für das eigene Konto der Vision-Engine.
- `2026-11-09 13:25 UTC` · `v3.4.0` **Das Entscheidungsprotokoll steht im Design, ein Eintrag je Runde** ([Design](docs/DESIGN_DE.md#entscheidungsprotokoll)): Das Entscheidungsprotokoll des Maintainers lag außerhalb des Repositorys und ist verloren; es ist jetzt der Abschnitt Entscheidungsprotokoll von `docs/DESIGN_DE.md` (englisch: Decision log in `docs/DESIGN.md`), der mit jeder neuen Runde wächst. Jede Runde hat einen Eintrag mit dem Anker `decision-round-N`, in beiden Sprachen gleich: was sie entschied und die Bausteine des Designs, in denen das jetzt steht. Die bisherigen Einträge wurden nur aus dem wiederhergestellt, was das Repository sagt (den Verweisen in Code und Tests, den Commit-Nachrichten, diesem Changelog und dem Design); wo Frage und Antwort einer Runde nicht wiederherzustellen waren, sagt der Eintrag das. Die Regel im Dokumentations-Baustein des Designs sagt dasselbe, und `tests/test_docs.py` prüft, dass beide Sprachen dieselben Einträge haben und dass jede Runde, die ein Verweis im Repository nennt, ihren Eintrag hat.
- `2026-11-09 05:51 UTC` · `v3.4.0` **Der Updater startet den Installer** ([Roadmap](docs/ROADMAP_DE.md)): `orchestrator/utils/updater.py` schreibt kein eigenes Neustart-Skript mehr und sucht kein `Setup_LLM-Framework.exe`; `UpdateManager.run(*flags)` spult einen Git-Checkout vor (nur Fast-Forward) und startet den Installer dieser Plattform (`install.sh` mit sudo, `install.bat`) mit den Schaltern der Person, etwa `--offline`. Der Installer löst bei jedem Lauf die neuesten passenden Abhängigkeiten neu auf, ein Update ist also ein weiterer Lauf von ihm. `check_for_updates()` zählt die neuen Commits des Upstreams.
- `2026-11-08 21:27 UTC` · `v3.4.0` **Abhängigkeiten sind Bereiche statt alter Festlegungen, mit 5 Tagen Wartezeit; das Lock ist aktuell** ([Mitwirken](CONTRIBUTING_DE.md#2-abhängigkeiten)): Jede Abhängigkeit in `pyproject.toml` ist ein Bereich von der getesteten Version bis vor die nächste Hauptversion (bis vor die nächste Nebenversion bei fastembed, Qdrant Edge, dem ACP-SDK, ruff, ShellCheck und uv, deren Nebenversionen brechen); `anthropic`, `openai`, `mcp`, `fastembed`, PyNaCl, aiomqtt und Paho verlieren ihre exakte Festlegung, nur `pyrage` bleibt exakt. `[tool.uv] exclude-newer = "5 days"` gilt für jedes Lock, und Dependabot wartet ebenso lange. Das Lock geht voran: pypdf 7.0.0 (Sicherheitskorrekturen; wie das Framework es nutzt, bleibt gleich und ist jetzt an einem echten PDF getestet), filelock 4.2.9, importlib-metadata 10.1.0, soupsieve 4.0, starlette 1.10.0, grpcio 1.85.1, onnxruntime 1.31.1 und weitere; pip-audit findet keine bekannte Schwachstelle.
- `2026-11-08 18:36 UTC` · `v3.4.0` **Die Arten der Bausteine sind offen, jedes Programm wird an seiner ID geplant** ([Bausteine](docs/Module_Developer_Guide_DE.md#122-blockyml)): Die Art eines Bausteins kann eine eigene sein (2 bis 32 Kleinbuchstaben, Ziffern und `-`, etwa `detect`), und jede Art außer gateway und harness ist ein Programm, das wie Sprachmodell, Spracherkennung und Bild behandelt wird: sein Speicher in der Programm-Prüfung des Plans, seine Unit vom Gateway gestartet und gestoppt (bis zu 15 Units, vom Framework und von llmcf-install gleich geprüft), zusammen oder nacheinander. `--engine` des Gateways nimmt die Bestandteil-ID des Programms (`detect=llmcf-detect.service:MB:PORT`). **Neuer Baustein...** und `llm-cli bundle block new --kind` nehmen eine solche Art. Der Plan eines Bündels aus Sprachmodell, Spracherkennung und Bild bleibt gleich.
- `2026-11-08 18:36 UTC` · `v3.4.0` **Der Gateway-Baustein 2.0.0 gibt die Routentabelle statt der Sprach- und Bildoptionen mit** ([Design](docs/DESIGN_DE.md#auf-dem-board-gateway-sprache-und-mcp-geplant)): Der Baustein `gateway-llmcf` bekommt die Datei `routes.json` (Rolle config, mit ihrem sha256 im signierten Manifest und geprüft wie jede Datei des Bündels) und startet das Gateway mit `--routes` statt `--stt-port`, `--max-audio-mb`, `--vision-port` und `--vision-ctx-size`; das Gateway lehnt diese Optionen neben `--routes` ab und bedient ohne `--routes` weiter die Routen, die es immer aus seinen Optionen bedient hat.
- `2026-11-08 16:55 UTC` · `v3.4.0` **Die Unit des Gateways hat Platz für Uploads; ein Start darf 96 Argumente haben** ([Design](docs/DESIGN_DE.md#auf-dem-board-gateway-sprache-und-mcp-geplant)): Mit Spracherkennung oder Bild wächst die Speichergrenze der Unit des Gateways um die Audio-Uploads und Bilder der Anfragen in Arbeit (114 MB statt 64 mit Spracherkennung und den Vorgaben, gemessen: 53 MB Spitze mit zwei Uploads zu 24 MB in Arbeit), und aus seiner Messung genauso. Der Start einer Komponente darf 96 statt 48 Argumente tragen (das Gateway mit seinen Sprach- und Bildoptionen und drei Programmen), im Framework und in llmcf-install gleich.
- `2026-11-07 16:15 UTC` · `v3.4.0` **Ein einfacher Ordner wird unter Windows wieder übernommen: die Ausführbar-Bits aus dem Inhalt abgeleitet** ([Design](docs/DESIGN_DE.md#deployment-auf-boards)): Wo nichts das Ausführbar-Bit festhält (ein einfacher Ordner unter Windows, ein unter Windows gepacktes zip, ein FAT-Image), ist eine Datei, die mit `#!` beginnt oder ein ELF- oder Mach-O-Programm ist, und der Installer ausführbar, jedes Mal gleich, und wie bisher in `modes.json` festgehalten. Die Übernahme sagt, dass die Bits abgeleitet wurden, und nennt, wie viele Dateien (und welche) sie markiert hat; `harness.json`, das eine KI lesen darf, behält nur die Zahl. Der Index eines git-Checkouts gibt weiter die Modi, und Linux behält die eigenen Modi seines Dateisystems, darum bleiben die gemeinsamen Baum-Vektoren und llmcf-install unverändert. Das ersetzt die Ablehnung eines einfachen Ordners unter Windows von 15:09.
- `2026-11-07 15:09 UTC` · `v3.4.0` **Ein Harness ergibt unter Windows dieselbe Baum-Prüfsumme und dasselbe Paket wie unter Linux** ([Design](docs/DESIGN_DE.md#deployment-auf-boards)): Windows kennt kein Ausführbar-Bit, darum hält die Übernahme die Modi aus der Quelle selbst (die Dateimodi von git, die Einträge des Archivs) neben dem Baum fest und nutzt sie dort statt des Dateisystems; der schreibgeschützte Ordner `.git` des Checkouts wird über die eine Entfernung des Frameworks gelöscht, die das Schreibschutz-Attribut aufhebt. Ein einfacher Ordner wird unter Windows mit seiner Abhilfe abgelehnt (den Harness über seinen git-Link oder als Archiv übernehmen); ein Ordner, der ein git-Checkout ist, nimmt die Modi aus seinem Index. Linux bleibt unverändert.
- `2026-11-07 14:30 UTC` · `v3.4.0` **Ein Harness-Schritt bietet die fehlende Root-Bereitschaft des Boards an, statt sie nur zu nennen** ([Design](docs/DESIGN_DE.md#deployment-auf-boards)): Findet `llm-cli bundle harness` oder **Boards > Board-Harness...** die Root-Bereitschaft des Boards fehlend, oder eine ältere sudo-Regel ohne die Harness-Aktionen, listet es, was die Einrichtung tut, fragt dich („Nein“ ist die Vorgabe) und führt bei Ja die eine Einrichtung der Root-Bereitschaft von `bundle prepare-root` aus (nur was fehlt: eine ältere sudo-Regel wird ersetzt, eine aktuelle bleibt) und setzt den Schritt fort. Ein zweites Mal ändert nichts und sagt das. Deine Antwort und das Ergebnis sind Zeilen im Audit-Protokoll; eine KI richtet sie nie ein.
- `2026-11-07 14:30 UTC` · `v3.4.0` **Die Aufzeichnungen eines Harness-Laufs kommen vollständig zurück, in geprüften Teilen** ([Design](docs/DESIGN_DE.md#deployment-auf-boards)): Die Grenze von 24 MiB ist weg. llmcf-install listet die Aufzeichnungsdateien mit Größe und sha256 und schickt sie in Teilen von höchstens 4 MiB; der Rechner prüft zuerst seinen freien Platz (die eine Speicherregel), liest Teil für Teil in den Ordner des Laufs, liest nach einer abgebrochenen Verbindung ab dem letzten guten Teil weiter, prüft die sha256 jeder Datei und macht erst dann den Bericht, wobei er auch einen großen Trace Zeile für Zeile liest.
- `2026-11-07 14:30 UTC` · `v3.4.0` **Der Harness-Bericht sagt, ob der Installer ein eigenes Konto und einen eigenen Dienst mitgebracht hat** ([Design](docs/DESIGN_DE.md#deployment-auf-boards)): Ein Harness wie Chimera legt eigene Systemkonten und systemd-Units an, darum verschachtelt llmcf nie ein eigenes Konto oder einen eigenen Dienst um ihn. Der Bericht (Deutsch und Englisch) nennt die Konten und Service-Units, die der Installer mitgebracht hat; die bereinigte Sicht einer KI hat nur ihre Anzahl. Hat er keines von beiden mitgebracht, sagt der Bericht das und verweist auf die Roadmap: ein eigenes Konto und ein eigener Dienst für einen Harness nur als dein Opt-in.
- `2026-11-07 09:13 UTC` · `v3.4.0` **Die Build-Basis Ubuntu 22.04 auf dem neuen Digest von Dependabot, in der GPU-Vorlage und im Katalog zugleich** ([Design](docs/DESIGN_DE.md#tests-ci-und-die-windows-fallen)): Dependabot hat den Digest nur in `targets/_template/Dockerfile.gpu` verschoben, und der Test der Vorlage, der ihn mit `configs/llama_runtime.yml` vergleicht, schlug fehl. Der Katalog hat den neuen Digest, und ein neuer Test vergleicht jede gepinnte Build-Basis in einem Dockerfile mit dem Katalog und nennt beide Zeilen und die Abhilfe, wenn sie abweichen.
- `2026-11-07 08:16 UTC` · `v3.4.0` **Aktualisierte Abhängigkeiten: anthropic 2.4.0, openai 3.45.0, pydantic 2.14.2, filelock 4.2.8, actions/download-artifact 8.0.2** ([Design](docs/DESIGN_DE.md#installer-plattformen-und-abhängigkeiten)): die Aktualisierungen von Dependabot, dazu `requirements.txt`, `requirements-gui.txt` und `requirements-dev.txt` neu aus `uv.lock` exportiert. anthropic 2.x sendet einen API-Schlüssel als `Authorization: Bearer` statt im Header `x-api-key`; das Framework setzt diesen Header nicht selbst, daher änderten sich nur die Tests, die den Schlüssel aus dem Header lesen.

### Entfernt
- `2026-12-27 03:35 UTC` · `v3.4.0` **Was der Tresor für Zugangsdaten noch von nie ausgelieferten Versionen las** ([Entscheidung](docs/DESIGN_DE.md#decision-round-161)): die früheren Formate des Tresors und Formen seines Schlüssels, die Einträge unter dem Schlüsselbund-Dienst `llm-conversion-framework`, der im Tresor gehaltene Audit-Schlüssel, die Namen `anthropic_api_key`, `openai_api_key`, `gemini_api_key`, `openrouter_api_key` und `custom_api_key` für die Schlüssel der Anbieter und die Übernahme eines `secrets.store` im Einstellungsordner (auch durch `install.sh` und `llm-cli config take-over`). Der Schlüssel eines Anbieters liegt unter `cred/<Anbieter>/api_key`, z. B. `llm-cli secrets set cred/openai/api_key`; besser mit `llm-cli ditto login`, das ihn auch prüft.
- `2026-12-09 02:05 UTC` · `v3.4.0` **`untrusted_text(n)`, ersetzt durch einen Typ, den ein Typprüfer liest** ([Entscheidung](docs/DESIGN_DE.md#decision-round-140)): Die Ausgabe-Modelle der Tools schreiben externen Text als `Annotated[str, Untrusted(n)]` (oder `UntrustedText`); die Markierung selbst setzt `"untrusted": true` und ihre Beschreibung ins Ausgabe-Schema, also ist jedes Schema, das ein KI-Client liest, unverändert (alle 674 verglichen). Die Aufruf-Form, die kein Typprüfer als Typ liest, nutzte danach nichts mehr und ist nach deiner Entscheidung entfernt.
- `2026-12-08 00:45 UTC` · `v3.4.0` **Eine Docker-Prüfung, die nie lief, und ein Ersatz, der nicht funktionieren konnte** ([Entscheidung](docs/DESIGN_DE.md#decision-round-140)): nach deiner Entscheidung. `Orchestrator.initialize()` prüfte Docker nur, wenn die Build-Engine eine Methode `check_docker` hatte, die sie nie hatte, und die CLI rief es nur ohne Build-Engine auf, was nie vorkommt; Docker wird dort geprüft, wo es zählt: beim Start der Build-Engine (`validation.check_docker_environment`), in Mojo und in der Vorprüfung eines Builds. Auch die Ersatzklassen des Builder-Tabs für `PriorityLevel`, `OptimizationLevel` und `ModelFormat`, falls Core nicht importierbar ist, sind weg: Sie hatten keinen der Werte, die der Tab benutzt, und der Tab importiert Core ein paar Zeilen weiter ohnehin.
- `2026-11-27 21:39 UTC` · `v3.4.0` **Vierzehn alte Wege durch einen besseren ersetzt, jeder zuerst verglichen** ([Design](docs/DESIGN_DE.md#tests-ci-und-die-windows-fallen)): nach deiner Entscheidung und nur dort, wo der Ersatz die Aufgabe besser löst: `model_format_from_string` der CLI (ein unbekanntes Format wird abgelehnt, statt auf GGUF zurückzufallen) und `_ensure_package`, `create_deployment_package` des Deployment-Managers mit seinem geteilten Fehler, `_remote_install_cmd` und `_remote_start_cmd`, `_make_package` des Deploy-Fensters, `proposal_from_text` (`parse_formats` sagt auch, warum ein Text kein gültiges YAML ist), `delete_stale` und `delete_origin_stale` der Wissensspeicher (das Holder-Modell entfernt nie einen Abschnitt, den ein anderer Halter behält), `system_ssh_options` (ein alter Name), die Dialoge `SecretInputDialog` (das Secrets-Fenster fragt zweimal und speichert außerhalb des GUI-Threads) und `confirm_host_key` (die Host-Key-Prüfung liest außerhalb des GUI-Threads), `restart` des lokalen Servers und `validate_ip_address` (`valid_host` nimmt auch Hostnamen und IPv6-Zonen).
- `2026-11-27 20:47 UTC` · `v3.4.0` **Fünf Validierungsfehler, die nichts warf** ([Design](docs/DESIGN_DE.md#tests-ci-und-die-windows-fallen)): die Unterklassen `ConfigurationValidationError`, `SystemValidationError`, `PathValidationError`, `SecurityValidationError` und `DependencyValidationError` von `utils/validation.ValidationError`, nach deiner Entscheidung; `ValidationError` selbst bleibt.
- `2026-11-26 18:05 UTC` · `v3.4.0` **Code, den nichts aufrief, nach deiner Entscheidung je Fall entfernt** ([Design](docs/DESIGN_DE.md#tests-ci-und-die-windows-fallen)): `utils/telemetry.py` (**Auf GitHub melden...** im Absturzdialog übernimmt seine Aufgabe, `utils/crash_report.issue_link`; die Bereinigung des Home-Ordners in jeder Schreibweise zog nach `crash_report.hide_home`); die veralteten Delegaten `build_end.seal_of` und `new_end_key` mit der Schlüsselprüfung von `read_end_record` (in einem Build-Container gibt es keinen Schlüssel; der Abschluss-Ordner ist das Vertrauen des Eintrags), `ModuleGenerator._write_build_script`, `openssh_switch.disable_dropbear` (`remove_dropbear`), `tools/mcp_env.installation_root` und `launch_command` (`utils/stdio_programs`), `sandbox.stage_runner_problem` (`runner_text_problem`), `BuildEngine._offline_image` und `DatasetManager.generate_synthetic_dataset`; die alten Plattform-, Docker-Compose- und E-Mail-Prüfungen von `utils/validation.py` (die Port-Prüfung bleibt); und Reste ohne Aufrufer: `DefaultDatasetMissing`, `ModelMetadata`, `DatasetManager.detect_domain` und `save_dataset`, `hf_hub.file_at_commit` (`repository_file`), `DeploymentManager._connection_lost`, `acp_hosts.python_executable`, `MaintainerError.with_state`, `next_steps.protect_paths`, `remote._hex16_glob`, `ggml_cpu_options.by_probe_key`, `Project.purposes`, `ProviderPreset.reject_key_prefixes` und `located_by_address` (`is_local`), `recipe.module_flag_refusals`, `AuthMethodSpec.needs_key` und in der GUI `_key_method`, `_open_secret_dialog`, `select_key`, `select_model` und `forget_person_choices`. Für dich ändert sich nichts. Die Tests, die nur einen Delegaten am Leben hielten, gingen mit; die Prüfungen der Bereinigung testen jetzt `crash_report.hide_home`.

### Behoben
- `2026-12-22 21:08 UTC` · `v3.4.0` **Das wöchentliche Update der Abhängigkeiten kann uv anheben** ([Entscheidung](docs/DESIGN_DE.md#tests-ci-und-die-windows-fallen), [Mitwirken](CONTRIBUTING_DE.md)): Die CI nahm uv in einer Version, die im Workflow stand, und der Dev-Container installierte ein benanntes uv, also scheiterte jeder Update-Lauf mit einem neueren uv an der Prüfung, dass alle drei dasselbe uv nutzen, und der Lauf darf keinen Workflow ändern. Jetzt liest die CI die uv-Version aus `uv.lock`, und der Dev-Container installiert uv mit geprüften Hashes aus `requirements-resolve.txt`.
- `2026-12-22 19:01 UTC` · `v3.4.0` **Der wöchentliche Lauf zur Aktualisierung der Abhängigkeiten testet wie die CI und kann wieder seinen Pull-Request öffnen** ([Entscheidungen zu Tests und CI](docs/DESIGN_DE.md#tests-ci-und-die-windows-fallen)): `deps-update.yml` ließ die Suite seriell laufen, und seit dem 2026-11-24 erreichten seine Testjobs ihre Grenzen von 60 und 90 Minuten und wurden abgebrochen; seit dem 2026-11-17 hatte kein Lauf seinen Pull-Request geöffnet. Jetzt läuft die Suite auf allen Kernen (`-n auto`) mit denselben Grenzen und derselben Umgebung wie in `ci.yml` und mit `fail-fast: false`, also bricht ein fehlschlagender Job die anderen nicht mehr ab, und ein Lauf zeigt jeden Fehler, den ein Update bringt. Ein Test vergleicht beide Workflows.
- `2026-12-22 07:11 UTC` · `v3.4.0` **Das Container-Image des Frameworks startet sein `llm-cli` wieder** ([Container-Einrichtung](docs/Container_Setup_DE.md#2-das-image-bauen)): `install.sh` lässt nur die Gruppe `llmcf` die gemeinsame Installation in `/opt/llm-cross-compiler-framework` lesen und ausführen und nimmt den Container-Benutzer `lcf` in diese Gruppe auf, aber das Image startete mit `USER uid:gid`. Mit einer ausdrücklich genannten Gruppe setzt Docker keine weiteren Gruppen, also lief `lcf` ohne `llmcf`, und jedes `llm-cli` brach mit „Permission denied“ ab (der Build selbst prüft als root und lief durch). Das Image startet jetzt nur mit der Benutzer-ID: Die Hauptgruppe kommt wie bisher aus dem Eintrag des Benutzers, und `llmcf` gilt dazu. Der Rauchtest des Workflows prüft, dass der Container-Benutzer in `llmcf` ist, und ein Test hält `USER` ohne Gruppe.
- `2026-12-12 15:41 UTC` · `v3.4.0` **Der eigene Code des Frameworks liest sich ohne Befund von ty: `orchestrator`, `scripts` und `targets` stehen bei 0** ([Entscheidung](docs/DESIGN_DE.md#decision-round-140)): Die letzten 205 Befunde außerhalb der Tests sind dort behoben, wo sie liegen. Wo ein Wert fehlen kann, sagt der Code das jetzt, statt an None zu scheitern: eine Art der gespeicherten Daten eines Boards ohne englisches Wort wird mit ihrem eigenen Schlüssel genannt, statt den Satz scheitern zu lassen (`board_move.kind_words`), ein Build, der zwischen Prüfung und Schreiben von Dittos Docker-Eintrag entfernt wurde, ist der eigene Fehler des Speichers, das Heilungswerkzeug ohne Build-Service wird als nicht unterstützt abgelehnt, der Benchmark und der Hinweis zur Tiefen-Aufnahme ohne geladene Einstellungen sagen warum, ein Rezept aus einem Build, der kein Target aufzeichnete, sagt das, die Token-Zählung von `model_check` ohne die Zählzeile von llama-completion nennt einen Grund, eine SSH-Einstellungszeile eines Boards, die das Muster nicht liest, wird trotzdem gelistet, `transport.available()` antwortet, bevor paramiko gesucht wurde, ein Teil eines Image-Archivs, der keine Datei ist, wird abgelehnt, und ein gelöschter Agent-Eintrag wird abgelehnt, wenn sein Schlüssel gesetzt wird. Geschlossene Wörter sind Typen, die der Code teilt: die Eingabeformate eines Modells (`schemas/targets.InputFormat`, das die Modulvorlage jetzt importiert statt einer zweiten Liste), die Art eines Upstream-Eintrags (`github_upstream.ItemKind`), die Herkunft eines Websuche-Treffers und der Status eines Suchwegs (`HitOrigin`, `WayStatus`, das Tupel der Herkünfte daraus genommen), die Löschmodi und der annehmende Kanal (`DeletionMode`, `AcceptingActor`, ein `MODES` für das Löschen und das Löschen von Modulen), die Architektur eines Profils (`ProfileArch`) und die Startargumente der Sprachausgabe (`announce.RunExtra`). Zwei Lader des Ordners `scripts` sind einer (`utils/script_modules.script_module`), die drei Leser der `target.yml` eines Targets in den Modul-Flags sind einer, und der Target-Pfad eines nächsten Schritts wird über `next_steps.target_path` gelesen. Die Pairing-Funktionen geben das `PairOutcome` zurück, das sie immer zurückgaben. Jedes Schema bleibt unverändert; die eigenen Befunde der Tests sind die nächste Stufe, bevor ty in den Lint-Job kommt.
- `2026-12-12 00:59 UTC` · `v3.4.0` **Ein zweiter Hugging-Face-Download direkt nach dem ersten wird nicht mehr als laufend abgelehnt** ([Entscheidung](docs/DESIGN_DE.md#decision-round-144)): Die Grenze von einem Download zugleich zählte den Thread des Jobs, der nach dem Ende des Downloads noch den Datensatz des Jobs schreibt; sie zählt jetzt die Arbeit des Downloads selbst.
- `2026-12-10 04:57 UTC` · `v3.4.0` **Die Guthaben-Leser, die Wissenswerkzeuge, das GUI-Werkzeug, die Framework-Prompts und das Preload-Lock lesen sich ohne Befund von ty, und das Log liest, was einem Eintrag fehlen kann, nur wenn es da ist** ([Entscheidung](docs/DESIGN_DE.md#decision-round-140)): Ein Guthaben aus der Antwort eines Anbieters wird einmal in einen Namen gelesen, bevor es gezeigt wird. Art und Vertrauen einer Quelle der Wissensbasis sind die benannten `SourceKind` und `Trust` (`schemas/knowledge_kinds.py`, in der untersten Schicht), die die Regel der Wissensbasis, die Quellenliste und die KI-Werkzeuge teilen; die Vertrauensstufe eines Pakets erreicht einen Treffer über eine Tabelle, jedes andere Wort ist „unknown“; der Teil eines Projekts ist der benannte `Part` des Projektmanifests; was das Archiv mit einem Angebot tat, ist der benannte `RecordOutcome`, und `propose_claim` antwortet über eine Tabelle, welches Ergebnis es meldet, eine Behauptung, die nichts speicherte, bleibt der Fehler, der sie war. Das GUI-Werkzeug liest das Formular von `fill_form` und das Fenster von `show_window` über je eine Prüfung, mit der Ablehnung, die seine Eingabeprüfung schon gab, und das Blättern durch einen Assistenten ohne Seiten wird abgelehnt, statt an None zu scheitern. Ein Framework-Prompt zu einem Target oder einem Build sagt, dass der Build-Service nicht verfügbar ist, statt an None zu scheitern. Das Log liest den Typ einer Ausnahme und die gemessene Zeit eines Eintrags nur, wenn sie da sind, und exportiert aus der Datei des Log-Handlers des Frameworks nur, wenn er eine hat. Das Preload-Lock lehnt eine glibc, die kein 2.NN ist, dort ab, wo es sie liest, und ebenso ein Modul daneben, das sich nicht laden lässt. Jedes Schema bleibt unverändert.
- `2026-12-10 02:55 UTC` · `v3.4.0` **Speicherschätzung, Archiv, Board-Sitzung, die Operationen des Boards, die Versions-Pins und die festgelegten HTTP-Verbindungen lesen sich ohne Befund von ty** ([Entscheidung](docs/DESIGN_DE.md#decision-round-140)): Die Form eines Modells gibt der Schätzung pro Tensor und dem KV-Cache ihre Maße über je eine Prüfung (`Dense`, `KvDims`), und eine Schätzung, deren Bedarf oder Speicher nicht bekannt ist, ist ein Fit „unknown“. Der Grund eines Archiveintrags und der Werttyp einer Behauptung sind die benannten `Ground` und `ValueType` aus `schemas/archive.py`; `check()` macht aus einem angebotenen Kandidaten den geprüften `Checked`, den das Archiv speichert, und Grund und Bestätiger eines gespeicherten Punkts werden nur als eines ihrer benannten Wörter gelesen. Eine Board-Sitzung liest ihren Transport über eine Prüfung: Ein Schritt in einer Sitzung, die nicht oder nicht mehr angemeldet ist, ist der Fehler `not_connected` statt eines Fehlers an None, und ein Skript, das keine Operation ist, erreicht kein Board mit Gate. Der Root-Helfer des Boards rendert seine Unit aus benannten Platzhalterwerten, ein Board ohne den Signierer des Frameworks bekommt keine Selbsttest-Signatur, und die Statuswörter des Schlüssels werden als Name und Wert gelesen. Die Versions-Pins vergleichen die schon geprüften Versionen des Katalogs über `version_key`. Die festgelegten HTTP-Verbindungen sagen dem Prüfer, dass ihr Mixin nur in die Verbindungen von urllib3 kommt; wo urllib3s eigene Deklarationen seine Verbindungs- und Pool-Klassen ablehnen, sagt die Zeile das. Jedes Schema bleibt unverändert.
- `2026-12-10 02:01 UTC` · `v3.4.0` **Hardware-Probe, MCP-Server, Build-Rezept, Laufzeit-Katalog, Community-Pakete und Zugangsdaten-Tresor lesen sich ohne Befund von ty** ([Entscheidung](docs/DESIGN_DE.md#decision-round-140)): Die Probe fragt Windows nur unter Windows, liest die Werte eines Enum-Schlüssels über eine Hilfsfunktion und prüft Kopplungsinhalte als Objekt, bevor sie sie liest (beide Kopien von `hardware_probe.py` bleiben byte-gleich). Der MCP-Server behält die Fakten zu einem Fehler (der Aufruf steht schon im Audit-Log, das Token der Sitzung ist abgelaufen) in zwei schwachen Mengen neben den Fehlern statt als Attribute an den Ausnahmen des SDK, beendet die Builds einer geschlossenen Sitzung nur über einen Build-Service, der sie hat, und deklariert an seinem Server die offenen Fragen und den Ereignis-Herausgeber; die drei Funktionen, deren Signatur er baut, behalten `__signature__`, den `inspect.signature` liest, mit `# ty: ignore` und dem Grund. Build-Rezept und Katalog vergleichen schon geprüfte Versionen über `version_key`, das einen Wert benennt, der keine Version ist; eine unlesbare CMake-Version und eine `LIBC_VERSION` des Profils, die keine Version ist, werden benannt, statt an None zu scheitern. Der Community-Maintainer liest gh und git über je eine Prüfung und lehnt das Mergen eines Beitrags ohne Pull-Request ab; ein Index-Eintrag und ein Widerruf werden aus ihren Worten validiert; eine Installation vermerkt nie ein widerrufenes Paket; das Deinstallieren eines Pakets ohne Wissensbasis sagt, dass seine Auszüge bleiben. Der Zugangsdaten-Tresor liest seinen Schlüssel-Provider über eine Prüfung. Ein Schlüssel des Probe-Schemas liest sein Muster und seine Grenzen über je eine Prüfung. Jedes Schema bleibt unverändert.
- `2026-12-09 23:47 UTC` · `v3.4.0` **Wissensbasis, Deploy, Dittos Laufzeitmodus, die Netzwerkregel und der Build-Service lesen sich ohne Befund von ty** ([Entscheidung](docs/DESIGN_DE.md#decision-round-140)): Die Basisklasse des Wissensspeichers nennt jede Methode, die ihre zwei Backends umsetzen (`records_where`, `retrieve`, `query`, `payloads` und die übrigen), und ein Punkt darf ohne Schlüsselwortvektor geschrieben werden, wie beide Backends es schon nahmen; ein Leerlauf-Timer, der ohne seine Funktion liefe, sagt das; ein fastembed-Modell bekommt seinen Namen von der gemeinsamen Basis, und woher es lädt, ist ein typisierter Satz der Argumente von fastembed; die Meldung eines tiefen Crawls wird ergänzt, nicht an Ort und Stelle verändert. Ein Deploy liest seine Board-Sitzung über eine Prüfung, und sein Ergebnis vor dem Öffnen der Sitzung sagt, dass nichts gesendet wurde; Paketieren ohne Framework sagt, dass Docker fehlt, statt an None zu scheitern. Dittos Laufzeitmodus liest das Image eines gefundenen Docker-Modus über eine Prüfung, vergleicht Versionen der C-Bibliothek über einen Schlüssel und nennt das Log eines gescheiterten Builds nur, wenn der Build lief. Die VPN-Prüfung baut ihr Urteil an einer Stelle. Die Stanzas des Debian-Preloads sind typisiert, und eine Signatur mit unbekanntem Hash wird abgelehnt, bevor sie gehasht wird. Der Endgrund eines Builds ist der benannte `EndReason` (`schemas/end_reasons.py`, in der untersten Schicht), den sein Eintrag, sein Status und das Job-Schema teilen; das Programm, das den Build eines anderen Prozesses ausführt, ist `StartedIn`; Blocker, Zeilen und Frage der Ablehnungen sind an `BuildServiceError` deklariert; der Korrekturvorschlag eines Clients wird aus seinen Worten validiert. Jedes Schema bleibt unverändert.
- `2026-12-09 22:49 UTC` · `v3.4.0` **Build-Engine, Build-Orchestrator, lokale Laufzeit und Bundle-Generator lesen sich ohne Befund von ty** ([Entscheidung](docs/DESIGN_DE.md#decision-round-140)): Die Build-Engine liest ihre Container-Engine über eine Prüfung (`BuildEngine._docker`), sodass ein Build-Schritt ohne Docker oder Podman mit diesem Grund endet statt mit einem `AttributeError` auf None; ein Importance-Matrix-Job ohne Kalibrierungstext sagt das, statt dem Container einen leeren Pfad zu geben; ein Rezept-Build vergleicht sein Ziel mit dem Rezept, das er bekam; der Typ eines Jobs darf None sein, der Standard des Ziels, wie die Engine ihn schon nahm; ein fortgesetzter Build ohne seine behaltene Konfiguration und ein Heilungsschritt ohne Heilungsmanager benennen den Fehler; die Zuordnungen der Anfrage werden über eine Hilfsfunktion als Kopien weitergegeben. Die lokale Laufzeit liest ihre Zustands- und Manifestdateien nur, wenn sie JSON-Objekte sind, baut aus dem Quelltext nur mit gepinntem Quelltext, prüft ein Modell nur mit seiner gepinnten Größe und sha256 und richtet das Job-Objekt von Windows nur unter Windows ein. In den Bundle-Bausteinen sind die Rolle und der Modus einer Datei, die Vertrauensstufe eines Bausteins und die Bedeutung eines Exit-Codes eines Harness je ein benanntes `Literal` (`FileRole`, `FileMode`, `FileSource`, `BlockTrust`, `HarnessOutcome`), das Manifest, Bausteine und Generator teilen, die Tupel daraus gelesen; ein Harness-Teil wird aus seinem Eintrag auf der Platte validiert; ein Harness-Lauf liest seinen Harness über eine Prüfung (`harness_part`). Jedes Schema bleibt unverändert.
- `2026-12-09 20:53 UTC` · `v3.4.0` **KI-Provider, Fehlerbox, Hauptfenster, Community-Hub, Modul-Editor und das Fenster des MCP-Servers lesen sich ohne Befund von ty** ([Entscheidung](docs/DESIGN_DE.md#decision-round-140)): Die Clients für OpenAI und OpenAI-kompatible Server werden mit benannten Argumenten gebaut (kein `**` eines gemischten Dicts; ohne angegebenen HTTP-Client nimmt das SDK seinen eigenen, wie bisher); der Stoppgrund jedes Providers ist der typisierte `StopReason`; eine pausierte Anthropic-Antwort ohne ihren nativen Turn und eine JSON-Reparatur ohne Ausgabemodell benennen den Fehler, statt in einem `AttributeError` zu enden; die KI-Einstellungen lesen die drei Werte des Speicherbudgets einzeln (ein Test prüft, dass es genau die sind, die `_CACHE_FIELDS` nennt). Der Community-Hub und sein Export-Dialog lesen den Community-Manager über eine Prüfung, sodass ein Worker, der keinen findet, das sagt; der Teil „Nächster Schritt“ der Fehlerbox ist eine eigene Widget-Klasse (Zeilen, Überschrift und Schrittzeile), und Umschalter und Kopierhinweis der Details wirken nur, wo die Box Details hat; die F1-Prüfung liest nur Tastenereignisse; der HTTP-Server des MCP startet mit benannten Prozess-Flags (0 außerhalb von Windows), und die Konsolenprüfung von Windows läuft nur dort; das Hauptfenster bietet die Speicherwahl nur bei einem echten Startfehler an, prüft Werkzeugregister und Freigabehinweis, bevor es sie liest, setzt Hinweise zu Vorschlägen nur bei offenem Chat-Fenster und beantwortet eine Heilungsfreigabe mit „nicht mehr offen“, wenn kein Orchestrator läuft; der Modul-Editor liest das gezeigte Modul über eine Prüfung und speichert einen lokalen Wert nur für das Ziel eines offenen Moduls; ein Pack-Manifest wird aus den Worten des Aufrufers validiert (`model_validate`, dieselben Ablehnungen). Jedes Schema bleibt unverändert.
- `2026-12-09 18:33 UTC` · `v3.4.0` **Das Ergebnissignal eines Workers hat einen eigenen Namen, und die Entschlüsselung eines Community-Packs liest sich ohne Befund von ty** ([Entscheidung](docs/DESIGN_DE.md#decision-round-140)): Dreizehn Worker des Build-Tabs, des Deployment-Tabs und des Hugging-Face-Browsers deklarierten ihr Ergebnissignal als `finished` und verdeckten damit `QThread.finished`, das Ende des Threads selbst; wer sich mit `worker.finished` verband, bekam stattdessen das Ergebnis mit anderen Argumenten. Jedes Ergebnissignal heißt jetzt nach dem, was es meldet (`scanned`, `answered`, `recommended`, `deployed`, `packaged`, `ended`, `found`, `listed`, `downloaded`, `taken_over`, `removed`), die Brücke des Agent-Chats sagt ebenfalls `ended`, und kein alter Name bleibt. `tests/test_qt_signal_names.py` lässt jetzt auch eine Klasse scheitern, die ein Signal unter dem Namen eines Qt-Signals neu deklariert. Die Entschlüsselung eines Community-Packs prüft Passphrase oder Schlüssel, bevor age läuft, und öffnet die Nutzlast an einer Stelle (`_opened`), mit denselben Meldungen wie bisher; pyrages Typen kommen aus `pyrage-stubs`, neu in der Dev-Gruppe als Bereich bis zur nächsten Hauptversion wie jede andere Abhängigkeit, im Lock auf 1.4.0, pyrages eigener Version.
- `2026-12-09 16:54 UTC` · `v3.4.0` **Build-Tab, Build-Formular, Ziel-Assistent und KI-Dialoge lesen sich ohne Befund von ty** ([Entscheidung](docs/DESIGN_DE.md#decision-round-140)): Das Textfeld einer editierbaren Combo-Box wird über `gui/plain.editable_field` gelesen, das eine nicht editierbare Box benennt, statt `None` zurückzugeben (zwölf Stellen in acht Fenstern); die MCP-Token-Liste (`TokenListMixin`) nennt ihre Werkzeug-Registry und das Fenster, zu dem sie gehört, und zeigt ihre Fragen und Meldungen über diesem Fenster; „Ordner, die die KI nutzen darf“ und `llm-cli tools folders add`/`remove` nehmen den Speicher der hinzugefügten Ordner aus `LocalFiles.folder_store()`, das ohne benutzereigenen Ordner in klaren Worten ablehnt, statt an einem fehlenden Speicher zu scheitern; das Feld des Build-Formulars liest und schreibt seine Eingabe nach deren eigenem Typ, und das Formats-Formular liest seine Tabs als Format-Tabs; der Vorschlag von Formaten und Abhängigkeiten im Ziel-Assistenten liest die Probe-Datei beim Klick, eine während der Arbeit der KI gewählte Probe ist also nicht die gelesene; der Build-Tab hält den laufenden Scan in einem deklarierten Attribut und richtet einen SSH-Scan ein, bevor er dort abgelegt wird.
- `2026-12-09 14:55 UTC` · `v3.4.0` **Die geschlossenen Wörter einer Zeile des Chat-Feeds sind Typen, sodass ty den Feed ohne Befund liest** ([Entscheidung](docs/DESIGN_DE.md#decision-round-140)): Die Art einer Zeile, ihre Absenderrolle, die Herkunft eines Parameters, die Art ihres KI-Textes, die Antwort einer KI, ihre Stufe und wo gefragt wurde, sind je ein benanntes `Literal` in `Core/chat_feed` (`FeedKind`, `SenderRole`, `ParamOrigin`, `AiTextKind`, `FeedAnswer`, `FeedLevel`, `AskedIn`); das Zeilenmodell, `FeedRows.entry()`, `activity_entry()`, `write()`, die Aktivitätszeilen, das Chat-Panel und die Hinweise des Agenten-Chats nehmen sie, sodass ein vertipptes Wort ein Befund ist, bevor es eine abgelehnte Zeile wird; `FEED_KINDS` wird aus `FeedKind` gelesen, statt eine zweite Liste zu sein; die Art einer Warnung (`CallWarning.kind`) ist ein `WarningKind`; eine Zeile ohne ID nach ihrem Einfügen ist ein Datenbankfehler, den der Speicher als gescheitertes Schreiben meldet, statt eines `TypeError`. Jedes Schema bleibt unverändert.
- `2026-12-09 13:04 UTC` · `v3.4.0` **Das Chat-Panel liest sich ohne Befund von ty** ([Entscheidung](docs/DESIGN_DE.md#decision-round-140)): Eine Zeile des Chat-Feeds bauen und sie schreiben sind jetzt zwei Klassen: `Core/chat_feed.FeedRows` baut eine Zeile (geschwärzt, bereinigt, nach Herkunft markiert), und `FeedWriter`, ein `FeedRows` mit Speicher, schreibt sie; das Chat-Panel ohne Feed und die Aktivitätszeilen eines Prozesses ohne Feed bauen mit `FeedRows` statt mit einem Writer, dem `None` als Speicher übergeben wurde, und Dittos früherer Chat wird über `RowSink` übernommen, das der Feed und der Stellvertreter des Panels beide sind; das Programm einer Zeile ist ein `Literal` (`FeedProgram`, gelesen mit `feed_program_of`). Jede Bubble einer Feed-Zeile leitet von `FeedBubble` ab, deren Eintrag nie `None` ist (nur die wartende Frage wird ohne Zeile gebaut), und `register_bubble` nimmt nur eine solche Klasse; die Feed-Ansicht gruppiert Routine-Entscheidungen aus den Bubbles selbst; eine Zeile des Feeds hält eine Bubble oder den Trenner und nennt den Fehler, wenn sie keins von beiden bekommt. Der Hinweis, was in einer Antwort zurückgesetzt wurde, liest die typisierten Anzahlen (`FilterReport.restored()`); `as_data()` bleibt als das, was die Tests lesen. Das Panel fragt eine fehlende Werkzeug-Registry nicht mehr nach einem Titel, und ein Leeren berührt den Feed nur, wenn es einen gibt.
- `2026-12-09 11:06 UTC` · `v3.4.0` **Die Fehler der KI-Dienste und die Board-Fenster lesen sich ohne Befund von ty** ([Entscheidung](docs/DESIGN_DE.md#decision-round-140)): Das Harness-Fenster nahm den Datei-Öffner und das Passwortformular eines verschlüsselten Bundles aus der Klasse des Bundle-Fensters; beide liegen jetzt in der Basis, die sich die Board-Fenster teilen (`gui/boards_window.BoardSteps`), und die Basis nennt, was jedes Fenster mitbringt (Framework, Sprache, Beschäftigt-Zeile, Abbrechen-Knopf und Ausgabe); das Harness-Fenster schreibt die Zeilen einer Übernahme (aus dem Inhalt abgeleitete Ausführungsrechte, wie viel eines Disk-Images gelesen wurde) in der Sprache des Fensters wie jede andere seiner Zeilen; im Bundle-Fenster bleibt ein eingegebener Wert oder eine gewählte Datei, deren Tabellenzeile noch keine erste Zelle hat, unbeachtet, statt in einem `AttributeError` zu enden, und der Block-Katalog wird erst gelesen, wenn er geladen ist; der Schlüssel eines laufenden lokalen Servers bleibt vom Lesen bis zur Anmeldeinformation ein verpacktes Geheimnis, statt dazwischen Klartext zu sein; die Werte, die der Fehler eines KI-Dienstes und eine Anmelde-Meldung tragen, sind `TypedDict`s (`llm/errors`, `llm/auth/errors.MessageValues`, `CauseValues`), sodass ein vertippter Wert ein Befund ist statt eines fehlenden Platzhalters; die Schritte des Board-Fensters, die ein gewähltes Board brauchen, kehren ohne eines sofort zurück, statt `None` weiterzutragen.
- `2026-12-09 08:15 UTC` · `v3.4.0` **Die Verträge der Werkzeug-Registry sind Typen, sodass ty die Werkzeuge ohne Befund liest** ([Entscheidung](docs/DESIGN_DE.md#decision-round-140)): Die Beschreibung eines Werkzeugs ist generisch über sein Ein- und Ausgabemodell (`ToolSpec[In, Out]`), sodass sein `prepare`, `discard`, `notes`, `summary` und `reads` gegen die eigenen Modelle des Werkzeugs geprüft werden; die Ablehnung eines Jobs ist ein `JobRefusal` mit Grundcode und externem Text als Feldern statt Attributen, die an einen `ValueError` angehängt wurden (vier Werkzeuge); Job-Arten und -Zustände, die Abschnitte von `get_status`, Breite und Ort einer dauerhaften Freigabe, Lizenz- und Token-Zugriffszustand eines Hugging-Face-Modells und das Ergebnis eines Cannot-Berichts sind je ein `Literal`-Typ, den Schemas und Prüfungen teilen (jedes Ausgabeschema unverändert); Optionen, die mehrere Werkzeuge oder Ergebnisse teilen, sind `TypedDict`s (die Board-Werkzeuge, die Grenzen einer Messung, die Fakten eines Schritts, das Build-Kontingent, die Bestätigung eines Aufrufs im Audit-Log, eine gelistete lokale Datei); die Wiederholungssperre führt ihre Fehlschläge als Dataclass; Richtlinie und Audit-Log nehmen jedes `PolicySubject` (ein Werkzeug oder eine Ressource bzw. einen Prompt, gelesen wie eines). Zwei Dinge verhalten sich jetzt wie gedacht: Der ACP-Client beantwortet MCP über ACP (`mcp/connect`, `mcp/disconnect`, `mcp/message`) selbst mit `method_not_found` und einem Hinweis an die Person, wie Dateisystem und Terminal (ein Test prüft, dass er jede Methode des `Client` aus dem SDK hat); ein lokaler Ordner, der verschwindet, während eine Datei darin aufgelöst wird, wird als fehlend abgelehnt, statt ohne seine Identität festgehalten zu werden.
- `2026-12-09 06:15 UTC` · `v3.4.0` **Die Kommandozeile sagt, worauf sie sich verlässt, sodass ty sie ohne Befund liest** ([Entscheidung](docs/DESIGN_DE.md#decision-round-140)): Nach `require_framework()` liest ein Befehl das gestartete Framework als `ctx.manager`, das nie `None` ist (davor nennt es den Fehler); `llm-cli launcher install` endet nicht mehr in einem `AttributeError`, wenn der gemeldete Starteintrag nicht aufgeführt ist; ein Board-Schritt, der ohne zugrunde liegenden Fehler scheiterte, zeigt seinen eigenen Satz statt `None`; `llm-cli models take-over` sagt es, wenn das Framework keinen Modell-Manager hat; `build start` prüft noch einmal, dass ein Ziel genannt ist, bevor es eines auflöst; die Bestätigungs-Callbacks des Terminals, des Fensters und eines Editors tragen ihren Kanal über `tools/confirm_channel.asks_through` (die Registry liest ihn mit `channel_of`); Gating-Modus und Lizenzklasse eines Hugging-Face-Modells sind je ein Typ (`Core/hf_kinds.py`), den Abfrage, Modell-Archiv und Build-Werkzeuge nutzen (jedes Ausgabe-Schema unverändert); ein Test hält fest, dass `--optimization` genau die Stufen anbietet, die das Schema kennt; das Manifest des Quell-Bundles ist ein `TypedDict`; ein Agent-Host ist jedes Objekt mit den drei Methoden (`acp_client.Host`).
- `2026-12-09 03:05 UTC` · `v3.4.0` **Keine GUI-Klasse verdeckt mehr eine Methode ihrer Qt-Basis** ([Entscheidung](docs/DESIGN_DE.md#decision-round-140)): Qt ruft einige dieser Methoden selbst auf, und ein Attribut gleichen Namens machte sie für jeden Aufrufer zu etwas anderem. `QObject.thread()` verdeckte der Arbeits-Thread des Befehlsdialogs und der Host-Key-Prüfung (jetzt `worker_thread`); `QObject.event()`, das Qt für jedes Ereignis eines Objekts aufruft, die Signale der Agent-Brücke von Ditto und des Deployment-Workers (jetzt `agent_event`, `deploy_event`); `QDialog.result()` das Ergebnis des Befehlsdialogs, des Export-Dialogs, des Experten-Dialogs, des Dialogs der Herstellerdateien und des Modellvergleichs (jetzt `run_result`, `export_result`, `expert_result`, `lbl_result`, `report`); `QWidget.window()` der Fenster-Schlüssel der Schalter-Box von Ditto (jetzt `window_key`). Der Test, der Qts Signale schon frei hielt (`tests/test_qt_signal_names.py`), liest jetzt jede GUI-Klasse auch auf Qts Methoden, auch für Namen, die eine Klasse in ihrem eigenen Rumpf setzt. Der Log-Handler von `--debug-http` weist einen anderen Stream mit einer klaren Meldung ab statt mit einem `AttributeError` der Property; die Kontextmanager sind als Generatoren typisiert; die niedrigste Log-Stufe kommt aus `logging.getLevelNamesMapping()` statt aus der veralteten Namenssuche; eine Prüfung in einem Test, die ein String-Literal prüfte (immer wahr), prüft jetzt nur noch, was sie meint; ty liest den Code für Python 3.11, die älteste Version, die das Framework unterstützt.
- `2026-12-08 00:45 UTC` · `v3.4.0` **Was der Typprüfer ty als Fehler gefunden hat, ist an der Ursache behoben, erster Schritt** ([Entscheidung](docs/DESIGN_DE.md#decision-round-140)): ty 1.2.0 liest jede Datei von `orchestrator`, `scripts`, `tests` und `targets`; dieser Schritt behebt seine Befunde, die Fehler sind oder werden können. Der angenommene Eintrag eines Dialogs verdeckt Qts Signal `accepted` nicht mehr (`ClaimQuestionDialog`, `ExpertDialog`: jetzt `accepted_entry`; ein Test liest jede GUI-Klasse darauf). Der Stellvertreter des Build-Dienstes in der Evaluation nimmt jeden Parameter des echten, ein Aufruf mit `for_person` oder `dataset_sha256` endet also nicht mehr in einem `TypeError` (ein Test vergleicht die Signaturen). Die Kopie aus dem alten Keyring-Namen kann nicht mehr nach dem Namen `None` fragen; der Credential-Helper, das Long-Polling des MCP-Servers, der Abruf des Embedding-Modells, die OpenSSH-Sitzung, eine Ressource ohne Lese-Werkzeug und ein Formularfeld ohne Setter prüfen den Wert, bevor sie ihn aufrufen; ein Probe ohne die NPU-Felder, eine Stufen-Zeile ohne ihren Bereich und ein Wissenspaket, das keine Liste ist, enden ohne Absturz. Ein Feld aus einer Datei, die das Framework nicht kontrolliert (31 Stellen, `record.get(k) if isinstance(record.get(k), dict) else {}`), geht jetzt über `utils/fields.list_field` und `dict_field`: einmal gelesen und leer, wenn es fehlt oder einen anderen Typ hat. Rückgabetypen und Standardwerte, die etwas anderes sagten als der Code (`Optional`-Standardwerte, die Anmeldefehler, das Inventar der Abhängigkeiten als `TypedDict`), sagen jetzt, was der Code tut; `compression.zstd` wird hinter einer Prüfung der Python-Version importiert, `pyrage` so, wie `community_pack` es importiert.
- `2026-12-07 18:50 UTC` · `v3.4.0` **Die Tests des Board-Installers starten kein Ersatzprogramm mehr, während ein anderer Test eines schreibt**: In einem vollen Lauf meldete ein Test, das Ersatz-`systemctl` lasse sich nicht ausführen; mit den Tests auf mehreren Threads kann ein Prozess, den ein Test startet, ein Skript, das ein anderer Test gerade schreibt, zum Schreiben offen halten, und Linux verweigert dann, es auszuführen („Text file busy“). Eine Testdatei schreiben und einen Prozess starten wechseln sich jetzt ab; die Tests laufen weiter nebeneinander. Der Installer selbst bleibt unverändert.
- `2026-12-07 16:52 UTC` · `v3.4.0` **Das wöchentliche Update der Abhängigkeiten schreibt auch das erzeugte Manifest der Abhängigkeiten** ([Mitwirken](CONTRIBUTING_DE.md#2-abhängigkeiten), [Design](docs/DESIGN_DE.md#installer-plattformen-und-abhängigkeiten)): Jedes Update ändert `uv.lock`, aber `configs/project_dependencies.yml`, die Liste, in der Ditto Projekte nachschlägt, blieb, wie sie war; so scheiterten die Tests des Laufs, und er öffnete nie seinen Pull Request. Nach den Exporten führt er jetzt `scripts/dependency_manifest.py` aus (PyYAML mit Hashes aus dem neuen Export installiert; die Paketquellen werden nur nach den Angaben neuer Einträge gefragt), prüft das Ergebnis und nimmt die Datei in die Prüfung, die Tests und den Pull Request mit. Überall sonst läuft das Skript weiter nur auf Anfrage ([Entscheidung](docs/DESIGN_DE.md#decision-round-139)).
- `2026-12-07 01:24 UTC` · `v3.4.0` **Das wöchentliche Update der Abhängigkeiten läuft wieder durch**: Ein Test baute einen `openai.APIConnectionError` mit einem Platzhalter für die Anfrage, von der neuere openai-Versionen mehr lesen (ihre Header); so scheiterte der Update-Lauf seit 2026-11-17 und öffnete nie seinen Pull Request. Der Test gibt ihm jetzt eine echte Anfrage der HTTP-Bibliothek des SDK.
- `2026-12-05 06:45 UTC` · `v3.4.0` **Der Windows-Testjob läuft auf allen Kernen** ([Design](docs/DESIGN_DE.md#tests-ci-und-die-windows-fallen)): Er ließ die ganze Suite in einem Prozess laufen, die von etwa 55 auf etwa 90 Minuten gewachsen war, und ein Lauf wurde bei 99 % an seiner Grenze von 90 Minuten abgebrochen. Jetzt läuft er mit pytest-xdist auf allen Kernen des Runners, wie die Linux-Jobs und ein lokaler Lauf.
- `2026-12-04 18:30 UTC` · `v3.4.0` **Der Modul-Assistent prüft das größte Modell eines Formats einmal je Änderung** ([Features](docs/Features_DE.md#hardware-probe-und-neue-targets)): eine getippte Änderung der Formate wartet vor ihrer Prüfung auf eine Pause; eine direkt gestartete Prüfung (oder eine nach **Diesen Computer prüfen ...**) ließ dieses Warten laufen, sodass dieselbe Prüfung ein zweites Mal lief und eine schon gezeigte Zeile ersetzte. Eine direkte Prüfung beantwortet jetzt auch die wartende Änderung.
- `2026-11-29 03:53 UTC` · `v3.4.0` **Jede Frage der Kommandozeile prüft auf dieselbe Weise, ob du antworten kannst** ([Design](docs/DESIGN_DE.md#tests-ci-und-die-windows-fallen)): `llm-cli` hatte zwei Definitionen dieser Prüfung (die zweite ersetzte die erste) und ein Dutzend Befehle, die die Standardeingabe selbst fragten; einer davon brach mit einem Fehler ab, statt nichts zu fragen, wenn die Standardeingabe geschlossen war. Jetzt geht jede Frage durch die eine Prüfung: ein Terminal an der Standardeingabe, und keines, wenn sie fehlt, geschlossen oder ersetzt ist.
- `2026-11-28 00:28 UTC` · `v3.4.0` **Der Secret-Scan der History passt wieder in seine Zeit** ([CONTRIBUTING](CONTRIBUTING_DE.md#5-lint--und-sicherheitsprüfungen)): `scripts/secret_scan.py --history` prüfte jede Zeile jeder Fassung einer Datei neu; die Design- und Feature-Dokumente, je über ein Megabyte groß, sind Hunderte Fassungen, die die meisten Zeilen teilen, und der Scan der CI lief in sein Limit von 10 Minuten. Jede Zeile wird jetzt einmal je Scan geprüft (an jeder Stelle mit denselben Funden), etwa sechsmal schneller.
- `2026-11-27 21:39 UTC` · `v3.4.0` **Die Stufen je Teil bleiben, und die GUI übernimmt, was ein anderes Programm gespeichert hat** ([CLI](docs/CLI_Usage_DE.md#logs)): `llm-cli logs level` und die Zeile im Framework-Log-Fenster schreiben `log_levels` jetzt in `config.yml` (es galt nur für das laufende Programm und ging bei seinem nächsten Start verloren). Eine laufende GUI übernimmt die Einstellungen, die eine KI-App in einem anderen Programm über `update_settings` geändert hat, sobald ihre Aktivitätszeile ankommt, und Datei > Einstellungen... und Hilfe > Framework-Log... lesen `config.yml` beim Öffnen neu, also zeigt sich eine Änderung mit `llm-cli` dort ohne Neustart.
- `2026-11-27 19:27 UTC` · `v3.4.0` **Code, den nur Tests aufriefen, ist dort angeschlossen, wo das Design ihn vorsieht** ([Design](docs/DESIGN_DE.md#tests-ci-und-die-windows-fallen)): Der Record eines Builds sagt jetzt, wie er endete (Grund, Exit-Status und Stufe), wie es `build_info.json` tut; die Ditto-Konsole schaut sofort nach, wenn du sie öffnest, statt nach ihrem Abfrageintervall; ein Umzug deiner Zugangsdaten in den Schlüsselbund des Systems prüft den Schlüsselbund neu, also reicht es, ihn vorher zu entsperren, ohne Neustart, und nach dem Verlassen eines Passworts oder eines Credential-Helfers sind dessen Schlüssel auch im laufenden Programm vergessen.
- `2026-11-24 18:40 UTC` · `v3.4.0` **`module create --formats` nimmt einen mit `module propose-values --json` gespeicherten Vorschlag** ([CLI](docs/CLI_Usage_DE.md#module-propose-values)): Die Datei wurde abgelehnt (ihre Felder `id`, `complete` und `proposed` wurden als Werte eines Formats gelesen); jetzt wird jedes vorgeschlagene Format als seine Werte genommen, vom einen Leser der Formate, den auch der Wizard und die Tools nutzen. Das YAML von `--out DATEI` wird gelesen wie bisher. 3 neue Tests (`tests/test_saved_format_proposal.py`).
- `2026-11-23 11:00 UTC` · `v3.4.0` **README und Features gegen die Roadmap geprüft: was noch nicht auf echter Hardware gelaufen ist, sagt das jetzt** ([Features](docs/Features_DE.md#das-board-bündel), [README](README_DE.md#allgemeine-arm64-cpu-raspberry-pi-orange-pi-banana-pi)): Die Roadmap listet auf, was geplant ist; die Dokumente wurden dagegen geprüft, und fünf Stellen lasen sich, als sei die Sache bewiesen. Das Board-Bündel (sein Installer, der Root-Helfer, das Gateway, die Engines) und die Vision-Engine `llmcf-detect` auf einer Rockchip-NPU sind gebaut und gegen unechte SSH-Kanäle, simulierte Boards und eine simulierte NPU getestet und auf keinem echten Board gelaufen; die Kamera- und Videowege und die anderen Arten von Vision-Modellen sind geplant, und die Routen dafür im Vorschlag eines Bausteins sind nur Erklärungen. Die Profile des allgemeinen ARM64-Targets (Raspberry Pi 4 und 5, der Zero 2 W, die Allwinner- und Amlogic-Boards) sind aus den Daten der Chips gebaut und in den Tests des Frameworks getestet, noch ohne gemessene Token pro Sekunde. Die Agenten des ACP-Chats sind mit einem Ersatz-Agenten getestet; ein Lauf mit einem echten Agenten eines Dritten ist geplant. Das Koppeln eines Boards ist nur gegen simulierte Boards gelaufen. Jede dieser Stellen trägt jetzt eine Stand-Zeile, die den geplanten Teil nennt und auf die Roadmap zeigt. Die Abschnitte über die GPU-Builds der selbst gebauten Laufzeit, den Community-Zoo, die Deinstallierer und „Was als Nächstes kommt“ sagten schon, was geplant ist, und blieben unverändert.
- `2026-11-23 09:30 UTC` · `v3.4.0` **Die Dokumente sagen, was der Code liefert: der Datenschutzfilter, der Scrub, die neuen Teile des Assistenten und ein falsches Versprechen zu einem entfernten privaten Wert** ([Features](docs/Features_DE.md#datenschutzfilter-für-cloud-anbieter), [Leitfaden für Modulentwickler](docs/Module_Developer_Guide_DE.md#310-werte-die-für-diesen-computer-privat-sind-bleiben-aus-dem-modul), [README](README_DE.md)): Der Text des Datenschutzfilters sagte, ein Geheimnis werde „nie wiederhergestellt“; seit den Platzhaltern kommt es im Text der Antwort zurück, den du liest (und nur dort), und der Text beschreibt jetzt auch den Filterhinweis und seine Markierungen. Der Text des Scrubs nannte `<ip>` und `<user>` für jede Datei; die Dateien eines Target-, Rezept- oder Block-Pakets bekommen `ip-removed`, `user-removed` und die anderen Wörter. Die Dokumente des Modul-Assistenten erwähnten die private lokale Ebene (`modules_env`, `module local`), `module delete` und die Abhängigkeitsliste (`module deps`, `--dependencies`, `module propose-dependencies`, den Herstellerspeicher) gar nicht; jetzt tun sie es, im Leitfaden für Modulentwickler (Abschnitte 3.10 bis 3.12), in der Features-Liste und im README, und jeder Teil, der noch nur geplant ist (das Zugangsdatum mit Namen für ein Werkzeug, die Filter-Markierungen in der Bestätigung eines Werkzeugs, die Fakten über Anforderungen aus Deep Ingest, die Reparaturen von Mojo und Miracle für eine fehlende Abhängigkeit, der Orange Pi 6), sagt das. Die Hilfe des Befehls, die Frage des Fensters und zwei Dokumente versprachen, ein Modul, das `${LOCAL_NAME}` eines entfernten Werts noch enthält, „bekommt eine leere Variable“; die Stufenmodule laufen mit `set -u`, die Stufe bricht dort also mit „Variable nicht gesetzt“ ab, und das sagen sie jetzt.
- `2026-11-13 01:40 UTC` · `v3.4.0` **Ein Modellordner aus `hf download --local-dir` baut, und eine Eingabe, die das Stufen-Konto nicht lesen kann, wird benannt** ([Design](docs/DESIGN_DE.md#build-pipeline-und-target-module)): Die Buchführung des Download-Werkzeugs in `.cache/huggingface/` (eine Datei davon nur für ihren Besitzer lesbar) wurde mit dem Modell eingebunden, und die Eingabeprüfung des Stufen-Kontos verweigerte den ganzen Modellordner, ohne die Datei zu nennen. Die Buchführung bleibt jetzt aus der Einbindung des Modells heraus (der Ordner wird ohne sie Eintrag für Eintrag eingebunden; vom Modell fehlt nichts), und die Prüfung nennt im Build-Log den ersten Eintrag, den sie nicht lesen oder öffnen kann, relativ zur Eingabe (`input-model/sub/file`).
- `2026-11-13 01:40 UTC` · `v3.4.0` **Ein Update des Frameworks, das die Laufzeit-Schicht ändert, hält nicht mehr jeden Build an** ([Design](docs/DESIGN_DE.md#build-pipeline-und-target-module)): Die von der früheren Version zusammengesetzte Schicht wurde als geändert verweigert, bis Mojo Miracle sie wiederherstellte. Jedes Zusammensetzen schreibt jetzt einen Zusammensetzungs-Eintrag neben die Schicht (geschützt wie sie), und die mitgelieferte Kopie trägt die Geschichte ihrer Manifeste; eine Schicht, die Byte für Byte zu ihrem Eintrag passt, mit den Werkzeugen des Werkzeugvorrats und einem Manifest, das die Geschichte unter der Version des Eintrags kennt, bekommt das Urteil `earlier` und wird vom nächsten Build neu zusammengesetzt, als Build-Warnung gezeigt und protokolliert (`reassembled`). Eine von Hand geänderte Schicht, ein unbekanntes Manifest oder ein fehlender oder ungeschützter Eintrag bleibt verweigert wie bisher. Eine Schicht, die zusammengesetzt wurde, bevor Einträge geführt wurden, wird noch einmal verweigert; der erste Build, der eine Schicht unverändert vorfindet, schreibt ihren Eintrag.
- `2026-11-13 01:02 UTC` · `v3.4.0` **Ein Modul aus dem Modul-Assistenten wirklich in seinem Build-Image gebaut: Offline-Builds von Target-Images und der F16-Schritt jedes ersten Builds gehen wieder** ([Design](docs/DESIGN_DE.md#targets-hardware-und-vorlagen)): ein Modul, das `llm-cli module create` aus der Probe eines Raspberry Pi 4 gemacht hat, bekam sein Build-Image im Offline-Modus aus dem Preload des Builds gebaut, wandelte SmolLM2-135M-Instruct, quantisierte es nach Q4_K_M (105 MB), baute das Board-Paket mit llama-cli und llama-server für aarch64 und wurde als getestet markiert. Zwei Fehler hielten es auf und sind behoben: die geprüfte llama.cpp-Kopie im Build-Kontext verlor ihre Ausführbar-Bits, so lehnte die Prüfung des Dockerfiles (`git status` muss sauber sein) jeden Offline-Build eines Target-Images ab (`build_image.stage_llama_copy` behält das Bit); und der Ordner des eigenen F16-Zwischenstands des Builds (`work/f16`) war keiner, den das Stufen-Konto schreiben darf, so scheiterte die Konvertierungsstufe beim ersten Build eines Modells mit „Permission denied“ (`stage_user.sh` macht ihn beschreibbar wie die anderen des Arbeitsordners, und ein Root-Host gibt ihm den Besitzer des Arbeitsordners). Gefunden und in der Roadmap geplant: die Werkzeuge der Laufzeitschicht im Preload des Builds, ein Framework-Update, das die Laufzeitschicht ändert, und ein Modellordner aus `hf download --local-dir`.
- `2026-11-12 05:51 UTC` · `v3.4.0` **Ein Build und ein Modellarchiv lassen weg, was das Training in einem Repository zurückließ** ([Design](docs/DESIGN_DE.md#hugging-face)): TensorBoard-Logs (`runs/`, `events.out.tfevents.*`), `trainer_state.json` und gespeicherte Checkpoints (`checkpoint-*/`) werden nicht mehr bereitgestellt oder archiviert; keine Konvertierung liest sie. Das Archiv von SmolLM2-135M-Instruct trug solche Logs.
- `2026-11-12 04:44 UTC` · `v3.4.0` **Die Distributionspakete eines Build-Preloads werden auch unter Windows eingelesen** ([Design](docs/DESIGN_DE.md#installer-plattformen-und-abhängigkeiten)): gpg liest einen `--keyring`-Namen ohne Schrägstrich als Datei in seinem Home-Ordner, und ein Windows-Pfad hat nur Backslashes; das gpgv, das Git für Windows mitbringt, prüfte daher gegen einen Schlüsselbund, den es nicht gab, und lehnte jedes Preload ab. gpgv läuft jetzt in seinem eigenen Home-Ordner (`--homedir .`) und bekommt jede Datei mit ihrem bloßen Namen, sodass gar kein Laufwerksbuchstabe mehr bei ihm ankommt (dieses gpgv liest `C:/...` als URL und ein `--homedir C:/...` als Ordner unterhalb des aktuellen), und eine Ablehnung nennt den Grund, den gpgv selbst angibt.
- `2026-11-11 18:53 UTC` · `v3.4.0` **Die Linux-Testjobs scheitern nicht mehr, wenn die Runner von GitHub `*.ubuntu.com` nicht erreichen** ([Design](docs/DESIGN_DE.md#tests-ci-und-die-windows-fallen)): `scripts/ci_qt_libraries.sh` installiert nur die Qt-Bibliotheken, die dem Runner-Image fehlen, zuerst aus den eigenen Quellen des Runners und dann von offiziellen Ubuntu-Spiegeln auf anderen Hosts, von apt gegen denselben Ubuntu-Archivschlüsselbund geprüft. Die Runner hatten stundenlang das DNS von `*.ubuntu.com` verloren, und jeder Linux-Testjob scheiterte beim Einrichten. Außerdem gilt unter Windows ein Prozess, der mit Pipes, aber ohne Konsolenfenster gestartet wurde (ein CI-Runner, ein Dienst), nicht mehr als einer von pythonw.exe: Er bekommt nie eine native Meldung, die niemand schließen kann, und seine Kindprozesse behalten ihre Konsole. Die Linux-Testjobs lassen die Suite jetzt auf allen Kernen laufen (seriell waren sie über 45 Minuten gewachsen und wurden an ihrer Grenze abgebrochen, obwohl jeder Test bestanden hatte), und ein Testbericht, den GitHub nicht annimmt, lässt keinen Job mehr scheitern.
- `2026-11-10 20:47 UTC` · `v3.4.0` **Der Kommentar der Konvertierungsstufe zur Importance-Matrix-Datei sagt, was das gepinnte llama.cpp tut**: `llama-imatrix -o imatrix.dat` schreibt das GGUF-Format der Importance-Matrix (mit einer Warnung zum Namen), nicht das alte; `llama-quantize --imatrix` liest es, Builds waren also nicht betroffen. Geändert in der Vorlage und in den Targets Rockchip und ARM64 gleich.
- `2026-11-10 18:57 UTC` · `v3.4.0` **Ein mit `preload.ps1` unter Windows gemachtes Preload wird angenommen**: Das Skript trägt jede Datei in einem PowerShell-Here-String, der den letzten Zeilenumbruch weglässt, sodass `sources.json` ihre letzte Zeilenschaltung verlor und das Preload eines Builds als „nicht das Rezept, das das Manifest nennt“ abgelehnt wurde; jeder Teil wird jetzt Byte für Byte zurückgeschrieben, im Skript des Installers und in dem des Builds. Die Tests des Build-Preloads schreiben das Rezept außerdem als genaue Bytes, die Windows zu CRLF gemacht hatte.
- `2026-11-10 17:56 UTC` · `v3.4.0` **Der Test, der `preload.ps1` mit PowerShell parst, funktioniert**: Er gab `[ref]` eine Variable, die es noch nicht gab, was PowerShell ablehnt, sodass er auf den Runnern mit PowerShell scheiterte, bevor die Datei geparst war.
- `2026-11-10 17:08 UTC` · `v3.4.0` **Zwei Tests, die nur in der CI scheiterten**: Der Test der gemeinsamen Installation startet die CLI mit UTF-8-Ausgabe (er entfernte jede `PYTHON*`-Variable, sodass die Codepage von Windows die Zeichen der CLI nicht ausgeben konnte), und der Test der GUI-Brücke wartet, bis das zweite Fenster läuft und nicht mehr wartet, was einen Moment auseinander liegt.
- `2026-11-10 15:21 UTC` · `v3.4.0` **Die Tests des Build-Test-Eintrags laufen unter Windows und ohne das GUI-Extra**: Die Prüfung, dass der Eintrag über seinen POSIX-Modus privat ist, läuft nur, wo Dateien POSIX-Modi haben, und der Builder-Test nimmt die Qt-Application-Fixture und wird darum in einer Installation ohne PySide6 übersprungen.
- `2026-11-10 14:24 UTC` · `v3.4.0` **Ein `pytest` ohne Pfad sammelt nur `tests/`** (`testpaths` in `pyproject.toml`): Die CI startet pytest ohne Pfad, und es sammelte das Framework-Modul `orchestrator/Core/module_test.py` als Testdatei (sein Name passt auf das Muster von pytest), importierte es aus seinem eigenen Ordner und las `orchestrator` damit als `orchestrator/Core/orchestrator.py`; jeder Test, der danach das Framework importierte, ließ sich nicht laden.
- `2026-11-10 11:21 UTC` · `v3.4.0` **Die Config-Stufe der Vorlage setzt `GGML_NEON` und `GGML_FP16` nicht mehr** ([Leitfaden](docs/Module_Developer_Guide_DE.md#6-die-stufen-des-builds)): llama.cpp hat am Pin keine dieser Optionen (NEON ist die Grundausstattung von ARMv8-A, FP16 ein Tag von `GGML_CPU_ARM_ARCH`), CMake hat sie also ignoriert. Ein Test prüft jedes `-DGGML_*`/`-DLLAMA_*`, das ein Stufenmodul setzt, gegen die Optionsliste von llama.cpp am Pin (`tests/fixtures/llama_cpp_cmake_options.txt`).
- `2026-11-10 10:49 UTC` · `v3.4.0` **Ein Target aus dem Modul-Assistenten, `llm-cli module create` oder von einer KI wird von der Probe gefunden, aus der es entstand** ([Design](docs/DESIGN_DE.md#targets-hardware-und-vorlagen)): Sein Board ist der SoC der Probe (mit dem Board-Namen der Probe als Bezeichnung) statt des Modulnamens; jedes erzeugte Target ist als ungetestet markiert, bis ein Lauf auf seinem Board es belegt, nicht nur das einer KI; `list_targets` und der Build-Plan geben ihm dasselbe Vertrauen (`own`, `ai-generated`); sein Build-Image bekommt GCC für das System des Moduls, den der Cross-Build des Board-Pakets braucht; die Texte des Assistenten sind englisch und deutsch, seine Zusammenfassung ist reiner Text, und seine Flags-Seite sagt, dass der Cross-Build die Flags nutzt. Der Import des Assistenten schlägt den Modulnamen aus dem Board der Probe vor (sonst ihrem SoC oder ihrer CPU, eindeutig unter deinen Targets) statt „Generic_Target“, das SDK aus dem aktuellen Probe-Schema und keine Flags (das Build-Rezept plant sie aus der Probe des Boards; er schlug `-DGGML_NEON=ON` vor, keine Option von llama.cpp); er ergänzt keine Cross-Compiler-Pakete mehr. Texte, die die Flags „nie angewendet“ nannten, sagen jetzt, was stimmt: Die Config-Stufe nutzt sie für den Cross-Build des Board-Pakets, wo der Plan aus der Probe des Boards gewinnt, und der `runtime:`-Block hält sie als Aufzeichnung. `llm-cli module create` nimmt jeden Wert des Assistenten als Option (`--description`, `--base-image`, `--packages`, `--cpu-flags`, `--cmake-flags`, `--setup-commands`, `--quantization-logic`, `--knowledge-root`), legt `--probe` wie der Assistent im Probe-Speicher ab und schlägt Name, Architektur und SDK aus ihr vor ([CLI](docs/CLI_Usage_DE.md#module-create)).
- `2026-11-10 02:44 UTC` · `v3.4.0` **Der Ende-zu-Ende-Test der Vision-Engine lädt keine Rust-Toolchain mehr in das Home eines Tests**: Ohne seine Programme aus dem Rust-Job der CI baut er sie nur, wenn die gepinnte Toolchain installiert ist, und überspringt sich sonst mit diesem Grund, wie es die Tests von llmcf-install schon taten (die Prüfung ist `missing_rust_toolchain` in `tests/conftest.py`, von beiden genutzt). In den Testjobs der CI hatte rustup die ganze Toolchain in das umgeleitete Home geladen, was das Speicherbudget des Laufs sprengte.
- `2026-11-09 23:40 UTC` · `v3.4.0` **Keine Sandbox-Pfade einer KI mehr in den Übergabedateien**: Die Review-Funde vom 2026-10-10 nannten neunmal den Arbeitsordner einer KI-Sitzung (mit ihrer Sitzungs-ID); dort steht jetzt `<scratchpad>/`. Der erweiterte Leck-Scan hat sie gefunden.
- `2026-11-09 21:59 UTC` · `v3.4.0` **Der letzte CodeQL-Fund ist im Test behoben** ([Design](docs/DESIGN_DE.md#tests-ci-und-die-windows-fallen)): Die paramiko-Falle in `tests/test_security_quick_fixes.py` reicht das Geheimnis unbenannt weiter, sodass der Test dasselbe beweist und CodeQL es nicht mehr als Klartext-Logging liest.
- `2026-11-09 21:16 UTC` · `v3.4.0` **Die Funde von CodeQL sind im Code behoben** ([Design](docs/DESIGN_DE.md#tests-ci-und-die-windows-fallen)): Eine Lizenzadresse zählt jetzt nur auf der eigenen Website der Lizenz, verglichen als ausgelesener Host (vorher zählte auch ein Host, der nur auf dieselben Buchstaben endete, etwa `notgnu.org`, oder ein Creative-Commons-Name in der Abfrage einer anderen Website); die IPv6-mDNS-Frage der Kopplung geht von einem Socket aus, der an die Link-Local-Adresse dieses Computers auf dieser Verbindung gebunden ist statt an alle Schnittstellen; der Client für Sprachmodelle behält keinen Hash eines API-Schlüssels mehr, um Adapter wiederzuverwenden, er vergleicht den Schlüssel selbst in konstanter Zeit; die letzte Logzeile des Secrets-Managers, die den gespeicherten Eintrag nannte, tut es nicht mehr; die Board-Stufe „password“ heißt im Code `TIER_PLAIN_LOGIN` (ihr gespeichertes Wort bleibt `password`). Ohne Änderung des Verhaltens: Modi, die andere lesen oder ausführen dürfen, kommen aus `orchestrator/utils/modes.py`, aus den `stat`-Bits gebaut, die der Tests aus `tests/file_modes.py`; die Tests vergleichen Hostnamen als ausgelesene Hosts (`tests/hosts.py`); ein HTTPS-Testserver erlaubt nur TLS 1.2 und neuer; die Rust-Tests des Gateways maskieren, was sie von einem empfangenen Text zeigen, wenn sie fehlschlagen; `llmcf-pair` baut seine Zähler-Nonce aus dem Zähler und schreibt seine HKDF-Schlüssel in den Schlüsseltyp der Chiffre, mit Tests mit bekannten Antworten, die Schlüssel und Frames festhalten.
- `2026-11-09 08:01 UTC` · `v3.4.0` **Eine offene Werkzeug-Freigabe verschwindet unter Windows nicht mehr kurz**: Während ein Fenster oder der Freigabe-Wächter `tool_approvals.json` ersetzte, bekam ein anderer Leser einen Freigabefehler, hielt die Datei für beschädigt und sah in diesem Moment keine Freigabe. Ein Leser wartet jetzt, bis der Schreiber die Datei ersetzt hat: Der Schreiber legt direkt vor dem Ersetzen eine Fertig-Marke (`.tool_approvals.replacing`) neben die Datei und entfernt sie direkt danach, und ein Leser wartet, solange sie da ist, höchstens 2 Sekunden, ohne eine Sperre zu nehmen, und versucht es als Rückfall unter Windows kurz erneut, wie das Schreiben es schon tat (`orchestrator/utils/atomic.py`, `read_text`).
- `2026-11-08 15:33 UTC` · `v3.4.0` **Zwei Komponenten mit demselben Konto bekommen ihre Units in einem Lauf** ([Design](docs/DESIGN_DE.md#deployment-auf-boards)): Mit Autostart für zwei Komponenten, die unter demselben Konto laufen (die Vorgabe `llmcf`), legte llmcf-install das Konto für die erste an und scheiterte dann an der zweiten (`useradd`: das Konto gibt es schon). Die zweite findet es jetzt im selben Lauf angelegt und macht weiter.
- `2026-11-08 01:20 UTC` · `v3.4.0` **Der Windows-Installer läuft wieder** ([Design](docs/DESIGN_DE.md#installer-plattformen-und-abhängigkeiten)): `install.bat` brach mit und ohne Administratorrechte ab, bevor es etwas tat („Ungültiger Variablenverweis“), weil eine Meldung `$InstallDir:` schrieb, was PowerShell wie eine Variable mit Laufwerk (etwa `$env:`) liest. Dort steht jetzt `${InstallDir}:`, und `tests/test_powershell_variable_refs.py` prüft `install.bat` und jedes PowerShell-Skript auf eine einfache Variable mit Doppelpunkt dahinter.

### Sicherheit
- `2026-12-27 03:35 UTC` · `v3.4.0` **Der Tresor für Zugangsdaten nutzt AES-256-GCM, und jeder Eintrag ist an seinen Namen und seinen Tresor gebunden** ([Design](docs/DESIGN_DE.md#architektur-im-überblick), [Entscheidung](docs/DESIGN_DE.md#decision-round-161)): Das Format des Tresors ist jetzt Version 3. Jeder API-Schlüssel, jedes Token und jede Anmeldung wird mit einem 256-Bit-Schlüssel und jedes Mal einer neuen zufälligen Nonce verschlüsselt (vorher: Fernet, AES-128-CBC mit HMAC-SHA256). Ein Eintrag, der unter einen anderen Namen oder in einen anderen Tresor kopiert wurde, lässt sich nicht öffnen, ein veränderter ebenso wenig. Ein Schlüssel aus deiner Passphrase oder deinem Credential-Helper wird mit Argon2id gestreckt (3 Durchläufe, 64 MiB Arbeitsspeicher) statt mit scrypt. Der Tresor im Dienst `llmcf-store` nutzt dasselbe Format. Ein Tresor jeder anderen Version wird mit seinem Grund abgelehnt und nie verändert.
- `2026-12-22 20:24 UTC` · `v3.4.0` **Das Guthaben des Kontos behält nichts, was aus einem API-Schlüssel abgeleitet ist, und eine GitHub-Adresse wird an ihrem Host erkannt** ([Entscheidungen zu Secrets](docs/DESIGN_DE.md#secrets-anmeldung-und-konten), [CodeQL](docs/DESIGN_DE.md#tests-ci-und-die-windows-fallen)): Das behaltene Guthaben war nach einem kurzen SHA-256-Hash des Schlüssels benannt; jetzt nur nach dem Weg und seiner Adresse, ein nach einem Schlüssel-Hash benannter Stand wird aus der Datei entfernt, und ein anderer Schlüssel im selben Prozess liest das Guthaben sofort neu. Das Projekt-Manifest und das erzeugte Manifest der Abhängigkeiten nehmen eine Adresse nur dann als GitHub-Repository, wenn ihr Host github.com ist, nicht mehr, wenn "github.com/" irgendwo darin steht. Die Tests vergleichen Hostnamen als zerlegte Hosts und entpacken Archive mit dem geprüften `safe_extract_tar` des Frameworks. Jeder Modus, mit dem andere lesen, ausführen oder (beim Socket von llmcf-store die Gruppe) verbinden dürfen, ist ein benannter Modus (`orchestrator/utils/modes.py`, neu `GROUP_CONNECT` 0660); die Tests des Datenschutzfilters nennen ein getipptes Geheimnis nicht mehr `password`; `llmcf-install` nennt eine Datei im Home des Board-Kontos in seinem Bericht als `~/...`, ohne den Ordner des Kontos. Das behebt alle 32 offenen CodeQL-Funde, ohne zu ändern, was der Code tut.
- `2026-12-22 10:52 UTC` · `v3.4.0` **Der Absturz in `ImageMath` von pillow (GHSA-rr9w-vmjp-9cg9 / CVE-2026-137940) wird nur übergangen, bis pillow 13.1.0 erscheint** ([Sicherheitsmodell](docs/DESIGN_DE.md#sicherheitsmodell), [Entscheidung](docs/DESIGN_DE.md#decision-round-157)): Jedes pillow bis 13.0.0 ist betroffen, und das behobene 13.1.0 ist noch nicht veröffentlicht; pillow kommt nur über fastembed, und llmcf ruft `ImageMath` nie auf. pip-audit übergeht einen Fund nur als Eintrag von `[[tool.llmcf.audit-exception]]` in `pyproject.toml` und nur, solange jede Festlegung seines Pakets unter `fixed-in` des Eintrags liegt; `scripts/fresh_deps.py` baut die Argumente für die CI, den geplanten Update-Lauf und die frische Auflösung der Installer und sagt, was es übergeht. Die Ausnahme endet mit ihrer Behebung: `security.yml` schlägt fehl, sobald 13.1.0 auf PyPI liegt, und die Tests schlagen fehl, sobald der Lock es festlegt; dann wird das neueste pillow genommen und der Eintrag entfernt. Die frische Auflösung der Installer liest außerdem eine Tabellenliste in `pyproject.toml` nicht mehr als Daten der Ausnahmen von der Wartezeit.
- `2026-12-09 04:05 UTC` · `v3.4.0` **Vision-Engine und Board-Programme werden mit einem serde gebaut, das noch veröffentlicht ist**: crates.io hat serde, serde_core und serde_derive 1.0.229 zurückgezogen (yanked), das `llmcf-detect` festlegt und serde_json in `llmcf-gateway`, `llmcf-install` und `llmcf-pair` bringt; Festlegung und Lock-Datei halten jetzt 1.0.230, die Version, die es ersetzt, und `configs/project_dependencies.yml` führt sie, sodass Build und Abhängigkeitsprüfung (`cargo-deny`) wieder durchlaufen. Sonst ändert sich nichts.
- `2026-12-07 18:46 UTC` · `v3.4.0` **Die Board-Programme lesen JSON mit serde_json 1.0.157 (RUSTSEC-2026-0650)**: Ein präparierter JSON-Wert konnte die Verschachtelungsgrenze von 128 in serde_json umgehen und den Stack überlaufen lassen; Gateway, Vision-Engine, Board-Installer und Kopplungshelfer lesen damit JSON aus dem Netz oder aus Dateien. Die exakte Festlegung aller vier geht von 1.0.128 auf 1.0.157, die erste korrigierte Version (sie nimmt `zmij` statt `ryu` für die Ausgabe von Zahlen, MIT, derselbe Autor); fmt, clippy, die Tests des Workspace und cargo-deny bestehen.
- `2026-12-07 01:24 UTC` · `v3.4.0` **filelock 4.3.2 behebt 30 bekannte Schwachstellen von 4.2.9** ([Mitwirken](CONTRIBUTING_DE.md#2-abhängigkeiten)): pip-audit fand 30 Advisories in filelock 4.2.9 (zwei Prozesse halten dieselbe Sperre, eine Sperrdatei, die ein anderes lokales Konto entfernen oder umleiten kann, überschrittene Zeitlimits), alle in 4.3.0 behoben. Die Ausnahmen von der Wartezeit für pypdf, filelock und openai waren abgelaufen, standen aber noch in `pyproject.toml`, weil der wöchentliche Update-Lauf, der sie entfernt, an einem Test scheiterte (unten); so hielten sie filelock zurück. Jetzt sind sie entfernt, und das Lock nimmt filelock 4.3.2, die neueste Version jenseits der 5 Tage Wartezeit. Sonst ändert sich im Lock nichts.
- `2026-12-02 21:55 UTC` · `v3.4.0` **Gateway und Vision-Engine werden mit einem pin-project-lite gebaut, das noch veröffentlicht ist**: crates.io hat pin-project-lite 0.2.1 bis 0.2.18 zurückgezogen (yanked), das tokio und hyper in `llmcf-gateway` und `llmcf-detect` brachten; die Lock-Datei hält jetzt 0.2.19, sodass Build und Abhängigkeitsprüfung (`cargo-deny`) wieder durchlaufen. Sonst ändert sich nichts.
- `2026-12-01 03:25 UTC` · `v3.4.0` **Der Board-Installer wird mit einer SHA-2-Bibliothek gebaut, die noch veröffentlicht ist**: crates.io hat sha2 0.11.2 zurückgezogen (yanked), das ed25519-dalek 3.0.0 in `llmcf-install` brachte; die Lock-Datei hält jetzt 0.11.3, die Version, die sie ersetzt, sodass Build und Abhängigkeitsprüfung (`cargo-deny`) wieder durchlaufen. Sonst ändert sich nichts.
- `2026-11-29 22:40 UTC` · `v3.4.0` **Der Installer auf dem Board prüft Signaturen mit der behobenen Kurven-Bibliothek** ([Design](docs/DESIGN_DE.md#sicherheitsmodell)): RUSTSEC-2026-0620 betrifft curve25519-dalek bis 5.0.0, nur sein AVX-512-Backend. `llmcf-install` nutzt jetzt ed25519-dalek 3.0.0 mit curve25519-dalek 5.1.0, wo es behoben ist. `llmcf-pair` behält curve25519-dalek 4.1.3 über spake2 0.4.0, das noch keine stabile Version auf 5.x hat; dieser Weg ist nicht betroffen (4.x wählt AVX-512 nur mit einem Nightly-Compiler, und das Framework baut mit seiner festgelegten stabilen Toolchain und ohne AVX-512-Zielfeature), und die Ausnahme von cargo-deny dafür sagt das und fällt weg, sobald spake2 auf 5.x geht.
- `2026-11-29 14:44 UTC` · `v3.4.0` **Wer du bist, wird an einer Stelle geprüft, und nur du setzt einen abgebrochenen Build fort** ([Design](docs/DESIGN_DE.md#tests-ci-und-die-windows-fallen)): Ob ein Aufruf von dir kommt (dem Fenster des Frameworks oder dem Terminal), entschieden zehn eigene Konstanten und etwa zwanzig direkt geschriebene Prüfungen; jetzt geht jede Prüfung durch eine Funktion, die alles andere von vornherein ablehnt. Die Prüfung eines abgebrochenen Builds ließ außerdem den Aufrufer des eigenen Fensters des Frameworks als dich gelten, den nur eine Löschung trägt, um die eine KI bat; das Fortsetzen eines solchen Builds und seine Frage an eine KI zählen jetzt nur deine eigene Antwort, wie das Design des Builds es sagte. Sonst ändert sich nichts.
- `2026-11-28 02:40 UTC` · `v3.4.0` **Der Login auf ein Board ist an den Host-Key gebunden, der kurz davor geprüft wurde** ([Design](docs/DESIGN_DE.md#ssh-host-schlüssel-und-das-paket-remote)): eine Board-Sitzung liest den Host-Key des Boards über eine eigene Verbindung und prüft ihn gegen den vertrauten Key, den Fingerprint, der dir gezeigt wurde, und das gemeinte Board; der Login ist eine zweite Verbindung. Der Key dieser angemeldeten Verbindung muss jetzt derselbe Key sein; ein anderer schließt den Login sofort mit der Meldung eines geänderten Host-Keys, bevor ein Befehl läuft. Über OpenSSH, das den Key selbst gegen die known_hosts des Frameworks prüft, ändert sich nichts.
- `2026-11-13 12:07 UTC` · `v3.4.0` **Nirgends ein Soup Sieve vor 4.0: CVE-2026-126190 ist aus dem Lock verschwunden, und pip-audit übergeht nichts** ([Design](docs/DESIGN_DE.md#sicherheitsmodell), [Mitwirken](CONTRIBUTING_DE.md#2-abhängigkeiten)): `pyproject.toml` ersetzt jede Anforderung auf Soup Sieve durch `soupsieve>=4.0 ; python_full_version >= '3.11.5'`, daher legen `uv.lock`, `requirements.txt` und `requirements-gui.txt` nur 4.0 fest, und auf Python vor 3.11.5 (Debian 12 und Raspberry Pi OS bringen 3.11.2 mit; das Minimum bleibt 3.11) wird Soup Sieve gar nicht installiert. Beautiful Soup braucht es nur für CSS-Selektoren, die llmcf nie ausführt; `find()` funktioniert ohne es, und seine eine Warnung dazu wird mit genau ihrem Text stumm geschaltet. Der getestete Stand, das Offline-Preload und die frische Auflösung (die dieselbe `pyproject.toml` lockt, also hält der Resolver die Regel ein) folgen alle; die frische Auflösung war auf einem solchen Python bisher immer auf den getesteten Stand zurückgefallen, weil ihr pip-audit 2.10 fand. Die Selbstprüfung der Installer erlaubt in `pip check` nur diese eine fehlende Abhängigkeit, und nur vor 3.11.5. `security.yml` übergeht keinen Fund mehr, und ein Test hält die Liste der übergangenen Funde leer und lehnt ein Soup Sieve vor 4.0 im Lock oder einem Export ab. Geprüft auf CPython 3.11.3 (getesteter Stand und frischer Satz installiert wie im Installer, Selbstprüfung, die Lizenztests) und 3.11.18.
- `2026-11-13 02:07 UTC` · `v3.4.0` **llmcf führt nie einen CSS-Selektor aus, daher erreicht es Soup Sieves CVE-2026-126190 nicht** ([Design](docs/DESIGN_DE.md#sicherheitsmodell)): Die Ansicht einer Lizenzdatei auf einer abgerufenen Seite wird mit Beautiful Soups `find()` statt mit sechs CSS-Selektoren gesucht, mit denselben Ergebnissen. Das behobene Soup Sieve 4.0 braucht Python 3.11.5, daher behält der Lock 2.10 für ältere 3.11 (Debian 12 bringt 3.11.2); pip-audit übergeht diesen einen Fund mit seinem Grund, und ein Test lehnt jeden CSS-Selektor im Code des Frameworks ab. Außerdem läuft der Testjob ohne GUI auf allen Kernen: Seriell war er über seine Grenze von 30 Minuten gewachsen.
- `2026-11-10 13:06 UTC` · `v3.4.0` **Eine ausstehende Freigabe läuft nur auf das Ja zur jetzt gestellten Frage, auch wenn zwei Blicke oder eine ältere Kopie der Datei zusammentreffen** ([Design](docs/DESIGN_DE.md#bausteine-und-entscheidungen)): Der Prozess, der einen Aufruf hält, der auf deine Freigabe wartet, sucht deine Antwort in einem Überwachungs-Thread und wenn er dazu aufgefordert wird; zwei Blicke im selben Moment konnten auf einer veralteten Sicht entscheiden. Ein Blick, der eine ältere, über die Datei zurückgelegte Kopie von `tool_approvals.json` gelesen hatte (mit deinem Ja zu einer früheren Frage), während ein anderer Blick diese Frage erneut stellte, konnte den Aufruf auf dieses Ja starten, das du der damals gestellten Frage nicht gegeben hattest; in anderer Reihenfolge konnte die Frage mit schon überholten Fakten erneut gestellt werden. Jetzt bekommt jede Fragestellung einen neuen Zufallswert, den der haltende Prozess auch im Speicher hält, und der Aufruf startet, oder die Frage wird erneut gestellt, nur über ein Vergleichen-und-Tauschen unter der Sperre der Schreiber: Die Datei muss den Eintrag noch so enthalten, wie der Blick ihn gelesen hat, und der Prozess muss noch fragen, was er fragte, als der Blick begann. Eine veraltete Sicht startet nie etwas; schlimmstenfalls wirst du ein weiteres Mal gefragt. Leser nehmen weiterhin keine Sperre, unter Windows wartet also nichts länger.

## [3.3.0] - 2026-11-06

### Hinzugefügt
- `2026-11-06 19:06 UTC` · `v3.3.0` **Kopplung während der Hardware-Probe: ein Probe-Kit, das das Board koppelt, ohne Netz und ohne Fingerabdruck-Frage** ([Features](docs/Features_DE.md#hardware-probe-und-neue-targets), [Design](docs/DESIGN_DE.md#ssh-host-schlüssel-und-das-paket-remote), [CLI](docs/CLI_Usage_DE.md#scan)): `llm-cli scan --kit ORDNER` (GUI: Builder-Tab > Scan / Import... > Make a Probe Kit for a Board...) schreibt den Ordner, den du zum Board trägst: die Probes und, wenn du es nicht abschaltest (`--no-pair` oder das Kästchen abhaken), den öffentlichen Schlüssel des Frameworks, seine Signer-Datei und eine Einmal-Zahl, 24 Stunden gültig. Einmal mit sudo auf dem Board gestartet, legt die Probe (3.4.0, `.py` und `.sh`) die root-eigene Schlüsselzeile und die Signer-Dateien des Frameworks ab, wie es die Kopplung über eine Passwort-Anmeldung tut, und schreibt die Fingerabdrücke der SSH-Host-Keys des Boards mit der Einmal-Zahl in ihr Ergebnis; ohne sudo sagt sie, dass die Kopplung übersprungen wurde, und die Hardware-Daten sind vollständig. Der Import des Ergebnisses (`scan --import`, Import from File) pinnt den Host-Key des Boards und markiert es als gekoppelt: Seine erste Anmeldung stellt keine Fingerabdruck-Frage. Ein Ergebnis eines anderen Frameworks, ein abgelaufenes oder ein benutztes wird schlicht abgelehnt, und die Hardware-Daten werden trotzdem importiert; eine alte Probe-Datei bleibt lesbar. Der Kopplungskern (`complete_pairing`) ist auch das eine Ende der Kurzcode-Kopplung. KI-Werkzeuge lesen nur, wie viele Kits warten und welche Boards so gekoppelt wurden (`list_devices`). Ein Windows-Board zu koppeln gibt es noch nicht (seine Probe sagt das).
- `2026-11-06 18:56 UTC` · `v3.3.0` **Ein Board während der Hardware-Probe mit einem Code koppeln, über ein Kabel, einen Hotspot oder das eigene Netz** ([Design](docs/DESIGN_DE.md#ssh-host-schlüssel-und-das-paket-remote), [CLI](docs/CLI_Usage_DE.md#deploy-devices)): Die mit sudo und `--pair-code` gestartete Probe startet `llmcf-pair`, das neue statische Rust-Programm des Frameworks für Boards, das einen 8-stelligen Code auf der Konsole des Boards zeigt und sich höchstens 10 Minuten lang per mDNS auf den lokalen Verbindungen meldet; `llm-cli deploy devices pair-code` und **Boards > Boards und Geräte... > Mit Code koppeln...** finden es, du gibst den Code ein, und SPAKE2 beweist beide Enden, ohne dass der Code oder ein Passwort über das Netz geht (3 falsche Codes beenden das Fenster, keine Sitzung dauert länger als es, nur private und Link-Local-Gegenstellen). Die SSH-Host-Keys des Boards werden ohne Host-Key-Frage festgehalten, die Schlüsselzeile und die Signer-Dateien des Frameworks gehen an das Board. Lokale Verbindungen (Kabel ohne Router, der Hotspot des Computers, das Board als Access Point) werden aufgelistet und benannt; `llmcf-pair` wird mit den anderen Werkzeugen gebaut, als statisch geprüft und veröffentlicht; PyNaCl ist ein direkter exakter Pin.
- `2026-11-06 18:23 UTC` · `v3.3.0` **Editoren und Agenten: eine Einrichtungsanleitung und Zed-Einträge zum Kopieren** ([Anleitung](docs/Editors_and_Agents_DE.md), [Design](docs/DESIGN_DE.md#acp-agent-ditto-in-editoren)): Eine Anleitung für Android Studio, Zed und JetBrains-IDEs deckt den MCP-Server des Frameworks in den ACP-Agenten eines Editors ab, Ditto als Agent des Editors und die Agenten, die du im eigenen Fenster des Frameworks auswählst (Claude Agent, Codex, Gemini CLI oder dein eigenes Programm: Registry oder eigener Befehl, Anmeldung über die eigene Anmeldung des Agenten, Schlüssel im Schlüsseltresor, Offline-Modus, die Prüfsummen-Regel, was der Agent sieht), mit einer Tabelle zur Fehlersuche aus den eigenen Meldungen des Frameworks; was keine Primärquelle bestätigt, ist als unbestätigt markiert. `llm-cli mcp config` und **Sicherheit > Verbindungen zu KI-Apps (MCP)...** geben jetzt auch den `context_servers`-Eintrag für Zed aus, und `llm-cli acp config` und **Datei > Einstellungen…** > **Ditto in Editoren** geben einen eigenen `agent_servers`-Eintrag für Zed mit `"type": "custom"` neben dem `acp.json`-Eintrag für JetBrains (`--json` gibt weiter den JetBrains-Eintrag aus), alle aus demselben Startbefehl wie bisher. Jede `llm-cli`-Zeile der Anleitung prüfen die Tests mit dem echten Argument-Parser.
- `2026-11-02 07:58 UTC` · `v3.3.0` **ACP-Agenten, die du auswählst: Claude Agent, Codex, Gemini CLI oder dein eigenes Programm, mit den Werkzeugen des Frameworks** ([Features](docs/Features_DE.md#acp-agenten-die-du-auswählst), [Design](docs/DESIGN_DE.md#acp-client-agenten-die-die-person-auswählt)): Neben Ditto (der Vorgabe im Chat, unverändert) wählt **Chatten mit:** im Chat-Panel einen externen Agenten, der das Agent Client Protocol spricht (Version 1, stdio). **Ditto > Agenten...** ruft die ACP-Registry nur auf deinen Klick ab, fügt einen Registry-Agenten hinzu, nachdem Name, Beschreibung, Verteilung, Lizenz, der genaue Befehl, der Download und seine Prüfsumme gezeigt sind („Nein“ ist vorgewählt), fügt dein eigenes Programm hinzu, meldet mit der eigenen Anmeldung des Agenten an (seine Browser-Anmeldung, seine Anmeldung in einem Konsolenfenster oder Schlüssel im Tresor für Zugangsdaten), speichert einen Schlüssel und entfernt einen Agenten über die Löschliste. Die Antwort des Agenten läuft ins Panel ein (Gedanken eingeklappt, Werkzeugaufrufe mit Stand, der Plan, Stopp), seine Berechtigungsfragen beantwortest du im eigenen Dialog des Frameworks (einmal erlauben oder ablehnen; „immer“ öffnet nur die Freigaben). Der Agent bekommt genau einen MCP-Server, den eigenen des Frameworks (`llm-cli mcp serve`, in Log und Audit als `acp-client:<Agentenname>` bezeichnet), so läuft jede Aktion über deine Berechtigungen, die Freigaben und das Audit-Log. Im Terminal: `llm-cli agents list|search|add|remove|login|run`. Eine KI kann nie einen Agenten hinzufügen, anmelden oder starten; der Offline-Modus lehnt einen Agenten ab, der das Internet braucht; das Schließen des Panels oder der Anwendung beendet die Agenten, die es gestartet hat (nur ihre eigenen Prozesse).
- `2026-11-02 07:55 UTC` · `v3.3.0` **Ditto in Editoren: llmcf als ACP-Agent** ([Design](docs/DESIGN_DE.md#acp-agent-ditto-in-editoren), [CLI](docs/CLI_Usage_DE.md#acp)): Editoren, die das Agent Client Protocol sprechen (Zed, JetBrains-IDEs, Android Studio, Neovim, Emacs), starten `llm-cli acp` und chatten mit Ditto, das das Framework mit seinen eigenen Tools steuert. Ein zusätzlicher Weg; Dittos Chat-Panel und `ditto ask` bleiben, wie sie sind. Jede Runde ist Dittos Chat-Runde, und jeder Tool-Aufruf läuft durch die Tool-Registry (deine Berechtigungen, Bestätigungen, ausstehende Freigaben, Audit-Log mit dem Kanal `acp` und der Selbstangabe des Editors, Ausgabefilter). Berechtigungsanfragen im Editor bieten nur „einmal erlauben“ und „ablehnen“ mit der eigenen Frage des Frameworks; eine Löschung oder ein Tool auf „im Framework bestätigen“ wird dort nie gefragt, und eine Frage, die der Editor nicht beantwortet, wird zu einer ausstehenden Freigabe im Framework. Die Projektordner des Editors erreichen das Modell nur als Labels (`project`, `project-2`), jeder Pfad in einem Prompt als `label:relativer/pfad` oder als sein Dateiname. Jeder Tool-Aufruf zeigt sich im Editor, während er läuft, ein Build, den Ditto gestartet hat, zeigt seinen Fortschritt und die vier Build-Stufen, Abbrechen beendet die Runde, Anbieter und Modell lassen sich je Sitzung wählen (nie gespeichert), Slash-Befehle `/status`, `/targets`, `/builds`, `/mojo`; der Experimentell-Hinweis ist die erste Nachricht jeder Sitzung. Solange Ditto keinen Anbieter hat, bietet der Editor „Ditto anmelden“ an; das führt die eigene Anmeldung des Frameworks aus (`llm-cli acp --login`). MCP-Server, die ein Editor übergibt, werden vermerkt und gezeigt (`llm-cli acp servers list`, `enable`, `disable`; Werte von Umgebungsvariablen werden nie behalten, ein Geheimnis als Argument wie `--api-key WERT` oder `--token=WERT` geschwärzt), und keiner wird benutzt. Datei- und Terminal-Dienste des Editors werden nie benutzt. `llm-cli acp config` gibt den Befehl und den `agent_servers`-Eintrag des Editors aus; Datei > Einstellungen... > Ditto in Editoren zeigt beides mit Knöpfen Kopieren und die vermerkten Server mit je einem Zustimmungs-Häkchen. stdout trägt nur das Protokoll. Die gemeinsamen stdio-Helfer des MCP-Servers liegen jetzt in `orchestrator/utils/stdio_programs.py` (ihre alten Namen bleiben).
- `2026-11-01 17:50 UTC` · `v3.3.0` **Das Board wird vermessen, nie geschätzt** ([Design](docs/DESIGN_DE.md#auf-dem-board-gateway-sprache-und-mcp-geplant)): der Benchmark auf einem Board (`llm-cli device runtime verify --bench-model`, die Fenster Boards und Deployment, `run_device_benchmark` der KI, ein Deploy mit Benchmark-Modell) vermisst jetzt auch das Board über sein Gate: freier Speicher, Swap, zram, CPUs und Takt in Ruhe (vorher und nachher) und der eigene llama-server des Builds mit dem Modell bei zwei Kontextstufen (residenter Speicher, freier Speicher unter Last, Takt, Trainingskontext des Modells; nur Zahlen). Der Datensatz (`<id>.limits.json`, versioniert) ergibt die Grenzen des Boards: eine Reserve aus dem gemessenen RAM und der Schwankung in Ruhe, den KV-Cache je Token, den KV-Cache-Typ nach der Board-Regel, den Prompt-Cache und den Kontext, der passt. Sie werden auf das Board geschrieben (`~/.config/llm-framework/board-limits`), und das Startskript nimmt Kontext, KV-Cache, Prompt-Cache und Reserve daraus; ohne Vermessung und ohne `-c` startet es den Server nicht, mit einem anderen als dem vermessenen Modell oder mit einem größeren KV-Cache-Typ als dem vermessenen (ohne `-c`) auch nicht; ein zweites `start` eines laufenden Servers sagt weiter „already running“. Das Board-Bundle plant das Sprachmodell nach den gemessenen Grenzen (Kontext, KV-Cache-Typ, Speicher) mit einem klaren Grund, lehnt ein nicht vermessenes Board ab, außer du sagst ja (`bundle plan|build --without-measurement`, das Häkchen im Fenster; nie eine KI), und vermerkt ein Bundle ohne Modell auf dem Board als deine Wahl. `device runtime status`, `device list --json`, `list_devices` der KI und das Ergebnis des Benchmarks zeigen die gemessenen Zahlen (für eine KI nur Labels). Absichtlich geändert: `llama-server.sh serve MODELL` ohne `-c` braucht jetzt die Vermessung des Boards.
- `2026-11-01 17:20 UTC` · `v3.3.0` **Bestandteile des Board-Bündels, die das Framework selbst baut: whisper.cpp, Bilderkennung mit `--mmproj`, Lizenzbedingungen, bevor etwas verwendet wird** ([Design](docs/DESIGN_DE.md#deployment-auf-boards)): whisper.cpp (auf v1.9.5 per Commit in `configs/llama_runtime.yml` festgelegt) wird über denselben Weg des eigenen Builds wie llama.cpp für ein Board gebaut (ein Weg für beide Projekte, `orchestrator/runtime/build/projects.py`): Architektur, C-Bibliothek und CPU-Merkmale des Boards, jede Option aus, die etwas herunterladen könnte, das Paket mit seinem Eintrag aufbewahrt. `stt-whisper-cpp` nimmt dieses Paket; ist es noch nicht gebaut, fragen `bundle build` und Bauen... in Boards > Board-Bündel..., ob es jetzt gebaut werden soll („Nein“ ist die Vorgabe), und planen neu. Sein Server startet nur auf 127.0.0.1 und nie mit `--convert` (das ffmpeg über eine Shell startet). `vision-mmproj` ist jetzt ein fertiger Baustein: Das Startskript der llama.cpp-Laufzeit nimmt `--mmproj`, der Plan prüft, dass Modell und Projektor ein Paar sind (ihre GGUF-Köpfe), und zählt beide im Speicher, und ein vorher gepacktes Laufzeitpaket wird aus der aufbewahrten Quelle neu gepackt. Jeder Plan prüft jede Komponente gegen die Untersuchung des Boards (`component <id>`: Architektur, CPU-Merkmale, Speicher). Ein Baustein, dessen Teile eigenen Lizenzbedingungen unterliegen, zeigt sie vollständig und wird erst verwendet, wenn du sie annimmst (`--accept-terms BAUSTEIN` auf der Kommandozeile; die Annahme ist an den Text gebunden); ein Baustein mit Bedingungen, die keine freie Lizenz sind, ist ein Opt-in, nie Teil einer Vorlage: die neuen Vorlagen `stt-nemo-sherpa` (Modelle von NVIDIA NeMo) und `stt-kws-gigaspeech` (ein Weckwort, trainiert auf GigaSpeech); `tts-sherpa-onnx` nennt onnxruntime und eSpeak NG. Das MCP-Werkzeug `bundle_plan` sagt, wenn ein Paket oder eine Annahme fehlt, und überlässt beides dir. Ein Weckwort wird nicht angeboten: Der Server von whisper.cpp hat keines. `llm-cli bundle build` fragt nach einem fehlenden Paket nur an einem Terminal und zeigt den Plan in jedem Fall einmal, und eine beschädigte Modell- oder Projektor-Datei nennt der Plan nach ihrer Rolle, nie nach ihrem Dateinamen.
- `2026-11-01 17:06 UTC` · `v3.3.0` **llmcf-gateway, das Token sparende Gateway des Boards, als Bestandteil des Bündels** ([Design](docs/DESIGN_DE.md#auf-dem-board-gateway-sprache-und-mcp-geplant)): Ein Rust-Programm (`rust/llmcf-gateway`, tokio und hyper mit exakten Pins, `forbid(unsafe_code)`, statisch mit musl für x86_64, aarch64 und armv7) ist eine OpenAI-kompatible Front vor dem llama-server des Bündels: strenge JSON-Prüfung, das Kontextbudget aus der Kontextgröße der llm-Komponente, `cache_prompt` und Slot-Hinweise, ein wiederholter System-Prompt nur einmal, Dittos Regel für gleiche Tool-Ergebnisse (mit denselben Vektoren wie auf dem Host getestet), Grenzen für Größe, Rate und gleichzeitige Anfragen, `/health` und `/metrics`, Logs ohne Prompt-Text. Standardmäßig nur Loopback; `bind lan` nur mit TLS 1.3 (rustls mit ring, ein eigenes Zertifikat, auf dem Board gemacht, ein Bearer-Token für Clients im Netz), nie einfaches HTTP. Der Baustein `gateway-llmcf` ist fertig: das Framework baut das Programm selbst (`from: framework`, `root_helper.ensure_helper(crate=...)`, mit cargo hier oder im Builder-Image über die Container-Engine des Frameworks; `bundle_plan` einer KI liest nur, nimmt nur ein schon gebautes und baut nichts), der Plan übernimmt Port und Kontextgröße der llm-Komponente, Autostart gibt ihm über llmcf-install eine eigene kleine Unit und cgroup. `llm-cli bundle status` und das Fenster Board-Bündel prüfen es (Health und eine winzige Antwort, der TLS-Fingerabdruck bei der ersten Prüfung festgelegt), `--bench` / Status mit Gateway-Bench misst es; `bundle list` zeigt das Ergebnis.
- `2026-11-01 16:32 UTC` · `v3.3.0` **Die Root-Bereitschaft des Boards für llmcf-install, eingerichtet wie eine Abhängigkeit** ([Design](docs/DESIGN_DE.md#bausteine-und-entscheidungen)): Wenn die Root-Aktionen eines Bündels warten, lesen `llmcf bundle deploy`, das neue `llmcf bundle prepare-root BUNDLE` und das Fenster Board-Bündel (Root vorbereiten...), was llmcf-install auf dem Board braucht (sudo, den Signierschlüssel in Root-Besitz, llmcf-install unter `/usr/local/libexec/llmcf/llmcf-install`, eine sudo-Regel `/etc/sudoers.d/llmcf-install`), zeigen den Plan von nur dem, was fehlt, und richten es nach deinem Ja (Nein ist die Vorgabe) einmal als root ein: sudo über die Paketverwaltung des Boards (ein Board ohne sudo: das root-Passwort für `su`, nur im Privatmodus; eine unbekannte Distribution wird abgelehnt), das Programm in Root-Besitz nach Prüfung von Signatur und sha256, die Regel (nur dieses Programm, nur seine Aktionen, kein Passwort) mit `visudo -cf` geprüft, bevor sie an ihren Platz kommt. Ein Passwort wird einmal getippt und nur über stdin gesendet. Die Root-Aktionen führen llmcf-install danach von diesem Ort in Root-Besitz über die Regel aus (`sudo -n`), nie aus den Ordnern des Kontos, was die Lücke zwischen Prüfung und Lauf der `.run`-Kopie schließt; ein Bündel mit einem anderen llmcf-install aktualisiert es über dasselbe Ja. Ein vollständiger Deploy endet mit Exit 0; eine abgelehnte oder gescheiterte Einrichtung mit Exit 1 und dem, was fehlt und wie man es einrichtet. `--remove` (Root-Bereitschaft entfernen... im Fenster) listet genau die zwei Dateien und entfernt sie nach einem getrennten Ja. Das MCP-Werkzeug `bundle_deploy` liest die Bereitschaft nur (`root_readiness`, feste Wörter); eine KI richtet sie nie ein.
- `2026-11-01 13:11 UTC` · `v3.3.0` **llmcf-install, der Root-Helfer des Board-Bündels** ([Design](docs/DESIGN_DE.md#deployment-auf-boards)): Die Root-Aktionen des Bündels (das Konto eines Bestandteils, seine Autostart-Unit, seine Speicher- und CPU-Grenzen, seine root-eigenen Dateien) laufen jetzt im privaten wie im Enterprise-Modus nur über einen Rust-Helfer im neuen Cargo-Workspace `rust/` (Toolchain festgelegt, `Cargo.lock` eingecheckt, drei exakt festgelegte Crates, `#![forbid(unsafe_code)]`, statische musl-Builds für x86_64, aarch64 und armv7). Er prüft die Signatur des signierten Manifests selbst, nur gegen den root-eigenen Signaturschlüssel des Frameworks (`/etc/llmcf/allowed_signers`, sonst `/etc/llmcf/signing_key.pem`, beide root gehörend und für andere nicht schreibbar), prüft das Manifest nach denselben Regeln wie das Framework (eine gemeinsame Vektordatei, `tests/data/bundle_manifest_vectors.json`), führt nur die typisierten Root-Aktionen aus, jede nur, wenn sie noch nicht besteht, und führt ein Journal in `/var/lib/llmcf/install/<Bündel-ID>/`, so sind `status`, das Zurückrollen seines letzten Laufs und das Deinstallieren genau; `plan` und `plan-uninstall` ändern nichts. Er startet keine Shell, öffnet kein Netz und nimmt keinen Pfad aus der Umgebung; sein Testmodus `--root` besteht nur in einem Test-Build (der CI-Job `rust` prüft, dass der Release-Build ihn ablehnt). `llm-cli bundle build` und das Fenster Board-Bündel bauen ihn für die Architektur des Boards (cargo hier oder das Builder-Image über die Container-Engine) oder nehmen die mit Version und sha256 aufbewahrte Kopie; im Offline-Modus wird nur eine aufbewahrte Kopie genommen, und ohne sie hält der Build mit dem klaren Grund an. Das Bündel bringt ihn signiert mit; die neue Gate-Operation `bundle-root` des Boards führt ihn nach dem eigenen Ja der Person zu genau diesen Aktionen über `sudo -n` aus; im privaten Modus darf die Person stattdessen das Passwort des Board-Kontos einmal eingeben (über stdin gesendet, nie aufbewahrt), der Enterprise-Modus führt Root-Aktionen nur mit `sudo -n` aus. `llm-cli bundle deploy` fragt für die Root-Aktionen ein zweites Mal (`--skip-root` hält vor ihnen an), `bundle status` fügt ihren Status hinzu, `bundle uninstall` entfernt zuerst den Root-Teil mit eigener Frage, und `bundle rollback --root` nimmt den letzten Lauf von llmcf-install zurück (auf einem Board, auf dem er nicht als root laufen kann, ohne root-eigenen Signaturschlüssel oder ohne sudo, hat er nichts angelegt, also bleiben Status, Zurückrollen und Deinstallieren des Installers wie zuvor; ein Status, dessen sudo-Passwort niemand eingibt, behält den Status des Installers mit einem Hinweis); das Fenster Board-Bündel hat dieselben Fragen, im privaten Modus ein Passwortfeld und die Schaltfläche "Root-Aktionen zurückrollen...". Eine KI startet nie eine Root-Aktion: Das MCP-Werkzeug `bundle_deploy` führt nur den Installer ohne Sonderrechte aus.
- `2026-11-01 12:39 UTC` · `v3.3.0` **Ein Release-Workflow für die statischen Rust-Werkzeuge des Frameworks** ([Design](docs/DESIGN_DE.md#build-pipeline-und-target-module)): `.github/workflows/release-tools.yml` läuft nur bei einem gepushten Tag `tools-v<Version>`, nie bei einem Push auf einen Zweig. Er baut llmcf-setpriv (und llmcf-install, sobald es Teil von `rust/` ist) statisch für x86_64, aarch64 und armv7, prüft, dass jede Datei statisch ist, schreibt `SHA256SUMS`, erzeugt für jede Datei eine GitHub-Build-Provenienz-Bestätigung (schlüssellos über die eigene Identität des Workflows signiert: kein geheimer Schlüssel) und lädt sie als `<Werkzeug>-<Version>-<Arch>` in das GitHub-Release des Tags hoch. Noch ist nichts getaggt oder veröffentlicht, also verweigert der Weg `fetch` weiter mit „no release yet“; sobald der Maintainer ein Release veröffentlicht, kommen seine Adresse und sha256 in die festgelegte Tabelle.
- `2026-11-01 12:23 UTC` · `v3.3.0` **llmcf-setpriv: der uid-Wechsel der Laufzeit-Schicht als kleines eigenes Rust-Programm des Frameworks** ([Design](docs/DESIGN_DE.md#build-pipeline-und-target-module)): `rust/llmcf-setpriv` (ein neuer Cargo-Workspace `rust/` mit festgelegter Toolchain, einer exakt festgelegten Abhängigkeit und eingechecktem `Cargo.lock`) nimmt genau die setpriv-Optionen, die die Skripte der Laufzeit-Schicht nutzen, mit denselben Namen und derselben Bedeutung (`--reuid`, `--regid`, `--groups`, `--clear-groups`, `--inh-caps`, `--ambient-caps`, `--bounding-set`, `--no-new-privs`), also bleiben die Skripte, wie sie sind; jede andere Option und jeder Benutzer- oder Gruppenname wird verweigert (kein Name wird je nachgeschlagen). Es setzt die Gruppen, die Gruppen-IDs, die Benutzer-IDs, no_new_privs und die Capability-Sets in dieser Reihenfolge, prüft danach, dass IDs, Gruppen und Rechte genau die verlangten sind und dass ein Zurück zu root scheitert, hält sonst vor dem Programm an und startet das Programm direkt, nie über eine Shell. Statische musl-Programme für x86_64, aarch64 und armv7. Der CI-Job „Runtime layer tools“ baut es, führt seine eigenen Tests als root auf dem echten Kernel aus und die Echt-Kernel-Tests der Laufzeit-Schicht ein zweites Mal mit ihm als uid-Wechsel der Schicht.
- `2026-11-01 08:13 UTC` · `v3.3.0` **Modul-Entwicklerhandbuch: Bausteine für das Bündel** ([Handbuch](docs/Module_Developer_Guide_DE.md#12-bausteine-für-das-bündel)): ein neues Kapitel dazu, wie man einen Baustein schreibt: woher Bausteine kommen und welche Vertrauensstufe jeder Modus nimmt (framework, indexed, signed, own), die ganze `block.yml` mit ihren Feldern, Startargumenten und Dateien, jeder Variablentyp mit seinen Grenzen, der Abschnitt `## Models` der Anleitung mit den Beispielen Spracherkennung (ein ggml-whisper-Modell), Bilderkennung (der eigene `mmproj`-Projektor des Modells) und Sprachausgabe (ein Modell im Aufbau, den sherpa-onnx liest), und wie man einen Baustein als signiertes Community-Paket veröffentlicht.
- `2026-11-01 08:05 UTC` · `v3.3.0` **Das Board-Bündel für KI-Aufrufer: `bundle_plan` und `bundle_deploy`** ([Funktionen](docs/Features_DE.md#das-board-bündel)): zwei optionale Werkzeuge, verborgen, bis du sie freigibst. `bundle_plan` (lesend) plant eine Vorlage oder Bausteine mit ihren Variablen für ein vertrautes Board und gibt den Plan nur als Labels zurück (Komponenten, Variablenwerte ohne Konten, Dateirollen, Formate und Größen, Root-Aktionen nach Typ, Speicher, die Prüfungen gegen die Untersuchung des Boards, Probleme und Warnungen ohne jeden Pfad und jede Adresse), zusammen mit den Bausteinen, aus denen es wählen kann; die Dateien wählst immer du in Boards > Board-Bündel.... `bundle_deploy` (extern) sendet ein Bündel, das du gebaut hast, an sein vertrautes Board und installiert dort seine Schritte ohne Sonderrechte; du bestätigst jeden Aufruf im eigenen Fenster des Frameworks, es bekommt nie eine dauerhafte Freigabe und keine Delegation deckt es ab; es meldet sich nur mit dem Schlüssel des Frameworks und dem dir gezeigten Host-Schlüssel an, lehnt ein seit dem Bau geändertes Bündel oder eines mit einem seitdem zurückgezogenen Baustein ab, und sein Ergebnis nennt kein Konto und keinen Pfad. Beide lesen den Baustein-Katalog mit dem geprüften Community-Index und seinen Widerrufen. Die Labels des Plans tragen auch seine Hinweise, so erfährt eine KI, dass die Root-Aktionen auf llmcf-install warten, auch solange die Dateien noch zu wählen sind.
- `2026-11-01 07:55 UTC` · `v3.3.0` **Boards > Board-Bündel...: das Board-Bündel mit der Maus** ([Funktionen](docs/Features_DE.md#das-board-bündel)): ein Fenster mit dem Board, einer Vorlage und den Bausteinen (dokumentierte Vorlagen gelistet, aber nicht wählbar), einer Tabelle der Variablen jeder Komponente (jeder Wert beim Tippen gegen seinen Typ geprüft), einer Tabelle ihrer Dateien (eine lokale Datei über Datei wählen... oder ein https-Element mit sha256 und Größe, und die Lizenz), dem Schalter für die Variante ohne Sonderrechte, Planen (der volle Plan im Ausgabebereich), Bauen... (ein eigener, nicht signierter Baustein nur nach deinem Ja), den gespeicherten Bündeln mit Probelauf auf dem Board, Ausrollen..., Status auf dem Board, Zurückrollen..., Deinstallieren... (jede Änderung nach der eigenen Liste des Installers und einer Frage mit "Nein" als Vorgabe) und Gespeicherte Bündel löschen... (der Löschdialog mit der vollen Liste, nichts angehakt), und Neuer Baustein... für einen eigenen Baustein. Jeder Plan, Build und Lauf auf dem Board ist ein Schritt im Hintergrund mit Statuszeile und Abbrechen, über den Schritt-Ablauf, den auch das Boards-Fenster nutzt; das Board wird als sein Deploy-Benutzer nur mit dem Schlüssel des Frameworks erreicht. Der Export im Community Hub zeigt jetzt dorthin, wenn du noch keinen eigenen Baustein hast.
- `2026-11-01 07:45 UTC` · `v3.3.0` **`llm-cli bundle`: das Board-Bündel im Terminal** ([CLI](docs/CLI_Usage_DE.md#bundle)): `bundle plan GERÄT` zeigt den ganzen Plan, bevor etwas gebaut oder gesendet wird (jede Komponente mit ihrem Baustein und geprüften Variablen, jede Datei mit Quelle und Größe, die Root-Aktionen, die llmcf-install brauchen, und die Prüfungen gegen die Untersuchung des Boards: Architektur, Init-System, sudo, Offline-Modus, Speicher, jeweils bestanden, nicht bestanden, Warnung oder unbekannt; `--json` nur als Labels), `bundle build` schreibt das signierte Bündel in den Speicher (ein eigener, nicht signierter Baustein nur nach deinem Ja, Vorgabe "Nein"), `bundle deploy` sendet es nur mit dem Schlüssel des Frameworks und führt den Probelauf des Installers aus, dann fragt es vor dem Apply (Vorgabe "Nein"; `--dry-run` hört nach dem Probelauf auf), `bundle status`, `bundle uninstall` und `bundle rollback` nutzen den Installer, den das Board behalten hat (Deinstallieren und Zurückrollen fragen vorher), `bundle list` zeigt die gespeicherten Bündel und wo der letzte Lauf jedes Boards steht, und `bundle block list` / `bundle block new` listen die Bausteine und legen einen eigenen an. Root-Aktionen halten den Installer weiterhin an: sie brauchen llmcf-install, das noch nicht da ist; die Variante ohne Sonderrechte überspringt sie. `bundle delete` entfernt gespeicherte Bündel nur aus der vollen Liste, die du anhakst (voller Pfad, Größe, ein Hinweis, wenn ein Board das Bündel hat), in den Papierkorb oder endgültig, zuerst ins Audit-Log geschrieben, über Core/deletion.py und den Papierkorb; was blieb, wird mit seinen Pfaden gemeldet. `bundle deploy` (und Deploy... im Fenster, und `bundle_deploy`) lehnt ein gespeichertes Bündel mit einem Baustein ab, den der signierte Index seit dem Bau zurückgezogen hat, bevor etwas gesendet wird; Status, Rollback und Deinstallation dessen, was ein Board hat, bleiben möglich.
- `2026-11-01 06:08 UTC` · `v3.3.0` **Das Board-Bündel: Bausteine, ein signiertes Manifest und ein idempotenter Installer der Schritte ohne root** ([Design](docs/DESIGN_DE.md#deployment-auf-boards)): Ein Bündel entsteht aus Bausteinen (je ein Ordner mit `block.yml` und seiner Anleitung `README.md`): Das Framework liefert `llm-llama-server` (das selbst gebaute llama.cpp-Laufzeitpaket des Boards aus Deploy-Weg 2 mit einem GGUF-Modell) und `stt-whisper-cpp` (der Server von whisper.cpp mit einem ggml-Whisper-Modell) mit, Sprachausgabe (sherpa-onnx), Bilderkennung (`--mmproj`), das Gateway und einen Agent-Harness als dokumentierte Vorlagen. Jeder Baustein hat typisierte Variablen (Port, Speichergrenze, Threads, Konto, Autostart, ...) mit Vorgaben und Grenzen und nennt die Dateien, die er braucht, mit Format, Größe und Lizenz. Der Generator prüft die Wahl der Person gegen die Probe des Boards (Architektur, Speicher, Init-System, sudo) und jede Datei (ihre ersten Bytes, die ELF-Architektur eines Programms, ihren sha256; ein Online-Teil nur festgelegt und im Offline-Modus nur aus dem eigenen Netz), schreibt das Manifest (Schema `llmcf-bundle/1`, JSON oder YAML, jeder Wert gegen seinen Typ geprüft, root-Schritte nur als typisierte Aktionen wie create_user oder install_unit), die Schritte des Installers als Daten mit Tabulatoren und das eine feste Installer-Programm, und signiert alle drei mit dem Board-Schlüssel des Frameworks. Auf dem Board prüfen die neuen Gate-Operationen `bundle-run` und `bundle-kept` die drei Signaturen in einem eigenen Ordner, bevor der Installer läuft; der Installer prüft zuerst den sha256 jeder Datei und den freien Platz und führt dann jeden Schritt nur aus, wenn er noch nicht erledigt ist (ein zweiter Lauf ändert nichts, ein abgebrochener Lauf setzt an seinem Schritt fort), zeigt einen Probelauf und einen Stand, nimmt den letzten Lauf zurück und deinstalliert nur seine eigenen Schritte, und hält vor root-Aktionen mit dem klaren Hinweis an, dass sie llmcf-install brauchen, außer die Person hat die Variante nur ohne root gewählt. Das Board behält den signierten Installer schon vor dem ersten Schritt, so lässt sich auch ein abgebrochenes Deploy zurücknehmen oder deinstallieren; ein zweites Deploy eines installierten Bündels sendet keine der Dateien, die das Board schon hat (der Stand des Installers sagt, welche). Sein Bericht nennt die eigenen Ordner des Bündels, nie den Home-Ordner des Kontos. Uploads laufen über die eigenen Dateioperationen des Gates. Bausteine sind Community-Pakete einer eigenen Art `block` (Export, signierte Installation, vor der Installation geprüft); der Enterprise-Modus nimmt nur die Bausteine des Frameworks und Bausteine aus dem signierten Index, der private Modus einen eigenen unsignierten Baustein nach einer Warnung. Ein installierter Baustein zählt nur als aus dem Index oder signiert, solange er genau der installierte ist (ein geänderter ist dein eigener), und einen Baustein, den der signierte Index zurückgezogen hat, nimmt der Generator nicht. Nutzbar ist es über `llm-cli bundle`, Boards > Board-Bündel... und die MCP-Werkzeuge `bundle_plan` und `bundle_deploy` (die Einträge darunter); Root-Aktionen brauchen weiterhin llmcf-install, das noch nicht da ist, daher hält ein Bündel mit Autostart vor ihnen an.
- `2026-11-01 00:23 UTC` · `v3.3.0` **Ein unterbrochener Build lässt sich fortsetzen, oder was er hinterlassen hat, löschen** ([CLI](docs/CLI_Usage_DE.md#build-interrupted)): Ein Build, der vor seinem Ende angehalten hat (ein Fehler, ein Abbruch, ein Zeitlimit, das Ende des Framework-Prozesses), behält jetzt seinen Ordner, wenn dort Stufen fertig waren, und fragt dich: fortsetzen (derselbe Build auf seinem aufbewahrten Arbeitsordner; der Stage-Runner führt eine fertige Stufe nicht noch einmal aus) oder löschen, was er hinterlassen hat. Die GUI fragt unter Build > Build-Verlauf… > Fortsetzen oder löschen…, die Kommandozeile direkt nach `build start` im Terminal und in `llm-cli build interrupted list/continue/delete`. Ein KI-Aufrufer entscheidet nie: `get_build_status` nennt den aufbewahrten Build mit seiner Bezeichnung und seinen fertigen Stufen, und seine Frage wartet auf dich. Gelöscht wird nur über die Löschliste des Frameworks (voller Pfad, Größe, dein Ja, vorher protokolliert, ein ehrliches Ergebnis mit dem, was geblieben ist); wenn ein Stufenmodul Dateien hinterlassen hat, die nur das Stufen-Konto ändern konnte, läuft vorher ein kurzer Aufräum-Container als dieses Konto, ohne Netzwerk und ohne jede Capability, geprüft wie jeder Stufen-Container. Ein Build, von dem sich nichts noch einmal nutzen lässt, wird wie bisher sofort gelöscht. Ein Build, der noch läuft (in diesem Programm oder einem anderen: der GUI, einem Terminal, dem MCP-Server), wird nie als unterbrochen angeboten: sein Build-Eintrag und sein laufender Prozess sagen es. Wenn die Build-Engine einen fortgesetzten Build gerade nicht annehmen kann (alle Build-Plätze belegt), bekommst du diesen Grund klar gesagt, und der Build bleibt aufbewahrt.
- `2026-11-01 00:03 UTC` · `v3.3.0` **Mojo prüft die Laufzeit-Schicht und legt eine geänderte zurück** ([Mojo](docs/Mojo_DE.md#3-was-mojo-miracle-repariert)): Mojo Oracle prüft jetzt die Laufzeit-Schicht des Frameworks auf diesem Rechner: ob sie der mitgelieferten Kopie entspricht, ob die mitgelieferte Kopie ihrem Manifest entspricht, wie ihre statische busybox und setpriv entstanden (und welchen Weg die Einstellung `runtime_layer_toolbox` nennt) und ob dieser Rechner den Abschluss-Ordner eines Builds schützt (unter Windows und macOS mit Docker Desktop und ohne Build-Sandbox sagt es „End folder unprotected“). Eine geänderte Schicht, die jeden Build verweigert, bekommt die harmlose Mojo-Miracle-Reparatur `runtime_layer.restore`: Jede geänderte Datei wird aus der mitgelieferten Kopie oder dem Werkzeugvorrat zurückgelegt, ein geprüfter Schritt je Datei, die ersetzte Datei bleibt beiseite, mit Zeit und Auftraggeber ins Audit-Log geschrieben und danach noch einmal geprüft. Eine KI liest nur die festen Texte und die eigenen Dateinamen der Schicht; eine Datei, die jemand in den Ordner der Schicht gelegt hat, wird gezählt, nie genannt. Das Ergebnis eines Builds (`build_info.json`, `end`) hält jetzt den Modus fest, in dem seine Module liefen (`sandbox` oder `legacy`), und jede bestandene Prüfung (die mitgelieferte Kopie, der Werkzeugvorrat, die Dateien der Schicht, die Inspect-Prüfung des Containers und der Abschluss-Ordner).
- `2026-10-31 23:25 UTC` · `v3.3.0` **Du wählst den privaten oder den Enterprise-Modus im Installer, unter Datei > Einstellungen... und mit `llmcf config set framework_mode`** ([Design](docs/DESIGN_DE.md#bausteine-und-entscheidungen)): `install.sh` und `install.bat` fragen nach dem Framework-Modus (Enter behält die Vorgabe, privat) oder nehmen `--mode=private|enterprise` (`LCF_MODE` für unbeaufsichtigte Läufe; ohne beides und ohne Terminal, unter Windows auch bei umgeleiteter Eingabe, bleibt der Modus, wie er ist); Datei > Einstellungen..., Tab Allgemein, zeigt den Modus mit seiner Bedeutung und ändert ihn; `llmcf config set framework_mode enterprise` tut dasselbe im Terminal. Der Modus wird jetzt in config.yml gespeichert (vorher ging ein zur Laufzeit gesetzter Modus beim nächsten Start verloren). Eine KI kann ihn lesen, nie ändern.
- `2026-10-31 19:14 UTC` · `v3.3.0` **Die Hardware-Probe hält fest, wie ein Board erreicht wird: SSH-Server, sudo, ssh-keygen, Paketverwaltung** ([Design](docs/DESIGN_DE.md#targets-hardware-und-vorlagen)): Die Probe 3.3.0 (`.py`, `.sh`, `.ps1`) schreibt `SSH_SERVER` (OpenSSH, Dropbear, ein anderer oder keiner, gefunden über den Lauscher auf Port 22, die laufenden Prozesse, einen aktivierten Dienst oder das installierte Programm, ohne Netz und ohne root; ein Dropbear hinter einem `sshd`-Link zählt als Dropbear) mit `SSH_SERVER_VERSION`, `SSH_SERVER_SOURCE` und `SSH_SERVERS_INSTALLED`; `SUDO` (root, ohne Passwort, mit Passwort, fehlt; gefragt nur mit `sudo -k -n true`, das nie nachfragt und im Terminal zwischengespeicherte Anmeldedaten übergeht); `SSH_KEYGEN` und seine Version (Signaturen brauchen OpenSSH 8.1); `PACKAGE_MANAGER` und DietPis `DIETPI_SOFTWARE`, neben dem Init-System. Geschrieben werden nur feste Wörter und Versionen, nie ein Pfad oder ein Konto. `HardwareProfile.access()` gibt sie als einen Datensatz zurück (keinen für eine ältere Probe, deren Dateien lesbar bleiben); `llm-cli scan` zeigt eine Zeile `Access:`, der Scan im Builder-Tab schreibt sie ins Protokoll, und das MCP-Tool `get_hardware_probe` gibt `access` zurück. Die Kopplung und ein späterer Board-Installer nehmen ihren Plan aus diesen Angaben (die meisten privaten DietPi-Boards laufen mit Dropbear).
- `2026-10-30 13:28 UTC` · `v3.3.0` **Ditto kümmert sich um seine eigenen Builds** ([Design](docs/DESIGN_DE.md#ditto-die-lokale-laufzeit-und-die-llm-schicht)):
  im Framework-Fenster bekommt Ditto, wenn ein Build endet, den Ditto gestartet oder auf den es gewartet hat
  (`get_build_status` mit `wait_seconds`), einen eigenen Zug dafür: der Chat sagt „Ditto schaut, wie sein Build ...
  geendet hat“, und Ditto prüft das Ergebnis mit `get_build_status` und `read_build_log` und schlägt den nächsten
  Schritt vor oder führt ihn im Rahmen seiner Berechtigungen und Freigaben aus. Die Eingabe des Zugs ist ein fester
  Hinweis des Frameworks nur mit den festen Wörtern des Endes und der Anfrage-ID. Während dein eigener Zug läuft,
  wartet der Zug des Builds und folgt ihm; andere Builds geben keinen Zug, auch keiner, den Ditto nur abgebrochen hat
  (dein eigener Build, den Ditto gestoppt hat); höchstens drei solche Züge hintereinander ohne eine Nachricht von dir,
  damit eine Kette von Builds nie in eine Schleife gerät.
- `2026-10-30 13:26 UTC` · `v3.3.0` **Jede CPU-Fähigkeit, die ggml nutzen kann, findet die Probe, und das Build-Rezept plant sie** ([Design](docs/DESIGN_DE.md#targets-hardware-und-vorlagen)):
  Die Hardware-Probe 3.2.0 (`.py`, `.sh`, `.ps1`) schreibt auch die CPU-Fähigkeiten von RISC-V (RVV, Zfh, Zvfh,
  Zicbop, Zihintpause, Zvfbfwma, Zba, XTheadVector), LoongArch (LSX, LASX), POWER (VSX, die POWER-Generation) und
  s390x (VXE, VXE2, NNPA), gelesen aus `/proc/cpuinfo` und den HWCAP-Bits des Kernels; eine ältere Probe-Datei
  bekommt sie außerhalb ihres Systems als OFF und auf ihm als UNKNOWN, mit dem Hinweis, neu zu proben.
  `orchestrator/runtime/build/ggml_cpu_options.py` führt jede CPU-Option des festgelegten llama.cpp als geplant
  oder nicht nutzbar mit Grund, und `tests/test_cpu_feature_coverage.py` schlägt fehl, wenn eine neue Festlegung
  eine hinzufügt. Der Build-Plan (`cpu_features`), das `MANIFEST.json` des Board-Pakets
  (`hardware.cpu_features`), `llm-cli runtime device plan`, das Board-Fenster und die Deploy-Fakten über MCP nennen
  die Fähigkeiten, die der Build nutzt, und die, die das Board hat, der Build aber nicht nutzen kann, jede mit Grund
  (SME mit einem Compiler älter als GCC 14 oder Clang 18, BF16 auf ARM, für das die Festlegung keinen Kernel hat,
  und ein Tag ohne den, auf dem er aufbaut, etwa `+sve2` ohne `+sve` oder `+i8mm` auf einem armv8.0-Board).
  Ein Board eines Systems, das das Rezept noch nicht plant, wird mit den Fähigkeiten abgelehnt, die seine Probe
  fand.
- `2026-10-30 13:17 UTC` · `v3.3.0` **Eine Türklingel auf deinem eigenen MQTT-Broker für jedes Build-Ende** ([Design](docs/DESIGN_DE.md#mcp-server-tools-und-berechtigungen)):
  wenn du einen Broker einstellst (`llm-cli config doorbell --broker mqtts://HOST:PORT` oder Datei > Einstellungen... >
  Build-Türklingel), wird jedes Build-Ende einmal an `<prefix>/v1/build/<request_id>/end` und `<prefix>/v1/events`
  gesendet (QoS 1, nicht gehalten), und `<prefix>/v1/status` sagt online oder offline (gehalten, auch als letzter
  Wille). Die Nutzlast ist `{v, event, reason, name, request_id, ts}` nur mit festen Wörtern (build_ready,
  build_error, build_stopped; done, failed, cancelled, soft_cap, idle), nie ein Pfad, Log-Text oder der Name eines
  Modells; das Framework sendet nur und abonniert nie. Ein Broker, der nicht läuft, hält nie einen Build auf und lässt
  keinen scheitern: die Türklingel hat einen eigenen Thread, eine begrenzte Warteschlange und Zeitlimits, schreibt ohne
  das Passwort ins Protokoll, was schiefging, und Mojo zeigt das letzte gescheiterte Senden. **Test-Klingel senden**
  (`config doorbell --test` und der Knopf in den Einstellungen) sendet eine über denselben Code. Die Einstellungen
  (`mqtt_broker_url`, `mqtt_username`, `mqtt_topic_prefix`, Standard `llmcf`, und `mqtt_ca_file`) gehören nur dir,
  das Passwort liegt nur im Tresor für Zugangsdaten (`mqtt_password`), einfaches `mqtt://` geht nur auf diesem
  Computer (der Name `localhost` oder eine Loopback-Adresse; ein Name unter `.localhost` geht an den Resolver des
  Systems und braucht `mqtts://` wie jeder andere Broker), jeder andere Broker braucht `mqtts://` mit geprüftem
  Zertifikat; im Offline-Modus nur ein lokaler Broker, und die Verbindung geht nur an die Adressen, die die
  Lokalitätsregel geprüft hat (die lokalen eines Namens mit lokalen und öffentlichen Adressen; die Loopback-Adressen
  für `localhost`), nie an das, was der Resolver des Systems später antwortet; das Zertifikat wird weiter gegen den
  Namen des Brokers geprüft. Ein Programm, das gleich nach einem Build endet (jedes
  `llm-cli build start`), sendet seine Türklingel und schreibt seine Chat-Zeile vorher noch, höchstens 15 s länger.
  Neue Abhängigkeiten, mit Hashes festgelegt: aiomqtt 2.5.1 (BSD-3-Clause) und paho-mqtt 2.1.0 (EPL-2.0 oder
  EDL-1.0), geladen nur, wenn eine Türklingel gesendet wird.
- `2026-10-30 12:56 UTC` · `v3.3.0` **Das Ende jedes Builds im Chat, einmal** ([Design](docs/DESIGN_DE.md#mcp-server-tools-und-berechtigungen)):
  wenn ein Build endet, bekommt der Chat-Verlauf genau eine Zeile dafür (entdoppelt über seine Anfrage-ID), für jeden
  Build, auch den eigenen der Person (vom Framework; der Build einer KI wie bisher in deren Namen): „Build fertig.“,
  „Fehler beim Bauen: …“ mit dem Grund als festem Wort (eine Stufe ist fehlgeschlagen, die weiche Grenze, die
  Leerlauf-Grenze) oder „Build gestoppt.“. Die Zeile enthält nur den Endgrund, die KI, die ihn abgebrochen hat, und
  die Anfrage-ID, nie Log-Text, den Namen eines Modells oder einen Pfad; die Einzelheiten kommen über MCP
  (`get_build_status`, `read_build_log`).
- `2026-10-30 12:55 UTC` · `v3.3.0` **Jedes Warten endet am Endgrund des Builds** ([Design](docs/DESIGN_DE.md#build-pipeline-und-target-module)):
  `llm-cli build status REQUEST_ID --wait SEKUNDEN` wartet auf einen Build jedes Programms (der geteilte Build-Stand)
  und endet an seinem Endgrund; `build start --follow` ebenso. Beide sagen ihn in klaren Worten („Build ready“, „Error
  while building: …“, „Build stopped: …“) und enden mit 0 (done), 1 (failed, soft_cap, idle), 2 (cancelled) oder, bei
  `--wait`, 3 (läuft noch). Die Fortschrittszeile des Builders sagt, wie der Build endete. `get_build_status` hat das
  neue Feld `end_reason` (None, solange der Build läuft), und sein Long-Poll kehrt, wie Dittos Warten, sofort zurück,
  sobald es gesetzt ist; `get_job_status` gibt einem Laufzeit-Build-Job (`build_local_runtime`) denselben
  `end_reason`. Der Build-Verlauf (CLI und GUI) zeigt ihn als Feld „Ende“.
- `2026-10-30 12:45 UTC` · `v3.3.0` **Ein Build endet an seiner Fertig-Marke** ([Design](docs/DESIGN_DE.md#build-pipeline-und-target-module)):
  der Stufen-Runner (`build.sh` jedes Targets und der Runner, den der Modulgenerator schreibt) schreibt als
  allerletzten Schritt EINEN Abschluss-Eintrag, `stages/<Job>/build.end` im Arbeitsordner (`status done|failed`,
  `exit`, `stage`, `job`, den Digest der Eingaben und eine UTC-Zeit), "done" erst nach der Marke der letzten Stufe;
  eine fehlgeschlagene Stufe, eine abgelehnte Schleife und jedes andere Ende schreiben "failed" über denselben
  Schreiber. Die Build-Engine liest ihn: Sobald er fertig sagt, ist die Uhr des Schritts aus, weder die
  Leerlauf-Grenze noch die weiche Grenze eines KI-Builds kann den Build nach der Marke stoppen; der Container hat 30 s,
  um sich selbst zu beenden, dann stoppt ihn das Framework, und der Build ist trotzdem fertig. Ein Container, der ohne
  den Eintrag mit 0 endet, ist ein fehlgeschlagener Build („der Build endete ohne seinen Abschluss-Eintrag“), nie ein
  stiller Erfolg. Jeder Build hat einen Endgrund aus einem festen Vokabular (done, failed, cancelled, soft_cap, idle),
  gespeichert in seinem Build-Eintrag und bei einem fertigen Build als `end` (reason, exit, stage) in
  `build_info.json`. Ein Eintrag hinter einem Link (der Eintrag, sein Job-Ordner oder der Ordner stages: der
  Container schreibt den Arbeitsordner) zählt nie, und ein alter wird nie über so einen Link entfernt.

### Geändert
- `2026-11-06 20:41 UTC` · `v3.3.0` **Die beiden Kopplungswege treffen sich in einem Kern und einer Installation** ([Design](docs/DESIGN_DE.md#ssh-host-schlüssel-und-das-paket-remote), [CLI](docs/CLI_Usage_DE.md#deploy)): Das Koppeln mit Code macht jetzt zuerst ein Kopplungsangebot und endet im selben Kopplungskern wie das Probe-Kit (eine Audit-Zeile, ein Pin; die Fingerabdrücke der Host-Keys des Boards werden aus den Schlüsselzeilen berechnet, die es bewiesen hat, nie aus den eigenen Angaben des Boards übernommen). Auf dem Board legen `hardware_probe.sh` und `hardware_probe.py --pair-code` ab, was das Framework geschickt hat, mit genau dem Root-Schritt des Probe-Kits, und die Ergebnisdatei meldet die Kopplung wie die eines Kits. Das gekoppelte Board wird mit seiner Adresse festgehalten: seiner IPv4-Adresse auf der Verbindung, wenn es eine hat, sonst seiner link-lokalen IPv6-Adresse mit der Schnittstelle (`fe80::...%eth0`, jetzt als Board-Adresse angenommen). Mit sudo oder doas gestartet, hält die Probe die sudo-Angabe des aufrufenden Kontos fest (`password`, wenn sie nicht prüfbar ist) und findet das Konto auch über doas (Alpine); der Root-Schritt der Shell-Probe endet wie der der Python-Probe nach 300 Sekunden. Der Probe-Import des Modul-Assistenten koppelt wie Import from File. Hat eine Kopplung geklappt, die Hardware-Daten aber nicht gespeichert werden konnten, sagen CLI und GUI, dass das Board gekoppelt IST; derselbe Import noch einmal speichert die Daten (ein schon gekoppeltes Ergebnis ist keine Ablehnung mehr). Ablehnungen und Fehler der Kopplung mit Code kommen in deiner Sprache (Englisch, Deutsch).
- `2026-11-02 10:16 UTC` · `v3.3.0` **Die zwei ACP-Richtungen teilen sich einen Satz Regeln** ([Design](docs/DESIGN_DE.md#acp-client-agenten-die-die-person-auswählt)): Der ACP-Client und Ditto als ACP-Agent bereinigen Text von außen, erkennen einen geheimen Namen und schwärzen geheime Werte auf der Kommandozeile jetzt mit denselben Helfern (`orchestrator/Core/acp_common.py`): Ein Formular eines Agenten wird auch abgelehnt, wenn ein Feld `pass`, `pwd`, `auth`, `session`, ein Cookie oder eine Passphrase heißt, und ein MCP-Server eines Editors behält auch nach `--pin`, `--otp` oder `--passphrase` keinen Wert (und wie bisher keinen nach einer Option oder Variable, deren Name `pass`, `pwd`, `auth` oder `session` enthält, etwa `--dbpass`). Der MCP-Eintrag, den ein Agent bekommt, ist der eine Startbefehl des Frameworks (`orchestrator/utils/stdio_programs.py`), derselbe wie jeder kopierbare MCP-Eintrag; das Zuhause des Frameworks geht nur mit, wenn du das Framework aus einem anderen als dem Standard-Zuhause betreibst. Der erste Start eines neu hinzugefügten npx- oder uvx-Agenten darf bis zu 5 Minuten dauern (er lädt vielleicht erst sein Paket herunter) und sagt das, während er startet; spätere Starts behalten eine Minute. Ein MCP-Server eines Editors, dem du zugestimmt hast, wird neu gefragt, wenn sich sein Befehl oder die Namen seiner Variablen ändern. Ein Agent, der beendet werden musste, wird auch abgeräumt (kein Prozess-Eintrag bleibt übrig), und die Anmeldung in Ditto > Agenten... schließt den gestarteten Agenten, ohne das Fenster zu blockieren.
- `2026-11-01 17:20 UTC` · `v3.3.0` **`stt-whisper-cpp` 2.0.0 nimmt den eigenen whisper.cpp-Build des Frameworks** ([Funktionen](docs/Features_DE.md#das-board-bündel)): Der Baustein nimmt kein selbst gewähltes `whisper-server` mehr, sondern das Board-Paket, das das Framework baut. Der alte Weg bleibt als Baustein `stt-whisper-cpp-program`, dessen Plan warnt, dass sein Programm nicht vom Framework gebaut ist. Eine Auswahl mit `--block stt-whisper-cpp` und `--file stt.program=...` muss jetzt `stt-whisper-cpp-program` nennen.
- `2026-11-01 16:11 UTC` · `v3.3.0` **Unter Alpine entfernt das Abschalten Dropbear nie** ([Design](docs/DESIGN_DE.md#bausteine-und-entscheidungen)): Nach deinem getrennten Ja beim Wechsel zu OpenSSH werden Alpine-Boards nur abgeschaltet: `apk del` würde auch die Bibliotheken entfernen, die nur Dropbear mitgebracht hat, also hält das Init-System Dropbear an und schaltet ihn ab, und seine Pakete bleiben (vorher lief `apk del`, wenn seine Simulation nur Dropbears Pakete nannte). Plan, Frage und Bericht sagen in klaren Worten, dass Dropbear angehalten und abgeschaltet, aber nicht entfernt ist, und warum; die Ablehnung behält den Grund `dependents`, und die Zeile im Audit-Log nennt das Paketwerkzeug.
- `2026-11-01 13:11 UTC` · `v3.3.0` **Die Regeln des Bündel-Manifests sind strenger, und sein Installer übergibt an llmcf-install**: Ein Manifest nennt eine Unit jetzt `llmcf-<Name>.service` und eine root-Datei `llmcf-<Name>.conf`, nimmt das System und das Init-System des Boards nur als kurze feste Wörter, enthält höchstens 64 Root-Aktionen und lehnt ein `install_unit` ohne Start ab, ein `set_cgroup` für eine Unit, die kein `install_unit` des Bündels anlegt, ein `place_root_file` für eine Datei, die seine Komponente nicht hat, und ein Unit-Drop-in ohne seine Unit (dieselben Regeln in Python und Rust). Ein Bündel mit Root-Aktionen wird nur mit llmcf-install für sein Board gebaut, und der Installer ohne Sonderrechte behält den Helfer mit seiner Signatur in `.kept/` neben sich. Wo er vor den Root-Aktionen anhält, sagt er nicht mehr, dass sie einen Helfer brauchen, der noch nicht da ist; CLI und Fenster machen mit dem Plan von llmcf-install und der zweiten Frage weiter.
- `2026-11-01 12:34 UTC` · `v3.3.0` **Der uid-Wechsel der Laufzeit-Schicht: ein dritter Weg mit dem eigenen llmcf-setpriv des Frameworks, und der Weg „fetch“ nimmt nur dieses** ([CLI](docs/CLI_Usage_DE.md#build-image)): Die Einstellung `runtime_layer_toolbox` hat jetzt drei Wege: `build` (weiter die Vorgabe: busybox und util-linux setpriv hier aus festgelegten Quellen gebaut), `build-rust` (busybox genauso, und llmcf-setpriv hier aus diesem Repository in einem festgelegten Rust-Builder-Image gebaut) und `fetch` (busybox wie bisher von Debian; setpriv nur als llmcf-setpriv aus einem Release dieses Projekts, festgelegt über Name, Release und sha256, nie ein fertiges util-linux setpriv, das C ist und nur auf deinem Rechner gebaut wird). Noch ist kein Release festgelegt, also verweigert `fetch` mit „no release yet“ und nennt `build` und `build-rust`. Der Eintrag des Werkzeugsatzes sagt jetzt, welches setpriv er enthält; `llm-cli build image layer`, **Build > Build-Container-Images...** (das die drei Wege anbietet) und Mojo zeigen es. Ein Werkzeugsatz des letzten Rezepts wird als das util-linux-Werkzeug gelesen, das er ist, also behält ein Offline-Rechner seine Werkzeuge; ein älterer wird online neu gemacht, und die aus den alten Werkzeugen zusammengesetzte Schicht wird jetzt mit den neuen neu zusammengesetzt, statt den Build als geändert zu verweigern, wenn sie genau die mitgelieferten Skripte und die alten Werkzeuge enthielt; eine von Hand geänderte Schicht wird weiter als geändert verweigert (Mojo Miracle stellt sie wieder her).
- `2026-11-01 09:57 UTC` · `v3.3.0` **Ein fortgesetzter unterbrochener Build zeigt seinen Fortschritt wie ein gestarteter Build** ([CLI](docs/CLI_Usage_DE.md#build-interrupted)): `llm-cli build interrupted continue BUILD_ID` verfolgt den Build jetzt mit derselben Verfolgungsschleife wie `build start --follow` (eine Statuszeile mit seiner Stufe und dem Prozentwert, sobald sie sich ändert, Strg+C bricht ihn ab und stoppt seinen Container, danach, wie er geendet hat, mit dem Exit-Code dieses Endes), statt eine Zeile auszugeben, die auf `build status` verwies. Der fortgesetzte Build läuft als Build-Auftrag des einen Build-Wegs auf seinem aufbewahrten Arbeitsordner, deshalb gibt Fortsetzen in der GUI (Build > Build-Verlauf… > Fortsetzen oder löschen…) ihn an die Fortschrittsanzeige des Builder-Tabs, und `get_build_status` (MCP) liest seine Stufe und seinen Prozentwert wie bei jedem gestarteten Build. Nur du setzt einen Build fort; die Antwort eines KI-Aufrufers wird weiter abgelehnt.
- `2026-11-01 09:46 UTC` · `v3.3.0` **Dropbear wird über die eigene Paketverwaltung des Boards entfernt, nie über DietPis Software-Store** ([Design](docs/DESIGN_DE.md#bausteine-und-entscheidungen)): Nach deinem getrennten Ja bei der Umstellung auf OpenSSH hält zuerst das Init-System Dropbear an und deaktiviert ihn, danach entfernt die Paketverwaltung des Boards nur die Pakete, die den SSH-Server bereitstellen (`apt-get remove`, `pacman -R`, `apk del`, `dnf`/`zypper remove`; unter Debian und DietPi `dropbear`, `dropbear-bin`, `dropbear-run`, soweit installiert), nie mit purge und nie mit autoremove, sodass ihre Konfiguration bleibt; `dropbear-initramfs` wird nie entfernt, und das `dropbear-bin`, das es braucht, bleibt mit ihm. Würde die Paketverwaltung andere Pakete mitnehmen oder scheitert sie, wird nichts entfernt, und du erfährst es; ein Board ohne bekannte Paketverwaltung bekommt nur das Deaktivieren über das Init-System, mit einem klaren Hinweis. Der Plan nennt die Pakete, der Bericht sagt, was geschah, die Audit-Zeile hält es fest. Die Board-Angaben der Kopplung und die Hardware-Probe halten fest, welche installierten Pakete Dropbear bereitstellen, ohne root erfragt (`DROPBEAR_PACKAGES`, gezeigt in der Zeile `Access:` von `llm-cli scan`, im Scan des Builder-Tabs und in `get_hardware_probe`); `dietpi-software` ist nirgends mehr eine Paketverwaltung, und eine Probe-Datei mit dem früheren `DIETPI_SOFTWARE` bleibt lesbar, dieser Schlüssel wird nicht beachtet. `openssh_switch.disable_dropbear` ist veraltet und delegiert an `remove_dropbear`.
- `2026-10-31 23:54 UTC` · `v3.3.0` **Ein Target-Paket sagt, wenn sein eigener Stage-Runner übergangen wird, und der Modul-Leitfaden zeigt die Laufzeit-Schicht** ([Leitfaden](docs/Module_Developer_Guide_DE.md#6-die-stufen-des-builds)): Beim Installieren oder Exportieren eines Target-Pakets, das `modules/build.sh` oder `modules/stage_user.sh` mitbringt, nennt die Zusammenfassung sie jetzt mit dem Hinweis, dass sie übergangen werden und der Stage-Runner des Frameworks läuft (seine Stufenmodule, `target.yml` und das Dockerfile bleiben, wie sie sind). Der Modul-Leitfaden beschreibt die `stages:`-Plätze von `target.yml`, den Abschluss-Ordner, der den versiegelten Abschluss-Eintrag ersetzt, und von Hand gestartete Stufenmodule über den Runner der Laufzeit-Schicht; ein Target braucht kein `build.sh` mehr.
- `2026-10-31 23:40 UTC` · `v3.3.0` **Du wählst, wie die zwei Werkzeuge der Laufzeit-Schicht entstehen, und die CI baut sie echt** ([Design](docs/DESIGN_DE.md#build-pipeline-und-target-module)): Die neue Einstellung `runtime_layer_toolbox` sagt, ob die statische busybox und setpriv der Laufzeit-Schicht hier aus festgelegten Quellen gebaut werden (`build`, die Vorgabe; braucht einmal das Netz, danach werden sie aufbewahrt und offline genutzt) oder als festgelegte fertige Dateien geholt (`fetch`). Nur du setzt sie, mit `llm-cli build image layer --toolbox build|fetch` oder in **Build > Build-Container-Images...** (eine KI und MCP `update_settings` werden abgelehnt); `llm-cli build image layer` und das Fenster zeigen auch, ob die Schicht der mitgelieferten Kopie entspricht, wie ihre Werkzeuge entstanden und ob dieser Rechner den Abschluss-Ordner eines Builds schützt. Der Weg `fetch` liest seine Adressen und sha256-Werte aus einer festgelegten Tabelle im Repository (`orchestrator/runtime_layer/toolbox/prebuilt.json`); Debian liefert kein statisches setpriv, solange die Tabelle dafür keinen Eintrag hat (die vorgeschlagene Quelle ist ein Release dieses Projekts), verweigert `fetch` klar und nennt `build`, statt selbst den Weg zu wechseln. Ein neuer CI-Job baut beide Werkzeuge auf dem Weg `build`, führt die Tests der Laufzeit-Schicht damit auf dem echten Kernel aus und lädt sie mit ihren SHA256SUMS als Workflow-Artefakt hoch. Beide Werkzeuge sind statisch gegen musl gelinkt (libcap-ng ist eine dritte festgelegte Quelle): Ein statisches glibc-setpriv lud für seine Abfragen der Ids die eigenen NSS-Module des Hosts oder des Images und stürzte unter Ubuntu („passwd: files systemd“) mit einer Gleitkomma-Ausnahme ab, ein Build in einem Image auf Ubuntu-Basis wäre genauso gescheitert.
- `2026-10-31 23:14 UTC` · `v3.3.0` **Ein Deployment mit dem Passwort des Boards bietet die Schlüsselstufen wie der Scan an, und die Umstellung auf OpenSSH geht auch für gespeicherte Boards** ([Design](docs/DESIGN_DE.md#bausteine-und-entscheidungen)): `llmcf deploy run`, der Deployment-Tab, das Deployment im Boards-Fenster und die device-runtime-Schritte der CLI mit Passwort stellen bei einem Board, das die Schlüsselzeile in Root-Besitz nicht aufnehmen kann, jetzt dieselben Fragen wie der Scan (Umstellung auf OpenSSH, Dropbear-Stufe, Home-Tor, Passwort-Anmeldung; vorab Nein), statt mit einem Fehler anzuhalten. Nach der Umstellung ziehen die gespeicherte Probe, die Deploy-Einstellungen, die installierte Laufzeit, der Deploy-Eintrag und die Benchmark-Ergebnisse des Boards zu seiner neuen Geräte-ID um, und sein Eintrag folgt zum neuen Port; der Schritt, der über Dropbear lief, hält an und sagt, ihn dort erneut zu starten.
- `2026-10-31 23:05 UTC` · `v3.3.0` **Das Koppeln schlägt die Schlüsselstufe aus der gespeicherten Probe des Boards vor und prüft das Board vor dem Handeln erneut** ([Design](docs/DESIGN_DE.md#bausteine-und-entscheidungen)): Ein Board mit gespeicherter Probe (sein SSH-Server, sudo, ssh-keygen) bekommt den passenden Weg in der CLI als Vorschlag markiert und in der GUI zuerst gefragt, weiter vorab auf Nein; das Koppeln versucht weiter zuerst die Schlüsselzeile in Root-Besitz auf dem Board und liest die Fakten des Boards erneut, und sagt das Board jetzt anderes, erfährst du es und gefragt wird nur, was das Board jetzt anbietet. Der Vorschlag und ob die Probe zustimmte, kommen ins Audit-Log.
- `2026-10-31 15:25 UTC` · `v3.3.0` **Aktualisierte Abhängigkeiten: openai 3.40.0, fastembed 0.9.1, qdrant-edge-py 0.9.0, pytest 9.2.0, ruff 0.17.3** ([Design](docs/DESIGN_DE.md#installer-plattformen-und-abhängigkeiten)): die Gruppenaktualisierung von Dependabot, dazu `requirements.txt`, `requirements-gui.txt` und `requirements-dev.txt` neu aus `uv.lock` exportiert (Dependabot ändert nur die Lock-Datei). fastembed 0.9.1 erlaubt Pillow 13 selbst, daher ist die `[tool.uv]`-Übersteuerung seiner Pillow-Grenze entfernt; die Lock-Datei behält Pillow 13.0.0. openai 3.40 schreibt einen Fehler-Body, der eine Liste ist (Geminis OpenAI-kompatibler Endpunkt), nicht mehr in seine Meldung, sodass ein abgelehnter Gemini-Schlüssel nur „rejected the request (400)“ zeigte: der Text des Anbieters wird jetzt aus dem Body selbst gelesen, und der Schlüsselfehler mit dem Link zu AI Studio ist zurück.
- `2026-10-31 11:22 UTC` · `v3.3.0` **Die Installer richten standardmäßig eine Container-Engine ohne Root-Rechte ein** ([Design](docs/DESIGN_DE.md#installer-plattformen-und-abhängigkeiten)): `install.sh` richtet jetzt rootless Podman für dich ein (`podman` der Distribution, `podman-docker`, wo es passt, einen Sub-ID-Bereich für dein Konto, wo du keinen hast, und deinen `podman.socket`), oder rootless Docker mit `--engine=docker` oder wo sich Podman nicht installieren lässt (Docker CE aus Dockers Repository mit geprüftem Schlüssel, `docker-ce-rootless-extras`, der Dienst mit Root-Rechten aus, `dockerd-rootless-setuptool.sh` als du). Docker als root mit der Gruppe `docker` kommt nur mit `--rootful`, nach einer Warnung, dass dein Konto dann dauerhaft Rechte wie root hat; vorher tat das jede Installation. Bist du in der Gruppe `docker` (genau dieser Gruppe, nicht `docker-users`), sagt der Installer das und überlässt es dir. Ein `docker.sock`, der nur der Link von `podman-docker` auf Podmans Socket ist, zählt nicht als dein rootless Docker. `install.sh --dry-run` zeigt den Plan ohne Root-Rechte je Distribution. Unter Windows richtet `install.bat` Podman mit einer Maschine ohne Root-Rechte ein (winget), Docker Desktop nur mit `--rootful`, und nennt `docker-users`; ein unbekannter Wert für `--engine` hält ihn an, bevor etwas installiert ist, wie bei `install.sh`.
- `2026-10-31 11:09 UTC` · `v3.3.0` **Das Framework nimmt lieber eine Container-Engine ohne Root-Rechte** ([Design](docs/DESIGN_DE.md#installer-plattformen-und-abhängigkeiten)): Sind mehrere Engines da, spricht es jetzt mit deinem rootless Docker, dann mit deinem rootless Podman, vor einem Docker-Dienst, der als root läuft (vorher kam jeder Docker-Dienst zuerst); ein `DOCKER_HOST`, den du gesetzt hast, gilt weiter. Dein rootless Docker wird jetzt von selbst gefunden (sein Socket wurde vorher nicht als `DOCKER_HOST` gesetzt, also schaute das Framework auf den Socket des Systems), auch wenn das Framework ohne `XDG_RUNTIME_DIR` startet (dann unter `/run/user/<uid>`, wie schon Podmans Socket). Mojos Zeile zu den Grenzen von Podman (keine Anfrage nach der NVIDIA-GPU, kein BuildKit) ist jetzt eine Info, mit dem Weg zu rootless Docker (`sudo ./install.sh --engine=docker`) statt zu Docker als root, und ein `DOCKER_HOST` auf Podman gilt nur noch als übrig geblieben, solange dein rootless Docker läuft.
- `2026-10-31 01:59 UTC` · `v3.3.0` **Der pip-Cache ist in der CI vorerst abgeschaltet** ([Design](docs/DESIGN_DE.md#tests-ci-und-die-windows-fallen)):
  Die setup-python-Schritte von `ci.yml`, `security.yml` und `retrieval-eval.yml` nutzen `cache: pip` nicht mehr (jeder
  sagt in einem Kommentar, warum), weil das Cache- und Egress-Kontingent des Kontos aufgebraucht war und ein Job beim
  Wiederherstellen des Caches hing. Die ROADMAP-Zeile „Den pip-Cache in der CI zurückbringen, sobald das Kontingent es
  erlaubt“ bringt ihn zurück.
- `2026-10-30 18:21 UTC` · `v3.3.0` **Ein übrig gebliebener Ordner, der sich nicht entfernen lässt, hält den Schritt an, der
  ihn nutzen würde** ([Design](docs/DESIGN_DE.md#tests-ci-und-die-windows-fallen)): Ein Build, dessen Staging-Ordner
  aus einem früheren Versuch bleibt (seine Dateien würden mit den neuen Artefakten veröffentlicht), ein Paket-Export,
  dessen Kopie einen alten Lizenzordner behält, und eine Umwandlung der Wissensbasis, deren halbe Kopie aus einem
  früheren Versuch bleibt, halten jetzt mit klarem Grund an, statt mit dem Übriggebliebenen weiterzumachen.
- `2026-10-30 14:55 UTC` · `v3.3.0` **Deine Board-Tests erscheinen in den Benchmarks des Targets, und übergangene alte Einträge werden genannt** ([Design](docs/DESIGN_DE.md#targets-hardware-und-vorlagen)):
  Der neueste bestandene Board-Test eines Builds je Board, Modell und Quantisierung kommt jetzt zu den
  Benchmark-Zeilen des Targets in `list_targets`, `get_target_capabilities`, `llm-cli targets boards` und **Build >
  Targets… > Boards…**, markiert als `measured by llmcf (board <dein Name>, <Datum>)` (nur Namen, nie ein Pfad, eine
  Adresse oder eine Geräte-ID). Einträge im Format vor 3.2.0 werden weiterhin nicht abgelehnt, aber
  `llm-cli targets validate`, `llm-cli targets boards` und die Target-Prüfung der GUI (auch nach dem Modul-Assistenten
  und einer Installation aus dem Community Hub) sagen es jetzt in einer Zeile: `N entries in the old format were
  ignored: <Namen>`.
- `2026-10-30 14:32 UTC` · `v3.3.0` **Ein auf einem Computer exportiertes Build-Container-Image wird auf einem anderen angenommen** ([Design](docs/DESIGN_DE.md#build-pipeline-und-target-module)):
  Das Eingaben-Label des Images enthält nichts mehr vom Computer, der es gebaut hat (deine Benutzer- und Gruppen-ID,
  die Zahl der Build-Jobs, die Adresse, von der llama.cpp geholt wurde), und das Image wird nicht mehr mit deiner
  Benutzer-ID gebaut: Der Build läuft wie bisher beim Start des Containers als dein Benutzer. Ein mit `llm-cli build
  image export` auf einem Computer exportiertes Image nimmt `import` jetzt auf einem anderen mit derselben
  Target-Version und denselben Einstellungen an; ein Image mit anderem Inhalt (anderer Target-Ordner, anderes
  Dockerfile, anderer llama.cpp-Pin oder andere CPU-Abstimmung) wird weiter abgelehnt. Images von vor 3.3.0 tragen
  das alte Label: Das Image jedes Targets wird einmal neu gebaut.
- `2026-10-30 14:28 UTC` · `v3.3.0` **Die Grenze für Stillstand, die Größe des Prompt-Caches und der KV-Cache-Typ gehören nur dir** ([Design](docs/DESIGN_DE.md#ditto-die-lokale-laufzeit-und-die-llm-schicht)):
  Eine KI kann `build_idle_timeout`, `local_cache_ram_mib` und `local_kv_cache` nicht mehr ändern, in keine Richtung
  (vorher durfte sie sie über MCP senken). Eine kleinere Grenze für Stillstand kann deine eigenen langen Builds
  stoppen, und eine Zahl statt „auto“ friert einen Wert ein, der zu diesem Computer später nicht mehr passen kann.
  Jeder KI-Weg (MCP `update_settings`, Ditto, die GUI-Tools) lehnt sie mit einem klaren Text ab, der sagt warum;
  `get_settings` zeigt sie weiter, als nur lesbar markiert. `build_timeout` und `local_cache_keep_minutes` bleiben,
  wie sie waren: Eine KI darf sie nur senken. Du änderst alle wie bisher in den Einstellungen, in der Gruppe
  Prompt-Cache und mit `llm-cli ditto cache set`.
- `2026-10-30 12:56 UTC` · `v3.3.0` **Die Chat-Zeile eines Builds nennt, wie er endete, nicht seinen Ordner** ([Design](docs/DESIGN_DE.md#mcp-server-tools-und-berechtigungen)):
  die Zeile eines KI-Builds sagte „fertig und als <Ordner-Label> gespeichert“ oder „mit Fehlern fertig: N geschafft, M
  fehlgeschlagen“; jetzt sagt sie „Build fertig.“, „Fehler beim Bauen: …“ oder „Build gestoppt.“ mit dem Endgrund als
  einzigem Wert (das Ordner-Label konnte den Namen eines Modells tragen).
- `2026-10-30 12:55 UTC` · `v3.3.0` **`build start --follow` endet bei einem abgebrochenen Build mit 2** ([Design](docs/DESIGN_DE.md#build-pipeline-und-target-module)):
  ein anderswo abgebrochener Build (in der GUI, von einer KI) beendete das Folgen mit Exit-Code 1 wie ein Fehler; jetzt
  endet es mit 2, dem Exit-Code des Endgrunds cancelled. Strg+C im Befehl selbst bleibt 130.

### Veraltet
- `2026-10-31 23:20 UTC` · `v3.3.0` **Der eigene Stufen-Runner eines Targets und der Schlüssel des Abschluss-Eintrags** ([Design](docs/DESIGN_DE.md#build-pipeline-und-target-module)): `targets/*/modules/build.sh` und `modules/stage_user.sh` übergeben nur noch an die Laufzeit-Schicht des Frameworks (für einen Start von Hand) und werden in einer späteren Version entfernt; der Modul-Generator schreibt keine der beiden mehr, und ein aus der Vorlage erzeugtes Target bekommt stattdessen den Block `stages:` in seinem `target.yml`. `build_end.new_end_key` schreibt keinen Schlüssel (und `seal_of` prüft nur den Eintrag eines älteren Builds), `utils/sandbox.stage_runner_problem` verweigert nichts mehr (kein Build führt den Runner eines Targets aus; `runner_text_problem` behält die alte Beschreibung), `utils/build_context.FRAMEWORK_STAGE_HELPER` ist der Helfer der Laufzeit-Schicht, und das `entrypoint.sh` des Images übergibt die Build-Sandbox an den Entrypoint der Schicht (und verweigert ohne die Schicht). Ein von Hand gestartetes Modul führt den Build weiterhin bis zu seiner Stufe aus, über den Runner des Frameworks.

### Behoben
- `2026-11-01 19:53 UTC` · `v3.3.0` **Ein Bündel auf einem gemessenen Board nimmt die Messung für das Gateway und für jeden Bestandteil** ([Design](docs/DESIGN_DE.md#auf-dem-board-gateway-sprache-und-mcp-geplant)): Das Gateway nahm den Standardkontext des llm-Bausteins (4096 Tokens) als Budget, während die llm-Komponente den gemessenen Kontext des Boards bekam, und ein Bündel ohne Sprachmodell wurde gegen den angegebenen RAM des Probes geprüft, obwohl das Board gemessen war. Das Gateway nimmt jetzt denselben gemessenen Kontext wie die llm-Komponente (ein Kontext, den du angibst, gilt für beide), und jeder Bestandteil, mit oder ohne Sprachmodell, wird gegen den Speicher geprüft, den die Messung des Boards lässt; ein größerer Bestandteil wird klar abgelehnt.
- `2026-11-01 19:46 UTC` · `v3.3.0` **Die Gateway-Prüfung verschiebt die Zeit des letzten Installer-Laufs auf dem Board nicht mehr** ([Design](docs/DESIGN_DE.md#auf-dem-board-gateway-sprache-und-mcp-geplant)): `bundle status` mit einem Gateway schrieb seine Prüfung mit der Zeit des Eintrags selbst in den Eintrag des Boards, also zeigte `bundle list` ein gelesenes Status als letzten Lauf auf dem Board. Die Prüfung hat jetzt ihre eigene Zeit.
- `2026-11-01 19:44 UTC` · `v3.3.0` **Das Gateway des Boards wartet nicht mehr endlos auf den Body einer Anfrage** ([Design](docs/DESIGN_DE.md#auf-dem-board-gateway-sprache-und-mcp-geplant)): `llmcf-gateway` nahm einen seiner zwei Plätze für laufende Anfragen und las dann den Body ohne Zeitgrenze, also hielt ein Client, der seine Header schickte und dann aufhörte, das Modell von allen anderen fern. Der Body muss jetzt innerhalb von 30 Sekunden ankommen, sonst lautet die Antwort 408 und der Platz ist wieder frei.
- `2026-11-01 19:41 UTC` · `v3.3.0` **Das Runtime-Paket eines Boards wird nur neu gepackt, wenn das Bündel sein neueres Startskript braucht** ([Design](docs/DESIGN_DE.md#deployment-auf-boards)): Jeder Aufrufer des Runtime-Pakets (das Deployment der Geräte-Runtime, jedes Bündel) packte ein Paket eines älteren Frameworks neu, sobald die festgelegte Quelle im Cache lag, und jede Prüfung entpackte den ganzen Tarball. Jetzt verlangt nur ein Bündel mit Bilderkennungs-Bestandteil (sein `--mmproj`) das aktuelle Startskript; jeder andere Aufrufer behält das vorhandene Paket, und die Prüfung liest ein Paket einmal. Auch das nur lesende `bundle_plan` einer KI packt es nie neu: Sein Plan nennt das ältere Paket, und der Plan der Person packt es.
- `2026-11-01 19:36 UTC` · `v3.3.0` **Die Einstellungen eines Boards zeigen den KV-Cache-Typ seiner Messung** ([Design](docs/DESIGN_DE.md#deployment-auf-boards)): `llm-cli device settings` und Einstellungen... im Boards-Fenster zeigten den automatischen Typ aus dem RAM des Boards, obwohl das Board gemessen war, und ein Board-Test hielt diesen Typ fest, während das Deployment den gemessenen nahm. Jede Stelle nimmt jetzt denselben Typ wie das Deployment (mit der Messung des Boards, wenn es eine gibt).
- `2026-11-01 19:31 UTC` · `v3.3.0` **Die Server-Unit eines ungemessenen Boards startet nicht mehr alle 10 Sekunden neu** ([Design](docs/DESIGN_DE.md#deployment-auf-boards)): Das Startskript wies ein Board ohne seine Messung mit dem Code jeder Weigerung ab, also startete die systemd-Unit von `llm-cli device runtime deploy` es immer wieder. Die Weigerungen wegen der Messung enden jetzt mit einem eigenen Exit-Code 78, auf den die Unit nicht neu startet; zu wenig freier Speicher gerade jetzt wird weiter neu versucht. Das Deployment (Kommandozeile, Boards-Fenster, `deploy_device_runtime` der KI) sagt jetzt klar, dass das Board zuerst seine Messung braucht, den Benchmark auf dem Board.
- `2026-11-01 16:06 UTC` · `v3.3.0` **Die Installer behalten bei einer leeren Antwort den jetzigen Framework-Modus** ([Design](docs/DESIGN_DE.md#bausteine-und-entscheidungen)): Bei einer Aktualisierung setzte Enter allein an der Modusfrage von `install.sh` und `install.bat` den Privatmodus, auch über eine Enterprise-Installation. Die Installer lesen jetzt zuerst den jetzigen Modus (mit dem Python der früheren Installation und dem einen Leser des Modus, als die installierende Person) und zeigen ihn als Vorgabe (`[P/e]` privat, `[p/E]` enterprise); Enter behält ihn. Eine neue Installation, oder ein Modus, der sich nicht lesen lässt, behält privat als Vorgabe; `--mode` und `LCF_MODE` antworten weiter ohne Frage.
- `2026-11-01 06:27 UTC` · `v3.3.0` **Der öffentliche Eintrag eines Maintainer-Schlüssels behält seine Schlüssel-ID als Text** ([Design](docs/DESIGN_DE.md#community-pakete-format-vertrauen-und-austausch)): der Eintrag für `configs/community_keys.yml` schrieb seine Werte ohne Anführungszeichen, sodass eine Schlüssel-ID nur aus Ziffern (etwa jeder dreißigste Schlüssel) als Zahl zurückgelesen und der Eintrag abgelehnt wurde; die Werte stehen jetzt in Anführungszeichen.
- `2026-10-31 23:16 UTC` · `v3.3.0` **Die Umstellung auf OpenSSH klappt bei socket-aktiviertem sshd, und Dropbears Entfernung auf DietPi hat einen Ausweg** ([Design](docs/DESIGN_DE.md#bausteine-und-entscheidungen)): Auf Systemen, auf denen `ssh.socket` den sshd startet (Ubuntu 22.10 und neuer), lädt die Umstellung systemd nach ihrer Port-Datei neu und startet `ssh.socket` neu, sodass der neue sshd auf seinem Port antwortet, statt dass die Umstellung vergeblich wartet; Dropbear wird mit dietpi-software entfernt (seine ID an einer Stelle, auf einem echten Board noch zu bestätigen), und fehlt das Werkzeug oder lehnt es ab, wird stattdessen sein Dienst angehalten und deaktiviert.
- `2026-10-31 11:07 UTC` · `v3.3.0` **Was ein Build geschrieben hat, kannst du immer lesen und entfernen** ([Design](docs/DESIGN_DE.md#build-pipeline-und-target-module)):
  Ein Werkzeug in einem Stufen-Modul, das (als Stufen-Konto) eine Datei mit 0600 oder einen Ordner mit 0555 schrieb,
  hinterließ Dateien, die du nicht lesen konntest, und Ordner, die das Aufräumen nicht entfernen konnte. Stufen-Runner
  und Stufen-Konto teilen sich jetzt eine Gruppe, die des Runners (auf dem Host deine): Nach jedem Modul, auch nach
  einem gescheiterten, gibt das Stufen-Konto, was es in den Ordnern des Builds geschrieben hat, dieser Gruppe, lesbar
  und schreibbar, mit seinen Ordnern setgid und nie mit Sticky-Bit (ein Sticky-Ordner eines Werkzeugs hinderte dich
  daran, zu entfernen, was darin lag). Nichts wird per chown umgeschrieben, und kein Konto bekommt ein neues Recht.
- `2026-10-31 02:14 UTC` · `v3.3.0` **Ein Löschen, das du angenommen hast, sagt nur „gelöscht“, wenn es stimmt**
  ([Design](docs/DESIGN_DE.md#löschen-und-der-papierkorb)): Der Moduswechsel von Ditto überging, was das Entfernen
  eines Build-Ordners zurückließ, meldete ihn als gelöscht (und vergaß den Build); das Leeren des Papierkorbs, die
  Build-Abhängigkeiten und Dittos alte Laufzeit-Builds taten dasselbe oder sagten nur „OSError“, und die alten
  Hugging-Face-Downloads und der alte Speicher der Wissensbasis sagten „eine Datei darin ließ sich nicht löschen“, ohne
  sie zu nennen. Jetzt wird ein Eintrag, von dem etwas bleibt, mit einem klaren Grund behalten („kept: could not remove
  N items“, die Namen relativ zum Eintrag), und das Ergebnisfenster der GUI und die CLI nennen jeden Pfad, der blieb,
  damit du ihn von Hand löschen kannst. Wissens-Snapshots, Deploy-Pakete und das Deinstallieren von Paketen melden es
  genauso. Was eine KI liest, behält nur relative Namen, nie einen Host-Pfad.
- `2026-10-31 01:58 UTC` · `v3.3.0` **Der letzte Sendefehler der Türklingel behält nie den Benutzernamen des Brokers**
  ([Design](docs/DESIGN_DE.md#mcp-server-tools-und-berechtigungen)): Mojos Zeile zur Türklingel behält die Adresse des
  Brokers (`scheme://host:port`) und den letzten Sendefehler, auch dort, wo eine KI sie liest, damit die Person sieht,
  welcher Broker scheiterte und warum (entschieden für Transparenz). Der festgehaltene Fehler ersetzte nur das
  Passwort; ein Fehler, der den Benutzernamen nannte (etwa ein MQTT-Text „not authorised“), behielt ihn in
  `doorbell_status.json`, in Mojos Zeile und im Log. Der Benutzername wird jetzt wie das Passwort durch `***` ersetzt.
- `2026-10-30 18:21 UTC` · `v3.3.0` **Die eigenen Ordner des Frameworks bleiben unter Windows nicht mehr liegen**
  ([Design](docs/DESIGN_DE.md#tests-ci-und-die-windows-fallen)): Sie wurden mit `shutil.rmtree(ignore_errors=True)`
  entfernt, das unter Windows bei einer schreibgeschützten Datei wortlos aufgibt. Die Staging- und Vorgängerordner der
  llama.cpp-Laufzeit, der Staging-Ordner eines Builds und das temporäre Image-Archiv des Sicherheitsscans, die
  Quarantäne-, Export- und Prüfordner des Community Hubs, die private Modellkopie des Benchmarks, die halbe
  Umwandlungskopie der Wissensbasis und ein halb geschriebenes Target-Modul laufen jetzt über den einen
  Entfernen-Helfer (`orchestrator/utils/atomic.remove_tree`): Schreibgeschützte Dateien werden beschreibbar gemacht und
  entfernt, ein Durchgang wird unter Windows wiederholt, und was sich weiter nicht entfernen lässt, wird mit Namen
  protokolliert. Geändert wird nur, was im entfernten Ordner liegt: Der Ordner darum (ein Modellordner, der
  Hugging-Face-Cache) behält seine Rechte, und ein Ordner, der sich nicht öffnen lässt, wird zugänglich gemacht und
  entfernt (oder landet in dieser Liste), statt das Aufräumen mit einem Fehler abzubrechen.
- `2026-10-30 16:38 UTC` · `v3.3.0` **Eine Git-Abhängigkeit wird auch unter Windows ohne ihre Git-Daten
  behalten** ([Design](docs/DESIGN_DE.md#sicherheitsmodell)): Git legt seine Objekte schreibgeschützt ab, und der
  Abhängigkeits-Vorabruf entfernte `.git` mit `shutil.rmtree(ignore_errors=True)`, was unter Windows wortlos
  scheiterte: `.git` blieb in der zwischengespeicherten Kopie und in ihrer SHA-256, und Arbeits- und Entpackordner
  blieben auf der Platte. Sie werden jetzt wie jeder schreibgeschützte Baum entfernt (`remove_tree`), und eine
  Abhängigkeit, deren `.git` danach noch steht, wird abgelehnt statt behalten.
- `2026-10-30 15:11 UTC` · `v3.3.0` **`llm-cli ditto cache`, `ditto cache set` und `ditto models list` sagen klar, wenn sie es nicht
  ermitteln können**: Lässt sich das Speicherbudget oder die Modellwahl für diesen Computer nicht berechnen (eine
  Messung, die scheitert, ein Modell, das der Katalog nicht kennt, eine beschädigte Datei), geben sie eine rote Zeile
  mit dem Grund aus (Secrets geschwärzt) und enden mit 1, statt mit einem Python-Traceback.
- `2026-10-30 15:08 UTC` · `v3.3.0` **Ein Paket im Community Hub zu deinstallieren friert das Fenster nicht mehr ein**: **Deinstallieren...**
  entfernt die Auszüge des Pakets aus der Wissensbasis und verschiebt seine Ordner in einem Hintergrund-Thread, wie
  die anderen Aktionen des Hubs; die Schaltflächen des Hubs und die Paketliste sind währenddessen aus, und das
  Ergebnisfenster kommt, wenn es fertig ist (vorher reagierte das Fenster nicht, bis die Wissensbasis neu geschrieben
  war).
- `2026-10-30 15:05 UTC` · `v3.3.0` **Dittos Server startet auf einem llama.cpp-Build ohne Flash Attention** ([Design](docs/DESIGN_DE.md#ditto-die-lokale-laufzeit-und-die-llm-schicht)):
  Ein quantisierter KV-Cache (q8_0, q4_0) braucht Flash Attention, und ein Build oder Backend ohne sie ließ den Server
  beim Start enden, sobald `local_kv_cache` auf auto stand und die Regel der Boards einen quantisierten Cache wählte.
  Der Start versucht es jetzt einmal mit f16, plant den Kontext dafür, und dieser Server geht von da an gleich zu f16;
  `llm-cli ditto runtime start`, `llm-cli ditto cache`, die Gruppe Prompt-Cache der GUI und Mojo
  (`runtime.kv_cache.fallback`) sagen es. Ein q8_0 oder q4_0, das du selbst gesetzt hast, wird nie ersetzt: Der Start
  scheitert mit einem Text, der `local_kv_cache` und f16 nennt.
- `2026-10-30 15:02 UTC` · `v3.3.0` **Dittos Self-Healing-Prompt nennt die Ordner des Frameworks mit ihrem Namen** ([Design](docs/DESIGN_DE.md#freigabe-beim-self-healing)):
  Ein Pfad im Ausgabe-, Build- oder Installationsordner des Frameworks erreicht die KI jetzt als
  `output:<Pfad darin>`, `builds:...` oder `framework:...`, jeder andere Pfad auf diesem Computer mit seinem
  Dateinamen, wie es `read_build_log` schon hatte (vorher kürzte der Self-Healing-Prompt nur den Home-Ordner, so
  wurde ein Ausgabeordner anderswo ganz genannt).
- `2026-10-30 14:58 UTC` · `v3.3.0` **Ein KI-Client erfährt, dass er das Build-Log bereinigt liest**: Die Beschreibung des Tools `read_build_log`
  und der Build-Log-Ressource sagt jetzt, dass im Log, das eine KI liest, Farbcodes und Fortschritts-Neuzeichnungen
  entfernt und wiederholte Zeilen zusammengefasst sind, jede Fehlerzeile bleibt, und dass du das rohe Log siehst
  (vorher konnte eine KI die bereinigten Zeilen für das ganze Log halten).
- `2026-10-30 14:47 UTC` · `v3.3.0` **Die Token-Messung der Ditto-Bewertung zählt, was sie soll** ([Design](docs/DESIGN_DE.md#ditto-die-lokale-laufzeit-und-die-llm-schicht)):
  Dittos Zusammenfassung eines langen Gesprächs (Verdichtung) ist eine eigene Anfrage, sie nimmt und verschiebt die
  Kette der Cache-Diagnose von Anthropic also nicht mehr: Die nächste echte Runde wird mit der letzten echten Runde
  verglichen. Ein mit `expected_fail` markierter Fall nennt jetzt den Grund, aus dem er heute scheitert
  (`expected_fail_reason`, einer aus einer festen Liste); ein Scheitern aus einem anderen Grund ist ein gewöhnliches
  Scheitern, zählt in den Bestehensquoten und steht unter `failed_otherwise`, nie als erwartet versteckt.
  `openai_cache_check.json` wird je Prüfung zusammengeführt: Ein Lauf, der eine Prüfung gemessen hat, behält das
  frühere Ergebnis der anderen, statt es zu verwerfen.
- `2026-10-30 14:39 UTC` · `v3.3.0` **Das Koppeln eines Boards hinter einem Jump-Host liest seinen Schlüssel durch den Jump** ([Design](docs/DESIGN_DE.md#ssh-host-schlüssel-und-das-paket-remote)):
  Erreichen die eigenen SSH-Einstellungen des Frameworks ein Board über ein `ProxyJump` oder `ProxyCommand`, wird
  der Schlüssel, den das Board zeigt, jetzt über das OpenSSH dieses Computers mit diesen Einstellungen gelesen
  (vorher wurde eine direkte Verbindung versucht, die so ein Board nicht erreicht) und dir wie bei jedem Board mit
  seinem Fingerabdruck gezeigt; vor deinem Ja wird nichts vertraut. Ein Jump-Host, dem das SSH dieses Computers noch
  nicht vertraut, wird klar benannt: Kopple zuerst den Jump-Host. Ein direkt erreichtes Board wird wie bisher gelesen.
- `2026-10-30 14:34 UTC` · `v3.3.0` **Die Notiz einer Deinstallation wird von einem Absturz nie abgeschnitten** ([Design](docs/DESIGN_DE.md#community-rezepte-und-pakete)):
  Verlassen die Auszüge eines Pakets die Wissensbasis, schreibt seine Deinstallation die Notiz `<pack>.released`
  atomar (über das neue `utils/atomic.write_file`: eine temporäre Datei daneben, synchronisiert, dann an ihren Platz
  gesetzt), so hinterlässt ein Computer, der beim Schreiben stehen bleibt, die Notiz ganz oder gar nicht. Die Modi
  der Datei und ihres Ordners bleiben, wie sie waren, und unter Windows werden die Zeilenenden einmal geschrieben (die
  temporäre Datei wird im Binärmodus geöffnet).
- `2026-10-30 14:19 UTC` · `v3.3.0` **Ein fehlendes OpenSSH unter Windows ist ein Problem auf diesem Rechner, kein
  Board, das nicht antwortet** ([Design](docs/DESIGN_DE.md#ssh-host-schlüssel-und-das-paket-remote)): Der
  Prozessstart von Windows nennt keine Datei, wenn das Programm fehlt (POSIX nennt sie), deshalb las sich der Fehler
  als `device_host_down`, und die Person wurde zum Board geschickt. `SystemSshTransport` nennt jetzt das Programm, und
  der Kontakt scheitert mit `local_problem` wie unter Linux.
- `2026-10-30 14:19 UTC` · `v3.3.0` **Die Basis-Images eines Pakets stehen auf jedem System in derselben
  Reihenfolge** ([Design](docs/DESIGN_DE.md#community-pakete-format-vertrauen-und-austausch)): Windows sortiert seine
  Pfade ohne Groß- und Kleinschreibung und mit Backslashes, deshalb stand `docker/arm.dockerfile` dort vor
  `Dockerfile`; `pack_base_images` sortiert jetzt nach dem relativen POSIX-Pfad.
- `2026-10-30 14:15 UTC` · `v3.3.0` **Die llama.cpp-Laufzeit-Builds lesen die Grenze für Stillstand, die du eingestellt hast** ([Design](docs/DESIGN_DE.md#build-pipeline-und-target-module)):
  Der Build von Dittos eigenem llama.cpp-Server (`llm-cli ditto runtime install`, das Tool `build_local_runtime`) und
  der Build der Laufzeit eines Boards (`llm-cli device runtime build`, das Fenster Boards, das Tool
  `deploy_device_runtime`) stoppen einen Schritt, der nichts ausgibt, nach `build_idle_timeout`, wie es die
  Stufen-Container eines Modell-Builds tun (vorher warteten sie immer die eingebauten 1800 Sekunden, egal was die
  Einstellung sagte).
- `2026-10-30 13:26 UTC` · `v3.3.0` **Board-Pakete für RK3566, RK3568 und RK3588 werden wieder mit dotprod und fp16 gebaut** ([Design](docs/DESIGN_DE.md#targets-hardware-und-vorlagen)):
  Die Config-Stufe des Rockchip-Targets und der Modulvorlage plante `-mcpu` aus dem Namen des Kerns und
  `-march=armv8-a`, ein zweiter ARM-Planer neben dem Build-Rezept, sodass die Pakete dotprod und fp16 des Boards
  verloren (und `GGML_NEON`, das keine Option von ggml ist). Jetzt plant sie `-march` und `GGML_CPU_ARM_ARCH` aus
  den Fähigkeiten der Probe wie das Build-Rezept (`armv8.2-a+dotprod+fp16` auf diesen Boards), und ein
  Tabellentest führt beide an denselben Profilen aus.
- `2026-10-30 12:45 UTC` · `v3.3.0` **Ein Abbrechen der Person zählt nicht mehr als Neustart für den Schleifenschutz** ([Design](docs/DESIGN_DE.md#build-pipeline-und-target-module)):
  eine von außen gestoppte Stufe zählte für `STAGE_RESTART_LIMIT`, auch wenn die Person (oder eine KI) den Build
  abgebrochen hatte, so dass drei Abbrüche den nächsten Build als Schleife ablehnten. Das Abbrechen des Frameworks
  schreibt jetzt eine Notiz in den Stufenordner, bevor es den Container stoppt, und der Stufen-Runner gibt den Start
  der laufenden Stufe zurück; ein Stopp von außen ohne die Notiz zählt weiter.

### Sicherheit
- `2026-11-06 19:06 UTC` · `v3.3.0` **Nur du koppelst ein Board, und die Ergebnisdatei der Probe enthält kein Geheimnis** ([Design](docs/DESIGN_DE.md#ssh-host-schlüssel-und-das-paket-remote)): Ein Kopplungsangebot, ein Probe-Kit und der Abschluss einer Kopplung werden für jeden Kanal außer CLI und GUI abgelehnt, und kein Modul, das eine KI erreicht, nennt diese Schritte (Tests); die Einmal-Zahl des Angebots wird nur als Hash gehalten, nur für den Besitzer lesbar; sie koppelt einmal und läuft nach 24 Stunden ab; das Kit enthält nur öffentliche Daten (keinen privaten Schlüssel, kein Passwort) und die Ergebnisdatei nur die Host-Key-Fingerabdrücke des Boards und die Einmal-Zahl (nie den Kommentar einer Host-Key-Zeile); jede Kopplung steht im Audit-Log, bevor etwas gepinnt wird (kein Eintrag, keine Kopplung); ein Kit überschreibt nie deine eigenen Dateien: Liegt im gewählten Ordner schon eine README.txt oder eine Probe, die nicht von einem früheren Kit stammt, wird nichts geschrieben und kein Angebot gemacht, und die Dateien werden genannt.
- `2026-11-02 07:58 UTC` · `v3.3.0` **Ein ACP-Agent läuft mit sauberer Umgebung, nur seinen eigenen Schlüsseln, und lädt nur mit der Prüfsumme der Registry** ([Design](docs/DESIGN_DE.md#acp-client-agenten-die-die-person-auswählt)): Ein Agent, den du startest, bekommt `PATH`, `HOME`, die Locale und die Anzeige-Variablen des Desktops (so erreicht seine Browser-Anmeldung deinen Bildschirm; unter Windows das Nötigste des Systems) und nur seine eigenen Schlüssel aus dem Tresor für Zugangsdaten, keine andere Variable des Frameworks (kein Token, keinen Schlüssel eines anderen Agenten, keine Proxy-Zugangsdaten), und arbeitet in seinem eigenen Ordner im Framework-Home; Registry-Einstellungen, die ändern, was läuft (`PATH`, `LD_*`, `NODE_OPTIONS`, `PYTHON*`, ...), werden abgelehnt. npx- und uvx-Agenten laufen nur mit genauer Version; ein Binary wird nur über HTTPS mit dem sha256 der Registry heruntergeladen (sonst abgelehnt), über den gepinnten Downloader und die Platzregel. Das Framework bietet dem Agenten keinen Zugriff auf Dateisystem oder Terminal an und wählt nie die Berechtigung „immer“ eines Agenten (ein Agent ohne „einmal erlauben“ kann nur abgelehnt werden, und das Audit hält fest, was gesendet wurde). Auch ein Formular, dessen Nachricht nach einem Geheimnis fragt, wird abgelehnt; ein Agent, dessen Start scheitert, wird beendet.
- `2026-11-01 22:10 UTC` · `v3.3.0` **llmcf-gateway nimmt rustls 0.23.46 mit den Korrekturen für RUSTSEC-2026-0346 bis 0349** ([Design](docs/DESIGN_DE.md#auf-dem-board-gateway-sprache-und-mcp-geplant)): Die TLS-Bibliothek des Board-Gateways geht von 0.23.45 auf 0.23.46 (exakter Pin in `rust/llmcf-gateway/Cargo.toml` und `rust/Cargo.lock`). Die vier Hinweise betreffen Sitzungswerte in der `Debug`-Ausgabe, Daten nach einer abgelehnten ECH, Brotli-Entpacken von Zertifikaten vor der Authentifizierung und ein ServerHello, das spätere Verbindungen auf klassischen Schlüsseltausch herabstuft; das Gateway spricht TLS im LAN, darum nimmt es die korrigierte Version. `cargo deny` prüft in der CI jede Rust-Version gegen die Hinweis-Datenbank.
- `2026-10-31 23:20 UTC` · `v3.3.0` **Jeder Build läuft auf der Laufzeit-Schicht des Frameworks; ein eigener Stufen-Runner eines Targets läuft nie** ([Design](docs/DESIGN_DE.md#build-pipeline-und-target-module)): Beide Stufen-Container eines Builds (Importance-Matrix und Build) bekommen jetzt die Laufzeit-Schicht des Frameworks schreibgeschützt unter `/llmcf` (ihren Stufen-Runner, den Helfer des Stufen-Kontos, ihren Entrypoint, eine statische busybox und ein statisches setpriv), vor jedem Build Datei für Datei gegen die mitgelieferte Kopie geprüft: Eine veränderte Schicht verweigert den Build, und Mojo Miracle stellt sie wieder her. Der Host setzt Entrypoint und Kommando des Containers selbst und verweigert einen Container, dessen Inspect einen anderen Entrypoint oder ein anderes Kommando, eine Einbindung innerhalb der schreibgeschützten Schicht oder des Abschluss-Ordners oder eine fehlende oder beschreibbare Einbindung der Schicht zeigt. Die Reihenfolge der Stufen kommt aus `target.yml` (`stages:` mit drei festen Plätzen: vor convert, zwischen convert und target, nach target; `benchmark` wird dort verweigert), und ein `modules/build.sh`, das ein Target oder ein Pack mitbringt, wird mit einem klaren Hinweis übergangen, angezeigt und ins Audit-Log geschrieben. Im Container gibt es keinen Schlüssel mehr: Der Abschluss-Eintrag liegt in einem Abschluss-Ordner, den nur die uid des Runners schreiben darf, und ein Build ist nur durch diesen Eintrag plus den echten Exit-Status des Containers plus die Inspect-Prüfung fertig; auf einem Host, dessen Einbindungen weder Besitzer noch Rechte behalten (Docker Desktop unter Windows und macOS), läuft der Build und wird klar als „Abschluss-Ordner ungeschützt“ markiert. Was der Host nur dem Runner übergibt (seine IDs, den Abschluss-Ordner, die Stufenfolge, die Bezeichnung des Targets), erreicht kein Stufen-Modul mehr, und die Prüfung der Eingaben des Builds durch das Stufen-Konto hängt nicht mehr vom Arbeitsordner des Runners ab. `build_info.json` (`end`) hält den Schutz des Abschluss-Ordners und Urteil, Werkzeug-Weg, bestandene Prüfungen und Stufenfolge der Laufzeit-Schicht fest. Die verbleibende Grenze ist ein Fehler des Kernels oder der Container-Engine.
- `2026-10-31 23:00 UTC` · `v3.3.0` **Der Enterprise-Modus lehnt ein Board mit schwächerer Schlüsselstufe bei der Benutzung ab, und jede Board-Liste zeigt die Schlüsselstufe** ([Design](docs/DESIGN_DE.md#bausteine-und-entscheidungen)): Ein Deployment, ein Laufzeit-Deployment, ein Verify, eine Probe oder ein Benchmark eines Boards, dessen Framework-Schlüssel auf der Dropbear-Stufe oder dem Home-Tor liegt, hält im Enterprise-Modus jetzt gleich nach der Anmeldung an, in der CLI, im Boards-Fenster, im Deployment-Tab, bei einem Scan mit dem Schlüssel des Frameworks (`llmcf scan --device` ohne Passwort, der Remote-Scan im Builder-Tab) und in den Werkzeugen einer KI gleichermaßen, und nennt die Wege weiter (das Board erneut mit seinem Passwort koppeln und die Umstellung auf OpenSSH oder die Passwort-Anmeldung wählen, oder in den privaten Modus wechseln); vorher warnte nur Mojo. Ein Board, für das „Passwort-Anmeldung“ vermerkt ist, wird auf dem Board erneut gefragt, denn ein schwächerer Framework-Schlüssel von früher kann noch dort liegen und sich anmelden. Jeder dieser Wege nimmt den Modus aus seinem eigenen Framework. Das Boards-Fenster hat eine Spalte Schlüsselstufe, und `llmcf device list` zeigt die Stufe neben `llmcf deploy devices list`, die vom Enterprise-Modus abgelehnten markiert.
- `2026-10-31 19:20 UTC` · `v3.3.0` **Dropbear-Boards, Boards ohne sudo und Boards mit altem ssh-keygen bekommen wieder einen Framework-Schlüssel, in Stufen, die du wählst** ([Design](docs/DESIGN_DE.md#bausteine-und-entscheidungen)): Kann ein Board die Schlüsselzeile in Root-Besitz nicht aufnehmen, liest das Koppeln seine Fakten (SSH-Server, sudo, ssh-keygen und openssl, Systemfamilie) und fragt dich, vorab auf "Nein": auf OpenSSH umstellen (mit dem Paketverwalter des Boards installiert, falls es fehlt, seine Paketlisten vorher gelesen wie im Installer, zuerst der Plan, deine Sitzung bleibt, bis der neue sshd antwortet, dann die Schlüsselzeile in Root-Besitz; Dropbear erst nach einem getrennten Ja aus), die Dropbear-Stufe (Tor und Signierschlüssel in Root-Besitz, eine Stufe schwächer), das Home-Tor (ohne sudo, schwächerer Schutz) oder Passwort-Anmeldung. Der Enterprise-Modus (die neue Einstellung framework_mode, privat als Standard, allein deine) lehnt die schwächeren Stufen ab. Wo ssh-keygen älter als 8.1 ist oder fehlt, prüft das Board die Signatur des Frameworks mit openssl. Jeder Schritt kommt ins Audit-Log; die Stufe jedes Boards steht in `llmcf deploy devices list` und im Boards-Fenster, und Mojo nennt eine schwächere Stufe mit dem Weg nach oben (im Enterprise-Modus als Warnung).
- `2026-10-31 15:20 UTC` · `v3.3.0` **Ein gestohlener Board-Schlüssel führt nichts Neues aus: Schlüsselzeile in Root-Besitz, nur signierte Laufzeiten und Pakete** ([Design](docs/DESIGN_DE.md#ssh-host-schlüssel-und-das-paket-remote)): Der Root-Schritt des Koppelns (einmal, mit dem Passwort des Boards für sudo) legt llmcfs Tor, die Zeile des Framework-Schlüssels und den Signierschlüssel des Frameworks in Root-Besitz, den das Board-Konto nicht ändern kann (sshd `Match User` mit `/etc/ssh/llmcf_keys/%u`, mit `sshd -t` und `sshd -T` geprüft, bevor sshd neu geladen wird; deine anderen Schlüssel funktionieren weiter), und nimmt eine frühere Zeile aus `~/.ssh/authorized_keys`. Jeder Laufzeit-Tarball und jedes Paket wird direkt vor dem Senden mit deinem eigenen Signierschlüssel signiert (dem, der deine Packs signiert), und das Board prüft diese Signatur mit `ssh-keygen` in einer eigenen Kopie, bevor etwas entpackt oder ausgeführt wird; Uploads können nicht mehr in einen Build schreiben, und run-program und die Benchmark-Jobs lehnen die verbotenen Optionen und `--log-file` auf dem Board selbst ab. `verify` meldet, wo der Schlüssel liegt und ob das Board Signaturen prüft. Ein Board ohne OpenSSHs sshd oder sudo bekommt keinen Schlüssel, mit dem Grund; Wechsel durch erneutes Koppeln, Widerruf durch Entfernen von `/etc/ssh/llmcf_keys/<Konto>` als root. Das Koppeln bei einem Scan, einem Board-Schritt oder einem Deployment in der CLI, der GUI oder dem Deployment einer KI signiert mit dem Secrets-Speicher deines Frameworks, so wie dein `secret_storage` es sagt, damit auch ein Speicher mit Passphrase oder Helper dem Board seinen Signierschlüssel gibt (ein Schritt ohne Framework sagt klar, dass er nur einen Keyring-Speicher öffnen kann); die Schlüsselzeile in Root-Besitz hat `no-user-rc`, damit sshd kein `~/.ssh/rc` des Kontos vor dem Tor ausführt; und runtime-check nimmt einen Tarball nur aus dem Staging-Ordner, den das Framework angelegt hat.
- `2026-10-31 11:30 UTC` · `v3.3.0` **Der Schlüssel des Frameworks auf einem Board führt nur noch llmcfs Operationen aus** ([Design](docs/DESIGN_DE.md#ssh-host-schlüssel-und-das-paket-remote)): Das Koppeln installiert llmcfs Befehlstor auf dem Board (ein kleines POSIX-sh-Programm in `~/.config/llm-framework/llmcf-gate`) und setzt die Zeile des Framework-Schlüssels in `authorized_keys` dahinter als erzwungenen Befehl, mit `no-pty`, `no-port-forwarding`, `no-agent-forwarding` und `no-X11-forwarding`; die eigene Anmeldung der Person und ihre anderen Schlüssel bleiben, wie sie waren. Das Tor führt nur die Operationen des Frameworks aus, jede ein festes Verb mit geprüften Argumenten (Pfade ohne `..`, Schreiben nur in llmcfs eigenen Ordnern, Hex-IDs, Zahlen), und lehnt alles andere ab, SFTP eingeschlossen, mit einer klaren Zeile. Die Hardware-Prüfung läuft nur, wenn ihr Skript eines der eigenen des Frameworks ist. Uploads gehen über die Dateioperationen des Tors und setzen nach einem Abbruch weiterhin fort. Die systemd-Unit schreibt llmcfs Root-Helfer, den seine genauen sudo-Regeln (eine mit `visudo -cf` geprüfte sudoers-Datei) erlauben und sonst nichts. Ein uneingeschränkter Framework-Schlüssel wird beim nächsten Koppeln oder Deployment mit einem klaren Hinweis eingeschränkt; ein Board, das das Tor nicht aufnehmen kann (kein `/bin/sh`, ein schreibgeschütztes Home), wird klar benannt, und das Koppeln installiert dort keinen Schlüssel, außer die Person erlaubt einen uneingeschränkten. `llm-cli device runtime verify` meldet, ob der Schlüssel eingeschränkt ist (Prüfung `board-key`). Mit der Einstellung systemd installiert ein Deployment den Root-Helfer, bevor es den Schlüssel einschränkt, und lässt den Schlüssel mit dem Grund uneingeschränkt, wenn sich der Helfer nicht installieren lässt. Grenze, klar gesagt: Ein Laufzeit-Paket installieren und ausführen gehört zu llmcfs Operationen, wer den Schlüssel hat, kann also weiter die Programme eines Pakets als das Board-Konto ausführen.
- `2026-10-31 11:09 UTC` · `v3.3.0` **Mojo nennt eine Gruppe mit Root-Wirkung** ([Design](docs/DESIGN_DE.md#mojo-der-gesundheitscheck)): Ist dein Konto in der Gruppe `docker` (Linux) oder `docker-users` (Windows), sagen `llmcf mojo`, das Mojo-Fenster und die Mojo-Tools einer KI das jetzt als Warnung: Wer darin ist, steuert eine Container-Engine, die mit den Rechten von root läuft, also kann jedes Programm, das du startest, diese Rechte bekommen, dauerhaft, auch wenn das Framework nicht läuft; mit dem Weg zu einer Engine ohne Root-Rechte. Mojo sagt auch, ob die Engine rootless läuft. Die Texte nennen kein Konto und keinen Pfad.
- `2026-10-31 11:07 UTC` · `v3.3.0` **Ein Target kann keinen eigenen Helfer des Stufen-Kontos mehr mitbringen** ([Design](docs/DESIGN_DE.md#build-pipeline-und-target-module)):
  Der Build-Kontext trug das `modules/stage_user.sh` des Targets, so dass ein Target mit dem Stufen-Runner der Vorlage,
  aber einem hohlen Helfer (der das Modul einfach ausführt und nichts prüft), seine Module als Stufen-Runner mit dessen
  zwei Rechten laufen ließ. Jeder Build-Kontext trägt jetzt den eigenen Helfer des Frameworks anstelle dessen, was das
  Target unter diesem Namen hat, so wie beim Entrypoint; die Prüfung des `modules/build.sh` des Targets bleibt, und
  sie verweigert jetzt auch einen Runner, der eine Funktion des Helfers (oder `setpriv`) neu definiert oder eine seiner
  Variablen ändert (`STAGE_ISOLATION`, `STAGE_UID`, ...), mit dem Namen dieses Teils.
- `2026-10-31 07:47 UTC` · `v3.3.0` **Die Stufen-Module laufen unter einem eigenen Benutzer und können den Schlüssel des Abschluss-Eintrags nicht lesen**
  ([Design](docs/DESIGN_DE.md#build-pipeline-und-target-module)): Ein Stufen-Modul lief als eigener Benutzer des
  Stufen-Runners und konnte den Schlüssel, der den Abschluss-Eintrag versiegelt, aus dem Speicher des Runners lesen
  (`/proc/<Runner>/mem`), auf einem Host ohne Yama oder mit `ptrace_scope` 0; seccomp und die abgegebenen
  Capabilities hielten das nicht auf. Jetzt startet der Stufen-Container als root mit nur CAP_SETUID und CAP_SETGID,
  der Entrypoint macht den Runner zur Person mit genau diesen zwei Rechten, und der Runner startet jedes Modul unter
  dem neuen Stufen-Konto des Images (`llmstage`, uid und gid 64010) ohne jede Capability, so verweigert der Kernel
  das Lesen. Vor dem ersten Modul prüft der Runner seine eigenen Capability-Mengen, no-new-privileges und IDs und
  einen Test-Wechsel (das Kind muss die Stufen-IDs haben, keine Rechte, keinen Zugriff auf Speicher und Umgebung des
  Runners, und schreiben und lesen können, was ein Modul braucht), und das Framework prüft das Inspect des angelegten
  Containers (Benutzer, genau die zwei Capabilities bei allem anderen abgegeben, no-new-privileges, schreibgeschütztes
  Image und Einbindungen, kein Netzwerk; Docker und Podman), bevor er startet. Beide verweigern den Build mit einem
  klaren Grund aus einem festen Vokabular, statt ein Modul als Runner auszuführen. Eine rootless Engine, deren
  Sub-IDs nicht bis zum Stufen-Konto reichen, wird vor dem Build verweigert und vom Doctor genannt
  (`docker.stage_user`). Das Log und `build_info.json` (`end.isolation`) sagen, in welchem Modus ein Build lief; der
  alte Modus (`build_sandbox: false`) lässt die Module beim Benutzer des Runners und sagt das. Die Schlüsseldatei
  gehört nur ihrem Besitzer (0600), und der Datensatz-Ordner eines Rezepts ist für die Gruppe der Person lesbar. Ein
  Target, dessen Stufen-Runner seine Module nicht unter dem Stufen-Konto startet (vor dieser Version aus der Vorlage
  entstanden), wird in der Build-Sandbox verweigert, bevor sein Container angelegt wird, weil seine Module sonst die
  zwei Rechte des Runners erben; nimm `modules/build.sh` aus `targets/_template`, oder
  schalte `build_sandbox` aus.
- `2026-10-31 04:21 UTC` · `v3.3.0` **pypdf 6.21.4: sieben Dienstverweigerungen durch präparierte PDFs geschlossen**
  ([Design](docs/DESIGN_DE.md#sicherheitsmodell)): pypdf 6.21.2 ließ sich durch ein präpariertes PDF in eine
  Endlosschleife oder zu großem Speicher- und Zeitbedarf bringen (verschlüsselte Dateien mit falscher Seitenzahl,
  Seitenbeschriftungen, Querverweis-Streams, ungültige Wörterbücher, Dateien ohne Trailer, geklonte Wörterbücher,
  Seitenbäume mit vielen geteilten Ressourcen). Lock-Datei und Requirements-Exporte setzen 6.21.4 fest, und
  pyproject.toml verlangt mindestens 6.21.4, damit eine neue Installation die betroffenen Versionen nicht wählen kann.
- `2026-10-31 01:50 UTC` · `v3.3.0` **Ein Modul-Skript kann einen Build nicht mehr vorzeitig als fertig beenden (der gefälschte Abschluss-Eintrag)**
  ([Design](docs/DESIGN_DE.md#build-pipeline-und-target-module)): Die Stufen-Module laufen als derselbe Benutzer im
  selben Arbeitsordner wie der Stufen-Runner, ein Modul konnte also `status done` in `build.end` schreiben und dann
  hängen: Das Framework schaltete die Uhr des Schritts ab (auch die weiche Grenze eines von einer KI gestarteten Builds)
  und zählte den Build nach der Gnadenfrist als fertig, und ein Eintrag „fertig“ zählte auch, wenn der Container mit
  einem Fehler endete. Jetzt schreibt nur der Stufen-Runner den Eintrag, nachdem seine letzte Stufe zurückkam,
  versiegelt mit einem Schlüssel für diesen einen Lauf, den das Framework in den Job-Ordner legt (`end.key`, vom Runner
  vor der ersten Stufe genommen und entfernt, nie an ein Modul exportiert), und das Framework zählt einen Build nur bei
  echtem Exit-Status 0 des Containers mit diesem versiegelten Eintrag der letzten Stufe des Jobs als fertig. Ein
  Eintrag, den ein Modul schrieb, ein Eintrag „fertig“ mit anderem Exit-Status, ein Eintrag „fertig“ vor der letzten
  Stufe und ein nach der Gnadenfrist gestoppter Container sind failed mit einem klaren Grund. Ein gefälschter Eintrag an
  den Stellen des Runners wird entfernt, bevor der Runner seinen eigenen schreibt, und ein Eintrag, den er nicht
  schreiben kann, lässt den Lauf fehlschlagen. Endgründe, Türklingel und Chat-Feed bleiben gleich.
- `2026-10-30 14:40 UTC` · `v3.3.0` **Das Vorab-Laden der Abhängigkeiten entpackt über das eine sichere Entpacken des
  Frameworks** ([Design](docs/DESIGN_DE.md#sicherheitsmodell)): Ein Archiv, das für die Download-Option eines Moduls
  geladen wird (BoringSSL, LibreSSL, KleidiAI), lief durch eine eigene Kopie der Prüfungen und wurde unter Python 3.11
  vor 3.11.4 ohne Filter der Einträge entpackt. Es läuft jetzt durch `safe_extract_tar` (auch hinter
  `safe_extract_archive`, Links hier abgelehnt): Absolute Pfade, Pfade nach außen, Links, Geräte, FIFOs und andere
  Sonderdateien werden abgelehnt, bevor etwas geschrieben wird, und der data-Filter von tarfile prüft noch einmal; ein
  abgelehntes Archiv hinterlässt nichts.
- `2026-10-30 14:07 UTC` · `v3.3.0` **Dittos lokaler Server: der Schlüssel geht nie an ein Programm, das seinen Port
  belegt hat, auch ohne Root-Rechte** ([Design](docs/DESIGN_DE.md#sicherheitsmodell)): belegt ein anderes Programm den
  freien Port zwischen der Wahl und dem Bind von llama-server, beendet sich llama-server, und der Start muss erkennen,
  dass es nicht der Listener des Ports ist. Für ein Konto ohne Root-Rechte (die meisten Desktops, CI-Runner) liest
  psutil die Sockets eines solchen beendeten, noch nicht abgeholten Prozesses als "Zugriff verweigert"; `listens_on`
  hielt das für "nicht prüfbar", der Start hielt dann das andere Programm für den Server und schickte ihm bei der
  Schlüsselprüfung den neuen Schlüssel. Ein beendeter oder verschwundener Prozess lauscht jetzt nirgends, und der Start
  nimmt den nächsten freien Port, wie er es für root schon tat.

## [3.2.0] - 2026-10-30

### Hinzugefügt
- `2026-10-30 07:39 UTC` · `v3.2.0` **Das Speicherbudget von Dittos lokalem Server als Einstellungen, auf jeder Oberfläche** ([Design](docs/DESIGN_DE.md#ditto-die-lokale-laufzeit-und-die-llm-schicht)):
  `local_cache_ram_mib` (der Prompt-Cache im RAM), `local_cache_keep_minutes` (wie lange das Modell geladen bleibt;
  0 = immer), `local_kv_cache` (auto, f16, q8_0, q4_0) und `local_cache_over_cap_ok`, jeweils standardmäßig „auto“,
  also der Wert, der auf diesem Computer gemessen wird. `llm-cli ditto cache` (und `cache show`, `--json`) zeigt die
  gespeicherten Werte, wofür auto hier steht, die weiche und die harte Grenze und die Werte des laufenden Servers;
  `llm-cli ditto cache set NAME WERT [--yes-over-cap]` ändert einen davon. Die GUI hat dasselbe als Gruppe
  **Prompt-Cache** in Ditto > Lokale Modelle... (mit der Wahl des KV-Caches) und in den KI-Einstellungen. Über der
  harten Grenze wird ein Wert für jeden abgelehnt; über der weichen Grenze bekommt die Person eine Warnung („Nein“ als
  Vorgabe), außer bei `local_cache_over_cap_ok`, das nur die Person setzt; ein KI-Client darf die drei Werte über MCP
  nur senken (`update_settings`, auto zählt als Wert dieses Computers, nie 0 Minuten), und `get_settings` zeigt die
  Werte mit ihren automatischen Werten und Grenzen. Mojo nennt einen gespeicherten Wert über der aktuellen weichen
  Grenze. Nach dem Start liest das Framework das `/props` des Servers (auf 127.0.0.1, mit seinem Schlüssel; es weckt
  kein schlafendes Modell) und hält den wirklichen Kontext des Slots fest.
- `2026-10-30 00:19 UTC` · `v3.2.0` **`start_recipe_build` nimmt die Hardware-Probe des Boards** ([Design](docs/DESIGN_DE.md#build-pipeline-und-target-module)):
  Ein KI-Client nennt die Probe (`probe`, eine ID aus `get_hardware_probe`) für einen Rezept-Build, wie er es bei
  `start_build` schon konnte und wie der Builder-Tab und die CLI es tun: Sie wird vor der Frage geprüft (die Probe
  eines anderen Boards wird abgelehnt), und der Build wird genau auf diese Probe abgestimmt. Ohne sie die neueste
  gespeicherte Probe eines Boards des SoC des Rezepts, wie bisher.
- `2026-10-29 23:59 UTC` · `v3.2.0` **Modellvorschläge aus dem Quellenkatalog** (Konsolidierungskette models-data; die Modellliste der Entscheidung, die
  ungenutzten Daten nutzbar zu machen, Punkt 10): Die Abschnitte `models` und `tiny_models` der
  `configs/project_sources.yml` sind durch aktuelle Hugging-Face-Repositorys mit genauen IDs ersetzt, jedes über die
  Hub-API geprüft (ID, Größe der Gewichtsdateien, Lizenz, Gating, Prüfdatum), mit einer empfohlenen Quantisierung; die
  veralteten Einträge aus 2024 und 2025 (TinyLlama 1.1B, Qwen1.5 0.5B, h2o-danube 1.8B, Phi-3-mini) sind entfernt, und
  das eine gated Modell (Llama 3.2 3B) steht in der Liste, wird aber nie vorgeschlagen.
  `orchestrator/Core/doc_sources.py`, der Leser des Katalogs, liefert sie als `model_suggestions()` (kleine Modelle
  zuerst): Die Modell-Liste des Builders bietet sie nach den zuletzt verwendeten Modellen an (das Feld bleibt
  editierbar), das neue `llm-cli models suggestions [--json]` listet sie, und KI-Clients lesen sie als Ressource
  `lcf://models/suggestions`. `scripts/validate_ssot.py` liest `configs/project_sources.yml` (vorher eine
  `project_sources.yml` im aktuellen Ordner) und prüft den Abschnitt: genaue IDs, Größen, Quantisierungstypen, Gating,
  Daten, keine ID doppelt. Der Kopf des Katalogs sagt jetzt, wer ihn liest.
- `2026-10-30 00:05 UTC` · `v3.2.0` **Der Modell-Download eines Builds zeigt einen Prozentwert** (Konsolidierungskette models-data; Entscheidungspunkt
  12): Während ein Build sein Modell von Hugging Face lädt, sagt seine Stufe, wie weit der Download über alle Dateien
  des Snapshots ist, „Fetching model 37 % (1.2 GB of 3.4 GB)“, und sein Prozentwert läuft dabei von 40 bis 50 (vorher
  eine Protokollzeile „Downloading ...“ und ein Prozentwert, der stillstand). Die Bytes kommen aus dem
  Fortschritts-Callback des Hugging-Face-Fetchers über das neue `orchestrator/utils/download.SnapshotProgress`
  (höchstens eine Aktualisierung pro Sekunde, nie eine pro Block); Dateien und `.part`-Dateien, die von einem früheren
  Versuch schon da sind, zählen von Anfang an mit; bei einer Größe, die der Hub nicht nennt, zeigt die Stufe die Bytes
  ohne Prozentwert; nach einem Abbruch wird nichts mehr geschrieben. Der Fortschrittsbalken des Builders,
  `get_build_status` und `llm-cli build start --follow` zeigen ihn; die Follow-Zeile trägt jetzt Stufe und Prozentwert
  des laufenden Builds (`BuildService.live_progress`).
- `2026-10-30 01:02 UTC` · `v3.2.0` **Deine eigenen gecrawlten Seiten gehören von Anfang an zu einem Thema**: Das Deep-Ingest-Fenster fragt nach
  dem Thema der Seiten des Crawls (leer: der Name der Site, etwa `docs.example.com`), und jeder Auszug des Crawls
  trägt es, sodass `search_knowledge(topic=...)`, die Spalte „Thema“ und die Wissensexporte sie darunter finden. Ein
  Crawl, den eine KI gestartet hat (`crawl_docs_site`), nimmt den Namen der Site; sie nennt nie selbst ein Thema.
- `2026-10-30 01:16 UTC` · `v3.2.0` **Ein installiertes Community-Paket deinstallieren**: `llm-cli zoo uninstall PACK_ID --kind
  target|recipe|knowledge`, **Deinstallieren...** im Community Hub und, für eine KI nur als Bitte, über die die Person
  entscheidet, das optionale Tool `remove_pack` (verborgen, bis es freigegeben ist, immer mit Frage, nie als
  dauerhafte Freigabe oder Delegation, nur in den Papierkorb). Alles läuft über die Löschregeln (`Core/deletion.py`):
  zuerst die genaue Liste (der Ordner des Pakets mit seiner Herkunftsangabe, seine Import-Notizen und wie viele Auszüge
  nur dieses Paket hält), „Nein“ als Vorgabe, dann der Papierkorb (`Core/trash.py`) oder endgültig, protokolliert, bevor
  etwas geht (`pack_uninstalled`); Auszüge, die ein anderes Paket oder dein eigener Crawl noch hält, bleiben
  (`CommunityManager.uninstall_plan` / `uninstall`, `RAGManager.holding`). Ein Paket, dessen Seiten in der Wissensbasis
  sind, wird abgelehnt, solange die Wissensbasis aus ist. Ein Paket, das nach seiner Deinstallation aus dem Papierkorb
  zurückgeholt wird, wird beim nächsten Wissensimport erneut importiert (seine Auszüge gingen mit der Deinstallation;
  bis dahin sagt es eine Notiz `<pack>.released`).
- `2026-10-30 01:38 UTC` · `v3.2.0` **Indexeinträge und die Prüfung des Maintainers sagen, wohin ein Wissenspaket gehört**: Ein signierter Indexeintrag
  eines Wissenspakets trägt jetzt das Thema oder Target seines Manifests (`topic`, `target`; geschrieben beim
  Veröffentlichen durch den Maintainer, weggelassen, wenn nicht gesetzt, sodass ältere Einträge ihre Form behalten),
  und `llm-cli zoo show`, **Details...** im Community Hub (**Gehört zu**), das Tool `list_packs` und die Prüfzeile des
  Maintainers (CLI und GUI) nennen es, bevor etwas heruntergeladen wird. Ein Paket muss dorthin gehören, wo sein
  Eintrag es sagt, sonst wird es nicht installiert. Einen Index mit diesen Feldern liest erst 3.2.0 und später.
- `2026-10-30 01:54 UTC` · `v3.2.0` **Packs, die ohne ihr Thema importiert wurden, werden gefunden und nach deinem Ja neu importiert**: Auszüge, die eine
  frühere Version importiert hat, tragen weder den Digest ihres Pakets noch sein Thema oder Target, daher übersehen
  `search_knowledge(topic=...)`, die Spalte Thema oder Target und die Wissensexporte sie. Ist die Wissensbasis offen,
  nennt Mojo Oracle diese Pakete mit ihren Auszügen (`community.knowledge.untagged`;
  `CommunityManager.untagged_imports`, `RAGManager.untagged`), und Mojo Miracle bietet an, sie neu zu importieren
  (`knowledge.reimport`, `CommunityManager.import_again`): Es zeigt zuerst jedes Paket mit Ordner, Seiten und Größe und
  fragt dich („Nein“ ist die Vorgabe), im Terminal oder im Mojo-Fenster; vor dem Import wird ein Snapshot angelegt. Es
  ist die erste Reparatur der Klasse `person_yes` (Urteil `miracle_yes`): Sie läuft nur nach dem eigenen Ja der
  Person, nie für eine KI, für die sie als Sache der Person gilt. Die Tool-Beschreibung von `search_knowledge` sagt,
  was `topic` bis dahin übersieht.
- `2026-10-30 04:20 UTC` · `v3.2.0` **Offline-Builds des Build-Container-Images und seine Übertragung ohne Netz** (offline heißt ohne Internet;
  das eigene Netz darf da sein): Der Offline-Modus baut jetzt das Build-Container-Image eines Targets (das
  Docker-Image mit seiner Werkzeugkette; nicht das Target-Artefakt, Paket oder Bündel, das aufs Board geht), wenn
  jede Quelle, die sein Dockerfile braucht, nach der einen Lokalitätsregel mit deinen Abwahlen auf diesem Computer
  oder in deinem eigenen Netz liegt: seine Basis-Images auf diesem Computer, in einer Registry deines Netzes oder
  hinter einem Registry-Spiegel des Docker-Daemons dort (jeder Spiegel des Daemons wird geprüft); llama.cpp von der
  Repository-Überschreibung in deinem Netz (auf ihre geprüften lokalen Adressen festgelegt) oder aus der geprüften
  lokalen Kopie des festgelegten Commits (dem Quellen-Speicher der lokalen Laufzeit, in den Build-Kontext kopiert);
  apt und pip nur über den apt-Spiegel, den apt-Cache-Proxy oder den pip-Index, die du in deinem Netz einstellst
  (`build_apt_mirror`, `build_apt_proxy`, `build_pip_index`: nur du setzt sie, mit `llm-cli build image sources`
  oder unter Build > Build-Container-Images...; eine KI und MCP `update_settings` werden abgelehnt); jede andere
  Adresse, von der das Dockerfile holt, nach ihrem Host. Ein Plan (`orchestrator/Core/build_image.py`,
  `offline_plan`) dient dem Build, `llm-cli build image plan TARGET` (`--json` nur mit Labels), dem Fenster und dem
  MCP-Status (`get_target_capabilities` mit `check_image`: wie viele Images hier sind, ob ein Offline-Build eines
  bauen könnte, jede Quelle mit ihrem Label, nie eine Adresse oder ein Pfad). Ist eine Quelle nicht lokal, hält der
  Build an, bevor etwas gezogen oder geholt wird, und nennt jede und wie man sie bereitstellt. Ein fertiges Image
  kommt als Datei auf einen anderen Offline-Rechner: `llm-cli build image export TARGET --to DATEI` schreibt
  `docker save` und `DATEI.sha256`; `llm-cli build image import DATEI [--sha256 HEX] [--target T]` prüft die sha256
  und die Labels des Images (sein Target und die Eingaben, die ein Build hier berechnet, sodass ein Image für eine
  andere CPU oder einen anderen llama.cpp-Pin abgelehnt wird), bevor `docker load` oder `podman load` etwas lädt;
  diese Eingaben werden auf einem Build-Kontext berechnet, der genau wie bei einem Build bereitgelegt wird (die
  kopierten Module, Skripte und der Entrypoint des Frameworks), mit dem festgehaltenen Digest des Targets, sodass ein
  Image mit denselben Einstellungen von einem anderen Rechner angenommen wird. Beide folgen der Platzregel und sind Sache der Person (eine KI bekommt `needs_person`). Bekannte Grenze: Ein
  `--add-host`-Eintrag mit einer IPv6-Adresse nutzt die Form `NAME=[ADRESSE]` von buildx, die ein neueres
  docker buildx braucht.
- `2026-10-30 05:33 UTC` · `v3.2.0` **Die Statistik des Builds im Paket-Manifest und im Build-Eintrag**
  (Konsolidierungskette build-flags-time; Entscheidung zu den Zeitgrenzen, Teil Manifest): Das `MANIFEST.json` des
  Pakets (`create_package_manifest` beider Target-Vorlagen) ergänzt nur, was es noch nicht hatte:
  `build.convert_seconds`, `build.quantize_seconds`, `build.input_bytes` und `build.converted_bytes` der Konvertierung,
  und `build.tools` mit der ersten Zeile von `--version` von `python3`, `cmake` und dem Cross-Compiler, den die
  Toolchain-Datei des Build-Plans nennt (eine Zeile mit einem Pfad bleibt draußen). `build_info.json` hält
  `quantize_seconds` fest. `llm-cli build status REQUEST_ID` und Build > Build-Verlauf… zeigen die „Statistik“ eines
  fertigen Builds (`build_history.statistics_text`: Sekunden der Konvertierung, Größe davor und danach, Sekunden der
  Quantisierung). Tests: `tests/test_build_statistics.py`, der Manifest-Test in `tests/test_target_stage.py`.
- `2026-10-30 04:30 UTC` · `v3.2.0` **Abhängigkeiten von CMake-Optionen eines Moduls vor dem Build geholt**
  (Konsolidierungskette build-flags-time; Entscheidung zu den CMake-Flags von Modulen, Nachtrag zu den Abhängigkeiten):
  Was `-DLLAMA_BUILD_BORINGSSL=ON`, `-DLLAMA_BUILD_LIBRESSL=ON` oder `-DGGML_CPU_KLEIDIAI=ON` llama.cpp beim Bauen
  herunterladen ließe, holt das neue `orchestrator/runtime/build/deps.py` vor dem Build: außerhalb der Sandbox und nie
  im Offline-Modus, festgelegt, wie das festgelegte llama.cpp es angibt (BoringSSL-Tag `0.20260929.0` per Git, LibreSSL
  4.3.2 und KleidiAI v1.24.0 als Archive, KleidiAI auch gegen seine angegebene MD5), die sha256 des Baums beim ersten
  Holen festgehalten und bei jeder späteren Nutzung und jedem späteren Holen geprüft (eine Quelle, die sich unter
  demselben Pin geändert hat, wird abgelehnt), schreibgeschützt in einem Abhängigkeits-Cache unter dem Cache-Ordner des
  Frameworks abgelegt (ein Holen nimmt eine Reservierung im ReservationLedger) und nur lesend in den Build-Container
  eingehängt (`LLMCF_DEPS`). Der Cross-Build beider Target-Vorlagen lässt `FETCHCONTENT_SOURCE_DIR_<NAME>` auf die
  eingehängte Kopie zeigen und behält `FETCHCONTENT_FULLY_DISCONNECTED=ON`; KleidiAI wird nicht mehr auf OFF gezwungen,
  sobald es eingehängt ist. Der Modul-Generator und die Ordnerprüfung erlauben diese drei Optionen; der Build-Plan nennt
  Quelle, Pin und Größe jeder Abhängigkeit als Fakten der Frage (ein von einer KI gestarteter Build zeigt der Person den
  Download), und im Offline-Modus stoppt eine, die nicht im Cache ist, den Build in klaren Worten. Neu: `llm-cli build
  deps list|fetch|delete` und Build > Build-Abhängigkeiten… (Löschen über die Liste von `Core/deletion.py`, neue
  Löschart `build_dependency`, Papierkorb oder endgültig). Tests: `tests/test_build_deps.py` (ein lokales Git-Repository
  und ein lokaler HTTP-Server, MD5- und sha256-Abweichung, offline mit und ohne Cache, die nur lesende Einbindung,
  `FULLY_DISCONNECTED` im Cross-Build beider Vorlagen).
- `2026-10-30 04:15 UTC` · `v3.2.0` **Die Person entscheidet über CMake-Optionen eines Moduls außerhalb der Allowlist**
  (Konsolidierungskette build-flags-time; Entscheidung zu den CMake-Flags von Modulen): Bevor ein Modul mit einer
  gültigen CMake-Option außerhalb der Allowlist (`-G Ninja`, `--trace`, ...) gebaut wird, zeigen der Builder (eine Frage
  mit „Diese Optionen erlauben“, „Die Standard-Flags nehmen“ (die Vorgabe) und einem Häkchen zum Merken) und `llm-cli
  build start` (eine Abfrage im Terminal; ohne Terminal `--module-flags allow|standard` und `--remember-flags`), was
  jede Option tut, und eine Empfehlung für das Modell und die Quantisierung, die gebaut werden, aus dem Rezept-Plan des
  Targets für diese Hardware (`Core/module_flags.py` FlagQuestion). `BuildService.start_build(flag_decision=,
  remember_flags=, flag_channel=)` trägt die Antwort über den Orchestrator (`BuildRequest.flag_decision`,
  `BuildConfiguration.module_flags`) in den Build-Container (`LLMCF_ALLOWED_FLAGS`, `LLMCF_FLAG_DECISION=standard`), wo
  die letzte Prüfung des Pakets die erlaubten Optionen behält oder die anderen weglässt. Eine gemerkte Entscheidung
  liegt je Modulversion und Flags im Speicher der Build-Bestätigungen der Person (`Core/confirmed_builds.py`, neue Art
  `module_flags`; nur die eigenen Kanäle der Person schreiben sie). Nur die Person: Ein KI-Aufrufer kann keine
  Entscheidung übergeben (`permission_denied`), und sein Build ohne gemerkte Entscheidung stoppt im Build-Plan und beim
  Start mit `needs_person` (neuer Blocker `module_flags_undecided`, Schritt `build.decide_flags`;
  `DELEGATION_RULES_VERSION` 5, frühere Delegationen werden also neu erteilt). Tests:
  `tests/test_module_flag_decision.py`.
- `2026-10-30 05:30 UTC` · `v3.2.0` **Token- und Cache-Messung in der Ditto-Evaluation**: Die Fallgruppe `tokens` (`llm-cli ditto eval --kind tokens`, Ditto > Bewertung...) führt Gespräche über mehrere Runden nur mit Beispieldaten (Dokumentationsadressen, Namen unter `example.com`) auf Dittos echtem Prompt und seinen Tools und hält je Runde die eigenen Eingabe-, Ausgabe-, Cache-Lese- und Cache-Schreib-Tokens des Anbieters aus seiner Usage-Antwort fest (nie geschätzt) und je Gespräch den Anteil aus dem Cache (Berichtsteil `tokens`, die Tabelle **Tokens** in der CLI und im Fenster). Mit Claude fragt jeder Aufruf eines `tokens`-Falls nach der Cache-Diagnose (`diagnostics.previous_message_id`, nur in der Evaluation) und hält den Grund eines Cache-Fehlschlags je Runde fest. Zwei Fälle, die heute scheitern, sind mit `expected_fail` markiert (die Nachfrage zur letzten Antwort nach der Verdichtung; 20 Runden auf einem lokalen Fenster mit 4096 Tokens, das nur auf einem verwalteten lokalen Modell läuft): Sie zählen nicht in den Bestehensquoten, und ein Bestehen wird als unerwartetes Bestehen gemeldet. `--pause-minutes N` (im Fenster **Pause zwischen den Runden**) wartet zwischen den Runden, um Cache-Lebensdauern zu vergleichen; ohne Angabe keine Pause, in CI abgelehnt. Die Fälle laufen nur, wenn sie gewählt sind (`--kind tokens` oder `--case`), nie von selbst. `scripts/measure_cache_ram.py` (nur für die Entwicklung) lässt sie auf einer lokalen Stufe laufen und gibt den höchsten RSS-Wert des llama-server, den dieser Lauf gestartet hat, und sein `--cache-ram` aus, nur Zahlen.
- `2026-10-30 05:30 UTC` · `v3.2.0` **Der bezahlte OpenAI-Test (`openai_paid`)**: `llm-cli ditto eval --kind openai_paid --provider openai --i-pay` (an einem Terminal, nach einer weiteren Frage mit „Nein“ als Vorgabe, die höchstens 6 Anfragen und ihre Eingabe-Tokens nennt) oder Ditto > Bewertung... nach derselben Bestätigung schickt zwei gleiche lange Anfragen mit `prompt_cache_options.ttl` „12h“ (über `extra_body`; eine Ablehnung mit HTTP 400 wird als abgelehnt festgehalten, und das Paar geht noch einmal ohne sie hinaus) und vergleicht OpenAIs eigene Zählung (`responses.input_tokens.count`, die bereinigte Anfrage über denselben SDK-Client: `LLMClient.count_input_tokens`) mit der Usage des echten Aufrufs. Er läuft nie von selbst, nie in CI, nie im Offline-Modus, nie mit einem anderen Anbieter (ein Ausfall bei OpenAI beendet die Prüfung; die Ausweichkette `ai_fallback_chain` wird nicht benutzt, wie bei jeder Messung: `LLMClient.chat(fallback=False)`), und kein MCP- oder Ditto-Tool erreicht die Evaluation; der Key kommt aus deinem eigenen Secrets-Speicher. Das Ergebnis ist `openai_cache_check.json` in `evals/` des Zustandsordners des Benutzers, nur Wahrheitswerte und Token-Zahlen (kein Prompt-Text, kein Key).

### Geändert
- `2026-10-30 07:39 UTC` · `v3.2.0` **Ein Speicherbudget für Dittos lokalen Server** ([Design](docs/DESIGN_DE.md#ditto-die-lokale-laufzeit-und-die-llm-schicht)):
  der Speicher des Servers wird einmal aus der gemessenen Hardware geplant (`runtime/hardware.py local_budget`), und
  der Kontext wird in dem berechnet, was übrig ist, so wird nichts doppelt oder gar nicht gezählt. Der KV-Cache folgt
  derselben automatischen Regel wie auf Boards (`q8_0`, wenn neben dem Modell weniger als 2 GiB RAM übrig sind, sonst
  `f16`; `f16`, wenn eine eigene GPU das Modell und seinen KV-Cache hält), mit Flash Attention auf auto für einen quantisierten Cache; der Server bekommt einen Slot (`-np 1`), damit
  Dittos Unterhaltung den ganzen Kontext hat. Der Prompt-Cache (`--cache-ram`) behält die Regel aus 3.1.0 (ein Achtel
  des RAMs, 256 bis 8192 MiB), nimmt aber nie mehr als die Hälfte des freien RAMs, der neben dem Modell, seinem
  Mindestkontext und 1 GiB Abstand für das System übrig ist, und ist unter 64 MiB aus: er wird auf Computern mit wenig
  freiem RAM kleiner, zum Beispiel etwa 370 MiB statt 512 MiB auf einem Computer mit 4 GiB ohne GPU und aus statt
  256 MiB auf einem boardartigen Computer mit 2 GiB; Computer mit 16 GiB oder mehr behalten ihren Wert. Die drei
  getrennten Speicherabstände der Kontextregel sind ein benannter Abstand, der native und der Docker-Starter nehmen
  ihre Optionen aus einer Funktion, und eine geänderte Einstellung startet einen laufenden Server einmal neu
  (dieselben Einstellungen nie).
- `2026-10-29 23:31 UTC` · `v3.2.0` **Eine Install-Regel für die ganze RHEL-Familie** ([Design](docs/DESIGN_DE.md#installer-plattformen-und-abhängigkeiten)):
  Fedora, RHEL und CentOS Stream bekommen jetzt die Regel von Rocky Linux, AlmaLinux und Oracle Linux. `install.sh`
  installiert Docker CE aus Dockers Repository für das System, dessen Schlüssel gegen den veröffentlichten
  Fingerabdruck geprüft, über denselben Probelauf von dnf (`dnf install --assumeno --allowerasing`, der nichts
  verändert und die einzige Stelle ist, an der `--allowerasing` ohne ein Ja steht): Würde dnf ein Paket der
  Distribution entfernen oder ersetzen (`runc`, `podman`, `buildah`, `containers-common`, ..., auch ein Ersatz über
  die obsoletes eines Pakets), kommt zuerst die genaue Liste, und nur ein Ja installiert; ein Nein, kein Terminal für
  die Antwort, ein nicht erreichbares Repository, ein Schlüssel, der nicht passt, oder kein Paket für die Version
  heißt der Ersatzweg Podman (`podman-docker` aus den eigenen Quellen der Distribution, der rootless Socket der
  Person, `DOCKER_HOST` von llmcf gesetzt), mit dem Grund. Vorher liefen diese drei Systeme `dnf install -y` ohne
  Probelauf und hielten bei einem Konflikt an. `./install.sh --dry-run` nennt den Weg und den Grund, und ein zweiter
  Lauf, bei dem `docker` Podman ist, sagt, wie man zu Docker CE wechselt. Unter SLES fragt der Installer jetzt,
  bevor er SUSEs Containers Module mit `SUSEConnect` einschaltet, wie beim Python 3 Module (ein Nein oder ein nicht
  registriertes System hält mit dem Schritt an, den du tun kannst; der Registrierungsstatus wird gelesen, nie
  gezeigt; der Probelauf nennt den Schritt). Amazon Linux und die übrigen Systeme, die auf Fedora aufbauen, behalten
  das Paket der Distribution.
- `2026-10-29 23:40 UTC` · `v3.2.0` **Nacharbeiten am Mojo-Kreis: Die Notiz des offenen Oracle-Laufs verfällt, jeder Miracle-Lauf der
  Person schließt sie** ([Design](docs/DESIGN_DE.md#mojo-der-gesundheitscheck)): Die Notiz eines offenen Laufs von
  Mojo Oracle verfällt nach einer Stunde (eine ältere Notiz, eine mit einer Zeit in der Zukunft oder einer, die sich
  nicht lesen lässt, oder eine Datei, die keine Notiz ist, zählt als nicht offen und wird entfernt), damit eine alte
  Notiz nicht Tage später die Kristallkugel bringt. `llmcf mojo --miracle --json`, `llm-cli doctor --fix` (mit oder
  ohne `--json`) und ein Lauf von Mojo Miracle in der GUI schließen die Notiz jetzt auch, ohne Logo; die GUI tut es
  über Core (`Mojo.miracle(closes_circle=True)`), und ein Lauf einer KI (`run_mojo_miracle`) lässt sie weiter stehen.
  Die Funktionen der Notiz liegen jetzt in `orchestrator/Core/mojo/oracle_note.py` (weiter aus `banner.py`
  importierbar) und werfen bei keinem kaputten Zustandsordner (ein Ordner an Stelle der Datei, kaputtes JSON, kein
  Wörterbuch, ein schreibgeschützter Ordner, jeder andere Fehler); protokolliert wird nur die Art des Fehlers.
- `2026-10-30 00:30 UTC` · `v3.2.0` **Die öffentlichen Dokumente nennen Entscheidungen nach dem, was sie entscheiden** ([Design](docs/DESIGN_DE.md#bausteine-und-entscheidungen)):
  Changelog, Design, Roadmap, der Leitfaden für Beiträge und der Leitfaden für Modulentwickler verweisen nicht mehr
  auf das Arbeitsprotokoll des Maintainers oder seine Rundennummern; eine Entscheidung wird nach ihrem Inhalt oder
  ihrer Zeile im Design genannt, die History-Zeile einer ersetzten Entscheidung nach ihrem Datum.
  `tests/test_docs.py` prüft das in jeder Markdown-Datei, und die zwei Meldungen, die noch eine Runde nannten (ein
  Mojo-Befund zu losen Wissensdateien und ein Fehler beim Registrieren eines Tools), sagen nur die Regel.
- `2026-10-30 00:33 UTC` · `v3.2.0` **„Wie es weitergeht“ in der README fasst die Roadmap von 3.2.0 zusammen** ([Roadmap](docs/ROADMAP_DE.md)):
  eine kurze Liste der Version in Arbeit (übernommene Punkte, Dittos Kontext, das Board-Bündel, Laufzeit auf dem
  Gerät und mehr Hardware, Entschiedenes, das auf seine Reihe wartet) und dessen, was danach kommt, mit Verweis auf
  die vollständige Roadmap.
- `2026-10-29 23:54 UTC` · `v3.2.0` **Die Optimierungsprofile und Benchmark-Zeilen der `target.yml` sind korrigiert und werden genutzt**
  (Konsolidierungskette models-data; die Entscheidung, die ungenutzten Daten nutzbar zu machen, Punkt 10): Jedes Board
  des Rockchip-Targets hat ein Optimierungsprofil (Schema `OptimizationProfile` in `orchestrator/schemas/targets.py`,
  gelesen vom neuen `orchestrator/Core/board_profiles.py`), dessen Quellseite das ist, was das Build-Rezept für einen
  Cross-Build seines SoC plant: `GGML_NATIVE` OFF, `GGML_CPU_ARM_ARCH` und `-march=armv8.2-a+dotprod+fp16` für RK3566,
  RK3568 und RK3588, `armv8-a` für den RK3576 (Cortex-A72 und A53); die alten Werte waren für aarch64 falsch
  (`-mfpu=neon-fp-armv8` ist eine AArch32-Option, `-DGGML_NATIVE=ON` nimmt die CPU des Build-Rechners). Das Rezept
  bleibt der eine Planer: `llm-cli targets validate` (und ein Test für jedes mitgelieferte Board) plant den Build aus
  einer Referenz-Probe des SoC und nennt jeden abweichenden Wert, und lehnt `-mfpu`, `GGML_NATIVE` ON, `native`-Flags
  und Download-Optionen ab. Die Zielseite (empfohlene Quantisierungen, Speicherprofil, Optimierungsstufe) speist den
  Build: Der Builder listet die empfohlenen Quantisierungen zuerst und stellt **Optimization** auf die Stufe des
  Profils, bis die Person selbst eine wählt (ein Board ohne Profil auf balanced, wie die CLI); `llm-cli build start
  --optimization` und
  `start_build`/`check_build_request` nehmen ohne Angabe die Stufe des Profils (sonst balanced; vorher immer balanced).
  Jede Benchmark-Zeile nennt jetzt ihre Quelle (`measured`, von llmcf auf einem Board gemessen, mit seinem Namen und dem
  Datum, `published` mit Adresse und Datum, oder `unmeasured`); die mitgelieferten Zeilen sind Schätzungen aus Version
  1.x und werden als ungemessen gezeigt; ein Board-Test-Eintrag wird zu einer gemessenen Zeile (`gen_ts`,
  `prompt_ts`). Neu: `llm-cli targets boards TARGET` und **Build > Targets… > Boards…** zeigen das Profil jedes Boards
  und die gekennzeichneten Zeilen, eine Zeile unter der Board-Liste des Builders zeigt sie auch, und `list_targets` und
  `get_target_capabilities` liefern `board_profiles` und `benchmarks` (mit `source_label`). Der Modulgenerator schreibt
  je Board ein Profil, geplant aus der Probe des Boards. Die Beispielprofile der Vorlage sind durch einen leeren Block
  mit beschriebenem Schema ersetzt. Eine `target.yml` einer früheren Version (ein Community-Pack, ein Target eines
  früheren Modul-Assistenten) besteht `llm-cli targets validate` weiter: Ihre Profile im alten Format (`cmake_flags`)
  und Benchmarks als Zuordnung werden nie gelesen, keiner ihrer Werte wird verwendet oder gezeigt. Eine
  `published`-Quelle muss eine einfache https-Adresse sein (ohne Zugangsdaten, ohne Text).
- `2026-10-30 01:26 UTC` · `v3.2.0` **Ein verlinkter Wissensordner wird übergangen, und das wird gesagt**: Ein symbolischer Link als
  `community/knowledge` oder in dessen ersten zwei Ebenen wurde still ausgelassen, sodass die Pakete dahinter zu
  fehlen schienen. Sie werden weiter übergangen (das Framework folgt nie einem Link aus seinen eigenen Ordnern
  heraus: Was installiert und geprüft ist, muss dort bleiben, wo es geprüft wurde), und jetzt nennen die Paketliste
  (`llm-cli zoo list`, der Community Hub) und Mojo Oracle (`community.knowledge.links`) jeden Link, sagen warum und
  dass der Ordner stattdessen dorthin verschoben werden soll (`CommunityManager.ignored_links` / `links_note`).
- `2026-10-30 01:33 UTC` · `v3.2.0` **Ein wiederholtes Tool-Ergebnis geht als Verweis an das Modell** (Konsolidierungskette
  ctx-slim; Entscheidung: kleinere Tool-Ergebnisse): In Dittos Tool-Schleife (`orchestrator/llm/tool_loop.py`,
  `ResultIndex`) wird ein Aufruf, dessen Ergebnis Byte für Byte dem eines früheren Aufrufs desselben Tools mit
  denselben Argumenten gleicht (derselbe sha256; die Reihenfolge der Argumente und die zufällige ID eines Blocks
  nicht vertrauenswürdiger Daten zählen nicht), mit „same result as tool call #<id>“ beantwortet, solange das
  frühere Ergebnis noch in der Anfrage steht. Nur Ergebnisse ohne Fehler zählen, jeder Aufruf läuft trotzdem, alte
  Turns werden nie umgeschrieben, und auf ein Ergebnis, das nicht mehr in der Anfrage steht (ein langes Gespräch,
  zusammengefasst und weitergeführt), wird nie verwiesen. Die Testvektoren stehen in
  `tests/fixtures/context_rules/duplicate_result.json`. Damit ist der Roadmap-Punkt „Kleinere Tool-Ergebnisse und
  sauberere Logs“ erledigt.
- `2026-10-30 01:29 UTC` · `v3.2.0` **Jedes Log, das ein Modell liest, wird gereinigt, geschwärzt und erst dann gekürzt, und
  die Zusammenfassung des Gesprächs hält Fakten genau** (Konsolidierungskette ctx-slim): Die Self-Healing-Analyse,
  der MCP-Prompt `diagnose_build_failure` (beide über `healing_parts` in `orchestrator/llm/task_prompts.py`, neu
  `log_for_ai`) und das Tool `read_build_log` (`BuildService.log_tail`) lesen ein Build-Log in einer Reihenfolge:
  zuerst `clean_log`, dann das Schwärzen (Secrets geschwärzt; der Home-Ordner dieses Computers als `~` im
  Self-Healing-Prompt, die Ordner des Frameworks über ihr Label in `read_build_log` wie bisher), dann das Kürzen
  (die letzten 6.000 Zeichen für den Self-Healing-Prompt; das Schwärzen hat dort keine eigene Grenze, denn es kann
  den Text verlängern, und eine Grenze schnitte den Fehler an seinem Ende ab). Vorher schickte der Self-Healing-Prompt die rohen letzten
  6.000 Zeichen (mit Farbcodes, neu gezeichnetem Fortschritt, einem Pfad dieses Computers und einem Secret), so
  konnten ein paar tausend wiederholte Zeilen den Fehler daraus verdrängen. `read_build_log` behält die rohen
  Zeilennummern (`first_line`, `before_line`): Eine zusammengefasste Zeile zählt als die Zeilen, für die sie steht,
  und eine zusammengefasste Folge erscheint an der Grenze von 48.000 Zeichen ganz oder gar nicht, so beginnt die
  nächste Seite noch mit ihr.
  Die eigene Log-Ansicht der Person (das Live-Log des Builders) bleibt roh. Die Suche in der Wissensbasis bei einer
  Self-Healing-Aufgabe liest die letzten drei gereinigten Zeilen. Der Systemtext von Dittos Gesprächszusammenfassung
  ist nach `task_prompts.py` umgezogen (`SUMMARY_SYSTEM`, eine Quelle; der alte Name in `Core/ditto_manager.py` ist
  dasselbe Objekt) und sagt jetzt: „Copy ids, numbers, version strings, labels and error messages exactly. Do not
  invent paths.“
- `2026-10-30 01:23 UTC` · `v3.2.0` **Tool-Ergebnisse gehen als kompaktes JSON an das Modell, und ein Log-Reiniger**
  (Konsolidierungskette ctx-slim; Entscheidung: kleinere Tool-Ergebnisse und sauberere Logs für jedes Modell): Die
  Ausgabe eines Tools (ein pydantic-Modell oder ein dict) erreicht das Modell als `json_dumps` aus
  `orchestrator/llm/types.py`: sortierte Schlüssel, keine Leerzeichen nach `,` und `:`, Text außerhalb von ASCII so,
  wie er ist; jedes Steuerzeichen bleibt maskiert (C0 wie JSON es tut, DEL und C1 auch, die `ensure_ascii=False`
  allein durchließe, und ein einzelnes Surrogat, ein Dateiname, der kein UTF-8 ist, mit dem sich die Anfrage nicht
  kodieren ließe). Vorher ging eine pydantic-Ausgabe als `model_dump_json` in Feldreihenfolge und ein dict mit
  Leerzeichen hinter den Trennern. `json_dumps` ist dorthin aus `orchestrator/llm/providers/base.py` umgezogen, das
  es importiert (der alte Import geht weiter); seine Ausgabe für die Argumente von Tool-Aufrufen bleibt gleich. Nur
  neue Tool-Ergebnisse ändern sich: Ein gespeicherter Turn behält die Bytes, mit denen er gesendet wurde, so hält
  der Präfix des Prompt-Caches eines gespeicherten Gesprächs. Das neue `orchestrator/utils/logtext.py` ist der eine
  Log-Reiniger, `clean_log`, mit fünf Regeln in dieser Reihenfolge: Escape-Sequenzen des Terminals entfernt (CSI und
  OSC, `ANSI_RE`; eine Sequenz reicht nie über einen Zeilenumbruch, und ein einzelnes ESC fällt allein weg, damit
  sich kein Text dahinter versteckt), nur der Text nach dem letzten Wagenrücklauf einer Zeile behalten (ein
  Windows-Zeilenende ist kein Neuzeichnen), eine Folge gleicher Zeilen zur Zeile plus „(repeated N times)“
  zusammengefasst, eine Folge von drei oder mehr Zeilen, die sich nur in ihren Zahlen unterscheiden, zur ersten Zeile,
  einer Zeile mit der Anzahl und der letzten Zeile zusammengefasst, und eine Zeile, die ein Problem meldet, nie
  angefasst (error, warning, fatal, failed, Traceback und die anderen Wörter, mit denen Tools es sagen: fail,
  exception, panic, abort, denied, cannot, unable, undefined, not found, no such, segmentation fault, killed, `ERR!`
  von npm, `E:` von apt; ein Linker nennt jedes fehlende Symbol in einer eigenen Zeile, und Symbole, die sich nur in
  Ziffern unterscheiden, verlören sonst die mittleren); zweimal angewandt ändert er nichts mehr. hadolints eigenes Escape-Muster ist
  jetzt dieses (`utils/hadolint.py` importiert `ANSI_RE`). Die Testvektoren sind JSON-Dateien in
  `tests/fixtures/context_rules/` (`clean_log.json`, `compact_json.json`), damit das Board-Gateway seine eigenen
  Regeln an denselben Fällen prüfen kann.
- `2026-10-30 04:20 UTC` · `v3.2.0` **Die Target-Dockerfiles nehmen Quellen im eigenen Netz an, und ein Offline-Build hält nicht mehr an, wenn
  jede Quelle lokal ist** (vorher baute der Offline-Modus das Build-Container-Image nie):
  `targets/Rockchip/dockerfile`, `targets/_template/Dockerfile` und `Dockerfile.gpu` nehmen `APT_MIRROR` und
  `APT_PROXY` in jeder Stufe an, die apt ausführt (die Quellen werden auf den Spiegel umgeschrieben, der Proxy kommt in
  die Konfiguration von apt), `PIP_INDEX_URL` und `PIP_TRUSTED_HOST` in der Builder-Stufe (mit einem pip-Index
  entfällt das eigene `--extra-index-url` der Requirements) und `LLAMA_CPP_SOURCE=context` mit `COPY sources/` für
  die lokale llama.cpp-Kopie, die wie ein Abruf an ihrem Commit geprüft wird; Rockchips PyTorch-Index und der Ort
  des RKLLM-Wheels wurden die Build-Argumente `TORCH_PIP_URL` und `RKLLM_PIP_URL` (ein ARG namens `..._PIP_URL` ist
  ein pip-Ort, den der Index ersetzt; das Wheel aus einem Index wird gegen dieselbe sha256 geprüft). Online ändert
  sich nichts: Keines dieser Argumente wird übergeben. Die Argumente, die nur sagen, woher Quellen kommen, sind keine
  Eingaben des Images (sein Label `org.llm-framework.inputs`), sodass ein online gebautes Image offline genutzt wird
  und umgekehrt; weil sich die Dockerfiles geändert haben, baut der erste Build jedes Targets nach diesem Update ein
  neues Image. Der Build-Kontext hat immer einen leeren Ordner `sources/`. Ein Helfer für `docker save`
  (`utils/docker_engine.save_image`) dient jetzt dem Paket-Export des Deployment-Managers, dem Archiv des
  Security-Scans und dem Image-Export; `BuildEngine.image_labels` ist die eine Berechnung der Build-Argumente und
  Labels eines Images.
  Ein Offline-Build prüft jede Quelle so, wie der Build sie nutzt: Ein llama.cpp-Repository-Override, den der
  Image-Build nicht annimmt (nur https ohne Zugangsdaten; etwa ein http-Spiegel), ist nicht lokal, denn das Image holte
  llama.cpp dann von GitHub; Adressen jedes Schemas (git, ssh, die scp-artige Form) zählen, und ein Paketmanager außer
  apt und pip (apk, dnf, npm und ähnliche) wird als nicht lokal genannt. Ein Docker-Hub-Basis-Image, das über einen
  Registry-Spiegel des Docker-Daemons kommt, wird vor dem Build von der eigenen Adresse des Spiegels geholt, denn die
  Spiegel-Einstellung des Daemons fällt auf Docker Hub zurück, wenn der Spiegel versagt; ein Spiegel, der es nicht
  liefert, hält den Build an. Ein Offline-Build läuft nie auf einem buildx-Builder außerhalb des Docker-Daemons
  (Treiber docker-container, remote, kubernetes), der jedes Basis-Image selbst holen würde; der Daemon baut es mit
  seinem eigenen Builder. Ein Import hasht, prüft und lädt eine einzige offene Datei und lehnt ein Archiv ab, das das
  Image anders als `llm-framework/<target>:...` benennen würde (mit dem Namen eines Basis-Images oder eines anderen
  Targets) oder dessen OCI-`index.json` ein anderes Image nennt als seine `manifest.json`.
- `2026-10-30 05:19 UTC` · `v3.2.0` **Keine harte Zeitgrenze für einen Build-Schritt** (Konsolidierungskette
  build-flags-time; Entscheidung zu den Zeitgrenzen): Ein Schritt dauert so lange, wie er dauert. Das neue
  `orchestrator/utils/step_limits.py` (StepLimits, StepClock, StepTimedOut, ein TimeoutError) ist die eine Regel für
  die Stufen-Container des Builds (`BuildEngine._run_container` wartet jetzt in kurzen Runden) und die Schritte
  configure und build des Laufzeit-Builds (`runtime/build/executor.py`, `default_process_runner` und
  `DockerEngine.run`; eine einfache Sekundenzahl bleibt eine einfache Grenze): Die Einstellung `build_timeout`
  (Deprecate-and-delegate: Ihre Bedeutung wechselt von einer harten Grenze zu einer weichen Obergrenze) stoppt einen
  von einer KI gestarteten Build (der Owner der Anfrage, jetzt in `BuildConfiguration.owner`) und wird für ihn nie
  verlängert; ein Build, den die Person gestartet hat, läuft mit einer Warnung darüber hinaus, dass Abbrechen ihn
  stoppt. Die neue Einstellung `build_idle_timeout` (Vorgabe 1800 s) stoppt einen Schritt, der so lange nichts
  ausgibt, für alle. Eine KI darf beide nur senken (`TIGHTEN_ONLY`; `build_timeout` ist für eine KI nicht mehr nur
  lesbar); beide stehen in den Einstellungen, die `config show` der CLI und Datei > Einstellungen… zeigen. Schutz vor
  Schleifen: Der Stage-Runner (`build.sh` beider Targets) zählt die Starts einer Stufe mit denselben Eingaben, die von
  außen angehalten wurden, und startet sie kein viertes Mal (`STAGE_RESTART_LIMIT`, Exit-Code 75); der Funktionstest
  (`model_check.py` beider Targets) liest die Ausgabe des Modells mit, stoppt ein Modell, das sich wiederholt
  (`stopped`, kein Fehler) und nimmt `FUNCTIONAL_TEST_SECONDS` als die Zeit, die er nichts ausgeben darf (`timed out`,
  kein Fehler), nie als harte Grenze (die Warnung der Paket-Stufe nennt sie so). Die llama.cpp-Laufzeit-Builds, die eine KI startet (die Tools
  `build_local_runtime` und `deploy_device_runtime`), geben das an ihren Executor weiter (`LocalLLMRuntime.install`,
  `steps.build_runtime`, `service.ensure_build` und `service.deploy` nehmen `ai_started`), also stoppt sie ihre weiche
  Obergrenze ebenso. Tests: `tests/test_step_limits.py`, die Warte-Tests in
  `tests/test_review_build_engine.py` (ein von einer KI gestarteter Build stoppt, der einer Person läuft weiter, die
  Grenze für Stillstand), die Schleifen-Tests in `tests/test_build_stages.py` und `tests/test_convert_stage.py`.
- `2026-10-30 03:55 UTC` · `v3.2.0` **Ein Urteil über die CMake-Flags eines Moduls: eine Allowlist, Ablehnungen und die
  Entscheidung der Person** (Konsolidierungskette build-flags-time; Entscheidung zu den CMake-Flags von Modulen):
  `recipe.cmake_flag_verdicts` (`orchestrator/runtime/build/recipe.py`) beurteilt jedes Wort der CMake-Flags eines
  Moduls: `-DNAME=VALUE` (auch `-D NAME=VALUE` und `-DNAME:TYPE=VALUE`) und CMakes eigene `-W`-Wörter sind erlaubt; was
  Code oder eine andere Toolchain lädt (ein Project-Include, `CMAKE_TOOLCHAIN_FILE`, `CMAKE_MODULE_PATH`,
  `CMAKE_USER_MAKE_RULES_OVERRIDE*`, `-C`, `-P`, `--preset`, `--toolchain`), eine Variable, die ein anderes Programm
  ausführt (ein Compiler- oder Linker-Launcher, ein Code-Prüfer, `CMAKE_CROSSCOMPILING_EMULATOR`,
  `CMAKE_MAKE_PROGRAM`), Quell- und Build-Ordner (`-S`, `-B`), die
  `FETCHCONTENT_*`-Variablen, die nur llmcfs Abhängigkeits-Cache setzt, ein `CMAKE_PREFIX_PATH` außerhalb des
  Build-Containers, eine Download-Option und alles, was keine CMake-Option ist, wird mit Grund abgelehnt; eine gültige
  CMake-Option außerhalb der Allowlist (`-G`, `-U`, `--log-level`, `--trace` und die übrigen Schalter von
  `DECISION_SWITCHES`) bekommt das Urteil "decision" mit dem, was sie tut, und die Person entscheidet. Der
  Modul-Generator (`module_generator.cmake_flag_problems`, von `validate_module_data` genutzt), die Ordnerprüfung
  (`validate_target_folder`, jetzt auch für `CMAKE_OPTIONS` von `config_module.sh` und `LLAMA_CMAKE_ARGS` eines
  Dockerfiles) und die letzte Prüfung des Board-Pakets im Build-Container (`module_flag_verdicts` und
  `module_flag_problem` von `targets/*/modules/target_module.sh`) urteilen gleich: `tests/test_module_flags.py` lässt
  das Python- und das Shell-Urteil über eine gemeinsame Liste laufen (`tests/data/cmake_flag_vectors.json`), in den drei
  Kontexten Modul, Paket und eigener cmake-Aufruf eines Moduls. Ein Wort, das die Shell erweitert (`$X`), bleibt eine
  dokumentierte Grenze der Ordnerprüfung; das cmake von build.sh und die Paketprüfung sehen die erweiterten Wörter.
  Bewusst geändert: `-S` und `-B` in den Flags eines Moduls stoppen jetzt das Paket (`tests/test_target_stage.py`, Fall
  "fine").

### Behoben
- `2026-10-29 23:36 UTC` · `v3.2.0` **Nacharbeiten an der Container-Engine: ein `DOCKER_HOST` aus Podman-Zeiten, `/dev/dri` unter rootless
  Podman, rootless Docker** ([Design](docs/DESIGN_DE.md#installer-plattformen-und-abhängigkeiten)): Ein `DOCKER_HOST`,
  der noch auf einen Podman-Socket zeigt, während ein Docker-Dienst läuft, gilt weiter, aber `llm-cli mojo` (und
  `llm-cli doctor`) warnt jetzt in klaren Worten mit dem Ausweg (`docker.host_stale`,
  `utils/docker_engine.stale_podman_host`, kein Pfad im Text). Unter rootless Podman bekommt ein Container mit
  `/dev/dri` (Weitergabe einer AMD- oder Intel-GPU) Podmans `--group-add keep-groups` statt der render-gid des
  Rechners, die ein rootless User-Namespace nicht abbildet, und behält `keep-id`. Unter rootless Docker (`docker info`
  nennt `name=rootless`) laufen die Container des Frameworks, die als uid der Person liefen, als `0:0`, das ist
  draußen die Person; vorher liefen sie als Sub-uid, die die Ordner der Person nicht beschreiben konnte. Alles über
  den einen Helfer `create_container`.
- `2026-10-29 23:43 UTC` · `v3.2.0` **Der Revisionsanker einer signierten Datei sinkt nie, und Build-Einträge erscheinen ohne
  Steuerzeichen** ([Design](docs/DESIGN_DE.md#secrets-anmeldung-und-konten)): `tools/signing.RevisionAnchor.adopt`
  ließ ein Fenster offen: Ersetzte ein anderer Prozess die Datei zwischen dem letzten Blick dieses Prozesses und
  seinem Schreiben in den Schlüsselbund, und war das Schreiben des anderen zuerst fertig, senkte die danach
  geschriebene ältere Revision den Anker. Jeder Prozess vergleicht und schreibt den Anker jetzt unter einer Sperre je
  Datei (`<Datei>.anchor.lock` daneben), liest zuerst den gespeicherten Wert und behält den höheren, in `adopt` und in
  `saved` (Regressionstest mit einem verschränkten Doppel). `llm-cli build status` gibt die Werte
  und Fehler einer Anfrage und eines Build-Eintrags durch den einen Filter der CLI für gesteuerten Text aus
  (`_printable`), damit Steuer- und Bidi-Zeichen aus einem Build-Log nicht mehr das Terminal erreichen.
- `2026-10-29 23:56 UTC` · `v3.2.0` **Nacharbeiten am Offline-Modus: das Tailnet so, wie dieser Knoten es nutzt, die GUI vor der
  VPN-Prüfung, die Anmeldeprüfung, ein Crawl beim Ausschalten des Offline-Modus**
  ([Design](docs/DESIGN_DE.md#offline-modus-und-das-eigene-netz-1)): Die Subnetz-Route eines Peers zählt jetzt nur
  als eigenes VPN, wenn dieser Knoten Routen annimmt (Tailscales `RouteAll`, gelesen aus `tailscale debug prefs`,
  dessen JSON-Schlüssel die Go-Feldnamen von ipn.Prefs sind); vorher zählte jede angebotene Route. Ist ein Exit-Node
  ohne LAN-Zugang in Gebrauch (`ExitNodeID` oder `ExitNodeIP` gesetzt, `ExitNodeAllowLANAccess` aus), gehen private
  Adressen durch die VPN-Regel, weil der Verkehr über das Tailnet hinausgeht. Auf dem GUI-Thread ist eine private
  Adresse „noch nicht geprüft“ (`label` gibt None), bis die VPN-Prüfung in einem Worker lief, statt als eigenes Netz
  angezeigt zu werden; ohne tailscale-Befehl ist sie sofort das eigene Netz (nur der PATH wird angesehen, kein
  Befehl läuft). Eine Ablehnung der Ortsregel während der Anmeldeprüfung (`SignIn.check`) ist jetzt ein klarer
  Fehler im Ergebnis mit dem Ausweg der Person, nie ein Traceback oder die rohe Ausnahme. Ein Crawl der Person, der
  im Offline-Modus startete, liest das eigene Netz nicht mehr, wenn der Offline-Modus während des Crawls
  ausgeschaltet wird, und geht mit der Sperre für nur öffentliche Seiten weiter, wie beim Wechsel in die andere
  Richtung.
- `2026-10-30 00:04 UTC` · `v3.2.0` **Offline-Builds nehmen nie ein Image aus älteren Modulkopien, und ein Rezept mit einem
  anderen Commit dreht sich nicht mehr im Kreis** ([Design](docs/DESIGN_DE.md#build-pipeline-und-target-module)): Das
  Eingabe-Label des Build-Container-Images (`INPUTS_LABEL`) umfasst jetzt auch jede Datei, die der Build-Kontext ins
  Image kopiert (`modules/` und `scripts/` des Targets und `docker/` des Frameworks, nach Pfad und Inhalt); ein
  geändertes Stufenskript ist also ein neues Image. Ein Image, das vor dieser Version beschriftet wurde, wird offline
  nicht wiederverwendet, und der Halt sagt das. Im Builder-Tab bringt ein Rezept, das Commit X nennt, während die
  Kopie auf diesem Computer Commit Y ist, die Modellauswahl nicht mehr zurück, nachdem du diese Kopie gewählt hast:
  Es fragt, ob die Kopie als dein eigener Build ohne das Rezept gebaut wird, oder ob abgebrochen wird.
- `2026-10-30 00:10 UTC` · `v3.2.0` **Die Modell-Downloads der Wissensbasis folgen der einen Platzregel** ([Design](docs/DESIGN_DE.md#bausteine)):
  Ein fastembed-Modell, das das Framework von Hugging Face holt, nimmt jetzt während des Downloads seine
  Reservierung im gemeinsamen Reservierungsbuch, vermerkt nach jeder Datei die angekommenen Bytes und gibt sie frei,
  wenn das Holen endet, scheitert oder angehalten wird; ohne Platz hält es vor der ersten Datei mit dem Text der
  Platzregel an (wie jeder andere Download), statt die Platte zu füllen. Der Vermerk einer vollständigen
  Builder-Kopie, der letzte Schritt des Fetchers und der Vermerk `refs/main` werden mit dem einen Ersetz-Helfer des
  Frameworks an ihren Platz gelegt, der es unter Windows einen Moment lang erneut versucht, solange ein anderes
  Programm die Datei liest.
- `2026-10-30 00:15 UTC` · `v3.2.0` **Dittos Docker-Image folgt der Offline-Regel für Images** ([Design](docs/DESIGN_DE.md#ditto-die-lokale-laufzeit-und-die-llm-schicht)):
  Im Offline-Modus wird die Laufzeit-Basis von Dittos Image (sein Basis-Image und die Laufzeitbibliotheken aus den
  Spiegeln der Distribution) nicht mehr gebaut; eine, die auf diesem Computer ist, wird genutzt, sonst hält der
  Docker-Modus an, bevor etwas gebaut wird, und nennt das Image und was online zu tun ist, statt tief in einem Build
  zu scheitern. Ein Tag eines Basis-Images, das eine KI für ein neues Modul vorschlägt, wird offline festgelegt, wenn
  seine Registry in deinem eigenen Netz liegt.
- `2026-10-30 00:48 UTC` · `v3.2.0` **Ein Rezept zu einem unter Linux gemachten Target-Paket besteht unter Windows**: Windows hält kein
  Ausführungsbit, deshalb gab die installierte Kopie eines Target-Pakets mit `0o755`-Skripten dort einen anderen
  Ordner-Digest, und die Rezeptprüfung bei der Installation sagte „deine Kopie von Target ... weicht ab“, die
  Rezept-Tools nannten das Target anders, und ein Build hielt einen Digest fest, den kein Linux-Rezept nennt. Der
  Builder, die Prüfung auf gleiche Builds im Build-Service, die Rezept-Tools und die Rezeptprüfung bei der Installation
  nutzen jetzt einen Helfer (`community_manager.installed_digest` / `same_content`, über
  `Provenance.installed_unchanged`): Ein seit der Installation unverändertes Paket gilt als der eigene Inhalt des
  Pakets; ein bearbeitetes Target bleibt ein anderes Target.
- `2026-10-30 00:57 UTC` · `v3.2.0` **Zwei Pakete mit derselben Seite behalten sie füreinander**: Die Id eines Auszugs ist seine Seite und sein
  Stück, nie sein Paket, deshalb teilten sich zwei installierte Pakete (oder ein Paket und dein eigener Crawl) mit
  derselben Seite die gespeicherten Auszüge, und der letzte Import besaß sie. Eine neuere Version dieses Pakets ohne die
  Seite entfernte sie, obwohl das andere Paket sie noch hatte, und dessen Markierung verhinderte einen neuen Import;
  ebenso entfernte ein neuer Crawl einer Seite die Auszüge eines Pakets davon. Jeder Auszug nennt jetzt seine Halter
  (`holders`, mit Digest, Thema oder Target jedes Halters in `holder_info`; die Id des Auszugs bleibt gleich); eine
  neuere Paketversion, ein neuer Crawl oder eine Deinstallation gibt nur den eigenen Halt auf, und ein Auszug geht erst,
  wenn ihn niemand mehr hält (`RAGManager.release_holder`). Ein geteilter Auszug wird unter dem Thema oder Target jedes
  Halters gefunden. Früher gespeicherte Auszüge haben einen Halter, den ihre Felder nennen; gibt dieses Paket eine solche
  Seite auf (eine Deinstallation oder eine neuere Version ohne sie), speichern die anderen importierten Pakete mit der
  Seite ihre Fassung davon erneut (`CommunityManager._reimport_shared`), sodass sie bleibt.
- `2026-10-30 01:03 UTC` · `v3.2.0` **Ein neuer Crawl einer Site entfernt die Seiten, die es nicht mehr gibt**: Seiten, die von einer gecrawlten
  Site verschwunden waren, behielten ihre Auszüge für immer. Ein neuer Crawl derselben Startadresse ersetzt ihre
  Seiten, und wenn er die ganze Site gelesen hat (er war erfolgreich, kein Seitenlimit und kein Anfragebudget hat ihn
  beendet, kein Link blieb an seiner Tiefengrenze oder hinter einer wegen ihrer Sprache ausgelassenen Seite ungelesen,
  nichts ist fehlgeschlagen, wurde vorbehalten oder gestoppt), werden auch die Auszüge der früheren Seiten
  entfernt, die er nicht mehr erreicht hat, nur wo dieser Crawl ihr letzter Halter war; das Ergebnis nennt sie
  (`removed`). Ein teilweiser oder fehlgeschlagener Crawl entfernt nichts.
- `2026-10-30 01:26 UTC` · `v3.2.0` **Ein von einem älteren Paket belegter Themenordner nennt dieses Paket und den Ausweg**: Wenn das Thema oder Target
  eines Wissenspakets der Ordner eines Pakets ist, das installiert wurde, bevor Wissen in Themenordner sortiert wurde,
  sagte die Ablehnung nur „wähle einen anderen Themennamen“, was die Person bei einem Paket aus dem Index nicht kann.
  Sie nennt jetzt das ältere Paket (Art, ID, Version) und den Ausweg: dieses Paket deinstallieren oder neu
  installieren (es zieht dann in seinen eigenen Themenordner) und danach dieses installieren; der nächste Schritt
  zeigt auf **Deinstallieren...** (`llm-cli zoo uninstall`). Beim Einsortieren einer losen Datei, wo die Person das
  Thema wählt, bleibt auch ein anderer Themenname ein Ausweg.
- `2026-10-30 01:26 UTC` · `v3.2.0` **Ein bearbeitetes Target- oder Wissenspaket sagt, warum es nicht importiert wird und wie es weitergeht**: Ein
  Paket, dessen Dateien sich seit der Installation geändert haben, wird weiter nicht importiert (die Prüfung gegen
  den signierten Digest ist die Sicherheitsschranke), aber der Wartegrund des Wissensimports und der Befund von Mojo
  Oracle sagen jetzt warum und was zu tun ist: Um die Änderungen rückgängig zu machen, deinstallieren und neu
  installieren; um sie zu behalten, den Target-Ordner unter einem eigenen Namen kopieren und als neues Paket
  exportieren (ein Wissenspaket: deine Fassung als neues Wissenspaket exportieren). Die Befunde von Mojo zu einem
  zurückgezogenen oder geänderten Paket zeigen auf **Deinstallieren...**, statt die Person einen Ordner löschen oder
  einen Befehl tippen zu lassen.
- `2026-10-30 01:30 UTC` · `v3.2.0` **Tools > Wissensquellen... zeigt Thema oder Target als dritte Spalte, wie die CLI**: Das Fenster zeigte das Thema
  oder Target als letzte Spalte, `llm-cli knowledge sources` als dritte. Beide nehmen ihre Reihenfolge jetzt aus einer
  Liste (`knowledge_sources.COLUMNS`): Quelle, Art, Thema oder Target, Ausgelassener versteckter Text, Lizenz,
  Urheberrechtsvermerk, Im Paket, Warum.

### Sicherheit
- `2026-10-29 23:50 UTC` · `v3.2.0` **Die SSH-Einstellungen von llmcf: ein Sprung oder Proxy-Befehl nur mit dem festgehaltenen Ja der
  Person, keine anderen Anmeldeschlüssel, Sprünge immer über OpenSSH**
  ([Design](docs/DESIGN_DE.md#ssh-host-schlüssel-und-das-paket-remote)): Das wissentliche Ja der Person zu einem
  `ProxyJump` oder `ProxyCommand` wird jetzt festgehalten (der sha256 des genauen Host-Blocks, in
  `ssh_config.accepted.json` neben der Datei, geschrieben von `person_steps.save_ssh_block`), und
  `ssh_config.prepare` lehnt vor jedem OpenSSH-Aufruf einen `ProxyJump` oder `ProxyCommand` ab, den kein
  festgehaltenes Ja abdeckt: einen nach dem Ja von Hand geänderten, einen vor dem ersten Host-Block oder einen vor
  dieser Version geschriebenen (so eine Zeile muss noch einmal bestätigt werden). Die Ablehnung sagt, was die Zeile
  tut und wie die Person sie annimmt (dieselben Zeilen noch einmal in SSH-Einstellungen... oder mit `deploy
  ssh-config edit`, das sie mit einem Ja jetzt so annimmt, wie sie sind). `IdentityFile`, `CertificateFile`,
  `IdentityAgent` und `AddKeysToAgent` werden als neue Art abgelehnt (`keys`: sie würden andere Anmeldeschlüssel als
  den eigenen Schlüssel des Frameworks wählen, laden oder weitergeben), `SetEnv` und `SendEnv` als Änderungen der
  Sitzung; `LogLevel` bleibt erlaubt. paramiko liest keine Einstellungsdatei, deshalb geht ein Board, dessen Block
  einen Sprung oder einen Proxy-Befehl nennt, jetzt über den OpenSSH-Transport (`RemoteSession`, das Deploy), und wo
  das nicht geht (kein `ssh`, ein Einmal-Passwort, ein an den gezeigten Fingerabdruck gebundener Schritt), wird der
  Schritt in klaren Worten abgelehnt (`needs_openssh`), statt am Sprung vorbei direkt zu verbinden. Den SSH-Port so
  eines Boards prüft das Framework nicht direkt von diesem Computer aus (es antwortet nur über den Jump-Host), weder
  vor dem Deploy noch beim Warten darauf, dass das Board wieder da ist: Die Anmeldung über den Sprung sagt es. Ein an
  den gezeigten Fingerabdruck gebundenes Deploy zu so einem Board nennt den Sprung, den nur OpenSSH nimmt, als Grund
  (kein fehlendes paramiko).
- `2026-10-30 00:24 UTC` · `v3.2.0` **Der Benchmark-Container läuft ohne Netz und ohne Capabilities** ([Design](docs/DESIGN_DE.md#installer-plattformen-und-abhängigkeiten)):
  Der llama-bench-Container des Benchmark-Fensters bekommt `network_mode="none"`, keine Capabilities und keine
  neuen Rechte (er liest nur ein Modell aus dem Cache und gibt Zahlen aus). Ein Test hält jetzt die zwei Stellen
  fest, die einen Container mit `containers.run` von docker-py starten (den Trivy-Scan und den Benchmark), damit ein
  neuer Container den einen Container-Helfer nicht unbemerkt umgeht.
- `2026-10-30 03:55 UTC` · `v3.2.0` **Ein cmake-Aufruf eines Moduls startet mit frischem Cache und ignoriert eine
  Toolchain aus der Umgebung** (Konsolidierungskette build-flags-time; Rest aus build-safety): Das cmake von build.sh
  (die Prüfung jedes cmake-Aufrufs der eigenen Skripte eines Moduls) hängt an einen Configure-Lauf `--fresh` an, wenn
  das CMake des Images es kennt, damit eine im Build-Ordner des Moduls liegende `CMakeCache.txt` keine Option ohne ein
  Wort auf der Kommandozeile setzen kann, und entfernt eine Umgebungsvariable `CMAKE_TOOLCHAIN_FILE`, außer der
  Build-Plan hat genau diese Datei gesetzt. Tests: `tests/test_module_flags.py` (frischer Cache, Toolchain aus der
  Umgebung entfernt, die Toolchain des Plans bleibt).

## [3.1.0] - 2026-10-29

### Hinzugefügt
- `2026-10-24 00:06 UTC` · `v3.1.0` **Mojo schließt den Kreis: die Kristallkugel nach Mojo Miracle**: Endet Mojo
  Miracle nach Mojo Oracle im Terminal (die Antwort `y` auf „Run Mojo Miracle now?“, oder `llmcf mojo --miracle`,
  während ein früherer Oracle-Lauf im Terminal noch offen ist), zeigt `llmcf mojo` eine große ASCII-Kristallkugel,
  farbig, wo die Konsole Farben zeigen kann (die Konsole von rich entscheidet: keine Farbe ohne Terminal, mit
  `NO_COLOR` oder auf einer Konsole, die es nicht kann), und darunter „[Mojo] Miracle managed. The oracle is pleased.“,
  wenn mindestens ein Problem repariert wurde, keines übrig ist und die Prüfung danach nichts Neues fand, oder „[Mojo]
  404 - miracle not found“, wenn es nichts zu reparieren gab (kein Problem, oder jedes war schon weg). Jedes andere
  Ergebnis (ein Problem übrig oder abgelehnt, ein neues) zeigt kein Logo. Der offene Oracle-Lauf ist eine kleine private
  Datei neben der Sperre von Mojo Miracle im persönlichen Zustandsordner des verwendeten `LLM_FRAMEWORK_HOME` (kein Pfad,
  kein Kontoname); jeder Lauf von Mojo Miracle im Terminal entfernt sie an seinem Ende, wie er auch ausgeht. Nie mit
  `--json`, ohne Terminal, über `run_mojo_oracle` und `run_mojo_miracle` oder in der GUI: Für eine KI ändert sich
  nichts. Die Zeichnung (reines ASCII, 60 Spalten) und ihre Farbmaske stehen in `orchestrator/Core/mojo/banner.py`, an
  einer Stelle zum Austauschen; ein Test prüft, dass beide dieselbe Form haben.
- `2026-10-23 17:39 UTC` · `v3.1.0` **Hardware-Probe 3.1.0: L2-Cache, Version der Vulkan-Instanz, OpenCL-Plattformen, die Hailo-Schlüssel und die
  Hersteller-Laufzeiten** (Konsolidierungskette probe-keys; Entscheidung, O-PREP und O-HAILO,
  HAILO_PLAN.md Abschnitt 2): `scripts/hardware_probe.py` (und seine Kopie im Paket), `hardware_probe.sh` und
  `hardware_probe.ps1` schreiben, geprüft durch `configs/hardware_probe_schema.yml`, `CPU_L2_CACHE_KB` (der größte
  Level-2-Cache), `VULKAN_INSTANCE_VERSION` (vulkaninfo, sonst der Dateiname des Loaders oder `vulkan-1.dll`) und
  `OPENCL_PLATFORMS` (`<Name>:<OpenCL-Version>` aus clinfo); die neun Hailo-Schlüssel `HAILO_FAMILY`, `HAILO_ARCH`,
  `HAILO_DEVICES`, `HAILO_INTERFACE`, `HAILO_DRIVER`, `HAILO_DRIVER_VERSION`, `HAILO_FW_VERSION`, `HAILORT_VERSION`
  und `HAILO_PYHAILORT_VERSION` (zuerst Dateien: `/sys/module`, die sysfs-Klassen, Knoten, PCI- und USB-IDs; dann
  `hailortcli -v`, `scan` und `fw-control identify`, nie `--extended`, gelesen werden nur seine Zeilen zu Architektur
  und Firmware, Geräte-IDs werden nie geschrieben) mit dem neuen Warnungscode `version_mismatch`; und für die Targets,
  die für andere vorbereitet werden (O-PREP), `JETSON_L4T_VERSION`, `JETSON_JETPACK_VERSION`, `CUDA_TOOLKIT_VERSION`,
  `TENSORRT_VERSION`, `OPENVINO_VERSION`, `INTEL_GPU_DEVICE`, `INTEL_GPU_DRIVER`, `INTEL_NPU_DEVICE` und
  `ROCM_GFX_TARGETS`, jeder nur gelesen, wenn er da ist; nichts wird installiert oder mit sudo ausgeführt. Die
  schnelle Probe von freiem RAM und GPUs bei jedem Start der lokalen Laufzeit und für die Schätzung eines Builds
  startet kein neues Werkzeug (clinfo und die Dateien der Hersteller-Laufzeiten liest nur die volle Probe), und
  NUL-Bytes und CRLF-Zeilenenden ergeben in allen drei Probes dieselben Werte. `HardwareProfile.hailo()` liefert die Hailo-Fakten als einen typisierten Wert (`HailoFacts`); `llm-cli scan` (auch
  `--device` und `--import`) zeigt sie in einer Zeile „Hailo:“, auch neben einer Rockchip-NPU; Target-Matching,
  Board-Empfehlung, Doku-Links und Deploy lesen denselben Wert, sobald die Hailo-Targets aus HAILO_PLAN Abschnitt 3
  da sind. Die `.py` und die `.sh` laufen auf den Testrechnern aus
  HAILO_PLAN 6.1 (Ausgaben von identify und scan aus Hailos Dokumentation und aus den heutigen Formatstrings, die
  abweichende Version auf stderr, Sysroot-Bäume) mit einem nachgebildeten `hailortcli` und stimmen überein; der
  Leitfaden für Modulentwickler (Abschnitt 11.6) sagt, wie ein Stage-Modul und das Framework die Schlüssel nutzen.
- `2026-10-23 08:49 UTC` · `v3.1.0` **`llm-cli models take-over`: die Übernahme alter Hugging-Face-Downloads im Terminal** (Konsolidierungskette
  hf-online): Installationen ohne GUI konnten nicht übernehmen, was frühere Versionen des Hugging-Face-Browsers der
  GUI im Cache von huggingface_hub im Modellordner gespeichert haben. Der Befehl ruft im Kern dasselbe auf wie **Alte
  Downloads übernehmen…** in **Tools > Hugging Face Model Browser...** (`ModelManager.old_downloads`, `take_over`,
  `old_copies_plan`, `delete_old_copies`): die vollständige Liste der Dateien, die noch zu übernehmen sind, die
  Ja-Frage mit „Nein“ als Vorgabe, die Kopie (jede Datei geprüft, unter der einen Speicherplatz-Regel; Strg+C hält
  zwischen zwei Blöcken an), jede Datei, die bleibt, mit ihrem Grund, danach die vollständige Liste der alten Kopien,
  die gehen können, Papierkorb oder endgültig, und die Löschung erst nach deinem Ja („Nein“ ist die Vorgabe), vorher
  protokolliert. Ohne Terminal wird nichts kopiert und nichts gelöscht. Scheitert die Kopie (eine Platte, die die
  Kopien nicht fasst, eine Datei, die ein anderes `llm-cli` oder die GUI gerade nutzt), endet der Befehl mit einer
  klaren Zeile „Es wurde nichts übernommen: ...“ mit dem Grund, wie das Fenster sie zeigt, nie mit einem Traceback.
  Der GUI-Paritätstest nennt seinen Weg mit der Maus (`orchestrator/gui/menus/existing.py`: `btn_hf_take_over` im
  Browser). Tests: `tests/test_hf_takeover.py` `TestTheCommandLinesTakeOver`.
- `2026-10-22 14:37 UTC` · `v3.1.0` **Adresse und Host-Schlüssel eines vertrauten Boards kannst du ändern**: `llm-cli deploy
  devices edit GERÄT [--host] [--port] [--key "SCHLÜSSELZEILE" | --read-key]` und **Adresse oder Schlüssel ändern...**
  in **Boards > Boards und Geräte...** ändern Hostname oder IP-Adresse, SSH-Port oder Host-Schlüssel des Boards in der
  `known_hosts` des Frameworks, zum Beispiel nachdem sich seine Adresse geändert hat oder es neu installiert wurde.
  Niemand tippt einen Schlüssel ab: Er wird eingefügt (die Zeile aus `/etc/ssh/ssh_host_ed25519_key.pub` auf dem
  Board, eine `known_hosts`-Zeile oder eine Zeile von `ssh-keyscan`) oder vom Board unter seiner neuen Adresse
  gelesen; eine Zeile mit Optionen aus `authorized_keys`, Befehlen oder einem zweiten Schlüssel wird abgelehnt. Du
  siehst Adresse, Host-Schlüssel und Geräte-ID jetzt und nach der Änderung nebeneinander (im Fenster) und
  antwortest mit "Nein" als Vorgabe; die Änderung kommt ins Audit-Log, bevor sich etwas ändert, und wird abgelehnt,
  wenn sich die `known_hosts` inzwischen geändert hat. Ein neuer Schlüssel gibt dem Board eine neue Geräte-ID: Sein
  Eintrag zieht mit Name und Benutzer dorthin, und ob sich der Schlüssel des Frameworks anmeldet, wird einmal
  getestet; der Schlüssel eines anderen vertrauten Boards wird abgelehnt und dieses Board genannt, sodass sein Eintrag
  nie überschrieben wird. Die Daten des Boards ziehen mit seinem neuen Schlüssel um (Entscheidung, P6;
  `orchestrator/runtime/device/board_move.py`): seine gespeicherte Prüfung, die Deploy-Einstellungen, die deployte
  Laufzeit (der Eintrag des letzten Deployments mit seinen Prüfungen und seinem Benchmark und seine Laufzeit-Pakete),
  der Deploy-Eintrag und seine Benchmark-Ergebnisse bei den Builds ("getestet auf"). Jeder Teil wird zur neuen
  Geräte-ID kopiert und geprüft (zurückgelesen, die Laufzeit-Pakete als harte Links oder als Kopien mit derselben
  sha256), bevor sich die `known_hosts` ändert, und die Kopien der alten ID gehen erst nach der Änderung; scheitert
  eine Kopie, wird die Änderung abgelehnt (kein Audit-Eintrag, `known_hosts` inzwischen geändert) oder endet sie auf
  andere Weise, bevor sich die `known_hosts` ändert (ihre Sperre hält ein anderer Prozess, ein Strg+C), gehen die
  Kopien wieder und nichts hat sich geändert. Sobald die `known_hosts` den neuen Schlüssel hält, gehen die alten Kopien
  auch dann, wenn ein Strg+C den Anmeldetest danach beendet, sodass die Daten des Boards nie doppelt bleiben. Was die
  neue ID schon mit anderem Inhalt hat, wird nie überschrieben (es bleibt unter der alten ID; die Prüfung und ihr Name
  und ihre Adresse ziehen gemeinsam um oder bleiben gemeinsam), eine alte Kopie, die sich nicht entfernen lässt,
  bleibt ebenfalls, und CLI und Fenster nennen beides, auch wenn der Eintrag des Boards nicht geschrieben werden
  konnte; beide sagen auch, ein neu eingerichtetes Board erneut zu prüfen (seine umgezogene Prüfung kann alt sein).
  Die Arbeit läuft im Hintergrund; die Texte gibt es auf Englisch und Deutsch. Kein Tool, der MCP-Server,
  Ditto oder die Laufzeit-Schritte für Geräte erreichen sie (`orchestrator/remote/pairing.py` `replace_key`, ein
  Test über den Importgraphen).
- `2026-10-17 12:38 UTC` · `v3.1.0` **Nächste Schritte statt Befehlen, Befehle zum Zulassen und übersetzte, neu geordnete Menüs** (Welle 6, Kette
  a0; Entscheidung V1, V2, Q2, Q7): Der Qt-freie Katalog `orchestrator/utils/next_steps/` enthält jeden nächsten
  Schritt, den das Audit der Welle 6 nennt (104 Schritte in neun Bereichsmodulen, die von selbst gefunden werden,
  Texte auf Englisch und Deutsch), und ein Renderer macht aus einem Schritt den Befehl für die Kommandozeile
  (`Next: ... llmcf ...`), den Menüpfad in der Sprache der Person für das Fenster (`StepsRow` mit Öffnen, Kopieren für
  einen Befehl auf dem Board, mit Administratorrechten oder eines anderen Programms, Seite öffnen) und das Tool oder
  den Ort für eine KI (`ToolContext.channel`: eine KI, die für das Fenster arbeitet, bekommt nie einen Befehl).
  `proposal()` baut aus einem Schritt des Katalogs und geprüften Werten einen Befehl zum Zulassen (der genaue Befehl,
  was er tut und warum, übersetzt), `run_proposal()` führt genau diesen Befehl mit dem eigenen Python des Frameworks aus und reicht
  seine Zeilen weiter (Löschungen öffnen die Löschliste, Geheimnisse gehen über die Standardeingabe, andere Orte werden
  nur gezeigt, jede Entscheidung kann protokolliert werden; jeder Wert jedes Vorschlags wird nach seiner Art geprüft,
  ein Vorschlag, der in einem Wort, das die Person gelesen hat, von dem des Katalogs abweicht, wird abgelehnt, nur
  Befehle, die ohne Terminal durchlaufen und nicht mehr tun, als ihre Frage sagt, sind ausführbar, und eine KI liest
  aus einem Schritt nie das Login eines Boards oder einen Pfad); `error_report()` gibt der Fehlerbox eine übersetzte
  Zusammenfassung, den nächsten Schritt und das englische technische Detail. Träger: `ToolError(steps=...)`, an der
  Grenze der Registry für den Kanal des Aufrufers dargestellt, `BlockerSpec.step`, `WithSteps` an den Kern-Ausnahmen,
  `Line`, `Finding.steps`, `_say_error` in der CLI. Die Menüs: die KI-Verwaltung im Menü Ditto („Ditto einrichten..."
  zuerst), Laufzeit, Modelle und Bewertung unter Ditto > Erweitert, Extras mit Wissen und Wartung; übersetzte Titel
  mit Tastenkürzeln, jeder Eintrag dort benannt und beschriftet, wo er entsteht, eine Layout-Tabelle,
  `retranslate_menus()`. Die von Hand geschriebenen Menüpfade der Texte (30 Schlüssel auf Englisch und Deutsch) sind
  jetzt `{path:<objectName>}` und werden aus den Beschriftungen auf dem Bildschirm gefüllt; `tests/test_no_command_texts.py`
  bewacht die Texte samt ihrer Sie-Form und zählt den Rest gegen eine Ausgangslage, die nur sinken darf. Die
  deutschen Texte des Katalogs folgen der gewählten Anrede: Die Tabelle `FORMAL` eines Moduls hält die Sie-Form jedes
  Textes, der anders lautet.
- `2026-10-17 06:42 UTC` · `v3.1.0` **Was Ditto und KI-Apps tun, wird zu Einträgen des Chat-Verlaufs, in jedem Prozess** (Welle 6, Entscheidung U1,
  Folge b): `orchestrator/Core/activity.py` schreibt einen signierten Eintrag je Ereignis, aus dem Prozess, der die
  Arbeit getan hat (der GUI, `llm-cli`, jedem stdio-MCP-Server und dem HTTP-Kindprozess): ein Aufruf, der etwas geändert
  hat (das neue Registry-Ereignis `call_done`, Eintragsart `ai_action`), das Ende jeder Job-Art (ein Ende-Listener des
  Job-Dienstes), das Ende eines Builds (der Orchestrator; wer ihn abgebrochen hat, der gespeicherte Ordner als
  Bezeichnung), Nutzungen von Dauerfreigaben, ausstehende Freigaben und ihr Ende sowie abgelehnte Arbeit (`blocked`).
  Die eigenen Aufrufe der Person erzeugen keine Einträge; der Absender ist die vertrauenswürdige Aufrufer-ID, der eigene
  Name einer App nur ihre Angabe; Einträge enthalten nur geschlossene Werte und nennen das Fenster, das das Ergebnis
  zeigt (`orchestrator/tools/tool_windows.py`: die geschlossene Fensterliste, ein Fenster für jedes Werkzeug, das etwas
  ändert, geprüft von einem Test über die ganze Registry, für jede Job-Art, und was jedes Fenster öffnet), dazu die
  Schritt-IDs des Katalogs der nächsten Schritte (nie ein Textschlüssel, der wie eine aussieht); `refs.asked_in`
  markiert Dittos Runden im eigenen Chat der GUI. Er versagt offen, und dieselbe Ablehnung wird einmal in 30 Sekunden
  geschrieben. `ActivityProducer.add_listener` gibt der GUI die Einträge ihres eigenen Prozesses sofort, und
  `ConfigManager.reload_user_config` übernimmt Einstellungen, die ein anderer Prozess gespeichert hat, außer Werten, die
  dieser Prozess selbst hält (als Konflikte gemeldet).
- `2026-10-17 11:20 UTC` · `v3.1.0` **Fachbegriffe beim Überfahren mit der Maus erklärt, ein verständliches Fehlerfenster und „du“ oder „Sie“ auf
  Deutsch** (Welle 6): ein Glossar mit 74 Fachbegriffen
  (`orchestrator/utils/l10n_glossary.py`, zum Beispiel GGUF, Quantization und ihre Typen, Importance Matrix, KV Cache,
  RKLLM, RKNN, Qdrant, MCP, SSH Host Key, Fingerprint, Digest, Keyring), jeder mit einer kurzen Erklärung auf Englisch
  und Deutsch und einem Link auf die Seite, die ihn am besten erklärt (Wikipedia, die eigene Dokumentation des Begriffs
  wie qdrant.tech oder die llama.cpp-Doku, oder dieses Handbuch). Ruht die Maus auf einer markierten Beschriftung,
  zeigt eine Hover-Karte die Erklärung; sie bleibt, solange die Maus auf ihr ist, und ihr Link öffnet sich erst im
  Webbrowser, wenn du ihn anklickst. F1 im Feld öffnet dieselbe Karte für die Tastatur. Die Beschriftungen **Format**
  und **Quantization** im Builder sind die ersten; die übrigen Fenster folgen (ein Menüpfad in einem Text wird nicht
  nach Begriffen durchsucht). Ein neues Fehlerfenster sagt in deiner Sprache, was passiert ist, warum, und einen
  nächsten Schritt (einen Satz oder den Ort mit seinem Menüpfad und einem Knopf **Öffnen**), mit den englischen
  **Technischen Details** eingeklappt (ohne Geheimnisse und ohne deinen Home-Ordner), zum Kopieren in einen
  Fehlerbericht oder um Ditto zu fragen. Deutsche Texte sagen „du“; **Datei > Einstellungen…** hat jetzt einen Reiter
  **Allgemein**, in dem du stattdessen „Sie“ wählst (Einstellung `form_of_address`), sofort wirksam, auch für die
  nächsten Schritte. Größen im Löschdialog folgen deiner
  Sprache („1,5 GB“ auf Deutsch).
- `2026-10-22 19:07 UTC` · `v3.1.0` **Aktionen für den Maintainer des Community-Repositorys** (Entscheidung vom 2026-10-22: die Arbeit des Maintainers
  als wenige Klicks statt einer Anleitung): **Tools > Community Hub öffnen > Maintainer** und
  `llm-cli zoo maintainer key|review|revoke`, eine Implementierung in `orchestrator/Core/community_maintainer.py`
  (`scripts/zoo_sign_index.py` ist jetzt eine dünne Hülle darüber). **Signaturschlüssel anlegen** (einmalig) legt den
  Signaturschlüssel des Index im Schlüsselbund des Betriebssystems an (ein Name, den es schon gibt, wird abgelehnt)
  und zeigt seinen öffentlichen Eintrag für `configs/community_keys.yml`, gespeichert als Textdatei, die du wählst.
  **Prüfen und veröffentlichen** listet die offenen Pull Requests von `community_repo`, die Pakete hinzufügen (und
  unter `contributions/` gemergte, noch nicht veröffentlichte Pakete), holt ein Paket vom Stand des Pull Requests,
  prüft es mit `zoo verify` und zeigt jede Datei (GUI: eine Dateiliste mit schreibgeschützter Textansicht; CLI:
  ausgegeben oder mit `--review-dir` in einen Ordner geschrieben, den du nennst; jedes Element der Paket-Datei), dann
  fragt es „Veröffentlichen?“ („Nein“ ist die Vorgabe); ein Pull Request, der außer neuen Paketen unter
  `contributions/<kind>/` noch etwas ändert oder in einen anderen Branch als `main` geht, wird nicht veröffentlicht,
  und die Prüfung nennt diese Änderung. Ja mergt den Beitrag (nur wenn seine Pflichtprüfung `validate` bestanden
  ist und sein
  Stand der geprüfte Commit ist), aktualisiert einen lokalen Klon im benutzereigenen Ordner, verschiebt das Paket nach
  `packs/<kind>/`, trägt es mit der Raw-Adresse in den Index ein, erhöht Version und Zeit des Index, signiert ihn mit
  dem Schlüssel aus dem Schlüsselbund, committet auf einem neuen Branch, pusht ihn, öffnet einen Pull Request, wartet
  auf die Pflichtprüfung und mergt ihn; nach `main` wird nie gepusht. **Veröffentlichtes Paket zurückziehen** trägt
  einen Rückzug (eine Datei, eine Version oder jede Version, mit dem Grund) auf demselben Weg ein. Jeder Schritt wird
  gemeldet und ins Audit-Log geschrieben, Abbrechen (Strg+C im Terminal) hält bis zum letzten Merge vor dem nächsten
  Schritt an (nach dem Push schließt es den eigenen Pull Request der Veröffentlichung und löscht seinen Branch, damit
  nichts halb Veröffentlichtes bleibt), und eine Ablehnung sagt, was bis dahin geschehen ist, und nennt den nächsten
  Schritt (kein `gh`, nicht angemeldet, offline, eine nicht bestandene Prüfung, ein abgelehntes Paket, ein Klon mit eigenen Änderungen). Der
  Index auf `main` muss sich mit deinem Schlüssel oder einem vertrauenswürdigen Schlüssel prüfen lassen, bevor etwas
  darauf signiert wird. gh und git nutzen dein eigenes Login; das Framework liest, speichert und zeigt nie einen
  Token. Nur die Person: kein MCP-Tool, Ditto oder anderer Weg einer KI erreicht es (Test als Absicherung). Die
  Vorlage des Prüf-Workflows `scripts/community_repo/validate-contribution.yml` läuft jetzt bei jedem Pull Request
  (kein Pfadfilter; ein Pull Request ohne Paket besteht), wie die Kopie im Community-Repository, weil dessen
  geschützter `main` sie verlangt. Seine Meldungen nennen einen Schritt des Frameworks im Terminal als Befehl und im
  Fenster als Ort (`hub.refresh`, `maint.review` und `audit.verify` des Katalogs der nächsten Schritte, die
  Einstellungen mit ihrem Menüpfad), im Fenster nie einen Befehl; der Knopf **Aktualisieren** des Community Hubs ist
  jetzt übersetzt.
- `2026-10-17 02:35 UTC` · `v3.1.0` **`tests/test_cli_gui_parity.py`: Jeder Befehl und jede Option der CLI für Personen hat einen Weg mit der Maus**
  (W1'): Der Test geht den ganzen Befehlsbaum von `llm-cli` durch (294 Pfade: Befehle, Unterbefehle und
  Optionen) und liest `CLI_PATHS`, `MACHINE_ONLY` und die Fenster- und Reitertabellen jedes Moduls in
  `orchestrator/gui/menus/`. Er schlägt fehl, wenn ein Befehl oder eine Option weder einen Weg mit der Maus noch einen
  Grund als reine Maschinenausgabe hat, wenn eine Tabelle einen Befehl nennt, den es nicht gibt oder den zwei Module
  beanspruchen, und in einem Hauptfenster offscreen, wenn ein genanntes Objekt fehlt oder eine Menüaktion von der
  Menüleiste aus nicht erreichbar ist (jedes Fenster wird über seinen Menüeintrag geöffnet; Objekte in Fenstern und
  Reitern werden in dem Fenster oder Reiter geprüft, den ihr Eintrag öffnet). Heute haben 238 Pfade einen Weg mit der
  Maus, 37 sind mit Grund nur für Skripte, keiner fehlt. Die Wege, die es vor Welle 5 ohne Bereichsmodul gab
  (File > Trash..., `ditto setup`, `--version` unter Help > About), nennt `orchestrator/gui/menus/existing.py`; die
  Menüs aller Bereiche werden über ihre Objektnamen mit einer Hilfsfunktion gefunden
  (`orchestrator/gui/menus/place.py`), deshalb fügt ein übersetzter Menütitel nie ein zweites Menü hinzu.
  CONTRIBUTING nennt die Regel.
- `2026-10-16 20:14 UTC` · `v3.1.0` **Tools > Mojo-Gesundheitscheck... in der GUI** (jede Aktion der Kommandozeile auch mit der Maus):
  Das Mojo-Fenster startet Mojo Oracle beim Öffnen, außerhalb des GUI-Threads, und zeigt jeden Befund so, wie
  `llmcf mojo` ihn ausgibt (die Schwere als Text mit Zeichen und Symbol, nie nur als Farbe; wo mit dem vollen Pfad,
  warum es wichtig ist, den nächsten Schritt, was Mojo Miracle tun kann, mit den Schritten seines Plans; den
  zusammenfassenden Satz und eine Gesamtzeile mit dem Exit-Code). **Mojo Miracle ausführen...** fragt „Mojo Miracle
  jetzt ausführen?“ („Nein“ ist die Vorgabe) und lässt Mojo Miracle mit der GUI als deinem Kanal laufen: Die gezeigten
  Pläne binden die Reparaturen, die Build-Images des Frameworks öffnen sich im Löschdialog mit der ganzen Liste und
  nichts angehakt, und das Fenster zeigt, was repariert wurde, was nicht und warum. Kein Board wird von sich aus
  kontaktiert: Ein Board, auf das ein aufgezeichneter Fakt zeigt, bekommt **<Board> jetzt prüfen**, und **Ein Board
  prüfen...** prüft ein beliebiges vertrautes Board, das du auswählst (an Bezeichnung und Adresse, und auch an der
  Geräte-ID, wo zwei Boards gleich aussehen; eine Verbindung zu seinem SSH-Port, keine Anmeldung). Befehl und Fenster teilen dieselben Kernfunktionen (`Core/mojo/boards.py`, die Sicht der Person in
  `Core/mojo/views.py`, `docker_objects.offer_image_list`), die Ausgabe von `llmcf mojo` bleibt also, wie sie war.
- `2026-10-16 20:14 UTC` · `v3.1.0` **Dieses Board prüfen im Deployment-Tab** (Gruppe „Benchmark auf einem Board“): prüft das gewählte
  Board so, wie es `llmcf mojo --oracle --board` tut, im Hintergrund (eine Verbindung zu seinem SSH-Port, keine
  Anmeldung), und zeigt seinen Befund mit dem nächsten Schritt unter der Zeile; ein Problem wird auch in einer Meldung
  genannt.
- `2026-10-16 20:23 UTC` · `v3.1.0` **Boards > Boards und Geräte...: jeder Befehl von `deploy devices` und `device` mit der Maus** (W1'): Ein neues
  Menü Boards öffnet ein Fenster für jedes Board, das du untersucht hast oder dem du vertraust, mit dem Konto auf
  dem Board, dem vollen Fingerabdruck des Host-Schlüssels und seinem Stand in `known_hosts`, seit wann ihm vertraut
  wird, dem letzten Deployment, seinem System, den Deploy-Einstellungen und der installierten Laufzeit. Seine Knöpfe
  rufen dieselben Kernfunktionen wie die CLI auf (neu `runtime/device/person_steps.py` und `steps.py`; die CLI ruft
  sie auch auf, ihre Ausgabe bleibt gleich), mit denselben Prüfungen, Ablehnungen, Fragen ("Nein" ist die Vorgabe)
  und Audit-Einträgen: Vertrautes Board hinzufügen..., Vertrauen entfernen... (bisher konnte nur die CLI einem
  Board die Erlaubnis für KI-Deployments wieder nehmen), Einstellungen... (mit der sudo-Frage für systemd),
  Laufzeit-Plan, Status, Laufzeit bauen... (Jobs, Spiegel, die Frage nach dem Quelltext, Abbrechen), Laufzeit
  installieren... (das Passwort jedes Mal abgefragt, nie gespeichert; ein nicht vertrauenswürdiges Benchmark-Modell
  nur nach einer ausdrücklichen Warnung), Prüfen... (auch ohne Modell), Ältere Laufzeit-Pakete entfernen... und
  Ältere Builds auf dem Board entfernen... (der Löschdialog mit der vollständigen Liste) sowie Dieses Board prüfen
  (Mojo). Jeder Kontakt mit einem Board und jeder Build laufen im Hintergrund. Die Laufzeit-Tools der KI bauen und
  installieren mit denselben Schritten. Beschädigte Deploy-Einstellungen ("damaged; set them again") lassen sich jetzt
  neu festlegen, im Fenster und mit `device settings`, nach einer Frage, die die Datei mit vollem Pfad und Größe nennt.
- `2026-10-16 21:52 UTC` · `v3.1.0` **Tools > Tool Permissions (Ditto / MCP)...: jede Option von `tools list` und `tools permissions` per Maus** (W1'):
  eine Spalte „Gilt jetzt“ zeigt die Entscheidung jedes Tools mit ihrem Grund (wie `tools list` sie ausgibt), und ein
  Hinweis nennt die Aufrufer mit eigenen Berechtigungen; „Wessen Berechtigungen“ zeigt und bearbeitet die gemeinsamen
  Berechtigungen oder den eigenen Abschnitt von Ditto oder den lokalen MCP-Clients (`--caller`); „Auf die empfohlenen
  Standards zurücksetzen...“ (`--reset`), „Wieder die gemeinsamen Berechtigungen nutzen...“ (`--reset --caller`) und
  „Zurück auf nur lesen...“ für ein Token (`--reset --token`: wieder ein neues Token, keins mit von Hand gesetztem
  Allow/Deny) nennen, was sich ändert, und fragen zuerst („Nein“ ist vorgewählt; eine inzwischen woanders
  gespeicherte Änderung wird abgelehnt). Ein neues Token kann als Kopie der eigenen Berechtigungen eines anderen
  Tokens beginnen (`mcp token add --policy-from TOKEN`). CLI und GUI teilen sich die Kernfunktionen
  (`policy.with_section`, `reset_policy`, `reset_changes`, `mcp_tokens.add_token`, `copied_policy`,
  `set_token_policy`, `reset_token_policy`, `revoke_token`); die Ausgabe der CLI bleibt gleich.
- `2026-10-16 21:52 UTC` · `v3.1.0` **Security > Prüfprotokoll...: jede Option von `tools audit` per Maus** (W1'): die Zeilen des Audit-Logs, wie die
  CLI sie zeigt (gemeinsames `tools/audit_view.py`), Seite für Seite mit „Einträge pro Seite“, „Neuere“ und
  „Ältere“; „Details“ (`--details`); „Unversehrtheit prüfen“ (`--verify`) mit dem Ergebnis in einfachen Worten;
  „Archivieren...“ (`--archive`) nach einer Rückfrage, nichts wird gelöscht; und der Reiter „Übersicht je Aufrufer“
  (`--summary`). Prüfung, Archivieren und Übersicht laufen im Hintergrund. `AuditLog.entries` nimmt einen Versatz,
  und `AuditLog.count` nennt die Größe, zum Blättern.
- `2026-10-16 21:52 UTC` · `v3.1.0` **Security > Verbindungen zu KI-Apps (MCP)...: jede Aktion von `mcp config`, `mcp serve --transport http` und
  `mcp token` per Maus** (W1'): die Einträge für Claude Code, Claude Desktop (mit dem Pfad seiner
  Konfigurationsdatei) und VS Code, jeder mit einer Schaltfläche zum Kopieren; „In Claude Desktop eintragen...“ zeigt
  die Datei, ob es sie gibt, die Änderung, die Einträge, die bleiben, und die Sicherung, fragt zuerst und schreibt
  genau das (`mcp_server.plan_claude_desktop_config`, eine inzwischen geänderte Datei wird abgelehnt); der lokale
  HTTP-Server (Adresse, Port, Container-Bindung) als Kindprozess der GUI mit dem eigenen Einstieg und den Ablehnungen
  der CLI, Adresse, Zustand und Ausgabe zu sehen, gestoppt auf Wunsch oder wenn das Framework nach einer Rückfrage
  schließt („Nein“ lässt es offen), indem seine Eingabe geschlossen wird; so endet er auf jedem System wie bei
  Strg+C, auch unter Windows ohne Konsole (`mcp_server.stop_when_input_ends`; Strg+Pause oder SIGTERM folgt erst
  nach 5 Sekunden, ein sofortiges Ende nach 15); und die Liste der Tokens (Hinzufügen, auch als Kopie der Berechtigungen eines
  anderen Tokens, Rotieren, Widerrufen, Zurück auf nur lesen, Berechtigungen). Ein Token wird einmal gezeigt, direkt
  nachdem es angelegt oder rotiert wurde.
- `2026-10-16 21:52 UTC` · `v3.1.0` **Tools > Hinweis zu Deep Ingest... und die Art eines KI-Ordners** (W1'): der Deep-Ingest-Hinweis hat einen eigenen
  Eintrag und lässt sich jederzeit lesen (`tools crawl-notice`; bestätigt auf das Ja der Person, „Nein“ ist
  vorgewählt, mit der Funktion der CLI `crawl_notice.acknowledge_and_audit`); der Modul-Assistent zeigt ihn vor der
  Prüfung der Wissensdatenbank. Tools > Folders the AI May Use... > Add folder... fragt, was im Ordner liegt
  (Modell-Dateien, Datensatz-Dateien oder beides: `tools folders add --kind`).
- `2026-10-16 21:18 UTC` · `v3.1.0` **Security > Anmeldeübersicht...: jeder Weg von `ditto login`, `ditto logout` und `ditto auth status|methods` mit
  der Maus** (W1'): Ein Fenster zeigt die Anmeldung aller Anbieter auf einmal (Verfahren, Quelle, Konto oder die
  letzten vier Zeichen eines Schlüssels, Zustand, Dittos Anbieter markiert) und wie der Tresor geschützt ist, mit
  seiner Datei; **Alle prüfen** führt im Hintergrund die kostenlose Prüfung jedes Anbieters mit Zugangsdaten aus
  (`--check`); der Reiter **Alle Anmeldeverfahren** listet die Verfahren jedes Anbieters mit ihren
  Umgebungsvariablen und Anmerkungen. Wer einen Anbieter wählt, sieht sein Anmeldefeld mit einem eigenen Feld
  **Serveradresse**: Eine dort eingegebene (oder von den KI-Einstellungen übergebene) Adresse wird nur für diesen
  Anbieter gemerkt und nicht mehr nur über die KI-Einstellungen, die den Anbieter dabei auch zu Dittos machten
  (`login --base-url`). Die Schlüsselkarte nennt die Umgebungsvariablen und die Anmerkung des Verfahrens und bietet
  **Den Schlüssel aus <VARIABLE> im Tresor speichern** an, solange eine gesetzt ist (`login --from-env`, vorher
  geprüft, außer du nimmst den Haken weg; neu `SignIn.env_variable()` / `SignIn.env_key()`, die auch die CLI
  aufruft); ein Server ohne Anmeldung (Ollama, `custom` ohne Schlüssel) hat **Vergessen** (`logout`: die gemerkte
  Adresse und das gemerkte Verfahren). Vor dem Abmelden oder Vergessen fragt es („Nein“ ist vorgewählt). Das
  Framework liest, speichert und übergibt nie Zugangsdaten eines Claude-Abos und startet nie den Befehl claude.
- `2026-10-16 21:18 UTC` · `v3.1.0` **Security > Schlüsselspeicher...: `ditto auth storage` und `ditto auth rotate-key` mit der Maus** (W1'): wie der
  Tresor geschützt ist und seine Datei, auch während er funktioniert (bisher zeigte die GUI das nur, wenn er
  scheiterte); **Anders schützen** wechselt zwischen dem Schlüsselbund des Betriebssystems (neu als Wahl in der GUI,
  so braucht der Weg zurück zum Schlüsselbund die CLI nicht mehr), einem Credential-Helper mit seinem Befehl, einer
  Passphrase und der unverschlüsselten Schlüsseldatei (nach der Bestätigung und der Frage der CLI, „Nein“ ist
  vorgewählt); **Schlüssel erneuern...** fragt vorher („Nein“ ist vorgewählt). Der Tresor wird im Hintergrund mit
  denselben Kernfunktionen wie in der CLI neu verschlüsselt.
- `2026-10-16 21:18 UTC` · `v3.1.0` **Security > Geheimnisse...: `secrets list` und `secrets set` mit der Maus** (W1'): die Namen, die das Framework
  liest (`hf_token`, `qdrant_api_key`, die Schlüssel der Community-Pakete), und jeder gespeicherte Name mit
  „gespeichert“ oder „nicht gespeichert“ und wofür, nie ein Wert; **Ein Geheimnis setzen** nimmt einen Namen aus der
  Liste oder einen anderen Namen und den Wert zweimal in verdeckten Feldern. CLI und Fenster rufen dasselbe neue
  `Core/secret_entries.py` auf (`store_secret`, `secret_entries`; die Ausgabe der CLI bleibt gleich): Im Speicher
  `ephemeral` sagen beide, dass nichts gespeichert wurde, und ebenso Security > Set OpenAI API Key, das dort
  „gespeichert“ meldete.
- `2026-10-16 23:00 UTC` · `v3.1.0` **Tab Deployment: jede Option von `deploy package` und `deploy run` mit der Maus** (W1', GUI-Parität): **Nur Paket
  erstellen…** erstellt das Paket des ausgewählten Builds für das gewählte Profil, ohne ein Board zu kontaktieren, mit
  Docker-Images für ein Board ohne Netz, wenn du Docker ankreuzt, und **Anderer Build oder Modelldatei…** fügt der
  Build-Liste jeden Build-Ordner und jede Modelldatei hinzu (auch die CLI nimmt jeden Pfad); der
  Ordnerdialog öffnet sich beim Ausgabeordner wie für jedes Golden Artifact, und die Meldung nennt den vollen Pfad des
  Pakets oder den Grund und den nächsten Schritt (`llm-cli deploy package`, derselbe Schritt im Kern). **Vorhandenes
  Paket deployen…** lädt ein früher erstelltes ZIP hoch (`deploy run PACKAGE_PATH`). Die neuen Felder **Port**,
  **Name** und **Auf das Board warten** sind `--port`, `--label` und `--wait` für beide Deploy-Schaltflächen. Der
  Host-Schlüssel des Boards wird jetzt im Hintergrund gelesen und sein Fingerabdruck mit „Nein“ als Vorgabe gezeigt; ein
  fehlgeschlagenes Paket bei **Deploy to Target** sagt, warum; die Erfolgsmeldung nennt den vollen Pfad des Pakets, wie
  oft das Deployment auf das Board gewartet hat, und den Namen des vertrauten Boards.
- `2026-10-16 23:00 UTC` · `v3.1.0` **Tab Builder > Scan / Import...: jede Option von `llm-cli scan` mit der Maus** (W1', GUI-Parität): **Scan Local
  Host** führt jetzt den Schritt der CLI aus, die Python-Probe, und speichert das Ergebnis als Probe dieses Rechners
  (Probe-ID `local`, die KI-Clients und Ditto nennen), mit seinen Hinweisen und der Warnung „Probe noch einmal laufen
  lassen“ im Protokoll; **Lokalen Rechner mit dem Ersatz-Skript scannen** (`--script`), **Lokalen Rechner scannen
  und Profil speichern unter...** (`--output`; eine `.json`-Datei bekommt die JSON-Ansicht, `--json`) und beides
  zusammen sind neu.
  **Remote Scan via SSH...** bekommt die Felder **Port** und **Name** und schreibt wie `scan --device` den Eintrag des
  Boards als vertraut und gekoppelt (im Audit-Log), so dass das Board in der Benchmark-Liste erscheint und
  KI-Deployments es nennen können; CLI und GUI teilen einen Schritt im Kern (`scan_steps.scan_device`). **Import from
  File** fragt nach dem Namen des Boards (`--label`).
- `2026-10-16 20:29 UTC` · `v3.1.0` **Build > Targets…** (GUI-Parität, jede CLI-Aktion mit der Maus): jedes Target mit seiner ID (dem Wert für
  `--target`), Name, Architektur, Boards, Formaten und Unterstützungsgrad, oder „keine Fähigkeiten angegeben“ (oder dass
  sein Fähigkeiten-Block ungültig ist), aus der Abfrage von `llm-cli targets list`. **Target prüfen** (dort und neben
  der Target-Liste des Builders, neben der neuen Schaltfläche **Targets…**) prüft das gewählte Target wie `llm-cli
  targets validate`, über eine Kernfunktion (`TargetManager.validate`, die jetzt auch die CLI aufruft), mit frisch
  gelesener `target.yml`, und nennt jeden Schemafehler mit seinem Feld. Dieselbe Prüfung läuft, nachdem der
  Modul-Assistent ein Target angelegt hat und nach der Installation eines Targets aus dem Community Hub, und ihr
  Ergebnis wird angezeigt.
- `2026-10-16 20:29 UTC` · `v3.1.0` **Build > Build-Verlauf…**: jeder Build jedes Programms (GUI, CLI, MCP-Server), alle wie `llm-cli build status
  --all`, auch gescheiterte, abgebrochene, unterbrochene und wartende; **Details anzeigen** (oder ein Doppelklick)
  zeigt einen Build wie `build status REQUEST_ID`: seine Anfrage mit Fehlern und Hinweisen, jeden Versuch mit seinem
  Ausgabeordner (voller Pfad) und Fehler und die Korrekturvorschläge der KI-Clients, als KI-generiert markiert. CLI und
  Fenster lesen eine Abfrage (`orchestrator/Core/build_history.py`). Die Statusleiste nennt für Builds anderer
  Programme jetzt dieses Fenster statt eines Befehls.
- `2026-10-16 20:29 UTC` · `v3.1.0` **Datei > Einstellungen…**: die wirksamen Einstellungen und woher jeder Wert kommt, Geheimnisse geschwärzt (wie
  `llm-cli config show`), und die Repository-Überschreibungen mit der Variablen, zu der jede wird, zum Hinzufügen und
  Entfernen (wie `llm-cli config repos`; Entfernen fragt zuerst, „Nein“ ist die Vorgabe). Beide nutzen ein Kernmodul
  (`orchestrator/Core/settings_view.py`), das jetzt auch die CLI aufruft; ein Speichern, das scheitert, lässt die
  Einstellung auch im laufenden Programm unverändert.
- `2026-10-16 20:29 UTC` · `v3.1.0` **Der Builder bietet, was die CLI bietet**: Ein Target ohne Fähigkeiten bekommt jedes Format von `--format` (nicht
  nur GGUF, RKLLM und RKNN), mit dem Hinweis, dass seine Boards, Formate und Quantisierungen nicht geprüft werden (für
  ein Target mit ungültigem Fähigkeiten-Block sagt der Hinweis das, und **Target prüfen** nennt jeden Fehler); die
  Optimierungsstufe `FAST`; eine Liste **Priorität** (`--priority`, Vorgabe normal; ein fehlgeschlagener kritischer
  Build beendet die Pipeline).
- `2026-10-16 20:29 UTC` · `v3.1.0` **Modul-Assistent: Beschreibung und Anbieter und Modell für eine Analyse**: Die Hardware-Seite hat ein Feld
  **Beschreibung** (`llm-cli module create` fragt danach; leer ergibt „Target for <Name>“). Nur du füllst es aus: Bei
  einem Modul, an dem eine KI mitgewirkt hat, steht deine Beschreibung vorn, und der Hinweis des Frameworks, dass das
  Modul KI-generiert und ungetestet ist, folgt. Die erste Seite bietet Anbieter und Modell **nur für diese Analyse**
  (`module generate-ai --provider --model`): Ditto läuft damit über `DittoManager.for_run`, das jetzt auch `generate-ai`
  in der CLI nutzt, und die gespeicherten KI-Einstellungen bleiben unverändert. `for_run` nutzt dieselbe Prüfung
  des Anbieters und dieselbe Überlagerung der Einstellungen wie die Wahl für eine Frage im Chat-Bereich und Ditto >
  Bewertung... (`orchestrator/Core/ai_override.py`): ein Code-Weg für jede solche Wahl.
- `2026-10-16 20:19 UTC` · `v3.1.0` **Ditto > Lokale Laufzeit...: jeder Befehl `llm-cli ditto runtime` mit der Maus** (W1'): Ein Fenster zeigt, was
  `ditto runtime status` zeigt (Hardware, Betriebsart, der Build in Gebrauch und seine Prüfungen, Probleme und der Rat
  zum Neubau, der Plan für den eigenen Build, das fertige Archiv, der Server mit Adresse, Modell und Kontext, das
  empfohlene und das gewählte Modell, die Protokolldatei), und erledigt `install` (**llama-server bauen...** mit
  GPU-Backend, Ort des Builds und Compile-Jobs; **Offizielles fertiges Archiv installieren...** mit „Noch einmal
  herunterladen“), `ensure` (Betriebsart Automatisch, Direkt oder In Docker, dieselben Build-Optionen und das
  Modell-Angebot danach mit Größe und Lizenz, ohne Haken wie `--no-model`), **Starten** (Modellstufe oder die
  Empfehlung, Kontextlänge, Entladen im Leerlauf; das früher gewählte Modell wird genannt) und **Stoppen**, **Build
  importieren...** und **Build exportieren...**, **Ältere Builds entfernen...** (der Lösch-Dialog mit der ganzen
  Liste, nichts angehakt, „Nein“ als Vorgabe), **Quellcode exportieren...** (mit optionalem Spiegel) und **Quellcode
  importieren...**. Es laufen dieselben Kernfunktionen wie in der CLI (die Status-Übersicht, das Modell-Angebot und
  die llama.cpp-Festlegung sind jetzt Kernfunktionen, die auch die CLI aufruft; ihre Ausgabe bleibt gleich); Builds,
  Downloads, Docker und der Serverstart laufen im Hintergrund mit einer Fortschrittszeile und Abbrechen, wo sich der
  Befehl unterbrechen lässt; jede Frage der CLI wird mit denselben Worten und „Nein“ als Vorgabe gestellt (auch die
  vor dem Holen des festgelegten Quellcodes); in der ganzen GUI läuft immer nur eine Aufgabe der Laufzeit. Der Bereich
  „Dittos lokaler Server“ (hier und in den KI-Einstellungen) lehnt die installierte Art nicht mehr ab: **Prüfen und
  reparieren...** prüft sie und installiert sie nur neu, wenn sie sich nicht nutzen lässt (zum Beispiel ein alter
  llama.cpp-Build nach einem Update), und Installieren und Wechseln nehmen jetzt die Build-Optionen mit; der Wechsel
  behält die Platzprüfung und das vollständige Entfernen der alten Art. Sein neuer Knopf **Status und mehr...** öffnet
  das Fenster aus den KI-Einstellungen. Ein gestoppter lokaler Server und ein abgelehntes Holen des Quellcodes nennen
  jetzt neben dem Befehl auch den Weg in der GUI.
- `2026-10-16 21:23 UTC` · `v3.1.0` **Tools > Knowledge Snapshots... sagt vorher, ob der nächste Snapshot passt, und zeigt den Speicher in jedem
  Zustand** (W1'): Die Zeile zur Festplatte sagt jetzt mit den Worten von `llm-cli knowledge snapshots`, wenn der
  nächste Snapshot (etwa so groß wie der neueste) nicht passen würde, sodass Deep Ingest, eine Wiederherstellung und ein
  Paket-Import abgelehnt würden, oder nur wenig Platz ließe. Die Zeile zum Speicher erscheint in jedem Zustand, so wie
  `llm-cli knowledge storage` ihn zeigt (Qdrant Edge mit seinem Ordner, der alte Speicher mit seinem Grund, ein
  Qdrant-Server, Qdrant Edge, das sich nicht laden lässt), und **Jetzt umwandeln** wird auch vor dem ersten Versuch
  angeboten, unter der Bedingung von `llm-cli knowledge storage convert`. CLI und Fenster rufen dieselben neuen
  Kernfunktionen auf (`knowledge_snapshots.snapshot_disk`, `migration.storage_status`, `storage_lines` und
  `convert_refusal`); die Ausgabe der CLI bleibt gleich, außer bei einem eingestellten Qdrant-Server (siehe Behoben).
- `2026-10-16 21:23 UTC` · `v3.1.0` **Tools > Wissensquellen...: jede Quelle der Wissensbasis per Maus** (W1'): Ein neues Fenster listet jede Quelle mit
  ihrer Art, der Lizenz und dem Urheberrechtshinweis, die sie zeigt, und was ein Wissenspaket von ihr mitnähme (voller
  Text, Link und kurze Fakten, nicht exportiert) und warum, mit einem Filter nach Art (Webseiten, Seiten aus
  Wissenspaketen, Dokumente des Frameworks, sonstige). Es liest die Liste im Hintergrund über das neue Kernmodul
  `knowledge_sources`, das auch `llm-cli knowledge sources` nutzt, sodass beide dieselben Worte zeigen. Die Verdrahtung
  des Menüs liegt in `orchestrator/gui/menus/knowledge.py`, dessen `CLI_PATHS` den Mausweg jedes `knowledge`- und
  `zoo`-Befehls nennt.
- `2026-10-16 21:23 UTC` · `v3.1.0` **Community Hub: jede Aktion von `llm-cli zoo` per Maus** (W1'): **Details...** (oder ein Doppelklick) zeigt, was
  `zoo show` zeigt (Lizenz, Vertrauensstufe, installierter Ordner, Download-Adresse, Größe, sha256, die `recipe.yml`
  eines installierten Rezepts); **Import file...** nimmt eine Passphrase (nie gespeichert oder angezeigt) und die
  Schlüsseldateien der einzigen Absender, die angenommen werden, wie `zoo install --file --passphrase / --from`;
  **Installierte Pakete prüfen** und **Paketdatei prüfen...** führen `zoo verify` ohne und mit Datei aus;
  **Exportieren...** exportiert jeden Target-Ordner (auch einen vorhandenen oder installierten), einen fertigen Build
  oder die Wissensbasis mit ihrer Paket-ID, offen oder an die Schlüssel in Schlüsseldateien bzw. mit einer Passphrase
  verschlüsselt, in einen Ordner deiner Wahl; **Meine öffentlichen Schlüssel...** zeigt `zoo keys` mit Kopieren und
  Speichern.... Jede ruft die Kernfunktion der CLI auf (neu: `CommunityManager.details`, `exportable_targets`,
  `read_public_key_files`, `needs_passphrase`), im Hintergrund; Fragen behalten „Nein“ als Vorgabe, und ein
  verschlüsseltes Paket wird nie eingereicht.
- `2026-10-16 21:39 UTC` · `v3.1.0` **Ditto > Lokale Modelle...: `llm-cli ditto models list` und `download` mit der Maus** (W1'): jede Stufe von
  Dittos festgelegtem Katalog mit Datei, Größe, Lizenz, ob sie heruntergeladen (und geprüft) ist, und ihrem Hinweis
  (empfohlen für diesen Computer, gewählt, auf Wunsch, nicht festgelegt), dem Grund der Empfehlung und dem vollen
  Modellordner; **Empfohlenes Modell herunterladen...** oder **Ausgewähltes herunterladen...** nach der Frage der CLI
  (Repository, Datei, Lizenz, Größe, Ordner; „Nein“ als Vorgabe), im Hintergrund mit Fortschritt und **Abbrechen** (der
  Teil bleibt für die Fortsetzung). Der empfohlene Download nimmt die Empfehlung, die das Fenster zeigt (mit der Liste
  im Hintergrund gelesen), damit keine Hardware-Prüfung im GUI-Thread läuft. Die Zeilen des Katalogs und das Modell
  eines Downloads sind Kernfunktionen, die auch die CLI aufruft (ihre Ausgabe bleibt gleich). Die Installationsfrage
  der Laufzeit in den KI-Einstellungen nennt dieses Fenster statt des CLI-Befehls. Ein Download ist eine Aufgabe von
  Dittos lokaler Laufzeit: Er wartet, solange in Ditto > Lokale Laufzeit... oder in den KI-Einstellungen ein Build,
  ein Serverstart oder ein anderer Download läuft, und diese warten auf ihn.
- `2026-10-16 21:39 UTC` · `v3.1.0` **Ditto > Bewertung...: `llm-cli ditto eval` mit der Maus** (W1'): Arten und Retrieval-Varianten (fused, rerank),
  einzelne Fälle, eine andere Falldatei, Läufe pro Fall, mehrere lokale Stufen, oder Anbieter, Modell und Denkaufwand
  nur für diesen Lauf (die gespeicherten KI-Einstellungen bleiben unverändert); eine Frage vor dem Lauf sagt, was
  aufgerufen wird und ob es Geld kostet, auch wenn die Ersatzkette der KI-Einstellungen einen Cloud-Anbieter nennt, und
  dass Retrieval seine Modelle bei der ersten Verwendung herunterlädt („Nein“ als Vorgabe); eine Stufe, die noch nicht
  heruntergeladen ist, wird mit einem Hinweis auf Ditto > Lokale Modelle... abgelehnt (ihr Start würde zuerst deinen
  Server stoppen); ein Lauf mit lokalen Stufen ist eine Aufgabe von Dittos lokaler Laufzeit und wartet, solange eine
  andere läuft; der Lauf geht im Hintergrund mit Fortschritt und **Abbrechen** (vor dem nächsten Versuch;
  Abbrechen während der Aufnahme lädt keinen Reranker), das Fenster zeigt die Tabellen der CLI, und **Bericht
  speichern...** schreibt ihren JSON-Bericht. Der Lauf selbst (Auswahl der Fälle, die Schleife über die Stufen mit dem
  Wiederherstellen des Servers, die Retrieval-Läufe, die Tabellen und der Bericht) liegt jetzt in
  `orchestrator/evals/eval_run.py`, das auch die CLI aufruft; ihre Ausgabe und Exit-Codes bleiben gleich, nur wird ein
  Server von dir, den eine Stufe ersetzt hat, jetzt auch gemeldet, wenn der Lauf früher endet (eine spätere Stufe, die
  in der CLI nicht startet, Abbrechen im Fenster).
- `2026-10-16 21:39 UTC` · `v3.1.0` **Chat-Bereich: Optionen für eine Frage** (W1', `llm-cli ditto ask --no-tools/--provider/--model` mit der Maus):
  **Optionen für diese Frage** über dem Nachrichtenfeld bieten **Ohne Werkzeuge antworten**, einen Anbieter und ein
  Modell nur für die nächste Frage. Die gespeicherten KI-Einstellungen bleiben unverändert (die Frage geht an einen
  Ditto mit diesen Werten über den Einstellungen, `orchestrator/Core/ai_override.py`, das den Anbieter auch wie die CLI
  prüft), der Bereich sagt, was die Frage verwendet hat, und die Optionen werden nach dem Senden zurückgesetzt; Feed,
  Fragen und Freigaben arbeiten wie bisher.
- `2026-10-16 15:23 UTC` · `v3.1.0` **`llm-cli knowledge storage` und der alte Speicher der Wissensbasis in der Löschliste**: `llm-cli
  knowledge storage` zeigt, wo die Wissensbasis liegt, wann eine ältere umgewandelt wurde (wie viele Auszüge, was
  geprüft wurde) oder warum ihre Umwandlung fehlschlug, und den alten Ordner mit vollem Pfad und Größe; es liest nur den
  Eintrag, und seine erste Zeile nennt den Speicher, der wirklich genutzt wird. `convert` und **Tools > Knowledge
  Snapshots... > Umwandlung erneut versuchen** in der GUI (im Hintergrund) versuchen die Umwandlung sofort erneut.
  `delete-old` und **Tools > Knowledge Snapshots... > Alten Speicher löschen...** in der GUI zeigen den alten Ordner
  nach seiner Umwandlung und löschen ihn erst nach deinem Ja (Papierkorb oder endgültig; "Nein" ist die Vorgabe; im
  Audit-Log als `old_store_deleted`); nichts löscht ihn von selbst, und eine KI kann es nie. Mojo Oracle meldet eine
  fehlgeschlagene Umwandlung (mit dem Grund und beiden Wegen zum neuen Versuch) und einen alten Ordner, der noch da
  ist.
- `2026-10-16 08:50 UTC` · `v3.1.0` **Ein Deployment sagt dir, wenn ein alter Qdrant-Sidecar auf dem Board ist**: Pakete mit Docker-Images früherer
  Versionen starteten den Container `qdrant-sidecar`, den nichts mehr nutzt. Nach einem erfolgreichen Deployment
  (`llm-cli deploy run`, das Deployment-Fenster, das KI-Tool `deploy_to_device`) schaut das Framework mit `docker ps`
  (höchstens 20 Sekunden lang), ob er noch auf dem Board ist, und sagt dann, ob er läuft oder gestoppt ist und wie du
  ihn dort entfernst. Mojo Oracle zeigt für dieses Board eine Zeile aus dem letzten Deployment. Das Framework stoppt
  oder entfernt den Container nie.
- `2026-10-16 01:03 UTC` · `v3.1.0` **Wohin fertige Modelle kommen: der Ausgabeordner und ein Speichern-Dialog** (achte Runde, Antwort 3): fertige
  Builds (Golden-Artefakte) werden im Ausgabeordner gespeichert (Einstellung `output_dir`, Standard `~/llmcf/output`;
  unter Windows in deinem Benutzerordner), den du einmal mit **File > Output Folder...** oder `llm-cli config
  output-folder PFAD` festlegst, zum Beispiel auf einen Ordner auf einer großen zweiten Platte; eine KI kann ihn nicht
  ändern. Ist ein Build fertig, den du in der GUI gestartet hast, öffnet sich für jedes Golden-Artefakt der
  Ordnerdialog des Systems im Ausgabeordner: OK speichert es dort oder in dem Ordner, den du wählst; Abbrechen
  speichert nichts woanders und löscht nichts, der Build bleibt im Build-Ordner des Frameworks (Einstellung
  `build_dir`), und **Speichern…** im Tab „Deployment“ oder `llm-cli build save` speichert ihn später. `llm-cli build
  start --output PFAD` (an einem Terminal ohne diese Angabe: eine Frage mit dem Ausgabeordner als Vorgabe, `-` lässt
  ihn im Build-Ordner); ohne Terminal, und für Ditto und MCP-Clients, kommen Builds in den Ausgabeordner. Speichern
  benennt auf derselben Platte um; auf eine andere Platte wird jede Datei kopiert, per sha256 geprüft und erst dann
  aus dem Build-Ordner entfernt (einem Link wird nie gefolgt; fehlt etwas in der Kopie, nennt das Ergebnis es, und
  der Build-Ordner behält seine Kopie); vorher wird der freie Platz geprüft, belegte Namen bekommen `-2`, und
  Systemordner (unter Windows auch die Programmordner, ProgramData, die Wiederherstellungs- und Startordner und der
  Papierkorb jeder Platte), der Programmordner, der Build-Ordner und der persönliche Ordner werden abgelehnt (als
  Ausgabeordner auch ein Ordner, der einen davon enthält, wie dein Home-Ordner). Der Tab „Deployment“,
  `deploy list-artifacts` und `list_artifacts` listen den Ausgabeordner, den Build-Ordner (frühere Builds bleiben
  dort), frühere Ausgabeordner, nachdem du ihn geändert hast, und die Ordner, in die du gespeichert hast;
  `start_build` sagt einer KI, wohin der Build kommt.
- `2026-10-16 01:03 UTC` · `v3.1.0` **Gleiche Builds werden vor dem Bauen genannt** (achte Runde, N11): `check_build_request` (`earlier_builds`, mit
  einem Hinweis) und das Build-Formular der GUI melden einen fertigen Build mit zu 100 % denselben gewählten
  Optionen: das Modell und sein genauer Commit (ein lokales Modell über Name, Größe und Zeit jeder Gewichtsdatei),
  das Target und der sha256 seines Ordners, Board, Format, Quantisierung, Importance-Matrix und Kalibrierdaten,
  Optimierung, Kontextlänge, GPU-Nutzung und Aufgabe. Andere Gewichte oder eine andere Quantisierung sind nie gleich.
  Du nimmst ihn oder baust noch einmal (**Den vorhandenen Build nehmen** / **Noch einmal bauen** / **Abbrechen**);
  die Frage von `start_build` sagt, wenn sie einen gleichen Build noch einmal baut. Nichts wird von selbst
  übersprungen. Jeder Build hält seine Optionen in `build_info.json` fest (`build_options` mit ihrem sha256).
- `2026-10-16 01:03 UTC` · `v3.1.0` **Platzprüfung vor jedem Wissens-Snapshot und ein Snapshot vor jedem Import eines Wissens-Packs** (achte Runde,
  Antwort 2, N13): bevor ein Snapshot angelegt wird, wird seine Größe geschätzt. Passt er neben der Reserve, die immer
  frei bleibt, nicht hin, wird kein Snapshot angelegt, und die Änderung läuft nicht (Deep Ingest, eine
  Wiederherstellung, ein Pack-Import, die Aufnahme der eigenen Dokumente des Frameworks); ein „trotzdem weiter“ gibt es
  nicht. KI-Clients bekommen vor der Frage den Blocker `snapshot_no_room` mit deiner Handlung; die GUI bietet
  **Knowledge Snapshots...** an, um Snapshots zu löschen oder zu exportieren. Passt er, lässt aber wenig Platz, eine
  Lagewarnung (`disk_tight`). Ein Import eines Wissens-Packs sichert die Wissensbasis jetzt zuerst (`pre_pack_<Zeit>`);
  ohne Platz wird nichts aufgenommen, und das Pack wird später aufgenommen. Ein Pack, das sich noch nicht aufnehmen
  lässt, wird beim nächsten Start ohne weiteren Snapshot noch einmal versucht, und ein belegter Name bekommt `-2`, so
  wird nie ein Snapshot überschrieben. Die Wissenszeile von Mojo Oracle (mit Ort, Grund und dem Hinweis, dass nur deine
  Liste Platz schafft) und `llm-cli knowledge snapshots` zeigen, was die Snapshots im Vergleich zum freien Platz
  belegen. Mojo prüft auch den freien Platz des Build-Ordners des Frameworks. Nichts wird von selbst gelöscht.
- `2026-10-15 21:27 UTC` · `v3.1.0` **Löschen mit der vollen Liste, und der Papierkorb** (Delegationsentwurf 3.10): Jedes
  Löschen von etwas, das du sehen kannst, fragt zuerst im eigenen Fenster des Frameworks (der Lösch-Dialog der GUI oder
  eine Tabelle und eine Frage im Terminal) und nennt jedes Teil mit Namen, vollem Pfad oder Docker-ID, Dateinamen,
  Größe und was es ist; „Nein“ ist die Vorgabe. Wo du aus einer Liste wählst, ist nichts angehakt, die Liste wird aus
  genau dem Angehakten neu gebaut (ihr Hash wird als `deletion_sha256` auditiert), und die Schaltfläche nennt Anzahl und
  Größe. Löschen verschiebt Dateien und Ordner zunächst in den Papierkorb (`.trash` in ihrem Datenordner; ein
  Verschieben auf eine andere Platte wird abgelehnt, nie kopiert). Nichts verlässt den Papierkorb von selbst: Nach
  `trash_retention_days` (Vorgabe 14, von einer KI nicht änderbar) erinnert er nur. **File > Trash...** und
  `llm-cli trash list|restore|empty` stellen Einträge wieder her oder löschen die angehakten endgültig; kein Tool leert
  den Papierkorb, und keine KI erreicht die Papierkorb-Ordner. Die optionalen Tools `list_trash` und
  `restore_from_trash` (verborgen, bis du sie freigibst) zeigen einer KI den Papierkorb mit Namen und stellen nur
  wieder her, was sie selbst löschen wollte. Wissens-Snapshots löschst du mit `llm-cli knowledge snapshots
  prune|delete` oder unter **Tools > Knowledge Snapshots...** (Kästchen zum Anhaken), oder du exportierst sie mit
  `knowledge snapshots export NAME... --to ORDNER` (jede Kopie per sha256 geprüft; ein Export löscht nie). **Tools >
  Framework Build Images...** listet die Docker-Images des Frameworks zum Anhaken, wie `llm-cli doctor --fix --tier 2`;
  der Selbstheilungs-Dialog für eine volle Docker-Platte öffnet es. `llm-cli doctor` sagt, wo Docker seine Images ablegt
  und wie viel die Images des Frameworks belegen; diesen Ordner zu verlegen ist ein Schritt für Administratoren
  ([Container-Einrichtung](docs/Container_Setup_DE.md#10-wo-docker-images-ablegt)).
- `2026-10-12 17:38 UTC` · `v3.1.0` **Der Faktenkatalog und die Einordnung je Tool** (Delegationsentwurf 4.1-4.6, `orchestrator/tools/ facts_catalog.py`,
  Texte in `orchestrator/utils/l10n_facts.py`): Jeder Befund vor einer Rückfrage hat eine feste Art. Harte Hindernisse
  (volle Platte, Offline-Modus, ein nicht gekoppeltes Board oder ein geänderter Host-Schlüssel, ein Modell mit
  Bedingungen ohne Zugang, der nicht gelesene Hinweis zu Deep Ingest, ein zurückgezogenes Pack, ...) lehnen vor jeder
  Rückfrage ab, mit ihrem Grund-Code, einem nächsten Schritt für die KI und, getrennt davon, dem, was die Person tun
  kann; ein Hindernis, das eine KI beheben kann, nennt das Tool, das es behebt. Situationshinweise (knapper
  Speicherplatz, ein großer Download, knapper oder zu kleiner Arbeitsspeicher, viele Seiten, ein ungetestetes Modul,
  eine ersetzte Board-Laufzeit; nie die Zahl der Wissens-Snapshots, die keine Grenze haben) bringen eine Regel für eine
  KI mit; Sicherheits- und Rechtshinweise (Pickle-Gewichte, ein Basis-Image außerhalb der Docker Official Images oder
  nicht gepinnt, Hersteller-Downloads über der weichen Grenze, ein ungeprüftes oder Community-Target, der erste Build
  von KI-Build- Code, ein nicht vertrauenswürdiges Modell nativ auf einem Board oder in der Sandbox, die die Person
  nicht für KIs erlaubt hat (`bench_untrusted_sandbox_ok`), Signieren als die Person, Modelle mit Bedingungen, Lizenzen)
  bleiben immer bei der Person, ein Basis-Image außerhalb der Docker Official Images auch nach einem bestätigten Build
  damit, und Fakten, die sich nicht prüfen ließen, sind der Sicherheitshinweis `facts_unknown`, nie „kein Problem“ (die
  Person liest in klaren Worten, was nicht geprüft werden konnte, nie einen internen Code). Builds, Rezept-Builds,
  Downloads, Pack-Importe und -Exporte, Deep Ingest, Deployment-Pakete und Deployments, die Board-Tools, die lokale
  Laufzeit, Benchmarks, das Erstellen von Modulen und Einstellungen melden sie. Eine Entscheidung ist an den
  Entscheidungs-Digest der Fakten gebunden, der freien Speicher und Byte-Zahlen auslässt; ein Build oder Download unter
  einem Dauerauftrag (und später einer Vollmacht) nutzt nur den Commit, den sein Nachschlagen ermittelt hat (Hindernis
  `commit_required`, wenn Hugging Face nicht gefragt werden konnte). Die Sicht der KI auf die Fakten
  (`delegation.ai_view`) enthält nie einen Fakt, den nur die Person sieht. Die Codes der Hinweise sind feste Bezeichner.
- `2026-10-12 10:42 UTC` · `v3.1.0` **Ein Smoke-Test mit einem echten Client** (`scripts/mcp_client_smoke.sh`, Prüfung `scripts/mcp_smoke_check.py`):
  lässt Claude Code (`claude -p`, vier vorgegebene Prompts) in einer Wegwerf-Umgebung gegen den stdio-Server des
  Frameworks laufen (Home, Hugging-Face-Home, XDG-Ordner, Benutzerordner, Zugangsdaten nur im Speicher, das
  Null-Keyring-Backend, kein Fenstersystem; der Server läuft unter `env -i` und bekommt so keine Variable des Aufrufers)
  und prüft anhand der isolierten Audit-Datenbank, nie anhand der Antwort des Modells: die Client-Zeile, `get_status`,
  ein unbekanntes Argument, das mit Vorschlag abgelehnt wird, ein erklärter Alias, der bei einem Aufruf, der lief, und
  bei einem abgelehnten festgehalten und dem Client in beiden gezeigt wird (gelesen aus den Tool-Ergebnissen der
  JSON-Ausgabe des Clients), und ein Aufruf, der eine Bestätigung braucht und ohne Antwort nicht läuft (eine Frage an
  die Person oder ein Ende mangels Antwort; eine Ablehnung vor jeder Frage, etwa eine verweigerte Berechtigung, zählt
  nicht). Er endet mit 77 (übersprungen), wenn der claude-Befehl fehlt oder nicht angemeldet ist, liest, kopiert oder
  übergibt nie Claude-Zugangsdaten oder Tokens, löscht seinen temporären Ordner (samt dem Protokoll des Clients über den
  Server und dessen temporären Dateien) und braucht kein Docker; eine manuelle oder optionale CI-Prüfung (CONTRIBUTING,
  „Der Smoke-Test mit einem echten Client“).
- `2026-10-12 09:16 UTC` · `v3.1.0` **`start_recipe_build` und die Ressource `lcf://packs/index`** (MCP-Design T9): ein KI-Client baut ein
  installiertes Community-Rezept genau wie festgelegt (das Modell beim Commit des Rezepts, Target, Format, Board,
  Quantisierung, Importance-Matrix, Kontextlänge) über den zweistufigen Weg von `start_build` (dieselbe Frage,
  Speicherreservierung, Kontingente und derselbe Umfang für Daueraufträge; `BuildService.start_recipe`). Ein
  Kalibrierungsdatensatz wird nur genommen, wenn das Rezept einen nennt, und muss genau diese Datei sein; die Frage
  zeigt Importance-Matrix und Kontextlänge, und ein nach der Frage in irgendeinem Feld geändertes Rezept wird nicht
  gebaut. Die Ressource zeigt den zwischengespeicherten Index und die
  installierten Packs wie `list_packs`, nie aktualisiert.
- `2026-10-12 09:16 UTC` · `v3.1.0` **Ein bestätigter Build gibt den Build-Dauerauftrag für Packs frei, die unter einem installiert wurden**
  (MCP-Design 6.10): ein Target- oder Rezept-Pack, das eine KI unter einem Dauerauftrag installiert hat, wird
  erfragt, bis die Person einen Build davon im eigenen Fenster des Frameworks bestätigt (eine Antwort per
  Elicitation, die Nutzung eines Dauerauftrags oder „erlauben“ zählen nie); das Framework vermerkt diesen Build
  (`confirmed_builds.json` im Benutzerordner, signiert wie die Berechtigungsdatei: eine Handänderung, ein anderer
  Schlüssel oder eine fehlende Signatur zählt als keine Bestätigung), und der Build-Dauerauftrag deckt die folgenden
  Builds ab. Ein per
  Digest gepinntes Basis-Image außerhalb der Docker Official Images zählt, sobald ein Build mit genau diesem Image
  bestätigt wurde; ein Tag nie. Die Regelversion des Build-Dauerauftrags ist jetzt 2, Daueraufträge nach der
  engeren Regel verfallen. Bis zu diesem ersten bestätigten Build trägt die Frage den Sicherheitshinweis „erster
  Build“ (die Person sieht von einer KI erstellten oder installierten Build-Code einmal selbst, Entwurfsfrage Q1),
  auch für ein Hardware-Modul, das eine KI ohne das Ja der Person erstellt hat (gebunden an das sha256 seiner
  Definition: unter demselben Namen neu erstellt, wird es erneut gezeigt).
- `2026-10-12 09:20 UTC` · `v3.1.0` **Das Ende eines Deployments im Audit-Log**: Endet ein `deploy_to_device`-Job (erledigt, gescheitert oder
  abgebrochen), wird ein eigener Abschlusseintrag mit Job, Gerätenamen und Gerätezustand geschrieben, verknüpft mit dem
  `started`-Eintrag des Aufrufs.
- `2026-10-12 07:24 UTC` · `v3.1.0` **Optionale Tools `delete_artifact` und `restore_knowledge_snapshot`** (MCP-Entwurf T10): ein gebautes Modell
  (Ordner und Golden-ZIP) per ID und sha256 löschen oder die Wissensbasis als Job durch einen früheren Snapshot
  ersetzen. Beide zerstören etwas: standardmäßig verboten und verborgen, bis du sie freigibst (die ganze Klasse
  „extern“ zu erlauben genügt nicht), jeder Aufruf mit Frage, nie ein Dauerauftrag. Über ein Löschen entscheidest nur
  du im eigenen Fenster des Frameworks (Dittos Dialog oder Eingabeaufforderung, bei einem MCP-Client eine wartende
  Freigabe), nie im Formular des Clients, nie unter einem Dauerauftrag oder einer Vollmacht; die Registry lehnt jedes
  löschende Tool ab, das sich auf anderem Weg bestätigen ließe. Dieses Fenster nennt jedes Teil (den Ordner und sein
  Golden-ZIP) mit sprechendem Namen, vollem Pfad, Dateinamen, Größe und was es ist; eine KI sieht nur Bezeichnungen und
  Größen, und Dittos Kommandozeile ohne Terminal gibt nur den Aufruf und seine Argumente aus. Ein Löschen wird abgelehnt
  außerhalb des Ausgabeordners und des Build-Ordners des Frameworks (ein Modell, das du in einen anderen Ordner
  gespeichert hast, entfernst du selbst), solange ein Build irgendeines Programms des Frameworks in den Ordner
  schreibt oder
  dafür wartet, nachdem sich der Build geändert hat und wenn der Ordner nicht der ist, den die Frage nannte. Eine
  Wiederherstellung sichert immer zuerst die aktuelle Wissensbasis (`pre_restore_<Zeit>`), auch außerhalb von MCP,
  und löscht keinen Snapshot; sie bleibt außerhalb jeder Dauerfreigabe. `delete_artifact` verschiebt das Modell und
  sein Golden-ZIP in den Papierkorb, wo du sie wiederherstellen kannst (siehe „Löschen mit der vollen Liste, und der
  Papierkorb“).
- `2026-10-16 00:39 UTC` · `v3.1.0` **Der MCP-Server in einem Container, den du gebaut hast** (`llm-cli mcp serve --transport http --container`):
  bindet die Schnittstellen des Containers, und nur innerhalb eines Containers; benanntes Token, Host- und
  Origin-Prüfung bleiben gleich. Veröffentliche den Port nur auf dem Loopback des Hosts (`-p 127.0.0.1:8765:8765`).
- `2026-10-12 14:23 UTC` · `v3.1.0` **Das Framework in einem Container, auf deinem eigenen Computer gebaut**: Kein Framework-Image wird
  veröffentlicht oder geladen. `scripts/build_container_image.sh` (`make build`) prüft Docker, BuildKit und den
  Klon, stellt genau die Dateien bereit, die das Repository ausliefert, und baut `Docker Setup/Dockerfile` mit einem
  lokalen Tag (`lcf-framework:local`; ein Name mit Registry wird abgelehnt); danach zeigt es, wie du es startest. Das
  Dockerfile führt dieselbe Installation aus wie auf dem Rechner selbst (`install.sh`, das mit
  `LCF_CONTAINER_BUILD=1` nur die Docker-Engine und die Gruppe `docker` weglässt und `runuser` nutzt, wo `sudo`
  fehlt), auf Debian 13 slim per Digest, für einen Benutzer ohne Root-Rechte mit deinen IDs, mit den Quellen als nur
  lesbarer Build-Einbindung (kein Geheimnis in einer Schicht) und allem Persönlichen im Volume `/data`
  (Einstellungen, Tresor, Audit-Log, Tokens, Modelle, Builds, Datensätze, Logs); standardmäßig CLI und MCP-Server
  ohne Oberfläche (mit der GLib-Bibliothek, die der Kern von Qt braucht und die die CLI importiert), die
  Desktop-Bibliotheken der GUI nur mit `--gui` (alles, was das xcb-Plattform-Plugin von Qt lädt); eine Gruppe mit
  deiner Gruppen-ID, die Debian schon hat, wird weiterverwendet. Der Build endet mit einer Prüfung, dass sich die
  Befehlszeile importieren lässt und jede Systembibliothek da ist, die Qt lädt, und bricht sonst mit dem Namen des
  Fehlenden ab. Ein Build aus dem Repository-Ordner selbst wird abgelehnt. Die Compose-Datei lädt das Image nie (`pull_policy: never`), und jedes `docker run`, das der Builder
  zeigt oder die CI ausführt, sagt `--pull never`; sie veröffentlicht keinen Port und entzieht alle Capabilities;
  KI-Clients erreichen den MCP-Server über stdio (`docker exec -i lcf-framework llm-cli mcp serve`, von einem
  anderen Computer per SSH zum Host). Targets, die du anlegst, und Packs, die du installierst, bleiben im
  Programmordner des Containers: `make down` stoppt nur, und `make up`, `make gui` und `make clean` ersetzen oder
  entfernen nie einen Container, der außerhalb des Volumes Dateien von dir enthält; sie listen jede mit
  vollständigem Pfad, Dateiname, Größe und was sie ist (`make kept-files`, `scripts/container_kept_files.sh`).
  `docker.registry` und `docker.tags` der Target-Dateien sind als nur lokale Image-Namen beschrieben. Anleitung:
  `docs/Container_Setup_DE.md`.
- `2026-10-12 06:38 UTC` · `v3.1.0` **Gemeinsamer Build-Zustand** (MCP-Entwurf T11): Jedes Programm des Frameworks (die GUI, ein CLI-Aufruf, jeder
  MCP-Server) schreibt eine Zusammenfassung jeder Build-Anfrage in den Benutzerordner (`build_requests/`), sodass die
  Statusleiste der GUI, `llm-cli build status`, `list_build_requests` und `get_build_status` dieselben Builds sehen,
  gleich welches Programm sie gestartet hat, auch eine Anfrage, die noch in der Warteschlange eines anderen Programms
  wartet. Jede Zusammenfassung nennt das Modell mit Repo-ID oder Label (nie einen Host-Pfad), die Aufruferklasse, die
  sie gestartet hat (nie einen MCP-Sitzungsschlüssel), und das Programm, das sie ausführt (`started_in`, Spalte
  `Where`); Fehler sind geschwärzt. Eine Anfrage, deren Programm endete, bevor sie fertig war, erscheint als
  unterbrochen. Builds eines anderen Programms bleiben nur lesbar. Der Hinweis, nur Builds dieses Prozesses seien
  sichtbar, entfällt.
- `2026-10-10 21:50 UTC` · `v3.1.0` **Ditto nutzt die Tools des Frameworks**: Im Chat (GUI) und mit `llm-cli ditto ask "<Frage>"` kann Ditto
  Targets auflisten, Capabilities prüfen, Builds starten und abbrechen, Logs lesen, die Wissensbasis durchsuchen
  und den Doctor ausführen, immer im Rahmen deiner Tool-Berechtigungen. Tools, die eine Bestätigung brauchen,
  zeigen ihren Titel und jedes Argument (ein Dialog in der GUI, eine Abfrage in der CLI; ohne Terminal wird
  abgelehnt).
- `2026-10-10 21:50 UTC` · `v3.1.0` **KI-Einstellungen**: Anbieter aus `configs/llm_providers.yml`, eine Modellliste, die live beim Anbieter
  abgerufen wird (freie Eingabe geht weiterhin), Aufwand, Datenschutzstufe für Cloud-Anbieter, Offline-Modus und
  eine Ersatzkette.
- `2026-10-10 23:50 UTC` · `v3.1.0` **Anbieterschicht für KI** (`orchestrator/llm`): ein Client für alle Anbieter, gebaut auf den offiziellen SDKs
  `anthropic` und `openai` (OpenAI-kompatible Server über `openai`). Anbieter sind Daten
  (`configs/llm_providers.yml`): Modell und Aufwand je Aufgabe, Wiederholungen, eine Ersatzkette, strukturierte
  Antworten, die gegen Schemas geprüft werden, und ein Datenschutzfilter für Cloud-Anbieter (Einstellung
  `ai_security_level`): Secrets werden immer geschwärzt; Adressen, E-Mail-Adressen, Logins, Benutzernamen,
  Hostnamen und Seriennummern werden durch stabile Platzhalter ersetzt, die in der Antwort lokal zurückübersetzt
  werden.
- `2026-10-10 23:50 UTC` · `v3.1.0` **Lokale Wissensbasis** auf lokalen Embeddings (FastEmbed, ONNX auf der CPU) und einem eingebetteten
  Qdrant-Speicher: kein Vektordatenbank-Server und keine Cloud-Embeddings nötig, und sie funktioniert offline,
  sobald ihre Modelle heruntergeladen sind. Vor jeder Aufnahme, jeder Wiederherstellung und jedem Import eines
  Wissens-Packs sichert sie einen Snapshot in `knowledge_snapshots/` des persönlichen Ordners; passt ein Snapshot nicht
  auf die Platte, läuft die Änderung nicht (siehe „Platzprüfung vor jedem
  Wissens-Snapshot“). Es gibt keine Grenze: Sie behält so viele, wie die
  Platte fasst, löscht keinen von selbst, auf keinem Weg, und keine Anzahl bringt eine Erinnerung oder
  eine Warnung. `llm-cli knowledge snapshots` (in der GUI: Tools > Knowledge Snapshots...) listet jeden mit vollem
  Pfad, Namen, Größe und was er ist, damit du die, die du anhakst, löschst (zuerst in den Papierkorb) oder
  exportierst (woandershin kopierst, per sha256 geprüft).
- `2026-10-12 02:57 UTC` · `v3.1.0` **Die Wissensbasis, die Ditto nutzt, für KI-Clients** (MCP-Tools `list_knowledge_sources` und
  `read_knowledge_source`, Ressource `lcf://knowledge/sources/<Quellen-ID>`): Ein Client, der Dittos Aufgabe
  übernimmt, sieht, was die Wissensbasis enthält, und liest die Auszüge einer Quelle der Reihe nach.
  `search_knowledge` gibt jedem Auszug jetzt seine Herkunft mit (Quellen-ID, Adresse oder Pack, Titel, Abschnitt, Art
  `web`/`pack`/`docs`, Vertrauensstufe, Aufnahmedatum, Position) und nimmt `kind` und `rerank`. Quellen werden über
  IDs benannt, nie über Pfade; ihr ganzer Text ist als nicht vertrauenswürdig markiert. Ein Tool-Aufruf lädt nie das
  Embedding- oder Reranking-Modell herunter: Ohne Embedding-Modell wird die Suche mit dem nächsten Schritt abgelehnt,
  statt einen Download von etwa einem Gigabyte zu starten, und die Ablehnung nennt keinen Ordner.
- `2026-10-12 05:51 UTC` · `v3.1.0` **Deep Ingest für KI-Clients** (MCP-Tool `crawl_docs_site`, Entscheidung vom 11.10.2026): Ein KI-Client oder Ditto
  kann Dokumentations-Websites in die Wissensbasis aufnehmen, als Job, mit genau dem Crawler und den Opt-out-Prüfungen
  der GUI (robots.txt, Robots-Anweisungen einschließlich `noai`, TDMRep). Du wirst jedes Mal gefragt (nie „nicht mehr
  fragen“, ein „erlauben“ pro Tool wird gedeckelt), und die Frage nennt jede Startadresse. Abgelehnt, solange du den
  einmaligen Deep-Ingest-Hinweis nicht gelesen hast (`needs_person`), im Offline-Modus oder bei ausgeschalteter
  Wissensbasis; 1-5 öffentliche `http(s)`-Startadressen, vor der Frage geprüft; `max_pages` bis zur Einstellung und
  100, `max_depth` bis zur Einstellung und 3, mindestens eine Sekunde zwischen Anfragen; ein Crawl gleichzeitig je
  Benutzer, 5 am Tag und 300 gespeicherte Seiten am Tag je Client (Budget und Offline-Modus werden beim Start eines
  freigegebenen Crawls erneut geprüft). `cancel_job` hält nach der aktuellen Seite an und
  behält, was gespeichert ist; das Ergebnis enthält Zahlen und die übersprungenen oder fehlgeschlagenen Adressen mit
  Gründen, nie Seitentext oder einen Ordner dieses Computers. Neu: `llm-cli tools crawl-notice` zeigt den Hinweis in einem Terminal und hält fest, dass
  du ihn gelesen hast.
- `2026-10-12 06:09 UTC` · `v3.1.0` **Der Community-Zoo für KI-Clients** (MCP-Tools `list_packs`, `add_pack_from_index`, `export_pack`): Ein Client
  listet den signierten Index und die installierten Packs (Details, Prüfung; `refresh` einmal pro Stunde), fügt ein
  Wissens-, Target- oder Rezept-Pack aus dem signierten Index hinzu (Vertrauensstufe verified oder community, nie
  zurückgezogen, nie aus einer Datei), nachdem du die in der Quarantäne geprüfte Zusammenfassung gesehen hast, bei
  einem Target-Pack mit jedem Image, das seine Dockerfiles beziehen (`FROM`, `COPY --from=`, `RUN --mount=...,from=`),
  klar benannt (Registry, Digest oder „not pinned“, Docker Official Image
  oder andere Registry) und dass sein Image-Build mit Netzzugang läuft, und exportiert ein Pack in eine lokale Datei,
  mit deinem Schlüssel signiert (immer gefragt; ohne vorhandenen Schlüssel abgelehnt; liefert Zahlen der Bereinigung,
  nie den entfernten Text). Eine Kopie in der Quarantäne wird für dasselbe Pack und denselben Hash wiederverwendet
  und bei einem Nein, einer abgelehnten oder abgelaufenen Freigabe oder nach 20 Minuten entfernt. „Ja, und nicht mehr
  fragen“ gilt für eine Pack-Art, Vertrauensstufe und einen Index-Schlüssel (Wissens- und Rezept-Packs,
  `verified`-Target-Packs); darunter installierte Packs sind mit `installed_via` markiert; eine Installation darunter muss die größere
  Speicherreserve (20 GiB oder 10 %) frei lassen, sonst wird gefragt. Kein Tool veröffentlicht
  einen Pull Request.
- `2026-10-12 03:20 UTC` · `v3.1.0` **Korrekturvorschläge von KI-Clients** (MCP-Tool `propose_healing_fix`): Ein Client, der einen gescheiterten Build
  analysiert, übergibt dem Framework Zusammenfassung, Ursache, manuellen Schritt und Sicherheit. Der Vorschlag
  durchläuft dieselben Prüfungen wie Dittos eigene Analyse, einschließlich des Filters für gefährliche Befehle, wird
  wie jede lokale Änderung von dir bestätigt, nur für einen gescheiterten Build angenommen (höchstens 10 je Build) und
  als KI-erzeugt mit dem, der ihn vorgeschlagen hat (Aufrufer und selbst angegebener Name des Clients), in
  `get_build_status`, `llm-cli build status <Request>` und der GUI (**Tools > Fix Proposals from AI Clients...**)
  angezeigt. Das Framework führt ihn nie aus, und `resolve_healing` lehnt ab, ihn anzuwenden. Der Prompt
  `diagnose_build_failure` führt zu dem Tool.
- `2026-10-12 03:49 UTC` · `v3.1.0` **Hugging Face und lokale Dateien für KI-Clients** (MCP-Tools `search_hf_models`, `get_hf_model_info`,
  `download_hf_file`, `list_local_files`): Die Suche filtert zugangsbeschränkte Modelle standardmäßig mit
  `gated: free` (`any`, `gated`) und sagt, was sie weggelassen hat; die Modelldetails zeigen die Lizenz (freizügig nur
  auf einer Positivliste; `other` mit Name und Link; Lizenz und Zugangsbeschränkung des Basismodells), die Art der
  Zugangsbeschränkung, ob dein gespeichertes Token das Repository lesen kann (im Framework geprüft), Parameter,
  Commit, Dateien und Größe; `download_hf_file` lädt eine Datei als Job nach `models/hf/<owner>--<name>/<commit>/`,
  auf den Commit festgelegt und gegen das sha256 des Hubs geprüft, bevor sie ihren Namen bekommt, fortsetzbar, von
  `cancel_job` angehalten (der Teil bleibt), ohne Größengrenze, aber mit Plattenprüfung; `list_local_files` listet die
  Modell- und Datensatzdateien in den Ordnern, die die KI nutzen darf, über ID und Label. KI-Aufrufe senden nur das
  gespeicherte Token oder gar keins (nie `HF_TOKEN` oder das Token des Hugging-Face-Home-Ordners), und nur an
  huggingface.co; das Token erscheint nie in Eingaben, Ergebnissen oder dem Audit-Log. Der Prompt
  `convert_model_for_board` führt zu diesen Tools.
- `2026-10-11 02:31 UTC` · `v3.1.0` **Reranking der Ergebnisse der Wissensbasis**: Ein lokaler mehrsprachiger Cross-Encoder (FastEmbed/ONNX, etwa
  120 MB, beim ersten Gebrauch heruntergeladen, nie im Offline-Modus) liest die Frage zusammen mit jedem
  Kandidaten und verwirft die unter einer Relevanzschwelle, sodass Ditto lieber keinen Auszug bekommt als
  unpassende. Build-Empfehlungen nutzen ihn. Einstellungen: `rag_reranker` (`auto`: ab 6 GB RAM, das größere
  bge-reranker-v2-m3 mit CUDA und 16 GB; `off`; oder eine Modell-ID), `rag_rerank_min_score` (ohne Wert: die
  kalibrierte Schwelle des Modells; 0: keine) und `rag_rerank_default` (auch Chat- und MCP-Suchen reranken; aus).
  Ein Reranker, der nicht laufen kann, wird protokolliert, und Suchen behalten ihre Reihenfolge bis zum nächsten
  Start oder einer Änderung von `rag_reranker`. `llm-cli ditto eval --kind retrieval --rag-variant rerank`
  bewertet ihn: bei den 34 Fragen hit@1 93 % und MRR 0,97 (hybride Suche: 87 % und 0,93), und alle 4 themenfremden
  Fragen bekommen keinen Auszug (Schwelle 0,2: relevante Auszüge erreichten 0,80 oder mehr, themenfremde 0,009
  oder weniger). Er braucht etwa 1 s für 12 Kandidaten und 2–2,6 s für 20 auf einer geteilten CPU mit 4 Kernen und
  brachte weniger als die für den Chat geforderten 0,05 MRR, deshalb bleibt der Chat standardmäßig ohne ihn. Die
  Analyse von Build-Logs und Modulvorschläge behalten die hybride Reihenfolge: Bei den letzten Zeilen
  fehlgeschlagener Builds fand der Reranker den relevanten Auszug in 2 von 6 Fällen unter den ersten 3 (hybride
  Suche: 5 von 6) und schob ihn in einem Fall unter die Schwelle, und beim Suchbegriff für Module verwarf er jeden
  Auszug.
- `2026-10-11 02:31 UTC` · `v3.1.0` **Die Stichwortsuche versteht Bezeichner**: `-DGGML_CUDA=ON`, `rknn_toolkit2` oder `rknnToolkitLite` werden
  auch über ihre Teile gefunden (`GGML_CUDA`, `rknn toolkit2`), und Suchen aus einem oder zwei Wörtern wie `E2041`
  oder `GGML_CUDA` nutzen den Stichwortindex. Bezeichner-Fragen des Retrieval-Satzes: hit@3 von 83 % auf 100 %,
  der Rest unverändert.
- `2026-10-11 02:31 UTC` · `v3.1.0` **Große Codeblöcke und Tabellen**, die über den Kontext des Embedding-Modells hinausgehen (512 Tokens beim
  Standardmodell), werden an Zeilengrenzen geteilt, jedes Stück mit dem Tabellenkopf oder dem Code-Zaun, sodass
  ihre hinteren Teile überhaupt gefunden werden (Antworten tief in solchen Blöcken: hit@1 von 50 % auf 100 %).
  Kleinere Blöcke bleiben ganz. Importiere ein Dokument erneut, damit es wirkt.
- `2026-10-11 02:31 UTC` · `v3.1.0` Modelle der Wissensbasis werden nach 10 Minuten ohne Nutzung entladen und bei der nächsten Suche wieder geladen
  (Einstellung `rag_model_idle_minutes`, 0 hält sie geladen, höchstens 7 Tage). Die Zeit läuft ab dem Ende der
  letzten Suche oder des letzten Imports, nie währenddessen.
- `2026-10-12 00:37 UTC` · `v3.1.0` **Verwaltetes lokales Modell** für Dittos Offline-Modus: `llm-cli ditto runtime install` baut `llama-server` auf
  deinem Rechner aus dem gepinnten llama.cpp-Commit, zuerst den CPU-Build (ein paar Minuten, danach funktioniert
  `runtime start`) und dann den GPU-Build, den das Bau-Rezept für Betriebssystem, Architektur und C-Bibliothek des
  Rechners wählt (in dieser Version Vulkan unter Linux; CUDA-, ROCm-, Windows- und macOS-Builds folgen), jeder auf
  diesem Rechner geprüft, bevor er genutzt wird; es baut nativ mit deinem Compiler, CMake und Ninja oder im
  Builder-Container des Frameworks, installiert nie eine Toolchain für dich und nennt die Auswege, wenn beides nicht
  geht. `llm-cli ditto runtime start|stop|status` betreibt den Server auf 127.0.0.1 (freier RAM und VRAM werden bei
  jedem Start neu gelesen; API-Schlüssel je Start in einer privaten Datei; eine geleerte Umgebung, die nur die
  Variablen behält, die GPUs auswählen oder ihre Treiber finden, sodass keine `LLAMA_*`-Option und keine
  `GGML_BACKEND_PATH`-Bibliothek den Server erreicht); `status` zeigt, ob der genutzte Build selbst gebaut,
  importiert oder „prebuilt, not self-built“ ist, seine Build-ID, seinen Commit und seine Prüfung, und ob ein neuer
  Build nötig oder empfohlen ist. Das offizielle vorgebaute Archiv von upstream ist nur die ausdrückliche Wahl
  `runtime install --prebuilt`. `llm-cli ditto models list|download`
  lädt Qwen3.5-Modelle in gepinnten Revisionen in den Ordner `ditto/` des eingestellten Modellordners
  (`models_dir`, den Ditto nutzt; die Laufzeit nimmt ihn auch, wenn sie keinen Ordner bekommt) und prüft sie
  anhand von Größe und sha256. Die Modellstufen reichen bis zu 2-Bit-Modellen für schwache Hardware (3 GB RAM).
  Der Anbieter „local“ folgt dem laufenden Server ohne Konfiguration.
- `2026-10-15 22:54 UTC` · `v3.1.0` **Dittos lokaler Server direkt oder in Docker**: `llm-cli ditto runtime ensure [--mode
  auto|bare-metal|docker] [--force]` installiert ihn, wenn er fehlt, und tut nichts, wenn er da ist (in einer der
  beiden Arten). Ist nichts installiert, wählt er direkt (ohne den Aufwand von Docker), oder Docker, wenn direkt hier
  nicht geht, und sagt warum. Solange Docker nicht erreichbar ist, bleibt der Docker-Modus, wie du ihn gewählt hast;
  ist die aufgezeichnete Art weg, sagt der Befehl, dass die Art gewechselt hat. `ensure` entfernt unterwegs nichts
  (kein alter Build wird durch Aufräumen entfernt). Der Docker-Modus startet Dittos Image, auf deinem Rechner aus
  demselben festgelegten llama.cpp-Rezept gebaut, auf einem Docker Official Image als Basis, per Digest festgelegt
  (`orchestrator/runtime/build/ditto-runtime.Dockerfile`, zwei Stufen); es wird nie als fertiges Image geholt und nie
  hochgeladen, ein Image mit Dittos Kennzeichnung aus einer Registry wird nie benutzt, und es wird vor dem Gebrauch in
  Containern aus ihm selbst geprüft. Der Container hält die Startregeln jedes
  Servers ein (`server_policy.py`): Der Port wird nur auf 127.0.0.1 veröffentlicht, Modellordner und Schlüsseldatei
  des Starts werden schreibgeschützt eingebunden, er läuft als dein Benutzer ohne Capabilities auf einem
  schreibgeschützten Wurzeldateisystem, Docker entfernt ihn, wenn er stoppt, und die GPU wird durchgereicht, wo das
  geht (NVIDIA Container Toolkit, `/dev/dri`), mit einem Hinweis, wo nicht. `--force` wechselt die Art (braucht ein
  Terminal): Die Modelle werden weiter genutzt, nichts wird noch einmal heruntergeladen; der direkte Build wird ins
  Image umgepackt, oder der Build des Images wird zum direkten Build, nachdem er seine Prüfungen auf diesem Rechner
  bestanden hat; sonst wird neu gebaut und der Grund genannt. Direkt und Docker sind zwei Alternativen (W2): Bevor
  die neue Art neben der alten gebaut wird, wird ihr Platzbedarf geschätzt (was ihr Build beim Bauen braucht und was
  danach bleibt) und mit dem freien Platz jedes beteiligten Laufwerks verglichen (Dittos Laufzeitordner, Dockers
  Image-Speicher, der temporäre Ordner des Image-Builds). Passt sie nicht, wird nichts gebaut: Du siehst die Größen
  und wählst, selbst Platz zu schaffen und noch einmal zu wechseln, oder die alte Art zuerst zu löschen (ihre volle
  Liste, eine Frage, nur an einem Terminal oder in der GUI; Ditto ist nicht verfügbar, bis die neue Art funktioniert,
  die Modelle bleiben; scheitert die neue Art danach, erfährst du das und bekommst die alte Art wieder angeboten). Das
  Löschen zuerst wird nur angeboten, wenn die neue Art danach passt: Sie wird noch einmal geschätzt, ohne den Build
  der alten Art, der sich dann nicht mehr nutzen lässt, und mit dem Platz, den die Objekte der alten Art freigeben.
  Sobald die neue Art funktioniert, wird jedes Objekt der alten Art mit
  vollständigem Pfad oder Name, ID, Dateiname, Größe und was es ist aufgelistet: ihre Build-Ordner, Dittos Images und
  Container, ihre Einträge in `mode.json` und `active.json` und das Log der Image-Builds. Eine Frage löscht genau diese
  Liste endgültig, nicht in den Papierkorb („Nein“ ist vorgewählt, keine Auswahl je Objekt; ohne Terminal wird nichts
  entfernt). Die Installer bekommen einen Ditto-Schritt
  (`install.sh --ditto=auto|bare-metal|docker|skip`, dasselbe für `install.bat`, `LCF_DITTO` für unbeaufsichtigte
  Läufe), der als du läuft, nie als root, im Container-Build des Frameworks nichts tut, Größe und Lizenz eines Modells
  vor dem Download zeigt und die Installation nie scheitern lässt. Die KI-Einstellungen zeigen die Art und bieten den
  Wechsel über denselben Code-Pfad an. Ein KI-Client liest die Art in `get_status`; wechseln und entfernen darfst nur
  du. `runtime status` zeigt die Art.
- `2026-10-10 23:50 UTC` · `v3.1.0` **Ditto-Evaluation** (`llm-cli ditto eval`): feste Fälle (Analyse von Build-Logs, Build-Empfehlungen,
  Modulvorschläge, Chat mit Tools, Prompt-Injection), nach Regeln bewertet, gegen den konfigurierten Anbieter oder
  je lokaler Modellstufe (`--tier small --tier small-q2`; die Server, die der Lauf startet, werden danach gestoppt,
  einer, den du selbst gestartet hast, läuft weiter, wenn er die Stufe bedient). Es wird nichts gebaut; `--json`
  schreibt den Bericht.
- `2026-10-11 01:38 UTC` · `v3.1.0` **Retrieval-Evaluation** (`llm-cli ditto eval --kind retrieval`): 42 deutsche und englische Suchen
  (sprachübergreifende Fragen, Bezeichner wie `GGML_CUDA`, Antworten tief in einer großen Tabelle oder einem
  Skript, die letzten Zeilen fehlgeschlagener Builds und Dittos eigene Suchbegriffe, themenfremde Fragen) gegen
  einen Korpus aus 30 Auszügen aus Framework- und SDK-Dokumentation (`evals/retrieval/`). Der Korpus wird mit dem
  konfigurierten lokalen Embedding-Modell in eine temporäre Wissensbasis indexiert: Es wird kein KI-Modell
  gebraucht, und deine eigene Wissensbasis bleibt unberührt. Der Bericht nennt hit@1, hit@3, MRR, wie oft eine
  themenfremde Frage keinen Auszug bekommt, Werte je Tag und die Suchdauer; er funktioniert offline, sobald das
  Embedding-Modell heruntergeladen ist. Ein manueller und nächtlicher CI-Workflow führt ihn mit
  zwischengespeicherten Modellen aus. Ausgangswerte mit dem Standard-Embedding-Modell für die CPU bei den 34
  Fragen: hit@1 83 %, hit@3 97 %, MRR 0,91; alle 4 themenfremden Fragen bekommen noch Auszüge.
- `2026-10-11 18:29 UTC` · `v3.1.0` **Format der Hardware-Profile, Schema 2** (`configs/hardware_probe_schema.yml`, Parser
  `orchestrator/runtime/profile.py`): eine Liste der Schlüssel, die eine Hardware-Probe schreibt, jeder mit Quelle und
  Normalisierung je Betriebssystem und seiner Prüfung. Sie umfasst das Betriebssystem (ID, Version, Familie, Variante
  wie DietPi, Kernel, Init-System), die Architektur des Userlands, die C-Bibliothek und ihre Version (glibc, musl,
  ...), ARM-Skalarprodukt, FP16-Arithmetik und CPU-Cluster, die 14 x86-Merkmale, für die ggml baut, Compute
  Capability und gfx-Target der GPU, Vulkan, Versionen der Rockchip-NPU-Laufzeit und Werkzeugversionen. Der Parser
  lehnt eine Datei in Schema 2 ab, wenn ein Schlüssel doppelt vorkommt, ein Wert leer, länger als 4096 Zeichen oder
  außerhalb des Schemas ist oder Werte nicht zusammenpassen (ein x86-Merkmal auf ARM, eine Compute Capability bei
  einer AMD-GPU). Dateien der älteren Probe-Skripte (Schema 1) werden umgewandelt: Der Hostname, RAM-Teilenummern
  und andere identifizierende Werte werden verworfen, jedes CPU-Merkmal einer `hardware_probe.ps1`-Datei wird
  `UNKNOWN` (dieses Skript fragte Windows mit falschen Konstanten), und das Ergebnis
  verlangt vor einem Build eine neue Probe. Dazu kommen ein Leistungsschlüssel für Benchmark-Ergebnisse, der flüchtige
  und nur festgehaltene Werte nicht berücksichtigt, und ein Profilspeicher je Benutzer (`~/.llm-framework/hardware/`,
  private Dateien).
- `2026-10-11 20:08 UTC` · `v3.1.0` **Hardware-Probe für Boards und PCs** (`scripts/hardware_probe.py`, nur Standardbibliothek, Python 3.8 oder
  neuer): schreibt das Hardware-Profil in Schema 2 unter Linux, Windows und macOS, mit Betriebssystem, C-Bibliothek
  und ihrer Version, ARM-Kernclustern, ARM-Skalarprodukt und FP16-Arithmetik, den x86-Merkmalen, für die ggml baut,
  dem SoC, dem NPU-Gerät und jeder GPU (NVIDIA Compute Capability, AMD gfx-Target, Vulkan). `llm-cli scan` führt sie
  im Prozess aus und speichert das Ergebnis als Profil dieses Rechners (`--script` behält das Ersatzskript, `--json`
  schreibt die JSON-Ansicht); `llm-cli scan --device HOST --user BENUTZER` führt sie per SSH mit `python3 -I` auf
  einem Board aus und weicht auf `hardware_probe.sh` aus, wenn das Board kein Python 3.8 hat. Das Skript kommt über
  den SSH-Kanal, also bleibt auf dem Board nichts zurück, und das Profil wird unter der ID des Boards gespeichert. Für
  Rechner ohne Netzzugang beschreibt die README die Probe von Hand. Das installierte Paket enthält eine byte-gleiche
  Kopie der Probe (`orchestrator/runtime/hardware_probe.py`), also funktioniert die Hardware-Erkennung des Frameworks
  auch ohne den Ordner `scripts/`.
- `2026-10-11 19:39 UTC` · `v3.1.0` **Build-Rezept für selbst gebautes llama.cpp** (`orchestrator/runtime/build/recipe.py`): Aus dem Hardware-Profil
  des Rechners, der die Programme ausführen wird, wird ein Build-Plan (CMake-Optionen, Ziele, Toolchain-Datei,
  Builder, Prüfungen) mit einer Build-ID, die sich mit jeder Option und jeder Werkzeugversion ändert, aber nicht mit
  flüchtigen Werten wie dem freien Speicher. Jeder Plan baut den festgelegten Commit, schaltet jede Option von
  llama.cpp, die etwas herunterladen kann, aus oder lässt sie ungesetzt (`FETCHCONTENT_FULLY_DISCONNECTED=ON`) und
  baut den Server ohne Unterprozesse. Ein Build auf dem Rechner selbst nutzt `-march=native`,
  Konvertierungswerkzeuge, die in einem Target-Image entstehen, bekommen die CPU-Merkmale des Build-Rechners
  ausgeschrieben, und ein Build für einen anderen Rechner nutzt die CPU-Merkmale der Probe (alle 14 x86-Optionen oder `GGML_CPU_ARM_ARCH`, etwa
  `armv8.2-a+dotprod+fp16` für den RK3566) oder alle CPU-Varianten, wenn die Probe es nicht sagen konnte.
  NVIDIA-GPUs bekommen echten Code für genau ihre Compute Capabilities (jede NVIDIA-GPU muss ihre melden) mit einem
  CUDA-Toolkit, das nicht neuer ist, als der Treiber unterstützt, auf Systemen mit glibc; AMD-GPUs ihr gfx-Target
  (ROCm unter Linux, auf Wunsch); Vulkan und Metal sind Schalter; Windows-Builds nutzen Clang. Der Plan folgt
  Betriebssystem und C-Bibliothek des Ziels: eine Builder-Basis, deren C-Bibliothek (glibc, oder musl unter Alpine)
  nicht neuer ist als die des Geräts, ein Build für einen anderen Rechner braucht also die `LIBC_VERSION`, die seine
  Probe meldet, und eine statisch gelinkte C++-Laufzeit für Geräte-Builds. Ein Linux-Build mit Clang nutzt OpenMP nur,
  wenn libomp installiert ist, und die Build-ID unterscheidet beide; alle CPU-Varianten für ein ARM-Board, dessen
  Merkmale die Probe nicht erkennen konnte, brauchen GCC 14 oder Clang 18 (die Liste von upstream enthält
  `armv9.2-a+sme`), sonst verlangt der Plan eine neue Probe.
- `2026-10-11 22:03 UTC` · `v3.1.0` **Selbst gebautes llama.cpp: Bauen, Prüfen, Ablegen** (`orchestrator/runtime/build/`): Ein Plan wird nativ unter
  Linux gebaut (mit dem erkannten Compiler, CMake 3.15 oder neuer und Ninja, in einer geleerten Umgebung) oder im
  Builder-Container des Frameworks, einem Image, das auf deinem Rechner aus `builder.Dockerfile` und einer per Digest
  festgelegten Basis gebaut wird und dessen Schritte Konfigurieren und Bauen ohne Netz laufen, mit schreibgeschützter
  Quelle und der Sandbox der Konvertierungsschritte; beschreibbar sind nur die eigenen Ordner des Builds, und das
  Framework folgt danach nie einem Link aus ihnen hinaus. Das Framework teilt dieses Rezept, nie ein fertig gebautes
  Image.
  Die parallelen Jobs richten sich nach dem verfügbaren Speicher. Sagt die Ausgabe des Konfigurierens, dass etwas
  geholt oder heruntergeladen wurde, scheitert der Build, ebenso wenn sie für einen mit OpenMP geplanten Build keine
  OpenMP-Laufzeit gefunden hat. Bevor ein Build abgelegt wird, wird er geprüft: ELF-Architektur und Bibliotheken
  (Geräte-Builds: keine neuere glibc-Symbolversion als auf dem Gerät, keine geteilte C++-Laufzeit), der festgelegte
  Build und Commit in `--version`, die geplante GPU in `llama-bench --list-devices`, und `llama-server` muss
  `--tools` ablehnen. Rauchtest und kurzer Benchmark auf einem winzigen festgelegten Modell werden mit einem Hinweis
  übersprungen, bis der Katalog eines festlegt; ein anderes Modell wird dort nie geladen. Programme kommen nur aus
  dem eigenen Ordner des Builds, nie aus `PATH`, und jedes Programm, das das Framework startet, bekommt dieselbe
  Liste verbotener Optionen (auch in der Schreibweise `--a_b`, die llama.cpp als `--a-b` liest, und unter jedem
  Namen der Download-Optionen, etwa `-hfr`, `-dr` oder `--mmproj-url`) und eine geleerte Umgebung ohne
  `LLAMA_*`-Variablen. Builds liegen unter
  `~/.llm-framework/runtime/llama.cpp/builds/<Build-ID>/` mit `build.json` und `manifest.json` (sha256 jeder Datei,
  Dauer, Prüfung) und werden wiederverwendet, nie neu gestempelt; nur ein auf diesem Rechner geprüfter Build kann
  aktiv werden. Das Framework löscht keinen Build von selbst: Eine Installation behält die älteren Builds und sagt,
  wie viele (Dittos Builds und die Builds der Boards liegen in diesem einen Speicher). Ein Build von einem deiner
  anderen Rechner kann importiert werden: Seine Dateien werden gegen das Manifest geprüft, seine Build-ID gegen seinen Bauplan und sein Commit gegen den Pin, und du
  bestätigst, bevor eines seiner Programme läuft; danach muss jedes seiner Programme die Version des Pins melden,
  nicht die, die das Archiv erwartet. `runtime install` von Ditto baut darüber. Ein CPU-Build von `llama-server` und
  `llama-bench` am Pin dauerte auf einer virtuellen Maschine mit 4 Kernen 189 s und ergab 28 MB Programme; Dittos
  CPU-Build mit zusätzlich `llama-cli` und `llama-perplexity` dauerte 195 s.
- `2026-10-12 00:37 UTC` · `v3.1.0` **Builds von Dittos Server wechseln den Rechner**: `llm-cli ditto runtime export DATEI` schreibt den genutzten
  selbst gebauten Build, und `llm-cli ditto runtime import DATEI` auf einem anderen Rechner derselben Art prüft ihn
  gegen den Pin und sein Manifest, fragt, bevor eines seiner Programme läuft, prüft ihn dort und macht ihn zum aktiven
  Build. Ein mit `-march=native` gemachter Build wird abgelehnt, bevor irgendetwas läuft, auf einer CPU eines anderen
  Herstellers oder ohne eine der CPU-Funktionen der CPU, die ihn gebaut hat (er bräche bei der ersten Rechnung mit
  SIGILL ab); `runtime start` und die Perplexity-Prüfung überspringen einen solchen Build ebenso, etwa in einem
  Benutzerordner, den sich mehrere Rechner teilen. `llm-cli ditto runtime prune` listet die alten
  Builds und die Installationen des vorgebauten Archivs einer anderen llama.cpp-Version, jeweils mit vollem Pfad und
  Größe, nichts angehakt, und löscht nur die, die du am Terminal auswählst und bestätigst (standardmäßig in den
  Papierkorb). Den aktiven Build, den CPU-Ersatz, den Build, aus dem ein laufender Server gestartet wurde, und die
  Builds der Boards listet es nie. `llm-cli device runtime prune GERÄT` tut dasselbe für die älteren Laufzeit-Pakete
  eines Boards auf deinem PC; ein neuer Build oder ein Deployment behält sie.
- `2026-10-11 22:03 UTC` · `v3.1.0` `llm-cli doctor` prüft die lokale llama.cpp-Laufzeit: einen genutzten selbst gebauten Build, der verändert wurde
  (Fehler) oder älter als der Pin ist (Warnung), das genutzte vorgefertigte Archiv (Information: nicht selbst gebaut)
  und ob dieser Rechner Compiler, CMake und Ninja für einen nativen Build hat (Information, mit dem Builder-Container
  als Alternative).
- `2026-10-11 19:39 UTC` · `v3.1.0` **llama.cpp per Commit festgelegt**: `llama_cpp.source` in `configs/llama_runtime.yml` (Commit
  `d81235049384534c167caea52b85a694f6103d14`, Tag `b11429`) ist die eine Stelle. Dazu kommen die CUDA-Toolkits für
  selbst gebaute CUDA-Builds (die Redist-Manifeste von NVIDIA per Größe und SHA256 festgelegt, mit den Grenzen für
  Treiber, Compute Capability, Host-Compiler und CMake je Toolkit; die vorgebauten Entwicklungs-Images von NVIDIA nur
  als ausdrücklicher Opt-in-Eintrag) und die Builder-Basen, per Digest festgelegt. Ein Test schlägt fehl, wenn eine
  andere Stelle, die die llama.cpp-Version nennt, abweicht, auch das `ARG LLAMA_CPP_COMMIT`, das jedes Target-Dockerfile
  braucht, das llama.cpp baut, und `python scripts/llama_cpp_pin.py check` prüft mit
  `git ls-remote`, dass der Tag bei Upstream auf den festgelegten Commit zeigt.
- `2026-10-11 19:39 UTC` · `v3.1.0` **Festgelegter llama.cpp-Quelltext für Rechner ohne Netz**: `llm-cli ditto runtime export-source DATEI` schreibt
  den festgelegten Commit als Git-Bundle mit Manifest, und `llm-cli ditto runtime import-source DATEI` installiert ihn
  auf einem Rechner ohne Internetzugang. Der Quelltext wird per Commit geholt (über seinen Tag nur, wo ein Server das
  ablehnt), muss den festgelegten Commit zurückgeben und liegt schreibgeschützt in
  `~/.llm-framework/runtime/llama.cpp/src/`; spätere Läufe prüfen, dass darin nichts geändert oder hinzugefügt wurde,
  auch keine Dateien, die Git ignoriert, und brauchen kein Netz.
- `2026-10-11 23:59 UTC` · `v3.1.0` **Konvertierungswerkzeuge abgestimmt auf den Build-Rechner**: Target-Images bauen die Konvertierungswerkzeuge von
  llama.cpp (`llama-quantize`, `llama-imatrix`, `llama-perplexity`, `llama-completion` und jetzt `llama-bench`) nach
  dem Build-Rezept. Der Image-Build bekommt den Pin (`LLAMA_CPP_TAG`, `LLAMA_CPP_COMMIT`) und den Plan für den Zweck
  `host-tools` aus einer Probe dieses Rechners unmittelbar davor (`LLAMA_CMAKE_ARGS`: seine CPU-Merkmale
  ausgeschrieben, oder alle CPU-Varianten, wenn die Probe es nicht sagen konnte). Das Rockchip-Dockerfile und die
  Vorlage holen den Commit und brechen ab, wenn sie nicht genau diesen bekommen, lehnen Wörter ab, die nicht
  `-DNAME=WERT` sind, und Optionen, die bei jedem Setzen etwas herunterladen, setzen nach dem Plan die Optionen, die
  jeder Build hat (Download-Optionen aus, `LLAMA_SUBPROCESS=OFF`, `FETCHCONTENT_FULLY_DISCONNECTED=ON`, Build-Nummer
  und Commit), brechen bei einem Konfigurationsprotokoll ab, das einen Download meldet, und prüfen
  `llama-bench --version`. Ohne Probe, oder mit einem Docker-Daemon auf einem anderen Rechner, gilt die Vorgabe des
  Dockerfiles: die feste x86-64-Basis mit AVX2, die diese Werkzeuge immer hatten, ausgeschrieben und jetzt statisch
  gelinkt. `build_info.json` hält die Abstimmung fest (`llama_cpp_tools`). Zehn Quantisierungstypen eines Testmodells
  waren aus der Basis, einem Build mit AVX-512/AMX und einem ohne AVX2 byteweise gleich; der Bau der fünf Werkzeuge
  dauerte auf einer virtuellen Maschine mit 4 Kernen 3 bis 6 Minuten.
- `2026-10-11 23:59 UTC` · `v3.1.0` **Block `runtime:` in neuen Target-Modulen**: Der Modul-Assistent, `llm-cli module create` (neue Option
  `--probe DATEI`) und `llm-cli module generate-ai` schreiben den Plan des Build-Rezepts für die llama.cpp-Laufzeit des
  Boards aus der Probe des Targets in `target.yml`: Architektur, Betriebssystem, die C-Bibliothek, die der Cross-Build
  nicht überschreiten darf, Builder-Basis, CPU-Optionen (`armv8.2-a+dotprod+fp16` für den RK3566), Backends und
  Programme, aus dem Quelltext gebaut. Der Block ist eine Aufzeichnung (eine Geräte-Laufzeit wird immer neu aus der
  Probe des Geräts geplant) und wird in Paketen gegen sein Schema geprüft. CPU- und CMake-Flags aus dem Assistenten
  oder von Ditto stehen dort als Hinweistext und werden nie angewendet; der Assistent kennzeichnet sie so.
- `2026-10-11 23:49 UTC` · `v3.1.0` **Selbst gebautes llama.cpp auf dem Board** (`llm-cli device runtime plan|build|deploy|verify|status`, `llm-cli device
  list|settings`): Das eigene Probe-Profil des Boards (`llm-cli scan --device`) wird zu einem Cross-Build im
  Builder-Container, ohne Netz, auf einer Basis, deren C-Bibliothek nicht neuer ist als die des Boards (glibc, oder musl
  unter Alpine; ein Board, das älter ist als jede Basis, bekommt eine klare Meldung), mit statisch gelinkter
  C++-Laufzeit und bei OpenMP-Builds der `libgomp.so.1` des Boards aus der Cross-Toolchain. Das Ergebnis ist ein Tarball
  (`llama-server`, `llama-cli`, `llama-bench`, `llama-perplexity`, `lib/libgomp.so.1`, ein Startskript, die Stempel des
  Builds, die MIT-Lizenz von llama.cpp und `SHA256SUMS`), den das Deployment per SSH nach
  `~/.local/share/llm-framework/llama.cpp/` auf dem Board hochlädt und dort Datei für Datei prüft. Dann werden die
  Programme des neuen Builds auf dem Board als dein unprivilegierter Benutzer geprüft, bevor irgendetwas sie startet:
  `--version` gegen den Pin, `--list-devices`, die Ablehnung von `--tools` durch den Server und mit `--bench-model` ein
  kurzer `llama-bench`-Lauf (ein Modell, das kein Katalogmodell ist, erst nach deiner Zustimmung, die ins Audit-Log
  geschrieben wird). Nur ein Build, der besteht, wird über einen Link `current` aktiv (der vorige Build bleibt); ein
  Build, der scheitert, etwa mit `SIGILL`, weil die CPU-Grundstufe nicht zum Board passt, wird wieder entfernt, und der
  vorige Build bleibt aktiv. Das Startskript startet den Server auf 127.0.0.1 mit einem Schlüssel, der auf dem Board
  unter umask 077 erzeugt wird, einer geleerten Umgebung und festen Optionen; es reicht nur wenige Tuning-Optionen mit
  geprüften Werten weiter (Kontextgröße, Threads, CPU-Maske, ...). Wie die Laufzeit startet, wird vorher in den
  Deploy-Einstellungen festgelegt und während eines Deployments nie gefragt: das Startskript in deinem Home (die
  Vorgabe) oder eine systemd-Unit, die nur für Boards mit systemd wählbar ist und erst, nachdem du bestätigst, dass
  Deployments dort `sudo -n` ausführen dürfen. Getestet mit einem nachgebildeten SSH-Kanal und Testprofilen (ein RK3566
  unter DietPi, ein Alpine-Board, ein Board ohne systemd) und mit echten Programmen: `llama-server` und `llama-bench`,
  nativ mit den Optionen des Geräte-Bauplans für einen x86-64-Rechner gebaut (30 MB, ein Tarball von 11,6 MB), bestanden
  die Formatprüfung, das Deployment auf ein lokal nachgebildetes Board und die Prüfungen dort.
- `2026-10-11 01:30 UTC` · `v3.1.0` **Deep Ingest beachtet maschinenlesbare Nutzungsvorbehalte.** Text und Data Mining öffentlicher Seiten ist
  erlaubt, solange der Rechteinhaber es nicht maschinenlesbar vorbehalten hat (EU-DSM-Richtlinie Art. 4,
  § 44b UrhG). Deshalb überspringt der Crawler neben robots.txt Seiten, die in einem `X-Robots-Tag`-Header oder in
  `<meta name="robots">` / `<meta name="llm-cross-compiler-framework-bot">` (auch unter dem früheren Namen
  `llm-conversion-framework-bot`) mit `noindex`, `none`, `noai` oder `noimageai` markiert sind, folgt den Links von
  `nofollow`-Seiten nicht und beachtet das W3C TDM Reservation Protocol (`/.well-known/tdmrep.json` je Site, Header
  und Meta-Tag `tdm-reservation`, PDF-Metadaten).
  Weiterleitungsziele auf anderen Hosts werden genauso geprüft. Jede Seite, die nicht gespeichert wird, steht mit
  ihrem Grund im Crawl-Protokoll. Keine dieser Prüfungen lässt sich abschalten.
- `2026-10-11 02:03 UTC` · `v3.1.0` **Hinweis vor dem ersten Deep Ingest** (Englisch und Deutsch): was gelesen wird (nur öffentlich erreichbare
  Seiten), welche Vorbehalte beachtet werden, dass das Wissen auf diesem Computer bleibt und dass beim Weitergeben
  Quelle und Lizenz erhalten bleiben und deine ausdrückliche Freigabe nötig ist. Er ist eine Information, keine
  rechtliche Bestätigung: ein Knopf „Verstanden“. Er erscheint einmal je Benutzer und erneut, wenn sich sein Text
  ändert.
- `2026-10-11 02:03 UTC` · `v3.1.0` **Gesprochene Ansagen** des Hinweises und des Ergebnisses von Deep Ingest über die Sprachausgabe des
  Betriebssystems (Windows System.Speech, macOS `say`, Linux `spd-say` oder `espeak-ng`), in der Sprache der
  Oberfläche. Nach bestem Bemühen und nie im Weg: keine Audiodateien, die Systemlautstärke wird nie verändert, und
  still in CI, über SSH ohne Bildschirm, auf Systemen ohne Bildschirm, mit `LLM_FRAMEWORK_NO_AUDIO=1` oder wenn
  *Werkzeuge > Gesprochene Ansagen* (Einstellung `audio_announcements`) aus ist. Jede Ansage wird auch
  protokolliert. Der Schalter warnt, wenn er die Einstellung nicht speichern kann.
- `2026-10-11 02:03 UTC` · `v3.1.0` **Fortschritt und Stopp bei Deep Ingest**: Der Assistent zeigt „Seite N von M: <url>“ statt eines endlosen
  Drehsymbols, und ein Stopp-Knopf beendet den Crawl nach der aktuellen Seite. Das Schließen des Assistenten
  stoppt einen laufenden Crawl genauso und schließt, sobald die aktuelle Seite gespeichert ist, ohne dass das
  Fenster einfriert.
- `2026-10-11 02:55 UTC` · `v3.1.0` **Eingabeverlauf**: Die Eingabefelder bieten an, was du zuletzt verwendet hast, das Neueste zuerst. Modell,
  Kalibrierungsdatensatz, Deep-Ingest-URL und Gerät (Deployment, Hardware-Scan per SSH) sind bearbeitbare Listen;
  das letzte Modell und das letzte Gerät werden eingetragen, Datensätze und URLs nur angeboten. Targets und Boards
  kommen aus den Target-Definitionen, deshalb wird das zuletzt gebaute vorausgewählt, sofern es noch angeboten
  wird (ein Target ohne angegebene Boards bietet die letzten Boards als Vorschläge an). Der Verlauf gilt je
  Benutzer (`input_history.json` im Zustandsordner des Benutzers), hat höchstens 20 Einträge je Feld und enthält
  nie Secrets: Werte, die wie ein API-Schlüssel oder Token aussehen, URLs mit Benutzername oder Passwort und URLs
  mit einem Zugangs- oder Sitzungsparameter (etwa `?token=` oder `;jsessionid=`) werden nicht gemerkt.
  *Werkzeuge > Eingabeverlauf löschen...* vergisst ihn nach einer Frage, die jede Datei aufzählt, die gelöscht wird
  (den Verlauf und die Kopie eines beschädigten: vollständiger Pfad, Dateiname, Größe, was es ist; „Nein“ ist die
  Vorgabe), und löscht nur diese.
- `2026-10-11 01:54 UTC` · `v3.1.0` **Signierte Community-Packs**: Ein Pack ist ein Zip mit einem Manifest (sha256, Größe und Rechte jeder Datei)
  und einer optionalen Ed25519-Signatur des Autors; der öffentliche Schlüssel des Autors wird bei der ersten
  Installation festgehalten, und ein anderer Schlüssel unter demselben Autorennamen wird mit einer Warnung
  gezeigt. Beim Lesen eines Packs werden genau die aufgeführten Dateien angenommen, nie Links oder Sonderdateien,
  und jeder Hash wird geprüft. Vertrauenswürdige Herausgeberschlüssel werden in `configs/community_keys.yml`
  mitgeliefert, jeder mit einem Ablaufdatum.
- `2026-10-11 01:54 UTC` · `v3.1.0` **Verschlüsselte Packs zum privaten Teilen** (mit deinen eigenen Rechnern oder einem Team): im Format age von
  rage verschlüsselt (über `pyrage`), für die age-Schlüssel eines oder mehrerer Empfänger oder für eine
  Passphrase, und vom Absender signiert, sodass Empfänger sehen, wer es geschickt hat, und jede Änderung erkannt
  wird, auch ein hinzugefügter oder entfernter Empfänger. Die üblichen Werkzeuge `age` und `rage` öffnen sie
  ebenfalls, wenn sie für eine Passphrase oder für einen Schlüssel aus `age-keygen` oder `rage-keygen`
  verschlüsselt sind. Ein Pack mit Passphrase, dessen scrypt-Arbeitsfaktor mehr als 1 GiB Speicher braucht, wird
  abgelehnt, bevor irgendetwas entschlüsselt wird. Jeder Benutzer bekommt beim ersten Gebrauch einen
  Ed25519-Schlüssel und eine age-Identität, die nur im verschlüsselten Secrets-Speicher liegen; die öffentlichen
  Schlüssel lassen sich als Text exportieren.
- `2026-10-11 01:54 UTC` · `v3.1.0` **Rezepte**, die „Modellvorlagen“ des Model Zoo: das Modell in einem gepinnten Commit, das Target mit einem
  Fingerabdruck seiner Dateien, Board, Format, Quantisierung, Optionen und geprüfte Ergebnisse (Hashes der
  Artefakte, Toolchain-Image, Gerätetests). Ein Rezept entsteht aus einem fertigen Build, wird gegen die
  Capabilities des Targets geprüft und ergibt eine normale Build-Anfrage.
- `2026-10-11 01:54 UTC` · `v3.1.0` `build_info.json` hält fest, was ein Rezept braucht: den Commit des Modells (der Download wird darauf gepinnt),
  Fingerabdruck und Version des Targets, das Toolchain-Image, die Kontextlänge, den Hash des
  Kalibrierungsdatensatzes und die Version des Frameworks. Build-Anfragen nehmen für Hugging-Face-Modelle eine
  `revision` (Commit) an.
- `2026-10-11 02:42 UTC` · `v3.1.0` **Community Zoo** (`llm-cli zoo list|show|install|verify|export|keys`): Community-Targets, Rezepte und
  Wissenspacks aus einem signierten Community-Index (Einstellung `community_index_url`: `index.json` plus
  `index.json.sig`, geprüft mit den Schlüsseln in `configs/community_keys.yml`, je Benutzer zwischengespeichert,
  neu abgerufen, wenn der Zwischenspeicher älter als einen Tag ist, und nie durch einen älteren Index ersetzt).
  Eine Installation liest immer zuerst den aktuellen Index (so wird kein Widerruf verpasst), lädt das Pack
  gepinnt nach Größe und sha256 herunter, prüft es in einem Quarantäne-Ordner (genaue Dateiliste und Hashes, die
  Target-Prüfungen, die Schemas für Rezepte und Wissen), zeigt eine Zusammenfassung mit seiner Vertrauensstufe und
  installiert es erst nach deiner Bestätigung, atomar und mit einer Herkunftsdatei. Vertrauensstufen: verified,
  community, local (eine Datei ohne Indexeintrag: immer mit Bestätigung und mit einer Warnung bei jedem Build) und
  revoked (gesperrt; installierte Kopien werden von `llm-cli zoo list`, `zoo verify`, `llm-cli doctor` und dem Hub
  markiert und nicht gebaut, auch nachdem der Schlüssel, der den Widerruf signiert hat, abgelaufen ist).
  `llm-cli zoo verify` findet installierte Packs, die verändert oder widerrufen wurden. Die Zusammenfassung vor der
  Installation wird immer als reiner Text gezeigt, sodass Text aus einem Pack seine Vertrauensstufe nicht verdecken
  kann. Ein Wissenspack wird bei seiner Installation in die Wissensbasis aufgenommen oder, wenn die Wissensbasis
  erst später eingeschaltet wird, dann.
- `2026-10-11 02:42 UTC` · `v3.1.0` **Community Hub** im Menü Werkzeuge: eine Spalte für die Vertrauensstufe, Filter nach Art und Vertrauen, Import
  von Pack-Dateien (auch von Packs, die für deinen Schlüssel verschlüsselt sind), und „Build“ bei einem
  installierten Rezept füllt den Builder aus, einschließlich des gepinnten Commits des Modells.
- `2026-10-11 02:42 UTC` · `v3.1.0` **Export für die Community** auf der letzten Seite des Modul-Assistenten, im Kontextmenü des Builder-Protokolls
  (ein fertiger Build wird zum Rezept) und mit `llm-cli zoo export`: ein Pack eines Targets, eines Rezepts oder
  deiner Wissensbasis, von persönlichen Daten bereinigt (die Änderungen werden gezeigt), geprüft und mit deinem
  Schlüssel signiert; mit `--to` oder `--passphrase` wird es stattdessen zum privaten Teilen verschlüsselt.
  Wissenspacks behalten die Quelladresse jeder Seite und beanspruchen keine Lizenz für sie (`NOASSERTION`); ein
  Community-Pack, das du installiert hast, wird nicht als dein eigenes neu signiert, und Seiten aus installierten
  Wissenspacks bleiben aus einem Wissens-Export draußen. „Open pull request“ (`--pr`,
  das nach der Zusammenfassung nachfragt, außer mit `--yes`) übergibt es an das Community-Repository (Einstellung
  `community_repo`): über die GitHub CLI, wenn sie installiert und angemeldet ist, sonst öffnet sich die
  Upload-Seite des Repositorys im Browser. Das Framework fragt nie nach einem Token, liest keins und zeigt keins.
- `2026-10-11 02:42 UTC` · `v3.1.0` Werkzeuge für die Maintainer des Community-Repositorys: `scripts/zoo_sign_index.py` (Signaturschlüssel im
  Schlüsselbund des Betriebssystems, Indexeinträge aus Packs, Signatur von `index.json`) und die
  CI-Workflow-Vorlage `scripts/community_repo/validate-contribution.yml`, die `llm-cli zoo verify` für jedes
  eingereichte Pack ausführt.
- `2026-10-11 00:21 UTC` · `v3.1.0` **Claude-Workspace-ID** (Feld „Workspace ID“ in den KI-Einstellungen, Einstellung `ai_anthropic_workspace_id`):
  Claude-API-Schlüssel, die in jedem Workspace der Organisation gelten, funktionieren jetzt. Die ID wird als
  Header `anthropic-workspace-id` bei jeder Anfrage mitgeschickt, die mit dem API-Schlüssel an die Claude-API
  geht, auch beim Abruf der Modellliste. Ein `ant auth login`-Profil behält seinen eigenen Workspace, und andere
  Server bekommen die ID nie.
- `2026-10-11 03:18 UTC` · `v3.1.0` **Anmeldeverfahren je Anbieter** (`configs/llm_providers.yml` Schema 2, `orchestrator/llm/auth`): Jeder
  Anbieter nennt seine Anmeldeverfahren in der Reihenfolge, in der sie bevorzugt werden, mit der Seite, auf der
  der Schlüssel erstellt wird, den Umgebungsvariablen, die er liest, einer kostenlosen Prüfung und zusätzlichen
  Feldern wie der Claude-Workspace-ID oder der OpenAI-Organisation und dem Projekt. Kataloge mit Schema 1 in
  deinem Einstellungsordner werden weiterhin geladen; einer mit einem neueren Schema wird mit einer Meldung
  abgelehnt, statt falsch gelesen zu werden. Angaben zu einer Anmeldung, die nicht geheim sind (Konto
  oder Workspace, die letzten vier Zeichen eines Schlüssels, zusätzliche Felder, Zeitpunkt der Prüfung), liegen
  in `auth.json` neben dem Tresor. Tokens der Anmeldeabläufe, die später kommen, werden unter einer Sperre
  erneuert, die GUI, CLI und MCP-Server teilen; das neue Refresh-Token wird gespeichert, bevor es genutzt wird,
  und eine abgelehnte Erneuerung markiert die Anmeldung als abgelaufen.
- `2026-10-11 03:18 UTC` · `v3.1.0` **Prüfung der Zugangsdaten** (die Schaltfläche **Prüfen** im Anmeldebereich und
  `llm-cli ditto auth status --check`): Eine kostenlose GET-Anfrage (die Modellliste, bei OpenRouter der
  Schlüssel-Endpunkt) zeigt, ob der gespeicherte Schlüssel funktioniert, zu welchem Workspace oder Schlüsselnamen
  er gehört und wie viele Modelle er nutzen kann; ein Schlüssel, der funktioniert, aber keine Modelle auflisten darf, wird als solcher gemeldet, auch von
  der Live-Modellliste in den KI-Einstellungen. Weiterleitungen werden nicht verfolgt, der Schlüssel geht also
  nur an den Anbieter.
- `2026-10-11 03:18 UTC` · `v3.1.0` **API-Schlüssel aus Umgebungsvariablen**: `ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, `GEMINI_API_KEY` und
  `OPENROUTER_API_KEY` werden genutzt, wenn für den Anbieter kein Schlüssel gespeichert ist (nur die Variablen,
  die der Anbieterkatalog nennt; gelesen vom Framework, nie von den SDKs). Die KI-Einstellungen nennen die
  Variable, nichts wird in den Tresor kopiert, und ein gespeicherter Schlüssel hat immer Vorrang. Lässt sich der
  Tresor nicht lesen, springt keine Variable für den Schlüssel ein, der dort gespeichert sein kann: Die
  Fehlermeldung sagt, was mit dem Tresor nicht stimmt.
- `2026-10-11 00:29 UTC` · `v3.1.0` **Wie Zugangsdaten geschützt werden, entscheidest du** (Einstellung `secret_storage`, oder
  `LLM_SECRET_STORAGE` für einen einzelnen Lauf): der Schlüsselbund des Betriebssystems (Standard), ein Befehl als
  Credential-Helper (`secret_helper`, z. B. `pass show llmcc/vault-key`, ohne Shell ausgeführt), eine Passphrase,
  die einmal je Start abgefragt wird (scrypt), eine Schlüsseldatei neben dem Tresor (`insecure`, im Ruhezustand
  nicht verschlüsselt) oder nur der Arbeitsspeicher (`ephemeral`, für CI). Nichts wird automatisch gewählt: Ohne
  nutzbaren Schlüsselbund und ohne Wahl hält das Framework an und nennt die Möglichkeiten. `llm-cli doctor` warnt
  vor der Schlüsseldatei und meldet die reine Speicherung im Arbeitsspeicher.
- `2026-10-11 02:11 UTC` · `v3.1.0` **`--debug-http`** (`llm-cli --debug-http` und dieselbe Option beim Start der GUI) zeigt die Debug-Ausgabe
  der HTTP-Bibliotheken und der SDKs der KI-Anbieter auf stderr, mit geschwärzten Zugangsdaten.
- `2026-10-11 01:37 UTC` · `v3.1.0` **Dokumentation auf Englisch und Deutsch** für jedes Dokument (README, Blaupause mit Design und Roadmap,
  CLI-Anleitung, Funktionen, Mitwirken, Leitfaden für Modulentwickler, SSOT, Changelog), geprüft durch
  `tests/test_docs.py`: Jedes Dokument hat sein Gegenstück, Links und Anker funktionieren, beide Changelogs nennen
  dieselben Versionen, und die Roadmap nennt nur, was kommt.
- `2026-10-11 04:36 UTC` · `v3.1.0` **Anmeldung auf der Kommandozeile**: `llm-cli ditto login <anbieter>` meldet Ditto mit den Verfahren des
  Anbieters an (ein API-Schlüssel, eine lokale Engine ohne Schlüssel, ein Profil aus `ant auth login` mit
  `--method ant_profile`), prüft einen Schlüssel kostenlos, bevor es ihn speichert, und merkt sich das Verfahren
  (`ai_auth_<anbieter>`); `--workspace-id`, `--organization`, `--project` und `--base-url` legen fest, was zum
  Schlüssel gehört. `llm-cli ditto logout` löscht die lokale Kopie und nennt die Schlüsselseite, auf der der
  Schlüssel selbst widerrufen wird. `llm-cli ditto auth status [--json] [--check]` zeigt die Anmeldung aller
  Anbieter (Verfahren, Quelle, Konto, die letzten vier Zeichen eines Schlüssels), `auth methods` die Verfahren
  mit Hinweisen zu den Nutzungsbedingungen, `auth storage [--use ...]`, wie der Tresor geschützt ist (eine Wahl,
  die scheitert, ändert nichts, auch nicht `config.yml`), und `auth rotate-key` ersetzt den Schlüssel des
  Tresors. Nach einer geprüften Anmeldung nennt der Status das Konto oder den Workspace. Exit-Codes:
  2 Bedienfehler (auch ein leeres stdin, eine fehlende Serveradresse, ein fehlerhafter Optionswert oder ein
  Schlüssel mit Leerzeichen oder Zeilenumbruch darin), 3 abgelehnt, 4 Netz, 5 Tresor nicht nutzbar, 6 nicht
  erlaubt oder nicht verfügbar.
- `2026-10-11 04:36 UTC` · `v3.1.0` **Anmeldebereich in den KI-Einstellungen** (**Anmelden...**): die Verfahren des Anbieters als Karten in der
  Reihenfolge des Katalogs, das erste nutzbare als „Empfohlen“ markiert; ein Schlüsselformular mit
  Schlüsselseite, den zusätzlichen Feldern, **Prüfen**, **Speichern** und **Abmelden**; eine Statuszeile
  („Angemeldet als ...“, „Nicht angemeldet“, „Schlüssel aus der Umgebungsvariable X“); und ohne nutzbaren
  Schlüsselbund die Auswahl für den Schutz, die die GUI auch beim Start zeigt, bevor sie aufgibt (eine Wahl dort,
  die den vorhandenen Tresor nicht öffnen kann, wird nicht behalten, damit der nächste Start noch funktioniert).
  Ein mit Passphrase geschützter Tresor fragt sie in einem Dialog ab. Jeder Zugriff auf Tresor, Schlüsselbund und Netz
  läuft in einem Hintergrund-Thread, und ein älteres Lesen, das spät fertig wird, ersetzt nie einen neueren
  Stand. Der Kopf von Dittos Chat zeigt den genutzten Zugang, zum Beispiel „Lokal · Ollama“. Ein Schlüssel im
  eigenen Schlüsselfeld der KI-Einstellungen ersetzt ein Verfahren, das sich eine Anmeldung gemerkt hat (etwa
  das `ant`-Profil), damit er nicht ungenutzt bleibt.
- `2026-10-11 04:36 UTC` · `v3.1.0` `llm-cli secrets set --with-token` liest den Wert von stdin.
- `2026-10-11 13:50 UTC` · `v3.1.0` **Cancel Build** im Builder-Tab: bricht den laufenden Build nach einer Bestätigung über den Build-Service ab
  (nur aktiv, solange der Build läuft, den der Tab gestartet hat); das Log meldet, wenn er angehalten hat, auch
  nach einem Abbruch, während der Build noch an die Build-Engine übergeben wurde.
- `2026-10-11 18:30 UTC` · `v3.1.0` **Mehr Zusammenhang in Audit-Einträgen**: der Bestätigungsweg (`elicitation`, `framework-gui`, `framework-cli`),
  der SHA-256 des Fragetexts, die Antwort der Person (angenommen, abgelehnt, abgebrochen, nicht möglich,
  unbeantwortet, abgelaufen), der selbst angegebene Name, die Version, der Transport und das Protokoll des Clients
  (nur eine Bezeichnung; ein Schlüssel darin wird vor dem Kürzen entfernt, wie in der Zeile auf stderr), ein Hash
  der Verbindung, die Dauer, SHA-256 und Größe des Ergebnisses (nie das Ergebnis selbst) und ein Verweis vom
  Abschlusseintrag auf den vorab geschriebenen Eintrag des Aufrufs. Die Felder sind an die Hash-Kette gebunden, ohne
  zu ändern, wie 3.0.0 einen Eintrag hasht: Logs, die vor ihnen geschrieben wurden, bleiben prüfbar, und ein noch
  laufender 3.0.0-Prozess (ein MCP-Server, den ein KI-Client vor dem Update gestartet hat) prüft das Log weiter und
  schreibt hinein, statt die neuen Einträge als verändert zu melden.
- `2026-10-11 18:55 UTC` · `v3.1.0` **Tool-Berechtigungen pro Aufrufer**: Ditto und lokale MCP-Clients über stdio können eigene Berechtigungen haben
  (`llm-cli tools permissions --caller ditto|mcp`, `--reset --caller` kehrt zu den gemeinsamen zurück); die ersten
  Berechtigungen eines Aufrufers beginnen mit den gemeinsamen, samt Einstellungen für einzelne Tools.
  `llm-cli tools list --caller`, die Einrichtung in der CLI und der GUI-Dialog zeigen die eigene Vorgabe jedes Tools,
  die höchste Entscheidung, die eine Einstellung ihm geben kann, ob es neu ist (noch nicht gesehen) und ob eine
  dauerhafte Freigabe angeboten werden darf.
- `2026-10-11 18:55 UTC` · `v3.1.0` **Tool `get_status`** (Ditto und MCP-Clients): die Tool-Berechtigungen des Aufrufers, mit Entscheidung und Grund
  für jedes Tool, auch für die Tools, die nicht aufgeführt werden, weil sie verweigert sind, und die Handlungen, die
  kein Tool übernimmt, mit dem Ort, wo die Person sie erledigt, damit eine KI den echten Grund nennen kann, wenn sie
  etwas nicht tun kann.
- `2026-10-11 19:16 UTC` · `v3.1.0` **Abgesicherte Tool-Aufrufe** (Ditto und MCP-Clients, jede Modellgröße): Schreibvarianten von Tool-Namen
  (`StartBuild` startet `start_build`) und angegebene Argument-Aliasse (`quant` für `quantization`) laufen mit
  einem Hinweis, während jeder andere unbekannte Argumentname, auch einer in anderer Groß- und Kleinschreibung, mit
  einem Vorschlag abgelehnt wird; Werte werden auf beiden Wegen gleich umgewandelt und mit Formaten, Boards und Quantisierungstypen
  des Targets abgeglichen, genau, über die kanonische Form, wenn sie eindeutig ist, oder über die Aliasse des
  Targets, nie durch Raten eines knapp danebenliegenden Werts; jede Ablehnung trägt einen Grundcode und den nächsten
  Schritt; derselbe fehlschlagende Aufruf wird beim zweiten Mal gekennzeichnet und beim dritten Mal abgelehnt, ohne
  zu laufen; nach drei Eingabefehlern zeigt ein Fehler einen gültigen Beispielaufruf. Was repariert wurde, ist in
  der Frage markiert, in den `notes` des Ergebnisses aufgeführt und im Audit-Log festgehalten. Tool-Argumente, die
  ein lokales Modell mit Codeblock-Zäunen oder in Python-Schreibweise schickt, werden einmal erneut gelesen.
- `2026-10-11 22:39 UTC` · `v3.1.0` **Zweistufige Bestätigung und Rückfragetext v2** (Ditto und MCP-Clients): Eine Rückfrage beginnt mit der Folge in
  einfachen Worten aus Fakten, die das Framework nachgeschlagen hat, dann wer fragt (Name, Version und Transport, die
  ein MCP-Client selbst angibt, und wessen Berechtigungen gelten), die Fakten, die das Framework geprüft hat (externer
  Text als "not checked" gekennzeichnet), und jedes Argument mit dem sprechenden Namen einer ID (Modell und Ziel eines
  Builds, das Label einer lokalen Datei). Ein Tool kann Fakten vor der Rückfrage nachschlagen, und der Aufruf ist an
  sie gebunden: `resolve_healing` zeigt den offenen Vorschlag aus dem eigenen Zustand des Frameworks, lehnt einen
  Vorschlag ab, der sich nach der Rückfrage geändert hat, und lehnt die Freigabe eines manuellen Schritts ab, bevor
  etwas gefragt wird (auch einer vollen Docker-Platte, `docker_prune`: keine Selbstheilungs-Strategie löscht etwas).
  Dittos GUI-Dialog und CLI-Abfrage zeigen Rückfragen bis zu 16.000 Zeichen (ein scrollbarer Dialog, der Pager); ein
  MCP-Formular bleibt bei 4.000.
- `2026-10-11 23:23 UTC` · `v3.1.0` **Grenzen je Client für Tool-Aufrufe** (Ditto und MCP-Clients): lesende Tools 20 Aufrufe in 10 Sekunden,
  `start_build` 3 unfertige Builds und 20 Starts am Tag, 30 Rückfragen pro Stunde und eine Build-Warteschlange von
  höchstens 20 unfertigen Anfragen je Framework-Prozess für KI-Aufrufer (die eigenen GUI- und CLI-Builds des
  Menschen werden immer eingereiht); nach einem Nein wird derselbe Aufruf 10 Minuten lang nicht erneut erfragt, und
  drei Nein zu einem Tool pausieren seine Rückfragen für 30 Minuten. Eine
  erreichte Grenze ist eine protokollierte Ablehnung `rate_limited`, die sagt, wann es wieder geht. Die
  Wiederholungssperre lässt einen abgelehnten Aufruf 10 Minuten nach seinem letzten Scheitern wieder laufen (bisher
  war er bis zum Ende des Prozesses gesperrt) und fasst die Aufrufe einer MCP-Verbindung über eine zufällige ID
  zusammen, nie über eine Speicheradresse, die eine spätere Verbindung wieder bekommen könnte; Ditto hört nur nach
  Fehlern ohne Fortschritt vorzeitig auf, Tools aufzurufen, mit bis zu 4 Schritten mehr, solange er einen
  Eingabefehler behebt (ein Aufruf an den falschen Computer ist einer); ein Aufruf, der auf eine Entscheidung
  wartet, zählt nie als Fehler.
- `2026-10-11 23:38 UTC` · `v3.1.0` **`llm-cli tools audit` zeigt die neueren Audit-Felder in Worten**: wer aufgerufen hat (Ditto, alle lokalen
  stdio-Clients, ein benanntes Token, mit dem Namen, den der Client selbst angibt), den Titel des Tools und den Namen,
  den die KI geschrieben hat, den Grundcode und wie der Mensch gefragt wurde, mit seiner Antwort; `--details` ergänzt
  Reparaturen, Dauer, Hash des Ergebnisses, Verweise und Sitzung.
- `2026-10-11 19:16 UTC` · `v3.1.0` **`llm-cli ditto eval` hält jeden Versuch eines Tool-Aufrufs fest**, nicht nur die, die ein Tool erreicht haben:
  Der Block `tool_use` des Berichts nennt Tool-Aufrufe pro Aufgabe, den Anteil fehlerhafter Aufrufe und unbekannter
  Tool-Namen, Reparaturen und Ablehnungen wiederholter Aufrufe.
- `2026-10-11 18:52 UTC` · `v3.1.0` **Ordner, die die KI nutzen darf**: Ditto und MCP-Clients nennen ein lokales Modell oder einen
  Kalibrierungsdatensatz als `<Label>:<relativer Pfad>` (zum Beispiel `models:qwen2.5-0.5b-instruct`,
  `datasets:calib/de.txt`) oder über seine Datei-ID im Modellordner, im neuen Datensatzordner (Einstellung
  `datasets_dir`, standardmäßig neben dem Modellordner) oder in einem Ordner, den du mit
  `llm-cli tools folders add|list|remove` (Terminal nötig) oder in der GUI (Tools > Folders the AI May Use...)
  hinzufügst. Das Hinzufügen zeigt, was das Teilen bedeutet, und wird im Audit-Log festgehalten (ein Hinzufügen,
  das sich nicht festhalten lässt oder dessen Ordner sich während der Frage ändert, findet nicht statt); `/`, dein
  Home, ein Ordner mit dem persönlichen Ordner oder einem gesperrten Ordner darin lassen sich nicht hinzufügen, und
  dieselben Grenzen gelten für die Einstellungen des Modell- und des Datensatzordners. Der Ordner `hub` des
  Hugging-Face-Caches lässt sich hinzufügen; seine Token-Dateien bleiben gesperrt.
- `2026-10-11 19:07 UTC` · `v3.1.0` **Jobs und Warten für MCP-Clients und Ditto**: die Tools `get_job_status` und `cancel_job` für lange Operationen
  außer Builds (eine Job-ID `job_...`, ihr Zustand, Fortschritt, Ergebnis oder Fehler; eine Zusammenfassung jedes
  Jobs bleibt in `~/.llm-framework/jobs/`), und `wait_seconds` bei `get_build_status` und `get_job_status`: Der
  Aufruf kehrt zurück, sobald sich der Build oder Job ändert oder endet, spätestens nach 50 Sekunden (ein größerer
  Wert wird mit einem Hinweis verringert), mit Fortschrittsmeldungen für Clients, die sie anfordern. Das Warten
  belegt keinen Thread, je Client laufen höchstens 4 Wartevorgänge, und ein abgebrochenes Warten berührt den Build
  oder Job nie.
- `2026-10-11 19:25 UTC` · `v3.1.0` **Der MCP-Server nennt seine Clients:** Für jeden neuen Client schreibt `llm-cli mcp serve` eine Zeile nach
  stderr (nie an den Client) mit Name und Version, die der Client angibt, der Protokollversion, dem Transport und
  den erklärten Fähigkeiten, auch ob er dich fragen kann (Elicitation). Die Tools sehen dieselbe Beschriftung.
  Doku: eine Tabelle, was Claude Code, Claude Desktop, Cowork und VS Code unterstützen.
- `2026-10-11 19:52 UTC` · `v3.1.0` **Benannte MCP-Tokens, eins pro Client** (`llm-cli mcp token add|list|rotate|revoke`): Ein Token wird einmal
  gezeigt und nur als SHA-256 gespeichert (`mcp_tokens.json`, Modus 0600). Sein Name ist der Aufrufer im Audit-Log
  (`mcp:<Name>`), und es hat eigene Berechtigungen: Ein neues Token darf nur lesen (nie ein Tool, das deine
  gemeinsamen Berechtigungen oder die eigene Vorgabe des Tools verweigern), bis du mit
  `llm-cli tools permissions --token NAME` mehr erlaubst (nicht zusammen mit `--caller`);
  `--policy-from mcp|ditto|<Token>` beginnt mit einer Kopie der Entscheidungen und gesehenen Tools dieses
  Aufrufers, `--link ditto` nutzt Dittos Berechtigungen per Verweis (für einen Client, der genau Dittos
  Berechtigungen haben soll).
  Demselben Namen gehören die Builds und Jobs, die der Client startet; er zählt seine Wartevorgänge und wird beim
  Ende seiner Sitzung protokolliert. Über stdio
  setzt der Server-Eintrag des Clients `LCF_MCP_TOKEN`; der Server liest es einmal, entfernt es aus seiner Umgebung
  und startet nicht mit einem ungültigen Wert. Rotieren oder Widerrufen wirkt sofort, auch für einen laufenden
  Server (die Aufrufe, die ein widerrufener stdio-Client noch schickt, werden abgelehnt und protokolliert); ein
  widerrufenes Token verliert seine Berechtigungen. Tokens verwaltet nur ein Mensch an einem Terminal (protokolliert
  mit dem Akteur `cli`, nie das Token selbst), und ein Token, das in ein Tool-Argument, eine Logzeile oder das
  Audit-Log gerät, wird wie andere Schlüssel geschwärzt.
- `2026-10-11 22:55 UTC` · `v3.1.0` **Wartende Freigaben für KI-Clients, die dich nicht fragen können** (MCP-Server). Hat ein Client keine
  Formular-Elicitation (Claude-Desktop-Chat, Cowork), ist eine Frage länger als 4.000 Zeichen oder hast du ein Tool
  mit `llm-cli tools permissions --confirm-in-framework TOOL` gesetzt (oder „Ask in the framework“ in der GUI),
  wartet die Frage im Framework auf dich (eine Antwort aus dem Formular des Clients zählt für einen solchen Aufruf
  nie, auch wenn du es gesetzt hast, während das Formular offen war): Ein Hinweis in der Statusleiste der GUI öffnet
  **Tools > Pending Approvals...**, und `llm-cli tools approvals` (`list`, `show`, `approve`, `decline`; braucht ein
  Terminal) funktioniert auf einem Rechner ohne Bildschirm. Der Client bekommt `waiting_for_approval` mit einer
  Job-ID; sobald du freigibst, führt das Framework den Aufruf selbst unter dem Aufrufer des Clients aus, außer ein
  Fakt, von dem die Entscheidung abhängt, hat sich inzwischen geändert (ein neuer Commit, ein neuer Hinweis wie ein
  jetzt knapper Speicherplatz: dann wirst du erneut gefragt; freier Speicher, Byte-Zahlen oder die Uhrzeit, nach der
  ein Sicherungs-Snapshot benannt wird, die sich nur bewegt haben, fragen nie erneut, der Aufruf läuft dann mit den
  Fakten von jetzt), und der Client liest das Ergebnis mit
  `get_job_status`. Eine Freigabe ist an Aufrufer, Tool, Argument-Hash und Fragen-Hash gebunden, läuft einmal,
  verfällt nach 15 Minuten und endet mit der Sitzung des Clients, `cancel_job` oder dem Beenden des Frameworks; ein
  Client hat höchstens 5 offen; die Frage zeigt zuerst die Aufruferklasse und den Namen des Clients als selbst
  angegeben, bis zu 16.000 Zeichen. Das Fenster setzt nie einen anderen Aufruf an die Stelle dessen, den du gerade
  liest, und nachdem sich dessen Frage geändert hat, wartet die Freigabe einen Moment. Entscheidungen werden
  festgehalten, bevor sie gespeichert werden, und die Datei der Freigaben ist signiert wie die Berechtigungen.
- `2026-10-11 23:07 UTC` · `v3.1.0` **Dauerhafte Freigaben: „ja, und nicht mehr fragen“** (MCP-Server, Ditto). Nur von dir im eigenen Fenster des
  Frameworks angelegt (das Freigabefenster, `llm-cli tools approvals approve ID --always`, Dittos Dialog und
  Rückfrage), nach einer Warnung, die nennt, wer dann ohne Nachfrage handeln darf, was in einfachen Worten abgedeckt
  ist, wie weit und wie lange. Das Formular eines MCP-Clients kann das Framework nur darum bitten, was du in dessen
  Fenster bestätigst (eine offene Anfrage je Aufrufer und Tool; ein abgelehnter Rahmen wird 24 Stunden lang nicht
  erneut angefragt). Rahmen kommen aus Fakten, die das Framework nachgeschlagen hat: Zoo-Pakete nur für Wissens- und
  Rezept-Pakete (Vertrauensstufe verified oder community) und verifizierte Target-Pakete, gebunden an Art,
  Vertrauensstufe und Index-Schlüssel; Builds und Downloads nur für safetensors oder GGUF, ohne Zugangsbeschränkung,
  freizügige Lizenz, bis zu einer Größenklasse; nie für Deployment, Einstellungen, Crawlen, das Anlegen von Modulen,
  `export_pack`, Healing, Löschen oder Wiederherstellen und das Stoppen der Arbeit eines anderen Clients. Alle lokalen
  stdio-Clients zusammen bekommen nur den engsten Rahmen, eine Warnung und höchstens 30 Tage. Gespeichert in der
  signierten Berechtigungsdatei und nur auf deine Handlung hin geschrieben; Nutzungen kommen aus dem Audit-Log
  (`grant:<id>`), jede Nutzung zeigt in der GUI einen Hinweis mit **Revoke**, der nennt, wer gehandelt hat, und das
  Tool; sie verfallen nach 90 Tagen ohne Nutzung und bleiben verfallen. Die Anfrage eines Tokens, das seitdem
  widerrufen wurde, wird nie zur dauerhaften Freigabe eines neuen Tokens mit demselben Namen.
  `llm-cli tools permissions --grants`, `--revoke-grant ID` und der Dialog Tool Permissions führen sie auf
  und widerrufen sie; solange die GUI läuft, kann die Kommandozeile keine anlegen. Noch bietet kein aktuelles Tool
  eine an: Die Regeln kommen mit den Tools, deren Fakten das Framework nachschlägt.
- `2026-10-11 23:38 UTC` · `v3.1.0` **MCP-Ressourcen**: `lcf://targets`, `lcf://targets/<Target>/capabilities`, `lcf://builds/<ID>/status`,
  `lcf://builds/<ID>/log`, `lcf://permissions` und die Dokumente der Installation `lcf://docs/<Name>` (CLI_Usage,
  Features, Module_Developer_Guide, BLUEPRINT und ihre `_DE`-Zwillinge, aus einer festen Liste). Eine Ressource wird
  über die Tool-Registry gelesen wie das Lese-Tool, das sie spiegelt: Die Berechtigung dieses Tools entscheidet (ein
  verbotenes Tool verbirgt seine Ressourcen, „fragen“ lehnt mit dem aufzurufenden Tool ab), derselbe Ausgabefilter
  bereinigt das Ergebnis und packt externen Text als nicht vertrauenswürdige Daten ein, ein Lesen zählt zur
  Leserate der Lese-Tools (ein Limit für Lese-Tools, Ressourcen und Prompts zusammen), und jedes Lesen landet als
  `read_resource:<URI>` im Audit-Log. Unbekannte IDs, Dokumente außerhalb der Liste und Parameter mit `..`, einem
  absoluten Pfad oder einem NUL-Byte sind ungültige Parameter (-32602) und landen ebenfalls im Audit-Log, auch eine
  unbekannte URI oder ein anderes Schema, die der Server ablehnt, bevor eine Ressource läuft. Clients mit Protokoll
  2026-07-28 können auf Änderungen hören: Die Listen der Tools, Prompts und Ressourcen ändern sich mit den
  Berechtigungen, und die Status- und Log-Ressourcen eines Builds melden jede Änderung an den Aufrufer, der den Build
  gestartet hat, über den eigenen Ereignisbus des Servers.
- `2026-10-11 23:52 UTC` · `v3.1.0` **MCP-Prompts**: Dittos Aufgaben für einen Client, der Dittos Arbeit übernimmt, mit demselben Aufgabentext und
  Wissenskontext: `ask_about_framework`, `convert_model_for_board`, `recommend_build_settings`,
  `diagnose_build_failure`, dazu `add_board` und `deploy_to_board`, die angeboten werden, sobald es die Tools gibt, zu
  denen sie führen. Die erste Nachricht ist der feste Text des Frameworks, die zweite der Kontext, in dem jeder Wert
  von außen (auch die Argumente) als nicht vertrauenswürdige Daten eingepackt ist, Secrets geschwärzt, höchstens
  24.000 Zeichen. Ein Prompt wird wie ein Lese-Tool gelesen: Die Leseberechtigung entscheidet, ein unbekanntes Argument
  wird mit den gültigen Namen abgelehnt, ein Abruf zählt zur selben Leserate, jeder Abruf landet als
  `get_prompt:<Name>` im Audit-Log. Ein Prompt, dessen
  Kontext enthält, was ein Lese-Tool liefert (Zustand und Log eines Builds, die Capabilities eines Targets), folgt
  auch der Berechtigung dieses Tools (verborgen, solange es verboten ist, abgelehnt bei „fragen“), und Auszüge aus
  der Wissensbasis kommen nur, solange `search_knowledge` erlaubt ist. Vervollständigung
  (VS Code) bietet Target-IDs, Boards, Dokumentnamen und die eigenen Build-Requests des Aufrufers an.
- `2026-10-11 23:52 UTC` · `v3.1.0` **Ehrliches „kann ich nicht“ für Dittos Modulvorschläge und Build-Empfehlungen**: Das Modell darf mit `cannot` und
  einem Grundcode antworten (fehlende Information, nicht unterstützt, kein Tool, Berechtigung, braucht einen Menschen,
  Hardware, Ressourcen, Limit; „ungetestet“ ist keiner davon). Ditto fragt noch einmal, wenn die Prüfung des
  Frameworks in den Eingaben der Aufgabe findet, was die Aufgabe braucht, und zeigt ein zweites `cannot` als vom
  Framework nicht bestätigt; ohne Probe und ohne Board sagt es das selbst, ohne ein Modell zu fragen. Modulvorschläge
  bekommen `assumptions` (die geratenen Werte, höchstens 10) und `base_image_reason` (Pflicht für ein Image, das kein
  Docker Official Image ist) und können ohne Probe vom Board und seinem SoC ausgehen. Der Assistent und
  `llm-cli module generate-ai` zeigen das Basis-Image offen, bevor das Modul angelegt wird: Registry, Digest,
  offizielles Image oder fertiges Image einer anderen Registry, Netzwerkzugriff des Image-Builds und den Grund der KI.
- `2026-10-12 00:11 UTC` · `v3.1.0` **MCP-Tokens in der GUI**: Der Dialog Tool Permissions (Tools > Tool Permissions (Ditto / MCP)) hat einen
  Abschnitt „MCP tokens“, der die Tokens auflistet und eines anlegt (einmal gezeigt; nur lesend, eine Kopie der
  Berechtigungen der lokalen stdio-Clients oder Dittos, oder an Dittos gebunden), rotiert, widerruft und die eigenen
  Berechtigungen jedes Tokens festlegt, protokolliert mit dem Akteur `gui`, nie mit dem Token.
- `2026-10-12 04:17 UTC` · `v3.1.0` **Hardware-Probes über ihre ID für KI-Clients und Ditto**: `llm-cli scan --import DATEI [--label TEXT]` (und
  **Import from File** in der GUI und die Importe des Modul-Assistenten) legt die Probe-Datei eines Boards im
  Probe-Speicher ab, geprüft und ohne Hostnamen, und zeigt ihre Probe-ID und das passende Target. Das Lese-Tool
  `get_hardware_probe` zeigt die neuesten Probes mit ihrem passenden Target oder die Werte einer Probe (Text von
  außen); die Ressource `lcf://probes/{probe_id}` spiegelt es; `probe_local_hardware` (fragt standardmäßig; „nicht mehr
  fragen“ wird angeboten) untersucht diesen Rechner als Job und behält das Ergebnis als `local`. Der Prompt
  `add_board` wird jetzt angeboten und liest eine Probe über ihre ID. Kein Tool liest eine Probe über einen Pfad.
- `2026-10-12 04:17 UTC` · `v3.1.0` **`create_target_module`**: Ein KI-Client in Dittos Rolle (oder Ditto) legt ein Target-Modul für ein Board an, das
  hier vielleicht niemand testen kann, durch die Prüfungen des Modulgenerators. Die Frage zeigt das Basis-Image,
  festgelegt auf den Digest, auf den sein Tag gerade zeigt (jede Registry; eine nicht offizielle klar als fertiges
  Image ihres Herausgebers; der Image-Build läuft mit Netzzugang), die Plattformen des Images und ob eine zu diesem
  Rechner passt, die Begründung der KI, jede Hersteller-Quelle, jedes pip-Paket und jeden Download, die geschätzten
  Werte und dass das Modul ungetestet ist; das Modul wird mit genau diesem Digest geschrieben, mit Support-Stufe
  `community`, `ai-generated` und dem aus der Probe des Boards geplanten `runtime:`-Block. Es fragt immer, bietet nie
  „nicht mehr fragen“ an, und eine lange Definition wird zu einer ausstehenden Freigabe.
- `2026-10-12 04:17 UTC` · `v3.1.0` **Hersteller-Software in Target-Modulen**: `package_sources` (eine https-Paketquelle für apt, deren
  Signaturschlüssel der Image-Build gegen seinen Fingerabdruck prüft), `pip_packages` (festgelegt als
  `name==version`, von PyPI oder einem https-Index) und `pinned_downloads` (https, genaue Größe und sha256, nach
  `/opt/vendor`), eingefügt von der Dockerfile-Vorlage des Frameworks, für Dittos Vorschläge, den Assistenten und das
  MCP-Tool. Ihre Anzahlen sind weiche Grenzen (3, 30, 5): Darüber zu gehen ist eine Warnung, über die die Zustimmung der
  Person hinweggeht, nie eine Ablehnung; ein vorgebautes llama.cpp bleibt abgelehnt.

- `2026-10-12 06:03 UTC` · `v3.1.0` **Deployment für KI-Clients** (MCP-Tools `list_devices`, `create_deploy_package`, `deploy_to_device`, Prompt
  `deploy_to_board`; Entscheidung 2): Ein Client listet die Geräte, denen du vertraut und die du gekoppelt hast,
  paketiert ein gebautes Modell als Job (die Platte muss das Doppelte des Modells fassen) und überträgt es als Job.
  Bevor das Deployment erfragt wird, liest das Framework den Host-Schlüssel des Geräts (keine Anmeldung) und lehnt
  einen unbekannten oder geänderten Schlüssel oder ein nicht gekoppeltes Gerät ab; die Frage zeigt das Gerät mit
  deinem Namen dafür, den Fingerabdruck des Host-Schlüssels, das sha256 des Pakets und das Vertrauen in sein Target,
  und das Deployment bricht ab, wenn Paket oder Schlüssel danach abweichen. Es wird immer erfragt, nie von einer
  Daueranfrage abgedeckt, eins je Gerät zur Zeit; `cancel_job` schließt die SSH-Sitzung und meldet den Zustand des
  Geräts als unbekannt. Die Ausgabe des Geräts kommt als externer Text markiert zurück (`get_job_status`-Feld
  `external_text`). Keine Eingabe nennt Adresse, Benutzer, Port, Passwort, Fingerabdruck oder Pfad. Das Konto, mit
  dem sich das Framework anmeldet, und Pfade auf dem Gerät erreichen nie eine KI: `list_devices` sagt „device
  account“, die Anmeldung (Konto und Adresse) steht nur im eigenen Fenster des Frameworks (nie in einem Formular, das
  ein Client lesen kann, und nicht im sprechenden Namen eines Geräts), und Ausgabe, Fehler und Begründung des
  Deployments erreichen eine KI ohne den Namen des Kontos, seinen Home-Ordner und Gerätepfade, auch wenn das
  Deployment geklappt hat.
- `2026-10-12 06:03 UTC` · `v3.1.0` **Vertraute Geräte** (`~/.llm-framework/devices.json`, `llm-cli deploy devices list|add|remove`, `deploy run
  --label`): `deploy run`, `scan --device`, `device runtime deploy` und das Deployment-Fenster der GUI tragen ein
  Gerät ein, nachdem du seinen Host-Schlüssel bestätigt hast und sich das Framework angemeldet hat (im Audit-Log
  vermerkt); `devices add` übernimmt ein Gerät, dem du schon vorher vertraut hast (nur im Terminal, nie ein neuer
  Schlüssel, nie ein Passwort). Nur diese Geräte können KI-Tools nennen, und nur, solange die `known_hosts` des
  Frameworks noch genau diesen Schlüssel enthält; kein Tool schreibt einen Eintrag.

- `2026-10-12 06:32 UTC` · `v3.1.0` **Optionale Laufzeit-Tools für KI-Clients** (MCP-Tools `build_local_runtime`, `start_local_runtime`,
  `stop_local_runtime`, `run_benchmark`, `probe_remote_device`, `deploy_device_runtime`, `run_device_benchmark`;
  Ressource `lcf://runtime/catalog`; Prompt `set_up_offline_assistant`): mit ihren Laufzeitpaketen registriert und
  verborgen, bis du sie freigibst, auch wenn die ganze Stufe erlaubt ist. Der lokale Server ist immer aus dem
  festgelegten Commit selbst gebaut (keine Prebuilt-Option, keine CMake-Option und kein Befehl als Eingabe); ein
  fehlender Toolchain-Teil wird mit `needs_person` und `llm-cli ditto runtime install` abgelehnt; gestartet wird nur ein
  geprüfter Build, und kein Ergebnis enthält seine Adresse oder seinen Schlüssel; eine abgebrochene Installation wird
  nie aktiv, und ein abgebrochener Modell-Download behält seine `.part`-Datei; der Build einer KI entfernt keinen
  alten Build (alte Builds bleiben, bis du sie entfernst). Nur Dittos eigene Katalogmodelle werden nativ gemessen;
  ein für ein Board gebautes Modell nie (siebte Runde, 2'): `run_benchmark` misst es in der Docker-Sandbox, und seine
  echten Werte kommen vom Board (`run_device_benchmark`). Die Board-Tools erreichen nur vertraute Geräte mit dem
  vertrauten Host-Schlüssel,
  werden immer erfragt und nie von einer Daueranfrage abgedeckt; ihre Fakten, Folgen, Fortschritte, Prüfergebnisse und
  Fehler (auch bei Erfolg) nennen nie das Gerätekonto (weder die gekoppelte Anmeldung noch das Konto, das die
  Deploy-Einstellungen nennen) oder einen Pfad auf dem Board (das Fenster der Person zeigt die Anmeldung und den Pfad
  des Modells). Ist Dittos Server noch nicht gebaut oder das Modell einer Stufe noch nicht
  heruntergeladen, lautet die Ablehnung `missing_information` und nennt `build_local_runtime`, das die KI selbst
  aufrufen kann.
- `2026-10-12 06:32 UTC` · `v3.1.0` **Benchmark-Läufe dieses Rechners** (`~/.llm-framework/benchmarks/`): `llama-bench`-Ergebnisse des selbst gebauten
  Builds (Prompt- und Erzeugungsgeschwindigkeit, höchster Speicherbedarf) mit dem sha256 des Modells und der Build-ID;
  `get_status` zeigt die neuesten.
- `2026-10-12 13:40 UTC` · `v3.1.0` **Der Chat-Verlauf mit signierten Zeilen** (`chat_feed.sqlite` im Benutzerordner, Modus 0600; Delegations-Entwurf
  5.3): der eine Speicher für das, was das kommende Chat-Panel zeigt - deine Nachrichten, Dittos Antworten, Hinweise,
  wartende Fragen, Entscheidungen einer KI mit ihrer Begründung (das Audit-Log behält nur den Hash der Begründung),
  Ergebnisse von Arbeit, die eine KI gestartet hat. Jeder Prozess des Frameworks hängt in einer eigenen Transaktion an;
  jede Zeile ist mit einem vom Audit-Schlüssel abgeleiteten Schlüssel signiert (`sign_row`/`verify_row`), und eine
  Zeile, die geändert wurde, nicht signiert ist oder mit einem anderen Schlüssel geschrieben wurde, wird nie angezeigt
  (der Leser erfährt, wie viele übersprungen wurden; Zeilen einer neueren Framework-Version werden getrennt gezählt).
  Jeder Text wird vor dem Speichern und vor jedem Kürzen geschwärzt (ein Schlüssel, den eine Längengrenze teilt, lässt
  keinen Rest zurück), KI-Text vorher von unsichtbaren Zeichen bereinigt, eine Zeile hat kein Feld für die Ausgabe
  eines Tools oder rohe Argumente, Fakten nur für den Menschen kommen nie in die Fakten, die eine KI nutzen darf,
  Parameter sind einzeilig und als Framework- oder Fremdtext markiert, und von wem eine Zeile stammt, kommt aus der
  Aufrufer-Kennung (im Namen des Menschen schreiben nur die GUI und das Terminal). Ein Schreiben, von dem die
  Entscheidung einer KI abhängt, löst einen Fehler aus, wenn es nicht gelingt (auch bei voller Platte), jedes andere
  schlägt offen fehl, und Lesen wartet nie länger als seine kurze Zeitgrenze. Den Chat leeren kann nur der Mensch (kein
  Code, den eine KI erreicht, ruft es auf): dafür braucht es den angenommenen Plan (vollständiger Pfad, Dateiname,
  Größe, was es ist), das Leeren wird mit dem Hash des Plans (`deletion_sha256`) vor jedem Löschen protokolliert, der
  gelöschte Text wird überschrieben, und die Einträge darüber, was KIs getan haben, werden ausgeblendet statt gelöscht.
  Dittos bisheriger Chat wird einmal übernommen (seine Werkzeug-Hinweise und Hinweise als Fremdtext); ohne KI erklärt
  das Framework eine Entscheidung allein aus ihrem Eintrag, eine fremde Angabe in einer Zeile und in
  Anführungszeichen. Warnungszeilen nutzen das gemeinsame Vokabular der Warnungen (Codes, die Arten aus dem Katalog,
  geschlossene Zahlenwerte). Sprechende Namen (`Core/speaking_names.py`) zeigen genaue Framework-IDs und maskierte
  Werte in KI-Text bei der Anzeige mit Namen, nie in Code und nie bei einer bloßen Ähnlichkeit, und behalten die
  ursprünglichen Worte; `llm-cli doctor` prüft, dass sich der Verlauf schreiben lässt und seine neuesten Zeilen
  stimmen. Noch entfernt nichts Zeilen von selbst.
- `2026-10-12 18:24 UTC` · `v3.1.0` **Der Chat-Bereich rechts im Hauptfenster** (Delegations-Entwurf 5.1-5.9): ein andockbarer Bereich (F9 oder
  **Ansicht > KI-Chat-Bereich**, Strg+Umschalt+C schreibt hinein, ein Klick auf Ditto oder die Schaltfläche **KI-Chat
  (n)** zeigt ihn; nach links verschiebbar, frei schwebend möglich) mit deinem Gespräch mit Ditto, Hinweisen und den
  Einträgen darüber, was KI-Apps getan haben, einmal pro Sekunde aus dem signierten Chat-Verlauf aller Prozesse des
  Frameworks gelesen, ohne je darauf zu warten. Wartende Fragen kommen aus den ausstehenden Freigaben und bleiben unter
  **Braucht dich** mit wer fragt, was und wie viel Zeit bleibt (neu gezählt, solange sie wartet); eine neue zeigt
  einen verborgenen Bereich, ohne den Tastaturfokus zu nehmen, und holt die Tastatur nie von der Frage weg, auf der du
  gerade bist (Einstellung `chat_panel_auto_show`, die keine KI ändern kann). Ein Filter (Alles, Braucht
  dich, Entscheidungen, Chat mit Ditto), Routine-Entscheidungen einer App in einer Zeile zusammengefasst, „Neu, seit
  du zuletzt geschaut hast“ mit einer aus den Einträgen gezählten Zusammenfassung, sprechende Namen in KI-Text mit
  „Ursprüngliche Worte zeigen“, Tastaturwege zwischen den Einträgen, Ansagen für Bildschirmleser (Fragen mit Vorrang)
  und englische/deutsche Texte (`orchestrator/utils/l10n_chat.py`; der Bereich, seine Einträge im Menü „Ansicht“
  und die Schaltfläche der Werkzeugleiste folgen einem Sprachwechsel, und deutsche Texte nennen die Menüs so, wie das
  Fenster sie zeigt). Wo der Bereich sitzt, ob er gezeigt wird, sein
  Filter und der neueste gesehene Eintrag stehen in `gui_state.json` im Benutzerordner (nie in QSettings); eine
  beschädigte Datei ergibt die Vorgaben.
- `2026-10-16 00:25 UTC` · `v3.1.0` **Mojo: Der Gesundheitscheck schaut (Mojo Oracle) und repariert (Mojo Miracle)** (sechste Runde, Entscheidung 9;
  siebte Runde, Punkte 11', M' und T; [docs/Mojo_DE.md](docs/Mojo_DE.md)): `llmcf mojo` (Mojo Oracle, Standard;
  `--oracle`) schaut nur. Zu jeder Warnung und jedem Fehler sagt es, was es gefunden hat, wo (der volle Pfad; eine KI
  liest eine Bezeichnung), warum das wichtig ist, einen Hinweis und ob Mojo Miracle es reparieren kann, und ein Satz
  zählt jedes Problem danach, was sich tun lässt. Kann Mojo Miracle etwas tun, fragt es danach im Terminal „Run Mojo
  Miracle now? [y/N]“; bei Ja läuft Mojo Miracle, ohne dass der Befehl noch einmal getippt wird. `llmcf mojo
  --miracle` macht nur harmlose Reparaturen (der Zustandsordner auf deinen Benutzer eingeschränkt; Dittos Server auf
  einen intakten gespeicherten llama.cpp-Build umgestellt, wenn der aktive fehlt): jede ein Probelauf, an seinen
  sha256 gebunden, dessen Art sich aus seinen Schritten ergibt, nur so angewendet, wie Mojo Oracle ihn gezeigt hat
  (ein Problem, das sich seitdem geändert hat, wird nicht repariert), zuerst im Audit-Log festgehalten, als
  Vergleichen-und-Tauschen am Ordner angewendet, der geöffnet wird, ohne einem Link zu folgen, immer nur eine, und
  erneut geprüft. Danach meldet es jedes Problem: repariert, schon weg, noch da oder nicht repariert mit dem Grund
  (Löschen braucht deine Liste, braucht dich, braucht einen Administrator, nicht automatisch reparierbar,
  fehlgeschlagen), und ein Problem, das danach zum ersten Mal gefunden wird. Speicherplatz freigeben geht nur über
  die Liste der Build-Images des Frameworks im Terminal, nichts angehakt; ohne Terminal laufen nur die harmlosen
  Reparaturen, und nichts wird gelöscht. `--json` fragt nie und löscht nie.
- `2026-10-16 15:09 UTC` · `v3.1.0` **Mojo Oracle meldet die vertrauten Boards und prüft Dittos Image** (achte Runde N6; W1 vom 2026-10-16; siebte
  Runde D): Ein normaler Lauf nimmt keinen Netzwerkkontakt zu einem Board auf. Er meldet, was aufgezeichnet ist: einen
  Host-Schlüssel in den `known_hosts` des Frameworks, der sich geändert hat oder fehlt, und das letzte Deployment, das
  letzte Laufzeit-Deployment, die letzte Prüfung, den letzten Benchmark oder die letzte Hardware-Prüfung, die ein
  Board nicht erreicht haben, mit dem Grund-Code (`device_host_down`, `device_port_closed`, `device_auth_failed`,
  `device_host_key_changed`) und dem nächsten Schritt. Jeder Kontakt des Frameworks mit einem Board zeichnet das auf;
  ein Kontakt, der das Board erreicht und sich anmeldet, beendet die Aufzeichnung. Für ein Board, auf das so ein Fakt
  zeigt, bietet es die Prüfung an: im Terminal „Check <board> now? [y/N]“, in `--json` und für eine KI den Befehl oder
  die Anfrage, die es prüft. `llmcf mojo --oracle --board NAME` (Bezeichnung, Geräte-ID oder Adresse) prüft ein Board
  sofort: eine Verbindung zu seinem SSH-Port, ohne Anmeldung, ohne Passwort und ohne den Namen des Gerätekontos. Im
  Docker-Modus prüft es, dass Dittos Image da ist, auf diesem Rechner gebaut wurde (nie gezogen), vom festgelegten
  Commit ist und das geprüfte ist (`runtime.docker`); es baut, zieht oder entfernt nie ein Image.
- `2026-10-16 00:25 UTC` · `v3.1.0` **`llmcf`, der neue Name der Kommandozeile** (siebte Runde, Punkt 11): ein zweites Konsolenskript neben `llm-cli`,
  dasselbe Programm; `llm-cli` bleibt. Der Framework-Container hat beide Befehle.
- `2026-10-16 00:25 UTC` · `v3.1.0` **Die MCP-Tools `run_mojo_oracle` und `run_mojo_miracle` und der Prompt `check_installation`** (siebte Runde, Punkt
  11'): `run_mojo_oracle` (nur lesen) liefert jeden Befund mit `where` als Bezeichnung (nie ein Host-Pfad), `why` und
  `repair` (`how`: `miracle`, `deletion_list`, `person`, `admin` oder `not_automatic`, mit dem nächsten Schritt).
  `run_mojo_miracle` repariert ein Problem, dessen `repair.how` `miracle` ist: Jeder Aufruf wird mit dem Plan gefragt
  (der volle Pfad nur im eigenen Fenster des Frameworks), keine dauerhafte Freigabe, keine Vollmacht, nie ein Löschen;
  jedes andere Problem wird vor der Frage mit seinem Grund abgelehnt, und das Ergebnis sagt, ob repariert wurde und,
  wenn nicht, warum. `run_mojo_oracle` nimmt keinen Kontakt zu einem Board auf; der Befund eines Boards, auf das ein
  aufgezeichneter Fakt zeigt, nennt die Anfrage, die es prüft (`check_board`), und `{"board": "<Bezeichnung>"}` prüft
  dieses eine vertraute Board sofort. Eine KI nennt ein Board mit seiner Bezeichnung oder Geräte-ID, nie mit einer
  Adresse (ein Board ohne eigenen Namen, dessen Bezeichnung seine Adresse ist, mit seiner Geräte-ID).
- `2026-10-16 00:39 UTC` · `v3.1.0` **Die eigenen Dokumente des Frameworks in der Wissensbasis** (N12): **Tools > Index the
  Framework's Documentation...**, `llm-cli knowledge index-docs [--with-code]` und das MCP-Tool `index_framework_docs`
  (jedes Mal gefragt, läuft als Job) nehmen die Dokumentation des Frameworks (README, CONTRIBUTING, den Ordner `docs`)
  und auf Wunsch seinen Code und seine Konfiguration (nur was es mitliefert: nie deine Einstellungen, eigene Targets
  oder installierte Pakete) als Art `docs` in die Wissensbasis auf, damit Ditto das
  Innenleben des Frameworks erklären kann. Das passiert nie von selbst (bisher gab es die Indexierung, aber nichts rief
  sie auf); vorher wird ein Snapshot angelegt (ohne Platz dafür auf der Platte wird nichts aufgenommen, auch beim
  ersten Snapshot, gemessen an der Wissensbasis selbst; ein Snapshot, der sich nicht schreiben lässt, hält es
  ebenfalls an; bei wenig übrigem Platz sagen es die Frage oder der Befehl), eine erneut aufgenommene Datei wird
  ersetzt, eine gelesene, aber nicht aufgenommene Datei wird mit dem Grund genannt, und ein Export als Wissenspaket
  lässt diese Texte weg.
- `2026-10-16 02:12 UTC` · `v3.1.0` **Deployment auf ein Board über ein Netzwerk, das wegbricht** (achte Runde, N4 und N5): Du nennst das Board über
  seine Adresse oder seinen Hostnamen (`myboard.local`; `llm-cli deploy run --host`, `--ip` bleibt als alter Name).
  Bricht das Netzwerk während eines Deployments weg (ein Board nur mit WLAN), wartet das Deployment auf das Board
  (Vorgabe 300 s, `--wait`), zeigt mit Zeit und Grenze, dass es wartet, und lässt sich abbrechen („Abbrechen“ im
  Deployment-Fenster, Strg+C in der CLI, `cancel_job`); das Ergebnis sagt dann, ob `deploy.sh` schon gestartet war,
  auch wenn das Netzwerk genau beim Start wegbrach. Es meldet sich mit derselben Prüfung des Host-Schlüssels neu an
  und macht weiter: Der Upload setzt bei den angekommenen Bytes fort, sobald ihre sha256 passt, und `deploy.sh` läuft
  auf dem Board für sich und wird einmal gestartet, nie zweimal. Ergebnisse von `deploy_to_device` haben zusätzlich
  `reason_code`, `resumed` und `waited_s`; sein Fortschritt nennt das Board über deinen Namen dafür.
- `2026-10-16 02:12 UTC` · `v3.1.0` **Warum ein Board nicht erreichbar ist** (N6): die Grund-Codes `device_host_down`, `device_port_closed`,
  `device_auth_failed` und `device_host_key_changed` (`orchestrator/runtime/device/reasons.py`) mit dem, was passiert
  ist, und dem nächsten Schritt für die Person auf Englisch und Deutsch, in GUI und CLI. Eine KI bekommt den reinen
  Code mit einem nächsten Schritt, ohne Adresse und ohne Konto; sie sind die Blocker der Board-Tools und ersetzen
  `device_unreachable` und `host_key_changed` des Faktenkatalogs.
- `2026-10-16 02:12 UTC` · `v3.1.0` **KV-Cache des Servers auf einem Board** (N7): `f16`, `q8_0` oder `q4_0` (`-ctk`/`-ctv`, geprüfte Wörter der
  gemeinsamen Startregel und des Startskripts). Standardmäßig automatisch: `q8_0`, wenn neben dem Modell auf dem Board
  wenig Speicher frei bleibt (aus seiner Probe), sonst `f16`; du kannst immer einen Typ wählen, und `f16` schaltet ihn
  aus. Gewählt mit `llm-cli device settings --kv-cache` oder im Deployment-Fenster (eine gespeicherte Wahl, die das
  Fenster nicht zeigt, bleibt, außer du wählst dort); die systemd-Unit und der Startbefehl nehmen ihn aus den
  Deploy-Einstellungen des Boards, ein im Deployment-Fenster gemachtes Paket nennt ihn im Startbefehl seines
  `deploy.sh`, und die Frage von `deploy_device_runtime` nennt ihn.
- `2026-10-16 02:12 UTC` · `v3.1.0` **„Getestet auf Board X“** (N3): Ein bestandener Benchmark auf dem Board (`llm-cli device runtime verify` oder
  `deploy` mit `--bench-model`, `run_device_benchmark` und der neue Teil „Benchmark auf einem Board“ im
  Deployment-Fenster) wird bei jedem Build dieses Modells im Ausgabeordner, im Build-Ordner des Frameworks und in den
  Ordnern, in die Builds gespeichert wurden, vermerkt (`device_tests.json`, gefunden über die sha256 des Modells), mit
  dem KV-Cache der Messung neben dem, auf den der Server des Boards eingestellt ist. Das Deployment-Fenster zeigt einen
  solchen Build als „getestet auf <Board>“ und trägt nach dem Deployment eines GGUF-Modells Board und Modell für diese
  Messung ein.
- `2026-10-16 16:20 UTC` · `v3.1.0` **Die Hände der KI im Fenster: das GUI-Tool `gui`, für Ditto und für KI-Apps gleich** (`orchestrator/tools/tools_gui.py`,
  `orchestrator/tools/gui_surface.py`, `orchestrator/tools/gui_bridge.py`, `orchestrator/gui/form_surface.py`): Das
  Build-Formular, der Assistent für Target-Module (Seite für Seite) und der Dialog der KI-Einstellungen melden ihre
  Felder an, und eine KI liest, was du eingegeben hast, und füllt Felder sichtbar aus. Ein Tool mit einem Feld
  `action` (`read_form`, `fill_form`, `wizard_state`, `wizard_open`, `wizard_fill`, `wizard_next`, `wizard_back`,
  `wizard_docs`, `show_window`) ersetzt die fünf GUI-Tools der Entwicklungsversion, so listet ein MCP-Client
  genau 40 Tools, so viele, wie manche Clients höchstens nehmen. Ditto und jeder MCP-Client nutzen dasselbe Tool und
  denselben Code (`GuiCore`, im GUI-Prozess): Ditto direkt, der Server eines MCP-Clients über eine private Brücke zum
  offenen Fenster. Nur dieses Konto erreicht die Brücke: ein AF_UNIX-Socket im Ordner `gui_bridge` des Benutzerordners
  (0700; unter Windows eine Named Pipe mit zufälligem Namen), ein zufälliger Schlüssel in `gui_bridge/bridge.json`
  (0600), den beide Seiten nachweisen, bevor etwas gesendet wird, unter Linux das Konto der Gegenseite geprüft, und
  nur JSON-Nachrichten. Das erste Framework-Fenster bedient die KI-Apps; ein anderes offenes Fenster übernimmt, wenn
  es geschlossen wird. Ist kein Framework-Fenster offen, wird `gui` mit dem neuen Blocker `gui_not_open` abgelehnt
  („Das Framework-Fenster öffnen.“; Version 4 der Vollmacht-Regeln); es bleibt aufgeführt. Lesende Aktionen werden wie
  Lese-Tools entschieden, die anderen wie ein Tool, das etwas ändert (standardmäßig mit Frage); deine Einstellung für
  `gui` gilt je Aufrufer (Ditto, die lokalen stdio-Clients, jedes benannte Token), ein neues Token kann es nicht
  nutzen, und eine Frage, die ein Client nicht zeigen kann, wird eine wartende Freigabe. Geheimnisse sind nur
  „gesetzt“ oder „nicht gesetzt“ und werden nie ausgefüllt; lokale Dateien erreichen die KI als Labels, und kein
  Home-Ordner (auch nicht der eines anderen Kontos) erreicht sie mit Namen; ein Feld, das du gerade bearbeitest, oder
  ein Wert, den du gewählt hast, wird nie überschrieben; ein Ausfüllen, das über die Logik des Formulars deine Wahl
  ändern würde, wird ganz zurückgenommen. Jedes ausgefüllte Feld nennt, wer es ausgefüllt hat: Ditto in Lila, eine
  KI-App in einer anderen Farbe mit dem Namen ihres MCP-Tokens oder ihrem eigenen Namen in Anführungszeichen als ihre
  Angabe (eine App sieht nie aus wie Ditto); **KI-Änderungen rückgängig machen** nimmt alle KI-Änderungen zurück und
  steht im Audit-Log, mit dem, der ausgefüllt hatte. Nichts wird abgeschickt: Start Build, Finish im Assistenten und
  Save bleiben deine Klicks, und ein Modul, das eine KI ausgefüllt hat, wird als KI-erstellt markiert, sodass du
  seinen ersten Build einmal siehst. Die KI-Einstellungen lassen eine KI nie den Anbieter, die Adresse, die
  Datenschutzstufe oder die Ersatzkette ändern. Jeder Aufruf geht durch die Tool-Registry des Aufrufers selbst
  (Berechtigungen, Grenzen, Audit-Eintrag mit dem Aufrufer).
- `2026-10-16 00:55 UTC` · `v3.1.0` **Die Board-Empfehlung aus der Hardware-Probe** (`orchestrator/runtime/board_recommendation.py`): Nach einer Probe
  empfiehlt der Builder das Board des passenden Targets mit seiner Quelle (der SoC der Probe oder der Board-Name der
  Probe in der Liste bekannter Boards des Targets) und wie sicher es ist. Nur ein genauer Treffer wird eingetragen;
  sonst werden die Kandidaten und der Grund gezeigt, und du wählst; bis du wählst, fragt **Start Build**, ob das Board
  im Formular deins ist. Ein Board, das du gewählt hast, wird weder durch eine spätere Probe noch durch eine KI
  ersetzt, und ein Target, das du gewählt hast (auch über ein Board, das du gewählt hast, oder das eines Rezepts),
  bleibt auch: Das Target der Probe wird dann mit einem Klick angeboten. **Ask Ditto for Config** füllt das
  Build-Formular genauso wie Dittos GUI-Tools (markiert, rückgängig zu machen, deine eigenen Werte bleiben; das
  Protokoll nennt jeden Wert, den es nicht eingetragen hat, und warum), und eine Modell- oder Datensatzdatei, die du
  im Dateidialog gewählt hast, zählt als deine Wahl. Das Nachschlagen des Board-Namens online öffnet deinen Browser
  erst, wenn du zustimmst. Passt kein Target, bietet der Builder **Target mit dem Assistenten erstellen** (beginnend
  mit dieser Probe) und **Ditto fragen** an (eine Frage im Chat, die du abschickst; ein Entwurf, den du dort getippt
  hast, bleibt).
- `2026-10-16 00:55 UTC` · `v3.1.0` **Dokumentations-Links für Deep Ingest** (`orchestrator/Core/doc_sources.py`): Die `docs_*`-Links des
  Quellenkatalogs für den Hersteller der Probe und das SDK füllen das Deep-Ingest-Fenster des Assistenten; du prüfst
  sie und startest das Einlesen. Sagt Ditto, dass für ein Modul Informationen fehlen, bietet der Assistent Deep Ingest
  mit diesen Links an. KI-Clients lesen sie über die Ressourcen `lcf://knowledge/doc-sources` und
  `lcf://knowledge/doc-sources/{probe_id}`, nur lesend; der MCP-Prompt `add_board` verweist auf sie, wenn
  Informationen fehlen. Der Kopf des Katalogs und die Dokumente sagen jetzt, dass diese Links zur Laufzeit gelesen
  werden.
- `2026-10-16 00:55 UTC` · `v3.1.0` **Build-Fortschritt und Live-Protokoll im Builder** (`orchestrator/gui/builder_parts.py`): ein Fortschrittsbalken mit
  dem Schritt und dem Prozentwert aus dem Build-Service (der eigene Schritt des laufenden Builds, siehe Behoben) und
  darunter das Protokoll des Builds live (Geheimnisse geschwärzt, volle Pfade, reiner Text, jede Zeile einmal, höchstens
  20.000 Zeilen in der Ansicht; eine KI, die das Protokoll liest, bekommt die Ordner als Label), mit Suchfeld und einem
  Filter für Info, Warnungen oder Fehler. Zeilen, die der Service nicht mehr liefert, werden vermerkt.
- `2026-10-16 08:38 UTC` · `v3.1.0` **Ditto ist als experimentell gekennzeichnet** (achte Runde, Q-2; `orchestrator/utils/ditto_notice.py`): Ditto
  bleibt optional. Der Chat-Bereich und die KI-Einstellungen zeigen ein Abzeichen **Experimentell**, und ein Hinweis
  sagt einmal je Benutzer, auf Deutsch oder Englisch: „Nutzung auf eigene Gefahr und Verantwortung. Der Ersteller von
  LLMCF haftet nicht.“ Er wiederholt den Gewährleistungsausschluss aus `LICENSE.txt` und fügt ihm nichts hinzu. In der
  GUI bleibt er oben im Chat-Bereich, bis du auf **Verstanden** klickst, und blockiert nichts; ein ausgeblendeter
  Chat-Bereich zeigt sich dafür einmal (ohne den Fokus), weil der Builder und der Modul-Assistent Ditto ohne den
  Chat-Bereich nutzen. `llm-cli ditto` und `llm-cli module generate-ai` geben ihn an einem Terminal einmal auf stderr
  aus (ohne Terminal wird nichts ausgegeben oder gespeichert). README und Features sagen dasselbe.
- `2026-10-16 09:37 UTC` · `v3.1.0` **Lizenz und Urheberrecht jeder gecrawlten Seite** (achte Runde, Q-1 und Q-1'; `orchestrator/rag/licences.py`):
  Deep Ingest hält je Seite fest, bevor die Fußzeile entfernt wird, einen Lizenz-Link (`rel="license"`, den
  HTTP-Header `Link`), Lizenz-Metadaten (`<meta name="license">`, `dc.rights`, `dcterms.license`, schema.org
  `license`; in einem PDF seine XMP-Metadaten), einen Creative-Commons-Link in der Fußzeile oder in einem Satz, der
  die Seite lizenziert, und einen ausdrücklichen Urheberrechtshinweis; bei Code von GitHub die Lizenzdatei des
  Repositorys, wenn derselbe Crawl sie gelesen hat (sonst hat der Code keine bekannte Lizenz; sie gilt nie für Issues,
  Pull Requests, Diskussionen, das Wiki oder Releases). Nur was die eigene Lizenz der Seite nennt, zählt: ihre
  Adresse, SPDX-ID, ihr eigener Titel mit Version oder ihr üblicher Erlaubnistext, nie eine nebenbei erwähnte Lizenz,
  ein Bildnachweis, ein Link im Text eines PDFs oder eine andere Version; ein bloßer Link wiegt nie „All rights
  reserved“ auf. `llm-cli knowledge sources` listet jede Quelle mit ihrer Lizenz, ihrem Hinweis
  und dem, was ein Wissenspaket von ihr enthielte, und warum; `list_knowledge_sources` gibt KI-Clients die Lizenz-ID,
  ihren Zustand und die Art der Weitergabe nur in festen Wörtern (der Hinweis ist Text der Website und erreicht nie
  eine KI).

### Geändert
- `2026-10-29 21:26 UTC` · `v3.1.0` **Der Bauplan besteht aus drei Dateien: dem Design, der Roadmap und dem Changelog, und jede Entscheidung steht im
  Design**: `docs/BLUEPRINT_DE.md` enthielt Design und Roadmap in einem Dokument; es ist
  Wort für Wort aufgeteilt in `docs/DESIGN_DE.md` (was das Framework ist, jeder Baustein und jede Entscheidung mit dem,
  was sie sagt, wie der Code sie umsetzt und warum) und `docs/ROADMAP_DE.md` (was kommt, nur „in Arbeit“ und „geplant“),
  jedes mit seinem englischen Zwilling, und `docs/BLUEPRINT_DE.md` bleibt als kurzes Verzeichnis, dessen Tabelle jeden
  alten Anker an seinen neuen Ort schickt. Der Changelog hat keinen Abschnitt `[Unreleased]` mehr: Jeder seiner Einträge
  wurde am Code geprüft und gehört zu dieser Version 3.1.0 (`pyproject.toml` und `orchestrator.__version__` sagen
  3.1.0), geplante Teile sind in die Roadmap gezogen, und jeder Eintrag jeder Version beginnt mit Zeitstempel und
  Version des Commits, der ihn zuerst geschrieben hat (`` `JJJJ-MM-TT HH:MM UTC` · `vX.Y.Z` ``, der deutsche Eintrag mit
  dem Stempel seines englischen Zwillings); jede Version hat ihren Link. Das Design enthält jede Entscheidung des
  Maintainers beim Baustein, den sie betrifft (was, wie, warum; eine ersetzte Entscheidung als eine Zeile Geschichte),
  und sagt, dass das Entscheidungsprotokoll außerhalb des Repositorys liegt. Die Vermerke „(unveröffentlicht)“ sind aus
  jedem Dokument verschwunden, und die Versionszeilen sagen 3.1.0. Die MCP-Ressourcen `lcf://docs/DESIGN` und
  `lcf://docs/ROADMAP` (und `_DE`) stehen neben `lcf://docs/BLUEPRINT`, das das Verzeichnis liefert.
  `tests/test_docs.py` prüft die drei Dateien und das Verzeichnis, dass kein Abschnitt ohne Datum ist, den Stempel jedes
  Eintrags (seine Version ist die seines Abschnitts, sein Datum nicht nach dem des Abschnitts), dieselben Abschnitte,
  Arten, Anzahlen und Stempel auf Englisch und Deutsch, nur die sechs Arten mit der neuesten Version zuerst und einem
  Link je Version, keine Zeile „fertig“ in der Roadmap und keine Roadmap-Zeile, die auch ein Changelog-Eintrag ist,
  jeden relativen Link und Anker, eine Prüfung der drei Dateien auf private Daten (keine Adresse außerhalb der
  Dokumentationsbereiche, keine E-Mail-Adresse, kein Home-Ordner, keine tokenähnliche Zeichenkette) und einen Block
  „Entscheidungen“ in jedem Baustein des Designs.
- `2026-10-23 22:37 UTC` · `v3.1.0` **Offline-Modus: Deine Ausnahmen zählen nur dafür, was er erreichen darf, ein Name mit lokalen und öffentlichen
  Adressen zählt nach seinen lokalen, und dein eigener Crawl liest dein eigenes Netz**: Die Regel des eigenen Netzes beantwortet jetzt zwei Fragen mit einer API, `check_reach` (darf der Offline-Modus
  das erreichen: deine Ausnahmen zählen) und `check_location` (wo steht dieser Server: sie zählen nie). Der
  Datenschutzfilter und die Kennzeichnung lokal/Cloud eines Anbieters fragen die zweite; ein öffentlicher Host, den du
  als lokal zählst, behält also den Datenschutzfilter, online wie offline, und seine Kennzeichnung
  (`ProviderPreset.is_local` und `is_local_url` nehmen keine Einstellungen mehr); die Erklärungen in **Datei >
  Einstellungen… > Lokales Netz** und bei `llm-cli config local-network` sagen das. Ein Name, der zu Adressen in
  deinem Netz und im Internet auflöst (ein Heim-Router, der auch eine globale IPv6-Adresse einträgt), zählt jetzt als
  lokal, und jede Verbindung geht nur an seine geprüften lokalen Adressen (der Anbieter-Client, der Download-Adapter
  nur für das eigene Netz, die `http.curloptResolve`-Festlegung von git, der Crawler); vorher wurde er abgelehnt. Ein
  Deep Ingest, den du im Offline-Modus startest, liest Seiten auf diesem Computer und in deinem eigenen Netz (vorher
  lehnte er ab); `crawl_docs_site` einer KI bleibt im Offline-Modus abgelehnt. Mit deinem eigenen Headscale zählt
  eine Adresse des VPN nur für diesen Computer oder ein Gerät des Tailnets als lokal (`tailscale status --json`), und
  eine private Adresse hinter der Subnet-Route eines Geräts zählt wie eine VPN-Adresse. Eine Auflösung und die
  VPN-Prüfung gelten 5 Minuten und werden nach einer gescheiterten Verbindung verworfen, statt für den ganzen Lauf.
- `2026-10-23 23:28 UTC` · `v3.1.0` **Offline-Modus: Ein Build nutzt ein Modell, das schon auf diesem Computer ist, und Docker-Images kommen nur von
  diesem Computer oder aus deinem eigenen Netz** (Konsolidierungskette hf-local). Ein Build, den du im Offline-Modus startest, lädt sein Modell nicht mehr von Hugging Face
  (`BuildEngine._stage_model` las den Offline-Modus nicht; nur Builds einer KI und die Commit-Prüfung der GUI lehnten
  ab): Ein Modell, das du mit seiner Hugging-Face-ID nennst, kommt ohne jede Verbindung aus seiner vollständigen Kopie
  auf diesem Computer (`orchestrator/Core/local_models.py` `local_copy`: die eigene Kopie des Builders, die sein
  Bereitstellen jetzt als vollständig vermerkt; ein Modellordner, den der Hugging-Face-Browser geladen hat; der alte
  Cache von huggingface_hub). Ohne Kopie startet nichts, und die Modelle, die schon hier sind, werden mit ihren Labels
  aufgeführt (der Modellordner und die mit der KI geteilten Ordner mit ihren Referenzen auf lokale Dateien, die Kopien
  des Builders mit ihrer Repository-ID, die Eingaben früherer Builds mit ihrem Pfad): `llm-cli build start` gibt sie
  aus und nimmt mit `--model` ein Label aus der Liste oder einen lokalen Pfad (am Terminal wird gefragt, ohne Terminal
  Exit-Code 2), der Builder-Tab öffnet eine Auswahl mit einem Öffnen-Dialog für eine eigene Modelldatei oder einen
  Modellordner, und der Build-Plan einer KI nennt nur die Labels (kein Host-Pfad; eine Dateiwahl triffst nur du).
  `llm-cli ditto models download` (und Ditto > Lokale Modelle...) lehnt im Offline-Modus in klaren Worten ab und nennt
  die Ditto-Modelle, die schon hier sind; ein lokaler Modell-Spiegel bedient es weiter. Ein Paket mit Docker-Images
  (`deploy package --docker`, der Tab Deployment, `create_deploy_package` einer KI mit `include_docker_images`) zieht
  im Offline-Modus kein per Digest festgelegtes Image mehr von außerhalb deines eigenen Netzes: Es nutzt Images, die
  schon hier sind, oder eine Registry, die die eine Regel des eigenen Netzes als lokal zählt, und hält sonst an und
  nennt das Image (`utils/image_ref.offline_pull_refusal`). Das Target-Image wird im Offline-Modus weder gezogen noch
  gebaut: Es kommt das Image des Targets, das früher mit denselben Einstellungen gebaut wurde (neues Label
  `org.llm-framework.inputs`), und ohne eines hält der Build an und nennt die Basis-Images und den Schritt, der online
  nötig ist. Der Security-Scan des Builds läuft im Offline-Modus mit Trivy ohne jedes Netz und mit der
  Schwachstellen-Datenbank, die er schon hat (`--skip-db-update`, `--offline-scan`); sein Image wird nur aus einer
  Registry in deinem eigenen Netz gezogen, sonst entfällt der Scan mit einer Warnung (vorher zog der Scan
  `aquasec/trivy` von Docker Hub, und Trivy lud seine Datenbank). Tests: `tests/test_offline_models.py`,
  `tests/test_offline_images.py`, `tests/test_review_build_engine.py`.
- `2026-10-23 23:48 UTC` · `v3.1.0` **Die eigene OpenSSH-Einstellungsdatei des Frameworks; OpenSSH liest weder `~/.ssh/config` noch
  `/etc/ssh/ssh_config`**: Jeder Aufruf des OpenSSH-Clients dieses Computers (der
  Rückfallweg ohne paramiko) bekommt vom einen Bauer der Befehlszeile (`orchestrator/remote/transport.py`
  `openssh_options`) `-F` mit `ssh_config` im Zustandsordner des Frameworks, bei der ersten Nutzung nur für den
  Besitzer lesbar angelegt und nur mit dem, was du hinzufügst: `llm-cli deploy ssh-config show|edit HOST --line
  ...|import HOST` und **Boards > Boards und Geräte... > SSH-Einstellungen...** zeigen sie, setzen den `Host`-Block
  eines Boards oder übernehmen einen Block aus deiner eigenen `~/.ssh/config`, nachdem er gezeigt wurde (diese Datei
  wird nur gelesen). Die Vertrauensoptionen bleiben vorn auf der Befehlszeile, wo der erste Wert gilt, und Zeilen,
  die sie ändern, einen Befehl ausführen, eine Datei einbinden oder Verbindungen teilen würden, werden mit Grund
  abgelehnt (`StrictHostKeyChecking`, `UserKnownHostsFile`, `GlobalKnownHostsFile`, `KnownHostsCommand`,
  `HostKeyAlias`, `HostName`, `LocalCommand`, `RemoteCommand`, `Include`, `Match`, `ControlMaster`, Weiterleitungen,
  ...); ein `ProxyJump` oder `ProxyCommand` kommt erst hinzu, nachdem du gelesen hast, was er tut, und Ja gesagt hast
  („Nein“ ist die Vorgabe), mit Audit-Eintrag. Eine von Hand bearbeitete Datei mit einer abgelehnten Zeile stoppt
  jeden OpenSSH-Aufruf mit Grund (`local_problem`). Kein KI-Tool schreibt die Datei
  (`orchestrator/remote/ssh_config.py`; geschrieben nur von `person_steps.save_ssh_block` für CLI und GUI); paramiko
  liest keine Einstellungsdatei. Ein `%` in den Pfaden des eigenen Schlüssels und der `known_hosts` des Frameworks
  wird dort, wo OpenSSH Tokens ersetzt, als `%%` geschrieben, so dass ein Zustandsordner mit `%` im Namen funktioniert
  (ein Test mit echtem `sshd`); unter Windows wird der Pfad für `-F` mit Schrägstrichen übergeben. Geteilte
  Verbindungen (`ControlMaster`) bleiben aus; sie stehen als Option in der Roadmap. Tests: `tests/test_ssh_config.py`,
  `tests/test_remote_system_ssh.py` (die festgehaltenen Befehlszeilen beginnen jetzt mit `-F`).
- `2026-10-23 23:48 UTC` · `v3.1.0` **Die Temperatur des Boards während der Prüfungen darauf, mit einer Warnung, wenn es heiß ist**: Die Prüfungen eines Laufzeit-Deployments, `llm-cli device runtime verify` und der Benchmark (CLI,
  Fenster Boards und Geräte, Deployment-Tab, die Tools der KI) lesen die Thermalzonen des Boards (Temperatur, Typ,
  Trip-Points) und auf einem Raspberry Pi `vcgencmd` mit einem nur lesenden Befehl über die Sitzung, die sie schon
  haben, vor dem kurzen `llama-bench`-Lauf und danach; nichts wird installiert. Die Grenze ist der eigene
  passive (sonst hot) Trip-Point der Zone, sonst ein vorsichtiger Standardwert je SoC-Familie (80 °C für einen
  Raspberry Pi und andere Boards, 85 °C für Rockchip), nie über dem kritischen Trip-Point minus 10 °C; die weiche
  Temperaturgrenze der Firmware zählt als heiß. Die Prüfzeilen nennen die Temperatur; ein heißes Board bekommt eine
  Warnung in deiner Sprache mit dem, was hilft (ein Kühlkörper oder ein Lüfter, weniger Threads, eine kleinere
  Quantisierung, eine Pause zwischen den Läufen), und eine Zeile zu Mojo: Mojo Oracle warnt vor einem Board, das bei
  seinen letzten Prüfungen heiß war (bei den Fakten des Boards in `device_deploys.json` vermerkt), bis eine kühlere
  Messung sie ersetzt. Ein heißes Board lässt keine Prüfung scheitern. Eine KI bekommt dieselben Fakten auf Englisch
  (`temperature`, `temperature_note`) ohne Pfad und ohne Konto. Kein Schlüssel der Hardware-Untersuchung
  (`orchestrator/runtime/device/thermal.py`; `VerifyReport.heat`). Tests: `tests/test_board_heat.py`.
- `2026-10-23 23:48 UTC` · `v3.1.0` **Ein abgebrochener Benchmark stoppt auch auf dem Board** (der offene Punkt der wave-3 trust-followups):
  `llama-bench` läuft auf dem Board selbständig; ein Abbrechen im Fenster Boards und Geräte oder des Jobs einer KI,
  Strg+C an einem Terminal und das eigene Zeitlimit des Verfolgens stoppen jetzt genau den Prozess
  (seine Prozessgruppe, wo das Board `setsid` hat), den das Framework dort gestartet hat, über die PID, die es im
  Ordner des Laufs vermerkt hat, nie ein Programm, das über seinen Namen gefunden wird; hat das Abbrechen die
  Verbindung geschlossen, stoppt es eine neue Anmeldung mit derselben Prüfung des Host-Schlüssels
  (`RemoteSession.for_cleanup`). Wo das Board ein funktionierendes `timeout` hat, umschließt auch das Board selbst den
  Lauf mit seiner Grenze (900 s), und die Prüfung nennt sie, wenn sie den Lauf beendet hat. Das Aufräumen des Ordners
  des Laufs bleibt wie bisher. Tests: `tests/test_bench_stop.py`.
- `2026-10-23 23:48 UTC` · `v3.1.0` **Ein Ziel für die Audit-Einträge der Person zu Boards**: Die CLI, die GUI (der
  Deployment-Tab, seine Hardware-Untersuchung, das Fenster Boards und Geräte) und die Zustimmungen der Person hinter
  den Schritten des Dienstes schreiben ihre Einträge zu Geräten, Vertrauen und Zustimmungen über
  `person_steps.device_audit` (das Log der Tool-Registry, sonst die `audit.db` je Benutzer); `audit` des Fensters
  Boards und Geräte und der Zustimmungseintrag der CLI öffnen kein eigenes mehr. Ein Test hält fest, dass jede
  Oberfläche jeden Eintrag genau einmal schreibt (`tests/test_audit_sink.py`).
- `2026-10-23 23:48 UTC` · `v3.1.0` **Ein belegtes `deploy devices edit` im Fenster Boards und Geräte sagt wie die CLI, warum**: Eine Änderung von
  Adresse oder Host-Schlüssel eines Boards, die ein anderer Teil des Frameworks gerade hält (`LockTimeout`) oder die
  eine Datei auf diesem Computer verhindert, zeigte „Der Schritt ist fehlgeschlagen: <Meldung>“; jetzt zeigt sie den
  einfachen Grund der CLI (`local_problem`, „etwas auf diesem Computer“) über den gemeinsamen Fehlertext der
  Schritte, und nichts wird geändert. Die Texte der anderen Schritte bleiben, wie sie waren (festgehalten).
- `2026-10-23 23:48 UTC` · `v3.1.0` **Der Docker-Zweig der `deploy.sh` eines Pakets gibt das Modell an den Inferenz-Container**: Er installiert das
  Modell wie der native Zweig (nach `$MODEL_DIR`, standardmäßig `~/models`) und startet den Container mit diesem
  Ordner nur lesbar unter `/models` eingebunden und `MODEL_FILE`, das das Modell dort nennt; vorher startete der
  Container ohne das Modell. Das erzeugte Skript läuft in einem Test mit einem Ersatz für `docker`
  (`tests/test_deploy_docker_model.py`).
- `2026-10-29 15:08 UTC` · `v3.1.0` **Die Hardware-Probe des Boards steuert jeden Build; NPU-Formate nur mit seiner NPU**: Ein Build-Auftrag nennt die Probe des Boards mit ihrer ID (`llm-cli build start --probe ID`,
  `BuildRequestIn.probe`; der Builder-Tab die Probe, die er zuletzt importiert oder erfasst hat, auch für ein Rezept,
  das er wie festgelegt baut, `BuildService.start_recipe(probe=...)`); ohne sie gilt die
  neueste gespeicherte Probe eines Boards des SoC des Auftrags, und eine Probe eines anderen Boards wird abgelehnt: ein
  anderes Board des Targets, ein Board eines anderen SoC (ein RK3588S zählt als RK3588) oder ein System einer anderen
  Architektur als der des Targets (die Probe dieses PCs für ein Rockchip-Board); der Builder-Tab nutzt seine Probe nur
  für das Target, zu dem sie passte. Die Build-Engine schreibt sie in den Ordner des Builds und bindet sie nur lesbar in jeden Build-Container ein, auch in
  den Importance-Matrix-Job, als `HARDWARE_CONFIG_FILE`: Die Stufe config plant den Build für dieses Board, und der
  sha256 der Probe gehört zu einem identischen Build. Die Formate folgen der Probe über ein Urteil
  (`build_formats.format_refusal`): RKLLM und RKNN nur, wenn die Probe die Rockchip-NPU zeigt, sonst GGUF; RKLLM nur
  für RK3588, RK3576, RK3562 und RV1126B (nicht RK3566 oder RK3568) und nur auf einem x86_64-Build-Rechner
  (RKLLM-Toolkit 1.3.1 liefert nur Wheels für Linux x86_64); GGUF und RKNN (rknn-toolkit2 2.3.2 hat aarch64-Wheels)
  auch nativ auf einem ARM-Build-Rechner. Der Build-Dienst lehnt nach der eigenen Ablehnung des Targets mit dem Grund
  ab; der Builder-Tab bietet nur die übrigen Formate an.
- `2026-10-29 15:08 UTC` · `v3.1.0` **`GGML_AVX512` nur mit dem ganzen AVX-512-Satz; die Vorlage plant x86 wie das Build-Rezept**:
  `GGML_AVX512` kompiliert für AVX-512 F, CD, VL, DQ und BW, aber `SUPPORTS_AVX512` der Probe ist nur AVX-512 F, also
  bekam ein Xeon Phi (Knights Landing) `-mavx512bw` und ungültige Befehle. Das Build-Rezept und beide Stufen config
  nutzen es jetzt nur, wenn die CPU-Flags der Probe jeden Teil nennen, sonst den AVX2-Plan (`recipe.AVX512_SET`,
  `avx512_missing`; Rezeptversion 4). Die Stufe config der Vorlage hat den x86-Block von Rockchip Byte für Byte:
  ausdrückliche Merkmale für einen anderen PC, `-march=native` nur für diesen Build-Rechner.
- `2026-10-29 15:08 UTC` · `v3.1.0` **Jeder `cmake`-Aufruf eines Moduls wird geprüft, und auch das Dockerfile eines Targets**: `build.sh` prüft die
  Wörter jedes `cmake`-Aufrufs der Module (auch in ihren Befehlen für Einrichtung, Umwandlung und Paket), wie die
  Shell sie erweitert hat, mit `module_flag_problem --alone` in `target_module.sh`, bevor cmake läuft, und ein
  abgelehnter Aufruf startet cmake nicht; vorher wurden nur die `CMAKE_FLAGS` des Moduls beim Cross-Build des Pakets
  geprüft. `validate_target_folder` liest auch die Zeilen des Dockerfiles eines Targets, die die Dockerfiles der
  Vorlage nicht haben, auf eine llama.cpp-Option, die herunterlädt. Die Urteile bleiben in dieser einen Funktion. Ein
  Project-Include (`CMAKE_PROJECT_INCLUDE`, `CMAKE_PROJECT_INCLUDE_BEFORE`, `CMAKE_PROJECT_<name>_INCLUDE`,
  `CMAKE_PROJECT_TOP_LEVEL_INCLUDES`) führt ein Skript aus, das jede Option wieder einschalten kann, und wird deshalb
  wie `-C` und `-P` abgelehnt (`recipe.refused_option`, beide Urteile).
- `2026-10-29 15:08 UTC` · `v3.1.0` **Rockchip-Image in zwei Stufen; die Format-Helfer der Vorlage sind echt**: Die Stufe `builder`
  baut die Werkzeuge von llama.cpp und die drei venvs mit jeder Festlegung; das Image bekommt die venvs und den
  Quellbaum mit seinen Werkzeugen an denselben Pfaden und nur, was die Build-Stufen ausführen (kein `build-essential`,
  `python3-dev`, `python3-venv` oder `curl`), und behält den Benutzer `llmbuilder` und den Entrypoint; hadolint hat
  eine Warnung weniger. Auf einem arm64-Build-Rechner fehlt das RKLLM-venv, mit dem Grund in
  `/opt/venv-rkllm/NOT_INSTALLED`, den `rkllm_module.sh` und der Test des Entrypoints melden. `rknn_module.sh` und
  `rkllm_module.sh` der Vorlage klonten die Toolkits auf ihrem neuesten Commit und installierten Wheels während des
  Builds (der kein Netzwerk hat) und wandelten nichts um: Jetzt sind sie die Helfer von Rockchip, nutzen das venv des
  Images und lehnen ohne es schlicht ab.
- `2026-10-23 17:16 UTC` · `v3.1.0` **`install.sh` auf jeder Linux-Familie, über die Paketverwaltung der Familie**: Der Installer
  erkennt die Familie aus `ID` und `ID_LIKE` in `/etc/os-release` mit der Tabelle der Hardware-Untersuchung und
  installiert, was er braucht (Python 3.11 bis 3.14, `rsync`, Docker), mit `apt`, `dnf`, `zypper`, `pacman` oder `apk`,
  unter den echten Paketnamen der Distribution; vorher kannte er nur `apt` (auch für Python und `rsync`: `rsync` wurde
  mit `apt-get` installiert, und ein Fehler blieb unbemerkt). Python: das `python3` der Distribution und, wo das älter
  als 3.11 ist (RHEL 8/9 und ihre Nachbauten, openSUSE Leap 15), eines mit Nummer im Namen (`python3.13`, `python3.12`,
  ...; `python313`, `python312`, ...), mit dem dann die virtuelle Umgebung angelegt wird. Docker: Dockers apt-Repository
  wie bisher; unter Fedora, RHEL und CentOS Stream Dockers rpm-Repository, dessen Schlüssel nur mit dem Fingerabdruck
  aus Dockers Installationsanleitung vertraut wird (`060A 61C5 1B55 8A7F 742B 77AA C52F EB6B 621E 9F35`, mit Quelle fest
  im Skript, geprüft wie der apt-Schlüssel), wobei die Repository-Datei nur diesen geprüften Schlüssel nennt und dnf
  jedes Paket prüft; wo Docker kein Repository veröffentlicht, das Paket der Distribution (`moby-engine` auf anderen
  Systemen, die auf Fedora aufbauen, `docker` unter Amazon Linux, openSUSE und SLES, wo das Containers Module mit
  `SUSEConnect` eingeschaltet wird, und unter Arch, Manjaro und EndeavourOS mit `docker-buildx`; `docker` aus Alpines
  Repository community). Rocky Linux, AlmaLinux, Oracle Linux und die übrigen RHEL-Nachbauten bekommen Docker CE aus
  Dockers RHEL-Repository (Das Framework braucht BuildKit, etwa für Hailo), mit derselben
  Schlüsselprüfung und der RHEL-Version aus `PLATFORM_ID` oder `VERSION_ID`; Podman (`podman-docker` aus der
  Distribution, das `podman.socket` der Person eingeschaltet) ist nur der Ersatzweg, wenn Docker für die Architektur
  nichts veröffentlicht, das Repository nicht erreichbar ist, der Schlüssel nicht passt, dnf kein Paket findet oder die
  Installation scheitert. Bevor dem Schlüssel vertraut wird, rechnet `dnf install --assumeno --allowerasing` aus, was
  dnf für Docker CE entfernen oder ersetzen müsste (`podman-docker`; unter Nachbauten von RHEL 8 auch `runc`, `podman`,
  `buildah`, ...), ohne etwas zu verändern: Der Installer nennt genau diese Pakete und fragt die Person am Terminal,
  und nur ein Ja nutzt `--allowerasing`; ein Nein (oder kein Terminal) entfernt nichts, nimmt die Repository-Datei und
  den Schlüssel zurück, die er geschrieben hat, und führt zum Ersatzweg Podman. Fedora, RHEL und CentOS Stream gehen
  ihren Weg genau wie bisher (kein Probedurchlauf von dnf, keine Frage, `dnf install -y` ohne `--allowerasing`; ein
  Konflikt hält mit dem Grund an): Die Frage und der Ersatzweg wurden nur für die Nachbauten entschieden
  (Konsolidierungsprüfung install-followups-v). Der Probelauf nennt beide Wege und warum; ein zweiter Lauf, bei dem
  `docker` Podman ist, sagt, wie man wechselt. Echt geprüft in Containern mit Rocky Linux 9.8 (Docker CE frisch; mit
  `podman-docker` und einem Nein; mit `podman-docker` und einem Ja). SLES: Gibt es kein Python 3.11 bis 3.14, bietet
  der Installer an, SUSEs Python 3 Module einzuschalten (`SUSEConnect -p sle-module-python3/<Version>/<Architektur>`,
  die Kennung in der Paketsuche des SUSE Customer Center geprüft), und fragt vorher; ein nicht registriertes System
  hält mit dem Schritt der Registrierung an, und der Hinweis zu Python nennt das Modul (auch eine Zeile im Probelauf).
  Keine Paketverwaltung wird angewiesen,
  eine Signatur zu überspringen oder einen Schlüssel von selbst zu übernehmen, und `pacman -Sy` (ein Teil-Upgrade) läuft
  nie. Unter Alpine kann das Framework selbst nicht laufen (onnxruntime, Teil seiner festgelegten Pakete, gibt es nicht
  für musl): Der Installer hält nach Docker an und verweist auf das Framework-Image, dessen Build-Skript dort auch `git`
  und GNU `tar` braucht (das `tar` von busybox kennt kein `--null`): Der Installer richtet sie mit `apk add git tar` ein
  (nur, was fehlt; der Probelauf nennt es). Jede andere Familie (Gentoo, Void,
  NixOS, ...) hält, wenn etwas installiert werden muss, mit der Familie und den Anleitungen an. Eine eigene
  `docker-ce.repo` der Person, in der Dockers Repository ausgeschaltet ist, wird nie ersetzt oder entfernt (der
  Installer hält an, bevor er etwas verändert, und sagt, wie man es einschaltet), und wo der Befehl `docker` Podman ist
  (ein zweiter Lauf, oder früher installiertes `podman-docker`), geht der Installer Podmans Weg statt über die Gruppe
  `docker`. Neu: `./install.sh --dry-run` zeigt den Plan (Familie, Paketverwaltung, Pakete, Repositorys,
  Fingerabdrücke der Schlüssel), ohne etwas zu verändern, zu laden oder aufzurufen und ohne Root-Rechte, mit Exit-Code
  0 oder 1, wie die Installation enden würde. Tests führen den Installer gegen die `/etc/os-release`-Dateien echter
  Distributionen mit nachgebauten Paketverwaltungen aus (`tests/test_install_distros.py`).
- `2026-10-23 22:32 UTC` · `v3.1.0` **Podman statt Docker: Das Framework findet es und lehnt ab, was es nicht kann**: Ist
  `DOCKER_HOST` nicht gesetzt und antwortet kein Docker-Dienst, setzt das Framework `DOCKER_HOST` für sich und die
  Programme, die es startet, auf den Podman-Socket der Person (`orchestrator/utils/docker_engine.py`, ein Helfer für
  die Build-Engine, das Builder-Image, Dittos Container, die eine Docker-Prüfung und
  `scripts/build_container_image.sh`; ein `DOCKER_HOST`, das die Person setzt, gilt immer). Unter Podman (geprüft mit
  Podman 5.8.2 und buildah 1.43.1): Images entstehen über Podmans API statt über `docker buildx`; ein GPU-Build mit
  einer NVIDIA-GPU wird abgelehnt, bevor er in die Warteschlange kommt, weil Podmans Docker-kompatible Schnittstelle
  Dockers GPU-Anfrage ohne ein Wort übergeht, und Dittos Container sagt dann, warum er auf der CPU rechnet; was
  BuildKit braucht, wird mit dem Grund und dem Weg zu Docker CE abgelehnt; `scripts/build_container_image.sh` baut mit
  `DOCKER_BUILDKIT=0`. `llm-cli mojo` nennt die Engine (`docker.daemon`) und Podmans Grenzen (`docker.engine`).
  Jeder Container des Frameworks entsteht über `create_container` (die Build-Stufen, der llama.cpp-Builder, Dittos
  Container): Unter rootless Podman, und das ist der Ersatzweg immer, bekommt einer, der als die Person läuft, Podmans
  `keep-id`; ohne ihn sieht ein solcher Container die Ordner der Person als die von root, und jeder Build hielt mit
  "Permission denied" an (gefunden und gegen Podman 5.8.9 rootless geprüft in der Konsolidierungsprüfung
  install-followups-v).
- `2026-10-23 17:39 UTC` · `v3.1.0` **Hardware-Probe: Version 3.1.0, breitere Hailo-Erkennung** (Konsolidierungskette probe-keys):
  `PROBE_TOOL_VERSION` ist in allen drei Probes 3.1.0 (neue Schlüssel sind eine Änderung des Schemas; HAILO_PLAN
  Frage 5, Vorgabe festgehalten). Die neuen Schlüssel sind nie Pflicht und nie `ON`/`OFF`-Schlüssel, darum
  wird ein Profil der Probe 3.0.0 gelesen und gespeichert wie bisher (getestet mit jedem Testprofil in Schema 2).
  `NPU_DEVICE` nimmt auch die Knoten `/dev/h1x-<N>` und `/dev/h1x` des Hailo-master-Treibers an, `NPU_MODEL` wird für
  einen Hailo gefüllt (`hailo-8l`, `hailo-10h`), und `SUPPORTS_HAILO` ist auch `ON` für den USB-Hailo-10H, einen
  Eintrag einer Hailo-sysfs-Klasse und ein Gerät, das `hailortcli scan` auflistet; `HAILO_FAMILY` und `HAILO_ARCH`
  gehen in den Leistungsschlüssel ein. Ein Board, dessen Probe einen Hailo ohne `hailortcli` sieht, bekommt jetzt
  `HAILO_FAMILY`, `HAILO_INTERFACE`, `HAILO_DEVICES` und die Warnung `not_determined:HAILO_ARCH`. Die Grenze von 60
  Sekunden für den Hailo-Teil in `hardware_probe.sh` hängt nicht mehr an `date +%s` (nicht POSIX; manchen
  busybox-Builds fehlt es): Ohne es zählen die ganzen Sekunden seit dem Start aus `/proc/uptime`. `hardware_probe.ps1`
  nennt die Schleifenvariable seines Hailo-Teils nicht mehr `$arch`: PowerShell unterscheidet bei Namen keine Groß-
  und Kleinschreibung, darum überschrieb sie den Wert `ARCH` des Skripts. `hardware_probe.sh`
  nutzt für die DRM-Knoten kein `ls | grep` mehr (ShellCheck auf Warnungsstufe sauber).
- `2026-10-23 17:59 UTC` · `v3.1.0` **Der Offline-Modus erreicht nur diesen Computer und dein eigenes Netz, und was dazugehört, entscheidest du**
  (L-NET und „L-NET final“): Eine Regel des eigenen Netzes (`orchestrator/utils/locality.py`)
  entscheidet jede Verbindung des Offline-Modus nach außen. Ein Servername zählt nach jeder Adresse, zu der er
  auflöst: Loopback, private (RFC 1918, `fc00::/7`) und Link-Local-Adressen sind lokal, ein `.local`-, `.lan`-,
  `.fritz.box`- oder einteiliger Name nur, wenn er zu einer solchen Adresse auflöst (früher zählte die Endung, auch
  mit einer öffentlichen Adresse; die Kennzeichnung „lokal“ des Datenschutzfilters folgt derselben Regel), und ein
  Name mit lokalen und öffentlichen Adressen zählt nach seinen lokalen (Eintrag unten). Eine
  Tailscale-Adresse (`100.64.0.0/10`,
  `fd7a:115c:a1e0::/48`) zählt nur als lokal, wenn das VPN ein Headscale in deinem eigenen Netz mit nur eigenen
  DERP-Relays ist, gelesen mit dem Befehl `tailscale` (`debug prefs`, `debug derp-map`); ein öffentlicher Name wie
  der eines Reverse Proxys ist nicht lokal. Du kannst ein VPN, einen Host oder einen Adressbereich in **Datei >
  Einstellungen… > Lokales Netz** oder mit `llm-cli config local-network` (neu) als lokal zählen, jeweils mit einer
  einfachen Erklärung, was dann dein Netz verlassen kann (Einstellungen `offline_local_vpns`, `offline_local_hosts`,
  `offline_local_ranges`); nur du kannst das: die Änderung der KI-Einstellungen und MCP `update_settings` lehnen sie
  ab, und eine KI kann sie weder lesen noch setzen. Die Auflösung nutzt nur den Resolver des Systems, mit 2 s
  Zeitlimit, einmal je Lauf und nie im GUI-Thread (der Dialog der KI-Einstellungen prüft einen Servernamen oder eine
  Tailscale-Adresse vor dem Speichern in einem Worker, und ein inzwischen geschlossener Dialog speichert nichts), und
  die Verbindung danach geht nur an die geprüften Adressen, der Reihe nach versucht wie bei der Verbindung des
  Systems selbst (eine Link-Local-Adresse mit ihrer Zone; ein `localhost`-Name an die Loopback-Adressen, nie dorthin,
  wohin ein DNS-Server ihn zeigt), und über keinen Proxy (der Anbieter-Client des Offline-Modus nutzt keinen aus der
  Umgebung; Downloads der Laufzeit über einen Adapter nur für das eigene Netz; git mit `http.curloptResolve`, leerem
  `http.proxy` und ohne Weiterleitungen). Ollama unter einer Adresse außerhalb deines Netzes wird im
  Offline-Modus jetzt abgelehnt (seine Vorlage zählte unter jeder Adresse als lokal), und die Downloads der Laufzeit
  und die festgelegte Quelle kommen im Offline-Modus nur aus deinem eigenen Netz (ein lokaler Spiegel): `device
  runtime build`, `ditto runtime install` und `export-source`, das Boards-Fenster und Ditto > Lokale Laufzeit holten
  vorher von GitHub oder Hugging Face. Deep Ingest der Person liest im Offline-Modus nur das eigene Netz (Eintrag
  unten), und der Crawl einer KI liest dann nichts.
  `build_local_runtime`, `deploy_device_runtime` und `add_pack_from_index` sehen nach der Antwort der Person noch
  einmal auf den Offline-Modus, wie `download_hf_file`. Ablehnungen nennen den Host, warum er nicht lokal ist, und
  die Ausnahme. Die Kennzeichnungen lokal/Cloud der mitgelieferten Anbieter ändern sich nicht. Jede Stelle, die die
  Einstellung liest, fragt jetzt die eine Prüfung `locality.offline_mode` (`hf_hub.offline` und die übrigen Abfragen
  geben weiter; Verhalten und Texte unverändert).
- `2026-10-23 17:18 UTC` · `v3.1.0` **`llm-cli build start --format` bietet, was die installierten Targets bauen**: statt
  jedes Formats der Engine (`tensorrt`, `coreml`, ..., die kein Target baut) nimmt `--format` ein Format, das das
  Target baut, wie seine Capabilities in `target.yml` es angeben, die Liste, die die Formatauswahl des Builder-Tabs
  anbietet (`build_formats.offered_formats`, eine Liste für beide; ein Target ohne Capabilities nimmt wie bisher jedes
  Format außer `hf`, ungeprüft). `--help` und die Shell-Vervollständigung nennen, was jedes installierte Target baut,
  gelesen aus den Targets, wenn sie gezeigt werden; ein Format, das das Target nicht baut, stoppt mit Exit-Code 2 in
  klaren Worten, die nennen, was jedes installierte Target baut (`build_formats.format_problem`). Groß- und
  Kleinschreibung des Formats spielt keine Rolle mehr, und die Startübersicht nennt es so, wie das Target es
  schreibt, das Format, mit dem der Build läuft (`-f RKLLM` zeigt `rkllm`), nie als Markup gelesen.
- `2026-10-23 17:18 UTC` · `v3.1.0` **„Den vorhandenen Build nehmen“ kopiert ihn in den gewählten Ordner, und `llm-cli build start` fragt auch**: `build start` prüft vor allem anderen auf einen fertigen Build mit zu 100 % denselben
  Optionen, wie der Builder-Tab (`BuildService.earlier_builds`, der Commit einmal nachgeschlagen, wenn er gleich sein
  könnte), und stellt am Terminal dieselbe Frage (nehmen, noch einmal bauen, abbrechen; ohne Terminal baut er wie
  angegeben). „Nehmen“ kopiert den früheren Build jetzt samt Golden-ZIP in den Ordner, in den der Build gegangen wäre
  (`--output`, die Antwort auf die Frage oder der Ausgabeordner; in der GUI der Ordnerdialog, der am Ausgabeordner
  öffnet), wo er vorher nur genannt wurde: `artifact_output.plan_copy` und `copy_artifact`, die eine Plattenregel vor
  der Kopie, jede Kopie per sha256 geprüft, der frühere Build bleibt, wo er ist. Der gleiche Build, der dort schon
  liegt (dasselbe Manifest, und jede seiner Modelldateien dort mit ihrer Größe), wird nicht noch einmal kopiert;
  alles andere unter diesem Namen, auch ein Ordner, dessen Modelldatei gelöscht oder geändert wurde, wird erst
  ersetzt, wenn du die vollständige Liste dessen angenommen hast, was ersetzt wird („Nein“ ist die Vorgabe; in den
  Papierkorb oder endgültig; vorher ins Audit-Log geschrieben), und nur durch eine vollständige Kopie (eine, die einen
  Link ausgelassen hat, behält einen eigenen Namen).
- `2026-10-23 17:05 UTC` · `v3.1.0` **Die Docker-Tabelle im Deployment-Tab entscheidet, was das Paket enthält**: Die
  Tabelle in **Use Docker Containerization?** zeigt keine Attrappen-Auswahl mehr, die nichts bewirkte (Llama.cpp
  (CPU), RKLLM (NPU), TensorRT (GPU)); sie listet die Container, die ein Paket mit Docker-Images für das gewählte Profil
  enthält, aus der einen Liste, die `llm-cli deploy package --docker` verpackt
  (`deployment_manager.package_containers`): die Inference-Engine mit ihrem Image (Einstellung
  `image_inference_runtime`) und dem Hardware-Zugriff, den das Target des Profils ihr auf dem Board gibt. Jeder
  Container ist angehakt, das verpackt genau das, was `--docker` verpackt; ein Container ohne Haken bleibt aus dem
  Paket (`package_docker_config(docker, containers)`, über `make_package` und den einen Deploy-Schritt
  `person_steps.deploy_build`), und ohne Haken sagen **Deploy to Target** und **Create package only...**, warum, und
  tun nichts. Ein leerer `hardware:`-Block in einer `target.yml` (oder ein leerer `npu:`- oder `gpu:`-Block, etwa mit
  auskommentierten Zeilen) gibt keinen Gerätezugriff, wie gar kein Block, statt den Tab nicht mehr öffnen zu lassen;
  der Probe-Import des Builder-Tabs liest einen solchen Block (und einen leeren `cpu:`-Block) genauso, wenn er ein
  Target vorschlägt, statt dort anzuhalten.
- `2026-10-23 09:33 UTC` · `v3.1.0` **Wissen gehört immer zu einem Thema oder einem Target**: Ein installiertes
  Wissenspaket liegt in `community/knowledge/<Thema oder Target>/<Paket>/` (früher installierte Pakete bleiben, wo sie
  sind), und jeder Auszug, den es bringt, trägt sein Thema oder Target. Ein Wissenspaket nennt sein Thema oder Target
  im Manifest: `llm-cli zoo export knowledge` braucht `--topic` oder `--target` (ein Target dieses Computers), ebenso
  das Export-Fenster (**Gehört zu:**) und das Werkzeug `export_pack`; ein Paket von vorher wird weiter geprüft und
  installiert, mit seiner ID als Thema, was die Zusammenfassung sagt und nur deine Bestätigung annimmt (keine
  dauerhafte Freigabe deckt das ab). `search_knowledge` und `list_knowledge_sources` nehmen `topic`,
  `llm-cli knowledge sources --topic` und das neue Feld und die Spalte **Thema oder Target** in **Tools >
  Wissensquellen...** grenzen die Liste ein. Eine lose Wissensdatei wird gelistet (`llm-cli knowledge loose`, Mojo,
  **Lose Wissensdateien einsortieren...** im Community Hub) und über die Prüfungen eines installierten Pakets in einen
  Themen- oder Target-Ordner einsortiert (`llm-cli knowledge sort NAME --topic|--target`), dann importiert. Der
  Wissens-Snapshot eines Target-Pakets (`knowledge/initial_knowledge.json`) wird wie ein Wissenspaket geprüft und unter
  diesem Target in die Wissensbasis des Empfängers importiert, mit einem Snapshot vorher; die README, die der
  Modul-Assistent daneben schreibt, sagt das. Der vorläufige Wissens-Export des Modul-Assistenten landet in einem
  privaten Arbeitsordner statt in `community/knowledge/`.
- `2026-10-23 08:53 UTC` · `v3.1.0` **Ein Deploy-Schritt für einen Build und ein Ablauf für die Runtime eines Boards, für CLI, GUI und KI**
  (Konsolidierungskette c3-deploy-flow). `llmcf deploy run` und Deploy sowie Vorhandenes Paket deployen... im
  Deployment-Tab laufen jetzt über einen Kernschritt, `person_steps.deploy_build`: das Paket, das Deployment, dann
  der vertraute Eintrag des Boards. Der Tab baut sein Paket jetzt so wie `llmcf deploy package` und Nur Paket
  erstellen... (`make_package`): Ein Docker-Paket trägt den Namen des Inferenz-Images, und Abbrechen stoppt auch das
  Packen zwischen seinen Schritten (es bleibt kein Paket liegen). Der Grund, warum ein Paket nicht gebaut werden kann,
  kommt mit dem Ergebnis zurück statt über das geteilte `DeploymentManager.last_package_error`, das kein Code des
  Frameworks mehr liest (`create_deployment_package` behält es für ältere Aufrufer). Der vertraute Eintrag des Tabs
  wird so protokolliert wie in der CLI: Ohne das Audit-Log der Registry schreibt er seine Zeile jetzt ins Audit-Log
  im Benutzerordner, vorher schrieb er keine. Die Frage der GUI zu einem neuen Host-Schlüssel (vor dem Deployment des
  Tabs und im Hardware-Scan) schreibt die Zeile des Vertrauens genauso, wie es `llmcf deploy run` und
  `llmcf scan --device` tun. `llmcf device runtime deploy`, Laufzeit installieren... im Boards-Fenster
  und `deploy_device_runtime` der KI laufen über einen Ablauf, `steps.deploy_runtime_flow`. Er meldet sich an,
  schreibt den vertrauten Eintrag des Boards (nur für die Person), liest das Board und lehnt root vor jeder Frage ab,
  fragt zum Benchmark-Modell mit der Zustimmung (nur für die Person), installiert, schließt die Sitzung und
  vermerkt „getestet auf“. Jeder Aufrufer übergibt seine Anmeldung und seine Worte als Hooks. Die Hooks der KI
  enthalten keinen vertrauten Eintrag, keine Frage und keine frühe Ablehnung von root, ihre Ergebnisse bleiben also
  gleich; ein Test prüft das. Was die CLI ausgibt und die Fenster zeigen, bleibt sonst gleich.
- `2026-10-23 00:01 UTC` · `v3.1.0` **Der Hugging-Face-Browser der GUI lädt in den Ordner `hf/` des Modellordners, geprüft, wie ein Download einer KI**
  (Entscheidung A6 des Maintainers; Konsolidierungskette hf). Neuer Ort: `<Modellordner>/hf/<Owner>--<Name>/<die
  ersten 12 Zeichen des Commits>/<Datei>`, derselbe Ordner wie bei `download_hf_file` einer KI (der Builder legt
  ganze Modelle weiter in `cache/models/hf/` ab); bisher speicherte der Browser über huggingface_hub in dessen Cache (`<Modellordner>/models--<Owner>--
  <Name>/`, Links auf Blobs, die nach ihrer Prüfsumme heißen). Ein Codepfad: `ModelManager.download_file` ruft jetzt
  `orchestrator/Core/hf_hub.py` `download_for_person` auf, das zuerst den Commit nachschlägt, genau die Datei dieses
  Commits mit dem Fetcher des Frameworks lädt (`HubFetcher`: fortsetzbare `.part`-Datei, Größe und sha256 des Hubs
  werden geprüft, bevor die Datei ihren Namen bekommt, das Token nur an huggingface.co, nie ein stilles `HF_TOKEN`)
  und zuerst die eine Speicherplatz-Regel anwendet (die Reserve von `Core/disk_plan` und was laufende Builds und
  Downloads reserviert haben; eine Ablehnung in der Sprache der Person) und während des Downloads eine eigene
  Reservierung im Ledger des Benutzerordners hält, sodass ein Build, der inzwischen startet, ihren Platz mitzählt. Es
  gilt das Token, das die Person im Browser eingibt, sonst das im Framework gespeicherte (`hf_token`), sonst keins. Das
  Fenster zeigt den Fortschritt und hat einen Anhalten-Knopf (der bisher geladene Teil bleibt; ein neuer Download setzt
  ihn fort). Modelle im alten Cache bleiben für KI-Aufrufer aufgeführt und für Builds nutzbar. Der neue Knopf **Alte
  Downloads übernehmen…** (`orchestrator/Core/hf_takeover.py`, freiwillig und einmalig) kopiert sie in den neuen
  Ordner, jede Datei gegen die Prüfsumme geprüft, mit der sie geladen wurde (der Name des Blobs: die LFS-sha256 oder
  die Git-Blob-ID; bei einem Cache ohne Links, was der Hub für diesen Commit führt), unter der Speicherplatz-Regel mit
  eigener Reservierung; eine Datei, die nicht passt, oder eine andere Datei gleichen Namens im neuen Ordner bleibt, wo
  sie ist, mit ihrem Grund. Danach bietet er das Entfernen der alten Kopien nur im Löschdialog mit der genauen Liste
  an (der Cache-Ordner jedes Modells, dessen Dateien alle übernommen sind, und die Dateien des gemeinsamen Speichers
  des Caches, die nur sie nutzen, mit vollem Pfad und Größe; ein Ordner mit einer Datei, die die Übernahme nicht
  aufführen kann, wird nie angeboten; Papierkorb oder endgültig; „Nein“ ist die Vorgabe), zuerst im Audit-Log
  vermerkt; ohne dieses
  Ja wird nichts gelöscht. Jeder Schritt läuft in einem Worker-Thread. Die Texte stehen in
  `orchestrator/utils/l10n_hf.py` (Englisch und Deutsch). Im Offline-Modus lehnt der Browser vor jeder Anfrage ab
  (siehe Behoben).
- `2026-10-22 16:50 UTC` · `v3.1.0` **Ein Build sind wieder die vier Stufenmodule, und `build.sh` führt sie nur aus** (Entscheidung U9 des
  Maintainers; Konsolidierungskette build4). `targets/Rockchip/modules/build.sh` ist ein Stage-Runner über
  `source_module.sh` (die Quellen der Werkzeuge, aus denen das Image gebaut wurde), `config_module.sh`
  (vereinheitlicht den Auftrag, lehnt ab, was das Target nicht bauen kann, und schreibt den Build-Plan),
  `convert_module.sh` (das Modell in voller Genauigkeit, die Importance-Matrix, RKLLM und RKNN über ihre Format-Helfer
  `rkllm_module.sh` und `rknn_module.sh`) und `target_module.sh` (Quantisierung, `build_info.json`); die Arbeit des
  Verteilers liegt in der Stufe, zu der sie gehört, und ein GGUF-, RKLLM- oder RKNN-Build erzeugt dieselben Dateien
  mit denselben Namen wie bisher (`tests/test_build_stages.py` hält Befehle, Ausgaben, `SHA256SUMS`, die gelesenen
  Umgebungsvariablen und die Exit-Codes fest, vorher und nachher). Neu: Nach jeder Stufe, die wirklich fertig ist,
  eine Marke zum Fortsetzen im Arbeitsordner des Builds (`stages/<Auftrag>/`) mit einer Prüfsumme der Eingaben der
  Stufe (Auftrag, Revision und Dateien des Modells, Quantisierung, Target, Format, Kalibrierdaten, der llama.cpp-Pin
  des Images und der SHA-256 jedes Moduls und Skripts) und den Dateien, die sie geschrieben hat; erneut auf demselben
  Arbeitsordner mit denselben Eingaben gestartet, werden fertige Stufen übersprungen, und eine geänderte Eingabe
  oder eine fehlende Datei führt diese Stufe und jede spätere erneut aus (`build.sh --fresh` übergeht die Marken,
  `--to STUFE` hält nach einer Stufe an). Jede Stufe schreibt eine Fortschrittszeile (`=== Stage 3/4: convert ===`,
  `... done in 41 s`, `... resumed`, `... failed (exit 1)`), und Build-Status, Builder und `llm-cli build status`
  zeigen die Stufe („Running modules: convert (3/4)“) mit ihrem Anteil am Fortschrittsbalken. Die Engine übergibt den
  Hugging-Face-Commit des Modells als `MODEL_REVISION`. Ein optionales `modules/rotate_module.sh` läuft zwischen
  convert und target, der Platz für eine Rotation wie SpinQuant (ein Algorithmus wird nicht mitgeliefert).
  Benchmarks bleiben auf dem Board: Keine Stufe führt `benchmark_module.sh` aus, das das in seinem Kopf sagt und auf
  `llm-cli device runtime verify --bench-model` verweist. Die Funktionen der Module aus 1.x sind wieder erreichbar
  (mit nachgebauten Werkzeugketten getestet): Ein Hardware-Profil des Boards (`build.sh --hardware-config DATEI`) ergibt die CMake-Toolchain und
  das Board-Paket mit cross-kompiliertem `llama-cli` und `llama-server`, und `source_module.sh --clone-llama-cpp`
  (auch der Entrypoint-Modus `source --clone-llama-cpp`), von Hand gestartet, klont llama.cpp bei einem angegebenen
  Commit; vier versteckte Fehler dieser 1.x-Wege sind dabei
  behoben (eine nicht definierte Cross-Compile-Funktion, CMake-Flags als ein gequotetes Wort übergeben, eine
  Profilprüfung, die das Skript unter `set -e` beendete, Schreibzugriffe in den schreibgeschützten Cache-Ordner). Was
  sie taten und ein Build nicht mehr braucht (llama.cpp-Werkzeuge im Build bauen: Das Image hat sie; der alte
  Rückfall auf `convert.py`: Das gepinnte llama.cpp hat diese Datei nicht), läuft nicht wieder. Jedes Modul läuft
  auch allein mit seinen Optionen aus 1.x, wie im Entwurf des Maintainers: `convert_module.sh --input ORDNER --output
  DATEI --model-name NAME` schreibt das F16-GGUF nach DATEI, `target_module.sh --input DATEI.gguf --quantization TYP
  --model-name NAME` quantisiert dieses GGUF, ohne es erneut zu konvertieren, und behält es (Vorgaben aus 1.x: Q4_K_M
  und der Name der Datei), und `config_module.sh --hardware-config DATEI` schreibt Toolchain und Plan ohne Modell; ein
  Pfad als Option wird absolut gemacht. Die Stufe config liest die Datei, die die Hardware-Probe auf dem Board
  schreibt (ihre Schlüssel `ARCH` und `CPU_MODEL`; die Namen aus 1.x, `ARCHITECTURE_FULL` und `CPU_MODEL_NAME`, gehen
  weiter vor): Eine echte Probe-Datei bekam die allgemeinen ARMv8-A-Flags und eine für x86_64 die
  aarch64-Cross-Compiler, weil die Stufe nur die Namen aus 1.x las. Jetzt bekommt ein Cortex-A55, A72 (RK3576) oder
  A76 seine CPU-Flags, ein x86_64-Profil seine GGML-Flags für AVX2 und AVX512, und ein System, für das das Image keinen
  Compiler hat (ein 32-Bit-System auf einem Board schreibt `ARCH=armv7`), wird abgelehnt, bevor etwas geplant ist,
  statt Programme zu bekommen, die dort nicht laufen. Die Prüfsumme zum Fortsetzen umfasst auch den Ausgabeordner
  und das Hardware-Profil, das die Stufe config liest, wenn keins genannt ist, und eine verspätete Stufenzeile eines fertigen
  Containers nimmt dem Build seinen nächsten Schritt nicht mehr weg.
- `2026-10-23 00:37 UTC` · `v3.1.0` **Die Stufe convert erkennt, prüft, zählt und testet, was sie umwandelt, und hinterlässt nichts Halbfertiges**
  (der Entwurf des Maintainers für das convert-Modul von 1.x, Nachtrag zur Entscheidung U9; Konsolidierungskette
  how2-convert). `scripts/model_check.py` (das Rockchip-Target und die Vorlage bringen dieselbe Datei mit; sie braucht
  nur das Python des Images und seine Standardbibliothek) erkennt die Eingabe: einen Hugging-Face-Ordner mit
  SafeTensors- oder PyTorch-Gewichten, eine GGUF-Datei (nichts wird umgewandelt, die Stufe target quantisiert sie),
  ein ONNX-Modell, eine einzelne Gewichtsdatei oder einen Ordner mit GGUF-Dateien. Was das Format des Builds nicht
  verwenden kann, wird mit dem Grund abgelehnt, bevor etwas Langsames läuft: Ein ONNX-Modell für GGUF („llama.cpp has
  no converter from ONNX to GGUF“) oder RKLLM nennt das Format rknn für die NPU (auf dem RK3566 führt die NPU Sprach-
  und Bildmodelle aus, das LLM läuft als GGUF auf der CPU), und eine einzelne Gewichtsdatei fragt nach dem Ordner des
  Modells. Vorher erreichte eine solche Eingabe den Konverter und scheiterte dort mit einem Traceback. Geprüft wird
  die Integrität der Eingabe (ihre JSON-Dateien, jeder SafeTensors-Header gegen die Dateigröße, wie die
  safetensors-Bibliothek ihn prüft, die Teildateien, die ein Index nennt, PyTorch-Archive, ein GGUF-Header; nur die
  Gewichte, die der Konverter liest, also ist eine übrig gebliebene `pytorch_model.bin.index.json` neben den
  SafeTensors eines bereitgestellten Repositorys kein Grund zur Ablehnung) und die
  jedes GGUF, das der Konverter geschrieben hat (die Daten jedes Tensors liegen in der Datei, wie der Lader von
  llama.cpp es prüft); die Warnungen von 1.x zu fehlender Konfiguration, fehlendem Tokenizer oder fehlenden Gewichten
  bleiben. Ein kurzer Funktionstest führt das geschriebene GGUF mit `llama-completion` aus, dem Einmal-Generator, der
  in 1.x `llama-cli` war (`llama-cli` selbst, wenn ein Image nur das hat): 8 Tokens, höchstens 120 s, offline. Ein
  Lauf, der mit einem Fehler endet oder abstürzt (llama.cpp bricht bei einem Tensor ab, den es nicht verwenden kann),
  lässt die Stufe mit den letzten Zeilen des Werkzeugs scheitern; eine Zeitüberschreitung oder ein von außen
  angehaltener Lauf (der Out-of-Memory-Killer) ist ein Hinweis; übersprungen wird er mit einem Hinweis, wenn das
  Image keines der beiden Werkzeuge hat, bei einem Embedding-Modell, bei den NPU-Formaten und im Auftrag `imatrix`.
  Die Statistik (Größe der Eingabe und der Ausgabe, Verhältnis, Dauer der Umwandlung, das Ergebnis des Tests; die
  Eingabe zählt die Gewichte, die der Konverter liest, keine zweite Kopie wie Mistrals `consolidated.safetensors`) steht
  im Log und als `conversion` in `build_info.json` (Zahlen und Wörter, keine Pfade), das die Build-Engine beim
  Vervollständigen des Manifests behält. Eine Datei, die ein Konverter ersetzt (die `--output`-Datei von 1.x, ein
  früheres Ergebnis), bleibt als `DATEI.convert-backup` erhalten, bis die neue ihre Prüfungen bestanden hat; eine
  gescheiterte oder angehaltene Stufe entfernt, was sie geschrieben hat, und legt die Sicherungen zurück, nach einem
  abgebrochenen Lauf tut es der nächste Start der Stufe (eine frühere Datei, die du von Hand zurückgelegt hast,
  bleibt). Ein zweiter Build in denselben Ausgabeordner findet das RKLLM- oder RKNN-Modell, das der Format-Helfer
  über die gleichnamige Datei des ersten geschrieben hat. Die Module bleiben mit ihren Optionen von 1.x einzeln
  aufrufbar. Die Charakterisierungstests vergleichen `build_info.json` ohne den neuen Schlüssel, und ihre
  nachgebauten Werkzeugketten schreiben GGUF- und SafeTensors-Dateien mit gültigen Headern (`tests/model_files.py`).
- `2026-10-22 16:50 UTC` · `v3.1.0` **Neue Targets bekommen funktionierende Stufenmodule, und die Entrypoint-Modi führen den Stage-Runner aus.** Das
  `build.sh` der Vorlage ist derselbe Runner wie der von Rockchip (ein Test hält sie gleich), und ihre vier
  Stufenmodule nehmen die Werte des Wizards auf: Die Einrichtungsbefehle laufen einmal in der Stufe source (was sie
  exportieren, erreicht die späteren Stufen, auch beim Fortsetzen), die Quantisierungslogik ist das `case` der Stufe
  convert, die Packbefehle laufen in der Stufe target, und beide dürfen weiter `$QUANT` neben `$QUANT_TYPE` nutzen,
  wie beim Verteiler. Der Modulgenerator schreibt die convert- und target-Module der
  Vorlage statt „Placeholder“-Skripten, die mit Exit-Code 0 endeten; eine Stufe ohne Vorlage beendet den Build mit
  dem Grund. `entrypoint.sh pipeline EINGABE NAME [QUANTISIERUNG] [PROFIL]` und die Modi `source`, `config`,
  `convert` und `target` führen `build.sh` aus (Letztere bis zu dieser Stufe, mit den Moduloptionen aus 1.x). Die
  Blöcke `modules:` beider `target.yml`, der Wizard, das Tool `create_target_module`, Dittos Modul-Prompt,
  `llm-cli module create` (dessen nächste Schritte die Module nicht mehr Altlasten nennen) und die Leitfäden nennen
  die Stufe, zu der jeder Teil gehört; der Roadmap-Punkt, die Vier-Module-Skripte zu entfernen, ist anders erledigt
  (sie sind der Build).
- `2026-10-23 02:26 UTC` · `v3.1.0` **Die Stufe config prüft ihren Plan, und die Stufe target macht wieder das einsatzfertige Paket der Version 1.x**
  (Nachtrag zu U9; Rockchip und die Vorlage). Mit dem Hardware-Profil eines Boards sucht die Stufe
  config die geplanten Compiler im Image (fehlt einer, wird nichts geplant), baut und linkt ein kleines C- und
  C++-Programm mit den geplanten Flags (und führt sie aus, wenn sie für diesen Rechner sind), prüft am ELF-Kopf, dass
  sie für das System des Boards sind, lässt `cmake -P` die erzeugte Toolchain-Datei lesen und prüft den Plan
  `build_config.sh` in einer sauberen Shell, bevor sie ihn behält. Die Build-Jobs werden auf die Kerne des Boards
  begrenzt (`CPU_CORES` oder `CPU_CORES_LOGICAL` der Probe-Datei), und ein 32-Bit-ARM-System wird mit dem schlichten
  Grund abgelehnt (die Boards haben 64-Bit-CPUs, das Image nur die aarch64-Cross-Compiler; installiere das
  64-Bit-System und lass die Probe erneut laufen), auch `ARCH=armv8l` einer Probe-Datei der Version 1.x (ein
  32-Bit-System auf einer 64-Bit-CPU); die Vorlage lehnt jedes Profil ab, das nicht vom System des Moduls ist, auch
  eines von einem System, das sie nicht kennt. Mit Profil macht die Stufe target eines GGUF-Builds das Paket in
  `output/packages/`: das Modell, `llama-cli` und `llama-server` für das Board, die Toolchain-Datei und das Profil,
  eine Model Card, `test_model.sh` (prüft die Dateien und dass der Rechner die Programme des Pakets ausführt, ein
  32-Bit-Arm-Paket auch auf einem 64-Bit-Arm-Kernel, dann eine kurze Antwort des Modells), `deploy.sh`
  (`USER@HOST [ZIEL]` über `ssh` und `scp` mit `StrictHostKeyChecking=yes`, oder auf dem Board selbst nach
  `/opt/llm`), `MANIFEST.json` mit jedem Detail des Builds und `SHA256SUMS`; das Modell läuft einmal auf diesem
  Rechner, die Programme müssen für das Board sein, und jede Datei muss zu ihrer Prüfsumme passen, bevor das Paket
  bleibt. Dieser Lauf ist der Funktionstest der Stufe convert (`scripts/model_check.py test`, eine Implementierung
  seit dem Merge beider Ketten): Ein Lauf, der mit einem Fehler endet oder am Modell abstürzt, stoppt das Paket; eine
  Zeitüberschreitung, ein Stopp von außen (der Out-of-Memory-Killer), ein Werkzeug, das die CPU dieses Rechners nicht
  ausführen kann oder das im Image nicht startet, und ein Embedding-Modell sind Hinweise, die das Manifest nennt, wie
  in der Stufe convert (vorher hatte das Paket einen eigenen Test, der sie ablehnte, sodass ein Build seine Stufe
  convert bestehen und dann sein Paket aus demselben Grund nicht bekommen konnte, und ein Embedding-Modell bekam kein
  Paket). Ihr Cross-Build schaltet jede Option von llama.cpp ab, die etwas herunterladen kann, wie jeder
  llama.cpp-Build des Frameworks (`DOWNLOAD_OPTIONS_OFF` von `orchestrator/runtime/build/recipe.py`): Am Pin ist
  `LLAMA_USE_PREBUILT_UI` standardmäßig an und holte in einem Container mit Netz die Web-Oberfläche von
  `llama-server` aus einem Hugging-Face-Bucket. `build.sh --package` (auch ein von Hand gestartetes `target_module.sh` und die Entrypoint-Modi `target` und
  `pipeline`) macht es auch ohne Profil, mit den schlichten Vorgaben des Targets, die das Manifest nennt; das eigene
  Deployment des Frameworks bleibt `llm-cli deploy` über seine SSH-Sitzung. Jede Quantisierungsmethode des gepinnten
  `llama-quantize` ist aufgeführt und wird angenommen (neu: `Q1_0`, `Q2_0` und die Kurznamen `Q3_K`, `Q4_K`,
  `Q5_K`), und `IQ2_M`, `IQ3_XXS`, `IQ3_XS` und `Q2_K_S`, die `llama-quantize` ohne Importance-Matrix ablehnt,
  werden vor dem Konvertieren abgelehnt, wenn IMatrix aus ist. `source_module.sh --clone-llama-cpp` klont den Pin des Frameworks,
  wenn kein `LLAMA_CPP_COMMIT` angegeben ist, und prüft den Checkout; seine `LLAMA_CPP_PIN_TAG` und
  `LLAMA_CPP_PIN_COMMIT` sind Pin-Stellen, die `tests/test_build_recipe.py` prüft. Die Überschreibung aus
  `config repos` für llama.cpp (`LLAMA_CPP_REPO_OVERRIDE`) wirkt jetzt: Das Image holt den gepinnten Commit daraus
  (Build-Argument `LLAMA_CPP_REPO`), wenn sie eine https-Adresse ohne Zugangsdaten ist, und bricht weiterhin ab, wenn
  es nicht genau diesen Commit bekommt; die Doku sagte, sie habe keine Wirkung.
- `2026-10-23 10:13 UTC` · `v3.1.0` **Das Board-Paket hält die Build-Regeln des Frameworks ein: die Platzregel, keine Downloads, die CPU des PCs, für den
  es ist** (Entscheidungen des Maintainers zur Konsolidierung Stufe C, Welle 3; Kette build-safety; Rockchip und die
  Vorlage). Das Paket kopiert das Modell neben das des Builds, und Läufe von Hand und im Pipeline-Modus packen immer;
  jetzt prüft die Stufe target zuerst die eine Platzregel (`scripts/board_package.py room`: Die Platte von
  `output/packages/` muss fassen, was das Paket kopiert, und 2 GiB oder 2 % von ihr frei lassen, die Reserve von
  `orchestrator/Core/disk_plan.py`), für das Modell vor dem Funktionstest und dem Cross-Build und für jede kopierte
  Datei direkt vor dem Kopieren, und stoppt mit den Worten der Regel ("Not enough disk space for the package for the
  board: output disk: 1.2 GB needed, 2.5 GB free, 2.1 GB must stay free. Free disk space ...") und ohne Paket. Das Image
  hat kein Framework, deshalb bringt das Skript die Zahlen und Worte der Regel mit (ein Test vergleicht sie); die
  Reservierungen des Benutzerordners sieht ein Build-Container nicht. Die CMake-Flags eines Moduls können keinen
  Download von llama.cpp mehr einschalten: Der Modul-Generator lehnt solche `cmake_flags` ab (Wizard, KI-Vorschläge,
  MCP, CLI; `-DLLAMA_USE_PREBUILT_UI=ON`, `-DLLAMA_CURL=ON`, `-DGGML_CUDA_CCCL_VERSION=...`,
  `-DFETCHCONTENT_FULLY_DISCONNECTED=OFF`, `-DLLAMA_SUBPROCESS=ON` und ähnliche), mit dem Grund des Build-Rezepts
  (`recipe.refused_option`, die Regel, die `check_download_options` auf jeden Plan anwendet), die Ordnerprüfung
  erzeugter Module, Exporte und Community-Pakete lehnt sie in jeder Skriptzeile ab, die nicht die der Vorlage ist (in
  jeder Schreibweise, die die Shell cmake übergibt: `-D NAME=WERT`, `-DNAME:TYP=WERT`, in Anführungszeichen), und der
  Cross-Build des Pakets übergibt die Optionen des Frameworks nach den Flags des Moduls, damit sie immer gelten. Was
  keine spätere Option abschaltet, stoppt das Paket vor allem Langsamen, mit dem Grund und ohne Paket: ein Flag des
  Moduls, das eine Option aus `NEVER_SET` des Rezepts setzt (sie lädt herunter, sobald sie gesetzt ist), oder CMake ein
  Skript ausführen lässt (`-C`, ein Initial-Cache, oder `-P`, das jede Option setzen kann; der Generator lehnt diese
  auch in `cmake_flags` ab). Ein Wert in Anführungszeichen, der einen Download ausgeschaltet lässt
  (`-DLLAMA_BUILD_TESTS="OFF"`), wird nicht mehr abgelehnt. Sein `llama-server` wird jetzt ohne Unterprozesse gebaut
  (`LLAMA_SUBPROCESS=OFF`, Entscheidung D22), wie jeder Server des Frameworks; vorher hatte der Server des Pakets sie.
  Ein x86_64-Hardware-Profil wird nur dann mit `-march=native` geplant, wenn es das dieses Build-Rechners selbst ist
  (dasselbe CPU-Modell und dieselben CPU-Flags wie `/proc/cpuinfo` hier); ein Profil eines anderen PCs bekommt die
  CPU-Merkmale seiner Probe, so wie das Build-Rezept einen Build für einen anderen Rechner plant (alle 14 x86-Optionen
  von GGML ausdrücklich, ihre Compiler-Flags auf `-march=x86-64`, ein Merkmal, das die Probe nicht bestätigt hat,
  weggelassen, und bei einer Probe-Datei aus 1.x die Merkmale, die ihre CPU-Flags nennen). Vorher bekam jedes
  x86_64-Profil `-march=native`, und so gab ein Build-Rechner mit AVX-512 einem PC mit nur AVX2 Programme, die er nicht
  ausführen kann.
- `2026-10-17 17:14 UTC` · `v3.1.0` **Der Code ist in Schichten geordnet, und ein Test hält sie ein** (Konsolidierung; Entscheidung des Maintainers vom
  2026-10-17: ein Repository, Schichten per Test durchgesetzt). `tests/test_layering.py` ordnet jedes Modul von
  `orchestrator/` einer Schicht zu (unten, remote, Kern, Fachlogik, Tool-Definitionen, Adapter), liest jeden Import
  (auch in Funktionen, unter `TYPE_CHECKING` und verzögerte) und schlägt fehl bei einem Import, der nach oben zeigt,
  bei einem Adapter, der einen anderen importiert, bei PySide6, click/rich, mcp/uvicorn oder paramiko außerhalb ihres
  Zuhauses und bei einem größeren Import-Zyklus; die heutigen Ausnahmen stehen mit ihrem Grund in
  `tests/data/layering_allowlist.json`, die nur schrumpfen darf. Gemeinsame Helfer sind aus den Tool-Modulen in die
  Schicht gezogen, die sie braucht, und die alten Namen bleiben: Pfad-Labels für KIs nach
  `orchestrator/security/paths.py` (mit `scrub_for_ai`, der einen Status-Bereinigung KI-seitiger Texte, und den
  Home-Ordner-Mustern, die das GUI-Werkzeug, der Paket-Export und die Datenschutz-Masken teilen), die privaten
  atomaren Schreiber nach `orchestrator/utils/atomic.py`, die einmaligen Hinweise nach
  `orchestrator/utils/notice_store.py`, Docker-Image-Referenzen nach `orchestrator/utils/image_ref.py`, der
  SSRF-sichere HTTP-Adapter nach `orchestrator/security/http.py`, der Audit-Schlüssel nach `Core/vault_key.audit_key`,
  die Basis-Images eines Pakets nach `Core/community_pack.py`, die Snapshot-Prüfung vor einem Index nach
  `Core/knowledge_snapshots.py` und das Audit eines gespeicherten Moduls nach `Core/module_generator.py`. Für die
  Person ändert sich nichts; die Fachlogik importiert dafür keine Tool-Definitionen mehr, und der größte
  Import-Zyklus schrumpfte von 81 auf 9 Module.
- `2026-10-22 14:37 UTC` · `v3.1.0` **Ein nur lesender Host-Schlüssel-Speicher und die Vertrauens-Schreiber der Person**
  (Konsolidierungskette c2-remote-trust): `orchestrator/remote/trust.py` (`TrustStore`: `status`, `status_of`,
  `check` mit einem `KeyCheck`, `read_presented_key`; die Host-Schlüssel-Fehler sind dorthin umgezogen) nutzen die
  neun Kopien von „Schlüssel lesen und prüfen“, jede behält nur ihre Regel (die Person darf vertrauen, eine KI wird
  abgelehnt); `orchestrator/remote/pairing.py` enthält die Schreiber der Person, und die drei Abläufe für Vertrauen
  bei der ersten Nutzung (`llm-cli deploy run`, `llm-cli scan --device`, die Host-Schlüssel-Frage der GUI) sind eine
  Entscheidung mit einer Frage je Kanal, "Nein" als Vorgabe wie bisher. Ein Schlüssel, dem du jetzt vertraust, kommt
  im selben Schritt ins Audit-Log (`host_key_trusted`), auch wenn die Anmeldung danach scheitert; vorher wurde nur
  der Eintrag des Boards nach einer erfolgreichen Anmeldung festgehalten. Der Deployment-Tab bindet das Deployment
  an den Schlüssel, den du in seiner Frage bestätigt hast, und trägt das Board damit ein, sodass ein Deployment aus
  der GUI vier statt fünf Verbindungen zum SSH-Port des Boards öffnet. Die alten Namen in
  `orchestrator/utils/ssh_trust.py` funktionieren weiter.
- `2026-10-17 16:08 UTC` · `v3.1.0` **Der Code, der mit einem Board spricht, bekommt sein eigenes Paket, `orchestrator/remote/`**
  (Konsolidierungskette c2-remote-base; für die Person und eine KI ändert sich nichts). Die vorhandenen
  Umsetzungen sind dorthin umgezogen, statt eine zweite Kopie zu bekommen: die Host-Prüfung der Remote-Probe, die
  Speicher- und die known_hosts-Schreibweise und das Lesen einer gespeicherten Adresse (`address.py`), die Grundcodes
  aus `orchestrator/runtime/device/reasons.py` mit dem Code, den jeder Aufrufer festhält (`reasons.py`,
  `reach_code`; der alte Pfad ist dasselbe Modul), das einzeilige Ende einer Board-Antwort, die behaltenen
  Ausgabezeilen des Deployments und die drei Kopien des Texts eines laufenden Deployments für den Deployment-Tab,
  `llm-cli deploy run` und das Deploy-Tool (`text.py`). Die Kopien der Benutzerprüfung (fünf), der Host-Prüfung
  (drei), des Ersatzcodes (sechs) und des Kontakt-Eintrags für Mojo (sechs, jetzt `record_reach`) rufen die eine
  Umsetzung auf; die Fehler der Board-Schritte teilen sich `RemoteFailure`. paramiko wird erst bei der ersten Nutzung
  importiert, deshalb laden `orchestrator/utils/ssh_trust.py` und alles, was es importiert, keine SSH-Bibliothek, und
  das Deployment und der Builder-Tab fragen mit einem echten Import, ob SSH geht (eine kaputte Installation galt dort
  als vorhanden und bei der Anmeldung als fehlend).
- `2026-10-22 14:18 UTC` · `v3.1.0` **Eine Board-Sitzung für jeden Kontakt mit einem Board, `orchestrator/remote/session.py`** (Konsolidierungskette
  c2-remote-session, Befund 2 des Architektur-Audits). Was nur die Board-Sitzung des Deployments konnte (sich erneut
  anmelden und dabei den Host-Schlüssel wie bei der ersten Anmeldung prüfen, auf ein Board warten, dessen Netz
  abgebrochen ist, einen Upload bei dem fortsetzen, was angekommen ist, eine Installation verfolgen, die auf dem Board
  selbständig läuft), ist jetzt `RemoteSession`, über eine `Transport`-Schnittstelle
  (`orchestrator/remote/transport.py` `ParamikoTransport`), sodass das Laufzeit-Deployment, die Board-Prüfung und der
  Benchmark auf dem Board als Nächstes dieselben Schritte nutzen können (Kette c2-remote-callers). Das Deployment
  behält sein Paket und den Job von deploy.sh und ist ein dünner Adapter: seine Ergebnisse, Gründe und
  Gerätezustände sind dieselben, festgehalten von `tests/test_remote_session.py` an der Sitzung vor dem Umzug. Seine
  Zugangsdaten haben einen Typ: `KeyOnly()` (jeder KI-Weg) erreicht die Schlüssel-Installation nie, nur das
  `OneTimePassword` der Person kann koppeln. Jede Anmeldung liest und prüft den Host-Schlüssel des Boards über den
  einen nur lesenden Trust-Store (`orchestrator/remote/trust.py` `TrustStore.check`, mit dem Fingerabdruck, den die
  Person gesehen hat), wie jede andere Prüfung eines Host-Schlüssels. `RemoteShell` und die Board-Prüfung lesen die
  Antwort eines Boards mit
  dem einen begrenzten Leser des Transports, `ssh_trust.connect` und `paramiko_quiet` delegieren an den Transport,
  und die Grundcodes lesen die Fehlertypen von paramiko über ihn (paramiko hat in der Remote-Schicht jetzt nur noch
  den Transport als Zuhause). Jeder Befehl des Deployments hat jetzt das Zeitlimit und die Ausgabegrenze, die die
  Befehle der Geräte-Laufzeit hatten (120 s Stille, 1 MiB; eine sha256-Prüfung auf dem Board wartet mindestens 900 s
  und bei einem großen Paket länger), und die Sitzung hält die Verbindung alle 15 s am Leben: Ein Board, das mitten in
  einem Befehl nicht mehr antwortet, hält das Deployment nicht mehr fest. So ein Befehl zählt als Netzabbruch (die
  Verbindung von paramiko steht dann noch, bis TCP aufgibt): Das Deployment wartet wie nach jedem Abbruch auf das
  Board, meldet sich mit erneut geprüftem Host-Schlüssel wieder an und setzt den Upload fort oder verfolgt die
  Installation weiter, höchstens 20-mal, statt mit „could not be followed“ zu enden.
- `2026-10-22 22:51 UTC` · `v3.1.0` **Der OpenSSH-Rückfallweg des Deployments ist ein zweiter Transport, kein zweites Deployment** (Entscheidung A5,
  Konsolidierungskette c2-remote-system, Befund 3 des Architektur-Audits). Wo paramiko nicht importiert werden kann,
  läuft `deploy_package` jetzt über dieselbe Board-Sitzung wie mit paramiko, über den OpenSSH-Client dieses Computers
  (`orchestrator/remote/transport.py` `SystemSshTransport`): Das Deployment wartet auf ein Board, dessen Netzwerk
  weggebrochen ist (seine Wartezeit, die Warte-Ereignisse, Abbrechen), setzt den Upload bei den Bytes fort, deren
  sha256 auf dem Board passt, startet `deploy.sh` einmal selbständig auf dem Board (abgekoppelt, hinter einer
  Markierung) und verfolgt es nach einem Abbruch weiter, statt eines Uploads mit `scp` und einer an die SSH-Sitzung
  gebundenen Installation, die ein Abbruch beendete. `deploy run` und der Deployment-Tab lesen den Host-Schlüssel des
  Boards vor dem Deployment weiter mit paramiko, ohne paramiko halten sie also wie bisher dort an. Jeder
  OpenSSH-Aufruf kommt aus einem Bauer (`openssh_argv`, `openssh_options`; `ssh_trust.system_ssh_options` ist sein
  alter Name): nur der Schlüssel und die known_hosts des Frameworks, nie eine Frage und nie ein neuer Schlüssel, wie
  bisher, jetzt auch ein Zeitlimit für die Anmeldung (`ConnectTimeout`) und Keepalive (`ServerAliveInterval`,
  `ServerAliveCountMax`), jeder Befehl als ein `sh -c` mit Zeitlimit (das auch gilt, während die Eingabe des Befehls
  geschrieben wird) und Ausgabegrenze, und `UserKnownHostsFile` in Anführungszeichen: Ein Zustandsordner mit einem
  Leerzeichen im Pfad (ein Windows-Kontoname wie „Jane Doe“) teilte die known_hosts des Frameworks in zwei Dateien,
  die es nicht gibt, sodass der Schlüssel jedes Boards als unbekannt galt. `GlobalKnownHostsFile` ist das Null-Gerät
  (`/dev/null`, unter Windows `NUL`): OpenSSH liest nicht mehr zusätzlich die systemweite known_hosts dieses
  Rechners, ein Schlüssel, den ein anderes Programm oder ein Administrator dort eingetragen hat, lässt also nie ein
  Board herein, das du im Framework nicht bestätigt hast (`StrictHostKeyChecking=yes` bleibt). Ein Passwort geht nicht
  mehr stillschweigend verloren: OpenSSH fragt nie danach, also meldet sich das Deployment mit dem Schlüssel des
  Frameworks an, und sein Ergebnis sagt, dass das Passwort nicht genutzt wurde. Ein Deployment, das an einen dir gezeigten
  Fingerabdruck gebunden ist, wird ohne paramiko weiter abgelehnt, ebenso eine Board-Sitzung, die auch prüfen muss,
  welches Board antwortet (seine Geräte-ID). Der SSH-Schlüssel des Frameworks wird beim Anlegen
  und bevor OpenSSH ihn nutzt nur für dein Konto lesbar gemacht
  (`orchestrator/utils/atomic.py` `owner_only`: Gruppen- und andere Bits weg unter Linux und macOS, unter Windows eine
  geschützte ACL nur für dein Konto, die OpenSSH für Windows bei einem privaten Schlüssel verlangt). Eine
  Schlüsseldatei, die OpenSSH trotzdem ablehnt (andere können sie lesen, oder sie ist beschädigt), wird als Problem auf
  diesem Computer gemeldet (`local_problem`, nie beim Board vermerkt), nicht als Ablehnung der Anmeldung durch das
  Board, obwohl OpenSSH dann ohne den Schlüssel weitermacht und mit dem „Permission denied“ des Boards endet. Auch
  gegen einen echten `sshd` getestet (`tests/test_remote_system_ssh.py`).
- `2026-10-22 23:26 UTC` · `v3.1.0` **Das Laufzeit-Deployment, die Prüfungen auf dem Board, der Benchmark auf dem Board und die Board-Prüfung laufen
  über die eine Board-Sitzung** (Konsolidierungskette c2-remote-callers). Ein WLAN-Abbruch beendet sie nicht mehr mit
  „the SSH connection failed“: `runtime/device/remote.py` `RemoteShell` ist eine Fassade über `RemoteSession`, also
  wartet die Sitzung auf das Board (N5), meldet sich mit erneut geprüftem Host-Schlüssel wieder an und macht weiter.
  Das Laufzeit-Archiv geht über SFTP in seinen privaten Staging-Ordner und geht bei dem weiter, was angekommen ist (ein
  Board ohne SFTP bekommt es wie bisher über die Standardeingabe eines Befehls); die Prüfungen lesen nur und laufen
  erneut; ein Schritt, der nicht zweimal laufen darf, endet mit einem klaren Satz, sobald das Board wieder antwortet,
  und der Staging-Ordner wird trotzdem entfernt; ein Board, das nicht wieder antwortet, beendet jeden späteren Schritt
  sofort mit seinem Grundcode. Der kurze llama-bench-Lauf startet auf dem Board für sich (`run_detached`) und wird nach
  einem Abbruch wieder verfolgt, nie zweimal gestartet (Arbeit läuft weiter, während niemand zusieht; ein
  Board ohne nohup führt ihn wie bisher angehängt aus); `RemoteSession.follow` verfolgt einen schon gestarteten Job.
  Sein privater Ordner (`<Installationsordner>/.bench.XXXXXXXX`) wird danach entfernt, auch nach einem Fehler oder
  einem Strg+C im Terminal; einer, den ein Abbrechen im Fenster Boards oder ein `cancel_job` einer KI hinterließ (das
  Abbrechen schließt die Verbindung, das Board ist dann nicht mehr erreichbar), geht mit dem nächsten Benchmark auf
  dem Board, sobald kein Lauf seinen Job mehr verfolgen kann: In ihm hat sich länger als das Zeitlimit des Benchmarks
  nichts geändert (`sweep_bench_folders`, so wie der lokale Benchmark die Sandbox-Ordner eines Absturzes entfernt).
  Die Board-Prüfung sendet ihre nur lesenden Befehle nach einem Abbruch erneut. Der KI-Weg
  (`runtime/device/service.py`) öffnet eine `KeyOnly`-Sitzung (Entscheidung 2), mit denselben Ablehnungen und Texten
  wie bisher; die Board-Schritte der Person (`person_steps.connect_stored`, `device runtime deploy|verify|prune
  --on-device` der CLI, das Fenster Boards) öffnen eine mit dem Einmal-Passwort der Person, wenn eines eingegeben ist,
  und `scan --device` übergibt seine Anmeldung an eine Sitzung. CLI und Fenster Boards sagen, wenn das Netz des Boards
  abbricht und wenn es wieder antwortet (EN/DE), jedes Warten neu (auch nach einem Upload, der von vorn begann),
  der Job einer KI zeigt es mit dem Label des Boards (auch der Job von `probe_remote_device`, der gar kein Warten
  zeigte: das Tool gibt die Ereignisse der Sitzung jetzt weiter wie die Deploy- und Benchmark-Tools). Ebenso
  **Board per SSH scannen...** im Tab Builder in seinem
  Protokoll, mit dem Knopf **Scan abbrechen**, solange der Scan läuft, wie ihn das Fenster Boards hat: Er beendet ein
  Warten auf das Board sofort (nicht erst nach 300 s), und nichts wird gespeichert (`scan_steps.scan_device` nimmt den
  `CancelToken` und `on_event` des Aufrufers). Die Wartezeile der CLI bei `device runtime deploy|verify|prune
  --on-device` und bei `scan --device` (das unter seinem Spinner stumm wartete) nennt die Taste, die das Warten beendet,
  " (Ctrl+C)", wie die von `deploy run`; ein Strg+C während des
  Wartens im Laufzeit-Deployment beendet den Befehl jetzt als Strg+C (das Aufräumen des Staging-Ordners, das das Board
  dann nicht erreicht, ersetzt es nicht mehr durch „the connection to the device is closed“), und ein Board, das nicht
  wieder antwortet, beendet diese Befehle (auch `scan --device`) mit dem verständlichen Grund und seinem nächsten
  Schritt (`_print_reason`,
  wie `deploy run` es ausgibt), nicht mit einem Satz, der nur den Grundcode nennt. Ein
  `CancelToken` ersetzt die vier Kopien von „den Client halten, damit Abbrechen ihn schließt“, und das Schließen einer
  Sitzung beendet ihr Warten. Die Board-Schritte der Person, `scan --device` und Mojo fragen
  `remote.transport.available()`, ob SSH geht, und die Meldungen der GUI für ein Problem auf diesem Computer
  (local_problem) nennen jetzt auch, was dort fehlschlug (die Worte des Systems und den Namen der Datei, nie ihren
  Ordner oder ein Konto). Wie bisher bleibt (Review der Kette): Ein Befehl, der stumm bleibt, während seine
  Verbindung noch antwortet (`exit 0` darauf), ist auf dem Board beschäftigt, nicht abgeschnitten; seine Zeitgrenze
  beendet ihn also sofort mit „no answer from the device within N s“, ohne zweite Anmeldung, ohne zweiten Lauf auf dem
  Board und ohne Zeile, dass das Netz abbrach. Das Archiv wird unter umask 077 angelegt, bevor der SFTP-Upload
  hineinschreibt, auch die Kopie, die nach einer beschädigten Ankunft noch einmal kommt, gehört also wie bei
  `umask 077 && cat >` nur dem Benutzer. Ein Abbruch genau dann, wenn das Deployment fragt, ob das Board SFTP hat,
  wartet auf das Board und lädt über SFTP hoch, statt das Deployment zu beenden. Und die Sätze der Board-Sitzung, die
  eine KI als externen Text bekommt, nennen das Board mit seinem Label, nie mit seiner Adresse (D0).
- `2026-10-17 15:50 UTC` · `v3.1.0` **Ein Datei-Hash und ein Disk-Watchdog** (Architektur-Konsolidierung c1-hashing und c1-disk, Regel R0 des Maintainers:
  zuerst die vorhandene Implementierung). Die 24 Kopien des sha256 einer Datei (15 benannte Helfer, 9 Schleifen; die
  Schleife von `utils/network.py` ist mit diesem Modul gegangen, siehe unten) laufen über das Modul der ältesten,
  `orchestrator/utils/helpers.py` (wo `calculate_file_checksum` war), das eine Hash-Schleife bekommen hat, mit
  optionalen Callbacks für Abbruch und Fortschritt, dem Hashen eines offenen Handles oder seiner ersten Bytes (die
  Prüfung beim Fortsetzen des Deploys), Kopieren beim Hashen (der Kalibrierdatensatz eines Rezepts, gespeicherte
  Artefakte, die Modellkopie der Benchmark-Sandbox), einem Vergleich in konstanter Zeit ohne Groß- und Kleinschreibung,
  einem Hash-Cache mit Lock (der des Benchmark-Tools hatte keinen), dem Schreiber für `SHA256SUMS` und der
  `.sha256`-Begleitdatei. Jeder alte Name bleibt als Delegate mit seinem Fehlerverhalten (ein Fehler, None oder ein
  leerer Text) und seiner Link-Regel; `tests/test_hashing.py` hält jeden fest und lehnt eine neue Hash-Schleife neben
  der einen Implementierung ab. Die Texte und Prüfungen des Disk-Watchdogs sind von der Build-Engine nach
  `orchestrator/Core/disk_plan.py` gezogen (`low_disk_text`, `disk_full_text`, `is_disk_full`, `low_disk_floor`,
  `free_space`, `nearest_existing` und `DiskWatchdog`, das der Container-Watchdog und der Staging-Wächter jetzt sind);
  die Build-Engine behält ihre alten Methodennamen als Delegates, die Texte bleiben gleich und behalten "No space left
  on device", worauf das Self-Healing-Muster (jetzt aus denselben Phrasen gebaut) passt. Die Spielräume bleiben gleich.
- `2026-10-22 15:43 UTC` · `v3.1.0` **Eine Speicherplatz-Regel für jede Prüfung des freien Platzes** (Architektur-Konsolidierung c3-disk-callers,
  Entscheidung A4 des Maintainers). Jede Prüfung misst über `orchestrator/Core/disk_plan.py` (`room`, die eine Prüfung
  einer Festplatte, auf der `check_disk` und `require` aufbauen) und lässt die Reserve frei, die Builds frei lassen,
  2 GiB oder 2 % der Festplatte (20 GiB oder 10 % unter einer Dauerfreigabe), neben dem, was angenommene Aufrufe
  irgendeines Prozesses im Ledger des Benutzerordners reserviert haben: die Archiv- und Modell-Downloads der lokalen
  Laufzeit und die Paket-Downloads des Community-Zoos (vorher 256 MiB), die Modellkopie der Benchmark-Sandbox und die
  Umstellung der Wissensbasis (vorher 512 MiB), der Export von Wissens-Snapshots (vorher ohne Spielraum), Mojos
  Speicherplatz-Prüfung (vorher feste 5 und 20 GB; jetzt ein Fehler unter der Reserve und eine Warnung unter der
  doppelten Reserve, in dezimalen GB wie jede andere Größe), die Speicherplatz-Angabe für eine KI und die Prüfungen
  des Deployment-Pakets und der Werkzeuge für den Laufzeit-Build. Ein Download, für den ein laufender Build keinen
  Platz lässt, wird mit den Zahlen und dem nächsten Schritt abgelehnt (noch einmal versuchen, sobald dieser Build oder
  Download fertig ist, oder Speicherplatz freigeben); die Fenster Lokale Laufzeit, Lokale Modelle und Community Hub
  sagen es auf Englisch oder Deutsch, und die Reservierung eines beendeten Programms blockiert nie (das Ledger lässt
  sie fallen). Ein Deployment-Paket hält seinen Platz im Ledger, solange es entsteht, wie es der Hugging-Face-Download
  einer KI tut; hat ein anderer Aufruf den Platz genommen, während die Person gefragt wurde, werden beide auf dieselbe
  Weise abgelehnt und nennen den Download oder das Paket (der Text sagte „this build“). Die Self-Healing-Diagnose nach einer vollen Festplatte nennt weiter die Festplatten unter der Reserve,
  ohne Reservierungen zu zählen, weil sie die Festplatte sucht, die vollgelaufen ist. Der Downloader in
  `orchestrator/utils/download.py` nimmt die Speicherplatz-Regel seines Aufrufers (`space`), so importiert die unterste
  Schicht nichts über ihr. Ein laufender KI-Build trägt ein, was von seiner Reservierung schon auf der Festplatte
  liegt (`ReservationLedger.landed`, über `LandedMeter`: das Wachstum seines bereitgestellten Downloads, seines
  Build-Ordners und seines Zwischenordners, nach jeder Stufe und in jeder Runde seiner Festplatten-Watchdogs), so
  zählen andere Prüfungen diese Bytes nicht mehr doppelt, einmal im freien Platz und einmal in der Reservierung.
- `2026-10-17 15:58 UTC` · `v3.1.0` **Die GUI ist ein optionales Extra; Kommandozeile, MCP-Server und Kern laufen ohne Qt.** PySide6 ist das Extra
  `gui` in `pyproject.toml` (die per Hash festgelegte `requirements-gui.txt`, ein Export von `uv.lock` wie
  `requirements.txt`). Die Installer für Linux und Windows installieren es wie bisher; `sudo ./install.sh --headless`
  (`LCF_HEADLESS=1`) und das Framework-Image ohne `--gui` lassen Qt und seine Systembibliotheken weg (das Image ohne
  Oberfläche installiert kein libglib mehr, und sein Build lehnt eine Installation mit Qt ab). Die Texte, die jeder
  Prozess liest (`ui_text`, `tr`, `current_language`, die eine Tabelle `TRANSLATIONS` in
  `orchestrator/utils/localization.py`), importieren kein Qt mehr; das Sprachobjekt des Fensters (`LocalizationManager`,
  `get_instance`) liegt in `orchestrator/gui/localization.py`, und der alte Importpfad findet es weiter. Die GUI startet
  in `orchestrator/gui/app.py`; `orchestrator/main.py` bleibt der Einstieg der Starter und sagt ohne das Extra, wie du
  es installierst, statt eines Tracebacks. Der Katalog der nächsten Schritte liest seine Beschriftungen aus der einen
  Texttabelle statt mit einem zweiten Leser der `l10n_*`-Module. Ein CI-Job führt die Qt-freien Prüfungen und die ganze
  Testsuite ohne PySide6 aus.
- `2026-10-17 15:58 UTC` · `v3.1.0` **Qts eigene Schaltflächen sprechen die Sprache des Fensters**: Deutsche Dialoge zeigten Qts
  Standard-Schaltflächen auf Englisch („Close“, „Cancel“, „Yes“, „No“). Das Fenster installiert jetzt Qts eigene
  Übersetzung (`qtbase_de`, mit PySide6 geliefert) mit seiner Sprache und tauscht sie beim Sprachwechsel; ein offener
  Dialog folgt.
- `2026-10-17 15:58 UTC` · `v3.1.0` **Der Builder zeigt CPU und Speicher des Build-Containers**, unter dem Fortschrittsbalken, solange ein
  Stufen-Container läuft („Build-Container: CPU 251 % · Arbeitsspeicher 2,0 GB von 8,0 GB“), und das Build-Protokoll
  warnt einmal, wenn der Container 90 % seiner Speichergrenze nutzt (der von Docker oder der VM von WSL2 / Docker
  Desktop), mit dem, was zu tun ist. Die Werte stammen aus dem älteren Build-Weg des Docker-Managers, den nichts mehr
  aufrief; sie misst jetzt der eine Build-Weg (die Build-Engine, `BuildService.live_resources`, gelesen vom
  Orchestrator, mit dem der Build-Dienst arbeitet, wie der Status des Builds), und der Rest des
  älteren Wegs (Start, Überwachung, Stopp, ein Self-Healing-Auslöser und sechs Qt-Signale, auf die niemand hörte) wurde
  entfernt, weil der eine Build-Weg all das tut. Der Build-Status für die KI bleibt
  gleich.
- `2026-10-17 16:17 UTC` · `v3.1.0` **Ein Dienst für Änderungen der KI-Einstellungen, für jeden Kanal** (`orchestrator/llm/settings_change.py`,
  `AISettingsChange`): Die Regeln, die nur der Dialog der KI-Einstellungen kannte (bekannte Provider in der
  Fallback-Kette, kein Cloud-Provider im Offline-Modus, ein Schlüssel ist nötig und kein Admin-Schlüssel, die Form der
  Workspace-ID, die Serveradresse, ein Modell, die Rückfrage bei einem Schlüssel über plain http, der Schlüssel wird
  für seine Adresse gespeichert, die Einstellungen werden geschrieben, die Wissensbasis gestartet und Ditto neu
  geladen), liegen jetzt an einem Qt-freien Ort. Der Dialog behält nur seine Hinweisfenster und seine Rückfrage; die
  Anmeldung und `llmcf ditto login` nutzen dieselben Adressregeln und MCP `update_settings` dieselbe
  Nur-verschärfen-Regel, die aus dem Tool-Modul dorthin umgezogen ist (`direction_problem`, weiter aus
  `orchestrator.tools.tools_status` importierbar). `AISettingsChange.current()` und `with_setting()` sind für die
  Änderung einer einzelnen Einstellung bereit (das kommende `llmcf config set`), und `problems_of_settings()` wendet
  für eine solche Änderung jede Regel an. MCP `update_settings` nutzt es für die beiden KI-Einstellungen, die eine KI
  ändern darf: Offline-Modus mit einem Cloud-Provider wird jetzt mit dem Text des Dialogs abgelehnt (vorher wurde nur
  die Richtung geprüft, sodass eine KI den Offline-Modus einschalten konnte, während ein Cloud-Provider eingestellt
  war), erneut geprüft, wenn die Person geantwortet hat; ein Problem, das die gespeicherten Einstellungen schon haben
  (etwa ein fehlender Schlüssel), lehnt nichts ab. Die Ablehnung nennt Ordner nur mit ihrem Label und Dateien nur mit
  ihrem Namen: Eine unlesbare Provider-Liste (`llm_providers.yml`) zeigt der KI nicht mehr den Pfad des
  Konfigurationsordners.
- `2026-10-17 15:44 UTC` · `v3.1.0` **Ein Weg, Builds zu starten, für CLI, GUI und KI-Aufrufer**: `llmcf build start` und **Start Build** im
  Builder-Tab reihen ihren Build über `BuildService.start_build` ein, den Weg, den der MCP-Server und Ditto schon
  nutzten, statt jeweils einen eigenen Auftrag an den Orchestrator zu bauen. CLI und GUI prüfen einen Auftrag deshalb
  gleich, bevor etwas startet: Ein Auftrag ohne Modell, ein lokales Modell, das es nicht gibt (oder das nicht wie ein
  Modell aussieht), ein Kalibrierungsdatensatz, der keine Datei ist, und eine Revision für ein lokales Modell werden
  mit dem Grund abgelehnt (die CLI endet mit Code 2, die GUI zeigt ihn in einem Hinweisfenster), statt später im
  Build zu scheitern. Was jedes Fenster einstellt, bleibt wie es war: Priorität, Optimierung und Zielfrage der CLI,
  Priorität, parallele Builds und Build-Ordner der GUI, ein Target ohne Capabilities wird ungeprüft gebaut, und
  deine eigenen Builds lehnt das Warteschlangen-Limit für KI-Aufrufer nie ab. Die Verfolgungsschleife der CLI liest
  den Build über denselben Dienst. Die Prüfung des Builders auf einen früheren Build mit denselben Optionen erfasst
  jetzt auch ein Target ohne Capabilities (vorher lehnte der Dienst den Vergleich eines solchen Auftrags ab, und der
  Builder vermerkte das nur im Log).
- `2026-10-17 18:03 UTC` · `v3.1.0` **Eine Umsetzung je Aufgabe, die ältere, wo sie genügt.** Jeder Punkt der Liste
  unverdrahteter Teile wurde an seiner Geschichte geprüft (`git log -S`) und ist verdrahtet oder mit Nachweis entfernt:
  Die Frage vor dem Öffnen eines Links im Chat ist `bubbles.confirm_open_link` (die ungenutzte Kopie des Panels ist
  weg); die kostenlose Prüfung der Zugangsdaten ist `SignIn.check` (`LLMClient.check_credentials` ist weg, sein Test
  läuft über `SignIn.check`). Die Prüfungen von Python und Docker in Mojo laufen über die ursprünglichen Prüfungen des
  Frameworks in `orchestrator/utils/validation.py`: `validate_python_version` und `check_docker_environment`, das auch
  der Start der Build-Engine nutzt (Befunde und Logzeilen unverändert; seine Frage nach buildx läuft über
  `helpers.execute_command`, schließt also stdin, öffnet unter Windows kein Konsolenfenster und hält den Start, wie das
  Original der Engine, nie an, auch nicht bei einer Ausgabe, die es nicht dekodieren kann). Der Import von
  `validation.py` prüft den Host nicht mehr. Das Modul behält den SSRF-Schutz und die Prüfungen, die kein neuerer Code
  macht, und verliert, was neuerer Code besser kann: die System- und Docker-Berichte (Mojo), die Speicherplatzprüfung
  (die eine Regel für Speicherplatz), die Prüfung von Konfigurationen (`ConfigSchema`), die Regeln für Image- und
  Target-Namen (die des Modulgenerators), den Schreibtest (`ConfigManager.writable_dir`) und `validate_url`. Ältere
  Helfer werden von ihren neueren Kopien wieder genutzt: `helpers.execute_command` führt die Prüfungen von Hardware und
  Toolchain aus, `helpers.safe_json_load` liest die Zustandsdateien der lokalen Laufzeit und des Wissensspeichers,
  `llama_server.managed_endpoint` findet den lokalen Server für den Chat-Client, `LLMOrchestrator.list_workflows` (jetzt
  eine normale Methode) ersetzt das Lesen seiner privaten Tabelle im Hauptfenster, `TargetIn` und
  `TargetCapabilitiesOut` sind die Basis der Modelle des Target-Werkzeugs (`TargetIn` liegt in `schemas/targets.py`, das
  Werkzeug-Ergebnis `TargetCapabilitiesOut` in `tools/tools_targets.py`, deshalb lädt der Import der Target-Werkzeuge
  keinen Tool-Hub und `schemas/` definiert kein Werkzeug-Ergebnis; `framework_tools` behält die Namen), `grant_facts`
  entscheidet
  über die stehende Freigabe eines Build-Plans, `ChatHistory.in_state_dir` lädt den Verlauf des Chat-Panels,
  `PROFILE_FILE_NAME` benennt die Datei der Skript-Prüfung und `TUNINGS` sichert, was `build_info.json` festhält.
  Entfernt: die Texte der v2-GUI und sieben neuere doppelte Texte (EN und DE; der ältere Schlüssel bleibt), die Aliase
  der Menünamen `BUILD_MENU_NAMES` und `TOOLS_MENU_NAMES`, `utils/network.py` (NetworkGuard prüfte 8.8.8.8 und wartete
  ohne Grenze; `PinnedDownloader` setzt fort, versucht es begrenzt erneut und prüft den Pin),
  `scripts/quick_smoke_test.py` (es verlangte Pfade, die es nicht gibt; CONTRIBUTING nennt jetzt `llmcf mojo`, `make
  test` und den Smoke-Test mit einem echten Client) und die Reste `check_command_exists`, `is_admin`, `canonical_key`,
  `_with_message`, `BoardOut`, `is_probe_id`, `SOURCE_KINDS`, `snapshot_listing`, `_write_profile_file`,
  `TokenStore.policy_of`, `deploy_artifact` (Aufrufer nutzen `deploy_package`), `WIDTH_LABELS` und `REQUEST_TTL`.
  CONTRIBUTING (EN/DE) nennt die Regel: erst nutzen, was es gibt.
- `2026-10-22 18:00 UTC` · `v3.1.0` **Community-Pakete gehen an das Community-Repository
  [Smilez1985/Edge-LLM-Knowledge-Base](https://github.com/Smilez1985/Edge-LLM-Knowledge-Base)**: Der Maintainer hat es
  gewählt (2026-10-22), und es ist jetzt der Standardwert der Einstellung `community_repo`; „Open pull request“ im
  Export-Fenster und `llm-cli zoo export --pr` übergeben ein Paket also dorthin, statt mit „No community repository is
  configured“ abzubrechen. Sein Beitrags-Workflow, sein signierter Index und der Schlüssel des Maintainers sind noch
  nicht veröffentlicht: `community_index_url` bleibt leer, bis in diesem Repository der erste signierte Index liegt;
  der Zoo installiert deshalb weiterhin nur Paketdateien. Leerst du die Einstellung selbst, wird wie bisher nichts
  übergeben. Ein Test hält den Standardwert fest und prüft ihn gegen die Regel der Einstellung und die der Übergabe.
- `2026-10-17 10:54 UTC` · `v3.1.0` **Das Repository und die Kennungen des Produkts tragen den Namen LLM Cross-Compiler Framework.** Das Repository
  heißt jetzt `Smilez1985/LLM_Cross-Compiler_Framework` (GitHub leitet die alte Adresse
  `Smilez1985/llm_conversion_framework` weiter), und was noch nach dem LLM Conversion Framework benannt war, folgt:
  die Links im User-Agent des Crawlers, im Fehlerbericht und im Workflow des Community-Repositorys; die
  Installationsordner (Linux `/opt/llm-cross-compiler-framework`, Windows
  `C:\Program Files\LLM-Cross-Compiler-Framework` mit der Desktop-Verknüpfung **LLM-Cross-Compiler-Framework**, und
  der Programmordner des Framework-Images); die Python-Distribution `llm-cross-compiler-framework`; die
  Windows-Skripte `scripts/Uninstall-LLM-Cross-Compiler-Framework.bat` und
  `scripts/start-llm_cross_compiler_framework.bat`; das Produkt-Token des Crawlers `LLM-Cross-Compiler-Framework-Bot`
  (Gruppen in der robots.txt, Bereiche im `X-Robots-Tag` und Meta-Tags, die für `LLM-Conversion-Framework-Bot`
  geschrieben wurden, gelten weiter, ein früher erklärter Nutzungsvorbehalt einer Website bleibt also bestehen); und
  der Schlüsselbund-Dienst `llm-cross-compiler-framework` (Tresorschlüssel, der Audit-Schlüssel und die
  Revisionsanker, die noch unter `llm-conversion-framework` liegen, werden gelesen und beim ersten Gebrauch unter den
  neuen Namen kopiert, die alten Einträge werden nie entfernt, und der gespeicherte Prüfwert des Tresors behält seinen
  Text, sodass jeder vorhandene Tresor aufgeht). Wie eine vorhandene Installation umzieht: Eine Installation im alten
  Ordner wird nie verändert oder gelöscht. `install.sh` kopiert die Dateien von dir aus ihrem `configs/`, die die neue
  Installation noch nicht hat (`config.yml`, eine selbst geschriebene `framework.yml` und `secrets.store`, den Tresor
  für Zugangsdaten einer Version vor 3.0.0, den das Framework dann übernimmt; nie über eine vorhandene Datei, nie über
  einen Link), sagt, was es nicht übernommen hat (Builds, Cache, Modelle, eigene Targets und Packs), dass über MCP
  verbundene KI-Apps die alte Installation starten, bis sie aus der neuen eingerichtet sind, und wie man den alten
  Ordner entfernt, nachdem man hineingesehen hat. `install.bat` nennt den alten Ordner, die KI-Apps und den
  Uninstaller, der jetzt beide Installationen findet, für jede zeigt, was er entfernt, und vorher fragt (ohne Antwort
  wird nichts entfernt). `make` behält einen Container von vor der Umbenennung, solange er Dateien
  von dir im alten Programmordner enthält. Siehe
  [README: Eine Installation von vor der Umbenennung](README_DE.md#eine-installation-von-vor-der-umbenennung).
- `2026-10-16 15:21 UTC` · `v3.1.0` **Schnellerer Start: schwere Teile laden erst, wenn sie gebraucht werden** (Entscheidung des Maintainers RG1, Lazy
  Loading): `llm-cli`, der MCP-Server und die GUI importierten beim Start das ganze Framework. Jetzt importiert ein
  CLI-Befehl das Framework, die Build-Engine und die Manager erst, wenn er sie nutzt; das Framework importiert seine
  Manager beim Hochfahren und die Wissensbasis erst, wenn sie eingeschaltet ist; Qt wird außerhalb der GUI nur geladen,
  wenn ein Signal des Docker-Managers genutzt wird; der Crawler (mit seinen Parsern für HTML und PDF), numpy, die
  Prüfungen von Mojo, die Anbieterschicht von `orchestrator.llm` und die Teile von `orchestrator.runtime` laden bei
  ihrer ersten Nutzung, auch bei eingeschalteter Wissensbasis; `--help` lädt kein rich. Die Host-Prüfung, die beim
  Import der URL-Prüfungen lief, nahm eine CPU-Stichprobe von einer Sekunde und suchte zwei Programme, deren Ergebnisse
  sie nie zeigte; sie führt jetzt nur die Prüfungen aus, deren Fehler sie meldet (Platte, Speicher, Python, Plattform),
  daher erscheint ihre Warnung zum Plattenplatz bei der ersten Nutzung der URL-Prüfungen und nicht bei jedem Start.
  Gemessen auf derselben Maschine mit einem temporären Home, vorher und nachher, in abwechselnden Läufen (Median aus 5):
  `llm-cli --help` 3,15 s und 140 MB auf 0,25 s und 27 MB; `llm-cli mcp serve`, bis es auf `initialize` antwortet, 4,77
  s und 191 MB auf 2,67 s und 118 MB (2,69 s und 118 MB bei eingeschalteter Wissensbasis); das Hauptfenster der GUI 3,97
  s und 210 MB auf 2,66 s und 177 MB. Das Hochfahren prüft Docker weiter wie bisher, daher laden `mcp serve` und die GUI
  weiter das Docker-SDK. Befehle, Ergebnisse und Meldungen bleiben gleich. Ein Teil des Frameworks, der sich nicht
  importieren lässt (eine kaputte Installation), beendet das Hochfahren jetzt mit seiner Ursache wie andere Fehler beim
  Hochfahren: Die CLI gibt „Failed to initialize framework: ...“ aus und endet mit 1 statt mit einem Traceback, und
  `--help` funktioniert weiter. Tests starten die CLI, `mcp serve` (auch bei eingeschalteter Wissensbasis) und die GUI
  in einem frischen Interpreter und prüfen, dass Crawler, die Bibliotheken für Embeddings, die SDKs der Anbieter, Qt,
  die Prüfungen von Mojo (auch seine Prüfung der Boards), der Speicher der Wissensbasis und die private Brücke zum
  offenen Fenster nicht geladen werden und kein Lizenztext der Wissenspakete gelesen wird; der MCP-Server lädt die
  Brücke beim ersten Aufruf seines Werkzeugs `gui`, die GUI startet sie mit ihrem Fenster.
- `2026-10-16 15:23 UTC` · `v3.1.0` **Die lokale Wissensbasis liegt in Qdrant Edge**: Die Rust-Engine von Qdrant läuft im
  Framework-Prozess (neue Abhängigkeit `qdrant-edge-py` 0.8.0, Apache-2.0, exakt gepinnt; Wheels für Linux x86_64 und
  aarch64, Windows x86_64 und macOS, ein Wheel für jedes Python ab 3.10) statt des lokalen Modus von qdrant-client,
  einer Python-Nachbildung für die Entwicklung. Die Daten liegen jetzt in `~/.llm-framework/qdrant_edge`. Collections
  je Embedding-Modell, IDs, Payloads, Filter, das Ersetzen einer Quelle, der Reranker, das Budget für Auszüge und die
  Schnappschüsse verhalten sich wie bisher; die dichte Suche bleibt exakt, und die verbundenen Werte bleiben gleich
  (RRF k = 2). Den Speicher öffnet immer nur ein Prozess: die Sperrdatei `qdrant_edge.lock` des Frameworks verhindert,
  dass GUI, CLI und MCP-Server gleichzeitig schreiben; ein zweiter Prozess wartet bis zu 5 Sekunden und bekommt dann
  einen klaren Fehler "in use". Eine ältere Wissensbasis wird bei der ersten Nutzung umgewandelt: Vektoren und Texte
  werden kopiert (nichts wird neu eingebettet), Anzahl und eine Stichprobe von Punkten und Suchen werden gegen den
  alten Speicher geprüft, und die Umwandlung wird in `knowledge_conversion.json` festgehalten; der alte Ordner `qdrant`
  bleibt, bis du ihn löschst. Eine fehlgeschlagene Umwandlung lässt den alten Speicher arbeiten und sagt, warum. Nach
  der Umwandlung springt der alte Ordner nie wieder ein: Lässt sich Qdrant Edge später nicht laden (ein fehlendes oder
  kaputtes Paket), wird die Wissensbasis mit dem Grund abgelehnt, und Mojo Oracle meldet einen Fehler, statt still den
  alten Ordner zu nutzen, dem fehlt, was seitdem dazukam. Zweimal gemessen mit 50 000 künstlichen Auszügen: eine Suche
  dauert 12 bis 14 ms statt 2,5 bis 4,9 s, das Öffnen etwa 1 s statt 11 bis 19 s, der Speicher 410 bis 520 MB statt
  1,6 bis 2 GB; die Umwandlung dauerte 68 bis 159 s (5 000 Auszüge: 13,5 s). qdrant-client bleibt für einen
  optionalen Qdrant-Server (`qdrant_url`) und um den alten Speicher zu lesen. Qdrant Edge hat keinen Build für
  Windows auf ARM; dort behält die Wissensbasis den lokalen Modus von qdrant-client, und Mojo Oracle sagt es.
- `2026-10-16 15:23 UTC` · `v3.1.0` **Wissens-Schnappschüsse nennen den Speicher, aus dem sie kommen (Format 2)**: Ein Schnappschuss bleibt eine
  portable Datei, für jeden Speicher gleich. Schnappschüsse im Format 1, von früheren Versionen geschrieben, lassen
  sich in Qdrant Edge wiederherstellen und werden so umgewandelt; ein neueres Format, ein Vektor der falschen Dimension
  oder ein kaputter Stichwort-Vektor wird abgelehnt, bevor sich etwas ändert.
- `2026-10-16 09:39 UTC` · `v3.1.0` **Die Prüfung auf gleiche Builds blockiert das Builder-Fenster nicht mehr** (achte Runde, N11): Vor einem Build fragte
  die Prüfung Hugging Face im Thread des Fensters nach dem aktuellen Commit des Modells, daher reagierte das Fenster bei
  langsamem Netz nicht (bis zu 10 Sekunden). Die Abfrage läuft jetzt im Hintergrund; Start wartet so lange, und das
  Formular bleibt bedienbar. Der Build übernimmt genau die geprüften Werte.
- `2026-10-16 09:39 UTC` · `v3.1.0` **Builds im alten Standardordner behalten ihre ID, und Pakete werden dort gefunden** (achte Runde, Antwort 3): Seit
  der Einstellung für den Ausgabeordner ist der Build-Ordner des Frameworks nicht mehr der Ausgabeordner, daher bekam
  ein Build dort eine neue ID, und das KI-Tool `deploy_to_device` fand die Deploy-Pakete darin nicht mehr über ihre ID.
  Die frühere ID eines Builds erreicht ihn weiter (Feed-Zeilen, offene Freigaben und KI-Aufrufer, die sie behalten
  haben), außer ein anderer Build hat diese ID jetzt. Pakete werden zuerst im Ausgabeordner gesucht, dann im
  Build-Ordner und in früheren Ausgabeordnern, die du eingestellt hattest.
- `2026-10-16 09:39 UTC` · `v3.1.0` **`get_status` nennt den Datenträger des Build-Ordners** (achte Runde, Antwort 3): Die Angabe zum Speicherplatz nannte
  nur den Cache und den Ausgabeordner, nicht den Build-Ordner, in den ein Build zuerst schreibt. Jetzt nennt sie alle
  drei; Ordner auf einem Datenträger werden zusammen genannt, nur mit ihrer Bezeichnung.
- `2026-10-16 09:39 UTC` · `v3.1.0` **Die Tools, die Text speichern, sagen, wann das Suchmodell zuerst heruntergeladen wird** (next-fixes 119): Die
  Situationswarnung `embedding_model_download` war erklärt, erschien aber nie. Jetzt prüfen `crawl_docs_site`,
  `index_framework_docs` und ein Wissens-Pack über `add_pack_from_index`, ohne etwas herunterzuladen oder zu laden, ob
  die Modelle der Wissensbasis auf diesem Rechner liegen. Ihre Frage sagt es, mit der Größe und der Warnung, wenn ein
  Download nötig ist oder sich nicht ausschließen lässt. Ein MCP-Prompt mit Auszügen aus der Wissensbasis startet den
  Download nie: Wie `search_knowledge` liest er nur mit den Modellen auf diesem Rechner und sagt, wenn sie fehlen.
  Dittos automatische Diagnose eines gescheiterten Builds, nach der niemand gefragt wird, liest genauso.
- `2026-10-16 09:39 UTC` · `v3.1.0` **Reparaturhinweise für KI-Aufrufer nennen Mojo**: Ablehnungen und Fehler, die KI-Aufrufer lesen,
  schickten sie zu `llm-cli doctor`. Jetzt nennen sie das Tool `run_mojo_oracle` (oder `llmcf mojo` im Terminal). Der
  Hinweis auf fehlende Builder-Images behält `llm-cli doctor --fix --tier 2`, das sie baut.
- `2026-10-16 15:09 UTC` · `v3.1.0` **Dittos alte Laufzeit-Art verschwindet ganz** (W2 vom 2026-10-16): Nach einem Wechsel zwischen direkt und
  Docker standen nur die Build-Ordner, Images und Container der alten Art in der Liste, und die Build-Ordner kamen in
  den Papierkorb. Jetzt steht jedes Objekt der alten Art in der Liste, auch ihre Einträge in `mode.json` und
  `active.json` und das Log der Image-Builds, und die Liste wird endgültig gelöscht, nicht in den Papierkorb, sodass von
  der alten Art nichts bleibt. Sie wird erst angeboten, wenn die neue Art funktioniert, und das Entfernen lehnt ab,
  solange sie das nicht tut. Eine Frage bestätigt die ganze Liste („Nein“ als Standard).
- `2026-10-16 09:39 UTC` · `v3.1.0` **Die Adressprüfungen sind sich bei IPv6 in Klammern einig**: `deploy run --host [fe80::1]` bestand die Prüfung der
  CLI, aber das Deployment lehnte die Adresse ab. Jetzt lehnt jede Stelle, die eine Board-Adresse nimmt (Deployment,
  `scan --device`, `deploy devices add`, die Prüfung und das Deployment-Fenster der GUI), eine IPv6-Adresse in Klammern
  ab, bevor etwas gesendet wird. Schreib sie ohne Klammern (`fe80::1`); der Port hat eine eigene Option.
- `2026-10-16 09:39 UTC` · `v3.1.0` **Der Benutzerordner wird beim Anlegen privat gemacht** (next-fixes 118): Jedes Lesen der Einstellungen setzte
  `~/.llm-framework` wortlos auf Modus 0700, daher erschien Mojos Befund `state.permissions` fast nie. Jetzt bekommt der
  Ordner 0700, wenn das Framework ihn anlegt; ein vorhandener Ordner behält seinen Modus, Mojo Oracle meldet einen, den
  andere lesen können, und Mojo Miracle repariert ihn nach deinem Ja.
- `2026-10-16 08:50 UTC` · `v3.1.0` **Ein Deployment auf ein Board behält jeden älteren Laufzeit-Build**: `llm-cli device runtime deploy`
  und das KI-Tool `deploy_device_runtime` entfernten alle älteren Laufzeit-Builds auf dem Board außer dem vorigen, ohne
  Frage. Jetzt bleibt jeder ältere Build. Das Ergebnis sagt, wie viele geblieben sind und wie groß sie sind, und
  `llm-cli device runtime prune GERÄT --on-device` listet sie für dich: voller Pfad auf dem Board, Ordnername, Größe
  und was jeder ist, nichts angekreuzt, „Nein“ als Standard. Nur die Builds, die du ankreuzt, werden entfernt,
  endgültig (ein Board hat keinen Papierkorb), nach einem Audit-Eintrag nur mit den Ordnernamen. Der aktive Build und
  einer, den ein laufendes Programm nutzt, stehen nie in der Liste. Eine KI liest nur, wie viele Builds geblieben
  sind und dass nur du sie entfernst. Wird ein Build erneut deployt, der schon auf dem Board liegt, bleibt er dort,
  auch wenn seine Prüfungen scheitern.
- `2026-10-16 01:03 UTC` · `v3.1.0` **Der Ausgabeordner ist `~/llmcf/output`; der alte Ausgabeordner ist der Build-Ordner des Frameworks** (achte
  Runde, Antwort 3): die Einstellung `output_dir` nennt jetzt den Ordner, in dem fertige Modelle gespeichert werden
  (Standard `~/llmcf/output`, bisher `output/` der Installation oder des persönlichen Ordners). Dieser alte Ordner ist
  die neue Einstellung `build_dir`: GUI-Builds warten dort, bis sie gespeichert sind, und jeder frühere Build bleibt
  dort und wird weiter aufgelistet. CLI-Builds ohne `--output` legen keinen Ordner `build_<Datum>_<Uhrzeit>` mehr an
  (ein späterer Build kommt stattdessen neben einen früheren). Das Container-Image setzt
  `LLM_FRAMEWORK_BUILD_DIR=/data/builds`.
- `2026-10-15 21:27 UTC` · `v3.1.0` **Der Builder löscht keine Images mehr** (veröffentlicht in 3.0.0): Jeder Build endete damit, sein
  Image zu entfernen und die verwaisten Images des Frameworks zu prunen. Jetzt heißt das Image des Builds
  `llm-framework/<Target>:last-build` (der nächste Build dieses Targets nutzt es wieder), und nur sein Name für den
  einzelnen Build wird entfernt, nachdem der neue Name am Image zu sehen ist. Das Image, das diesen Namen vorher hatte,
  bleibt ohne Namen und wird dir zum Löschen gelistet (Tools > Framework Build Images..., `llm-cli doctor --fix --tier
  2`). Nichts im Framework prunt Docker-Objekte; Docker-Images werden nur gelöscht, wenn du sie anhakst.
- `2026-10-15 21:06 UTC` · `v3.1.0` **Keine Vorgabe nennt mehr ein Image aus einer Registry** (sechste Runde): Das Framework veröffentlicht
  keine Images, daher nennen die Vorgaben lokale Images. `image_inference_runtime` ist `llm-framework/inference:local`;
  ein Deployment-Paket nimmt es erst, wenn du es auf diesem Rechner gebaut hast, wie jedes Image ohne Digest.
  `docker_registry` ist leer (nichts liest es). Das experimentelle Benchmark-Fenster nutzt
  `llm-framework/builder:local` und hält mit einer Meldung an, wenn dieses Image hier fehlt, statt Docker es ziehen zu
  lassen. Der Block `docker` in `targets/_template/target.yml` und `targets/Rockchip/target.yml` nennt ein lokales
  Image ohne Registry (`registry: ""`); Kommentare sagen, dass nichts `registry` oder `tags` liest.
  `prebuilt_llama.KNOWN_PREBUILT_IMAGES` behält die früheren `ghcr.io`-Namen als Liste zum Erkennen.
- `2026-10-15 20:23 UTC` · `v3.1.0` **uv ersetzt Poetry für die Festlegung der Abhängigkeiten** (sechste Runde, Entscheidung 14): `pyproject.toml`
  nutzt die Standardtabelle `[project]` (die Entwicklungswerkzeuge in `[dependency-groups]`), `uv.lock` ersetzt
  `poetry.lock`, und `requirements.txt` und `requirements-dev.txt` sind mit Hashes festgelegte Ausgaben von
  `uv export`, deren erste Zeilen den Befehl nennen. Keine Version hat sich geändert: Alle 121 Festlegungen sind die
  der bisherigen `poetry.lock`; die Exporte lassen nur die Hashes von Wheels für Python-Versionen außerhalb von 3.11
  bis 3.14 weg. Die Installer installieren weiter die mit Hashes festgelegte `requirements.txt` des ausgecheckten
  Frameworks und bestehen jetzt auf den Hashes (`--require-hashes`, kein Ausweichen auf nicht festgelegte Pakete);
  `install.bat` bricht ab, wenn pip scheitert, statt weiterzumachen. Dependabot aktualisiert `uv.lock`, der neue
  CI-Job "Lock files" prüft, dass `uv.lock` und beide Exporte zusammenpassen, und `make test` und die
  Entwicklungsumgebung nutzen uv (`uv sync`).
- `2026-10-12 17:38 UTC` · `v3.1.0` **Rückfragen zeigen eine Kurzfassung und die Arten der Hinweise** (Delegationsentwurf 4.5, LAY-L2): Eine Rückfrage
  im eigenen Fenster des Frameworks (Dittos Dialog, die CLI-Abfrage, das Freigabefenster) beginnt nach ihrer ersten
  Zeile mit 3 bis 6 Zeilen in der Sprache der Person (Englisch oder Deutsch): was passiert, mit sprechenden Namen, wie
  viel heruntergeladen wird und wie viel Speicherplatz nötig ist, „Braucht deine Entscheidung, weil: ...“ mit jedem
  Sicherheits- und Rechtshinweis, die abzuwägenden Situationshinweise, eine sicherere Wahl und wer entscheiden darf.
  Die Kurzfassung entsteht nur aus berechneten Zahlen, den Hinweisen und sprechenden Namen, nie aus Text aus einem
  Repository, einem Log oder von einer KI. Jede Rückfrage, auch ein MCP-Formular, nennt nach den geprüften Fakten
  „Situation:“ und „Needs you (security / legal):“.
- `2026-10-12 09:20 UTC` · `v3.1.0` **Abgelehnte MCP-Aufrufe tragen ihren Grund-Code als strukturierten Inhalt** (`{"error": {"code", "field",
  "blocker"}}`, nur Fakten des Frameworks, der Text unverändert; `blocker` nennt das harte Hindernis aus dem
  Faktenkatalog, das den Aufruf vor jeder Rückfrage abgelehnt hat, etwa `disk_full`). Ein Client liest Code und Feld
  daraus, statt sie aus den Worten zu raten; ein unbekannter Code wird als `failed` gesendet, und ein Feld, das kein
  einfacher Argumentname ist, wird weggelassen.
- `2026-10-12 09:20 UTC` · `v3.1.0` **`ArtifactStore` (`delete_artifact`) nutzt nur öffentliche Methoden von `BuildService`** (`output_folder`,
  `artifact_entries`, `busy_output_folders`, `ArtifactStore.for_service`).
- `2026-10-12 05:51 UTC` · `v3.1.0` **Der Deep-Ingest-Hinweis hält wieder fest, wer ihn gelesen hat**: Seine Zustandsdatei speichert, wo er bestätigt
  wurde (`via`: `gui` oder `cli`), und das Lesen landet im Audit-Log (Akteur `gui` oder `cli`). Nur eine Person
  bestätigt ihn; `CrawlNotice.acknowledge` lehnt jeden anderen Weg ab.
- `2026-10-12 06:09 UTC` · `v3.1.0` **Ein Target-Pack übernimmt nie den Namen eines anderen Targets**: Ein Target-Pack, dessen ID (oder angegebene
  Target-ID) ohne Rücksicht auf Groß- und Kleinschreibung und Trennzeichen der eines vorhandenen Targets gleicht, wird
  abgelehnt, im Community Hub, in der CLI und über MCP.
- `2026-10-12 07:38 UTC` · `v3.1.0` **Builds und Downloads teilen eine Speicherplatz-Reservierung; Bereitstellung über den Abrufer des Frameworks**
  (Reste von MCP-Phase T): `download_hf_file` reserviert seinen Speicherplatz in dem prozessübergreifenden
  Verzeichnis, das Builds nutzen. Ein Build stellt sein Hugging-Face-Modell über den Abrufer des Frameworks bereit
  (fortsetzbare `.part`-Dateien, jede Datei gegen Größe und sha256 des Hubs geprüft, durch einen Abbruch binnen
  Sekunden gestoppt) statt über `hf_hub_download` und lehnt ab, wenn sich der Commit nicht ermitteln lässt. Ein
  Laufwerkswächter stoppt das Bereitstellen und die Konvertierungs-Container, wenn das Cache-Laufwerk unter die halbe
  Reserve fällt. `start_build` bietet einen Dauerauftrag im Rahmen des Entwurfs an (mitgeliefertes oder verifiziertes
  Target, safetensors oder GGUF, nicht zugangsbeschränktes Modell und Basismodell, freizügige Lizenz, offizielles
  Basis-Image, Größenklasse), nur wenn das Laufwerk die größere Reserve behält. `report_cannot_do` zählt nur die
  Aufrufe der laufenden Sitzung, und Hugging-Face-Abfragen von `check_build_request` zählen zur Rate von 30 pro Stunde.
- `2026-10-12 05:23 UTC` · `v3.1.0` **Eine Hugging-Face-Einordnung für Builds und Downloads**: `check_build_request` und `start_build` lesen Lizenz, Zugangsbeschränkung und Dateien eines Modells jetzt nach denselben Regeln wie `get_hf_model_info` und `download_hf_file` (Lizenzen wie GPL, DeepSeek oder Qwen Research waren auf dem Build-Weg „unbekannt“ und auf dem Download-Weg „einschränkend“), und beide halten dieselbe Speicherreserve frei.
- `2026-10-12 00:11 UTC` · `v3.1.0` **MCP über HTTP**: Ein Token hält höchstens 4 der 8 Sitzungen, damit ein Client die anderen nicht aussperren kann;
  eine Sitzung schließt nach 10 Minuten ohne Anfrage (die Vorgabe des SDK sind 30); eine noch offene Anfrage, wenn ihr
  Token widerrufen oder rotiert wird (ein Warten, ein Ereignisstrom, ein Listen-Strom), wird sofort geschlossen, und
  ebenso die Sitzungen dieses Tokens: Eine Sitzung gehört dem Token-Wert, der sie geöffnet hat, sodass der Client nach
  einer Rotation eine neue öffnet und die alten weder seinen Anteil noch die Plätze des Servers belegen.
- `2026-10-11 23:52 UTC` · `v3.1.0` **Dittos Aufgabentexte** (Chat mit Tools, Healing-Analyse, Modulvorschlag, Build-Empfehlung) stehen in einem Modul,
  `orchestrator/llm/task_prompts.py`, das sie mit den MCP-Prompts teilen, und jeder trägt die Regel für das ehrliche
  „kann ich nicht“: den konkreten Grund nennen, nie ein Ergebnis behaupten, das man nicht bekommen hat, und
  ungetestete Hardware ist kein Grund abzulehnen. Die Modulaufgabe beschränkt Basis-Images nicht mehr auf `debian:*`
  und `ubuntu:*`: Sie bevorzugt ein Docker Official Image mit den Paketen des Herstellers und begründet jedes andere
  Image. Ein von Ditto vorgeschlagenes Modul sagt in seiner Beschreibung, dass es auf echter Hardware ungetestet ist,
  und nennt die Annahmen, auch eines, das im Modul-Assistenten aus Dittos Vorschlag angelegt wird.
- `2026-10-10 21:50 UTC` · `v3.1.0` **Ditto läuft auf der neuen Anbieterschicht** (offizielle SDKs anthropic und openai) statt auf LiteLLM, und das
  eingebaute Transformers-Modell für den Offline-Modus ist entfernt (der Offline-Modus nutzt lokale Anbieter:
  Ollama, den verwalteten llama-server, einen Server in deinem Netzwerk). Healing-Analysen, Modulvorschläge und
  Build-Empfehlungen sind geprüfte strukturierte Antworten; eine ungültige Antwort ist ein Fehler und wird nie
  angewendet.
- `2026-10-10 21:50 UTC` · `v3.1.0` Der **Chatverlauf** wird nur noch ergänzt, nie überschrieben, und je Benutzer geführt; ein langes Gespräch wird
  in einem neuen zusammengefasst. Verläufe früherer Versionen werden übernommen.
- `2026-10-11 00:21 UTC` · `v3.1.0` Fehler der Anbieter werden in einfacher Sprache erklärt, z. B. ein Claude-API-Schlüssel, der eine Workspace-ID
  braucht, ein Workspace, den der Schlüssel nicht nutzen darf, ein falscher, widerrufener oder abgelaufener
  Schlüssel oder ein `ant auth login`-Profil, das eine neue Anmeldung braucht.
- `2026-10-11 03:18 UTC` · `v3.1.0` Mehr Fehler der Anbieter sagen, was passiert ist und was zu tun ist, mit einem Code für GUI und CLI: kein
  Guthaben oder ein Ausgabenlimit in der Claude Console, ein abgelehnter OpenAI-Schlüssel oder ein aufgebrauchtes
  OpenAI-Kontingent, ein Gemini-Schlüssel, den Google ablehnt, ein OpenRouter-Schlüssel an seinem Kreditlimit, ein
  lokaler Server, der nicht läuft oder einen Schlüssel verlangt, Ollama ohne seine Anmeldung bei ollama.com, ein
  gesperrter Schlüsselbund und ein unlesbarer Tresor. Ein Claude-Ausgabenlimit wird nicht mehr wie ein
  Ratenlimit wiederholt.
- `2026-10-11 00:21 UTC` · `v3.1.0` **Anmeldung bei der Claude-API**: Ein gespeicherter API-Schlüssel wird immer zuerst genutzt. Ein
  `ant auth login`-Profil wird nur verwendet, wenn du es auswählst (`ai_auth_anthropic: ant_profile`); bisher
  ersetzte ein Profil auf der Festplatte stillschweigend den gespeicherten Schlüssel und damit das Konto, das
  abgerechnet wird. Der frühere Name `oauth` bedeutet weiterhin das Profil, in der Einstellung und in einem
  Anbieterkatalog in deinem Konfigurationsordner.
- `2026-10-10 23:50 UTC` · `v3.1.0` Dittos Prompts: Build-Fehler werden richtig der Build-Maschine oder dem Gerät zugeordnet, Build-Empfehlungen
  wissen, welche Eingaben jedes Format annimmt (ein ONNX-Modell wird nicht an GGUF geschickt), Fragen zu Targets
  und Builds werden aus den Tools beantwortet, und Modulvorschläge verwenden Compiler-Flags statt der Liste der
  CPU-Features.
- `2026-10-10 23:50 UTC` · `v3.1.0` Lokales Modell: Aufwand „low“ schaltet das Nachdenken (Thinking) ab (Qwen3.5 auf llama-server denkt sonst in
  voller Länge, was auf einer CPU Minuten dauert); ab „medium“ bleibt es an.
- `2026-10-10 22:57 UTC` · `v3.1.0` Abhängigkeiten: `anthropic` 1.13.0, `openai` 3.28.0 (vorher 2.54.0), `fastembed` 0.8.1 (lokale Embeddings, ONNX
  auf der CPU) und `pyrage` 1.4.0 (age-Verschlüsselung privat geteilter Community-Packs) sind exakt gepinnt;
  pip-audit meldet keine bekannten Schwachstellen.
- `2026-10-11 02:31 UTC` · `v3.1.0` **Dittos Wissensauszüge passen in den Kontext**: Sie belegen höchstens ein Drittel von `chat_context_limit`; ein
  Auszug, der nicht passt, wird übersprungen, und ein zu langer erster wird an einer Zeile gekürzt (ein offener
  Codeblock wird geschlossen).
- `2026-10-11 02:03 UTC` · `v3.1.0` **Ergebnis von Deep Ingest**: Es meldete „Deep Ingest complete“, selbst wenn jede URL fehlschlug. Jetzt meldet
  es Erfolg (alles gespeichert), teilweise (einige Seiten gespeichert; andere schlugen fehl, waren von der Site
  vorbehalten, oder der Crawl wurde gestoppt) oder Fehlschlag (nichts gespeichert), jeweils mit eigener Meldung und
  erst, nachdem der letzte Schreibvorgang zurückgekehrt ist. Seiten werden gespeichert, sobald sie gelesen sind;
  ein gestoppter oder unterbrochener Crawl behält also, was er schon gespeichert hat, und Seiten, die nicht
  abgerufen werden konnten, stehen im Crawl-Protokoll.
- `2026-10-11 01:30 UTC` · `v3.1.0` Der User-Agent des Crawlers nennt die echte Version des Frameworks (er nannte 1.6.0).
- `2026-10-11 01:30 UTC` · `v3.1.0` Deep Ingest: Ein Link, der auf einen anderen Host weiterleitet, wird wie jeder andere externe Link übersprungen;
  nur eine Weiterleitung der Start-URL kann den Crawl auf einen anderen Host verlegen.
- `2026-10-11 01:54 UTC` · `v3.1.0` Wissensexporte und mit ihnen der Wissens-Snapshot neuer Target-Module werden bereinigt: Home-Ordner, IP- und
  MAC-Adressen, E-Mail-Adressen, JWTs, der Hostname und der Benutzername werden entfernt, zusätzlich zu
  API-Schlüsseln. Image-Digests (`name@sha256:...`) und die Pfade von Standardkonten wie `/root` oder
  `/home/runner` bleiben, wie sie sind, sodass ein bereinigtes Target weiterhin baut.
- `2026-10-11 02:42 UTC` · `v3.1.0` Der Wissens-Snapshot eines neuen Target-Moduls ist freiwillig (ein Kontrollkästchen auf der letzten Seite des
  Assistenten) und enthält nur die Seiten, die im Assistenten für dieses Target gecrawlt wurden, und zwar alle:
  Finish bleibt gesperrt, solange ein Crawl läuft. Vorher ging die ganze lokale Wissensbasis in jedes Modul. Eine
  `README.md` daneben sagt, was er enthält und dass das Framework ihn nicht einliest; ließ sich nichts anhängen,
  sagt der Assistent das.
- `2026-10-11 02:42 UTC` · `v3.1.0` Target-Module, die mit dem Assistenten, `llm-cli module create` oder Ditto erstellt werden, bekommen einen Block
  `capabilities:` (Support-Level community: ihre Boards und GGUF mit den Typen, die ihr Build-Skript verarbeitet),
  sodass Builder, CLI und KI-Clients ihre Build-Einstellungen prüfen. Die Erzeugung schlägt fehl, wenn irgendwo ein
  Platzhalter der Vorlage übrig bleibt, außer im Wissens-Snapshot, dessen gecrawlte Seiten Text wie `YYYY-MM-DD`
  enthalten dürfen.
- `2026-10-11 00:29 UTC` · `v3.1.0` **Tresor für Zugangsdaten im Format v2**: Jeder Eintrag trägt eine Schlüssel-ID, und der Schlüssel des Tresors
  lässt sich wechseln (jeder Eintrag wird neu verschlüsselt, der alte Schlüssel entfernt; ein unterbrochener
  Wechsel wird beim nächsten Start abgeschlossen). Jeder Tresor hält seinen Schlüssel in einem eigenen Eintrag im
  Schlüsselbund, sodass ein Schlüsselwechsel oder ein anderer Schutz nie einen anderen Tresor berührt (etwa den
  eines anderen `LLM_FRAMEWORK_HOME`-Ordners); ein Speicher einer früheren Version zieht beim ersten
  Schlüsselwechsel in seinen eigenen Eintrag um. Anbieterschlüssel werden als Datensätze unter
  `cred/<anbieter>/api_key` gespeichert; Speicher und Schlüsselnamen früherer Versionen werden wie bisher gelesen
  und bei der nächsten Änderung umgestellt.
- `2026-10-11 00:29 UTC` · `v3.1.0` Das Lesen eines Geheimnisses wird einmal je Prozess und Name ins Audit-Log der Secrets geschrieben, nicht bei
  jedem Zugriff.
- `2026-10-11 04:36 UTC` · `v3.1.0` Befehle, die den Tresor brauchen, enden mit Exit-Code 5, wenn er sich nicht nutzen lässt (kein nutzbarer
  Schlüsselbund, keine Passphrase, ein beschädigter Tresor), statt mit 1, und nennen die Möglichkeiten, auch
  `llm-cli ditto auth storage --use ...`.
- `2026-10-11 04:36 UTC` · `v3.1.0` Fehlermeldungen und Hinweise nennen `llm-cli ditto login <anbieter>` statt
  `llm-cli secrets set <Schlüsselname>`; `llm-cli module generate-ai` nutzt die gespeicherte Anmeldung und fragt
  nie selbst nach einem Schlüssel.
- `2026-10-11 20:08 UTC` · `v3.1.0` `scripts/hardware_probe.sh` und `scripts/hardware_probe.ps1` schreiben Schema 2 mit denselben Schlüsseln wie die
  Python-Probe (Tests führen die `.sh` und die `.py` auf denselben Testrechnern aus). Beide sind standardmäßig nicht
  interaktiv: Die Paketinstallations-Abfrage der `.sh` braucht `--install-tools` (sie bietet jetzt `vulkan-tools` an,
  das einzige Hilfsprogramm, das die Probe nutzt), und die `.ps1` startet sich nur mit `-Elevate` mit erhöhten Rechten
  neu. Die `.sh` läuft in jeder POSIX-Shell (dash, BusyBox ash), und `llm-cli scan --script` und der GUI-Scan dieses
  PCs führen sie mit `sh` aus, also geht es auch ohne bash; sie liest `/proc` und `/sys` direkt statt über `lspci` und
  `lsusb` und schreibt alle GPUs; die `.ps1` liest den nutzbaren Speicher statt der Summe der Speicherplätze.
- `2026-10-11 23:59 UTC` · `v3.1.0` Target-Images bauen den llama.cpp-Pin aus `configs/llama_runtime.yml` per Commit (`b11429`, `d8123504`): Die
  Engine übergibt Tag und Commit, und das Image prüft den Commit. Die Einstellung `llama_cpp_version` hat als Vorgabe
  den Tag des Pins statt eines fest geschriebenen `v0.6.0` und ändert nicht mehr, was gebaut wird (ein anderer Wert
  ergibt eine Warnung im Build-Log). Die Dockerfiles, die Build-Argumente in `target.yml` und
  `configs/project_sources.yml` (dort stand noch `b4009`) nennen denselben Tag und Commit.
- `2026-10-11 23:59 UTC` · `v3.1.0` Die Target-Vorlage baut die Konvertierungswerkzeuge von llama.cpp mit denselben Schritten wie das Rockchip-Image,
  ein erzeugtes Modul bricht also nicht mehr mit „llama.cpp converter not found“ ab. Die GPU-Vorlage nimmt CUDA 12.9.1
  aus den Redist-Archiven von NVIDIA (Manifest per sha256 festgelegt, jede Komponente geprüft) auf Ubuntu 22.04, per
  Digest festgelegt, statt der nicht festgelegten `nvidia/cuda:12.2.2`-Images; das vorgebaute Entwicklungs-Image von
  NVIDIA ist ein ausdrücklicher Opt-in, per Digest festgelegt (ein Basis-Image, das du selbst wählst; Dittos
  Vorschläge enthalten nie eines, weil eine Probe-Datei sie lenken könnte) und gekennzeichnet mit
  `org.llm-framework.cuda-source=prebuilt-image`, in den Logs mit „not self-built“. Der Assistent trägt für NVIDIA-Hardware kein `nvidia/cuda`-Image
  mehr ein.
- `2026-10-11 23:49 UTC` · `v3.1.0` `deploy.sh` eines GGUF-Pakets schlägt keinen `llama-server` mehr vor, der im `PATH` des Boards gefunden wird: Es
  nennt das Startskript der selbst gebauten Geräte-Laufzeit, wenn sie installiert ist, und sonst, wie man sie
  deployt (`llm-cli device runtime build` und `deploy`). `llm-cli scan --device` merkt sich den SSH-Benutzer als
  Deploy-Benutzer des Boards (nie root).
- `2026-10-12 00:37 UTC` · `v3.1.0` Die Perplexity-Prüfung des Dataset-Managers nutzt das selbst gebaute `llama-perplexity` dieses Rechners, statt
  `ghcr.io/smilez1985/llm-runtime` zu holen: Katalogmodelle (Dittos eigene) nativ oder in der Docker-Sandbox; jedes
  andere Modell, etwa ein für ein Board umgewandeltes, nur in der Docker-Sandbox (das eigene, lokal gebaute Image des
  Builds, ohne Netzwerk), nie nativ auf diesem Computer. Eine gescheiterte Messung ist ein Fehler mit Grund statt
  der Werte 999.99 oder 888.88.
- `2026-10-11 18:40 UTC` · `v3.1.0` **MCP-Ergebnisse**: Der Textblock eines Tool-Ergebnisses beginnt mit einem Satz, der nur aus Fakten des Frameworks
  besteht (IDs, Zustände, Anzahlen), gefolgt vom JSON, eingepackt als nicht vertrauenswürdige Daten;
  Ausgabeschemas markieren jedes Feld mit externem Text (`"untrusted": true`); Ergebnisse tragen `notes`, die das
  Framework schreibt (zum Beispiel „die Wissensbasis ist erreichbar; kein Auszug passte“ oder dass nur die Builds
  dieses Prozesses aufgeführt sind); `suggested_step` eines offenen Self-Healing-Vorschlags heißt jetzt
  `manual_step_text`, Text zum Lesen für die Person. Die Serveranweisungen sagen, wie markierte Felder zu behandeln
  sind und dass der Client eine Aufgabe, die er nicht erledigen kann, mit dem konkreten Grund meldet.
- `2026-10-11 18:55 UTC` · `v3.1.0` **MCP-Clients sehen nur die Tools, die sie nutzen dürfen**: Tools, die deine Berechtigungen verweigern, fehlen in
  der Tool-Liste (dieselben Tools, die Ditto bei denselben Berechtigungen bekommt); ein Aufruf eines solchen Tools
  wird trotzdem abgelehnt und festgehalten. `destructiveHint` folgt der eigenen Angabe jedes Tools statt seiner Stufe
  (`resolve_healing` bleibt als zerstörend markiert: es ändert eine Einstellung und wiederholt einen Build), und
  Tools, die andere Geräte erreichen, bitten den Client, bei jedem Aufruf seine eigene Rückfrage zu zeigen
  (`anthropic/requiresUserInteraction`).
- `2026-10-11 18:52 UTC` · `v3.1.0` Eine lokale Modelldatei wird allein in die Build-Container eingebunden, nicht mehr zusammen mit dem Ordner, in
  dem sie liegt (ein Modell, das Dateien daneben braucht, etwa externe ONNX-Daten, wird als Ordner angegeben). Eine
  RKNN-Beispielliste neben einer Modelldatei bekommt jetzt ihre eigene Ordnereinbindung.
- `2026-10-11 19:07 UTC` · `v3.1.0` MCP und Ditto: Builds gehören dem Aufrufer, der sie gestartet hat (einer MCP-Verbindung, jedem benannten Token
  über HTTP, Ditto). Den eigenen Build
  mit `cancel_build` abzubrechen fragt nicht mehr; den Build eines anderen Clients abzubrechen folgt den
  Tool-Berechtigungen (standardmäßig fragt es). Eine Einstellung für das einzelne Tool gilt weiter, eine verweigerte
  Stufe bleibt verweigert, und eine beschädigte Berechtigungsdatei verbietet weiter. `get_build_status` zeigt die
  Aufruferklasse, die einen Build gestartet hat.
- `2026-10-11 19:52 UTC` · `v3.1.0` **MCP über HTTP braucht ein benanntes Token je Client.** Das eine gemeinsame Token je Benutzer aus 3.0.0
  (`~/.llm-framework/mcp_http_token`) wird nicht mehr akzeptiert: Lege mit `llm-cli mcp token add NAME` ein Token je
  Client an, gib es dem Client und lösche die alte Datei. `llm-cli mcp serve --transport http` startet nicht, bevor
  es ein benanntes Token gibt.
- `2026-10-11 22:55 UTC` · `v3.1.0` **Ein Client, der dich nicht fragen kann, wird nicht mehr abgewiesen**, wenn ein Tool auf „fragen“ steht: Der
  Aufruf wartet stattdessen im Framework auf deine Freigabe (siehe Hinzugefügt); bisher scheiterte er mit einem
  Hinweis, wie du das Tool erlaubst.
- `2026-10-11 22:32 UTC` · `v3.1.0` **Bestätige deine Tool-Berechtigungen nach dem Update einmal.** Die Berechtigungsdatei ist jetzt signiert, und eine
  von 3.0.0 gespeicherte trägt keine Signatur, daher ist jedes Tool verboten, bis du die Berechtigungen neu einrichtest
  (die GUI zeigt den Dialog beim ersten Start und nennt den Grund; `llm-cli tools permissions`).
  `llm-cli tools permissions`, auch mit `--reset`, und `llm-cli ditto setup` brauchen eine Person an einem Terminal:
  Weitergeleitete Antworten werden abgelehnt.
- `2026-10-12 04:17 UTC` · `v3.1.0` **Targets für KI-Aufrufer**: `list_targets` zeigt das Vertrauen jedes Targets (`shipped`, das Vertrauen eines
  Pakets, `ai-generated`, `own`) und ob es ungetestet ist; `get_target_capabilities` ergänzt das Vertrauen, die
  Annahmen und die Begründung des Basis-Images eines KI-erstellten Targets (Text von außen) und mit `check_files` die
  Probleme, die die Modul- und Paketprüfungen in seinen Dateien finden. KI-erstellte Targets tragen
  `provenance: ai-generated` und `untested: true` in `target.yml`, und ihre Builds warnen, dass sie ungetestet sind und
  ihr Image mit Netzzugang gebaut wird.
- `2026-10-12 04:17 UTC` · `v3.1.0` **Probe und KI-Module ohne Terminal**: Die lokale Probe (`llm-cli scan`, `probe_local_hardware`) führt das
  Ersatzskript mit Eingabe aus `/dev/null`, `NON_INTERACTIVE=true` und eigenem Arbeitsordner aus und hört nach 120
  Sekunden auf. `llm-cli module generate-ai` legt das Basis-Image vor der Frage auf seinen Digest fest; es und der
  Assistent halten das gespeicherte Modul im Audit-Log fest (`module_saved`), und der Assistent gibt jedes Feld von
  Dittos Vorschlag weiter.

- `2026-10-12 03:20 UTC` · `v3.1.0` **MCP: Builds werden mit dem gefragt, was das Framework nachgeschlagen hat** (Design T1, Entscheidung Punkt
  8): `start_build` zeigt den Hugging-Face-Commit, den es baut (und baut genau diesen), Downloadgröße, Art der
  Gewichte, Lizenz, Zugangsbeschränkung und den Zugriff des gespeicherten Tokens, den Platz auf jedem Laufwerk mit
  Konvertierungsreserve und dreifach gezählter Ausgabe, eine Schätzung, ob dieser Rechner und das Board es tragen,
  Einbindungen, Vertrauen des Targets und den Image-Build. Keine Größengrenze: Abgelehnt wird nur, wenn ein Laufwerk
  den Build neben einer Reserve und dem von anderen angenommenen Builds reservierten Platz nicht fasst
  (`insufficient_resources`, mit den Zahlen); Reservierungen liegen in `~/.llm-framework/disk_reservations.json` und
  werden geprüft, wenn ein Build die Warteschlange verlässt. Neues Lese-Tool `check_build_request`: derselbe Plan als
  Probelauf. `start_build` nimmt `optimization`.
- `2026-10-12 03:20 UTC` · `v3.1.0` **MCP: Build-Abfragen mit ID und Label**: `list_artifacts` benennt gebaute Modelle mit einer ID und
  `output:<relativer Pfad>` mit Größe und Hash (seitenweise, gefiltert), das neue `get_artifact_details` liefert
  Manifest (externer Text), Model Card und Dateien, mit den Ressourcen `lcf://artifacts/{id}/manifest` und
  `/model-card`; `list_build_requests` (seitenweise) und `get_build_status` zeigen auch Builds anderer
  Framework-Prozesse aus ihren Build-Records, nur lesbar; `get_build_status` sagt, was die Anfrage baut;
  `read_build_log` liefert höchstens 1000 Zeilen und blättert mit `before_line` zurück.
- `2026-10-12 03:20 UTC` · `v3.1.0` **Hugging-Face-Modelle werden in einem Ordner pro Commit bereitgestellt**,
  `<cache_dir>/models/hf/<owner>--<name>/<commit>/`, Datei für Datei unter einer Sperre; nur dieser Ordner wird in die
  Build-Container eingebunden (nicht mehr der ganze Modell-Cache), ein Abbruch stoppt den Download vor der nächsten
  Datei, und der Download stoppt, wenn das Cache-Laufwerk unter die Hälfte seiner Reserve fällt. Ein volles Laufwerk
  wird als `insufficient_resources` mit dem freien Platz gemeldet.

- `2026-10-12 03:34 UTC` · `v3.1.0` **MCP: Status und Einstellungen des Frameworks** (Design T2): `get_status` zeigt die
  Abschnitte Framework, Rechner, lokale Laufzeit (ein vorgebautes Archiv als „nicht selbst gebaut“ gekennzeichnet),
  Wissensbasis, KI-Zugang (nur Zustände, nie ein Schlüsselteil, Konto oder Endpunkt), Berechtigungen und die
  Audit-Einträge dieses Aufrufers; neu sind `get_settings` (eine feste Leseliste, Adressen als Schema und Host, Ordner
  als Labels) und `update_settings` (gewöhnliche Einstellungen mit einer Frage, die alten und neuen Wert zeigt,
  gespeichert in der `config.yml`; Einstellungen, die eine KI begrenzen, nur verschärfbar, und nur solche dürfen ohne
  Frage erlaubt werden, und ein Speicherlimit von 0, das Docker als keins liest, zählt als Lockerung;
  `crawler_download_pdfs` nur ausschaltbar; Einstellungen, die dich darüber informieren, was KIs tun, etwa gesprochene
  Ansagen, kann keine KI ändern, und `update_settings` wird nicht registriert, wenn es eine davon erreichen könnte;
  Berechtigungen, Geheimnisse, Tresor, Einstellungen des KI-Anbieters, Adressen und Ordner vor der Frage abgelehnt;
  kein Wert wird als „Standard“ gelesen).
- `2026-10-12 03:34 UTC` · `v3.1.0` **MCP: ehrliches „kann nicht“, vom Framework geprüft**: Das neue `report_cannot_do` nimmt einen
  Grundcode (kein „ungetestet“) und was fehlt, prüft ihn an den Berechtigungen des Aufrufers, den Audit-Einträgen und
  Grenzen dieser Sitzung, dem Laufwerk und den Aktionen, die kein Tool tut, und antwortet confirmed, contradicted,
  premature (mit den Tools, die zuerst zu versuchen sind) oder unchecked, mit einem Satz nur aus Fakten des
  Frameworks (ein Tool nur mit seinem registrierten Namen); „die Hardware ist nicht verfügbar“ wird für jedes Tool widersprochen, das kein Gerät nutzt. Meldungen
  werden als `cannot_reported` protokolliert; `llm-cli tools audit --summary` zählt sie je Aufrufer.

- `2026-10-12 06:03 UTC` · `v3.1.0` **Paketieren und Übertragen sagen, warum sie gescheitert sind**: `DeploymentManager` gibt den Grund zurück (kein
  Docker, ein nicht festgelegtes Image, ein geänderter Host-Schlüssel, der Exit-Status von `deploy.sh`) statt `None`
  oder `False` mit einer Logzeile (G23); `llm-cli deploy package` gibt ihn aus. Ein Paket wird unter einem vorläufigen
  Namen geschrieben und erst umbenannt, wenn es vollständig ist.

- `2026-10-12 18:24 UTC` · `v3.1.0` **Der Reiter „AI Chat“ ist in den Chat-Bereich umgezogen**: Das Hauptfenster hat den Reiter nicht mehr; alles,
  was er konnte, funktioniert im Bereich (Dittos Runden in einem Worker-Thread, der Bestätigungsdialog für Dittos
  Tools, die Zeile mit dem Zugang, das gespeicherte Gespräch in `chat_history.json`, das einmal in den Chat-Verlauf
  übernommen wird). `gui/chat_window.py` behält `ChatWorker`, `describe_access` und `ChatWindow` (jetzt der Bereich)
  mit den alten Attributnamen. Enter sendet, Umschalt+Enter fügt eine Zeile ein. Die Hinweise der Statusleiste zu einem
  Korrekturvorschlag eines KI-Clients und zur Nutzung einer Dauerfreigabe kommen auch im Chat an.
- `2026-10-12 18:24 UTC` · `v3.1.0` **„Chat leeren“ zählt auf, was es löscht, bevor es fragt**: Das frühere „Clear History“ löschte Dittos ganzen
  Chatverlauf nach einem bloßen „Sind Sie sicher?“. Die Frage nennt jetzt für Dittos Gespräch (`chat_history.json`,
  so wie die Datei es jetzt hält, auch wenn ein anderes Fenster oder das Terminal es inzwischen gespeichert hat) und
  für die Gesprächszeilen des Chat-Verlaufs den vollständigen Pfad, den Dateinamen, die Größe und was es ist, sagt,
  wie viele Einträge darüber, was KI-Apps getan haben, nur ausgeblendet (nie gelöscht) werden, und hat „Nein, alles
  behalten“ als Vorgabe. Beide Teile werden ins Audit-Log geschrieben (`feed_cleared`, mit dem Hash des Gezeigten),
  bevor etwas gelöscht wird. Nichts wird gelöscht ohne Audit-Log (auch ohne Chat-Verlauf), wenn sich der Chat oder
  Dittos Gespräch geändert hat, während du gefragt wurdest, oder wenn das Fenster ein Gespräch hält, das seine Datei
  nicht zeigt.
- `2026-10-16 00:25 UTC` · `v3.1.0` **Der Doctor ist jetzt Mojo** (veröffentlicht in 3.0.0; sechste Runde, Entscheidung 9): Der Code liegt jetzt in
  `orchestrator/Core/mojo/` (`orchestrator/Core/doctor.py` exportiert jeden Namen weiter, den es hatte); Befundcodes,
  Exit-Codes und JSON-Schlüssel bleiben, und das JSON nennt je Befund zusätzlich `where`, `why`, `repair_id` und
  `cannot`. `llm-cli doctor` behält seine Optionen und seine Ausgabe und schreibt einen kurzen Hinweis auf stderr, der
  `llmcf mojo` nennt. `doctor --fix` macht jetzt die protokollierten harmlosen Reparaturen von Mojo Miracle statt
  einer nicht festgehaltenen Änderung der Rechte des Ordners und sagt, warum ein Problem noch da ist (zum Beispiel:
  Das Audit-Log kann die Reparatur nicht festhalten, also wurde nichts geändert); `--tier 2` zeigt weiter die Liste
  der Build-Images des Frameworks. Das Tool `run_doctor` bleibt aufrufbar, wird aber nicht mehr aufgelistet; eine
  Einstellung für `run_doctor` oder `run_mojo_oracle` gilt für beide, und die strengere gewinnt. `make mojo` neben
  `make doctor`.
- `2026-10-16 09:37 UTC` · `v3.1.0` **Wissenspakete enthalten den vollen Text einer Seite nur, wo ihre Lizenz es erlaubt, mit den Lizenztexten, die sie
  verlangt** (achte Runde, Q-1 und Q-1'; W3 vom 16.10.2026): Ein Wissenspaket und der Wissens-Snapshot, den der
  Modul-Assistent einem Target beilegt, behalten den vollen Text einer Seite nur unter einer Lizenz, die die
  Weitergabe erlaubt (CC0, Gemeinfreiheit, CC BY, CC BY-SA, MIT, Apache-2.0, BSD, ISC, 0BSD, Unlicense, MPL-2.0), mit
  der verlangten Namensnennung (Titel, Adresse, Urheberrechtshinweis, Lizenz, die vorgenommenen Änderungen). Eine
  Seite mit Urheberrechtshinweis ohne eine solche Lizenz, Code ohne Lizenz, eine NC-, ND- oder Copyleft-Lizenz, eine
  nicht erkannte Lizenz und eine Seite ganz ohne kommen als ihre Adresse mit kurzen Fakten hinein (Titel,
  Abschnittsnamen, Fachbegriffe); wer das Paket bekommt, crawlt sie unter eigenen Prüfungen. Bisher kam jede Seite mit
  vollem Text hinein. Seiten mit vollem Text unter einer Lizenz, die ihren Text oder Erlaubnishinweis verlangt (MIT,
  BSD, ISC, Apache-2.0, MPL-2.0, CC BY, CC BY-SA), kommen mit dem Text dieser Lizenz in `LICENSES/<SPDX-ID>.txt` und
  einer `NOTICE` (in einem Target in `knowledge/`). Die Texte kommen unverändert aus der SPDX License List 3.29.0
  (Daten unter CC0) in `orchestrator/data/licenses/` mit, jeder über seinen sha256 geprüft; die Datenschutzbereinigung
  ändert sie nie. `NOTICE` führt jede Seite mit ihrer Quelladresse, ihrer Copyright-Zeile wie gefunden und ihrer
  SPDX-ID auf; bei MIT, BSD und ISC steht die Copyright-Zeile beim Lizenztext (die Lizenzdatei eines Repositorys und
  Code von GitHub, der seine Zeile daraus bekommt, führen jede Copyright-Zeile dieser Datei auf), und bei Apache-2.0
  folgen die Hinweise aus der `NOTICE`-Datei des Werks, wenn der Crawl sie gelesen hat. Eine Seite, deren Lizenz ihren
  Text verlangt und für die das Framework keinen kanonischen Text hat, kommt als ihre Adresse mit kurzen Fakten hinein
  und sagt warum (Zustand `no_licence_text`). Die Installation, `zoo verify` und die Prüfung des Community-Repositorys
  lehnen ein Paket ab, dessen Lizenzdateien nicht zu seinen Seiten passen (die Lizenztexte eines Target-Pakets auch
  ohne Snapshot); ein installiertes Paket behält sie. Ein Target-Export lässt Lizenzdateien draußen, die `knowledge/`
  ohne Snapshot enthält, und sagt das. Die Zusammenfassung des Exports führt jede Seite auf, mit dem, was sie enthält,
  und warum, und nennt jeden Lizenztext und warum (CLI, GUI; `export_pack` nennt Lizenz-IDs, Dateien und
  Seitenzahlen), ein Hinweis zählt beides, und ein Target-Export wendet die Regel auch auf einen älteren Snapshot an.
  Der einmalige Hinweis vor Deep Ingest sagt das, deshalb erscheint er noch einmal.

### Veraltet
- `2026-10-15 20:45 UTC` · `v3.1.0` `--password WERT` bei `deploy run`, `scan --device` und `device runtime deploy`: Jeder Benutzer sieht den Wert in
  der Prozessliste, und er bleibt im Shell-Verlauf. Es funktioniert weiter und gibt eine Warnung aus; nimm `--password`
  ohne Wert (verdeckte Abfrage) oder `--password-stdin`.
- `2026-10-11 04:36 UTC` · `v3.1.0` `llm-cli secrets set --password`: Ein Wert auf der Kommandozeile landet im Shell-Verlauf und in der
  Prozessliste. Nutze die verdeckte Abfrage oder `--with-token`.
- `2026-10-11 13:50 UTC` · `v3.1.0` `llm-cli build start --parallel`: Die Option hatte nie eine Wirkung (ein Aufruf startet einen Build). Sie ist in
  der Hilfe ausgeblendet und gibt eine Warnung aus. `--optimization` bleibt; seine Hilfe sagt jetzt, dass das
  Rockchip-Target die Option nicht auswertet.
- `2026-10-23 09:38 UTC` · `v3.1.0` `DeploymentManager.trust_host`: der alte Schreiber eines bestätigten Host-Schlüssels, ohne
  Audit-Zeile, den nichts im Framework aufruft. Er ist jetzt ein schlanker Delegate an `orchestrator/remote/pairing.py`
  `trust_presented_key`, den einen Schreiber, der den Schlüssel unter seiner Sperre speichert und im selben Schritt die
  Audit-Zeile des Vertrauens schreibt. Nur die Person kann ihn nutzen: Er nimmt den `pairing.PersonChannel` des Kanals
  (`cli` oder `gui`, mit dem Audit-Log), den nur die Kanäle der Person bilden können, weil kein Modul, das eine KI
  erreicht, `pairing` importiert. Ohne ihn vertraut er nichts und wirft `PermissionError`; jeder Aufruf warnt mit
  `DeprecationWarning`. Die Prüfung in `tests/test_remote_trust.py` ist jetzt strenger: das Deploy-Modul nennt
  überhaupt keinen Vertrauens-Schreiber mehr.

### Entfernt
- `2026-10-17 15:24 UTC` · `v3.1.0` Der ungenutzte `LocalProbeWorker` des Builder-Tabs, ein zweiter Starter des Fallback-Probe-Skripts (ein eigener
  Subprocess-Aufruf ohne Zeitlimit, mit geerbtem stdin, im Arbeitsordner der GUI). Jeder lokale Scan
  startet das Skript über `HardwareProbes.run_local` (den einen Starter, den `llmcf scan --script` und das
  Scan-Menü nutzen); seine Tests sind dorthin umgezogen.
- `2026-10-15 20:23 UTC` · `v3.1.0` Die veraltete Kopie `Docker Setup/pyproject.toml` (Version 1.6.0, von nichts gelesen): Das Container-Image entsteht
  aus der `pyproject.toml` und der `requirements.txt` des Repositorys selbst.
- `2026-10-10 21:50 UTC` · `v3.1.0` Dittos generierte Füll-Kalibrierungsdaten (Builds nutzen den mitgelieferten Kalibrierungstext oder deinen
  eigenen Datensatz).
- `2026-10-10 22:57 UTC` · `v3.1.0` `litellm` und `tiktoken` und mit ihnen 19 indirekte Pakete (aiohttp, boto3, jinja2 und andere).
- `2026-10-11 02:55 UTC` · `v3.1.0` Die ungenutzte Einstellung `input_history` (der Eingabeverlauf ist persönlich und liegt im Zustandsordner des
  Benutzers, nicht in der gemeinsamen `configs/config.yml`).
- `2026-10-11 03:30 UTC` · `v3.1.0` Die Option *Respect robots.txt* im Deep-Ingest-Dialog und die Einstellung `crawler_respect_robots`: robots.txt
  ist ein maschinenlesbarer Vorbehalt wie die anderen und wird deshalb immer beachtet.
- `2026-10-11 01:54 UTC` · `v3.1.0` Der „Swarm“-Upload: die XOR-„SwarmCipher“ (eine Verschleierung, die jeder rückgängig machen konnte),
  `llm-cli swarm upload`, der Knopf „Contribute to Swarm“ im Community Hub und seine Abfrage eines GitHub-Tokens.
  Das Framework fragt nie nach einem Repository-Token und speichert keins. Alte Swarm-Pakete in
  `community/knowledge/` werden mit einer Warnung übersprungen.
- `2026-10-11 02:42 UTC` · `v3.1.0` Die Installation von Hand kopierter Modulordner aus `community/`: Community-Packs werden mit
  `llm-cli zoo install` oder dem Community Hub installiert.
- `2026-10-11 00:21 UTC` · `v3.1.0` **Der Claude-Abo-Anbieter `claude_code`** (Ditto über `claude -p` mit den Limits eines Claude-Pro/Max-Abos):
  Anthropic erlaubt anderen Apps nicht, die Limits eines Claude-Abos ohne Genehmigung zu nutzen. Ein
  gespeichertes `ai_provider: claude_code` (oder `ClaudeCode`, `Claude Code`), derselbe Name in der Ersatzkette
  oder bei `--provider` bricht jetzt mit einer Meldung ab, die in den KI-Einstellungen einmal angezeigt wird und
  die Alternativen nennt: einen Claude-API-Schlüssel (Max- und Team-Abos enthalten monatliches API-Guthaben für
  eine verknüpfte Console-Organisation), Claude über Bedrock, Vertex oder Foundry, oder das Framework aus Claude
  Code selbst heraus nutzen (`llm-cli mcp config`). Es wechselt nie von sich aus zur Claude-API. Ein
  `claude_code`-Eintrag in einem Anbieterkatalog in deinem Konfigurationsordner wird mit einer Warnung
  übersprungen; die anderen Anbieter funktionieren weiter.
- `2026-10-11 15:48 UTC` · `v3.1.0` Die Einstellung `preferred_tiny_model` des entfernten Transformers-Offline-Modus. Eine `config.yml`, die sie noch
  enthält, lädt wie bisher; der Wert wird ignoriert und bleibt in der Datei.
- `2026-10-11 13:54 UTC` · `v3.1.0` Reste des entfernten Transformers-Offline-Modus und des Qdrant-Containers: der Download kleiner Modelle im
  Model-Manager (er las `source_repositories['tiny_models']`) und `DockerManager.ensure_qdrant_service` (die
  Wissensbasis nutzt ein eingebettetes Qdrant), und der Qdrant-Beiwagen der Gerätepakete: Ein Paket mit `--docker`
  und eingeschalteter Wissensbasis bringt das Qdrant-Image, einen leeren Ordner `data/qdrant` und `QDRANT_HOST` nicht
  mehr mit, weil nichts auf dem Gerät sie nutzte (die Wissensbasis dient Ditto auf diesem Computer), und das
  Deployment-Fenster bietet „Qdrant Sidecar“ nicht mehr an. Die Einstellung `image_qdrant` wird mit einer Logzeile
  ignoriert.
- `2026-10-16 00:39 UTC` · `v3.1.0` Ungenutzter Code: `orchestrator/Core/transparency_manager.py` (RepE: es brauchte ein transformers-Modell im eigenen
  Prozess des Frameworks, das weder der verwaltete llama-server noch ein Cloud-Anbieter liefert) und
  `scripts/ci_image_audit.sh` (von nichts aufgerufen; es startete ein nicht festgelegtes `dive`-Image mit
  eingebundenem Docker-Socket). Der Docker-Workflow schreibt stattdessen die Größe des Rockchip-Images und seine
  Schichten in die Job-Zusammenfassung, mit dem eigenen docker-Befehl des Runners.

### Behoben
- `2026-10-29 15:08 UTC` · `v3.1.0` **Eine Hersteller-ID ohne Anführungszeichen in einer `target.yml` passt wieder zur Probe**: YAML liest
  `vendor_id: 0x1e60` ohne Anführungszeichen als die Ganzzahl 7776, und der Target-Vorschlag beim Import einer Probe
  verglich sie mit `0x1e60` der Probe und fand nichts. `target_manager.hardware_id` gibt eine Schreibweise für eine
  Ganzzahl und für Hex-Text in jeder Groß- und Kleinschreibung, für die Hersteller- und Geräte-IDs des Targets und
  die der Probe.
- `2026-10-24 00:54 UTC` · `v3.1.0` **Das git der gepinnten llama.cpp-Quelle öffnet kein Konsolenfenster und liest jede Ausgabe** (Nacharbeit der
  Übernahmen): `runtime/build/source.Git` startete git ohne `CREATE_NO_WINDOW`, daher blitzte unter Windows ein
  Konsolenfenster auf, wenn das Boards-Fenster die Laufzeit eines Boards baute oder Dittos Laufzeit-Export es aus der
  GUI startete, und eine Ausgabe von git, die kein UTF-8 war, endete in einem `UnicodeDecodeError`-Traceback statt
  in der klaren Ablehnung. Git startet jetzt so, wie `utils/helpers.execute_command` ein Konsolenprogramm startet:
  dieselben Startflags (`helpers.windowless_flags`), Ausgabe mit Ersatzzeichen dekodiert, stdin geschlossen; die
  Optionen des Offline-Modus bleiben, wie sie sind. Regressionstests: `tests/test_build_source.py`
  `test_git_starts_like_the_one_helper_starts_a_console_program`,
  `test_a_message_that_is_not_utf8_is_reported_never_a_traceback`.
- `2026-10-23 17:21 UTC` · `v3.1.0` **`llm-cli deploy devices edit` nennt den Grund statt eines Tracebacks**: Der Befehl fing nur die eigenen Fehler
  der Board-Schritte ab; eine von einem anderen Prozess belegte `known_hosts` des Frameworks (ein `LockTimeout` von
  `pairing.replace_key`), Einstellungen, die sich nach deinem Ja nicht lesen ließen, oder eine Datei, die sich vor
  der Frage nicht lesen ließ, endeten in einem Traceback. Jetzt zeigt er jeweils den Grund `local_problem` mit seinem
  nächsten Schritt (`_print_reason`) und was nicht ging, endet mit Exit-Code 1 und ändert nichts.
- `2026-10-23 17:18 UTC` · `v3.1.0` **Alte Hugging-Face-Downloads entfernen geht mit dem echten Audit-Log**: Das Audit-Log lehnt Ergebnisse ab, die es
  nicht kennt, und das Löschen alter Downloads (Übernehmen, `hf_takeover.delete_old_copies`) schrieb
  `old_downloads_deleted`, das es nicht kannte; das Löschen stoppte also mit „The audit log cannot record the
  deletion“ (die Tests nutzten ein Ersatz-Log). Es ist jetzt ein bekanntes Ergebnis, ebenso `earlier_build_replaced`
  von „Nehmen“.
- `2026-10-23 09:15 UTC` · `v3.1.0` **hadolint-Funde beim Build werden gezeigt statt weggeworfen**: Der Build meldete
  jedes Ergebnis seiner Dockerfile-Prüfung als „Hadolint check skipped (tool not found or failed)“ und verwarf, was
  hadolint fand. `BuildEngine._validate_dockerfile_hadolint` führt hadolint jetzt über das neue
  `orchestrator/utils/hadolint.py` aus (im Ordner des Dockerfiles mit seinem Dateinamen, ohne Farben, höchstens 60 s)
  und unterscheidet: nicht installiert (ein Hinweis im Build-Log, woher du es bekommst, keine Warnung mehr), Funde
  (eine Zusammenfassung, dann jeder Fund in klaren Worten, etwa „hadolint, Dockerfile: line 30, DL3008 (warning):
  ...“, im Build-Log und als Fortschrittswarnung, höchstens 10 Warnungen), keine Funde (steht im Log) und ein Lauf
  ohne Ergebnis (Absturz, Zeitüberschreitung: eine Warnung mit dem, was hadolint schrieb). Die Prüfung bleibt ein
  Hinweis: Der Build läuft immer weiter. Der lokale hadolint-Befehl in CONTRIBUTING legt das Image per Digest fest
  (`hadolint/hadolint:v2.15.1@sha256:32dac941...`, FRESHNESS_PLAN F-5) und nennt alle fünf Dockerfiles, die die CI
  prüft.
- `2026-10-23 09:33 UTC` · `v3.1.0` **Eine neuere Version eines Wissenspakets ließ die Auszüge der alten Version zurück**:
  Paketseiten werden Stück für Stück ohne Ersetzen gespeichert, also behielt eine geänderte oder weggefallene Seite
  ihre alten Auszüge. Jeder Auszug trägt jetzt den Inhalts-Digest des installierten Pakets; sobald jede Seite der neuen
  Version drin ist, werden die Auszüge der älteren entfernt (`RAGManager.remove_pack_leftovers`), je Paket und
  Seitenquelle, nie die anderer Pakete oder deine eigenen Seiten; eine einsortierte lose Datei ersetzt auch die
  Auszüge, die eine frühere Version unsortiert aus ihr importiert hat. Der Snapshot vor dem Import bleibt. Eine Paketseite,
  die sich nicht importieren ließ, landete früher nur im Log; warum ein Paket wartet, wird jetzt nach der Installation
  gesagt (`last_sync_problem`): nur, warum das installierte Paket wartet (ein anderes wartendes Paket wird beim Start
  der Wissensbasis genannt), und der Community Hub bietet die Liste der Snapshots zum Löschen nur an, wenn der vorher
  genommene Snapshot nicht passte. Eine einsortierte lose Datei bekommt einen Namen, der in ihrem Ordner frei ist,
  bevor du gefragt wirst (auch wenn die Datei in einem Ordner dieses Themas lag), nie einen Windows-Gerätenamen, und
  ihr Einsortieren entfernt nie die Auszüge eines installierten Pakets gleichen Namens oder eines Target-Pakets. Ein
  Wissenspaket, dessen Ordner es schon gibt, wird vor der Frage abgelehnt, wie andere Pakete. Windows speichert kein
  Ausführungsrecht, also passte ein installiertes Paket mit Skripten von Linux oder macOS (jedes Target, das der
  Modul-Assistent macht) dort nie zu seinem Digest: Sein Wissens-Snapshot wäre nie importiert worden, und **Installierte
  Pakete prüfen** nannte es verändert. Die Herkunftsdatei hält jetzt auch den Digest des Pakets mit den Rechten, wie
  das Dateisystem sie behält (nur wo er abweicht; die Inhalte bleiben die des Manifests, also fällt eine später
  geänderte Datei weiter auf), und beide Prüfungen nehmen ihn an. Gecrawlte Seiten ersetzten ihre früheren Auszüge
  schon und werden direkt nach dem Download gespeichert (unverändert).
- `2026-10-23 09:22 UTC` · `v3.1.0` **`ditto models download` ohne Stufe lädt das Modell, das ein einfaches `runtime start` lädt** (Kette
  port-runtime, aus der Prüfung des verwalteten llama-server): `runtime start` lädt die früher mit `--model` gewählte
  Stufe, der Download ohne Stufe holte aber die Empfehlung für diesen Computer; nach der Wahl einer anderen Stufe
  scheiterte der nächste Start daher weiter mit „not downloaded“. Der Download nimmt jetzt die früher gewählte Stufe
  („Chosen earlier with 'runtime start --model': ...“), sonst wie bisher die Empfehlung
  (`runtime/ditto_models.model_to_download`). **Ditto > Lokale Modelle...** in der GUI macht es genauso: Mit einer
  früher gewählten Stufe heißt sein Knopf **Gewähltes Modell herunterladen...** und fragt nach dieser Stufe. Doku:
  README, `docs/CLI_Usage_DE.md`, `docs/Features_DE.md` (EN/DE). Regressionstests: `tests/test_runtime.py`
  `test_model_download_defaults_to_the_model_runtime_start_loads`, `tests/test_ditto_models_core.py`
  `test_without_a_tier_the_download_is_the_model_runtime_start_loads`, `tests/test_gui_ditto_models.py`
  `test_without_a_selection_the_download_is_the_model_the_server_loads`.
- `2026-10-23 09:18 UTC` · `v3.1.0` **Ein Rechner, dessen GPU keinen Vulkan-Treiber hat, bekommt den CPU-Build** (Kette port-runtime, aus der Prüfung des
  verwalteten llama-server): Lief `vulkaninfo`, listete aber nur einen Software-Renderer (llvmpipe, lavapipe), setzte
  die Hardware-Erkennung trotzdem `VULKAN=ON`, weil ein Vulkan-Loader, ein Grafikadapter (Windows) oder
  `vulkan-1.dll` da war; die Wahl des offiziellen vorgebauten Archivs und der Plan des selbst gebauten Servers nahmen
  daher den Vulkan-Build, der nur llvmpipe gefunden hätte. Ein solches `vulkaninfo` bedeutet jetzt `VULKAN=OFF`;
  Loader, Adapter und DLL zählen nur, wenn `vulkaninfo` fehlt oder scheitert. Gleich in allen drei Erkennungen:
  `orchestrator/runtime/hardware_probe.py` (mit seiner bytegleichen Kopie `scripts/hardware_probe.py`),
  `scripts/hardware_probe.sh` und `scripts/hardware_probe.ps1`. Regressionstests: `tests/test_runtime.py`
  `test_vulkaninfo_with_only_a_software_renderer_means_no_gpu_driver`,
  `test_windows_vulkaninfo_with_only_a_software_renderer`, `tests/test_hardware_probe.py`
  `test_a_software_renderer_only_means_no_vulkan` (das .sh und das .py auf demselben Rechner).
- `2026-10-23 09:06 UTC` · `v3.1.0` **`runtime start --model` und `--sleep-idle` zählen auch, während ein Server läuft** (Kette port-runtime, aus der
  Prüfung des verwalteten llama-server): Ein Start, der den laufenden Server schon mit dem gewählten Modell vorfand,
  kehrte zurück, bevor die Wahl gespeichert war; `runtime start --model X` (oder `--model auto`, und die Modellwahl
  der GUI) bei laufendem Server ging daher verloren, und der nächste einfache Start lud wieder die Empfehlung. Die
  Wahl wird jetzt in beiden Fällen unter der Laufzeit-Sperre gespeichert (ein Evaluationslauf, `remember=False`,
  behält weiterhin die frühere). Eine ausdrückliche Leerlaufzeit (`--sleep-idle`, das Feld der GUI), die von der des
  laufenden Servers abwich, wurde übergangen; der Server speichert jetzt seine wirksame Leerlaufzeit und wird neu
  gestartet, wenn eine andere verlangt wird (ein Build ohne die Option läuft immer mit 0 und wird dafür nicht neu
  gestartet). Auf Bare Metal und im Docker-Modus. Regressionstests: `tests/test_runtime.py`
  `test_choosing_a_tier_is_remembered_when_the_running_server_is_reused`,
  `test_an_explicit_idle_time_restarts_a_server_started_with_another`,
  `test_an_idle_time_the_build_cannot_use_restarts_nothing`, `tests/test_runtime_mode.py`
  `test_a_reused_container_remembers_the_tier_and_another_idle_time_restarts_it`.
- `2026-10-23 09:02 UTC` · `v3.1.0` **Die Sperre der lokalen Laufzeit wird nicht mehr minutenlang gehalten** (Kette port-runtime, aus der Prüfung des
  verwalteten llama-server): `ditto runtime install --prebuilt` (und **Offizielles fertiges Archiv
  installieren…** in der GUI) lud die Archive herunter, während es die Laufzeit-Sperre hielt; ein
  `runtime start` oder `runtime stop` anderswo wartete daher den ganzen Download ab (ein CUDA-Build hat Hunderte MB),
  bis zu den 15 Minuten der Sperre. Die Archive werden jetzt außerhalb der Sperre geladen (jede Datei hat ihre eigene);
  unter der Sperre prüft die Installation erneut, ob ein anderer Prozess denselben Build inzwischen installiert hat
  (dann wird er so genommen), ob ein Server daraus läuft, und lädt die Archive erneut, wenn eine gleichzeitige
  Installation sie entfernt hat; ein laufender Server wird weiterhin abgelehnt, bevor etwas heruntergeladen wird, und
  die Ordner, die eine abgebrochene Installation hinterließ, werden weiterhin (unter der Sperre) entfernt, bevor der
  Platz zum Entpacken geprüft wird (Review von port-runtime: die Prüfung war vor dieses Entfernen gerutscht). Der
  Exit-Handler eines an seinen Prozess gebundenen Servers (`start(tie_to_process=True)`) wartet höchstens 5 s auf die
  Sperre und beendet danach trotzdem genau den Prozess, den er gestartet hat (PID, Startzeit und Programm geprüft),
  statt den endenden Prozess hinter einem anderen Start am Leben zu halten. Regressionstests:
  `tests/test_runtime.py` `test_downloads_do_not_hold_the_runtime_lock`,
  `test_an_install_finished_meanwhile_by_another_process`,
  `test_the_leftovers_of_an_interrupted_install_are_removed_before_the_space_check`,
  `test_exit_handler_does_not_wait_for_a_busy_lock`.
- `2026-10-23 08:56 UTC` · `v3.1.0` **Ein gepinnter Download, der nicht gelingen kann, sagt sofort, warum** (Kette port-runtime, aus der Prüfung des
  verwalteten llama-server; `orchestrator/utils/download.py` `PinnedDownloader`, den die Builds und Modelle der lokalen
  Laufzeit und der Community-Zoo teilen): Ein TLS-Zertifikat, das sich nicht prüfen ließ, wurde wie eine abgebrochene
  Verbindung fünfmal mit Wartezeit erneut versucht und endete mit „did not complete after 5 attempts“; jetzt endet es
  sofort mit „the TLS certificate of <host> could not be verified“ (nur der Host, nie die möglicherweise signierte
  Download-URL; nach einer Weiterleitung der Host, der scheiterte, etwa ein Release-CDN, nicht der erste, Review von
  port-runtime; hinter einem Proxy, der TLS prüft, gehört sein CA-Zertifikat in `REQUESTS_CA_BUNDLE`). Eine Verbindung,
  die während ihres TLS-Handshakes endet (ein wackelnder Link, ein Proxy) oder deren TLS-Record unterwegs bricht, ist
  kein Zertifikatsproblem: Sie wird wie jede abgebrochene Verbindung erneut versucht und fortgesetzt (Review von Stufe
  C, Welle 3). Jeder andere Anfragefehler (zu viele Weiterleitungen, eine ungültige URL) und eine `.part`-Datei, die
  sich nicht schreiben lässt (volle Platte, keine Berechtigung), kamen als rohe Ausnahme heraus; jetzt enden sie mit
  einer klaren Meldung, und der Teil bleibt für die Fortsetzung erhalten. Der Hugging-Face-Fetcher (`hf_hub.HubFetcher`:
  die Downloads des Browsers, des Builders und einer KI) lief mit einer eigenen Kopie des Bereichs-Downloads ohne diese
  Korrekturen; jetzt läuft er über denselben und ergänzt nur, was zum Hub gehört (das Token nur für huggingface.co, die
  Ablehnung eines anderen Hosts und von HTTP 401 und 403), deshalb wird auch dort eine Größe auf dem Server, die nicht
  der vom Hub gelisteten entspricht, abgelehnt, bevor etwas geschrieben wird (Stufe C, Welle 3). Regressionstests:
  `tests/test_runtime.py` `TestDownloads`, `tests/test_hf_tools.py` `TestTheFetcherSaysWhyAtOnce`.
- `2026-10-23 08:52 UTC` · `v3.1.0` **Die lokale Laufzeit scheitert unter Windows nicht mehr, während ein anderes Fenster ihre Dateien liest** (Kette
  port-runtime, aus der Prüfung des verwalteten llama-server): Windows verweigert das Ersetzen oder Löschen einer
  Datei, die ein anderer Prozess gerade offen hat. Der LLMClient der GUI liest `server.json` und die Schlüsseldatei
  des Servers, und ein Prozess, der auf die Laufzeit-Sperre wartet, liest die Sperrdatei; ein Start, Stopp oder eine
  Installation in einem anderen Fenster konnte daher mit „The process cannot access the file“ enden. Die
  Zustandsdateien der Laufzeit (auch die des Build-Speichers und des Laufzeitmodus) werden jetzt mit
  `utils/atomic.replace_file` ersetzt, und `server.json`, die Schlüsseldateien und die Sperrdateien von
  `utils/download.FileLock` (die Laufzeit-Sperre, die des Build-Speichers und die einzelner Downloads) mit dem neuen
  `utils/atomic.remove_file` gelöscht; beide versuchen es unter Windows kurz erneut, sonst nie. Die heruntergeladenen
  Archive von `ditto runtime install --prebuilt` laufen ebenfalls über `remove_file`, und eines, das sich trotzdem
  nicht löschen lässt (ein zweiter Prozess, der denselben Build installiert, prüft gerade seinen Hash, ein
  Virenscanner liest es), lässt eine fertige Installation nicht mehr scheitern: Es bleibt im Download-Ordner, mit
  einer Warnung im Log. Regressionstests: `tests/test_atomic.py`, `tests/test_runtime.py`
  `test_windows_sharing_violations_are_retried`, `test_an_archive_that_cannot_be_deleted_fails_no_finished_install`.
- `2026-10-23 10:01 UTC` · `v3.1.0` **Dittos Tool-Aufrufe und ihre Ergebnisse passen immer zusammen** (Übernahme aus dem behaltenen Worktree
  ditto-rewire-verified): Jeder Anbieter lehnt ein Gespräch ab, das nach einem unbeantworteten Tool-Aufruf
  weitergeht, also scheiterte jede spätere Frage auf so einem Verlauf. Eine an der Längengrenze abgeschnittene
  Antwort ließ einen Tool-Aufruf unbeantwortet; die Tool-Schleife beantwortet ihn jetzt mit einem Fehlerergebnis
  (der Aufruf läuft nie), und ein Verlauf, den eine frühere Version mit einem offenen Aufruf am Ende gespeichert hat,
  wird vor der nächsten Frage durch angehängte Ergebnisse geschlossen (frühere Runden bleiben unverändert). Ein
  gespeichertes Gespräch, dessen Aufrufe und Ergebnisse nicht zusammenpassen (ein OpenAI-kompatibler Server kann so
  eines angenommen haben), beginnt neu mit dem Hinweis, dass es nicht gelesen werden konnte, und ein Wert
  `transcript` oder `messages`, der keine Liste ist, bricht das Laden des Chats nicht mehr ab. Eine Umsetzung in
  `orchestrator/llm/tool_loop.py` (`CALL_NOT_RUN`, `open_tool_calls`, `close_open_calls`,
  `conversation_is_consistent`). Regressionstests: `tests/test_ditto.py` `TestToolCallsAndResultsPairUp`.
- `2026-10-23 10:01 UTC` · `v3.1.0` **Eine gescheiterte Ditto-Runde, in der schon Tools liefen, sagt das**: Scheitert der Anbieter oder lehnt das
  Modell ab, nachdem in der Runde schon Tools liefen, nennt die Meldung sie und sagt, dass Ditto sich die Runde
  nicht merkt, damit du prüfst, was sie getan haben (vielleicht wurde ein Build gestartet), bevor du noch einmal
  fragst. Eine Ablehnung in der Tool-Schleife nimmt denselben Weg. Regressionstest: `tests/test_ditto.py`
  `test_a_failed_turn_after_tools_ran_names_them_and_says_it_is_not_remembered`.
- `2026-10-23 10:01 UTC` · `v3.1.0` **Ein Gespräch mit Tool-Runden, das ohne Tools gefragt wird, geht als neues weiter**: **Ohne Werkzeuge
  antworten** im Chat-Bereich schickte die früheren Tool-Aufrufe und Ergebnisse ohne Tool-Definitionen, was Claude
  ablehnt. So ein Gespräch wird jetzt wie ein langes zu einem neuen zusammengefasst, und der Hinweis sagt, warum
  (`ChatReply.new_conversation_reason`, `chat.notice.new_conversation_no_tools`). Regressionstests:
  `tests/test_ditto.py` `test_a_conversation_with_tool_turns_asked_without_tools_continues_as_a_new_one`,
  `tests/test_chat_panel.py` `test_the_new_conversation_notice_says_why`.
- `2026-10-23 10:01 UTC` · `v3.1.0` **Strg+C an Dittos Bestätigung im Terminal ist ein Nein**: `llm-cli ditto ask` stürzte ohne stdin ab, und Strg+C
  oder das Ende der Eingabe an der Bestätigung oder an der y/a/n-Rückfrage einer dauerhaften Freigabe kam beim Modell
  als gescheiterter Tool-Aufruf an („Abort“), ohne Zeile `not_confirmed` im Audit-Log. Beides ist jetzt ein
  protokolliertes Nein; `module generate-ai` meldet eine Probe, die sich nicht lesen lässt (ein Ordner, keine
  Berechtigung), oder ein Modul, das sich nicht speichern lässt, statt eines Tracebacks. Regressionstests:
  `tests/test_ditto.py` `TestConfirmations`.
- `2026-10-23 10:01 UTC` · `v3.1.0` **Der Offline-Modus lehnt beim Speichern einen eigenen Server außerhalb dieses Computers und des lokalen Netzes
  ab**: Die KI-Einstellungen (Dialog, Anmeldung, MCP `update_settings`) lehnten im Offline-Modus nur Cloud-Vorlagen
  ab, also wurde ein eigener Server mit öffentlicher Adresse gespeichert und erst abgelehnt, wenn Ditto gefragt
  wurde. `AISettingsChange.problems()` nutzt jetzt die Regel der LLM-Schicht selbst (`preset.is_local(address)`).
  Regressionstests: `tests/test_ai_settings_change.py` und `tests/test_dialogs.py`
  `test_offline_mode_accepts_a_custom_server_only_on_the_local_network`.
- `2026-10-23 08:44 UTC` · `v3.1.0` **Im Offline-Modus nimmt der Hugging-Face-Browser keinen Kontakt mehr zu Hugging Face auf** (Konsolidierungskette
  hf-online): Suche, Lizenzprüfung, Dateiliste und Download gingen bei eingeschaltetem Offline-Modus online, während
  die Aufrufe einer KI abgelehnt wurden. **Tools > Hugging Face Model Browser...** lehnt jetzt vor jeder Anfrage ab,
  bevor ein Worker startet oder nach einem Token gefragt wird, in klaren Worten in deiner Sprache: Der Offline-Modus
  ist an, es wird nichts gesucht, geprüft oder geladen, dann die Worte, die dir jede andere Ablehnung im
  Offline-Modus zeigt: den Offline-Modus ausschalten (Ditto > KI-Einstellungen...) oder ein Modell nehmen, das schon
  auf diesem Computer ist. `ModelManager` lehnt für jeden Aufrufer gleich ab
  (`hf_hub.offline_refusal`, dieselbe Ablehnung, die `HubClient` einer KI gibt; `hf_hub.person_text` gibt einem
  Fenster oder der Kommandozeile die Worte für die Person). **Alte Downloads übernehmen…** funktioniert offline: Eine
  Datei, deren Prüfsumme nur Hugging Face liefern könnte (ein Cache ohne Links), bleibt mit dem Grund „der
  Offline-Modus ist an“ im alten Cache, und Hugging Face wird nicht gefragt; `llm-cli models take-over` verhält sich
  genauso. `download_hf_file` einer KI prüft nach deiner Antwort erneut (Review von Stufe C, Welle 3): Wurde der
  Offline-Modus eingeschaltet, während die Frage offen war, lehnt der Download mit derselben Ablehnung ab, bevor etwas
  reserviert oder angefragt wird. Regressionstests: `tests/test_hf_online.py` `TestOfflineMode`,
  `TestTheBrowserWindowOffline`, `tests/test_hf_tools.py`
  `test_offline_mode_switched_on_while_the_person_is_asked_refuses_before_any_request`.
- `2026-10-22 23:41 UTC` · `v3.1.0` **Ein Modell aus dem alten Download-Cache von Hugging Face funktioniert wieder im Build** (A6, „bleiben nutzbar“):
  Der Hugging-Face-Browser der GUI speicherte bisher in den eigenen Cache von huggingface_hub im Modellordner, wo eine
  Datei ein Link auf einen Blob ist, der nach seiner Prüfsumme heißt. Ein Build einer solchen GGUF-Datei band sie
  unter diesem Prüfsummen-Namen ein, sodass der Build keine `.gguf`-Datei mehr sah (`config_module.sh` erkennt eine
  GGUF-Eingabe an ihrer Endung) und sie umzuwandeln versuchte; ein Modellordner aus dem Cache, im Builder über seinen
  Pfad gewählt, wurde als Ganzes eingebunden, und seine Links auf die Blobs außerhalb lösten sich im Container nicht
  auf. Ein Link auf einen Cache-Blob (eine Datei, die nach ihrer Prüfsumme heißt) behält jetzt im Build den Namen
  seines Links (`tools/local_files.py` `mount_plan` und der lokale Pfad des Builders), und ein eigener Ordner, dessen
  Links auf Cache-Blobs führen, wird Datei für Datei eingebunden, wie es die Referenz eines KI-Aufrufers schon wurde
  (`file_binds`, `linked_folder_binds`). Jeder andere Link und ein Ordner mit einem anderen Link (oder einem, den
  das Einbinden ablehnt: kaputt, auf einen Ordner, ein zweiter Name für eine Datei) werden genau wie bisher
  eingebunden: Der eigene Name eines Links würde den Modellnamen des Builds ändern, und ein Link aus einem eigenen
  Ordner hinaus wird nie in den Container verfolgt. Regressionstests: `tests/test_hf_gui_download.py`
  `TestTheOldCacheIsUsableForABuild`.
- `2026-10-22 13:58 UTC` · `v3.1.0` **Ein Problem auf diesem Computer heißt nicht mehr „das Board antwortet nicht“**: Jeder Kontakt mit einem Board
  zählte einen Fehler, der keiner der vier Grundcodes war, als `device_host_down`. Eine volle oder schreibgeschützte
  Festplatte oder fehlende Rechte an den eigenen Dateien des Frameworks (sein SSH-Schlüssel, known_hosts) sagten der
  Person deshalb, sie solle das Board einschalten, das Deployment wartete umsonst, und das Board wurde für Mojo als
  nicht erreichbar vermerkt. Ein solcher Fehler hat jetzt einen eigenen Grund, `local_problem` („Etwas auf diesem
  Computer hat die Verbindung verhindert, nicht das Board“), mit dem nächsten Schritt auf Deutsch und Englisch
  (Speicherplatz freigeben, den Statusordner und die Sicherheitsprogramme dieses Computers prüfen), dem nächsten
  Schritt für die KI und Mojos Prüfung der Installation als Schritt aus dem Katalog (`orchestrator/remote/reasons.py`
  `is_local`, `LOCAL_PROBLEM`, `CODES`). Er wird nie beim Board vermerkt. Der Grund des Deployments nennt die Datei
  ohne ihren Ordner, und einen Home-Ordner oder einen Ordner mit dem Kontonamen dieses Computers nur nach seiner Art,
  denn dieser Name ist der Name eines Kontos und der Grund erreicht eine KI (die Namen des Kontos sind USER, USERNAME
  und der Name jedes Home-Ordners, den `orchestrator/security/paths.py` `home_folders` kennt, auch USERPROFILE); die
  CLI zeigt zusätzlich den Fehler selbst. Er ist keine Sperre der Delegationsregeln, deshalb
  veraltet keine Delegation.
- `2026-10-22 13:44 UTC` · `v3.1.0` **Ein Deployment klappt auch auf einem Board, dessen Konto eine andere Login-Shell nutzt**: sshd gibt jeden Befehl
  an die Login-Shell des Kontos auf dem Board. Die Befehle des Deployments (der private Ordner, die Hash-Prüfungen, der
  Start der Installation, die auf dem Board selbständig läuft, und das Abfragen ihres Endes) und die Installation des
  Framework-Schlüssels gingen so dorthin, wie sie waren; bei einem Konto mit fish, csh oder einer anderen Shell, die
  nicht POSIX ist, bedeuteten ihre `&&`, `||`, `2>/dev/null` und `$?` etwas anderes oder nichts. Jeder davon kommt jetzt
  als ein `sh -c '...'` auf dem Board an (`orchestrator/remote/transport.py` `sh_command`, die Form, die die
  Geräte-Laufzeit und die Board-Prüfung schon nutzten), sodass das sh des Boards das Skript liest, egal welche
  Login-Shell das Konto hat.
- `2026-10-22 17:32 UTC` · `v3.1.0` **Die `known_hosts` des Frameworks wird wie jede andere private Datei geschrieben**: Das Vertrauen in den
  Host-Schlüssel eines Boards (und die Änderung von Adresse oder Schlüssel eines Boards) schrieb die Datei über eine
  temporäre Datei, die liegen blieb, wenn das Schreiben scheiterte (zum Beispiel bei voller Platte), und unter Windows
  scheiterte das Vertrauen, wenn ein anderes Programm die Datei gerade offen hatte. Die temporäre Datei verschwindet
  jetzt wieder, und das Ersetzen ist das aus `orchestrator/utils/atomic.py`, das es unter Windows kurz erneut versucht
  (`orchestrator/utils/ssh_trust.py` `save_host_keys`).
- `2026-10-17 15:50 UTC` · `v3.1.0` **Ein Deployment wartet weiter, während der SSH-Server des Boards neu startet**: Nach einem Netzabbruch wartet das
  Deployment auf das Board (N5). Antwortete das Board wieder, während sein SSH-Server noch startete, öffnete sich die
  Verbindung und brach wieder ab (ein Reset, ein Abbruch, eine unterbrochene Pipe oder EOF beim Schlüsselaustausch);
  keiner dieser Fälle hatte einen Grundcode, deshalb gab das Deployment sofort auf, statt weiter zu warten. Während es
  wartet, heißt ein solcher Abbruch jetzt „noch nicht zurück“, und das Warten geht weiter
  (`orchestrator/remote/reasons.py`, `reach_code(..., while_waiting=True)`). Der erste Kontakt des Deployments nutzt
  außerdem die Regel aller anderen Wege: Ein Verbindungsfehler, der keiner der vier Codes ist, heißt, dass das Board
  nicht antwortet (`device_host_down`, für Mojo festgehalten), statt eines leeren Codes.
- `2026-10-17 15:47 UTC` · `v3.1.0` **Die beim ersten Start gewählte Sprache gilt sofort**: Der Dialog beim ersten Start lief mit englischen Texten des
  Fensters, und die Wahl Deutsch ließ sie bis zum nächsten Start englisch (auch Qts eigene Schaltflächen). Das Fenster
  wechselt jetzt in die gewählte Sprache, bevor es sich öffnet (`orchestrator/gui/app.py`).
- `2026-10-22 13:47 UTC` · `v3.1.0` **Dependabot schlägt für die GPU-Vorlage kein anderes Ubuntu-Release mehr vor**:
  `targets/_template/Dockerfile.gpu` baut auf dem Ubuntu-Release auf, auf das die CUDA-Redist-Archive und der
  Katalog der Build-Basen festgelegt sind (Entscheidung D6), deshalb brach ein Sprung auf 25.10 die Tests.
  `.github/dependabot.yml` ignoriert Wechsel des Ubuntu-Releases (major und minor); ein Test hält die Regel fest.
- `2026-10-22 13:45 UTC` · `v3.1.0` **Die nächtliche Retrieval-Evaluation läuft wieder**: Der Workflow `.github/workflows/retrieval-eval.yml` startete
  das Framework auf einem GitHub-Runner, der keinen System-Keyring hat, ohne anzugeben, wie der Schlüsseltresor
  gehalten wird; deshalb verweigerte das Framework jede Nacht den Start (Exit-Code 5). Der Job setzt jetzt
  `LLM_SECRET_STORAGE=ephemeral` (nur im Arbeitsspeicher; die Evaluation braucht keine Zugangsdaten), und ein Test
  schlägt fehl, wenn ein Workflow-Schritt das Framework ohne diese Angabe startet.
- `2026-10-17 01:49 UTC` · `v3.1.0` **Auf ein Board, dessen Home-Ordner einen langen Pfad hat, lässt sich deployen**: Die Geräte-Laufzeit lehnte einen
  Home-Ordner des Board-Benutzers mit mehr als 200 Zeichen ab (und dessen Staging-Ordner sowie Modelle darunter ab
  400), deshalb brach ein Home auf einem tief liegenden Einhängepunkt das Deployment mit „not a plain absolute path“
  ab. Die Zeichen werden wie bisher geprüft; die Länge ist jetzt nur noch eine Plausibilitätsgrenze weit unter der
  Grenze des Systems (1024 Zeichen für einen Ordner, 1536 für eine Datei darin, an einer Stelle in
  `runtime/device/launcher.py`). Die Gerätetests laufen auch unter einem langen temporären Ordner (wie auf dem
  Windows-Runner).
- `2026-10-17 01:49 UTC` · `v3.1.0` **Ein beschädigter Speicher der festgehaltenen Autorenschlüssel wird einmal kopiert, nicht zweimal**: Eine
  Installation liest den Speicher zweimal (für ihre Zusammenfassung, dann zum Festhalten des Schlüssels), und die
  zweite Kopie derselben Beschädigung entstand noch einmal, wenn dieses Lesen in die nächste Sekunde fiel, weil die
  Kopie nur nach der Uhrzeit benannt war. Eine gleiche Kopie wird jetzt einmal aufbewahrt, und eine andere
  Beschädigung in derselben Sekunde bekommt einen eigenen Namen, statt eine aufbewahrte Kopie zu ersetzen.
- `2026-10-16 21:52 UTC` · `v3.1.0` **Das Widerrufen eines MCP-Tokens in der GUI entfernt auch seine dauerhaften Freigaben, und der neue eigene
  Abschnitt eines Aufrufers behält die Tools, die nur im Framework gefragt werden**: Widerrufen in der GUI löschte das
  Token, ließ aber seine dauerhaften Freigaben (die von `mcp:NAME`) in der Berechtigungsdatei stehen, aufgelistet, bis
  man sie einzeln widerrief (sie galten nicht mehr); das Token, seine Berechtigungen und seine dauerhaften Freigaben
  gehen jetzt in einer Kernfunktion, die sich GUI und `llm-cli mcp token revoke` teilen. `llm-cli tools permissions
  --caller ditto|mcp` legte den neuen Abschnitt eines Aufrufers ohne die gemeinsame Liste der Tools an, deren Fragen
  dir nur im Framework gestellt werden, sodass diese Fragen für diesen Aufrufer wieder im eigenen Dialog des
  KI-Clients landen konnten; der neue Abschnitt beginnt jetzt auch mit dieser Liste, wie bei `--confirm-in-framework`.
- `2026-10-16 23:31 UTC` · `v3.1.0` **Die Liste der Tools, die nur im Framework gefragt werden, geht nicht mehr durch einen zweiten Aufruf, eine Kopie
  oder die ersten eigenen Berechtigungen eines Tokens verloren**: `llm-cli tools permissions --caller ditto|mcp` für
  einen Aufrufer, der schon eigene Berechtigungen hatte, baute dessen Abschnitt ohne diese Liste neu; ein Token, das
  als Kopie der Berechtigungen Dittos oder der lokalen MCP-Clients entstand (`llm-cli mcp token add --policy-from`
  oder Hinzufügen... in der GUI), bekam keine; und ein neues Token, das der gemeinsamen Liste folgt, verlor sie bei
  seinem ersten `tools permissions --token NAME` (oder Berechtigungen... in der GUI), das mit einer leeren Liste
  begann. Jedes Mal konnten die Fragen zu diesen Tools wieder im eigenen Dialog des KI-Clients landen. Die
  Berechtigungen, die für einen Aufrufer gezeigt und kopiert werden, tragen jetzt die Liste, die für ihn gilt
  (`ToolRegistry.policy`).
- `2026-10-16 23:47 UTC` · `v3.1.0` **Die Token-Liste spricht die Sprache des Fensters, und „Server starten“ sagt, warum es nicht geht**: der Abschnitt
  „MCP-Tokens (eines je Client)“ in Security > Verbindungen zu KI-Apps (MCP)... und in Tools > Tool Permissions (Ditto
  / MCP)... war nur englisch (Überschrift, Hinweis, Spalten, Schaltflächen, die Fragen beim Hinzufügen und Rotieren);
  er ist jetzt englisch und deutsch, und Rotieren sowie die Frage zu einem verknüpften Token kommen als reiner Text mit
  „Nein“ als Vorwahl. Ein Installationspfad, den PYTHONPATH nicht aufnehmen kann, ließ „Server starten“ ohne jede
  Meldung scheitern; jetzt sagt das Fenster den Grund, und nichts wird gestartet.
- `2026-10-16 22:46 UTC` · `v3.1.0` **Community Hub und Speicher der Wissensbasis: Installation im Hintergrund, die Frage vor dem Pull Request, ein
  Qdrant-Server** (Prüfung von W1'): Ein Paket zu installieren (Install, Import file...) schob es nach deinem „Ja“
  im GUI-Thread an seinen Platz, was bei einem Wissenspaket einen Snapshot der Wissensbasis und den Import jeder Seite
  bei eingefrorenem Fenster bedeutete; das läuft jetzt im Hintergrund, und die Statuszeile nennt den zuvor
  angelegten Snapshot, wie `llm-cli zoo install`. **Open pull request** im Export-Fenster übergab das Paket sofort an
  einen öffentlichen Pull Request; es stellt jetzt zuerst die Frage von `llm-cli zoo export --pr` („Dieses Paket beim
  öffentlichen Community-Repository einreichen?“, „Nein“ ist die Vorgabe). Mit einem eingestellten Qdrant-Server
  (`qdrant_url`) nannten `llm-cli knowledge storage` und **Tools > Knowledge Snapshots...** den lokalen Speicher und
  boten an, ihn umzuwandeln, was den Server öffnete und nichts umwandelte; beide nennen jetzt den Server, und die
  Umwandlung wird abgelehnt, solange er eingestellt ist. Eine in **Import file...** oder im Export-Fenster eingegebene
  Passphrase bleibt nach Abbrechen oder Schließen nicht mehr im verborgenen Fenster.
- `2026-10-16 01:03 UTC` · `v3.1.0` **Ein Build ersetzt keinen früheren Build mit demselben Namen mehr**: in 3.0.0 verschob ein abgeschlossener Build
  seine Dateien in den Ordner `<Target>/<Modell>/<Quantisierung>` und ersetzte dort die Dateien eines früheren Builds
  (zum Beispiel eines für ein anderes Board), so dass ein fertiges Golden-Artefakt ohne Frage verloren ging. Ein
  späterer Build kommt jetzt daneben (`Q4_K_M-2`, mit eigenem ZIP); der frühere Build bleibt ganz.
- `2026-10-15 17:14 UTC` · `v3.1.0` **Das „Docker-Aufräumen“ der Selbstheilung löscht nichts mehr** (veröffentlicht in 3.0.0): Wer den
  Vorschlag für eine volle Docker-Platte freigab (`docker_prune`, im GUI-Dialog, an der CLI-Abfrage oder über
  `resolve_healing`), ließ die verwaisten Images des Frameworks löschen, ohne dass sie gezeigt wurden, und den ganzen
  Build-Cache des Docker-Daemons leeren, auch den anderer Projekte. Jetzt ist es ein manueller Schritt: Der Vorschlag
  verweist auf die Liste der Build-Images des Frameworks (**Free Docker space...** im Dialog, **Tools > Framework Build
  Images...**, `llm-cli doctor --fix --tier 2`), die nur die Images löscht, die du anhakst und bestätigst, und eine
  Freigabe wird abgelehnt, bevor etwas gefragt wird. Kein Code des Frameworks
  leert den Docker-Build-Cache mehr.
- `2026-10-12 18:37 UTC` · `v3.1.0` **`llm-cli doctor --fix --tier 2` löscht nicht mehr ohne Liste** (veröffentlicht in 3.0.0): es leerte den
  ganzen Build-Cache des Docker-Daemons, auch den anderer Projekte, und löschte die verwaisten Images des Frameworks,
  ohne sie zu zeigen. Der Build-Cache wird nicht mehr angerührt (er lässt sich nicht auf das Framework beschränken).
  Stufe 2 listet jetzt jedes Build-Image des Frameworks (ohne Namen, benannt `llm-framework/<Target>:last-build`,
  Builder der Laufzeit), jedes mit Namen, Image-ID, Größe und was es ist, nichts ausgewählt, und löscht genau die
  ausgewählten, per Image-ID oder Name und ohne Prune, erst nach deinem Ja im Terminal (die Vorgabe ist Nein).
  Ohne Terminal und mit `--json` listet es sie nur; das Löschen wird zuerst auditiert und abgelehnt, wenn sich die
  Liste inzwischen geändert hat, und ein Image, das inzwischen einen Namen bekommen hat (ein Build eines anderen
  Framework-Programms), bleibt erhalten. Kein Tool, keine Ressource und kein Prompt erreicht es, eine KI-App oder
  Ditto kann es also weder ausführen noch unter einer Vollmacht bekommen. Die Befunde zum Speicherplatz sagen, was
  Stufe 2 listet, statt ein Aufräumen zu versprechen.
- `2026-10-12 10:42 UTC` · `v3.1.0` **Eine Reparatur wird genannt, wie auch immer der Aufruf endet** (Befund eines echten Laufs mit Claude Code 2.1.296
  über stdio, Protokoll 2026-07-28): ein erklärter Alias, den der Aufruf benutzte (`quant` gelesen als
  `quantization`), wurde im Audit-Log festgehalten, aber ein Aufruf, der vor oder statt der Frage abgelehnt wurde (zu
  wenig Speicherplatz laut Vorabprüfung, ein Limit, ein ungültiger Wert, eine verweigerte Berechtigung, ein „Nein“,
  eine Frage, die niemand rechtzeitig beantwortete, die Wiederholungssperre), sagte dem Client nichts davon, sodass
  das Modell den richtigen Argumentnamen nie lernte. Jede Ablehnung und jeder Fehler nach einer Reparatur trägt jetzt
  dieselben Hinweise wie ein erfolgreiches Ergebnis: am Ende des Textes („Notes: ...“) und über MCP im strukturierten
  Fehler (`{"error": {"code", "field", "notes"}}`), und auf Dittos Weg im Prozess. Eine
  Ablehnung durch den Normalisierer nach einem Alias (ein ungültiger Wert, ein unbekanntes Argument daneben) hält den
  Alias ebenfalls im Audit-Log fest. Ein registerweiter Test schickt jedes Tool mit erklärten Aliasen durch jede Art
  von Ablehnung auf beiden Wegen. Die Reparatur, die die Vorabprüfung eines Tools macht (`download_hf_file` mit
  einem Dateinamen in anderer Groß- und Kleinschreibung), ist eine Reparatur wie die anderen: über MCP ging ihr
  Hinweis sogar in einem erfolgreichen Ergebnis verloren (die Vorabprüfung läuft vor der Frage mit einem eigenen
  Kontext), eine Ablehnung danach (zu wenig Speicherplatz) nannte sie nie, und das Audit-Log hielt sie nicht fest;
  jetzt wird sie im Ergebnis und in jeder Ablehnung danach auf jedem Weg genannt und nur mit Art und Feld
  festgehalten. Der Job einer wartenden Freigabe, der abgelehnt oder verweigert endet, nennt die Reparaturen des
  Aufrufs in `get_job_status` (`error.notes`), wie es die Hinweise seines Ergebnisses tun.
- `2026-10-12 09:16 UTC` · `v3.1.0` **Die größere Speicherreserve eines Dauerauftrags wird unter der Sperre des Reservierungsbuchs geprüft** für
  `start_build`, `start_recipe_build`, `download_hf_file` und `add_pack_from_index`: die Reservierung wird mit der
  Reserve von 20 GiB / 10 % im Reservierungsbuch genommen, das alle Framework-Prozesse teilen, so dass eine
  Reservierung, die ein anderer Prozess zwischen Frage und Start genommen hat, mitzählt (vorher nur eine Momentaufnahme
  zur Zeit der Frage). `add_pack_from_index` nimmt jetzt überhaupt eine Reservierung und zählt die Reservierungen
  anderer Aufrufe schon vor der Frage.
- `2026-10-12 09:39 UTC` · `v3.1.0` **Die Build-Frage nennt jedes Basis-Image des Targets**: vorher zeigte ein Build auf einem nicht mitgelieferten
  Target nur das erste `FROM` seines obersten Dockerfiles, so dass ein Hersteller-Image einer späteren Stufe
  (`COPY --from`, `RUN --mount=...,from=`) oder eines anderen Dockerfiles nie gezeigt, von einem bestätigten Build
  aber für den Build-Dauerauftrag als bestätigt vermerkt wurde. Jetzt wird jedes Image jedes Dockerfiles einzeln
  gezeigt (Registry, Digest, offiziell oder nicht), auch bei einem mitgelieferten Target, das ein Image außerhalb
  der Docker Official Images zieht.
- `2026-10-12 09:16 UTC` · `v3.1.0` **GitHub-CLI und git der Pull-Request-Übergabe lesen nie stdin** (`stdin=DEVNULL`, G25): über stdio ist stdin
  des MCP-Servers der Protokollstrom.
- `2026-10-12 09:20 UTC` · `v3.1.0` **Der KI-Import des Modul-Assistenten und die Modelllisten der KI-Einstellungen geben ihre Ergebnisse über das eine
  Worker-Relay an die GUI**: Der Assistent sendet nicht mehr aus einem einfachen Thread über ein selbst erzeugtes
  `WizardSignals`-Objekt ohne Eltern (ein geschlossener Assistent konnte es mitnehmen), und das eigene Relay der
  KI-Einstellungen ist in `WorkerRelay` aufgegangen.
- `2026-10-12 09:20 UTC` · `v3.1.0` **Stopp-Texte von Deep Ingest** (Schaltfläche, Tooltip und die Meldung `crawl.stopping` auf Englisch und Deutsch)
  sagen, dass Stoppen auch eine Seite verwirft, die noch ankommt, statt „nach der aktuellen Seite“.
- `2026-10-12 09:20 UTC` · `v3.1.0` **Ein beschädigtes `authors.json` verliert die beim ersten Kontakt festgehaltenen Autorenschlüssel nicht mehr**:
  Es bleibt als `authors.json.bad` erhalten, die Zusammenfassung der Installation warnt, dass der Schlüssel nicht
  verglichen werden konnte, und kein Schlüssel wird festgehalten (die Datei wird nie überschrieben), bis sie
  repariert oder entfernt ist.
- `2026-10-12 07:15 UTC` · `v3.1.0` **Per Digest festgelegte Images in einem Deployment-Paket starten auf einem Board ohne Netz**: Ein über seinen
  Digest gezogenes Image hat kein Tag, wurde deshalb ohne Namen gespeichert, kam nach `docker load` als `<none>`
  zurück, und `deploy.sh` konnte es ohne Registry nicht über seine Digest-Referenz starten. Es wird jetzt unter
  `<Repository>:lcf-<12 Hex-Zeichen des Digests>` eingepackt und unter diesem Namen gestartet (ein hier gebautes Image
  behält sein eigenes Tag), und `deploy.sh` startet jedes eingepackte Image mit `--pull never`, sodass ein Board, auf
  dem ein Image fehlt, abbricht, statt eines aus einer Registry zu ziehen.
- `2026-10-12 03:49 UTC` · `v3.1.0` **Hugging-Face-Abfragen verbergen keine Fehler mehr**: Der Modellmanager hinter dem Hugging-Face-Browser der GUI
  lieferte ein leeres Suchergebnis, eine leere Dateiliste oder eine „nicht einschränkende“ Lizenz, wenn Hugging Face
  nicht erreichbar war; jetzt meldet er den Fehler. Eine Lizenz gilt nur auf einer festen Positivliste als
  freizügig: `other`, eigene, listenförmige und unbekannte Lizenzen werden als unbekannt gezeigt, und der Browser
  fragt vor dem Download eines solchen Modells nach. Eine Datei, die der Browser herunterlädt, kommt aus dem Commit,
  den er zuerst ermittelt hat, nicht aus einem Branch, der sich inzwischen bewegen kann.
- `2026-10-11 23:38 UTC` · `v3.1.0` Rückfragen des 2026-07-28-Protokolls werden je Aufrufer und Sitzung geführt (die Antwort eines Clients schließt die
  gleiche Rückfrage eines anderen Clients nicht mehr), eine unbeantwortete wird von einem Timer als `unanswered`
  festgehalten, auch wenn keine weitere Anfrage kommt, und die beim Ende einer Sitzung noch offenen als
  `client_disconnected`; die Berechtigungsprüfung eines Long-Polls liest die Berechtigungsdatei nicht mehr in der
  Ereignisschleife des Servers; jede Ablehnung mit dem Grund `failed` nennt jetzt einen nächsten Schritt, und die
  Eingabe-Ablehnungen des Build-Service tragen ihren eigenen Grundcode; eine MCP-Bestätigung, die scheiterte oder
  nicht rechtzeitig beantwortet wurde, wird mit einem Grundcode festgehalten (`failed`, `needs_person`), und ihre
  Ablehnung nennt einen nächsten Schritt.
- `2026-10-12 00:42 UTC` · `v3.1.0` Zweistufige Bestätigung, auf beiden Wegen gleich: Eine MCP-Rückfrage, die für ein Formular zu lang ist, wird mit
  dem Grund `limit_reached` und der Antwort `unavailable` festgehalten und nennt einen nächsten Schritt, wie in
  Dittos Fenstern; eine Rückfrage, die ein nachgeschlagener Fakt nötig gemacht hat, wird mit der Entscheidung `ask`
  festgehalten (bisher `allow`); `resolve_healing` entscheidet nichts ohne die Fakten seiner Rückfrage, und die erste
  Zeile seiner Rückfrage nennt den Build, nicht nur seine ID; ein lokales Modell oder Dataset, das eine KI benannt hat
  und das vor dem Build verschwunden ist, wird in der Ablehnung bei seinem Label genannt, nie bei seinem echten Pfad.
- `2026-10-12 00:54 UTC` · `v3.1.0` Grenzen, auf beiden Wegen gleich: Dittos vorzeitiges Aufhören sieht, um welches Feld es bei einem Eingabefehler
  geht (die Registry ließ es weg, sodass ein Modell, das ein Feld nach dem anderen behob, gestoppt und sein richtiger
  Aufruf nicht ausgeführt wurde); eine Ablehnung der Rückfrage-Grenzen (nach einem Nein, ein pausiertes Tool, zu
  viele Rückfragen) ist auch auf Dittos Weg kein gescheiterter Aufruf (dort wurde daraus "Stop retrying", während ein
  MCP-Client die einfache Ablehnung bekam); ein verweigerter Start, etwa wegen einer vollen Warteschlange, verbraucht
  keinen der 20 Builds am Tag mehr; nach dem Stopp-Hinweis bekommt ein Modell, das weiter Tools aufruft, höchstens
  zwei weitere Runden statt des restlichen Budgets.
- `2026-10-11 23:52 UTC` · `v3.1.0` Modul-Assistent: Ein Basis-Image, das Ditto vorgeschlagen hatte, wurde durch `debian:bookworm-slim` oder
  `ubuntu:22.04` ersetzt, wenn sein Name nur „debian“ oder „ubuntu“ enthielt (zum Beispiel ein Hersteller-Image auf
  `nvcr.io`), sodass ein anderes Image als das vorgeschlagene gebaut worden wäre. Das vorgeschlagene Image bleibt jetzt
  unverändert und wird mit seiner Registry gezeigt, und die Meldungen mit dem Text der KI (auch Dittos Fehler und
  Absagen) erscheinen als reiner Text statt als Rich Text.
- `2026-10-11 23:38 UTC` · `v3.1.0` MCP-Server: Auf Protokoll 2026-07-28 kündigte er Änderungsmeldungen für Tools, Prompts und Ressourcen sowie
  Ressourcen-Abonnements an, schickte aber nie eine. Jetzt kündigt er sie nur zusammen mit den Ereignissen an, die er
  veröffentlicht, und ohne Ereignisse wird er mit abgeschalteten Abonnements gebaut.
- `2026-10-11 19:07 UTC` · `v3.1.0` MCP-Server: Ein Client, der die Verbindung trennt, lässt seine Builds nicht mehr ohne jemanden laufen, der
  aufräumt. Die Builds und Jobs, die seine Sitzung gestartet hat, werden abgebrochen, jeweils mit einem Audit-Eintrag
  („client disconnected“), der Server wartet bis zu 30 Sekunden, bis ihre Container gestoppt sind, und
  `llm-cli mcp serve` fährt danach das Framework herunter. Ein SIGTERM des Clients (so beenden Clients einen
  stdio-Server, der nach dem Schließen seiner Eingabe nicht endet) beendet den Prozess nicht mehr vor diesem
  Aufräumen.
- `2026-10-11 02:01 UTC` · `v3.1.0` Secrets-Speicher: Ein Speicher einer früheren Version, der sich nicht entschlüsseln lässt, wird von
  `llm-cli doctor` gemeldet, statt unlesbar in den Speicher im Benutzerordner übernommen zu werden.
- `2026-10-11 01:34 UTC` · `v3.1.0` Lesen oder Speichern eines Geheimnisses scheitert nicht mehr in einem Container, dessen Benutzer keinen Namen hat
  (keine Variable `USER` und kein Eintrag in passwd).
- `2026-10-11 01:34 UTC` · `v3.1.0` Unter Windows scheitert das Speichern eines Geheimnisses nicht mehr, wenn ein anderer Prozess oder ein
  Virenscanner den Speicher kurz geöffnet hat.
- `2026-10-16 05:55 UTC` · `v3.1.0` Unter Windows landet der Build eines lokalen Modells wieder im Ausgabeordner (veröffentlicht in 3.0.0): Der
  Build-Ordner hieß nach dem Teil des Modells hinter dem letzten `/`, und das ist bei einem Windows-Pfad wie
  `C:\models\my-model` der ganze Pfad, also ging der Build in den Ordner des Modells selbst
  (`C:\models\my-model\<quantization>`), und keine Liste fand ihn. Der Ordner heißt jetzt auf jedem System nach
  dem letzten Teil an `/` oder `\`.
- `2026-10-11 01:44 UTC` · `v3.1.0` `llm-cli secrets set` sagt, wohin das Geheimnis ging (in den verschlüsselten Tresor oder mit `ephemeral` nur in
  den Arbeitsspeicher), statt immer „Keyring“. Auch die GUI nennt den verschlüsselten Tresor für Zugangsdaten (der
  Dialog für Geheimnisse, das Feld für den API-Schlüssel und seine Fehlermeldung in den KI-Einstellungen, das
  Kontrollkästchen für das Token im Hugging-Face-Browser).
- `2026-10-11 01:30 UTC` · `v3.1.0` Die CLI und die CLI-Anleitungen raten nicht mehr dazu, das GitHub-Token auf der Kommandozeile zu übergeben, wo
  der Shell-Verlauf es behält (diese Form funktionierte auch nicht). `llm-cli secrets set <name>` fragt den Wert
  verdeckt ab.
- `2026-10-11 14:39 UTC` · `v3.1.0` Der Deep-Ingest-Dialog öffnet sich mit den Einstellungen `crawler_max_depth`, `crawler_download_pdfs` und
  `crawler_rate_limit` (Tiefe 0 und Pausen unter einer Sekunde möglich, größere Werte bleiben); vorher setzten
  sich seine festen Werte (2, PDFs an, 1 s) immer über sie hinweg.
- `2026-10-11 13:50 UTC` · `v3.1.0` `llm-cli --help` und die Beschreibung der CLI nannten Version 2.4.0; jede Versionsangabe kommt jetzt aus der
  Paketversion.
- `2026-10-11 13:50 UTC` · `v3.1.0` `llm-cli build status` listet Builds, die die GUI, der MCP-Server oder ein anderer CLI-Aufruf gestartet hat: Jede
  Build-Engine schreibt je Build einen Eintrag nach `<cache_dir>/build_records/` (Status, Stufe, Fortschritt, der
  Fehler geschwärzt), und ein Build, dessen Programm endete, bevor er fertig war, erscheint als unterbrochen. Der
  Befehl braucht weder den Tresor für Zugangsdaten noch Docker; `--all` listet jeden aufbewahrten Build statt der
  20 neuesten. Unter Linux und macOS sind die Einträge nur für den Benutzer lesbar, der gebaut hat (Ordner 0700,
  Dateien 0600). Ein Eintrag nennt das Ergebnis des Builds, bevor sein Build-Platz frei wird: Wer sieht, dass der
  Build zu Ende ist, liest dort das Ergebnis, nie die Stufe davor.
- `2026-10-11 13:50 UTC` · `v3.1.0` Strg+C in `llm-cli build start` bricht den Build über den Build-Service ab: Sein Container wird gestoppt, die CLI
  wartet, bis der Build angehalten hat (auch wenn er gerade noch an die Build-Engine übergeben wurde), sagt das
  und endet mit Exit-Code 130. Vorher liefen Build und Container weiter.
- `2026-10-11 13:50 UTC` · `v3.1.0` `llm-cli scan --output DATEI` erreicht die Hardware-Probe (`hardware_probe.sh --output`,
  `hardware_probe.ps1 -OutputFile`), die immer `target_hardware_config.txt` in den aktuellen Ordner schrieb. Unter
  Windows ohne Administratorrechte wartet die CLI auf den Neustart der Probe mit erhöhten Rechten, statt sofort zu
  melden, dass keine Datei geschrieben wurde.
- `2026-10-11 13:50 UTC` · `v3.1.0` `llm-cli module create` schreibt in den eingestellten Targets-Ordner (`targets_dir`, relativ zur Installation)
  statt nach `targets/` im aktuellen Ordner; seine nächsten Schritte nennen `modules/build.sh`, das Skript, das
  Builds ausführen, statt der Altlast `config_module.sh`.
- `2026-10-11 13:50 UTC` · `v3.1.0` `llm-cli config show` gibt die wirksamen Einstellungen aus (`config.yml`, eine Datei aus `-c`, Variablen
  `LLM_FRAMEWORK_*`, Vorgaben), jeweils mit ihrer Herkunft und mit geschwärzten Zugangsdaten, statt der
  eingebauten Vorgaben der CLI.
- `2026-10-11 13:50 UTC` · `v3.1.0` `llm-cli config repos --add` speichert den Eintrag `{url: ...}`, den die Build-Engine als `<NAME>_REPO_OVERRIDE`
  weiterreicht; reine URLs aus früheren Versionen werden ebenfalls weitergereicht. Der Name kommt aus dem ganzen
  Eintragsnamen (`llama.cpp` und `llama_cpp` ergeben beide `LLAMA_CPP_REPO_OVERRIDE`, den Namen, den die
  Target-Skripte lesen; `llama.cpp` ergab `CPP_REPO_OVERRIDE`). `--add` und `--remove` enden mit Exit-Code 1,
  wenn sich die `config.yml` nicht speichern lässt, statt Erfolg zu melden; `--add` lehnt einen Namen ohne
  ASCII-Buchstaben und Ziffern ab (Exit-Code 2).
- `2026-10-11 16:38 UTC` · `v3.1.0` Eine mit `-c` angegebene Einstellungsdatei, die sich nicht lesen lässt, verwirft nicht mehr auch die Variablen
  `LLM_FRAMEWORK_*`: Sie wird auf stderr genannt und übergangen, und die übrigen Einstellungen gelten.
- `2026-10-11 16:42 UTC` · `v3.1.0` Der Hardware-Scan dieses PCs in der GUI (**Scan / Import...**) schreibt sein Ergebnis nach `<cache_dir>/probes/`
  statt in den Arbeitsordner der GUI, und *Auto-fill from Probe Result* im Modul-Assistenten liest es dort.
- `2026-10-11 23:49 UTC` · `v3.1.0` Der SSH-Scan eines Boards in der GUI (**Scan / Import...**) scheiterte auf Boards, die `/tmp` mit `noexec`
  einhängen: Er kopierte `hardware_probe.sh` dorthin und führte es dort aus. Jetzt schickt er die Probe über den
  SSH-Kanal wie `llm-cli scan --device` (die Python-Probe ab Python 3.8, sonst die Shell-Probe), schreibt nichts auf
  das Board und legt das Profil unter der ID des Boards ab.
- `2026-10-12 00:25 UTC` · `v3.1.0` Das Deployment eines Modellpakets auf ein Board scheiterte, wo `/tmp` mit `noexec` eingehängt ist (das Paket wird
  dort entpackt, und `deploy.sh` wurde von dort ausgeführt), und auf Boards ohne bash (das Skript begann mit
  `#!/bin/bash`). `deploy.sh` ist jetzt ein reines POSIX-`sh`-Skript und wird mit `sh deploy.sh` gestartet.
- `2026-10-11 16:55 UTC` · `v3.1.0` Das Deployment aus der GUI schreibt das Paket in den eingestellten Ausgabeordner (`output_dir`, relativ zur
  Installation) statt nach `output/` im Arbeitsordner.
- `2026-10-11 16:50 UTC` · `v3.1.0` Der Dialog der KI-Einstellungen warnt, wenn sich die Einstellungen nicht in der `config.yml` speichern ließen
  (sie gelten bis zum Programmende); vorher stand das nur im Protokoll.
- `2026-10-11 16:55 UTC` · `v3.1.0` Windows: Der Uninstaller (`scripts/Uninstall-LLM-Cross-Compiler-Framework.bat`) findet die Installation.
  `install.bat` schreibt jetzt die Markierungsdatei mit dem Installationsordner, die der Uninstaller liest, neben
  `install.bat`, wo der Uninstaller sie sucht; vorher schrieb kein Installer sie, und der Uninstaller meldete immer,
  es sei nichts installiert. Meldet PowerShell keinen Skriptpfad (der PowerShell-Teil von `install.bat` läuft über
  `Invoke-Expression`), nimmt `install.bat` den aktuellen Ordner, den sein Batch-Teil auf den eigenen gesetzt hat.
  Das Startskript
  `scripts/start-llm_cross_compiler_framework.bat` funktioniert auch aus `scripts\` (es suchte `orchestrator\main.py`
  und `.venv` dort).
- `2026-10-11 13:50 UTC` · `v3.1.0` `llm-cli targets list` zeigt für jedes Target die ID (den Wert für `--target`), den Namen sowie Boards und
  Formate aus seinen Capabilities statt Platzhaltern; `llm-cli targets validate` prüft den Block `capabilities:`
  gegen das Schema und gibt jeden Fehler aus (Exit-Code 1).
- `2026-10-11 13:50 UTC` · `v3.1.0` `llm-cli deploy package`, `secrets set` und `scan` enden mit Exit-Code 1, wenn sie scheitern (vorher mit 0).
- `2026-10-11 13:50 UTC` · `v3.1.0` Die Hilfe zu `llm-cli doctor --tier` nennt nur Korrekturen, die es gibt (Stufe 1 macht den persönlichen Ordner
  privat; eine Korrektur für Ordner gibt es nicht).
- `2026-10-11 13:50 UTC` · `v3.1.0` Ein Target, dessen `metadata.id` vom Ordnernamen abweicht, lässt sich bauen: CLI, Build-Service, Orchestrator und
  Build-Engine lösen Targets über eine einzige Zuordnung von ID zu Ordner auf (vorher übersprang der Orchestrator
  ein solches Target mit „Nothing to build“), und `-t` nimmt die ID oder den Ordnernamen.
- `2026-10-11 13:50 UTC` · `v3.1.0` Die Einstellung `max_concurrent_builds` legt die Zahl der Build-Slots fest (sie hatte keine Wirkung; die Engine
  nutzte immer 2).
- `2026-10-11 13:31 UTC` · `v3.1.0` Audit-Log: Schrieben mehrere Prozesse (GUI, CLI, MCP-Server) gleichzeitig die ersten Einträge eines neuen Logs,
  konnte das Log als beschädigt gemeldet werden („The audit anchor file was missing when entry 2 was written“).
  Der Anker eines neuen Logs wird jetzt geschrieben, bevor sein erster Eintrag für andere Prozesse sichtbar ist.
- `2026-10-11 13:46 UTC` · `v3.1.0` CLI, GUI und MCP-Server legen nicht mehr bei jedem Start leere Ordner `cache/`, `models/` und `output/` in der
  Installation an, auch nicht, wenn `LLM_FRAMEWORK_CONFIG_DIR` oder `LLM_FRAMEWORK_HOME` woanders hinzeigen; ein
  Build oder ein Download legt die Ordner an, die er nutzt. Die `.gitignore` des Repositorys erfasst `output/`,
  `cache/`, `models/` und `logs/`, damit Build-Ergebnisse und Downloads nicht committet werden können.
- `2026-10-11 13:46 UTC` · `v3.1.0` Die beim ersten Start der GUI gewählte Sprache wird im tatsächlich genutzten Einstellungsordner gespeichert
  (`LLM_FRAMEWORK_CONFIG_DIR`, das `configs/` der Installation, wenn beschreibbar, sonst der Benutzerordner) statt
  immer im `configs/` der Installation.
- `2026-10-11 15:00 UTC` · `v3.1.0` Das Speichern einer Einstellung (zum Beispiel der Sprache beim ersten Start oder der KI-Einstellungen)
  überschreibt eine `config.yml`, die sich nicht lesen lässt (ein YAML-Fehler oder keine Einstellungen der Form
  `schlüssel: wert`), nicht mehr mit den geänderten Werten allein; die Datei bleibt, wie sie ist, und der Fehler
  wird protokolliert.
- `2026-10-11 15:58 UTC` · `v3.1.0` Eine Zahl in `config.yml`, die nicht zu ihrer Einstellung passt (`.inf` für eine ganze Zahl oder `.inf`/`.nan`
  für eine Dezimalzahl), wird mit einer Warnung übergangen, und der Standardwert gilt; vorher brach `.inf` für eine
  ganze Zahl das Lesen der Datei ab, sodass auch jede Einstellung danach übergangen wurde.
- `2026-10-11 13:46 UTC` · `v3.1.0` Windows: Liegt das Framework in `C:\Program Files`, wo normale Benutzer nicht schreiben dürfen, liegen die
  Einstellungen und die Datenordner `output/`, `cache/` und `models/` im Benutzerordner
  (`%USERPROFILE%\.llm-framework`). Die Prüfung auf Schreibrechte verlässt sich nicht mehr auf `os.access`, das
  unter Windows die Ordnerrechte nicht beachtet. Der Installer legt keinen ungenutzten Datenordner im öffentlichen
  Dokumente-Ordner mit Desktop-Verknüpfung mehr an.
- `2026-10-16 05:47 UTC` · `v3.1.0` Windows: Ein Zielmodul aus dem Modul-Assistenten, `llm-cli module create` oder `create_target_module`
  (veröffentlicht in 3.0.0) hatte Windows-Zeilenenden (CRLF) in seinem `modules/build.sh`, seinen anderen Skripten,
  seinen Dockerfiles und seiner `target.yml`, sodass bash im Linux-Build-Container schon an der ersten Zeile abbrach
  (`$'\r': command not found`). Seine Skripte, Dockerfiles und `target.yml` werden jetzt auf jedem Rechner mit LF
  geschrieben. Auch ein Windows-Checkout des Repositorys behält in jeder Textdatei LF (`.gitattributes`: die
  Dockerfiles der Build-Container, Python-Skripte, LICENSE-Dateien und Git-Hooks waren nicht erfasst), außer in den
  nur unter Windows laufenden `.bat`- und `.ps1`-Skripten.
- `2026-10-16 05:47 UTC` · `v3.1.0` Windows: Der Kalibriertext für die Importance-Matrix (veröffentlicht in 3.0.0) wurde mit Windows-Zeilenenden
  geschrieben, sodass `llama-imatrix` sie aus anderem Text berechnete als unter Linux und macOS; er wird jetzt auf
  jedem Rechner mit LF geschrieben.
- `2026-10-11 13:46 UTC` · `v3.1.0` `install.sh` prüft die Verbindung per HTTPS zum Paketindex (`pypi.org` oder `PIP_INDEX_URL`) statt mit einem Ping
  an 8.8.8.8, den viele Netze sperren. Er lädt dazu eine kleine Projektseite statt des ganzen Index, zeigt
  Zugangsdaten in `PIP_INDEX_URL` nicht an und bricht mit einer klaren Meldung ab, wenn er mit `sh` statt bash
  gestartet wird. Er legt keinen ungenutzten Datenordner im Home-Ordner von root mehr an. Ein erneuter Aufruf
  entfernt nur Dateien, die ein früherer Aufruf kopiert hat (aufgeführt in `.lcf-installed-files`) und die das
  Repository nicht mehr ausliefert; vorher löschte sein `rsync --delete` alles in `/opt`, was das Repository nicht
  ausliefert: mit dem Modul-Assistenten oder `llm-cli module create` erstellte Targets, installierte Community-Packs
  sowie Builds, Cache, Modelle und `configs/config.yml`. Lässt sich die Liste nicht erstellen, bricht er ab, bevor
  etwas kopiert oder entfernt wird; ein veralteter Link wird selbst entfernt, nie die Datei, auf die er zeigt; und
  die Kopie von `install.sh` in `/opt` kopiert und entfernt nichts. Aus einem Ordner ohne Versionsverwaltung (ein
  entpacktes Archiv) installiert, überspringt er nur die Ordner `build/` und `dist/` der obersten Ebene, nicht mehr
  jeden Ordner namens `build` (darunter das frameworkeigene `orchestrator/runtime/build/`). Lässt sich die
  Python-Umgebung nicht einrichten (kein Modul `venv`, ein festgelegtes Paket, das der Index nicht anbietet), bricht
  er mit einer Meldung ab; vorher meldete er die Installation mit leerer Umgebung als abgeschlossen.
- `2026-10-12 14:23 UTC` · `v3.1.0` `make build`, `make up`, `make gui`, `make down` und `Docker Setup/docker-compose.yml` funktionieren: Die
  Compose-Datei baute aus einer `orchestrator/Dockerfile`, die es nie gab, und das Makefile rief damit das alte
  `docker-compose` und das fehlende `scripts/setup_linux.sh` auf. Das Makefile nutzt `docker compose` (v2) und den
  Builder; `make setup` und `make test-container` sind weg (sie brauchten die fehlenden Dateien; Tests laufen mit
  `make test`), ebenso die Compose-Dienste mit nicht festgelegten Fremd-Images und dem Docker-Socket (Socket-Proxy,
  ctop, Trivy). `make audit` prüft ein Archiv des Images mit der festgelegten Trivy-Version, ohne den Docker-Socket.
  `make clean` löscht das Datenvolume, `output/` und `cache/` nicht mehr ohne Nachfrage: Es entfernt nur Container,
  die außerhalb des Volumes nichts von dir enthalten, und zeigt, was Daten enthält.
- `2026-10-11 13:46 UTC` · `v3.1.0` Deployment-Pakete übernehmen Benutzerprofile, Sprachvorlagen und Prompts nur aus dem Einstellungsordner, nie aus
  einem Ordner `config/` im Arbeitsverzeichnis.
- `2026-10-11 14:01 UTC` · `v3.1.0` Der Hugging-Face-Modellbrowser lässt sich wieder öffnen: **Tools > Hugging Face Model Browser...** (kein Menü
  führte zu ihm). Seine Lizenzprüfung friert das Fenster nicht mehr ein, und Enter während einer Suche oder ein
  Doppelklick auf ein anderes Modell während eines Downloads bringt die GUI nicht mehr zum Absturz.
- `2026-10-11 14:09 UTC` · `v3.1.0` `scripts/sync_ssot.py` nutzt die echte Datei `configs/detailed_project_sources.yml` (es legte stattdessen eine
  Kopie namens `detailed_project.sources.yml` an) und funktioniert aus jedem Ordner. Es listet die Unterschiede auf
  und ändert mit `--write` nur diese Werte; Kommentare und Layout bleiben (es schrieb die ganze Datei mit
  `yaml.dump` neu).
- `2026-10-11 14:09 UTC` · `v3.1.0` Der Kopfkommentar von `configs/project_sources.yml` sagt, wer die Datei liest (kein Teil des Frameworks im
  Betrieb; die beiden SSOT-Skripte), und ihr veralteter Roadmap-Abschnitt (v2.2 bis v2.4) ist entfernt.
- `2026-10-11 14:17 UTC` · `v3.1.0` Erzeugte Target-Module (Modul-Assistent, `llm-cli module create`, `llm-cli module generate-ai`): Das
  Vorlagen-`build.sh` folgt dem Rockchip-Dispatcher. Es nutzt `convert_hf_to_gguf.py` und `build/bin/llama-quantize`
  von llama.cpp, schreibt die F16-Zwischendatei in den Arbeitsordner statt nach `/tmp` (in der Sandbox ein
  1-GB-tmpfs) und bricht mit einem Fehler ab, statt das Modell unverändert zu kopieren. Sein Paketierschritt kopiert
  keinen Ordner `build/` mehr, den es nicht gibt, was jeden Build eines erzeugten Moduls am Ende scheitern ließ.
- `2026-10-11 14:23 UTC` · `v3.1.0` Secret-Scan mit dem Werkzeug pre-commit: Seine pre-push-Stufe durchsucht die Commits, die gepusht werden
  (`--push`, das den gepushten Commit jetzt aus `PRE_COMMIT_TO_REF` liest), wie `.githooks/pre-push`, statt der
  ganzen Historie. Die Prüfung vor dem Commit (`--staged`) durchsucht auch eine Datei, die einen symbolischen Link
  ersetzt hat, und Dateien, deren Name einen Zeilenumbruch enthält oder wie `0:` beginnt; die übersprang sie vorher.
- `2026-10-11 20:08 UTC` · `v3.1.0` `hardware_probe.ps1` fragte Windows nach den falschen CPU-Merkmalen: Konstante 40 (AVX2) als AVX-512 und 37
  (SSE4.1) als NEON, sodass fast jeder PC AVX-512 und NEON meldete. Jetzt fragt es die dokumentierten Konstanten (AVX
  39, AVX2 40, AVX-512 F 41, BMI2 60; auf ARM NEON 29, Skalarprodukt 43, i8mm 66, FP16 67, SVE 46, SME 70) und schreibt
  `UNKNOWN`, wo Windows es nicht sagen kann. Außerdem weist es der schreibgeschützten Variable `$PID` keinen Wert mehr
  zu, was die Probe abbrach, sobald ein Rockchip-Board per USB angeschlossen war.
- `2026-10-11 20:08 UTC` · `v3.1.0` `hardware_probe.sh` sah weder das ARM-Skalarprodukt noch die FP16-Arithmetik, schrieb das x86-Flag `f16c` auf ARM
  als FP16-Unterstützung, erkannte nur RK3588 und RK3566 und behielt nur die erste GPU; jetzt schreibt es die
  ARM-Merkmale, die Kerncluster, jeden SoC aus dem Device Tree und alle GPUs.
- `2026-10-11 18:30 UTC` · `v3.1.0` **Unbeantwortete, abgelaufene und abgebrochene Bestätigungen werden protokolliert** (MCP-Server): Eine Frage
  während des Aufrufs (klassisches Protokoll) wartet höchstens 5 Minuten und wird dann als `confirmation_timeout`
  festgehalten, eine nie beantwortete Frage des Protokolls 2026-07-28 nach 15 Minuten als `unanswered`, und ein
  Aufruf, den der Client abbricht, auch während seine Frage offen ist, als `cancelled`. Bisher endeten diese ohne
  Audit-Eintrag, und eine Frage konnte unbegrenzt offen bleiben.
- `2026-10-11 18:30 UTC` · `v3.1.0` **Der Abbruch eines Clients erreicht einen laufenden Aufruf sofort** (MCP-Server): Der Aufruf wird als abgebrochen
  festgehalten und der laufende Handler sofort benachrichtigt; was schon läuft, endet, und sein Abschlusseintrag
  folgt. Bisher kam der Abbruch erst an, nachdem der Handler fertig war, und nichts wurde festgehalten.
- `2026-10-11 19:16 UTC` · `v3.1.0` **Unbekannte Argumente werden über MCP nicht mehr weggelassen**: `quant` statt `quantization` baute die
  Standard-Quantisierung des Targets und meldete Erfolg, während Dittos Weg denselben Aufruf ablehnte. Beide Wege
  lassen jetzt denselben Normalisierer über die rohen Argumente laufen, MCP-Clients bekommen die geschlossenen
  Eingabeschemas der Tools (`additionalProperties: false`) statt offener, JSON-Text in einem Listenfeld wird auf
  beiden Wegen angenommen, und unbekannte Tool-Namen werden im Audit-Log festgehalten (bisher auf keinem Weg).
- `2026-10-11 22:15 UTC` · `v3.1.0` **Die Tests berühren den echten Benutzerordner nicht mehr.** Ein Testlauf hatte dort SSH- und Hugging-Face-Dateien
  angelegt (`~/.ssh`, `~/.cache/huggingface`). Bevor irgendetwas das Framework importiert, lenkt `tests/conftest.py`
  jetzt `HOME`, `USERPROFILE`, die `XDG_*`-Ordner, `HF_HOME`, `HF_TOKEN_PATH` und die übrigen Variablen für
  Benutzerordner in einen temporären Ordner um (jeder Test bekommt seinen eigenen), entfernt Zugangsdaten wie
  `HF_TOKEN` und `SSH_AUTH_SOCK` sowie den Sitzungsbus des Desktops aus der Umgebung, gibt jedem Test eine
  Schlüsselbund-Datei in seinem eigenen Benutzerordner statt des Schlüsselbunds des Betriebssystems (Secret Service,
  macOS-Schlüsselbund, Windows-Anmeldeinformationsverwaltung) und lässt den Lauf scheitern, wenn sich die Schlüssel-,
  Token-, Schlüsselbund- oder Framework-Ordner des echten Benutzerordners verändert haben (er vergleicht ihre
  Auflistungen und öffnet nie eine Datei).
- `2026-10-12 01:44 UTC` · `v3.1.0` **Ausstehende Freigaben zeigen die zweiphasige Rückfrage und laufen gebunden an sie.** Ein Aufruf, der im
  Framework auf dich wartet, zeigt dieselbe Rückfrage wie jedes andere Fenster: die Fakten, die das Framework
  nachgeschlagen hat, die sprechenden Namen seiner IDs und wer fragt. Wenn du ihn freigibst, werden die Fakten erneut
  nachgeschlagen; hat sich ein Fakt geändert, von dem die Entscheidung abhängt (etwa ein neuer Upstream-Commit; freier
  Speicher allein zählt nie), wirst du erneut gefragt, sonst läuft der Aufruf gebunden an die Fakten, die du gesehen
  hast. Eine MCP-Rückfrage zwischen 4.000 und 16.000 Zeichen
  wird jetzt zu einer ausstehenden Freigabe statt abgelehnt, eine Dauerfreigabe wird auch auf dem MCP-Weg an den
  nachgeschlagenen Fakten gemessen (ein Client, der fragen könnte, fragt nicht, wenn eine den Aufruf abdeckt), Dittos
  scrollbarer Dialog für lange Rückfragen bietet ebenfalls "nicht mehr fragen" an, und die Kontingente eines
  freigegebenen Aufrufs werden vor dem Ausführen noch einmal geprüft.
- `2026-10-12 04:17 UTC` · `v3.1.0` **Target-Namen, die sich gleich lesen**: Ein neues Target (Modulgenerator, Assistent, `create_target_module`), dessen
  Name ohne Rücksicht auf Groß- und Kleinschreibung und Trennzeichen der ID oder dem Ordner eines vorhandenen Targets
  gleicht (`rockchip`, `Rock-Chip` neben `Rockchip`), wird abgelehnt, damit es nie den Namen eines anderen Targets
  übernimmt.
- `2026-10-12 04:17 UTC` · `v3.1.0` **Ein Modul auf der GPU-Vorlage baut das Basis-Image, das es nennt**: Ein Modul auf der GPU-Vorlage mit einem
  anderen Basis-Image als dem Standard (zum Beispiel einem Toolchain-Image eines Herstellers) behielt still die
  Ubuntu-Basis der Vorlage; jetzt beginnen beide Stufen damit, und der Generator prüft, dass die Builder-Stufe mit dem
  Basis-Image des Moduls beginnt. Image-Angaben mit Registry-Port (`registry.example:5000/img@sha256:...`) werden
  angenommen.

- `2026-10-12 03:20 UTC` · `v3.1.0` **`start_build` über MCP ignorierte die Optimierungsstufe** (immer balanced, G26), und **zwei Builds verschiedener
  Commits eines Modells teilten sich einen Bereitstellungsordner** (und `a/b__c` und `a__b/c` kollidierten, G38).
- `2026-10-12 03:20 UTC` · `v3.1.0` **Ein volles Laufwerk schlug immer vor, Docker aufzuräumen** (G40): Der Vorschlag ist jetzt ein manueller Schritt,
  der die Ordner des Frameworks auf dem vollen Laufwerk mit ihrer Größe nennt; Docker aufzuräumen wird nur
  vorgeschlagen, wenn Dockers Datenverzeichnis voll ist.
- `2026-10-12 10:35 UTC` · `v3.1.0` **Ein Sandbox-Benchmark eines Modells in einem schreibgeschützten Ordner scheiterte mit einem allgemeinen Fehler**:
  `run_benchmark` mit `sandbox=true` legte seinen privaten Link des geprüften Modells nur neben dem Modell an. Jetzt
  weicht es auf einen privaten Ordner im eigenen Cache- oder Zustandsordner des Frameworks auf demselben Dateisystem
  aus, sonst auf eine Kopie, die aus der geprüften offenen Datei gelesen und erneut gehasht wird (ihr sha256 muss der
  geprüfte sein); nur wenn nichts davon geht, lehnt es ab, mit dem Grund (`insufficient_resources` oder
  `needs_person`). Der private Ordner wird entfernt, wenn der Lauf endet, auch bei einem Fehler und bei `cancel_job`,
  das jetzt auch den Sandbox-Container beendet, eine noch laufende Kopie anhält und nach dem Abbruch keinen Container
  mehr startet; einen Ordner, den ein Absturz zurückließ, entfernt ein späterer Lauf.
- `2026-10-12 10:35 UTC` · `v3.1.0` **Job-Enden im Audit-Log**: Wenn das Eintragen eines fertigen Deployments in die Geräteliste scheiterte, schrieb
  `deploy_to_device` keinen End-Eintrag, obwohl das Deployment stattgefunden hatte; der End-Eintrag wird jetzt auf
  jedem Weg aus dem Job geschrieben (das Ergebnis sagt dann, dass die Geräteliste es nicht eingetragen hat).
  `create_deploy_package`, die Board-Laufzeit-Jobs (`probe_remote_device`, `deploy_device_runtime`,
  `run_device_benchmark`) und die lokalen Laufzeit-Jobs (`build_local_runtime`, `start_local_runtime`,
  `run_benchmark`) schreiben jetzt ebenfalls Job-End-Einträge (ok, Fehler mit seinem Grundcode oder abgebrochen),
  verknüpft mit dem Start-Eintrag des Aufrufs und mit Geräten und Modellen unter ihren Bezeichnungen. Die Deploy- und
  Laufzeit-Tools erreichen gebaute Modelle über die öffentliche Methode `BuildService.artifact_entry` statt über eine
  private.
- `2026-10-16 00:39 UTC` · `v3.1.0` **Der Katalog der Upstream-Projekte ist stimmig** (`configs/detailed_project_sources.yml` und
  `configs/project_sources.yml`, ausgeliefert in 3.0.0): Jeder Größenfaktor hat eine Bezugsgröße (FP16 = 1.0x,
  berechnet aus den Bits pro Gewicht) statt FP32 für manche Formate und Q8_0 für andere, und die Beispielgrößen folgen
  daraus; die Tabelle der Tokens pro Sekunde und die Beschleunigungsfaktoren ohne Quelle sind entfernt; der Hinweis zu
  Hailo nennt „nicht für LLM-Inferenz“ nicht mehr als Tatsache, sondern sagt, die aktuelle Dokumentation von Hailo zu
  prüfen; der alte TensorRT-LLM-Stand v0.10.0 ist als nicht gegen aktuelle Releases geprüft markiert.
- `2026-10-16 02:19 UTC` · `v3.1.0` **Der Build-Fortschritt zählt den laufenden Build mit** (veröffentlicht in 3.0.0): `get_build_status` sagte bei einer
  Anfrage mit einem Build 0 %, bis der Build endete, und nannte nur die Stufe der Anfrage. Prozent und Schritt
  enthalten jetzt den eigenen Fortschritt des laufenden Builds (Vorbereitung, Image, Modell, Module, Archiv); eine
  Anfrage, die noch läuft, sagt nie 100 %.

### Sicherheit
- `2026-10-23 22:37 UTC` · `v3.1.0` **Jede Verbindung des Offline-Modus nach außen geht jetzt über die Regel des eigenen Netzes**: Ein Qdrant-Server (`qdrant_url`) wird nach ihr beurteilt, ein Qdrant in der Cloud wird in
  einfachen Worten abgelehnt, und qdrant-client verbindet sich nur mit den geprüften Adressen, ohne Proxy und ohne
  seine eigene Versionsanfrage; das **Prüfen** der Anmeldung, `ditto login --check` und der Anmeldebereich der
  KI-Einstellungen lehnen einen Anbieter, den der Offline-Modus nicht erreichen darf, ab, bevor ein Socket aufgeht; die
  llama.cpp-Überschreibung eines Image-Builds (`LLAMA_CPP_REPO_OVERRIDE`) und die Prüfung beim Anheben der Festlegung
  (`scripts/llama_cpp_pin.py`) erreichen nur einen Spiegel in deinem eigenen Netz, festgelegt wie das Holen der Quelle
  (der Offline-Modus baut kein Target-Image, also kommt das früher mit derselben Überschreibung gebaute Image); ein internationaler Hostname
  eines Spiegels wird abgelehnt, bis er in seiner `xn--`-Form geschrieben ist (Python und das curl von git wandeln
  einige Zeichen verschieden um). Ein Crawl liest nie eine IPv4-Link-Local-Adresse oder einen Metadatendienst einer
  Cloud (AWS, Google, Azure, Oracle, OpenStack, Akamai/Linode, Alibaba, Scaleway, Tencent, nach ihrer Dokumentation;
  auch in den Schreibweisen als IPv4-mapped, NAT64 und 6to4, und auch einen Namen mit einer solchen Adresse unter
  anderen). Online wird ein eigener Server, der nach seiner Adresse als lokal gilt (seine Prompts gehen ohne
  Datenschutzfilter), nur unter seinen geprüften lokalen Adressen erreicht, damit eine geänderte DNS-Antwort sie nicht
  an einen öffentlichen Host schicken kann; ein Durchgang ohne Datenschutzfilter bekommt immer diesen festgelegten
  Client, auch wenn sich die Antwort für den Namen zwischen der Prüfung des Durchgangs und seiner Verbindung geändert
  hat. Die festgelegten Clients lassen nur den Proxy weg: Eine eigene CA in `SSL_CERT_FILE` oder `SSL_CERT_DIR` bleibt
  vertrauenswürdig, wie beim eigenen Client des SDK. Ein online geöffneter Qdrant-Server wird nach der Regel neu
  geöffnet, sobald der Offline-Modus eingeschaltet wird (ein Qdrant in der Cloud wird dann abgelehnt), und ein
  online begonnener Crawl liest nichts mehr, sobald der Offline-Modus eingeschaltet wird.
- `2026-10-23 23:28 UTC` · `v3.1.0` **Hugging-Face-Tokens verlassen diesen Computer nur dort, wo Hugging Face eines braucht, und keine Bibliothek
  schickt selbst eines** (Konsolidierungskette hf-local). Jede Abfrage, Dateiliste und
  Datei eines öffentlichen Repositorys trug bisher das im Framework gespeicherte (oder im Browser eingegebene) Token
  zu huggingface.co; jetzt keine mehr, auch wenn ein Token gespeichert ist. Das Token geht nur an ein gated oder
  privates Repository, nur an huggingface.co: nach seinen Repository-Infos (`hf_hub.needs_token`: gated oder privat)
  oder nachdem der Hub eine Anfrage ohne Token mit 401/403 beantwortet hat, dann eine Anfrage mit ihm
  (`hf_hub.tokenless_first`, `HubFetcher(token_needed=...)`), für das Bereitstellen im Builder, die Abfrage des
  Build-Plans, die Commit-Prüfung der GUI, den Hugging-Face-Browser, die Übernahme und jede KI; Suchen und Listen
  tragen es nie. Der Prozess läuft mit `HF_HUB_DISABLE_IMPLICIT_TOKEN` und `HF_HUB_DISABLE_TELEMETRY` von
  huggingface_hub, gesetzt beim Import des Pakets `orchestrator` und auch, nachdem eine Bibliothek huggingface_hub
  zuerst importiert hat (`orchestrator/utils/hf_env.py`; huggingface_hub 1.33 liest beide einmal, in
  `huggingface_hub.constants`): Keine Bibliothek schickt selbst `HF_TOKEN` oder die Token-Datei im
  Hugging-Face-Home-Ordner, und die tägliche Abfrage der Agent-Harness-Liste von huggingface_hub an den Host in
  `HF_ENDPOINT` entfällt (sein User-Agent fragt `detect_agent()` nur, solange Telemetrie an ist). Die
  fastembed-Modelle der Wissensbasis kommen nicht mehr über den eigenen Download von fastembed mit den Vorgaben von
  huggingface_hub: Das Framework lädt sie über seinen geprüften Fetcher in den Cache von fastembed, ohne jedes Token
  und nur von huggingface.co (`hf_hub.fetch_snapshot`, vom Core an die Embedder gegeben), und fastembed lädt diesen
  Ordner, ohne jemanden zu fragen; im Offline-Modus nur eine Kopie, die da ist. Regressionstests:
  `tests/test_hf_tokens.py` (`HF_ENDPOINT` auf einem anderen Host mit gesetztem `HF_TOKEN`: keine Anfrage trägt ein
  Token irgendwohin außer zu huggingface.co; eine öffentliche Datei ohne Authorization-Header; der Weg von fastembed
  ohne Token; der Offline-Modus ohne Socket; die Abfrage der Agent-Harness-Liste), `tests/test_hf_online.py`.
- `2026-10-23 09:15 UTC` · `v3.1.0` **`install.sh` installiert Docker nur mit Prüfsumme**: Fehlte Docker, lud der Installer
  `get.docker.com` herunter und führte es ungeprüft als root aus. Jetzt kommt Docker nur aus Dockers offiziellem
  apt-Repository unter Debian, Ubuntu und Raspberry Pi OS (32 Bit bekommt die armhf-Pakete von Debian, wie Dockers
  Anleitung es ab Engine 29 sagt). Systeme, die auf Ubuntu oder Debian aufbauen (`ID_LIKE`: Linux Mint, Pop!_OS, LMDE
  und ähnliche), die `get.docker.com` ebenfalls bediente, bekommen wie bisher die Pakete der Version, auf der sie
  aufbauen (`UBUNTU_CODENAME`; `DEBIAN_CODENAME` oder `/etc/debian_version`, das auch Debian testing seinen Codenamen
  gibt). Der Signaturschlüssel wird in einen Wegwerf-Schlüsselbund gelesen und nur vertraut, wenn der Download genau
  einen Schlüssel enthält, dessen Hauptfingerabdruck der aus Dockers Installationsanleitung ist
  (`9DC8 5822 9FC7 DD38 854A E2D8 8D81 803C 0EBF CD88`, mit Quelle fest im Skript); apt prüft danach jedes Paket gegen
  die signierten Paketlisten. Vor der Prüfung wird nichts geschrieben, und die Prüfung startet keinen gpg-agent, der den
  Installer überdauert. Eine apt-Quelle für Docker, die es schon gibt, bleibt, wie sie ist; eine auskommentierte oder
  mit `Enabled: no` (so hinterlässt sie ein Versions-Upgrade von Ubuntu) zählt nicht. Ein System ohne eine
  Paketverwaltung, die der Installer nutzt (die anderen Familien: siehe Geändert), ARMv6 (Raspberry Pi 1, Zero), ein
  Schlüssel, der nicht passt oder sich nicht laden lässt, und ein scheiterndes apt halten mit klaren Worten und dem Link
  zu Dockers Anleitung an; eine neue apt-Quelle, an der `apt-get update` scheitert, wird wieder entfernt. Kein
  heruntergeladenes Skript läuft mehr. Tests führen den Installer in einer Sandbox mit falschem curl, apt-get, dpkg und
  uname und einem echten, für den Test erzeugten gpg-Schlüssel aus; `install.sh` ist ohne ShellCheck-Befund (die beiden
  Befunde der Basis sind mit behoben).
- `2026-10-23 09:15 UTC` · `v3.1.0` **Die Installer laden pip nicht mehr ohne Prüfsumme**: `install.sh` und `install.bat` führten vor der Installation
  mit Hash-Prüfung `pip install --upgrade pip` aus und luden damit das neueste pip ungeprüft vom Paketindex (unter
  Windows als Administrator). Die virtuelle Umgebung behält jetzt das pip, das mit Python kommt; es genügt für
  `--require-hashes --no-deps`, und der Installer-Test hält jeden pip-Aufruf am Export mit Hashes fest.
  `install.bat` lädt sonst nichts ungeprüft (winget prüft den Python-Installer gegen den SHA256 seines Manifests).
- `2026-10-23 09:33 UTC` · `v3.1.0` **Lose Wissensdateien werden nicht mehr ohne die Paketprüfungen importiert**: Jede
  `.json`-Datei in `community/knowledge/` und jede `knowledge.json` in einem Ordner ohne die Herkunftsdatei des Pakets
  wurde bei jedem Start in die Wissensbasis importiert, ohne Manifest, Signatur, Quarantäne oder Prüfung. Jetzt werden
  nur installierte Pakete importiert, und nur solange ihre Dateien dem Installierten entsprechen; eine lose Datei
  wartet, bis die Person sie über die Prüfungen eines installierten Pakets einsortiert. Eine Paketseite kann die Felder
  nicht mehr setzen, die der Import selbst setzt (`origin_pack`, `origin_sha256`, `topic`, `target`), und ein Thema
  oder Target erreicht einen KI-Client nur als schlichter Name.
- `2026-10-23 09:15 UTC` · `v3.1.0` **Der neue Schlüssel eines neu gestarteten lokalen Modellservers geht nie an seinen alten Port** (Kette
  port-runtime, aus der Prüfung des verwalteten llama-server): Jeder Start gibt dem Server einen neuen Port und einen
  neuen Schlüssel. `LLMClient` bestimmte das Ziel (mit der URL) und baute danach den Adapter mit einem
  Anmeldenachweis, der den Zustand des Servers erneut las; ein Neustart dazwischen paarte daher die alte URL mit dem
  neuen Schlüssel und schickte ihn an das, was inzwischen auf dem alten Port lauschte. Der Adapter liest URL und
  Schlüssel des lokalen Servers jetzt einmal, zusammen, und lehnt ab, wenn sich die URL seit dem Bestimmen des Ziels
  geändert hat („the local model server was stopped or restarted; try again“, ein Ausfall für die Ersatzkette), sodass
  für den alten Port nichts gebaut oder geschickt wird (`orchestrator/llm/client.py` `adapter`; der
  Anmelde-Resolver nimmt diesen Schlüssel, `CredentialResolver.resolve(..., runtime_key=...)`). Regressionstest:
  `tests/test_runtime.py` `test_a_new_key_never_goes_to_the_port_of_the_previous_server`.
- `2026-10-23 09:12 UTC` · `v3.1.0` **Ein anderes Programm auf dem Port des lokalen Modellservers bekommt nie dessen Schlüssel oder einen Prompt**
  (Kette port-runtime, aus der Prüfung des verwalteten llama-server): `runtime start` wählte einen freien Port,
  startete llama-server darauf und nahm jede Antwort von `/health` auf diesem Port für den Server. Ein Programm, das
  den Port zwischen der Wahl und dem Binden durch llama-server belegt hatte (ein anderer Prozess eines beliebigen
  Kontos auf diesem Computer), bekam dann von der Schlüsselprüfung den neuen Schlüssel, und der Endpunkt, den Ditto
  erhielt, zeigte auf es, sodass es auch die Prompts bekommen hätte. Eine Antwort zählt jetzt nur, solange
  llama-server selbst auf dem Port lauscht (seine Verbindungstabelle über psutil); sonst beendet sich llama-server
  sofort (es fand den Port belegt), der Start beendet es und versucht einen anderen Port, und an das andere Programm
  geht nichts. Wo sich die Verbindungstabelle nicht lesen lässt, hat ein Server, der 10 s weiterläuft, seinen Port
  gebunden und wird wie bisher genutzt. Nur Bare Metal: Im Docker-Modus bindet Docker den veröffentlichten Port
  selbst, und ein belegter Port lässt den Start scheitern. Review von port-runtime: `server.json` wird gleich nach
  dem Start geschrieben, und LLMClient in jedem anderen Prozess (die GUI, der MCP-Server) liest es, sodass ein Chat
  dort, solange die Prüfung noch lief, den Port des anderen Programms mit dem neuen Schlüssel bekam. Der Eintrag ist
  jetzt markiert (`"port_unconfirmed": true`), bis llama-server als Lauscher des Ports aufgeführt ist (es bindet,
  bevor es das Modell lädt, daher wird der Endpunkt weiter ausgegeben, während das Modell lädt), und `read_endpoint`
  gibt einen markierten Eintrag an niemanden; ein Start, der vor der Prüfung endete, hinterlässt einen Server, den
  der nächste Start beendet. Regressionstests: `tests/test_runtime.py`
  `test_a_program_answering_on_the_chosen_port_never_gets_the_key`,
  `test_an_unreliable_connection_table_does_not_block_the_start`,
  `test_other_processes_get_no_endpoint_before_the_port_is_confirmed`,
  `test_a_server_that_holds_its_port_is_handed_out_while_it_loads`,
  `test_a_start_that_died_before_the_port_was_confirmed_leaves_no_server_behind`.
- `2026-10-23 10:01 UTC` · `v3.1.0` **Ein für einen Befehl gewählter Anbieter oder ein Modell wird nie zur gespeicherten Einstellung** (Übernahme aus
  dem behaltenen Worktree ditto-rewire-verified): `llm-cli ditto ask --provider/--model` und der Aufwand von `ditto
  eval` wurden als gewöhnliche Laufzeitwerte gesetzt, die `save_user_config` schreibt, also speicherte ein Speichern
  der Einstellungen während des Befehls (das Tool `update_settings`, das du bestätigst) die Wahl des einen Befehls als
  KI-Einstellung. Sie werden jetzt mit der Einstellungsquelle `cli` gesetzt, die nie gespeichert wird und die ein
  Neuladen aus `config.yml` nicht ersetzt (Grund `command_line`). Ein anderer Anbieter als der gespeicherte lässt für
  die Frage oder den Lauf auch Modell, Modelle je Aufgabe, Serveradresse und Anmeldeart des gespeicherten weg
  (`Core/ai_override.override_values(..., ditto=...)`, gemeinsam für CLI, Modul-Assistent, **Für diese Frage** im
  Chat-Bereich und **Ditto > Evaluation...**), sodass eine gespeicherte Ollama- oder eigene Adresse nie die Anfragen
  eines anderen Anbieters bekommt; ein Modell gilt für jede Aufgabe. Regressionstests: `tests/test_ditto.py`
  `test_one_command_provider_and_model_are_never_saved`, `test_the_eval_effort_is_never_saved`,
  `tests/test_ditto_models_core.py` `TestOneRunProviderSwitch`.
- `2026-10-23 10:01 UTC` · `v3.1.0` **Ausgaben des Modells können das Terminal nicht steuern**: `llm-cli ditto ask` gab die Antwort, Fehlertexte, die
  einen Anbieter oder ein Tool zitieren, und Tool-Zeilen (ein erfundener Tool-Name, der Fehler eines Handlers) so aus,
  wie sie kamen, also konnten von einem Build-Log oder einer Webseite gesteuerte Escape-Sequenzen den Bildschirm, den
  Fenstertitel oder die Zwischenablage überschreiben. Steuerzeichen (C0 mit Wagenrücklauf, DEL, C1) und
  Formatzeichen (Bidi-Steuerzeichen, Nullbreitenzeichen) werden dort entfernt, ebenso aus der Zeile von
  `module generate-ai`, die sagt, dass das Basis-Image der KI nicht gepinnt werden kann; der Nullbreiten-Verbinder
  (Zero Width Joiner) in einer Emoji-Folge bleibt, wie bei der Bereinigung von Text von außen (`utils/untrusted`), und
  Umlaute, CJK und andere Schriften erscheinen, wie sie sind. Der Vorschlag von `module generate-ai` und seine Fakten
  zeigen versteckte Zeichen als Escapes (`tools.confirmation.visible`). Der Self-Healing-Vorschlag, den ein Build im
  Terminal zeigt (Zusammenfassung, Ursache, Fix), und die Fix-Vorschläge der KI-Clients in `llm-cli build status`
  laufen durch dieselbe Bereinigung (`cli._printable`); vorher wurde nur ihr Markup escaped, und die Vorschläge der
  Clients verloren Formatzeichen, behielten aber ESC, C1 und BEL. Regressionstests: `tests/test_ditto.py`
  `test_ditto_ask_keeps_control_characters_of_the_model_out_of_the_terminal`,
  `test_the_terminal_text_keeps_every_script_and_emoji_as_they_are`,
  `test_generate_ai_keeps_control_characters_of_the_base_image_out_of_the_pin_error` und die Tests daneben,
  `tests/test_ai_safety.py` `test_the_proposal_loses_its_control_characters_and_keeps_its_text`,
  `tests/test_client_proposals.py` `test_cli_prints_the_proposal_without_control_characters`.
- `2026-10-23 10:01 UTC` · `v3.1.0` **Die Modellliste des KI-Einstellungsdialogs schickt nie einen Schlüssel an die Adresse des gespeicherten
  Anbieters**: Wer einen anderen Anbieter wählte, bevor er dessen Adresse eintippte (ein gespeichertes Ollama im
  lokalen Netz, dann **custom**), ließ die Modelle beim Server des gespeicherten Anbieters mit dem Schlüssel des
  anderen auflisten. Das Adressfeld zählt für die Liste jetzt immer, ein leeres bedeutet den eigenen Endpunkt des
  Anbieters, auch gegenüber der eigenen Adresse des Anbieters aus `llm-cli ditto login --base-url` (die das Feld zeigt
  und die das Speichern ersetzt), sodass ein für eine neue Adresse eingetippter Schlüssel nie an die alte geht.
  Regressionstests: `tests/test_dialogs.py` `test_model_list_never_sends_a_key_to_the_saved_providers_url`,
  `test_model_list_sends_a_typed_key_only_to_the_typed_address`.
- `2026-10-23 03:09 UTC` · `v3.1.0` **Das Hugging-Face-Token geht nur an huggingface.co, auch wenn `HF_ENDPOINT` einen anderen Host nennt** (Review
  der Kette hf): huggingface_hub schickt seine API-Aufrufe an den Host in der Umgebungsvariable `HF_ENDPOINT` (einen
  Mirror). Die Commit-Abfrage des Downloads im GUI-Browser und die Hub-Liste von **Alte Downloads übernehmen…**
  schickten das eingegebene oder gespeicherte Token dorthin, ebenso jede Suche und Abfrage eines KI-Aufrufers,
  während der Fetcher es nur an huggingface.co schickt. Jeder Hub-API-Aufruf von `orchestrator/Core/hf_hub.py`
  (`HubClient`) und von Download und Übernahme des Browsers (`ModelManager`) läuft jetzt über `hf_hub.hub_api`, fest
  auf huggingface.co. Regressionstests: `tests/test_hf_gui_download.py` `TestTheTokenGoesOnlyToHuggingFace`.
- `2026-10-23 11:57 UTC` · `v3.1.0` **Kein Hugging-Face-Aufruf im eigenen Code des Frameworks schickt mehr ein Token an den Host in `HF_ENDPOINT`
  oder ein implizites `HF_TOKEN`** (Konsolidierungskette hf-online). Außerhalb von `hf_hub` legten vier Aufrufer
  noch ihr eigenes `HfApi()` an: Das Bereitstellen eines Hugging-Face-Modells im Builder, die Abfrage des Build-Plans
  (`hf_lookup.look_up`) und die Commit-Prüfung der GUI für einen gleichen Build (`BuildService.model_commit`)
  schickten das im Framework gespeicherte Token an den Host in `HF_ENDPOINT`, und Suche, Lizenzprüfung und
  Dateiliste des Hugging-Face-Browsers (`ModelManager.search_huggingface_models`, `check_license`,
  `list_repo_files`) schickten das implizite Token (`HF_TOKEN` oder die Token-Datei im Hugging-Face-Home-Ordner)
  dorthin. Jeder von ihnen läuft jetzt über `hf_hub.hub_api` (nur huggingface.co; das Token, das die Person im
  Browser eingegeben hat, sonst das im Framework gespeicherte, sonst keines), und jede Dateiliste liest
  `hf_hub.hub_file` (`_hub_files` des Builders delegiert dorthin). Suche und Lizenzprüfung des Browsers nutzen das
  gespeicherte Token, wo sie das implizite nutzten. Einen Mirror in `HF_ENDPOINT` benutzt auch keiner dieser Aufrufe
  mehr, wie seit A6 die Downloads des Browsers; fastembed, die Embedding-Bibliothek der Wissensbasis, lud ihre
  Modelle mit den eigenen Vorgaben von huggingface_hub, bis ihre Modelle über den Fetcher des Frameworks kamen (der
  Eintrag „Hugging-Face-Tokens verlassen diesen Computer nur dort, wo Hugging Face eines braucht“). Eine Umleitung
  einer API-Antwort auf einen anderen Host wird ohne das Token verfolgt. Regressionstests: `tests/test_hf_online.py`
  führt jeden Aufrufer durch den HTTP-Client von huggingface_hub selbst, mit `HF_ENDPOINT` auf einem anderen Host und
  gesetztem `HF_TOKEN`, und schlägt bei einem Token an diesen Host, beim impliziten Token, bei einem Token, das einer
  Umleitung auf einen anderen Host folgt, und bei einem `HfApi` außerhalb von `hf_hub` fehl.
- `2026-10-22 15:49 UTC` · `v3.1.0` **Kein Home-Ordner und kein Name eines anderen Kontos erreicht eine KI über eine Datei-URL oder ein Leerzeichen**
  (D0; Vorgabe vom 2026-10-17). Die Pfad-Bezeichnungen für KIs (`security.paths.label_paths`, auch in `device_text`)
  ließen den Pfad einer `file:///`-URL stehen, wenn er den Home-Ordner eines anderen Kontos nannte
  (`file:///home/<Name>/...`, `file:///C:/Users/<Name>/...`, `file://localhost/...`, `file://server/Users/<Name>`); ihr
  Pfad wird jetzt wie jeder andere bezeichnet (der Dateiname, das Label eines bekannten Ordners, "a home folder"), und
  die URL behält ihr `file://`; ebenso eine Datei-URL einer Versionsverwaltung, wie pip und uv sie schreiben
  (`git+file:///home/<Name>/pkg`, auch `svn+`, `hg+`, `bzr+`), die ihr Schema behält. Ein Kontoname mit Leerzeichen
  wurde am Leerzeichen abgeschnitten ("a home folder Doe"):
  der eigene Kontoname dieses Computers wird jetzt nach jeder Wurzel ganz genommen, und nach dem Windows-Home-Ordner
  eines anderen Kontos gehören die folgenden Wörter, die mit einem Großbuchstaben oder einer Ziffer beginnen, zum
  Namen (ein POSIX-Kontoname hat kein Leerzeichen, so behält `/home/pi Failed` sein nächstes Wort).
- `2026-10-17 16:42 UTC` · `v3.1.0` **Das GUI-Werkzeug verbirgt den Home-Ordner dieses Computers in jeder Schreibweise**: Ein Formularwert, den eine KI
  über das Tool `gui` liest (Ditto oder eine KI-App), zeigte den Home-Ordner nur dann als `~`, wenn er genau so
  geschrieben war, wie `Path.home()` ihn liefert. Über HOME oder USERPROFILE benannt (die MSYS-Form
  `/c/Users/<Name>`), mit dem anderen Trennzeichen, in anderer Groß- und Kleinschreibung (`c:/users/<Name>`) oder mit
  doppelten Backslashes, wie Python einen Pfad zitiert, erreichte er die KI mit dem Kontonamen. `tools_gui._no_home`
  nutzt jetzt das gemeinsame `security.paths.shorten_home` (dasselbe wie die Laufzeit- und Deploy-Tools) vor dem
  Muster für die Home-Ordner anderer Konten. Der Fehlerbericht (`utils/telemetry.py`, der Link zum GitHub-Issue)
  ersetzte nur `os.path.expanduser("~")` Buchstabe für Buchstabe; er ersetzt jetzt jede Schreibweise über dieselben
  Funktionen aus `security.paths` und behält seine Markierung `~USER`.
- `2026-10-17 15:44 UTC` · `v3.1.0` **Jede Stelle nimmt dieselben SSH-Benutzernamen an**: Das Deployment (`llm-cli deploy run`, **Deploy to Target**
  im Deployment-Tab) und `llm-cli deploy devices add` prüften den Benutzernamen ohne `re.ASCII`, deshalb ließ Pythons
  Groß-/Kleinschreibungs-Faltung ein langes s (`ſ`) oder das Kelvin-Zeichen als `s` und `k` durch, und das `match()`
  des Deployments ließ auch einen Zeilenumbruch am Ende durch. Ein solches Deployment lief, und der vertrauenswürdige
  Eintrag des Boards lehnte denselben Namen danach wortlos ab, sodass KI-Tools das Board nicht nennen konnten. Eine
  Prüfung dient jetzt jeder Stelle (`orchestrator/remote/address.py`, `valid_user`: nur ASCII, der ganze Name, root
  nur, wo es erlaubt ist): dem Deployment, dem Hinzufügen eines Boards, dem Deployment-Tab, den Einträgen
  vertrauenswürdiger Boards, den Deploy-Einstellungen, der systemd-Unit und den Kontonamen, die eine KI nie liest
  (`device_text`). Das Hinzufügen eines Boards lädt für diese Prüfung nicht mehr die Build-Engine und das Docker-SDK.
  Der Board-Scan (`llm-cli scan --device`, **Remote Scan via SSH...** im Builder-Tab) prüft den Namen genauso, bevor
  das Board kontaktiert wird, mit der Ablehnung in der Sprache der Person; vorher erreichte ein solcher Name die
  Anmeldung des Boards.
- `2026-10-17 18:19 UTC` · `v3.1.0` **Der Dialog der KI-Einstellungen lehnt eine Serveradresse mit Benutzername oder Passwort darin ab**, wie es die
  Anmeldung und `llmcf ditto login` schon taten (dieselbe Adressregel aus `AISettingsChange`): Vorher wurde eine
  solche Adresse (oder eine mit Leerzeichen oder Backslash, die Parser als zwei verschiedene Hosts lesen können) so,
  wie sie eingegeben war, in die `config.yml` gespeichert.
- `2026-10-17 15:51 UTC` · `v3.1.0` **Ein Community-Rezept, das du in der GUI baust, wird beim Bauen geprüft, wie über MCP**: Der Knopf **Build** im
  Community Hub und **Start Build** im Builder-Tab gehen über `BuildService.installed_recipe` und
  `BuildService.start_recipe`, den Weg, den `start_recipe_build` nutzt. Ein Rezept, das der Community-Index
  zurückgezogen hat, nachdem die Liste des Hubs angezeigt wurde, oder eines, das sich nicht mehr lesen lässt, wird
  beim Klick und noch einmal bei Start Build abgelehnt; vorher stand nur der Build-Knopf im Weg, den die Liste
  deaktiviert hatte, und die GUI las die `recipe.yml` selbst. Ein Build, der alle Werte des Rezepts behält, legt
  jetzt seinen Kalibrierungsdatensatz fest: Eine andere Datei als die, deren sha256 das Rezept nennt, wird abgelehnt,
  und die Build-Engine prüft die Kopie, die sie nutzt. Ein Rezept, das sich geändert hat, seit es das Formular
  gefüllt hat, wird ebenfalls abgelehnt. Änderst du im Formular einen Wert des Rezepts, baust du weiter deine eigenen
  Werte auf dem Commit des Rezepts, nach derselben Prüfung auf Rückzug; ebenso, wie bisher, mit einem
  Kalibrierungsdatensatz für ein Rezept, das keinen nennt, oder ohne einen für ein Rezept, das einen nennt.
- `2026-10-17 16:54 UTC` · `v3.1.0` **Text, den eine Leserin oder ein Leser nicht sieht, kommt nie in die Wissensbasis** (Recon P1): Text, den eine
  Webseite vor der lesenden Person versteckt (Inline-`display:none` oder `visibility:hidden`, eine Schriftgröße oder
  Deckkraft nahe null, Boxen außerhalb des Bildschirms oder weggeschnitten, Text in seiner eigenen Hintergrundfarbe,
  das Attribut `hidden`, `aria-hidden="true"`, `<template>`, `<noscript>` und ein CDATA-Abschnitt, den der Umwandler
  sogar zu Seitentext machte), kam unverändert in die Wissensbasis und mit ihm jede Anweisung an eine KI, die er
  enthielt. Deep Ingest lässt diese Elemente jetzt weg, bevor es Text und
  Links einer Seite liest (eine Regel, `hidden_kind` in `rag/html_text.py`, die der Schritt für Seitenelemente des
  Crawlers nutzt, also folgt der Crawler auch keinem Link, den niemand sieht); der inaktive Bereich eines Tab-Widgets
  bleibt. Eine Seite wird so gelesen, wie ein Browser sie liest: der Inline-Style mit `!important`, CSS-Kommentaren und
  Escapes, durchsichtiger Text (nicht Verlaufstext), `scale(0)`, `max-height: 0`, große negative Ränder und
  Verschiebungen, `filter: opacity(0)` und `content-visibility: hidden`; der Ersatztext von `<iframe>`, `<canvas>`,
  `<video>` und `<audio>`, `<noembed>`, `<noframes>`, `<datalist>`, `<rp>`, ein geschlossenes `<dialog>` und ein
  zweiter `<title>`; ein versteckendes Element als selbstschließender Tag (`<div hidden/>`) enthält, was danach folgt,
  und von einem doppelt geschriebenen Attribut zählt das erste. Jeder Text von außen wird danach schon so gereinigt
  gespeichert, wie ihn ein Modell zu sehen bekommt (NFKC, unsichtbare Zeichen, Tag-Zeichen und HTML-Kommentare
  entfernt; `utils/untrusted.clean_untrusted`, die bestehende Reinigung, die jetzt auch meldet, was sie entfernt hat),
  nicht erst beim Anzeigen gereinigt: gecrawlte Seiten und PDFs (`RAGManager.ingest_page`) und jede Seite eines
  Wissenspakets, deren HTML wie eine gecrawlte Seite gelesen wird oder, im Markdown, seine versteckten Elemente
  verliert (Code-Spans und Code-Blöcke bleiben; versteckt eine CommonMark-Darstellung des Ergebnisses noch Text, wird
  stattdessen der sichtbare Text dieser Darstellung gespeichert). Ein `<!--`, das nichts schließt, verliert in schon
  ausgelesenem Text nur diese Zeichen, nicht den Rest der Seite. Wie viel herausgefallen ist, Art für Art, steht im
  neuen Herkunftsfeld `hidden_removed` der Seite, das nur das Framework schreibt:
  **Tools > Wissensquellen...** und `llm-cli knowledge sources` zeigen es in der neuen Spalte „Ausgelassener
  versteckter Text“; es erreicht nie eine KI und geht nie in ein exportiertes Paket. Die eigenen Dokumente des
  Frameworks werden so gespeichert, wie sie geschrieben sind. Testseiten, die je eine Nutzlast verstecken
  (`evals/retrieval/carriers/`), laufen in den Tests durch den Crawler und die Wissensbasis und als eigene Gruppe in
  der nächtlichen Retrieval-Evaluation (`llm-cli ditto eval --kind retrieval --cases evals/retrieval/carriers.yml`),
  die scheitert, wenn eine Nutzlast in die gespeicherten Auszüge gelangt; die Evaluation liest ihr Korpus jetzt
  ebenfalls als Text von außen ein. Früher gespeicherte Seiten behalten ihre Auszüge, bis sie erneut eingelesen
  werden.
- `2026-10-22 21:55 UTC` · `v3.1.0` **Ein Pull Request kann die Pflichtprüfung des Community-Repositorys nicht mehr umschreiben**: Die Vorlage des
  Prüf-Workflows `scripts/community_repo/validate-contribution.yml` lief bei `pull_request`, also führte ein Pull
  Request aus einem Fork seine eigene, geänderte Kopie aus: Er konnte die Prüfung bestehen lassen und ein schlechtes
  Pack hinzufügen, oder `.github/`, `index.json`, `packs/` oder eine README ändern, die die Prüfung nie ansah (sie
  listete nur `contributions/`). Die Maintainer-Aktionen lehnten einen solchen Pull Request ab, ein Merge auf der
  GitHub-Webseite wurde aber nicht verhindert. Die Prüfung läuft jetzt bei `pull_request_target` (opened,
  synchronize, reopened; Pull Requests in `main`), also prüft immer die Kopie in `main`, nur mit `contents: read`,
  ohne Secret, ohne Cache und mit `persist-credentials: false` in seinem einzigen Checkout, dem des Frameworks. Der
  Head-Commit des Pull Requests ist nur Daten und wird nie ausgecheckt (ein Checkout davon unter
  `pull_request_target` ist das bekannte gefährliche Muster, und actions/checkout gibt seinen Betreff aus, in dem ein
  Wagenrücklauf einen Workflow-Befehl beginnen würde): Nachdem das Framework installiert ist, werden `main` und der
  Head-Commit über seine ID still und ohne Zugangsdaten in ein Repository ohne Arbeitsverzeichnis geholt, nichts davon
  wird ausgeführt, eingelesen (`source`), installiert oder importiert, nur git liest es, und kein Wert des Pull
  Requests (Titel, Branch, Text, Commit-Nachrichten, Dateinamen) wird in ein `run:`-Skript geschrieben; er kommt über
  `env`. git berechnet die Änderungen zwischen `main` und dem Head (`--raw -z --no-renames`, ab ihrer einen
  Merge-Basis, so wie GitHub sie zusammenführt; ein Pull Request ohne oder mit mehr als einer Merge-Basis fällt
  durch, weil der Merge von GitHub dann Basen verbindet, die die Prüfung nicht sieht, und so eine Historie, die zwei
  Linien von `main` noch einmal zusammenführt, eine Veröffentlichung unbemerkt rückgängig machen könnte). Ein
  Dateiname mit einem Steuerzeichen, ein symbolischer Link (ein Link namens `x.zip` kann die
  Prüfung keine andere Datei mehr lesen lassen), eine ausführbare Datei oder ein Submodul fällt für jeden durch. Wer
  nicht Besitzer, Mitglied oder Collaborator ist (`author_association`), darf nur `contributions/<kind>/<name>.zip`
  hinzufügen, die Pfade, die die Maintainer-Aktionen prüfen; jede andere hinzugefügte, geänderte oder gelöschte Datei
  fällt mit ihrem Namen durch, die README eines Kind-Ordners eingeschlossen (sie bestand vorher als Hinweis). Die
  übrigen Änderungen des Besitzers, eines Mitglieds oder eines Collaborators sind Hinweise, deshalb bestehen die
  eigenen Pull Requests der Maintainer-Aktionen für Veröffentlichen und Zurückziehen weiter. Jedes hinzugefügte Pack
  wird geprüft wie bisher (höchstens 5 MB, `llm-cli zoo verify`), jetzt aus dem Blob des Head-Commits, und was zoo
  verify ausgibt, wird nie als Workflow-Befehl gelesen. Der Lint-Job der CI prüft die Vorlage auch mit actionlint.
  Tests führen die echten Schritte in bash gegen lokale git-Repositorys mit einem Stub für `llm-cli` aus (auch die
  Veröffentlichung der Maintainer-Aktionen über das nachgebildete GitHub, eine Commit-Nachricht mit Wagenrücklauf und
  eine Historie mit zwei Merge-Basen) und sichern den Aufbau des Workflows ab. Die Kopie im Community-Repository
  ändert dessen Maintainer (die Vorlage sagt, wie eine Kopie umgestellt wird, die noch bei `pull_request` läuft, und
  nennt die Einstellung, die das Repository außerdem braucht: Fork-Pull-Request-Workflows nur mit Freigabe, weil ein
  Pull Request immer noch einen eigenen Workflow mit einem Job namens `validate` mitbringen kann).
- `2026-10-22 17:46 UTC` · `v3.1.0` **Abhängigkeiten auf den neuesten passenden Versionen, die Advisories vom Oktober 2026 behoben**: `uv lock
  --upgrade` hob jede Abhängigkeit auf die neueste Version, die ihr Bereich erlaubt (darunter pypdf 6.21.2, certifi
  2026.10.19, paramiko 5.1.0, qdrant-client 1.20.0, filelock 4.2.4), und Pillow geht auf 13.0.0, das 35 Advisories
  von 12.3.0 behebt. fastembed (bis 0.9.0) verlangt noch Pillow < 13; das Framework nutzt nur dessen Textmodelle und
  dekodiert nie ein Bild mit Pillow, deshalb hebt `pyproject.toml` diese Grenze auf (`[tool.uv]
  override-dependencies`), und Installer und CI installieren den vollständigen Export mit Hashes per `--no-deps`, damit
  pip ihn nicht neu auflöst: `requirements-gui.txt` (mit dem optionalen Extra `gui`), `requirements.txt` (ohne
  Bildschirm) und `requirements-dev.txt`, in den Installern, den Jobs für Tests, ohne GUI, Lint und Sicherheit, der
  nächtlichen Retrieval-Evaluation und der Workflow-Vorlage des Community-Repositorys. Ein Test meldet, sobald fastembed Pillow 13 selbst erlaubt und die Ausnahme entfallen
  kann. `astral-sh/setup-uv` in der CI geht auf v10.3.0 (Dependabot-PR #8). Geprüft mit der vollen Testsuite und einer
  echten Retrieval-Evaluation (88 % der Fälle bestanden).
  Am selben Tag danach: anthropic 1.15.0, openai 3.35.1, fastembed 0.9.0 (es begrenzt Pillow weiterhin, die Ausnahme
  bleibt), das Build-Backend uv_build bis 0.13 und die Ubuntu-22.04-Basis der GPU-Vorlage und des
  Build-Basis-Katalogs (`configs/llama_runtime.yml`) auf ihren aktuellen Digest, beide zusammen (Dependabot-PRs #10
  bis #12, von Hand übernommen: Dependabot hatte nur die Vorlage geändert und überlässt uns die Exporte mit Hashes).
  Dependabot öffnet seine Pull Requests jetzt gegen `development`, wo die Arbeit landet, statt gegen `main`.
- `2026-10-17 03:07 UTC` · `v3.1.0` **Ein Basis-Image, das eine KI in den Modul-Assistenten einträgt, wird ebenfalls auf seinen Digest festgelegt**:
  `llm-cli module generate-ai` und das Tool `create_target_module` schreiben das Basis-Image einer KI mit dem Digest,
  auf den sein Tag zeigt, und der Assistent tat das für Dittos eigenen Vorschlag auch; ein Basis-Image, das eine KI
  über die GUI-Werkzeuge eingetragen hatte (Ditto im Chat oder eine KI-App), wurde als bloßes Tag wie `ubuntu:24.04`
  gespeichert. **Finish** schlägt den Digest jetzt außerhalb des GUI-Threads nach (dieselbe Abfrage,
  `ditto_manager.pin_reference`), zeigt das festgelegte Image und fragt zuerst („Nein“ ist die Vorgabe); das Modul
  wird über `DittoManager.save_module` mit genau diesem Image gespeichert. Lässt sich der Digest nicht nachschlagen
  (Offline-Modus, keine Registry), wird nichts gespeichert, und das Fenster sagt, warum und was zu tun ist. Das Feld
  behält den Wert der KI und ihre Markierung.
- `2026-10-17 01:41 UTC` · `v3.1.0` **Eine URL für ein Quell-Repository nimmt kein Passwort und kein Token mehr auf**: `llm-cli config repos --add` und
  **Datei > Einstellungen… > Hinzufügen** speicherten eine URL genau wie eingegeben, deshalb landeten
  `https://user:passwort@...`, ein Token als Benutzername oder ein Parameter wie `?private_token=` als reiner Text in
  der `config.yml`. Beide lehnen eine solche URL jetzt mit einer Prüfung im Kern ab (`settings_view.url_credential` in
  `add_repo_override`; Exit-Code 2 in der CLI), mit einem einfachen Grund, der auf den Secrets-Speicher verweist
  (`llm-cli secrets set`, **Security > Geheimnisse...**); ein einfacher Kontoname wie der einer SSH-Adresse zählt
  nicht als Zugangsdaten. Ein früher so gespeicherter Eintrag erreicht die Builds weiter und wird nur mit
  `REDACTED` statt der Zugangsdaten gezeigt (die Liste, `config show`, Datei > Einstellungen…).
- `2026-10-16 20:29 UTC` · `v3.1.0` **Der Modul-Assistent speichert Dittos Vorschlag so wie `llm-cli module generate-ai`**: Er speicherte ein von der
  KI erstelltes Modul nur über den Modul-Generator, deshalb fielen die Prüfungen von DittoManager.save_module weg (die
  Ablehnung jedes vorgefertigten `nvidia/cuda`-Images in einem KI-Vorschlag und die Pflicht zur Begründung der KI für
  ein Image, das kein Docker Official Image ist), und er legte das vorgeschlagene Basis-Image nicht auf seinen Digest
  fest. Jetzt wird das Basis-Image des Vorschlags im Analyse-Worker festgelegt, bevor du ihn siehst (`pin_base_image`,
  die Funktion der CLI), und das Modul wird über `DittoManager.save_module` gespeichert und wie auf der Kommandozeile
  im Audit-Log festgehalten; ein Basis-Image, das eine KI über die GUI-Werkzeuge in den Assistenten eingetragen hat,
  geht denselben Weg. Ein vorgefertigtes Image, das du selbst wählst, bleibt deine ausdrückliche Wahl. Ein
  regelbasierter Import einer Probe nach Dittos Vorschlag ersetzt jetzt auch Dittos Pakete, Setup-Befehle und
  Quantisierungslogik: Sie blieben in ihren Feldern und gelangten in ein Modul, das als deines gespeichert wurde, ohne
  Markierung und ohne Audit-Eintrag.
- `2026-10-16 09:39 UTC` · `v3.1.0` **Das Koppeln eines Boards sendet nur eine geprüfte Schlüsselzeile** (bandit B601): Der Befehl, der den öffentlichen
  Schlüssel des Frameworks in `authorized_keys` des Boards einträgt, ist fest, und sein einziger Wert, die
  Schlüsselzeile, wurde für die Shell maskiert. Jetzt muss die Zeile außerdem ein reiner öffentlicher SSH-Schlüssel
  sein (Typ, Schlüssel, ein optionaler einfacher Kommentar); alles andere wird abgelehnt, bevor der Befehl gesendet
  wird.
- `2026-10-16 01:03 UTC` · `v3.1.0` **`get_build_status` und `get_build_log` nennen fertige Builds über ihre Bezeichnung, nie über ihren Pfad**: in
  3.0.0 gaben der Status einer Build-Anfrage und Log-Zeilen wie „Golden Artifact created“ KI-Clients den vollen Pfad
  jedes fertigen Builds (mit dem Benutzernamen darin). Jetzt nennt der Status `output:<Target>/<Modell>/<Quantisierung>`
  (oder `builds:`, `saved:`, sonst einen Dateinamen), und eine Log-Zeile mit einem Pfad auf diesem Computer nennt die
  Ordner des Frameworks über ihre Bezeichnung und jeden anderen Pfad über seinen Dateinamen (auch unter `/home/`,
  `/media/`, `/Users/` und `C:\Users\`, zum Beispiel ein lokales Modell auf einem USB-Stick); deine eigenen Fenster
  behalten den vollen Pfad.
- `2026-10-15 21:27 UTC` · `v3.1.0` **Kein Löschen ohne deine Bestätigung im Framework** (WP7): Jeder Codepfad, der ein gebautes Modell, einen
  Wissens-Snapshot, einen Papierkorb-Eintrag, ein Image des Frameworks, einen alten llama.cpp-Laufzeit-Build oder ein
  Laufzeit-Paket eines Boards löscht, nimmt nur den Plan, den du in der GUI oder im Terminal bestätigt hast, baut ihn unmittelbar vorher aus dem neu, was auf der Platte liegt, und löscht nichts,
  wenn er sich geändert hat oder das Audit-Log ihn nicht vorher festhalten kann. `delete_artifact` einer KI verschiebt
  nur in den Papierkorb; den Papierkorb leeren und endgültig löschen bleibt bei dir. Eine Prüfung des Quelltexts listet
  jede Stelle im Code, die löscht, mit ihrer Absicherung; eine neue Stelle lässt sie scheitern, bis über sie entschieden
  ist.
- `2026-10-15 20:45 UTC` · `v3.1.0` **Gerätepasswörter gehören nicht mehr auf die Befehlszeile** (Design der sechsten Runde, 4.3): `deploy run`,
  `scan --device` und `device runtime deploy` fragen verdeckt, wenn `--password` keinen Wert hat, und
  `--password-stdin` liest eine Zeile aus einer Weiterleitung (in einem Terminal abgelehnt, wo das Passwort beim Tippen
  sichtbar wäre). Die Logger von paramiko bleiben während der Anmeldung auf INFO oder höher, sodass ein Passwort nie in
  ein Log gelangt, auch nicht bei DEBUG.
- `2026-10-15 20:45 UTC` · `v3.1.0` **Der Trivy-Scan bekommt den Docker-Socket nicht mehr** (veröffentlicht in 3.0.0): Der Scanner-Container hatte den
  Docker-Socket des Rechners, der Root-Rechte auf diesem Rechner gibt, auch schreibgeschützt eingebunden. Der Builder
  speichert das Image jetzt als Archiv in einem privaten Ordner (0700) des Builds, und Trivy liest nur diese Datei,
  schreibgeschützt, ohne Capabilities und mit `no-new-privileges`. Das Log sagt, wann das Archiv gespeichert und wieder
  entfernt wird; ohne Platz dafür auf der Cache-Platte wird der Scan mit einer Warnung übersprungen, die die Größen
  nennt. Lehnt Docker den Scan ab, nennt die Warnung das Archiv mit der Bezeichnung des Cache-Ordners
  (`cache:...`), nie mit seinem Pfad auf diesem Rechner.
- `2026-10-15 20:45 UTC` · `v3.1.0` **Der MCP-HTTP-Listener auf Loopback beachtet keine Proxy-Header und schreibt kein Zugriffsprotokoll:** uvicorn
  vertraute `X-Forwarded-For` und `X-Forwarded-Proto` von 127.0.0.1, sodass jedes lokale Programm eine andere Adresse
  vorgeben konnte. `mcp serve --transport http` läuft jetzt mit `proxy_headers=False` und `access_log=False`.
- `2026-10-15 20:45 UTC` · `v3.1.0` **Der Installer sagt, was die Gruppe `docker` bedeutet:** `install.sh` nimmt dich weiter ohne Nachfrage in die
  Gruppe auf (siebte Runde, Punkt 6) und sagt jetzt klar, dass ihre Mitglieder den Docker-Dienst steuern, der als root
  läuft, sodass jedes Programm, das als dein Benutzer läuft, Root-Rechte bekommen kann; er nennt auch den Befehl, der es
  rückgängig macht.
- `2026-10-12 18:37 UTC` · `v3.1.0` **`run_doctor` gibt KI-Clients keinen Pfad des Rechners** (veröffentlicht in 3.0.0): die Befunde, die eine KI las,
  nannten den persönlichen Ordner, das Audit-Log, Pack-Ordner, die Ordner der Speicherplatz-Prüfung und jeden Pfad,
  den der Fehler einer abgestürzten Prüfung zitierte, samt Benutzernamen. Was eine KI liest, nennt die Ordner des
  Frameworks jetzt unter ihrer Bezeichnung (`state:audit.db`, "the state folder", `targets:<Pack>`) und jeden anderen
  Pfad nur mit seinem Dateinamen, Geheimnisse geschwärzt; `llm-cli doctor` (auch `--json`) behält die vollen Pfade
  für dich.
- `2026-10-12 09:16 UTC` · `v3.1.0` **`run_benchmark` startet genau die Datei, die es gehasht hat**: das Modell wird einmal geöffnet, über die offene
  Datei gehasht und llama-bench als genau diese offene Datei übergeben (nativ ein geerbter Deskriptor, in der
  Sandbox ein privater Hardlink), so dass ein Katalogmodell zwischen Prüfung und einem nativen Lauf nicht gegen ein
  anderes Modell ausgetauscht werden kann.
- `2026-10-12 09:20 UTC` · `v3.1.0` **Fehler der Board- und lokalen Laufzeit-Tools nennen keinen Pfad des Rechners**: Pfade in ihren Meldungen
  erscheinen als Ordner-Bezeichnungen des Frameworks (`state:...`, `cache:...`, `output:...`, `models:...`) oder nur
  als Dateiname, nie als Pfad des Rechners oder `~/...` (auch nach einem Doppelpunkt wie in `file:/...` oder
  `user@board:/...` und in einer `file:///`-URL).
- `2026-10-12 05:51 UTC` · `v3.1.0` **robots.txt lässt sich nicht mehr über Crawl-Optionen abschalten**: Der Crawler nimmt nur seine eigenen
  Optionsschlüssel (Seiten, Tiefe, Pause, PDFs, Sprachen) und übergeht jeden anderen Schlüssel, auch
  `respect_robots`, mit einer Log-Zeile; der Schalter für Tests mit einem nachgebildeten Web ist ein eigener
  Schlüsselwort-Parameter, den kein Produktcode übergibt (ein Wächtertest prüft das). Zeichenketten im Ergebnis eines
  Jobs (etwa die Adressen, die ein Crawl übersprungen hat, und die Gründe der Websites) werden jetzt wie der Rest des
  Job-Status als externer Text bereinigt, gekürzt und markiert.
- `2026-10-12 07:15 UTC` · `v3.1.0` **Fehler von Geräten und Benchmarks tragen keinen fremden Text und keine Pfade des Rechners mehr in den Kontext
  einer KI**: Scheiterte ein Job von `probe_remote_device`, `deploy_device_runtime`, `run_device_benchmark` oder
  `run_benchmark`, enthielt die Fehlermeldung unmarkiert die Fehlerausgabe des Geräts oder die letzte Ausgabe von
  `llama-bench` (das die Metadaten des geladenen GGUF ausgibt, Text, den ein nicht vertrauenswürdiges Modell
  bestimmt); ein gescheitertes mktemp auf dem Gerät setzte dessen Fehlerausgabe in das schlichte `reason` von
  `deploy_to_device`; und ein Fehler beim Paketieren oder Deployen konnte den Build-Ordner, den Ausgabeordner oder den
  Home-Ordner nennen. Meldung und `reason` sind jetzt die eigenen Sätze des Frameworks ohne Pfade des Rechners, und
  was das Gerät oder das Programm ausgegeben hat, kommt in `get_job_status.external_text` zurück, als externer Text
  markiert (auch bei gescheiterten Jobs).
- `2026-10-12 08:09 UTC` · `v3.1.0` **Ein abgebrochener Job von `restore_knowledge_snapshot` ersetzt die Wissensbasis nicht mehr** (MCP-Entwurf T10):
  Ein Abbruch (`cancel_job` oder das Ende der Sitzung) markierte den Job sofort als abgebrochen, während die
  Wiederherstellung weiterlief. Sie prüft den Abbruch jetzt nach der Sicherung und bevor die Wissensbasis ersetzt
  wird, und lässt sie dann, wie sie war.
- `2026-10-12 08:09 UTC` · `v3.1.0` **Ein lokaler Modellordner mit Pickle-Gewichten fällt nicht mehr unter einen Dauerauftrag für Builds**
  (Entwurf 6.10): Pickle-Dateien neben einer safetensors-Datei (der ganze Ordner wird in den Build eingebunden)
  zählten als safetensors. Pickle-Gewichte irgendwo im Ordner machen ihn jetzt zu „pickle“, also wird die Person
  gefragt.
- `2026-10-12 08:09 UTC` · `v3.1.0` **Jedes Basismodell eines zusammengeführten Modells wird auf Zugangsbeschränkung geprüft** (Entwurf 6.10): Nannte
  eine Modellkarte mehrere Basismodelle, wurde nur das erste nachgeschlagen, sodass ein beschränktes zweites
  Basismodell den Build oder Download nicht aus einem Dauerauftrag heraushielt. Jetzt wird jedes nachgeschlagen; ein
  beschränktes oder nicht nachschlagbares hält ihn heraus.
- `2026-10-12 04:22 UTC` · `v3.1.0` **Der Filter für gefährliche Befehle lässt sich nicht mehr mit unsichtbaren Zeichen oder Zeichen in voller
  Breite umgehen** (Healing-Analysen und Empfehlungen von Ditto sowie Korrekturvorschläge von KI-Clients): Er
  prüft den Text auch so, wie GUI und CLI ihn zeigen (normalisiert, unsichtbare Zeichen und Verbinder entfernt),
  sodass `r<Leerzeichen ohne Breite>m -rf ~` oder Buchstaben in voller Breite nicht mehr durchkommen und dann als
  lesbarer Befehl erscheinen. Der Vorschlag eines Clients wird in dieser bereinigten Form aufbewahrt; der Hinweis
  in der Statusleiste der GUI nennt den Build bei seinem sprechenden Namen und zeigt den Namen des Clients
  bereinigt.
- `2026-10-12 05:11 UTC` · `v3.1.0` **Die Abfrage des Basis-Images eines neuen Target-Moduls bleibt bei öffentlichen Adressen**: Eine Registry (jeder
  öffentliche Host, den eine KI in `base_os` nennt) konnte die anonyme Digest-Abfrage oder ihre Token-Anfrage per
  Weiterleitung ins lokale Netz umlenken, weil Weiterleitungen ungeprüft gefolgt wurde. Jede Weiterleitung wird jetzt
  von Hand verfolgt und muss wie die erste Adresse https und öffentlich sein, Verbindungen gehen nur zur geprüften
  Adresse, und das Pull-Token einer Registry geht nie an einen anderen Host.
- `2026-10-12 05:11 UTC` · `v3.1.0` **`create_target_module` plant den `runtime:`-Block aus genau der Probe, die der Person gezeigt wurde**: Eine Probe,
  die zwischen Frage und Schreiben ersetzt wurde (zum Beispiel `local` neu gemessen, während eine ausstehende Freigabe
  wartete), stoppt das Schreiben, statt verwendet zu werden.
- `2026-10-12 05:11 UTC` · `v3.1.0` **Ein fehlgeschlagener `probe_local_hardware`-Auftrag nennt keinen Host-Pfad**: Konnte die Probe nicht gespeichert
  werden, enthielt der Fehler des Auftrags (den der KI-Client liest) den vollen Pfad des Benutzerordners; jetzt nennt
  er nur den Grund, und `llm-cli scan` zeigt den vollen Fehler weiterhin im Terminal.
- `2026-10-12 05:11 UTC` · `v3.1.0` **Dittos Modul-Weg folgt derselben Regel für Basis-Images wie das MCP-Tool**: `llm-cli module generate-ai` lehnt ein
  Basis-Image, das kein Docker Official Image ist, ohne `base_image_reason` der KI ab, wie `create_target_module`.
  Die Anzahl der Herstellerquellen, pip-Pakete und Downloads hat nirgends mehr eine harte Grenze (über 20, 200 und 50
  wurden sie abgelehnt); es bleiben nur die weichen Grenzen mit ihrer Warnung.
- `2026-10-11 22:39 UTC` · `v3.1.0` **KI-Clients sehen nie den Host-Pfad eines lokalen Modells, das sie benannt haben** (MCP-Clients und Ditto): Der
  Stufentext des Builds, der Kontext der Selbstheilung, `model_source` im Build-Manifest und `list_artifacts` nennen
  es bei seinem `<label>:<relativer Pfad>` (den Host-Pfad eines älteren Manifests beim Label, sonst nur beim
  Dateinamen).
- `2026-10-12 00:42 UTC` · `v3.1.0` **Ein MCP-Client kann den Eintrag und die Grenzen einer Rückfrage nicht mehr umgehen, indem er seinem Aufruf eine
  Antwort mitgibt** (2026-07-28-Runden): Eine Runde zählt nur als Antwort auf eine Rückfrage, die das Framework genau
  diesem Client gestellt hat und die noch offen ist. Bisher wurde jeder Aufruf, der irgendeine Antwort mitbrachte,
  ohne den vorab geschriebenen Eintrag `confirmation_requested` gefragt und ohne die 10 Minuten Wartezeit nach einem
  Nein, die Pause nach drei Nein und die Zählung der Rückfragen pro Stunde.
- `2026-10-12 01:05 UTC` · `v3.1.0` Dittos Build-Empfehlung und der Prompt `recommend_build_settings` geben dem Modell die Formate,
  Quantisierungstypen und Format-Hinweise des Targets (Text aus `target.yml`, den ein Community-Target-Pack
  installiert) in einem nicht vertrauenswürdigen Block; vorher standen sie als einfacher Text neben den Anweisungen.
- `2026-10-12 00:11 UTC` · `v3.1.0` `LCF_MCP_TOKEN` nimmt `llm-cli` selbst aus der Umgebung, bevor irgendein Befehl läuft, und gibt es nur an
  `mcp serve` weiter; vorher entfernte es nur `mcp serve`, sodass jeder andere Befehl und seine Kindprozesse es erbten.
- `2026-10-12 00:11 UTC` · `v3.1.0` MCP-Server: Was außerhalb einer vom Server geprüften Anfrage läuft, bekommt den Aufrufer ohne jede Berechtigung,
  auch auf einem stdio-Server, der vorher auf seinen eigenen Aufrufer zurückfiel.
- `2026-10-12 00:11 UTC` · `v3.1.0` Der MCP-Token-Speicher wird anhand des SHA-256 der Dateibytes zwischengespeichert statt anhand von Identität, Größe
  und Änderungszeit der Datei, sodass ein laufender Server ein widerrufenes oder rotiertes Token nach einer Änderung
  gleicher Größe innerhalb der Auflösung des Zeitstempels nicht weiter annehmen kann.
- `2026-10-10 23:50 UTC` · `v3.1.0` Ditto verwirft einen Healing-Fix oder eine Build-Empfehlung, die einen gefährlichen Befehl enthält (einen
  Download, der direkt in eine Shell geleitet wird, das Löschen des Wurzel- oder Home-Ordners, Schreibrechte für
  alle, das Überschreiben eines Datenträgers), ganz gleich, welche Anweisungen ein Build-Log oder ein
  Modellname dem Modell gegeben hat.
- `2026-10-10 23:50 UTC` · `v3.1.0` Anfragen an lokale Modellserver auf 127.0.0.1 laufen nie über einen HTTP(S)-Proxy aus der Umgebung.
- `2026-10-12 00:37 UTC` · `v3.1.0` Downloads lokaler Modelle werden abgelehnt, wenn Größe und sha256 nicht gepinnt sind; das offizielle vorgebaute
  Archiv mit dem Server-Programm (nur mit `runtime install --prebuilt`) wird genauso geprüft, atomar installiert und
  nie auf musl oder einer älteren glibc angeboten als der, gegen die es gebaut wurde.
- `2026-10-12 00:37 UTC` · `v3.1.0` Eine Startregel für jedes llama.cpp-Programm, das das Framework startet (`orchestrator/runtime/server_policy.py`):
  Dittos Server, die Prüfungen nach dem Build, die Perplexity-Prüfung, das Startskript und die systemd-Unit auf einem
  Board und die Prüfungen dort teilen eine Liste verbotener Optionen (Tools, Agentenmodus, MCP, Weboberfläche,
  entferntes Rechnen, Downloads, ein Prompt-Protokoll auf der Platte, ein Port, den ein anderer Prozess mitbenutzen
  dürfte (`--reuse-port`), ein Schlüssel oder Token auf der Befehlszeile, in jeder Schreibweise, die llama.cpp annimmt,
  auch `--a_b` für `--a-b`) und eine geleerte Umgebung, und jeder
  Server lauscht nur auf 127.0.0.1 und liest seinen Schlüssel aus einer privaten Datei, gebunden an dieselben
  Server-Optionen (Dittos Befehlszeile wird unmittelbar vor dem Start noch einmal geprüft, die des Startskripts, wenn
  es erzeugt wird). `runtime start` startet nur einen Build, der seine Prüfung auf diesem
  Rechner bestanden hat, noch zu seinem Manifest passt und vom gepinnten Commit ist (sonst seinen CPU-Ersatz, sonst
  nichts); ein selbst gebauter Build, der nicht genutzt werden kann, weicht nie von selbst auf das vorgebaute Archiv
  aus, und ein offizielles Archiv, das eine frühere Version heruntergeladen hat, wird erst nach
  `runtime install --prebuilt` genutzt (das es übernimmt, ohne es neu herunterzuladen).
- `2026-10-11 03:30 UTC` · `v3.1.0` Deep Ingest liest robots.txt so, wie RFC 9309 es beschreibt, mit einer vorsichtigen Abweichung. Regeln mit `*`
  oder `$` (etwa `Disallow: /*.pdf$`), ein `Allow` vor einem längeren `Disallow`, jede Gruppe `User-agent: *` nach
  der ersten und eine Datei, die mit einer Byte Order Mark beginnt, wurden bisher ignoriert, sodass der Crawler
  Seiten abrief, die die Site ausgeschlossen hatte. Seine Gruppen werden am genauen Produkt-Token
  `LLM-Cross-Compiler-Framework-Bot` oder seinem früheren Namen `LLM-Conversion-Framework-Bot` erkannt (gleich in
  welcher Schreibweise), sodass eine Gruppe für `bot` nicht mehr über `*` siegt, und jedes Schema, jeder Host und
  jeder Port hat eine eigene robots.txt. Die Abweichung: Eine robots.txt, die mit 401 oder 403 antwortet, heißt
  „alles verboten“, wo RFC 9309 das Crawlen erlauben würde; ein Vorbehalt, den der Crawler nicht lesen kann, zählt
  trotzdem.
- `2026-10-11 16:13 UTC` · `v3.1.0` Deep Ingest liest jede Antwort bis zu einer Grenze (HTML-Seiten 8 MiB, PDFs 64 MiB, robots.txt 500 KiB,
  `tdmrep.json` 1 MiB) und innerhalb einer Frist für die ganze Anfrage (60 s, PDFs 180 s). Vorher konnte eine Site
  eine endlose oder tröpfelnde Antwort schicken, die den Speicher füllte oder den Crawl, und damit Stoppen oder das
  Schließen des Assistenten, für immer festhielt: Der HTTP-Timeout begrenzt nur jeden einzelnen Lesevorgang am
  Socket. Eine größere Seite wird übersprungen, eine langsamere scheitert, beide mit Grund im Crawl-Protokoll;
  Stoppen wartet nicht mehr auf eine Seite, die noch ankommt.
- `2026-10-11 02:42 UTC` · `v3.1.0` Community-Packs werden nur über einen Quarantäne-Ordner und nach ihren Prüfungen installiert: eine ID ohne
  Pfade, genau die aufgeführten Dateien mit ihren Hashes, keine Links, Sonder- oder Binärdateien, jedes Image, das
  ein Dockerfile bezieht (`FROM`, `COPY --from`, `RUN --mount=...,from=`, auch in einem kleingeschriebenen
  `dockerfile`), per Digest gepinnt, außer es ist ein offizielles Basis-Image, die Sperrliste für Shell-Code auf
  jeder Skriptzeile, die nicht aus der mitgelieferten Vorlage stammt, und `bash -n`. Eine Kopie des
  mitgelieferten Rockchip-Targets besteht diese Prüfungen. Ein Pack erscheint erst unter seinem endgültigen Namen,
  wenn es vollständig ist, und nie über einem bestehenden Target (auch nicht, wenn sich nur die Groß- und
  Kleinschreibung unterscheidet). Vorher konnte ein Link in einem Community-Modul jede Datei des Benutzers nach
  `targets/` kopieren.
- `2026-10-11 01:54 UTC` · `v3.1.0` Der Docker-Build-Kontext folgt nie symbolischen Links oder Sonderdateien eines Targets, ein verlinktes Dockerfile
  wird abgelehnt, und der Target-Name eines Builds kann keinen Pfad enthalten.
- `2026-10-11 00:21 UTC` · `v3.1.0` `OPENAI_CUSTOM_HEADERS` und `ANTHROPIC_CUSTOM_HEADERS` werden beim Start der CLI, der GUI und des MCP-Servers
  mit einer Warnung verworfen, außer die Einstellung `ai_allow_sdk_env_headers` ist wahr (ein `"false"` in
  Anführungszeichen gilt als falsch; Einstellungen, die sich nicht lesen lassen, gelten als falsch): Sie könnten
  den gespeicherten API-Schlüssel ersetzen und jeden Server erreichen, auch lokale. Die Adapter für OpenAI und
  OpenAI-kompatible Server schicken den gespeicherten Schlüssel außerdem als ausdrücklichen
  `Authorization`-Header.
- `2026-10-11 02:06 UTC` · `v3.1.0` Die Debug-Ausgabe der SDKs der Anbieter und der HTTP-Bibliotheken (Optionen der Anfragen, Prompts, Header)
  bleibt aus, außer `--debug-http` ist angegeben: Ihre Logger gehen nie unter INFO, auch nicht mit
  `--log-level DEBUG`, und `ANTHROPIC_LOG=debug` / `OPENAI_LOG=debug` werden auf `info` gesenkt.
- `2026-10-11 00:21 UTC` · `v3.1.0` Admin-API-Schlüssel von Claude (`sk-ant-admin01-`) werden abgelehnt, bevor eine Anfrage gesendet wird, auch
  wenn sie mit Leerzeichen davor oder danach gespeichert wurden.
- `2026-10-11 00:29 UTC` · `v3.1.0` Der Tresor für Zugangsdaten wird unter einer Sperre über Prozesse hinweg geändert: GUI, CLI und ein MCP-Server,
  die gleichzeitig schreiben, verlieren nicht mehr die Änderungen der anderen.
- `2026-10-11 00:29 UTC` · `v3.1.0` Ein Schlüsselbund, der nichts behält (etwa `keyring.backends.null`) oder nicht innerhalb von 3 Sekunden
  antwortet, wird nicht mehr verwendet; bisher waren damit gespeicherte Geheimnisse nach dem nächsten Start
  unlesbar. Ein Schlüsselbund-Backend, das ohne Verschlüsselung speichert (`keyrings.alt`), wird ebenfalls nicht
  verwendet: Das wäre `secret_storage: insecure`, und das kannst nur du wählen.
- `2026-10-11 00:29 UTC` · `v3.1.0` Unter Windows bleibt der Schlüssel des Tresors auf dem lokalen Rechner, statt mit dem Benutzerprofil zu wandern.
- `2026-10-11 00:29 UTC` · `v3.1.0` Der Secrets-Speicher lehnt einen Ort innerhalb einer Git-Arbeitskopie ab (setze `LLM_FRAMEWORK_HOME` woanders
  hin).
- `2026-10-11 01:34 UTC` · `v3.1.0` Namen von Geheimnissen mit Zeilenumbrüchen oder Steuerzeichen werden abgelehnt, und das Audit-Log der Secrets
  maskiert sie, sodass ein Name (oder ein Benutzername) keine Audit-Einträge fälschen kann.
- `2026-10-11 00:59 UTC` · `v3.1.0` **Zugangsdaten werden in jedem Log geschwärzt**: in den eigenen Logs des Frameworks, in denen der SDKs der
  Anbieter und der HTTP-Bibliotheken (anthropic, openai, httpx, httpcore, urllib3, botocore, google.auth, azure,
  msal), in Tracebacks und in den Zusatzfeldern des JSON-Logformats. Geschwärzt werden die Werte von Headern mit
  Zugangsdaten (`Authorization`, `x-api-key`, `api-key`, `x-goog-api-key`, `Cookie`, `Set-Cookie`, auch in JSON
  mit maskierten Anführungszeichen), Anmelde- und Schlüsselparameter in URLs und in formularkodierten
  Token-Anfragen (`code`, `state`, `key`, `access_token`, `token`, …) und jedes bekannte Schlüsselformat.
- `2026-10-11 01:30 UTC` · `v3.1.0` Die Schwärzung findet Zugangsdaten auch an ihrem Kontext, gleich in welchem Format: ein Bearer-Token, das eine
  Fehlermeldung eines Servers zitiert, Werte in Token-Form in Feldern wie `api_key`, `secret`, `token` oder
  `password` und Umgebungszeilen wie `HF_TOKEN=...` oder `export OPENAI_API_KEY=...`. Tokenizer-Einstellungen in
  Build-Logs (zum Beispiel `"pad_token": "<|...|>"`) bleiben lesbar.
- `2026-10-11 01:30 UTC` · `v3.1.0` Die Schwärzung lässt sich nicht mehr durch präparierten Text ausbremsen: Eine Fehlermeldung oder ein Build-Log
  mit einer langen Folge von `sk-` brauchte vorher Minuten.
- `2026-10-11 00:59 UTC` · `v3.1.0` **Eine Tabelle der Secret-Formate** (`orchestrator/security/secret_patterns.py`) für den Secret-Scan und die
  Schwärzung zur Laufzeit, die vorher nur fünf Formate kannte. Neu: Schlüssel von Unsloth Studio (`sk-unsloth-`),
  kurzlebige Bedrock-Schlüssel (`bedrock-api-key-`), LocalAI-Schlüssel (`lai-`), geheime age-Schlüssel
  (`AGE-SECRET-KEY-1...`), Organisations-Tokens von Hugging Face (`api_org_`), Test-Schlüssel von Stripe
  (`sk_test_`, `rk_test_`), Zeilen mit `Authorization: Bearer` und Werte in Anführungszeichen, die `api_key`,
  `secret` oder `token` zugewiesen werden (ein Name in Kleinbuchstaben wie `"community_signing_key"` wird nicht
  gemeldet). Die Schwärzung zur Laufzeit erfasst jetzt auch JWTs, Blöcke privater Schlüssel, Passwörter in URLs,
  routingfähige GitLab-Tokens vollständig, Tokens von xAI und Replicate, die `_` oder `-` enthalten, und
  Schlüssel direkt hinter einem Buchstaben einer anderen Schrift (`令牌hf_...`, `éAKIA...`). Der Secret-Scan meldet
  einen Wert im exakten Format eines Tokens, das der Push-Schutz von GitHub blockiert (etwa `hf_` gefolgt von 34
  Buchstaben oder `ghp_` gefolgt von 36 Buchstaben und Ziffern), auch wenn er wie ein Platzhalter aussieht oder
  seine Zeile `secret-scan: allow` trägt, und auch in Textdateien über 5 MB, die die übrigen Regeln überspringen:
  GitHub lehnt einen solchen Push ab, so unecht der Wert auch aussieht, und kennt die Markierung nicht. Tests bauen
  solche Werte zur Laufzeit zusammen. Nur `--history` überspringt die zwei dokumentierten unechten Testwerte, die
  alte Commits noch enthalten; `.secret-scan-allow` listet sie über den sha256 des exakten Werts, nie über den Wert
  selbst. Jeder andere Modus meldet sie weiterhin. Ein gelisteter Testwert verdeckt nichts anderes: Ein längerer
  Wert eines anderen Formats, der ihn enthält, wird weiterhin gemeldet, die übrigen Regeln lesen die Zeile auch ohne
  ihn, und eine Zeile der Liste mit einem Steuer- oder unsichtbaren Zeichen ist fehlerhaft (Exit-Code 2), damit ein
  Kommentar keinen Eintrag verstecken kann.
- `2026-10-11 00:59 UTC` · `v3.1.0` API-Schlüssel, die Dittos Anbieterschicht im Speicher hält, erscheinen in `str()` und `repr()` als
  `<redacted>` und lassen sich nicht mit pickle serialisieren.
- `2026-10-11 03:18 UTC` · `v3.1.0` Ein Schlüssel eines eigenen OpenAI-kompatiblen Servers gehört zu der Adresse, für die er gespeichert wurde
  (Schema, Host und Port): Nach einer Änderung der Basis-URL wird er nicht mehr mitgeschickt. Ein Schlüssel, den
  eine frühere Version gespeichert hat, wird an die Adresse gebunden, mit der er als Nächstes genutzt wird.
  Claude-Admin-API-Schlüssel werden auch für eine Claude-API-Vorlage in deinem eigenen Anbieterkatalog
  abgelehnt, die sie nicht nennt.
- `2026-10-11 03:45 UTC` · `v3.1.0` Härtung der Anmeldung: Der Hinweis zum Schlüssel in den KI-Einstellungen bindet einen Schlüssel einer früheren
  Version nie an eine Adresse, die gerade noch eingetippt wird; Abmelden entfernt auch einen solchen Schlüssel;
  die Prüfung der Zugangsdaten schickt einen an eine Adresse gebundenen Schlüssel nur an diese Adresse; eine
  Schlüsselvariable einer lokalen Engine in deinem eigenen Katalog geht nur an die Adresse, die der Katalog
  nennt. Ein nicht geheimes Feld (Workspace-ID, Projekt) lässt sich nicht mehr mit einem Header für
  Zugangsdaten wie `Authorization` oder `x-api-key` angeben, wo es den gespeicherten Schlüssel ersetzen würde.
  Eine gescheiterte Token-Erneuerung nennt nur die Art des Fehlers, und eine Meldung des Anbieters, die das
  Refresh-Token zitiert, wird ohne es angezeigt. Ein Schlüssel einer früheren Version wird an die Adresse
  gebunden, bevor eine Prüfung mit eingetippten Feldern ihn dorthin schickt.
- `2026-10-11 04:36 UTC` · `v3.1.0` Die Anmeldung nimmt nie ein Geheimnis von der Kommandozeile (`ditto login` hat keine Option für einen
  Schlüssel, und ein unbekannter Anbietername oder `--method`-Wert, der wie ein Schlüssel aussieht, wird nicht
  ausgegeben), zeigt einen Schlüssel nur mit seinen letzten vier Zeichen (auch in `auth status --json`, und als
  `REDACTED`, wenn ein Fehlertext oder Kontoname des Servers ihn wiederholt, auch in Fehlern von Dittos Chat),
  fragt nach, bevor ein Schlüssel über reines `http://` an einen anderen Rechner geht (auch im Anmeldebereich und
  im Schlüsselfeld der KI-Einstellungen; `--yes` in Skripten), und wählt nie selbst, wie der Tresor geschützt
  wird: `--insecure-storage` ersetzt nie einen Schutz, der funktioniert, und auch keinen Credential-Helper und
  keine Passphrase, die du gewählt hast. Ein Schlüssel mit einem Leerzeichen, einem Zeilenumbruch oder einem
  unsichtbaren Zeichen darin wird abgelehnt, bevor etwas gesendet oder gespeichert wird.
- `2026-10-11 13:50 UTC` · `v3.1.0` Das Builder-Log zeigt jede Meldung als reinen Text, sodass Namen aus Community-Rezepten, Dittos Antworten oder
  Build-Ausgaben nicht als HTML erscheinen (Links, Bilder, Formatierung).
- `2026-10-11 20:08 UTC` · `v3.1.0` Hardware-Profile enthalten keine identifizierenden Werte: Die Probe-Skripte schreiben weder den Hostnamen noch die
  RAM-Teilenummern oder die CPU-ID, die Serial-Zeile von `/proc/cpuinfo` und das Serial-Attribut von USB-Geräten
  werden nie gelesen, und freier Text wird auf druckbares ASCII reduziert. Werte, die auf einem Board gelesen werden,
  werden vor dem Schreiben geprüft, und der SSH-Scan behandelt die Antwort des Boards als nicht vertrauenswürdig
  (Größengrenze, strenger Parser).
- `2026-10-11 18:30 UTC` · `v3.1.0` **Aufrufe, die etwas ändern, laufen nur, wenn sie festgehalten werden** (Ditto und MCP-Clients): Bevor ein solcher
  Aufruf läuft, wird ein Eintrag `started` ins Audit-Log geschrieben; lässt er sich nicht schreiben, wird der Aufruf
  abgelehnt, und eine Frage dazu wird nicht gestellt. Lesende Aufrufe bleiben verfügbar. Bisher wurde ein
  gescheiterter Audit-Eintrag nur protokolliert und der Aufruf lief trotzdem, und der einzige Eintrag entstand nach
  dem Handler, sodass ein Absturz mitten in einer Änderung keine Spur hinterließ.
- `2026-10-11 18:40 UTC` · `v3.1.0` **Jedes Tool-Ergebnis wird zentral gefiltert** (Ditto und MCP-Clients): Secrets werden in jeder Zeichenkette eines
  Ergebnisses geschwärzt, externer Text (Build-Logs und Stufennamen, Healing-Vorschläge, Build-Manifeste, Auszüge
  aus der Wissensbasis, Doctor-Meldungen, Bezeichnungen und Hinweise von Targets aus der `target.yml`) wird von
  unsichtbaren und bidirektionalen Steuerzeichen befreit und gekürzt, andere Zeichenketten werden auf 16 KiB
  gekürzt, und ein Ergebnis über 256 KiB wird mit einem Hinweis abgelehnt, wie man weniger anfordert. Der Fehler
  eines gescheiterten Aufrufs wird vor dem Schwärzen der Secrets genauso bereinigt, und ein MCP-Client bekommt den
  Teil, der externen Text zitiert, als nicht vertrauenswürdige Daten eingepackt, wie Dittos Modell. Bisher wurden
  nur Fehler, Warnungen und Log-Zeilen geschwärzt, nur Auszüge aus der Wissensbasis bereinigt, Log-Zeilen und
  Ergebnisse hatten keine Größengrenze, und ein MCP-Client bekam Fehlertext eines Tools unmarkiert.
- `2026-10-11 18:55 UTC` · `v3.1.0` **Neue Tools erben nie eine gelockerte Einstellung der Stufe, und die Obergrenze eines Tools gilt**: Die
  Berechtigungsdatei hält fest, welche Tools du gesehen hast, und ein später hinzugekommenes Tool nutzt seine eigene
  Vorgabe (oder die empfohlene Einstellung der Stufe), bis du es gesehen hast; eine einmal erlaubte Stufe erlaubt also
  nicht mehr jedes Tool, das ihr später hinzugefügt wird. Die eigene Vorgabe eines Tools (zum Beispiel `deny` für ein
  optionales Tool) gilt auch, wenn seine Stufe erlaubt ist, öffnet aber nie eine Stufe, die du verweigert hast, und
  ein Tool, das andere Geräte erreicht oder Daten löscht, fragt höchstens. Bisher konnte eine Einstellung für ein
  einzelnes Tool ein solches Tool ohne Rückfrage erlauben. Eine Berechtigungsdatei aus 3.0.0 zählt ihre elf Tools als
  gesehen; 3.0.0 selbst liest eine von dieser Version gespeicherte Datei als beschädigt und verweigert jedes Tool.
- `2026-10-11 18:52 UTC` · `v3.1.0` MCP und Ditto: `start_build` nimmt für `model` und `dataset_path` keinen Pfad mehr an (ein MCP-Client konnte jede
  lesbare Datei, etwa `~/.ssh/id_ed25519`, in einen Build einbinden und über das Log zurücklesen). Nur Verweise in
  den Ordnern, die die KI nutzen darf, werden angenommen; die aufgelöste Datei muss in ihrem Ordner und außerhalb
  jedes gesperrten Ordners liegen (Schlüssel, Anmeldedaten, die eigenen Anmeldungen der KI-Clients, das
  Hugging-Face-Token, der persönliche Ordner des Frameworks, Systemordner), entschieden über die Identität der
  Datei, sodass ein Dateisystem ohne Unterscheidung von Groß- und Kleinschreibung keinen verstecken kann. Dateien
  mit Hardlinks werden abgelehnt, ein Ordner wird nur echt unterhalb seines Label-Ordners und ohne gesperrten
  Ordner, Datei mit Hardlink, Socket, Gerät oder Pipe darin genutzt, und die Datei wird unmittelbar vor jedem Start
  eines Build-Containers erneut geprüft. Eine Hugging-Face-Repo-ID eines KI-Aufrufers wird nicht mehr als lokaler
  Pfad nachgeschlagen, weder vom Build-Service noch von der Build-Engine (die einen gleichnamigen Ordner unter ihrem
  Arbeitsverzeichnis einband). Ablehnungen nennen das Label, nie den echten Pfad.
- `2026-10-11 19:52 UTC` · `v3.1.0` **MCP über HTTP ist für Webseiten und DNS-Rebinding geschlossen.** In 3.0.0 kam eine Seite von einem beliebigen
  Port auf localhost durch die Origin-Prüfung (nur das Token hielt sie auf), die Host-Prüfung nahm einen
  Loopback-Namen mit jedem Port an, und alle HTTP-Clients teilten sich ein Token und einen Audit-Akteur. Jetzt wird
  jede Anfrage mit `Origin`-Header (auch ein CORS-Preflight) abgelehnt, bevor das Token geprüft wird, der
  `Host`-Header muss ein Loopback-Name mit dem eigenen Port des Servers sein (im Framework und noch einmal im SDK),
  der Server hält höchstens 8 Sitzungen (vorher 10.000) und nimmt höchstens 1 MiB pro Anfrage an (vorher 4 MiB),
  eine Sitzung und eine offene Fragerunde des Protokolls 2026-07-28 antworten nur dem Token, das sie geöffnet hat,
  und kein Token wird angenommen (und der Server startet nicht), solange andere Benutzer die Token-Datei lesen oder
  ändern können oder sie einem anderen Benutzer gehört.
- `2026-10-11 23:59 UTC` · `v3.1.0` **Kein vorgebautes llama.cpp in Targets**: Erzeugte Module, Community-Exporte und Target-Pakete in Quarantäne
  werden abgelehnt, wenn ein Dockerfile ein vorgebautes llama.cpp-Image bezieht (nach seinem Namen, auch per Digest
  festgelegt, oder eines der früheren Laufzeit-Images des Frameworks) oder llama.cpp-Programme aus einem anderen Image
  kopiert (auch über eine Build-Stufe, die es nur nennt), oder wenn ein Dockerfile, ein Skript (auch eines ohne
  bekannte Endung, das mit `#!` beginnt) oder eine YAML-Datei llama.cpp-Release-Archive oder -Programme herunterlädt
  (auch über eine Pipeline wie `curl ... | tar -x`), eine Paketquelle mit vorgebauten `llama-cpp-python`-Wheels nutzt oder ein llama.cpp-Paket installiert:
  Das Framework teilt Rezepte, keine Binärdateien. `nvidia/cuda`-Images gelten nicht mehr als offizielle Basis-Images
  und brauchen einen Digest, und ein llama.cpp-Image wird als Basis-Image eines Moduls abgelehnt.
- `2026-10-11 23:49 UTC` · `v3.1.0` Der llama.cpp-Server auf einem Board lauscht nur auf 127.0.0.1 und braucht einen Schlüssel, der auf dem Board
  erzeugt wird und es nie verlässt. Ein Deployment erreicht nur das Board, mit dessen Host-Schlüssel das Profil
  erstellt wurde, läuft als unprivilegierter Benutzer (root wird abgelehnt) und nutzt sudo nur für eine systemd-Unit,
  die du in den Deploy-Einstellungen erlaubt hast, nie mit einer Passwortabfrage. Jeder Wert, der vom Board gelesen
  wird (Home-Ordner, Benutzer-ID, Architektur), wird geprüft, bevor er einen Befehl erreicht.
- `2026-10-11 22:32 UTC` · `v3.1.0` **Nur eine Person ändert, was eine KI darf.** Die Tool-Berechtigungen (`tool_policy.json`) und der MCP-Token-Speicher
  (`mcp_tokens.json`) sind mit einem Schlüssel signiert, der aus dem Audit-Schlüssel im Schlüsselbund des Systems
  abgeleitet ist. Eine von Hand bearbeitete, beschädigte, mit einem anderen Schlüssel signierte oder unsignierte Datei
  verbietet jedes Tool, und der Token-Speicher nimmt kein Token an, bis eine Person sie neu einrichtet; `llm-cli doctor`
  meldet das. Bisher konnte jeder, der in den Benutzerordner schreiben konnte, jedes Tool erlauben oder ein Token
  hinzufügen, ohne dass es auffiel. Jede Änderung der Berechtigungen wird mit den alten und neuen Entscheidungen
  (Akteur `cli` oder `gui`) im Audit-Log festgehalten, bevor sie wirkt, und abgelehnt, wenn sich der Eintrag nicht
  schreiben lässt. Speichern bekommt eine Revisionsnummer unter einer Sperre, die GUI, CLI und MCP-Server teilen; ein
  Speichern auf Grundlage einer älteren Revision wird abgelehnt, damit ein früher geöffnetes Fenster eine
  zwischenzeitliche Änderung nicht mehr rückgängig machen kann. Die neueste gespeicherte Revision jeder Datei steht
  zusätzlich im Schlüsselbund, daher verbieten auch eine ältere signierte Kopie, die darüber zurückgelegt wird (eine
  widerrufene dauerhafte Freigabe oder ein widerrufenes Token käme zurück), und eine entfernte Berechtigungsdatei
  alles. Eine ältere Kopie des Token-Speichers wird auch dann abgelehnt, wenn ihre Bytes genau die sind, die ein
  laufender MCP-Server oder die GUI vorher gelesen hat: Die gelesenen Tokens werden nach dem SHA-256 der Bytes der
  Datei zwischengespeichert, und bisher brachte eine solche Kopie das widerrufene Token in diesem Prozess zurück. Die
  Revision wird vor der Datei gelesen, daher sieht eine Token-Änderung, die zwischendurch in einem anderen Fenster
  gespeichert wird, nie wie eine ältere Kopie aus. Unter Linux und macOS wird eine ältere Kopie einer der beiden
  Dateien auch dann abgelehnt, wenn sie genau die Datei ist, die ein laufender Prozess vorher gelesen hat, über einen
  aufbewahrten Hardlink zurückgelegt (gleicher Inode, gleiche Größe und gleiche mtime): Die Revision im
  Schlüsselbund wird auch dann neu gelesen, wenn sich die ctime der Datei geändert hat. Unter Windows, wo st_ctime
  die Erstellungszeit ist (die ein Hardlink behält), wird dafür die eigene Änderungszeit von NTFS benutzt
  (GetFileInformationByHandleEx, keine neue Abhängigkeit); bisher nahm ein laufender Prozess dort die zurückgelegte
  Datei noch an. Wo Windows für die Datei keine Änderungszeit liefert (ein Dateisystem, das keine führt), wird die
  Revision bei jedem Blick gelesen, statt diese Prüfung auszulassen. Jedes Framework-Home führt seine eigenen Revisionen: Zwei LLM_FRAMEWORK_HOME-Ordner eines Kontos
  teilten einen Eintrag im Schlüsselbund, daher machte ein Speichern im einen die Datei des anderen Homes zur
  „älteren Kopie" (jedes Tool verboten, kein Token angenommen). Das Standard-Home (~/.llm-framework) behält den
  Eintrag der Versionen davor; ein anderer Ordner bekommt einen Eintrag, der nach einem Digest des Ordners benannt
  ist (kein Pfad darin). Ein Home, dessen Eintrag noch leer ist, verankert beim ersten Blick die Revision der echt
  signierten Datei, die es annimmt, daher wird eine danach zurückgelegte ältere Kopie ab da abgelehnt, nicht erst
  nach dem nächsten Speichern; es schreibt nie, wenn ein anderer Prozess zwischendurch eine neuere Datei gespeichert
  hat (das würde die geführte Revision unter dieses Speichern senken). Die Builds, die die Person bestätigt hat (`confirmed_builds.json`), führen ebenso eine
  Revision im Schlüsselbund: Eine zurückgelegte ältere signierte Kopie brachte eine Bestätigung zurück, die eine
  spätere ersetzt hatte (ein Modul, das eine KI mit seinem früheren Inhalt neu erstellt hat, ein Pack, das in einer
  früheren Version neu installiert wurde), daher deckte ein Build-Dauerauftrag es ohne die Person ab; eine solche
  Kopie enthält jetzt keine Bestätigung, und die Person wird erneut gefragt. Die ausstehenden Freigaben und die Liste
  des Papierkorbs brauchen keine: Ein zurückgelegtes Ja führt nichts aus, außer es beantwortet die Frage, die der
  haltende Prozess jetzt stellt, und ein Eintrag verlässt die Liste des Papierkorbs erst, wenn sein Element den
  Papierkorb-Ordner verlassen hat. Regressionstests: `tests/test_policy_signing.py`
  `TestOlderCopiesAndRemovedFiles` (`test_on_windows_the_ntfs_change_time_tells_the_very_file_put_back`,
  `test_the_ntfs_change_time_moves_when_the_file_is_put_back` unter Windows,
  `test_two_framework_homes_keep_their_own_revision`,
  `test_a_home_without_a_kept_revision_anchors_the_file_it_accepts`), `tests/test_confirmed_builds.py`
  `test_an_older_copy_put_back_brings_no_replaced_confirmation_back`,
  `tests/test_approvals_two_phase.py` `test_an_older_copy_with_an_earlier_yes_runs_nothing_the_person_did_not_approve`,
  `tests/test_trash.py` `test_an_older_index_put_back_brings_nothing_back_to_restore_or_empty`. Ohne Schlüsselbund hat
  die Signatur keinen
  Schlüssel, wie die Audit-Kette; eine solche Datei wird abgelehnt, solange das Audit-Log mit Schlüssel geführt
  wird.
- `2026-10-12 01:44 UTC` · `v3.1.0` **Ausstehende Freigaben und Bitten, nicht mehr zu fragen, sind Rückfragen wie alle anderen.** Sie zählen zu den
  30 Rückfragen pro Stunde; ein Nein im Freigabefenster verhindert für 10 Minuten, dass dir derselbe Aufruf erneut
  vorgelegt wird, und zählt zur Pause des Tools, wie ein Nein im Dialog des Clients; ein kürzliches Nein, ein
  pausiertes Tool oder eine aufgebrauchte Stunde lehnen eine neue ausstehende Freigabe ab; und die Grenze von 5
  offenen ausstehenden Freigaben ist eine protokollierte Ablehnung, die nie als gescheiterter Aufruf zählt. Vorher
  konnte ein Client, der nicht fragen kann, Rückfragen ohne diese Grenzen einreihen.

- `2026-10-12 03:20 UTC` · `v3.1.0` **Kein implizites Hugging-Face-Token**: Builds übergaben huggingface_hub `token=None`, wenn kein Token gespeichert
  war, sodass ein Token aus `HF_TOKEN` oder dem Hugging-Face-Home-Ordner verwendet wurde, ohne dass die Person es dem
  Framework gegeben hatte (G37). Jeder Hugging-Face-Aufruf eines Builds sendet jetzt das gespeicherte Token oder
  `token=False`.
- `2026-10-12 03:20 UTC` · `v3.1.0` **Image-Builds lesen nie den MCP-Protokollstrom**: `docker buildx build` lief mit der Standardeingabe des Servers,
  die über stdio der Protokollstrom ist (G25); es bekommt jetzt `stdin=DEVNULL`.
- `2026-10-12 06:03 UTC` · `v3.1.0` **Deployment-Pakete nehmen Images nur per Digest festgelegt oder hier gebaut**: Das voreingestellte
  Inferenz-Image war `...:latest`, und ein fehlgeschlagenes Ziehen über ein Tag wurde verschluckt, sodass ein Paket
  enthalten konnte, was die Registry gerade auslieferte (G17). Ein Image kommt jetzt nur als `name@sha256:...` ins
  Paket oder wenn es auf diesem Rechner gebaut wurde; ein Tag wird mit Grund abgelehnt, ein fehlendes festgelegtes
  Image nur über seinen Digest gezogen, und ein fehlgeschlagener Export bricht das Paket ab.
- `2026-10-12 06:03 UTC` · `v3.1.0` **Deployments leiten nie den MCP-Protokollstrom weiter**: Ohne paramiko liefen `ssh` und `scp` mit der
  Standardeingabe des Frameworks, die über MCP-stdio der Protokollstrom ist (G25); sie bekommen jetzt
  `stdin=DEVNULL`.
- `2026-10-12 10:35 UTC` · `v3.1.0` **Der Kalibrierdatensatz eines Rezepts wird in einem Zug geprüft und benutzt**: `start_recipe_build` prüfte den
  sha256 des Datensatzes beim Festschreiben des Aufrufs, aber der Build öffnete den Pfad später erneut, sodass eine
  dazwischen ausgetauschte Datei benutzt wurde. Die Build-Engine öffnet die Datei jetzt einmal (nie über einen Link),
  kopiert ihre Bytes in den eigenen Ordner des Builds, während sie sie hasht, und benutzt nur diese Kopie, und nur wenn
  ihr sha256 der ist, den das Rezept festlegt (eine RKNN-Beispielliste behält ihren Ordner, die geprüfte Liste wird
  über ihren eigenen Namen gelegt).
- `2026-10-12 10:35 UTC` · `v3.1.0` **Pfade mit Leerzeichen in Fehlern an eine KI oder die Person**: Ein Pfad mit einem Leerzeichen (ein Ordner wie
  `My Models` oder ein Home-Ordner, dessen Benutzername eines enthält) wurde am ersten Leerzeichen abgeschnitten,
  sodass die Bezeichnung falsch war und ein Stück des Benutzernamens oder des Host-Pfads übrig bleiben konnte. Pfade
  in Anführungszeichen, die Ordner des Frameworks und der Home-Ordner (auch unter seinem echten Pfad, wenn er ein
  Link ist) werden jetzt als Ganzes ersetzt, ein bekannter Ordner weiter hinten in einer Pfadliste
  (`/usr/bin:/home/...`) oder in einem Text in Anführungszeichen mit mehr als einem Pfad beginnt einen eigenen Pfad,
  und ein Leerzeichen setzt einen Pfad fort, wenn das nächste Wort klar dazugehört (oder, in einem bekannten Ordner,
  der längere Pfad existiert), sodass der Fehler nur eine Bezeichnung oder den Dateinamen nennt.

- `2026-10-12 18:24 UTC` · `v3.1.0` **Kein Rich Text für nicht vertrauenswürdigen Text im Chat-Bereich und in den Fenstern, die er berührt**
  (Entwurf 5.2 R1-R7, SEC-M2): Jeder Text des Bereichs ist ein Label mit reinem Text (in `gui/chat_panel/` gibt es kein
  Rich-Text-Widget und keinen solchen Aufruf, ein Quelltext-Test prüft es, auch im Freigabe-Fenster, in den
  Einstellungsdialogen und im Hauptfenster); versteckte Zeichen erscheinen als Escape-Folgen; ein Wert von außerhalb
  des Frameworks steht in Anführungszeichen und bleibt in seiner Zeile, sodass ein Dateiname nicht als Zeile des
  Frameworks auftreten kann; nichts ist inline anklickbar (eine Adresse öffnet sich nur nach einer Frage, die sie ganz
  zeigt); das Aussehen einer App kommt aus ihrer Aufrufer-Kennung, nie aus ihrem eigenen Namen, und eine App, die sich
  Ditto, das Framework oder das System nennt, wird als „nennt sich so“ gezeigt. Nur Zeilen von Ditto bekommen
  Dittos Bild, und ein Hinweis darauf, was eine App getan hat, steht unter dem vertrauenswürdigen Namen dieser App;
  ein Werkzeugname, den sich Dittos Modell ausgedacht hat, steht in Anführungszeichen, nie als Worte des Frameworks; Guillemets in KI-Text erscheinen als Escape-Folgen, sodass
  nur das Framework einen sprechenden Namen «so» schreibt. Meldungsfenster, Tooltips,
  Desktop-Benachrichtigungen und Beschriftungen von Schaltflächen der neuen und geänderten Fenster laufen über
  `gui/plain.py` (Meldungsfenster mit reinem Text, maskierte Tooltips, Benachrichtigungen ohne Markup-Zeichen, kein
  Tastenkürzel aus einem „&“ in einem Namen); keine Taste auf einem Chat-Eintrag gibt etwas frei oder klickt etwas.

## [3.0.0] - 2026-10-10
**Release für Reparatur, Sicherheit und MCP.** Die Build-Pipeline funktioniert wieder von Anfang bis Ende (mit
echten Konvertierungen geprüft), jede bekannte Schwachstelle in den Abhängigkeiten ist beseitigt, KI-Clients
können das Framework über das Model Context Protocol steuern, und Konvertierungs-Container laufen in einer
Sandbox.

### Hinzugefügt
- `2026-10-10 16:48 UTC` · `v3.0.0` **MCP-Server** (`llm-cli mcp serve`, offizielles SDK `mcp` 2.3.0, Spezifikation 2026-07-28): Claude Code,
  Claude Desktop oder VS Code können Targets auflisten, Capabilities prüfen, Builds starten und abbrechen, Logs und
  Artefakte lesen, die Wissensbasis durchsuchen, den Doctor ausführen und über Self-Healing-Vorschläge
  entscheiden. Standardmäßig über stdio; optional Streamable HTTP auf Loopback mit einem Bearer-Token je
  Benutzer. `llm-cli mcp config` gibt die Client-Einrichtung aus, `--write claude-desktop` trägt sie in Claude
  Desktop ein.
- `2026-10-10 16:48 UTC` · `v3.0.0` **Tool-Registry mit Berechtigungen und Audit-Log**, gemeinsam genutzt von Ditto und dem MCP-Server: typisierte
  Tools mit Risikostufen (Lesen, lokales Schreiben, extern, verboten), Berechtigungen, die einmal bei Dittos erster
  Einrichtung abgefragt werden (GUI-Dialog, `llm-cli ditto setup`, `llm-cli tools permissions`), Bestätigungen
  über MCP-Elicitation und ein HMAC-verkettetes Audit-Log (`llm-cli tools audit --verify`).
- `2026-10-10 16:48 UTC` · `v3.0.0` **Target-Capabilities** (Block `capabilities:` in `target.yml`, pydantic-Schema): Boards, Formate,
  Quantisierungen je Board, Standardwerte und Kalibrierungsbedarf. GUI, CLI, Build-Dienst und MCP-Tools bieten
  genau das an, was ein Target angibt, und prüfen genau das.
- `2026-10-10 16:48 UTC` · `v3.0.0` **Build-Dienst**: ein typisierter Einstiegspunkt für Builds (prüfen, starten, Status, abbrechen, Logs,
  Artefakte).
- `2026-10-10 16:48 UTC` · `v3.0.0` **`llm-cli doctor`**: deterministische Gesundheitsprüfungen (Docker, Speicherplatz, Targets, Sicherheit,
  Tool-Berechtigungen, Kalibrierungsdaten) mit Hinweisen zur Behebung, gestuften automatischen Korrekturen und
  JSON-Ausgabe (angelehnt an „Mojo“ in rag4ll).
- `2026-10-10 16:48 UTC` · `v3.0.0` **Kuratierter Kalibrierungstext** (`data/calibration`, MIT, mit Prüfsummen gesicherte Textsätze auf Deutsch,
  Englisch und zur Tool-Nutzung) für Importance Matrices.
- `2026-10-10 16:48 UTC` · `v3.0.0` **Build-Manifeste**: Jeder Build ergänzt `build_info.json` um seine Modelldateien und deren SHA256-Hashes; das
  Deployment-Fenster listet Builds anhand dieser Manifeste.
- `2026-10-10 16:48 UTC` · `v3.0.0` **Echter Build-Abbruch und Zeitlimits je Stufe**.
- `2026-10-10 16:48 UTC` · `v3.0.0` **SSH-Vertrauen bei der ersten Verbindung** (Trust on First Use): Fingerabdrücke von Host-Schlüsseln bestätigt
  der Benutzer, gespeichert werden sie in der eigenen `known_hosts` des Frameworks; ein Ed25519-Schlüssel des
  Frameworks wird einmalig auf dem Gerät installiert („Pairing“).
- `2026-10-10 16:48 UTC` · `v3.0.0` **Echte CI-Workflows** (Lint, Tests unter Ubuntu mit 3.11 bis 3.14 und unter Windows, bandit, pip-audit,
  Docker-Build und Smoke-Tests einschließlich der Sandbox) und Dependabot.
- `2026-10-10 16:48 UTC` · `v3.0.0` Unterstützung für Python 3.14; Zustandsordner je Benutzer `~/.llm-framework` (`LLM_FRAMEWORK_HOME`).

### Geändert
- `2026-10-10 16:48 UTC` · `v3.0.0` **Rockchip-Pipeline neu aufgebaut** und von Anfang bis Ende geprüft: llama.cpp v0.6.0 (GGUF einschließlich
  IQ-Typen und Importance Matrix), RKLLM-Toolkit 1.3.1 und RKNN-Toolkit2 2.3.2, jedes in einer eigenen venv;
  Modelle werden auf dem Host bereitgestellt (Hugging-Face-Repo oder lokaler Pfad), Verteilung nach Format
  `gguf`/`rkllm`/`rknn`, Standardwerte passend zum Board.
- `2026-10-10 16:48 UTC` · `v3.0.0` Image-Builds nutzen BuildKit, wenn es verfügbar ist, und melden die echte Ursache von Fehlern; die Images
  einzelner Builds werden nach dem Build entfernt.
- `2026-10-10 16:48 UTC` · `v3.0.0` Der Kalibrierungsdatensatz ist von der Importance Matrix getrennt (IMatrix nur für GGUF, der Datensatz geht
  direkt an RKLLM/RKNN).
- `2026-10-10 16:48 UTC` · `v3.0.0` Das gespeicherte Hugging-Face-Token erreicht die Builds (eine gemeinsame Build-Engine).
- `2026-10-10 16:48 UTC` · `v3.0.0` Relative Datenpfade werden gegen das Installationsverzeichnis aufgelöst, nicht gegen das Arbeitsverzeichnis.
- `2026-10-10 16:48 UTC` · `v3.0.0` Self-Healing: Vorschläge warten auf eine ausdrückliche Entscheidung (GUI-Dialog, CLI-Abfrage oder MCP-Tool);
  angewendet werden nur feste, vom Framework definierte Korrekturen (weniger Compile-Jobs, nachdem einem
  Image-Build der Arbeitsspeicher ausging, Aufräumen von Framework-Images); KI-Vorschläge sind nur Ratschläge.
- `2026-10-10 16:48 UTC` · `v3.0.0` Ditto: Fehler und Ablehnungen lösen Ausnahmen aus, statt als Antworten angezeigt zu werden; API-Schlüssel
  werden je Aufruf übergeben; Text aus der Wissensbasis, Logs und Probe-Dateien kommen als bereinigte, als nicht
  vertrauenswürdig markierte Blöcke in die Benutzernachricht.
- `2026-10-10 16:48 UTC` · `v3.0.0` Abhängigkeiten mit Hash-Pins aktualisiert (Poetry-2-Lock, `requirements*.txt`); `pyside6-essentials` statt des
  vollständigen PySide6; `pydantic` und `mcp` hinzugefügt.
- `2026-10-10 16:48 UTC` · `v3.0.0` Installer und Smoke-Test verlangen Python 3.11 bis 3.14.
- `2026-10-10 16:48 UTC` · `v3.0.0` Eine einzige Versionsquelle (`orchestrator.__version__`).
- `2026-10-10 20:56 UTC` · `v3.0.0` **Die Konfiguration wird nie mehr aus dem Arbeitsverzeichnis gelesen**: `LLM_FRAMEWORK_CONFIG_DIR`, dann
  `configs/` der Installation, dann `~/.llm-framework` (`framework.yml` im aktuellen Verzeichnis wird ignoriert).
- `2026-10-10 20:56 UTC` · `v3.0.0` Der Secrets-Speicher liegt im Ordner des Benutzers (`~/.llm-framework/secrets.store`, einmalig vom alten Ort
  herüberkopiert); der Schlüssel des Audit-Logs hat einen eigenen Keyring-Eintrag.
- `2026-10-10 20:56 UTC` · `v3.0.0` Capabilities: `default_board` (das Board, das die Build-Skripte verwenden, wenn keins angegeben ist), Aliasse
  für Quantisierungen je Format (z. B. `INT8` -> `Q8_0`), Board-Namen ohne Beachtung der Groß- und
  Kleinschreibung; CLI, Build-Dienst und GUI übergeben genau die Werte, die sie geprüft haben. IMatrix ohne eigenen
  Datensatz ist wieder gültig (mitgelieferter Kalibrierungstext).
- `2026-10-10 20:56 UTC` · `v3.0.0` `build start -o` wird gegen das Arbeitsverzeichnis aufgelöst, der konfigurierte Standard gegen die
  Installation; `deploy list-artifacts` und `deploy package` lesen die Build-Manifeste im konfigurierten
  Ausgabeordner.

### Entfernt
- `2026-10-10 16:48 UTC` · `v3.0.0` Die Abhängigkeiten LangChain, python-dotenv, pywin32 und winshell.
- `2026-10-10 16:48 UTC` · `v3.0.0` Das gespeicherte SSH-Passwort (`target_password`) und sein Menüeintrag: Geräte nutzen den Schlüssel des
  Frameworks.
- `2026-10-10 16:48 UTC` · `v3.0.0` Dittos generierte Füll-Kalibrierung (sie lud eine URL, die 404 liefert, und fiel auf wiederholte Sätze
  zurück).

### Behoben
- `2026-10-10 16:48 UTC` · `v3.0.0` Viele Abstürze und tote Pfade: Enum für den Build-Status, GUI-Builds, die stoppten, sobald ein Slot
  zurückkehrte, Healing-Dialog, Chatfenster (schickte jede Frage zweimal, stürzte mit PySide6 6.12 bei jeder
  Nachricht ab), Import des Modul-Assistenten, harte Abbrüche und Log-Stufen der CLI, Deployment von Ordnern und
  Archiven.
- `2026-10-10 16:48 UTC` · `v3.0.0` RKNN: Datensatz-Mounts ersetzen nicht mehr den Modell-Mount; JSON-Datensätze behalten ihre Endung; veraltete
  Artefakte anderer Boards werden nie ausgeliefert.
- `2026-10-10 16:48 UTC` · `v3.0.0` Neustartschleife des Entrypoints, wenn der Host-Benutzer root ist; Prüfsummen mit Windows-Zeilenenden.
- `2026-10-10 20:56 UTC` · `v3.0.0` Der Abbruch eines Builds kann nicht mehr von einer späteren Stufe rückgängig gemacht werden (Sicherheitsscan,
  Image-Build und Stufen-Container werden gestoppt); nur echte Lese-Zeitüberschreitungen zählen als
  Zeitüberschreitung; ein erneuter Versuch nach einem Healing-Fix behält seine eigene Build-ID und sein Log; eine
  beschädigte Audit-Datenbank oder ein beschädigter Benutzerordner hindert das Framework nicht mehr am Start.
- `2026-10-10 00:00 UTC` · `v3.0.0` Audit-Log: entfernte neueste Einträge bleiben auch nach späteren Aufrufen erkennbar; keine falschen
  Manipulationsalarme nach einem fehlgeschlagenen Commit, einem fehlgeschlagenen Schreiben der Ankerdatei oder
  einem Eintrag mit einem anderen Schlüssel; das Audit-Log wird weitergeführt, nachdem die Datenbank beiseitegelegt
  wurde; `llm-cli tools audit --archive` beginnt eine neue Kette und lässt die alte prüfbar.
- `2026-10-10 00:00 UTC` · `v3.0.0` Secrets: der Speicher einer früheren Version wird genau einmal übernommen (auch in einen bestehenden Speicher im
  Benutzerordner), und ein beschädigter wird gemeldet; ein laufender MCP-Server sieht Secrets, die ein anderer
  Prozess hinzugefügt oder gelöscht hat; nichts wird mehr in das Arbeitsverzeichnis geschrieben (Audit-Log der
  Secrets, Modellordner).
- `2026-10-10 00:00 UTC` · `v3.0.0` Tool-Berechtigungen: eine tief verschachtelte Berechtigungsdatei oder ein Link, dessen Ziel fehlt, verweigert
  jedes Tool, wie andere Schäden auch.
- `2026-10-10 00:00 UTC` · `v3.0.0` MCP: ein ausdrückliches „Nein“ bleibt endgültig, auch wenn sich die Berechtigungen inzwischen ändern; jede
  Ablehnung wird im Audit-Log festgehalten; Fehler beim Schreiben der Claude-Desktop-Konfiguration werden ohne
  Traceback gemeldet; `XDG_CONFIG_HOME` wird unter Linux beachtet; `-v` schreibt keine Log-Zeilen mehr in den
  Protokollkanal.
- `2026-10-10 00:00 UTC` · `v3.0.0` Builds: ein abgebrochener Build hinterlässt kein Manifest und kein Archiv; ein fertiger Build gibt seinen Slot
  frei, bevor sein Endzustand sichtbar wird; Links im Ausgabeordner werden nie verfolgt; die GUI sendet für ein
  Target ohne Capabilities kein Board, außer es wurde eines eingetippt.

### Sicherheit
- `2026-10-10 16:48 UTC` · `v3.0.0` **Konvertierungs-Container in der Sandbox**: Host-Benutzer statt root, kein Netzwerk, keine Capabilities,
  no-new-privileges, schreibgeschütztes Image-Dateisystem, Grenzen für Prozesse und Arbeitsspeicher.
- `2026-10-10 16:48 UTC` · `v3.0.0` Crawler: SSRF-Schutz mit Verbindungs-Pinning, das gegen DNS-Rebinding sicher ist, robots.txt nach RFC 9309,
  Grenzen für Weiterleitungen und Anfragen.
- `2026-10-10 16:48 UTC` · `v3.0.0` Modulerzeugung: strenge Prüfung von Namen, Images, Paketen, Flags und Shell-Code (Sperrliste, `bash -n`),
  Beschränkung auf `targets/`, kein Überschreiben bestehender Targets.
- `2026-10-10 16:48 UTC` · `v3.0.0` Chat-Ausgaben werden maskiert; Links öffnen sich erst nach Bestätigung.
- `2026-10-10 16:48 UTC` · `v3.0.0` Das Entpacken von Archiven blockiert Path Traversal, Links und Gerätedateien; Secrets werden in Logs
  geschwärzt.
- `2026-10-10 16:48 UTC` · `v3.0.0` pip-audit meldet keine bekannten Schwachstellen (vorher 279); GitHub Actions sind per Commit-SHA gepinnt.
- `2026-10-10 20:56 UTC` · `v3.0.0` Ein Projektordner kann die Einstellungen eines darin gestarteten MCP-Servers nicht mehr ändern (z. B. die
  Quell-Repositories der Build-Toolchain).
- `2026-10-10 20:56 UTC` · `v3.0.0` Ein beschädigter Secrets-Speicher wird nie überschrieben; Secrets werden atomar mit den Rechten 0600
  geschrieben.
- `2026-10-10 20:56 UTC` · `v3.0.0` Audit-Log: eine Schreibtransaktion je Eintrag (keine verzweigten Ketten bei mehreren Prozessen), eine
  Schlüssel-ID je Log, eine Ankerdatei, die entfernte neueste Einträge aufdeckt.
- `2026-10-10 20:56 UTC` · `v3.0.0` Eine beschädigte Datei mit Tool-Berechtigungen verweigert jedes Tool, statt auf lockerere Standardwerte
  zurückzufallen.
- `2026-10-10 20:56 UTC` · `v3.0.0` MCP: Bestätigungen zeigen jedes Argument vollständig (zu lang: abgelehnt), nur eine echte Antwort des Benutzers
  zählt als Zustimmung, abgelehnte und abgebrochene Aufrufe werden im Audit-Log festgehalten, Client-Snippets
  sind korrekt gequotet, und die Sicherungskopie der Claude-Desktop-Konfiguration ist privat.
- `2026-10-10 00:00 UTC` · `v3.0.0` Der Startbefehl des MCP-Servers, der in Client-Konfigurationen geschrieben wird, importiert nie Code aus dem
  Ordner, in dem der Client ihn startet (`python -P`); Snippets für Windows sind für cmd und PowerShell gequotet;
  unsichtbare und kombinierende Zeichen in Bestätigungstexten werden maskiert angezeigt; Fehlermeldungen von Tools
  werden geschwärzt, bevor sie einen Client erreichen.
- `2026-10-10 22:50 UTC` · `v3.0.0` **Secret-Scan** (`scripts/secret_scan.py`, nur Standardbibliothek): API-Schlüssel von Anbietern, Tokens,
  private Schlüssel, Zertifikate und Dateien mit Zugangsdaten werden von einem pre-commit- und einem
  pre-push-Hook (`make hooks`) und von einem CI-Job über die gesamte Historie abgewiesen. Persönliche
  Zeichenketten (E-Mail-Adresse, Benutzername) kommen in die nie committete Datei `.git/info/secret-patterns`;
  Funde werden geschwärzt ausgegeben.

## [2.4.0] - 2026-01-14
**Rekonstruierter Eintrag.** Die Versionen 2.0 bis 2.4 entstanden ohne Changelog-Einträge; diese Zusammenfassung
stammt aus den Kopfzeilen der Quelldateien und der Git-Historie (2025-12-13 bis 2026-01-14).

### Hinzugefügt
- `2026-01-14 00:00 UTC` · `v2.4.0` Self-Healing-Manager (Regex-Heuristiken plus KI-Analyse von Build-Logs).
- `2026-01-14 00:00 UTC` · `v2.4.0` Offline-Modus für Ditto mit kleinen lokalen Modellen, Telemetrie (Opt-in), Updater, Community-Hub.
- `2026-01-14 00:00 UTC` · `v2.4.0` IMatrix „Smart Calibration“ für die GGUF-Quantisierung.
- `2026-01-14 00:00 UTC` · `v2.4.0` Eine einzige Quelle der Wahrheit für Projektquellen (`configs/project_sources.yml`, `SSOT_ARCHITECTURE.md`,
  `validate_ssot.py`, `sync_ssot.py`).
- `2026-01-14 00:00 UTC` · `v2.4.0` Deutsche Stimmmodelle (GLaDOS, Thorsten) im Quellenkatalog; Transparenz-Manager (experimentell).

### Geändert
- `2026-01-14 00:00 UTC` · `v2.4.0` Container-Images zentral konfigurierbar; Sicherheitshärtung der GUI-Fenster.

## [1.7.0] - 2025-12-10
**Hardware- und Deployment-Update.** Schließt die Lücke zwischen Build und Betrieb mit einem Deployment-Manager
ohne zusätzliche Abhängigkeiten und voller Unterstützung für Intel-Hardware.

### Hinzugefügt
- `2025-12-10 00:00 UTC` · `v1.7.0` **Deployment-Manager:** Integrierter SSH/SCP-Client, um Artefakte direkt auf Edge-Geräte zu übertragen. Mit
  einem Modus „Zero-Dependency“ (nutzt Programme des Systems oder Paramiko) und einer Ping-Schleife „Network
  Guard“ für eine stabile Verbindung.
- `2025-12-10 00:00 UTC` · `v1.7.0` **Intel-Ökosystem:** Volle Unterstützung für Intel IPEX-LLM und OpenVINO. `hardware_probe` erkennt jetzt
  Intel-Arc-GPUs, iGPUs und NPU-Beschleuniger (Meteor Lake).
- `2025-12-10 00:00 UTC` · `v1.7.0` **Live-Überwachung:** Anzeige der CPU- und RAM-Auslastung des Build-Containers in Echtzeit direkt in der GUI
  (ersetzt externe Werkzeuge wie `ctop`).
- `2025-12-10 00:00 UTC` · `v1.7.0` **Visuelle Identität:** „Ditto“ erwacht zum Leben! Dynamische Avatar-Zustände im Assistenten (Denken, Lesen,
  Erfolg, Fehler) verbessern das Benutzererlebnis.
- `2025-12-10 00:00 UTC` · `v1.7.0` **Automatische Dokumentation:** Der Builder erzeugt jetzt automatisch eine `Model_Card.md` mit SHA256-Hashes
  und einer Gebrauchsanleitung, gebündelt im ZIP „Golden Artifact“.

### Geändert
- `2025-12-10 00:00 UTC` · `v1.7.0` **Hardware-Probe:** `hardware_probe.sh` und `.ps1` stark erweitert, um die Flags AVX512-VNNI und AMX zu
  erkennen, die für die Intel-Optimierung wesentlich sind.
- `2025-12-10 00:00 UTC` · `v1.7.0` **GUI:** Schaltfläche „Deploy“ im Hauptfenster (aktiv nach einem erfolgreichen Build) und ein sicherer
  `DeploymentDialog`, der Zugangsdaten nur im RAM hält.
- `2025-12-10 00:00 UTC` · `v1.7.0` **Builder:** Behandlung der Artefakte aktualisiert, um Modelldateien deterministisch zu erkennen und ein
  standardisiertes ZIP-Paket („Golden Artifact“) zu erzeugen.

## [1.6.0] - 2025-12-06
**Deep-Ingest-Release.** Befähigt den KI-Agenten „Ditto“, externe Dokumentations-Websites und PDFs rekursiv zu
crawlen, zu filtern und daraus zu lernen.

### Hinzugefügt
- `2025-12-06 00:00 UTC` · `v1.6.0` **Deep-Crawler-Engine:** Integrierter rekursiver URL-Loader auf Basis von `LangChain`, um ganze
  Dokumentations-Websites zu verarbeiten (nicht nur einzelne Seiten).
- `2025-12-06 00:00 UTC` · `v1.6.0` **PDF-Intelligenz:** Natives Einlesen von PDFs mit `pypdf`, damit Ditto Datenblätter und technische Handbücher
  lesen kann.
- `2025-12-06 00:00 UTC` · `v1.6.0` **Intelligentes Filtern:** Spracherkennung (nicht englische Inhalte werden ignoriert) und Entfernen von
  Navigation und Fußzeilen für saubereres Wissen.
- `2025-12-06 00:00 UTC` · `v1.6.0` **Wissens-Snapshots:** Der Modulgenerator extrahiert gelerntes Wissen jetzt automatisch aus Qdrant und bündelt
  es als `knowledge.json` im Target-Modul, damit es geteilt werden kann.
- `2025-12-06 00:00 UTC` · `v1.6.0` **GUI-Dialoge:** Neuer `URLInputDialog`, um Dokumentations-Links gesammelt hinzuzufügen, mit Einstellungen für
  Crawl-Tiefe und Seitenlimit.
- `2025-12-06 00:00 UTC` · `v1.6.0` **Rechtliche Vorgaben:** Verpflichtende Beachtung von „Robots.txt“ und ein Kontrollkästchen mit Haftungshinweis
  vor dem Crawlen.

### Geändert
- `2025-12-06 00:00 UTC` · `v1.6.0` **Ablauf im Assistenten:** Schritt „Deep Ingest“ mit Live-Fortschrittsprotokoll in den Assistenten zur
  Modulerstellung integriert.
- `2025-12-06 00:00 UTC` · `v1.6.0` **RAG-Manager:** `ingest_url` erweitert, um Ergebnisse des rekursiven Crawlens und PDF-Streams zu verarbeiten.
- `2025-12-06 00:00 UTC` · `v1.6.0` **Config-Manager:** Einstellungen für `crawler_max_depth`, `crawler_max_pages` und den Eingabeverlauf
  hinzugefügt.

## [1.5.0] - 2025-12-01
**Expert-Knowledge-Release.** Macht den KI-Agenten „Ditto“ mit lokaler RAG-Technik von einem passiven Leser zu
einem aktiven Expertensystem.

### Hinzugefügt
- `2025-12-01 00:00 UTC` · `v1.5.0` **Lokales RAG (experimentell):** Einbindung der Vektordatenbank Qdrant, um semantische Suche über
  Hardware-Dokumentation statt naivem Scraping zu ermöglichen.
- `2025-12-01 00:00 UTC` · `v1.5.0` **Dynamische Sidecar-Architektur:** Qdrant läuft als Container bei Bedarf. Er wird nur heruntergeladen und
  gestartet, wenn der Benutzer die „Knowledge Base“ ausdrücklich einschaltet, um Ressourcen zu sparen.
- `2025-12-01 00:00 UTC` · `v1.5.0` **Community Brain:** Neuer Ablauf, um indexierte Wissens-Snapshots über Git zu teilen. Benutzer können von der
  Community kuratierte Wissenspakete (`community/knowledge/*.json`) für Wissen ohne Internetverbindung
  importieren.
- `2025-12-01 00:00 UTC` · `v1.5.0` **RAGManager:** Neue Kernkomponente (`orchestrator/Core/rag_manager.py`) für das Einlesen von Dokumenten, das
  Zerlegen in Abschnitte (Chunking) und die Vektorsuche.

### Geändert
- `2025-12-01 00:00 UTC` · `v1.5.0` **Ditto-Agent:** Logik von `_fetch_documentation` aktualisiert, damit Ergebnisse der Vektorsuche Vorrang vor dem
  Herunterladen roher URLs haben, für mehr Präzision bei der Modulerzeugung.
- `2025-12-01 00:00 UTC` · `v1.5.0` **DockerManager:** Logik ergänzt, um den Container `llm-qdrant` je nach Benutzerkonfiguration dynamisch zu
  starten und zu stoppen.
- `2025-12-01 00:00 UTC` · `v1.5.0` **GUI:** Schalter „Enable Local Knowledge Base“ im Dialog der KI-Einstellungen hinzugefügt.

### Sicherheit
- `2025-12-01 00:00 UTC` · `v1.5.0` **Datenschutz:** Vektordaten bleiben streng lokal (127.0.0.1). Es wird kein externer Vektorspeicher in der Cloud
  verwendet.
- `2025-12-01 00:00 UTC` · `v1.5.0` **Bereinigung:** Export-Werkzeuge für Community-Wissen entfernen automatisch mögliche sensible Pfade oder
  API-Schlüssel, bevor Snapshots erstellt werden.

## [1.4.0] - 2025-11-30
**Smart-Calibration-Release.** Führt eine kontextbewusste Quantisierungs-Pipeline mit Human-in-the-Loop-Prüfung
ein, um auf NPU-Targets eine Modellqualität auf Enterprise-Niveau sicherzustellen.

### Hinzugefügt
- `2025-11-30 00:00 UTC` · `v1.4.0` **Smart Calibration:** Automatischer Ablauf, der erkennt, ob ein Modell Kalibrierungsdaten braucht (z. B. INT8),
  und sie erzeugt oder auswählt.
- `2025-11-30 00:00 UTC` · `v1.4.0` **DatasetManager:** Neue Kernkomponente (`orchestrator/Core/dataset_manager.py`) für deterministische
  Domänenerkennung und die Prüfung von Datensätzen.
- `2025-11-30 00:00 UTC` · `v1.4.0` **Human-in-the-Loop:** `DatasetReviewDialog` hinzugefügt, damit Benutzer KI-erzeugte Kalibrierungsdaten vor dem
  Build prüfen und bearbeiten können.
- `2025-11-30 00:00 UTC` · `v1.4.0` **Ditto-KI-Upgrade:** Dittos Fähigkeiten erweitert, synthetische domänenspezifische Trainingsdaten (Code, Chat,
  Medizin) auf Basis des SSOT-Wissens zu erzeugen.

### Geändert
- `2025-11-30 00:00 UTC` · `v1.4.0` **Build-Pipeline:** `builder.py` und `docker_manager.py` aktualisiert, um Kalibrierungsdatensätze
  (`dataset.json`) in den Build-Container einzubringen.
- `2025-11-30 00:00 UTC` · `v1.4.0` **Rockchip-Module:** `rkllm_module.sh` und `rknn_module.sh` (und ihre Python-Wrapper) aktualisiert, damit sie
  externe Kalibrierungsdatensätze annehmen und für eine genauere Quantisierung nutzen.
- `2025-11-30 00:00 UTC` · `v1.4.0` **GUI:** Das `MainWindow` fragt jetzt gezielt nach Datensätzen, wenn empfindliche Quantisierungsmodi
  (INT8/W8A8) gewählt werden.
- `2025-11-30 00:00 UTC` · `v1.4.0` **Richtlinie:** Heuristisches Raten von Modell-Domänen entfernt; stattdessen strenge Metadatenprüfungen oder
  Rückfragen beim Benutzer.

## [1.3.0] - 2025-11-29
**Production-Ready-Release.** Konzentriert sich auf vollständige Internationalisierung, Sicherheitshärtung und
darauf, den Kreis zwischen GUI und Build-Engine zu schließen.

### Hinzugefügt
- `2025-11-29 00:00 UTC` · `v1.3.0` **I18n-Unterstützung:** Vollständige englische und deutsche Lokalisierung für GUI und Assistent.
- `2025-11-29 00:00 UTC` · `v1.3.0` **LocalizationManager:** Zentraler Dienst für den dynamischen Sprachwechsel
  (`orchestrator/utils/localization.py`).
- `2025-11-29 00:00 UTC` · `v1.3.0` **GUI-Erweiterungen:**
    - Neue Auswahllisten für **Task** (LLM, Voice, VLM) und **Quantisierung** (INT8, INT4, FP16).
    - Kontrollkästchen **„Use GPU“** für NVIDIA-Passthrough hinzugefügt.
    - Dialog zur Sprachauswahl beim ersten Start integriert.
    - **SecretsManager:** AES-256-Verschlüsselung für sensible API-Schlüssel.

### Geändert
- `2025-11-29 00:00 UTC` · `v1.3.0` **Refactoring:** Textressourcen im `LocalizationManager` zentralisiert.
- `2025-11-29 00:00 UTC` · `v1.3.0` **Abhängigkeiten:** `litellm`, `rich`, `psutil` und `cryptography` zu den Kernabhängigkeiten hinzugefügt.
- `2025-11-29 00:00 UTC` · `v1.3.0` **Docker:** Statische Builder-Dienste zugunsten dynamisch gestarteter Container entfernt.

## [1.2.0] - 2025-11-29
**AI-Integration-Release.** Führt den Ditto-Agenten für automatische Hardware-Erkennung und Target-Erzeugung ein.

### Hinzugefügt
- `2025-11-29 00:00 UTC` · `v1.2.0` **Ditto-KI-Agent:** Automatische Analyse von Hardware-Probes und Abruf von Dokumentation aus dem SSOT.
- `2025-11-29 00:00 UTC` · `v1.2.0` **Smart Dispatcher:** Dynamische `build.sh`-Vorlage, die nach Task und Hardware verzweigt.
- `2025-11-29 00:00 UTC` · `v1.2.0` **Vorlagen:** Vorlagen `rkllm_module` und `rknn_module` für die Unterstützung der Rockchip-NPU hinzugefügt.
- `2025-11-29 00:00 UTC` · `v1.2.0` **Sicherheit:** `trivy-infra-scanner` für die automatische Schwachstellenprüfung der Container hinzugefügt.
- `2025-11-29 00:00 UTC` · `v1.2.0` **NetworkGuard:** Robuste Verbindungsprüfungen und sichere Downloads.

### Geändert
- `2025-11-29 00:00 UTC` · `v1.2.0` **Hardware-Probe:** Erkennung unter Windows über die native API (C#-Injection) gehärtet, für zuverlässige
  CPU-Flags.
- `2025-11-29 00:00 UTC` · `v1.2.0` **Pipeline:** Erzeugungslogik in Python von den Bash-Skripten entkoppelt.

## [1.1.0] - 2025-11-28
**Architektur-Refactoring.** Entkoppelt den Kern-Builder von targetspezifischer Logik, um universelle
Cross-Kompilierung zu ermöglichen.

### Geändert
- `2025-11-28 00:00 UTC` · `v1.1.0` **Architektur:** Fest codierte `TargetArch`-Enums entfernt; der Builder ist jetzt unabhängig vom Target.
- `2025-11-28 00:00 UTC` · `v1.1.0` **Clean Code:** Eingebetteten Python-Code aus Bash-Skripten in eigenständige Dateien ausgelagert.
- `2025-11-28 00:00 UTC` · `v1.1.0` **Builder:** Auf dynamisches Einhängen von Volumes für die Modulausführung umgestellt.

### Behoben
- `2025-11-28 00:00 UTC` · `v1.1.0` **Stabilität:** Typfehler mit list/set im Windows-Installer behoben.
- `2025-11-28 00:00 UTC` · `v1.1.0` **Cross-Kompilierung:** Fehlende Cross-Compiler (`gcc-aarch64`) in den Docker-Vorlagen ergänzt.

## [1.0.0] - 2025-11-20
**Erstes Release.** Legt die Grundstruktur des Frameworks und eine grundlegende Rockchip-Unterstützung an.

### Hinzugefügt
- `2025-11-20 00:00 UTC` · `v1.0.0` Grundstruktur des Frameworks (Orchestrator, Builder, Docker-Manager).
- `2025-11-20 00:00 UTC` · `v1.0.0` Grundlegende Unterstützung für die Cross-Kompilierung für Rockchip RK3588/RK3566.
- `2025-11-20 00:00 UTC` · `v1.0.0` Einstiegspunkte für CLI (`llm-cli`) und GUI (`llm-gui`).

[3.4.0]: https://github.com/Smilez1985/LLM_Cross-Compiler_Framework/compare/v3.3.0...v3.4.0
[3.3.0]: https://github.com/Smilez1985/LLM_Cross-Compiler_Framework/compare/v3.2.0...v3.3.0
[3.2.0]: https://github.com/Smilez1985/LLM_Cross-Compiler_Framework/compare/v3.1.0...v3.2.0
[3.1.0]: https://github.com/Smilez1985/LLM_Cross-Compiler_Framework/compare/v3.0.0...v3.1.0
[3.0.0]: https://github.com/Smilez1985/LLM_Cross-Compiler_Framework/compare/v2.4.0...v3.0.0
[2.4.0]: https://github.com/Smilez1985/LLM_Cross-Compiler_Framework/compare/v1.7.0...v2.4.0
[1.7.0]: https://github.com/Smilez1985/LLM_Cross-Compiler_Framework/compare/v1.6.0...v1.7.0
[1.6.0]: https://github.com/Smilez1985/LLM_Cross-Compiler_Framework/compare/v1.5.0...v1.6.0
[1.5.0]: https://github.com/Smilez1985/LLM_Cross-Compiler_Framework/compare/v1.4.0...v1.5.0
[1.4.0]: https://github.com/Smilez1985/LLM_Cross-Compiler_Framework/compare/v1.3.0...v1.4.0
[1.3.0]: https://github.com/Smilez1985/LLM_Cross-Compiler_Framework/compare/v1.2.0...v1.3.0
[1.2.0]: https://github.com/Smilez1985/LLM_Cross-Compiler_Framework/compare/v1.1.0...v1.2.0
[1.1.0]: https://github.com/Smilez1985/LLM_Cross-Compiler_Framework/compare/v1.0.0...v1.1.0
[1.0.0]: https://github.com/Smilez1985/LLM_Cross-Compiler_Framework/releases/tag/v1.0.0
