"""The store service llmcf-store, step 1 of the account llmcf (docs/DESIGN.md, Secrets, sign-in and accounts): the
protocol (JSON with a length and a version, one request per connection), the channel that names the caller by the
operating system (SO_PEERCRED on Linux, the pipe client's token on Windows), each person's folder (readable for that
person only, written only by the service), the one client and Mojo Oracle's check."""

import os
import struct
import sys
import tempfile
import threading
from pathlib import Path
from types import SimpleNamespace

import pytest

from orchestrator.store_service import channel, client, folders, protocol
from orchestrator.store_service.channel import Caller, ChannelServer
from orchestrator.store_service.service import StoreService, service_version

linux_only = pytest.mark.skipif(not sys.platform.startswith("linux"), reason="SO_PEERCRED and ACLs: Linux")
windows_only = pytest.mark.skipif(os.name != "nt", reason="the named pipe: Windows")


# --- the protocol -----------------------------------------------------------------------------------------------------

def reader(data: bytes):
    view = {"at": 0}

    def read_exact(n):
        chunk = data[view["at"]:view["at"] + n]
        if len(chunk) < n:
            raise EOFError
        view["at"] += n
        return chunk
    return read_exact


def test_a_message_is_its_length_then_its_json_object():
    message = protocol.request("hello", extra="ä")
    data = protocol.encode(message)
    assert struct.unpack(">I", data[:4])[0] == len(data) - 4
    assert protocol.read_message(reader(data)) == {"protocol": 2, "op": "hello", "extra": "ä"}
    with pytest.raises(protocol.ProtocolError, match="object"):
        protocol.read_message(reader(struct.pack(">I", 2) + b"[]"))
    with pytest.raises(protocol.ProtocolError, match="not JSON"):
        protocol.read_message(reader(struct.pack(">I", 3) + b"{x}"))
    with pytest.raises(protocol.ProtocolError, match="larger"):
        protocol.read_message(reader(struct.pack(">I", protocol.MAX_MESSAGE + 1)))
    with pytest.raises(protocol.ProtocolError, match="larger"):
        protocol.encode({"big": "x" * protocol.MAX_MESSAGE})


def test_the_service_answers_its_protocol_only_and_names_no_unknown_request_at_length():
    service = StoreService(Path(tempfile.gettempdir()))
    caller = Caller("alice", "1000", "uid")
    assert service.handle(caller, {"protocol": 1, "op": "ping"})["error"] == protocol.E_PROTOCOL
    assert service.handle(caller, protocol.request("ping")) == {"protocol": 2, "ok": True, "pong": True}
    reply = service.handle(caller, protocol.request("x" * 200))
    assert reply["error"] == protocol.E_UNKNOWN_OP and len(reply["message"]) < 120


# --- each person's folder ---------------------------------------------------------------------------------------------

@pytest.mark.parametrize("name", ["", ".", "..", "a/b", "-x", "a b", "ä"])
def test_a_name_that_cannot_name_a_folder_is_refused(name):
    with pytest.raises(folders.FolderRefused):
        folders.folder_name(Caller(name, "1000", "uid"))


def test_root_and_a_windows_domain():
    with pytest.raises(folders.FolderRefused, match="root"):
        folders.folder_name(Caller("root", "0", "uid"))
    assert folders.folder_name(Caller("PC\\Alice", "S-1-5-21-1-2-3-1001", "sid")) == "Alice"


def test_the_acl_gives_the_person_read_and_the_group_and_others_nothing():
    acl = folders.person_acl(1000, folder=True)
    assert folders.decode_acl(folders.encode_acl(acl)) == [
        (folders.USER_OBJ, 7, 0xFFFFFFFF), (folders.USER, 5, 1000), (folders.GROUP_OBJ, 0, 0xFFFFFFFF),
        (folders.MASK, 5, 0xFFFFFFFF), (folders.OTHER, 0, 0xFFFFFFFF)]
    assert dict((t, p) for t, p, _ in folders.person_acl(1000, folder=False))[folders.USER] == folders.READ
    with pytest.raises(ValueError):
        folders.decode_acl(struct.pack("<I", 1))


def test_on_windows_the_person_reads_and_the_service_system_and_administrators_own_it():
    argv = folders.windows_grant_argv(Path("C:/ProgramData/llmcf/alice"), "S-1-5-21-9-9-9-1005", "S-1-5-21-9-9-9-1001")
    assert argv[0].lower().endswith("icacls.exe") and "/inheritance:r" in argv
    assert "*S-1-5-21-9-9-9-1001:(OI)(CI)RX" in argv and "*S-1-5-21-9-9-9-1005:(OI)(CI)F" in argv
    assert "*S-1-5-18:(OI)(CI)F" in argv and "*S-1-5-32-544:(OI)(CI)F" in argv
    assert not any(":(OI)(CI)" in a and "S-1-5-32-545" in a for a in argv)   # not every user


@linux_only
def test_the_folder_is_made_once_with_the_persons_acl(tmp_path):
    service = StoreService(tmp_path)
    reply = service.hello(Caller("alice", "4242", "uid"))
    folder = tmp_path / "alice"
    assert reply["ok"] and reply["person"] == "alice" and reply["folder"] == str(folder)
    assert reply["folder_created"] and reply["service_version"] == service_version()
    if not reply["folder_readable"]:
        pytest.skip(f"this file system keeps no ACLs: {reply['problem']}")
    for attribute in (folders.ACL_ACCESS, folders.ACL_DEFAULT):
        entries = folders.decode_acl(os.getxattr(folder, attribute))
        assert (folders.USER, 5, 4242) in entries and (folders.GROUP_OBJ, 0, 0xFFFFFFFF) in entries
    assert not service.hello(Caller("alice", "4242", "uid"))["folder_created"]


def test_a_link_in_place_of_the_folder_is_refused(tmp_path):
    (tmp_path / "elsewhere").mkdir()
    try:
        (tmp_path / "alice").symlink_to(tmp_path / "elsewhere", target_is_directory=True)
    except OSError:
        pytest.skip("this account may not make links here")
    reply = StoreService(tmp_path).hello(Caller("alice", "4242", "uid"))
    assert reply["error"] == protocol.E_REFUSED and "something else" in reply["message"]


# --- the vault's .obsidian/, the one folder the person writes (part 2d-3b) -------------------------------------------

def test_the_settings_acl_gives_the_person_and_the_service_everything_and_the_group_and_others_nothing():
    full = folders.READ | folders.WRITE | folders.EXECUTE
    access = folders.decode_acl(folders.encode_acl(folders.settings_acl(1000, 999, False)))
    assert access == [(folders.USER_OBJ, full, 0xFFFFFFFF), (folders.USER, full, 1000),
                      (folders.GROUP_OBJ, 0, 0xFFFFFFFF), (folders.MASK, full, 0xFFFFFFFF),
                      (folders.OTHER, 0, 0xFFFFFFFF)]
    default = folders.decode_acl(folders.encode_acl(folders.settings_acl(1000, 999, True)))
    assert (folders.USER, full, 999) in default and (folders.USER, full, 1000) in default
    assert [e for e in default if e[0] == folders.USER] == [(folders.USER, full, 999), (folders.USER, full, 1000)]
    # A service that runs as the person (a test, a checkout) names that account once: the kernel takes no twin.
    assert [e for e in folders.settings_acl(1000, 1000, True) if e[0] == folders.USER] == [(folders.USER, full, 1000)]


def test_on_windows_the_person_may_change_the_vaults_settings_folder_beside_what_it_inherits():
    argv = folders.windows_settings_argv(Path("C:/ProgramData/llmcf/alice/vault/.obsidian"), "S-1-5-21-9-9-9-1001")
    assert argv[0].lower().endswith("icacls.exe") and argv[1].endswith(".obsidian")
    assert argv[2:] == ["/grant:r", "*S-1-5-21-9-9-9-1001:(OI)(CI)M"]
    assert "/inheritance:r" not in argv   # the service, SYSTEM and the administrators keep full control


@linux_only
def test_the_vaults_settings_folder_is_made_for_the_person_once_there_is_a_vault(tmp_path):
    service = StoreService(tmp_path)
    caller = Caller("alice", "4242", "uid")
    first = service.hello(caller)
    if not first["folder_readable"]:
        pytest.skip(f"this file system keeps no ACLs: {first['problem']}")
    settings = tmp_path / "alice" / "vault" / ".obsidian"
    assert first["vault_settings_problem"] == "" and not settings.exists()   # no vault, no settings folder
    (tmp_path / "alice" / "vault").mkdir()
    assert service.hello(caller)["vault_settings_problem"] == ""
    full = folders.READ | folders.WRITE | folders.EXECUTE
    access = folders.decode_acl(os.getxattr(settings, folders.ACL_ACCESS))
    assert (folders.USER, full, 4242) in access and (folders.GROUP_OBJ, 0, 0xFFFFFFFF) in access
    assert (folders.OTHER, 0, 0xFFFFFFFF) in access
    default = folders.decode_acl(os.getxattr(settings, folders.ACL_DEFAULT))
    assert (folders.USER, full, 4242) in default
    assert os.geteuid() == 4242 or (folders.USER, full, os.geteuid()) in default
    # The person's folder above stays readable only: the settings folder is the one place they write.
    assert (folders.USER, 5, 4242) in folders.decode_acl(os.getxattr(tmp_path / "alice", folders.ACL_ACCESS))


@linux_only
def test_a_request_that_made_the_vault_has_its_settings_folder_made_before_the_answer(tmp_path):
    service = StoreService(tmp_path)
    caller = Caller("alice", str(os.geteuid()), "uid") if os.geteuid() else Caller("alice", "4242", "uid")
    state = service._folder(caller)
    assert isinstance(state, folders.FolderState)
    (state.path / "vault").mkdir()   # as a move or a change of store into the vault makes it
    service._own_settings(caller, state.path)
    assert (state.path / "vault" / ".obsidian").is_dir()
    marker = state.path / "vault" / ".obsidian" / "kept.json"
    marker.write_text("{}", encoding="utf-8")
    service._own_settings(caller, state.path)   # made already: left as it is
    assert marker.is_file()


def test_something_else_in_place_of_the_settings_folder_is_left_and_named(tmp_path):
    caller = Caller("alice", "4242", "uid")
    (tmp_path / "vault").mkdir()
    (tmp_path / "vault" / ".obsidian").write_text("not a folder", encoding="utf-8")
    problem = folders.ensure_own_settings(tmp_path, caller)
    assert "holds something else" in problem
    assert (tmp_path / "vault" / ".obsidian").read_text(encoding="utf-8") == "not a folder"
    assert folders.ensure_own_settings(tmp_path / "nobody", caller) == ""   # no vault: nothing to make


def test_the_settings_folder_is_made_on_windows_with_icacls(tmp_path, monkeypatch):
    ran = []
    monkeypatch.setattr(folders, "_on_windows", lambda: True)
    monkeypatch.setattr(folders.subprocess, "run", lambda argv, **kw: ran.append(argv) or
                        SimpleNamespace(returncode=0 if len(ran) == 1 else 5))
    (tmp_path / "vault").mkdir()
    caller = Caller("PC\\Alice", "S-1-5-21-9-9-9-1001", "sid")
    assert folders.ensure_own_settings(tmp_path, caller) == ""
    assert ran[0][-1] == "*S-1-5-21-9-9-9-1001:(OI)(CI)M" and (tmp_path / "vault" / ".obsidian").is_dir()
    assert "icacls" in folders.ensure_own_settings(tmp_path, caller)
    assert folders.ensure_own_settings(tmp_path, caller, only_missing=True) == "" and len(ran) == 2


# --- the channel ------------------------------------------------------------------------------------------------------

class Running:
    """A channel server in a thread at a short address (an AF_UNIX path has a length limit)."""

    def __init__(self, handler, address=None):
        self.folder = Path(tempfile.mkdtemp(prefix="st-"))
        self.address = address or str(self.folder / "s.sock")
        self.server = ChannelServer(self.address, handler)
        self.server.start()
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def close(self):
        self.server.stop()
        self.thread.join(timeout=5)
        import shutil
        shutil.rmtree(self.folder, ignore_errors=True)


@pytest.fixture
def running():
    started = []

    def start(handler, address=None):
        started.append(Running(handler, address))
        return started[-1]
    yield start
    for each in started:
        each.close()


@linux_only
def test_the_system_names_the_caller_and_the_socket_is_for_the_group_only(running):
    seen = []
    run = running(lambda caller, request, progress: seen.append(caller) or protocol.answer(op=request["op"]))
    assert oct(os.stat(run.address).st_mode & 0o777) == "0o660"
    assert client.call("anything", address=run.address) == {"protocol": 2, "ok": True, "op": "anything"}
    import pwd
    # the calling process too (part 3b: the audit of a secret's uses is kept per process)
    assert seen == [Caller(pwd.getpwuid(os.geteuid()).pw_name, str(os.geteuid()), "uid", pid=os.getpid())]


@linux_only
def test_a_handler_that_breaks_answers_failed_without_its_text(running):
    def broken(caller, request, progress):
        raise RuntimeError("the secret of another person")
    run = running(broken)
    with pytest.raises(client.StoreRefused) as refused:
        client.call("hello", address=run.address)
    assert refused.value.code == protocol.E_FAILED and "RuntimeError" in str(refused.value)
    assert "secret" not in str(refused.value)


@linux_only
def test_a_caller_that_sends_nothing_is_dropped_after_the_time_limit(running, monkeypatch):
    import socket
    monkeypatch.setattr(channel, "REQUEST_SECONDS", 0.3)
    run = running(lambda caller, request, progress: protocol.answer())
    silent = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    silent.settimeout(5)
    silent.connect(run.address)
    assert silent.recv(1) == b""   # closed by the service
    silent.close()
    assert client.call("ping", address=run.address)["ok"]


@linux_only
def test_something_else_at_the_socket_place_stops_the_service(tmp_path):
    place = Path(tempfile.mkdtemp(prefix="st-")) / "s.sock"
    place.write_text("not a socket")
    with pytest.raises(OSError, match="not the service's socket"):
        ChannelServer(str(place), lambda c, r, p: protocol.answer()).start()
    assert place.read_text() == "not a socket"


def test_nobody_listening_is_unavailable_not_an_error():
    address = str(Path(tempfile.mkdtemp(prefix="st-")) / "none.sock") if os.name != "nt" else \
        "\\\\.\\pipe\\llmcf-store-test-none"
    with pytest.raises(client.StoreUnavailable):
        client.call("ping", address=address, timeout=2)
    found = client.state(address=address)
    assert not found.answering and found.problem


@linux_only
def test_the_client_names_a_refusal_and_another_protocol(running):
    run = running(lambda caller, request, progress: {"protocol": 9, "ok": True})
    with pytest.raises(client.StoreRefused, match="another protocol"):
        client.call("ping", address=run.address)
    run2 = running(lambda caller, request, progress: protocol.failure(protocol.E_REFUSED, "not for you"))
    with pytest.raises(client.StoreRefused, match="not for you"):
        client.call("ping", address=run2.address)


@linux_only
def test_the_whole_service_through_its_channel(running, tmp_path):
    run = running(StoreService(tmp_path).handle)
    if os.geteuid() == 0:
        with pytest.raises(client.StoreRefused, match="root is no person"):
            client.hello(address=run.address)
        return
    reply = client.hello(address=run.address)
    import pwd
    assert reply["person"] == pwd.getpwuid(os.geteuid()).pw_name
    assert Path(reply["folder"]).is_dir()


@windows_only
def test_the_pipe_names_the_caller_by_its_sid(running):
    import subprocess
    seen = []
    address = "\\\\.\\pipe\\llmcf-store-test-" + os.urandom(6).hex()
    run = running(lambda caller, request, progress: seen.append(caller) or protocol.answer(op=request["op"]), address)
    assert client.call("hello", address=run.address, timeout=10) == {"protocol": 2, "ok": True, "op": "hello"}
    out = subprocess.run(["whoami", "/user", "/fo", "csv", "/nh"], capture_output=True, text=True).stdout
    sid = out.strip().split(",")[-1].strip('"')
    assert seen[0].kind == "sid" and seen[0].id == sid and seen[0].name
    assert client.call("ping", address=run.address, timeout=10)["ok"]   # the next instance serves the next call


@windows_only
def test_a_second_service_cannot_take_the_pipe(running):
    address = "\\\\.\\pipe\\llmcf-store-test-" + os.urandom(6).hex()
    running(lambda caller, request, progress: protocol.answer(), address)
    with pytest.raises(OSError):
        ChannelServer(address, lambda caller, request, progress: protocol.answer()).start()


# --- Mojo Oracle ------------------------------------------------------------------------------------------------------

def findings_with(monkeypatch, found):
    from orchestrator.Core.mojo.checks import store_service as check
    monkeypatch.setattr(client, "state", lambda **kw: found)
    monkeypatch.setattr(check, "_data_root_findings", lambda: [])
    return check.check_store_service(None)


def test_mojo_names_which_of_the_two_is_in_use(monkeypatch):
    from orchestrator.Core.mojo.findings import Severity
    [f] = findings_with(monkeypatch, client.ServiceState(supported=True, set_up=False))
    assert f.severity == Severity.INFO and "not set up" in f.message and "own account" in f.message
    [f] = findings_with(monkeypatch, client.ServiceState(supported=False, set_up=False))
    assert f.severity == Severity.INFO
    [f] = findings_with(monkeypatch, client.ServiceState(supported=True, set_up=True, problem="it does not run"))
    assert f.severity == Severity.WARN and f.code == "store.service" and f.cannot == "admin"
    assert "llmcf-store" in f.fix_hint


def test_mojo_says_why_no_service_runs_beside_an_account_of_somebody_else(monkeypatch):
    from orchestrator.Core.mojo.findings import Severity
    [f] = findings_with(monkeypatch, client.ServiceState(supported=True, set_up=False, foreign=True,
                                                         problem="it does not run"))
    assert f.severity == Severity.INFO and "not created by the installer" in f.message and "own account" in f.message
    assert "another name" in f.fix_hint and "systemctl" not in f.fix_hint


@pytest.mark.skipif(os.name == "nt", reason="the account database of Linux")
@pytest.mark.parametrize("first, second, own, foreign", [
    ("llmcf store service", None, "llmcf", False), (None, None, None, False), (",,,", None, None, False),
    ("Somebody,,,", "llmcf store service", "llmccf", False), (",,,", "Somebody", None, True)])
def test_only_the_installer_s_own_account_counts_as_set_up(monkeypatch, first, second, own, foreign):
    import pwd
    from types import SimpleNamespace
    comments = {"llmcf": first, "llmccf": second}

    def getpwnam(name):
        if comments[name] is None:
            raise KeyError(name)
        return SimpleNamespace(pw_gecos=comments[name])
    monkeypatch.setattr(pwd, "getpwnam", getpwnam)
    assert (client.service_account(), client.account_present(), client.account_foreign()) == \
        (own, own is not None, foreign)


def test_mojo_checks_the_version_the_identity_and_the_folder(monkeypatch, tmp_path):
    from orchestrator import __version__
    from orchestrator.Core.mojo.checks import store_service as check
    from orchestrator.Core.mojo.findings import Severity
    monkeypatch.setattr(check, "_own_account", lambda: "alice")
    hello = {"person": "alice", "service_version": __version__, "folder": str(tmp_path / "none"),
             "folder_readable": True}
    [f] = findings_with(monkeypatch, client.ServiceState(True, True, True, dict(hello)))
    assert f.severity == Severity.OK and "llmcf-store" in f.message
    codes = {f.code for f in findings_with(monkeypatch, client.ServiceState(
        True, True, True, dict(hello, person="bob", service_version="0.1", folder_readable=False, problem="no ACL")))}
    assert codes == {"store.identity", "store.version", "store.folder"}
    [f] = findings_with(monkeypatch, client.ServiceState(True, True, True, dict(
        hello, vault_settings_problem="the file system did not take the ACL (Operation not supported)")))
    assert f.code == "store.folder" and f.severity == Severity.WARN and "Obsidian" in f.message
    assert f.cannot == "admin" and "ACLs" in f.fix_hint
    [f] = findings_with(monkeypatch, client.ServiceState(True, True, True, {}, "root is no person here"))
    assert f.severity == Severity.WARN and f.cannot == "person"
    # A service of another version (updated framework, service not restarted) is the administrator's to restart.
    [f] = findings_with(monkeypatch, client.ServiceState(True, True, True, {}, "it speaks another protocol (1)",
                                                         protocol.E_PROTOCOL))
    assert f.severity == Severity.WARN and f.code == "store.version" and f.cannot == "admin"
    assert "another protocol" in f.message and "llmcf-store" in f.fix_hint


@linux_only
def test_a_service_of_the_earlier_protocol_is_named_as_such(running):
    old = running(lambda caller, request, progress: {"protocol": 1, "ok": False, "error": protocol.E_PROTOCOL,
                                                     "message": "llmcf-store speaks protocol 1"})
    found = client.state(address=old.address)
    assert found.answering and not found.hello and found.refused == protocol.E_PROTOCOL
    assert "another protocol (1)" in found.problem
    refusing = running(lambda caller, request, progress: protocol.failure(protocol.E_REFUSED, "root is no person"))
    assert client.state(address=refusing.address).refused == protocol.E_REFUSED


@linux_only
def test_mojo_warns_when_the_person_can_write_their_folder(monkeypatch, tmp_path):
    from orchestrator import __version__
    if os.geteuid() == 0:
        pytest.skip("root can write every folder")
    from orchestrator.Core.mojo.checks import store_service as check
    monkeypatch.setattr(check, "_own_account", lambda: "alice")
    hello = {"person": "alice", "service_version": __version__, "folder": str(tmp_path), "folder_readable": True}
    [f] = findings_with(monkeypatch, client.ServiceState(True, True, True, hello))
    assert f.code == "store.folder" and "can write" in f.message
