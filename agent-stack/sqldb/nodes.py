"""AST node dataclasses for the mini SQL parser (data only, no logic)."""

from dataclasses import dataclass
from typing import Any


@dataclass
class CreateTable:
    name: str
    columns: list


@dataclass
class Insert:
    table: str
    columns: list[str] | None
    values: list


@dataclass
class Select:
    items: list
    table: str
    where: Any
    group_by: list[str]
    order_by: Any
    limit: int
    distinct: bool


@dataclass
class Delete:
    table: str
    where: Any


@dataclass
class Update:
    table: str
    assignments: list
    where: Any


@dataclass
class Star:
    """SELECT *."""


@dataclass
class ColumnRef:
    name: str


@dataclass
class Aggregate:
    func: str
    arg: str | None
    star: bool
    text: str


@dataclass
class Literal:
    value: Any


@dataclass
class BinaryOp:
    op: str
    left: Any
    right: Any


@dataclass
class Not:
    operand: Any


@dataclass
class OrderBy:
    column: str
    desc: bool
