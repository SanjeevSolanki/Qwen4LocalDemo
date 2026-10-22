#!/bin/bash
# Re-run the ladder through Pi's GENUINE harness (-ns): no third-party ~/.agents/skills science pack.
# Controlled vs run_pi.sh (which ran WITHOUT -ns => ~26k-token contaminated prompt). Same tasks, same
# graders, same Ornith serve. Goal: confirm correctness is preserved while wall-clock drops.
TASKS="$(cd "$(dirname "$0")/tasks" && pwd)"
WORK="C:/Users/SANJEE~1/AppData/Local/Temp/claude/c--Users-Sanjeev-Solanki-myprojects-python-Paper2Code/1fcfa08d-4d17-49b0-8da1-ca27b42193f1/scratchpad/pi-ladder-ns"
BIN="/c/Users/Sanjeev Solanki/turboquant/src/build/bin/Release"
M="C:/Users/Sanjeev Solanki/turboquant/Ornith-1.5-35B-A3B-Q4_K_M.gguf"
DRAFT="C:/Users/Sanjeev Solanki/gemma-lab/minicpm-lab/Qwen3.6-35B-A3B-DFlash-Q8_0-tqfix.gguf"

rm -rf "$WORK"; mkdir -p "$WORK"; cp -r "$TASKS"/* "$WORK"/
for v in $(env | grep -oE '^LLAMA_ARG_[A-Z_]+'); do unset "$v"; done
taskkill //F //IM llama-server.exe >/dev/null 2>&1; sleep 2
nohup "$BIN/llama-server.exe" -m "$M" -md "$DRAFT" --spec-type draft-dflash --kv-unified \
  -ncmoe 32 -c 32768 -ngl 99 -fa on --cache-type-k q8_0 --cache-type-v turbo3 \
  --jinja --reasoning-budget 2000 --port 8080 --alias ornith > "$WORK/srv.log" 2>&1 &
for i in $(seq 1 90); do grep -qi "listening on" "$WORK/srv.log" && { echo "Ornith up (-c 32768)"; break; }; sleep 3; done

grade(){ python - "$1" <<'PY'
import subprocess,sys,re
d=sys.argv[1]
r=subprocess.run([sys.executable,"-m","pytest","--tb=no","-q"],cwd=d,capture_output=True,text=True)
o=r.stdout+r.stderr
g=lambda k:(int(re.search(rf"(\d+) {k}",o).group(1)) if re.search(rf"(\d+) {k}",o) else 0)
p,f,e=g("passed"),g("failed"),g("error"); print(f"{p}/{p+f+e}")
PY
}
echo "tier    wall(-ns)  score   [recorded skills-on]"
declare -A REC=( [L1_roman]=306 [L2_calc]=296 [L3_fix]=152 [L4_feature]=198 [L5_refactor]=236 [L6_ambiguous]="n/a" [L7_project]="n/a" )
for t in L1_roman L2_calc L3_fix L4_feature L5_refactor L6_ambiguous L7_project; do
  d="$WORK/$t"; P=$(cat "$d/PROMPT.txt")
  t0=$(date +%s)
  ( cd "$d" && timeout 360 pi --print -a -ns --model llama-server/ornith "$P" > _pi.log 2>&1 )
  dt=$(( $(date +%s)-t0 ))
  printf "%-12s %5ss    %-6s  [%s]\n" "$t" "$dt" "$(grade "$d")" "${REC[$t]}"
done
# genuine-harness prompt size, server-attested
echo "--- first prompt eval (server) ---"; grep -iE "prompt eval" "$WORK/srv.log" | head -1
taskkill //F //IM llama-server.exe >/dev/null 2>&1
echo "LADDER_NS COMPLETE"
