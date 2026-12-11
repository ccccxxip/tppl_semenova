"""узлы абстрактного синтаксического дерева (AST)"""


class Node:
    """Базовый класс для всех узлов дерева (хранит позицию в коде для ошибок)"""

    def __init__(self, line: int, col: int):
        self.line = line # строка начала конструкции в исходном файле
        self.col = col # столбец начала конструкции в исходном файле


class Num(Node):
    """Узел числового литерала"""

    def __init__(self, line: int, col: int, value):
        super().__init__(line, col)
        self.value = value # int или float


class Var(Node):
    """Узел переменной"""

    def __init__(self, line: int, col: int, name: str):
        super().__init__(line, col)
        self.name = name  # имя переменной


class UnaryOp(Node):
    """Узел унарной операции (+ или - перед выражениемё)"""

    def __init__(self, line: int, col: int, op: str, operand: Node):
        super().__init__(line, col)
        self.op = op # +, -
        self.operand = operand  # выражение, к которому применяется знак


class BinOp(Node):
    """Узел бинарной операции"""

    def __init__(self, line: int, col: int, left: Node, op: str, right: Node):
        super().__init__(line, col)
        self.left = left # левое подвыражение
        self.op = op # оператор (+, -, *, /)
        self.right = right # правое подвыражение


class Assign(Node):
    """Узел оператора присваивания"""

    def __init__(self, line: int, col: int, target: Var, expr: Node):
        super().__init__(line, col)
        self.target = target # переменная слева от := (Var)
        self.expr = expr # выражение справа от :=


class Empty(Node):
    """Узел пустого оператора"""

    pass  # своих полей нет, нужны только line и col из базового Node


class Compound(Node):
    """Узел составного оператора BEGIN ... END"""

    def __init__(self, line: int, col: int, statements: list[Node]):
        super().__init__(line, col)
        self.statements = statements  # список операторов внутри блока BEGIN ... END

class Print(Node):
    def __init__(self, line: int, col: int, expr: Node):
        super().__init__(line, col)
        self.expr = expr
