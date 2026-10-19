"""Reference mini-SQL engine (frontier/Opus implementation).
Supports CREATE TABLE, INSERT, SELECT with WHERE/ORDER BY/LIMIT/aggregates/GROUP BY.
API: Database().execute(sql) -> list[dict] for SELECT, None for CREATE/INSERT. Raises ValueError on errors.
"""

# ----------------------------- Tokenizer -----------------------------
KEYWORDS = {"CREATE", "TABLE", "INSERT", "INTO", "VALUES", "SELECT", "FROM",
            "WHERE", "AND", "OR", "ORDER", "BY", "ASC", "DESC", "LIMIT",
            "GROUP", "NULL", "TRUE", "FALSE", "DELETE", "UPDATE", "SET", "DISTINCT"}
AGGREGATES = {"COUNT", "SUM", "AVG", "MIN", "MAX"}


class Token:
    def __init__(self, kind, value):
        self.kind = kind      # KW, ID, NUM, STR, OP, PUNC, STAR
        self.value = value

    def __repr__(self):
        return f"{self.kind}:{self.value!r}"


def tokenize(sql):
    toks, i, n = [], 0, len(sql)
    while i < n:
        c = sql[i]
        if c.isspace():
            i += 1
            continue
        if c == "'":
            j = i + 1
            buf = []
            while j < n:
                if sql[j] == "'":
                    if j + 1 < n and sql[j + 1] == "'":  # escaped quote
                        buf.append("'"); j += 2; continue
                    break
                buf.append(sql[j]); j += 1
            if j >= n:
                raise ValueError("unterminated string literal")
            toks.append(Token("STR", "".join(buf)))
            i = j + 1
            continue
        if c.isdigit() or (c == "." and i + 1 < n and sql[i + 1].isdigit()):
            j = i
            dot = False
            while j < n and (sql[j].isdigit() or sql[j] == "."):
                if sql[j] == ".":
                    if dot:
                        break
                    dot = True
                j += 1
            num = sql[i:j]
            toks.append(Token("NUM", float(num) if dot else int(num)))
            i = j
            continue
        if c.isalpha() or c == "_":
            j = i
            while j < n and (sql[j].isalnum() or sql[j] == "_"):
                j += 1
            word = sql[i:j]
            up = word.upper()
            if up in KEYWORDS:
                toks.append(Token("KW", up))
            elif up in AGGREGATES:
                toks.append(Token("AGG", up))
            else:
                toks.append(Token("ID", word))
            i = j
            continue
        # operators
        two = sql[i:i + 2]
        if two in ("<=", ">=", "<>", "!="):
            toks.append(Token("OP", "!=" if two in ("<>", "!=") else two))
            i += 2
            continue
        if c in "=<>":
            toks.append(Token("OP", c))
            i += 1
            continue
        if c == "*":
            toks.append(Token("STAR", "*"))
            i += 1
            continue
        if c in "(),":
            toks.append(Token("PUNC", c))
            i += 1
            continue
        raise ValueError(f"unexpected character {c!r}")
    return toks


# ----------------------------- AST nodes -----------------------------
class CreateTable:
    def __init__(self, name, columns):
        self.name, self.columns = name, columns


class Insert:
    def __init__(self, name, columns, values):
        self.name, self.columns, self.values = name, columns, values


class Select:
    def __init__(self, items, table, where, order, limit, group, distinct=False):
        self.items = items        # list of SelectItem
        self.table = table
        self.where = where        # expr or None
        self.order = order        # (col, desc) or None
        self.limit = limit        # int or None
        self.group = group        # list[str] or None
        self.distinct = distinct  # bool


class Delete:
    def __init__(self, name, where):
        self.name, self.where = name, where


class Update:
    def __init__(self, name, assignments, where):
        self.name, self.assignments, self.where = name, assignments, where  # assignments: list[(col,value)]


class SelectItem:
    def __init__(self, kind, name=None, agg=None, arg=None):
        self.kind = kind          # "star", "col", "agg"
        self.name = name          # column name (for col)
        self.agg = agg            # aggregate name
        self.arg = arg            # agg argument: "*" or column name


class Literal:
    def __init__(self, value):
        self.value = value


class ColumnRef:
    def __init__(self, name):
        self.name = name


class BinOp:
    def __init__(self, op, left, right):
        self.op, self.left, self.right = op, left, right


# ----------------------------- Parser -----------------------------
class Parser:
    def __init__(self, toks):
        self.toks = toks
        self.i = 0

    def peek(self):
        return self.toks[self.i] if self.i < len(self.toks) else None

    def next(self):
        t = self.peek()
        if t is None:
            raise ValueError("unexpected end of input")
        self.i += 1
        return t

    def expect_kw(self, kw):
        t = self.next()
        if t.kind != "KW" or t.value != kw:
            raise ValueError(f"expected {kw}, got {t}")

    def expect_punc(self, p):
        t = self.next()
        if t.kind != "PUNC" or t.value != p:
            raise ValueError(f"expected {p!r}, got {t}")

    def accept_punc(self, p):
        t = self.peek()
        if t and t.kind == "PUNC" and t.value == p:
            self.i += 1
            return True
        return False

    def ident(self):
        t = self.next()
        if t.kind != "ID":
            raise ValueError(f"expected identifier, got {t}")
        return t.value

    def parse(self):
        t = self.peek()
        if t is None:
            raise ValueError("empty statement")
        if t.kind == "KW" and t.value == "CREATE":
            stmt = self.parse_create()
        elif t.kind == "KW" and t.value == "INSERT":
            stmt = self.parse_insert()
        elif t.kind == "KW" and t.value == "SELECT":
            stmt = self.parse_select()
        elif t.kind == "KW" and t.value == "DELETE":
            stmt = self.parse_delete()
        elif t.kind == "KW" and t.value == "UPDATE":
            stmt = self.parse_update()
        else:
            raise ValueError(f"unknown statement start: {t}")
        if self.i != len(self.toks):
            raise ValueError(f"trailing tokens: {self.toks[self.i:]}")
        return stmt

    def parse_create(self):
        self.expect_kw("CREATE")
        self.expect_kw("TABLE")
        name = self.ident()
        self.expect_punc("(")
        cols = [self.ident()]
        while self.accept_punc(","):
            cols.append(self.ident())
        self.expect_punc(")")
        return CreateTable(name, cols)

    def parse_insert(self):
        self.expect_kw("INSERT")
        self.expect_kw("INTO")
        name = self.ident()
        cols = None
        if self.accept_punc("("):
            cols = [self.ident()]
            while self.accept_punc(","):
                cols.append(self.ident())
            self.expect_punc(")")
        self.expect_kw("VALUES")
        self.expect_punc("(")
        vals = [self.parse_value()]
        while self.accept_punc(","):
            vals.append(self.parse_value())
        self.expect_punc(")")
        return Insert(name, cols, vals)

    def parse_value(self):
        t = self.next()
        if t.kind == "NUM":
            return t.value
        if t.kind == "STR":
            return t.value
        if t.kind == "KW" and t.value == "NULL":
            return None
        if t.kind == "KW" and t.value in ("TRUE", "FALSE"):
            return t.value == "TRUE"
        raise ValueError(f"expected literal value, got {t}")

    def parse_delete(self):
        self.expect_kw("DELETE")
        self.expect_kw("FROM")
        name = self.ident()
        where = None
        t = self.peek()
        if t and t.kind == "KW" and t.value == "WHERE":
            self.next()
            where = self.parse_expr()
        return Delete(name, where)

    def parse_update(self):
        self.expect_kw("UPDATE")
        name = self.ident()
        self.expect_kw("SET")
        assigns = [self._parse_assignment()]
        while self.accept_punc(","):
            assigns.append(self._parse_assignment())
        where = None
        t = self.peek()
        if t and t.kind == "KW" and t.value == "WHERE":
            self.next()
            where = self.parse_expr()
        return Update(name, assigns, where)

    def _parse_assignment(self):
        col = self.ident()
        t = self.next()
        if t.kind != "OP" or t.value != "=":
            raise ValueError("expected = in SET")
        return (col, self.parse_value())

    def parse_select(self):
        self.expect_kw("SELECT")
        distinct = False
        t = self.peek()
        if t and t.kind == "KW" and t.value == "DISTINCT":
            self.next()
            distinct = True
        items = [self.parse_select_item()]
        while self.accept_punc(","):
            items.append(self.parse_select_item())
        self.expect_kw("FROM")
        table = self.ident()
        where = None
        order = None
        limit = None
        group = None
        t = self.peek()
        if t and t.kind == "KW" and t.value == "WHERE":
            self.next()
            where = self.parse_expr()
        t = self.peek()
        if t and t.kind == "KW" and t.value == "GROUP":
            self.next()
            self.expect_kw("BY")
            group = [self.ident()]
            while self.accept_punc(","):
                group.append(self.ident())
        t = self.peek()
        if t and t.kind == "KW" and t.value == "ORDER":
            self.next()
            self.expect_kw("BY")
            col = self.ident()
            desc = False
            t = self.peek()
            if t and t.kind == "KW" and t.value in ("ASC", "DESC"):
                desc = (self.next().value == "DESC")
            order = (col, desc)
        t = self.peek()
        if t and t.kind == "KW" and t.value == "LIMIT":
            self.next()
            nt = self.next()
            if nt.kind != "NUM" or not isinstance(nt.value, int):
                raise ValueError("LIMIT expects an integer")
            limit = nt.value
        return Select(items, table, where, order, limit, group, distinct)

    def parse_select_item(self):
        t = self.peek()
        if t.kind == "STAR":
            self.next()
            return SelectItem("star")
        if t.kind == "AGG":
            agg = self.next().value
            self.expect_punc("(")
            a = self.peek()
            if a.kind == "STAR":
                self.next()
                arg = "*"
            else:
                arg = self.ident()
            self.expect_punc(")")
            return SelectItem("agg", agg=agg, arg=arg)
        name = self.ident()
        return SelectItem("col", name=name)

    # WHERE expression: OR has lowest precedence, then AND, then comparisons, then parens
    def parse_expr(self):
        node = self.parse_and()
        while True:
            t = self.peek()
            if t and t.kind == "KW" and t.value == "OR":
                self.next()
                node = BinOp("OR", node, self.parse_and())
            else:
                return node

    def parse_and(self):
        node = self.parse_cmp()
        while True:
            t = self.peek()
            if t and t.kind == "KW" and t.value == "AND":
                self.next()
                node = BinOp("AND", node, self.parse_cmp())
            else:
                return node

    def parse_cmp(self):
        if self.accept_punc("("):
            node = self.parse_expr()
            self.expect_punc(")")
            return node
        left = self.parse_operand()
        t = self.peek()
        if t and t.kind == "OP":
            op = self.next().value
            right = self.parse_operand()
            return BinOp(op, left, right)
        return left  # bare operand (treated as truthy) — uncommon

    def parse_operand(self):
        t = self.next()
        if t.kind == "NUM":
            return Literal(t.value)
        if t.kind == "STR":
            return Literal(t.value)
        if t.kind == "KW" and t.value == "NULL":
            return Literal(None)
        if t.kind == "KW" and t.value in ("TRUE", "FALSE"):
            return Literal(t.value == "TRUE")
        if t.kind == "ID":
            return ColumnRef(t.value)
        raise ValueError(f"expected operand, got {t}")


# ----------------------------- Executor -----------------------------
class Table:
    def __init__(self, name, columns):
        self.name = name
        self.columns = columns
        self.rows = []  # list of dict col->value


class Database:
    def __init__(self):
        self.tables = {}

    def execute(self, sql):
        stmt = Parser(tokenize(sql)).parse()
        if isinstance(stmt, CreateTable):
            return self._create(stmt)
        if isinstance(stmt, Insert):
            return self._insert(stmt)
        if isinstance(stmt, Select):
            return self._select(stmt)
        if isinstance(stmt, Delete):
            return self._delete(stmt)
        if isinstance(stmt, Update):
            return self._update(stmt)
        raise ValueError("unsupported statement")

    def _delete(self, s):
        t = self._get_table(s.name)
        t.rows = [r for r in t.rows if not (s.where is None or self._truthy(self._eval(s.where, r, t)))]
        return None

    def _update(self, s):
        t = self._get_table(s.name)
        for c, _v in s.assignments:
            if c not in t.columns:
                raise ValueError(f"no such column: {c}")
        for r in t.rows:
            if s.where is None or self._truthy(self._eval(s.where, r, t)):
                for c, v in s.assignments:
                    r[c] = v
        return None

    def _create(self, s):
        if s.name in self.tables:
            raise ValueError(f"table {s.name} already exists")
        self.tables[s.name] = Table(s.name, list(s.columns))
        return None

    def _get_table(self, name):
        if name not in self.tables:
            raise ValueError(f"no such table: {name}")
        return self.tables[name]

    def _insert(self, s):
        t = self._get_table(s.name)
        cols = s.columns or t.columns
        if len(cols) != len(s.values):
            raise ValueError("column/value count mismatch")
        row = {c: None for c in t.columns}
        for c, v in zip(cols, s.values):
            if c not in t.columns:
                raise ValueError(f"no such column: {c}")
            row[c] = v
        t.rows.append(row)
        return None

    def _eval(self, node, row, table):
        if isinstance(node, Literal):
            return node.value
        if isinstance(node, ColumnRef):
            if node.name not in table.columns:
                raise ValueError(f"no such column: {node.name}")
            return row[node.name]
        if isinstance(node, BinOp):
            if node.op in ("AND", "OR"):
                l = self._truthy(self._eval(node.left, row, table))
                if node.op == "AND":
                    return l and self._truthy(self._eval(node.right, row, table))
                return l or self._truthy(self._eval(node.right, row, table))
            l = self._eval(node.left, row, table)
            r = self._eval(node.right, row, table)
            return self._compare(node.op, l, r)
        raise ValueError("bad expression node")

    @staticmethod
    def _truthy(v):
        return bool(v)

    @staticmethod
    def _compare(op, l, r):
        if l is None or r is None:
            return False  # NULL comparisons are false (SQL-ish)
        if op == "=":
            return l == r
        if op == "!=":
            return l != r
        try:
            if op == "<":
                return l < r
            if op == ">":
                return l > r
            if op == "<=":
                return l <= r
            if op == ">=":
                return l >= r
        except TypeError:
            raise ValueError("type mismatch in comparison")
        raise ValueError(f"bad operator {op}")

    def _select(self, s):
        t = self._get_table(s.table)
        rows = [r for r in t.rows if s.where is None or self._truthy(self._eval(s.where, r, t))]

        has_agg = any(it.kind == "agg" for it in s.items)
        if has_agg or s.group:
            return self._select_aggregate(s, t, rows)

        # plain projection
        out = []
        for r in rows:
            out.append(self._project(s.items, r, t))
        if s.distinct:
            seen = set()
            deduped = []
            for d in out:
                key = tuple(sorted(d.items()))
                if key not in seen:
                    seen.add(key)
                    deduped.append(d)
            out = deduped
        out = self._order_limit(out, s, t)
        return out

    def _project(self, items, row, table):
        d = {}
        for it in items:
            if it.kind == "star":
                for c in table.columns:
                    d[c] = row[c]
            elif it.kind == "col":
                if it.name not in table.columns:
                    raise ValueError(f"no such column: {it.name}")
                d[it.name] = row[it.name]
            else:
                raise ValueError("aggregate mixed with non-aggregate select")
        return d

    def _select_aggregate(self, s, table, rows):
        group_cols = s.group or []
        for gc in group_cols:
            if gc not in table.columns:
                raise ValueError(f"no such column: {gc}")
        # bucket rows
        groups = {}
        order = []
        for r in rows:
            key = tuple(r[c] for c in group_cols)
            if key not in groups:
                groups[key] = []
                order.append(key)
        for r in rows:
            groups[tuple(r[c] for c in group_cols)].append(r)
        if not group_cols:
            order = [()]
            groups = {(): rows}
        out = []
        for key in order:
            bucket = groups[key]
            d = {}
            for it in s.items:
                if it.kind == "col":
                    if it.name not in group_cols:
                        raise ValueError(f"column {it.name} must appear in GROUP BY")
                    d[it.name] = key[group_cols.index(it.name)]
                elif it.kind == "agg":
                    d[self._agg_label(it)] = self._aggregate(it, bucket, table)
                else:
                    raise ValueError("SELECT * not allowed with aggregates")
            out.append(d)
        out = self._order_limit(out, s, table, is_agg=True)
        return out

    @staticmethod
    def _agg_label(it):
        return f"{it.agg}({it.arg})"

    def _aggregate(self, it, bucket, table):
        if it.arg == "*":
            if it.agg != "COUNT":
                raise ValueError(f"{it.agg}(*) not allowed")
            return len(bucket)
        if it.arg not in table.columns:
            raise ValueError(f"no such column: {it.arg}")
        vals = [r[it.arg] for r in bucket if r[it.arg] is not None]
        if it.agg == "COUNT":
            return len(vals)
        if not vals:
            return None
        if it.agg == "SUM":
            return sum(vals)
        if it.agg == "AVG":
            return sum(vals) / len(vals)
        if it.agg == "MIN":
            return min(vals)
        if it.agg == "MAX":
            return max(vals)
        raise ValueError(f"unknown aggregate {it.agg}")

    def _order_limit(self, out, s, table, is_agg=False):
        if s.order:
            col, desc = s.order
            if out and col not in out[0]:
                raise ValueError(f"cannot ORDER BY {col}: not in result")
            out = sorted(out, key=lambda d: (d.get(col) is None, d.get(col)), reverse=desc)
        if s.limit is not None:
            out = out[:s.limit]
        return out
