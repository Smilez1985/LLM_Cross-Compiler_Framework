"""The Docker branch of a package's deploy.sh hands the model to the inference container (stage C wave 3c-2, chain
boards; the cs-c4 integrator's open item), and deploy.sh run again writes only what changed (DESIGN round 145).

The native branch copies the model to $MODEL_DIR (default ~/models) and the start script is given that path. The
Docker branch installs the model the same way and mounts that folder read-only at /models (as Ditto's container
server mounts its models), with MODEL_FILE naming the model there. A second run copies the model only when its sha256
differs, loads an image only when the board's Docker lacks its id, and replaces the package's own container instead of
failing on the name; a container of that name the framework did not start is never removed. The generated script is
run for real with a stand-in `docker` that keeps its images and containers in a folder, as the engine does, and
records its arguments.
"""

import hashlib
import io
import json
import os
import shlex
import shutil
import subprocess
import tarfile
from pathlib import Path
from types import SimpleNamespace

import pytest

POSIX = pytest.mark.skipif(os.name == "nt" or shutil.which("sha256sum") is None or shutil.which("tar") is None,
                           reason="deploy.sh runs on a POSIX board with sha256sum and tar")

IMAGE = "llm-framework/inference:local"
IMAGE_ID = hashlib.sha256(b"the inference image's config").hexdigest()

# A stand-in for the board's docker: images (by id) and containers (by name, holding their package label) live in
# $DOCKER_STATE, every call is recorded in $DOCKER_CALLS (one argument per line, "--" after each call). It answers the
# calls deploy.sh makes as the engine does: inspect of a missing image or container fails, run on a taken name fails.
FAKE_DOCKER = r'''#!/bin/sh
for a in "$@"; do printf '%s\n' "$a"; done >> "$DOCKER_CALLS"
echo "--" >> "$DOCKER_CALLS"
st=$DOCKER_STATE
mkdir -p "$st/images" "$st/containers"
case "$1 ${2-}" in
  "image inspect") [ -f "$st/images/${3#sha256:}" ] ;;
  "load -i")
    id=$(tar -xOf "$3" manifest.json | sed -n 's/.*"Config":"blobs\/sha256\/\([0-9a-f]*\)".*/\1/p')
    : > "$st/images/$id"; echo "Loaded image ID: sha256:$id" ;;
  "container inspect")
    if [ "$3" = --format ]; then [ -f "$st/containers/$5" ] && cat "$st/containers/$5"
    else [ -f "$st/containers/$3" ]; fi ;;
  "rm -f") rm -f "$st/containers/$3" ;;
  "network create") exit 0 ;;
  run*)
    name= label=
    while [ $# -gt 0 ]; do
      case $1 in --name) name=$2; shift ;; --label) label=${2#*=}; shift ;; esac
      shift
    done
    if [ -f "$st/containers/$name" ]; then
      echo "Conflict. The container name \"/$name\" is already in use" >&2; exit 125
    fi
    printf '%s\n' "$label" > "$st/containers/$name"; echo "started $name" ;;
  *) exit 0 ;;
esac
'''


def script_of(model_name, flags="--device /dev/dri", *, docker=True, sha=None):
    from orchestrator.Core.deployment_manager import DeploymentManager
    return DeploymentManager(SimpleNamespace())._generate_deploy_script(
        model_name, flags, docker, IMAGE, {IMAGE: IMAGE}, model_sha256=sha)


def _image_tar(path: Path) -> None:
    """A docker save archive in its OCI layout: manifest.json names the image's config blob (the image id)."""
    manifest = json.dumps([{"Config": f"blobs/sha256/{IMAGE_ID}", "RepoTags": [IMAGE], "Layers": []}],
                          separators=(",", ":")).encode()   # compact, as docker writes it
    with tarfile.open(path, "w") as tar:
        info = tarfile.TarInfo("manifest.json")
        info.size = len(manifest)
        tar.addfile(info, io.BytesIO(manifest))


class Board:
    """An unpacked package on a board with the stand-in docker: run() runs deploy.sh there as the board does."""

    def __init__(self, tmp_path: Path, *, docker=True, with_sha=True, model_bytes=b"GGUF" + bytes(64)):
        self.package = tmp_path / "package"
        self.package.mkdir()
        self.model = self.package / "tiny model.gguf"
        self.model.write_bytes(model_bytes)
        files = [self.model.name]
        if docker:
            (self.package / "images").mkdir()
            _image_tar(self.package / "images" / "inference.tar")
            files.append("images/inference.tar")
        digest = hashlib.sha256(model_bytes).hexdigest()
        (self.package / "deploy.sh").write_text(script_of(self.model.name, docker=docker,
                                                          sha=digest if with_sha else None))
        sums = [f"{hashlib.sha256((self.package / f).read_bytes()).hexdigest()}  {f}" for f in files]
        (self.package / "checksums.sha256").write_text("\n".join(sums) + "\n")
        bin_dir = tmp_path / "bin"
        bin_dir.mkdir()
        (bin_dir / "docker").write_text(FAKE_DOCKER)
        (bin_dir / "docker").chmod(0o755)
        self.calls = tmp_path / "docker_calls"
        self.state = tmp_path / "docker_state"
        self.home = tmp_path / "board-home"   # the board user's home
        self.home.mkdir()
        self.installed = self.home / "models" / self.model.name
        self.env = {"PATH": f"{bin_dir}:/usr/bin:/bin", "HOME": str(self.home), "DOCKER_CALLS": str(self.calls),
                    "DOCKER_STATE": str(self.state), "LANG": "C"}

    def run(self):
        if self.calls.exists():
            self.calls.unlink()
        return subprocess.run(["sh", "deploy.sh"], cwd=self.package, env=self.env, capture_output=True, text=True,
                              timeout=60)

    def docker_calls(self):
        return [c.splitlines() for c in self.calls.read_text().split("--\n") if c] if self.calls.exists() else []


def test_the_docker_branch_installs_the_model_and_mounts_it_read_only():
    from orchestrator.runtime.container_server import MODELS_MOUNT
    script = script_of("qwen 0.5b.gguf")
    q = shlex.quote("qwen 0.5b.gguf")
    assert f'cp {q} "$MODEL_DIR/"' in script and 'MODEL_DIR="${MODEL_DIR:-$HOME/models}"' in script
    assert f'-v "$MODEL_DIR:{MODELS_MOUNT}:ro"' in script and f"-e MODEL_FILE={MODELS_MOUNT}/{q}" in script
    assert script.index("cp ") < script.index("docker run"), "installed before the container starts"


def test_a_model_sha256_that_is_not_hex_is_refused():
    with pytest.raises(ValueError):
        script_of("model.gguf", sha="abc; rm -rf ~")


@POSIX
def test_the_generated_script_hands_the_model_to_the_container(tmp_path):
    """deploy.sh as the board runs it: in the unpacked package, with `sh`, a stand-in docker on PATH."""
    board = Board(tmp_path)
    done = board.run()
    assert done.returncode == 0, done.stdout + done.stderr
    assert board.installed.read_bytes() == board.model.read_bytes(), "the model is where the native branch puts it"
    (node,) = [c for c in board.docker_calls() if c[0] == "run"]
    models = f"{board.home / 'models'}:/models:ro"
    assert models in node and f"MODEL_FILE=/models/{board.model.name}" in node
    assert node[node.index(models) - 1] == "-v"
    assert "--pull" in node and node[-1] == IMAGE
    assert node[node.index("--label") + 1] == "org.llmcf.package=llm-node"
    assert [c for c in board.docker_calls() if c[0] == "load"], "the first run loads the packed image"


@POSIX
@pytest.mark.parametrize("with_sha", [True, False], ids=["sha from the package", "sha hashed on the board"])
def test_a_second_run_writes_only_what_changed_and_replaces_its_own_container(tmp_path, with_sha):
    board = Board(tmp_path, with_sha=with_sha)
    first = board.run()
    assert first.returncode == 0, first.stdout + first.stderr
    copied_at = board.installed.stat().st_mtime_ns
    again = board.run()
    assert again.returncode == 0, again.stdout + again.stderr
    assert "Model already in place (same sha256)" in again.stdout
    assert board.installed.stat().st_mtime_ns == copied_at, "the model was not copied again"
    calls = board.docker_calls()
    assert not [c for c in calls if c[0] == "load"], "an image the board holds is not loaded again"
    assert "Image already loaded: images/inference.tar" in again.stdout
    assert ["rm", "-f", "llm-node"] in calls and [c for c in calls if c[0] == "run"]
    assert "Replaced the container llm-node" in again.stdout
    assert not list(board.installed.parent.glob("*.llmcf-part"))


@POSIX
def test_a_board_copy_with_another_sha256_is_replaced(tmp_path):
    board = Board(tmp_path, docker=False)
    board.installed.parent.mkdir()
    board.installed.write_bytes(b"an older model")
    done = board.run()
    assert done.returncode == 0, done.stdout + done.stderr
    assert board.installed.read_bytes() == board.model.read_bytes()
    assert "[3/3] Model installed: " in done.stdout and "already in place" not in done.stdout


@POSIX
def test_a_container_of_that_name_the_framework_did_not_start_is_never_removed(tmp_path):
    board = Board(tmp_path)
    (board.state / "containers").mkdir(parents=True)
    (board.state / "containers" / "llm-node").write_text("\n")   # the person's own, without the package label
    done = board.run()
    assert done.returncode == 1
    assert "not one a package of the framework started" in done.stderr and "Nothing was removed" in done.stderr
    calls = board.docker_calls()
    assert not [c for c in calls if c[0] in ("rm", "run")]
    assert (board.state / "containers" / "llm-node").exists()
