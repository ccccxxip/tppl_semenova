"""синтаксический анализатор"""

from .errors import PascalError
from .nodes import Assign, BinOp, Compound, Empty, Node, Num, UnaryOp, Var, Print
from .token import Token, TokenType


class Parser:
    """строит AST-дерево из списка токенов"""

    def __init__(self, tokens: list[Token]):
        self.tokens = tokens # все токены от лексера
        self.pos = 0 # индекс текущего токена
        self.current = tokens[0] # токен, на который смотрим прямо сейчас

    def advance(self):
        # переходим к следующему токену, если не конец
        if self.pos < len(self.tokens) - 1:
            self.pos += 1
            self.current = self.tokens[self.pos]

    def eat(self, type_: TokenType, message: str) -> Token:
        # текущий токен нужного типа -> съедаем
        tok = self.current
        if tok.type_ != type_:
            raise PascalError("syntax", tok.line, tok.col, message)
        self.advance()
        return tok

    def parse(self) -> Compound:
        # вся программа — это блок BEGIN ... END и точка
        block = self.complex_statement()
        self.eat(TokenType.DOT, "expected '.'")
        if self.current.type_ != TokenType.EOF:
            tok = self.current
            raise PascalError("syntax", tok.line, tok.col, f"unexpected token {tok.value!r}")
        return block

    def complex_statement(self) -> Compound:
        # блок вида: BEGIN <список операторов> END
        begin_tok = self.eat(TokenType.BEGIN, "expected 'BEGIN'")
        statements = self.statement_list()
        if self.current.type_ != TokenType.END:
            tok = self.current
            # если текст кончился — забыли END,
            # если пошёл новый оператор — забыли ';'
            msg = "expected 'END'" if tok.type_ == TokenType.EOF else "expected ';'"
            raise PascalError("syntax", tok.line, tok.col, msg)
        self.advance()
        return Compound(begin_tok.line, begin_tok.col, statements)

    def statement_list(self) -> list[Node]:
        # список операторов, разделённых точкой с запятой ';'
        nodes = [self.statement()]
        while self.current.type_ == TokenType.SEMI:
            self.advance()
            nodes.append(self.statement())
        return nodes

    def statement(self) -> Node:
        # оператор — это вложенный блок, присваивание или пустой оператор
        tok = self.current
        if tok.type_ == TokenType.BEGIN:
            return self.complex_statement() # BEGIN <список операторов> END
        if tok.type_ == TokenType.ID:
            return self.assignment() # присваивание
        if tok.type_ == TokenType.PRINT:
            return self.print()
        return Empty(tok.line, tok.col) # пустота 

    def assignment(self) -> Assign:
        # присваивание: <переменная> := <выражение>
        var = self.variable()
        self.eat(TokenType.ASSIGN, "expected ':='")
        return Assign(var.line, var.col, var, self.expr())

    def variable(self) -> Var:
        # имя переменной (ID)
        tok = self.eat(TokenType.ID, "expected identifier")
        return Var(tok.line, tok.col, tok.value)

    def expr(self) -> Node:
        # сложение и вычитание (считаются после * и /)
        node = self.term()
        while self.current.type_ == TokenType.OPERATOR and self.current.value in ("+", "-"):
            op_tok = self.current
            self.advance()
            node = BinOp(op_tok.line, op_tok.col, node, op_tok.value, self.term())
        return node

    def term(self) -> Node:
        # умножение и деление (считаются после скобок и унарных знаков)
        node = self.factor()
        while self.current.type_ == TokenType.OPERATOR and self.current.value in ("*", "/", "MOD"):
            op_tok = self.current
            self.advance()
            node = BinOp(op_tok.line, op_tok.col, node, op_tok.value, self.factor())
        return node

    def factor(self) -> Node:
        # самые маленькие части выражения: унарный +/-, число, (выражение) или переменная
        tok = self.current
        if tok.type_ == TokenType.OPERATOR and tok.value in ("+", "-"):
            self.advance()
            return UnaryOp(tok.line, tok.col, tok.value, self.factor())
        if tok.type_ == TokenType.NUMBER:
            self.advance()
            return Num(tok.line, tok.col, tok.value)
        if tok.type_ == TokenType.LPAREN: 
            self.advance()
            node = self.expr()
            self.eat(TokenType.RPAREN, "expected ')'")
            return node
        if tok.type_ == TokenType.ID:
            return self.variable()
        if tok.type_ == TokenType.EOF:
            raise PascalError("syntax", tok.line, tok.col, "unexpected end of file")
        raise PascalError("syntax", tok.line, tok.col, f"unexpected token {tok.value!r}")

    def print(self):
        tok = self.eat(TokenType.PRINT, "expected 'PRINT'")
        self.eat(TokenType.LPAREN, "expected '('")
        expr = self.expr()
        self.eat(TokenType.RPAREN, "expected ')'")
        return Print(tok.line,tok.col, expr)
