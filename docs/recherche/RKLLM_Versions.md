Version 3.4.0 · As of 2027-01-01

# RKLLM 1.x and 2.x side by side

[Deutsche Version](RKLLM_Versions_DE.md)

Research date: 2027-01-01. Sources stand at the end and are cited as [n]. Facts come from the cited source, or from
reading the released files at the named tag. Text with **[Inference]** is our own conclusion, text with
**[Unconfirmed]** could not be checked. Nothing was run on a board and no model was converted.

The question: RKLLM 2.0.0 cannot load models made with a 1.x toolkit. What does it take to support both?

## Contents

1. [The short answer](#1-the-short-answer)
2. [What is incompatible](#2-what-is-incompatible)
3. [How to tell the files apart](#3-how-to-tell-the-files-apart)
4. [What 2.0.0 brings](#4-what-200-brings)
5. [The board: runtime and driver](#5-the-board-runtime-and-driver)
6. [What llmcf had on the research date](#6-what-llmcf-had-on-the-research-date)
7. [What this means for llmcf](#7-what-this-means-for-llmcf)
8. [Sources](#8-sources)

---

## 1. The short answer

- Both can be supported, but not with one library: each model needs the runtime of its own major version, in a process of
  its own.
- There is no way to turn a 1.x file into a 2.x file. It has to be converted again from the original model [1]. Whoever
  only has the finished `.rkllm` file keeps needing 1.x.
- The version can be read from the first eight bytes of the file, without any toolkit.
- On the build computer the second toolkit is cheap: both versions ask for exactly the same Python packages.

## 2. What is incompatible

| What | 1.3.1 | 2.0.0 |
|---|---|---|
| Released | 2026-09-29 | 2026-12-22 |
| Loads models of a 1.x toolkit | yes | no, they must be converted again [1] |
| Loads models of toolkit 2.0.0 | no: the runtime refuses a file made by a newer toolkit [3] | yes |
| `update_rkllm()` in the toolkit | only for files of version 1.0.2 [4] | removed [5] |
| Program built for the other version | must be rebuilt | must be rebuilt [1] [6] |
| Context length | fixed when converting (`max_context`, at most 16,384) [4] | set when the model starts (`max_context_len`, 512 when nothing is given) [6] |
| Name of the library | `librkllmrt.so` | `librkllmrt.so` |

The exported functions have the same names in both libraries [3]. The data they take does not match: `RKLLMInput` has two
more fields and `RKLLMInferParam` has a new pointer before `keep_history` [6]. So a program built for 1.3.1 starts with
the 2.0.0 library and then hands it wrong values. Since both libraries carry the same name, replacing the file in
`/usr/lib` breaks every 1.x program on the board without a message from the loader. **[Inference]**

## 3. How to tell the files apart

A `.rkllm` file starts with the bytes `da ee b3 36`, followed by a number of four bytes (little endian). That number is 3
in every 1.x file we read and 4 in every 2.x file:

| File (Hugging Face) | Version its author names | Number |
|---|---|---|
| `Pelochus/qwen-1_8B-rk3588` | 1.0.0 | 3 |
| `Liao00a00/Qwen2.5-1.5B-Instruct-RKLLM-RK3588-W8A8` | 1.3.1 | 3 |
| `HanzoHuang/Qwen3-0.6B-RKLLM` | 1.3.1 | 3 |
| `HanzoHuang/MiniCPM5-1B-RKLLM` | 1.3.1 | 3 |
| `JasonYANG170/Qwen3.5-2B-RKNN-RKLLM` | 2.0.0 | 4 |
| `JasonYANG170/Qwen3.5-4B-RKLLM` | 2.0.0 | 4 |
| `ShiWarai/qwen3.5-2b-rkllm-rk3588-w4a8` | 2.0.0 | 4 |

Rockchip does not document this number, so a later version may change it. An unknown number has to be reported as
unknown, never guessed. The exact toolkit version (1.2.3 or 1.3.1) cannot be read this way.

## 4. What 2.0.0 brings

Types per SoC (manuals [4] [6]):

| SoC | 1.3.1 | 2.0.0 |
|---|---|---|
| RK3588 | `w8a8`, `w8a8_g128`, `w8a8_g256`, `w8a8_g512` | the same, and `w4a8`, `w4a16`, also mixed with `w8a8` |
| RK3576, RV1126B | `w4a16`, `w4a16_g32`, `w4a16_g64`, `w4a16_g128`, `w8a8` | the same |
| RK3562 | `w8a8`, `w4a8_g32`, `w4a16_g32`, `w4a16_g64`, `w4a16_g128` | the same |

Rockchip's own measurements, 128 tokens in and 64 out, generation in tokens per second and peak memory in MB or MiB as the
tables name it [7]:

| SoC, model | 1.3.1 | 2.0.0, same type | 2.0.0, `w4a8` |
|---|---|---|---|
| RK3588, Qwen3 0.6B | `w8a8`: 32.9 (791) | 40.0 (789) | 54.5 (585) |
| RK3588, Qwen3.5 4B | `w8a8`: 6.2 (4576) | 6.6 (4480) | 10.8 (2783) |
| RK3588, Gemma 4 E2B | `w8a8`: 11.1 (2499) | 11.6 (2525) | 17.8 (1625) |
| RK3576, Qwen3.5 0.8B | `w4a16`: 18.8 (690) | 24.2 (674) | not available |
| RK3576, Gemma 4 E2B | `w4a16`: 9.2 (1463) | 9.6 (1472) | not available |

The two tables were not measured under the same conditions (the one of 1.3.1 uses `optimization_level` 0, the one of 2.0.0
uses 1 on the RK3588), so the differences are a direction, not a promise. What stays is the large step on the RK3588:
4-bit weights need about 40 percent less memory on a 4B model. Rockchip gives no numbers for the quality of the 4-bit
types.

Independent measurements of 2.0.0 were not found. It was ten days old on the research date; the project rkllama plans a
trial on a branch and has not run it [8].

## 5. The board: runtime and driver

- Both manuals ask for the NPU driver 0.9.8 [4] [6], and both releases ship the same driver package
  (`rknpu_driver_0.9.8_20241009`) [2].
- The library of 2.0.0 contains the message "independent adapter requires rknpu driver >=0.9.6", and one that names 0.9.7
  for a part of its memory handling [3]. What it does below that was not tried. **[Unconfirmed]**
- Both libraries need glibc 2.17 and `libgomp` [3], so every board image in use will do.
- Two libraries in two folders, each process with the one it needs, is the ordinary way to do this on Linux.
  **[Inference]** Whether a 1.x and a 2.x process can use the NPU at the same time is not documented. **[Unconfirmed]**
- Rockchip's server of 2.0.0 is a C++ program with an OpenAI-compatible interface; it has neither sign-in nor TLS [9]. The
  one of 1.3.1 is a Python script (Flask or Gradio). The framework rkllama is at 1.3.1 [8].

- Platforms of both versions: the RK3588, RK3576, RK3562 and RV1126B series [1]. The RK3566 and RK3568 are not among them;
  their NPU runs RKNN models, and a language model runs on their CPU.
- The library is under a licence of the BSD kind: it may be passed on in binary form when the notice goes with it [10].

## 6. What llmcf had on the research date

- The Rockchip target builds with RKLLM-Toolkit 1.3.1 only.
- The check before a build compares the board's runtime with that version. It sees another major version, but only says
  the runtime does not fit. It compares no NPU driver for RKLLM, since no minimum was known then; the manuals name 0.9.8.
- A `.rkllm` file is copied to the board with the hint to run it with an RKLLM runtime. Neither the version of the file nor
  the one of the runtime is compared, and llmcf installs no RKLLM runtime.
- The short names `int4`, `q4` and the like mean `w4a16`, which 1.3.1 refuses on the RK3588 and 2.0.0 accepts.

## 7. What this means for llmcf

1. **Build:** both toolkits in the image, 2.0.0 as the default and 1.3.1 as a choice. Their lists of required packages are
   identical [5], so they can share one environment and only the toolkit itself is there twice (about 7 MB as a
   download). **[Inference]** The choice decides which types a SoC offers, and whether the context length is asked at the
   build (1.x) or at the start (2.x).
2. **Recognise:** the number in the file tells the major version, for own builds and for downloaded files. A model and a
   runtime that do not belong together are refused before anything is copied.
3. **Board:** the matching runtime is delivered with the model, 1.x and 2.x in folders of their own. The library in
   `/usr/lib` is never replaced.
4. **Driver:** a warning below 0.9.8 for both versions. A hard stop only after a test on a board.

Before it counts as working, it needs a board with an RK3588 or RK3576: one model of each version, one after the other and
both at once.

## 8. Sources

1. https://github.com/airockchip/rknn-llm/blob/release-v2.0.0/README.md (Upgrading from v1.x)
2. https://github.com/airockchip/rknn-llm (tags release-v1.3.1 and release-v2.0.0, CHANGELOG.md, rknpu-driver)
3. `rkllm-runtime/Linux/librkllm_api/aarch64/librkllmrt.so` of both tags, read with readelf, nm and strings
4. https://github.com/airockchip/rknn-llm/blob/release-v1.3.1/doc/Rockchip_RKLLM_SDK_EN_1.3.1.pdf
5. `rkllm_toolkit-1.3.1` and `rkllm_toolkit-2.0.0` (cp311 wheels of both tags: METADATA, rkllm/api/rkllm.py)
6. https://github.com/airockchip/rknn-llm/blob/release-v2.0.0/doc/Rockchip_RKLLM_SDK_EN_2.0.0.pdf, and rkllm.h of both tags
7. `benchmark.md` of both tags
8. https://github.com/Ftelf/rkllama/issues/457
9. https://github.com/airockchip/rknn-llm/blob/release-v2.0.0/examples/rkllm_server_demo/README.md
10. https://github.com/airockchip/rknn-llm/blob/release-v2.0.0/LICENSE (the same file in release-v1.3.1)
