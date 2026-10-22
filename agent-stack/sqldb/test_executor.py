"""Tests for the mini SQL executor."""

import pytest

import nodes
from executor import execute, eval_expr
from storage import Storage


def make_storage_with_users():
    storage = Storage()
    storage.create_table("users", ["id", "name", "age"])
    t = storage.get_table("users")
    t.insert({"id": 1, "name": "a", "age": 1})
    t.insert({"id": 2, "name": "b", "age": 2})
    t.insert({"id": 3, "name": "c", "age": 3})
    return storage


def test_execute_create_table_returns_none():
    storage = Storage()
    assert execute(nodes.CreateTable(name="users", columns=["id", "name"]), storage) is None


def test_execute_insert_positional():
    storage = Storage()
    storage.create_table("users", ["id", "name"])
    stmt = nodes.Insert(table="users", columns=None, values=[nodes.Literal(1), nodes.Literal("x")])
    assert execute(stmt, storage) is None
    t = storage.get_table("users")
    assert t.rows == [{"id": 1, "name": "x"}]


def test_execute_insert_named_with_null_default():
    storage = Storage()
    storage.create_table("users", ["id", "name", "age"])
    stmt = nodes.Insert(table="users", columns=["id", "age"], values=[nodes.Literal(1), nodes.Literal(30)])
    assert execute(stmt, storage) is None
    t = storage.get_table("users")
    assert t.rows == [{"id": 1, "name": None, "age": 30}]


def test_execute_insert_arity_mismatch_raises():
    storage = Storage()
    storage.create_table("users", ["id", "name"])
    stmt = nodes.Insert(table="users", columns=None, values=[nodes.Literal(1)])
    with pytest.raises(ValueError):
        execute(stmt, storage)


def test_execute_insert_unknown_column_raises():
    storage = Storage()
    storage.create_table("users", ["id", "name"])
    stmt = nodes.Insert(table="users", columns=["nope"], values=[nodes.Literal(1)])
    with pytest.raises(ValueError):
        execute(stmt, storage)


def test_eval_expr():
    assert eval_expr(nodes.Literal(5), {}) == 5
    assert eval_expr(nodes.ColumnRef("age"), {"age": 3}) == 3
    with pytest.raises(ValueError):
        eval_expr(nodes.ColumnRef("nope"), {})
    eq = nodes.BinaryOp(op="=", left=nodes.ColumnRef("id"), right=nodes.Literal(1))
    assert eval_expr(eq, {"id": 1}) is True
    cmp_null = nodes.BinaryOp(op="=", left=nodes.ColumnRef("id"), right=nodes.Literal(None))
    assert eval_expr(cmp_null, {"id": 1}) is False
    not_node = nodes.Not(operand=nodes.Literal(True))
    assert eval_expr(not_node, {}) is False


def test_execute_select_star():
    storage = make_storage_with_users()
    stmt = nodes.Select(items=[nodes.Star()], table="users", where=None, group_by=[], order_by=None, limit=None, distinct=False)
    res = execute(stmt, storage)
    assert res == [
        {"id": 1, "name": "a", "age": 1},
        {"id": 2, "name": "b", "age": 2},
        {"id": 3, "name": "c", "age": 3},
    ]


def test_execute_select_where():
    storage = make_storage_with_users()
    stmt = nodes.Select(
        items=[nodes.ColumnRef("name")],
        table="users",
        where=nodes.BinaryOp(op="=", left=nodes.ColumnRef("id"), right=nodes.Literal(2)),
        group_by=[],
        order_by=None,
        limit=None,
        distinct=False,
    )
    res = execute(stmt, storage)
    assert res == [{"name": "b"}]


def test_execute_select_aggregate_group_by():
    storage = Storage()
    storage.create_table("users", ["id", "name", "age"])
    t = storage.get_table("users")
    t.insert({"id": 1, "name": "a", "age": 1})
    t.insert({"id": 2, "name": "b", "age": 1})
    t.insert({"id": 3, "name": "c", "age": 2})
    stmt = nodes.Select(
        items=[nodes.Aggregate(func="COUNT", arg=None, star=True, text="COUNT(*)")],
        table="users",
        where=None,
        group_by=["age"],
        order_by=None,
        limit=None,
        distinct=False,
    )
    res = execute(stmt, storage)
    assert res == [{"COUNT(*)": 2}, {"COUNT(*)": 1}]


def test_execute_select_aggregate_no_group_by():
    storage = make_storage_with_users()
    stmt = nodes.Select(
        items=[nodes.Aggregate(func="SUM", arg="age", star=False, text="SUM(age)")],
        table="users",
        where=None,
        group_by=[],
        order_by=None,
        limit=None,
        distinct=False,
    )
    res = execute(stmt, storage)
    assert res == [{"SUM(age)": 6}]


def test_execute_select_order_by_limit_distinct():
    storage = make_storage_with_users()
    stmt = nodes.Select(
        items=[nodes.Star()],
        table="users",
        where=None,
        group_by=[],
        order_by=nodes.OrderBy(column="id", desc=True),
        limit=2,
        distinct=False,
    )
    res = execute(stmt, storage)
    assert res == [
        {"id": 3, "name": "c", "age": 3},
        {"id": 2, "name": "b", "age": 2},
    ]


def test_execute_select_distinct():
    storage = Storage()
    storage.create_table("users", ["id", "name"])
    t = storage.get_table("users")
    t.insert({"id": 1, "name": "a"})
    t.insert({"id": 2, "name": "a"})
    t.insert({"id": 3, "name": "b"})
    stmt = nodes.Select(
        items=[nodes.ColumnRef("name")],
        table="users",
        where=None,
        group_by=[],
        order_by=None,
        limit=None,
        distinct=True,
    )
    res = execute(stmt, storage)
    assert res == [{"name": "a"}, {"name": "b"}]


def test_execute_delete():
    storage = make_storage_with_users()
    stmt = nodes.Delete(table="users", where=nodes.BinaryOp(op="=", left=nodes.ColumnRef("id"), right=nodes.Literal(2)))
    assert execute(stmt, storage) is None
    t = storage.get_table("users")
    assert [r["id"] for r in t.rows] == [1, 3]


def test_execute_delete_no_where_removes_all():
    storage = make_storage_with_users()
    stmt = nodes.Delete(table="users", where=None)
    assert execute(stmt, storage) is None
    t = storage.get_table("users")
    assert t.rows == []


def test_execute_update():
    storage = make_storage_with_users()
    stmt = nodes.Update(table="users", assignments=[("name", nodes.Literal("z"))], where=None)
    assert execute(stmt, storage) is None
    t = storage.get_table("users")
    assert t.rows[0]["name"] == "z"
    assert t.rows[1]["name"] == "z"


def test_execute_unknown_table_raises():
    storage = Storage()
    stmt = nodes.Select(items=[nodes.Star()], table="nope", where=None, group_by=[], order_by=None, limit=None, distinct=False)
    with pytest.raises(ValueError):
        execute(stmt, storage)
