"""The installers set up the account llmcf and the store service llmcf-store (docs/DESIGN.md, Secrets, sign-in and
accounts, step 1 of the account llmcf), and ask once where the knowledge base is kept.

install.sh: a system account without a login whose main group is the existing group llmcf (the group of everyone who
uses the shared installation), the data folder /var/lib/llmcf (the account's, 0711, owner set again on every run),
a hardened systemd unit, and `llm-cli knowledge storage choose` as the person. Never in a container build, never
without the shared installation, and no failure stops the installation. Every run is install.sh sourced on a fake
root (tests/test_install_shared.FakeRoot); useradd, systemctl and the person's Python are fakes that write down their
calls. install.bat is read for the same steps on Windows; the parts of its PowerShell that run outside Windows are
run in a real pwsh (scripts/Check-PowerShell.ps1 parses all of it) where there is one (CI's Linux runner has it).
"""

import re
import shutil
import subprocess
from pathlib import Path

import pytest

from conftest import REPO_ROOT
from test_install_shared import FakeRoot, needs_bash

INSTALL_SH = REPO_ROOT / "install.sh"
INSTALL_BAT = REPO_ROOT / "install.bat"
PWSH = shutil.which("pwsh")
needs_pwsh = pytest.mark.skipif(PWSH is None, reason="needs pwsh")


class StoreRoot(FakeRoot):
    """FakeRoot plus the account database, useradd, systemctl and a systemd that runs (or not)."""

    def __init__(self, tmp_path: Path, account="", systemd=True, **kw):
        super().__init__(tmp_path, **kw)
        log = f'echo "$(basename "$0") $*" >> "{self.log}"'
        self.data = tmp_path / "var-lib-llmcf"
        self.units = tmp_path / "units"
        self.units.mkdir()
        self.run_dir = tmp_path / "run-systemd"
        if systemd:
            self.run_dir.mkdir()
        self.socket = tmp_path / "store.sock"
        made = tmp_path / "account-made"
        if account:
            made.write_text(f"llmcf:x:990:990:{account}:/var/lib/llmcf:/usr/sbin/nologin\n")
        self.fake("getent", f'{log}\ncase "$1" in passwd) cat "{made}" 2> /dev/null ;; '
                            f'*) [ -f "{tmp_path}/group-made" ] ;; esac')
        self.fake("useradd", f'{log}\ntouch "{made}"')
        self.fake("systemctl", log)
        self.fake("sleep", "exit 0")

    def run(self, script, user="bob"):
        prefix = (f'STORE_DATA="{self.data}"; STORE_UNIT_DIR="{self.units}"; SYSTEMD_RUN_DIR="{self.run_dir}"; '
                  f'STORE_SOCKET="{self.socket}"; STORE_SOCKET_WAIT=1; ')
        return super().run(prefix + script, user=user)

    def person_python(self):
        """The installation's Python: it writes down how it was called."""
        python = self.install / ".venv" / "bin" / "python"
        python.parent.mkdir(parents=True, exist_ok=True)
        python.write_text(f'#!/bin/sh\necho "python $*" >> "{self.log}"\n')
        python.chmod(0o755)


@needs_bash
def test_the_account_the_data_folder_and_the_hardened_unit(tmp_path):
    root = StoreRoot(tmp_path)
    root.person_python()
    result, calls = root.run("setup_store_service")
    assert result.returncode == 0, result.stderr
    useradd = next(c for c in calls if c.startswith("useradd "))
    assert "--system" in useradd and "--no-create-home" in useradd and "--gid llmcf" in useradd
    assert re.search(r"--shell \S*(nologin|false)", useradd) and useradd.endswith(" llmcf")
    assert f"chown -R llmcf:llmcf {root.data}" in calls and f"chmod 0711 {root.data}" in calls
    unit = (root.units / "llmcf-store.service").read_text()
    for line in ("User=llmcf", "Group=llmcf", "ProtectSystem=strict", "ProtectHome=true",
                 f"ReadWritePaths={root.data}", "NoNewPrivileges=true", "PrivateTmp=true",
                 "SystemCallFilter=@system-service", "RuntimeDirectory=llmcf",
                 "RestrictAddressFamilies=AF_UNIX AF_INET AF_INET6",
                 f"ExecStart={root.install}/.venv/bin/python -m orchestrator.store_service --address {root.socket} "
                 f"--data {root.data}"):
        assert line in unit, line
    assert ["systemctl daemon-reload", "systemctl enable llmcf-store", "systemctl restart llmcf-store"] == \
        [c for c in calls if c.startswith("systemctl ")]
    assert "Socket" in result.stdout and "journalctl -u llmcf-store" in result.stdout   # no socket in this fake
    # written down in the installation's manifest, so the uninstaller removes it with the installation
    record = next(c for c in calls if "orchestrator.utils.install_manifest record" in c)
    assert f"--file {root.install}/install-manifest.json" in record and "--kind service" in record
    assert "--ref llmcf-store" in record and "--scope own" in record


@needs_bash
def test_an_existing_account_stays_and_the_owner_is_set_again(tmp_path):
    root = StoreRoot(tmp_path, account="llmcf store service")
    result, calls = root.run("setup_store_service")
    assert result.returncode == 0, result.stderr
    assert not any(c.startswith("useradd ") for c in calls)
    assert f"chown -R llmcf:llmcf {root.data}" in calls


def group_root(tmp_path, *accounts, folder_group="root", groups=("llmcf:x:1000:",)):
    """A StoreRoot with this account database: `accounts` as lines of passwd, `groups` as lines of group."""
    root = StoreRoot(tmp_path, groups="bob")
    (tmp_path / "passwd").write_text("".join(f"{line}\n" for line in accounts))
    (tmp_path / "group").write_text("".join(f"{line}\n" for line in groups))
    root.fake("getent", f'if [ -z "$2" ]; then cat "{tmp_path}/$1"; else grep "^$2:" "{tmp_path}/$1"; fi')
    root.fake("groupadd", f'echo "groupadd $*" >> "{root.log}"\necho "$2:x:991:" >> "{tmp_path}/group"')
    root.fake("stat", f"echo {folder_group}")
    return root


PERSON = "llmcf:x:1000:1000:,,,:/srv/llmcf:/bin/bash"
OWN = "llmcf:x:990:1000:llmcf store service:/var/lib/llmcf:/usr/sbin/nologin"


@needs_bash
@pytest.mark.parametrize("person", [PERSON, PERSON.replace(",,,", "Somebody,,,")])
def test_beside_a_person_s_account_the_service_gets_the_other_name(tmp_path, person):
    """The service would otherwise run with the rights of that person's own programs (install.bat does the same)."""
    root = group_root(tmp_path, person, groups=("llmcf:x:1000:",))
    result, calls = root.run("choose_shared_group; setup_store_service")
    assert result.returncode == 0, result.stdout + result.stderr
    useradd = next(c for c in calls if c.startswith("useradd "))
    assert useradd.endswith(" llmccf") and "--gid llmccf" in useradd
    unit = (root.units / "llmcf-store.service").read_text()
    assert "User=llmccf" in unit and "Group=llmccf" in unit and "RuntimeDirectory=llmcf\n" in unit


@needs_bash
@pytest.mark.parametrize("others", [(PERSON,), ()])
def test_an_own_account_of_the_other_name_is_used_again(tmp_path, others):
    own = "llmccf:x:990:991:llmcf store service:/var/lib/llmcf:/usr/sbin/nologin"
    result, calls = group_root(tmp_path, *others, own).run("setup_store_service")
    assert result.returncode == 0 and "systemctl enable llmcf-store" in calls, result.stdout + result.stderr
    assert not any(c.startswith("useradd") for c in calls) and any(c.startswith("chown -R llmccf:") for c in calls)


@needs_bash
def test_two_accounts_of_others_get_no_service(tmp_path):
    second = "llmccf:x:1001:1001::/srv/other:/bin/sh"
    root = group_root(tmp_path, PERSON, second, groups=())
    result, calls = root.run("plan_store_service; setup_store_service; echo went-on")
    assert result.returncode == 0 and "went-on" in result.stdout, result.stderr
    assert result.stdout.count("eigenen Konto") == 2
    assert not any(c.split()[0] in ("useradd", "chown", "systemctl", "python") for c in calls), calls
    assert not root.data.exists() and not (root.units / "llmcf-store.service").exists()


@needs_bash
def test_nobody_is_taken_into_the_private_group_of_a_person(tmp_path):
    """Linux makes a group of an account's name for it alone; a member could read that person's home (0750)."""
    result, calls = group_root(tmp_path, PERSON).run('ensure_shared_group; echo "group=$SHARED_GROUP"')
    assert result.returncode == 0 and "group=llmccf" in result.stdout, result.stdout + result.stderr
    assert "groupadd --system llmccf" in calls and "usermod -aG llmccf bob" in calls
    assert not any(c.endswith("-aG llmcf bob") for c in calls)


@needs_bash
@pytest.mark.parametrize("accounts", [(OWN,), ()])
def test_the_installer_s_own_group_stays_on_a_second_run(tmp_path, accounts):
    result, calls = group_root(tmp_path, *accounts).run("ensure_shared_group; ensure_shared_group")
    assert result.returncode == 0 and "usermod -aG llmcf bob" in calls, result.stdout + result.stderr
    assert not any(c.startswith("groupadd") for c in calls)


@needs_bash
def test_an_installation_keeps_its_other_group(tmp_path):
    root = group_root(tmp_path, folder_group="llmccf", groups=("llmccf:x:991:",))
    root.install.mkdir(parents=True, exist_ok=True)
    result, calls = root.run("ensure_shared_group")
    assert result.returncode == 0 and "usermod -aG llmccf bob" in calls, result.stdout + result.stderr


@needs_bash
def test_two_private_groups_stop_before_anybody_is_taken_in(tmp_path):
    root = group_root(tmp_path, PERSON, "other:x:1001:1001::/srv/other:/bin/sh",
                      groups=("llmcf:x:1000:", "llmccf:x:1001:"))
    result, calls = root.run("ensure_shared_group; echo went-on")
    assert result.returncode == 1 and "went-on" not in result.stdout
    assert not any(c.startswith(("usermod", "groupadd")) for c in calls)
    main = INSTALL_SH.read_text(encoding="utf-8").split("\nmain() {")[1]
    assert main.index("choose_shared_group") < main.index("setup_system")   # before anything is changed


@needs_bash
def test_the_dry_run_names_a_person_s_account_of_that_name(tmp_path):
    result, _ = StoreRoot(tmp_path, account="Somebody,,,").run("plan_store_service")
    assert result.returncode == 0 and "nicht dieser Installer angelegt" in result.stdout, result.stderr
    assert "Dienst llmcf-store:" not in result.stdout and "knowledge storage choose" in result.stdout


@needs_bash
def test_the_dry_run_names_the_other_account_and_group_and_changes_nothing(tmp_path):
    result, calls = group_root(tmp_path, PERSON).run("plan_store_service")
    assert result.returncode == 0 and "nutzt die Gruppe llmccf" in result.stdout, result.stdout + result.stderr
    assert "Konto llmccf: neu" in result.stdout
    assert not any(c.startswith(("usermod", "groupadd", "chown", "useradd")) for c in calls)


@needs_bash
def test_without_systemd_the_account_is_set_up_and_the_framework_stays_in_the_persons_account(tmp_path):
    root = StoreRoot(tmp_path, systemd=False)
    result, calls = root.run("setup_store_service")
    assert result.returncode == 0, result.stderr
    assert any(c.startswith("useradd ") for c in calls) and not any(c.startswith("systemctl") for c in calls)
    assert "Ohne laufendes systemd" in result.stdout and "eigenen Konto" in result.stdout
    assert not (root.units / "llmcf-store.service").exists()


@needs_bash
@pytest.mark.parametrize("case", ["not_shared", "container"])
def test_nothing_without_the_shared_installation_or_in_a_container_build(tmp_path, case):
    root = StoreRoot(tmp_path, ready=(case != "not_shared"))
    result, calls = root.run(("CONTAINER_BUILD=1; " if case == "container" else "") + "setup_store_service")
    assert result.returncode == 0, result.stderr
    assert not any(c.split()[0] in ("useradd", "systemctl", "chown") for c in calls)


@needs_bash
def test_a_failing_service_never_stops_the_installation(tmp_path):
    root = StoreRoot(tmp_path)
    root.fake("systemctl", f'echo "systemctl $*" >> "{root.log}"; [ "$1" != restart ]')
    result, calls = root.run("setup_store_service; echo AFTER")
    assert result.returncode == 0 and "AFTER" in result.stdout
    assert "ließ sich nicht starten" in result.stdout and "journalctl -u llmcf-store" in result.stdout


@needs_bash
def test_the_store_is_chosen_as_the_person_never_as_root(tmp_path):
    root = StoreRoot(tmp_path)
    root.person_python()
    result, calls = root.run("setup_store_choice")
    assert result.returncode == 0, result.stderr
    assert any(c.startswith("sudo -H -u bob ") for c in calls)
    assert "python -m orchestrator.cli knowledge storage choose" in calls
    result, calls = root.run('STORE_CHOICE=vault; setup_store_choice')
    assert "python -m orchestrator.cli knowledge storage choose vault" in calls
    before = len(calls)
    result, calls = root.run("setup_store_choice", user="root")
    assert "nicht root" in result.stdout and not any(c.startswith("python") for c in calls[before:])


@needs_bash
def test_an_unknown_store_stops_before_anything_is_installed(tmp_path):
    root = StoreRoot(tmp_path)
    result, _ = root.run("ditto_option --knowledge-store=cloud")
    assert result.returncode != 0 and "--knowledge-store" in result.stdout + result.stderr
    result, _ = root.run("ditto_option --knowledge-store=vault; echo \"$STORE_CHOICE\"")
    assert result.returncode == 0 and result.stdout.strip().endswith("vault")


@needs_bash
def test_the_dry_run_names_the_account_the_service_and_the_choice(tmp_path):
    root = StoreRoot(tmp_path)
    result, calls = root.run("plan_store_service")
    assert result.returncode == 0, result.stderr
    assert "Konto llmcf: neu" in result.stdout and "Dienst llmcf-store" in result.stdout
    assert "knowledge storage choose" in result.stdout
    assert not any(c.split()[0] in ("useradd", "systemctl") for c in calls)


def test_the_service_comes_after_the_shared_part_and_the_choice_for_every_person():
    text = INSTALL_SH.read_text(encoding="utf-8")
    main = text[text.index("main() {"):]
    order = [main.index(step) for step in ("share_installation", "record_installation", "setup_store_service",
                                           "setup_mode", "setup_store_choice", "setup_ditto")]
    assert order == sorted(order)
    person = text[text.index("person_install() {"):]
    person = person[:person.index("\n}\n")]
    assert "setup_store_choice" in person and "setup_store_service" not in person


def test_install_bat_sets_up_the_account_and_the_service_on_windows():
    text = INSTALL_BAT.read_text(encoding="utf-8")
    for needed in ("New-LocalUser", "SeServiceLogonRight", "LsaAddAccountRights", "ProtectedData", "LocalMachine",
                   "llmcf-store", "nssm", "icacls", "knowledge storage choose", "--knowledge-store="):
        assert needed in text, needed


def bat_text() -> str:
    return INSTALL_BAT.read_text(encoding="utf-8")


def store_block() -> str:
    text = bat_text()
    return text[text.index("# STORE-BEGIN"):text.index("# STORE-END")]


def run_pwsh(script: str, tmp_path: Path) -> subprocess.CompletedProcess:
    assert PWSH is not None, "needs_pwsh: only where pwsh is installed"
    return subprocess.run([PWSH, "-NoProfile", "-NonInteractive", "-Command", script], capture_output=True, text=True,
                          timeout=180, cwd=tmp_path, env={"PATH": "/usr/bin:/bin:/usr/local/bin", "HOME": str(tmp_path),
                                                          "DOTNET_SYSTEM_GLOBALIZATION_INVARIANT": "1"})


def test_install_bat_stops_the_service_before_its_files_are_replaced_and_starts_it_after():
    text = bat_text()
    stop = text.index('Stop-Service -Name "llmcf-store"')
    assert stop < text.index("[2/5] Installiere Dateien") < text.index("[3/5] Erstelle Python Environment")
    setup = text.index("\n    Install-StoreService\n")
    assert text.index("Set-Content $LauncherBat $BatContent") < setup
    # NSSM is written down in the manifest
    assert setup < text.index('Save-InstallManifest (Join-Path $InstallDir "install-manifest.json")')
    assert setup < text.index("[Wissensbasis]") < text.index('Write-Host "Installation Erfolgreich!"')
    around = text[setup - 20:setup + 300]
    assert "catch" in around and "Write-Error" not in around                 # a failure never stops the installation


def test_install_bat_keeps_the_password_away_from_persons_and_command_lines():
    block = store_block()
    assert "DataProtectionScope]::LocalMachine" in block
    rights = block[block.index("function Set-StoreFolderRights"):block.index("function Add-StoreReadRight")]
    assert "/inheritance:r" in rights and "S-1-5-18" in block and "S-1-5-32-544" in block
    password = block[block.index("function Get-StoreAccountPassword"):block.index("function Get-VenvBase")]
    kept = password.index("if ($User -and $Known) { return $Known }")
    assert password.index("$User.Description -ne $StoreDescription") < kept < password.index("New-StorePassword")
    assert "$User.Description -ne $StoreDescription" in password    # another account llmcf is never changed
    config = block[block.index("function Set-StoreServiceConfig"):block.index("function Test-StorePipe")]
    assert "StartPassword = $Password" in config and "ObjectName" not in config  # Win32_Service.Change, not nssm's argv
    assert re.search(r'StoreDescription = "([^"]{1,48})"', block)              # a local account's description limit
    for right in ("SeServiceLogonRight", "SeDenyInteractiveLogonRight", "SeDenyNetworkLogonRight",
                  "SeDenyRemoteInteractiveLogonRight"):
        assert right in block


def test_install_bat_refuses_a_python_of_one_person_for_the_service():
    block = store_block()
    install = block[block.index("function Install-StoreService"):]
    assert "Split-Path -Parent $env:PUBLIC" in install and "--scope machine" in install
    assert install.index("Get-VenvBase") < install.index("Get-StoreAccountPassword")


def test_install_bat_asks_for_the_store_as_the_signed_in_person_only():
    text = bat_text()
    step = text[text.index("[Wissensbasis] Wo die"):text.index('Write-Host "Installation Erfolgreich!"')]
    assert "$SignedIn -ne $Elevated" in step and "nicht fuer das Administratorkonto" in step
    assert '"knowledge", "storage", "choose"' in step and "$ChooseArgs += $StoreChoice" in step
    assert 'if ($StoreChoice -notin @("", "qdrant-edge", "vault"))' in text


@needs_pwsh
@pytest.mark.parametrize("accounts, chosen", [("", "llmcf"), ("llmcf=ours", "llmcf"), ("llmcf=x", "llmccf"),
                                              ("llmccf=ours", "llmccf"), ("llmcf=x;llmccf=ours", "llmccf"),
                                              ("llmcf=x;llmccf=x", "llmcf")])
def test_install_bat_takes_the_other_name_beside_a_persons_account(tmp_path, accounts, chosen):
    block = store_block()
    select = block[block.index("function Select-StoreAccount"):block.index("# The account's password: the kept one")]
    lines = "\n".join(line for line in block.splitlines()
                      if line.startswith(("$StoreAccount", "$StoreDescription", "$StoreService =")))
    fake = ("function Get-LocalUser { param($Name, $ErrorAction) foreach ($One in '" + accounts + "'.Split(';')) { "
            "$Pair = $One.Split('='); if ($Pair[0] -eq $Name) { $Text = $(if ($Pair[1] -eq 'ours') "
            "{ $StoreDescription } else { 'somebody' }); return [pscustomobject]@{ Description = $Text } } } }")
    result = run_pwsh("\n".join([lines, fake, select, "'chosen=' + (Select-StoreAccount)"]), tmp_path)
    assert f"chosen={chosen}" in result.stdout, result.stdout + result.stderr


@needs_pwsh
def test_install_bat_store_parts_that_run_outside_windows(tmp_path):
    (tmp_path / "block.ps1").write_text(store_block(), encoding="utf-8")
    venv = tmp_path / "inst" / ".venv"
    venv.mkdir(parents=True)
    (venv / "pyvenv.cfg").write_text("home = C:\\Program Files\\Python313\ninclude-system-site-packages = false\n",
                                     encoding="utf-8")
    run = run_pwsh(f"$env:ProgramData = '{tmp_path}'; $ProgramFiles = '{tmp_path}'; "
                   f"$InstallDir = '{tmp_path / 'inst'}'; "
                   ". (Join-Path $PWD 'block.ps1'); $P = New-StorePassword; "
                   "\"len=$($P.Length) classes=$(($P -cmatch '[A-Z]') -and ($P -cmatch '[a-z]') -and "
                   "($P -match '\\d') -and "
                   "($P -match '[^A-Za-z0-9]'))\"; \"other=$($P -ne (New-StorePassword))\"; \"base=$(Get-VenvBase)\"; "
                   "try { Grant-StoreAccountRight 'S-1-5-18' 'SeServiceLogonRight' | Out-Null } catch { }; "
                   "\"lsa=$([bool]('LcfLsaRights' -as [type]))\"", tmp_path)
    out = run.stdout
    assert "len=44 classes=True" in out and "other=True" in out, out + run.stderr
    assert "base=C:\\Program Files\\Python313" in out, out + run.stderr
    assert "lsa=True" in out, out + run.stderr      # the C# of LsaAddAccountRights compiles



def test_the_uninstallers_remove_the_service_and_name_what_they_leave():
    bat = (REPO_ROOT / "scripts" / "Uninstall-LLM-Cross-Compiler-Framework.bat").read_text(encoding="utf-8")
    for label in (":DO_PARTIAL_UNINSTALL", ":DO_FULL_UNINSTALL"):
        body = bat[bat.index(label):]
        body = body[:body.index("GOTO :CLEANUP_SHORTCUTS")]
        assert body.index("CALL :STORE_SERVICE") < body.index("rmdir /s /q"), label   # its files are not in use
    service = bat[bat.index("\n:STORE_SERVICE\n"):]
    service = service[:service.index("\nGOTO :EOF\n")]
    # the service always goes (the manifest's entry, else sc.exe here); the account only through the manifest's question
    # (here it is only named while it is there and the installer's own), the data never
    assert "sc.exe delete llmcf-store" in service and "CALL :STORE_ACCOUNT_LEFT llmccf" in service
    assert service.count("rmdir") == 1 and 'rmdir /s /q "%ProgramFiles%\\llmcf-store"' in service
    assert "ProgramData%\\llmcf\" rmdir" not in service and "net user" not in service
    named = bat[bat.index("\n:STORE_ACCOUNT_LEFT\n"):]
    named = named[:named.index("\nGOTO :EOF\n")]
    assert [line for line in named.splitlines() if line.startswith("net user")] == [
        'net user %1 2>nul | findstr /C:"llmcf store service (no sign-in)" >nul']
    assert "Administrator: net user %1 /delete" in named
    installer = (REPO_ROOT / "install.bat").read_text(encoding="utf-8")
    assert '$StoreDescription = "llmcf store service (no sign-in)"' in installer
    # the data folder tells the framework that the account is set up, so it comes after the account
    steps = installer[installer.index("function Install-StoreService"):]
    assert steps.index("$Password = Get-StoreAccountPassword") < steps.index("-Path $StoreData |")
    sh = (REPO_ROOT / "scripts" / "uninstall.sh").read_text(encoding="utf-8")
    note = sh[sh.index("closing_note() {"):]
    note = note[:note.index("\n}\n")]
    assert "for account in llmcf llmccf; do" in note and "sudo userdel $account" in note
    assert "Nicht entfernt: $STORE_DATA" in note and 'STORE_DATA="/var/lib/llmcf"' in sh
