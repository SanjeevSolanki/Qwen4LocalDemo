from calc import ops
from calc.engine import compute
def test_registry_exists():
    assert isinstance(ops.REGISTRY, dict)
    assert set(["add","sub","mul","div","pow"]).issubset(ops.REGISTRY.keys())
def test_new_ops():
    assert compute("div",10,4)==2.5
    assert compute("pow",2,10)==1024
def test_registry_used():
    assert compute("add",1,1)==2
def test_unknown():
    import pytest
    try:
        compute("nope",1,2); assert False
    except ValueError:
        pass
