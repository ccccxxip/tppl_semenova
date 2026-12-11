"""Типы токенов и класс Token"""

from enum import Enum, auto


class TokenType(Enum):
    # перечисление всех видов токенов языка

    BEGIN = auto() # ключевое слово BEGIN (в любом регистре)
    END = auto() # ключевое слово END (в любом регистре)
    ID = auto() # имя переменной 
    NUMBER = auto() # число: целое или вещественное
    OPERATOR = auto() # арифметический оператор: +, -, *, /
    ASSIGN = auto() # :=
    SEMI = auto() # ;
    LPAREN = auto() # (
    RPAREN = auto() # )
    DOT = auto() # . (конец программы)
    EOF = auto() # токен конца файла
    PRINT =  auto() 


class Token:
    """токен, найденный лексером в исходном тексте"""

    def __init__(self, type_: TokenType, value, line: int, col: int):
        self.type_ = type_ # тип токена (type_, чтобы не перекрыть встроенный type())
        self.value = value # значение токена (строка, int или float)
        self.line = line # номер строки (с 1)
        self.col = col # номер столбца (с 1)
