from models import Item
from store import Store
def _store():
    s = Store()
    for it in [Item("Apple",1.0,["fruit","red"]), Item("Banana",0.5,["fruit","yellow"]),
               Item("Carrot",0.3,["veg","orange"]), Item("Pineapple",2.0,["fruit"])]:
        s.add(it)
    return s
def test_name_substring():
    assert [i.name for i in _store().search("apple")] == ["Apple","Pineapple"]
def test_tag_match():
    assert [i.name for i in _store().search("veg")] == ["Carrot"]
def test_case_insensitive():
    assert [i.name for i in _store().search("FRUIT")] == ["Apple","Banana","Pineapple"]
def test_empty():
    assert _store().search("zzz") == []
