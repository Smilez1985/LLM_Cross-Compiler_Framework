"""Whether Docker is offered for a board, by its measured memory (DESIGN round 145, the deployment row "A board runs
bare metal").

A board runs bare metal; Docker is only the person's opt-in for a package. The maintainer set the limits by the
board's memory: below 2 GB Docker is not offered at all, from 2 to under 4 GB it is offered with a note that memory is
tight for a container engine beside the model, and from 4 GB it is offered but never recommended, unless a concrete
reason makes Docker useful. The framework knows no such reason today, so no offer recommends Docker.

The memory is the board's measured total (the probe's RAM_TOTAL_MB, /proc/meminfo MemTotal on the board) rounded up to
whole GiB, as boards are sold: the kernel and the firmware keep part of it, so a 2 GB board measures about 1.8 GiB and
still counts as 2 GB. The same rule runs in three places: deploy.sh on the board itself (deploy_sh_lines, so a package
made for an air-gapped board is checked too), the deploy of a build before anything is uploaded (the board's stored
probe), and the Deployment tab's note beside its Docker group. A leaf module: it imports nothing of the framework.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import List, Literal, Optional

# The limits in GiB of the board's memory (maintainer, 2026-12-13).
REFUSED_BELOW_GIB = 2
TIGHT_BELOW_GIB = 4

OfferState = Literal["refused", "tight", "offered", "unknown"]

@dataclass(frozen=True)
class DockerOffer:
    """The offer for one board: `state` refused (below 2 GB: no Docker), tight (2 to under 4 GB: offered with the
    note), offered (from 4 GB: offered, not recommended), unknown (the board's memory was never measured); `gib` the
    board's memory in whole GiB (None: unknown); `text` the facts for the person (the next step is the catalogue's
    "deploy.package", orchestrator/utils/next_steps, never a command in this text)."""
    state: OfferState
    gib: Optional[int]
    text: str

    @property
    def refused(self) -> bool:
        return self.state == "refused"


def board_gib(ram_mib: Optional[int]) -> Optional[int]:
    """The board's memory in whole GiB, rounded up as boards are sold (None for no measurement)."""
    if not ram_mib or int(ram_mib) <= 0:
        return None
    return -(-int(ram_mib) // 1024)


def docker_offer(ram_mib: Optional[int]) -> DockerOffer:
    """The offer of Docker for a board with `ram_mib` MiB of measured memory (None: never measured)."""
    gib = board_gib(ram_mib)
    if gib is None:
        return DockerOffer("unknown", None, "The board's memory is not known yet. Docker is not used on a board "
                                            "below 2 GB: deploy.sh measures it there and stops.")
    if gib < REFUSED_BELOW_GIB:
        return DockerOffer("refused", gib, f"This board has about {gib} GB of memory: Docker is not offered below "
                                           f"{REFUSED_BELOW_GIB} GB, a container engine needs memory the model "
                                           "needs. A package without Docker images runs the model bare metal.")
    if gib < TIGHT_BELOW_GIB:
        return DockerOffer("tight", gib, f"This board has about {gib} GB of memory: memory is tight for a container "
                                         "engine beside the model. Bare metal leaves the model more of it.")
    return DockerOffer("offered", gib, f"This board has about {gib} GB of memory: Docker can run on it, but it is "
                                       "not recommended; the board runs bare metal without Docker's overhead.")


def deploy_sh_lines() -> List[str]:
    """The lines of a Docker package's deploy.sh that apply the same rule on the board itself, before any image is
    loaded: MemTotal from /proc/meminfo rounded up to whole GiB; below 2 GB it stops with the reason, from 2 to under 4
    GB it prints the note. A board whose memory cannot be read is not stopped."""
    return [
        "mem_kib=$(awk '/^MemTotal:/ {print $2; exit}' /proc/meminfo 2>/dev/null || true)",
        'case "$mem_kib" in',
        "  ''|*[!0-9]*) ;;",
        "  *)",
        "    mem_gib=$(( (mem_kib + 1048575) / 1048576 ))",
        f'    if [ "$mem_gib" -lt {REFUSED_BELOW_GIB} ]; then',
        f'      echo "This board has about ${{mem_gib}} GB of memory: Docker is not used below {REFUSED_BELOW_GIB} '
        'GB, a container engine needs memory the model needs. Nothing was changed." >&2',
        "      echo 'Make the package again without Docker images on your computer: the board runs the model bare "
        "metal.' >&2",
        "      exit 1",
        "    fi",
        f'    if [ "$mem_gib" -lt {TIGHT_BELOW_GIB} ]; then',
        '      echo "Note: this board has about ${mem_gib} GB of memory; memory is tight for a container engine '
        'beside the model."',
        "    fi",
        "    ;;",
        "esac",
    ]


__all__ = ["DockerOffer", "REFUSED_BELOW_GIB", "TIGHT_BELOW_GIB", "board_gib", "deploy_sh_lines",
           "docker_offer"]
