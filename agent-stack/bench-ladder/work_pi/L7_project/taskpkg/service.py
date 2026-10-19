from taskpkg.store import TaskStore
from taskpkg.serializers import to_dict
class TaskService:
    def __init__(self):
        self.store = TaskStore()
    def create(self, title, tags=None, priority=3):
        return to_dict(self.store.add(title, tags, priority=priority))
    def list_all(self):
        return [to_dict(t) for t in self.store.all()]
