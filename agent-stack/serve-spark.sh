#!/bin/bash
# Spark-X2.5-4B via current mainline llama.cpp as an OpenAI-compatible endpoint on :8080.
# The Aug turboquant build does not know the spark2_5 arch; this staged mainline build does.
# --reasoning-budget 8000 is the verified bounded-thinking setting; --alias spark maps Pi's model id here.
BIN="/c/Users/Sanjeev Solanki/llamacpp-b11809"
M="C:/Users/Sanjeev Solanki/turboquant/Spark-X2.5-4B-Q8_0.gguf"
for v in $(env | grep -oE '^LLAMA_ARG_[A-Z_]+'); do unset "$v"; done   # clear turbo3 env leak
# Q8 caps around 64k on 8 GB; 32k is the fast default. For snappy chat use SPARK_REASONING_BUDGET=0.
exec "$BIN/llama-server.exe" -m "$M" -ngl 99 -c "${SPARK_CTX:-32768}" -fa on \
  --jinja --reasoning-budget "${SPARK_REASONING_BUDGET:-8000}" \
  --cache-type-k q8_0 --cache-type-v q8_0 --port 8080 --alias spark
