class _Deleted:
    """Sentinel marking that a key was explicitly deleted in a scope."""

    __slots__ = ()

    def __repr__(self):
        return "<DELETED>"


_DELETED = _Deleted()


class TransactionalStore:
    """An in-memory key/value store with nested transactions.

    The base store is ``self._base``. Each open transaction is a scope dict
    pushed onto ``self._stack``. Reads layer uncommitted scopes over the base;
    writes/deletes apply to the current (innermost) scope. Deletes are recorded
    with a sentinel so they survive commit/rollback through nesting.
    """

    def __init__(self):
        self._base = {}
        self._stack = []  # each element is a dict scope (transaction layer)

    @property
    def _current(self):
        return self._stack[-1] if self._stack else self._base

    def set(self, key, value):
        self._current[key] = value

    def get(self, key):
        for scope in self._stack:
            if key in scope:
                value = scope[key]
                return None if value is _DELETED else value
        if key in self._base:
            value = self._base[key]
            return None if value is _DELETED else value
        return None

    def delete(self, key):
        self._current[key] = _DELETED

    def begin(self):
        self._stack.append({})

    def commit(self):
        if not self._stack:
            return False
        inner = self._stack.pop()
        parent = self._stack[-1] if self._stack else self._base
        for key, value in inner.items():
            parent[key] = value
        return True

    def rollback(self):
        if not self._stack:
            return False
        self._stack.pop()
        return True
