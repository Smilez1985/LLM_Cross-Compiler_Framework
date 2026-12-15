"""The service the installer set up (llmcf-store) in the install manifest, and its removal: written down by both
installers as the framework's own (`service`), removed by the uninstaller always with the installation, before the
questions and without one of its own (decided by the maintainer on 2026-12-15: "der uninstaller soll den dienst immer
entfernen"). Only the framework's own service can be named. The tests choose the system with uc._on_windows, never
by changing os.name, which pathlib reads as well (on Windows a Path made then is a PosixPath, which cannot be made
there)."""

from pathlib import Path

from orchestrator.Core import uninstall_components as uc
from orchestrator.utils import install_manifest as im
from orchestrator.utils.install_manifest import Entry
from test_uninstall_packages import Fakes

SERVICE = Entry("llmcf-store", "own", "service", "llmcf-store", "Dienst llmcf-store")


def test_a_service_entry_names_only_the_frameworks_own_service(tmp_path):
    target = tmp_path / im.FILE_NAME
    assert im.record(target, SERVICE)
    assert im.read(target) == [SERVICE]
    other = Entry("sshd", "own", "service", "sshd", "Another service")
    try:
        im.record(target, other)
        raise AssertionError("another service was written down")
    except ValueError:
        pass
    target.write_text('{"x": {"scope": "own", "kind": "service", "ref": "sshd", "title": "x"}}', encoding="utf-8")
    assert im.read(target) == []                    # read from a file: skipped, never removed
    assert im.describe(SERVICE) == "Dienst llmcf-store: ein Dienst (llmcf-store)"


def test_the_command_install_sh_calls_writes_the_service(tmp_path):
    target = tmp_path / im.FILE_NAME
    assert im.main(["record", "--file", str(target), "--id", "llmcf-store", "--scope", "own", "--kind", "service",
                    "--ref", "llmcf-store", "--title", "Dienst llmcf-store"]) == 0
    assert im.read(target) == [SERVICE]


def test_linux_disables_and_stops_the_unit_and_removes_its_file(tmp_path):
    unit = tmp_path / "llmcf-store.service"
    unit.write_text("[Service]\n")
    fakes = Fakes()
    assert uc.remove_service(SERVICE, fakes.run, fakes.which, windows=False, unit_dir=tmp_path) == "entfernt."
    assert fakes.calls == [["/usr/bin/systemctl", "disable", "--now", "llmcf-store"],
                           ["/usr/bin/systemctl", "daemon-reload"]]
    assert not unit.exists()


def test_windows_removes_the_nssm_service_and_its_copy_of_nssm(tmp_path):
    tool = tmp_path / "llmcf-store"
    tool.mkdir()
    (tool / "nssm.exe").write_text("")
    fakes = Fakes()
    assert uc.remove_service(SERVICE, fakes.run, fakes.which, windows=True, tool_dir=tool) == "entfernt."
    assert fakes.calls == [[str(tool / "nssm.exe"), "stop", "llmcf-store"],
                           [str(tool / "nssm.exe"), "remove", "llmcf-store", "confirm"]]
    assert not tool.exists()


def test_windows_without_nssm_removes_it_with_sc_and_a_failure_says_the_way_by_hand(tmp_path):
    fakes = Fakes(returncode=1060, stderr="The specified service does not exist")
    said = uc.remove_service(SERVICE, fakes.run, fakes.which, windows=True, tool_dir=tmp_path / "none")
    assert [c[1:] for c in fakes.calls] == [["stop", "llmcf-store"], ["delete", "llmcf-store"]]
    assert said.startswith("nicht entfernt") and "sc.exe delete llmcf-store" in said


def test_another_service_name_is_never_passed_to_a_tool():
    fakes = Fakes()
    other = Entry("x", "own", "service", "sshd", "x")
    assert uc.remove_service(other, fakes.run, fakes.which, windows=False).startswith("uebersprungen")
    assert fakes.calls == []


def test_the_uninstaller_removes_the_service_always_without_a_question(tmp_path, monkeypatch):
    monkeypatch.setattr(uc, "UNIT_DIR", tmp_path)
    monkeypatch.setattr(uc, "_on_windows", lambda: False)
    machine = tmp_path / "machine" / im.FILE_NAME
    im.record(machine, SERVICE)
    im.record(machine, Entry("searx", "own", "folder", str(machine.parent / "searx"), "Suchmaschine"))
    fakes, asked, said = Fakes(), [], []
    removed = uc.uninstall(machine, None, ask=lambda q: asked.append(q) or "", say=said.append, run=fakes.run,
                           which=fakes.which)
    assert removed == 1 and [e.id for e in im.read(machine)] == ["searx"]   # the service went, the folder was asked
    assert len(asked) == 1 and "llmcf-store" not in asked[0]
    assert any("Dienst llmcf-store: entfernt." in line for line in said)
    assert any("[wird immer mit der Installation entfernt]" in line for line in said)


def test_a_service_that_could_not_be_removed_stays_written_down(tmp_path, monkeypatch):
    monkeypatch.setattr(uc, "_on_windows", lambda: False)
    machine = tmp_path / im.FILE_NAME
    im.record(machine, SERVICE)
    unit_dir = Path(tmp_path / "ro")
    unit_dir.mkdir()
    (unit_dir / "llmcf-store.service").mkdir()          # a folder in its place: unlink fails
    monkeypatch.setattr(uc, "UNIT_DIR", unit_dir)
    fakes = Fakes()
    assert uc.uninstall(machine, None, ask=lambda q: "", say=lambda t: None, run=fakes.run, which=fakes.which) == 0
    assert im.read(machine) == [SERVICE]


def test_the_dry_run_names_the_service_and_removes_nothing(tmp_path):
    machine = tmp_path / im.FILE_NAME
    im.record(machine, SERVICE)
    fakes, said = Fakes(), []
    uc.uninstall(machine, None, say=said.append, run=fakes.run, which=fakes.which, dry_run=True)
    assert fakes.calls == [] and im.read(machine) == [SERVICE]
    assert any("[wird immer mit der Installation entfernt]" in line for line in said)
