class TransactionalStore:
    _DELETED = object()  # sentinel: key explicitly deleted within a scope

    def __init__(self):
        self._base = {}        # committed-to-base storage
        self._stack = []        # open transactions, each a dict key -> value | _DELETED

    def _current(self):
        return self._stack[-1] if self._stack else self._base

    def set(self, key, value):
        self._current()[key] = value

    def get(self, key):
        for layer in reversed(self._stack):
            if key in layer:
                v = layer[key]
                return None if v is self._DELETED else v
        return self._base.get(key)

    def delete(self, key):
        if self._stack:
            self._current()[key] = self._DELETED  # mask the enclosing value
        else:
            self._base.pop(key, None)

    def begin(self):
        self._stack.append({})

    def commit(self):
        if not self._stack:
            return False
        top = self._stack.pop()
        target = self._current()          # parent transaction, or base
        into_base = not self._stack
        for k, v in top.items():
            if v is self._DELETED:
                if into_base:
                    target.pop(k, None)   # base stores no sentinels
                else:
                    target[k] = self._DELETED
            else:
                target[k] = v
        return True

    def rollback(self):
        if not self._stack:
            return False
        self._stack.pop()
        return True
