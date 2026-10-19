"""Adversarial test suite for TransactionalStore, written from the spec by a frontier model.
Independent of the hidden grader (different tests, same semantic space) — deliberately probes the
edges a buggy implementation tends to miss: base-level deletes, delete-commit-to-base, innermost
nested reads, delete propagation through nesting."""
from store import TransactionalStore as S

# --- base scope ---
def test_base_set_get():        s=S(); s.set('a',1); assert s.get('a')==1
def test_get_missing():         s=S(); assert s.get('nope') is None
def test_base_delete():         s=S(); s.set('a',1); s.delete('a'); assert s.get('a') is None
def test_delete_missing_noop(): s=S(); s.delete('x'); assert s.get('x') is None
def test_base_overwrite():      s=S(); s.set('a',1); s.set('a',2); assert s.get('a')==2

# --- transaction return values ---
def test_no_txn_commit_rollback(): s=S(); assert s.commit() is False and s.rollback() is False
def test_begin_commit_returns():   s=S(); s.begin(); assert s.commit() is True
def test_begin_rollback_returns(): s=S(); s.begin(); assert s.rollback() is True

# --- single transaction ---
def test_txn_set_visible():     s=S(); s.begin(); s.set('a',5); assert s.get('a')==5
def test_txn_rollback_discards():s=S(); s.set('a',1); s.begin(); s.set('a',2); s.rollback(); assert s.get('a')==1
def test_txn_rollback_new_key():s=S(); s.begin(); s.set('new',9); s.rollback(); assert s.get('new') is None
def test_txn_commit_persists(): s=S(); s.set('a',1); s.begin(); s.set('a',2); s.commit(); assert s.get('a')==2
def test_commit_then_commit_false(): s=S(); s.begin(); s.commit(); assert s.commit() is False

# --- nested ---
def test_nested_read_innermost():
    s=S(); s.set('a',1); s.begin(); s.set('a',2); s.begin(); s.set('a',3); assert s.get('a')==3
def test_nested_rollback_inner():
    s=S(); s.begin(); s.set('a',1); s.begin(); s.set('a',2); s.rollback(); assert s.get('a')==1
def test_nested_commit_inner_to_outer_then_rollback():
    s=S(); s.begin(); s.set('a',1); s.begin(); s.set('a',2); s.commit(); s.rollback(); assert s.get('a') is None
def test_deep_commit_to_base():
    s=S(); s.begin(); s.set('k',1); s.begin(); s.set('k',2); s.commit(); s.commit(); assert s.get('k')==2

# --- deletes through nesting ---
def test_delete_in_txn_reads_none(): s=S(); s.set('z',5); s.begin(); s.delete('z'); assert s.get('z') is None
def test_delete_rollback_restores(): s=S(); s.set('z',5); s.begin(); s.delete('z'); s.rollback(); assert s.get('z')==5
def test_delete_commit_to_base():    s=S(); s.set('z',5); s.begin(); s.delete('z'); s.commit(); assert s.get('z') is None
def test_delete_commit_nested():     s=S(); s.set('z',5); s.begin(); s.begin(); s.delete('z'); s.commit(); assert s.get('z') is None
def test_set_then_delete_in_scope(): s=S(); s.begin(); s.set('a',1); s.delete('a'); assert s.get('a') is None
def test_delete_then_set_in_scope(): s=S(); s.set('a',1); s.begin(); s.delete('a'); s.set('a',9); assert s.get('a')==9
