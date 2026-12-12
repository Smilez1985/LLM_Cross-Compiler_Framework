#!/usr/bin/env python3
"""
The hardware probes the framework knows, by id (MCP design T5): this computer's probe ("local") and the probes of
boards, imported from a file (`llm-cli scan --import FILE`, the GUI's "Import from File") or taken over SSH
(`llm-cli scan --device`). All of them live in the schema-2 profile store (orchestrator/runtime/profile.py,
<state dir>/hardware/): local.txt, and devices/<id>.txt with a small .json holding the person's label.

A tool or a prompt names a probe only by its id; nothing here reads a probe from a path an AI gave. The store keeps
only values the probe schema validates and never a host name (schema 2 has no such key; a schema-1 file loses it
when converted), and volatile values are never stored.

The local probe runs without a terminal: the Python probe (orchestrator/runtime/hardware_probe.py, every tool it
starts gets stdin=DEVNULL and its own timeout) under an overall time limit, or the fallback script with stdin from
/dev/null, NON_INTERACTIVE=true, a private working folder (never the caller's current folder, which for an MCP server
is the client's project) and the same time limit.
"""

import os
import platform
import re
import subprocess
import threading
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Optional, Tuple, Union

from orchestrator.runtime.profile import (PROFILE_FILE_NAME, HardwareProfile, ProfileError, ProfileStore,
                                          default_state_dir, new_device_id, parse_profile, read_profile)
from orchestrator.utils.next_steps import WithSteps

PROBE_TIMEOUT = 120.0            # seconds for a whole local probe
MAX_PROBE_FILE = 256 * 1024      # an imported probe file (a real one is a few KiB)
LOCAL_ID = "local"
PROBE_ID_RE = re.compile(r"^(?:local|[0-9a-f]{16})$", re.ASCII)
LIST_LIMIT = 20
SCRIPTS_DIR = Path(__file__).resolve().parents[2] / "scripts"
IMPORT_NEXT = ("Import the board's probe with 'llm-cli scan --import FILE' or in the GUI (Import from File), or run "
               "probe_local_hardware when the board is this computer.")


class ProbeError(WithSteps, ValueError):
    """A refusal or failure about a probe, with a reason code and the next step (the tool registry's shape)."""

    def __init__(self, message: str, code: str = "failed", next: str = "", detail: str = ""):
        super().__init__(message)
        self.code, self.next = code, next
        self.detail = detail  # the underlying error's text, for the person's terminal only (it can name paths)


@dataclass(frozen=True)
class TargetMatch:
    """A target that fits a probe: its id, the board within it (if one matched) and why, in plain words."""
    target: str
    board: Optional[str]
    reason: str


@dataclass(frozen=True)
class ProbeInfo:
    """One probe in the list: its id, the person's label, where it comes from and a few validated facts."""
    probe_id: str
    label: str
    source: str            # local | imported | device (probed over SSH)
    updated: str
    os: Optional[str]
    arch: Optional[str]
    soc: Optional[str]
    board: Optional[str]
    needs_reprobe: bool


def _stamp(path: Path) -> str:
    try:
        return datetime.fromtimestamp(path.stat().st_mtime, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    except OSError:
        return ""


def _canon(text: Optional[str]) -> str:
    return re.sub(r"[^a-z0-9]", "", str(text or "").lower())


# The probe's ARCH against a target's architecture_family (target.yml).
_ARCH_FAMILIES = {"arm64": ("aarch64", "arm64"), "armv7": ("armv7l", "armv7", "arm"), "armv6": ("armv6", "arm"),
                  "x86_64": ("x86_64", "amd64", "x64"), "riscv64": ("riscv64",)}


def arch_fits(arch: Optional[str], family: Optional[str]) -> bool:
    """True when the probe's ARCH is of a target's architecture_family (target.yml), or either is not known."""
    family = _canon(family or "")
    return not (family and arch and family not in {_canon(a) for a in _ARCH_FAMILIES.get(arch, (arch,))})


def soc_fits(soc: Optional[str], board: Optional[str]) -> bool:
    """True when the probe's SOC_MODEL is the board (letter case and separators ignored), a variant of it with a
    letter after the number (rk3588s is an RK3588), or either is not known."""
    have, want = _canon(soc or ""), _canon(board or "")
    if not have or not want or have == want:
        return True
    rest = have[len(want):] if have.startswith(want) else ""
    return bool(rest) and rest.isalpha() and len(rest) <= 2 and want[-1:].isdigit()


def access_line(profile: Optional[HardwareProfile], lang: Optional[str] = None) -> Optional[str]:
    """The probe's access facts (HardwareProfile.access(): SSH server, sudo, ssh-keygen, init, package manager) as
    the one "Access: ..." line of `llm-cli scan` (lang "en") and the Builder tab's scan (the UI language); None for a
    profile of a probe older than 3.3.0. Fixed words and versions only, never a path or an account."""
    access = profile.access() if profile is not None else None
    if access is None:
        return None
    from orchestrator.utils.localization import ui_text

    def text(key: str, **values: str) -> str:
        return ui_text(key, lang, **values)
    return text("deploy.access.line", facts=access.summary(text))


def _variant_board(target_manager: Any, target: str, soc: Optional[str]) -> Optional[str]:
    """The board of `target` that serves the chip `soc` (`capabilities.variants`), or None."""
    if not soc:
        return None
    try:
        caps = target_manager.get_capabilities(target)
        found = caps.variant(soc) if caps is not None else None
    except Exception:  # noqa: BLE001 - no capabilities: no chips
        return None
    return found[1].board if found else None


def match_target(profile: HardwareProfile, target_manager: Any) -> Optional[TargetMatch]:
    """The target that fits a probe best, from probe values only (SOC_MODEL, SOC_VENDOR, NPU_VENDOR, ARCH and the
    board's name BOARD_MODEL) against each target's boards, vendor and architecture family: a board named like the
    probe's SoC is the strongest match (a letter variant of it too: an rk3588s is the board rk3588, soc_fits; and a chip
    the board serves, `capabilities.variants`: an rk3582 is the board rk3588), then a
    board whose list of known boards (`examples`) names the probe's board exactly (a kernel that names its SoC
    otherwise, such as a maker's own kernel), then the SoC's or the NPU's vendor. None when nothing fits; an
    architecture that differs rules a target out."""
    if profile is None or target_manager is None:
        return None
    soc, arch = _canon(profile.get("SOC_MODEL")), profile.get("ARCH") or ""
    name = _canon(profile.get("BOARD_MODEL"))
    vendors = {v for v in (_canon(profile.get("SOC_VENDOR")), _canon(profile.get("NPU_VENDOR"))) if v}
    best: Optional[Tuple[int, TargetMatch]] = None
    try:
        metas = target_manager.list_targets()
    except Exception:  # noqa: BLE001 - no targets known: nothing matches
        return None
    for meta in metas:
        tid = str(meta.get("id") or "")
        if not tid:
            continue
        if not arch_fits(arch, meta.get("architecture_family")):
            continue
        boards: List[str] = []
        known: Dict[str, List[str]] = {}
        try:
            caps = target_manager.get_capabilities(tid)
            boards = list(caps.boards) if caps else []
        except Exception:  # noqa: BLE001
            boards = []
        try:
            known = {b: [_canon(n) for n in (getattr(info, "examples", None) or [])]
                     for b, info in caps.boards.items()} if boards else {}
        except Exception:  # noqa: BLE001 - boards without their descriptions: no names to match
            known = {}
        if not boards:
            data = target_manager.get_target(tid) or {}
            boards = [str(b.get("name")) for b in data.get("supported_boards") or [] if isinstance(b, dict)]
        board = next((b for b in boards if soc and _canon(b) == soc), None) or \
            next((b for b in boards if soc and soc_fits(soc, b)), None) or \
            _variant_board(target_manager, tid, profile.get("SOC_MODEL"))
        by_name = [b for b in boards if name and name in known.get(b, ())]
        if board:
            found = (4, TargetMatch(tid, board, f"the probe's SoC {profile.get('SOC_MODEL')} is a board of this target"))
        elif len(by_name) == 1:
            found = (3, TargetMatch(tid, by_name[0], f"the probe's board {profile.get('BOARD_MODEL')} is a known "
                                                     f"board of {by_name[0]}"))
        elif _canon(meta.get("vendor") or "") in vendors:
            found = (2, TargetMatch(tid, None, f"the probe's SoC or NPU vendor is {meta.get('vendor')}"))
        else:
            continue
        if best is None or found[0] > best[0]:
            best = found
    return best[1] if best else None


class HardwareProbes:
    """The probes of this user, by id, over the profile store."""

    def __init__(self, state_dir: Union[str, Path, None] = None, *, store: Optional[ProfileStore] = None,
                 scripts_dir: Path = SCRIPTS_DIR):
        self.store = store or ProfileStore(state_dir)
        self.scripts_dir = Path(scripts_dir)
        self.notes: List[str] = []  # what the last run_local had to fall back from (for the person)

    @classmethod
    def for_framework(cls, framework: Any) -> "HardwareProbes":
        config = getattr(framework, "config", None)
        try:
            state = getattr(config, "user_state_dir", None)
        except OSError:
            state = None
        return cls(Path(state) if isinstance(state, (str, Path)) else default_state_dir())

    # --- reading ------------------------------------------------------------------------------------------------

    @staticmethod
    def check_id(probe_id: str) -> str:
        probe_id = str(probe_id or "").strip()
        if not PROBE_ID_RE.fullmatch(probe_id):
            raise ProbeError(f"'{probe_id[:40]}' is not a probe id (a probe id is 'local' or 16 hex characters).",
                             code="invalid_value", next="Call get_hardware_probe without probe_id for the probes there are.")
        return probe_id

    def get(self, probe_id: str) -> HardwareProfile:
        """The stored profile of a probe; ProbeError unknown_id when there is none."""
        probe_id = self.check_id(probe_id)
        try:
            profile = self.store.load_local() if probe_id == LOCAL_ID else self.store.load_device(probe_id)
        except (ProfileError, OSError, ValueError):
            raise ProbeError(f"The stored probe {probe_id} is damaged and cannot be read.", code="failed",
                             next="Probe the hardware again (" + IMPORT_NEXT + ")") from None
        if profile is None:
            raise ProbeError(f"There is no probe {probe_id}.", code="unknown_id",
                             next="Call get_hardware_probe without probe_id for the probes there are. " + IMPORT_NEXT)
        return profile

    def text(self, probe_id: str) -> Optional[str]:
        """The stored probe as a schema-2 file (for prompts); None when there is none."""
        try:
            return self.get(probe_id).to_text()
        except ProbeError:
            return None

    def info(self, probe_id: str, profile: Optional[HardwareProfile] = None) -> ProbeInfo:
        probe_id = self.check_id(probe_id)
        profile = profile or self.get(probe_id)
        if probe_id == LOCAL_ID:
            label, source, path = "this computer", "local", self.store.local_path()
        else:
            meta = self.store.device_info(probe_id)
            label = meta.get("label") or profile.get("BOARD_MODEL") or "unnamed board"
            source = "device" if meta.get("address") else "imported"
            path = self.store.device_path(probe_id)
        return ProbeInfo(probe_id=probe_id, label=label, source=source, updated=_stamp(path), os=profile.os,
                         arch=profile.arch, soc=profile.get("SOC_MODEL"), board=profile.get("BOARD_MODEL"),
                         needs_reprobe=profile.needs_reprobe)

    def list(self, limit: int = LIST_LIMIT) -> List[ProbeInfo]:
        """The newest probes first (at most `limit`); a damaged stored file is left out."""
        ids = ([LOCAL_ID] if self.store.local_path().is_file() else []) + self.store.list_devices()
        out = []
        for probe_id in ids:
            try:
                out.append(self.info(probe_id))
            except ProbeError:
                continue
        out.sort(key=lambda p: p.updated, reverse=True)
        return out[:max(0, int(limit))]

    def for_board(self, board: Optional[str], chips: Iterable[str] = ()) -> Optional[ProbeInfo]:
        """The probe a build for `board` (a board id such as rk3588) uses when the request names none (DESIGN round
        23 item 5): the newest stored probe whose SoC is that board (SOC_MODEL; letter case and separators ignored)
        or a letter variant of it (an rk3588s for rk3588, soc_fits) or one of the `chips` the board serves
        (`capabilities.variants`), this computer's own included. None when there is none or no board is named."""
        wanted = _canon(board or "")
        if not wanted:
            return None
        others = {_canon(c) for c in chips if _canon(c)}
        return next((info for info in self.list(limit=10 ** 6)
                     if info.soc and (soc_fits(info.soc, wanted) or _canon(info.soc) in others)), None)

    # --- adding -------------------------------------------------------------------------------------------------

    @staticmethod
    def parse_text(data: Union[str, bytes, HardwareProfile]) -> HardwareProfile:
        """A board's probe file as a profile (schema 2, or schema 1 converted), with the pairing block of a probe kit
        still in it (the store drops it); ProbeError when it is no probe file the framework can read."""
        if isinstance(data, HardwareProfile):
            return data
        if len(data) > MAX_PROBE_FILE:
            raise ProbeError(f"The probe file is larger than {MAX_PROBE_FILE // 1024} KiB; it is not a probe file.",
                             code="invalid_value", next="Import the target_hardware_config.txt the probe wrote.")
        try:
            return parse_profile(data)
        except (ProfileError, ValueError) as e:
            raise ProbeError(f"The file is not a hardware probe the framework can read: {e}", code="invalid_value",
                             next="Run the probe on the board (scripts/hardware_probe.sh or llm-cli scan) and import "
                                  "the file it wrote.") from None

    def import_text(self, data: Union[str, bytes, HardwareProfile], label: Optional[str] = None,
                    device_id: Optional[str] = None) -> str:
        """Stores a board's probe file (schema 2, or schema 1 converted: what the schema does not know, the host
        name among it, is dropped, and so is a probe kit's pairing block) under a new random id, or under
        `device_id` (the board's device ID from its host key, after a completed pairing: a probe stored there before
        is replaced, its label kept when none is given), and returns that id."""
        profile = self.parse_text(data)
        label = " ".join(str(label or "").split()) or None
        if device_id is not None:
            self.check_id(device_id)
            if device_id == LOCAL_ID:
                raise ProbeError("A board's probe cannot be stored as this computer's.", code="invalid_value")
            if not self.store.device_path(device_id).exists():
                label = label or profile.get("BOARD_MODEL") or "imported board"
        else:
            label = label or profile.get("BOARD_MODEL") or "imported board"
            device_id = new_device_id()
            while self.store.device_path(device_id).exists():  # practically never
                device_id = new_device_id()
        try:
            self.store.save_device(device_id, profile, label=label[:64] if label else None)
        except ValueError as e:
            raise ProbeError(f"The probe could not be stored: {e}", code="invalid_value",
                             next="Give a label of 1 to 64 printable characters.") from None
        return device_id

    @staticmethod
    def read_file(path: Union[str, Path]) -> bytes:
        """The bytes of a probe file the person chose (at most MAX_PROBE_FILE + 1: a larger one is refused when it is
        parsed); ProbeError when it cannot be read."""
        try:
            with open(Path(path), "rb") as f:
                return f.read(MAX_PROBE_FILE + 1)
        except OSError as e:
            raise ProbeError(f"The probe file cannot be read: {e.strerror or e}", code="invalid_value",
                             next="Check the file name.") from None

    def import_file(self, path: Union[str, Path], label: Optional[str] = None) -> str:
        """Imports a probe file the person chose (CLI or GUI; never a path an AI gave)."""
        return self.import_text(self.read_file(path), label)

    def run_local(self, *, use_script: bool = False, timeout: float = PROBE_TIMEOUT,
                  probe: Optional[Callable[[], HardwareProfile]] = None,
                  output: Optional[Path] = None) -> Tuple[HardwareProfile, str]:
        """Probes this computer, stores the result as the "local" probe and returns (profile, how). The Python probe
        runs under the time limit; when it fails (or `use_script`), the fallback script runs without a terminal in a
        private working folder. `output`: where the script writes its file (default: that folder)."""
        profile, how, problem = None, "Python probe", ""
        self.notes = []
        if not use_script:
            try:
                profile = self._python_probe(probe, timeout)
            except ProbeError as e:
                problem = str(e)
                self.notes.append(f"{e}{' (' + e.detail + ')' if e.detail else ''} Using the fallback script.")
        if profile is None:
            how = "fallback script"
            try:
                profile = self._script_probe(timeout, output)
            except ProbeError as e:
                raise ProbeError(f"{problem} {e}".strip(), code=e.code, next=e.next) from None
        try:
            self.store.save_local(profile)
        except (OSError, ValueError) as e:
            # The reason without the per-user folder's path (the message reaches AI clients through the probe job);
            # the full text stays in `detail` for the person's terminal.
            reason = e.strerror if isinstance(e, OSError) and e.strerror else e.__class__.__name__
            raise ProbeError(f"The probe ran, but storing it as this computer's probe failed ({reason}).",
                             code="failed", next="Check the per-user folder with run_mojo_oracle (or 'llmcf mojo' in "
                                                 "a terminal).",
                             detail=str(e)[:300]) from None
        return profile, how

    def _python_probe(self, probe: Optional[Callable[[], HardwareProfile]], timeout: float) -> HardwareProfile:
        if probe is None:
            from orchestrator.runtime.hardware import local_profile
            state = self.store.state_dir

            def probe() -> HardwareProfile:
                return local_profile(disk_path=str(state) if state.is_dir() else None)
        box: Dict[str, Any] = {}

        def run():
            try:
                box["profile"] = probe()
            except Exception as e:  # noqa: BLE001 - reported below, the fallback script may still work
                box["error"] = e

        worker = threading.Thread(target=run, name="hardware-probe", daemon=True)
        worker.start()
        worker.join(timeout)
        if worker.is_alive():
            raise ProbeError(f"The Python probe did not finish within {int(timeout)} s.", code="failed",
                             next="Run 'llm-cli scan' in a terminal to see which step hangs.")
        if "error" in box:
            raise ProbeError(f"The Python probe failed ({box['error'].__class__.__name__}).", code="failed",
                             next="Run 'llm-cli scan' in a terminal for details.", detail=str(box["error"])[:300])
        return box["profile"]

    def work_dir(self) -> Path:
        """The probe's own working folder in the per-user folder (mode 0700)."""
        folder = self.store.root / "work"
        folder.mkdir(mode=0o700, parents=True, exist_ok=True)
        return folder

    def _script_probe(self, timeout: float, output: Optional[Path]) -> HardwareProfile:
        windows = platform.system() == "Windows"
        script = self.scripts_dir / ("hardware_probe.ps1" if windows else "hardware_probe.sh")
        if not script.is_file():
            raise ProbeError("The fallback probe script is missing from this installation.", code="failed",
                             next="Reinstall the framework or run the Python probe.")
        work = self.work_dir()
        out = Path(output) if output is not None else work / PROFILE_FILE_NAME
        out.parent.mkdir(parents=True, exist_ok=True)
        out.unlink(missing_ok=True)  # a file of an earlier run must not count as this run's result
        cmd = (["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File", str(script),
                "-OutputFile", str(out)] if windows else ["sh", str(script), "--output", str(out)])
        env = dict(os.environ, NON_INTERACTIVE="true")
        try:
            # stdin from /dev/null: over stdio the inherited stdin is the MCP protocol stream; cwd: never the caller's.
            subprocess.run(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, cwd=work,
                           env=env, timeout=timeout, check=True)  # nosec B603
        except subprocess.TimeoutExpired:
            raise ProbeError(f"The probe script did not finish within {int(timeout)} s.", code="failed",
                             next="Run the script in a terminal to see which step hangs.") from None
        except (subprocess.CalledProcessError, OSError) as e:
            raise ProbeError(f"The probe script failed ({e.__class__.__name__}).", code="failed",
                             next="Run 'llm-cli scan --script' in a terminal for details.") from None
        if not out.is_file():
            raise ProbeError("The probe script ran but wrote no file.", code="failed",
                             next="Run 'llm-cli scan --script' in a terminal for details.")
        try:
            return read_profile(out)
        except (ProfileError, ValueError) as e:
            raise ProbeError(f"The probe script wrote a file the framework cannot read: {e}", code="failed",
                             next="Run 'llm-cli scan' again.") from None

