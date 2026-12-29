#!/usr/bin/env python3
"""
Where the device runtime lies on a board with root, and how its programs run there as the engines' account (DESIGN,
decision rounds 164 and 165). Text and names only: this module sends nothing and runs nothing.

Two pieces of shell come from here:

- root_functions_sh and ROOT_ACTIONS: the actions of llmcf's root helper (board_ops.render_root_helper) that make the
  engines' account and the group `llmcf-users`, install a signed runtime root-owned under ROOT, switch, list and remove
  builds, and check at the end of a deploy that the person's account can use what was delivered. The signature is
  checked by root itself, on root's own copy: what the signing-in account could still change is never unpacked.
- render_run: `llmcf-run`, a root-owned program that runs as `llmcf-engine` and never as root. One sudo rule lets the
  board account start it as that account. It knows fixed actions with checked arguments: the checks of a build, the
  short benchmark, the measurement, the server's key and the measured limits, and stopping its own run.

`llmcf-engine` is the account llmcf-install makes for a bundle (the same comment and home: rust/llmcf-install sys.rs),
so either may come first. The runtime stands in llmcf-install's folder of users (JOURNAL), where that program looks
before it removes the account.
"""

from dataclasses import dataclass
from typing import Any, Dict, Mapping, Tuple

from orchestrator.remote import gate, own_account
from orchestrator.runtime.device import measure
from orchestrator.runtime.device.launcher import ENGINE_HOME, KEY_REL, LIMITS_REL, START_SCRIPT, STATE_REL
from orchestrator.runtime.server_policy import KV_CACHE_TYPES, POSIX_CLEARED_PATH, posix_cleared_env, tools_check_args

ENGINE = "llmcf-engine"
# rust/llmcf-install/src/sys.rs USER_COMMENT, HOME_BASE and STATE_BASE (tests/test_engine_place.py compares them)
ENGINE_COMMENT = "llmcf bundle account"
JOURNAL = f"{own_account.BASE}/install/llmcf-runtime"
USERS = "llmcf-users"          # may read the server's key and the measured limits
ROOT = gate.BOARD_ROOT
RUN = f"{gate.LIBEXEC_DIR}/llmcf-run"
MODELS = own_account.MODELS
RUNS_REL = f"{STATE_REL}/runs"   # llmcf-run's private folder of each benchmark or measurement
STOP_GRACE = 10
# The nodes a GPU or NPU is reached through; their groups are read from the board, never guessed by name.
DEVICE_NODES = ("dri/render*", "dri/card*", "accel/accel*", "mali*", "kfd", "dma_heap/*", "mpp_service", "rga")
_HEX16 = "[0-9a-f]" * 16
_TOKEN = "[A-Za-z0-9]" * 8


@dataclass(frozen=True)
class EnginePaths:
    """Where the pieces lie on the board (the defaults); the tests give a temporary folder."""
    root: str = ROOT
    engine_home: str = ENGINE_HOME
    run: str = RUN
    models: str = MODELS
    journal: str = JOURNAL
    passwd: str = "/etc/passwd"
    group: str = "/etc/group"
    dev: str = "/dev"
    signers: str = gate.SIGNERS
    root_uid: int = gate.ROOT_UID


@dataclass(frozen=True)
class RuntimePlace:
    """Where a board's runtime lies and who runs it. `home`: the signing-in account's; `board`: the root-owned
    runtime; `engine`: the engines' account runs the server, the checks and the measurement (only with `board`);
    `own`: the signing-in account is llmcf's own (remote/own_account.py)."""
    home: str
    board: bool = False
    engine: bool = False
    own: bool = False

    @property
    def by_engine(self) -> bool:
        """Whether the framework's own runs (checks, benchmark, measurement) are the engines' account's: always when
        llmcf's own account signs in, which runs no engine itself."""
        return self.board and (self.engine or self.own)

    @property
    def root(self) -> str:
        return ROOT if self.board else self.work

    @property
    def work(self) -> str:
        """The folder of the signing-in account for uploads and jobs."""
        return f"{self.home.rstrip('/')}/{gate.INSTALL_ROOT_REL}"

    @property
    def key(self) -> str:
        return f"{ENGINE_HOME if self.engine else self.home.rstrip('/')}/{KEY_REL}"

    def facts(self) -> Dict[str, Any]:
        """What the deployment's record keeps of it."""
        return {"board_place": self.board, "server_account": "engine" if self.engine else "person",
                "own_account": self.own}

    @classmethod
    def of_record(cls, home: str, record: Mapping[str, Any]) -> "RuntimePlace":
        board = record.get("board_place") is True
        return cls(home, board, board and record.get("server_account") == "engine", record.get("own_account") is True)


# The root helper's actions of this module, as its sudo rules name them.
ROOT_ACTIONS: Tuple[str, ...] = ("engine-setup *", "runtime-install *", "runtime-activate *", "runtime-remove *",
                                 "runtime-list", "person-check *", "model-there *")


def _checks_sh() -> str:
    """The value checks both programs use (`fail` is the caller's)."""
    return "\n".join([
        f"is_build() {{ case $1 in {_HEX16}) return 0 ;; esac; fail \"not a build of the runtime\"; }}",
        "is_file() { case $1 in /*) ;; *) fail \"not an absolute path\" ;; esac; "
        "case $1 in *[!A-Za-z0-9._+/-]*|*//*|*/../*|*/..|*/./*) fail \"not a plain path\" ;; esac; }",
        "is_number() { case $1 in \"\"|*[!0-9]*) fail \"not a number\" ;; esac; "
        "[ ${#1} -le 9 ] || fail \"not a number\"; }",
    ])


def root_functions_sh(p: EnginePaths = EnginePaths(), *, run_text: str) -> str:
    """The root helper's functions, one per action of ROOT_ACTIONS. `$user` is the calling account and `$person` the
    person's (both checked by the helper), `the_person` refuses without the latter, `fail` is its refusal; `run_text` is
    render_run's program, which engine-setup installs."""
    forbidden = "|".join(own_account.FORBIDDEN_GROUPS)
    nodes = " ".join(f"{p.dev}/{n}" for n in DEVICE_NODES)
    conf = f"{p.engine_home}/{KEY_REL.rsplit('/', 1)[0]}"
    parent = p.root.rsplit("/", 1)[0]
    if "\nLLMCF_RUN\n" in run_text:  # pragma: no cover - the program's own text
        raise ValueError("the program holds the end mark of its own text")
    return "\n".join([
        gate.signed_sh(p.signers, p.root_uid),
        _checks_sh(),
        # a member already, or added by the board's own tool
        'in_group() { id -nG "$1" 2>/dev/null | tr " " "\\n" | grep -Fx -- "$2" >/dev/null; }',
        "join_group() {",
        '  ! in_group "$1" "$2" || return 0',
        '  if command -v usermod >/dev/null 2>&1; then usermod -a -G "$2" "$1" >/dev/null 2>&1',
        '  else addgroup "$1" "$2" >/dev/null 2>&1 || adduser "$1" "$2" >/dev/null 2>&1; fi',
        "}",
        # the groups of the GPU's and the NPU's nodes on this board, never one that gives more rights
        "device_groups() {",
        f"  for node in {nodes}; do [ -e \"$node\" ] && ls -ld \"$node\" 2>/dev/null; done | awk '{{print $4}}' | "
        "sort -u |",
        f'    while read -r g; do case $g in {forbidden}|*[!a-z0-9_-]*|[!a-z_]*) ;; *) echo "$g" ;; esac; done',
        "}",
        "engine_setup() {",
        "  the_person",
        f"  if grep \"^{ENGINE}:\" {p.passwd} >/dev/null; then",
        f"    awk -F: -v u={ENGINE} -v h={p.engine_home} -v c='{ENGINE_COMMENT}' "
        "'$1 == u { ok = ($5 == c && $6 == h && $3 != 0); exit } END { exit !ok }' " + p.passwd + " || "
        f'{{ echo "engine=unavailable reason=foreign"; exit 0; }}',
        "  else",
        "    shell=/bin/false; for s in /usr/sbin/nologin /sbin/nologin; do [ ! -x $s ] || { shell=$s; break; }; done",
        "    if command -v useradd >/dev/null 2>&1; then",
        f"      useradd --system --user-group --no-create-home --home-dir {p.engine_home} --shell $shell "
        f"--comment '{ENGINE_COMMENT}' {ENGINE} >/dev/null 2>&1",
        "    else",
        f"      addgroup -S {ENGINE} >/dev/null 2>&1; adduser -S -D -H -h {p.engine_home} -s $shell "
        f"-g '{ENGINE_COMMENT}' -G {ENGINE} {ENGINE} >/dev/null 2>&1",
        '    fi || { echo "engine=unavailable reason=make"; exit 0; }',
        "  fi",
        f"  if ! grep \"^{USERS}:\" {p.group} >/dev/null; then",
        f"    groupadd --system {USERS} >/dev/null 2>&1 || addgroup -S {USERS} >/dev/null 2>&1 || "
        '{ echo "engine=unavailable reason=group"; exit 0; }',
        "  fi",
        f"  join_group {ENGINE} {USERS} || {{ echo \"engine=unavailable reason=group\"; exit 0; }}",
        "  joined=member; person_devices=ok; devices=",
        f'  if ! in_group "$person" {USERS}; then',
        f'    join_group "$person" {USERS} && joined=added || joined=refused',
        "  fi",
        "  for g in $(device_groups); do",
        f"    join_group {ENGINE} \"$g\" && devices=\"${{devices:+$devices,}}$g\"",
        '    if ! in_group "$person" "$g"; then',
        '      if [ "$1" = yes ] && join_group "$person" "$g"; then person_devices=added; '
        "elif [ $person_devices = ok ]; then person_devices=missing; fi",
        "    fi",
        "  done",
        # the group may pass through the home to the key and the limits; everything else stays the engine's own
        f"  install -d -m 0755 -o root -g root {p.engine_home.rsplit('/', 1)[0]} {parent} {p.root} "
        f"{p.run.rsplit('/', 1)[0]}",
        f"  install -d -m 0750 -o {ENGINE} -g {USERS} {p.engine_home} {conf.rsplit('/', 1)[0]}",
        f"  install -d -m 2750 -o {ENGINE} -g {USERS} {conf}",
        *[f"  install -d -m 0700 -o {ENGINE} -g {ENGINE} {p.engine_home}/{d}" for d in _state_folders()],
        f'  [ -e {p.models} ] || install -d -m 2775 -o "$person" -g {USERS} {p.models}',
        # llmcf-install reads this before it removes the account with a bundle
        f"  install -d -m 0700 -o root -g root {p.journal.rsplit('/', 1)[0]} {p.journal}",
        f"  (umask 077; printf '1\\tuser-used\\t{ENGINE}\\n' > {p.journal}/journal)",
        f"  cat > {p.run}.new <<'LLMCF_RUN'",
        run_text.rstrip("\n"),
        "LLMCF_RUN",
        f"  chmod 0755 {p.run}.new; mv -f {p.run}.new {p.run}",
        '  echo "engine=ready person=$joined person-devices=$person_devices devices=${devices:-none}"',
        "}",
        "in_use() {",
        "  for x in /proc/[0-9]*; do",
        f'    e=$(readlink "$x/exe" 2>/dev/null) || continue; case $e in {p.root}/"$1"/*) return 0 ;; esac',
        "  done; return 1",
        "}",
        f"current() {{ readlink {p.root}/current 2>/dev/null || :; }}",
        # root reads the upload into a folder only root reaches, and checks that copy
        "runtime_install() {",
        f'  is_file "$1"; is_build "$3"; case $1 in "$home"/{gate.INSTALL_ROOT_REL}/{gate.STAGING_PREFIX}{_TOKEN}) ;; '
        '*) fail "not a staging folder of the framework" ;; esac',
        '  case $2 in *[!0-9a-f]*) fail "not a sha256" ;; esac; [ ${#2} -eq 64 ] || fail "not a sha256"',
        f"  [ -d {p.root} ] || fail \"the engines' account is not set up\"",
        f"  work=$(mktemp -d {parent}/.new.XXXXXXXX)",
        "  trap 'cd /; rm -rf \"$work\"' EXIT",
        '  for f in runtime.tar.gz runtime.tar.gz.sig; do [ -f "$1/$f" ] && [ ! -L "$1/$f" ] || '
        '{ echo "the runtime or its signature is not on the board" >&2; exit 3; }; cp "$1/$f" "$work/$f"; done',
        '  cd "$work"',
        '  [ "$(sha256sum runtime.tar.gz | cut -d " " -f 1)" = "$2" ] || '
        '{ echo "the tarball arrived damaged" >&2; exit 3; }',
        "  llmcf_signed runtime.tar.gz runtime.tar.gz.sig || "
        "{ echo \"the tarball was refused: it is not signed with the framework's signing key\" >&2; exit 3; }",
        "  tar -xzof runtime.tar.gz; rm -f runtime.tar.gz runtime.tar.gz.sig",
        '  [ "$(ls -A)" = "$3" ] && [ -d "$3" ] && [ ! -L "$3" ] || '
        '{ echo "the tarball holds more than the build folder" >&2; exit 3; }',
        '  (cd "$3" && sha256sum -c SHA256SUMS >/dev/null) || '
        "{ echo 'a file does not match SHA256SUMS' >&2; exit 3; }",
        '  chown -hR root:root "$3"; chmod -R u=rwX,go=rX "$3"',
        f'  [ ! -d {p.root}/"$3" ] || {{ echo existed=1; rm -rf {p.root}/"$3"; }}',
        f'  mv "$3" {p.root}/"$3"',
        '  echo "current=$(current)"',
        "}",
        "runtime_activate() {",
        f'  is_build "$1"; [ -d {p.root}/"$1" ] || fail "that build is not installed"',
        f'  ln -sfn "$1" {p.root}/current',
        "}",
        "runtime_remove() {",
        '  is_build "$1"; [ "$(current)" != "$1" ] || { echo active; exit 3; }',
        f'  [ -d {p.root}/"$1" ] || {{ echo gone; exit 3; }}',
        '  ! in_use "$1" || { echo inuse; exit 3; }',
        f'  rm -rf {p.root}/"$1"; echo removed',
        "}",
        "runtime_list() {",
        f"  for d in {p.root}/{_HEX16}; do",
        '    [ -d "$d" ] || continue; b=${d##*/}; [ "$b" != "$(current)" ] || continue',
        "    k=$(du -sk \"$d\" | awk '{print $1}'); if in_use \"$b\"; then u=1; else u=0; fi",
        '    echo "build=$b ${k:-0} $u"',
        "  done",
        "}",
        # a new login of the account, so a group it just joined counts here as it will at its next sign-in
        "person_check() {",
        '  the_person; is_build "$1"; build=$1; [ "$2" = none ] || is_file "$2"',
        '  as_person() { su "$person" -s /bin/sh -c "$1" </dev/null >/dev/null 2>&1; }',
        "  programs=no; key=no; model=no",
        '  as_person "' + " && ".join(
            f"env -i PATH={POSIX_CLEARED_PATH} HOME=/ {p.root}/$build/bin/{n} --version"
            for n in ("llama-server", "llama-bench")) + '" && programs=yes',
        f"  as_person 'test -r {p.engine_home}/{KEY_REL}' && key=yes",
        '  if [ "$2" = none ] || [ ! -f "$2" ]; then model=none; '
        'elif as_person "test -r $2"; then model=yes; fi',
        '  echo "person-check programs=$programs key=$key model=$model"',
        "}",
        'model_there() { is_file "$1"; if [ -f "$1" ]; then echo there=yes; else echo there=no; fi; }',
    ])


def root_cases_sh() -> str:
    """The branches of the root helper's `case` for ROOT_ACTIONS (each checks how many arguments it has)."""
    rows = (("engine-setup", 2, 'case $2 in yes|no) ;; *) fail "engine-setup yes|no" ;; esac; engine_setup "$2"'),
            ("runtime-install", 4, 'runtime_install "$2" "$3" "$4"'), ("runtime-activate", 2, 'runtime_activate "$2"'),
            ("runtime-remove", 2, 'runtime_remove "$2"'), ("runtime-list", 1, "runtime_list"),
            ("person-check", 3, 'person_check "$2" "$3"'), ("model-there", 2, 'model_there "$2"'))
    return "\n".join(f'  {verb})\n    [ $# -eq {count} ] || fail "wrong arguments"\n    {body}\n    exit 0 ;;'
                     for verb, count, body in rows)


def _state_folders() -> Tuple[str, ...]:
    """The folders from the engine's home down to its runs, each made with its own owner and mode."""
    parts = RUNS_REL.split("/")
    return tuple("/".join(parts[:n]) for n in range(1, len(parts) + 1))


def render_run(p: EnginePaths = EnginePaths(), *, bench_pid: str, stale_minutes: int) -> str:
    """`llmcf-run` (POSIX sh). `bench_pid`: the file measure's job writes its PID to; `stale_minutes`: a run's folder
    unchanged this long belongs to no run any more (board_ops.BENCH_PID, BENCH_STALE_MINUTES)."""
    env = " ".join(f"{k}={v}" for k, v in posix_cleared_env(p.engine_home).items())
    key, limits, runs = (f"{p.engine_home}/{rel}" for rel in (KEY_REL, LIMITS_REL, RUNS_REL))
    tools = " ".join(tools_check_args("@P@", "@M@", 65432, key)).replace("--port 65432", '--port "$3"')
    tools = tools.replace("@P@", '"$programs/llama-server"').replace("@M@", '"$missing"')
    load = measure.load_job(p.engine_home, '"$programs/llama-server"', '"$model"', '"$port"', key, '$kv',
                            rest='"$@"')
    return f"""#!/bin/sh
# llmcf-run: runs the framework's engines on this board as {ENGINE}, never as root (generated by the framework).
# A sudo rule lets the framework's board account start it as that account; it takes the actions below, nothing else.
set -u
PATH={POSIX_CLEARED_PATH}; export PATH
umask 027
cd / || exit 3
fail() {{ printf 'llmcf-run: refused: %s\\n' "$1" >&2; exit 126; }}
[ "$(id -un)" = {ENGINE} ] || fail "it runs as {ENGINE} only"
{_checks_sh()}
is_token() {{ case $1 in {_TOKEN}) ;; *) fail "not a run of the framework" ;; esac; }}
build() {{ [ "$1" = current ] || is_build "$1"; programs={p.root}/$1/bin
  [ -x "$programs/llama-server" ] || {{ echo "that build is not installed" >&2; exit 3; }}; }}
program() {{ case $1 in llama-server|llama-bench) ;; *) fail "not a program of the runtime" ;; esac; }}
model() {{ is_file "$1"; model=$1
  [ -f "$model" ] && [ -r "$model" ] || {{ echo "cannot read the model" >&2; exit 3; }}; }}
count() {{ [ "$1" -eq "$2" ] || fail "wrong arguments"; }}
# a private folder of this run; one a broken run left goes first
new_run() {{
  is_token "$1"; run={runs}/$1
  for d in {runs}/{_TOKEN}; do
    [ -d "$d" ] && [ -z "$(find "$d" -mmin -{int(stale_minutes)} 2>/dev/null)" ] && rm -rf "$d"
  done
  mkdir "$run" && cd "$run" || {{ echo "this run exists already" >&2; exit 3; }}
  trap 'cd /; rm -rf "$run"' EXIT
}}
verb=${{1-}}
case $verb in
  version) count $# 3; build "$2"; program "$3"; exec env -i {env} "$programs/$3" --version </dev/null 2>&1 ;;
  devices) count $# 2; build "$2"; exec env -i {env} "$programs/llama-bench" --list-devices </dev/null 2>&1 ;;
  tools-check)
    count $# 3; build "$2"; is_number "$3"; missing={runs}/no-model.gguf
    exec env -i {env} {tools} </dev/null 2>&1 ;;
  keygen) count $# 2; build "$2"; HOME={p.engine_home}; export HOME; exec sh {p.root}/"$2"/{START_SCRIPT} keygen ;;
  limits-write)
    count $# 1; head -c {measure.LIMITS_MAX} > {limits}.tmp && mv -f {limits}.tmp {limits} ;;
  can-read)
    count $# 2; is_file "$2"
    if [ -f "$2" ] && [ -r "$2" ]; then echo readable=yes; else echo readable=no; fi ;;
  bench)
    count $# 6; build "$3"; model "$4"; is_number "$5"; is_number "$6"; new_run "$2"
    threads=; [ "$5" -eq 0 ] || threads="-t $5"
    # timeout passes a stop on to the program and ends it itself when the time is over
    if timeout -k {STOP_GRACE} 5 true >/dev/null 2>&1; then wrap="timeout -k {STOP_GRACE} $6"; else wrap=; fi
    # shellcheck disable=SC2086 # the checked number and the fixed words are split on purpose
    $wrap env -i {env} "$programs/llama-bench" -m "$model" -p 64 -n 16 -r 1 -o json $threads </dev/null &
    echo $! > {bench_pid}; wait $!; exit $? ;;
  measure)
    [ $# -ge 7 ] && [ $# -le 10 ] || fail "wrong arguments"
    token=$2; build "$3"; model "$4"; is_number "$5"; port=$5; kv=$6
    case $kv in {'|'.join(KV_CACHE_TYPES)}) ;; *) fail "not a KV-cache type" ;; esac
    shift 6; for n in "$@"; do is_number "$n"; done
    new_run "$token"
{load}
    cat out; cat err >&2 ;;
  stop)
    count $# 2; is_token "$2"; p=$(cat {runs}/"$2"/{bench_pid} 2>/dev/null) || exit 0
    is_number "$p"; kill -TERM "$p" 2>/dev/null || exit 0
    i=0; while [ $i -lt {STOP_GRACE} ] && kill -0 "$p" 2>/dev/null; do sleep 1; i=$((i + 1)); done
    kill -KILL "$p" 2>/dev/null; true ;;
  *) fail "not one of its actions" ;;
esac
"""
