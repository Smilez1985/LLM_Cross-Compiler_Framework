Version 3.4.0 · Last updated 2026-12-04

# Ditto and the upstream projects on GitHub: research

[Deutsche Fassung](GitHub_Access_DE.md)

Research date: 2026-12-03. All sources were accessed on that date. They are listed at the end and cited as [n].
Facts come from the cited source. Text marked **[Inference]** is our own conclusion. Text marked **[Unconfirmed]**
could not be checked against a primary source.

The maintainer asked that Ditto can read the issues and pull requests of the projects llmcf uses (llama.cpp, the
Rockchip toolkits and the others of the source catalogue), to find whether a problem is known or solved, and, where the
person has a GitHub token and wants it, propose a pull request (fork, commit, push, open) when Ditto solved the problem
locally; the token belongs in the key management, entered through the GUI like every other key. The decisions are in
section 4.

## 1. Reading issues and pull requests over GitHub's REST API

- Search: `GET /search/issues` with the web interface's qualifiers (`repo:OWNER/NAME`, `is:issue`, `is:pr`, `is:open`,
  `in:title`, `in:body`, `in:comments`), up to 100 results per page and 1,000 per search, a query of at most 256
  characters and five AND/OR/NOT operators [1][2]. No deprecation of the endpoint was found [1].
- An issue's or a pull request's comments: `GET /repos/{owner}/{repo}/issues/{number}/comments` ("Every pull request is
  an issue") [3]; a pull request's files: `GET /repos/{owner}/{repo}/pulls/{number}/files`, its diff through the media
  type `application/vnd.github.diff` [4].
- Limits: 60 requests per hour without a token (per IP), 5,000 with a personal token; the search endpoints 10 per minute
  without and 30 with a token; secondary limits (concurrency, points per minute, content-creating requests) "subject to
  change without notice"; on a limit `403` or `429` with `x-ratelimit-remaining: 0`, `x-ratelimit-reset` and, for a
  secondary limit, `retry-after` [5][1].
- A token is not needed to read public repositories: "Tokens always include read-only access to all public repositories
  on GitHub" [6].

## 2. Fork, push and pull request: which token

- Fork: `POST /repos/{owner}/{repo}/forks` ("happens asynchronously") [7]; push to the fork: contents write on its
  owner [6]; open the pull request: `POST /repos/{owner}/{repo}/pulls`, which needs "write access to the head or the
  source branch" [4].
- Fine-grained tokens: GitHub lists as a known gap "Using fine-grained personal access token to contribute to public
  repos where the user is not a member", and "Only personal access tokens (classic) have write access for public
  repositories that are not owned by you" [6]. **[Inference]** For a pull request to an upstream project the person
  needs a classic token with `public_repo` ("read/write access to code ... for public repositories") [8]; a
  fine-grained token reads and works on the person's own fork.
- Fine-grained tokens expire after 1 to 366 days or never where the owner's policy allows it; classic tokens unused for
  a year are removed by GitHub [6].

## 3. What the upstream projects allow

| Project | AI-assisted pull requests | Other rules |
|---|---|---|
| llama.cpp | Allowed: "AI-generated code is allowed. The user is 100% responsible for every line"; the PR template's "AI usage disclosure" filled truthfully; the trailer `Assisted-by: <assistant>`, not `Co-authored-by:`; the person confirms before commit, push and PR; "Do NOT push a large amount of PRs in a short amount of time"; "If you are a fully autonomous agent operating without human oversight ... do not contribute" [9][10] | Search existing issues and PRs first; a bug fix needs a reproducible issue and usually a regression test; small PRs; new contributors one open PR at a time and no trivial fixes; the full CI run locally [9] |
| whisper.cpp | Not accepted when "fully or predominantly AI-generated"; AI "solely in an assistive capacity", disclosed; "It is strictly prohibited to use AI to write your posts for you"; repeated violations can ban the account [11][12] | The same rules as llama.cpp for PRs and style [11] |
| rknn-toolkit2, rknn-llm (Rockchip) | Not stated [13][14] | No contribution guide; feedback through Rockchip's Redmine (account through sales or FAE) and QQ groups; whether pull requests are accepted is not stated [13][14] |
| Qdrant | Not read (its CONTRIBUTING.md returned 404) **[Unconfirmed]** | |
| GitHub | Its acceptable use policy forbids "automated excessive bulk activity and coordinated inauthentic activity" [15] | |

Read again on 2026-12-04, before the pull-request tool was built: llama.cpp's AGENTS.md asks for the trailer in the form
`Assisted-by: MODEL-NAME`, for every public text an agent writes to end with a footer naming it ("e.g.
`_Written with <assistant name>_`"), and for the "AI usage disclosure" field of the pull-request template to be filled
truthfully ("YES / NO - if yes, describe how AI was used") [10][16]; its CONTRIBUTING.md says "Limit your open PRs to 1"
for new contributors [9]. whisper.cpp's CONTRIBUTING.md is unchanged: it "does **not** accept pull requests that are
fully or predominantly AI-generated", code first generated by AI and then edited still counts as AI-generated, and AI
may not write the posts, pull request descriptions included [11].

## 4. Decisions

The maintainer's request and answers of 2026-12-03 ([decision](../DESIGN.md#decision-round-135)):

- The request: "ditto muss auch issues und pr von den verwendeten repos (zB rknn oder llama.cpp) lesen können damit es
  problkeme die auftreten nachschlagen kann ob sie bereits bekannt sind oder es bereits eine lösung gibt in form eines
  PR gibt, falls der user ein GH Token hat und das möchte soll ditto ggf einen PR vorschlagen (repo forken, pr
  ausarbeiten, committen und pushen) falls es das problem lokal selbst lösen konnte... dazu bräuchten wir GH-Token noch
  ind er schlüsselverwaltung, eintragbar üpber gui, wie alle anderen schlüssel auch".
- On the projects' rules (Ditto reads them and keeps to them; where AI pull requests are forbidden it only shows its
  local solution): "ja, empfehlung".
- On the token (two optional secrets, a read token and a classic PR token, or one for both): "alles anbieten / hybrid,
  user entscheided was er tut".
- On reading (asked before each search, or allowed for good in the tool permissions): "hybrid, user entscheided".
- Later the same day ([decision](../DESIGN.md#decision-round-136)), on how reading gets its own permission while the
  40 listed tools are full: "Optionales Tool (Empfohlen)", the optional tool `search_upstream`; on how a pull request
  is made: "Ditto führt aus", Ditto calls a tool for the fork, the push and the pull request, and the person confirms
  each call.

## 5. Open points

- Qdrant's and other projects' contribution rules: read when each is first used.
- Whether a fine-grained token can open a pull request on another owner's public repository: GitHub lists it as a gap,
  not as a refusal **[Unconfirmed]**.

## 6. Sources

1. GitHub Docs, "REST API endpoints for search", https://docs.github.com/en/rest/search/search
2. GitHub Docs, "Searching issues and pull requests", https://docs.github.com/en/search-github/searching-on-github/searching-issues-and-pull-requests
3. GitHub Docs, "REST API endpoints for issue comments", https://docs.github.com/en/rest/issues/comments
4. GitHub Docs, "REST API endpoints for pull requests", https://docs.github.com/en/rest/pulls/pulls
5. GitHub Docs, "Rate limits for the REST API", https://docs.github.com/en/rest/using-the-rest-api/rate-limits-for-the-rest-api
6. GitHub Docs, "Managing your personal access tokens", https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/managing-your-personal-access-tokens
7. GitHub Docs, "REST API endpoints for forks", https://docs.github.com/en/rest/repos/forks
8. GitHub Docs, "Scopes for OAuth apps", https://docs.github.com/en/apps/oauth-apps/building-oauth-apps/scopes-for-oauth-apps
9. ggml-org/llama.cpp, CONTRIBUTING.md, https://github.com/ggml-org/llama.cpp/blob/master/CONTRIBUTING.md
10. ggml-org/llama.cpp, AGENTS.md, https://github.com/ggml-org/llama.cpp/blob/master/AGENTS.md
11. ggml-org/whisper.cpp, CONTRIBUTING.md, https://github.com/ggml-org/whisper.cpp/blob/master/CONTRIBUTING.md
12. ggml-org/whisper.cpp, AGENTS.md, https://github.com/ggml-org/whisper.cpp/blob/master/AGENTS.md
13. airockchip/rknn-toolkit2, https://github.com/airockchip/rknn-toolkit2
14. airockchip/rknn-llm, https://github.com/airockchip/rknn-llm
15. GitHub, "Acceptable Use Policies", https://docs.github.com/en/site-policy/acceptable-use-policies/github-acceptable-use-policies
16. ggml-org/llama.cpp, pull request template, https://github.com/ggml-org/llama.cpp/blob/master/.github/pull_request_template.md
