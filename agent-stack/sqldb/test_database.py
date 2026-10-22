"""End-to-end tests for the Database facade."""

import pytest

from database import Database


def test_create_insert_select_where_end_to_end():
    db = Database()
    assert db.execute("CREATE TABLE users (id, name)") is None
    assert db.execute("INSERT INTO users VALUES (1, 'a')") is None
    assert db.execute("INSERT INTO users VALUES (2, 'b')") is None
    res = db.execute("SELECT name FROM users WHERE id = 1")
    assert res == [{"name": "a"}]


def test_create_insert_aggregate_end_to_end():
    db = Database()
    assert db.execute("CREATE TABLE users (id, name, age)") is None
    assert db.execute("INSERT INTO users VALUES (1, 'a', 10)") is None
    assert db.execute("INSERT INTO users VALUES (2, 'b', 20)") is None
    res = db.execute("SELECT COUNT(*) FROM users")
    assert res == [{"COUNT(*)": 2}]
