"""Scaffold the 5-tier coding-complexity ladder. Each tier dir gets:
  PROMPT.txt  (the task spec given to a solver)
  starting files (for brownfield/multi-file tiers)
  test_*.py   (objective pytest grader)
Run: python scaffold.py   -> creates ./tasks/L1.. ./tasks/L5
"""
import os, textwrap
ROOT = os.path.join(os.path.dirname(__file__), "tasks")

def w(path, content):
    full = os.path.join(ROOT, path)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    open(full, "w", encoding="utf-8").write(textwrap.dedent(content).lstrip("\n"))

# ---------- L1: single function, greenfield ----------
w("L1_roman/PROMPT.txt", """
Create a file `solution.py` containing a function `roman_to_int(s: str) -> int`
that converts a Roman numeral string to its integer value (1..3999).
Only write solution.py.
""")
w("L1_roman/test_solution.py", """
from solution import roman_to_int
def test_cases():
    cases = {"I":1,"IV":4,"IX":9,"LVIII":58,"XL":40,"XCIX":99,"MCMXCIV":1994,"III":3}
    for k,v in cases.items():
        assert roman_to_int(k)==v, (k, roman_to_int(k), v)
""")

# ---------- L2: single-file module, greenfield ----------
w("L2_calc/PROMPT.txt", """
Create a file `solution.py` with a class `Calc` exposing a method
`eval(self, expr: str) -> float` that evaluates arithmetic expressions with
+ - * / , parentheses, unary minus, and standard operator precedence.
Return a float. Do NOT use Python's eval(); write a real tokenizer + parser.
Only write solution.py.
""")
w("L2_calc/test_solution.py", """
from solution import Calc
def test_cases():
    c = Calc()
    cases = {"2+3*4":14,"(2+3)*4":20,"10/4":2.5,"2*(3+4)-1":13,"1+2+3":6,
             "2*3*4":24,"(1+2)*(3+4)":21,"10-2-3":5,"8/2/2":2,"-5+3":-2}
    for expr,exp in cases.items():
        got = c.eval(expr)
        assert abs(got-exp)<1e-9, (expr, got, exp)
""")

# ---------- L3: brownfield fix (agentic) ----------
w("L3_fix/discount.py", """
def apply_discount(price, pct):
    # returns the price AFTER applying a pct% discount
    return price + price * pct / 100.0

def cart_total(items, discount_pct=0):
    # items: list of (unit_price, qty). Apply discount to the subtotal.
    subtotal = sum(p * q for p, q in items)
    return apply_discount(subtotal, discount_pct)

def cheapest(items):
    # return the lowest unit_price in items
    lo = items[0][0]
    for p, q in items:
        if p > lo:
            lo = p
    return lo
""")
w("L3_fix/PROMPT.txt", """
The module `discount.py` has bugs: `test_discount.py` fails. Fix `discount.py`
so all tests pass. Do not edit the tests. Keep the function signatures.
""")
w("L3_fix/test_discount.py", """
from discount import apply_discount, cart_total, cheapest
def test_apply_discount():
    assert apply_discount(100, 20) == 80
    assert apply_discount(50, 0) == 50
    assert apply_discount(200, 50) == 100
def test_cart_total():
    assert cart_total([(10,2),(5,4)], 0) == 40
    assert cart_total([(10,2),(5,4)], 10) == 36
def test_cheapest():
    assert cheapest([(10,1),(3,2),(7,1)]) == 3
""")

# ---------- L4: multi-file feature (agentic) ----------
w("L4_feature/models.py", """
from dataclasses import dataclass, field
@dataclass
class Item:
    name: str
    price: float
    tags: list = field(default_factory=list)
""")
w("L4_feature/store.py", """
from models import Item
class Store:
    def __init__(self):
        self._items = {}
    def add(self, item: Item):
        self._items[item.name] = item
    def get(self, name):
        return self._items.get(name)
    def all(self):
        return list(self._items.values())
""")
w("L4_feature/PROMPT.txt", """
Add a case-insensitive `search(self, query)` method to `Store` (in store.py)
that returns a list of Items whose `name` contains the query OR where the query
matches any of the item's `tags` (case-insensitive). Results sorted by name.
Make `test_search.py` pass. You may edit store.py (and models.py if needed).
""")
w("L4_feature/test_search.py", """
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
""")

# ---------- L5: long-horizon multi-file refactor (agentic) ----------
w("L5_refactor/calc/__init__.py", "")
w("L5_refactor/calc/ops.py", """
# Arithmetic operations. (Currently plain functions; no registry.)
def add(a, b): return a + b
def sub(a, b): return a - b
def mul(a, b): return a * b
""")
w("L5_refactor/calc/engine.py", """
from calc import ops
def compute(op, a, b):
    # Hard-coded dispatch. Extend this to a registry (see PROMPT).
    if op == "add": return ops.add(a, b)
    elif op == "sub": return ops.sub(a, b)
    elif op == "mul": return ops.mul(a, b)
    raise ValueError("unknown op: " + op)
""")
w("L5_refactor/test_existing.py", """
from calc.engine import compute
def test_existing_ops():
    assert compute("add",2,3)==5
    assert compute("sub",10,4)==6
    assert compute("mul",6,7)==42
""")
w("L5_refactor/PROMPT.txt", """
Refactor the `calc` package to a registry/plugin system, WITHOUT breaking
`test_existing.py`, and make `test_plugins.py` pass:
  1. In calc/ops.py, create a dict `REGISTRY` mapping op-name -> function, and a
     decorator `@op("name")` that registers a function into REGISTRY. Register
     add, sub, mul via the decorator.
  2. Add two new ops: `div` (a/b) and `pow` (a**b), registered the same way.
  3. Rewrite calc/engine.compute to look the op up in ops.REGISTRY (no if/elif
     chain) and raise ValueError for unknown ops.
Keep existing function behavior. Edit files under calc/ ; do not edit the tests.
""")
w("L5_refactor/test_plugins.py", """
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
""")

if __name__ == "__main__":
    import glob
    for p in sorted(glob.glob(os.path.join(ROOT, "L*"))):
        files = [f for f in os.listdir(p)]
        print(f"  {os.path.basename(p):14} {files}")
    print("scaffold done ->", ROOT)
