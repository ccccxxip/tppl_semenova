# Интерпретатор языка Glow

Интерпретатор DSL-языка **Glow** для управления линейкой RGB-светодиодов. Используется только стандартная библиотека Python.

## Структура проекта

- `main.py` — точка входа CLI
- `example.glow` — пример программы на языке Glow
- `interpreter/token.py` — типы токенов и класс `Token`
- `interpreter/lexer.py` — лексический анализатор (позиции токенов, комментарии `//`, цвета `#RRGGBB`, слитная и раздельная запись `500ms` / `500 ms`)
- `interpreter/nodes.py` — узлы AST
- `interpreter/parser.py` — синтаксический анализатор 
- `interpreter/semantic.py` — семантическая проверка до запуска (число светодиодов, индексы, яркость `0..100%`, предел длительности, проверка тела `repeat 0`)
- `interpreter/device.py` — состояние светодиодов, расчёт яркости с округлением вверх, сборка кадров протокола `Frrggbb...` и обмен с портом
- `interpreter/interpreter.py` — исполнение программы в режиме симуляции и в режиме реального устройства
- `tests/` — модульные и интеграционные тесты

## Запуск программы

Перейдите в папку `glow` и при необходимости активируйте `venv` из корня репозитория (для запуска самого интерпретатора достаточно и системного `python3`, так как используется только стандартная библиотека):

```bash
cd glow
source ../venv/bin/activate
```

### 1. Режим симуляции (по умолчанию)

```bash
python main.py example.glow
```

Или без активации `venv`:

```bash
python3 main.py example.glow
```

Дополнительно вывести сформированные кадры протокола:

```bash
python main.py example.glow --frames
```

Содержимое `example.glow`:

```text
leds 1;
set 0 color #FF0000;
on 0;
wait 500ms;
off 0;
```

Вывод:

```text
0ms: LED 0 off, color #000000, brightness 100%
0ms: LED 0 off, color #FF0000, brightness 100%
0ms: LED 0 on, color #FF0000, brightness 100%
500ms: LED 0 off, color #FF0000, brightness 100%
Время завершения программы 500 ms.
```

### 2. Режим работы с устройством / эмулятором

1. Создайте пару виртуальных портов через `socat`:

```bash
socat -d -d PTY,raw,echo=0 PTY,raw,echo=0
```

2. Запустите эмулятор устройства на первом порту (для самого `simulator.py` нужен `pyserial`: `pip install pyserial`):

```bash
python simulator.py /dev/pts/12
```

3. Запустите интерпретатор на втором порту:

```bash
python main.py example.glow --port /dev/pts/13
```

## Обработка ошибок

Если файл не найден, не читается или содержит лексические, синтаксические, семантические либо runtime-ошибки, сообщение с позицией выводится в `stderr`, а программа завершается с кодом `1`.

## Запуск тестов и проверка покрытия

Из папки `glow` с активированным `venv` (или через `../venv/bin/pytest`):

```bash
cd glow
source ../venv/bin/activate
pytest tests/ -v
```

Проверка покрытия кода:

```bash
pytest tests/ --cov=. --cov-report=term-missing -v
```

Посмотреть порты подключенных устройств

```bash
 /bin/ls /dev/cu.*
