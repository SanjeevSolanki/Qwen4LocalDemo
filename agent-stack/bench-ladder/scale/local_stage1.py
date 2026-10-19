# implement per SPEC.md (stage 1)


class Database:
    def __init__(self):
        # name -> {'columns': [str, ...], 'rows': [ {col: value}, ... ]}
        self.tables = {}

    # ------------------------------------------------------------------ #
    # Public API
    # ------------------------------------------------------------------ #
    def execute(self, sql):
        tokens = tokenize(sql)
        parser = Parser(tokens)
        return parser.parse_statement(self)

    # ------------------------------------------------------------------ #
    # Tokenizer
    # ------------------------------------------------------------------ #
    def execute(self, sql):
        tokens = tokenize(sql)
        parser = Parser(tokens)
        return parser.parse_statement(self)


def tokenize(sql):
    tokens = []
    i = 0
    n = len(sql)
    while i < n:
        c = sql[i]
        if c.isspace():
            i += 1
            continue
        if c == '(':
            tokens.append(('LPAREN', '('))
            i += 1
            continue
        if c == ')':
            tokens.append(('RPAREN', ')'))
            i += 1
            continue
        if c == ',':
            tokens.append(('COMMA', ','))
            i += 1
            continue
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
            if j >= n:
                raise ValueError("Unterminated string literal")
            j += 1  # consume closing quote
            tokens.append(('STRING', ''.join(buf)))
            i = j
            continue
        if c.isdigit() or (c == '.' and i + 1 < n and sql[i + 1].isdigit()):
            j = i
            is_float = False
            while j < n and (sql[j].isdigit() or sql[j] == '.'):
                if sql[j] == '.':
                    is_float = True
                j += 1
            text = sql[i:j]
            tokens.append(('NUMBER', float(text) if is_float else int(text)))
            i = j
            continue
        if c.isalpha() or c == '_':
            j = i
            while j < n and (sql[j].isalnum() or sql[j] == '_'):
                j += 1
            tokens.append(('WORD', sql[i:j]))
            i = j
            continue
        raise ValueError("Unexpected character: %r" % c)
    return tokens


# ---------------------------------------------------------------------- #
# Parser
# ---------------------------------------------------------------------- #
class Parser:
    def __init__(self, tokens):
        self.tokens = tokens
        self.pos = 0

    def peek(self):
        if self.pos < len(self.tokens):
            return self.tokens[self.pos]
        return (None, None)

    def advance(self):
        tok = self.peek()
        self.pos += 1
        return tok

    def expect_word(self, word):
        tok = self.peek()
        if tok[0] != 'WORD' or tok[1].upper() != word.upper():
            raise ValueError("Expected %s" % word)
        self.pos += 1
        return tok

    def expect(self, kind):
        tok = self.peek()
        if tok[0] != kind:
            raise ValueError("Expected %s" % kind)
        self.pos += 1
        return tok

    # ------------------------------------------------------------------ #
    def parse_statement(self, db):
        tok = self.peek()
        if tok[0] != 'WORD':
            raise ValueError("Expected a statement keyword")
        kw = tok[1].upper()
        if kw == 'CREATE':
            return self.parse_create(db)
        if kw == 'INSERT':
            return self.parse_insert(db)
        if kw == 'SELECT':
            return self.parse_select(db)
        raise ValueError("Unsupported statement: %s" % tok[1])

    # ------------------------------------------------------------------ #
    def parse_create(self, db):
        self.advance()  # CREATE
        self.expect_word('TABLE')
        name = self.expect('WORD')[1]
        self.expect('LPAREN')
        cols = [self.expect('WORD')[1]]
        while self.peek()[0] == 'COMMA':
            self.advance()
            cols.append(self.expect('WORD')[1])
        self.expect('RPAREN')
        if name in db.tables:
            raise ValueError("Table already exists: %s" % name)
        db.tables[name] = {'columns': cols, 'rows': []}
        return None

    # ------------------------------------------------------------------ #
    def parse_insert(self, db):
        self.advance()  # INSERT
        self.expect_word('INTO')
        name = self.expect('WORD')[1]
        if name not in db.tables:
            raise ValueError("Unknown table: %s" % name)
        table = db.tables[name]

        if self.peek()[0] == 'LPAREN':
            # named columns
            self.advance()
            cols = [self.expect('WORD')[1]]
            while self.peek()[0] == 'COMMA':
                self.advance()
                cols.append(self.expect('WORD')[1])
            self.expect('RPAREN')
            for c in cols:
                if c not in table['columns']:
                    raise ValueError("Unknown column: %s" % c)
        else:
            cols = None  # positional

        self.expect_word('VALUES')
        self.expect('LPAREN')
        values = [self.parse_literal()]
        while self.peek()[0] == 'COMMA':
            self.advance()
            values.append(self.parse_literal())
        self.expect('RPAREN')

        if cols is None:
            cols = table['columns']
        if len(cols) != len(values):
            raise ValueError("Arity mismatch in INSERT")

        row = {c: None for c in table['columns']}
        for c, v in zip(cols, values):
            row[c] = v
        table['rows'].append(row)
        return None

    # ------------------------------------------------------------------ #
    def parse_select(self, db):
        self.advance()  # SELECT
        distinct = False
        if self.peek()[0] == 'WORD' and self.peek()[1].upper() == 'DISTINCT':
            self.advance()
            distinct = True

        # column list
        if self.peek()[0] == 'WORD' and self.peek()[1] == '*':
            self.advance()
            items = [('*', None)]
        else:
            items = [self.parse_column_ref()]
            while self.peek()[0] == 'COMMA':
                self.advance()
                items.append(self.parse_column_ref())

        self.expect_word('FROM')
        name = self.expect('WORD')[1]
        if name not in db.tables:
            raise ValueError("Unknown table: %s" % name)
        table = db.tables[name]

        rows = [dict(r) for r in table['rows']]

        # For stage 1, no WHERE/GROUP BY/ORDER BY/LIMIT are supported.
        if self.peek()[0] == 'WORD' and self.peek()[1].upper() == 'WHERE':
            raise ValueError("WHERE not supported in this stage")

        # Build output rows
        output_rows = []
        for r in rows:
            out = {}
            for kind, name in items:
                if kind == '*':
                    for c in table['columns']:
                        out[c] = r[c]
                else:
                    if name not in table['columns']:
                        raise ValueError("Unknown column: %s" % name)
                    out[name] = r[name]
            output_rows.append(out)

        if distinct:
            seen = set()
            deduped = []
            for row in output_rows:
                key = tuple(row[c] for c in row)
                if key not in seen:
                    seen.add(key)
                    deduped.append(row)
            output_rows = deduped

        return output_rows

    # ------------------------------------------------------------------ #
    def parse_column_ref(self):
        tok = self.peek()
        if tok[0] == 'WORD' and tok[1] == '*':
            self.advance()
            return ('*', None)
        if tok[0] != 'WORD':
            raise ValueError("Expected column name")
        self.advance()
        return ('COL', tok[1])

    # ------------------------------------------------------------------ #
    def parse_literal(self):
        tok = self.peek()
        if tok[0] == 'NUMBER':
            self.advance()
            return tok[1]
        if tok[0] == 'STRING':
            self.advance()
            return tok[1]
        if tok[0] == 'WORD':
            up = tok[1].upper()
            if up == 'NULL':
                self.advance()
                return None
            if up == 'TRUE':
                self.advance()
                return True
            if up == 'FALSE':
                self.advance()
                return False
        raise ValueError("Expected a literal value")
