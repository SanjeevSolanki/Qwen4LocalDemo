"""Tests for the in-memory table storage."""

import pytest

from storage import Storage, Table


def test_create_and_get_table():
    storage = Storage()
    storage.create_table("users", ["id", "name"])
    table = storage.get_table("users")
    assert table.columns == ["id", "name"]
    assert table.rows == []


def test_create_table_duplicate_raises():
    storage = Storage()
    storage.create_table("users", ["id"])
    with pytest.raises(ValueError):
        storage.create_table("users", ["id"])


def test_get_table_missing_raises():
    storage = Storage()
    with pytest.raises(ValueError):
        storage.get_table("missing")


def test_insert_appends_row():
    storage = Storage()
    storage.create_table("users", ["id"])
    table = storage.get_table("users")
    table.insert({"id": 1})
    table.insert({"id": 2})
    assert len(table.rows) == 2
    assert table.rows[0] == {"id": 1}
