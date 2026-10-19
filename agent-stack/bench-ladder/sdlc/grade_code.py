"""Grade a TransactionalStore implementation against the SAME 12 hidden tests as sdlc_bench.py.
Usage: python grade_code.py <solution.py>"""
import sys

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

def grade(code):
    ns={}
    try:
        exec(code, ns); S=ns["TransactionalStore"]
    except Exception as e:
        return 0, f"class def failed: {e}", []
    passed=0; fails=[]
    for name, fn in TESTS:
        try: ok=bool(fn(S))
        except Exception: ok=False
        passed+=ok
        if not ok: fails.append(name)
    return passed, f"{passed}/{len(TESTS)}", fails

if __name__ == "__main__":
    code=open(sys.argv[1],encoding="utf-8").read()
    score,detail,fails=grade(code)
    print(f"  {sys.argv[1]}: {detail}" + (f"  | failed: {', '.join(fails)}" if fails else "  [ALL PASS]"))
