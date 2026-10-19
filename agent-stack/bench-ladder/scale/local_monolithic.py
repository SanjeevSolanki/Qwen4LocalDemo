"""Mini-SQL engine: tokenizer, parser, executor (in-memory)."""

import re

# ---------------------------------------------------------------------------
# Tokenizer
# ---------------------------------------------------------------------------

_TOKEN_RE = re.compile(r"""
    (?P<WS>\s+)
  | (?P<STR>'(?:[^']|'')*')
  | (?P<NUMBER>\d+\.\d+|\d+)
  | (?P<OP>!=|<>|<=|>=|=|<|>)
  | (?P<LPAREN>\()
  | (?P<RPAREN>\))
  | (?P<COMMA>,)
  | (?P<STAR>\*)
  | (?P<IDENT>[A-Za-z_][A-Za-z0-9_]*)
""", re.VERBOSE)


class TokenizerError(Exception):
    pass


def tokenize(sql):
    tokens = []
    i = 0
    n = len(sql)
    while i < n:
        m = _TOKEN_RE.match(sql, i)
        if not m:
            raise ValueError("Parse error at %d: %r" % (i, sql[i:]))
        kind = m.lastgroup
        val = m.group()
        i = m.end()
        if kind == "WS":
            continue
        if kind == "STR":
            inner = val[1:-1].replace("''", "'")
            tokens.append(("STR", inner))
        elif kind == "NUMBER":
            if "." in val:
                tokens.append(("NUM_FLOAT", float(val)))
            else:
                tokens.append(("NUM_INT", int(val)))
        else:
            tokens.append((kind, val))
    return tokens


def _word(tokens, i):
    """If token at i is IDENT, return upper-cased keyword string else None."""
    if tokens[i][0] == "IDENT":
        return tokens[i][1].upper()
    return None


# ---------------------------------------------------------------------------
# AST node helpers: we parse into lightweight tuples / small classes.
# ---------------------------------------------------------------------------

# Expression AST:
#   ('cmp', left, op, right)
#   ('and', l, r)
#   ('or', l, r)
#   ('not', e)
# Value AST:
#   ('col', name)
#   ('lit', value)        # value is Python literal (int/float/str/True/False/None)
#   ('null',)

# Item AST:
#   ('star',)
#   ('col', name)
#   ('agg', func, arg)    # arg is '*' or column name


class Parser:
    def __init__(self, tokens):
        self.toks = tokens
        self.pos = 0

    def peek(self):
        return self.toks[self.pos] if self.pos < len(self.toks) else (None, None)

    def next(self):
        t = self.toks[self.pos]
        self.pos += 1
        return t

    def expect_word(self, *words):
        w = _word(self.toks, self.pos)
        if w is not None and w in words:
            self.pos += 1
            return w
        raise ValueError("Expected %s" % ", ".join(words))

    def expect_kind(self, kind):
        if self.pos >= len(self.toks) or self.toks[self.pos][0] != kind:
            raise ValueError("Expected %s" % kind)
        t = self.toks[self.pos]
        self.pos += 1
        return t

    # ---- statement dispatch ----
    def parse_statement(self):
        w = _word(self.toks, self.pos)
        if w == "CREATE":
            return self.parse_create()
        elif w == "INSERT":
            return self.parse_insert()
        elif w == "SELECT":
            return ("select", self.parse_select())
        elif w == "DELETE":
            return self.parse_delete()
        elif w == "UPDATE":
            return self.parse_update()
        else:
            raise ValueError("Parse error: unexpected token %r" % (self.peek(),))

    def parse_create(self):
        self.expect_word("CREATE")
        self.expect_word("TABLE")
        name = self.expect_kind("IDENT")[1]
        self.expect_kind("LPAREN")
        cols = []
        if self.peek()[0] != "RPAREN":
            cols.append(self.expect_kind("IDENT")[1])
            while self.peek()[0] == "COMMA":
                self.next()
                cols.append(self.expect_kind("IDENT")[1])
        self.expect_kind("RPAREN")
        return ("create", name, cols)

    def parse_insert(self):
        self.expect_word("INSERT")
        self.expect_word("INTO")
        name = self.expect_kind("IDENT")[1]
        cols = None
        if self.peek()[0] == "LPAREN":
            self.next()
            cols = [self.expect_kind("IDENT")[1]]
            while self.peek()[0] == "COMMA":
                self.next()
                cols.append(self.expect_kind("IDENT")[1])
            self.expect_kind("RPAREN")
        self.expect_word("VALUES")
        self.expect_kind("LPAREN")
        values = [self.parse_value()]
        while self.peek()[0] == "COMMA":
            self.next()
            values.append(self.parse_value())
        self.expect_kind("RPAREN")
        if cols is not None:
            return ("insert_named", name, cols, values)
        return ("insert", name, values)

    def parse_value(self):
        t = self.peek()
        if t[0] == "NUM_INT":
            self.next()
            return ("lit", t[1])
        if t[0] == "NUM_FLOAT":
            self.next()
            return ("lit", t[1])
        if t[0] == "STR":
            self.next()
            return ("lit", t[1])
        if t[0] == "IDENT":
            w = t[1].upper()
            if w == "NULL":
                self.next()
                return ("null",)
            if w == "TRUE":
                self.next()
                return ("lit", True)
            if w == "FALSE":
                self.next()
                return ("lit", False)
            # column reference
            self.next()
            return ("col", t[1])
        raise ValueError("Parse error: unexpected value token %r" % (t,))
