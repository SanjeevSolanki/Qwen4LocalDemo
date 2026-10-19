#!/bin/bash
LAD="C:/Users/SANJEE~1/AppData/Local/Temp/claude/c--Users-Sanjeev-Solanki-myprojects-python-Paper2Code/1fcfa08d-4d17-49b0-8da1-ca27b42193f1/scratchpad/ladder"
grade(){ python - "$1" <<'PY'
import subprocess,sys,re
r=subprocess.run([sys.executable,"-m","pytest","--tb=no","-q"],cwd=sys.argv[1],capture_output=True,text=True)
o=r.stdout+r.stderr
g=lambda p:int((re.search(p,o) or [0,'0'])[1]) if re.search(p,o) else 0
p,f,e=g(r"(\d+) passed"),g(r"(\d+) failed"),g(r"(\d+) error")
print(f"{p}/{p+f+e}")
PY
}
for t in L6_ambiguous L7_project; do
  d="$LAD/work_pi/$t"; echo "########## $t ##########"
  t0=$(date +%s)
  ( cd "$d" && timeout 600 pi --print -a --model llama-server/ornith "$(cat PROMPT.txt)" > _pi.log 2>&1 )
  echo "  pi done in $(( $(date +%s)-t0 ))s | score: $(grade "$d")"
done
echo "RUN_PI_HARD COMPLETE"
