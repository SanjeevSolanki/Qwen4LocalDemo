#!/bin/bash
# Ornith-1.5-35B-A3B as an OpenAI-compatible chat endpoint on :8080 (turboquant + DFlash).
# --reasoning-budget 2000 keeps it snappy for the agentic edit loop (bounded thinking, see memory).
BIN="/c/Users/Sanjeev Solanki/turboquant/src/build/bin/Release"
M="C:/Users/Sanjeev Solanki/turboquant/Ornith-1.5-35B-A3B-Q4_K_M.gguf"
DRAFT="C:/Users/Sanjeev Solanki/gemma-lab/minicpm-lab/Qwen3.6-35B-A3B-DFlash-Q8_0-tqfix.gguf"
for v in $(env | grep -oE '^LLAMA_ARG_[A-Z_]+'); do unset "$v"; done
exec "$BIN/llama-server.exe" -m "$M" -md "$DRAFT" --spec-type draft-dflash --kv-unified \
  -ncmoe 32 -c 131072 -ngl 99 -fa on --cache-type-k q8_0 --cache-type-v turbo3 \
  --jinja --reasoning-budget 2000 --port 8080 --alias ornith
