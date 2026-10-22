#!/bin/bash
# Flint-40B-A2.5B (Recursive SI) as an OpenAI-compatible endpoint on :8080.
# Purpose-built local agentic coder. MoE (256 experts, ~2.5B active) -> runs on 8 GB via --cpu-moe
# (all experts in the 64 GB RAM, only the active path + KV on the GPU).
#
# REQUIRES llama.cpp b11809+ (the 'flint' arch is NOT in turboquant b10465 or mainline b11761).
# Verified 2026-10-22 on the 8 GB RTX A4000: ladder 29/29, SDLC autonomous 12/12 (= Ornith-level),
# VRAM 3.2 GB @ -c 32768, and the FULL 262K context fits (7.98 GB @ -c 262144, ~14 t/s).
BIN="/c/Users/Sanjeev Solanki/llamacpp-b11809"
M="C:/Users/Sanjeev Solanki/turboquant/flint.MXFP4_MOE.gguf"
for v in $(env | grep -oE '^LLAMA_ARG_[A-Z_]+'); do unset "$v"; done   # clear turbo3 env leak
# -c 32768 is the fast agentic default (~17 t/s). For long-context work set FLINT_CTX=262144
# (full native context, ~14 t/s). KV lives on the GPU; experts stay in RAM either way.
# q8_0 KV cache halves KV memory (negligible quality loss) so the FULL 262K fits with headroom:
#   verified 8 GB -> -c 262144 = 6.6 GB VRAM (vs 7.98 GB at full-precision KV, which leaves only
#   ~200 MB and risks OOM once the desktop/VS Code also use VRAM).
# To trade VRAM headroom for speed, replace --cpu-moe with e.g. -ncmoe 30 (keep ~19 layers'
# experts on the GPU) — quality is identical, decode goes up.
# SPEED: by default --cpu-moe puts ALL experts in RAM (safest, lowest VRAM, slowest decode).
# Set FLINT_NCMOE=N to instead keep the experts of only the first N layers in RAM and the rest on the
# GPU (uses the idle VRAM -> faster decode). Flint has 49 layers; smaller N = more experts on GPU =
# faster = more VRAM. Pair with a SMALL FLINT_CTX (less KV) to free the most room for experts.
# If the server OOMs on load, raise N (fewer experts on GPU). Tune to fill ~7.5 GB of the 8 GB.
MOE="--cpu-moe"; [ -n "$FLINT_NCMOE" ] && MOE="-ncmoe $FLINT_NCMOE"
# --load-mode none: load the 22 GB fully into RAM instead of mmap-ing from disk. With experts on the
# CPU this is MUCH faster at runtime (verified 2026-10-22: prefill 247->534 t/s = 2.2x, decode 23->32
# t/s = 1.4x) at the cost of ~13 s extra startup (one-time). Needs ~22 GB free RAM (you have 64 GB).
# --alias flint so Pendant/Pi's "flint" model id maps here (serve-ornith.sh serves "ornith").
exec "$BIN/llama-server.exe" -m "$M" $MOE -ngl 99 -c "${FLINT_CTX:-32768}" -fa on --load-mode none \
  --cache-type-k q8_0 --cache-type-v q8_0 --jinja --port 8080 --alias flint
