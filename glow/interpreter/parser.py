from .errors import GlowError
from .nodes import Node, Program, Repeat, SetBrightness, SetColor, TurnOff, TurnOn, Wait
from .token import Token, TokenType


class Parser:

    def __init__(self, tokens: list[Token]):
        self.tokens = tokens
        self.pos = 0
        self.current = tokens[0]

    def advance(self):
        # переходим к следующему токену, если не дошли до конца
        if self.pos < len(self.tokens) - 1:
            self.pos += 1
            self.current = self.tokens[self.pos]

    def eat(self, type_: TokenType, message: str) -> Token:
        # проверяем тип текущего токена и сдвигаемся дальше
        tok = self.current
        if tok.type_ != type_:
            raise GlowError("syntax", tok.line, tok.col, message)
        self.advance()
        return tok

    def parse(self) -> Program:
        # leds, integer, ;, { statement }, EOF ;
        leds_tok = self.eat(TokenType.LEDS, "ожидалось 'leds' в начале программы")
        count_tok = self.eat(TokenType.INT, "ожидалось количество светодиодов")
        self.eat(TokenType.SEMI, "ожидалось ';'")

        statements = []
        while self.current.type_ != TokenType.EOF:
            statements.append(self.statement())
        return Program(leds_tok.line, leds_tok.col, count_tok.value, statements)

    def statement(self) -> Node:
        tok = self.current
        if tok.type_ == TokenType.SET:
            return self.set_statement()
        if tok.type_ == TokenType.ON:
            return self.turn_on()
        if tok.type_ == TokenType.OFF:
            return self.turn_off()
        if tok.type_ == TokenType.WAIT:
            return self.wait_statement()
        if tok.type_ == TokenType.REPEAT:
            return self.repeat_statement()
        if tok.type_ == TokenType.RBRACE:
            raise GlowError("syntax", tok.line, tok.col, "лишняя закрывающая скобка '}'")
        raise GlowError("syntax", tok.line, tok.col, f"неожиданный токен {tok.value!r}")

    def parse_target(self) -> tuple:
        # target = "all" | integer ;
        tok = self.current
        if tok.type_ == TokenType.ALL:
            self.advance()
            return "all", tok.col
        if tok.type_ == TokenType.INT:
            self.advance()
            return tok.value, tok.col
        raise GlowError("syntax", tok.line, tok.col, "ожидалось 'all' или индекс светодиода")

    def set_statement(self) -> Node:
        set_tok = self.eat(TokenType.SET, "ожидалось 'set'")
        target, target_col = self.parse_target()
        prop_tok = self.current

        if prop_tok.type_ == TokenType.COLOR:
            self.advance()
            color_tok = self.eat(TokenType.COLOR_LITERAL, "ожидался цвет в формате #RRGGBB")
            self.eat(TokenType.SEMI, "ожидалось ';'")
            return SetColor(set_tok.line, set_tok.col, target, target_col, color_tok.value)

        if prop_tok.type_ == TokenType.BRIGHTNESS:
            self.advance()
            val_tok = self.eat(TokenType.INT, "ожидалось значение яркости")
            self.eat(TokenType.PERCENT, "ожидался символ '%'")
            self.eat(TokenType.SEMI, "ожидалось ';'")
            return SetBrightness(
                set_tok.line,
                set_tok.col,
                target,
                target_col,
                val_tok.value,
                val_tok.col,
            )

        raise GlowError("syntax", prop_tok.line, prop_tok.col, "ожидалось 'color' или 'brightness'")

    def turn_on(self) -> TurnOn:
        tok = self.eat(TokenType.ON, "ожидалось 'on'")
        target, target_col = self.parse_target()
        self.eat(TokenType.SEMI, "ожидалось ';'")
        return TurnOn(tok.line, tok.col, target, target_col)

    def turn_off(self) -> TurnOff:
        tok = self.eat(TokenType.OFF, "ожидалось 'off'")
        target, target_col = self.parse_target()
        self.eat(TokenType.SEMI, "ожидалось ';'")
        return TurnOff(tok.line, tok.col, target, target_col)

    def wait_statement(self) -> Wait:
        tok = self.eat(TokenType.WAIT, "ожидалось 'wait'")
        dur_tok = self.eat(TokenType.INT, "ожидалась длительность ожидания")
        unit_tok = self.current
        if unit_tok.type_ not in (TokenType.MS, TokenType.S):
            raise GlowError("syntax", unit_tok.line, unit_tok.col, "ожидалась единица времени 'ms' или 's'")
        self.advance()
        self.eat(TokenType.SEMI, "ожидалось ';'")
        return Wait(tok.line, tok.col, dur_tok.value, unit_tok.value)

    def repeat_statement(self) -> Repeat:
        tok = self.eat(TokenType.REPEAT, "ожидалось 'repeat'")
        count_tok = self.eat(TokenType.INT, "ожидалось число повторений")
        self.eat(TokenType.LBRACE, "ожидалось '{'")

        statements = []
        while self.current.type_ != TokenType.RBRACE:
            if self.current.type_ == TokenType.EOF:
                raise GlowError(
                    "syntax",
                    self.current.line,
                    self.current.col,
                    "незакрытый блок repeat, ожидалось '}'",
                )
            statements.append(self.statement())
        self.advance()  # пропускаем '}'
        return Repeat(tok.line, tok.col, count_tok.value, statements)
