#!/bin/bash
# Run Pi+Ornith up the ladder. Copies each task to work_pi/, runs pi, grades with pytest.
LAD="C:/Users/SANJEE~1/AppData/Local/Temp/claude/c--Users-Sanjeev-Solanki-myprojects-python-Paper2Code/1fcfa08d-4d17-49b0-8da1-ca27b42193f1/scratchpad/ladder"
cd "$LAD"
rm -rf work_pi; cp -r tasks work_pi
grade(){ # $1 = dir ; prints "passed/total"
  python - "$1" <<'PY'
import subprocess,sys,re,os
d=sys.argv[1]
r=subprocess.run([sys.executable,"-m","pytest","--tb=no","-q"],cwd=d,capture_output=True,text=True)
out=r.stdout+r.stderr
p=int((re.search(r"(\d+) passed",out) or [0,0])[1]) if re.search(r"(\d+) passed",out) else 0
f=int((re.search(r"(\d+) failed",out) or [0,0])[1]) if re.search(r"(\d+) failed",out) else 0
e=int((re.search(r"(\d+) error",out) or [0,0])[1]) if re.search(r"(\d+) error",out) else 0
print(f"{p}/{p+f+e}")
PY
}
for t in L1_roman L2_calc L3_fix L4_feature L5_refactor; do
  d="$LAD/work_pi/$t"
  echo "########## $t ##########"
  PROMPT=$(cat "$d/PROMPT.txt")
  t0=$(date +%s)
  ( cd "$d" && timeout 360 pi --print -a --model llama-server/ornith "$PROMPT" > _pi.log 2>&1 )
  dt=$(( $(date +%s) - t0 ))
  echo "  pi done in ${dt}s | score: $(grade "$d")"
done
echo "RUN_PI COMPLETE"
