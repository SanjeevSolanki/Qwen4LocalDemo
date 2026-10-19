def register_user(name, email, password):
    if not isinstance(name, str) or not name.strip():
        raise ValueError("invalid name")
    if not isinstance(email, str) or "@" not in email:
        raise ValueError("invalid email")
    local, _, domain = email.partition("@")
    if not local or not domain or "." not in domain:
        raise ValueError("invalid email")
    if not isinstance(password, str) or len(password) < 8:
        raise ValueError("password too short")
    return {"name": name, "email": email, "password": password}
