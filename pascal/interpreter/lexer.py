"""Лексический анализатор"""

from .errors import PascalError
from .token import Token, TokenType

# Таблица односимвольных токенов: символ -> его тип
SINGLE_TOKENS = {
    "+": TokenType.OPERATOR,
    "-": TokenType.OPERATOR,
    "*": TokenType.OPERATOR,
    "/": TokenType.OPERATOR,
    ";": TokenType.SEMI,
    "(": TokenType.LPAREN,
    ")": TokenType.RPAREN,
    ".": TokenType.DOT,
}

# Ключевые слова
KEYWORDS = {
    "BEGIN": TokenType.BEGIN,
    "END": TokenType.END,
    "MOD": TokenType.OPERATOR,
    "PRINT": TokenType.PRINT,
}


def _is_alpha(ch: str) -> bool:
    """символ - латинская буква или _ ? """
    return ("a" <= ch <= "z") or ("A" <= ch <= "Z") or ch == "_"

def _is_digit(ch: str) -> bool:
    """символ - цифра? """
    return "0" <= ch <= "9"

def tokenize(text: str) -> list[Token]:
    """разбиваем на токены текст """
    tokens = [] # итоговый список токенов
    i = 0 # текущий индекс символа в строке 
    line = 1 # текущ номер строки
    col = 1 # текущ номер столбца

    while i < len(text):
        ch = text[i]  # текущий символ

        # перевод строки: увеличиваем line, сбрасываем столбец в 1
        if ch == "\n":
            line += 1
            col = 1
            i += 1
            continue

        # пробелы и табы: пропуск, сдвиг столбеца
        if ch in (" ", "\t", "\r"):
            col += 1
            i += 1
            continue

        # идентификатор или ключевое слово (начинается с буквы или '_')
        if _is_alpha(ch):
            start_col = col # столбец начала слова
            start = i # индекс начала слова
            while i < len(text) and (_is_alpha(text[i]) or _is_digit(text[i])):
                i += 1
                col += 1
            word = text[start:i] # вырезаем слово полностью
            # если в верхнем регистре это BEGIN/END, иначе ID
            type_ = KEYWORDS.get(word.upper(), TokenType.ID)
            value = word.upper() if type_ == TokenType.OPERATOR else word
            tokens.append(Token(type_, value, line, start_col))
            continue

        # целое или вещественное (digit+ [ '.' digit+ ])
        if _is_digit(ch):
            start_col = col
            start = i
            while i < len(text) and _is_digit(text[i]):
                i += 1
                col += 1
            is_float = False
            # точка входит в число если сразу после неё идёт цифра (5. — это 5 и DOT)
            if i + 1 < len(text) and text[i] == "." and _is_digit(text[i + 1]):
                is_float = True
                i += 1
                col += 1
                while i < len(text) and _is_digit(text[i]):
                    i += 1
                    col += 1
            num_str = text[start:i]
            # без дробной части - int, с дробной — float
            value = float(num_str) if is_float else int(num_str)
            tokens.append(Token(TokenType.NUMBER, value, line, start_col))
            continue

        # присваивания ':=' (одиночное ':' без '=' — лексическая ошибка)
        if ch == ":":
            if i + 1 < len(text) and text[i + 1] == "=":
                tokens.append(Token(TokenType.ASSIGN, ":=", line, col))
                i += 2
                col += 2
                continue
            raise PascalError("lexical", line, col, "unexpected character ':'")

        # односимвольные токены (+, -, *, /, ;, (, ), .)
        if ch in SINGLE_TOKENS:
            tokens.append(Token(SINGLE_TOKENS[ch], ch, line, col))
            i += 1
            col += 1
            continue

        # остальное — лексическая ошибка
        raise PascalError("lexical", line, col, f"unexpected character {ch!r}")

    # В конец маркер конца файла (координаты указывают за последний символ)
    tokens.append(Token(TokenType.EOF, "", line, col))
    return tokens
