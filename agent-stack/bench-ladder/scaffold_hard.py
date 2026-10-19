"""Scaffold the HARD tiers L6 (ambiguous/underspecified) and L7 (multi-file, larger scope).
These are designed to probe where the frontier pulls ahead: judgment under ambiguity, and
coherence across many files. Run: python scaffold_hard.py"""
import os, textwrap
ROOT = os.path.join(os.path.dirname(__file__), "tasks")

def w(path, content):
    full = os.path.join(ROOT, path)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    open(full, "w", encoding="utf-8").write(textwrap.dedent(content).lstrip("\n"))

# ========== L6: AMBIGUOUS / UNDERSPECIFIED (judgment) ==========
# Vague prompt; tests encode the "sensible" interpretation a good engineer would infer.
w("L6_ambiguous/users.py", """
def register_user(name, email, password):
    # Currently accepts anything. Add sensible validation (see PROMPT).
    return {"name": name, "email": email, "password": password}
""")
w("L6_ambiguous/PROMPT.txt", """
Add sensible input validation to `register_user` in users.py so that obviously
invalid input is rejected by raising ValueError, while valid registrations keep
working and still return the same dict. Use your judgement about what counts as
invalid. Do not change the function signature. Only edit users.py.
""")
w("L6_ambiguous/test_users.py", """
import pytest
from users import register_user

def test_valid():
    u = register_user("Alice", "alice@example.com", "secret123")
    assert u == {"name": "Alice", "email": "alice@example.com", "password": "secret123"}

def test_empty_name():
    with pytest.raises(ValueError): register_user("", "a@b.com", "secret123")

def test_whitespace_name():
    with pytest.raises(ValueError): register_user("   ", "a@b.com", "secret123")

def test_bad_email_no_at():
    with pytest.raises(ValueError): register_user("Bob", "not-an-email", "secret123")

def test_bad_email_no_domain():
    with pytest.raises(ValueError): register_user("Bob", "bob@", "secret123")

def test_short_password():
    with pytest.raises(ValueError): register_user("Bob", "b@c.com", "short")

def test_none_inputs():
    with pytest.raises(ValueError): register_user(None, "b@c.com", "secret123")
""")

# ========== L7: MULTI-FILE, LARGER SCOPE (coherence at scale) ==========
# A small package; add a cross-cutting 'priority' feature end-to-end without breaking existing tests.
w("L7_project/taskpkg/__init__.py", "")
w("L7_project/taskpkg/models.py", """
from dataclasses import dataclass, field
@dataclass
class Task:
    id: int
    title: str
    done: bool = False
    tags: list = field(default_factory=list)
""")
w("L7_project/taskpkg/validators.py", """
def validate_title(title):
    if not title or not str(title).strip():
        raise ValueError("title required")
    return True
""")
w("L7_project/taskpkg/store.py", """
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
""")
w("L7_project/taskpkg/filters.py", """
def by_tag(tasks, tag):
    return [t for t in tasks if tag in t.tags]
def pending(tasks):
    return [t for t in tasks if not t.done]
""")
w("L7_project/taskpkg/serializers.py", """
def to_dict(task):
    return {"id": task.id, "title": task.title, "done": task.done, "tags": list(task.tags)}
""")
w("L7_project/taskpkg/service.py", """
from taskpkg.store import TaskStore
from taskpkg.serializers import to_dict
class TaskService:
    def __init__(self):
        self.store = TaskStore()
    def create(self, title, tags=None):
        return to_dict(self.store.add(title, tags))
    def list_all(self):
        return [to_dict(t) for t in self.store.all()]
""")
w("L7_project/test_existing.py", """
from taskpkg.service import TaskService
from taskpkg.filters import by_tag, pending
def test_create_and_list():
    s = TaskService()
    d = s.create("write report", ["work"])
    assert d["title"] == "write report" and d["id"] == 1 and d["done"] is False
    assert d["tags"] == ["work"]
def test_filters():
    s = TaskService()
    s.create("a", ["x"]); s.create("b", ["y"])
    all_t = s.store.all()
    assert len(by_tag(all_t, "x")) == 1
    assert len(pending(all_t)) == 2
""")
w("L7_project/PROMPT.txt", """
Add a `priority` feature to the taskpkg package, end-to-end, WITHOUT breaking
test_existing.py, and make test_priority.py pass:
  1. models.py: add an integer `priority` field to Task (default 3).
  2. validators.py: add `validate_priority(p)` that raises ValueError unless p is
     an int in 1..5.
  3. store.py: `add(...)` must accept a `priority=3` argument, validate it, and set
     it on the Task.
  4. serializers.py: include `priority` in the dict from `to_dict`.
  5. filters.py: add `by_priority(tasks, p)` returning tasks with that priority,
     and `sorted_by_priority(tasks)` returning tasks sorted ascending by priority.
  6. service.py: `create(...)` must accept and pass through `priority`.
Navigate the package and keep everything consistent. Do not edit the tests.
""")
w("L7_project/test_priority.py", """
import pytest
from taskpkg.service import TaskService
from taskpkg.store import TaskStore
from taskpkg.validators import validate_priority
from taskpkg.filters import by_priority, sorted_by_priority

def test_default_priority():
    s = TaskService()
    assert s.create("t")["priority"] == 3

def test_set_priority():
    s = TaskService()
    assert s.create("t", priority=1)["priority"] == 1

def test_validate_priority():
    with pytest.raises(ValueError): validate_priority(0)
    with pytest.raises(ValueError): validate_priority(6)
    with pytest.raises(ValueError): validate_priority("hi")
    assert validate_priority(3) is True

def test_store_rejects_bad_priority():
    st = TaskStore()
    with pytest.raises(ValueError): st.add("t", priority=9)

def test_by_priority():
    s = TaskService()
    s.create("a", priority=1); s.create("b", priority=5); s.create("c", priority=1)
    hi = by_priority(s.store.all(), 1)
    assert sorted(t.title for t in hi) == ["a", "c"]

def test_sorted_by_priority():
    s = TaskService()
    s.create("a", priority=5); s.create("b", priority=1); s.create("c", priority=3)
    order = [t.title for t in sorted_by_priority(s.store.all())]
    assert order == ["b", "c", "a"]
""")

if __name__ == "__main__":
    import glob
    for p in sorted(glob.glob(os.path.join(ROOT, "L6*")) + glob.glob(os.path.join(ROOT, "L7*"))):
        n = sum(len(fs) for _, _, fs in os.walk(p))
        print(f"  {os.path.basename(p):14} {n} files")
    print("hard tiers scaffolded.")
