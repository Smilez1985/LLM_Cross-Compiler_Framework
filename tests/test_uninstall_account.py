"""The account the store service runs as (llmcf) in the install manifest, and its removal (decided by the maintainer on
2026-12-15): written down by the installers when it is their own,
asked for on its own after the service, with No as the answer, never removed while the service is still there, and an
account of that name without the installers' mark is never touched. The persons' data are never removed: on Linux they
then belong to root, on Windows the account's SID is taken out of their rights. The tests choose the system with
uc._on_windows or the `windows` parameter, never by changing os.name."""

import os
import sys
from pathlib import Path

import pytest

from orchestrator.Core import uninstall_components as uc
from orchestrator.utils import install_manifest as im
from orchestrator.utils.install_manifest import Entry
from test_uninstall_packages import Fakes

REPO = Path(__file__).resolve().parent.parent
ACCOUNT = Entry("llmcf-account", "own", "account", "llmcf", "Konto llmcf")
SERVICE = Entry("llmcf-store", "own", "service", "llmcf-store", "Dienst llmcf-store")
OURS_LINUX = uc.AccountInfo(uc.ACCOUNT_COMMENT, "991", "990", "llmcf")
SID = "S-1-5-21-1-2-3-1001"


class TestTheManifest:

    def test_an_account_entry_names_only_the_frameworks_own_account(self, tmp_path):
        target = tmp_path / im.FILE_NAME
        assert im.record(target, ACCOUNT) and im.read(target) == [ACCOUNT]
        with pytest.raises(ValueError):
            im.record(target, Entry("root", "own", "account", "root", "root"))
        target.write_text('{"x": {"scope": "own", "kind": "account", "ref": "root", "title": "x"}}', encoding="utf-8")
        assert im.read(target) == []                      # read from a file: skipped, never removed
        assert im.describe(ACCOUNT) == "Konto llmcf: ein Konto (llmcf)"

    def test_the_command_install_sh_calls_writes_the_account(self, tmp_path):
        target = tmp_path / im.FILE_NAME
        assert im.main(["record", "--file", str(target), "--id", "llmcf-account", "--scope", "own", "--kind", "account",
                        "--ref", "llmcf", "--title", "Konto llmcf"]) == 0
        assert im.read(target) == [ACCOUNT]


class TestLinux:

    def test_userdel_removes_it_and_the_data_then_belong_to_root(self, tmp_path):
        data = tmp_path / "llmcf"
        data.mkdir()
        fakes = Fakes()
        said = uc.remove_account(ACCOUNT, fakes.run, fakes.which, windows=False, data_dir=data,
                                 lookup=lambda name: OURS_LINUX, group_exists=lambda name: True)
        assert said == "entfernt."
        assert fakes.calls == [["/usr/bin/userdel", "llmcf"], ["/usr/bin/chown", "-R", "root", str(data)]]
        assert data.is_dir()                              # the data stay

    def test_the_group_userdel_took_along_comes_back_with_its_number(self, tmp_path):
        fakes = Fakes()
        said = uc.remove_account(ACCOUNT, fakes.run, fakes.which, windows=False, data_dir=tmp_path / "none",
                                 lookup=lambda name: OURS_LINUX, group_exists=lambda name: False)
        assert said == "entfernt."
        assert fakes.calls == [["/usr/bin/userdel", "llmcf"], ["/usr/bin/groupadd", "--gid", "990", "llmcf"]]

    def test_busybox_uses_deluser_and_addgroup(self, tmp_path):
        fakes = Fakes(missing=("userdel", "groupadd"))
        uc.remove_account(ACCOUNT, fakes.run, fakes.which, windows=False, data_dir=tmp_path / "none",
                          lookup=lambda name: OURS_LINUX, group_exists=lambda name: False)
        assert fakes.calls == [["/usr/bin/deluser", "llmcf"], ["/usr/bin/addgroup", "-g", "990", "llmcf"]]

    def test_an_account_without_the_installers_comment_is_never_touched(self, tmp_path):
        fakes = Fakes()
        foreign = uc.AccountInfo("someone else", "1000", "1000", "llmcf")
        said = uc.remove_account(ACCOUNT, fakes.run, fakes.which, windows=False, data_dir=tmp_path,
                                 lookup=lambda name: foreign, group_exists=lambda name: True)
        assert said.startswith("uebersprungen") and fakes.calls == []

    def test_an_account_that_is_gone_already_counts_as_removed(self, tmp_path):
        fakes = Fakes()
        said = uc.remove_account(ACCOUNT, fakes.run, fakes.which, windows=False, data_dir=tmp_path,
                                 lookup=lambda name: None)
        assert said.startswith("entfernt") and fakes.calls == []

    def test_a_refusal_of_userdel_says_the_way_by_hand_and_changes_nothing_else(self, tmp_path):
        fakes = Fakes(returncode=8, stderr="userdel: user llmcf is currently used by process 42")
        said = uc.remove_account(ACCOUNT, fakes.run, fakes.which, windows=False, data_dir=tmp_path,
                                 lookup=lambda name: OURS_LINUX, group_exists=lambda name: False)
        assert said.startswith("nicht entfernt") and "process 42" in said and "sudo userdel llmcf" in said
        assert fakes.calls == [["/usr/bin/userdel", "llmcf"]]

    def test_another_account_name_is_never_passed_to_a_tool(self, tmp_path):
        fakes = Fakes()
        said = uc.remove_account(Entry("x", "own", "account", "root", "x"), fakes.run, fakes.which, windows=False,
                                 lookup=lambda name: OURS_LINUX)
        assert said.startswith("uebersprungen") and fakes.calls == []

    @pytest.mark.skipif(sys.platform == "win32", reason="the user database of Linux")
    def test_the_real_lookup_reads_the_user_database(self):
        root = uc._linux_account("root")
        assert root is not None and root.ident == "0" and root.group_id == "0"
        assert uc._linux_account("no-such-account-lcf") is None


class TestWindows:

    def test_the_account_its_rights_and_its_password_go_the_data_stay(self, tmp_path):
        data, service, install = tmp_path / "llmcf", tmp_path / "llmcf-service", tmp_path / "install"
        for folder in (data, service / "logs", install / ".venv", tmp_path / "python"):
            folder.mkdir(parents=True)
        (install / ".venv" / "pyvenv.cfg").write_text(f"home = {tmp_path / 'python'}\n", encoding="utf-8")
        (service / "account.dpapi").write_text("sealed")
        fakes, lsa_calls = Fakes(), []
        said = uc.remove_account(ACCOUNT, fakes.run, fakes.which, windows=True, install_dir=install, data_dir=data,
                                 service_dir=service, lookup=lambda name: uc.AccountInfo(uc.ACCOUNT_DESCRIPTION, SID),
                                 lsa=lambda sid: lsa_calls.append(sid) or 0)
        assert said == "entfernt."
        assert fakes.calls[0][0] == "/usr/bin/powershell" and "Remove-LocalUser -Name 'llmcf'" in fakes.calls[0][-1]
        assert "SpecialAccounts\\UserList' -Name 'llmcf'" in fakes.calls[0][-1]
        assert lsa_calls == [SID]
        icacls = [c[1:] for c in fakes.calls[1:]]
        assert icacls == [[str(data), "/remove", f"*{SID}", "/T", "/C"],
                          [str(service / "logs"), "/remove", f"*{SID}", "/T", "/C"],
                          [str(install), "/remove", f"*{SID}"],
                          [str(tmp_path / "python"), "/remove", f"*{SID}"]]
        assert not (service / "account.dpapi").exists() and data.is_dir()

    def test_an_account_with_another_description_is_never_touched(self, tmp_path):
        fakes = Fakes()
        said = uc.remove_account(ACCOUNT, fakes.run, fakes.which, windows=True, data_dir=tmp_path,
                                 service_dir=tmp_path, lookup=lambda name: uc.AccountInfo("a person", SID),
                                 lsa=lambda sid: 0)
        assert said.startswith("uebersprungen") and fakes.calls == []

    def test_a_failed_removal_says_the_way_by_hand_and_touches_no_right(self, tmp_path):
        fakes, lsa_calls = Fakes(returncode=1, stderr="Access is denied."), []
        said = uc.remove_account(ACCOUNT, fakes.run, fakes.which, windows=True, data_dir=tmp_path,
                                 service_dir=tmp_path, lookup=lambda name: uc.AccountInfo(uc.ACCOUNT_DESCRIPTION, SID),
                                 lsa=lambda sid: lsa_calls.append(sid) or 0)
        assert said.startswith("nicht entfernt") and "net user llmcf /delete" in said
        assert len(fakes.calls) == 1 and lsa_calls == []

    def test_what_could_not_be_cleaned_is_named_and_the_account_counts_as_removed(self, tmp_path):
        fakes = Fakes()
        said = uc.remove_account(ACCOUNT, fakes.run, fakes.which, windows=True, data_dir=tmp_path / "none",
                                 service_dir=tmp_path / "none",
                                 lookup=lambda n: uc.AccountInfo(uc.ACCOUNT_DESCRIPTION, SID),
                                 lsa=lambda sid: 5)
        assert said.startswith("entfernt; geblieben:") and "Windows-Fehler 5" in said

    def test_the_lookup_reads_description_and_sid_from_powershell(self):
        fakes = Fakes(stdout=f"found\n{uc.ACCOUNT_DESCRIPTION}\n{SID}\n")
        assert uc._windows_account("llmcf", fakes.run, fakes.which) == uc.AccountInfo(uc.ACCOUNT_DESCRIPTION, SID)
        assert "Get-LocalUser -Name 'llmcf'" in fakes.calls[0][-1]
        assert uc._windows_account("llmcf", Fakes(stdout="").run, fakes.which) is None

    @pytest.mark.skipif(sys.platform != "win32", reason="the local security policy of Windows")
    def test_the_lsa_call_on_an_account_without_rights_is_no_error(self):
        # A SID no account has: the policy holds no rights for it, which counts as done (needs admin rights, as the
        # runner has).
        assert uc.lsa_remove_all_rights("S-1-5-21-1-2-3-987654") == 0


class TestTheUninstaller:

    def _machine(self, tmp_path, *entries):
        machine = tmp_path / "machine" / im.FILE_NAME
        for entry in entries:
            im.record(machine, entry)
        return machine

    def test_after_the_service_it_asks_for_the_account_and_removes_it_on_a_yes(self, tmp_path, monkeypatch):
        monkeypatch.setattr(uc, "UNIT_DIR", tmp_path)
        monkeypatch.setattr(uc, "_on_windows", lambda: False)
        monkeypatch.setattr(uc, "_linux_account", lambda name: OURS_LINUX)
        monkeypatch.setattr(uc, "_linux_group_exists", lambda name: True)
        monkeypatch.setattr(uc.store_protocol, "LINUX_DATA", str(tmp_path / "none"))
        machine = self._machine(tmp_path, SERVICE, ACCOUNT)
        fakes, asked, said = Fakes(), [], []
        removed = uc.uninstall(machine, None, ask=lambda q: asked.append(q) or "j", say=said.append, run=fakes.run,
                               which=fakes.which)
        assert removed == 2 and im.read(machine) == []
        assert asked == ["  Konto llmcf entfernen? [j/N]: "]
        assert fakes.calls.index(["/usr/bin/userdel", "llmcf"]) > fakes.calls.index(
            ["/usr/bin/systemctl", "disable", "--now", "llmcf-store"])
        assert any("[eigene Frage; die Daten darin bleiben immer]" in line for line in said)

    def test_no_is_the_answer_and_the_account_stays_written_down(self, tmp_path, monkeypatch):
        monkeypatch.setattr(uc, "_on_windows", lambda: False)
        monkeypatch.setattr(uc, "_linux_account", lambda name: OURS_LINUX)
        machine = self._machine(tmp_path, ACCOUNT)
        fakes, said = Fakes(), []
        assert uc.uninstall(machine, None, ask=lambda q: "", say=said.append, run=fakes.run, which=fakes.which) == 0
        assert im.read(machine) == [ACCOUNT] and fakes.calls == []
        assert "  Konto llmcf: bleibt." in said

    def test_while_the_service_is_still_there_the_account_is_not_even_asked_for(self, tmp_path, monkeypatch):
        unit_dir = tmp_path / "units"
        unit_dir.mkdir()
        (unit_dir / "llmcf-store.service").mkdir()       # a folder in its place: the service is not removed
        monkeypatch.setattr(uc, "UNIT_DIR", unit_dir)
        monkeypatch.setattr(uc, "_on_windows", lambda: False)
        machine = self._machine(tmp_path, SERVICE, ACCOUNT)
        fakes, asked = Fakes(), []
        assert uc.uninstall(machine, None, ask=lambda q: asked.append(q) or "j", say=lambda t: None, run=fakes.run,
                            which=fakes.which) == 0
        assert asked == [] and im.read(machine) == [SERVICE, ACCOUNT]
        assert ["/usr/bin/userdel", "llmcf"] not in fakes.calls

    def test_the_dry_run_names_the_account_and_asks_nothing(self, tmp_path):
        machine = self._machine(tmp_path, ACCOUNT)
        fakes, asked, said = Fakes(), [], []
        uc.uninstall(machine, None, ask=lambda q: asked.append(q) or "j", say=said.append, run=fakes.run,
                     which=fakes.which, dry_run=True)
        assert asked == [] and fakes.calls == [] and im.read(machine) == [ACCOUNT]


class TestTheInstallers:

    def test_the_marks_are_the_ones_the_installers_give(self):
        install_sh = (REPO / "install.sh").read_text(encoding="utf-8")
        install_bat = (REPO / "install.bat").read_text(encoding="utf-8")
        assert f'STORE_ACCOUNT_COMMENT="{uc.ACCOUNT_COMMENT}"' in install_sh
        assert f'$StoreDescription = "{uc.ACCOUNT_DESCRIPTION}"' in install_bat

    def test_install_sh_writes_the_account_down_only_when_it_is_its_own(self):
        text = (REPO / "install.sh").read_text(encoding="utf-8")
        assert 'store_account_mine "$STORE_ACCOUNT" || return 0' in text
        assert '--kind account' in text and '-g "$STORE_ACCOUNT_COMMENT"' in text
        start = text.index("setup_store_service() {")
        body = text[start:text.index("\n}\n", start)]
        assert body.index("record_store_account") > body.index("ensure_store_account")

    def test_both_names_of_the_account_are_the_same_everywhere(self):
        from orchestrator.store_service import protocol
        assert im.ACCOUNTS == protocol.ACCOUNTS
        first, second = protocol.ACCOUNTS
        install_sh = (REPO / "install.sh").read_text(encoding="utf-8")
        install_bat = (REPO / "install.bat").read_text(encoding="utf-8")
        uninstall_sh = (REPO / "scripts" / "uninstall.sh").read_text(encoding="utf-8")
        for line in (f'STORE_ACCOUNT="{first}"', f'STORE_ACCOUNT_ELSE="{second}"', f'SHARED_GROUP_ELSE="{second}"'):
            assert line in install_sh, line
        assert f'$StoreAccount = "{first}"' in install_bat and f'$StoreAccountElse = "{second}"' in install_bat
        assert f'SHARED_GROUP_ELSE="{second}"' in uninstall_sh

    def test_install_bat_writes_it_down_and_gives_it_the_persons_folders_again(self):
        text = (REPO / "install.bat").read_text(encoding="utf-8")
        assert 'Add-InstalledByUs "$StoreAccount-account" $StoreAccount "Konto $StoreAccount" "account" "own"' in text
        assert '& icacls $PersonDir.FullName /grant:r "*${Sid}:(OI)(CI)F"' in text

    def test_the_uninstallers_name_the_account_only_while_it_is_there(self):
        bat = (REPO / "scripts" / "Uninstall-LLM-Cross-Compiler-Framework.bat").read_bytes()
        check = b'net user %1 2>nul | findstr /C:"llmcf store service (no sign-in)" >nul'
        assert check + b"\r\nIF ERRORLEVEL 1 GOTO :EOF\r\n" in bat
        sh = (REPO / "scripts" / "uninstall.sh").read_text(encoding="utf-8")
        assert f'STORE_ACCOUNT_COMMENT="{uc.ACCOUNT_COMMENT}"' in sh and "$STORE_ACCOUNT_COMMENT" in sh


@pytest.mark.skipif(os.name == "nt", reason="the venv base is read the same everywhere; one system is enough")
def test_the_venv_base_comes_from_pyvenv_cfg(tmp_path):
    (tmp_path / ".venv").mkdir()
    (tmp_path / ".venv" / "pyvenv.cfg").write_text("home = /opt/python\nversion = 3.13\n", encoding="utf-8")
    assert uc._venv_base(tmp_path) == Path("/opt/python")
    assert uc._venv_base(tmp_path / "none") is None
