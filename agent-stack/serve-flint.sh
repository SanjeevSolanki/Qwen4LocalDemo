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
# (full native context; ~14 t/s, 8.0 GB VRAM). KV lives on the GPU; experts stay in RAM either way.
# To trade some VRAM headroom for speed, replace --cpu-moe with e.g. -ncmoe 30 (keep ~19 layers'
# experts on the GPU) — quality is identical, decode goes up.
exec "$BIN/llama-server.exe" -m "$M" --cpu-moe -ngl 99 -c "${FLINT_CTX:-32768}" -fa on \
  --jinja --port 8080 --alias ornith
