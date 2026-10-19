#!/bin/bash
# OpenCode driving local Ornith (:8080), non-interactive.
# Config: ~/.config/opencode/opencode.json  (provider "local", model "ornith").
#   bash opencode-local.sh "add CSV export to the spreadsheet engine"
HERE="$(cd "$(dirname "$0")" && pwd)"
TASK="$*"
FILEARGS=()
if [ -n "$TASK" ] && [ -f "$HERE/code_index.db" ]; then
  for f in $(python "$HERE/search.py" --files "$TASK" 6 2>/dev/null); do FILEARGS+=(-f "$f"); done
  [ ${#FILEARGS[@]} -gt 0 ] && echo "seed files: ${FILEARGS[*]}"
fi
# message FIRST — opencode's -f/--file is an array flag and will swallow a trailing message
exec opencode run "$TASK" -m local/ornith "${FILEARGS[@]}"
