from dataclasses import dataclass, field
@dataclass
class Task:
    id: int
    title: str
    done: bool = False
    tags: list = field(default_factory=list)
    priority: int = 3
