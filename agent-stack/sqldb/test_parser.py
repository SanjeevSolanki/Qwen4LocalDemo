"""Tests for the mini SQL dialect recursive-descent parser."""

import pytest

from lexer import Token, tokenize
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
from parser import parse


def test_parse_create_table():
    stmt = parse("CREATE TABLE users (id, name)")
    assert isinstance(stmt, CreateTable)
    assert stmt.name == "users"
    assert stmt.columns == ["id", "name"]


def test_parse_insert_positional():
    stmt = parse("INSERT INTO users VALUES (1, 'x', flag)")
    assert isinstance(stmt, Insert)
    assert stmt.table == "users"
    assert stmt.columns is None
    assert len(stmt.values) == 3
    assert stmt.values[0] == Literal(1)
    assert stmt.values[1] == Literal("x")
    assert isinstance(stmt.values[2], ColumnRef)
    assert stmt.values[2].name == "flag"


def test_parse_insert_named():
    stmt = parse("INSERT INTO users (a, b) VALUES (1, 2)")
    assert stmt.columns == ["a", "b"]
    assert stmt.values == [Literal(1), Literal(2)]


def test_parse_select_star():
    stmt = parse("SELECT * FROM users")
    assert isinstance(stmt, Select)
    assert stmt.items == [Star()]
    assert stmt.table == "users"
    assert stmt.where is None
    assert stmt.group_by == []
    assert stmt.order_by is None
    assert stmt.limit is None
    assert stmt.distinct is False


def test_parse_select_aggregate_count_star():
    stmt = parse("SELECT COUNT(*) FROM users")
    (agg,) = stmt.items
    assert isinstance(agg, Aggregate)
    assert agg.func == "COUNT"
    assert agg.arg is None
    assert agg.star is True
    assert agg.text == "COUNT(*)"


def test_parse_select_aggregate_max():
    stmt = parse("SELECT MAX(age) FROM users")
    (agg,) = stmt.items
    assert isinstance(agg, Aggregate)
    assert agg.func == "MAX"
    assert agg.arg == "age"
    assert agg.star is False
    assert agg.text == "MAX(age)"


def test_parse_select_distinct_column():
    stmt = parse("SELECT DISTINCT name FROM users")
    assert isinstance(stmt, Select)
    assert len(stmt.items) == 1
    assert isinstance(stmt.items[0], ColumnRef)
    assert stmt.items[0].name == "name"
    assert stmt.distinct is True


def test_parse_select_where_order_limit_group():
    stmt = parse("SELECT id FROM users GROUP BY id ORDER BY id DESC LIMIT 5")
    assert isinstance(stmt, Select)
    assert stmt.table == "users"
    assert stmt.group_by == ["id"]
    assert stmt.order_by == OrderBy(column="id", desc=True)
    assert stmt.limit == 5


def test_parse_where_and_precedence():
    stmt = parse("SELECT * FROM users WHERE age > 18 AND name = 'x'")
    where = stmt.where
    assert isinstance(where, BinaryOp)
    assert where.op == "AND"
    assert isinstance(where.left, BinaryOp)
    assert where.left.op == ">"
    assert isinstance(where.left.left, ColumnRef)
    assert where.left.left.name == "age"
    assert where.left.right == Literal(18)
    assert isinstance(where.right, BinaryOp)
    assert where.right.op == "="
    assert where.right.right == Literal("x")


def test_parse_where_or_not_parens():
    stmt = parse("SELECT * FROM t WHERE (a = 1 OR b = 2) AND NOT c = 3")
    where = stmt.where
    assert isinstance(where, BinaryOp)
    assert where.op == "AND"
    or_node = where.left
    assert isinstance(or_node, BinaryOp)
    assert or_node.op == "OR"
    not_node = where.right
    assert isinstance(not_node, Not)
    inner = not_node.operand
    assert isinstance(inner, BinaryOp)
    assert inner.op == "="


def test_parse_delete():
    stmt = parse("DELETE FROM users WHERE age > 5")
    assert isinstance(stmt, Delete)
    assert stmt.table == "users"
    assert isinstance(stmt.where, BinaryOp)
    assert stmt.where.op == ">"


def test_parse_update():
    stmt = parse("UPDATE users SET name = 'x', age = 5 WHERE id = 1")
    assert isinstance(stmt, Update)
    assert stmt.table == "users"
    assert len(stmt.assignments) == 2
    col0, val0 = stmt.assignments[0]
    assert col0 == "name"
    assert val0 == Literal("x")
    col1, val1 = stmt.assignments[1]
    assert col1 == "age"
    assert val1 == Literal(5)
    assert isinstance(stmt.where, BinaryOp)
    assert stmt.where.op == "="


def test_parse_update_assignment_value_type():
    stmt = parse("UPDATE t SET a = 9")
    assert isinstance(stmt, Update)
    assert len(stmt.assignments) == 1
    col, val = stmt.assignments[0]
    assert col == "a"
    assert isinstance(val, Literal)
    assert val == Literal(9)

    stmt2 = parse("UPDATE t SET a = b")
    assert len(stmt2.assignments) == 1
    col2, val2 = stmt2.assignments[0]
    assert col2 == "a"
    assert isinstance(val2, ColumnRef)
    assert val2.name == "b"


def test_parse_value_error_unsupported_statement():
    with pytest.raises(ValueError):
        parse("FOO bar baz")


def test_parse_value_error_missing_insert_values():
    with pytest.raises(ValueError):
        parse("INSERT INTO users VALUES")
