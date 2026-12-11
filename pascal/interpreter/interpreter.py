"""интерпретатор AST с поддержкой областей видимости"""

from .errors import PascalError
from .nodes import Assign, BinOp, Compound, Node, Num, UnaryOp, Var, Print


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
            if isinstance(stmt, Compound): # вложенный блок BEGIN ... END
                self.exec_compound(stmt)
            elif isinstance(stmt, Assign): # присваивание
                value = self.eval_expr(stmt.expr) # сначала считаем выражение справа
                self.assign_var(stmt.target.name, value) # потом записываем в переменную
            elif isinstance(stmt, Print):
                print(self.eval_expr(stmt.expr))
        
        self.scopes.pop() # при выходе из блока убираем его словарь из стека и возвращаем его
        return scope

    def assign_var(self, name: str, value):
        
        for scope in reversed(self.scopes): # ищем переменную от текущей области к внешним 
            if name in scope:
                scope[name] = value  # Если имя x уже записано во внешней области —> обновляем число прямо таm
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
            val = self.eval_expr(node.operand) # Сначала считает то, что внутри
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
            if node.op in ("MOD") and right == 0:
                raise PascalError("runtime", node.line, node.col, "division be zero")
            if node.op in "MOD":
                return left % right
            # деление '/' вещественное; перед делением проверяем ноль
            if right == 0:
                raise PascalError("runtime", node.line, node.col, "division by zero")
            return left / right
        raise ValueError(f"unknown node: {node}")  # pragma: no cover
