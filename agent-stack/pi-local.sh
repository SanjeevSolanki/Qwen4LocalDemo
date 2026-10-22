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
# -ns (--no-skills): excludes third-party skills in ~/.agents/skills/ (a 164-skill *science* pack
#   that is NOT Pi's and NOT coding-related; its name+desc routing table = ~26.6k tok, server-counted).
#   Pi itself uses progressive disclosure like Claude Code. Genuine Pi harness with -ns = ~1.76k tok
#   (verified 2026-10-22): drove slow Ornith-35B through a graded task in 55 s, all hidden tests passed.
exec pi --print -a -ns --model llama-server/ornith "${ATFILES[@]}" "$TASK"
