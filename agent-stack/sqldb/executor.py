"""In-memory executor for mini SQL statements."""

from typing import Any

import nodes
from storage import Storage, Table


def eval_expr(expr, row: dict) -> Any:
    """Evaluate an expression node against a row (Literal / ColumnRef / Not / BinaryOp)."""
    if isinstance(expr, nodes.Literal):
        return expr.value
    if isinstance(expr, nodes.ColumnRef):
        if expr.name not in row:
            raise ValueError(f"unknown column: {expr.name}")
        return row[expr.name]
    if isinstance(expr, nodes.Not):
        return not eval_expr(expr.operand, row)
    if isinstance(expr, nodes.BinaryOp):
        op = expr.op
        left = eval_expr(expr.left, row)
        right = eval_expr(expr.right, row)
        if op == "AND":
            return bool(left) and bool(right)
        if op == "OR":
            return bool(left) or bool(right)
        if left is None or right is None:
            return False
        if op == "=":
            return left == right
        if op in ("!=", "<>"):
            return left != right
        if op == "<":
            return left < right
        if op == "<=":
            return left <= right
        if op == ">":
            return left > right
        if op == ">=":
            return left >= right
        raise ValueError(f"unknown operator: {op}")
    raise ValueError(f"unsupported expression: {expr}")


def _aggregate_value(item: nodes.Aggregate, group: list[dict]) -> Any:
    func = item.func
    if item.star:
        if func == "COUNT":
            return len(group)
        raise ValueError(f"aggregate {func} does not support '*'")
    values = [r.get(item.arg) for r in group if r.get(item.arg) is not None]
    if func == "COUNT":
        return len(values)
    if func == "SUM":
        return sum(values) if values else 0
    if func == "AVG":
        return sum(values) / len(values) if values else 0
    if func == "MIN":
        return min(values) if values else None
    if func == "MAX":
        return max(values) if values else None
    raise ValueError(f"unknown aggregate: {func}")


def execute(stmt, storage: Storage) -> list[dict] | None:
    if isinstance(stmt, nodes.CreateTable):
        storage.create_table(stmt.name, stmt.columns)
        return None
    if isinstance(stmt, nodes.Insert):
        t = storage.get_table(stmt.table)
        if stmt.columns is None:
            if len(stmt.values) != len(t.columns):
                raise ValueError(f"insert arity mismatch: {len(stmt.values)} values vs {len(t.columns)} columns")
            row = {col: eval_expr(val, {}) for col, val in zip(t.columns, stmt.values)}
        else:
            if len(stmt.values) != len(stmt.columns):
                raise ValueError(f"insert arity mismatch: {len(stmt.values)} values vs {len(stmt.columns)} columns")
            row = {col: None for col in t.columns}
            for col, val in zip(stmt.columns, stmt.values):
                if col not in t.columns:
                    raise ValueError(f"unknown column: {col}")
                row[col] = eval_expr(val, row)
        t.insert(row)
        return None
    if isinstance(stmt, nodes.Delete):
        t = storage.get_table(stmt.table)
        if stmt.where is None:
            kept = []  # no WHERE = delete all rows
        else:
            kept = [r for r in t.rows if not eval_expr(stmt.where, r)]
        t.rows[:] = kept
        return None
    if isinstance(stmt, nodes.Update):
        t = storage.get_table(stmt.table)
        targets = list(t.rows) if stmt.where is None else [r for r in t.rows if eval_expr(stmt.where, r)]
        for row in targets:
            for col, val in stmt.assignments:
                if col not in t.columns:
                    raise ValueError(f"unknown column: {col}")
                row[col] = eval_expr(val, row)
        return None
    if isinstance(stmt, nodes.Select):
        t = storage.get_table(stmt.table)
        rows = list(t.rows)
        if stmt.where is not None:
            rows = [r for r in rows if eval_expr(stmt.where, r)]
        result: list[dict] = []
        if any(isinstance(it, nodes.Aggregate) for it in stmt.items) or stmt.group_by:
            groups: list[list[dict]] = []
            if stmt.group_by:
                grouped: dict[tuple, list[dict]] = {}
                order: list[tuple] = []
                for r in rows:
                    key = tuple(r.get(c) for c in stmt.group_by)
                    if key not in grouped:
                        grouped[key] = []
                        order.append(key)
                    grouped[key].append(r)
                groups = [grouped[k] for k in order]
            else:
                groups = [rows]
            for group in groups:
                out: dict = {}
                for item in stmt.items:
                    if isinstance(item, nodes.Aggregate):
                        out[item.text] = _aggregate_value(item, group)
                    elif isinstance(item, nodes.ColumnRef):
                        out[item.name] = group[0].get(item.name) if group else None
                    elif isinstance(item, nodes.Star):
                        for col in t.columns:
                            out[col] = group[0].get(col) if group else None
                result.append(out)
        else:
            for r in rows:
                out: dict = {}
                for item in stmt.items:
                    if isinstance(item, nodes.Star):
                        for col in t.columns:
                            out[col] = r.get(col)
                    elif isinstance(item, nodes.ColumnRef):
                        out[item.name] = eval_expr(item, r)
                    else:
                        raise ValueError(f"unsupported select item: {item}")
                result.append(out)
        if stmt.distinct:
            deduped: list[dict] = []
            for r in result:
                if r not in deduped:
                    deduped.append(r)
            result = deduped
        order_by = stmt.order_by
        if order_by is not None:
            result = sorted(result, key=lambda r: r.get(order_by.column), reverse=order_by.desc)
        if stmt.limit is not None:
            result = result[: stmt.limit]
        return result
    raise ValueError(f"unknown statement: {stmt}")
