"""
Texts of the window for the projects' issues and pull requests on GitHub (Ditto > Upstream Issues...;
`llm-cli upstream`), English and German. LocalizationManager merges them (localization.TEXT_MODULES); a key that
exists already is refused there. Every key has the same {placeholders} in both languages. No German text addresses the
person with "du", so there is no FORMAL table. Imports nothing.
"""

TEXTS = {
    "en": {
        "upstream.menu": "Upstream Issues...",
        "upstream.title": "Issues and pull requests of the projects the framework uses",
        "upstream.intro": "Before a problem is solved again, look whether it is known or already fixed upstream. Only "
                          "the GitHub repositories of the manifest are read, and a fork of one when you name "
                          "it. A search question goes through the privacy filter first; every text that comes back is "
                          "a stranger's and is shown as plain text. Nothing is written to GitHub and nothing is "
                          "stored.",
        "upstream.token.saved": "A GitHub token is saved: GitHub's higher limits apply.",
        "upstream.token.none": "No GitHub token is saved: GitHub's limits for anonymous reads apply (10 searches a "
                               "minute). A token goes into {path:act_signin_secrets} (name: github_token).",
        "upstream.offline": "Offline mode is on: GitHub is not asked.",
        "upstream.repository": "Repository:",
        "upstream.repository.ranked": "The three the manifest ranks first for the question",
        "upstream.query.placeholder": "What to search for, e.g. the words of an error message",
        "upstream.state": "State:",
        "upstream.state.all": "Open and closed",
        "upstream.state.open": "Open",
        "upstream.state.closed": "Closed",
        "upstream.kind": "Kind:",
        "upstream.kind.both": "Issues and pull requests",
        "upstream.kind.issue": "Issues",
        "upstream.kind.pr": "Pull requests",
        "upstream.limit": "Most hits",
        "upstream.search": "Search",
        "upstream.number": "Number:",
        "upstream.issue": "Read Issue",
        "upstream.pull": "Read Pull Request Diff",
        "upstream.rules": "Read Contribution Rules",
        "upstream.fork": "Fork:",
        "upstream.fork.placeholder": "A fork of one of these projects: owner/name or its address on github.com",
        "upstream.fork.branch.placeholder": "Branch (empty: the default branch)",
        "upstream.fork.read": "Show Differences",
        "upstream.needs.fork": "Enter the fork's name or address first.",
        "upstream.col.repository": "Repository",
        "upstream.col.number": "#",
        "upstream.col.kind": "Kind",
        "upstream.col.state": "State",
        "upstream.col.title": "Title",
        "upstream.col.updated": "Updated",
        "upstream.col.address": "Address",
        "upstream.kind.name.issue": "Issue",
        "upstream.kind.name.pr": "Pull request",
        "upstream.searching": "Asking GitHub...",
        "upstream.found": "{n} of {total} hits in {repositories}.",
        "upstream.nohit": "No issue or pull request matched in {repositories}; try other words or open and closed.",
        "upstream.read": "Read from {repository}.",
        "upstream.needs.query": "Enter what to search for first.",
        "upstream.needs.repository": "Choose a repository first.",
        "upstream.failed": "GitHub could not be read: {reason}",
        "upstream.text.issue": "{kind} #{number} ({state}) by {author}, {created}\n{title}\n{address}\n\n{text}",
        "upstream.text.merged": "merged",
        "upstream.text.comment": "--- {author}, {created}\n{text}",
        "upstream.text.more": "({shown} of {total} comments shown)",
        "upstream.text.pull": "Pull request #{number} ({state}): {title}\n{files} files changed",
        "upstream.text.commits": "Commits: {count}",
        "upstream.text.cut": "(the diff is cut; the list of changed files above is complete)",
        "upstream.text.missing": "Not in the repository: {paths}",
        "upstream.text.norules": "The repository has none of the usual rules files; its README may say more.",
        "upstream.tab.read": "Read",
        "upstream.pr.tab": "Propose a pull request",
        "upstream.pr.intro": "Propose a fix to a project of the manifest, one step at a time: Fork makes your fork, "
                             "Push writes the diff as one commit on a new branch of your fork, Open opens the pull "
                             "request. Each step shows what is sent and asks first. Read the project's contribution "
                             "rules first (tab Read); a fix belongs upstream only when it is solved and tested here.",
        "upstream.pr.token.saved": "A token that may write is saved: steps are sent in your GitHub account's name.",
        "upstream.pr.token.none": "No token that may write is saved: a pull request needs a classic GitHub token with "
                                  "public_repo in {path:act_signin_secrets} (name: github_pr_token, or a classic "
                                  "token as github_token).",
        "upstream.pr.stance": "AI pull requests:",
        "upstream.pr.assistant": "AI that wrote the change:",
        "upstream.pr.fork": "Fork",
        "upstream.pr.base": "Upstream commit:",
        "upstream.pr.branch": "New branch:",
        "upstream.pr.message": "Commit message:",
        "upstream.pr.diff": "Diff:",
        "upstream.pr.diff_file": "Load Diff File...",
        "upstream.pr.diff_filter": "Diffs (*.diff *.patch);;All files (*)",
        "upstream.pr.push": "Push",
        "upstream.pr.title": "Title:",
        "upstream.pr.base_branch": "Into branch:",
        "upstream.pr.base_branch.default": "the repository's default branch",
        "upstream.pr.body": "Text:",
        "upstream.pr.open": "Open Pull Request",
        "upstream.pr.named": "Named as the AI that wrote the change: {assistant} (Assisted-by in the commit, the AI "
                             "disclosure in the pull request).",
        "upstream.pr.own": "No AI is named: the change counts as your own (no Assisted-by, no AI disclosure).",
        "upstream.pr.cut": "(cut here; the field holds all of it and all of it is sent)",
        "upstream.pr.ask.fork": "Step: your fork of the repository (only its default branch). Send it to GitHub?",
        "upstream.pr.ask.push": "Step: one commit on the new branch {branch} of your fork, on upstream commit {base}. "
                                "The branch is public. Send it to GitHub?",
        "upstream.pr.ask.open": "Step: a public pull request from your branch {branch} into {into}; the maintainers "
                                "see it at once. Send it to GitHub?",
        "upstream.pr.nothing": "Nothing was sent.",
        "upstream.pr.forked": "Your fork: {fork} ({address}). A new fork takes GitHub a minute.",
        "upstream.pr.pushed": "Commit {commit} is on {address}.",
        "upstream.pr.opened": "Pull request #{number} is open: {address}",
        "upstream.pr.failed": "The step was not taken: {reason}",
        "upstream.pr.audit_problem": "Done, but the audit log could not record it: {reason}",
    },
    "de": {
        "upstream.menu": "Upstream-Issues...",
        "upstream.title": "Issues und Pull Requests der Projekte, die das Framework nutzt",
        "upstream.intro": "Bevor ein Problem noch einmal gelöst wird: nachsehen, ob es upstream bekannt oder schon "
                          "behoben ist. Gelesen werden nur die GitHub-Repositories des Manifests und ein Fork davon, "
                          "wenn er genannt wird. Eine Suchfrage geht "
                          "zuerst durch den Datenschutzfilter; jeder Text, der zurückkommt, stammt von Fremden und "
                          "wird als reiner Text gezeigt. Nichts wird nach GitHub geschrieben und nichts gespeichert.",
        "upstream.token.saved": "Ein GitHub-Token ist gespeichert: Es gelten GitHubs höhere Grenzen.",
        "upstream.token.none": "Kein GitHub-Token gespeichert: Es gelten GitHubs Grenzen für anonymes Lesen (10 "
                               "Suchen pro Minute). Ein Token gehört in {path:act_signin_secrets} (Name: "
                               "github_token).",
        "upstream.offline": "Der Offline-Modus ist an: GitHub wird nicht gefragt.",
        "upstream.repository": "Repository:",
        "upstream.repository.ranked": "Die drei, die das Manifest für die Frage zuerst nennt",
        "upstream.query.placeholder": "Wonach gesucht wird, z. B. die Wörter einer Fehlermeldung",
        "upstream.state": "Zustand:",
        "upstream.state.all": "Offen und geschlossen",
        "upstream.state.open": "Offen",
        "upstream.state.closed": "Geschlossen",
        "upstream.kind": "Art:",
        "upstream.kind.both": "Issues und Pull Requests",
        "upstream.kind.issue": "Issues",
        "upstream.kind.pr": "Pull Requests",
        "upstream.limit": "Höchstens Treffer",
        "upstream.search": "Suchen",
        "upstream.number": "Nummer:",
        "upstream.issue": "Issue lesen",
        "upstream.pull": "Diff des Pull Requests lesen",
        "upstream.rules": "Beitragsregeln lesen",
        "upstream.fork": "Fork:",
        "upstream.fork.placeholder": "Ein Fork eines dieser Projekte: Besitzer/Name oder seine Adresse auf github.com",
        "upstream.fork.branch.placeholder": "Branch (leer: der Standard-Branch)",
        "upstream.fork.read": "Unterschiede zeigen",
        "upstream.needs.fork": "Zuerst den Namen oder die Adresse des Forks eingeben.",
        "upstream.col.repository": "Repository",
        "upstream.col.number": "#",
        "upstream.col.kind": "Art",
        "upstream.col.state": "Zustand",
        "upstream.col.title": "Titel",
        "upstream.col.updated": "Geändert",
        "upstream.col.address": "Adresse",
        "upstream.kind.name.issue": "Issue",
        "upstream.kind.name.pr": "Pull Request",
        "upstream.searching": "GitHub wird gefragt...",
        "upstream.found": "{n} von {total} Treffern in {repositories}.",
        "upstream.nohit": "Kein Issue und kein Pull Request passte in {repositories}; andere Wörter oder offen und "
                          "geschlossen versuchen.",
        "upstream.read": "Aus {repository} gelesen.",
        "upstream.needs.query": "Zuerst eingeben, wonach gesucht wird.",
        "upstream.needs.repository": "Zuerst ein Repository wählen.",
        "upstream.failed": "GitHub konnte nicht gelesen werden: {reason}",
        "upstream.text.issue": "{kind} #{number} ({state}) von {author}, {created}\n{title}\n{address}\n\n{text}",
        "upstream.text.merged": "gemergt",
        "upstream.text.comment": "--- {author}, {created}\n{text}",
        "upstream.text.more": "({shown} von {total} Kommentaren gezeigt)",
        "upstream.text.pull": "Pull Request #{number} ({state}): {title}\n{files} Dateien geändert",
        "upstream.text.commits": "Commits: {count}",
        "upstream.text.cut": "(der Diff ist gekürzt; die Liste der geänderten Dateien oben ist vollständig)",
        "upstream.text.missing": "Nicht im Repository: {paths}",
        "upstream.text.norules": "Das Repository hat keine der üblichen Regeldateien; sein README sagt vielleicht "
                                 "mehr.",
        "upstream.tab.read": "Lesen",
        "upstream.pr.tab": "Pull Request vorschlagen",
        "upstream.pr.intro": "Schlagen Sie einem Projekt des Manifests eine Korrektur vor, Schritt für Schritt: Fork "
                             "legt Ihren Fork an, Push schreibt den Diff als einen Commit auf einen neuen Branch "
                             "Ihres Forks, Pull Request öffnen öffnet ihn. Jeder Schritt zeigt, was gesendet wird, "
                             "und fragt zuerst. Lesen Sie vorher die Beitragsregeln des Projekts (Reiter Lesen); eine "
                             "Korrektur gehört erst upstream, wenn sie hier gelöst und getestet ist.",
        "upstream.pr.token.saved": "Ein Token, das schreiben darf, ist gespeichert: Schritte gehen im Namen Ihres "
                                   "GitHub-Kontos.",
        "upstream.pr.token.none": "Kein Token gespeichert, das schreiben darf: Ein Pull Request braucht ein "
                                  "klassisches GitHub-Token mit public_repo in {path:act_signin_secrets} (Name: "
                                  "github_pr_token, oder ein klassisches Token als github_token).",
        "upstream.pr.stance": "KI-Pull-Requests:",
        "upstream.pr.assistant": "KI, die die Änderung schrieb:",
        "upstream.pr.fork": "Fork",
        "upstream.pr.base": "Upstream-Commit:",
        "upstream.pr.branch": "Neuer Branch:",
        "upstream.pr.message": "Commit-Nachricht:",
        "upstream.pr.diff": "Diff:",
        "upstream.pr.diff_file": "Diff-Datei laden...",
        "upstream.pr.diff_filter": "Diffs (*.diff *.patch);;Alle Dateien (*)",
        "upstream.pr.push": "Push",
        "upstream.pr.title": "Titel:",
        "upstream.pr.base_branch": "In den Branch:",
        "upstream.pr.base_branch.default": "den Standard-Branch des Repositorys",
        "upstream.pr.body": "Text:",
        "upstream.pr.open": "Pull Request öffnen",
        "upstream.pr.named": "Als KI genannt, die die Änderung schrieb: {assistant} (Assisted-by im Commit, die "
                             "KI-Offenlegung im Pull Request).",
        "upstream.pr.own": "Keine KI genannt: Die Änderung gilt als Ihre eigene (kein Assisted-by, keine "
                           "KI-Offenlegung).",
        "upstream.pr.cut": "(hier gekürzt; das Feld enthält alles, und alles wird gesendet)",
        "upstream.pr.ask.fork": "Schritt: Ihr Fork des Repositorys (nur sein Standard-Branch). An GitHub senden?",
        "upstream.pr.ask.push": "Schritt: ein Commit auf dem neuen Branch {branch} Ihres Forks, auf dem "
                                "Upstream-Commit {base}. Der Branch ist öffentlich. An GitHub senden?",
        "upstream.pr.ask.open": "Schritt: ein öffentlicher Pull Request von Ihrem Branch {branch} in {into}; die "
                                "Maintainer sehen ihn sofort. An GitHub senden?",
        "upstream.pr.nothing": "Nichts wurde gesendet.",
        "upstream.pr.forked": "Ihr Fork: {fork} ({address}). Ein neuer Fork braucht bei GitHub eine Minute.",
        "upstream.pr.pushed": "Commit {commit} liegt auf {address}.",
        "upstream.pr.opened": "Pull Request #{number} ist offen: {address}",
        "upstream.pr.failed": "Der Schritt wurde nicht ausgeführt: {reason}",
        "upstream.pr.audit_problem": "Erledigt, aber das Audit-Log konnte es nicht festhalten: {reason}",
    },
}
