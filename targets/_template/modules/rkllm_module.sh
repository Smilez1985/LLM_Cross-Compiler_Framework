#!/bin/bash
# rkllm_module.sh - HF model -> .rkllm for the RK3588 / RK3576 NPU: a format helper the convert stage of
# [MODULE_NAME] can run (as targets/Rockchip's convert_module.sh does for the format rkllm). It needs
# RKLLM-Toolkit in a venv of the image (RKLLM_PYTHON; targets/Rockchip/dockerfile installs the pinned wheel)
# and an x86_64 build computer, and refuses otherwise with the reason: a build has no network, so nothing is
# cloned or installed here. Below this header the same script as targets/Rockchip/modules/rkllm_module.sh
# (tests/test_target_template.py compares them).

set -euo pipefail

MODEL_SOURCE="${MODEL_SOURCE:-}"
BUILD_CACHE_DIR="${BUILD_CACHE_DIR:-/build-cache}"
OUTPUT_DIR="${OUTPUT_DIR:-${BUILD_CACHE_DIR}/output}"
RKLLM_PYTHON="${RKLLM_PYTHON:-/opt/venv-rkllm/bin/python}"
RKLLM_TOOLKITS_DIR="${RKLLM_TOOLKITS_DIR:-/opt/rkllm-toolkits}"
TOOLKIT_VERSION="${TOOLKIT_VERSION:-}"   # the version the build chose; empty: the venv's
CONVERTER="/app/scripts/export_rkllm.py"
BOARD="$(echo "${TARGET_BOARD:-rk3588}" | tr '[:upper:]' '[:lower:]')"
MODEL_NAME="${MODEL_NAME:-$(basename "${MODEL_SOURCE%/}")}"

log() { echo ">> [RKLLM] $*"; }
die() { echo ">> [RKLLM] ERROR: $*" >&2; exit 1; }

[ -d "$MODEL_SOURCE" ] || die "MODEL_SOURCE '$MODEL_SOURCE' must be a HuggingFace model directory."
# RKLLM-Toolkit has Linux x86_64 wheels only: an image built on another computer has no RKLLM venv (its folder
# holds NOT_INSTALLED). The same sentence as the build service's refusal (build_formats.format_refusal).
BUILD_ARCH="$(uname -m)"
case "$BUILD_ARCH" in
    x86_64|amd64) ;;
    *)
        [ "$BUILD_ARCH" = aarch64 ] && BUILD_ARCH=arm64
        die "RKLLM-Toolkit ships Linux x86_64 wheels only, and this build computer is $BUILD_ARCH: build GGUF here (it converts natively), or build RKLLM on an x86_64 computer." ;;
esac
if [ ! -x "$RKLLM_PYTHON" ]; then
    NOT_INSTALLED="$(dirname "$(dirname "$RKLLM_PYTHON")")/NOT_INSTALLED"
    [ -f "$NOT_INSTALLED" ] && die "RKLLM-Toolkit is not in this image: $(cat "$NOT_INSTALLED")"
    die "RKLLM toolkit venv not found at $RKLLM_PYTHON: the image needs RKLLM-Toolkit in that venv (targets/Rockchip/dockerfile installs the pinned wheel); a build has no network, so nothing is installed here."
fi
[ -f "$CONVERTER" ] || die "Converter $CONVERTER missing."

case "$BOARD" in
    *rk3576*) PLATFORM="rk3576" ;;
    *rk3588*) PLATFORM="rk3588" ;;
    *) die "Unsupported board '$BOARD' for RKLLM (rk3588, rk3576)." ;;
esac

# Accept framework-wide aliases; everything else must be a native RKLLM dtype.
Q="$(echo "${QUANTIZATION:-w8a8}" | tr '[:upper:]' '[:lower:]')"
case "$Q" in
    ""|int8|q8|q8_0) Q="w8a8" ;;
    int4|q4|q4_0|q4_k_m) Q="w4a16" ;;
esac

# The toolkit: the venv's, or the version the build chose from a folder of its own (the package alone, which runs with
# the venv's other packages). A model runs only with a board runtime of the same major version: its name says which.
PKG_DIR="$("$RKLLM_PYTHON" -c 'import os, rkllm; print(os.path.dirname(rkllm.__file__))')"
VERSION="$(cat "$PKG_DIR/VERSION" 2>/dev/null || true)"
if [ -n "$TOOLKIT_VERSION" ] && [ "$TOOLKIT_VERSION" != "$VERSION" ]; then
    PKG_DIR="$RKLLM_TOOLKITS_DIR/$TOOLKIT_VERSION/rkllm"
    VERSION="$(cat "$PKG_DIR/VERSION" 2>/dev/null || true)"
    [ "$VERSION" = "$TOOLKIT_VERSION" ] \
        || die "RKLLM-Toolkit $TOOLKIT_VERSION is not in this image (looked in $PKG_DIR)."
    export PYTHONPATH="$RKLLM_TOOLKITS_DIR/$TOOLKIT_VERSION${PYTHONPATH:+:$PYTHONPATH}"
fi
[ -n "$VERSION" ] || die "The version of RKLLM-Toolkit in $PKG_DIR is unknown (no VERSION file)."

OUTPUT_FILE="$OUTPUT_DIR/${MODEL_NAME}-${PLATFORM}-rkllm${VERSION%%.*}-${Q}.rkllm"
log "Converting $MODEL_NAME for $PLATFORM ($Q) with RKLLM-Toolkit $VERSION..."

# RKLLM-Toolkit writes temporary files into its own package folder. Build containers run with a
# read-only image filesystem, so load a copy of the package from the writable work folder (25 MB).
if [ ! -w "$PKG_DIR/lib" ]; then
    SHADOW="${BUILD_SCRATCH_DIR:-${TMPDIR:-/tmp}}/rkllm-pkg"
    rm -rf "$SHADOW"
    mkdir -p "$SHADOW"
    cp -R "$PKG_DIR" "$SHADOW/"
    export PYTHONPATH="$SHADOW${PYTHONPATH:+:$PYTHONPATH}"
    log "Using a writable copy of RKLLM-Toolkit in $SHADOW"
fi

args=(--model "$MODEL_SOURCE" --output "$OUTPUT_FILE" --quant "$Q" --target "$PLATFORM")
if [ -n "${DATASET_PATH:-}" ] && [ -f "${DATASET_PATH}" ]; then
    args+=(--dataset "$DATASET_PATH")
fi
if [ -n "${MAX_CONTEXT_LENGTH:-}" ]; then
    args+=(--max-context "$MAX_CONTEXT_LENGTH")
fi

"$RKLLM_PYTHON" "$CONVERTER" "${args[@]}"
[ -f "$OUTPUT_FILE" ] || die "Converter finished but $OUTPUT_FILE was not written."
log "Artifact created: $OUTPUT_FILE"
