import pytest
from users import register_user

def test_valid():
    u = register_user("Alice", "alice@example.com", "secret123")
    assert u == {"name": "Alice", "email": "alice@example.com", "password": "secret123"}

def test_empty_name():
    with pytest.raises(ValueError): register_user("", "a@b.com", "secret123")

def test_whitespace_name():
    with pytest.raises(ValueError): register_user("   ", "a@b.com", "secret123")

def test_bad_email_no_at():
    with pytest.raises(ValueError): register_user("Bob", "not-an-email", "secret123")

def test_bad_email_no_domain():
    with pytest.raises(ValueError): register_user("Bob", "bob@", "secret123")

def test_short_password():
    with pytest.raises(ValueError): register_user("Bob", "b@c.com", "short")

def test_none_inputs():
    with pytest.raises(ValueError): register_user(None, "b@c.com", "secret123")
