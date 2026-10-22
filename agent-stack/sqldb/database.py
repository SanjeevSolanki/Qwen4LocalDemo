"""Public API tying the mini SQL engine together."""

from executor import execute
from parser import parse
from storage import Storage


class Database:
    def __init__(self):
        self._storage = Storage()

    def execute(self, sql):
        return execute(parse(sql), self._storage)
