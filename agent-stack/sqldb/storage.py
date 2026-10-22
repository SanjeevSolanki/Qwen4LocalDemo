"""In-memory table storage backed by Table objects."""

from dataclasses import dataclass, field


@dataclass
class Table:
    columns: list[str]
    rows: list[dict] = field(default_factory=list)

    def insert(self, row: dict) -> None:
        self.rows.append(row)


class Storage:
    def __init__(self) -> None:
        self._tables: dict[str, Table] = {}

    def create_table(self, name: str, columns: list[str]) -> None:
        if name in self._tables:
            raise ValueError(f"table already exists: {name}")
        self._tables[name] = Table(columns=list(columns), rows=[])

    def get_table(self, name: str) -> Table:
        table = self._tables.get(name)
        if table is None:
            raise ValueError(f"table not found: {name}")
        return table

    def drop_table(self, name: str) -> None:
        if name not in self._tables:
            raise ValueError(f"table not found: {name}")
        del self._tables[name]
