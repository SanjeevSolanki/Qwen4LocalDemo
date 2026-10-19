class TransactionalStore:
    """An in-memory key/value store supporting nested transactions.

    Each open transaction records its own changes in a private scope that
    layers over the enclosing scope (another transaction or the base store).
    Reads fall through scopes from innermost to outermost; a key recorded as
    deleted reads as None.
    """

    _DELETED = object()  # sentinel marking a key deleted within a scope

    def __init__(self):
        self._base = {}      # committed data (outermost scope)
        self._stack = []     # stack of open transaction scopes (dicts)

    def _current(self):
        """Return the scope that writes currently target."""
        if self._stack:
            return self._stack[-1]
        return self._base

    def set(self, key, value):
        self._current()[key] = value

    def get(self, key):
        for scope in reversed(self._stack):
            if key in scope:
                value = scope[key]
                return None if value is self._DELETED else value
        base = self._base.get(key, None)
        return None if base is self._DELETED else base

    def delete(self, key):
        self._current()[key] = self._DELETED

    def begin(self):
        self._stack.append({})

    def commit(self):
        if not self._stack:
            return False
        scope = self._stack.pop()
        if self._stack:
            parent = self._stack[-1]
            for key, value in scope.items():
                parent[key] = value
        else:
            self._base.update(scope)
        return True

    def rollback(self):
        if not self._stack:
            return False
        self._stack.pop()
        return True
