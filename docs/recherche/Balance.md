Version 3.4.0 · Last updated 2026-12-02

# Account balance over the API: research

[Deutsche Fassung](Balance_DE.md)

Research date: 2026-12-02. All sources were accessed on that date. They are listed at the end and cited as [n].
Facts come from the cited source, the provider's own documentation unless said otherwise. Text marked **[Inference]**
is our own conclusion. Text marked **[Unconfirmed]** could not be checked against a primary source.

This research serves step 3d of "Ditto as the pilot in the module wizard": the expert's dialog shows the balance of the
account the call is billed to, in the provider's currency with the euro from the ECB's rate beside it (DESIGN,
[decision](../DESIGN.md#decision-round-117)). The maintainer's decisions on it are in section 5.

## Contents

1. [Providers with a balance endpoint for the normal API key](#1-providers-with-a-balance-endpoint-for-the-normal-api-key)
2. [Providers whose balance needs a key or permission of its own](#2-providers-whose-balance-needs-a-key-or-permission-of-its-own)
3. [Providers without a balance endpoint](#3-providers-without-a-balance-endpoint)
4. [The ECB's reference rates](#4-the-ecbs-reference-rates)
5. [Decisions](#5-decisions)
6. [Open points](#6-open-points)
7. [Sources](#7-sources)

---

## 1. Providers with a balance endpoint for the normal API key

| Provider | Request | Answer | Unit |
|---|---|---|---|
| **DeepSeek** | `GET https://api.deepseek.com/user/balance`, `Authorization: Bearer <key>` [1] | `is_available` (bool); `balance_infos[]` with `currency` (`CNY` or `USD`), `total_balance`, `granted_balance`, `topped_up_balance` [1] | the entry's currency; the amounts are strings [1] |
| **OpenRouter** (per key) | `GET https://openrouter.ai/api/v1/key`, Bearer, the key itself [2] | `data.limit`, `limit_remaining` (null: no limit), `limit_reset`, `usage`, `usage_daily/weekly/monthly`, `is_free_tier`, `budgets[]`, `effective_budget.remaining_usd` (zero or negative: that layer refuses with 403 until it resets) [2] | USD numbers [2] |
| **Moonshot / Kimi** | `GET https://api.moonshot.ai/v1/users/me/balance`, Bearer [4] | `data.available_balance` (cash and vouchers), `voucher_balance`, `cash_balance` (negative: money owed); calls fail with `exceeded_current_quota_error` at an available balance of 60 or less [4] | USD [4] |
| **SiliconFlow** | `GET https://api.siliconflow.com/v1/user/info` (in China `api.siliconflow.cn`), Bearer [5] | `data.totalBalance`, `data.chargeBalance` (strings) [5] | not stated; the page does not say how the two differ **[Unconfirmed]** |
| **Novita** | `GET https://api.novita.ai/v3/user`, Bearer [6] | `credit_balance` [6] | 1/10,000 USD (the balance shown on the site times 10,000) [6] |
| **Venice** (beta) | `GET https://api.venice.ai/api/v1/billing/balance`, Bearer [7] | `canConsume`, `consumptionCurrency`, `balances.usd` (net of pending holds, can be negative), `balances.diem`, `bundledCredits`, `earnedCredits` [7] | USD and Venice's own credits [7] |
| **AI/ML API** | `GET https://api.aimlapi.com/v2/billing`, Bearer [8] | `current_balance`, `currency` (always `USD`); `/v1/billing/balance` is deprecated [8] | USD [8] |
| **Hyperbolic** | `GET https://api.hyperbolic.ai/v2/customer/balance`, Bearer [9] | `balanceCents`, `maxOverdraftCents` [9] | US cents [9] |

## 2. Providers whose balance needs a key or permission of its own

| Provider | Request | What it needs | Answer and unit |
|---|---|---|---|
| **OpenRouter** (the whole account) | `GET https://openrouter.ai/api/v1/credits` [3] | a **management key**; a normal key gets 403 "Only management keys can perform this operation" [3] | `data.total_credits`, `data.total_usage` (numbers; the page does not name the unit) [3]; the balance is their difference **[Inference]** |
| **DeepInfra** | `GET https://api.deepinfra.com/payment/checklist` [10] | a token with the scope `billing:read` [10] | `stripe_balance`: "negative value indicates funds ready-to-spend, positive value indicates money owed"; its unit is not stated, while the other amounts of the same API are named in cents (`remaining_cents`, `total_cost`) [10] **[Unconfirmed]** |
| **xAI (Grok)** | `GET https://management-api.x.ai/v1/billing/teams/{team_id}/prepaid/balance` [11] | a **management key** and the team id [11] | `total.val` and `changes[]`, US cents as strings; purchases negative and spend positive in `changes`; the sign of `total.val` is not stated [11] **[Unconfirmed]** |
| **Cloudflare AI Gateway** | `GET https://api.cloudflare.com/client/v4/accounts/{account_id}/ai-gateway/billing/credit-balance` [12] | a Cloudflare API token with an AI Gateway read permission, and the account id [12] | `result.balance`, US cents, negative when overdrawn [12] |

## 3. Providers without a balance endpoint

Their documentation shows the balance in the web console only. What they offer instead:

| Provider | Instead | When the money runs out |
|---|---|---|
| **Anthropic** | The Admin API's cost report `GET https://api.anthropic.com/v1/organizations/cost_report` (spend, "USD ... decimal strings in lowest units (cents)") with an Admin key `sk-ant-admin...`, which an individual account cannot create; the page calls this API legacy [13][14]. A balance endpoint is an open request to Anthropic [15][16]. | `402 billing_error` [17] |
| **OpenAI** | `GET https://api.openai.com/v1/organization/costs` (spend, `amount.value` in USD) with an admin key [18]. "Do not rely on the prepaid balance as an instantaneous spending cutoff" [19]. A balance endpoint is an open request [20]. | the error code `credit_balance_exhausted` [19] |
| **ChatGPT** | A subscription (Plus, Pro) with no API balance; the API's balance is the OpenAI platform's (above) **[Inference]** | |
| **Google Gemini** | The prepay balance is managed "directly within the Google AI Studio Billing tab" [21] | HTTP 402 at a prepay balance of 0 [21] |
| **Mistral** | Admin Panel > Billing > Credits [22] | HTTP 402, code 2308 [22] |
| **Groq** | Invoices, no prepaid balance [23] | |
| **Together AI** | `GET https://api.together.ai/v1/billing/usage` (beta): costs, not the balance [24] | |
| **Fireworks** | `GET /v1/accounts/{account_id}/billingUsage`: usage and costs; the balance in the billing dashboard [25][26] | requests stop until a top-up [25] |
| **Perplexity, Cohere, Z.ai, Requesty, Hugging Face** | No balance endpoint in their documentation [27][28][29][30][31] | |

Not checked: Nebius AI Studio, Cerebras, SambaNova and Alibaba DashScope (Qwen).

## 4. The ECB's reference rates

- The daily file `https://www.ecb.europa.eu/stats/eurofxref/eurofxref-daily.xml` holds one day: `<Cube time='2026-12-02'>` with one `<Cube currency='USD' rate='1.0856'/>` per currency, units of the currency per 1 EUR [32][33].
- 29 currencies, among them USD and CNY (DeepSeek bills in either); RUB is suspended since 1 March 2022 [32].
- Published around 16:00 CET on every working day except the TARGET closing days [32].
- The rates are "published for information purposes only"; using them for transactions is "strongly discouraged" [32]. The dialog therefore names the euro value as approximate, with the ECB as its source and the reference date.
- The ECB Data Portal API, which the design names, works: measured on 2026-12-02 from this repository's environment,
  `GET https://data-api.ecb.europa.eu/service/data/EXR/D.USD+CNY.EUR.SP00.A?lastNObservations=1&format=csvdata`
  answered HTTP 200 (`text/csv`) with one row per currency, among the columns `KEY`, `FREQ`, `CURRENCY`,
  `CURRENCY_DENOM`, `EXR_TYPE`, `TIME_PERIOD`, `OBS_VALUE` and `OBS_STATUS` (`EXR.D.USD.EUR.SP00.A`, 2026-12-02,
  1.0856, `A`; `EXR.D.CNY.EUR.SP00.A`, 7.2306), and `format=jsondata` answered with SDMX-JSON
  (`application/vnd.sdmx.data+json;version=1.0.0-wd`) [34]. The framework's own downloader
  (`utils/download.PinnedDownloader`, `requests`) got the same CSV.
- **Why a first check got 503:** the ECB answers 503 to the user agents of AI tools. Measured on 2026-12-02 with the
  same address: `Mozilla/5.0 (compatible; Claude-User/1.0)` and `ClaudeBot/1.0` got 503, `python-requests/2.32`,
  `Python-urllib/3.13` and `llmcf/3.4.0` got 200. The research tool that first asked used such a user agent; the API
  itself was up. **[Inference]** The ECB filters these agents on purpose; the framework fetches the rate for the
  person, with its own user agent, as any program does.

## 5. Decisions

The maintainer's answers of 2026-12-02 to the three questions of this research
([decision](../DESIGN.md#decision-round-131)):

1. **Providers without a balance endpoint** (Anthropic, OpenAI, Google, Mistral and the others of section 3): "wenn
   anthropic und co frecher weise keine möglichkeit bietet geben wir das transparent dem user so weiter und belegn das
   mit quellen. er muss dann entscheiden ob er es trotzdem, ohne kostenkontrolle, nutzen möchte...". Read as: the
   dialog says that the provider offers no balance over its API, with the source that shows it, and the person decides
   whether to ask the expert anyway, without a balance check.
2. **Keys of their own** (OpenRouter's management key, xAI's management key and team id, DeepInfra's `billing:read`,
   Cloudflare's account): "soll der user entscheiden, wir bieten alles an was technisch möglich und sinnvoll (im sinne
   des users sowie des llmcf) ist". Read as: every documented way is offered; the person chooses whether to store the
   extra key, as a secret of its own.
3. **Which providers first:** "direkt alle, einmal bauen und fertig machen und verdrahten dann ist es erledigt".
   Read as: every provider of sections 1 and 2 in one step, wired into the dialog and the commands.

## 6. Open points

- SiliconFlow: what `totalBalance` and `chargeBalance` mean apart.
- DeepInfra: the unit of `stripe_balance`; xAI: the sign of `total.val`. Until a documented answer, the framework
  states these numbers with the reason they are uncertain, never as a checked balance **[Inference]**.
- Nebius, Cerebras, SambaNova and Alibaba DashScope were not checked.
- Venice's balance endpoint is marked beta.

## 7. Sources

1. DeepSeek, "Get User Balance", https://api-docs.deepseek.com/api/get-user-balance
2. OpenRouter, "Get current API key", https://openrouter.ai/docs/api/api-reference/api-keys/get-current-api-key
3. OpenRouter, "Get remaining credits", https://openrouter.ai/docs/api/api-reference/credits/get-credits
4. Moonshot / Kimi, "Check Balance", https://platform.kimi.ai/docs/api/balance (redirected from platform.moonshot.ai)
5. SiliconFlow, "get user info", https://docs.siliconflow.com/en/api-reference/userinfo/get-user-info
6. Novita AI, "get user info" and "get user balance", https://novita.ai/docs/api-reference/basic-get-user-info, https://novita.ai/docs/api-reference/basic-get-user-balance
7. Venice AI, "billing balance", https://docs.venice.ai/api-reference/endpoint/billing/balance.md
8. AI/ML API, "account balance", https://docs.aimlapi.com/api-references/service-endpoints/account-balance
9. Hyperbolic, "Get the current user or organization account's balance", https://hyperbolic.ai/docs/api-reference/balances/get-the-current-user-or-organization-accounts-balance.md
10. DeepInfra, "get checklist", "me" and "usage", https://docs.deepinfra.com/api-reference/billing/get-checklist.md, https://docs.deepinfra.com/api-reference/account/me.md, https://docs.deepinfra.com/api-reference/billing/usage.md
11. xAI, Management API, billing, https://docs.grok.com/developers/rest-api-reference/management/billing (redirected from docs.x.ai)
12. Cloudflare, AI Gateway billing, credit balance, https://developers.cloudflare.com/api/resources/ai_gateway/subresources/billing/methods/credit_balance
13. Anthropic, "Usage and Cost API", https://platform.claude.com/docs/en/manage-claude/usage-cost-api
14. Anthropic, "Admin API" and "Admin API keys", https://platform.claude.com/docs/en/manage-claude/admin-api, https://platform.claude.com/docs/en/manage-claude/admin-api-keys
15. Request for a balance endpoint, anthropics/anthropic-sdk-python issue 1942, https://github.com/anthropics/anthropic-sdk-python/issues/1942
16. Request for an Admin API balance endpoint, anthropics/claude-code issue 111609, https://github.com/anthropics/claude-code/issues/111609
17. Anthropic, "Errors", https://platform.claude.com/docs/en/api/errors
18. OpenAI, API reference, organization costs, https://developers.openai.com/api/reference/resources/admin/subresources/organization/subresources/usage/methods/costs/
19. OpenAI Help Center, "Setting up and managing prepaid API billing", https://help.openai.com/en/articles/8264644
20. OpenAI Developer Community, "Access billing balance & costs via Admin API", https://community.openai.com/t/access-billing-balance-costs-via-admin-api/1383654
21. Google AI Studio, "Billing", https://aistudio.google.com/docs/billing
22. Mistral AI, "Billing", https://docs.mistral.ai/admin/billing-usage/billing
23. Groq, "Billing FAQs", https://console.groq.com/docs/billing-faqs
24. Together AI, "Billing usage", https://docs.together.ai/reference/billing-usage.md
25. Fireworks AI, "Credit system", https://docs.fireworks.ai/faq/billing-pricing-usage/billing/credit-system
26. Fireworks AI, "Get billing usage", https://docs.fireworks.ai/api-reference/get-billing-usage.md
27. Perplexity, documentation, https://docs.perplexity.ai/
28. Cohere, "Check API key", https://docs.cohere.com/v2/reference/check-api-key.md
29. Z.ai, documentation, https://docs.z.ai/
30. Requesty, "Billing", https://docs.requesty.ai/features/billing
31. Hugging Face, "Inference Providers pricing", https://huggingface.co/docs/inference-providers/pricing
32. European Central Bank, "Euro foreign exchange reference rates", https://www.ecb.europa.eu/stats/policy_and_exchange_rates/euro_reference_exchange_rates/html/index.en.html
33. European Central Bank, daily reference rates (XML), https://www.ecb.europa.eu/stats/eurofxref/eurofxref-daily.xml
34. ECB Data Portal API, exchange rates (EXR), https://data-api.ecb.europa.eu/service/data/EXR/D.USD+CNY.EUR.SP00.A?lastNObservations=1&format=csvdata (measured 2026-12-02, see section 4)
