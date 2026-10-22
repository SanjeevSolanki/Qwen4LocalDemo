"""Recursive-descent parser for the mini SQL dialect."""

from lexer import Token, tokenize
from nodes import (
    Aggregate,
    BinaryOp,
    ColumnRef,
    CreateTable,
    Delete,
    Insert,
    Literal,
    Not,
    OrderBy,
    Select,
    Star,
    Update,
)

_AGGREGATES = frozenset({"COUNT", "SUM", "AVG", "MIN", "MAX"})
_COMPARISON_OPS = frozenset({"=", "!=", "<>", "<", "<=", ">", ">="})


class _Parser:
    def __init__(self, tokens: list[Token]) -> None:
        self.tokens = tokens
        self.i = 0

    def peek(self) -> Token:
        return self.tokens[self.i]

    def next(self) -> Token:
        tok = self.tokens[self.i]
        self.i += 1
        return tok

    def accept_keyword(self, kw: str) -> bool:
        tok = self.peek()
        if tok.kind == "KEYWORD" and tok.value == kw:
            self.i += 1
            return True
        return False

    def expect_keyword(self, kw: str) -> Token:
        tok = self.peek()
        if tok.kind != "KEYWORD" or tok.value != kw:
            raise ValueError(f"expected keyword {kw}, got {tok.kind}:{tok.value}")
        self.i += 1
        return tok

    def accept_op(self, op: str) -> bool:
        tok = self.peek()
        if tok.kind == "OP" and tok.value == op:
            self.i += 1
            return True
        return False

    def expect_op(self, op: str) -> Token:
        tok = self.peek()
        if tok.kind != "OP" or tok.value != op:
            raise ValueError(f"expected operator {op}, got {tok.kind}:{tok.value}")
        self.i += 1
        return tok

    def accept(self, kind: str) -> bool:
        tok = self.peek()
        if tok.kind == kind:
            self.i += 1
            return True
        return False

    def expect(self, kind: str) -> Token:
        tok = self.peek()
        if tok.kind != kind:
            raise ValueError(f"expected {kind}, got {tok.kind}:{tok.value}")
        self.i += 1
        return tok

    def expect_ident(self) -> str:
        tok = self.expect("IDENT")
        return str(tok.value)

    def at_keyword(self, kw: str) -> bool:
        tok = self.peek()
        return tok.kind == "KEYWORD" and tok.value == kw

    # ---- statements ----

    def parse_statement(self):
        tok = self.peek()
        if tok.kind == "KEYWORD" and tok.value == "CREATE":
            return self.parse_create_table()
        if tok.kind == "KEYWORD" and tok.value == "INSERT":
            return self.parse_insert()
        if tok.kind == "KEYWORD" and tok.value == "SELECT":
            return self.parse_select()
        if tok.kind == "KEYWORD" and tok.value == "DELETE":
            return self.parse_delete()
        if tok.kind == "KEYWORD" and tok.value == "UPDATE":
            return self.parse_update()
        raise ValueError(f"unsupported statement start: {tok.kind}:{tok.value}")

    def parse_create_table(self):
        self.expect_keyword("CREATE")
        self.expect_keyword("TABLE")
        name = self.expect_ident()
        self.expect("LPAREN")
        columns: list[str] = []
        while True:
            columns.append(self.expect_ident())
            if not self.accept("COMMA"):
                break
        self.expect("RPAREN")
        return CreateTable(name=name, columns=columns)

    def parse_insert(self):
        self.expect_keyword("INSERT")
        self.expect_keyword("INTO")
        table = self.expect_ident()
        columns = None
        if self.accept("LPAREN"):
            columns = []
            while True:
                columns.append(self.expect_ident())
                if not self.accept("COMMA"):
                    break
            self.expect("RPAREN")
        self.expect_keyword("VALUES")
        self.expect("LPAREN")
        values = []
        while True:
            values.append(self.parse_expression())
            if not self.accept("COMMA"):
                break
        self.expect("RPAREN")
        return Insert(table=table, columns=columns, values=values)

    def parse_select(self):
        self.expect_keyword("SELECT")
        distinct = self.accept_keyword("DISTINCT")
        items = [self.parse_select_item()]
        while self.accept("COMMA"):
            items.append(self.parse_select_item())
        self.expect_keyword("FROM")
        table = self.expect_ident()
        where = None
        if self.accept_keyword("WHERE"):
            where = self.parse_expression()
        group_by: list[str] = []
        if self.accept_keyword("GROUP"):
            self.expect_keyword("BY")
            group_by.append(self.expect_ident())
            while self.accept("COMMA"):
                group_by.append(self.expect_ident())
        order_by = None
        if self.accept_keyword("ORDER"):
            self.expect_keyword("BY")
            column = self.expect_ident()
            desc = False
            if self.accept_keyword("ASC"):
                desc = False
            elif self.accept_keyword("DESC"):
                desc = True
            order_by = OrderBy(column=column, desc=desc)
        limit = None
        if self.accept_keyword("LIMIT"):
            limit = self.expect("NUMBER").value
        return Select(
            items=items,
            table=table,
            where=where,
            group_by=group_by,
            order_by=order_by,
            limit=limit,
            distinct=distinct,
        )

    def parse_select_item(self):
        tok = self.peek()
        if tok.kind == "STAR":
            self.next()
            return Star()
        if tok.kind == "KEYWORD" and tok.value in _AGGREGATES:
            func = str(tok.value)
            self.next()
            self.expect("LPAREN")
            star = self.accept("STAR")
            arg = None
            if not star:
                arg = self.expect_ident()
            self.expect("RPAREN")
            text = f"{func}({arg if not star else '*'})"
            return Aggregate(func=func, arg=arg, star=star, text=text)
        if tok.kind == "IDENT":
            name = str(tok.value)
            self.next()
            return ColumnRef(name=name)
        raise ValueError(f"bad select item: {tok.kind}:{tok.value}")

    def parse_delete(self):
        self.expect_keyword("DELETE")
        self.expect_keyword("FROM")
        table = self.expect_ident()
        where = None
        if self.accept_keyword("WHERE"):
            where = self.parse_expression()
        return Delete(table=table, where=where)

    def parse_update(self):
        self.expect_keyword("UPDATE")
        table = self.expect_ident()
        self.expect_keyword("SET")
        assignments: list = []
        while True:
            col = self.expect_ident()
            self.expect_op("=")
            value = self.parse_value_expr()
            assignments.append((col, value))
            if not self.accept("COMMA"):
                break
        where = None
        if self.accept_keyword("WHERE"):
            where = self.parse_expression()
        return Update(table=table, assignments=assignments, where=where)

    # ---- expressions (precedence: OR < AND < NOT < comparison < primary) ----

    def parse_value_expr(self):
        # A single value expression: literal or column reference (no comparison).
        return self.parse_primary()

    def parse_expression(self):
        return self.parse_or()

    def parse_or(self):
        left = self.parse_and()
        while self.at_keyword("OR"):
            self.next()
            right = self.parse_and()
            left = BinaryOp(op="OR", left=left, right=right)
        return left

    def parse_and(self):
        left = self.parse_not()
        while self.at_keyword("AND"):
            self.next()
            right = self.parse_not()
            left = BinaryOp(op="AND", left=left, right=right)
        return left

    def parse_not(self):
        if self.at_keyword("NOT"):
            self.next()
            return Not(operand=self.parse_not())
        return self.parse_comparison()

    def parse_comparison(self):
        left = self.parse_primary()
        tok = self.peek()
        if tok.kind == "OP" and str(tok.value) in _COMPARISON_OPS:
            op = str(tok.value)
            if op == "<>":
                op = "!="
            self.next()
            right = self.parse_primary()
            return BinaryOp(op=op, left=left, right=right)
        return left

    def parse_primary(self):
        tok = self.peek()
        if tok.kind == "NUMBER":
            value = tok.value
            self.next()
            return Literal(value=value)
        if tok.kind == "STRING":
            value = tok.value
            self.next()
            return Literal(value=value)
        if tok.kind == "KEYWORD":
            if tok.value == "NULL":
                self.next()
                return Literal(value=None)
            if tok.value == "TRUE":
                self.next()
                return Literal(value=True)
            if tok.value == "FALSE":
                self.next()
                return Literal(value=False)
            raise ValueError(f"unexpected keyword in expression: {tok.value}")
        if tok.kind == "IDENT":
            name = str(tok.value)
            self.next()
            return ColumnRef(name=name)
        if tok.kind == "LPAREN":
            self.next()
            expr = self.parse_or()
            self.expect("RPAREN")
            return expr
        raise ValueError(f"unexpected token in expression: {tok.kind}:{tok.value}")


def parse(sql: str):
    tokens = tokenize(sql)
    p = _Parser(tokens)
    stmt = p.parse_statement()
    if p.peek().kind != "EOF":
        raise ValueError(f"unexpected trailing tokens: {p.peek().kind}:{p.peek().value}")
    return stmt
