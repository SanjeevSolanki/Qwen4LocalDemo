#!/bin/bash
# Pi (lean MIT harness) driving local Ornith (:8080), non-interactive.
# Config: ~/.pi/agent/models.json  (provider "llama-server", model "ornith").
#   bash pi-local.sh "add CSV export to the spreadsheet engine"
HERE="$(cd "$(dirname "$0")" && pwd)"
TASK="$*"
ATFILES=()
if [ -n "$TASK" ] && [ -f "$HERE/code_index.db" ]; then
  for f in $(python "$HERE/search.py" --files "$TASK" 6 2>/dev/null); do ATFILES+=("@$f"); done
  [ ${#ATFILES[@]} -gt 0 ] && echo "seed files: ${ATFILES[*]}"
fi
# --print: non-interactive · -a: trust project-local files
exec pi --print -a --model llama-server/ornith "${ATFILES[@]}" "$TASK"
