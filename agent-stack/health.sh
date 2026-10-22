#!/bin/bash
# Local agentic model server (:8080) — health check for the OpenAI-compatible endpoint.
# Probes http://127.0.0.1:8080/v1/models with a 5-second timeout; prints the served
# model id if it responds, otherwise prints "server down".
MODEL=$(curl -s -m 5 http://127.0.0.1:8080/v1/models | grep -oE '"id"[: ]*"[^"]*"' | head -n1 | cut -d'"' -f4)
if [ -n "$MODEL" ]; then
  echo "server up: $MODEL"
else
  echo "server down"
fi
