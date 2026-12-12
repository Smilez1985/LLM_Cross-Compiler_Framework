#!/usr/bin/env python3
"""The checks of the convert stage (modules/convert_module.sh): what the convert module of version 1.x promised in the
maintainer's design (DESIGN round 16, U9 addendum) and never had.

- Format detection: a Hugging Face model folder (SafeTensors or PyTorch weights), a GGUF file (nothing to convert),
  an ONNX model, a single weights file, a folder of GGUF files. What the format of the build cannot use is refused
  with the reason, before anything slow runs.
- Integrity of the input (config and tokenizer JSON, SafeTensors headers against the file sizes as the safetensors
  library checks them, the shards an index lists, PyTorch archives, a GGUF header) and of the GGUF the converter
  wrote (every tensor's data inside the file, as llama.cpp's model loader checks it).
- Statistics: input and output size, their ratio, the duration of the conversion; in the log and in the stage's
  convert_stats.json, which the target stage puts into build_info.json ("conversion").
- Functional test: a short run (8 tokens, bounded, no network) of the written GGUF with llama-completion, the
  one-shot generator that was llama-cli in version 1.x (llama-cli itself when the image has only that); skipped with
  a note when the image has neither or the model does not generate text. The one functional test of the stages:
  the target stage runs it on the quantized model before it packages it (`test`).
- Cleanup: a file a converter is about to replace is kept as FILE.convert-backup until the new one passed its checks;
  a failed or stopped stage removes what it wrote and puts the backups back.

- The large models (DESIGN, the row "Large models"): a GGUF's own type (`gguf-type`: a GGUF input is passed through
  or quantized again), a given importance matrix against the model's weight matrices (`imatrix`), and the tokenizer
  and chat-template check at the end of every GGUF build (`tokenizer`): the vocabulary, BOS and EOS against the
  source, llama.cpp's token ids of a fixed text against the source tokenizer's, the chat template against the
  source's and rendered with a fixed conversation, and the template's special tokens read as one token each.
Runs in the target image with its python3 and the standard library only (no numpy, no gguf-py), so the tests run the
same code; only the tokenizer check uses the image's tokenizers and Jinja libraries when they are there (the
converter's own), and says so when they are not. Reads model files, writes only the files named on its command line and the stage's own files, and never
uses the network. Every target ships the same copy (targets/Rockchip, targets/ARM64 and targets/_template, scripts/).

  model_check.py input PATH --format FORMAT --stats FILE [--onnx-next TEXT] [--accepts hf,onnx,gguf]
  model_check.py begin FILE --state FILE [--scratch DIR]
  model_check.py watch DIR --state FILE
  model_check.py output (FILE | --watched) --stats FILE --state FILE --format FORMAT [--type TYPE] [--seconds N]
                 [--tools DIR --test-seconds N | --test-skip REASON]
  model_check.py test FILE --tools DIR --result FILE [--test-seconds N] [--what TEXT] [--stage NAME]
  model_check.py restore --state FILE (--failed | --stopped)
  model_check.py keep --state FILE
  model_check.py gguf-type FILE
  model_check.py imatrix FILE --model GGUF
  model_check.py tokenizer FILE --source PATH --tools DIR --report FILE [--seconds N] [--stage NAME]

Exit codes: 0 done, 1 a refusal or a failed check (the reason on stderr), 2 wrong use.
"""

import argparse
import json
import os
import struct
import subprocess
import sys
import time
import zipfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

# The suffixes of model files as the framework names them (orchestrator/tools/local_files.py MODEL_SUFFIXES and
# ModelManager._detect_model_format): the build container has no orchestrator package, so the stage carries the
# same map, and tests/test_convert_stage.py keeps the two equal.
MODEL_SUFFIXES = {".gguf": "gguf", ".onnx": "onnx", ".tflite": "tflite", ".pt": "pytorch", ".pth": "pytorch",
                  ".bin": "pytorch", ".safetensors": "safetensors"}
# JSON files of a Hugging Face folder that the converter reads when they are there.
JSON_FILES = ("config.json", "tokenizer.json", "tokenizer_config.json", "generation_config.json",
              "special_tokens_map.json", "model.safetensors.index.json", "pytorch_model.bin.index.json")
INDEX_FILES = ("model.safetensors.index.json", "pytorch_model.bin.index.json")
# The index of the weights the converter does not read: convert_hf_to_gguf.py reads the SafeTensors when there are
# any, else the PyTorch weights, each with its own index. The build engine stages a repository that has both without
# its PyTorch weights (orchestrator/Core/hf_lookup.py staged_files), and their index stays in the folder.
UNREAD_INDEX = {"safetensors": "pytorch_model.bin.index.json", "pytorch": "model.safetensors.index.json"}

# GGUF (gguf-py/gguf/constants.py at the llama.cpp pin): value types and their sizes, and the ggml tensor types as
# (block size, bytes per block). A type not listed (a newer one) has no size check; its offset is still checked.
GGUF_MAGIC = b"GGUF"
GGUF_VERSIONS = (2, 3)
GGUF_DEFAULT_ALIGNMENT = 32
GGML_MAX_DIMS = 4
GGUF_SCALARS = {0: "<B", 1: "<b", 2: "<H", 3: "<h", 4: "<I", 5: "<i", 6: "<f", 7: "<?", 10: "<Q", 11: "<q", 12: "<d"}
GGUF_STRING, GGUF_ARRAY = 8, 9
QK_K = 256
GGML_TYPES = {
    0: ("F32", 1, 4), 1: ("F16", 1, 2), 2: ("Q4_0", 32, 18), 3: ("Q4_1", 32, 20), 6: ("Q5_0", 32, 22),
    7: ("Q5_1", 32, 24), 8: ("Q8_0", 32, 34), 9: ("Q8_1", 32, 36), 10: ("Q2_K", QK_K, 84), 11: ("Q3_K", QK_K, 110),
    12: ("Q4_K", QK_K, 144), 13: ("Q5_K", QK_K, 176), 14: ("Q6_K", QK_K, 210), 15: ("Q8_K", QK_K, 292),
    16: ("IQ2_XXS", QK_K, 66), 17: ("IQ2_XS", QK_K, 74), 18: ("IQ3_XXS", QK_K, 98), 19: ("IQ1_S", QK_K, 50),
    20: ("IQ4_NL", 32, 18), 21: ("IQ3_S", QK_K, 110), 22: ("IQ2_S", QK_K, 82), 23: ("IQ4_XS", QK_K, 136),
    24: ("I8", 1, 1), 25: ("I16", 1, 2), 26: ("I32", 1, 4), 27: ("I64", 1, 8), 28: ("F64", 1, 8),
    29: ("IQ1_M", QK_K, 56), 30: ("BF16", 1, 2), 34: ("TQ1_0", QK_K, 54), 35: ("TQ2_0", QK_K, 66),
    39: ("MXFP4", 32, 17), 40: ("NVFP4", 64, 36), 41: ("Q1_0", 128, 18), 42: ("Q2_0", 64, 18),
}
# SafeTensors dtypes and their bytes per value (the sub-byte FP4/FP6 types have no size check).
SAFETENSORS_DTYPES = {"BOOL": 1, "U8": 1, "I8": 1, "F8_E5M2": 1, "F8_E4M3": 1, "F8_E8M0": 1, "I16": 2, "U16": 2,
                      "F16": 2, "BF16": 2, "I32": 4, "U32": 4, "F32": 4, "C64": 8, "F64": 8, "I64": 8, "U64": 8}
SAFETENSORS_MAX_HEADER = 100_000_000  # the safetensors library's own limit

# The functional test: llama-completion is the one-shot generator (llama-cli of version 1.x; llama.cpp split it
# off when llama-cli became the chat program); llama-cli is used when the image has only that.
TEST_TOOLS = ("llama-completion", "llama-cli")
TEST_TOKENS = 8
# Signals that stop a run from outside (SIGHUP, SIGINT, SIGKILL: the out-of-memory killer, SIGTERM): a note, no
# failure. SIGILL: the tool uses instructions this CPU lacks, which says nothing about the GGUF. Numbers, not the
# signal module's names, so the file runs the same everywhere (the container is Linux).
STOP_SIGNALS = (1, 2, 9, 15)
# Loop protection of the functional test (DESIGN round 25 Q8): the end of the generated text one piece repeated
# REPEAT_TIMES times, REPEAT_LEAST characters in all, within the last REPEAT_WINDOW characters
REPEAT_TIMES = 4
REPEAT_LEAST = 24
REPEAT_WINDOW = 512
WATCH_EVERY = 0.2
SIGILL = 4
BACKUP_SUFFIX = ".convert-backup"


class Problem(Exception):
    """A refusal or a failed check: the reason, for the person, without a path."""


# The stage whose log lines these are (the target stage runs the functional test of its package through `test`)
STAGE = "CONVERT"


def log(text: str) -> None:
    print(f"[{time.strftime('%H:%M:%S')}] [{STAGE}] {text}", flush=True)


def warn(text: str) -> None:
    print(f"WARNING: {text}", file=sys.stderr, flush=True)


def size_text(size: Optional[int]) -> str:
    if size is None:
        return "-"
    value, unit = float(size), "B"
    for unit in ("B", "KiB", "MiB", "GiB", "TiB"):
        if value < 1024 or unit == "TiB":
            break
        value /= 1024
    return f"{size} B" if unit == "B" else f"{value:.2f} {unit}"


def _visible(name: str) -> bool:
    return not name.startswith(".")


def tree_bytes(path: Path) -> int:
    """The size of a file, or of every file below a folder (links to files followed, hidden entries left out: a
    git folder beside the weights is no part of the model)."""
    if path.is_file():
        return path.stat().st_size
    total = 0
    for current, dirs, files in os.walk(path):
        dirs[:] = [d for d in dirs if _visible(d)]
        for name in files:
            if _visible(name):
                try:
                    total += os.stat(os.path.join(current, name)).st_size
                except OSError:
                    pass
    return total


# Suffixes of weights files: in a Hugging Face folder, the ones the converter does not read are no part of the input
WEIGHTS_SUFFIXES = (".safetensors", ".bin", ".pt", ".pth")


def input_bytes(path: Path, info: Dict[str, Any]) -> int:
    """The size of the input as the converter takes it in (the statistics' input_bytes and ratio): a file, or every
    file below the folder, without the weights files of a Hugging Face folder that the converter does not read (a
    second copy of the weights: consolidated.safetensors beside the model*.safetensors shards, PyTorch files beside
    SafeTensors)."""
    total = tree_bytes(path)
    if info["kind"] != "huggingface" or info["weights"] == "none":
        return total
    read = set(info["safetensors"] if info["weights"] == "safetensors" else info["pytorch"])
    for p in path.iterdir():
        if _visible(p.name) and p.suffix.lower() in WEIGHTS_SUFFIXES and p not in read and p.is_file():
            total -= p.stat().st_size
    return total


# --- Detection ---------------------------------------------------------------------------------------------------

def detect(path: Path) -> Dict[str, Any]:
    """What the input is: kind huggingface, gguf, onnx, weights-file, gguf-folder, tflite, folder or file, with what
    was seen (weights: safetensors, pytorch or none; the ONNX and GGUF files)."""
    if path.is_file():
        kind = MODEL_SUFFIXES.get(path.suffix.lower(), "file")
        if kind in ("pytorch", "safetensors"):
            return {"kind": "weights-file", "weights": kind}
        return {"kind": kind}
    top = sorted(p for p in path.iterdir() if _visible(p.name))
    files = [p for p in top if p.is_file()]
    # The weights files convert_hf_to_gguf.py reads (model*.safetensors, else pytorch_model*.bin), the names the
    # warning of 1.x looks for: a consolidated.safetensors beside them (Mistral's own format) is a second copy
    safetensors = [p for p in files if p.name.startswith("model") and p.suffix.lower() == ".safetensors"]
    pytorch = [p for p in files if p.name.startswith("pytorch_model") and p.suffix.lower() == ".bin"]
    weights = "safetensors" if safetensors else "pytorch" if pytorch else "none"
    # ONNX files in the folder and one level below, where rknn_module.sh looks for them
    onnx = [p for p in files if p.suffix.lower() == ".onnx"]
    for sub in (p for p in top if p.is_dir()):
        onnx += sorted(p for p in sub.iterdir() if p.is_file() and _visible(p.name) and p.suffix.lower() == ".onnx")
    gguf = [p for p in files if p.suffix.lower() == ".gguf"]
    has_config = (path / "config.json").is_file()
    info: Dict[str, Any] = {"weights": weights, "safetensors": safetensors, "pytorch": pytorch, "onnx": onnx,
                            "gguf": gguf, "config": has_config}
    if has_config and weights != "none":
        info["kind"] = "huggingface"
    elif onnx:
        info["kind"] = "onnx"
    elif gguf:  # GGUF files and no weights to convert (a GGUF repository may have a config.json as well)
        info["kind"] = "gguf-folder"
    elif has_config:
        info["kind"] = "huggingface"   # without weights: the warning of the convert stage says so
    else:
        info["kind"] = "folder"
    return info


def describe(info: Dict[str, Any]) -> str:
    kind = info["kind"]
    if kind == "huggingface":
        weights = {"safetensors": "SafeTensors weights", "pytorch": "PyTorch weights"}.get(info["weights"],
                                                                                           "no weights")
        return f"a Hugging Face model folder with {weights}"
    return {"gguf": "a GGUF file", "onnx": "an ONNX model", "weights-file": "a single weights file",
            "gguf-folder": "a folder of GGUF files", "tflite": "a TensorFlow Lite model",
            "folder": "a folder without config.json", "file": "a file of no model format"}[kind]


# The input formats a module declares for a format (its template variables: hf, onnx, gguf) by the kind found here.
DECLARED_INPUT = {"huggingface": "hf", "weights-file": "hf", "onnx": "onnx", "gguf": "gguf", "gguf-folder": "gguf"}
DECLARED_INPUT_NAMES = {"hf": "a Hugging Face model folder", "onnx": "an ONNX model", "gguf": "a GGUF file"}


def declared_refusal(info: Dict[str, Any], path: Path, fmt: str, accepts: List[str]) -> Optional[str]:
    """Why a format the module declares cannot use this input (None: it can, or its converter decides): the input
    formats it declares (--accepts) against the kind found."""
    found = DECLARED_INPUT.get(info["kind"])
    if found is None or found in accepts:
        return None   # a kind of no declared input format: the converter has the last word
    takes = ", ".join(DECLARED_INPUT_NAMES.get(a, a) for a in accepts)
    return f"The model is {describe(info)} ({path.name}); the format {fmt} of this target takes {takes}."


def refusal(info: Dict[str, Any], path: Path, fmt: str, onnx_next: str,
            accepts: Optional[List[str]] = None) -> Optional[str]:
    """Why the build's format cannot use this input (None: it can, or the format's helper decides)."""
    kind, name = info["kind"], path.name
    if accepts:
        return declared_refusal(info, path, fmt, accepts)
    if fmt == "rknn":
        return None  # rknn_module.sh finds the ONNX file and refuses everything else itself
    if kind == "onnx":
        if fmt == "gguf":
            why = "llama.cpp has no converter from ONNX to GGUF, so no GGUF can be built from it."
            needs = ("A GGUF is built from the model's Hugging Face folder (config.json, the tokenizer files and the "
                     "weights).")
        else:
            why = f"the format {fmt} converts the Hugging Face folder of an LLM, not an ONNX model."
            needs = ""
        return " ".join(part for part in (f"The model is an ONNX model ({name}): {why}", onnx_next, needs) if part)
    if fmt != "gguf":
        return None  # rkllm_module.sh checks for a Hugging Face folder itself
    if kind == "weights-file":
        weights = "a SafeTensors file" if info["weights"] == "safetensors" else "a PyTorch weights file"
        return (f"'{name}' is {weights}, the weights only: the converter reads config.json, the tokenizer files and "
                "every weights file from the model's folder. Give the folder of the model as the input.")
    if kind == "gguf-folder":
        return ("The folder holds GGUF files but no Hugging Face model: give the GGUF file itself as the input (it "
                "needs no conversion; the target stage quantizes it).")
    if kind == "tflite":
        return (f"'{name}' is a TensorFlow Lite model; llama.cpp has no converter from it to GGUF. A GGUF is built "
                "from the model's Hugging Face folder.")
    if kind == "file":
        return (f"'{name}' is no model this stage converts: the input is a Hugging Face model folder (config.json, "
                "tokenizer, SafeTensors or PyTorch weights) or a GGUF file.")
    return None


# --- Integrity ---------------------------------------------------------------------------------------------------

def check_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, ValueError):
        raise Problem(f"{path.name} in the model folder is no valid JSON (a download that broke off?).") from None


def check_safetensors(path: Path) -> int:
    """The header and the data of a SafeTensors file, as the safetensors library checks them: the header fits in
    the file, every tensor's size matches its shape, and the tensors fill the data exactly (no gap, no overlap, no
    missing end). Returns the number of tensors."""
    size = path.stat().st_size
    with open(path, "rb") as f:
        head = f.read(8)
        if len(head) < 8:
            raise Problem(f"{path.name} is incomplete or no SafeTensors file (shorter than its header length).")
        (length,) = struct.unpack("<Q", head)
        if length > SAFETENSORS_MAX_HEADER or 8 + length > size:
            raise Problem(f"{path.name} is incomplete or no SafeTensors file (its header does not fit in the file).")
        raw = f.read(length)
    try:
        header = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        header = None
    if not isinstance(header, dict):
        raise Problem(f"{path.name} has a damaged header (no JSON object).")
    tensors = []
    for name, entry in header.items():
        if name == "__metadata__":
            continue
        offsets = entry.get("data_offsets") if isinstance(entry, dict) else None
        shape = entry.get("shape") if isinstance(entry, dict) else None
        if not (isinstance(offsets, list) and len(offsets) == 2 and all(isinstance(o, int) for o in offsets)
                and isinstance(shape, list) and all(isinstance(d, int) and d >= 0 for d in shape)):
            raise Problem(f"{path.name} has a damaged header (a tensor without valid offsets or shape).")
        begin, end = offsets
        count = 1
        for dim in shape:
            count *= dim
        width = SAFETENSORS_DTYPES.get(entry.get("dtype"))
        if begin < 0 or end < begin or (width is not None and end - begin != count * width):
            raise Problem(f"{path.name} has a damaged header (a tensor's size does not match its shape).")
        tensors.append((begin, end))
    data = size - 8 - length
    position = 0
    for begin, end in sorted(tensors):
        if begin != position:
            raise Problem(f"{path.name} has a damaged header (its tensors overlap or leave gaps).")
        position = end
    if position > data:
        raise Problem(f"{path.name} is incomplete: its tensors need {position} bytes of data, the file has {data} "
                      "(an interrupted download?).")
    if position < data:
        raise Problem(f"{path.name} has {data - position} bytes after its last tensor (a damaged file?).")
    return len(tensors)


def check_pytorch(path: Path) -> None:
    """A PyTorch weights file: a complete zip archive (torch.save since 1.6; its table of contents is at the end, so a
    cut-off download has none) or a pickle (older torch.save)."""
    with open(path, "rb") as f:
        head = f.read(4)
    if head.startswith(b"PK\x03\x04"):
        try:
            with zipfile.ZipFile(path) as archive:
                archive.namelist()
        except (zipfile.BadZipFile, OSError, ValueError):
            raise Problem(f"{path.name} is incomplete: the PyTorch archive has no complete table of contents "
                          "(an interrupted download?).") from None
    elif not head.startswith(b"\x80"):
        raise Problem(f"{path.name} is neither a PyTorch archive nor a pickle (a damaged file?).")


def check_index(folder: Path, name: str) -> None:
    index = check_json(folder / name)
    weight_map = index.get("weight_map") if isinstance(index, dict) else None
    if not isinstance(weight_map, dict):
        raise Problem(f"{name} in the model folder has no weight_map.")
    missing = sorted({str(f) for f in weight_map.values() if not (folder / str(f)).is_file()})
    if missing:
        shown = ", ".join(missing[:3]) + (f" and {len(missing) - 3} more" if len(missing) > 3 else "")
        raise Problem(f"{name} lists weights files that are not in the model folder: {shown} (an incomplete "
                      "download?).")


class _Reader:
    """Bounded little-endian reads of a GGUF header; reading past the end is a Problem, never an exception."""

    def __init__(self, f, size: int, name: str):
        self.f, self.size, self.name = f, size, name

    def take(self, n: int) -> bytes:
        if n < 0 or self.f.tell() + n > self.size:
            raise Problem(f"{self.name} is incomplete: its header ends early (an interrupted copy?).")
        return self.f.read(n)

    def skip(self, n: int) -> None:
        if n < 0 or self.f.tell() + n > self.size:
            raise Problem(f"{self.name} is incomplete: its header ends early (an interrupted copy?).")
        self.f.seek(n, os.SEEK_CUR)

    def unpack(self, fmt: str):
        return struct.unpack(fmt, self.take(struct.calcsize(fmt)))[0]

    def string(self, keep: bool = True) -> Optional[str]:
        length = self.unpack("<Q")
        if not keep:
            self.skip(length)
            return None
        return self.take(length).decode("utf-8", errors="replace")

    def value(self, kind: int, depth: int = 0) -> Any:
        if kind in GGUF_SCALARS:
            return self.unpack(GGUF_SCALARS[kind])
        if kind == GGUF_STRING:
            return self.string()
        if kind == GGUF_ARRAY and depth < 2:
            item, count = self.unpack("<I"), self.unpack("<Q")
            if item in GGUF_SCALARS:
                self.skip(count * struct.calcsize(GGUF_SCALARS[item]))
            elif item == GGUF_STRING:
                for _ in range(count):
                    self.string(keep=False)
            else:
                for _ in range(count):
                    self.value(item, depth + 1)
            return count
        raise Problem(f"{self.name} has a damaged header (an unknown value type {kind}).")


def read_gguf(path: Path) -> Dict[str, Any]:
    """The header of a GGUF file, checked as llama.cpp's loader checks it: magic, version, the key-value pairs, the
    tensor infos with their offsets on the alignment, and every tensor's data inside the file."""
    size, name = path.stat().st_size, path.name
    with open(path, "rb") as f:
        r = _Reader(f, size, name)
        if size < 4 or r.take(4) != GGUF_MAGIC:
            raise Problem(f"{name} is no GGUF file (it does not start with GGUF).")
        version = r.unpack("<I")
        if version not in GGUF_VERSIONS:
            raise Problem(f"{name} has GGUF version {version}; llama.cpp reads the versions 2 and 3.")
        n_tensors, n_kv = r.unpack("<Q"), r.unpack("<Q")
        if n_tensors > size or n_kv > size:
            raise Problem(f"{name} has a damaged header (impossible counts).")
        meta: Dict[str, Any] = {}
        for _ in range(n_kv):
            key = r.string() or ""
            meta[key] = r.value(r.unpack("<I"))
        alignment = meta.get("general.alignment", GGUF_DEFAULT_ALIGNMENT)
        if not isinstance(alignment, int) or alignment <= 0 or alignment & (alignment - 1):
            raise Problem(f"{name} has a damaged header (alignment {alignment}).")
        tensors = []
        for _ in range(n_tensors):
            r.string(keep=False)
            n_dims = r.unpack("<I")
            if n_dims > GGML_MAX_DIMS:
                raise Problem(f"{name} has a damaged header (a tensor with {n_dims} dimensions).")
            dims = [r.unpack("<Q") for _ in range(n_dims)]
            tensors.append((dims, r.unpack("<I"), r.unpack("<Q")))
        data_start = -(-f.tell() // alignment) * alignment
    if not tensors:
        raise Problem(f"{name} holds no tensors.")
    end = data_start
    for dims, kind, offset in tensors:
        if offset % alignment:
            raise Problem(f"{name} has a damaged header (a tensor offset off the alignment).")
        nbytes = 0
        if kind in GGML_TYPES:
            _, block, width = GGML_TYPES[kind]
            count = 1
            for dim in dims:
                count *= dim
            if dims and dims[0] % block:
                raise Problem(f"{name} has a damaged header (a tensor row that does not fill its blocks).")
            nbytes = count // block * width
        end = max(end, data_start + offset + nbytes)
    if end > size:
        raise Problem(f"{name} is incomplete: its tensor data needs {end} bytes, the file has {size} (an interrupted "
                      "copy or conversion?).")
    arch = meta.get("general.architecture")
    if not isinstance(arch, str) or not arch:
        raise Problem(f"{name} names no model architecture (general.architecture), so llama.cpp cannot load it.")
    return {"version": version, "tensors": len(tensors), "architecture": arch, "bytes": size,
            "embedding": f"{arch}.pooling_type" in meta or arch.endswith("bert") or arch == "t5encoder"}


def check_input(path: Path, info: Dict[str, Any]) -> str:
    """The integrity checks of the input; returns what was checked, for the log."""
    kind = info["kind"]
    if kind == "gguf":
        gguf = read_gguf(path)
        return (f"GGUF version {gguf['version']}, {plural(gguf['tensors'], 'tensor')}, "
                f"architecture {gguf['architecture']}")
    if kind == "onnx":
        for onnx in ([path] if path.is_file() else info["onnx"]):
            if onnx.stat().st_size == 0:
                raise Problem(f"{onnx.name} is empty.")
        return "not empty"
    if path.is_file() or kind == "gguf-folder":
        return "nothing"
    # What the converter reads: the SafeTensors weights when there are any (not the PyTorch ones beside them)
    unread = UNREAD_INDEX.get(info["weights"])
    pytorch = [] if info["weights"] == "safetensors" else info["pytorch"]
    checked = []
    for name in JSON_FILES:
        if name != unread and (path / name).is_file():
            check_json(path / name)
            checked.append(name)
    for name in INDEX_FILES:
        if name != unread and (path / name).is_file():
            check_index(path, name)
    for weights in info["safetensors"]:
        check_safetensors(weights)
    for weights in pytorch:
        check_pytorch(weights)
    if info["safetensors"]:
        checked.append(plural(len(info["safetensors"]), "SafeTensors file"))
    if pytorch:
        checked.append(plural(len(pytorch), "PyTorch file"))
    return ", ".join(checked) if checked else "nothing to check"


# --- The stage's files -----------------------------------------------------------------------------------------------

def load(path: Path) -> Dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def save(path: Path, data: Dict[str, Any]) -> None:
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(data) + "\n", encoding="utf-8")
    os.replace(tmp, path)


# The keys of convert_stats.json ("conversion" in build_info.json), in this order.
STATS_KEYS = ("input_format", "weights", "input_bytes", "converted", "output_format", "output_type", "output_bytes",
              "ratio", "seconds", "functional_test", "functional_test_tool")


def write_stats(path: Path, values: Dict[str, Any], fresh: bool = False) -> Dict[str, Any]:
    stats = {} if fresh else load(path)
    stats.update(values)
    stats = {key: stats[key] for key in sorted(stats, key=lambda k: STATS_KEYS.index(k) if k in STATS_KEYS else 99)}
    save(path, stats)
    return stats


def plural(count: int, word: str) -> str:
    return f"{count} {word}" + ("" if count == 1 else "s")


# --- Functional test ---------------------------------------------------------------------------------------------

def find_test_tool(tools: Path) -> Optional[Path]:
    """The image's program for the functional test in `tools` (TEST_TOOLS, the first that is there), or None."""
    return next((tools / n for n in TEST_TOOLS if (tools / n).is_file() and os.access(tools / n, os.X_OK)), None)


def functional_test(gguf: Path, tools: Path, seconds: int,
                    what: str = "the GGUF the converter wrote") -> Tuple[str, Optional[str]]:
    """A short run of the GGUF: (passed | timed out | stopped | skipped, the tool). A run that ends with an error is a
    Problem: `what` does not work."""
    result, tool, _note = run_test(gguf, tools, seconds, what)
    return result, tool


def repeats(text: str, times: int = REPEAT_TIMES, least: int = REPEAT_LEAST) -> bool:
    """The end of `text` is one piece repeated `times` times in a row, at least `least` characters in all, and the
    piece is more than white space: the model is in a loop."""
    tail = text[-REPEAT_WINDOW:]
    for size in range(1, len(tail) // times + 1):
        piece = tail[-size:]
        if piece.strip() and size * times >= least and tail.endswith(piece * times):
            return True
    return False


class WatchedRun:
    """What watched_run saw: the exit code, the last lines of stderr, and why it ended early ("idle", "repeating")."""

    def __init__(self, returncode: int, stderr: str, ended: str = ""):
        self.returncode, self.stderr, self.ended = returncode, stderr, ended


def watched_run(args: List[str], seconds: int) -> WatchedRun:
    """Runs the functional test without a hard time limit (DESIGN round 25 Q8): it is stopped when it prints
    nothing for `seconds` (FUNCTIONAL_TEST_SECONDS, the idle limit) or when the model repeats itself; past `seconds`
    while it still prints, it goes on (one note in the log). The token count (-n) ends it by itself."""
    import threading
    proc = subprocess.Popen(args, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    last = [time.monotonic()]
    out: List[str] = []
    err: List[str] = []

    def pump(stream, into) -> None:
        for chunk in iter(lambda: stream.read1(4096) if hasattr(stream, "read1") else stream.read(4096), b""):
            last[0] = time.monotonic()
            into.append(chunk.decode("utf-8", "replace"))
            if len(into) > 256:
                into[:] = ["".join(into)[-REPEAT_WINDOW * 4:]]

    readers = [threading.Thread(target=pump, args=(proc.stdout, out), daemon=True),
               threading.Thread(target=pump, args=(proc.stderr, err), daemon=True)]
    for reader in readers:
        reader.start()
    started, noted, ended = time.monotonic(), False, ""
    while proc.poll() is None:
        time.sleep(WATCH_EVERY)
        now = time.monotonic()
        if now - last[0] >= seconds:
            ended = "idle"
        elif repeats("".join(out)):
            ended = "repeating"
        elif not noted and now - started >= seconds:
            noted = True
            log(f"Functional test: still running after {seconds} s and still printing; it goes on "
                f"(FUNCTIONAL_TEST_SECONDS is the time it may print nothing).")
        if ended:
            proc.kill()
            break
    proc.wait()
    for reader in readers:
        reader.join(timeout=5)
    return WatchedRun(proc.returncode, "".join(err)[-8000:], ended)


def run_test(gguf: Path, tools: Path, seconds: int, what: str) -> Tuple[str, Optional[str], str]:
    """functional_test with its note: (result, the tool, what the result rests on in a few words, for the package's
    manifest). The one functional test of the framework's stages: the convert stage's of what the converter wrote,
    and the target stage's of the quantized model before it is packaged (cmd_test)."""
    tool = find_test_tool(tools)
    if tool is None:
        log("Functional test skipped: this image has neither llama-completion nor llama-cli to run the model.")
        return "skipped", None, "the image has no llama-completion or llama-cli for this machine"
    try:
        shown = subprocess.run([str(tool), "--help"], check=False, stdin=subprocess.DEVNULL, capture_output=True,
                               text=True, errors="replace", timeout=60)
        options = shown.stdout + shown.stderr
    except (OSError, subprocess.TimeoutExpired):
        log(f"Functional test skipped: {tool.name} --help did not answer.")
        return "skipped", tool.name, f"{tool.name} --help did not answer"
    # One prompt, no conversation: plain completion (-no-cnv), or a single turn of the chat program
    mode = next((option for option in ("-no-cnv", "--single-turn") if option in options), None)
    if mode is None:
        log(f"Functional test skipped: this {tool.name} has no option for a run without a conversation.")
        return "skipped", tool.name, f"this {tool.name} has no option for a run without a conversation"
    args = [str(tool), "-m", str(gguf), "-p", "Hello", "-n", str(TEST_TOKENS), "-c", "256", mode]
    for option, value in (("--offline", None), ("--no-warmup", None), ("--temp", "0"), ("--simple-io", None)):
        if option in options:
            args += [option] + ([value] if value else [])
    started = time.monotonic()
    try:
        run = watched_run(args, seconds)
    except OSError as e:
        log(f"Functional test skipped: {tool.name} could not be started ({e.strerror or e}).")
        return "skipped", tool.name, f"{tool.name} could not be started"
    if run.ended == "idle":
        log(f"Functional test: {tool.name} printed nothing for {seconds} s on this build host (a large model?); "
            "not counted as a failure.")
        return "timed out", tool.name, f"after {seconds} s without output ({tool.name} on the build machine)"
    if run.ended == "repeating":
        log(f"Functional test: the model repeated itself and {tool.name} was stopped (a loop in the text, not a "
            "failure of the GGUF); not counted as a failure.")
        return "stopped", tool.name, f"the model repeated itself ({tool.name} on the build machine)"
    took = int(time.monotonic() - started)
    if run.returncode == 0:
        log(f"Functional test passed: {tool.name} loaded {gguf.name} and generated {TEST_TOKENS} tokens ({took} s).")
        return "passed", tool.name, f"{tool.name}, {TEST_TOKENS} tokens on the build machine"
    if -run.returncode in STOP_SIGNALS:
        # Stopped from outside: the kernel's out-of-memory killer sends SIGKILL, a stop SIGTERM
        log(f"Functional test: {tool.name} was stopped by signal {-run.returncode} (not enough memory?); not counted "
            "as a failure.")
        return "stopped", tool.name, (f"by signal {-run.returncode} ({tool.name} on the build machine, not enough "
                                      "memory?)")
    if -run.returncode == SIGILL:
        log(f"Functional test skipped: {tool.name} uses instructions this build host's CPU does not have "
            f"(signal {SIGILL}).")
        return "skipped", tool.name, f"{tool.name} uses instructions this build machine's CPU does not have " \
                                     f"(signal {SIGILL})"
    if run.returncode in (126, 127):
        # The tool itself did not start (a library of the image missing, no permission): nothing said about the GGUF
        log(f"Functional test skipped: {tool.name} does not start in this image (exit {run.returncode}).")
        return "skipped", tool.name, f"{tool.name} does not start in this image (exit {run.returncode})"
    tail = [line for line in (run.stderr or "").splitlines() if line.strip()][-6:]
    # Any other signal is a crash on this GGUF (GGML_ASSERT aborts, a segmentation fault): it does not work either
    how = (f"crashed running {gguf.name} (signal {-run.returncode})" if run.returncode < 0
           else f"could not run {gguf.name} (exit {run.returncode})")
    raise Problem(f"The functional test failed: {tool.name} {how}, so {what} does not work."
                  + ("" if not tail else " Its last lines:\n  " + "\n  ".join(tail)))


def summary_line(result: str, note: str) -> str:
    """The functional test in one line for the package's manifest and model card ("passed (llama-completion, 8 tokens
    on the build machine)"); a timeout and a stop from outside say they are no failure."""
    if result == "passed":
        return f"passed ({note})"
    if result in ("timed out", "stopped"):
        return f"{result} {note}; not a failure"
    return f"{result}: {note}"


# --- The large models: a GGUF's own type, a given importance matrix, the tokenizer and chat-template check -------

# llama.cpp's file types (general.file_type, llama_ftype in include/llama.h at the pin); the orchestrator has the same
# map (orchestrator/Core/build_resources.py FILE_TYPES), and tests/test_large_models.py keeps the two equal.
FILE_TYPES = {0: "F32", 1: "F16", 2: "Q4_0", 3: "Q4_1", 7: "Q8_0", 8: "Q5_0", 9: "Q5_1", 10: "Q2_K", 11: "Q3_K_S",
              12: "Q3_K_M", 13: "Q3_K_L", 14: "Q4_K_S", 15: "Q4_K_M", 16: "Q5_K_S", 17: "Q5_K_M", 18: "Q6_K",
              19: "IQ2_XXS", 20: "IQ2_XS", 21: "Q2_K_S", 22: "IQ3_XS", 23: "IQ3_XXS", 24: "IQ1_S", 25: "IQ4_NL",
              26: "IQ3_S", 27: "IQ3_M", 28: "IQ2_S", 29: "IQ2_M", 30: "IQ4_XS", 31: "IQ1_M", 32: "BF16",
              36: "TQ1_0", 37: "TQ2_0", 38: "MXFP4_MOE"}
# A given importance matrix must name at least this share of the model's weight matrices
IMATRIX_COVERAGE = 0.5
# The fixed text of the tokenizer check: English, German, code, digits, white space and emoji
TOKENIZER_TEXT = ("The quick brown fox jumps over the lazy dog. Grüße aus München: Äpfel, Öl und Übermut kosten "
                  "12,50 €.\ndef add(a, b):\n    return a + b  # 1234567890\n\t  spaces  and\ttabs\n"
                  "Emoji: \U0001F642 \U0001F680, CJK: 你好.")
# The fixed conversation the chat template renders
CHAT_MESSAGES = [{"role": "system", "content": "You are a helpful assistant."},
                 {"role": "user", "content": "Hello, who are you?"},
                 {"role": "assistant", "content": "I am a language model."},
                 {"role": "user", "content": "Wie spät ist es?"}]
# llama.cpp's token types (tokenizer.ggml.token_type): control and user-defined tokens are read as one token
TOKEN_CONTROL, TOKEN_USER_DEFINED = 3, 4
_VERBOSE_TOKEN = None   # compiled on first use (re is imported there)


def read_gguf_meta(path: Path, arrays: Tuple[str, ...] = ()) -> Tuple[Dict[str, Any], List[Tuple[str, List[int]]]]:
    """(the key-value pairs, the tensors as (name, dims)) of a GGUF's header. Arrays are kept only for the keys in
    `arrays` (their values), every other array by its length; read_gguf checks the file itself."""
    size, name = path.stat().st_size, path.name
    with open(path, "rb") as f:
        r = _Reader(f, size, name)
        if size < 4 or r.take(4) != GGUF_MAGIC:
            raise Problem(f"{name} is no GGUF file (it does not start with GGUF).")
        version = r.unpack("<I")
        if version not in GGUF_VERSIONS:
            raise Problem(f"{name} has GGUF version {version}; llama.cpp reads the versions 2 and 3.")
        n_tensors, n_kv = r.unpack("<Q"), r.unpack("<Q")
        if n_tensors > size or n_kv > size:
            raise Problem(f"{name} has a damaged header (impossible counts).")
        meta: Dict[str, Any] = {}
        for _ in range(n_kv):
            key = r.string() or ""
            kind = r.unpack("<I")
            if kind == GGUF_ARRAY and key in arrays:
                item, count = r.unpack("<I"), r.unpack("<Q")
                if count > size:
                    raise Problem(f"{name} has a damaged header (an array larger than the file).")
                if item == GGUF_STRING:
                    meta[key] = [r.string() or "" for _ in range(count)]
                elif item in GGUF_SCALARS:
                    meta[key] = [r.unpack(GGUF_SCALARS[item]) for _ in range(count)]
                else:
                    raise Problem(f"{name} has a damaged header (the array {key} holds arrays).")
            else:
                meta[key] = r.value(kind)
        tensors = []
        for _ in range(n_tensors):
            tname = r.string() or ""
            n_dims = r.unpack("<I")
            if n_dims > GGML_MAX_DIMS:
                raise Problem(f"{name} has a damaged header (a tensor with {n_dims} dimensions).")
            dims = [r.unpack("<Q") for _ in range(n_dims)]
            r.unpack("<I")
            r.unpack("<Q")
            tensors.append((tname, dims))
    return meta, tensors


def gguf_type(path: Path) -> str:
    """The quantization type of a GGUF model file (general.file_type) after the file's own check; "unknown" when the
    header names none (it is then quantized as asked, never passed through)."""
    read_gguf(path)
    meta, _ = read_gguf_meta(path)
    value = meta.get("general.file_type")
    if isinstance(value, bool) or not isinstance(value, int) or (value & 0x3FF) not in FILE_TYPES:
        return "unknown"
    return FILE_TYPES[value & 0x3FF]


def _weight_matrices(tensors: List[Tuple[str, List[int]]]) -> List[str]:
    """The model's weight matrices an importance matrix covers: two or more dimensions, ending in .weight, without the
    token embeddings (llama-imatrix collects the inputs of matrix multiplications)."""
    return [n for n, dims in tensors if n.endswith(".weight") and len(dims) >= 2 and not n.startswith("token_embd")]


def imatrix_names(path: Path) -> List[str]:
    """The tensor names a given importance matrix holds: the GGUF format's NAME.in_sum2 tensors, else the .dat
    format's entry names."""
    with open(path, "rb") as f:
        magic = f.read(4)
    if magic == GGUF_MAGIC:
        _meta, tensors = read_gguf_meta(path)
        return sorted({n[:-len(".in_sum2")] for n, _ in tensors if n.endswith(".in_sum2")})
    names = []
    size = path.stat().st_size
    with open(path, "rb") as f:
        r = _Reader(f, size, path.name)
        count = r.unpack("<i")
        if not 0 < count <= 100_000:
            raise Problem(f"{path.name} is not an importance matrix.")
        for _ in range(count):
            length = r.unpack("<i")
            if not 0 < length <= 512:
                raise Problem(f"{path.name} is not an importance matrix (a damaged entry).")
            names.append(r.take(length).decode("utf-8", "replace"))
            r.unpack("<i")
            values = r.unpack("<i")
            r.skip(4 * max(0, values))
    return names


def imatrix_coverage(matrix: Path, model: Path) -> Tuple[int, int]:
    """(weight matrices of `model` the importance matrix names, all of them); Problem below IMATRIX_COVERAGE."""
    wanted = _weight_matrices(read_gguf_meta(model)[1])
    have = set(imatrix_names(matrix))
    found = sum(1 for n in wanted if n in have)
    if not wanted:
        raise Problem(f"{model.name} has no weight matrices to compare the importance matrix with.")
    if found < IMATRIX_COVERAGE * len(wanted):
        raise Problem(f"The importance matrix {matrix.name} names {found} of the {len(wanted)} weight matrices of "
                      f"{model.name}: it belongs to another model (or another architecture). Use the matrix made for "
                      "this model, or let the build compute one.")
    return found, len(wanted)


def _source_template(folder: Path) -> Optional[str]:
    """The chat template of a Hugging Face folder: chat_template.jinja, chat_template.json, or tokenizer_config.json's
    chat_template (a string, or a list of named templates: "default", else the first)."""
    jinja = folder / "chat_template.jinja"
    if jinja.is_file():
        return jinja.read_text(encoding="utf-8", errors="replace")
    for name in ("chat_template.json", "tokenizer_config.json"):
        path = folder / name
        if not path.is_file():
            continue
        try:
            data = json.loads(path.read_text(encoding="utf-8", errors="replace"))
        except ValueError:
            continue
        value = data.get("chat_template") if isinstance(data, dict) else None
        if isinstance(value, list):
            named = {str(t.get("name")): t.get("template") for t in value if isinstance(t, dict)}
            value = named.get("default") or next(iter(named.values()), None)
        if isinstance(value, str) and value.strip():
            return value
    return None


def _ids_of(value: Any) -> List[int]:
    if isinstance(value, bool):
        return []
    if isinstance(value, int):
        return [value]
    if isinstance(value, list):
        return [v for v in value if isinstance(v, int) and not isinstance(v, bool)]
    return []


def render_template(template: str, bos: str, eos: str) -> Tuple[Optional[str], str]:
    """(the rendered fixed conversation, why not) in a sandboxed Jinja environment like the one transformers renders
    chat templates in; a template that refuses a system message is tried without it."""
    try:
        import jinja2
        from jinja2.sandbox import ImmutableSandboxedEnvironment
    except ImportError:
        return None, "the image has no Jinja library to render the chat template"

    def raise_exception(message):
        raise jinja2.exceptions.TemplateError(message)

    def strftime_now(fmt):
        return time.strftime(fmt, time.gmtime(0))

    env = ImmutableSandboxedEnvironment(trim_blocks=True, lstrip_blocks=True, extensions=["jinja2.ext.loopcontrols"])
    env.filters["tojson"] = lambda value, **kw: json.dumps(value, ensure_ascii=False, **kw)
    env.globals.update(raise_exception=raise_exception, strftime_now=strftime_now)
    try:
        compiled = env.from_string(template)
    except Exception as e:  # noqa: BLE001 - the template's own error, said in the report
        return None, f"the chat template does not compile ({type(e).__name__}: {str(e)[:160]})"
    why = ""
    for messages in (CHAT_MESSAGES, CHAT_MESSAGES[1:]):
        try:
            return compiled.render(messages=messages, add_generation_prompt=True, bos_token=bos, eos_token=eos,
                                   tools=None, documents=None), ""
        except Exception as e:  # noqa: BLE001
            why = f"the chat template does not render the fixed conversation ({type(e).__name__}: {str(e)[:160]})"
    return None, why


def llama_tokens(gguf: Path, tools: Path, text: str, seconds: int) -> Tuple[Optional[List[int]], str]:
    """(the token ids llama.cpp's tokenizer gives `text`, why not): llama-completion with --verbose-prompt and no
    tokens to generate; special tokens in the text are read as such (llama-completion parses them in a prompt)."""
    global _VERBOSE_TOKEN
    import re
    tool = find_test_tool(tools)
    if tool is None or tool.name != "llama-completion":
        return None, "the image has no llama-completion to tokenize with"
    if _VERBOSE_TOKEN is None:
        _VERBOSE_TOKEN = re.compile(r"^(?:[0-9.]+ [A-Z] )?\s*(\d+) -> '", re.M)
    args = [str(tool), "-m", str(gguf), "-p", text, "-n", "0", "--verbose-prompt", "-no-cnv", "--no-warmup",
            "-c", "4096", "--simple-io", "--offline"]
    try:
        run = subprocess.run(args, stdin=subprocess.DEVNULL, capture_output=True, timeout=max(30, seconds))
    except (OSError, subprocess.TimeoutExpired) as e:
        return None, f"llama-completion did not tokenize the text ({type(e).__name__})"
    out = (run.stdout + run.stderr).decode("utf-8", "replace")
    marker = out.find("number of tokens in prompt =")
    if run.returncode != 0 or marker < 0:
        return None, f"llama-completion could not tokenize the text (exit {run.returncode})"
    counted = re.match(r"number of tokens in prompt = (\d+)", out[marker:])
    if counted is None:
        return None, "llama-completion printed no token count"
    count = int(counted.group(1))
    ids = [int(m.group(1)) for m in _VERBOSE_TOKEN.finditer(out[marker:])][:count]
    if len(ids) != count:
        return None, "llama-completion's list of prompt tokens could not be read"
    return ids, ""


def source_tokens(folder: Path, text: str) -> Tuple[Optional[List[int]], str]:
    """(the token ids of the source's own tokenizer for `text`, why not): tokenizer.json through the tokenizers
    library, without special tokens of its own (added tokens in the text are read as such)."""
    path = folder / "tokenizer.json"
    if not path.is_file():
        return None, "the source has no tokenizer.json to compare with"
    try:
        from tokenizers import Tokenizer
    except ImportError:
        return None, "the image has no tokenizers library to read the source's tokenizer"
    try:
        return list(Tokenizer.from_file(str(path)).encode(text, add_special_tokens=False).ids), ""
    except Exception as e:  # noqa: BLE001 - the source's tokenizer itself
        return None, f"the source's tokenizer.json could not be read ({type(e).__name__})"


def tokenizer_check(gguf: Path, source: Path, tools: Path, seconds: int) -> Dict[str, Any]:
    """The tokenizer and chat-template check of a built GGUF against its source (a Hugging Face folder or the input
    GGUF): {status: pass | warn, checks: [...], warnings: [...], skipped: [...]}. Never raises for a difference."""
    report: Dict[str, Any] = {"checks": [], "warnings": [], "skipped": []}
    meta, tensors = read_gguf_meta(gguf, ("tokenizer.ggml.tokens", "tokenizer.ggml.token_type"))
    tokens = meta.get("tokenizer.ggml.tokens") or []
    types = meta.get("tokenizer.ggml.token_type") or []
    model = meta.get("tokenizer.ggml.model")
    if not tokens or not model:
        report["warnings"].append("The GGUF holds no tokenizer (tokenizer.ggml.model and tokens).")
        report["status"] = "warn"
        return report
    report["vocabulary"] = len(tokens)
    report["tokenizer_model"] = str(model)
    report["checks"].append(f"vocabulary: {len(tokens)} tokens ({model})")
    embd = next((dims for n, dims in tensors if n == "token_embd.weight"), None)
    if embd and len(embd) >= 2 and embd[1] != len(tokens):
        report["warnings"].append(f"The GGUF has {len(tokens)} tokens but its embeddings have {embd[1]} rows.")
    bos, eos = meta.get("tokenizer.ggml.bos_token_id"), meta.get("tokenizer.ggml.eos_token_id")
    for word, value in (("BOS", bos), ("EOS", eos)):
        if isinstance(value, int) and not 0 <= value < len(tokens):
            report["warnings"].append(f"The {word} id {value} lies outside the vocabulary.")
    template = meta.get("tokenizer.chat_template")
    template = template if isinstance(template, str) and template.strip() else None

    if source.is_file():   # a GGUF input: its own header is the source
        smeta, _ = read_gguf_meta(source, ("tokenizer.ggml.tokens",))
        if (smeta.get("tokenizer.ggml.tokens") or []) != tokens:
            report["warnings"].append("The vocabulary differs from the input GGUF's.")
        else:
            report["checks"].append("vocabulary: the input GGUF's")
        for key, word in (("tokenizer.ggml.bos_token_id", "BOS"), ("tokenizer.ggml.eos_token_id", "EOS")):
            if smeta.get(key) != meta.get(key):
                report["warnings"].append(f"The {word} id differs from the input GGUF's.")
        stemplate = smeta.get("tokenizer.chat_template")
        stemplate = stemplate if isinstance(stemplate, str) and stemplate.strip() else None
    else:
        config: Dict[str, Any] = {}
        for name in ("config.json", "generation_config.json"):
            try:
                data = json.loads((source / name).read_text(encoding="utf-8", errors="replace"))
                if isinstance(data, dict):
                    config.setdefault("eos", []).extend(_ids_of(data.get("eos_token_id")))
                    config.setdefault("bos", []).extend(_ids_of(data.get("bos_token_id")))
            except (OSError, ValueError):
                continue
        if isinstance(eos, int) and config.get("eos") and eos not in config["eos"]:
            report["warnings"].append(f"The EOS id {eos} is none of the source's ({', '.join(map(str, sorted(set(config['eos']))))}): "
                                      "generation may not stop.")
        elif config.get("eos"):
            report["checks"].append("EOS: the source's")
        stemplate = _source_template(source)

    if stemplate is None and template is None:
        report["skipped"].append("chat template: neither the source nor the GGUF has one (a base model?)")
    elif template is None:
        report["warnings"].append("The source has a chat template, the GGUF none: chats will use a built-in fallback.")
    elif stemplate is None:
        report["checks"].append("chat template: in the GGUF (the source names none to compare with)")
    elif stemplate.strip() != template.strip():
        report["warnings"].append("The GGUF's chat template differs from the source's.")
    else:
        report["checks"].append("chat template: the source's")
    report["chat_template"] = "present" if template else "missing"

    rendered = None
    if template is not None:
        word = lambda i: tokens[i] if isinstance(i, int) and 0 <= i < len(tokens) else ""  # noqa: E731
        rendered, why = render_template(template, word(bos), word(eos))
        if rendered is None:
            (report["skipped"] if why.startswith("the image") else report["warnings"]).append(
                why[0].upper() + why[1:] + ".")
        else:
            report["checks"].append("chat template: renders the fixed conversation")
    text = TOKENIZER_TEXT + ("\n" + rendered if rendered else "")
    ids, why = llama_tokens(gguf, tools, text, seconds)
    if ids is None:
        report["skipped"].append(why)
    else:
        if meta.get("tokenizer.ggml.add_bos_token") and isinstance(bos, int) and ids[:1] == [bos]:
            ids = ids[1:]
        report["tokens"] = len(ids)
        if rendered:
            special = {t: i for i, t in enumerate(tokens) if i < len(types) and types[i] in
                       (TOKEN_CONTROL, TOKEN_USER_DEFINED) and len(t) > 1}
            for piece, index in sorted(special.items()):
                wanted = rendered.count(piece)
                if wanted and ids.count(index) < wanted:
                    report["warnings"].append(f"llama.cpp does not read {piece} of the chat template as one token.")
        if not source.is_file():
            theirs, why = source_tokens(source, text)
            if theirs is None:
                report["skipped"].append(why)
            elif theirs == ids:
                report["checks"].append(f"tokens: the source tokenizer's ({len(ids)} tokens of the fixed text)")
            else:
                at = next((i for i, (a, b) in enumerate(zip(ids, theirs)) if a != b), min(len(ids), len(theirs)))
                ours = [tokens[i] if 0 <= i < len(tokens) else str(i) for i in ids[at:at + 3]]
                report["warnings"].append(f"llama.cpp tokenizes the fixed text differently from the source's "
                                          f"tokenizer from token {at} on ({len(ids)} against {len(theirs)} tokens; "
                                          f"llama.cpp: {ours!r}).")
    report["status"] = "warn" if report["warnings"] else "pass"
    return report


def tokenizer_lines(report: Dict[str, Any]) -> List[str]:
    """The check in the build's log: the verdict, then what passed, what differs and what could not be checked."""
    head = ("Tokenizer and chat template: passed" if report.get("status") == "pass"
            else f"Tokenizer and chat template: {len(report.get('warnings') or [])} warning(s)")
    return ([head] + [f"  checked {c}" for c in report.get("checks") or []]
            + [f"  WARNING: {w}" for w in report.get("warnings") or []]
            + [f"  not checked: {s}" for s in report.get("skipped") or []])


# --- Commands ----------------------------------------------------------------------------------------------------

def cmd_input(args) -> None:
    path = Path(args.path)
    if not path.exists():
        raise Problem("The model input does not exist in the container.")
    info = detect(path)
    accepts = [a for a in (args.accepts or "").split(",") if a]
    reason = refusal(info, path, args.format, args.onnx_next, accepts)
    if reason:
        raise Problem(reason)
    checked = check_input(path, info)
    size = input_bytes(path, info)
    log(f"Input: {describe(info)}, {size_text(size)}; checked: {checked}.")
    kind = info["kind"]
    stats = {"input_format": kind, "input_bytes": size, "converted": kind != "gguf"}
    if kind == "huggingface":
        stats["weights"] = info["weights"]
    write_stats(Path(args.stats), stats, fresh=True)
    if kind == "gguf" and args.format == "gguf":
        log("Nothing to convert: the input is a GGUF file already (quantized or measured as it is).")


def cmd_begin(args) -> None:
    path, state_file = Path(args.file), Path(args.state)
    if not path.parent.is_dir():
        raise Problem(f"The folder for {path.name} does not exist.")
    if path.is_dir():
        raise Problem(f"{path.name} is a folder; the converter writes a file there.")
    backup = path.with_name(path.name + BACKUP_SUFFIX)
    state = load(state_file)
    entry = {"path": str(path), "backup": None}
    if any(e.get("path") == str(path) for e in state.get("files", [])):
        if path.exists():
            path.unlink()  # written earlier in this run and not kept yet: its first entry knows the backup
        return
    if path.exists():
        scratch = Path(args.scratch).resolve() if args.scratch else None
        if scratch is not None and path.resolve().parent == scratch and path.name.startswith("tmp-"):
            path.unlink()  # an intermediate of an earlier run of this stage, in the work folder
        else:
            if os.path.lexists(backup):
                raise Problem(f"{backup.name} is in the way: move it away and start again (this stage keeps the "
                              f"file it replaces there until the new {path.name} passed its checks).")
            # Noted before the move: a run killed in between leaves the earlier file where it was, and restore
            # leaves it there (its backup does not exist)
            entry["backup"] = str(backup)
            state.setdefault("files", []).append(entry)
            save(state_file, state)
            os.rename(path, backup)
            log(f"Kept the earlier {path.name} as {backup.name} until the new one passed its checks.")
            return
    state.setdefault("files", []).append(entry)
    save(state_file, state)


def _stamp(path: Path) -> List[int]:
    info = path.stat()
    return [info.st_size, info.st_mtime_ns]


def cmd_watch(args) -> None:
    folder, state_file = Path(args.dir), Path(args.state)
    state = load(state_file)
    files = sorted(p for p in folder.iterdir() if p.is_file()) if folder.is_dir() else []
    state["watch"] = {"dir": str(folder), "before": sorted(p.name for p in folder.iterdir()) if folder.is_dir()
                      else [], "stamps": {p.name: _stamp(p) for p in files}}
    save(state_file, state)


def written_since_watch(watch: Dict[str, Any]) -> List[Path]:
    """The files of the watched folder a format helper wrote: new ones, and earlier ones it wrote over (a second
    build into the same output folder writes the same file name again)."""
    folder = Path(watch.get("dir", ""))
    if not watch or not folder.is_dir():
        return []
    before, stamps = set(watch.get("before", [])), watch.get("stamps") or {}
    return sorted(p for p in folder.iterdir() if p.is_file()
                  and (p.name not in before or (p.name in stamps and _stamp(p) != stamps[p.name])))


def cmd_output(args) -> None:
    stats_file = Path(args.stats)
    if args.watched:
        new = written_since_watch(load(Path(args.state)).get("watch") or {})
        if not new:
            raise Problem(f"The {args.format} converter finished but wrote no file.")
        path = max(new, key=lambda p: p.stat().st_size)
    else:
        path = Path(args.file)
    if not path.is_file() or path.stat().st_size == 0:
        raise Problem(f"The converter finished but {path.name} is missing or empty.")
    kind = args.type or (path.stem.rsplit("-", 1)[-1] if "-" in path.stem else "")
    stats = load(stats_file)
    values: Dict[str, Any] = {"converted": True, "output_format": args.format, "output_type": kind or None,
                              "output_bytes": path.stat().st_size, "seconds": args.seconds}
    gguf = None
    if args.format == "gguf":
        gguf = read_gguf(path)
        log(f"Output: {path.name}, GGUF version {gguf['version']}, {plural(gguf['tensors'], 'tensor')}, "
            f"architecture {gguf['architecture']}, {size_text(gguf['bytes'])}; its tensor data lies inside the file.")
    if args.test_skip:
        log(f"Functional test skipped: {args.test_skip}.")
        result, tool = "skipped", None
    elif gguf is not None and gguf["embedding"]:
        log("Functional test skipped: an embedding model does not generate text; its header was checked.")
        result, tool = "skipped", None
    elif gguf is not None and args.tools:
        result, tool = functional_test(path, Path(args.tools), args.test_seconds)
    else:
        result, tool = "skipped", None
    values["functional_test"] = result
    if tool:
        values["functional_test_tool"] = tool
    inputs = stats.get("input_bytes")
    values["ratio"] = round(inputs / values["output_bytes"], 2) if isinstance(inputs, int) and inputs else None
    stats = write_stats(stats_file, values)
    shown_type = f" {kind}" if kind else ""
    weights = f", {stats['weights']}" if stats.get("weights") else ""
    ratio = "-" if values["ratio"] is None else values["ratio"]
    log(f"Statistics: input {size_text(inputs)} ({stats.get('input_format', '?')}{weights}), output "
        f"{size_text(values['output_bytes'])} ({args.format}{shown_type}), ratio {ratio} (input / output), "
        f"conversion {args.seconds} s, functional test {result}.")


def cmd_test(args) -> None:
    """The functional test of a GGUF a later stage made: the target stage's quantized model before it is packaged
    (target_module.sh functional_test), the same test as after the converter (an embedding model is not run). Writes
    three lines to --result: the result, the tool (empty when none ran) and the manifest's line (summary_line)."""
    global STAGE
    STAGE = args.stage
    path = Path(args.file)
    if not path.is_file() or path.stat().st_size == 0:
        raise Problem(f"{path.name} is missing or empty.")
    # Without a program to run it the model is not read (as before the target stage used this test)
    if find_test_tool(Path(args.tools)) is not None and read_gguf(path)["embedding"]:
        log("Functional test skipped: an embedding model does not generate text; its header was checked.")
        result, tool, note = "skipped", None, "an embedding model does not generate text"
    else:
        result, tool, note = run_test(path, Path(args.tools), args.test_seconds, args.what)
    Path(args.result).write_text(f"{result}\n{tool or ''}\n{summary_line(result, note)}\n", encoding="utf-8")


def cmd_restore(args) -> None:
    state_file = Path(args.state)
    if not state_file.is_file():
        return
    state = load(state_file)
    if args.stopped:
        log("An earlier run of this stage did not finish: removing what it wrote.")
    for entry in reversed(state.get("files", [])):
        path = Path(entry["path"])
        backup = entry.get("backup")
        if backup and not os.path.lexists(backup):
            # The earlier file is no longer kept beside it: put back by hand after a killed run (or the run had
            # already kept its result). What is at FILE now is no unfinished file of this stage, so it stays.
            if os.path.lexists(path):
                log(f"Left {path.name} as it is: {Path(backup).name} is no longer there (put back by hand?).")
            continue
        if os.path.lexists(path):
            path.unlink()
            log(f"Removed the unfinished {path.name}.")
        if backup:
            os.replace(backup, path)
            log(f"Put back the earlier {path.name}.")
    # What a format helper wrote into its folder: only in the run that failed (after a stopped run the person may
    # have put files there since)
    if args.failed:
        for path in written_since_watch(state.get("watch") or {}):
            path.unlink()
            log(f"Removed the unfinished {path.name}.")
    state_file.unlink()


def cmd_keep(args) -> None:
    state_file = Path(args.state)
    if not state_file.is_file():
        return
    for entry in load(state_file).get("files", []):
        backup = entry.get("backup")
        if backup and os.path.lexists(backup):
            os.unlink(backup)
            log(f"Replaced the earlier {Path(entry['path']).name}.")
    state_file.unlink()


def cmd_gguf_type(args) -> None:
    """Prints the quantization type of a GGUF model file (its own check first): what the convert stage passes
    through or quantizes again."""
    print(gguf_type(Path(args.file)))


def cmd_imatrix(args) -> None:
    """A given importance matrix against the model it quantizes (IMATRIX_COVERAGE of its weight matrices)."""
    found, total = imatrix_coverage(Path(args.file), Path(args.model))
    log(f"Importance matrix {Path(args.file).name}: it names {found} of the {total} weight matrices of the model.")


def cmd_tokenizer(args) -> None:
    """The tokenizer and chat-template check of a built GGUF (tokenizer_check), written to --report as JSON and
    shown in the log; a difference is a warning, never a failure."""
    global STAGE
    STAGE = args.stage
    report = tokenizer_check(Path(args.file), Path(args.source), Path(args.tools), args.seconds)
    Path(args.report).write_bytes((json.dumps(report, ensure_ascii=False, indent=1) + "\n").encode("utf-8"))
    for line in tokenizer_lines(report):
        log(line)


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="model_check.py", description="The checks of the convert stage.")
    sub = p.add_subparsers(dest="command", required=True)
    s = sub.add_parser("input")
    s.add_argument("path")
    s.add_argument("--format", required=True)
    s.add_argument("--stats", required=True)
    s.add_argument("--onnx-next", default="")
    s.add_argument("--accepts", default="", help="the input formats a declared format takes (hf,onnx,gguf)")
    s = sub.add_parser("begin")
    s.add_argument("file")
    s.add_argument("--state", required=True)
    s.add_argument("--scratch", default="")
    s = sub.add_parser("watch")
    s.add_argument("dir")
    s.add_argument("--state", required=True)
    s = sub.add_parser("output")
    s.add_argument("file", nargs="?", default="")
    s.add_argument("--watched", action="store_true")
    s.add_argument("--stats", required=True)
    s.add_argument("--state", default="")
    s.add_argument("--format", required=True)
    s.add_argument("--type", default="")
    s.add_argument("--seconds", type=int, default=0)
    s.add_argument("--tools", default="")
    s.add_argument("--test-seconds", type=int, default=120)
    s.add_argument("--test-skip", default="")
    s = sub.add_parser("test")
    s.add_argument("file")
    s.add_argument("--tools", required=True)
    s.add_argument("--test-seconds", type=int, default=120)
    s.add_argument("--result", required=True)
    s.add_argument("--what", default="the GGUF the converter wrote")
    s.add_argument("--stage", default="CONVERT")
    s = sub.add_parser("restore")
    s.add_argument("--state", required=True)
    group = s.add_mutually_exclusive_group(required=True)
    group.add_argument("--failed", action="store_true")
    group.add_argument("--stopped", action="store_true")
    s = sub.add_parser("keep")
    s.add_argument("--state", required=True)
    s = sub.add_parser("gguf-type")
    s.add_argument("file")
    s = sub.add_parser("imatrix")
    s.add_argument("file")
    s.add_argument("--model", required=True)
    s = sub.add_parser("tokenizer")
    s.add_argument("file")
    s.add_argument("--source", required=True)
    s.add_argument("--tools", required=True)
    s.add_argument("--report", required=True)
    s.add_argument("--seconds", type=int, default=120)
    s.add_argument("--stage", default="TARGET")
    return p


COMMANDS = {"input": cmd_input, "begin": cmd_begin, "watch": cmd_watch, "output": cmd_output, "test": cmd_test,
            "restore": cmd_restore, "keep": cmd_keep, "gguf-type": cmd_gguf_type, "imatrix": cmd_imatrix,
            "tokenizer": cmd_tokenizer}


def main(argv: Optional[List[str]] = None) -> int:
    args = parser().parse_args(argv)
    try:
        COMMANDS[args.command](args)
    except Problem as e:
        print(f"ERROR: {e}", file=sys.stderr, flush=True)
        return 1
    except OSError as e:
        print(f"ERROR: {args.command}: {e.strerror or e} ({Path(e.filename or '').name or 'no file'}).",
              file=sys.stderr, flush=True)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
