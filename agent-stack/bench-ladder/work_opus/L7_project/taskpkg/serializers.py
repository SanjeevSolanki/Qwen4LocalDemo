def to_dict(task):
    return {"id": task.id, "title": task.title, "done": task.done,
            "tags": list(task.tags), "priority": task.priority}
