# проверка смысла чисел до запуска 
from .errors import GlowError, SemanticError
from .nodes import Node, Program, Repeat, SetBrightness, SetColor, TurnOff, TurnOn, Wait

# верхний предел одной задержки wait (1 час)
MAX_WAIT_MS = 3_600_000


def check_semantics(program: Program, max_wait_ms: int = MAX_WAIT_MS) -> None:
    """Проверяет семантические ограничения и собирает все ошибки за один проход"""
    errors: list[GlowError] = [] # список ошибокк
    led_count = program.led_count

    if led_count <= 0:
        errors.append(
            GlowError(
                "semantic",
                program.line,
                program.col,
                f"количество светодиодов должно быть положительным (получено {led_count})",
            )
        )

    _check_block(program.statements, led_count, max_wait_ms, errors)

    if errors:
        raise SemanticError(errors)


def _check_target(stmt: Node, target, target_col: int, led_count: int, errors: list[GlowError]) -> None:
    if target == "all" or led_count <= 0:
        return
    if not (0 <= target < led_count):
        errors.append(
            GlowError(
                "semantic",
                stmt.line,
                target_col,
                f"индекс светодиода {target} вне диапазона 0..{led_count - 1}",
            )
        )


def _check_block(
    statements: list[Node],
    led_count: int,
    max_wait_ms: int,
    errors: list[GlowError],
) -> None:
    for stmt in statements:
        if isinstance(stmt, (SetColor, TurnOn, TurnOff)):
            _check_target(stmt, stmt.target, stmt.target_col, led_count, errors)

        elif isinstance(stmt, SetBrightness):
            _check_target(stmt, stmt.target, stmt.target_col, led_count, errors)
            if not (0 <= stmt.brightness <= 100):
                errors.append(
                    GlowError(
                        "semantic",
                        stmt.line,
                        stmt.brightness_col,
                        f"яркость {stmt.brightness}% вне диапазона 0-100%",
                    )
                )

        elif isinstance(stmt, Wait):
            if stmt.duration_ms < 0 or stmt.duration_ms > max_wait_ms:
                errors.append(
                    GlowError(
                        "semantic",
                        stmt.line,
                        stmt.col,
                        f"длительность {stmt.duration}{stmt.unit} превышает предел {max_wait_ms}ms",
                    )
                )

        elif isinstance(stmt, Repeat):
            # тело repeat 0 
            _check_block(stmt.statements, led_count, max_wait_ms, errors)
