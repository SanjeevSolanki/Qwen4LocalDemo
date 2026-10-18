#!/bin/bash
# nomic-embed text embeddings, OpenAI-compatible /v1/embeddings on :8082 (turboquant binary)
BIN="/c/Users/Sanjeev Solanki/turboquant/src/build/bin/Release"
M="C:/Users/Sanjeev Solanki/turboquant/nomic-embed-text-v1.5.Q4_K_M.gguf"
for v in $(env | grep -oE '^LLAMA_ARG_[A-Z_]+'); do unset "$v"; done
exec "$BIN/llama-server.exe" -m "$M" --embedding --pooling mean -c 8192 -b 8192 -ub 8192 --parallel 1 -ngl 99 --port 8082 --alias nomic-embed
