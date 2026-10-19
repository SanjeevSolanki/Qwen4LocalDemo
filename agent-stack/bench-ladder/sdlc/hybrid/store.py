class TransactionalStore:
    def __init__(self):
        self._base = {}
        self._stack = []

    def _scope(self):
        return self._stack[-1] if self._stack else self._base

    def set(self, key, value):
        self._scope()[key] = value

    def get(self, key):
        for scope in reversed(self._stack):
            if key in scope:
                return scope[key]
        return self._base.get(key)

    def delete(self, key):
        self._scope()[key] = None

    def begin(self):
        self._stack.append({})

    def commit(self):
        if not self._stack:
            return False
        inner = self._stack.pop()
        if self._stack:
            outer = self._stack[-1]
            for k, v in inner.items():
                outer[k] = v
        else:
            self._base.update(inner)
        return True

    def rollback(self):
        if not self._stack:
            return False
        self._stack.pop()
        return True
