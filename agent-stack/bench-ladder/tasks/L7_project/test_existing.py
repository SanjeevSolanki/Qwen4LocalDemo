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
