def validate_title(title):
    if not title or not str(title).strip():
        raise ValueError("title required")
    return True


def validate_priority(p):
    if not isinstance(p, int) or isinstance(p, bool):
        raise ValueError("priority must be an int")
    if p < 1 or p > 5:
        raise ValueError("priority out of range")
    return True
