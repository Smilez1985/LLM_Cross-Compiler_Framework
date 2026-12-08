#!/usr/bin/env python3
"""
Makes the runtime layer's two static tools (busybox and util-linux setpriv) the way "build" (orchestrator/Core/
runtime_layer.py: the framework's builder image orchestrator/runtime_layer/toolbox/Dockerfile over the pinned source
tarballs, each checked by its sha256) and writes them with their SHA256SUMS into OUT.

The CI job "Runtime layer tools" (.github/workflows/ci.yml) runs it, runs the runtime layer's tests with the real
tools (LLMCF_TEST_TOOLBOX=OUT) and uploads OUT as a workflow artifact for inspection. These files are never a release
asset: util-linux setpriv is C and is only ever built on the person's computer; the one prebuilt setpriv the way
"fetch" takes is the framework's own Rust llmcf-setpriv from a release of this project
(.github/workflows/release-tools.yml). This script publishes nothing.

Usage: python scripts/runtime_toolbox.py OUT
"""

import shutil
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))


# A source server that does not answer for a moment (busybox.net and cdn.kernel.org both timed out once in the CI): the
# download is tried again after these pauses (seconds); an HTTP error answer (404, 403) is final at once. When an
# address stays silent, runtime_layer.fetch_source goes on to the pin's mirrors (DESIGN round 141).
RETRY_PAUSES = (15, 60)


def fetch(url: str, *, pauses=RETRY_PAUSES, sleep=time.sleep, opener=urllib.request.urlopen) -> bytes:
    """A pinned https source tarball (runtime_layer checks its sha256 before it is used). A connection that fails or
    times out is tried again after each pause of `pauses`; an HTTP error is not."""
    if not url.startswith("https://"):
        raise ValueError("only pinned https addresses are fetched")
    for attempt in range(len(pauses) + 1):
        try:
            with opener(url, timeout=300) as response:  # nosec B310 - pinned https URL, sha256-checked
                return response.read(200 * 1024 * 1024)
        except urllib.error.HTTPError:
            raise
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            if attempt == len(pauses):
                raise
            print(f"{url}: {e}; trying again in {pauses[attempt]} s", file=sys.stderr)
            sleep(pauses[attempt])
    raise AssertionError("not reached")


def main(argv) -> int:
    if len(argv) != 2:
        print(__doc__.strip().splitlines()[-1], file=sys.stderr)
        return 2
    import docker

    from orchestrator.Core import runtime_layer
    out = Path(argv[1])
    out.mkdir(parents=True, exist_ok=True)
    cache = Path(tempfile.mkdtemp(prefix="llmcf-toolbox-"))
    try:
        builder = runtime_layer.engine_builder(docker.from_env(), fetch, log=print)
        record = runtime_layer.ensure_toolbox(cache, "build", offline=False, fetch=fetch, build=builder, log=print)
        arch = runtime_layer.machine()
        lines = []
        for tool in runtime_layer.TOOLS:
            name = f"{tool}-{arch}"
            shutil.copy2(runtime_layer.toolbox_dir(cache) / tool, out / name)
            digest = record["sha256"][tool]
            lines.append(f"{digest}  {name}\n")
        (out / "SHA256SUMS").write_text("".join(lines), encoding="ascii")
        print("".join(lines), end="")
        return 0
    finally:
        from orchestrator.utils.atomic import remove_tree
        remove_tree(cache, label="the toolbox's scratch folder")


if __name__ == "__main__":
    sys.exit(main(sys.argv))
