import sys
import time

from interpreter import ExecutionResult, Interpreter
from interpreter.device import DeviceError, SerialDevice
from interpreter.errors import GlowError
from interpreter.lexer import tokenize
from interpreter.parser import Parser
from interpreter.semantic import check_semantics

USAGE = "usage: python main.py <path/to/program.glow> [--port <port>] [--frames]"


def run_source(source: str, device=None, sleep_fn=time.sleep) -> ExecutionResult:
    """лексер -> парсер -> семантическая проверка -> интерпретатор"""
    tokens = tokenize(source) # текст -> список токенов
    tree = Parser(tokens).parse() # токены -> дерево Program
    check_semantics(tree) # проверка чисел/границ до запуска
    return Interpreter(device=device, sleep_fn=sleep_fn).interpret(tree)


def _parse_cli_args(args: list[str]) -> tuple[str | None, str | None, bool]:
    """разбирает аргументы командной строки: путь к файлу, --port и --frames"""
    filepath = None  # путь к файлу
    port = None  # путь к порту устройства/эмулятора (если не задан — симуляция)
    show_frames = False  # флаг --frames: печатать ли кадры в stdout

    i = 0
    while i < len(args):
        arg = args[i]
        if arg == "--frames":
            show_frames = True # просим вывести сформированные 49-символьные кадры
            i += 1
        elif arg in ("--port", "-p"):
            # после --port обязательно должен идти сам путь к порту
            if i + 1 >= len(args):
                return None, None, False
            port = args[i + 1]
            i += 2  # перепрыгиваем флаг и его значение
        elif arg.startswith("-"):
            # неизвестный флаг -> ошибка аргументов
            return None, None, False
        elif filepath is None:
            # первый обычный аргумент без '-' считаем путём к файлу программы
            filepath = arg
            i += 1
        else:
            # второй лишний позиционный аргумент -> ошибка аргументов
            return None, None, False

    return filepath, port, show_frames


def main(argv: list[str] | None = None) -> int:
    # если argv передали из тестов — берём его, иначе читаем аргументы из sys.argv
    args = sys.argv[1:] if argv is None else argv
    filepath, port, show_frames = _parse_cli_args(args)
    if filepath is None:
        # подсказку по использованию печатаем в stderr и выходим с кодом 1
        print(USAGE, file=sys.stderr)
        return 1

    try:
        with open(filepath, "r", encoding="utf-8-sig") as fh:
            source = fh.read()
    except (OSError, UnicodeDecodeError) as exc:
        print(f"{filepath}: {exc}", file=sys.stderr)
        return 1

    try:
        # сначала полностью проверяем программу (лексер -> парсер -> семантика),
        # чтобы при ошибке не пытаться открывать порт устройства
        tokens = tokenize(source)
        tree = Parser(tokens).parse()
        check_semantics(tree)

        if port is not None:
            # режим реального устройства/эмулятора: with гарантирует закрытие порта в конце
            with SerialDevice(port) as dev:
                result = Interpreter(device=dev).interpret(tree)
        else:
            # режим симуляции
            result = Interpreter().interpret(tree)
    except GlowError as exc:
        # любая ошибка языка (lexical, syntax, semantic, runtime) -> в stderr, код 1
        print(exc.format(filepath), file=sys.stderr)
        return 1
    except DeviceError as exc:
        # ошибка открытия или работы самого порта -> в stderr, код 1
        print(f"{port}: {exc}", file=sys.stderr)
        return 1

    # в симуляции выводим трассу состояний, на устройстве — краткую сводку
    if port is None:
        print(result.format_trace())
    else:
        print(f"Отправлено кадров: {len(result.frames)}. Время выполнения: {result.total_time_ms} ms.")

    # если передан --frames, допечатываем все кадры протокола
    if show_frames:
        for frame in result.frames:
            print(frame)

    return 0

if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
