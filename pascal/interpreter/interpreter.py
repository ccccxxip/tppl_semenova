"""интерпретатор AST с поддержкой областей видимости"""

from .errors import PascalError
from .nodes import Assign, BinOp, Compound, Node, Num, UnaryOp, Var


class Interpreter:
    """выполняет программу, обходя дерево узлов"""

    def __init__(self):
        # стек областей видимости: каждый блок BEGIN ... END добавляет сюда свой словарь
        self.scopes: list[dict] = []

    def interpret(self, tree: Compound) -> dict:
        # сбрасываем стек и запускаем корневой блок программы
        self.scopes = []
        return self.exec_compound(tree)

    def exec_compound(self, node: Compound) -> dict:
        # при входе в блок создаём новый пустой словарь переменных
        scope = {}
        self.scopes.append(scope)
        for stmt in node.statements:
            if isinstance(stmt, Compound):
                # вложенный блок BEGIN ... END
                self.exec_compound(stmt)
            elif isinstance(stmt, Assign):
                # сначала считаем выражение справа, потом записываем в переменную
                value = self.eval_expr(stmt.expr)
                self.assign_var(stmt.target.name, value)
        # при выходе из блока убираем его словарь из стека и возвращаем его
        self.scopes.pop()
        return scope

    def assign_var(self, name: str, value):
        # ищем переменную от текущей области к внешним 
        for scope in reversed(self.scopes):
            if name in scope:
                scope[name] = value
                return
        # если нигде не нашли — создаём новую в текущей (самой внутренней) области
        self.scopes[-1][name] = value

    def eval_expr(self, node: Node):
        # число возвращаем как (int, float)
        if isinstance(node, Num):
            return node.value
        # переменную ищем от текущей области к внешним
        if isinstance(node, Var):
            for scope in reversed(self.scopes):
                if node.name in scope:
                    return scope[node.name]
            raise PascalError("runtime", node.line, node.col, f"undefined variable '{node.name}'")
        # унарный плюс или минус
        if isinstance(node, UnaryOp):
            val = self.eval_expr(node.operand)
            return val if node.op == "+" else -val
        # бинарная операция: сначала считаем левую и правую части
        if isinstance(node, BinOp):
            left = self.eval_expr(node.left)
            right = self.eval_expr(node.right)
            if node.op == "+":
                return left + right
            if node.op == "-":
                return left - right
            if node.op == "*":
                return left * right
            # деление '/' вещественное; перед делением проверяем ноль
            if right == 0:
                raise PascalError("runtime", node.right.line, node.right.col, "division by zero")
            return left / right
        raise ValueError(f"unknown node: {node}")  # pragma: no cover
