"""Mini-SQL engine: tokenizer + recursive-descent parser + executor."""


# ---------------------------------------------------------------------------
# Tokens
# ---------------------------------------------------------------------------

KEYWORDS = {
    "SELECT", "DISTINCT", "FROM", "WHERE", "GROUP", "BY", "ORDER", "ASC",
    "DESC", "LIMIT", "INSERT", "INTO", "VALUES", "CREATE", "TABLE", "DELETE",
    "UPDATE", "SET", "AND", "OR", "NOT", "NULL", "TRUE", "FALSE",
    "COUNT", "SUM", "AVG", "MIN", "MAX",
}

# Multi-character operators
OP_TOKENS = ["<>", "!=", "<=", ">=", ".*"]

# Single-character operators
SINGLE_OPS = set("=<>!")


class Token:
    __slots__ = ("kind", "value")

    def __init__(self, kind, value):
        self.kind = kind
        self.value = value

    def __repr__(self):
        return f"Token({self.kind!r}, {self.value!r})"


def tokenize(sql):
    tokens = []
    i = 0
    n = len(sql)
    while i < n:
        c = sql[i]
        if c.isspace():
            i += 1
            continue
        # string literal
        if c == "'":
            j = i + 1
            buf = []
            while j < n:
                if sql[j] == "'":
                    if j + 1 < n and sql[j + 1] == "'":
                        buf.append("'")
                        j += 2
                        continue
                    break
                buf.append(sql[j])
                j += 1
            else:
                raise ValueError("unterminated string literal")
            if j >= n:
                raise ValueError("unterminated string literal")
            tokens.append(Token("STRING", "".join(buf)))
            i = j + 1
            continue
        # number
        if c.isdigit() or (c == "." and i + 1 < n and sql[i + 1].isdigit()):
            j = i
            dot = False
            while j < n and (sql[j].isdigit() or (sql[j] == "." and not dot)):
                if sql[j] == ".":
                    dot = True
                j += 1
            num = sql[i:j]
            tokens.append(Token("NUMBER", float(num) if dot else int(num)))
            i = j
            continue
        # identifier / keyword
        if c.isalpha() or c == "_":
            j = i
            while j < n and (sql[j].isalnum() or sql[j] == "_"):
                j += 1
            word = sql[i:j]
            up = word.upper()
            if up in KEYWORDS:
                tokens.append(Token("KEYWORD", up))
            else:
                tokens.append(Token("IDENT", word))
            i = j
            continue
        # operators
        if sql[i:i + 2] in OP_TOKENS:
            tokens.append(Token("OP", sql[i:i + 2]))
            i += 2
            continue
        if c in SINGLE_OPS:
            tokens.append(Token("OP", c))
            i += 1
            continue
        if c == "(":
            tokens.append(Token("LPAREN", c))
            i += 1
            continue
        if c == ")":
            tokens.append(Token("RPAREN", c))
            i += 1
            continue
        if c == ",":
            tokens.append(Token("COMMA", c))
            i += 1
            continue
        if c == "*":
            tokens.append(Token("STAR", c))
            i += 1
            continue
        raise ValueError(f"unexpected character {c!r} at position {i}")
    tokens.append(Token("EOF", None))
    return tokens


# ---------------------------------------------------------------------------
# AST node helpers (plain tuples / small classes)
# ---------------------------------------------------------------------------

# Expr:
#   ("lit", value)
#   ("col", name)
#   ("agg", func, arg_name_or_None, star_bool)
#   ("cmp", op, left_expr, right_expr)
#   ("and", l, r)  ("or", l, r)  ("not", e)
#   ("bool", True/False)


# ---------------------------------------------------------------------------
# Parser
# ---------------------------------------------------------------------------

class Parser:
    def __init__(self, tokens):
        self.tokens = tokens
        self.pos = 0

    def peek(self):
        return self.tokens[self.pos]

    def next(self):
        tok = self.tokens[self.pos]
        self.pos += 1
        return tok

    def at_keyword(self, *kw):
        tok = self.peek()
        return tok.kind == "KEYWORD" and tok.value in kw

    def at_op(self, *ops):
        tok = self.peek()
        if tok.kind == "LPAREN" and "(" in ops:
            return True
        if tok.kind == "RPAREN" and ")" in ops:
            return True
        if tok.kind == "COMMA" and "," in ops:
            return True
        if tok.kind == "STAR" and "*" in ops:
            return True
        return tok.kind == "OP" and tok.value in ops

    def at_token(self, kind, value=None):
        tok = self.peek()
        return tok.kind == kind and (value is None or tok.value == value)

    def expect_keyword(self, *kw):
        if not self.at_keyword(*kw):
            raise ValueError(f"expected keyword {kw}, got {self.peek()}")
        return self.next()

    def expect_op(self, *ops):
        if not self.at_op(*ops):
            raise ValueError(f"expected operator {ops}, got {self.peek()}")
        tok = self.next()
        # normalize paren tokens to OP value for downstream use
        if tok.kind == "LPAREN":
            return Token("OP", "(")
        if tok.kind == "RPAREN":
            return Token("OP", ")")
        return tok

    def parse(self):
        tok = self.peek()
        if tok.kind != "KEYWORD":
            raise ValueError(f"unexpected token {tok}")
        kw = tok.value
        if kw == "CREATE":
            return self.parse_create()
        if kw == "INSERT":
            return self.parse_insert()
        if kw == "SELECT":
            return self.parse_select()
        if kw == "DELETE":
            return self.parse_delete()
        if kw == "UPDATE":
            return self.parse_update()
        raise ValueError(f"unknown statement {kw}")

    # ---- CREATE TABLE ----
    def parse_create(self):
        self.expect_keyword("CREATE")
        self.expect_keyword("TABLE")
        name = self._ident()
        self.expect_op("(")
        cols = []
        if not self.at_op(")"):
            cols.append(self._ident())
            while self.at_op(","):
                self.next()
                cols.append(self._ident())
        self.expect_op(")")
        return ("create", name, cols)

    # ---- INSERT ----
    def parse_insert(self):
        self.expect_keyword("INSERT")
        self.expect_keyword("INTO")
        name = self._ident()
        cols = None
        if self.at_op("("):
            self.next()
            cols = [self._ident()]
            while self.at_op(","):
                self.next()
                cols.append(self._ident())
            self.expect_op(")")
        self.expect_keyword("VALUES")
        self.expect_op("(")
        values = [self.parse_expr()]
        while self.at_op(","):
            self.next()
            values.append(self.parse_expr())
        self.expect_op(")")
        return ("insert", name, cols, values)

    # ---- SELECT ----
    def parse_select(self):
        self.expect_keyword("SELECT")
        distinct = False
        if self.at_keyword("DISTINCT"):
            self.next()
            distinct = True
        items = self.parse_select_list()
        self.expect_keyword("FROM")
        table = self._ident()
        where = None
        if self.at_keyword("WHERE"):
            self.next()
            where = self.parse_or()
        group_by = None
        if self.at_keyword("GROUP"):
            self.next()
            self.expect_keyword("BY")
            group_by = [self._ident()]
            while self.at_op(","):
                self.next()
                group_by.append(self._ident())
        order_by = None
        if self.at_keyword("ORDER"):
            self.next()
            self.expect_keyword("BY")
            col = self._ident()
            direction = "ASC"
            if self.at_keyword("ASC", "DESC"):
                direction = self.next().value
            order_by = (col, direction)
        limit = None
        if self.at_keyword("LIMIT"):
            self.next()
            tok = self.next()
            if tok.kind != "NUMBER" or not isinstance(tok.value, int):
                raise ValueError("LIMIT must be an integer")
            limit = tok.value
        return ("select", distinct, items, table, where, group_by, order_by, limit)

    def parse_select_list(self):
        if self.at_op("*"):
            self.next()
            return [("*", None)]
        items = [self.parse_item()]
        while self.at_op(","):
            self.next()
            if self.at_op(")"):
                raise ValueError("trailing comma in select list")
            items.append(self.parse_item())
        return items

    def parse_item(self):
        # aggregate?
        tok = self.peek()
        if tok.kind == "KEYWORD" and tok.value in ("COUNT", "SUM", "AVG", "MIN", "MAX"):
            func = tok.value
            self.next()
            self.expect_op("(")
            if self.at_op("*"):
                self.next()
                star = True
                arg = None
            else:
                arg = self._ident()
                star = False
            self.expect_op(")")
            return ("agg", func, arg, star)
        # plain column
        return ("col", self._ident())

    # ---- DELETE ----
    def parse_delete(self):
        self.expect_keyword("DELETE")
        self.expect_keyword("FROM")
        name = self._ident()
        where = None
        if self.at_keyword("WHERE"):
            self.next()
            where = self.parse_or()
        return ("delete", name, where)

    # ---- UPDATE ----
    def parse_update(self):
        self.expect_keyword("UPDATE")
        name = self._ident()
        self.expect_keyword("SET")
        assignments = []
        col = self._ident()
        self.expect_op("=")
        val = self.parse_expr()
        assignments.append((col, val))
        while self.at_op(","):
            self.next()
            col = self._ident()
            self.expect_op("=")
            val = self.parse_expr()
            assignments.append((col, val))
        where = None
        if self.at_keyword("WHERE"):
            self.next()
            where = self.parse_or()
        return ("update", name, assignments, where)

    def parse_expr(self):
        return self.parse_or()

    # ---- expressions ----
    def _ident(self):
        tok = self.peek()
        if tok.kind == "IDENT":
            self.next()
            return tok.value
        raise ValueError(f"expected identifier, got {tok}")

    def parse_or(self):
        left = self.parse_and()
        while self.at_keyword("OR"):
            self.next()
            right = self.parse_and()
            left = ("or", left, right)
        return left

    def parse_and(self):
        left = self.parse_not()
        while self.at_keyword("AND"):
            self.next()
            right = self.parse_not()
            left = ("and", left, right)
        return left

    def parse_not(self):
        if self.at_keyword("NOT"):
            self.next()
            return ("not", self.parse_not())
        return self.parse_primary()

    def parse_primary(self):
        if self.at_op("("):
            self.next()
            expr = self.parse_or()
            self.expect_op(")")
            return expr
        return self.parse_atom()

    def parse_atom(self):
        left = self.parse_comparison_operand()
        # comparison
        if self.at_op("=", "!=", "<>", "<", ">", "<=", ">="):
            op = self.next().value
            right = self.parse_comparison_operand()
            return ("cmp", op, left, right)
        # bare literal / column (no comparison)
        return left

    def parse_comparison_operand(self):
        tok = self.peek()
        if tok.kind == "NUMBER":
            self.next()
            return ("lit", tok.value)
        if tok.kind == "STRING":
            self.next()
            return ("lit", tok.value)
        if tok.kind == "KEYWORD" and tok.value == "NULL":
            self.next()
            return ("lit", None)
        if tok.kind == "KEYWORD" and tok.value in ("TRUE", "FALSE"):
            self.next()
            return ("lit", tok.value == "TRUE")
        if tok.kind == "IDENT":
            self.next()
            return ("col", tok.value)
        raise ValueError(f"unexpected token in expression: {tok}")


def parse(sql):
    tokens = tokenize(sql)
    return Parser(tokens).parse()


# ---------------------------------------------------------------------------
# Executor
# ---------------------------------------------------------------------------

def eval_value(expr, row):
    """Evaluate a value expression (lit/col/agg) in the context of a row."""
    kind = expr[0]
    if kind == "lit":
        return expr[1]
    if kind == "col":
        return row.get(expr[1], None)
    raise ValueError(f"cannot evaluate value expr {expr}")


def eval_comparison(op, a, b):
    if a is None or b is None:
        return False
    if op == "=":
        return a == b
    if op in ("!=", "<>"):
        return a != b
    if op == "<":
        return a < b
    if op == ">":
        return a > b
    if op == "<=":
        return a <= b
    if op == ">=":
        return a >= b
    raise ValueError(f"unknown operator {op}")


def eval_condition(expr, row):
    kind = expr[0]
    if kind == "cmp":
        _, op, l, r = expr
        a = eval_value(l, row)
        b = eval_value(r, row)
        return eval_comparison(op, a, b)
    if kind == "and":
        return eval_condition(expr[1], row) and eval_condition(expr[2], row)
    if kind == "or":
        return eval_condition(expr[1], row) or eval_condition(expr[2], row)
    if kind == "not":
        return not eval_condition(expr[1], row)
    raise ValueError(f"cannot evaluate condition {expr}")


def resolve_agg_arg(arg, star):
    if star:
        return "*"
    return arg


def aggregate(func, rows, col=None, star=False):
    if func == "COUNT":
        if star:
            return len(rows)
        return sum(1 for r in rows if r.get(col, None) is not None)
    values = [r.get(col, None) for r in rows if r.get(col, None) is not None]
    if func == "SUM":
        return sum(values) if values else None
    if func == "AVG":
        return sum(values) / len(values) if values else None
    if func == "MIN":
        return min(values) if values else None
    if func == "MAX":
        return max(values) if values else None
    raise ValueError(f"unknown aggregate {func}")


class Database:
    def __init__(self):
        self.tables = {}  # name -> {"cols": [names], "rows": [dicts]}

    def execute(self, sql):
        try:
            ast = parse(sql)
        except ValueError:
            raise
        except Exception as e:
            raise ValueError(str(e))
        return self._exec(ast)

    def _exec(self, ast):
        op = ast[0]
        if op == "create":
            return self._exec_create(ast)
        if op == "insert":
            return self._exec_insert(ast)
        if op == "select":
            return self._exec_select(ast)
        if op == "delete":
            return self._exec_delete(ast)
        if op == "update":
            return self._exec_update(ast)
        raise ValueError(f"unknown statement {ast}")

    # ---- CREATE ----
    def _exec_create(self, ast):
        _, name, cols = ast
        if name in self.tables:
            raise ValueError(f"table {name!r} already exists")
        self.tables[name] = {"cols": cols, "rows": []}
        return None

    # ---- INSERT ----
    def _exec_insert(self, ast):
        _, name, cols, values = ast
        table = self.tables.get(name)
        if table is None:
            raise ValueError(f"unknown table {name!r}")
        if cols is None:
            if len(values) != len(table["cols"]):
                raise ValueError(
                    f"expected {len(table['cols'])} values, got {len(values)}")
            row = {c: eval_value(v, {}) for c, v in zip(table["cols"], values)}
        else:
            if len(cols) != len(values):
                raise ValueError(
                    f"column count {len(cols)} does not match value count {len(values)}")
            for c in cols:
                if c not in table["cols"]:
                    raise ValueError(f"unknown column {c!r}")
            row = {c: None for c in table["cols"]}
            for c, v in zip(cols, values):
                row[c] = eval_value(v, {})
        table["rows"].append(row)
        return None

    # ---- SELECT ----
    def _exec_select(self, ast):
        _, distinct, items, table, where, group_by, order_by, limit = ast
        tbl = self.tables.get(table)
        if tbl is None:
            raise ValueError(f"unknown table {table!r}")
        cols = tbl["cols"]

        # validate selected columns / aggregate args exist
        for item in items:
            if item[0] == "col":
                if item[1] not in cols:
                    raise ValueError(f"unknown column {item[1]!r}")
            elif item[0] == "agg":
                _, func, arg, star = item
                if not star and arg not in cols:
                    raise ValueError(f"unknown column {arg!r}")

        # filter
        if where is not None:
            filtered = [r for r in tbl["rows"] if eval_condition(where, r)]
        else:
            filtered = list(tbl["rows"])

        # detect aggregates in items
        has_agg = any(i[0] == "agg" for i in items)

        # column projection helper (no group / plain)
        if group_by is not None:
            rows = self._select_grouped(
                tbl, filtered, items, group_by)
        elif has_agg:
            rows = self._select_agg(filtered, items)
        else:
            rows = [self._project(item, cols, r) for r in filtered for item in []] + \
                [self._project_row(items, cols, r) for r in filtered]

        if distinct:
            rows = self._dedupe(rows)

        rows = self._apply_order(rows, order_by)

        if limit is not None:
            rows = rows[:limit]
        return rows

    def _project_row(self, items, cols, row):
        out = {}
        for item in items:
            if item[0] == "*":
                for c in cols:
                    out[c] = row.get(c, None)
            elif item[0] == "col":
                out[item[1]] = row.get(item[1], None)
            else:
                raise ValueError("aggregate in non-aggregate select")
        return out

    def _project(self, item, cols, row):
        # single item projection for '*' style
        out = {}
        return self._project_row([item], cols, row)

    def _apply_order(self, rows, order_by):
        if order_by is None:
            return rows
        col, direction = order_by
        # stable sort by key
        def key(r):
            v = r.get(col, None)
            return (v is None, v)
        reverse = (direction == "DESC")
        # sort with NULLs handled: put None consistently
        try:
            return sorted(rows, key=key, reverse=reverse)
        except TypeError:
            # heterogeneous types; fall back to string sort
            return sorted(rows, key=lambda r: (r.get(col, None) is None, str(r.get(col, None))),
                          reverse=reverse)

    def _dedupe(self, rows):
        seen = []
        out = []
        for r in rows:
            sig = tuple(sorted(r.items()))
            if sig not in seen:
                seen.append(sig)
                out.append(r)
        return out

    # ---- aggregation over whole set ----
    def _select_agg(self, rows, items):
        out = {}
        for item in items:
            if item[0] == "agg":
                _, func, arg, star = item
                key_text = f"{func}({ '*' if star else arg })"
                out[key_text] = aggregate(func, rows, arg, star)
            elif item[0] == "*":
                raise ValueError("* not allowed with aggregates")
            else:
                # plain column in aggregate query without group by => ambiguous
                # take value from first row
                r = rows[0] if rows else {}
                out[item[1]] = r.get(item[1], None)
        return [out] if out else [{}]

    # ---- grouped ----
    def _select_grouped(self, tbl, rows, items, group_by):
        groups = {}
        order = []
        for r in rows:
            key = tuple(r.get(c, None) for c in group_by)
            if key not in groups:
                groups[key] = []
                order.append(key)
            groups[key].append(r)

        result = []
        for key in order:
            grow = groups[key]
            out = {}
            for i, c in enumerate(group_by):
                out[c] = key[i]
            for item in items:
                if item[0] == "agg":
                    _, func, arg, star = item
                    key_text = f"{func}({ '*' if star else arg })"
                    out[key_text] = aggregate(func, grow, arg, star)
                elif item[0] == "*":
                    for col in tbl["cols"]:
                        out[col] = grow[0].get(col, None)
                else:
                    # non-aggregate selected column must be in group_by,
                    # already included above
                    out[item[1]] = key[group_by.index(item[1])]
            result.append(out)
        return result

    # ---- DELETE ----
    def _exec_delete(self, ast):
        _, name, where = ast
        table = self.tables.get(name)
        if table is None:
            raise ValueError(f"unknown table {name!r}")
        if where is None:
            table["rows"] = []
            return None
        table["rows"] = [r for r in table["rows"] if not eval_condition(where, r)]
        return None

    # ---- UPDATE ----
    def _exec_update(self, ast):
        _, name, assignments, where = ast
        table = self.tables.get(name)
        if table is None:
            raise ValueError(f"unknown table {name!r}")
        for col, _ in assignments:
            if col not in table["cols"]:
                raise ValueError(f"unknown column {col!r}")
        for row in table["rows"]:
            if where is None or eval_condition(where, row):
                for col, val in assignments:
                    row[col] = eval_value(val, {})
        return None
