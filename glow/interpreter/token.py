"""Типы токенов и класс Token"""

from enum import Enum, auto


class TokenType(Enum):
    # ключевые слова языка (только строчными буквами)
    LEDS = auto()
    SET = auto()
    ALL = auto()
    COLOR = auto()
    BRIGHTNESS = auto()
    ON = auto()
    OFF = auto()
    WAIT = auto()
    MS = auto()
    S = auto()
    REPEAT = auto()

    # литералы
    INT = auto()  # целое неотрицательное число
    COLOR_LITERAL = auto()  # цвет #RRGGBB

    # разделители и спецсимволы
    SEMI = auto()  # ;
    PERCENT = auto()  # %
    LBRACE = auto()  # {
    RBRACE = auto()  # }
    EOF = auto()  # конец файла


class Token:
    """Токен, найденный лексером в исходном тексте"""

    def __init__(self, type_: TokenType, value, line: int, col: int):
        self.type_ = type_  # тип токена
        self.value = value  # значение (строка или int)
        self.line = line  # номер строки (с 1)
        self.col = col  # номер столбца (с 1)
