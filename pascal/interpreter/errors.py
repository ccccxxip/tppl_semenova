class PascalError(Exception):
    """Исключение для всех ошибок интерпретатора"""

    def __init__(self, category: str, line: int, col: int, message: str):
        super().__init__(message) # передаём текст ошибки классу Exception
        self.category = category # категория ошибки (lexical, syntax, runtime)
        self.line = line # строка в файле, где началась ошибка
        self.col = col # столбец в файле, где началась ошибка
        self.message = message # описание ошибки

    def format(self, filename: str) -> str:
        # Собирает строку ошибки по формату 
        # <файл>:<строка>:<столбец>: <категория>: <сообщение>
        return f"{filename}:{self.line}:{self.col}: {self.category}: {self.message}"
