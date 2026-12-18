import pytest

from interpreter.errors import SemanticError
from interpreter.lexer import tokenize
from interpreter.parser import Parser
from interpreter.semantic import MAX_WAIT_MS, check_semantics


def check_src(src: str) -> None:
    tree = Parser(tokenize(src)).parse()
    check_semantics(tree)


def test_semantic_valid_boundaries():
    src = (
        "leds 3;\n"
        "set 0 brightness 0%;\n"
        "set 2 brightness 100%;\n"
        "wait 0ms;\n"
        f"wait {MAX_WAIT_MS}ms;\n"
        "wait 3600s;\n"
    )
    check_src(src)


def test_semantic_example_from_spec_multiple_errors():
    src = "leds 3;\nset 5 brightness 150%;"
    with pytest.raises(SemanticError) as exc_info:
        check_src(src)
    err = exc_info.value
    assert err.format_lines() == [
        "Строка 2: индекс светодиода 5 вне диапазона 0..2",
        "Строка 2: яркость 150% вне диапазона 0-100%",
    ]
    formatted = err.format("prog.glow")
    assert "prog.glow:2:5: semantic:" in formatted
    assert "prog.glow:2:18: semantic:" in formatted


def test_semantic_nonexistent_led_index():
    with pytest.raises(SemanticError) as exc_info:
        check_src("leds 2;\non 2;\noff 5;\nset 3 color #FF0000;")
    lines = exc_info.value.format_lines()
    assert lines == [
        "Строка 2: индекс светодиода 2 вне диапазона 0..1",
        "Строка 3: индекс светодиода 5 вне диапазона 0..1",
        "Строка 4: индекс светодиода 3 вне диапазона 0..1",
    ]


def test_semantic_zero_leds_and_invalid_brightness():
    with pytest.raises(SemanticError) as exc_info:
        check_src("leds 0;\nset 0 brightness 101%;")
    lines = exc_info.value.format_lines()
    assert len(lines) == 2
    assert "количество светодиодов должно быть положительным" in lines[0]
    assert "яркость 101% вне диапазона 0-100%" in lines[1]


def test_semantic_checks_inside_repeat_zero_and_wait_limit():
    # тело repeat 0 обязано проверяться даже при 0 повторений
    src = """
    leds 2;
    repeat 0 {
        repeat 1 {
            set 4 color #FF0000;
            wait 3601s;
        }
    }
    """
    with pytest.raises(SemanticError) as exc_info:
        check_src(src)
    lines = exc_info.value.format_lines()
    assert len(lines) == 2
    assert lines[0] == "Строка 5: индекс светодиода 4 вне диапазона 0..1"
    assert "Строка 6: длительность 3601s превышает предел" in lines[1]
