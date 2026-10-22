"""Tests for the SQL AST node dataclasses."""

from nodes import (
    Aggregate,
    BinaryOp,
    ColumnRef,
    CreateTable,
    Delete,
    Insert,
    Literal,
    Not,
    OrderBy,
    Select,
    Star,
    Update,
)


def test_create_table_fields():
    node = CreateTable(name="users", columns=["id", "name"])
    assert node.name == "users"
    assert node.columns == ["id", "name"]


def test_insert_positional_columns_none():
    node = Insert(table="users", columns=None, values=[Literal(1)])
    assert node.table == "users"
    assert node.columns is None
    assert node.values == [Literal(1)]


def test_insert_named_columns():
    node = Insert(table="users", columns=["a", "b"], values=[Literal(1), Literal(2)])
    assert node.columns == ["a", "b"]
    assert node.values == [Literal(1), Literal(2)]


def test_select_fields():
    star = Star()
    where = Literal(1)
    order = OrderBy(column="id", desc=False)
    node = Select(
        items=[star],
        table="users",
        where=where,
        group_by=[],
        order_by=order,
        limit=10,
        distinct=False,
    )
    assert node.items == [star]
    assert node.table == "users"
    assert node.where == where
    assert node.group_by == []
    assert node.order_by == order
    assert node.limit == 10
    assert node.distinct is False


def test_delete_fields():
    where = BinaryOp(op="=", left=ColumnRef("id"), right=Literal(1))
    node = Delete(table="users", where=where)
    assert node.table == "users"
    assert node.where == where


def test_update_fields():
    assignment = BinaryOp(op="=", left=ColumnRef("name"), right=Literal("x"))
    where = Literal(1)
    node = Update(table="users", assignments=[assignment], where=where)
    assert node.table == "users"
    assert node.assignments == [assignment]
    assert node.where == where


def test_aggregate_fields():
    agg = Aggregate(func="COUNT", arg=None, star=True, text="COUNT(*)")
    assert agg.func == "COUNT"
    assert agg.arg is None
    assert agg.star is True
    assert agg.text == "COUNT(*)"


def test_expression_nodes():
    lit = Literal(5)
    ref = ColumnRef("age")
    op = BinaryOp(op=">", left=ref, right=lit)
    not_node = Not(operand=lit)
    assert lit.value == 5
    assert ref.name == "age"
    assert op.op == ">"
    assert op.left == ref
    assert op.right == lit
    assert not_node.operand == lit


def test_order_by_fields():
    ob = OrderBy(column="id", desc=True)
    assert ob.column == "id"
    assert ob.desc is True
