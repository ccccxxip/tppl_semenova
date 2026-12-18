class GlowError(Exception):

    def __init__(self, category: str, line: int, col: int, message: str):
        super().__init__(message)
        self.category = category  # категория: lexical, syntax, semantic, runtime
        self.line = line  # номер строки (с 1)
        self.col = col  # номер столбца (с 1)
        self.message = message  # текст ошибки

    def format(self, filename: str) -> str:
        # формат вывода: <файл>:<строка>:<столбец>: <категория>: <сообщение>
        return f"{filename}:{self.line}:{self.col}: {self.category}: {self.message}"


class SemanticError(GlowError):

    def __init__(self, errors: list[GlowError]):
        first = errors[0] # берём первую ошибку из списка, чтобы заполнить поля (line, col, message)
        super().__init__("semantic", first.line, first.col, first.message)
        self.errors = errors # сохраняем весь список ошибок

    def format_lines(self) -> list[str]:
        return [f"Строка {err.line}: {err.message}" for err in self.errors]

    def format(self, filename: str) -> str:
        return "\n".join(
            f"{filename}:{err.line}:{err.col}: semantic: Строка {err.line}: {err.message}"
            for err in self.errors
        )
