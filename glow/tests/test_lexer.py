import pytest

from interpreter.errors import GlowError
from interpreter.lexer import tokenize
from interpreter.token import TokenType


def test_tokenize_valid_program():
    # токенизация корректной программы со всеми конструкциями языка
    src = (
        "leds 8;\n"
        "set all color #FF0000;\n"
        "set 0 brightness 50%;\n"
        "repeat 3 {\n"
        "  on all;\n"
        "  wait 500ms;\n"
        "  off all;\n"
        "  wait 1s;\n"
        "}\n"
    )
    tokens = tokenize(src)
    assert [(t.type_, t.value) for t in tokens] == [
        (TokenType.LEDS, "leds"),
        (TokenType.INT, 8),
        (TokenType.SEMI, ";"),
        (TokenType.SET, "set"),
        (TokenType.ALL, "all"),
        (TokenType.COLOR, "color"),
        (TokenType.COLOR_LITERAL, "#FF0000"),
        (TokenType.SEMI, ";"),
        (TokenType.SET, "set"),
        (TokenType.INT, 0),
        (TokenType.BRIGHTNESS, "brightness"),
        (TokenType.INT, 50),
        (TokenType.PERCENT, "%"),
        (TokenType.SEMI, ";"),
        (TokenType.REPEAT, "repeat"),
        (TokenType.INT, 3),
        (TokenType.LBRACE, "{"),
        (TokenType.ON, "on"),
        (TokenType.ALL, "all"),
        (TokenType.SEMI, ";"),
        (TokenType.WAIT, "wait"),
        (TokenType.INT, 500),
        (TokenType.MS, "ms"),
        (TokenType.SEMI, ";"),
        (TokenType.OFF, "off"),
        (TokenType.ALL, "all"),
        (TokenType.SEMI, ";"),
        (TokenType.WAIT, "wait"),
        (TokenType.INT, 1),
        (TokenType.S, "s"),
        (TokenType.SEMI, ";"),
        (TokenType.RBRACE, "}"),
        (TokenType.EOF, ""),
    ]


def test_wait_with_and_without_space():
    # пробел между числом и единицей времени необязателен
    t1 = tokenize("wait 500ms;")
    t2 = tokenize("wait 500 ms;")
    assert [(t.type_, t.value) for t in t1[:-1]] == [(t.type_, t.value) for t in t2[:-1]]


def test_comments_and_positions():
    # пропуск комментариев '//' и корректный подсчёт строк и столбцов
    src = "// комментарий\r\n\tleds 3; // конец строки\n  on 0; // до EOF"
    tokens = tokenize(src)
    assert [(t.type_, t.line, t.col) for t in tokens] == [
        (TokenType.LEDS, 2, 2),
        (TokenType.INT, 2, 7),
        (TokenType.SEMI, 2, 8),
        (TokenType.ON, 3, 3),
        (TokenType.INT, 3, 6),
        (TokenType.SEMI, 3, 7),
        (TokenType.EOF, 3, 18),
    ]


def test_color_literal_normalized_to_uppercase():
    tokens = tokenize("#0aB1cF")
    assert tokens[0].type_ == TokenType.COLOR_LITERAL
    assert tokens[0].value == "#0AB1CF"


@pytest.mark.parametrize("bad_word", ["LEDS", "foo"])
def test_uppercase_or_unknown_keyword_is_lexical_error(bad_word):
    # все ключевые слова записываются только строчными буквами
    with pytest.raises(GlowError) as exc_info:
        tokenize(bad_word)
    err = exc_info.value
    assert err.category == "lexical"
    assert (err.line, err.col) == (1, 1)


@pytest.mark.parametrize("bad_color", ["#12345", "#GGGGGG"])
def test_invalid_color_literal_is_lexical_error(bad_color):
    # строка цвета обязана содержать ровно 6 шестнадцатеричных цифр
    with pytest.raises(GlowError) as exc_info:
        tokenize(f"set 0 color {bad_color};")
    err = exc_info.value
    assert err.category == "lexical"
    assert (err.line, err.col) == (1, 13)


def test_single_slash_is_lexical_error():
    with pytest.raises(GlowError) as exc_info:
        tokenize("leds 1;\n /")
    err = exc_info.value
    assert err.category == "lexical"
    assert (err.line, err.col) == (2, 2)


@pytest.mark.parametrize("bad_char", ["@", "-"])
def test_unexpected_character_is_lexical_error(bad_char):
    with pytest.raises(GlowError) as exc_info:
        tokenize(f"leds 1;\n  {bad_char}")
    err = exc_info.value
    assert err.category == "lexical"
    assert (err.line, err.col) == (2, 3)
