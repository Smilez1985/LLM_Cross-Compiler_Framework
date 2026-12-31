#!/usr/bin/env python3
"""
Devices a person trusted and paired (MCP design 2.7, decision 2): <state dir>/devices.json.

A record is written only by the person's own channels, the GUI and the CLI, after the person compared the device's
SSH host key fingerprint and the framework logged in to it (`llm-cli deploy run`, `llm-cli scan --device`,
`llm-cli device runtime deploy`, the GUI's Deployment window, and `llm-cli deploy devices add` for a device that is
already in the framework's known_hosts). No tool writes, changes or removes a record: an AI only ever reads them
(list_devices) and names a device by its id (deploy_to_device), and a deploy then reaches exactly the host, port, user
and host key the person confirmed.

The device id is the one the hardware profile store uses (orchestrator.runtime.profile.device_id_for_host_key): the
first 16 hex characters of the sha256 of the host key's fingerprint. It stays the same when the address changes and
names no host. A record is usable only while the framework's known_hosts still holds exactly that key for its address:
a key the person removed there (to trust a reinstalled device again) makes the record stale until the person trusts
the device again in the GUI or the CLI.

The time of the last deploy is kept apart (device_deploys.json), so the deploy tool never writes the trust records.
The same file keeps what the framework's last contact with a board found (note_reach: a deploy, a runtime deploy, a
verify, a benchmark or a probe that could not reach the board or log in, with its SSH reason code). Mojo Oracle reads
these recorded facts instead of contacting the boards itself (W1): it contacts a board only when the person or an AI
asks for that one board.
"""

import json
import re
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from orchestrator.remote.address import Endpoint, host_shaped, valid_port, valid_user
from orchestrator.remote.trust import FINGERPRINT, TrustStore
from orchestrator.remote.trust import device_id_for as device_id_for_fp
from orchestrator.utils.file_lock import file_lock
from orchestrator.utils.actors import confirm_channel, is_person
from orchestrator.utils.fields import dict_field
from orchestrator.utils.said import say

DEVICES_FILE = "devices.json"
DEPLOYS_FILE = "device_deploys.json"
MAX_BYTES = 256 * 1024
MAX_DEVICES = 200

DEVICE_ID_RE = re.compile(r"^[0-9a-f]{16}$", re.ASCII)
_FINGERPRINT = FINGERPRINT   # the one fingerprint pattern (orchestrator/remote/trust.py)
_KEY_TYPE = re.compile(r"^[a-z0-9@.-]{3,64}$", re.ASCII)
_STAMP = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$", re.ASCII)
# What a deploy saw on the board, kept with its last deploy (note_board) until the next deploy looks again, what the
# last contact found (note_reach), kept until a contact reaches the board again, and the board's temperature at the last
# checks on it (note_heat), kept until the next reading.
# The tier of the framework's key on the board (note_key_tier: remote/key_tiers.py), kept until a pairing or a
# verify reads it again. The upload folder a package deploy left resting on the board before its installation began
# (note_upload), kept until the next deploy continues in it or removes it (take_upload, DESIGN round 144).
# What the board said about llmcf's own accounts there (note_accounts: board_accounts.py), kept until the next contact.
BOARD_FACTS = ("old_sidecar", "board_checked_at", "reach", "heat", "key_tier", "upload", "accounts")
# The upload folder of a package deploy (remote/session.py PRIVATE_PARENT and PRIVATE_PREFIX, mktemp's eight letters)
_UPLOAD_FOLDER = re.compile(r"^/tmp/llm_deploy\.[A-Za-z0-9]{8}$", re.ASCII)
_SHA256 = re.compile(r"^[0-9a-f]{64}$", re.ASCII)
# The framework's contacts with a board whose failure is recorded for Mojo (note_reach), in plain words.
REACH_STEPS = {"deploy": "deploy", "runtime_deploy": "runtime deploy", "verify": "verify", "benchmark": "benchmark",
               "probe": "probe", "bundle": "bundle deploy"}


class DeviceStoreError(ValueError):
    """A record that cannot be stored; the message names the field."""


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def clean_label(label: Any) -> str:
    """A person's name for a device: 1-64 printable characters, spaces collapsed."""
    text = " ".join(str(label or "").split())
    if not text or len(text) > 64 or not text.isprintable():
        raise DeviceStoreError(say("brd.rec.label"))
    return text


@dataclass(frozen=True)
class TrustedDevice:
    device_id: str
    label: str
    host: str
    port: int
    user: str
    key_type: str
    fingerprint: str
    paired: bool
    trusted_at: str
    trusted_via: str

    @property
    def endpoint(self) -> Endpoint:
        return Endpoint(self.host, self.port)

    @property
    def address(self) -> str:
        return self.endpoint.store_form

    def check(self) -> "TrustedDevice":
        from orchestrator.runtime.profile import device_id_for_host_key
        if not DEVICE_ID_RE.fullmatch(self.device_id):
            raise DeviceStoreError(say("brd.rec.id"))
        if not _FINGERPRINT.fullmatch(self.fingerprint) or device_id_for_host_key(self.fingerprint) != self.device_id:
            raise DeviceStoreError(say("brd.rec.fingerprint"))
        if not host_shaped(self.host):
            raise DeviceStoreError(say("brd.rec.host"))
        if not valid_port(self.port):
            raise DeviceStoreError(say("brd.rec.port"))
        if not valid_user(self.user, allow_root=True):
            raise DeviceStoreError(say("brd.rec.user"))
        if not _KEY_TYPE.fullmatch(self.key_type):
            raise DeviceStoreError(say("brd.rec.type"))
        clean_label(self.label)
        if not is_person(self.trusted_via) or not _STAMP.fullmatch(self.trusted_at):
            raise DeviceStoreError(say("brd.rec.when"))
        if not isinstance(self.paired, bool):
            raise DeviceStoreError(say("brd.rec.paired"))
        return self


class TrustedDevices:
    """The trusted devices of this user (devices.json in the per-user folder)."""

    def __init__(self, state_dir: Path):
        self.state_dir = Path(state_dir)
        self.path = self.state_dir / DEVICES_FILE
        self.deploys_path = self.state_dir / DEPLOYS_FILE

    @classmethod
    def for_framework(cls, framework: Any) -> "TrustedDevices":
        from orchestrator.runtime.profile import default_state_dir
        state = getattr(getattr(framework, "config", None), "user_state_dir", None)
        return cls(Path(state) if isinstance(state, (str, Path)) else default_state_dir())

    # --- reading ---

    def _read(self, path: Path) -> Dict[str, Any]:
        try:
            with open(path, "rb") as f:
                raw = f.read(MAX_BYTES + 1)
        except FileNotFoundError:
            return {}
        except OSError:
            return {}
        try:
            data = json.loads(raw) if len(raw) <= MAX_BYTES else None
        except (ValueError, RecursionError):
            data = None
        return data if isinstance(data, dict) else {}

    def list(self) -> List[TrustedDevice]:
        """Every valid record, by label; a record that does not pass its checks is left out."""
        found = []
        for device_id, row in list(self._read(self.path).items())[:MAX_DEVICES]:
            if not isinstance(row, dict):
                continue
            try:
                found.append(TrustedDevice(device_id=str(device_id), **{k: row[k] for k in (
                    "label", "host", "port", "user", "key_type", "fingerprint", "paired", "trusted_at",
                    "trusted_via")}).check())
            except (KeyError, TypeError, DeviceStoreError, ValueError):
                continue
        return sorted(found, key=lambda d: (d.label.lower(), d.device_id))

    def get(self, device_id: str) -> Optional[TrustedDevice]:
        if not isinstance(device_id, str) or not DEVICE_ID_RE.fullmatch(device_id):
            return None
        return next((d for d in self.list() if d.device_id == device_id), None)

    def key_status(self, device: TrustedDevice) -> str:
        """'known' while the framework's known_hosts holds exactly the record's key for its address; 'changed' when
        it holds another key there; 'unknown' when it holds none (the person removed it). Reads no network
        (TrustStore.status_of)."""
        return TrustStore(self.state_dir).status_of(device)

    def last_deploys(self) -> Dict[str, Dict[str, Any]]:
        rows = self._read(self.deploys_path)
        return {k: v for k, v in rows.items() if DEVICE_ID_RE.fullmatch(str(k)) and isinstance(v, dict)}

    def reach_problem(self, device: TrustedDevice) -> Optional[Dict[str, str]]:
        """The recorded problem of the framework's last contact with the board ({"step", "code", "at"}: a deploy,
        verify, benchmark, ... that failed with one of the SSH reason codes), or None. A record older than the
        person's last trust of the board (they trusted or paired it again since) is no longer a problem. Reads only
        the file, never the network."""
        from orchestrator.remote import reasons
        row = (self.last_deploys().get(device.device_id) or {}).get("reach")
        if not isinstance(row, dict):
            return None
        step, code, at = row.get("step"), row.get("code"), row.get("at")
        if step not in REACH_STEPS or code not in reasons.REASONS or not isinstance(at, str) \
                or not _STAMP.fullmatch(at):
            return None
        if at < device.trusted_at:
            return None
        return {"step": step, "code": code, "at": at}

    # --- writing: the person's channels only (GUI and CLI), never a tool ---

    def record(self, host: str, port: int, user: str, key: Any, *, via: str, paired: bool,
               label: Optional[str] = None) -> TrustedDevice:
        """Stores (or updates) the record of a device whose host key `key` the person confirmed and that the framework
        logged in to (`paired`: the framework's own SSH key works there). Called only by the GUI and the CLI."""
        from orchestrator.runtime.profile import ProfileStore, device_id_for_host_key
        from orchestrator.utils import ssh_trust
        fp = ssh_trust.fingerprint(key)
        device_id = device_id_for_host_key(fp)
        with file_lock(self.state_dir / ".devices.lock"):
            rows = self._read(self.path)
            old = dict_field(rows, device_id)
            if label is None:
                label = old.get("label") or ProfileStore(self.state_dir).device_info(device_id).get("label") or host
            device = TrustedDevice(device_id=device_id, label=clean_label(label), host=host, port=int(port),
                                   user=user, key_type=key.get_name(), fingerprint=fp,
                                   paired=bool(paired) or bool(old.get("paired")) and old.get("fingerprint") == fp,
                                   trusted_at=_now(), trusted_via=via).check()
            row = asdict(device)
            row.pop("device_id")
            rows[device_id] = row
            if len(rows) > MAX_DEVICES:
                raise DeviceStoreError(say("brd.rec.most", most=MAX_DEVICES))
            self._write(self.path, rows)
        return device

    def replace(self, old_id: str, host: str, port: int, user: str, key: Any, *, via: str, paired: bool,
                label: str) -> TrustedDevice:
        """Q5: the person changed the board's address or host key (orchestrator/remote/pairing.py replace_key): its
        record moves to the new address and, for a new key, to the board's new device ID; the old record goes in the
        same write. Called only by the person's board steps (person_steps.change_board). DeviceStoreError when the new
        key is another trusted board's: that board's record is never overwritten."""
        from orchestrator.runtime.profile import device_id_for_host_key
        from orchestrator.utils import ssh_trust
        fp = ssh_trust.fingerprint(key)
        device_id = device_id_for_host_key(fp)
        with file_lock(self.state_dir / ".devices.lock"):
            rows = self._read(self.path)
            if device_id != old_id and device_id in rows:
                raise DeviceStoreError(say("brd.rec.other"))
            rows.pop(old_id, None)
            device = TrustedDevice(device_id=device_id, label=clean_label(label), host=host, port=int(port),
                                   user=user, key_type=key.get_name(), fingerprint=fp, paired=bool(paired),
                                   trusted_at=_now(), trusted_via=via).check()
            row = asdict(device)
            row.pop("device_id")
            rows[device_id] = row
            self._write(self.path, rows)
        return device

    def remove(self, device_id: str) -> bool:
        with file_lock(self.state_dir / ".devices.lock"):
            rows = self._read(self.path)
            if device_id not in rows:
                return False
            del rows[device_id]
            self._write(self.path, rows)
        return True

    def note_deploy(self, device_id: str, ok: bool, package: str = "") -> None:
        """The last deploy to a device (shown by list_devices); kept apart from the trust records."""
        if not DEVICE_ID_RE.fullmatch(device_id or ""):
            return
        try:
            with file_lock(self.state_dir / ".devices.lock"):
                rows = self.last_deploys()
                seen = {k: v for k, v in (rows.get(device_id) or {}).items() if k in BOARD_FACTS}
                rows[device_id] = {**seen, "at": _now(), "ok": bool(ok), "package": str(package)[:64]}
                self._write(self.deploys_path, rows)
        except (OSError, TimeoutError):
            pass  # a deploy is never failed by its bookkeeping

    def note_board(self, device_id: str, *, old_sidecar: str = "") -> None:
        """What the last successful deploy saw on the board, for Mojo (it never logs in to a board itself): whether the
        Qdrant sidecar of an earlier package with Docker images is still there ("running", "stopped" or "")."""
        if not DEVICE_ID_RE.fullmatch(device_id or "") or old_sidecar not in ("", "running", "stopped"):
            return
        try:
            with file_lock(self.state_dir / ".devices.lock"):
                rows = self.last_deploys()
                row = dict(rows.get(device_id) or {})
                row.update({"old_sidecar": old_sidecar, "board_checked_at": _now()})
                rows[device_id] = row
                self._write(self.deploys_path, rows)
        except (OSError, TimeoutError, DeviceStoreError):
            pass  # a deploy is never failed by its bookkeeping

    def note_reach(self, device_id: str, step: str, code: str) -> None:
        """What the framework's last contact with the board found, for Mojo (W1: Mojo itself contacts no board unless it
        is asked to check that one): `code` one of the SSH reason codes records the problem of the step (deploy,
        runtime_deploy, verify, benchmark, probe); "" says the step reached the board and logged in, which ends a
        recorded problem. Never fails the caller's work."""
        from orchestrator.remote import reasons
        if not DEVICE_ID_RE.fullmatch(device_id or "") or step not in REACH_STEPS \
                or (code and code not in reasons.REASONS):
            return
        try:
            with file_lock(self.state_dir / ".devices.lock"):
                rows = self.last_deploys()
                row = dict(rows.get(device_id) or {})
                if code:
                    row["reach"] = {"step": step, "code": code, "at": _now()}
                elif "reach" in row:
                    del row["reach"]
                else:
                    return
                rows[device_id] = row
                self._write(self.deploys_path, rows)
        except (OSError, TimeoutError, DeviceStoreError):
            pass  # bookkeeping never fails a deploy, a verify or a benchmark

    def note_heat(self, device_id: str, heat: Any) -> None:
        """The board's temperature at the last checks on it (runtime/device/thermal.py BoardHeat), for Mojo (it never
        logs in to a board itself): kept until the next reading replaces it. Nothing when there is no reading (a board
        that shows no temperature). Never fails the caller's work."""
        if heat is None or not DEVICE_ID_RE.fullmatch(device_id or ""):
            return
        try:
            row_heat = {**heat.as_dict(), "at": _now()}
            with file_lock(self.state_dir / ".devices.lock"):
                rows = self.last_deploys()
                row = dict(rows.get(device_id) or {})
                row["heat"] = row_heat
                rows[device_id] = row
                self._write(self.deploys_path, rows)
        except (OSError, TimeoutError, DeviceStoreError, AttributeError, TypeError):
            pass  # bookkeeping never fails a deploy, a verify or a benchmark

    def note_upload(self, device_id: str, folder: str, package: str, sha256: str) -> None:
        """The upload folder a package deploy leaves resting on the board (its run ended before the installation
        began: a cancel after the upload, a connection given up, an error), with the package's name and sha256, so the
        next deploy of the same package continues there (take_upload). "" as `folder` forgets it. Never fails the
        deploy."""
        if not DEVICE_ID_RE.fullmatch(device_id or ""):
            return
        if folder and not (_UPLOAD_FOLDER.fullmatch(folder) and _SHA256.fullmatch(sha256 or "")
                           and 0 < len(package or "") <= 255 and "/" not in package):
            return
        try:
            with file_lock(self.state_dir / ".devices.lock"):
                rows = self.last_deploys()
                row = dict(rows.get(device_id) or {})
                if folder:
                    row["upload"] = {"folder": folder, "package": package, "sha256": sha256, "at": _now()}
                elif "upload" in row:
                    del row["upload"]
                else:
                    return
                rows[device_id] = row
                self._write(self.deploys_path, rows)
        except (OSError, TimeoutError, DeviceStoreError):
            pass  # bookkeeping never fails a deploy

    def take_upload(self, device_id: str) -> Dict[str, str]:
        """Takes the resting upload folder of the board out of its record ({} when there is none): one deploy only
        continues in it or removes it, also when two start at once. Its run has ended, so it is used by nothing."""
        if not DEVICE_ID_RE.fullmatch(device_id or ""):
            return {}
        try:
            with file_lock(self.state_dir / ".devices.lock"):
                rows = self.last_deploys()
                row = dict(rows.get(device_id) or {})
                upload = row.pop("upload", None)
                if upload is None:
                    return {}
                rows[device_id] = row
                self._write(self.deploys_path, rows)
        except (OSError, TimeoutError, DeviceStoreError):
            return {}
        if not isinstance(upload, dict) or not _UPLOAD_FOLDER.fullmatch(str(upload.get("folder") or "")):
            return {}
        return {k: str(upload.get(k) or "") for k in ("folder", "package", "sha256", "at")}

    def note_accounts(self, device_id: str, found: Optional[Dict[str, Any]], password: str = "") -> None:
        """What the last contact read about llmcf's accounts on the board (board_accounts.BoardAccounts.as_dict; None
        keeps the earlier reading), and what became of a changed password ("changed" by the person, "set" or "refused"
        by the board, "": nothing new). For the person's overview and Mojo. Never fails the caller's work."""
        if (found is None and not password) or not DEVICE_ID_RE.fullmatch(device_id or ""):
            return
        try:
            with file_lock(self.state_dir / ".devices.lock"):
                rows = self.last_deploys()
                row = dict(rows.get(device_id) or {})
                kept = row.get("accounts")
                old: Dict[str, Any] = kept if isinstance(kept, dict) else {}
                new = {**found, "at": _now()} if found is not None else {k: v for k, v in old.items()
                                                                        if k != "password"}
                if password == "refused" or (not password and old.get("password") == "refused"):
                    new["password"] = "refused"
                row["accounts"] = new
                rows[device_id] = row
                self._write(self.deploys_path, rows)
        except (OSError, TimeoutError, DeviceStoreError):
            pass  # bookkeeping never fails a contact

    def accounts(self, device_id: str) -> Dict[str, Any]:
        """The row note_accounts wrote ({} when there is none)."""
        row = (self.last_deploys().get(device_id) or {}).get("accounts")
        return row if isinstance(row, dict) else {}

    def note_ssh_server(self, device_id: str, other: Optional[Dict[str, Any]]) -> None:
        """The board's other SSH server after the person's switch (openssh_switch.OtherServer.as_dict; None: the
        framework knows of none). Never fails the caller's work."""
        if not DEVICE_ID_RE.fullmatch(device_id or ""):
            return
        try:
            with file_lock(self.state_dir / ".devices.lock"):
                rows = self.last_deploys()
                row = dict(rows.get(device_id) or {})
                if other is None:
                    row.pop("ssh_server", None)
                else:
                    row["ssh_server"] = {**other, "at": _now()}
                rows[device_id] = row
                self._write(self.deploys_path, rows)
        except (OSError, TimeoutError, DeviceStoreError):
            pass  # bookkeeping never fails a switch

    def other_ssh_server(self, device_id: str) -> Dict[str, Any]:
        """The row note_ssh_server wrote ({} when there is none)."""
        row = (self.last_deploys().get(device_id) or {}).get("ssh_server")
        return row if isinstance(row, dict) else {}

    def note_key_tier(self, device_id: str, tier: str) -> None:
        """The tier of the framework's key on the board (remote/key_tiers.py TIERS: root, dropbear, home, password,
        unrestricted), from its pairing or the last verify, for the listings and Mojo (it never logs in to a board
        itself). Never fails the caller's work."""
        from orchestrator.remote.key_tiers import TIERS
        if tier not in TIERS or not DEVICE_ID_RE.fullmatch(device_id or ""):
            return
        try:
            with file_lock(self.state_dir / ".devices.lock"):
                rows = self.last_deploys()
                row = dict(rows.get(device_id) or {})
                row["key_tier"] = {"tier": tier, "at": _now()}
                rows[device_id] = row
                self._write(self.deploys_path, rows)
        except (OSError, TimeoutError, DeviceStoreError):
            pass  # bookkeeping never fails a pairing or a verify

    def key_tier(self, device_id: str) -> str:
        """The recorded tier of the framework's key on the board ("" when none was recorded); without a record, the
        tier a completed pairing during the hardware probe marked the board with (remote/trust.py paired_boards: the
        probe kit put the root-owned key line there). Reads only the files."""
        from orchestrator.remote.key_tiers import TIERS
        from orchestrator.remote.trust import paired_boards
        row = (self.last_deploys().get(device_id) or {}).get("key_tier")
        tier = row.get("tier") if isinstance(row, dict) else ""
        if tier not in TIERS:
            tier = next((p["tier"] for p in paired_boards(self.state_dir) if p["device_id"] == device_id
                         or device_id in {device_id_for_fp(fp) for fp in p["fingerprints"].values()}), "")
        return tier if tier in TIERS else ""

    def last_heat(self, device: TrustedDevice) -> Optional[Dict[str, Any]]:
        """The board's recorded temperature ({"at", "heat": BoardHeat}) or None; a record written before the person's
        last trust of the board (they trusted or paired it again since) is no longer the board's. Reads only the
        file."""
        from orchestrator.runtime.device.thermal import from_dict
        row = (self.last_deploys().get(device.device_id) or {}).get("heat")
        heat = from_dict(row)
        at = row.get("at") if isinstance(row, dict) else None
        if heat is None or not isinstance(at, str) or not _STAMP.fullmatch(at) or at < device.trusted_at:
            return None
        return {"at": at, "heat": heat}

    def copy_deploys(self, old_id: str, new_id: str) -> str:
        """P6, the person's change of a board's host key (runtime/device/board_move.py): copies the board's deploy
        record (its last deploy, what a deploy saw there, the last contact's problem) from `old_id` to `new_id` and
        reads it back. "none": `old_id` has none; "present": `new_id` holds the same record already; "kept": `new_id`
        holds a record of its own (nothing is written); "copied". OSError or DeviceStoreError when it cannot be
        written, ValueError when the copy does not read back."""
        with file_lock(self.state_dir / ".devices.lock"):
            rows = self._read(self.deploys_path)
            row = rows.get(old_id)
            if not isinstance(row, dict):
                return "none"
            if new_id in rows:
                return "present" if rows[new_id] == row else "kept"
            rows[new_id] = dict(row)
            self._write(self.deploys_path, rows)
            if self._read(self.deploys_path).get(new_id) != row:
                raise ValueError(say("brd.rec.copy"))
        return "copied"

    def drop_deploys(self, device_id: str, *, only: Optional[Dict[str, Any]] = None) -> bool:
        """Removes the deploy record of `device_id` (with `only`: just when it is exactly that record, so the undo of
        copy_deploys never removes another). False when there is none to remove."""
        with file_lock(self.state_dir / ".devices.lock"):
            rows = self._read(self.deploys_path)
            if device_id not in rows or (only is not None and rows[device_id] != only):
                return False
            del rows[device_id]
            self._write(self.deploys_path, rows)
        return True

    def note_reach_at(self, host: str, port: int, step: str, code: str) -> None:
        """note_reach for every trusted board at this address and port (a caller that knows only the address)."""
        try:
            matches = [d for d in self.list() if d.host == host and d.port == int(port)]
        except (TypeError, ValueError):
            return
        for device in matches:
            self.note_reach(device.device_id, step, code)

    def _write(self, path: Path, rows: Dict[str, Any]) -> None:
        from orchestrator.utils.atomic import write_private
        text = json.dumps(rows, indent=2, sort_keys=True, ensure_ascii=True) + "\n"
        if len(text) > MAX_BYTES:
            raise DeviceStoreError(say("brd.rec.large"))
        write_private(path, text)


def record_reach(state_dir: Path, step: str, code: str, *, device_id: str = "",
                 endpoint: Optional[Endpoint] = None) -> None:
    """The one recorder of what a contact with a board found, for Mojo (W1: Mojo reads it instead of contacting the
    board): by the board's device ID when the caller knows it, else for every trusted board at `endpoint`. A reason code
    keeps the step's problem, "" (the board was reached and logged in to) ends it. Nothing when `step` is empty; it
    never fails the caller's work."""
    if not step:
        return
    try:
        store = TrustedDevices(Path(state_dir))
        if device_id:
            store.note_reach(device_id, step, code)
        elif endpoint is not None:
            store.note_reach_at(endpoint.host, endpoint.port, step, code)
    except Exception:  # noqa: BLE001 - bookkeeping never changes what the step does
        pass


def record_key_tier(state_dir: Path, device_id: str, tier: str) -> None:
    """The one recorder of the tier of the framework's key on a board (its pairing, a verify); it never fails the
    caller's work."""
    if not tier:
        return
    try:
        TrustedDevices(Path(state_dir)).note_key_tier(device_id, tier)
    except Exception:  # noqa: BLE001 - bookkeeping never changes what the step does
        pass


def tier_refusal(state_dir: Path, device_id: str, mode: str, shell: Any = None) -> str:
    """Why the framework may not use the board `device_id` in the framework `mode` ("" when it may: always in
    private mode): enterprise mode refuses a board whose framework key sits on the Dropbear tier or the home gate
    (remote/key_tiers.py use_problem) at every use, not only at its pairing. The tier is the one recorded at the
    board's pairing or last verify; a board with none recorded is asked through `shell` (a logged-in session: the gate's
    status operation, board_ops.key_facts), and its answer is recorded. A recorded "password" (a pairing that ended
    with password login) is asked again too, since an earlier framework key may still be on the board and the login
    may use it: a gated tier it reports replaces the record; a board without a framework key keeps "password". Without
    a record and without a shell nothing is refused (nothing says the key is weaker)."""
    from orchestrator.remote import key_tiers as kt
    if kt.normal_mode(mode) != kt.MODE_ENTERPRISE or not DEVICE_ID_RE.fullmatch(device_id or ""):
        return ""
    try:
        tier = TrustedDevices(Path(state_dir)).key_tier(device_id)
    except Exception:  # noqa: BLE001 - an unreadable record: the board itself is asked below
        tier = ""
    if tier in ("", kt.TIER_PLAIN_LOGIN) and shell is not None:
        from orchestrator.runtime.device.board_ops import key_facts
        asked = key_facts(shell).get("tier", "") or ""
        if not tier or asked in (kt.TIER_ROOT, kt.TIER_DROPBEAR, kt.TIER_HOME):
            tier = asked
            record_key_tier(state_dir, device_id, tier)
    return kt.use_problem(tier, mode) if tier else ""


def record_heat(state_dir: Path, device_id: str, heat: Any) -> None:
    """The one recorder of the board's temperature at the checks on it, for Mojo (W1: Mojo reads it instead of
    contacting the board); nothing without a reading, and it never fails the caller's work."""
    if heat is None:
        return
    try:
        TrustedDevices(Path(state_dir)).note_heat(device_id, heat)
    except Exception:  # noqa: BLE001 - bookkeeping never changes what the step does
        pass


def record_trusted_device(state_dir: Path, host: str, port: int, user: str, key: Any, *, via: str, paired: bool,
                          label: Optional[str] = None, audit: Any = None, actor: str = "",
                          change_account: bool = False) -> Optional[TrustedDevice]:
    """For the GUI and the CLI after a successful login to a device the person trusted: stores its record and writes
    the trust to the audit log (design 6.7: host-key trust and pairing are audited). Never fails the caller's work:
    None when the record could not be stored. A board where the framework signs in as its own account keeps that
    account in its record, also after a login as another one; only runtime/device/own_pairing.py changes it
    (`change_account`)."""
    try:
        if not change_account:
            from orchestrator.remote.own_account import ACCOUNT
            from orchestrator.runtime.profile import device_id_for_host_key
            from orchestrator.utils import ssh_trust
            old = TrustedDevices(state_dir).get(device_id_for_host_key(ssh_trust.fingerprint(key)))
            user = ACCOUNT if old is not None and old.user == ACCOUNT else user
        device = TrustedDevices(state_dir).record(host, port, user, key, via=via, paired=paired, label=label)
    except Exception:  # noqa: BLE001 - the deploy or probe itself worked; the record is a convenience for tools
        return None
    if audit is not None:
        try:
            audit.record(actor or via, "device_trusted", "external", "ask", "ok",
                         arguments={"device_id": device.device_id, "fingerprint": device.fingerprint,
                                    "paired": device.paired},
                         approved=True, extra={"confirm_channel": confirm_channel(via), "answer": "accepted"})
        except Exception:  # noqa: BLE001 - logged by the audit log itself
            pass
    return device


def label_is_address(device: TrustedDevice) -> bool:
    """Whether the board's label is its address: the person gave it no name of its own, so the address became the
    label (TrustedDevices.record)."""
    at = device.endpoint
    forms = (at.host, at.store_form, at.display, f"[{at.host}]:{at.port}")
    return device.label.casefold() in {form.casefold() for form in forms}


def find_boards(store: "TrustedDevices", name: str, *, by_address: bool) -> List[TrustedDevice]:
    """The trusted boards a name means: its device ID or its label (case does not matter) and, for the person only
    (`by_address`), its address (host, host:port or [host]:port). An AI names a board by its label or device ID,
    never by an address (W1, D0), also not by a label that is only the board's address."""
    wanted = " ".join(str(name or "").split())
    if not wanted:
        return []
    boards = store.list()
    exact = [d for d in boards if d.device_id == wanted.lower()]
    if exact:
        return exact
    found = [d for d in boards if d.label.casefold() == wanted.casefold() and (by_address or not label_is_address(d))]
    if found or not by_address:
        return found
    return [d for d in boards if wanted in (d.host, d.endpoint.store_form, d.endpoint.display)]


def board_name(store: "TrustedDevices", device: TrustedDevice) -> str:
    """The name to give for this board in `llmcf mojo --board` or run_mojo_oracle: its label when no other trusted
    board has the same label and the label is a name of its own, else its device ID (so the request an AI is given
    never names an address)."""
    same = [d for d in store.list() if d.label.casefold() == device.label.casefold()]
    return device.label if len(same) <= 1 and not label_is_address(device) else device.device_id


__all__ = ["DEVICE_ID_RE", "DeviceStoreError", "REACH_STEPS", "TrustedDevice", "TrustedDevices", "board_name",
           "clean_label", "find_boards", "label_is_address", "record_key_tier", "record_trusted_device",
           "tier_refusal"]
