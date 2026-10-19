def validate_title(title):
    if not title or not str(title).strip():
        raise ValueError("title required")
    return True
def validate_priority(p):
    if not isinstance(p, int) or isinstance(p, bool) or not (1 <= p <= 5):
        raise ValueError("priority must be an int in 1..5")
    return True
