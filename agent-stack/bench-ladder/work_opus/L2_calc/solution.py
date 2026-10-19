class Calc:
    """Recursive-descent arithmetic evaluator (no eval())."""

    def eval(self, expr: str) -> float:
        self._toks = self._tokenize(expr)
        self._i = 0
        v = self._expr()
        return float(v)

    def _tokenize(self, s):
        toks, i = [], 0
        while i < len(s):
            c = s[i]
            if c.isspace():
                i += 1
            elif c in "+-*/()":
                toks.append(c); i += 1
            elif c.isdigit() or c == ".":
                j = i
                while j < len(s) and (s[j].isdigit() or s[j] == "."):
                    j += 1
                toks.append(s[i:j]); i = j
            else:
                raise ValueError("bad character: " + c)
        return toks

    def _peek(self):
        return self._toks[self._i] if self._i < len(self._toks) else None

    def _take(self):
        t = self._toks[self._i]; self._i += 1; return t

    def _expr(self):            # lowest precedence: + -
        v = self._term()
        while self._peek() in ("+", "-"):
            op = self._take()
            r = self._term()
            v = v + r if op == "+" else v - r
        return v

    def _term(self):            # * /
        v = self._factor()
        while self._peek() in ("*", "/"):
            op = self._take()
            r = self._factor()
            v = v * r if op == "*" else v / r
        return v

    def _factor(self):          # unary, parens, number
        t = self._peek()
        if t == "-":
            self._take(); return -self._factor()
        if t == "+":
            self._take(); return self._factor()
        if t == "(":
            self._take(); v = self._expr(); self._take()  # consume ')'
            return v
        return float(self._take())
