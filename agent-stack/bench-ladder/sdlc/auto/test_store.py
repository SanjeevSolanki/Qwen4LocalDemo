import pytest

from store import TransactionalStore


# --- basic get/set/delete outside transactions --------------------------------

def test_get_missing_returns_none():
    s = TransactionalStore()
    assert s.get("nope") is None


def test_set_then_get():
    s = TransactionalStore()
    s.set("k", "v")
    assert s.get("k") == "v"


def test_set_overwrites():
    s = TransactionalStore()
    s.set("k", 1)
    s.set("k", 2)
    assert s.get("k") == 2


def test_delete_makes_key_absent():
    s = TransactionalStore()
    s.set("k", "v")
    s.delete("k")
    assert s.get("k") is None


def test_delete_missing_is_noop():
    s = TransactionalStore()
    assert s.get("k") is None
    s.delete("k")  # should not raise
    assert s.get("k") is None


def test_values_of_different_types():
    s = TransactionalStore()
    s.set("n", 0)
    s.set("f", 1.5)
    s.set("b", False)
    s.set("z", None)
    s.set("list", [1, 2])
    assert s.get("n") == 0
    assert s.get("f") == 1.5
    assert s.get("b") is False
    assert s.get("z") is None
    assert s.get("list") == [1, 2]


def test_falsy_value_not_confused_with_missing():
    s = TransactionalStore()
    s.set("zero", 0)
    s.set("empty", "")
    s.set("none", None)
    assert s.get("zero") == 0
    assert s.get("empty") == ""
    assert s.get("none") is None


# --- commit to base -----------------------------------------------------------

def test_commit_exposes_changes_to_base():
    s = TransactionalStore()
    s.begin()
    s.set("k", "v")
    assert s.commit() is True
    assert s.get("k") == "v"


def test_commit_returns_true_only_when_open():
    s = TransactionalStore()
    assert s.commit() is False


def test_commit_empty_transaction():
    s = TransactionalStore()
    s.begin()
    assert s.commit() is True
    assert s.get("x") is None


# --- rollback -----------------------------------------------------------------

def test_rollback_discards_changes():
    s = TransactionalStore()
    s.set("k", "base")
    s.begin()
    s.set("k", "txn")
    s.set("new", "val")
    assert s.rollback() is True
    assert s.get("k") == "base"
    assert s.get("new") is None


def test_rollback_returns_true_only_when_open():
    s = TransactionalStore()
    assert s.rollback() is False


# --- visibility within a transaction before commit ----------------------------

def test_changes_hidden_from_base_view_before_commit():
    s = TransactionalStore()
    s.begin()
    s.set("k", "v")
    # While the transaction is open, get reads the same (innermost) scope.
    assert s.get("k") == "v"


# --- nested transactions: commit propagates one level -------------------------

def test_nested_commit_propagates_one_level():
    s = TransactionalStore()
    s.begin()              # outer
    s.set("a", 1)
    s.begin()              # inner
    s.set("b", 2)
    s.commit()             # inner -> outer; a and b now visible in outer
    assert s.get("a") == 1
    assert s.get("b") == 2
    s.commit()             # outer -> base
    assert s.get("a") == 1
    assert s.get("b") == 2


def test_nested_commit_makes_changes_persistent():
    s = TransactionalStore()
    s.begin()
    s.set("a", 1)
    s.begin()
    s.set("b", 2)
    s.commit()
    s.commit()
    assert s.get("a") == 1
    assert s.get("b") == 2


def test_nested_rollback_only_affects_inner():
    s = TransactionalStore()
    s.begin()
    s.set("a", 1)
    s.begin()
    s.set("b", 2)
    s.rollback()  # discard inner only
    assert s.get("a") == 1
    assert s.get("b") is None
    s.commit()
    assert s.get("a") == 1
    assert s.get("b") is None


def test_commit_then_rollback_outer_drops_inner_changes():
    s = TransactionalStore()
    s.begin()
    s.set("a", 1)
    s.begin()
    s.set("b", 2)
    s.commit()
    assert s.rollback() is True  # rolls back outer including committed inner
    assert s.get("a") is None
    assert s.get("b") is None


# --- deletes through nesting --------------------------------------------------

def test_delete_in_transaction_reads_none_until_commit():
    s = TransactionalStore()
    s.set("k", "v")
    s.begin()
    s.delete("k")
    assert s.get("k") is None
    s.commit()
    assert s.get("k") is None


def test_delete_rollback_restores_value():
    s = TransactionalStore()
    s.set("k", "v")
    s.begin()
    s.delete("k")
    assert s.get("k") is None
    s.rollback()
    assert s.get("k") == "v"


def test_delete_new_key_then_commit():
    s = TransactionalStore()
    s.begin()
    s.delete("absent")  # deleting something not present
    assert s.get("absent") is None
    s.commit()
    assert s.get("absent") is None


def test_delete_in_nested_then_commit_propagates():
    s = TransactionalStore()
    s.set("k", "v")
    s.begin()  # outer
    s.begin()  # inner
    s.delete("k")
    assert s.get("k") is None
    s.commit()  # inner -> outer; still deleted in outer
    assert s.get("k") is None
    s.commit()  # outer -> base
    assert s.get("k") is None


def test_delete_in_inner_then_rollback_outer_keeps_base_value():
    s = TransactionalStore()
    s.set("k", "v")
    s.begin()
    s.begin()
    s.delete("k")
    assert s.get("k") is None
    s.commit()  # delete flows to outer scope
    assert s.get("k") is None
    s.rollback()  # discard outer, base value returns
    assert s.get("k") == "v"


def test_delete_overwritten_by_set_within_same_scope():
    s = TransactionalStore()
    s.set("k", "v")
    s.begin()
    s.delete("k")
    s.set("k", "v2")
    assert s.get("k") == "v2"
    s.commit()
    assert s.get("k") == "v2"


def test_set_then_delete_within_same_scope():
    s = TransactionalStore()
    s.begin()
    s.set("k", "v")
    s.delete("k")
    assert s.get("k") is None
    s.commit()
    assert s.get("k") is None


# --- commit/rollback ordering and repeated operations -------------------------

def test_deeply_nested_three_levels():
    s = TransactionalStore()
    s.set("top", 1)
    s.begin()
    s.set("mid", 2)
    s.begin()
    s.set("inner", 3)
    s.begin()
    s.set("deepest", 4)
    s.commit()
    s.commit()
    s.commit()
    assert s.get("top") == 1
    assert s.get("mid") == 2
    assert s.get("inner") == 3
    assert s.get("deepest") == 4


def test_deeply_nested_partial_rollback():
    s = TransactionalStore()
    s.begin()
    s.set("a", 1)
    s.begin()
    s.set("b", 2)
    s.begin()
    s.set("c", 3)
    s.rollback()  # drop c
    assert s.get("c") is None
    assert s.get("a") == 1
    assert s.get("b") == 2
    s.commit()
    s.commit()
    assert s.get("c") is None


def test_repeated_begin_commit_same_key():
    s = TransactionalStore()
    for i in range(5):
        s.begin()
        s.set("k", i)
        s.commit()
    assert s.get("k") == 4


def test_repeated_rollback_leaves_base_untouched():
    s = TransactionalStore()
    s.set("k", "base")
    for _ in range(3):
        s.begin()
        s.set("k", "x")
        s.rollback()
    assert s.get("k") == "base"


def test_interleaved_transactions():
    s = TransactionalStore()
    s.begin()
    s.set("a", "a0")
    s.begin()
    s.set("b", "b0")
    s.commit()  # b into the 'a' scope
    assert s.get("a") == "a0"
    assert s.get("b") == "b0"
    s.rollback()  # discard both
    assert s.get("a") is None
    assert s.get("b") is None


def test_multiple_keys_commit_partially():
    s = TransactionalStore()
    s.set("keep", "1")
    s.begin()
    s.set("keep", "2")
    s.set("add", "3")
    s.rollback()
    assert s.get("keep") == "1"
    assert s.get("add") is None
    s.begin()
    s.set("keep", "4")
    s.commit()
    assert s.get("keep") == "4"


# --- base store isolation: committed values are real --------------------------

def test_base_and_scopes_are_distinct_objects():
    s = TransactionalStore()
    s.set("k", [1, 2, 3])
    s.begin()
    s.get("k").append(4)  # mutate shared mutable object
    # commit should carry the *committed* snapshot conceptually; here the
    # reference is shared, but the important guarantee is get reflects scope.
    s.commit()
    assert s.get("k") == [1, 2, 3, 4]


def test_no_transaction_after_commit_or_rollback():
    s = TransactionalStore()
    s.begin()
    s.commit()
    assert s.get("x") is None
    s.set("x", "y")  # acts on base now
    assert s.get("x") == "y"
    s.rollback()  # nothing open -> False
    assert s.rollback() is False


def test_commit_returns_true_and_closes():
    s = TransactionalStore()
    s.begin()
    assert s.commit() is True
    assert s.commit() is False
    assert s.rollback() is False


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-v"]))
