"""Tests for the mini SQL dialect tokenizer."""

import pytest

from lexer import Token, tokenize


def test_empty_string_yields_only_eof():
    assert tokenize("") == [Token("EOF", "")]


def test_keyword_lowercased_to_upper():
    tokens = tokenize("select")
    assert tokens[0] == Token("KEYWORD", "SELECT")
    assert tokens[-1].kind == "EOF"


def test_keywords_are_case_insensitive():
    tokens = tokenize("SeLeCt FrOm")
    assert tokens[0] == Token("KEYWORD", "SELECT")
    assert tokens[1] == Token("KEYWORD", "FROM")


def test_keyword_list_all_recognized():
    words = [
        "SELECT", "FROM", "WHERE", "AND", "OR", "NOT", "NULL", "TRUE", "FALSE",
        "CREATE", "TABLE", "INSERT", "INTO", "VALUES", "DELETE", "UPDATE", "SET",
        "ORDER", "BY", "GROUP", "LIMIT", "DISTINCT", "ASC", "DESC", "AS",
        "COUNT", "SUM", "AVG", "MIN", "MAX",
    ]
    tokens = tokenize(" ".join(words))
    assert [t.kind for t in tokens] == ["KEYWORD"] * len(words) + ["EOF"]
    assert [t.value for t in tokens[:-1]] == words


def test_ident_keeps_original_case():
    tokens = tokenize("MyTable user_name Foo2")
    assert tokens[0] == Token("IDENT", "MyTable")
    assert tokens[1] == Token("IDENT", "user_name")
    assert tokens[2] == Token("IDENT", "Foo2")
    assert tokens[-1].kind == "EOF"


def test_number_int_value():
    tokens = tokenize("42")
    assert tokens[0] == Token("NUMBER", 42)
    assert isinstance(tokens[0].value, int)


def test_number_float_value():
    tokens = tokenize("3.14")
    assert tokens[0] == Token("NUMBER", 3.14)
    assert isinstance(tokens[0].value, float)


def test_string_basic():
    tokens = tokenize("'hello world'")
    assert tokens[0] == Token("STRING", "hello world")
    assert tokens[-1].kind == "EOF"


def test_string_escape_collapses_doubled_quote():
    tokens = tokenize("'it''s'")
    assert tokens[0] == Token("STRING", "it's")


def test_operators():
    cases = ["=", "!=", "<>", "<", "<=", ">", ">=", "+", "-", "/", ";"]
    for op in cases:
        tokens = tokenize(op)
        assert tokens[0] == Token("OP", op)
        assert tokens[-1].kind == "EOF"


def test_star_token():
    tokens = tokenize("select * from t")
    assert tokens[1] == Token("STAR", "*")
    assert tokens[-1].kind == "EOF"


def test_punctuation_tokens():
    tokens = tokenize("a, (b)")
    assert tokens[0] == Token("IDENT", "a")
    assert tokens[1] == Token("COMMA", ",")
    assert tokens[2] == Token("LPAREN", "(")
    assert tokens[3] == Token("IDENT", "b")
    assert tokens[4] == Token("RPAREN", ")")
    assert tokens[-1].kind == "EOF"


def test_whitespace_ignored():
    tokens = tokenize("   select   1  ")
    assert tokens == [Token("KEYWORD", "SELECT"), Token("NUMBER", 1), Token("EOF", "")]


def test_illegal_character_raises():
    with pytest.raises(ValueError):
        tokenize("select $ from")


def test_eof_is_final_token():
    tokens = tokenize("SELECT")
    assert tokens[-1].kind == "EOF"
    assert len(tokens) == 2


def test_full_query_token_stream():
    sql = (
        "SELECT name, age FROM users WHERE age > 30 AND name = 'x' "
        "ORDER BY age DESC LIMIT 10"
    )
    expected = [
        Token("KEYWORD", "SELECT"),
        Token("IDENT", "name"),
        Token("COMMA", ","),
        Token("IDENT", "age"),
        Token("KEYWORD", "FROM"),
        Token("IDENT", "users"),
        Token("KEYWORD", "WHERE"),
        Token("IDENT", "age"),
        Token("OP", ">"),
        Token("NUMBER", 30),
        Token("KEYWORD", "AND"),
        Token("IDENT", "name"),
        Token("OP", "="),
        Token("STRING", "x"),
        Token("KEYWORD", "ORDER"),
        Token("KEYWORD", "BY"),
        Token("IDENT", "age"),
        Token("KEYWORD", "DESC"),
        Token("KEYWORD", "LIMIT"),
        Token("NUMBER", 10),
        Token("EOF", ""),
    ]
    assert tokenize(sql) == expected
