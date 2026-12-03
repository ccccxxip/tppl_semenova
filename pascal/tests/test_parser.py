"""тесты синтаксического анализатора"""

import pytest

from interpreter.errors import PascalError
from interpreter.lexer import tokenize
from interpreter.nodes import Assign, BinOp, Compound, Empty, UnaryOp, Var
from interpreter.parser import Parser


def parse_src(src: str) -> Compound:
    # токенизация + парсинг
    return Parser(tokenize(src)).parse()


def test_parse_empty_program():
    # пустая программа BEGIN END. даёт один пустой оператор Empty
    ast = parse_src("BEGIN END.")
    assert isinstance(ast, Compound)
    assert len(ast.statements) == 1
    assert isinstance(ast.statements[0], Empty)


def test_parse_multiple_semicolons():
    # лишние ';' создают пустые операторы Empty между собой
    ast = parse_src("BEGIN ; ; END.")
    assert all(isinstance(s, Empty) for s in ast.statements)
    assert len(ast.statements) == 3


def test_parse_precedence_and_associativity():
    # проверка приоритета (*, / выше +, -) и вычисления слева направо
    ast = parse_src("BEGIN x := 1 - 2 - 3 * 4 / 2 END.")
    assign = ast.statements[0]
    assert isinstance(assign, Assign)
    assert isinstance(assign.target, Var)
    assert assign.target.name == "x"
    top = assign.expr
    assert isinstance(top, BinOp)
    assert top.op == "-"
    assert isinstance(top.left, BinOp) and top.left.op == "-"
    assert isinstance(top.right, BinOp) and top.right.op == "/"
    assert isinstance(top.right.left, BinOp) and top.right.left.op == "*"


def test_parse_unary_and_parens():
    # унарный минус перед выражением в скобках и унарный плюс внутри
    ast = parse_src("BEGIN x := -(1 + +2) END.")
    assign = ast.statements[0]
    assert isinstance(assign, Assign)
    assert isinstance(assign.expr, UnaryOp)
    assert assign.expr.op == "-"
    assert isinstance(assign.expr.operand, BinOp)


def test_syntax_error_missing_dot():
    # отсутствие точки в конце программы — синтаксическая ошибка на EOF
    with pytest.raises(PascalError) as exc_info:
        parse_src("BEGIN END")
    err = exc_info.value
    assert err.category == "syntax"
    assert (err.line, err.col) == (1, 10)


def test_syntax_error_missing_begin():
    # программа обязана начинаться с BEGIN
    with pytest.raises(PascalError) as exc_info:
        parse_src("x := 1.")
    err = exc_info.value
    assert err.category == "syntax"
    assert (err.line, err.col) == (1, 1)


def test_syntax_error_missing_end_at_eof():
    # незакрытый блок BEGIN без END — ошибка в конце файла
    with pytest.raises(PascalError) as exc_info:
        parse_src("BEGIN x := 1")
    err = exc_info.value
    assert err.category == "syntax"
    assert (err.line, err.col) == (1, 13)


def test_syntax_error_missing_semicolon():
    # два оператора подряд без ';' между ними — ошибка expected ';'
    with pytest.raises(PascalError) as exc_info:
        parse_src("BEGIN\n  x := 1\n  y := 2\nEND.")
    err = exc_info.value
    assert err.category == "syntax"
    assert (err.line, err.col) == (3, 3)
    assert "expected ';'" in err.message


def test_syntax_error_missing_assign():
    # после переменной в операторе должно идти ':='
    with pytest.raises(PascalError) as exc_info:
        parse_src("BEGIN x 1 END.")
    err = exc_info.value
    assert err.category == "syntax"
    assert (err.line, err.col) == (1, 9)


def test_syntax_error_missing_rparen():
    # незакрытая скобка '(' в выражении
    with pytest.raises(PascalError) as exc_info:
        parse_src("BEGIN x := (1 + 2 END.")
    err = exc_info.value
    assert err.category == "syntax"
    assert (err.line, err.col) == (1, 19)


def test_syntax_error_unexpected_eof_in_factor():
    # выражение оборвалось в конце файла после ':='
    with pytest.raises(PascalError) as exc_info:
        parse_src("BEGIN x := ")
    err = exc_info.value
    assert err.category == "syntax"
    assert (err.line, err.col) == (1, 12)


def test_syntax_error_unexpected_token_in_factor():
    # неожиданный токен ';' вместо выражения после ':='
    with pytest.raises(PascalError) as exc_info:
        parse_src("BEGIN x := ; END.")
    err = exc_info.value
    assert err.category == "syntax"
    assert (err.line, err.col) == (1, 12)


def test_syntax_error_extra_tokens_after_dot():
    # любые токены после финальной точки запрещены
    with pytest.raises(PascalError) as exc_info:
        parse_src("BEGIN END. x := 1")
    err = exc_info.value
    assert err.category == "syntax"
    assert (err.line, err.col) == (1, 12)


def test_syntax_error_exponential_notation_rejected():
    # 1e3 не поддерживается: 1 и e3 идут как два токена
    with pytest.raises(PascalError) as exc_info:
        parse_src("BEGIN x := 1e3 END.")
    err = exc_info.value
    assert err.category == "syntax"
    assert (err.line, err.col) == (1, 13)
