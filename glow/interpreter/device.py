import os
import select
import termios
import time
import tty

DEVICE_LED_COUNT = 8
FRAME_LENGTH = 1 + DEVICE_LED_COUNT * 6  # 'F' + 8 * 6 hex-символов = 49


class DeviceError(Exception):
    """огибка подключения или обмена данными с устройством"""

def calc_channel(component: int, brightness: int) -> int:
    """расчет яркости канала C (0..255) с процентом B (0..100) и округлением вверх"""
    return (component * brightness + 99) // 100


class LedState:
    """состояние одного светодиода: вкл/выкл, цвет #RRGGBB и яркость 0..100%"""
    def __init__(self):
        self.is_on = False
        self.r = 0
        self.g = 0
        self.b = 0
        self.brightness = 100

    def color_hex(self) -> str:
        return f"#{self.r:02X}{self.g:02X}{self.b:02X}" # вывести число в 16-ричной системе заглавными буквами минимум в 2 знака с ведущим нулём

    def set_color(self, color: str) -> None:
        self.r = int(color[1:3], 16)
        self.g = int(color[3:5], 16)
        self.b = int(color[5:7], 16)

    def effective_hex(self) -> str:
        # выключенный светодиод в кадре передаётся нулями, но его цвет в памяти сохраняется
        if not self.is_on:
            return "000000"
        er = calc_channel(self.r, self.brightness)
        eg = calc_channel(self.g, self.brightness)
        eb = calc_channel(self.b, self.brightness)
        return f"{er:02X}{eg:02X}{eb:02X}"


def encode_frame(leds: list[LedState]) -> str:
    """собирает кадр протокола Frrggbb... всегда для 8 светодиодов"""
    if len(leds) > DEVICE_LED_COUNT:
        raise ValueError(f"протокол устройства рассчитан максимум на {DEVICE_LED_COUNT} светодиодов")
    parts = [led.effective_hex() for led in leds]
    # если в программе меньше 8 светодиодов, остальные дополняем нулями
    while len(parts) < DEVICE_LED_COUNT:
        parts.append("000000")
    return "F" + "".join(parts)


def _setup_raw_port(fd: int) -> None:
    """переводит последовательный порт в raw-режим на скорости 115200 бод"""
    if not os.isatty(fd): # это именно терминал/порт?
        return
    try:
        tty.setraw(fd) #  переводит в сырой режим, чтобы байты приходжили как есть
        attrs = termios.tcgetattr(fd) # читаем настройки порта в виде списка из 7 элементов: [iflag, oflag, cflag, lflag, ispeed, ospeed, cc]
        attrs[2] |= termios.CLOCAL | termios.CREAD # игнорируем модемные линии и включаем приём (для реальной Arduino)
        attrs[4] = termios.B115200 # скорость приёма данных + ставим скорост 115200 бод
        attrs[5] = termios.B115200 # скорость отправки данны
        termios.tcsetattr(fd, termios.TCSANOW, attrs)
    except termios.error:
        return


class SerialDevice:
    """работа с виртуальным (socat) или реальным последовательным портом через stdlib"""

    def __init__(self, port: str, ready_timeout: float = 2.0, response_timeout: float = 2.0):
        self.port = port
        self.response_timeout = response_timeout
        self._buf = b"" # буфер для ещё не дочитанных байтов ответа от устройства
        try:
            self.fd = os.open(port, os.O_RDWR | os.O_NOCTTY) # открывает файл порта на чтение и запись
        except OSError as exc:
            raise DeviceError(f"не удалось открыть порт {port}: {exc}") from exc

        _setup_raw_port(self.fd)
        # если симулятор только запустился, он присылает строку READY\n
        if ready_timeout > 0:
            self._read_line(ready_timeout)

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()

    def close(self) -> None:
        if self.fd is not None:
            os.close(self.fd)
            self.fd = None

    def _read_line(self, timeout: float) -> str | None:
        deadline = time.monotonic() + timeout # крайний срок, до которого ждем ответ
        while True:
            if b"\n" in self._buf: # есть готовая строка?
                line, self._buf = self._buf.split(b"\n", 1) # всё, что до \n, уходит в line; всё, что после \n, остаётся лежать в self._buf до след _read_line
                return line.decode("utf-8", errors="ignore").strip() # перевод в норм строку и уьрать /r и пробелы по краям 

            remaining = deadline - time.monotonic()
            if remaining <= 0:
                return None # время вышло

            ready, _, _ = select.select([self.fd], [], [], remaining) # за какими портами следить, когда появятся данные для чтения, 2-е и 3-е не нужно, сколько максимум секунд ждать
            if not ready:
                return None

            chunk = os.read(self.fd, 256) # забираем из порта до 256 байт
            if not chunk: 
                return None # если вернул пустые байты b"" — это конец файла (другая сторона закрыла порт)
            self._buf += chunk

    def send_frame(self, frame: str) -> str:
        """Отправляет один кадр F...\\n и проверяет ответ OK/ERR"""
        if self.fd is None:
            raise DeviceError("порт закрыт")
        try:
            os.write(self.fd, (frame + "\n").encode("utf-8"))
        except OSError as exc:
            raise DeviceError(f"ошибка записи в порт {self.port}: {exc}") from exc

        while True:
            response = self._read_line(self.response_timeout)
            if response is None:
                raise DeviceError(f"таймаут ожидания ответа от устройства ({self.port})")
            if response == "READY":
                # если Arduino перезагрузилась при открытии порта чуть дольше ready_timeout
                continue
            if response == "OK":
                return response
            if response == "ERR":
                raise DeviceError("устройство вернуло ERR")
            raise DeviceError(f"неожиданный ответ устройства: {response!r}")
