"""HIDDEN grader for the mini-SQL engine (the solver never sees this).
Usage: python hidden_tests.py <engine.py>  -> prints passed/total."""
import sys, importlib.util

def load(path):
    spec = importlib.util.spec_from_file_location("eng", path)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m.Database

def tests(Database):
    T = []
    def t(fn): T.append((fn.__name__, fn)); return fn

    @t
    def create_and_select_empty(D):
        d = D(); d.execute("CREATE TABLE t (a, b)")
        return d.execute("SELECT * FROM t") == []
    @t
    def insert_and_select_star(D):
        d = D(); d.execute("CREATE TABLE t (a, b)"); d.execute("INSERT INTO t VALUES (1, 'x')")
        return d.execute("SELECT * FROM t") == [{"a": 1, "b": "x"}]
    @t
    def insert_named_columns(D):
        d = D(); d.execute("CREATE TABLE t (a, b)"); d.execute("INSERT INTO t (b, a) VALUES ('y', 2)")
        return d.execute("SELECT * FROM t") == [{"a": 2, "b": "y"}]
    @t
    def insert_partial_columns_null(D):
        d = D(); d.execute("CREATE TABLE t (a, b)"); d.execute("INSERT INTO t (a) VALUES (5)")
        return d.execute("SELECT * FROM t") == [{"a": 5, "b": None}]
    @t
    def select_specific_columns(D):
        d = D(); d.execute("CREATE TABLE t (a, b, c)"); d.execute("INSERT INTO t VALUES (1,2,3)")
        return d.execute("SELECT a, c FROM t") == [{"a": 1, "c": 3}]
    @t
    def float_and_string_literals(D):
        d = D(); d.execute("CREATE TABLE t (x, s)"); d.execute("INSERT INTO t VALUES (3.5, 'hi there')")
        return d.execute("SELECT * FROM t") == [{"x": 3.5, "s": "hi there"}]
    @t
    def string_with_escaped_quote(D):
        d = D(); d.execute("CREATE TABLE t (s)"); d.execute("INSERT INTO t VALUES ('it''s ok')")
        return d.execute("SELECT * FROM t") == [{"s": "it's ok"}]
    @t
    def where_equals(D):
        d = _seed(D); return [r["name"] for r in d.execute("SELECT name FROM people WHERE age = 30")] == ["Bob"]
    @t
    def where_not_equals(D):
        d = _seed(D); return sorted(r["name"] for r in d.execute("SELECT name FROM people WHERE age != 30")) == ["Ann", "Cy", "Dee"]
    @t
    def where_less_greater(D):
        d = _seed(D)
        lt = sorted(r["name"] for r in d.execute("SELECT name FROM people WHERE age < 30"))
        gt = sorted(r["name"] for r in d.execute("SELECT name FROM people WHERE age > 30"))
        return lt == ["Ann"] and gt == ["Cy", "Dee"]
    @t
    def where_le_ge(D):
        d = _seed(D)
        return sorted(r["name"] for r in d.execute("SELECT name FROM people WHERE age <= 30")) == ["Ann", "Bob"]
    @t
    def where_string_eq(D):
        d = _seed(D); return [r["age"] for r in d.execute("SELECT age FROM people WHERE name = 'Cy'")] == [40]
    @t
    def where_and(D):
        d = _seed(D)
        return [r["name"] for r in d.execute("SELECT name FROM people WHERE age > 26 AND age < 40")] == ["Bob"]
    @t
    def where_or(D):
        d = _seed(D)
        return sorted(r["name"] for r in d.execute("SELECT name FROM people WHERE age = 25 OR age = 40")) == ["Ann", "Cy", "Dee"]
    @t
    def where_and_or_precedence(D):
        # AND binds tighter than OR: age=25 OR (age>30 AND name='Cy')
        d = _seed(D)
        got = sorted(r["name"] for r in d.execute("SELECT name FROM people WHERE age = 25 OR age > 30 AND name = 'Cy'"))
        return got == ["Ann", "Cy"]
    @t
    def where_parens_override(D):
        d = _seed(D)
        got = sorted(r["name"] for r in d.execute("SELECT name FROM people WHERE (age = 25 OR age = 30) AND age > 26"))
        return got == ["Bob"]
    @t
    def order_by_asc(D):
        d = _seed(D)
        return [r["age"] for r in d.execute("SELECT age FROM people ORDER BY age")] == [25, 30, 40, 40]
    @t
    def order_by_desc(D):
        d = _seed(D)
        return [r["age"] for r in d.execute("SELECT age FROM people ORDER BY age DESC")] == [40, 40, 30, 25]
    @t
    def order_by_string(D):
        d = _seed(D)
        return [r["name"] for r in d.execute("SELECT name FROM people ORDER BY name")] == ["Ann", "Bob", "Cy", "Dee"]
    @t
    def limit(D):
        d = _seed(D)
        return [r["age"] for r in d.execute("SELECT age FROM people ORDER BY age LIMIT 2")] == [25, 30]
    @t
    def where_order_limit_combo(D):
        d = _seed(D)
        return [r["name"] for r in d.execute("SELECT name FROM people WHERE age >= 30 ORDER BY name DESC LIMIT 2")] == ["Dee", "Cy"]
    @t
    def count_star(D):
        d = _seed(D); return d.execute("SELECT COUNT(*) FROM people") == [{"COUNT(*)": 4}]
    @t
    def count_column_ignores_null(D):
        d = D(); d.execute("CREATE TABLE t (a)"); d.execute("INSERT INTO t VALUES (1)")
        d.execute("INSERT INTO t VALUES (NULL)"); d.execute("INSERT INTO t VALUES (3)")
        return d.execute("SELECT COUNT(a) FROM t") == [{"COUNT(a)": 2}]
    @t
    def sum_avg(D):
        d = _seed(D); r = d.execute("SELECT SUM(age) FROM people")[0]
        a = d.execute("SELECT AVG(age) FROM people")[0]
        return r["SUM(age)"] == 135 and abs(a["AVG(age)"] - 33.75) < 1e-9
    @t
    def min_max(D):
        d = _seed(D)
        return d.execute("SELECT MIN(age) FROM people")[0]["MIN(age)"] == 25 and \
               d.execute("SELECT MAX(age) FROM people")[0]["MAX(age)"] == 40
    @t
    def aggregate_with_where(D):
        d = _seed(D)
        return d.execute("SELECT COUNT(*) FROM people WHERE age >= 30") == [{"COUNT(*)": 3}]
    @t
    def group_by_count(D):
        d = _seed(D)
        got = {tuple(r.items()) for r in d.execute("SELECT city, COUNT(*) FROM people GROUP BY city")}
        return got == {(("city", "NYC"), ("COUNT(*)", 2)), (("city", "LA"), ("COUNT(*)", 2))}
    @t
    def group_by_sum(D):
        d = _seed(D)
        res = {r["city"]: r["SUM(age)"] for r in d.execute("SELECT city, SUM(age) FROM people GROUP BY city")}
        return res == {"NYC": 55, "LA": 80}
    @t
    def group_by_order(D):
        d = _seed(D)
        rows = d.execute("SELECT city, COUNT(*) FROM people GROUP BY city ORDER BY city")
        return [r["city"] for r in rows] == ["LA", "NYC"]
    @t
    def error_unknown_table(D):
        d = D()
        try: d.execute("SELECT * FROM nope"); return False
        except ValueError: return True
    @t
    def error_unknown_column(D):
        d = _seed(D)
        try: d.execute("SELECT nope FROM people"); return False
        except ValueError: return True
    @t
    def error_duplicate_table(D):
        d = D(); d.execute("CREATE TABLE t (a)")
        try: d.execute("CREATE TABLE t (a)"); return False
        except ValueError: return True
    @t
    def error_value_count_mismatch(D):
        d = D(); d.execute("CREATE TABLE t (a, b)")
        try: d.execute("INSERT INTO t VALUES (1)"); return False
        except ValueError: return True
    @t
    def error_parse(D):
        d = D()
        try: d.execute("SELCT * FROM t"); return False
        except ValueError: return True
    @t
    def multiple_rows_preserve_insert_order(D):
        d = D(); d.execute("CREATE TABLE t (a)")
        for i in [3, 1, 2]: d.execute(f"INSERT INTO t VALUES ({i})")
        return [r["a"] for r in d.execute("SELECT a FROM t")] == [3, 1, 2]
    @t
    def delete_with_where(D):
        d = _seed(D); d.execute("DELETE FROM people WHERE age = 40")
        return [r["name"] for r in d.execute("SELECT name FROM people ORDER BY name")] == ["Ann", "Bob"]
    @t
    def delete_all(D):
        d = _seed(D); d.execute("DELETE FROM people")
        return d.execute("SELECT * FROM people") == []
    @t
    def update_with_where(D):
        d = _seed(D); d.execute("UPDATE people SET city = 'SF' WHERE name = 'Ann'")
        return d.execute("SELECT city FROM people WHERE name = 'Ann'") == [{"city": "SF"}]
    @t
    def update_multi_assign(D):
        d = _seed(D); d.execute("UPDATE people SET age = 99, city = 'Z' WHERE name = 'Bob'")
        r = d.execute("SELECT age, city FROM people WHERE name = 'Bob'")
        return r == [{"age": 99, "city": "Z"}]
    @t
    def select_distinct(D):
        d = _seed(D)
        return [r["city"] for r in d.execute("SELECT DISTINCT city FROM people ORDER BY city")] == ["LA", "NYC"]
    @t
    def select_distinct_numbers(D):
        d = _seed(D)
        return [r["age"] for r in d.execute("SELECT DISTINCT age FROM people ORDER BY age")] == [25, 30, 40]
    return T

def _seed(D):
    d = D(); d.execute("CREATE TABLE people (name, age, city)")
    d.execute("INSERT INTO people VALUES ('Ann', 25, 'NYC')")
    d.execute("INSERT INTO people VALUES ('Bob', 30, 'NYC')")
    d.execute("INSERT INTO people VALUES ('Cy', 40, 'LA')")
    d.execute("INSERT INTO people VALUES ('Dee', 40, 'LA')")
    return d

def grade(Database):
    T = tests(Database); passed = []; fails = []
    for name, fn in T:
        try: ok = bool(fn(Database))
        except Exception: ok = False
        (passed if ok else fails).append(name)
    return len(passed), len(T), fails

if __name__ == "__main__":
    Database = load(sys.argv[1])
    p, n, fails = grade(Database)
    print(f"{p}/{n}" + (f"  | failed: {', '.join(fails)}" if fails else "  [ALL PASS]"))
