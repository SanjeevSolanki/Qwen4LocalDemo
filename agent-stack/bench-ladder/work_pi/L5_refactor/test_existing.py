from calc.engine import compute
def test_existing_ops():
    assert compute("add",2,3)==5
    assert compute("sub",10,4)==6
    assert compute("mul",6,7)==42
