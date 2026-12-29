#!/usr/bin/env python3
"""
The board's side of removing llmcf's accounts (DESIGN, decision round 166): three setup steps that run once over the
person's login with their password for sudo (gate.person_root_script). No sudo rule for them is ever kept on the board
and the gate does not know them, so neither the framework's key nor an AI can start one. Text and names only: this
module sends nothing.

- removal-facts only reads: what accounts-show says (board_accounts.show_sh), which of the pieces are there with their
  size, and the files in the folder of the models.
- engine-account-remove: llmcf-engine with what it runs, but never while a bundle uses the account, while somebody
  else's program runs from the runtime, or when llmcf did not make the account. Everything is checked before the first
  change, and a step that broke off can run again.
- models-remove: exactly the files it is given, each checked again; a file a running program uses stays.

`llmcf-deploy` has its removal already (gate.own_remove_script): the way back when its setup fails.
"""

from orchestrator.remote import gate
from orchestrator.runtime.device.board_accounts import RUNTIME_USE, show_sh
from orchestrator.runtime.device.engine_place import ENGINE, ENGINE_COMMENT, USERS, EnginePaths
from orchestrator.runtime.device.launcher import UNIT_NAME, UNIT_PATH
from orchestrator.remote.own_account import ACCOUNT

FACTS, ENGINE_REMOVE, MODELS_REMOVE = "removal-facts", "engine-account-remove", "models-remove"
MODELS_MAX = 1000   # as many as a deletion plan may list; the rest shows when these are gone

# What the reason words of these steps mean is said in the person's language: boards.accounts.refused.<word>.
REASONS = ("engine-foreign", "engine-used", "engine-running", "engine-keep", "engine-files", "models-none")


def _pieces(p: EnginePaths, board: gate.BoardPaths, unit: str) -> dict:
    """The pieces of both accounts by name, each with its path on the board."""
    return {"deploy-home": board.own_home, "deploy-key": f"{board.keys_dir}/{ACCOUNT}",
            "deploy-sudo": f"{board.sudoers_dir}/{gate.sudoers_name(ACCOUNT)}", "deploy-person": board.person,
            "engine-home": p.engine_home, "engine-runtime": p.root, "engine-program": p.run,
            "engine-note": p.journal, "engine-unit": unit}


PIECES = _pieces(EnginePaths(), gate.BoardPaths(), UNIT_PATH)


def _start_sh(p: EnginePaths, board: gate.BoardPaths, unit: str) -> str:
    return "\n".join([
        "set -u; umask 022; cd /",
        'PATH="$PATH:/usr/sbin:/sbin"; export PATH',
        "person=$1; shift",
        show_sh(p, board),
        # the unit is the framework's by its name; it goes only when it starts what goes
        f"unit_ours() {{ [ -f {unit} ] && grep -F -e {p.root}/ -e 'User={ENGINE}' {unit} >/dev/null 2>&1; }}",
    ])


def facts_sh(p: EnginePaths = EnginePaths(), board: gate.BoardPaths = gate.BoardPaths(), unit: str = UNIT_PATH) -> str:
    pieces = _pieces(p, board, unit)
    rows = "\n".join(f"piece {name} {path}" for name, path in pieces.items() if name != "engine-unit")
    return f"""{_start_sh(p, board, unit)}
piece() {{
  [ -e "$2" ] || [ -L "$2" ] || return 0
  k=$(du -sk "$2" 2>/dev/null | awk 'NR == 1 {{ print $1 }}'); echo "piece=$1 ${{k:-0}}"
}}
accounts_show
{rows}
! unit_ours || piece engine-unit {unit}
if [ -d {p.models} ] && [ ! -L {p.models} ] && cd {p.models}; then
  find . -type f 2>/dev/null | head -n {MODELS_MAX} | while IFS= read -r f; do
    case $f in ./*) ;; *) continue ;; esac
    case $f in *[[:cntrl:]]*|*//*) continue ;; esac
    [ -f "$f" ] || continue
    s=$(ls -ln "$f" 2>/dev/null | awk 'NR == 1 {{ print $5 }}'); echo "model=${{s:-0}} ${{f#./}}"
  done
fi
echo "{FACTS}=installed"
"""


def engine_remove_sh(p: EnginePaths = EnginePaths(), board: gate.BoardPaths = gate.BoardPaths(),
                     unit: str = UNIT_PATH) -> str:
    return f"""{_start_sh(p, board, unit)}
no() {{ echo "{ENGINE_REMOVE}=unavailable reason=$1"; exit 0; }}
there() {{ grep "^{ENGINE}:" {p.passwd} >/dev/null 2>&1; }}
[ "$(made_by_llmcf {ENGINE} {p.engine_home} '{ENGINE_COMMENT}')" != foreign ] || no engine-foreign
[ -z "$(engine_uses | grep -v -x use={RUNTIME_USE})" ] || no engine-used
# a program of the runtime that neither the account nor the unit runs is somebody's own: it is not ended
id=$(uid_of {ENGINE})
for x in /proc/[0-9]*; do
  e=$(readlink "$x/exe" 2>/dev/null) || continue
  case $e in {p.root}/*) ;; *) continue ;; esac
  u=$(awk '$1 == "Uid:" {{ print $2; exit }}' "$x/status" 2>/dev/null)
  [ -z "$u" ] || [ "$u" = "$id" ] || grep -F {UNIT_NAME} "$x/cgroup" >/dev/null 2>&1 || no engine-running
done
if unit_ours; then
  systemctl disable --now {UNIT_NAME} >/dev/null 2>&1 || :
  rm -f {unit} || no engine-files
  systemctl daemon-reload >/dev/null 2>&1 || :
fi
# the models stay and belong to the person: neither the account nor the group owns one of them any more
if [ -d {p.models} ]; then
  group=0; ! grep "^{ACCOUNT}:" {p.group} >/dev/null 2>&1 || group={ACCOUNT}
  if there; then find {p.models} -user {ENGINE} -exec chown -h "$person" {{}} + >/dev/null 2>&1 || no engine-files; fi
  if grep "^{USERS}:" {p.group} >/dev/null 2>&1; then
    find {p.models} -group {USERS} -exec chgrp -h $group {{}} + >/dev/null 2>&1 || no engine-files
  fi
fi
for n in 1 2 3 4 5; do
  there || break
  ! command -v pkill >/dev/null 2>&1 || pkill -KILL -u {ENGINE} >/dev/null 2>&1 || :
  if command -v userdel >/dev/null 2>&1; then userdel {ENGINE}; else deluser {ENGINE}; fi >/dev/null 2>&1
  there || break
  sleep 1
done
! there || no engine-keep
for g in {ENGINE} {USERS}; do
  grep "^$g:" {p.group} >/dev/null 2>&1 || continue
  if command -v groupdel >/dev/null 2>&1; then groupdel $g; else delgroup $g; fi >/dev/null 2>&1
  ! grep "^$g:" {p.group} >/dev/null 2>&1 || no engine-keep
done
# the journal last: it says that the runtime was here
rm -rf {p.root} {p.run} {p.engine_home} && rm -rf {p.journal} || no engine-files
rmdir {p.root.rsplit("/", 1)[0]} {p.engine_home.rsplit("/", 1)[0]} 2>/dev/null || :
echo "{ENGINE_REMOVE}=installed"
"""


def models_remove_sh(p: EnginePaths = EnginePaths(), board: gate.BoardPaths = gate.BoardPaths(),
                     unit: str = UNIT_PATH) -> str:
    """The files come as arguments, below the folder of the models. `cd` holds the file's folder and `pwd -P` says
    where that is, so a folder swapped for a link meanwhile leads nowhere else."""
    return f"""{_start_sh(p, board, unit)}
root=$(cd {p.models} 2>/dev/null && pwd -P) || {{ echo "{MODELS_REMOVE}=unavailable reason=models-none"; exit 0; }}
used=$(cat /proc/[0-9]*/maps 2>/dev/null | sed -n 's|^[^/]*/|/|p' | sort -u)
drop() (
  case $1 in */*) want=$root/${{1%/*}} ;; *) want=$root ;; esac
  cd "$want" 2>/dev/null && [ "$(pwd -P)" = "$want" ] || {{ echo gone; exit; }}
  f=./${{1##*/}}
  [ -f "$f" ] && [ ! -L "$f" ] || {{ echo gone; exit; }}
  ! printf '%s\\n' "$used" | grep -F -x -e "$root/$1" >/dev/null || {{ echo inuse; exit; }}
  rm -f -- "$f"
  if [ -e "$f" ]; then echo kept; else echo removed; fi
)
n=0
for m in "$@"; do n=$((n + 1)); echo "model=$n $(drop "$m")"; done
echo "{MODELS_REMOVE}=installed"
"""


for _verb, _text, _doc in (
        (FACTS, facts_sh, "reads what the removal of llmcf's accounts would take, and the models"),
        (ENGINE_REMOVE, engine_remove_sh, "removes llmcf-engine with the single runtime it runs"),
        (MODELS_REMOVE, models_remove_sh, "removes models the person ticked")):
    gate.define(_verb, (), lambda rest="", verb=_verb, text=_text: gate.person_root_script(verb, text()), gate=False,
                doc=_doc)

__all__ = ["ENGINE_REMOVE", "FACTS", "MODELS_MAX", "MODELS_REMOVE", "PIECES", "REASONS", "engine_remove_sh",
           "facts_sh", "models_remove_sh"]
