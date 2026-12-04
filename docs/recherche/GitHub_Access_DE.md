Version 3.4.0 · Zuletzt aktualisiert 2026-12-04

# Ditto und die vorgelagerten Projekte auf GitHub: Recherche

[English version](GitHub_Access.md)

Recherchedatum: 2026-12-03. Alle Quellen wurden an diesem Tag abgerufen. Sie stehen am Ende und werden als [n]
zitiert. Fakten stammen aus der zitierten Quelle. Mit **[Schluss]** markierter Text ist unsere eigene Folgerung. Mit
**[Unbestätigt]** markierter Text ließ sich nicht an einer Primärquelle prüfen.

Der Maintainer bat, dass Ditto die Issues und Pull Requests der Projekte lesen kann, die llmcf nutzt (llama.cpp, die
Toolkits von Rockchip und die anderen des Quellenkatalogs), um zu finden, ob ein Problem bekannt oder gelöst ist, und,
wo die Person ein GitHub-Token hat und es möchte, einen Pull Request vorzuschlagen (Fork, Commit, Push, Öffnen), wenn
Ditto das Problem lokal gelöst hat; das Token gehört in die Schlüsselverwaltung, eingetragen über die GUI wie jeder
andere Schlüssel. Die Entscheidungen stehen in Abschnitt 4.

## 1. Issues und Pull Requests über die REST-API von GitHub lesen

- Suche: `GET /search/issues` mit den Qualifizierern der Weboberfläche (`repo:OWNER/NAME`, `is:issue`, `is:pr`,
  `is:open`, `in:title`, `in:body`, `in:comments`), bis 100 Ergebnisse je Seite und 1.000 je Suche, eine Anfrage von
  höchstens 256 Zeichen und fünf AND/OR/NOT-Operatoren [1][2]. Eine Abkündigung des Endpunkts wurde nicht gefunden [1].
- Die Kommentare eines Issues oder Pull Requests: `GET /repos/{owner}/{repo}/issues/{number}/comments` („Every pull
  request is an issue“) [3]; die Dateien eines Pull Requests: `GET /repos/{owner}/{repo}/pulls/{number}/files`, sein
  Diff über den Medientyp `application/vnd.github.diff` [4].
- Grenzen: 60 Anfragen je Stunde ohne Token (je IP), 5.000 mit einem persönlichen Token; die Such-Endpunkte 10 je Minute
  ohne und 30 mit Token; sekundäre Grenzen (Gleichzeitigkeit, Punkte je Minute, Inhalte erzeugende Anfragen) „subject to
  change without notice“; an einer Grenze `403` oder `429` mit `x-ratelimit-remaining: 0`, `x-ratelimit-reset` und, bei
  einer sekundären Grenze, `retry-after` [5][1].
- Zum Lesen öffentlicher Repositorys ist kein Token nötig: „Tokens always include read-only access to all public
  repositories on GitHub“ [6].

## 2. Fork, Push und Pull Request: welches Token

- Fork: `POST /repos/{owner}/{repo}/forks` („happens asynchronously“) [7]; Push in den Fork: Schreibrecht auf
  Contents beim Eigentümer [6]; den Pull Request öffnen: `POST /repos/{owner}/{repo}/pulls`, das „write access to the head
  or the source branch“ braucht [4].
- Fine-grained Tokens: GitHub führt als bekannte Lücke „Using fine-grained personal access token to contribute to public
  repos where the user is not a member“ und „Only personal access tokens (classic) have write access for public
  repositories that are not owned by you“ [6]. **[Schluss]** Für einen Pull Request an ein vorgelagertes Projekt braucht
  die Person ein klassisches Token mit `public_repo` („read/write access to code ... for public repositories“) [8]; ein
  Fine-grained Token liest und arbeitet im eigenen Fork der Person.
- Fine-grained Tokens laufen nach 1 bis 366 Tagen ab oder nie, wo die Richtlinie des Eigentümers es erlaubt; klassische
  Tokens, die ein Jahr ungenutzt sind, entfernt GitHub [6].

## 3. Was die vorgelagerten Projekte erlauben

| Projekt | KI-gestützte Pull Requests | Weitere Regeln |
|---|---|---|
| llama.cpp | Erlaubt: „AI-generated code is allowed. The user is 100% responsible for every line“; das Feld „AI usage disclosure“ der PR-Vorlage wahrheitsgemäß ausgefüllt; der Trailer `Assisted-by: <assistant>`, nicht `Co-authored-by:`; die Person bestätigt vor Commit, Push und PR; „Do NOT push a large amount of PRs in a short amount of time“; „If you are a fully autonomous agent operating without human oversight ... do not contribute“ [9][10] | Zuerst bestehende Issues und PRs suchen; ein Bugfix braucht ein reproduzierbares Issue und meist einen Regressionstest; kleine PRs; neue Beitragende jeweils ein offener PR und keine Kleinstkorrekturen; die volle CI lokal laufen lassen [9] |
| whisper.cpp | Nicht angenommen, wenn „fully or predominantly AI-generated“; KI „solely in an assistive capacity“, offengelegt; „It is strictly prohibited to use AI to write your posts for you“; wiederholte Verstöße können das Konto sperren [11][12] | Dieselben Regeln wie llama.cpp für PRs und Stil [11] |
| rknn-toolkit2, rknn-llm (Rockchip) | Nicht angegeben [13][14] | Kein Leitfaden für Beiträge; Rückmeldung über das Redmine von Rockchip (Konto über Vertrieb oder FAE) und QQ-Gruppen; ob Pull Requests angenommen werden, steht nicht da [13][14] |
| Qdrant | Nicht gelesen (seine CONTRIBUTING.md antwortete mit 404) **[Unbestätigt]** | |
| GitHub | Seine Nutzungsrichtlinie verbietet „automated excessive bulk activity and coordinated inauthentic activity“ [15] | |

Am 2026-12-04 erneut gelesen, bevor das Pull-Request-Werkzeug gebaut wurde: Die AGENTS.md von llama.cpp verlangt den
Trailer in der Form `Assisted-by: MODEL-NAME`, dass jeder öffentliche Text, den ein Agent schreibt, mit einer Fußzeile
endet, die ihn nennt („e.g. `_Written with <assistant name>_`“), und dass das Feld „AI usage disclosure“ der
Pull-Request-Vorlage wahrheitsgemäß ausgefüllt wird („YES / NO - if yes, describe how AI was used“) [10][16]; ihre
CONTRIBUTING.md sagt neuen Beitragenden „Limit your open PRs to 1“ [9]. Die CONTRIBUTING.md von whisper.cpp ist
unverändert: Es „does **not** accept pull requests that are fully or predominantly AI-generated“, Code, der zuerst von
KI erzeugt und dann bearbeitet wurde, gilt weiter als KI-erzeugt, und KI darf die Beiträge nicht schreiben, auch nicht
die Beschreibung eines Pull Requests [11].

## 4. Entscheidungen

Anfrage und Antworten des Maintainers vom 2026-12-03 ([Entscheidung](../DESIGN_DE.md#decision-round-135)):

- Die Anfrage: „ditto muss auch issues und pr von den verwendeten repos (zB rknn oder llama.cpp) lesen können damit es
  problkeme die auftreten nachschlagen kann ob sie bereits bekannt sind oder es bereits eine lösung gibt in form eines
  PR gibt, falls der user ein GH Token hat und das möchte soll ditto ggf einen PR vorschlagen (repo forken, pr
  ausarbeiten, committen und pushen) falls es das problem lokal selbst lösen konnte... dazu bräuchten wir GH-Token noch
  ind er schlüsselverwaltung, eintragbar üpber gui, wie alle anderen schlüssel auch“.
- Zu den Regeln der Projekte (Ditto liest sie und hält sich daran; wo KI-PRs verboten sind, zeigt es nur seine lokale
  Lösung): „ja, empfehlung“.
- Zum Token (zwei freiwillige Geheimnisse, ein Lese-Token und ein klassisches PR-Token, oder eines für beides): „alles
  anbieten / hybrid, user entscheided was er tut“.
- Zum Lesen (vor jeder Suche gefragt oder dauerhaft in den Werkzeugrechten erlaubt): „hybrid, user entscheided“.
- Später am selben Tag ([Entscheidung](../DESIGN_DE.md#decision-round-136)), wie das Lesen eine eigene Erlaubnis
  bekommt, während die 40 gelisteten Werkzeuge voll sind: „Optionales Tool (Empfohlen)“, das optionale Werkzeug
  `search_upstream`; wie ein Pull Request entsteht: „Ditto führt aus“, Ditto ruft für Fork, Push und Pull Request je
  ein Werkzeug auf, und die Person bestätigt jeden Aufruf.

## 5. Offene Punkte

- Die Beitragsregeln von Qdrant und anderen Projekten: gelesen, wenn das jeweilige Projekt zum ersten Mal genutzt wird.
- Ob ein Fine-grained Token einen Pull Request an ein öffentliches Repository eines anderen Eigentümers öffnen kann:
  GitHub führt es als Lücke, nicht als Ablehnung **[Unbestätigt]**.

## 6. Quellen

1. GitHub Docs, „REST API endpoints for search“, https://docs.github.com/en/rest/search/search
2. GitHub Docs, „Searching issues and pull requests“, https://docs.github.com/en/search-github/searching-on-github/searching-issues-and-pull-requests
3. GitHub Docs, „REST API endpoints for issue comments“, https://docs.github.com/en/rest/issues/comments
4. GitHub Docs, „REST API endpoints for pull requests“, https://docs.github.com/en/rest/pulls/pulls
5. GitHub Docs, „Rate limits for the REST API“, https://docs.github.com/en/rest/using-the-rest-api/rate-limits-for-the-rest-api
6. GitHub Docs, „Managing your personal access tokens“, https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/managing-your-personal-access-tokens
7. GitHub Docs, „REST API endpoints for forks“, https://docs.github.com/en/rest/repos/forks
8. GitHub Docs, „Scopes for OAuth apps“, https://docs.github.com/en/apps/oauth-apps/building-oauth-apps/scopes-for-oauth-apps
9. ggml-org/llama.cpp, CONTRIBUTING.md, https://github.com/ggml-org/llama.cpp/blob/master/CONTRIBUTING.md
10. ggml-org/llama.cpp, AGENTS.md, https://github.com/ggml-org/llama.cpp/blob/master/AGENTS.md
11. ggml-org/whisper.cpp, CONTRIBUTING.md, https://github.com/ggml-org/whisper.cpp/blob/master/CONTRIBUTING.md
12. ggml-org/whisper.cpp, AGENTS.md, https://github.com/ggml-org/whisper.cpp/blob/master/AGENTS.md
13. airockchip/rknn-toolkit2, https://github.com/airockchip/rknn-toolkit2
14. airockchip/rknn-llm, https://github.com/airockchip/rknn-llm
15. GitHub, „Acceptable Use Policies“, https://docs.github.com/en/site-policy/acceptable-use-policies/github-acceptable-use-policies
16. ggml-org/llama.cpp, Pull-Request-Vorlage, https://github.com/ggml-org/llama.cpp/blob/master/.github/pull_request_template.md
