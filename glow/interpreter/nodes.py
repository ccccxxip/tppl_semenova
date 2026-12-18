class Node:

    def __init__(self, line: int, col: int):
        self.line = line
        self.col = col


class Program(Node):
    """вся прога: leds <число>; и список команд"""

    def __init__(self, line: int, col: int, led_count: int, statements: list[Node]):
        super().__init__(line, col)
        self.led_count = led_count
        self.statements = statements


class SetColor(Node):
    """команда: set <target> color #RRGGBB;"""

    def __init__(self, line: int, col: int, target, target_col: int, color: str):
        super().__init__(line, col)
        self.target = target  # 'all' или индекс (int)
        self.target_col = target_col
        self.color = color


class SetBrightness(Node):
    """команда: set <target> brightness <число>%;"""

    def __init__(
        self,
        line: int,
        col: int,
        target,
        target_col: int,
        brightness: int,
        brightness_col: int,
    ):
        super().__init__(line, col)
        self.target = target  # 'all' или индекс (int)
        self.target_col = target_col
        self.brightness = brightness
        self.brightness_col = brightness_col


class TurnOn(Node):
    """команда: on <target>;"""

    def __init__(self, line: int, col: int, target, target_col: int):
        super().__init__(line, col)
        self.target = target
        self.target_col = target_col


class TurnOff(Node):
    """команда: off <target>;"""

    def __init__(self, line: int, col: int, target, target_col: int):
        super().__init__(line, col)
        self.target = target
        self.target_col = target_col


class Wait(Node):
    """команда: wait <число> <ms|s>;"""

    def __init__(self, line: int, col: int, duration: int, unit: str):
        super().__init__(line, col)
        self.duration = duration
        self.unit = unit
        self.duration_ms = duration * 1000 if unit == "s" else duration


class Repeat(Node):
    """команда цикла: repeat <число> { ... }"""

    def __init__(self, line: int, col: int, count: int, statements: list[Node]):
        super().__init__(line, col)
        self.count = count
        self.statements = statements
