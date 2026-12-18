import time

from .device import DEVICE_LED_COUNT, DeviceError, LedState, encode_frame
from .errors import GlowError
from .nodes import Node, Program, Repeat, SetBrightness, SetColor, TurnOff, TurnOn, Wait


class ExecutionResult:

    def __init__(
        self,
        leds: list[LedState], # состояния светодиодов
        trace_lines: list[str], # строки трассы
        frames: list[str], # список кадров
        total_time_ms: int, # общее время выполнения в миллисекундах
    ):
        self.leds = leds
        self.trace_lines = trace_lines
        self.frames = frames
        self.total_time_ms = total_time_ms

    def format_trace(self) -> str:
        # копируем строки трассы, чтобы не менять исходный список, и дописываем итог по времени
        lines = list(self.trace_lines)
        lines.append(f"Время завершения программы {self.total_time_ms} ms.")
        return "\n".join(lines)


class Interpreter:

    def __init__(self, device=None, sleep_fn=time.sleep):
        self.device = device  # None -> симуляция, SerialDevice -> реальное устройство
        self.sleep_fn = sleep_fn  # функция ожидания (в тестах подменяется)
        self.leds: list[LedState] = []  # список состояний всех светодиодов ленты
        self.time_ms = 0  # виртуальный счётчик времени в миллисекундах
        self.trace_lines: list[str] = []  # накопленная трасса для вывода в симуляции
        self.frames: list[str] = []  # сформированные 49-символьные кадры протокола

    def interpret(self, program: Program) -> ExecutionResult:
        # протокол устройства рассчитан максимум на 8 светодиодов; в симуляции можно больше
        if self.device is not None and program.led_count > DEVICE_LED_COUNT:
            raise GlowError(
                "runtime",
                program.line,
                program.col,
                f"устройство поддерживает максимум {DEVICE_LED_COUNT} светодиодов (задано {program.led_count})",
            )

        # создаём светодиоды и сбрасываем состояние перед запуском программы
        self.leds = [LedState() for _ in range(program.led_count)]
        self.time_ms = 0
        self.trace_lines = []
        self.frames = []

        # начальное состояние на момент 0ms: все выключены, цвет #000000, яркость 100%
        for idx in range(len(self.leds)):
            self._record_trace(idx)
        self._emit_frame(program)

        # выполняем все команды верхнего уровня и возвращаем собранный результат
        self._exec_block(program.statements)
        return ExecutionResult(self.leds, self.trace_lines, self.frames, self.time_ms)

    def _get_indices(self, target) -> range | list[int]:
        # для 'all' возвращаем все индексы 0..N-1, иначе список из одного индекса
        if target == "all":
            return range(len(self.leds))
        return [target]

    def _record_trace(self, idx: int) -> None:
        # записываем текущее состояние конкретного светодиода с отметкой времени
        led = self.leds[idx]
        state = "on" if led.is_on else "off"
        self.trace_lines.append(
            f"{self.time_ms}ms: LED {idx} {state}, color {led.color_hex()}, brightness {led.brightness}%"
        )

    def _emit_frame(self, node: Node) -> None:
        # в симуляции при > 8 светодиодах кадры протокола не формируем
        if len(self.leds) > DEVICE_LED_COUNT:
            return
        frame = encode_frame(self.leds)
        self.frames.append(frame)
        # если подключено устройство — отправляем кадр и при ошибке привязываем позицию команды
        if self.device is not None:
            try:
                self.device.send_frame(frame)
            except DeviceError as exc:
                raise GlowError("runtime", node.line, node.col, str(exc)) from exc

    def _exec_block(self, statements: list[Node]) -> None:
        # выполняем команды последовательно; блоки repeat вызывают этот же метод рекурсивно
        for stmt in statements:
            if isinstance(stmt, SetColor):
                for idx in self._get_indices(stmt.target):
                    self.leds[idx].set_color(stmt.color)
                    self._record_trace(idx)
                self._emit_frame(stmt)  # для all отправляем один общий кадр после всех изменений

            elif isinstance(stmt, SetBrightness):
                for idx in self._get_indices(stmt.target):
                    self.leds[idx].brightness = stmt.brightness
                    self._record_trace(idx)
                self._emit_frame(stmt)

            elif isinstance(stmt, TurnOn):
                for idx in self._get_indices(stmt.target):
                    self.leds[idx].is_on = True
                    self._record_trace(idx)
                self._emit_frame(stmt)

            elif isinstance(stmt, TurnOff):
                for idx in self._get_indices(stmt.target):
                    self.leds[idx].is_on = False
                    self._record_trace(idx)
                self._emit_frame(stmt)

            elif isinstance(stmt, Wait):
                # wait сдвигает счётчик времени, но не меняет состояние светодиодов
                self.time_ms += stmt.duration_ms
                # в режиме реального устройства ждём физическое время
                if self.device is not None and stmt.duration_ms > 0:
                    self.sleep_fn(stmt.duration_ms / 1000.0)

            elif isinstance(stmt, Repeat):
                # при repeat 0 range(0) пустой — тело не выполнится ни разу
                for _ in range(stmt.count):
                    self._exec_block(stmt.statements)
