import pytest

from interpreter.errors import GlowError
from interpreter.lexer import tokenize
from interpreter.nodes import (
    Program,
    Repeat,
    SetBrightness,
    SetColor,
    TurnOff,
    TurnOn,
    Wait,
)
from interpreter.parser import Parser


def parse_src(src: str) -> Program:
    return Parser(tokenize(src)).parse()


def test_parse_minimal_program():
    ast = parse_src("leds 4;")
    assert isinstance(ast, Program)
    assert ast.led_count == 4
    assert ast.statements == []


def test_parse_all_commands_and_nested_repeat():
    src = """
    leds 4;
    set 0 color #112233;
    set all brightness 75%;
    on 1;
    off all;
    wait 250ms;
    wait 2s;
    repeat 2 {
        repeat 0 {
            on 0;
        }
        wait 10 ms;
    }
    """
    ast = parse_src(src)
    assert len(ast.statements) == 7
    assert isinstance(ast.statements[0], SetColor)
    assert ast.statements[0].target == 0
    assert ast.statements[0].color == "#112233"
    assert isinstance(ast.statements[1], SetBrightness)
    assert ast.statements[1].target == "all"
    assert ast.statements[1].brightness == 75
    assert isinstance(ast.statements[2], TurnOn)
    assert isinstance(ast.statements[3], TurnOff)
    assert isinstance(ast.statements[4], Wait)
    assert ast.statements[4].duration_ms == 250
    assert isinstance(ast.statements[5], Wait)
    assert ast.statements[5].duration_ms == 2000
    outer = ast.statements[6]
    assert isinstance(outer, Repeat)
    assert outer.count == 2
    assert isinstance(outer.statements[0], Repeat)
    assert outer.statements[0].count == 0


@pytest.mark.parametrize(
    ("src", "pos"),
    [
        ("on 0;", (1, 1)),  # нет leds в начале
        ("leds 3;\non 0\noff 0;", (3, 1)),  # пропущена ';'
        ("leds 3;\nset color #FF0000;", (2, 5)),  # пропущена цель target
        ("leds 3;\nset 0 on #FF0000;", (2, 7)),  # неверное свойство после set
        ("leds 3;\nwait 500;", (2, 9)),  # нет единицы времени ms/s
        ("leds 3;\nrepeat 2 {\n  on 0;", (3, 8)),  # незакрытый блок repeat
        ("leds 3;\n}", (2, 1)),  # лишняя '}'
        ("leds 3;\nleds 4;", (2, 1)),  # повторное объявление leds
    ],
)
def test_syntax_errors_and_positions(src, pos):
    with pytest.raises(GlowError) as exc_info:
        parse_src(src)
    err = exc_info.value
    assert err.category == "syntax"
    assert (err.line, err.col) == pos


def test_advance_at_eof():
    parser = Parser(tokenize("leds 1;"))
    for _ in range(10):
        parser.advance()
    assert parser.current.type_.name == "EOF"
