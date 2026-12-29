#!/usr/bin/env python3
"""
llmcf's own sign-in account on a board, `llmcf-deploy` (DESIGN, decision rounds 163 and 164): the shell text that makes,
checks and removes it. Pairing's root step (orchestrator/remote/gate.py root_board_script and dropbear_board_script
with `own`) puts these lines into itself, so there is one root step, with or without an account of its own. This
module is text and names only: it imports nothing of the framework and runs nothing.

What the account is: a system account made only after the person's yes, known again by its comment and its home
folder (an account of that name llmcf did not make is refused, never taken over). It has a random password per board
(the person's vault keeps it, Core/board_passwords.py), which is for sudo and not for signing in: llmcf's sshd block
takes only the key for this account; Dropbear has no such switch per account. It has a plain /bin/sh and no membership
in sudo, wheel, docker or root, nor in the groups of the GPU's and the NPU's devices: no engine runs as this account.
Its home and the folders above its working folders belong to root, so it can change neither its key line nor leave a
start file for its shell; WORK_DIRS belong to it.
Models lie in MODELS, which the person's account and this one may write and every account may read.
"""

ACCOUNT = "llmcf-deploy"
# not llmcf-install's "llmcf bundle account": it never takes this one over
COMMENT = "llmcf-deploy made by the framework"
BASE = "/var/lib/llmcf"
HOME = BASE + "/deploy"
MODELS = BASE + "/models"
# The folders the framework works in, below the account's home; the folders above them belong to root.
WORK_DIRS = (".config/llm-framework", ".local/share/llm-framework", ".local/state/llm-framework")
FORBIDDEN_GROUPS = ("root", "sudo", "wheel", "admin", "docker", "adm", "disk", "shadow", "lxd", "podman")

# What the reason words of these lines mean (gate.SETUP_REASONS takes them in).
REASONS = {
    "own-foreign": f"the board already has an account or a group named {ACCOUNT} that the framework did not "
                   "make; it is never taken over",
    "own-tools": "the board lacks what an account is made with (useradd or adduser, chpasswd, mkfifo)",
    "own-password": f"the board did not take the password of {ACCOUNT}; what was made was removed again",
    "own-make": f"the board could not make the account {ACCOUNT}; what was made was removed again",
    "own-groups": f"the account {ACCOUNT} belongs to a group with more rights than it may have (sudo, docker or the "
                  "like)",
    "own-other-key": f"{ACCOUNT} on this board already carries the key of another framework; replacing it ends that "
                     "framework's access",
    "own-vault": f"the password of {ACCOUNT} could not be kept in the vault, so the account was removed again; your "
                 "own board account stays in use",
    "own-no-vault": "the vault that would keep the account's password is not open; nothing was changed on the board",
    "own-person": "the board did not take your account and its password over SSH; nothing was changed on the board",
    "own-audit": "your answer could not be written to the audit log; nothing was changed on the board",
    "own-login": f"the framework could not sign in as {ACCOUNT} with its key (an AllowUsers or AllowGroups line of "
                 "the board's sshd that leaves the account out is the usual cause); the account was removed again and "
                 "your own board account stays in use",
    "own-keep": f"the account {ACCOUNT} could not be removed from the board; a program of it may still run",
    "own-tier": f"the account {ACCOUNT} needs root on the board once (OpenSSH or Dropbear with sudo)",
    "own-gated": "the board let the framework in with its key only, not with your password, so the root step could "
                 "not run; your own board account stays in use",
}


def functions_sh(*, passwd: str = "/etc/passwd", home: str = HOME, models: str = MODELS) -> str:
    """The sh functions of the account; `asroot` and `no` (the step's refusal with a reason word) are the caller's.
    `passwd`, `home` and `models` are parameters for the tests only (a temporary folder).

    own_there / own_ours: an account of this name is in the password file / it is the one llmcf made;
    own_check: refuses what may not be changed, before anything is;
    own_password: sets the account's password to $own_pw (through a private pipe, never a command line or a file);
    own_make PERSON: the account (only when it is not there; own_made=yes then), its folders, the models
    folder of PERSON; every folder's owner and mode is set again on every run;
    own_drop PERSON: removes the account and its home (never the models: an empty models folder goes, a filled one stays
    and then belongs to PERSON)."""
    above = sorted({"/".join(d.split("/")[:n]) for d in WORK_DIRS for n in range(1, d.count("/") + 1)})
    return "\n".join([
        # useradd, usermod and visudo live in sbin, which the PATH of a plain account often leaves out
        'PATH="$PATH:/usr/sbin:/sbin"; export PATH',
        f"own_u={ACCOUNT}; own_h={home}; own_m={models}; own_made=no",
        f"own_there() {{ grep -q \"^$own_u:\" {passwd}; }}",
        f"own_ours() {{ awk -F: -v u=\"$own_u\" -v h=\"$own_h\" -v c='{COMMENT}' "
        "'$1 == u { ok = ($5 == c && $6 == h && $3 != 0); exit } END { exit !ok }' " + passwd + "; }",
        "own_check() {",
        "  if own_there; then own_ours || no own-foreign; fi",
        "  command -v mkfifo >/dev/null 2>&1 && command -v chpasswd >/dev/null 2>&1 || no own-tools",
        "  ! own_there || return 0",
        # a name of the network's directory (LDAP, sssd) is not in the password file, and is as foreign
        '  ! id "$own_u" >/dev/null 2>&1 || no own-foreign',
        '  command -v useradd >/dev/null 2>&1 || { command -v adduser >/dev/null 2>&1 && '
        "command -v addgroup >/dev/null 2>&1; } || no own-tools",
        "}",
        "own_password() {",
        '  own_p=$llmcf_d/own-pipe; mkfifo -m 600 "$own_p" 2>/dev/null || return 1',
        '  printf "%s:%s\\n" "$own_u" "$own_pw" > "$own_p" & own_w=$!',
        "  asroot sh -c 'chpasswd < \"$1\"' sh \"$own_p\" >/dev/null 2>&1; own_r=$?",
        '  kill "$own_w" 2>/dev/null; rm -f "$own_p"; return $own_r',
        "}",
        "own_make() {",
        "  if ! own_there; then",
        "    if command -v useradd >/dev/null 2>&1; then",
        f"      asroot useradd -r -U -M -d \"$own_h\" -s /bin/sh -c '{COMMENT}' -p '*' \"$own_u\" >/dev/null 2>&1 || "
        "return 1",
        "      own_made=yes",
        "    else",
        '      asroot addgroup -S "$own_u" >/dev/null 2>&1 || return 1',
        "      own_made=yes",
        f"      asroot adduser -S -D -H -h \"$own_h\" -s /bin/sh -g '{COMMENT}' -G \"$own_u\" \"$own_u\" "
        ">/dev/null 2>&1 || return 1",
        "    fi",
        "    own_ours || return 1",
        "  fi",
        '  for own_g in $(id -nG "$own_u" 2>/dev/null); do',
        f"    case $own_g in {'|'.join(FORBIDDEN_GROUPS)}) no own-groups ;; esac",
        "  done",
        '  asroot install -d -m 0755 -o root -g root "${own_h%/*}" "$own_h" "$own_h/.ssh" '
        + " ".join(f'"$own_h/{d}"' for d in above) + " >/dev/null 2>&1 || return 1",
        '  asroot install -d -m 0750 -o "$own_u" -g "$own_u" ' + " ".join(f'"$own_h/{d}"' for d in WORK_DIRS)
        + " >/dev/null 2>&1 || return 1",
        # the setgid bit keeps every model readable and writable for both accounts' group
        '  asroot install -d -m 2775 -o "$1" -g "$own_u" "$own_m" >/dev/null 2>&1 || return 1',
        '  [ -e "$own_h/models" ] || asroot ln -s "$own_m" "$own_h/models" >/dev/null 2>&1 || return 1',
        "}",
        "own_drop() {",
        "  own_there || return 0",
        "  own_ours || return 1",
        # userdel refuses an account with a running program: a session that is still ending, a step that was cut off
        "  for own_n in 1 2 3 4 5; do",
        '    if command -v pkill >/dev/null 2>&1; then asroot pkill -KILL -u "$own_u" >/dev/null 2>&1 || :; fi',
        '    if command -v userdel >/dev/null 2>&1; then asroot userdel "$own_u"; else asroot deluser "$own_u"; fi '
        ">/dev/null 2>&1",
        "    own_there || break",
        "    sleep 1",
        "  done",
        "  ! own_there || return 1",
        '  asroot rm -rf "$own_h" >/dev/null 2>&1 || return 1',
        # an account made later with the same number must never own what is left
        '  asroot rmdir "$own_m" >/dev/null 2>&1 || [ ! -e "$own_m" ] || asroot chown -hR "$1":0 "$own_m" '
        ">/dev/null 2>&1 || return 1",
        "}",
    ])


__all__ = ["ACCOUNT", "BASE", "COMMENT", "FORBIDDEN_GROUPS", "HOME", "MODELS",
           "REASONS", "WORK_DIRS", "functions_sh"]
