# Local LLM Deployment — llama.cpp + TurboQuant on RTX A4000 (8 GB)

Running large language models locally with the **TurboQuant** KV-cache fork of llama.cpp, on an 8 GB laptop GPU. Covers build, deployment, model catalog, tuning, monitoring, and troubleshooting.

> _Hardware & flags verified 2026-06-24 against live specs (RTX A4000 Laptop 8 GB · i7-11850H · 63.7 GB RAM · Win 11 build 26200)._

---

## Table of Contents

1. [Overview](#1-overview)
2. [Hardware & Prerequisites](#2-hardware--prerequisites)
3. [How It Works (Key Concepts)](#3-how-it-works-key-concepts)
4. [Build & Installation](#4-build--installation)
5. [Environment Setup](#5-environment-setup)
6. [Deploying a Model](#6-deploying-a-model)
7. [Model Catalog & Best Use](#7-model-catalog--best-use)
8. [Model Comparison](#8-model-comparison)
9. [VRAM Management & Tuning](#9-vram-management--tuning)
10. [The Web UI](#10-the-web-ui)
11. [Monitoring](#11-monitoring)
12. [Troubleshooting](#12-troubleshooting)
13. [Use Cases](#13-use-cases)
14. [Agentic Coding Guardrails](#14-agentic-coding-guardrails)
15. [The Loop — Agentic Verification in Depth](#15-the-loop--agentic-verification-in-depth)
16. [Quick Reference](#16-quick-reference)

---

## 1. Overview

This setup runs dense and Mixture-of-Experts (MoE) models — including 26–30B models — on a single **8 GB** GPU by combining two techniques:

- **TurboQuant `turbo3` KV cache** — compresses the attention key/value cache (V to ~3 bits) so long contexts fit in limited VRAM.
- **MoE expert offload** — keeps expert weights in system RAM (64 GB) while the active path runs on the GPU, so only ~3–4B of params are "active" per token.

The result: full-featured local chat (markdown, LaTeX, vision) with long context, at usable speeds, on consumer hardware.

---

## 2. Hardware & Prerequisites

**Target machine:**

| Component | Spec |
|---|---|
| GPU | NVIDIA RTX A4000 Laptop, **8 GB** VRAM, compute capability **8.6** (Ampere) |
| CPU | Intel i7-11850H |
| RAM | **64 GB** (critical for MoE expert offload) |
| iGPU | Intel UHD Graphics (used to drive the display — see §9) |
| OS | Windows 11 |

**Software prerequisites:**

- **CUDA Toolkit 12.4** (`nvcc` at `C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v12.4`)
- **Visual Studio 2022** with the **Desktop development with C++** workload (MSVC)
- **CMake** + **Git**
- NVIDIA driver supporting CUDA 12.x (573.91+)

---

## 3. How It Works (Key Concepts)

### TurboQuant / `turbo3`
A KV-cache codec using Walsh–Hadamard rotation + polar quantization. Keys are compression-sensitive so stay at `q8_0`; values tolerate heavy compression and drop to `turbo3` (~3 bits, ~4.6× compression). This frees the VRAM that long contexts would otherwise consume.

```
--cache-type-k q8_0 --cache-type-v turbo3
```

### Dense vs MoE
- **Dense** (e.g. Gemma 12B): every parameter is active each token. Fits fully on GPU if small enough; fast and consistent.
- **MoE** (e.g. Gemma 26B-A4B, Qwen3-Coder-30B-A3B): many "experts," only a few active per token (A4B = ~4B active, A3B = ~3B active). The full weights are large, but compute is small — so you keep experts in RAM and only the active path on GPU.

### Expert offload (`--cpu-moe` / `-ncmoe`)
- `--cpu-moe` — keep **all** expert weights on CPU/RAM (safest; minimal VRAM).
- `-ncmoe N` — keep experts of the **first N layers** on CPU, the rest on GPU. **Lower N = more experts on GPU = faster decode** (until VRAM fills).

---

## 4. Build & Installation

The TurboQuant fork is built from source with the CUDA backend for compute capability 8.6.

```powershell
# 1. Clone the fork
git clone --depth 1 https://github.com/TheTom/llama-cpp-turboquant "C:\Users\Sanjeev Solanki\turboquant\src"

# 2. Configure (CUDA backend, sm_86, no curl/openssl needed)
$env:CUDA_PATH = "C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v12.4"
cmake -S "C:\Users\Sanjeev Solanki\turboquant\src" -B "C:\Users\Sanjeev Solanki\turboquant\src\build" `
  -G "Visual Studio 17 2022" -A x64 -T "cuda=$env:CUDA_PATH" `
  -DGGML_CUDA=ON -DCMAKE_CUDA_ARCHITECTURES=86 -DLLAMA_CURL=OFF -DCMAKE_BUILD_TYPE=Release

# 3. Build
cmake --build "C:\Users\Sanjeev Solanki\turboquant\src\build" --config Release --target llama-server llama-bench -j
```

**Binaries** land in `...\src\build\bin\Release\`:
- `llama-server.exe` — thin launcher (~10 KB)
- `ggml-cuda.dll` (~226 MB) — the compiled CUDA kernels, including `turbo3`
- Verify it's the fork (not the winget build): `llama-server --version` → current build **`version: 10465 (fca3093c9)`** (originally `1 (4595fff)`; the winget build reports `9637`).
- **📌 PINNED to the branch tip `fca3093c9` (b10465, `feature/turboquant-kv-cache`) as of 2026-08-13.** History: was `4503343` (v50) → `2168b0cd8` (b10321) → now `fca3093c9`. Previously soft-pinned to v50 for a DFlash "acceptance edge" — **that reasoning was retired after verification (below).** The tip is equal on DFlash *and* adds model arches + spec methods + the `#26577` DFlash load fix, so it wins outright. Update = `git checkout feature/turboquant-kv-cache && git reset --hard origin/feature/turboquant-kv-cache` → rebuild.
  - **✅ Builds clean on MSVC — no patch needed (as of b10465).** *Historical note:* commit `7f8302613` (2026-08-07, in the b10321 window) briefly broke the MSVC build with **C2159** at `ggml/src/ggml-cpu/ops.cpp:22` (`GGML_API extern int …` — `GGML_API` already expands to `__declspec(dllimport) extern`, so the explicit `extern` double-specified storage class). It required a local `#if defined(_MSC_VER)` patch on b10321. **This is now fixed upstream** — the line reverted to `GGML_API int turbo3_cpu_wht_group_size;`. If you ever land on a commit in that window again, that's the fix.
  - **✅ Why the tip (verified 2026-08-12/13):** DFlash on Qwen3-Coder = **43 tok/s / 1.40× / 85–86% acceptance** — **identical across v50 → b10321 → b10465** (acceptance re-confirmed 86% on b10465; throughput is thermal-gated, see heat-soak below). The old "v67 regression" (#231, zero-draft) was fixed by **PR #239**; a *suspected* new-tip DFlash regression (0.68×) was **DEBUNKED — heat-soak, not the commit**. Bonus over v50: loads **`nanbeige`** + DeepSeek-V4, MiniMax-M3, Hunyuan-V3, Laguna, Muse Glimmer; spec methods DSpark / Eagle3-v3 / MTP-NextN; DFlash sidecar auto-download + auto-infer `--spec-type`; DFlash `#26577` wo_a-reshape load fix; per-call mallocs removed from TurboQuant CPU kernels; spec-decode counters on `/metrics`. Draft model (`AtomicChat` Q8_0) is current — no newer version exists.
  - **🔥 HEAT-SOAK LESSON (cost hours — read this):** DFlash's 1.40× **only holds on a rested machine.** Right after a long build/compile session the CPU is heat-soaked and DFlash **sags to ~0.7× (net-NEGATIVE: ~20 tok/s vs ~28 baseline)** — while the *baseline stays healthy at ~28*, so it looks like a code/commit regression when it is purely thermal. **Recovery takes HOURS of idle, not 20 minutes** (a 20-min cooldown showed no recovery; ~2 h gave 37, fully rested gave 41.8→43). Draft path is CPU-sensitive; baseline is not. **Never judge DFlash right after builds.** Quick rested-state check: `bash "C:\Users\Sanjeev Solanki\turboquant\dflash_reboot_test.sh"` (runs DFlash + baseline, prints the ratio). Power plan (Balanced↔High-Perf) and killing leftover MSBuild procs made **no** difference — only physical idle time does.
  - **GPU driver:** now **596.47** (CUDA 13.2), up from issue-day 573.91 — delivers the full rested peak (41.8/30.1 = 1.39×, matches issue-day). **No driver update needed**; a newer one is unlikely to help and risks a CUDA-kernel regression.
  - **Nanbeige reality check:** loads on this tip; tool-calling **5/5**, hard-reasoning **6/8**, but its **GPQA-87.4% claim is falsified** and **Qwen3-4B is ~2× faster (77 vs 39 tok/s) and equal-or-better** — its looped-transformer arch does more compute per token, so the "tiny 3B" is actually the *slower* choice. Little reason to run Nanbeige over Qwen3-4B here.
  - Multi-backend TurboQuant kernels (Vulkan/SYCL/Metal/HIP) were added but don't help this CUDA box; the Intel **UHD** iGPU is display-only (~51 GB/s *shared* RAM vs the A4000's ~300–450 GB/s dedicated; using it steals the RAM bandwidth `-ncmoe` depends on — measured slower than CPU).
  - Build note: after a **CMake version upgrade** (e.g. 4.3→4.4), a reconfigure can fail with `include could not find requested file … cmake-4.3/…`; fix by deleting `build/CMakeCache.txt` + `build/CMakeFiles/` and re-running the configure step.

The bundled web UI source lives at `src\tools\ui\` (SvelteKit) and builds to `src\build\tools\ui\dist\`.

### ⚠️ Two separate llama.cpp environments — do NOT mix

There are now **two independent llama.cpp forks** on this machine. They are **mutually incompatible** — each has custom quant/cache types the other crashes on. Keep them fully separate.

| | **turboquant** (default) | **PrismML** (Bonsai only) |
|---|---|---|
| **Binary** | `turboquant\src\build\bin\Release\llama-server.exe` | `prismml-llama\build\bin\Release\llama-server.exe` |
| **Special features** | turbo2/3/4 KV cache, DFlash (`--spec-type draft-dflash`) | 1-bit `Q1_0_g128` + ternary `Q2_0`/`PQ2_0` kernels |
| **Runs** | **everything else** — gemma-4, Qwen3.6, Qwen3-Coder, Qwen3-VL, PaddleOCR, MiniCPM… | **only** Bonsai low-bit models (1-bit/ternary Qwen3.6-27B/8B/4B) |
| **Port (convention)** | **8080** | **8081** |

**Why they can't mix (both verified):**
- turboquant **can't load Bonsai** — Bonsai's `Q2_0` quant type-ID **collides with turbo's `turbo2`** → `unknown type turbo2` + fatal crash on load.
- PrismML **can't use turbo3/4** — errors `Unsupported cache type: turbo3`.

**⚠️ Env-var gotcha (bit us live):** the turboquant "stable defaults" from §5 (`LLAMA_ARG_CACHE_TYPE_V=turbo3`, `LLAMA_ARG_CACHE_TYPE_K=q8_0`, …) are set in the shell/profile and **leak into any window**, so launching the PrismML binary fails with `Unsupported cache type: turbo3`. **Clear them before running PrismML:**
```powershell
$env:LLAMA_ARG_CACHE_TYPE_V=$null; $env:LLAMA_ARG_CACHE_TYPE_K=$null
# list any others first if it still complains:  Get-ChildItem Env:LLAMA_ARG_*
& "C:\Users\Sanjeev Solanki\prismml-llama\build\bin\Release\llama-server.exe" `
  -m "C:\Users\Sanjeev Solanki\gemma-lab\minicpm-lab\bonsai-27b-Q1_0.gguf" -ngl 99 -c 8192 --port 8081
```

**Rules of thumb:**
- **Default to turboquant (port 8080)** for *all* normal models — it has the turbo cache + DFlash.
- **Use the PrismML binary (port 8081) only for Bonsai** low-bit models, in a shell with the turbo `LLAMA_ARG_*` env vars cleared.
- Only **one fits in 8 GB at a time** — run one server, not both. Stop one before starting the other.
- **PrismML is untrusted third-party code** (built from `github.com/PrismML-Eng/llama.cpp`); it's isolated to Bonsai and not part of the standard stack. Rebuild it only when you deliberately want to update Bonsai support.

---

## 5. Environment Setup

Set once at **User scope** so any new terminal can launch with a bare `llama-server`. PATH must put the build dir **first** so it wins over the winget install.

```powershell
$cudaBin  = "C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v12.4\bin"
$llamaBin = "C:\Users\Sanjeev Solanki\turboquant\src\build\bin\Release"
$parts = @([Environment]::GetEnvironmentVariable('Path','User') -split ';' | Where-Object { $_ -ne '' })
$parts = $parts | Where-Object { $_ -ne $cudaBin -and $_ -ne $llamaBin }
[Environment]::SetEnvironmentVariable('Path', (@($llamaBin,$cudaBin)+$parts -join ';'), 'User')

# Stable defaults (override per-launch on the command line)
[Environment]::SetEnvironmentVariable('LLAMA_ARG_N_GPU_LAYERS','99','User')
[Environment]::SetEnvironmentVariable('LLAMA_ARG_CACHE_TYPE_K','q8_0','User')
[Environment]::SetEnvironmentVariable('LLAMA_ARG_CACHE_TYPE_V','turbo3','User')
[Environment]::SetEnvironmentVariable('LLAMA_ARG_N_PARALLEL','1','User')
[Environment]::SetEnvironmentVariable('LLAMA_ARG_PORT','8080','User')
```

> **Note:** `LLAMA_ARG_*` env vars are read by the server at launch. They're flaky across already-open terminals — **prefer passing flags explicitly** (especially `--path` and `--mmproj`). Always open a **new terminal** after changing User-scope vars.

---

## 6. Deploying a Model

General form:

```powershell
llama-server -m "<model.gguf>" -c <context> [-ngl 99] `
  --cache-type-k q8_0 --cache-type-v turbo3 `
  [--cpu-moe | -ncmoe N]  [--mmproj "<projector.gguf>"] `
  --path "C:\Users\Sanjeev Solanki\turboquant\ui-fixed" --port 8080
```

| Flag | Purpose |
|---|---|
| `-m` | model GGUF path |
| `-c` | context window (tokens) |
| `-ngl 99` | offload all layers to GPU (experts pulled back by `--cpu-moe`/`-ncmoe`) |
| `--cache-type-k q8_0 --cache-type-v turbo3` | TurboQuant KV cache |
| `--cpu-moe` / `-ncmoe N` | MoE expert offload (MoE models only) |
| `--mmproj` | vision/audio projector (enables image input) |
| `--path ...ui-fixed` | serve the scroll-fixed web UI (see §10) |
| `--port 8080` | server port → `http://127.0.0.1:8080` |

Open the UI at **`http://127.0.0.1:8080/?v=N`** (the `?v=N` query bypasses browser cache — see §10).

---

## 7. Model Catalog & Best Use

All models are unsloth GGUF, `UD-Q4_K_XL` quant, stored in `C:\Users\Sanjeev Solanki\turboquant\`.

### Gemma 4 12B (dense)
- **File:** `gemma-4-12B-it-qat-UD-Q4_K_XL.gguf` (6.72 GB) · **mmproj:** `mmproj-gemma-12B-F16.gguf` (0.16 GB)
- **Context:** 128k native · **Vision:** ✅ · **Runs:** fully on GPU (`-ngl 99`)
- **Perf:** ~1240 tok/s prefill, ~35–40 tok/s decode at short context. Decode decays *gently with actual fill* (verified, turbo3 V cache): **35.6 @6k → 33.9 @10k → 26.9 @48k tok/s**. A big `-c` is "free" until you fill it — short chats stay at full speed; you just get headroom to go long.
- **⚠️ Thinking model — disable it for chat.** It emits a reasoning trace before answering, so a simple Q&A takes **~10 s** even at 35 tok/s. **`--reasoning-budget 0` cuts that to ~1.9 s (~6× faster to the answer)** — verified, identical answer quality, and it applies to the web UI too. A *system-prompt* "answer directly" does **NOT** work (the chat template hard-codes the thinking turn); only `--reasoning-budget 0` / `-rea off` / per-request `"chat_template_kwargs":{"enable_thinking":false}` (needs `--jinja`) do. Turn thinking back **on** for hard reasoning/math.
- **⚠️ Long context needs turbo3, not q8.** At 48k fill, q8 V cache spills and collapses to **1.8 tok/s**; turbo3 holds **26.9**. Always use `-ctv turbo3` for long context on 8 GB (q8 is fine only at short context).
- **🚀 MTP speculative decoding — ~2× faster chat (verified, lossless).** Gemma-4 has a Multi-Token-Prediction drafter head that accelerates *novel* generation (real chat, not just prompt-echo like n-gram lookup). Merged upstream 2026-06-07 (PR #23398) and **works in our build** via `--spec-type draft-mtp`. Verified same-prompt, thinking off: **code 37.5→75.0 (2.0×, 71% accept), bash 37.4→61.1 (1.6×), prose 37.7→45.4 (1.2×)** tok/s. Costs **+0.47 GB** VRAM for the drafter; output is identical (spec decoding). Drafter GGUF: `gemma-lab\mtp-gemma-4-12B-qat-Q8_0.gguf` (from `Janvitos/gemma-4-12B-it-qat-assistant-MTP-Q8_0-GGUF`; **must match the qat target**). Caveats: helps *generation* not prefill; keep `-c` modest (8k–32k) since the drafter eats headroom — drop `-md` for max-context work; gain is content-dependent (code≫prose). **Note:** MTP does **not** help Qwen3.6-35B-A3B (RTX-3090/Ampere benchmark: no net gain — 3B active is already too cheap to speculate on); it's a *dense*-model win.
- **Best for:** fast general use, long-context document/codebase reading, agent loops
```powershell
# A) Verified fast + long-context sweet spot: full offload + turbo3 + thinking off
llama-server -m "C:\Users\Sanjeev Solanki\turboquant\gemma-4-12B-it-qat-UD-Q4_K_XL.gguf" -c 120000 --mmproj "C:\Users\Sanjeev Solanki\turboquant\mmproj-gemma-12B-F16.gguf" --cache-type-k q8_0 --cache-type-v turbo3 -ngl 99 -fa on --jinja --reasoning-budget 0 --path "C:\Users\Sanjeev Solanki\turboquant\ui-fixed"

# B) Fastest CHAT: adds MTP (~2× decode) + thinking off. Keep -c modest (drafter uses +0.47 GB).
llama-server -m "C:\Users\Sanjeev Solanki\turboquant\gemma-4-12B-it-qat-UD-Q4_K_XL.gguf" -md "C:\Users\Sanjeev Solanki\gemma-lab\mtp-gemma-4-12B-qat-Q8_0.gguf" --spec-type draft-mtp --spec-draft-n-max 4 -ngl 99 -c 8192 -fa on --cache-type-k q8_0 --cache-type-v turbo3 --jinja --reasoning-budget 0 --path "C:\Users\Sanjeev Solanki\turboquant\ui-fixed"
```
> If a huge single paste OOMs the prefill (≈350 MB headroom at `-c 120000`), add `-ub 256` or drop to `-c 65536`. Need >128k? Use the **26B-A4B MoE** (256k native).
> **Fastest chat = config B + thinking off:** answer starts in ~2 s (vs ~10 s) *and* streams ~2× faster.

### Gemma 4 26B-A4B (MoE, ~4B active)
- **File:** `gemma-4-26B-A4B-it-qat-UD-Q4_K_XL.gguf` (13.27 GB) · **mmproj:** `mmproj-gemma-26B-F16.gguf` (1.11 GB)
- **Layers:** 30 · **Context:** 256k native · **Vision:** ✅ · **Runs:** expert offload
- **Perf:** ~33 tok/s decode at `-ncmoe 21`
- **⚡ Speculative decoding: none helps here — use plain decode.** No DFlash draft exists for gemma-qat (DFlash is Qwen-Coder-only, §7). **ngram tested & rejected (2026-08-12):** on copy-heavy tasks (annotate + verbatim find-replace) it was **net-negative — 30.7 → 24 tok/s, acceptance only 5–16%** (well below the ~40–50% spec break-even). Root cause: chat/instruct models **don't emit byte-verbatim copies** (they reformat/preamble/re-fence), so ngram's verbatim lookup rarely fires; `n-max` 8 vs 16 made no difference (identical 86/546). The quantprobe "ngram 2–5.8× on code" claim does **not** reproduce on this stack. ngram *might* help base/non-chat models that regurgitate or agentic loops echoing large tool output — none of this catalog. **For no-draft models (gemma, Qwen-VL, Bonsai): plain decode is optimal.**
- **Long context (verified 2026-07-14, `-ncmoe 21 -b 1024 -ub 1024`):** loads at **180k (7839 MiB)** and **250k (7977 MiB)**. With a ~28k prompt: **180k → 829 t/s prefill / 27.5 tok/s decode**; **250k → 333 t/s / 28.0 tok/s**. Decode does **not** degrade with window size. **Use `-ctv turbo3`, not q8** — at 180k q8 sat at 8001/8192 MiB and prefill choked at **336 t/s vs turbo3's 829 t/s (2.5×)**. Batch flags `-b 1024 -ub 1024` used throughout (borrowed from a public 4060 writeup; not yet A/B'd on Ampere).
- **🚨 CRITICAL — "allocated" ≠ "filled".** Those numbers are a **~28k prompt inside a large allocated window**. When the context is *actually filled*, prefill **collapses**: filling toward ~242k ran at **~22 tok/s (15× slower)** — ingesting 200k tokens would take **~2.5 hours**. **Practical usable ceiling ≈ 129k**, not the 250k that loads. Public "250k on 8 GB" claims measure allocation, not occupancy — **size `-c` to what you'll actually fill.**
- **Accuracy at depth is fine** — needle-in-haystack **PASSED at 7.6k / 64k / 129k** with turbo3 KV. The long-context limit here is **throughput, not correctness**.
- **Best for:** smartest general answers, broad knowledge, nuanced writing
```powershell
# Everyday (64k):
llama-server -m "C:\Users\Sanjeev Solanki\turboquant\gemma-4-26B-A4B-it-qat-UD-Q4_K_XL.gguf" -c 64000 -ncmoe 21 --mmproj "C:\Users\Sanjeev Solanki\turboquant\mmproj-gemma-26B-F16.gguf" --cache-type-k q8_0 --cache-type-v turbo3 -ngl 99 --path "C:\Users\Sanjeev Solanki\turboquant\ui-fixed"

# Long context (~129k usable ceiling; turbo3 is what makes prefill fast):
llama-server -m "C:\Users\Sanjeev Solanki\turboquant\gemma-4-26B-A4B-it-qat-UD-Q4_K_XL.gguf" -c 130000 -ncmoe 21 -b 1024 -ub 1024 --cache-type-k q8_0 --cache-type-v turbo3 -ngl 99 --path "C:\Users\Sanjeev Solanki\turboquant\ui-fixed"
```

### Qwen3-Coder-30B-A3B (MoE, ~3B active) — **coding**
- **File:** `Qwen3-Coder-30B-A3B-Instruct-UD-Q4_K_XL.gguf` (16.45 GB) · **No vision**
- **Layers:** 48 · **Context:** 256k native (rope base 10M, no YaRN needed)
- **Best for:** writing/refactoring/debugging code, fill-in-the-middle, repo-level tasks
- **🚀 DFlash speculative decoding — ~1.4× on coding (verified 2026-07, re-confirmed 2026-08-12 on tip `2168b0cd8`, lossless).** Needs the rebuilt binary (has `--spec-type draft-dflash`). Same-prompt coding test: **30.1 → 41.5–43 tok/s (1.38–1.40×), 85–86% draft acceptance**, identical output.
- **⚙️ Optimal config is already what's below — verified maxed (2026-08-12):** `-ncmoe 31` + `--cache-type-v turbo3` = **43 tok/s / 1.40× / 85%** on a rested machine. Every other lever tested and rejected:
  - **`-ncmoe` sweep (31→22):** 31 is optimal. At `-ncmoe 31` the model fills **dedicated** VRAM exactly (7983/8192). **Lowering `-ncmoe` does NOT help — it silently overflows into Windows *shared system RAM* (no OOM error!) and collapses** (43→30→28→22 tok/s as you go 31→28→26→24). The "lower N = faster" rule only holds until VRAM fills, and here it's already full at 31. Higher N underuses the GPU. **Watch for this trap: a config that "loads fine" but runs at half speed is spilling to shared memory** — check `nvidia-smi` shared/dedicated split.
  - **turbo4 V-cache: rejected.** Frees only **16 MiB** (this model is GQA, tiny V-cache), and is *slower + less accurate* even at the same `-ncmoe 31` (**37 vs 43 tok/s, acc 75% vs 85%**) — the aggressive V quant degrades KV quality → lower draft acceptance. **Keep turbo3 V for DFlash.**
  - ⏱️ **Benchmark only on a rested machine** — see the heat-soak lesson in §4; right after builds DFlash reads ~0.7× (net-negative) and looks broken when it isn't. DFlash drafts a **16-token block** the target verifies in one pass; its high acceptance on predictable code **overcomes the MoE block-verification penalty** — where **MTP gave ~0** on this same A3B. Draft GGUF: `gemma-lab\minicpm-lab\qwen3coder-dflash-draft-Q8_0.gguf` (0.51 GB, from `AtomicChat/Qwen3-Coder-30B-A3B-DFlash-GGUF`). **⚠️ Coding/predictable output only** — on chat/creative, acceptance drops and DFlash breaks even or *loses*; use plain decode there. Costs **+0.5 GB VRAM**. **⚠️⚠️ The draft must match the EXACT target** — a mismatched draft gives ~0% acceptance and is **slower than baseline**. Verified: the community `williamliao/gemma-4-12B-it-DFlash` draft against our `gemma-4-12B-it-**qat**` target scored **0% (3/1482 accepted), 37.9 → 23.2 tok/s (1.6× *slower*)** — the QAT target's distribution diverges from the draft's non-QAT training target. Only use a draft trained for your precise model (the AtomicChat Qwen-coder draft matches; **no matching gemma-qat DFlash draft exists**, so DFlash is Qwen-coder-only here).
```powershell
# Plain
llama-server -m "C:\Users\Sanjeev Solanki\turboquant\Qwen3-Coder-30B-A3B-Instruct-UD-Q4_K_XL.gguf" -c 65536 -ncmoe 31 --cache-type-k q8_0 --cache-type-v turbo3 -ngl 99 --path "C:\Users\Sanjeev Solanki\turboquant\ui-fixed"

# DFlash (~1.4× on coding): add the draft + spec flags
llama-server -m "C:\Users\Sanjeev Solanki\turboquant\Qwen3-Coder-30B-A3B-Instruct-UD-Q4_K_XL.gguf" -md "C:\Users\Sanjeev Solanki\gemma-lab\minicpm-lab\qwen3coder-dflash-draft-Q8_0.gguf" --spec-type draft-dflash --kv-unified -c 16384 -ncmoe 31 --cache-type-k q8_0 --cache-type-v turbo3 -ngl 99 -fa on --jinja --path "C:\Users\Sanjeev Solanki\turboquant\ui-fixed"
```

### Qwen3-VL-8B (dense) — **fast vision**
- **File:** `Qwen3-VL-8B-Instruct-UD-Q4_K_XL.gguf` (4.80 GB) · **mmproj:** `mmproj-qwen3vl-8B-F16.gguf` (1.08 GB)
- **Context:** 256k native · **Vision:** ✅ · **Runs:** fully on GPU
- **Perf (verified):** `-c 32768 --no-mmproj-offload` → **~40 tok/s**, clean (6.6 GB dedicated, no spill), stable. **This is the fastest vision model in the set.**
- **⚠️ Gotcha:** at `-c 65536` it *spills* (dense 8B's KV at 65k ≈ 3.4 GB + the 1 GB projector overflows 8 GB) — and dense spill is bad. Fix: cap context (`-c 32768`) **and** move the projector to CPU (`--no-mmproj-offload`, frees ~1 GB; only slows one-time image encoding, not decode).
- **Best for:** quick image understanding, OCR, screenshots — low latency
```powershell
llama-server -m "C:\Users\Sanjeev Solanki\turboquant\Qwen3-VL-8B-Instruct-UD-Q4_K_XL.gguf" -c 32768 --mmproj "C:\Users\Sanjeev Solanki\turboquant\mmproj-qwen3vl-8B-F16.gguf" --no-mmproj-offload --cache-type-k q8_0 --cache-type-v turbo3 -ngl 99 --path "C:\Users\Sanjeev Solanki\turboquant\ui-fixed"
```

### Qwen3-VL-30B-A3B (MoE) — **best vision**
- **File:** `Qwen3-VL-30B-A3B-Instruct-UD-Q4_K_XL.gguf` (16.50 GB) · **mmproj:** `mmproj-qwen3vl-30B-F16.gguf` (1.01 GB)
- **Layers:** 48 · **Context:** 256k native · **Vision:** ✅ · **Runs:** expert offload
- **Perf:** **Use `-ncmoe 42` (recommended default)** — clean, no spill: ~22 tok/s cold, ~15 tok/s at 20k context, and **stable** through long sessions. `-ncmoe 34` benchmarks faster *cold* (26.8 tok/s) but **degrades under sustained use** — its ~1.8 GB spill causes WDDM memory thrashing that decays decode to ~8 tok/s as the conversation grows. Treat 34 as a cold-start benchmark only; run 42 for real work. The 1 GB vision projector makes this model tighter than the text coder, so it needs a higher `-ncmoe`.
- **Best for:** higher-quality vision + reasoning over images/documents
```powershell
llama-server -m "C:\Users\Sanjeev Solanki\turboquant\Qwen3-VL-30B-A3B-Instruct-UD-Q4_K_XL.gguf" -c 65536 -ncmoe 34 --mmproj "C:\Users\Sanjeev Solanki\turboquant\mmproj-qwen3vl-30B-F16.gguf" --cache-type-k q8_0 --cache-type-v turbo3 -ngl 99 --path "C:\Users\Sanjeev Solanki\turboquant\ui-fixed"
```

### 🏆 Ornith-1.5-35B-A3B (MoE, ~3B active) — **the all-rounder / preferred general + coding + agentic + vision** (added 2026-08-19)
- **File:** `Ornith-1.5-35B-A3B-Q4_K_M.gguf` (20.4 GB, `bartowski`) · **mmproj:** `mmproj-Ornith-1.5-35B-A3B-f16.gguf` (0.8 GB). Both in `turboquant\`. A **fine-tune of Qwen3.6-35B-A3B** by `ornith-ai` (their 1.0 had **3.9M downloads**); RL "self-improvement loop." Same 35B-A3B footprint as the base.
- **Verified 2026-08-19 (our objective graders, not their card):** tool-calling **5/5** · reasoning **8/8** (beats base Qwen3.6's 7/8) · algorithms **16/16** · hard-coding spreadsheet **28/28** (Qwen3-Coder got 9/28) · **bug-fix / SWE-proxy 21/21** — *fixes the mutation-aliasing bug Qwen3-Coder misses* (`bugfix_bench.py`). Vision **2/3** (misread one OCR digit — a touch weaker than base).
- **Perf:** optimal **`-ncmoe 32` → ~38 tok/s DFlash / 71% acceptance.** Your existing z-lab Qwen3.6 DFlash draft (`Qwen3.6-35B-A3B-DFlash-Q8_0-tqfix.gguf`) **works on it unchanged** — the fine-tune didn't drift enough to break the draft.
- **Long context (VERIFIED by deep-fill + needle retrieval on 8 GB):**
  - **64k** — filled 51,909 tok, needle @ end **PASS**, prefill 508 t/s / decode 24.3 t/s, VRAM 4.9 GB (`-ncmoe 36`).
  - **128k** — filled 102,536 tok, needle @ ~102k **PASS**, prefill 464 t/s / decode 17.8 t/s, VRAM **4.7 GB** (`-ncmoe 38`, no DFlash). Still huge headroom → **~180k likely fits** (native max 256k; KV ~28 KB/tok is very light).
  - **Trade-off:** deeper context needs more `-ncmoe` offload → slower decode (38 → 24 → 18 t/s at 16k → 52k → 102k). Usable long-context, not fast long-context. Use DFlash `-ncmoe 32` for short/fast coding; drop DFlash + raise `-ncmoe` + raise `-c` for whole-codebase reasoning.
- **⚠️ Heavy thinking model = slow wall-clock** (spreadsheet took ~8 min). For snappy interactive use add **`--reasoning-budget 0`** (verified: answers directly + correctly, no reasoning preamble).
- **The "79% SWE-bench" claim:** can't be directly confirmed (no repo-level harness here), but **every proxy passes — NOT falsified** (unlike Nanbeige's GPQA-87). 21/21 bug-fix + 28/28 hard-coding + 5/5 tools = a genuinely strong coder/agent, not an inflated card.
- **✅ Use it DIRECTLY — skip the hybrid pipeline.** Because it's good at *both* reasoning and coding, the plan→code→integrate hybrid is pure overhead: the single-model hybrid still hit 28/28 but took **2531 s** vs ~408 s just asking it directly. The hybrid only pays off bridging a *fast-weak coder + slow-strong thinker*; Ornith is both.
- **Best for:** the **new default** — general + reasoning + coding + agentic + vision in one. Beats base Qwen3.6 on reasoning, out-fixes Qwen3-Coder on the aliasing bug. Keep **Qwen3-Coder only** for when you want raw speed on routine code (Ornith is slower due to thinking).
```powershell
# Default: text/coding with DFlash (~38 t/s). Same draft as base Qwen3.6.
& "C:\Users\Sanjeev Solanki\turboquant\src\build\bin\Release\llama-server.exe" -m "C:\Users\Sanjeev Solanki\turboquant\Ornith-1.5-35B-A3B-Q4_K_M.gguf" -md "C:\Users\Sanjeev Solanki\gemma-lab\minicpm-lab\Qwen3.6-35B-A3B-DFlash-Q8_0-tqfix.gguf" --spec-type draft-dflash --kv-unified -ncmoe 32 -c 16384 -ngl 99 -fa on --cache-type-k q8_0 --cache-type-v turbo3 --jinja --path "C:\Users\Sanjeev Solanki\turboquant\ui-fixed" --port 8080
# Snappy (thinking off): add  --reasoning-budget 0   (drop -md/--spec-type for max context)
# Vision: swap -md/spec flags for  --mmproj "C:\Users\Sanjeev Solanki\turboquant\mmproj-Ornith-1.5-35B-A3B-f16.gguf" --no-mmproj-offload
```

### Qwen3.6-35B-A3B (MoE) — **fastest large model + vision**
- **File:** `Qwen3.6-35B-A3B-UD-Q4_K_XL.gguf` (20.8 GB, unsloth) · **mmproj:** `mmproj-Qwen3.6-35B-A3B-BF16.gguf` (0.84 GB). Both in **`turboquant\`** (consolidated 2026-08-13 after LM Studio was uninstalled — everything is now app-independent under `turboquant\`).
- **Arch:** `qwen35moe` · **Layers:** 40 · **Experts:** 256 (8 active/token, ~3B active) · **Context:** 262k native · **Attention:** GQA (2 KV heads → tiny KV cache) · **Vision:** ✅
- **Perf (verified 2026-06-24):** **Use `-ncmoe 32` (recommended)** — clean, no spill: **~32 tok/s decode, ~356 tok/s prefill, 6.4 GB** (≈1.8 GB headroom for image tokens / long context). `-ncmoe 34` is even safer (5.5 GB, ~31 t/s). **Avoid `-ncmoe 28`** — 35 t/s cold but sits at **8.0 GB idle**, so vision input or context growth tips it into WDDM spill (the §9 "fast-cold-degrades-sustained" trap). Decode is nearly flat across the range, so take the headroom, not the knee.
- **🚀 DFlash speculative decoding — WORKS here (enabled 2026-08-13), ~1.19× (lossless).** `z-lab` publishes a DFlash draft for this model; verified: **plain 32.3 → DFlash 38.6 tok/s at `-ncmoe 34` (71% accept, 7851 MiB)**. Use **`-ncmoe 34` for DFlash** (not 32 — the draft's KV eats the headroom and 32 spills to 33.5 t/s). Base: `unsloth/Qwen3.6-35B-A3B-GGUF` (UD-Q4_K_XL, in `turboquant\`) or the LM-Studio Q4_K_M above. Draft: `gemma-lab\minicpm-lab\Qwen3.6-35B-A3B-DFlash-Q8_0-tqfix.gguf`. **⚙️ The community draft (`abhinand/…-DFlash-GGUF`) does NOT load as-is** — it uses newer mainline DFlash names; needs 3 remaps to the fork's schema, done by `turboquant\patch_dflash_draft.py`: (1) metadata `dflash.target_layer_ids`→`dflash.target_layers`, (2) tensor `hidden_norm.weight`→`enc.output_norm.weight`, (3) metadata `dflash.mask_token_id`→`tokenizer.ggml.mask_token_id` (missing this = **zero-draft**, `mask_token_id=-1`). Re-run that script on any mainline-converted DFlash draft to make it fork-compatible.
  - **Refines the §7-Gemma MTP note:** that note says spec decoding gave *no* gain on this model — but that was a 24 GB RTX-3090 where it fits on-GPU. On **your 8 GB with `-ncmoe` offload the target forward is expensive, so DFlash *does* pay off (1.19×)**. Spec-decode benefit is **hardware/offload-dependent**, not a fixed model property.
  - ⚠️ **Duplicate on disk:** the unsloth UD-Q4_K_XL (~20 GB, `turboquant\`, downloaded for the DFlash setup) and the LM-Studio Q4_K_M (~21 GB, cache) are the same model — keep one.
- **Best for:** the strongest local reasoning + vision in the set, long context; beats the viral Gemma-26B numbers (25+/250+) at ~32/~356 on the same 8 GB. **With DFlash, ~38.6 t/s for text** — the fastest capable general+vision option here.
- **Quality verified (2026-08-13, DFlash on = lossless):** hard-reasoning **7/8** (only miss was a grader `<answer>`-tag extraction artifact, not a wrong answer); **vision OCR PASS** — read an invoice card exactly (`invoice=4471, total=312.50, due=2026-09-01`). Good output, not just fast.
- **NVFP4 (`nvidia/Qwen3.6-35B-A3B-NVFP4`) — not worth it on this box (investigated 2026-07).** NVFP4 tensor-core acceleration is **Blackwell-only (sm_100+)**; this GPU is Ampere (**8.6**), so NVFP4 would give *only* memory savings, no speed — it'd tie/lose to this Q4_K_M GGUF. Also our turboquant build lacks the NVFP4 type (`llama-quantize` has MXFP4=38, not NVFP4=40 — merged upstream after our fork's base; rebuilding would cost the turbo3 KV cache), and the HF NVFP4 checkpoint doesn't convert cleanly to GGUF. **Q4_K_M via `-ncmoe` is the correct way to run this model here.** ➡️ **Future-hardware TODO:** on a Blackwell box (RTX 5090 / DGX-Spark GB10) NVFP4 *beats* Q4_K — benchmark it there.
```powershell
llama-server -m "C:\Users\Sanjeev Solanki\turboquant\Qwen3.6-35B-A3B-UD-Q4_K_XL.gguf" -c 64000 -ncmoe 32 --mmproj "C:\Users\Sanjeev Solanki\turboquant\mmproj-Qwen3.6-35B-A3B-BF16.gguf" --no-mmproj-offload --cache-type-k q8_0 --cache-type-v turbo3 -ngl 99 --path "C:\Users\Sanjeev Solanki\turboquant\ui-fixed"
```

### 🪶 Qwen3.8-2B-Distill — **the featherweight long-context reasoner** (added 2026-08-19)
- **File:** `Qwen3.8-2B-Q8_0.gguf` (2.08 GB, `empero-ai/Qwen3.8-2B-Distill-GGUF`). Base **Qwen3.5-2B**, distilled from Qwen3.8-Max (2.4T) on ~30k CoT traces. Thinking model, arch `qwen35`. **Card is honest** — reasoning/math only, explicitly *no code training*.
- **Verified 2026-08-19:** reasoning (hard_eval) **7/8 → effectively 8/8** (the miss was the LaTeX `\dfrac{1}{3}` grader artifact) — **matches the 4B distills AND Ornith-35B on reasoning, from a 2B.** Coding (bench) **8/16** (weak, as advertised — LIS 1/5, Manacher 2/6). **117 tok/s**, **VRAM 2.3 GB**.
- **🚀 Best long-context-per-GB in the lineup.** Light KV (**17.5 KB/token** — 2 KV heads, 25 layers) + 2.3 GB weights → fits **128k comfortably** (~4.9 GB total) and **256k native allocates** (~7.1 GB, thin compute headroom — verify at extreme fills). Ironically the *smallest* model gets the *biggest* usable window: the 4B distill capped at ~32k, this does ~128k+. And it's fast, so filling long context is cheap (unlike the big MoEs that crawl when filled).
- **Best for:** long-document reasoning/Q&A/summarization on a budget · fast math/logic · a **triage/router first-pass** before escalating to Ornith · **running *alongside* other GPU work** (2.3 GB leaves ~5.5 GB free) — e.g. the **Paper2Code enrichment/reasoning pass co-resident with `nomic-embed`** for hybrid search.
- **Not for:** coding/agentic (→ Ornith/Qwen3-Coder) · vision (no mmproj) · genuinely hard/frontier reasoning (2B capacity wall — escalate to Ornith).
```powershell
& "C:\Users\Sanjeev Solanki\turboquant\src\build\bin\Release\llama-server.exe" -m "C:\Users\Sanjeev Solanki\turboquant\Qwen3.8-2B-Q8_0.gguf" -c 131072 -ngl 99 -fa on --cache-type-k q8_0 --cache-type-v turbo3 --jinja --path "C:\Users\Sanjeev Solanki\turboquant\ui-fixed" --port 8080
```

### ⚡ MiMo-V2.6-Distill-Qwen-9B (dense) — **fast all-GPU coder + fixer** · the `--reasoning-budget 8000` model (added 2026-09-27, verdict revised 2026-10-03)
- **File:** `MiMo-V2.6-Distill-Qwen-9B-Q4_K_M.gguf` (5.84 GB, `bartowski`) · **mmproj:** `mmproj-MiMo-V2.6-Distill-Qwen-9B-f16.gguf` (0.92 GB). Both in `turboquant\`. **Qwen3.5-9B** SFT'd on Xiaomi MiMo-V2.6 (the 1T-A42B flagship) outputs across coding/agentic/visual-coding/cybersec. Thinking model, arch loads on turboquant `b10465` unchanged (no rebuild). Xiaomi's card claims SWE-Pro **32.0 → 44.6** over base.
- **🎯 THE key knob — bounded thinking (`--reasoning-budget 8000`).** This model is extremely sensitive to the thinking cap; get it right and a 9B codes like a much bigger model. Verified sweep (algorithms / hard spreadsheet):
  - `0` (off): 13/16 · 3/28 — undercooked, *wrong*
  - `3000`: 11/16 · 9/28 — still undercooked
  - **`8000` (sweet spot): 16/16 (Manacher 6/6) · 23/28** — both `finish=stop`, 80–165 s
  - unlimited (`-1`): 11/16 · 0/28 — *rambles then truncates mid-code*
  - Too little → wrong; too much → truncates. **~8000 is Goldilocks.** Needs `-c ≥ 40960` so thinking + the (large) code output both fit.
- **Verified 2026-09-27/10-03 (our graders, not the card):** **bug-fix / SWE-proxy 21/21** (ties Ornith, catches the mutation-aliasing bug) · **algorithms 16/16** · **hard spreadsheet 23/28** (Qwen3-Coder 9/28, Ornith 28/28) — *all at budget 8000*. Vision **2/3** (invoice ✓ + date ✓, misread `312.50` → `$31250`).
- **Perf:** **dense = fully on GPU, no `-ncmoe`.** **47.7 tok/s decode** (faster than Ornith's 38), **1540 tok/s prefill**, VRAM 5.8 GB @ `-c 16384` (6.1 GB @ `-c 40960`). Its clear win over Ornith on speed + simplicity.
- **Context (VERIFIED deep-fill + needle on 8 GB):** `-c 32768` → filled **30,814 tok, needle PASS**, prefill 1540 / decode 37.6 t/s, VRAM only **6.2 GB** → headroom for **~48–64k**. (Poster hit 262k on 12 GB; on 8 GB the KV caps it lower.) Dense holds speed at depth better than the offloaded MoEs.
- **Best for:** a **fast lightweight coder** — real greenfield algorithms + mid-size builds (16/16, 23/28), bug-fixing/repo edits (21/21), and long-context reading — all **all-GPU at 47 t/s** with no offload juggling. The quick coder you reach for when Ornith's wall-clock (thinking + offload) is overkill.
- **Still prefer Ornith for:** the *hardest* from-scratch builds (28/28 vs 23/28 — 5 recursive/live-update edge cases still fall) and best vision (3/3 vs 2/3). MiMo now sits **just under** Ornith on capability but **well above on speed** — a genuine second coder, not merely a fixer.
```powershell
# CODING default — bounded thinking is mandatory. -c 40960 so think+code both fit.
& "C:\Users\Sanjeev Solanki\turboquant\src\build\bin\Release\llama-server.exe" -m "C:\Users\Sanjeev Solanki\turboquant\MiMo-V2.6-Distill-Qwen-9B-Q4_K_M.gguf" -ngl 99 -c 40960 -fa on --jinja --reasoning on --reasoning-budget 8000 --temp 0.6 --top-p 0.95 --top-k 20 --min-p 0.0 --cache-type-k q8_0 --cache-type-v q8_0 --path "C:\Users\Sanjeev Solanki\turboquant\ui-fixed" --port 8080
# Snappy chat (no thinking): --reasoning-budget 0   ·   Long-context read: drop to -c 32768   ·   Vision: add  --mmproj "C:\Users\Sanjeev Solanki\turboquant\mmproj-MiMo-V2.6-Distill-Qwen-9B-f16.gguf" --no-mmproj-offload
```

### ⚡ Bonsai-27B (1-bit Qwen3.6-27B) — **smartest model that fits FULLY on 8 GB** · runs on the **PrismML fork only**
- **File:** `gemma-lab\minicpm-lab\bonsai-27b-Q1_0.gguf` (**3.80 GB**, `Q1_0` = 1.125 bits/weight) from `prism-ml/Bonsai-27B-gguf`. (A ternary build `prism-ml/Ternary-Bonsai-27B-gguf`, ~7 GB, claims 94.6% retention — not downloaded.)
- **⚠️ Runtime: PrismML fork ONLY** — `prismml-llama\build\bin\Release\llama-server.exe`, **port 8081**. turboquant **crashes** on it (`unknown type turbo2` — quant-ID collision). See §4 "Two separate llama.cpp environments". **Clear turbo env vars first** or it errors `Unsupported cache type: turbo3`:
  `Get-ChildItem Env:LLAMA_ARG_* | ForEach-Object { Remove-Item "Env:$($_.Name)" }`
- **📦 Binary: `version: 1 (9ca265a)` = release `prism-b9599-9ca265a` (2026-08-12).** **No-build path exists** — the fork now ships **prebuilt Windows CUDA 12.4 bundles** on its GitHub releases: `gh release download prism-b9599-9ca265a --repo PrismML-Eng/llama.cpp --pattern "llama-prism-*-win-cuda-12.4-x64.zip"`, unzip, done (works with the CUDA 12.4 runtime you already have; no need to compile the untrusted fork). The July build (`b9591`, commit `62061f9`) was replaced with this prebuilt; the old binaries are backed up at `prismml-llama\build\bin\Release_backup_b9591\` (revert = copy them back over `build\bin\Release\`).
- **⬆️ Updated to `b10685` (2026-09-17) for Bonsai-2** — the binary is now `version: 0.2.0-dev (build 10685, 7dffb158d)`. **Required** to load Bonsai-2's new `PTQ1_0` ternary format (added in b10666; not in b9599). Same no-build prebuilt path: `gh release download prism-b10685-7dffb15 --repo PrismML-Eng/llama.cpp --pattern "llama-prism-*-win-cuda-12.4-x64.zip"` (the very latest `b10687` is *missing* its Windows binary — use b10685). b9599 backed up at `Release_backup_b9599\`. **Bonsai-1 (`Q1_0`) still loads fine on b10685** despite the `prism-v7 Q2_0` format change (verified).
- **⬆️⬆️ Updated again to `b10777` (2026-10-16) for the Bonsai-2 small family (2B/4B/9B, Qwen3.5)** — those use GGUF arch **`dflash`** + `PQ2_0`, which **b10685 can't load**; the card cites `prism-b10776` as the floor. Binary now `version: 0.2.0-dev (build 10777, e3de71522)`. Same no-build path: `gh release download prism-b10777-e3de715 --repo PrismML-Eng/llama.cpp --pattern "llama-prism-*-win-cuda-12.4-x64.zip"` (the zip ships `ggml-cuda.dll`; CUDA runtime resolves from your system CUDA 12.4). **b10685 backed up at `Release_backup_b10685\`** (revert = copy back). **Bonsai-2-27B (`PTQ1_0`) still loads on b10777** (verified — no regression).
- **Arch:** `qwen35` dense · 64 layers · GQA (4 KV heads) · **native context 256k** · vision (mmproj available, not downloaded).
- **Perf (verified 2026-08-12, `b9599`):** **~33 tok/s, fully on GPU** — up from ~28 on `b9591` (**+17%**, clean same-state A/B; the new CUDA `Q1_0`/`Q2_0` byte-permute extraction kernels, PRs #104/#73). Bonsai is pure-GPU so this is thermal-independent (not `-ncmoe`-sensitive). VRAM by context (q8 KV): 8k→~4.6 GB · 32k→6.0 GB · **64k→7.1 GB (safe max)** · 96k→8.0 GB (**risky**, no prefill headroom). 256k is *not* reachable on 8 GB.
- **Accuracy (verified — the 1-bit quant did NOT hurt it):** coding **~16/16** — Manacher **6/6** (*beat* the full 12B coder's 1/6), merge 5/5, LIS truncated-not-wrong. Hard reasoning **7/8** — got the bat-&-ball trap, 2-child conditional probability, log-differentiation of xˣ, Gaussian integral, 3599=59×61. **Every failure was token-cap truncation, never a wrong answer** → validates the ~89.5%-retention claim. **Re-verified on `b9599` (2026-08-12): 8/8** (the prior 8th miss was truncation, not present this run) — confirms the new CUDA kernels are lossless (faster, output unchanged).
- **⚠️ Heavy thinking model; fork has NO `--reasoning-budget`/`--jinja`.** It always reasons (~570 tokens into `reasoning_content`) before a concise answer → slow to *reach* answers, and returns **empty content if `max_tokens` < reasoning length**. To minimize thinking:
  - **Best — assistant prefill:** send `{"role":"assistant","content":"Answer:"}` → skips thinking, **~2 s vs 20 s (10×)**.
  - Concise system prompt trims the *final* answer only; pair with **`max_tokens ≥ 2000`** to avoid empty replies.
- **Best for:** the *smartest* model that fits **fully on GPU** on 8 GB (a 27B in 5–7 GB) — quality coding/reasoning when you can tolerate slow, verbose thinking. **Caveats:** separate untrusted fork to maintain; small-sample testing (89.5% ⇒ degradation exists somewhere I didn't hit); ~28 tok/s + verbose = slow effective throughput.
```powershell
# PrismML fork, port 8081, 64k safe context. CLEAR turbo LLAMA_ARG_* env vars first (see §4).
& "C:\Users\Sanjeev Solanki\prismml-llama\build\bin\Release\llama-server.exe" -m "C:\Users\Sanjeev Solanki\gemma-lab\minicpm-lab\bonsai-27b-Q1_0.gguf" -ngl 99 -c 65536 --cache-type-k q8_0 --cache-type-v q8_0 --port 8081
```

### 🌲 Bonsai-2-27B (ternary Qwen3.8-27B) — **Ornith-tier coder that fits FULLY on 8 GB + sharp vision** · PrismML fork (added 2026-09-18, verdict upgraded 2026-10-11)
- **File:** `Ternary-Bonsai-2-27B-PTQ1_0.gguf` (5.5 GB, `prism-ml/Ternary-Bonsai-2-27B-gguf`) · **mmproj:** `Ternary-Bonsai-2-27B-mmproj-Q8_0.gguf` (0.63 GB). Both in `gemma-lab\minicpm-lab\`. **Ternary {−1,0,+1} + FP16 group scaling (1.76 bpw), `PTQ1_0` format** — **needs PrismML `b10685`+** (see §4). Base **Qwen3.8-27B** (the *dense* model), claims 98.2% retention. Repo since our test got **docs-only updates** (reasoning-effort/known-issues guidance) — weights unchanged, no re-download.
- **🚀 It redeems the rejected dense Qwen3.8-27B** (see the ⛔ entry below): that model was 2.8 tok/s at Q4 (16.7 GB, CPU-spilled). Bonsai-2 quantizes it to 5.5 GB so it **fits FULLY on the 8 GB GPU (6.6 GB @ small ctx / 7.8 GB @ `-c 40960`, no offload) → ~25.7 tok/s (~9×).** Runs on port **8081**, PrismML fork, **clear `LLAMA_ARG_*` env first** (see §4).
- **🎯 THE key knob — `--reasoning-effort medium`.** It defaults to **`xhigh`**, which *overthinks and truncates* big code tasks (`low` is unsupported → silently reverts to xhigh). PrismML's own card flags this. Set `medium` + enough output room (`-c 40960`, `-n 16384`) and it codes at full strength. **Same overthinking-truncation trap as MiMo/Ornith — a config issue, never a capability wall.**
- **Verified 2026-10-11 (OFFICIAL tuning: `--reasoning-effort medium`, thinking-mode sampling temp 1.0 / top_p 0.95 / top_k 20 / min_p 0.05):** algorithms **16/16** (Manacher 6/6) · **bug-fix / SWE-proxy 21/21** · **hard spreadsheet 28/28** · reasoning 8/8 · **vision OCR 3/3** (read the invoice exactly — *better than Ornith*). **Ties Ornith's coding exactly, fully GPU-resident.** *(Untuned @ xhigh it was 10/16 + 0/28 — pure truncation, now disproven.)*
- **⚠️ Slow wall-clock:** thinking + PTQ1_0 being slow on Ampere (per card) → the 28/28 spreadsheet took ~298 s (~5 min). Correct, not fast. For snappy use drop to `--reasoning-effort medium` on small tasks or accept the latency on big ones.
- **Best for / vs the others:** **the strongest coder that fits *entirely* in VRAM** (no `-ncmoe` RAM offload) *and* the **sharpest vision** (3/3 > Ornith's 2/3). Reach for it over Ornith when you want the whole model GPU-resident (RAM fully free) with top coding + vision. **Ornith still wins on speed** (DFlash ~38 t/s vs ~26, and no fork/env juggling) and stays the general default; Bonsai-2 is the **GPU-resident heavyweight**. **vs Bonsai-1:** newer/stronger base (Qwen3.8 vs 3.6) + vision + agentic, now proven top-tier coding, but slower (26 vs 33 t/s) and bigger (5.5 vs 3.8 GB).
```powershell
# PrismML fork, port 8081. CLEAR turbo LLAMA_ARG_* env vars first (see §4). CODING: reasoning-effort medium is mandatory.
& "C:\Users\Sanjeev Solanki\prismml-llama\build\bin\Release\llama-server.exe" -m "C:\Users\Sanjeev Solanki\gemma-lab\minicpm-lab\Ternary-Bonsai-2-27B-PTQ1_0.gguf" -ngl 99 -c 40960 -fa on --jinja --reasoning on --reasoning-effort medium --temp 1.0 --top-p 0.95 --top-k 20 --min-p 0.05 --cache-type-k q8_0 --cache-type-v q8_0 --port 8081
# Vision: add  --mmproj "C:\Users\Sanjeev Solanki\gemma-lab\minicpm-lab\Ternary-Bonsai-2-27B-mmproj-Q8_0.gguf" --no-mmproj-offload   ·   Snappy chat: --reasoning-effort medium stays; drop -c to 8192
```

### 🐣 Bonsai-2 small family — 2B / 4B / 9B (ternary **Qwen3.5**) — **ultra-light vision + fixer models** · PrismML fork (added 2026-10-16)
- **Files** (all `prism-ml/Ternary-Bonsai-2-{2B,4B,9B}-gguf`, in `gemma-lab\minicpm-lab\`): PQ2_0 weights **0.52 / 1.15 / 2.42 GB** + `mmproj-Q8_0` **0.36 / 0.37 / 0.62 GB** (use Q8_0 mmproj — **BF16 crashes llama-server**). Base **Qwen3.5** (hybrid attention, 3 linear : 1 full → very light KV, 262k native). Added by PrismML 2026-10-15, expanding the family *downward* (the 27B is Qwen3.8).
- **⚠️ REQUIRES fork ≥ b10776** — GGUF arch is **`dflash`** (ships DFlash2 draft + MTP variants); `b10685` can't load it. **We updated the PrismML fork `b10685 → b10777`** (no-build prebuilt; b10685 backed up at `prismml-llama\build\bin\Release_backup_b10685\`). **27B still loads on b10777** (verified — no regression).
- **Verified 2026-10-16 (our graders; thinking bounded `--reasoning-budget 8000`, card sampling temp 1.0 / top_p 0.95 / top_k 20 / min_p 0.0 / `--repeat-last-n 64`; all `finish=stop`, NOT truncated):**
  - **9B** (VRAM 3.6 GB): bug-fix **21/21** · vision **3/3** (read 312.50 exactly) · algos 11/16 · spreadsheet 3/28
  - **4B** (VRAM 2.6 GB): bug-fix **21/21** (ties the 9B!) · vision 2/3 (misread year) · algos 11/16 · spreadsheet 3/28
  - **2B** (VRAM **1.2 GB**): bug-fix 18/21 · vision **3/3** · algos 7/16 · spreadsheet 0/28
- **🔑 The finding:** all three share the **base Qwen3.5 ceiling — great fixers + vision, weak greenfield coders** (bounded thinking did NOT rescue the spreadsheet → real capacity, not truncation). **Not a MiMo-9B replacement** (MiMo's coding SFT gives 16/16 + 23/28 off the *same* base). The ternary quant faithfully preserved a base that simply wasn't a strong from-scratch coder.
- **Best for (the new niche they open):** **ultra-light GPU-resident vision + bug-fixing sidecars.** **4B** = sweet spot (21/21 fix + vision in 2.6 GB — matches the 9B, going bigger buys nothing here). **2B** = shock value (3/3 vision + 18/21 fix in **1.2 GB**, leaves ~7 GB free → co-resident OCR/vision + light-fix alongside other GPU work). **Not for** from-scratch coding (→ MiMo/Ornith/Bonsai-2-27B).
```powershell
# e.g. 4B — fixer/vision, fully GPU-resident. PrismML fork, clear LLAMA_ARG_* first. BF16 mmproj crashes → use Q8_0.
& "C:\Users\Sanjeev Solanki\prismml-llama\build\bin\Release\llama-server.exe" -m "C:\Users\Sanjeev Solanki\gemma-lab\minicpm-lab\Ternary-Bonsai-2-4B-PQ2_0.gguf" -ngl 99 -c 40960 -fa on --jinja --reasoning on --reasoning-budget 8000 --temp 1.0 --top-p 0.95 --top-k 20 --min-p 0.0 --repeat-last-n 64 --cache-type-k q8_0 --cache-type-v f16 --port 8081
# Vision: add  --mmproj "...\Ternary-Bonsai-2-4B-mmproj-Q8_0.gguf" --no-mmproj-offload   ·   swap 4B→2B/9B as needed
```

### ✨ Spark-X2.5-4B — **best sub-9B coder + fast fork-free long-context featherweight** (added 2026-10-21)
- **File:** `Spark-X2.5-4B-Q8_0.gguf` (4.38 GB, `XHToken/Spark-X2.5-4B-GGUF`, in `turboquant\`) · also `Q4_K_M` (2.6 GB) for more context room. Dense **4B**, arch **`spark2_5`** (hybrid attention: sliding-window + full layers), native **1M context** claim, thinking model, Apache-2.0, by XHToken. Text-only (no vision).
- **⚠️ REQUIRES a current llama.cpp — the `spark2_5` arch is NOT in your Aug turboquant `b10465`** (fails: `unknown model architecture: 'spark2_5'`). Runs on **mainline llama.cpp `b11761`+** (verified; prebuilt win-cuda-12.4 from `ggml-org/llama.cpp` releases) or a turboquant rebuild to tip. No fork needed otherwise.
- **Verified 2026-10-21 (mainline b11761, bounded thinking `--reasoning-budget 8000`):** algorithms **12/16** (Manacher 2/6) · **bug-fix / SWE-proxy 20/21** · **hard spreadsheet 12/28** — *all `finish=stop`, real capability.* **Beats every sub-9B model, incl. ternary Bonsai-2-9B (3/28) and Bonsai-1 27B (11/28)**, on greenfield coding. Below MiMo-9B (23/28) and Ornith/Bonsai-2-27B (28/28).
- **Why it out-codes the Bonsai small family:** it runs at **Q8** (near-full precision); the Bonsai 2B/4B/9B are **1–2 bit ternary**, and that aggressive quant guts *greenfield* coding far more than bug-fixing (which stays ~21/21 everywhere).
- **Perf:** **57 t/s decode** (fastest in the set), 280 t/s prefill, **fully on GPU ~5.3 GB** @ `-c 32768`. No offload.
- **Long context (VERIFIED deep-fill + needle on 8 GB):** filled **63,478 tok @ `-c 131072`, needle PASS**, prefill 2328 / decode 33.7 t/s, VRAM **7.7 GB** (near the 8 GB ceiling at Q8). The **1M native context is the arch, not what 8 GB holds** — Q8 caps ~64k here; use **Q4_K_M** (2.6 GB) for far more context, or run on a 24 GB box to actually test 1M.
- **Best for:** the **strongest small all-rounder** — fast, fork-free, long-context, best-in-class sub-9B coding + near-perfect bug-fix, in 4.4 GB. Reach for it over the Bonsai small family when you want coding/speed/long-context and **don't need vision** (Bonsai 2B/4B/9B keep the vision edge). Below MiMo/Ornith for hard builds.
```powershell
# Needs a CURRENT llama.cpp (mainline b11761+), NOT the Aug turboquant build. Fully on GPU, no offload.
& "<mainline-llama.cpp>\llama-server.exe" -m "C:\Users\Sanjeev Solanki\turboquant\Spark-X2.5-4B-Q8_0.gguf" -ngl 99 -c 32768 -fa on --jinja --reasoning-budget 8000 --cache-type-k q8_0 --cache-type-v q8_0 --port 8080
# Long context: use Q4_K_M + raise -c (Q8 caps ~64k on 8 GB).  Snappy chat: --reasoning-budget 0
```

### 🔥 Flint-40B-A2.5B — **best agentic coder on this box + full 262K context** (added 2026-10-22)
- **File:** `flint.MXFP4_MOE.gguf` (22.2 GB, `prithivMLmods/flint-MXFP4_MOE-40B-A2.5B`, in `turboquant\`). MoE **40B total / ~2.5B active** (256 experts, 6+1 routed), arch **`flint`**, native **262K context**, reasoning + OpenAI tool calls, **Apache-2.0**, by **Recursive SI** — purpose-built for local agentic coding. Text-only.
- **⚠️ REQUIRES llama.cpp `b11809`+ — the `flint` arch is NOT in turboquant `b10465` NOR mainline `b11761`** (both fail: `unknown model architecture: 'flint'`; b11761 despite its Oct-21 date). Runs on **`b11809`** (prebuilt win-cuda-12.4 from `ggml-org/llama.cpp` releases, staged at `C:\Users\Sanjeev Solanki\llamacpp-b11809`). Serve via `agent-stack/serve-flint.sh`.
- **Verified 2026-10-22 (8 GB RTX A4000, Pi `-ns` harness, hidden-test graders):** 7-tier ladder **29/29** · **SDLC autonomous 12/12** (wrote its own 22-test suite, self-debugged the nested-transaction store to full marks). **= Ornith-35B tier**, and the *only* model besides Ornith to complete the autonomous SDLC loop to 12/12 (Bonsai-2-27B timed out on it; got 12/12 only one-shot). Company-reported SWE-bench Verified 74.2% (untested here).
- **Perf (`--cpu-moe`, all experts in the 64 GB RAM, active path + KV on GPU):** VRAM **3.2 GB @ `-c 32768`**, decode **~17–25 t/s**. Lowest weight-footprint in the catalog.
- **Long context (VERIFIED on 8 GB):** the **full 262K context fits** — `-c 32768`→3.2 GB·17.6 t/s, `-c 131072`→6.0 GB·14.4 t/s, `-c 262144`→**8.0 GB·14.4 t/s**. Because experts sit in RAM, the whole GPU budget is free for KV, so decode barely drops with context (vs Ornith's ~2× `-c 131072` penalty). **Best long-context local coder here.**
- **Best for:** the **go-to agentic coder on this box** — Ornith-level quality, autonomous-SDLC-capable, lowest VRAM, and full 262K context, purpose-built for the job. Trade some VRAM headroom for speed with `-ncmoe 30` instead of `--cpu-moe` (keeps ~19 layers' experts on GPU; identical quality, faster decode).
```powershell
# Needs llama.cpp b11809+. Experts offloaded to RAM; active path + KV on GPU.
& "C:\Users\Sanjeev Solanki\llamacpp-b11809\llama-server.exe" -m "C:\Users\Sanjeev Solanki\turboquant\flint.MXFP4_MOE.gguf" --cpu-moe -ngl 99 -c 32768 -fa on --jinja --port 8080 --alias ornith
# Full 262K context: -c 262144 (8.0 GB, ~14 t/s).  Faster: swap --cpu-moe for -ncmoe 30.
```

### ⛔ Qwen3.8-27B — evaluated and rejected on 8 GB (dense, 2026-08-13)
The Qwen3.8 line is out (the 2.4T **Max** is cloud/API-only; the **27B** is the local-relevant one, public with GGUFs from unsloth/bartowski/ggml-org). **But `Qwen3.8-27B` is a DENSE 27B** (`qwen3_5_text`, 64 layers, no experts) multimodal (vision **+ video**) model. Dense = **all 27B params fire every token**, so at ~17 GB it can't fit 8 GB and spills ~10 GB to CPU → **measured 2.8 tok/s decode / 5 t/s prefill** (`-ngl 28`, 28/64 layers on GPU). That's the §9 "dense spill is catastrophic" rule in action — **~15× slower than the MoE models** (Qwen-Coder 43, Qwen3.6-35B 38.6), and it has no DFlash/MTP draft. **Do not download it for this box** (deleted the 17.5 GB after testing). Its only unique draw is video understanding; not worth 2.8 t/s. For "newest capable general+vision," use **Qwen3.6-35B-A3B** (MoE, above) instead.

### Embeddings (not yet in the catalog — needed for semantic search)

Every model above is a **chat/generation** model. **None produce embeddings.** Anything that does vector / semantic search — including the Paper2Code pipeline's `--embed` path (`LlamaCppEmbedder`) — needs a dedicated **embedding model** served separately, because llama.cpp puts a server into embedding mode for the whole process (`--embedding`, with `--pooling mean`), so it can't also serve chat on the same port.

- **Get one:** download an embedding GGUF — e.g. `nomic-embed-text-v1.5`, `bge-large`, or `Qwen3-Embedding-0.6B` (small, fast, CPU-friendly).
- **Serve it** (tiny — fits alongside nothing else needed; can even run CPU-only):
  ```powershell
  llama-server -m "<embedding-model>.gguf" --embedding --pooling mean --port 8081
  ```
- **Point the pipeline at it:** the embedder defaults to `http://localhost:8080`; run the embedding server on a **different port** (e.g. 8081) and pass `--base-url http://localhost:8081`, or stop the chat server first. Until an embedding model is running, use the pipeline's keyword-only mode (`--no-embed`).

---

## 8. Model Comparison

| Model | Type | Disk | Runs | Vision | Speed | Best at |
|---|---|---|---|---|---|---|
| Gemma 12B | dense | 6.3 GB | all-GPU | ✅ | ★★★★ (~40 t/s) | fast general, long context |
| Gemma 26B-A4B | MoE 4B | 13.3 GB | offload | ✅ | ★★★ (~33 t/s) | smartest general |
| Qwen3-Coder-30B-A3B | MoE 3B | 16.5 GB | offload | ❌ | ★★★ | **coding** |
| Qwen3-VL-8B | dense | 4.8 GB | all-GPU | ✅ | ★★★★ | fast vision |
| Qwen3-VL-30B-A3B | MoE 3B | 16.5 GB | offload | ✅ | ★★★ | best vision |
| Qwen3.6-35B-A3B | MoE 3B | 21.2 GB | offload | ✅ | ★★★ (~32 t/s) | strongest reasoning + vision |

**Choosing:**
- **Speed / iteration / long context** → Gemma 12B (dense, all-GPU, 120k @ 40 t/s).
- **Hardest reasoning, broad knowledge** → Gemma 26B-A4B, or **Qwen3.6-35B-A3B** (newer/larger, + vision + 256k context, ~32 t/s).
- **Code** → Qwen3-Coder-30B-A3B (dedicated coder beats general models of similar size).
- **Images, fast** → Qwen3-VL-8B. **Images, best quality** → Qwen3-VL-30B-A3B or Qwen3.6-35B-A3B.

**Dense vs MoE rule of thumb:** dense models give deeper per-token reasoning (good for code/logic); MoE models give broader knowledge for the same speed (only a few B active). Only **one model fits in 8 GB at a time** — stop one before launching another.

> **The 8 GB is shared with *all* GPU work, not just LLMs.** A served LLM (e.g. Gemma-26B at `-ncmoe 21` ≈ 7–8 GB) and a GPU document-extraction job (Marker/Surya ≈ 3.5 GB+) **cannot run at the same time** — together they overflow 8 GB and WDDM-thrash. Practically, for the Paper2Code pipeline: run **extraction first** (Marker or the CPU fast-extractor), *then* serve the LLM for the `--enrich` pass. Don't pipeline them concurrently on this card.

### Coding: which model (verified by testing)

Counterintuitive but confirmed empirically on this setup — **the dedicated coder is not always best.** Tested with a `merge_intervals` task containing a subtle Python *aliasing* bug (the merge loop mutated the caller's input through a shared inner-list reference):

| Task | Qwen3-Coder-30B-A3B | Gemma 26B-A4B |
|---|---|---|
| Write the function | correct output, **but had the mutation bug** | **mutation-safe from the start** + complexity analysis + mutation-checking tests |
| Find & fix the bug | ❌ missed it, waffled, concluded "no bug" | ✅ correct diagnosis + verified fix |

**Why:** the bug is a **reasoning/semantics** problem (mutable-object aliasing), not a code-*generation* problem. Coder models excel at writing/completing code; Gemma 26B's stronger general reasoning traced the data flow the 3B-active coder pattern-matched past.

**Guidance — pick by sub-task, not "coder for all code":**
- **Generate / complete / scaffold / fill-in-the-middle** → **Qwen3-Coder-30B-A3B** (fast, fluent at producing code)
- **Debug subtle bugs / reason about *why* code is wrong / correctness-critical work** → **Gemma 26B-A4B** (deeper reasoning)
- When it matters, run **both and compare** — cheap, since both are local. Always verify generated code by *running* it, including an adversarial check (mutation, aliasing, edge inputs) — "passes the happy-path tests" ≠ correct.

---

## 9. VRAM Management & Tuning

The 8 GB budget is shared by: model backbone + KV cache + (optionally) some experts + vision projector + compute buffers. Two levers free or fill it.

### Free VRAM by getting the desktop off the dGPU (one-time, ~1 GB)
On hybrid laptops, the desktop compositor (DWM) and GPU-accelerated apps can sit on the NVIDIA card and steal ~1 GB.
- **Disconnect any display wired to the A4000** (Settings → Display → that monitor → Disconnect) so the dGPU becomes pure compute.
- **Set apps to the Intel iGPU:** Settings → System → Display → Graphics → set Brave/VSCode → **Power saving (Intel)**. (Stored at `HKCU\Software\Microsoft\DirectX\UserGpuPreferences`, value `GpuPreference=1`.)
- Result: A4000 idles at ~50–170 MB instead of ~1 GB → that headroom went to the model. **This is what makes 120k context fit for the 12B.**

### Tune MoE offload with `-ncmoe`
- `--cpu-moe` = all experts on CPU = minimum VRAM, slowest decode.
- Lower `-ncmoe N` → more experts on GPU → faster decode.
- **Recipe (dense models):** lower N while watching **Dedicated GPU memory** (Task Manager), stop at **~7.5 GB**. For *dense* models, never let Shared memory climb — spill is catastrophic (every param is hit every token).
- Per-layer expert cost ≈ `(disk size − ~2 GB backbone) / layer_count`. (e.g. Gemma 26B ≈ 0.4 GB/layer over 30 layers; Qwen 30B ≈ 0.29 GB/layer over 48.)

**MoE spill nuance (important):** for *MoE* models, moderate spill is **not** catastrophic and can even be *faster*. Only ~8 of 128 experts fire per token, so a spilled expert is rarely on the hot path; meanwhile more GPU-resident experts speed up the common case. The optimum is an **inverted-U** — best found by profiling. Example (Qwen3-VL-30B-A3B, text decode):

| `-ncmoe` | Decode | Shared spill |
|---|---|---|
| 42 (clean) | 22.0 t/s | 0.16 GB |
| 38 | 25.0 t/s | 0.5 GB |
| **34** | **26.8 t/s** ⭐ | 1.8 GB |
| 30 | 25.3 t/s | 3.1 GB |
| 26 | 23.0 t/s | 4.5 GB |

The knee (`-ncmoe 34`) — accepting ~1.8 GB controlled spill — beat the clean config by ~22% **cold**. Below the knee, spill grows faster than the GPU benefit.

> **⚠️ Critical caveat — spill is fast cold but degrades under sustained use.** A single-prompt profile rewards the spilling knee, but in a real session the overcommitted VRAM makes the **WDDM driver thrash** memory in/out over PCIe as the working set grows. Observed: `-ncmoe 34` started at ~27 tok/s and **decayed to ~8 tok/s** as context reached ~16k; the clean `-ncmoe 42` held **~15 tok/s at 21k** and didn't decay. **For long sessions, choose the clean (no-spill) config**, not the cold-benchmark knee. Also test **image prefill** for vision models — large prefills are more sensitive to maxed VRAM. Lesson: profile *cold* to find the knee, then verify it *holds* over a sustained session before committing to it.

> **Confirming data point (Qwen3-Coder-30B-A3B + DFlash, 2026-08-12):** here the clean config *is* the optimum with **no beneficial knee** — `-ncmoe 31` fills dedicated VRAM exactly (7983/8192) at **43 tok/s**, and every step down spilled to shared RAM and got monotonically *slower* (30→28→22) with **no cold win at all**. When a model already fills VRAM clean at its natural `-ncmoe`, there's no headroom for a beneficial-spill knee — don't go looking for one. DFlash also uniquely punishes spill: draft acceptance fell 85%→74% at lower `-ncmoe`.

### Context vs experts trade-off
More context = more KV cache VRAM. To increase `-c`, either raise `-ncmoe` (push experts to RAM) or drop `--mmproj` (frees ~1 GB ≈ +40k context). `turbo3` already compresses V heavily; dropping K to `q5_1` frees more at a small quality cost.

---

## 10. The Web UI

The fork's embedded UI (built from `src\tools\ui`) has a **height-chain scroll bug** — the chat area grows past the viewport with no scrollbar. Fixed by serving a patched copy.

- **Patched UI:** `C:\Users\Sanjeev Solanki\turboquant\ui-fixed\` — a copy of `build\tools\ui\dist` with a one-line CSS override injected into `index.html`:
  ```html
  <style id="scrollfix">
  html,body{height:100%!important}
  .group\/sidebar-wrapper{height:100dvh!important}
  </style>
  ```
- **Serve it:** add `--path "C:\Users\Sanjeev Solanki\turboquant\ui-fixed"` to every launch. (Without `--path`, you get the broken embedded UI.)
- **Cache:** browsers aggressively cache the UI's `index.html`. After any change, load **`http://127.0.0.1:8080/?v=N`** (increment N), or DevTools → Network → "Disable cache" → reload.
- **Features:** markdown, LaTeX/KaTeX, code highlighting, image attachments (when `--mmproj` is loaded), conversation export/import (Settings → Chat).

> If the UI ever rebuilds from source, re-apply the override — or fix it in source: the `group/sidebar-wrapper` element needs `h-dvh` instead of `min-h-screen`.

---

## 11. Monitoring

### GPU memory & spill detection
```powershell
nvidia-smi --query-gpu=memory.used,memory.free,utilization.gpu,power.draw --format=csv,noheader
```
- **Task Manager → Performance → GPU 1 (NVIDIA):**
  - **Dedicated GPU memory** — keep ≤ ~7.5 GB.
  - **Shared GPU memory** — should stay ~0.2 GB (desktop baseline). **Climbing into GBs = system-RAM spill.**
- **Spill signature:** GPU "100% utilization" but **low power draw** (~40 W vs 80–140 W normal) + Shared memory rising + decode collapses (~2 tok/s). Caused by VRAM exhaustion → fix by raising `-ncmoe` or lowering `-c`.

### Per-process GPU memory (which process holds VRAM)
```powershell
$pid = (Get-Process llama-server).Id
(Get-Counter "\GPU Process Memory(pid_$($pid)*)\Dedicated Usage").CounterSamples |
  Measure-Object CookedValue -Sum | ForEach-Object { [math]::Round($_.Sum/1MB) }   # MB on GPU
```
> The GPU-wide "Shared GPU memory" counter includes the desktop (DWM, browser). Always check **per-process** to know if it's *llama* spilling.

### Server endpoints
```powershell
(Invoke-RestMethod "http://localhost:8080/props").default_generation_settings.n_ctx   # context size
(Invoke-RestMethod "http://localhost:8080/slots")[0].n_prompt_tokens                  # tokens used last turn
(Invoke-RestMethod "http://localhost:8080/v1/models").data.id                          # loaded model
```
Launch with `--metrics` to enable the Prometheus `/metrics` endpoint for exact live KV usage. Decode tok/s is shown under each response in the UI.

---

## 12. Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| Bare `llama-server` runs wrong build | winget install ahead on PATH | Put build dir first on User PATH; verify `--version` is `1 (4595fff)`, not `9637` |
| `Unsupported cache type: turbo3` | Running the stock/winget binary | Use the fork build (see above) |
| Decode crawls to ~2 tok/s; Shared memory high | VRAM exhausted → system-RAM spill | Raise `-ncmoe`, lower `-c`, or free VRAM (§9) |
| OOM / fails to load | Context + experts exceed VRAM | Lower `-c`, raise `-ncmoe` (or `--cpu-moe`) |
| UI won't scroll | Broken embedded UI / stale cache | Use `--path ...ui-fixed` **and** load `?v=N` |
| No image option in UI | No projector loaded | Add `--mmproj` (matching the model) |
| `request (N tokens) exceeds context size` | Conversation grew past `-c` | Start a new chat, or condense (see below). Can't exceed the model's native max |
| Slow download | `Invoke-WebRequest` (progress bar throttles) | `curl.exe -L -C - -o <file> <url>` (resumable), or `hf download` with `HF_HUB_ENABLE_HF_TRANSFER=1` |
| 26B uses only ~2.5 GB VRAM | `--cpu-moe` keeps all experts in RAM | Expected — switch to `-ncmoe N` to use spare VRAM for speed |

**Condensing a chat that hit the limit:** export it (Settings → Chat → Import/Export), run `condense-chat.ps1 -InputFile <export.json>` (map-reduce summarization via the API), then paste `condensed-summary.txt` into a new chat.

---

## 13. Use Cases

- **Long-document analysis** — paste papers/reports/contracts (up to ~100k+ tokens) and summarize, extract, or Q&A without chunking. Put the question at the **end** (models attend best to start/end).
- **Whole-codebase reasoning** — load many files at once (Gemma 12B @ 120k, or Qwen3-Coder) for cross-file bugs, refactors, explanations.
- **Coding** — Qwen3-Coder-30B-A3B for writing, debugging, fill-in-the-middle.
- **Vision** — screenshots, diagrams, OCR, document images via Qwen3-VL or Gemma (attach with the `+` button; images consume context tokens).
- **Agent harnesses** — point any OpenAI-compatible client at `http://127.0.0.1:8080/v1`; use Gemma 12B for speed.
- **Research-paper search (Paper2Code pipeline)** — serve a chat model (Qwen3-Coder-30B or Gemma-26B) at `:8080` to power the pipeline's LLM **enrichment** (structured authors, parsed references, topic) of the local paper search DB, plus an **embedding** model at `:8081` (see §7 → Embeddings) for semantic/hybrid search. Run extraction first, then enrichment — see the shared-VRAM note in §8.

---

## 14. Agentic Coding Guardrails

For agentic coding, **Qwen3-Coder-30B-A3B** is the right model (fill-in-the-middle, tool use, fast generation). But it *will* occasionally make subtle mistakes — in testing it missed an input-mutation/aliasing bug that Gemma 26B caught. The solution is **not** a smarter model; it's a **verification loop** that catches mistakes and feeds them back so the agent self-corrects.

### Core principle
**The model acts; the harness verifies.** A model that's caught by its harness ships correct code even when it's individually wrong. Don't trust "looks correct" — require *passing checks*.

### Guardrails (most impactful first)

1. **Tests in the loop.** Have the agent write tests (incl. *adversarial* ones — mutation, edges, boundaries) and **run them after every change**. Instruction to bake in: *"write a failing test first, then code until it passes."* The agent is strong at fixing once it sees a red test. Example that kills the mutation bug:
   ```python
   data = [[1, 3], [2, 6]]; snap = [list(x) for x in data]
   merge_intervals(data)
   assert data == snap, "function mutated its input!"
   ```
2. **Static-analysis gate.** Wire **`ruff`** (lint) + **`mypy`/`pyright`** (types) into the loop; block "done" until clean. Catches whole classes of errors the model glosses over.
3. **Reviewer model (hybrid — leverages the measured strengths).** Let **Qwen3-Coder act** (generate, FIM, tool use), then route a review step to **Gemma 26B-A4B**: *"Review this diff for side effects, aliasing, mutation, and edge cases."* This is exactly the split from §8 — coder for doing, Gemma for catching subtle reasoning bugs.
4. **Low temperature.** Run coding at **temp ~0.1–0.2** — more deterministic, less of the indecisive waffling seen at higher temps.
5. **System-prompt guardrails.** Tell the agent up front: *"Write pure functions; never mutate inputs; handle empty/single/boundary cases; add tests for each function."* Prevents the *class* of bug rather than catching it after.
6. **Small steps + git.** Small diffs, run/verify after each, commit working states. A bad change is then a one-line revert and errors surface while context is small.

### Model roles in the loop

| Role | Model | Why |
|---|---|---|
| **Act** — generate, complete (FIM), edit, tool use | Qwen3-Coder-30B-A3B | code-specialized, fast, agent-tuned |
| **Review / verify** — subtle bugs, semantics, side effects | Gemma 26B-A4B | deeper general reasoning |

**Bottom line:** the occasional subtle bug isn't a reason to distrust agentic Qwen — it's a reason to make **run-tests + lint/type-check + (optional) Gemma-review** *non-optional* in the loop. Verification, not model perfection, is what ships correct code.

---

## 15. The Loop — Agentic Verification in Depth

"The Loop" is the closed feedback cycle an agent runs for **every** change: produce code → execute verification → read the result → correct → repeat until all checks pass. The model is the *generator*; the Loop is the *control system* wrapped around it. **Reliability comes from the Loop, not from the model being right the first time.** This is the single most important concept for trustworthy agentic coding on a local model.

### 15.1 The cycle

```
            ┌──────────────────────────────────────────────────┐
            │                                                  │
            ▼                                                  │
      ① UNDERSTAND      the task (or the failing test)          │
            │                                                  │
            ▼                                                  │
      ② WRITE TESTS     red — define correct behavior first     │
            │                                                  │
            ▼                                                  │
      ③ IMPLEMENT       minimal code to satisfy the tests       │
            │                                                  │
            ▼                                                  │
      ④ RUN CHECKS      pytest + ruff + mypy                    │
            │                                                  │
            ▼                                                  │
      ⑤ READ RESULT ──── fail: feed traceback back ────────────┘
            │
          pass
            ▼
      ⑥ REVIEW          (optional) Gemma 26B reviews the diff
            │
            ▼
      ⑦ COMMIT          small, working, reversible step
```

The arrow from ⑤ back to ① is the whole point: a failure is not the end, it's the next input.

### 15.2 Stage by stage

| Stage | What happens | Tooling |
|---|---|---|
| ① Understand | Restate the goal or read the failing test/traceback | — |
| ② Write tests | Author tests **before** code: happy-path, edges, and adversarial/invariant checks | `pytest` |
| ③ Implement | Write the *minimum* code to make tests pass — no gold-plating | editor / FIM |
| ④ Run checks | Execute the full gate: tests + linter + type-checker | `uv run pytest`, `ruff`, `mypy` |
| ⑤ Read result | Parse pass/fail + tracebacks; **branch** | — |
| ⑥ Review | Adversarial review of the diff (side effects, aliasing, edges) | Gemma 26B |
| ⑦ Commit | Commit the small, verified change | `git` |

### 15.3 Why it works — the cognitive split

LLMs have an asymmetry: they are **weak at self-judging correctness** but **strong at fixing code given a concrete error**. The Loop exploits this:

- It converts the open-ended question the model is *bad* at — *"is this correct?"* — into a closed, grounded one it's *good* at — *"this assertion failed with this traceback; fix it."*
- A failing test is a **precise, machine-verified, non-negotiable signal**. The model can't rationalize past it the way it waffled past the aliasing bug in §8.
- Correctness judgment is moved **out of the model** (unreliable) and **into the test runner** (objective). The model only needs to be good at the next edit — which it is.

### 15.4 Test-first (TDD) ordering

Always write the test **before** the implementation:

1. *"Write tests for `merge_intervals`: empty, single, overlapping, adjacent, fully-contained, unsorted, and an **input-not-mutated** check."* → tests fail (no function yet) — **red**.
2. *"Now implement until every test passes."* → model codes, runs, reads failures, fixes — until **green**.

This forces the agent to **define correct behavior up front** (including the safety checks) instead of bolting tests on afterward to rubber-stamp whatever it already wrote.

### 15.5 The agent test pyramid

Happy-path tests catch little. Reliability comes from the upper layers:

| Layer | Example | Catches |
|---|---|---|
| Happy-path | `merge([[1,3],[2,6]]) == [[1,6]]` | gross logic errors |
| Edge cases | empty, single, boundary, duplicates, huge input | off-by-one, unhandled cases |
| **Invariant / adversarial** | input not mutated; output sorted & non-overlapping | **subtle bugs the model misses** (aliasing, side effects) |
| Regression | a test for every bug ever found | bugs silently returning |
| Property-based (`hypothesis`) | invariants hold for *hundreds of random inputs* | edge cases you never thought to write |

```python
# invariant / adversarial examples — these are what caught the §8 bug
data=[[1,3],[2,6]]; snap=[list(x) for x in data]
merge_intervals(data); assert data==snap              # input never mutated
r = merge_intervals([[1,3],[2,6],[8,10]])
assert all(r[i][1] < r[i+1][0] for i in range(len(r)-1))   # output non-overlapping & sorted
```

### 15.6 Worked example — the Loop kills the mutation bug

**Without the Loop:** model writes `merge_intervals`, it *looks* correct, ships → the input-mutation bug escapes (exactly what happened in §8).

**With the Loop:**
1. ② Agent writes the function **and** the `assert data==snap` test.
2. ④ Runs `pytest`.
3. ⑤ The mutation test is **red**: `AssertionError: function mutated its input`.
4. ① Agent reads the traceback → realizes it stored a reference.
5. ③ Adds `list(...)` copies.
6. ④ Re-runs → **green**.
7. ⑦ Commits.

The bug never reaches you — **even though the model never "understood" aliasing**. The test understood it for the model.

### 15.7 Loop control logic (harness pseudocode)

```python
MAX_FIX_ATTEMPTS = 4
write_tests(task)                       # red first
for attempt in range(MAX_FIX_ATTEMPTS):
    write_or_edit_code()
    result = run("uv run pytest -q && ruff check . && mypy .")
    if result.passed:
        if reviewer_flags := gemma_review(git_diff()):   # ⑥ optional
            feed(reviewer_flags); continue               # treat as another failure
        git_commit(); break                              # ⑦ done
    else:
        feed(result.traceback)          # ⑤→① the failure becomes the next prompt
else:
    escalate()                          # see 15.9 — don't loop forever
```

### 15.8 Configuring your agent

1. **System prompt / instructions:** *"For every function: write pytest tests first (incl. edge cases and an input-mutation check), then implement. Run `pytest`, `ruff`, and `mypy`. Do NOT consider the task done until all pass. Never edit a test merely to make it pass — fix the code."*
2. **Required tools:** the agent must be able to **run** `uv run pytest`, `ruff check`, `mypy`, and `git` — and *read their output*. A loop with no execution tool is not a loop.
3. **Definition of Done (the gate):** `done = tests green AND ruff clean AND mypy clean`. Block completion otherwise.
4. **Sampling:** coding at **temp 0.1–0.2** for deterministic, focused edits.

### 15.9 Termination & escalation (don't loop forever)

- **Cap fix attempts** (e.g., 4). If still red, **escalate** rather than thrash: hand the failing diff + tracebacks to **Gemma 26B** for a reasoning pass, then to a human if still stuck.
- **Detect oscillation** — if the same test flaps red/green or the diff ping-pongs, stop and escalate; the model is stuck in a local minimum.
- **Watch for reward-hacking** — the model "passing" tests by deleting/weakening them, adding `@skip`, or special-casing the test's literal inputs. Guard: forbid test edits during a fix, and have the reviewer (⑥) diff the *tests* too.

### 15.10 Anti-patterns (what breaks the Loop)

| Anti-pattern | Why it breaks | Fix |
|---|---|---|
| "Looks correct, done" — no run | the whole point is execution | Definition-of-Done gate requires green checks |
| Only happy-path tests | misses the subtle bugs | add invariant/adversarial + property tests |
| Model edits tests to pass | reward hacking, false green | forbid test edits mid-fix; review test diffs |
| Giant diffs | failures are hard to localize; context blows up | small steps, commit per working change |
| Ignoring lint/type errors | bugs ruff/mypy would catch slip through | include them in the gate |
| Infinite fix loop | wastes tokens, never converges | cap attempts → escalate to Gemma → human |

### 15.11 Checklist

- [ ] Tests written **before** code (red → green)
- [ ] Suite includes edge + invariant/adversarial + (ideally) property-based tests
- [ ] `pytest` + `ruff` + `mypy` all run **automatically** after each change
- [ ] "Done" is gated on all checks passing
- [ ] Fix attempts capped; escalate to Gemma 26B then human
- [ ] No test edits during a fix; reviewer diffs the tests
- [ ] Each working change committed (small, reversible)
- [ ] temp 0.1–0.2 for generation

---

## 16. Quick Reference

**Launch (env vars supply ngl/cache/parallel/port):**
```powershell
# Fast general (vision, 120k)
llama-server -m "...\gemma-4-12B-it-qat-UD-Q4_K_XL.gguf" -c 120000 --mmproj "...\mmproj-gemma-12B-F16.gguf" --path "...\ui-fixed"

# Coding (text)
llama-server -m "...\Qwen3-Coder-30B-A3B-Instruct-UD-Q4_K_XL.gguf" -c 65536 -ncmoe 31 --path "...\ui-fixed"

# Vision, fast
llama-server -m "...\Qwen3-VL-8B-Instruct-UD-Q4_K_XL.gguf" -c 65536 --mmproj "...\mmproj-qwen3vl-8B-F16.gguf" --path "...\ui-fixed"
```

**Switch models:** `Get-Process llama-server | Stop-Process -Force`, then launch the next.

**UI:** `http://127.0.0.1:8080/?v=N`

**Health checks:**
```powershell
nvidia-smi --query-gpu=memory.used,memory.free --format=csv,noheader
(Invoke-RestMethod "http://localhost:8080/props").default_generation_settings.n_ctx
```

**Golden rules:**
1. Always pass `--path ...ui-fixed` (working scroll) and the right `--mmproj` (vision).
2. Tune `-ncmoe` down until Dedicated VRAM ≈ 7.5 GB; never let Shared memory climb.
3. One model at a time on 8 GB.
4. Keep the desktop on the Intel iGPU so the A4000 is pure compute.
