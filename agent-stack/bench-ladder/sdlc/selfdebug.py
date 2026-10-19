"""Self-debug follow-up: give Ornith its own code + the 2 failing tests, ask for a fix, re-grade.
Tests the 'localizable bug -> fixable with tests in the loop' claim."""
import json, re, urllib.request, time, os
HERE = os.path.dirname(__file__)
import sys; sys.path.insert(0, HERE)
from grade_code import grade

URL = "http://127.0.0.1:8080/v1/chat/completions"
code = open(os.path.join(HERE, "ornith_code.py"), encoding="utf-8").read()

PROMPT = f"""Here is your TransactionalStore implementation:

```python
{code}
```

It FAILS these two tests (both should return True, but currently return False):

```python
def t_delete(S):
    s=S(); s.set('a',1); s.delete('a'); return s.get('a') is None
def t_delete_commit(S):
    s=S(); s.set('z',5); s.begin(); s.delete('z'); s.commit(); return s.get('z') is None
```

After a delete, get() must return None — but it currently returns the internal sentinel object.
Fix the class so these pass while keeping all other behavior correct.
Return ONLY the corrected class in a single ```python code block."""

body = json.dumps({"messages":[{"role":"user","content":PROMPT}],"temperature":0.2,"max_tokens":12000}).encode()
t0=time.time()
r=json.load(urllib.request.urlopen(urllib.request.Request(URL,body,{"Content-Type":"application/json"}),timeout=1200))
el=time.time()-t0
m=r["choices"][0]["message"]; txt=m.get("content") or m.get("reasoning_content") or ""
blocks=re.findall(r"```(?:python)?\s*(.*?)```", txt, re.DOTALL)
fixed=blocks[-1] if blocks else txt
open(os.path.join(HERE,"ornith_fixed.py"),"w",encoding="utf-8").write(fixed)
score,detail,fails=grade(fixed)
print(f"SELF-DEBUG: {detail} ({el:.0f}s) | was 10/12 | failed now: {fails or 'NONE'}")
