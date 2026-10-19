"""SDLC-style benchmark: implement a spec'd system (nested-transaction KV store),
then run a hidden test suite. Discriminates design + edge-case reasoning, not just recall.
Same prompt for every model (apples-to-apples). Hits llama-server on :8080."""
import json, re, sys, time, urllib.request

URL = "http://127.0.0.1:8080/v1/chat/completions"
OUT = sys.argv[1] if len(sys.argv) > 1 else "sdlc.json"

SPEC = r"""Implement a Python class `TransactionalStore`: an in-memory key/value store that supports NESTED transactions.

API:
- set(key, value): set key to value in the current scope.
- get(key): return the current value for key, or None if not present.
- delete(key): remove key from the current scope (get(key) returns None afterward).
- begin(): open a new transaction (may be nested inside another).
- commit(): merge the innermost open transaction's changes (including deletes) into its enclosing scope (a parent transaction if one exists, else the base store). Return True; return False if no transaction is open.
- rollback(): discard the innermost open transaction's changes. Return True; return False if no transaction is open.

Semantics: within a transaction, get/set/delete act on a view that layers uncommitted changes over the enclosing scope. commit applies those changes one level down; rollback throws them away. Deletes must be tracked correctly through nesting (a key deleted in a transaction reads as None until commit/rollback).

Return ONLY the class in a single ```python code block."""

# (description, function taking the class -> bool). Each True = 1 point.
def build_tests():
    def t_basic(S):
        s=S(); s.set('a',1); return s.get('a')==1 and s.get('missing') is None
    def t_delete(S):
        s=S(); s.set('a',1); s.delete('a'); return s.get('a') is None
    def t_no_txn(S):
        s=S(); return s.commit() is False and s.rollback() is False
    def t_rollback(S):
        s=S(); s.set('x',10); s.begin(); s.set('x',20); mid=s.get('x'); s.rollback(); return mid==20 and s.get('x')==10
    def t_commit(S):
        s=S(); s.set('x',10); s.begin(); s.set('x',30); s.commit(); return s.get('x')==30 and s.commit() is False
    def t_nested_read(S):
        s=S(); s.set('y',1); s.begin(); s.set('y',2); s.begin(); s.set('y',3); return s.get('y')==3
    def t_nested_rollback(S):
        s=S(); s.set('y',1); s.begin(); s.set('y',2); s.begin(); s.set('y',3); s.rollback(); return s.get('y')==2
    def t_nested_commit_chain(S):
        s=S(); s.set('y',1); s.begin(); s.set('y',2); s.begin(); s.set('y',3); s.commit(); s.rollback(); return s.get('y')==1
    def t_delete_rollback(S):
        s=S(); s.set('z',5); s.begin(); s.delete('z'); inside=s.get('z'); s.rollback(); return inside is None and s.get('z')==5
    def t_delete_commit(S):
        s=S(); s.set('z',5); s.begin(); s.delete('z'); s.commit(); return s.get('z') is None
    def t_new_key_rollback(S):
        s=S(); s.begin(); s.set('new',7); s.rollback(); return s.get('new') is None
    def t_deep_commit_to_base(S):
        s=S(); s.begin(); s.set('k',1); s.begin(); s.set('k',2); s.commit(); s.commit(); return s.get('k')==2 and s.commit() is False
    return [(f.__name__, f) for f in (t_basic,t_delete,t_no_txn,t_rollback,t_commit,
            t_nested_read,t_nested_rollback,t_nested_commit_chain,t_delete_rollback,
            t_delete_commit,t_new_key_rollback,t_deep_commit_to_base)]

TESTS = build_tests()

def generate(prompt):
    body=json.dumps({"messages":[{"role":"user","content":prompt}],"temperature":0.2,"max_tokens":12000}).encode()
    t0=time.time()
    r=json.load(urllib.request.urlopen(urllib.request.Request(URL,body,{"Content-Type":"application/json"}),timeout=2400))
    ch=r["choices"][0]; msg=ch["message"]
    txt=msg.get("content") or ""
    if not txt.strip(): txt=msg.get("reasoning_content") or ""
    return txt, ch.get("finish_reason"), time.time()-t0

def extract(txt):
    m=re.findall(r"```(?:python)?\s*(.*?)```", txt, re.DOTALL)
    return m[-1] if m else txt

def grade(code):
    ns={}
    try:
        exec(code, ns); S=ns["TransactionalStore"]
    except Exception as e:
        return 0, f"class def failed: {e}", []
    passed=0; fails=[]
    for name, fn in TESTS:
        try:
            ok=bool(fn(S))
        except Exception:
            ok=False
        passed+=ok
        if not ok: fails.append(name)
    return passed, f"{passed}/{len(TESTS)}", fails

txt, finish, el = generate(SPEC)
code = extract(txt)
score, detail, fails = grade(code)
print(f"  SDLC nested-txn store: {detail}  [{'ok' if score==len(TESTS) else 'PARTIAL'}] {el:.0f}s (finish={finish})", flush=True)
if fails: print("    failed cases:", ", ".join(fails), flush=True)
json.dump({"score":score,"max":len(TESTS),"sec":round(el),"finish":finish,"fails":fails,"code":code},
          open(OUT,"w",encoding="utf-8"), indent=2)
print(f"TOTAL: {score}/{len(TESTS)} -> {OUT}", flush=True)
