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
