#!/usr/bin/env python3
"""
The channel between the person's processes and the store service `llmcf-store` (protocol.py), on Linux and Windows.

Who calls is told by the operating system, never by the caller:

- Linux: an AF_UNIX socket (/run/llmcf/store.sock). The service's systemd unit creates its folder for the account
  llmcf and the group llmcf (every person who uses the installation is in it); the socket is 0660, so only the
  service's account and those persons can connect. For every connection the service reads the caller's user id
  with SO_PEERCRED and serves that person only. Other POSIX systems (macOS) have no SO_PEERCRED there: the service
  does not run on them, and the framework keeps the person's own account (docs/DESIGN.md).
- Windows: a named pipe (\\\\.\\pipe\\llmcf-store), created by the service with its own security descriptor: full
  control for SYSTEM, the administrators and the service's account, and for every signed-in account (Authenticated
  Users) only reading and writing data, never creating an instance, so nobody can take the name over; the first
  instance is created exclusively and remote clients are refused. The client opens it with identification-level
  impersonation only; the service reads the request, takes the client's token for that moment (only to read its
  account's SID and name) and serves that person only.

One request per connection: the caller writes one message and reads one answer (protocol 2: either may come as parts,
and progress frames may come before the answer). The service waits at most REQUEST_SECONDS for each frame of a request
and serves at most MAX_CONNECTIONS calls at once; another connection is closed at once. While a call is at work the
service sends a progress frame at least every HEARTBEAT_SECONDS, and the caller's time limit counts from the last
frame it got.
"""

import os
import socket
import struct
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Dict, Optional

from orchestrator.store_service import protocol
from orchestrator.utils.modes import GROUP_CONNECT
from orchestrator.utils.said import say

REQUEST_SECONDS = 10.0
ANSWER_SECONDS = 30.0
MAX_CONNECTIONS = 16
_UCRED = struct.Struct("iII")   # struct ucred (Linux): pid_t pid, uid_t uid, gid_t gid


@dataclass(frozen=True)
class Caller:
    """The person at the other end, as the operating system names them."""
    name: str    # the account's name (Linux: the user name; Windows: DOMAIN\\user)
    id: str      # the user id (Linux) or the SID (Windows)
    kind: str    # "uid" or "sid"
    pid: int = 0  # the calling process, as the system names it (SO_PEERCRED; GetNamedPipeClientProcessId); 0: unknown


class StoreUnavailable(Exception):
    """Nobody listens at the service's address (it is not set up here, or it does not run)."""


class ChannelError(Exception):
    """A call broke off: a time limit, a connection closed early, an answer that is no answer."""


Progress = Callable[..., bool]
# handler(caller, request, progress): progress(**fields) sends a progress frame to the caller before the answer, and
# returns False once the caller went away (a long call then stops early: nobody reads its answer).
Handler = Callable[[Caller, Dict[str, Any], Progress], Dict[str, Any]]


def _served(handler: Handler, caller: Caller, request: Dict[str, Any], progress: Progress) -> Dict[str, Any]:
    """The handler's answer; a handler that breaks answers "failed" (its exception's kind only, never its text, which
    could name another person's data)."""
    try:
        return handler(caller, request, progress)
    except Exception as e:  # noqa: BLE001 - one broken call never takes the service down
        return protocol.failure(protocol.E_FAILED, say("storesvc.serve_failed", error=type(e).__name__))


def _serve_call(handler: Handler, caller: Caller, request: Dict[str, Any], write: Callable[[bytes], None]) -> None:
    """Serves one request: progress frames while the handler works (its own, and one at least every
    HEARTBEAT_SECONDS), then its answer, as parts when it is long. `write` sends bytes to the caller."""
    lock = threading.Lock()
    done = threading.Event()
    broken = threading.Event()

    def send(message: Dict[str, Any]) -> bool:
        if broken.is_set():
            return False
        with lock:
            try:
                for frame in protocol.encode_frames(message):
                    write(frame)
            except (OSError, EOFError):
                broken.set()   # the caller went away; the handler finishes, its answer goes nowhere
        return not broken.is_set()

    def progress(**fields: Any) -> bool:
        return send(protocol.progress(**fields))

    def heartbeat() -> None:
        while not done.wait(protocol.HEARTBEAT_SECONDS):
            progress(alive=True)

    beat = threading.Thread(target=heartbeat, name="llmcf-store-alive", daemon=True)
    beat.start()
    try:
        reply = _served(handler, caller, request, progress)
    finally:
        done.set()
        beat.join()
    try:
        protocol.encode_frames(reply)
    except protocol.ProtocolError:
        reply = protocol.failure(protocol.E_FAILED, "the answer is larger than the protocol allows")
    send(reply)
    if broken.is_set():
        raise OSError("the caller went away before the answer")


class _Watchdog:
    """Calls `expire` when `kick()` was not called for `seconds` (a time limit counted from the last frame)."""

    def __init__(self, seconds: float, expire: Callable[[], Any]):
        self.seconds, self.expire = seconds, expire
        self.expired = False
        self._timer: Optional[threading.Timer] = None
        self._lock = threading.Lock()

    def _fire(self) -> None:
        self.expired = True
        self.expire()

    def kick(self) -> None:
        with self._lock:
            if self._timer is not None:
                self._timer.cancel()
            self._timer = threading.Timer(self.seconds, self._fire)
            self._timer.daemon = True
            self._timer.start()

    def stop(self) -> None:
        with self._lock:
            if self._timer is not None:
                self._timer.cancel()
                self._timer = None


# --- Linux and other POSIX systems: an AF_UNIX socket ----------------------------------------------------------------

def _peer_caller(conn: socket.socket) -> Optional[Caller]:
    """The account of the process at the other end (SO_PEERCRED); None where the system does not tell."""
    option = getattr(socket, "SO_PEERCRED", None)
    if option is None:
        return None
    pid, uid, _gid = _UCRED.unpack(conn.getsockopt(socket.SOL_SOCKET, option, _UCRED.size))
    import pwd
    try:
        name = pwd.getpwuid(uid).pw_name
    except KeyError:
        name = ""
    return Caller(name=name, id=str(uid), kind="uid", pid=int(pid))


def _socket_reader(conn: socket.socket) -> Callable[[int], bytes]:
    def read_exact(n: int) -> bytes:
        chunks, got = [], 0
        while got < n:
            chunk = conn.recv(min(n - got, 65536))
            if not chunk:
                raise EOFError("the connection closed early")
            chunks.append(chunk)
            got += len(chunk)
        return b"".join(chunks)
    return read_exact


def _clear_socket(path: Path) -> None:
    """Makes room for the service's socket: a stale socket of this account is removed; anything else there (a file, a
    link, another account's socket) stops the service (OSError)."""
    try:
        info = os.lstat(path)
    except FileNotFoundError:
        return
    import stat
    if stat.S_ISSOCK(info.st_mode) and info.st_uid == os.geteuid():
        os.unlink(path)
        return
    raise OSError(f"{path} holds something that is not the service's socket")


class _UnixServer:
    def __init__(self, address: str, handler: Handler, mode: int):
        self.address, self.handler, self.mode = Path(address), handler, mode
        self._sock: Optional[socket.socket] = None
        self._stop = threading.Event()
        self._slots = threading.BoundedSemaphore(MAX_CONNECTIONS)

    def start(self) -> None:
        _clear_socket(self.address)
        sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        old = os.umask(0o177)   # the socket never exists with wider rights, not even for a moment
        try:
            sock.bind(str(self.address))
        finally:
            os.umask(old)
        os.chmod(self.address, self.mode)
        sock.listen(MAX_CONNECTIONS)
        self._sock = sock

    def serve_forever(self) -> None:
        sock = self._sock
        if sock is None:
            raise RuntimeError("the channel was not started")
        while not self._stop.is_set():
            try:
                conn, _ = sock.accept()
            except OSError:
                if self._stop.is_set():
                    break
                continue
            if self._stop.is_set():
                conn.close()
                break
            if not self._slots.acquire(blocking=False):
                conn.close()
                continue
            threading.Thread(target=self._handle, args=(conn,), name="llmcf-store-call", daemon=True).start()

    def _handle(self, conn: socket.socket) -> None:
        try:
            caller = _peer_caller(conn)
            if caller is None:
                return   # a system that does not name the caller is never served
            conn.settimeout(REQUEST_SECONDS)   # for each read of a frame
            try:
                request = protocol.read_long(_socket_reader(conn))
            except protocol.ProtocolError as e:
                conn.settimeout(ANSWER_SECONDS)
                conn.sendall(protocol.encode(protocol.failure(protocol.E_PROTOCOL, str(e))))
                return
            conn.settimeout(ANSWER_SECONDS)
            _serve_call(self.handler, caller, request, conn.sendall)
        except (OSError, EOFError, struct.error):
            pass   # the caller went away or was too slow; it learns nothing more
        finally:
            conn.close()
            self._slots.release()

    def stop(self) -> None:
        self._stop.set()
        sock, self._sock = self._sock, None
        if sock is not None:
            try:   # wake the accept()
                waker = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
                waker.settimeout(1.0)
                waker.connect(str(self.address))
                waker.close()
            except OSError:
                pass
            sock.close()
        try:
            _clear_socket(self.address)
        except OSError:
            pass


def _group_of(address: str) -> str:
    """The group that may reach the socket, read from its folder: llmcf, or the installer's other name."""
    try:
        import grp
        return grp.getgrgid(os.stat(os.path.dirname(address)).st_gid).gr_name
    except (ImportError, KeyError, OSError):
        return protocol.ACCOUNT


def _unix_call(address: str, message: Dict[str, Any], timeout: float,
               on_progress: Optional[Callable[[Dict[str, Any]], None]] = None) -> Dict[str, Any]:
    conn = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    conn.settimeout(min(timeout, REQUEST_SECONDS))
    try:
        try:
            conn.connect(address)
        except (FileNotFoundError, ConnectionRefusedError) as e:
            raise StoreUnavailable(say("storesvc.no_answer", service=protocol.SERVICE_NAME,
                                       error=type(e).__name__)) from None
        except PermissionError:
            raise StoreUnavailable(say("storesvc.not_in_group", service=protocol.SERVICE_NAME,
                                       group=_group_of(address))) from None
        for frame in protocol.encode_frames(message):
            conn.sendall(frame)
        conn.settimeout(timeout)   # for each read: progress frames keep a long call alive
        return protocol.read_long(_socket_reader(conn), on_progress or (lambda _progress: None))
    except (socket.timeout, TimeoutError):
        raise ChannelError(say("storesvc.slow", service=protocol.SERVICE_NAME)) from None
    except (OSError, EOFError, struct.error) as e:
        raise ChannelError(say("storesvc.broke", service=protocol.SERVICE_NAME, error=type(e).__name__)) from None
    finally:
        conn.close()


# --- Windows: a named pipe -------------------------------------------------------------------------------------------

# The pipe's security descriptor (SDDL): no inherited entries; full control for SYSTEM, the administrators and the
# owner (the service's account); for Authenticated Users only FILE_GENERIC_READ and FILE_WRITE_DATA (0x12008b), so they
# can call it but never create an instance of the pipe (that right is FILE_APPEND_DATA).
PIPE_SDDL = "D:P(A;;GA;;;SY)(A;;GA;;;BA)(A;;GA;;;OW)(A;;0x12008b;;;AU)"
_PIPE_ACCESS_DUPLEX = 0x00000003
_FILE_FLAG_FIRST_PIPE_INSTANCE = 0x00080000
_PIPE_REJECT_REMOTE_CLIENTS = 0x00000008
_PIPE_UNLIMITED_INSTANCES = 255
_ERROR_FILE_NOT_FOUND = 2
_ERROR_PIPE_BUSY = 231
_ERROR_PIPE_CONNECTED = 535
_GENERIC_READ = 0x80000000
_FILE_WRITE_DATA = 0x00000002
_OPEN_EXISTING = 3
_SECURITY_SQOS_PRESENT = 0x00100000
_SECURITY_IDENTIFICATION = 0x00010000
_TOKEN_QUERY = 0x0008
_TOKEN_USER = 1


class _Win:
    """The Win32 functions the pipe needs, loaded once (ctypes; Windows only)."""
    _loaded: Optional["_Win"] = None
    ctypes: Any
    wintypes: Any
    k: Any
    a: Any
    invalid: Any

    def __init__(self) -> None:
        import ctypes
        import sys
        from ctypes import wintypes
        if sys.platform != "win32":   # ctypes.WinDLL exists only there
            raise OSError("the named pipe of the store service exists on Windows only")
        self.ctypes, self.wintypes = ctypes, wintypes
        k = ctypes.WinDLL("kernel32", use_last_error=True)
        a = ctypes.WinDLL("advapi32", use_last_error=True)
        H, D, B, P = wintypes.HANDLE, wintypes.DWORD, wintypes.BOOL, ctypes.c_void_p
        sig = [
            (k.CreateNamedPipeW, H, [wintypes.LPCWSTR, D, D, D, D, D, D, P]),
            (k.ConnectNamedPipe, B, [H, P]),
            (k.DisconnectNamedPipe, B, [H]),
            (k.CloseHandle, B, [H]),
            (k.ReadFile, B, [H, P, D, ctypes.POINTER(D), P]),
            (k.WriteFile, B, [H, P, D, ctypes.POINTER(D), P]),
            (k.FlushFileBuffers, B, [H]),
            (k.CreateFileW, H, [wintypes.LPCWSTR, D, D, P, D, D, H]),
            (k.WaitNamedPipeW, B, [wintypes.LPCWSTR, D]),
            (k.CancelIoEx, B, [H, P]),
            (k.GetNamedPipeClientProcessId, B, [H, ctypes.POINTER(wintypes.ULONG)]),
            (k.GetCurrentThread, H, []),
            (k.LocalFree, P, [P]),
            (a.ImpersonateNamedPipeClient, B, [H]),
            (a.RevertToSelf, B, []),
            (a.OpenThreadToken, B, [H, D, B, ctypes.POINTER(H)]),
            (a.GetTokenInformation, B, [H, ctypes.c_int, P, D, ctypes.POINTER(D)]),
            (a.ConvertSidToStringSidW, B, [P, ctypes.POINTER(wintypes.LPWSTR)]),
            (a.LookupAccountSidW, B, [wintypes.LPCWSTR, P, wintypes.LPWSTR, ctypes.POINTER(D), wintypes.LPWSTR,
                                      ctypes.POINTER(D), ctypes.POINTER(D)]),
            (a.ConvertStringSecurityDescriptorToSecurityDescriptorW, B, [wintypes.LPCWSTR, D, ctypes.POINTER(P),
                                                                         ctypes.POINTER(D)]),
        ]
        for function, restype, argtypes in sig:
            function.restype, function.argtypes = restype, argtypes
        self.k, self.a = k, a
        self.invalid = H(-1).value

    @classmethod
    def get(cls) -> "_Win":
        if cls._loaded is None:
            cls._loaded = _Win()
        return cls._loaded

    def last_error(self) -> int:
        import sys
        if sys.platform != "win32":
            return 0
        return int(self.ctypes.get_last_error())

    def error(self, what: str) -> OSError:
        code = self.last_error()
        return OSError(code, f"{what} failed (Windows error {code})")

    def bad(self, handle: Any) -> bool:
        return handle is None or handle == self.invalid

    def read_exact(self, handle: Any) -> Callable[[int], bytes]:
        def read(n: int) -> bytes:
            buffer = self.ctypes.create_string_buffer(max(n, 1))
            out, got = bytearray(), 0
            while got < n:
                done = self.wintypes.DWORD(0)
                ok = self.k.ReadFile(handle, self.ctypes.byref(buffer, 0), n - got, self.ctypes.byref(done), None)
                if not ok or done.value == 0:
                    raise EOFError("the pipe closed early")
                out += buffer.raw[:done.value]
                got += done.value
            return bytes(out)
        return read

    def write_all(self, handle: Any, data: bytes) -> None:
        view, sent = memoryview(data), 0
        while sent < len(data):
            chunk = bytes(view[sent:sent + 65536])
            done = self.wintypes.DWORD(0)
            if not self.k.WriteFile(handle, chunk, len(chunk), self.ctypes.byref(done), None) or done.value == 0:
                raise self.error("WriteFile")
            sent += done.value

    def security_attributes(self) -> Any:
        ctypes = self.ctypes

        class SECURITY_ATTRIBUTES(ctypes.Structure):
            _fields_ = [("nLength", self.wintypes.DWORD), ("lpSecurityDescriptor", ctypes.c_void_p),
                        ("bInheritHandle", self.wintypes.BOOL)]
        descriptor = ctypes.c_void_p()
        if not self.a.ConvertStringSecurityDescriptorToSecurityDescriptorW(PIPE_SDDL, 1, ctypes.byref(descriptor),
                                                                           None):
            raise self.error("ConvertStringSecurityDescriptorToSecurityDescriptorW")
        attributes = SECURITY_ATTRIBUTES(ctypes.sizeof(SECURITY_ATTRIBUTES), descriptor, False)
        return attributes, descriptor

    def client_of(self, handle: Any) -> Caller:
        """The account at the other end of a connected pipe instance: its token is taken for this moment only, to
        read its SID and name (the client allows identification, nothing more)."""
        ctypes, wintypes = self.ctypes, self.wintypes
        if not self.a.ImpersonateNamedPipeClient(handle):
            raise self.error("ImpersonateNamedPipeClient")
        token = wintypes.HANDLE()
        try:
            opened = self.a.OpenThreadToken(self.k.GetCurrentThread(), _TOKEN_QUERY, True, ctypes.byref(token))
        finally:
            if not self.a.RevertToSelf():
                os._exit(70)   # the service stops rather than go on as its caller
        if not opened:
            raise self.error("OpenThreadToken")
        try:
            needed = wintypes.DWORD(0)
            self.a.GetTokenInformation(token, _TOKEN_USER, None, 0, ctypes.byref(needed))
            buffer = ctypes.create_string_buffer(needed.value or 256)
            if not self.a.GetTokenInformation(token, _TOKEN_USER, buffer, len(buffer), ctypes.byref(needed)):
                raise self.error("GetTokenInformation")
            sid = ctypes.cast(buffer, ctypes.POINTER(ctypes.c_void_p))[0]
            text = wintypes.LPWSTR()
            if not self.a.ConvertSidToStringSidW(sid, ctypes.byref(text)):
                raise self.error("ConvertSidToStringSidW")
            try:
                sid_text = str(text.value)
            finally:
                self.k.LocalFree(text)
            name = ctypes.create_unicode_buffer(256)
            domain = ctypes.create_unicode_buffer(256)
            name_size, domain_size, use = wintypes.DWORD(256), wintypes.DWORD(256), wintypes.DWORD(0)
            if self.a.LookupAccountSidW(None, sid, name, ctypes.byref(name_size), domain, ctypes.byref(domain_size),
                                        ctypes.byref(use)):
                account = f"{domain.value}\\{name.value}" if domain.value else name.value
            else:
                account = ""
            process = wintypes.ULONG(0)
            if not self.k.GetNamedPipeClientProcessId(handle, ctypes.byref(process)):
                process = wintypes.ULONG(0)   # the account is known; the process stays unknown (0)
            return Caller(name=account, id=sid_text, kind="sid", pid=int(process.value))
        finally:
            self.k.CloseHandle(token)


class _PipeServer:
    def __init__(self, address: str, handler: Handler):
        self.address, self.handler = address, handler
        self._stop = threading.Event()
        self._slots = threading.BoundedSemaphore(MAX_CONNECTIONS)
        self._first = True
        self._security: Any = None
        self._pending: Any = None

    def start(self) -> None:
        self._security = _Win.get().security_attributes()
        self._pending = self._new_instance()   # created now: a second service (or anyone else) cannot take the name

    def _new_instance(self) -> Any:
        win = _Win.get()
        flags = _PIPE_ACCESS_DUPLEX | (_FILE_FLAG_FIRST_PIPE_INSTANCE if self._first else 0)
        handle = win.k.CreateNamedPipeW(self.address, flags, _PIPE_REJECT_REMOTE_CLIENTS, _PIPE_UNLIMITED_INSTANCES,
                                        65536, 65536, 0, win.ctypes.byref(self._security[0]))
        if win.bad(handle):
            raise win.error("CreateNamedPipeW")
        self._first = False
        return handle

    def serve_forever(self) -> None:
        win = _Win.get()
        while not self._stop.is_set():
            handle, self._pending = self._pending, None
            if handle is None:
                handle = self._new_instance()
            connected = win.k.ConnectNamedPipe(handle, None)
            if not connected and win.last_error() != _ERROR_PIPE_CONNECTED:
                win.k.CloseHandle(handle)
                continue
            if self._stop.is_set():
                win.k.DisconnectNamedPipe(handle)
                win.k.CloseHandle(handle)
                break
            if not self._slots.acquire(blocking=False):
                win.k.DisconnectNamedPipe(handle)
                win.k.CloseHandle(handle)
                continue
            threading.Thread(target=self._handle, args=(handle,), name="llmcf-store-call", daemon=True).start()

    def _handle(self, handle: Any) -> None:
        win = _Win.get()
        watchdog = _Watchdog(REQUEST_SECONDS, lambda: win.k.CancelIoEx(handle, None))
        read = win.read_exact(handle)

        def read_frame_part(n: int) -> bytes:
            watchdog.kick()   # the time limit counts for each read of a frame
            return read(n)
        try:
            try:
                request = protocol.read_long(read_frame_part)
            finally:
                watchdog.stop()
            try:
                caller = win.client_of(handle)
            except OSError:
                return   # a caller the system does not name is never served
            _serve_call(self.handler, caller, request, lambda data: win.write_all(handle, data))
            win.k.FlushFileBuffers(handle)
        except protocol.ProtocolError as e:
            try:
                win.write_all(handle, protocol.encode(protocol.failure(protocol.E_PROTOCOL, str(e))))
                win.k.FlushFileBuffers(handle)
            except OSError:
                pass
        except (OSError, EOFError, struct.error):
            pass
        finally:
            win.k.DisconnectNamedPipe(handle)
            win.k.CloseHandle(handle)
            self._slots.release()

    def stop(self) -> None:
        self._stop.set()
        try:   # wake the ConnectNamedPipe()
            _pipe_call(self.address, protocol.request("ping"), 2.0)
        except (StoreUnavailable, ChannelError):
            pass
        security, self._security = self._security, None
        if security is not None:
            _Win.get().k.LocalFree(security[1])


def _pipe_call(address: str, message: Dict[str, Any], timeout: float,
               on_progress: Optional[Callable[[Dict[str, Any]], None]] = None) -> Dict[str, Any]:
    import time
    win = _Win.get()
    deadline = time.monotonic() + min(timeout, REQUEST_SECONDS)
    while True:
        handle = win.k.CreateFileW(address, _GENERIC_READ | _FILE_WRITE_DATA, 0, None, _OPEN_EXISTING,
                                   _SECURITY_SQOS_PRESENT | _SECURITY_IDENTIFICATION, None)
        if not win.bad(handle):
            break
        code = win.last_error()
        if code == _ERROR_FILE_NOT_FOUND:
            raise StoreUnavailable(say("storesvc.not_running", service=protocol.SERVICE_NAME))
        if code != _ERROR_PIPE_BUSY:
            raise StoreUnavailable(say("storesvc.windows", service=protocol.SERVICE_NAME, code=code))
        left = int((deadline - time.monotonic()) * 1000)
        if left <= 0:
            raise ChannelError(say("storesvc.busy", service=protocol.SERVICE_NAME))
        win.k.WaitNamedPipeW(address, left)
    watchdog = _Watchdog(timeout, lambda: win.k.CancelIoEx(handle, None))
    read = win.read_exact(handle)

    def read_frame_part(n: int) -> bytes:
        watchdog.kick()   # the time limit counts from the last frame: progress keeps a long call alive
        return read(n)
    try:
        for frame in protocol.encode_frames(message):
            win.write_all(handle, frame)
        return protocol.read_long(read_frame_part, on_progress or (lambda _progress: None))
    except (OSError, EOFError, struct.error) as e:
        if watchdog.expired:
            raise ChannelError(say("storesvc.slow", service=protocol.SERVICE_NAME)) from None
        raise ChannelError(say("storesvc.broke", service=protocol.SERVICE_NAME, error=type(e).__name__)) from None
    finally:
        watchdog.stop()
        win.k.CloseHandle(handle)


# --- both systems -----------------------------------------------------------------------------------------------------

class ChannelServer:
    """The service's end: `handler(caller, request, progress)` gets every request with the caller the system named and
    returns the answer (protocol.answer or protocol.failure); progress(**fields) sends a progress frame first.
    start() opens the address, serve_forever() serves until stop()."""

    def __init__(self, address: str, handler: Handler, *, socket_mode: int = GROUP_CONNECT):
        self._impl: Any = (_PipeServer(address, handler) if os.name == "nt"
                           else _UnixServer(address, handler, socket_mode))

    def start(self) -> None:
        self._impl.start()

    def serve_forever(self) -> None:
        self._impl.serve_forever()

    def stop(self) -> None:
        self._impl.stop()


def call(address: str, message: Dict[str, Any], timeout: float = ANSWER_SECONDS,
         on_progress: Optional[Callable[[Dict[str, Any]], None]] = None) -> Dict[str, Any]:
    """Sends one request to the service at `address` and returns its answer (a dict); `on_progress` gets each progress
    frame before it. `timeout` counts from the last frame. StoreUnavailable when nobody listens there; ChannelError
    when the call broke off or timed out; protocol.ProtocolError for an answer that is no answer."""
    if os.name == "nt":
        return _pipe_call(address, message, timeout, on_progress)
    return _unix_call(address, message, timeout, on_progress)


__all__ = ["ANSWER_SECONDS", "Caller", "ChannelError", "ChannelServer", "Handler", "MAX_CONNECTIONS", "PIPE_SDDL",
           "Progress", "REQUEST_SECONDS", "StoreUnavailable", "call"]
