"""тесты лексического анализатора"""

import pytest

from interpreter.errors import PascalError
from interpreter.lexer import tokenize
from interpreter.token import TokenType


def test_keywords_case_insensitive():
    # ключевые слова BEGIN и END распознаются в любом регистре
    tokens = tokenize("BEGIN Begin begin END End end")
    types = [t.type_ for t in tokens]
    assert types == [
        TokenType.BEGIN,
        TokenType.BEGIN,
        TokenType.BEGIN,
        TokenType.END,
        TokenType.END,
        TokenType.END,
        TokenType.EOF,
    ]


def test_identifiers_case_sensitive_and_underscores():
    # идентификаторы чувствительны к регистру и допускают '_' и цифры после первой буквы
    tokens = tokenize("_a x X var_123")
    assert [(t.type_, t.value) for t in tokens[:-1]] == [
        (TokenType.ID, "_a"),
        (TokenType.ID, "x"),
        (TokenType.ID, "X"),
        (TokenType.ID, "var_123"),
    ]


def test_numbers_int_and_float():
    # числа без точки дают int, с точкой — float
    tokens = tokenize("12 0.5 12.75 007")
    assert [(t.type_, t.value, type(t.value)) for t in tokens[:-1]] == [
        (TokenType.NUMBER, 12, int),
        (TokenType.NUMBER, 0.5, float),
        (TokenType.NUMBER, 12.75, float),
        (TokenType.NUMBER, 7, int),
    ]


def test_dot_adjacent_to_number():
    # точка входит в число только если цифры есть с обеих сторон (.5 -> DOT + 5, 5. -> 5 + DOT)
    tokens = tokenize(".5 5.")
    assert [(t.type_, t.value) for t in tokens[:-1]] == [
        (TokenType.DOT, "."),
        (TokenType.NUMBER, 5),
        (TokenType.NUMBER, 5),
        (TokenType.DOT, "."),
    ]


def test_operators_and_delimiters():
    # проверка всех операторов и разделителей из таблицы токенов
    tokens = tokenize("+-*/:=;().")
    assert [(t.type_, t.value) for t in tokens] == [
        (TokenType.OPERATOR, "+"),
        (TokenType.OPERATOR, "-"),
        (TokenType.OPERATOR, "*"),
        (TokenType.OPERATOR, "/"),
        (TokenType.ASSIGN, ":="),
        (TokenType.SEMI, ";"),
        (TokenType.LPAREN, "("),
        (TokenType.RPAREN, ")"),
        (TokenType.DOT, "."),
        (TokenType.EOF, ""),
    ]


def test_whitespace_and_positions():
    # пробелы, табы и переводы строк пропускаются, но двигают строку и столбец
    tokens = tokenize("BEGIN\r\n\tx := 10;\nEND.")
    assert [(t.type_, t.line, t.col) for t in tokens] == [
        (TokenType.BEGIN, 1, 1),
        (TokenType.ID, 2, 2),
        (TokenType.ASSIGN, 2, 4),
        (TokenType.NUMBER, 2, 7),
        (TokenType.SEMI, 2, 9),
        (TokenType.END, 3, 1),
        (TokenType.DOT, 3, 4),
        (TokenType.EOF, 3, 5),
    ]


def test_colon_without_equals_is_lexical_error():
    # одиночное ':' без '=' — лексическая ошибка
    with pytest.raises(PascalError) as exc_info:
        tokenize("x : 1")
    err = exc_info.value
    assert err.category == "lexical"
    assert (err.line, err.col) == (1, 3)


def test_colon_at_eof_is_lexical_error():
    # одиночное ':' в самом конце файла — тоже лексическая ошибка
    with pytest.raises(PascalError) as exc_info:
        tokenize("x :")
    err = exc_info.value
    assert err.category == "lexical"
    assert (err.line, err.col) == (1, 3)


@pytest.mark.parametrize("bad_char", ["@", "#", "$", "\\", "{", "}"])
def test_unknown_character_is_lexical_error(bad_char):
    # любые неизвестные символы вызывают лексическую ошибку
    with pytest.raises(PascalError) as exc_info:
        tokenize(f"BEGIN\n  {bad_char}\nEND.")
    err = exc_info.value
    assert err.category == "lexical"
    assert (err.line, err.col) == (2, 3)
