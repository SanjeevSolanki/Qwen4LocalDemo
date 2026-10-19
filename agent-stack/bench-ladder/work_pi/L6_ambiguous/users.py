import re

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def register_user(name, email, password):
    if not isinstance(name, str) or not name.strip():
        raise ValueError("name must be a non-empty string")

    if not isinstance(email, str) or not EMAIL_RE.match(email.strip()):
        raise ValueError("email must be a valid email address")

    if not isinstance(password, str) or len(password) < 8:
        raise ValueError("password must be a string of at least 8 characters")

    return {"name": name, "email": email, "password": password}
