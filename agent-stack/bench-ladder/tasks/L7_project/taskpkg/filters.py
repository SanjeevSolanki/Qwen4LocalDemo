def by_tag(tasks, tag):
    return [t for t in tasks if tag in t.tags]
def pending(tasks):
    return [t for t in tasks if not t.done]
