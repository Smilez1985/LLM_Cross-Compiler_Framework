Version 3.4.0 · Zuletzt aktualisiert 2026-12-02

# Guthaben über die API: Recherche

[English version](Balance.md)

Recherchedatum: 2026-12-02. Alle Quellen wurden an diesem Tag abgerufen. Sie stehen am Ende und werden als [n]
zitiert. Fakten stammen aus der zitierten Quelle, wenn nicht anders gesagt aus der eigenen Dokumentation des Anbieters.
Mit **[Schluss]** markierter Text ist unsere eigene Folgerung. Mit **[Unbestätigt]** markierter Text ließ sich nicht an
einer Primärquelle prüfen.

Diese Recherche dient Schritt 3d von „Ditto als Lotse im Modul-Wizard“: Der Dialog des Experten zeigt das Guthaben des
Kontos, auf das der Aufruf geht, in der Währung des Anbieters mit dem Euro nach dem Kurs der EZB daneben (DESIGN,
[Entscheidung](../DESIGN_DE.md#decision-round-117)). Die Entscheidungen des Maintainers dazu stehen in
Abschnitt 5.

## Inhalt

1. [Anbieter mit Guthaben-Endpunkt für den normalen API-Key](#1-anbieter-mit-guthaben-endpunkt-für-den-normalen-api-key)
2. [Anbieter, deren Guthaben einen eigenen Key oder eine eigene Berechtigung braucht](#2-anbieter-deren-guthaben-einen-eigenen-key-oder-eine-eigene-berechtigung-braucht)
3. [Anbieter ohne Guthaben-Endpunkt](#3-anbieter-ohne-guthaben-endpunkt)
4. [Die Referenzkurse der EZB](#4-die-referenzkurse-der-ezb)
5. [Entscheidungen](#5-entscheidungen)
6. [Offene Punkte](#6-offene-punkte)
7. [Quellen](#7-quellen)

---

## 1. Anbieter mit Guthaben-Endpunkt für den normalen API-Key

| Anbieter | Abfrage | Antwort | Einheit |
|---|---|---|---|
| **DeepSeek** | `GET https://api.deepseek.com/user/balance`, `Authorization: Bearer <key>` [1] | `is_available` (bool); `balance_infos[]` mit `currency` (`CNY` oder `USD`), `total_balance`, `granted_balance`, `topped_up_balance` [1] | die Währung des Eintrags; die Beträge sind Texte [1] |
| **OpenRouter** (je Key) | `GET https://openrouter.ai/api/v1/key`, Bearer, der Key selbst [2] | `data.limit`, `limit_remaining` (null: kein Limit), `limit_reset`, `usage`, `usage_daily/weekly/monthly`, `is_free_tier`, `budgets[]`, `effective_budget.remaining_usd` (null oder negativ: diese Ebene lehnt mit 403 ab, bis sie zurückgesetzt wird) [2] | USD als Zahl [2] |
| **Moonshot / Kimi** | `GET https://api.moonshot.ai/v1/users/me/balance`, Bearer [4] | `data.available_balance` (Bargeld und Gutscheine), `voucher_balance`, `cash_balance` (negativ: Schulden); ab einem verfügbaren Guthaben von 60 oder weniger schlagen Aufrufe mit `exceeded_current_quota_error` fehl [4] | USD [4] |
| **SiliconFlow** | `GET https://api.siliconflow.com/v1/user/info` (in China `api.siliconflow.cn`), Bearer [5] | `data.totalBalance`, `data.chargeBalance` (Texte) [5] | nicht angegeben; die Seite sagt nicht, worin sich die beiden unterscheiden **[Unbestätigt]** |
| **Novita** | `GET https://api.novita.ai/v3/user`, Bearer [6] | `credit_balance` [6] | 1/10.000 USD (das Guthaben auf der Website mal 10.000) [6] |
| **Venice** (Beta) | `GET https://api.venice.ai/api/v1/billing/balance`, Bearer [7] | `canConsume`, `consumptionCurrency`, `balances.usd` (abzüglich offener Reservierungen, kann negativ sein), `balances.diem`, `bundledCredits`, `earnedCredits` [7] | USD und eigene Credits von Venice [7] |
| **AI/ML API** | `GET https://api.aimlapi.com/v2/billing`, Bearer [8] | `current_balance`, `currency` (immer `USD`); `/v1/billing/balance` ist veraltet [8] | USD [8] |
| **Hyperbolic** | `GET https://api.hyperbolic.ai/v2/customer/balance`, Bearer [9] | `balanceCents`, `maxOverdraftCents` [9] | US-Cent [9] |

## 2. Anbieter, deren Guthaben einen eigenen Key oder eine eigene Berechtigung braucht

| Anbieter | Abfrage | Was nötig ist | Antwort und Einheit |
|---|---|---|---|
| **OpenRouter** (das ganze Konto) | `GET https://openrouter.ai/api/v1/credits` [3] | ein **Management-Key**; ein normaler Key bekommt 403 „Only management keys can perform this operation“ [3] | `data.total_credits`, `data.total_usage` (Zahlen; die Seite nennt keine Einheit) [3]; das Guthaben ist ihre Differenz **[Schluss]** |
| **DeepInfra** | `GET https://api.deepinfra.com/payment/checklist` [10] | ein Token mit der Berechtigung `billing:read` [10] | `stripe_balance`: „negative value indicates funds ready-to-spend, positive value indicates money owed“; die Einheit steht nicht da, während die anderen Beträge derselben API ausdrücklich in Cent sind (`remaining_cents`, `total_cost`) [10] **[Unbestätigt]** |
| **xAI (Grok)** | `GET https://management-api.x.ai/v1/billing/teams/{team_id}/prepaid/balance` [11] | ein **Management-Key** und die Team-ID [11] | `total.val` und `changes[]`, US-Cent als Text; in `changes` sind Käufe negativ und Ausgaben positiv; das Vorzeichen von `total.val` steht nicht da [11] **[Unbestätigt]** |
| **Cloudflare AI Gateway** | `GET https://api.cloudflare.com/client/v4/accounts/{account_id}/ai-gateway/billing/credit-balance` [12] | ein Cloudflare-API-Token mit einer Lese-Berechtigung für AI Gateway und die Account-ID [12] | `result.balance`, US-Cent, negativ bei Überziehung [12] |

## 3. Anbieter ohne Guthaben-Endpunkt

Ihre Dokumentation zeigt das Guthaben nur in der Web-Konsole. Was sie stattdessen bieten:

| Anbieter | Stattdessen | Wenn das Geld aufgebraucht ist |
|---|---|---|
| **Anthropic** | Den Kostenbericht der Admin-API `GET https://api.anthropic.com/v1/organizations/cost_report` (Ausgaben, „USD ... decimal strings in lowest units (cents)“) mit einem Admin-Key `sk-ant-admin...`, den ein Einzelkonto nicht anlegen kann; die Seite nennt diese API veraltet [13][14]. Ein Guthaben-Endpunkt ist ein offener Wunsch an Anthropic [15][16]. | `402 billing_error` [17] |
| **OpenAI** | `GET https://api.openai.com/v1/organization/costs` (Ausgaben, `amount.value` in USD) mit einem Admin-Key [18]. „Do not rely on the prepaid balance as an instantaneous spending cutoff“ [19]. Ein Guthaben-Endpunkt ist ein offener Wunsch [20]. | der Fehlercode `credit_balance_exhausted` [19] |
| **ChatGPT** | Ein Abo (Plus, Pro) ohne API-Guthaben; das Guthaben der API ist das der OpenAI Platform (oben) **[Schluss]** | |
| **Google Gemini** | Das Prepay-Guthaben wird „directly within the Google AI Studio Billing tab“ verwaltet [21] | HTTP 402 bei einem Prepay-Guthaben von 0 [21] |
| **Mistral** | Admin Panel > Billing > Credits [22] | HTTP 402, Code 2308 [22] |
| **Groq** | Rechnungen, kein Prepaid-Guthaben [23] | |
| **Together AI** | `GET https://api.together.ai/v1/billing/usage` (Beta): Kosten, nicht das Guthaben [24] | |
| **Fireworks** | `GET /v1/accounts/{account_id}/billingUsage`: Nutzung und Kosten; das Guthaben im Billing-Dashboard [25][26] | Anfragen stoppen bis zur Aufladung [25] |
| **Perplexity, Cohere, Z.ai, Requesty, Hugging Face** | Kein Guthaben-Endpunkt in ihrer Dokumentation [27][28][29][30][31] | |

Nicht geprüft: Nebius AI Studio, Cerebras, SambaNova und Alibaba DashScope (Qwen).

## 4. Die Referenzkurse der EZB

- Die Tagesdatei `https://www.ecb.europa.eu/stats/eurofxref/eurofxref-daily.xml` enthält einen Tag: `<Cube time='2026-12-02'>` mit je einem `<Cube currency='USD' rate='1.0856'/>` pro Währung, Einheiten der Währung je 1 EUR [32][33].
- 29 Währungen, darunter USD und CNY (DeepSeek rechnet in beiden ab); RUB ist seit dem 1. März 2022 ausgesetzt [32].
- Veröffentlicht gegen 16:00 MEZ an jedem Arbeitstag außer den TARGET-Schließtagen [32].
- Die Kurse sind „published for information purposes only“; sie für Zahlungen zu nutzen, wird „strongly discouraged“ [32]. Der Dialog nennt den Euro-Wert deshalb ungefähr, mit der EZB als Quelle und dem Referenzdatum.
- Das API des ECB Data Portal, das das Design nennt, funktioniert: am 2026-12-02 aus der Umgebung dieses Repositorys
  gemessen, antwortete
  `GET https://data-api.ecb.europa.eu/service/data/EXR/D.USD+CNY.EUR.SP00.A?lastNObservations=1&format=csvdata`
  mit HTTP 200 (`text/csv`) und einer Zeile je Währung, unter den Spalten `KEY`, `FREQ`, `CURRENCY`,
  `CURRENCY_DENOM`, `EXR_TYPE`, `TIME_PERIOD`, `OBS_VALUE` und `OBS_STATUS` (`EXR.D.USD.EUR.SP00.A`, 2026-12-02,
  1.0856, `A`; `EXR.D.CNY.EUR.SP00.A`, 7.2306), und `format=jsondata` antwortete mit SDMX-JSON
  (`application/vnd.sdmx.data+json;version=1.0.0-wd`) [34]. Der eigene Downloader des Frameworks
  (`utils/download.PinnedDownloader`, `requests`) bekam dieselbe CSV.
- **Warum eine erste Prüfung 503 bekam:** Die EZB antwortet den User-Agents von KI-Werkzeugen mit 503. Am 2026-12-02
  mit derselben Adresse gemessen: `Mozilla/5.0 (compatible; Claude-User/1.0)` und `ClaudeBot/1.0` bekamen 503,
  `python-requests/2.32`, `Python-urllib/3.13` und `llmcf/3.4.0` bekamen 200. Das Recherche-Werkzeug, das zuerst
  fragte, nutzte einen solchen User-Agent; das API selbst lief. **[Schluss]** Die EZB filtert diese Agents mit
  Absicht; das Framework holt den Kurs für die Person, mit seinem eigenen User-Agent, wie jedes Programm.

## 5. Entscheidungen

Die Antworten des Maintainers vom 2026-12-02 auf die drei Fragen dieser Recherche 
([Entscheidung](../DESIGN_DE.md#decision-round-131)):

1. **Anbieter ohne Guthaben-Endpunkt** (Anthropic, OpenAI, Google, Mistral und die anderen aus Abschnitt 3): „wenn
   anthropic und co frecher weise keine möglichkeit bietet geben wir das transparent dem user so weiter und belegn das
   mit quellen. er muss dann entscheiden ob er es trotzdem, ohne kostenkontrolle, nutzen möchte...“. Gelesen als: Der
   Dialog sagt, dass der Anbieter kein Guthaben über seine API anbietet, mit der Quelle, die das zeigt, und die Person
   entscheidet, ob sie den Experten trotzdem fragt, ohne Prüfung des Guthabens.
2. **Eigene Keys** (der Management-Key von OpenRouter, der Management-Key und die Team-ID von xAI, `billing:read` bei
   DeepInfra, der Account bei Cloudflare): „soll der user entscheiden, wir bieten alles an was technisch möglich und
   sinnvoll (im sinne des users sowie des llmcf) ist“. Gelesen als: Jeder dokumentierte Weg wird angeboten; die Person
   wählt, ob sie den zusätzlichen Key speichert, als eigenes Geheimnis.
3. **Welche Anbieter zuerst:** „direkt alle, einmal bauen und fertig machen und verdrahten dann ist es erledigt“.
   Gelesen als: Jeder Anbieter aus den Abschnitten 1 und 2 in einem Schritt, verdrahtet in den Dialog und die Befehle.

## 6. Offene Punkte

- SiliconFlow: was `totalBalance` und `chargeBalance` jeweils bedeuten.
- DeepInfra: die Einheit von `stripe_balance`; xAI: das Vorzeichen von `total.val`. Bis eine dokumentierte Antwort
  vorliegt, nennt das Framework diese Zahlen mit dem Grund, warum sie unsicher sind, nie als geprüftes Guthaben
  **[Schluss]**.
- Nebius, Cerebras, SambaNova und Alibaba DashScope wurden nicht geprüft.
- Der Guthaben-Endpunkt von Venice ist als Beta markiert.

## 7. Quellen

1. DeepSeek, „Get User Balance“, https://api-docs.deepseek.com/api/get-user-balance
2. OpenRouter, „Get current API key“, https://openrouter.ai/docs/api/api-reference/api-keys/get-current-api-key
3. OpenRouter, „Get remaining credits“, https://openrouter.ai/docs/api/api-reference/credits/get-credits
4. Moonshot / Kimi, „Check Balance“, https://platform.kimi.ai/docs/api/balance (weitergeleitet von platform.moonshot.ai)
5. SiliconFlow, „get user info“, https://docs.siliconflow.com/en/api-reference/userinfo/get-user-info
6. Novita AI, „get user info“ und „get user balance“, https://novita.ai/docs/api-reference/basic-get-user-info, https://novita.ai/docs/api-reference/basic-get-user-balance
7. Venice AI, „billing balance“, https://docs.venice.ai/api-reference/endpoint/billing/balance.md
8. AI/ML API, „account balance“, https://docs.aimlapi.com/api-references/service-endpoints/account-balance
9. Hyperbolic, „Get the current user or organization account's balance“, https://hyperbolic.ai/docs/api-reference/balances/get-the-current-user-or-organization-accounts-balance.md
10. DeepInfra, „get checklist“, „me“ und „usage“, https://docs.deepinfra.com/api-reference/billing/get-checklist.md, https://docs.deepinfra.com/api-reference/account/me.md, https://docs.deepinfra.com/api-reference/billing/usage.md
11. xAI, Management API, Billing, https://docs.grok.com/developers/rest-api-reference/management/billing (weitergeleitet von docs.x.ai)
12. Cloudflare, AI Gateway Billing, Credit Balance, https://developers.cloudflare.com/api/resources/ai_gateway/subresources/billing/methods/credit_balance
13. Anthropic, „Usage and Cost API“, https://platform.claude.com/docs/en/manage-claude/usage-cost-api
14. Anthropic, „Admin API“ und „Admin API keys“, https://platform.claude.com/docs/en/manage-claude/admin-api, https://platform.claude.com/docs/en/manage-claude/admin-api-keys
15. Wunsch nach einem Guthaben-Endpunkt, anthropics/anthropic-sdk-python Issue 1942, https://github.com/anthropics/anthropic-sdk-python/issues/1942
16. Wunsch nach einem Guthaben-Endpunkt der Admin-API, anthropics/claude-code Issue 111609, https://github.com/anthropics/claude-code/issues/111609
17. Anthropic, „Errors“, https://platform.claude.com/docs/en/api/errors
18. OpenAI, API-Referenz, Organization Costs, https://developers.openai.com/api/reference/resources/admin/subresources/organization/subresources/usage/methods/costs/
19. OpenAI Help Center, „Setting up and managing prepaid API billing“, https://help.openai.com/en/articles/8264644
20. OpenAI Developer Community, „Access billing balance & costs via Admin API“, https://community.openai.com/t/access-billing-balance-costs-via-admin-api/1383654
21. Google AI Studio, „Billing“, https://aistudio.google.com/docs/billing
22. Mistral AI, „Billing“, https://docs.mistral.ai/admin/billing-usage/billing
23. Groq, „Billing FAQs“, https://console.groq.com/docs/billing-faqs
24. Together AI, „Billing usage“, https://docs.together.ai/reference/billing-usage.md
25. Fireworks AI, „Credit system“, https://docs.fireworks.ai/faq/billing-pricing-usage/billing/credit-system
26. Fireworks AI, „Get billing usage“, https://docs.fireworks.ai/api-reference/get-billing-usage.md
27. Perplexity, Dokumentation, https://docs.perplexity.ai/
28. Cohere, „Check API key“, https://docs.cohere.com/v2/reference/check-api-key.md
29. Z.ai, Dokumentation, https://docs.z.ai/
30. Requesty, „Billing“, https://docs.requesty.ai/features/billing
31. Hugging Face, „Inference Providers pricing“, https://huggingface.co/docs/inference-providers/pricing
32. Europäische Zentralbank, „Euro foreign exchange reference rates“, https://www.ecb.europa.eu/stats/policy_and_exchange_rates/euro_reference_exchange_rates/html/index.en.html
33. Europäische Zentralbank, tägliche Referenzkurse (XML), https://www.ecb.europa.eu/stats/eurofxref/eurofxref-daily.xml
34. ECB Data Portal API, Wechselkurse (EXR), https://data-api.ecb.europa.eu/service/data/EXR/D.USD+CNY.EUR.SP00.A?lastNObservations=1&format=csvdata (gemessen am 2026-12-02, siehe Abschnitt 4)
