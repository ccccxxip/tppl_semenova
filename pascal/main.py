"""точка входа CLI для интерпретатора Pascal"""

import json
import sys

from interpreter import Interpreter
from interpreter.errors import PascalError
from interpreter.lexer import tokenize
from interpreter.parser import Parser


def run_source(source: str) -> dict:
    # текст на токены
    tokens = tokenize(source)
    # дерево разбора 
    tree = Parser(tokens).parse()
    # вычисляем дерево и возвращаем переменные корневой области
    return Interpreter().interpret(tree)


def main(argv: list[str] | None = None) -> int:
    # аргументы командной строки (или переданные в тестах argv)
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 1:
        print("usage: python main.py <path/to/program.pas>", file=sys.stderr)
        return 1

    filepath = args[0]
    # читаем файл с исходным кодом
    try:
        with open(filepath, "r", encoding="utf-8-sig") as fh:
            source = fh.read()
    except (OSError, UnicodeDecodeError) as exc:
        print(f"{filepath}: {exc}", file=sys.stderr)
        return 1

    # запуск и ловим ошибки (lexical, syntax, runtime)
    try:
        result = run_source(source)
    except PascalError as exc:
        print(exc.format(filepath), file=sys.stderr)
        return 1

    # итоговый словарь в stdout одной строкой JSON с отсортированными ключами
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
