Implement a Python class `TransactionalStore`: an in-memory key/value store that supports NESTED transactions.

API:
- set(key, value): set key to value in the current scope.
- get(key): return the current value for key, or None if not present.
- delete(key): remove key from the current scope (get(key) returns None afterward).
- begin(): open a new transaction (may be nested inside another).
- commit(): merge the innermost open transaction's changes (including deletes) into its enclosing scope (a parent transaction if one exists, else the base store). Return True; return False if no transaction is open.
- rollback(): discard the innermost open transaction's changes. Return True; return False if no transaction is open.

Semantics: within a transaction, get/set/delete act on a view that layers uncommitted changes over the enclosing scope. commit applies those changes one level down; rollback throws them away. Deletes must be tracked correctly through nesting (a key deleted in a transaction reads as None until commit/rollback).

Return ONLY the class in a single ```python code block.