from .errors import GlowError
from .token import Token, TokenType

# односимвольные токены
SINGLE_TOKENS = {
    ";": TokenType.SEMI,
    "%": TokenType.PERCENT,
    "{": TokenType.LBRACE,
    "}": TokenType.RBRACE,
}

# все ключевые слова языка записываются строго строчными буквами
KEYWORDS = {
    "leds": TokenType.LEDS,
    "set": TokenType.SET,
    "all": TokenType.ALL,
    "color": TokenType.COLOR,
    "brightness": TokenType.BRIGHTNESS,
    "on": TokenType.ON,
    "off": TokenType.OFF,
    "wait": TokenType.WAIT,
    "ms": TokenType.MS,
    "s": TokenType.S,
    "repeat": TokenType.REPEAT,
}


def _is_alpha(ch: str) -> bool:
    """Проверка: латинская буква или '_'"""
    return ("a" <= ch <= "z") or ("A" <= ch <= "Z") or ch == "_"


def _is_digit(ch: str) -> bool:
    """Проверка: десятичная цифра"""
    return "0" <= ch <= "9"


def _is_hex_digit(ch: str) -> bool:
    """Проверка: шестнадцатеричная цифра (0-9, a-f, A-F)"""
    return _is_digit(ch) or ("a" <= ch <= "f") or ("A" <= ch <= "F")


def tokenize(text: str) -> list[Token]:
    """Разбивает исходный текст программы на список токенов"""
    tokens = []
    i = 0
    line = 1
    col = 1

    while i < len(text):
        ch = text[i]

        # перевод строки
        if ch == "\n":
            line += 1
            col = 1
            i += 1
            continue

        # пробелы и табуляция
        if ch in (" ", "\t", "\r"):
            col += 1
            i += 1
            continue

        # комментарий // до конца строки
        if ch == "/":
            if i + 1 < len(text) and text[i + 1] == "/":
                while i < len(text) and text[i] != "\n":
                    i += 1
                    col += 1
                continue
            raise GlowError("lexical", line, col, "неожиданный символ '/'")

        # литерал цвета ( 6 шестнадцатеричных цифр)
        if ch == "#":
            start = i
            start_col = col
            i += 1
            col += 1
            while i < len(text) and (_is_alpha(text[i]) or _is_digit(text[i])):
                i += 1
                col += 1
            raw = text[start:i]
            hex_part = raw[1:]
            if len(hex_part) != 6 or not all(_is_hex_digit(c) for c in hex_part):
                raise GlowError("lexical", line, start_col, f"некорректный литерал цвета '{raw}'")
            tokens.append(Token(TokenType.COLOR_LITERAL, raw.upper(), line, start_col))
            continue

        # целое число (останавливаемся на первой не-цифре)
        if _is_digit(ch):
            start = i
            start_col = col
            while i < len(text) and _is_digit(text[i]):
                i += 1
                col += 1
            tokens.append(Token(TokenType.INT, int(text[start:i]), line, start_col))
            continue

        # ключевое слово
        if _is_alpha(ch):
            start = i
            start_col = col
            while i < len(text) and (_is_alpha(text[i]) or _is_digit(text[i])):
                i += 1
                col += 1
            word = text[start:i]
            if word not in KEYWORDS:
                raise GlowError("lexical", line, start_col, f"неизвестная лексема '{word}'")
            tokens.append(Token(KEYWORDS[word], word, line, start_col))
            continue

        # односимвольные разделители (; % { })
        if ch in SINGLE_TOKENS:
            tokens.append(Token(SINGLE_TOKENS[ch], ch, line, col))
            i += 1
            col += 1
            continue

        # другой символ — лексическая ошибка
        raise GlowError("lexical", line, col, f"недопустимый символ {ch!r}")

    tokens.append(Token(TokenType.EOF, "", line, col))
    return tokens
