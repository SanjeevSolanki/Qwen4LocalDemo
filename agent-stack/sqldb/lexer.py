"""Tokenizer for a mini SQL dialect."""

from dataclasses import dataclass


@dataclass
class Token:
    kind: str
    value: object


KEYWORDS = frozenset(
    {
        "SELECT", "FROM", "WHERE", "AND", "OR", "NOT", "NULL", "TRUE", "FALSE",
        "CREATE", "TABLE", "INSERT", "INTO", "VALUES", "DELETE", "UPDATE", "SET",
        "ORDER", "BY", "GROUP", "LIMIT", "DISTINCT", "ASC", "DESC", "AS",
        "COUNT", "SUM", "AVG", "MIN", "MAX",
    }
)


def tokenize(sql: str) -> list[Token]:
    tokens: list[Token] = []
    i = 0
    n = len(sql)
    while i < n:
        ch = sql[i]
        if ch.isspace():
            i += 1
            continue
        if ch.isalpha() or ch == "_":
            j = i + 1
            while j < n and (sql[j].isalnum() or sql[j] == "_"):
                j += 1
            word = sql[i:j]
            upper = word.upper()
            if upper in KEYWORDS:
                tokens.append(Token("KEYWORD", upper))
            else:
                tokens.append(Token("IDENT", word))
            i = j
            continue
        if ch.isdigit():
            j = i
            while j < n and sql[j].isdigit():
                j += 1
            is_float = False
            if j < n and sql[j] == "." and j + 1 < n and sql[j + 1].isdigit():
                is_float = True
                j += 1
                while j < n and sql[j].isdigit():
                    j += 1
            text = sql[i:j]
            tokens.append(Token("NUMBER", float(text) if is_float else int(text)))
            i = j
            continue
        if ch == "'":
            j = i + 1
            buf: list[str] = []
            while j < n:
                if sql[j] == "'":
                    if j + 1 < n and sql[j + 1] == "'":
                        buf.append("'")
                        j += 2
                        continue
                    break
                buf.append(sql[j])
                j += 1
            tokens.append(Token("STRING", "".join(buf)))
            i = j + 1
            continue
        if ch == "*":
            tokens.append(Token("STAR", "*"))
            i += 1
            continue
        if ch == ",":
            tokens.append(Token("COMMA", ","))
            i += 1
            continue
        if ch == "(":
            tokens.append(Token("LPAREN", "("))
            i += 1
            continue
        if ch == ")":
            tokens.append(Token("RPAREN", ")"))
            i += 1
            continue
        two = sql[i : i + 2]
        if two in ("!=", "<>", "<=", ">="):
            tokens.append(Token("OP", two))
            i += 2
            continue
        if ch in ("=", "<", ">", "+", "-", "/", ";"):
            tokens.append(Token("OP", ch))
            i += 1
            continue
        raise ValueError(f"illegal character {ch!r} at position {i}")
    tokens.append(Token("EOF", ""))
    return tokens
