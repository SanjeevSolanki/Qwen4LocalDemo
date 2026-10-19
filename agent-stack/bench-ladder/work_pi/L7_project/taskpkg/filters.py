def by_tag(tasks, tag):
    return [t for t in tasks if tag in t.tags]
def pending(tasks):
    return [t for t in tasks if not t.done]
def by_priority(tasks, p):
    return [t for t in tasks if t.priority == p]
def sorted_by_priority(tasks):
    return sorted(tasks, key=lambda t: t.priority)
