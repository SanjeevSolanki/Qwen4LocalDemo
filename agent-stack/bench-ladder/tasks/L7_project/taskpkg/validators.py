def validate_title(title):
    if not title or not str(title).strip():
        raise ValueError("title required")
    return True
