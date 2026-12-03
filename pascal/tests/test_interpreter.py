"""тесты вычислителя, областей видимости и CLI"""

import json

import pytest

from interpreter.errors import PascalError
from main import main, run_source


def test_example_1_empty_program():
    # пустая программа возвращает пустой словарь
    assert run_source("BEGIN\nEND.") == {}


def test_example_2_arithmetic():
    # арифметика, скобки и смешивание int с float после '/'
    src = """BEGIN
  x := 2 + 3 * (2 + 3);
  y := 2 / 2 - 2 + 3 * ((1 + 1) + (1 + 1));
END."""
    res = run_source(src)
    assert res == {"x": 17, "y": 11.0}
    assert type(res["x"]) is int
    assert type(res["y"]) is float


def test_example_3_nested_block():
    # переменные внутреннего блока исчезают после END
    src = """BEGIN
  y := 2;
  BEGIN
    a := 3;
    a := a;
    b := 10 + a + 10 * y / 4;
    c := a - b
  END;
  x := 11;
END."""
    res = run_source(src)
    assert res == {"x": 11, "y": 2}
    assert type(res["x"]) is int
    assert type(res["y"]) is int


def test_example_4_unary_and_real_division():
    # унарные +/- и вещественное деление
    src = """BEGIN
  a := -7 / 2;
  b := +3 * -2;
END."""
    res = run_source(src)
    assert res == {"a": -3.5, "b": -6}
    assert type(res["a"]) is float
    assert type(res["b"]) is int


def test_example_5_real_literals():
    # вещественные литералы и '/' всегда дают float
    src = """BEGIN
  a := 1.5;
  b := a * 2;
  c := 1 / 4;
  d := a + 1;
  e := 4 / 2
END."""
    res = run_source(src)
    assert res == {"a": 1.5, "b": 3.0, "c": 0.25, "d": 2.5, "e": 2.0}
    for key in res:
        assert type(res[key]) is float


def test_example_6_outer_scope_assignment():
    # изменение внешней переменной из вложенного блока без затенения
    src = """BEGIN
  x := 1;
  BEGIN
    x := x + 1;
    y := 10
  END;
  z := x
END."""
    assert run_source(src) == {"x": 2, "z": 2}


def test_deep_nested_scopes_and_case_sensitivity():
    # несколько уровней вложенности и проверка разных переменных x и X
    src = """BEGIN
  x := 1;
  X := 100;
  BEGIN
    y := 2;
    BEGIN
      x := x + y;
      y := y * 3;
      z := 50;
    END;
    a := y;
  END;
  b := X - x;
END."""
    assert run_source(src) == {"x": 3, "X": 100, "b": 97}


def test_extra_semicolons_and_unary_plus_on_float():
    # лишние ';' и унарный '+' перед вещественным числом
    src = "BEGIN ; ; x := +1.5 - 0.5; ; END."
    res = run_source(src)
    assert res == {"x": 1.0}
    assert type(res["x"]) is float


def test_example_7_undefined_variable():
    # чтение необъявленной переменной — ошибка runtime
    src = "BEGIN\n  x := y + 1\nEND."
    with pytest.raises(PascalError) as exc_info:
        run_source(src)
    err = exc_info.value
    assert err.category == "runtime"
    assert (err.line, err.col) == (2, 8)
    assert err.message == "undefined variable 'y'"


def test_example_8_division_by_zero():
    # деление на 0 — ошибка runtime с позицией оператора '/'
    src = "BEGIN\n    x := 1 / 0\nEND."
    with pytest.raises(PascalError) as exc_info:
        run_source(src)
    err = exc_info.value
    assert err.category == "runtime"
    assert (err.line, err.col) == (2, 12)
    assert err.message == "division by zero"


def test_division_by_zero_float():
    # деление на вещественный ноль (0.0) тоже ошибка runtime
    src = "BEGIN x := 1 / (1.5 - 1.5) END."
    with pytest.raises(PascalError) as exc_info:
        run_source(src)
    err = exc_info.value
    assert err.category == "runtime"
    assert err.message == "division by zero"


def test_cli_success_sorted_json(tmp_path, capsys):
    # запуск через CLI: вывод JSON с отсортированными ключами и код возврата 0
    prog = tmp_path / "prog.pas"
    prog.write_text("BEGIN\n  b := 1;\n  a := 2 / 2;\nEND.", encoding="utf-8")
    code = main([str(prog)])
    captured = capsys.readouterr()
    assert code == 0
    assert captured.err == ""
    assert captured.out == '{"a": 1.0, "b": 1}\n'
    assert json.loads(captured.out) == {"a": 1.0, "b": 1}


def test_cli_runtime_error_format(tmp_path, capsys):
    # проверка формата ошибки runtime в stderr и кода возврата 1
    prog = tmp_path / "input.txt"
    prog.write_text("BEGIN\n    x := 1 / 0\nEND.", encoding="utf-8")
    code = main([str(prog)])
    captured = capsys.readouterr()
    assert code == 1
    assert captured.out == ""
    assert captured.err.strip() == f"{prog}:2:12: runtime: division by zero"


def test_cli_utf8_bom(tmp_path, capsys):
    # файл в UTF-8 с BOM в начале корректно читается и выполняется
    prog = tmp_path / "bom.pas"
    prog.write_bytes("\ufeffBEGIN x := 1 END.".encode("utf-8"))
    code = main([str(prog)])
    captured = capsys.readouterr()
    assert code == 0
    assert captured.err == ""
    assert captured.out == '{"x": 1}\n'


def test_cli_syntax_error_format(tmp_path, capsys):
    # проверка формата ошибки syntax в stderr и кода возврата 1
    prog = tmp_path / "input.txt"
    prog.write_text("BEGIN\n    x := 1\n    y := 2\nEND.", encoding="utf-8")
    code = main([str(prog)])
    captured = capsys.readouterr()
    assert code == 1
    assert captured.out == ""
    assert captured.err.strip() == f"{prog}:3:5: syntax: expected ';'"


def test_cli_missing_file(tmp_path, capsys):
    # несуществующий файл выводит ошибку в stderr и возвращает код 1
    missing = tmp_path / "nonexistent.pas"
    code = main([str(missing)])
    captured = capsys.readouterr()
    assert code == 1
    assert captured.out == ""
    assert str(missing) in captured.err


def test_cli_wrong_args(capsys):
    # запуск без аргументов выводит подсказку usage в stderr и возвращает код 1
    code = main([])
    captured = capsys.readouterr()
    assert code == 1
    assert captured.out == ""
    assert "usage:" in captured.err
