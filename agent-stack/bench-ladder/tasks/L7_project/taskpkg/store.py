from taskpkg.models import Task
class TaskStore:
    def __init__(self):
        self._tasks = {}
        self._next = 1
    def add(self, title, tags=None):
        from taskpkg.validators import validate_title
        validate_title(title)
        t = Task(id=self._next, title=title, tags=tags or [])
        self._tasks[t.id] = t
        self._next += 1
        return t
    def get(self, tid):
        return self._tasks.get(tid)
    def all(self):
        return list(self._tasks.values())
