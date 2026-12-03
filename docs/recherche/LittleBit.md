Version 3.4.0 · Last updated 2026-12-03

# LittleBit (ultra low-bit quantization): research

[Deutsche Fassung](LittleBit_DE.md)

Research date: 2026-12-03. All sources were accessed on that date. They are listed at the end and cited as [n].
Facts come from the cited source. Text marked **[Inference]** is our own conclusion. Text marked **[Unconfirmed]**
could not be checked against a primary source.

The maintainer asked to check, assess and plan Samsung Research's LittleBit for llmcf, expecting "einen enormen mehrwert
für speizielle anwendungen auf sbcs" (special applications on single-board computers). The decisions are in section 5.

## Contents

1. [What LittleBit is](#1-what-littlebit-is)
2. [How a model is made, and what it costs](#2-how-a-model-is-made-and-what-it-costs)
3. [Quality](#3-quality)
4. [Running it: the gap to a board](#4-running-it-the-gap-to-a-board)
5. [Licence, delivery and the decisions](#5-licence-delivery-and-the-decisions)
6. [Assessment for llmcf](#6-assessment-for-llmcf)
7. [Open points](#7-open-points)
8. [Sources](#8-sources)

---

## 1. What LittleBit is

- "LittleBit: Ultra Low-Bit Quantization via Latent Factorization", Banseok Lee, Dongkyu Kim, Youngcheon You, Youngmin
  Kim (Samsung Research), NeurIPS 2025, arXiv 2506.13771 [2]. A follow-up, "LittleBit-2" (arXiv 2603.00042, listed by
  the README as ICML 2026), adds an internal latent rotation and a joint iterative quantization "with no change to the
  deployed layer or inference cost" [1][3].
- Each weight matrix is factorized as W ≈ U Vᵀ at a low rank, U and V are binarized with the sign, and the magnitude is
  restored by learned FP16 scales per row, per column and per latent dimension; an optional residual path adds a second
  binarized pair for the approximation error [2].
- It targets "as low as 0.1 bits per weight"; the paper reports Llama2-13B under 0.9 GB, about 31× smaller than FP16
  [2].

## 2. How a model is made, and what it costs

- Quantization-aware training with knowledge distillation from the full-precision model, not post-training
  quantization: a KL loss on the outputs plus an intermediate MSE loss, on WikiText-2 and parts of C4, sequence length
  2048, 5 epochs [2].
- The README's example trains Llama-2-7B with DeepSpeed ZeRO-3 on 4 GPUs (`--num_gpus=4`, single GPU possible), Python
  3.12, CUDA 12.4.1, `torch==2.8.0+cu124`, `transformers==4.51.*` [1]. Neither the README nor the paper states the GPU
  type, the GPU hours or the wall-clock time **[Unconfirmed]**.
- Model families named by the README: OPT, Llama 1 to 3, Phi-4, Qwen2.5, QwQ, Qwen3, Gemma 2 and 3; the paper's tables
  cover Llama, Llama 2, Llama 3, OPT, Phi-4 and QwQ from 1.3B to 32B [1][2].
- **[Inference]** This is a training job on an NVIDIA GPU of the person's own computer (or a rented one), hours rather
  than minutes per model, which fits llmcf's build host, not the board.

## 3. Quality

WikiText-2 perplexity from the paper's Table 1 (lower is better; FP16: Llama2-7B 5.47, Llama2-13B 4.88) [2]:

| Bits per weight | Llama2-7B | Llama2-13B |
|---|---|---|
| 1.0 | 9.03 | 8.17 |
| 0.8 | 9.44 | 8.52 |
| 0.55 | 10.09 | 9.16 |
| 0.3 | 11.50 | 10.33 |
| 0.1 | 15.92 | 15.09 |

At 0.55 bits the post-training method STBLLM reaches 38.73 and 16.88 [2]. The paper's text names 10.47 for LittleBit at
0.55 bits on Llama2-7B where the table reads 10.09 **[Unconfirmed]**.

**[Inference]** Far below 1 bit per weight a model stays usable where post-training methods collapse, but it is clearly
worse than a 4-bit GGUF; the value lies where memory is the hard limit (a larger model on a board with little RAM), not
where quality is.

## 4. Running it: the gap to a board

- Inference in the paper runs through "a custom 1-bit GEMV CUDA kernel"; its 11.6× speed-up over FP16 is a kernel
  measurement on an A100 [2]. The paper says the kernel "has not yet reached the optimization level of
  industry-standard libraries" [2].
- Neither the README nor the paper names a CPU, ARM, llama.cpp, GGUF or edge runtime, or an export format [1][2]. Recent
  commits fold the scale vectors into the binary factors at load time on CUDA [4].
- **[Inference]** A LittleBit model cannot run on a Rockchip, Raspberry Pi or other ARM board today. To use it there,
  llmcf needs its own runtime for the factorized binary layer (Y = ((((X⊙g)·V_sign)⊙ℓ)·U_signᵀ)⊙h, two binary
  matrix products and element-wise scales, from the paper's equations): on the CPU with ARM NEON (bit counting) and later
  on an NPU, plus a file format of its own. That runtime is llmcf's own work from the paper, never LittleBit's code.

## 5. Licence, delivery and the decisions

- The code is under CC BY-NC 4.0: "for NonCommercial purposes only" [5]. The paper on arXiv is CC BY-NC-ND 4.0 [2].
  llmcf is MIT, so LittleBit's code can never be part of llmcf's repository or packages **[Inference]**.
- The repository has no releases or tags (only the branch `main`, latest commit 8d119d3 of 2026-12-03) [4].
- The maintainer's decisions of 2026-12-03 ([decision](../DESIGN.md#decision-round-133)):
  - "wir wollen das hier ebenfalls einbauen (prüfe es, bewerte es und pack es auf die roadmap) ich denke es bringt einen
    enormen mehrwert für speizielle anwendungen auf sbcs...";
  - "der installer soll das es aus das release oullen (falls wir das dürfen, sonst müsssten wir es nachbauen...) damit
    immer die neuste release version aus dem originak repo genommen wird, daann brauchen wir keinen fork und müssen es
    nicht selbst bauen (nie 1 zu 1 in unseren code übernehmen!) nicht kopieren".
  - Read as: llmcf never copies, forks or ships LittleBit; the installer fetches it from Samsung's own repository on the
    person's computer, after the person's yes to its licence (non-commercial use only), into a folder of its own; where
    something has to be built anew (the board's runtime), it is llmcf's own implementation from the paper.
  - On the version: "ja, hybrid, der jeweils neueste Commit von main: immer aktuell und ab dem ersten offiziellen
    Release das neueste Release". Read as: the newest commit of `main` until Samsung publishes a release, then the
    newest release.

## 6. Assessment for llmcf

| Point | Assessment |
|---|---|
| Value | High for one niche: a much larger model within a board's RAM (a 7B to 13B model under 1 GB) where a 4-bit GGUF does not fit, at a clear loss of quality. |
| Making a model | A QAT job on the build host's NVIDIA GPU, fetched from the original repository; llmcf adds the job, the progress and the result like any build. |
| Running on a board | Not possible today: no ARM or NPU runtime exists. This is the largest part of the work and llmcf's own code. |
| Licence | Non-commercial only. Fetched on the person's computer with the licence shown and their yes; never in llmcf's repository or packages. |
| Delivery | No releases exist yet. Decided: the newest commit of `main`, from the first official release on the newest release; the person's yes names it and that llmcf has not checked it, and its hash and date are kept. |
| Risk | A research codebase with ten commits; CUDA and exact torch pins; whether Samsung holds patents on the method is not known **[Unconfirmed]**. |

## 7. Open points

- GPU type, memory and hours a QAT run of a board-sized model (0.5B to 3B) needs: to be measured.
- Whether published LittleBit checkpoints exist (Hugging Face was not checked).
- Patents on the method.

## 8. Sources

1. SamsungLabs/LittleBit, README, https://github.com/SamsungLabs/LittleBit
2. Lee, Kim, You, Kim, "LittleBit: Ultra Low-Bit Quantization via Latent Factorization", arXiv:2506.13771 (v5), https://arxiv.org/abs/2506.13771
3. Lee, Kim, "LittleBit-2: Maximizing the Spectral Energy Gain in Sub-1-Bit LLMs via Latent Geometry Alignment", arXiv:2603.00042, https://arxiv.org/abs/2603.00042
4. SamsungLabs/LittleBit, commits on `main`, https://github.com/SamsungLabs/LittleBit/commits/main/
5. SamsungLabs/LittleBit, LICENSE (CC BY-NC 4.0), https://github.com/SamsungLabs/LittleBit/blob/main/LICENSE
