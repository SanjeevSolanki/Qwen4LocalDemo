"""Arithmetic expression evaluator.

Implements a tokenizer + recursive descent parser (no Python eval).
Supports: + - * / , parentheses, unary minus, floating point numbers.
"""

from typing import List, Tuple


class Calc:
    def eval(self, expr: str) -> float:
        tokens = self._tokenize(expr)
        parser = _Parser(tokens)
        result = parser.parse_expression()
        parser.expect_end()
        return float(result)

    @staticmethod
    def _tokenize(expr: str) -> List[Tuple[str, str]]:
        tokens = []
        i = 0
        n = len(expr)
        while i < n:
            ch = expr[i]
            if ch.isspace():
                i += 1
                continue
            if ch.isdigit() or ch == ".":
                start = i
                has_dot = ch == "."
                i += 1
                while i < n and (expr[i].isdigit() or expr[i] == "."):
                    if expr[i] == ".":
                        if has_dot:
                            raise ValueError("Invalid number: multiple '.'")
                        has_dot = True
                    i += 1
                tokens.append(("NUM", expr[start:i]))
                continue
            if ch in "+-*/()":
                tokens.append(("OP", ch))
                i += 1
                continue
            raise ValueError(f"Unexpected character: {ch!r}")
        return tokens


class _Parser:
    # Grammar:
    #   expression := term (('+' | '-') term)*
    #   term       := factor (('*' | '/') factor)*
    #   factor     := ('-' | '+') factor | primary
    #   primary    := NUM | '(' expression ')'

    def __init__(self, tokens: List[Tuple[str, str]]):
        self.tokens = tokens
        self.pos = 0

    def _peek(self):
        if self.pos < len(self.tokens):
            return self.tokens[self.pos]
        return (None, None)

    def _advance(self):
        tok = self.tokens[self.pos]
        self.pos += 1
        return tok

    def parse_expression(self):
        value = self._term()
        while self._peek()[0] == "OP" and self._peek()[1] in "+-":
            op = self._advance()[1]
            right = self._term()
            value = value + right if op == "+" else value - right
        return value

    def _term(self):
        value = self._factor()
        while self._peek()[0] == "OP" and self._peek()[1] in "*/":
            op = self._advance()[1]
            right = self._factor()
            value = value * right if op == "*" else value / right
        return value

    def _factor(self):
        tok = self._peek()
        if tok[0] == "OP" and tok[1] in "+-":
            op = self._advance()[1]
            value = self._factor()
            return -value if op == "-" else value
        return self._primary()

    def _primary(self):
        tok = self._advance()
        if tok[0] == "NUM":
            return float(tok[1])
        if tok[0] == "OP" and tok[1] == "(":
            value = self.parse_expression()
            if self._peek()[0] != "OP" or self._peek()[1] != ")":
                raise ValueError("Missing ')'")
            self._advance()
            return value
        raise ValueError(f"Unexpected token: {tok!r}")

    def expect_end(self):
        if self.pos != len(self.tokens):
            raise ValueError(f"Unexpected trailing token: {self.tokens[self.pos]!r}")
