import argparse # разбор аргументов командной строки (--duration)
import csv # проверка, что температура != NaN, Inf
import math # запись таблиц в csv
from queue import Empty, Queue  # потокобезопасная очередь («первый вошёл, первый вышел») и исключение empty(пустота)
import socket # tcp-соединения с серверами
import struct # распаковка бинарных байтов в числа (>Qfh, >Qiii)
from threading import Event, Thread # многопоточность и общий флаг остановки
import time # отсчёт времени через time.monotonic()

HOSTS = ("95.163.237.76", "84.237.21.36") # ip-адреса по приоритету 
CONNECTIONS = 4 # кол-во одновременных tcp-соединений
CONNECT_TIMEOUT = 1.5 # max время на установку tcp-соединения с сервером
AUTH_TIMEOUT = 2.5 # max время ожидания ответа b"granted" после отправки ключа b"isu_pt
READ_TIMEOUT = 1.5 # max время ожидания ответа от сервера на команду b"get"
RECONNECT_DELAY = 0.15 # задержка между попытками переподключения

# функция читает ответ сервера 'granted'
def recv_granted(sock, deadline):
    data = b""  # буфер для накопления ответа от сервера
    while len(data) < 7:  # пока < 7 байт собираем байты
        remaining = deadline - time.monotonic() # сколько секунд осталось до конца
        if remaining <= 0:  # общее время работы вышло
            return False
        sock.settimeout(min(AUTH_TIMEOUT, remaining)) # ограничиваем ожидание и AUTH_TIMEOUT, и остатком времени
        chunk = sock.recv(64)  # читаем порцию байтов из сокета
        if not chunk:  # если пустая строка b""
            return False # -> сервер закрыл соединение
        data += chunk  # доклеиваем пришедшие байты в буфер
        if not b"granted".startswith(data):  # если пришло что-то кроме начала "granted" — сразу отказ
            return False
    return data == b"granted" # проверяем точное совпадение (лишние байты вдруг)

# ответ от серверов (1-15байтов, 2-21байт)
def read_packet(sock, expected_size, deadline):
    remaining = deadline - time.monotonic() # сколько секунд осталось до конца
    if remaining <= 0:  # если время уже вышло
        return None # -> не начинаем чтение
    sock.settimeout(min(READ_TIMEOUT, remaining)) # ждём первую порцию не дольше READ_TIMEOUT или остатка времени
    chunk = sock.recv(64)  # читаем первые пришедшие байты ответа на b"get"
    if not chunk:  # если пришла пустота
        return None # -> сервер закрыл соединение

    data = bytearray(chunk)  # изменяемый массив байтов для доклеивания кусочков пакета
    while len(data) < expected_size:  # если пакет пришёл не целиком (меньше 15 или 21 байта)
        sock.settimeout(0.25)  # даём короткий таймаут 0.25 сек на дочитывание хвоста
        try:
            more = sock.recv(64)  # пытаемся дочитать оставшиеся байты
        except OSError:  # если хвост так и не пришёл за 0.25 сек
            break # ->  выходим из цикла
        if not more:  # если сервер закрыл соединение посреди пакета
            break # -> выходим
        data.extend(more)  # дописываем дочитанные байты в конец массива
    return bytes(data)  # возвращаем готовый неизменяемый пакет (даже если он обрезан)

# проверка основного и резервного адресов
def connect_server(hosts, preferred, port, deadline, stop_event):
    start = preferred[0]  # начинаем с того ip-адреса, который сработал в прошлый раз
    for offset in range(len(hosts)):  # перебираем все адреса (основной и резервный)
        if stop_event.is_set() or time.monotonic() >= deadline:  # если нажали Ctrl+C или время вышло — не подключаемся
            return None
        idx = (start + offset) % len(hosts)  # индекс очередного адреса по кругу (0 -> 1 или 1 -> 0)
        sock = None  # сюда сохраним открытый сокет (чтобы точно закрыть его при ошибке)
        try:
            remaining = max(0.1, deadline - time.monotonic())  # остаток времени работы программы
            sock = socket.create_connection((hosts[idx], port), timeout=min(CONNECT_TIMEOUT, remaining))  # открываем TCP-соединение
            sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)  # отправляем мелкие пакеты (b"get") сразу, без ожидания склейки системой
            sock.sendall(b"isu_pt")  # отправляем ключ для авторизации
            if recv_granted(sock, deadline):  # ждём от сервера подтверждения b"granted"
                preferred[0] = idx  # запоминаем этот адрес как рабочий для всех потоков
                return sock  # возвращаем готовый авторизованный сокет
        except OSError:  # ловим любую сетевую ошибку (таймаут, отказ в соединении, обрыв)
            pass
        if sock is not None:  # если сокет успел открыться, но авторизация не прошла — закрываем его
            sock.close()
    return None  # ни один из адресов сейчас не ответил

# на каждый сервер запускается 4 работника одновременно (подключ к серверу -> спрашивай b"get" -> кидай пакеты в общую очередь -> если связь порвалась, закрой сокет и подключись заново)
def worker(hosts, preferred, port, packet_size, deadline, stop_event, queue, delay):
    # сдвиг старта потоков (0, 0.125, 0.25, 0.375 сек), чтобы 4 потока не ломились на сервер одновременно
    if delay > 0 and stop_event.wait(min(delay, max(0.0, deadline - time.monotonic()))):
        return  # если за время паузы нажали Ctrl+C — сразу выходим

    # внешн. цикл: держим соединение живым и переподключаемся при обрывах, пока не выйдет время
    while not stop_event.is_set() and time.monotonic() < deadline: # не нажали ли Ctrl+C и не вышло ли время?
        sock = connect_server(hosts, preferred, port, deadline, stop_event)  # подключаемся и проходим авторизацию
        if sock is None:  # если оба адреса не ответили — ждём RECONNECT_DELAY(0.15 сек) и пробуем снова
            if stop_event.wait(min(RECONNECT_DELAY, max(0.0, deadline - time.monotonic()))):
                break
            continue

        bad_streak = 0  # счётчик битых пакетов подряд на текущем соединении
        try:
            # внутр. цикл: опрашиваем сервер по уже открытому соединению
            while not stop_event.is_set() and time.monotonic() < deadline: # не нажали ли Ctrl+C и не вышло ли время?
                sock.sendall(b"get")  # запрашиваем очередное измерение
                packet = read_packet(sock, packet_size, deadline)  # читаем ответный пакет
                if packet is None:  # соединение закрыто или вышло время — выходим на переподключение
                    break
                queue.put(packet)  # сразу кладём сырой пакет в очередь для потока записи
                if len(packet) == packet_size and sum(packet[:-1]) % 256 == packet[-1]: # сумма байтов(кроме последнего)% 256 = последнему байту 
                    bad_streak = 0  # пакет хороший — сбрасываем счётчик ошибок
                else:
                    bad_streak += 1  # пакет битый
                    if len(packet) != packet_size or bad_streak >= 2:  # при сбое размера или 2 битых подряд рвём сокет
                        break
        except OSError:  # любая сетевая ошибка (таймаут, разрыв) — выходим в finally и переподключаемся
            pass
        finally:
            sock.close()  # обязательно закрываем сокет, чтобы не превысить лимит в 4 соединения на сервере

# проверка физически допустимых значений (отсев аномалий вроде 999.99 и отрицательного давления -500)
def is_valid_values(port, values):
    if port == 5123:
        _, temp, pressure = values
        return math.isfinite(temp) and -100.0 <= temp <= 100.0 and 0 < pressure <= 2000
    _, x, y, z = values
    return all(-1000 <= v <= 1000 for v in (x, y, z))

# менеджер одного сервера (одну такую функцию main() запускает для server1, и одновременно вторую — для server2)
def collect_server(port, fmt, packet_size, filename, header, format_row, deadline, stop_event, stats, hosts=HOSTS):
    queue = Queue()  # общая потокобезопасная очередь: сюда 4 worker-а складывают пакеты
    preferred = [0]  # индекс рабочего IP-адреса (список, чтобы все 4 worker-а видели смену адреса)
    received = valid = saved = 0  # счётчики: получено всего, корректных, уникальных сохранено
    seen = set()  # множество уже записанных строк — чтобы отсеивать дубликаты

    # 4 рабочих потока со сдвигом старта 0, 0.125, 0.25, 0.375 сек
    workers = [
        Thread(
            target=worker,
            args=(hosts, preferred, port, packet_size, deadline, stop_event, queue, i * 0.125),
        )
        for i in range(CONNECTIONS)
    ]

    # CSV-файл (with гарантирует закрытие файла даже при ошибке)
    with open(filename, "w", newline="", encoding="utf-8") as csv_file:
        writer = csv.writer(csv_file, lineterminator="\n")
        writer.writerow(header)  # записываем первую строку с названиями столбцов
        csv_file.flush()  # сразу сбрасываем заголовок на диск

        for t in workers:  # запускаем все 4 рабочих потока опроса
            t.start()

        # работает, пока жив хотя бы один рабочий поток или в очереди ещё остались неразобранные пакеты
        while any(t.is_alive() for t in workers) or not queue.empty():
            try:
                packet = queue.get(timeout=0.1)  # ждём следующий пакет из очереди не дольше 0.1 сек
            except Empty:  # если за 0.1 сек ничего не пришло — проверяем условие цикла заново
                continue

            received += 1  # считаем каждый прочитанный пакет (вкл битые)
            if len(packet) == packet_size and sum(packet[:-1]) % 256 == packet[-1]:  # проверка размера и контрольной суммы
                valid += 1  # пакет прошёл проверку целостности протокола (включая выбросы)
                values = struct.unpack(fmt, packet[:-1])  # превращаем байты в числа (время и показания) кроме последнего - контроьльная сумма
                if not is_valid_values(port, values):  # отбрасываем аномалии (NaN/inf, 999.99, -500) перед сохранением в файл
                    continue
                row = format_row(values)  # приводим строку к нужному виду для CSV
                if row not in seen:  # если такой записи ещё не было
                    seen.add(row)  # запоминаем её
                    writer.writerow(row)  # сразу дописываем в CSV-файл
                    csv_file.flush()  # сбрасываем буфер на диск, чтобы данные не потерялись при сбое
                    saved += 1  # увеличиваем счётчик уникальных записей

        for t in workers:  # дожидаемся полного завершения всех 4 рабочих потоков
            t.join()

    stats[:] = [received, valid, saved]  # записываем итоги в переданный из main() список stats


def main():
    # читает аргументы командной строки
    parser = argparse.ArgumentParser(description="Сбор показаний с двух сетевых датчиков.")
    parser.add_argument("--duration", type=float, default=60, help="Время сбора в секундах (по умолчанию 60)")
    args = parser.parse_args()  # разбираем переданные при запуске флаги
    if args.duration <= 0:  # защита от некорректного времени (0 или отрицательного числа)
        parser.error("--duration должно быть больше 0")

    # общий сигнал остановки (на случай Ctrl+C) и точное время окончания работы
    stop_event = Event()  # общий флажок для всех потоков: если set(), пора завершаться
    deadline = time.monotonic() + args.duration  # момент на секундомере, когда нужно остановиться
    stats1, stats2 = [0, 0, 0], [0, 0, 0]  # сюда потоки запишут итоги: [received, valid, saved]

    # два независимых потока: t1 для server1 (температура и давление), t2 для server2 (ускорение)
    t1 = Thread(
        target=collect_server,  # функция-менеджер для первого сервера
        args=(
            5123,  # порт server1
            ">Qfh",  # формат распаковки: uint64 (8Б), float32 (4Б), int16 (2Б)
            15,  # ожидаемый размер одного пакета в байтах (14Б данных + 1Б контрольной суммы)
            "temp_pressure.csv",  # имя итогового файла
            ("timestamp_us", "temperature", "pressure"),  # шапка таблицы
            lambda d: (d[0], f"{d[1]:.2f}", d[2]),  # округляем температуру до 2 знаков после запятой
            deadline,  # общее время остановки
            stop_event,  # общий флаг досрочной остановки
            stats1,  # список, куда t1 запишет свою статистику
        ),
    )
    t2 = Thread(
        target=collect_server,  # функция-менеджер для второго сервера
        args=(
            5124,  # порт server2
            ">Qiii",  # формат распаковки: uint64 (8Б) и три int32 (по 4Б)
            21,  # ожидаемый размер пакета (20Б данных + 1Б контрольной суммы)
            "accel.csv",  # имя итогового файла
            ("timestamp_us", "x", "y", "z"),  # шапка таблицы
            lambda d: (d[0], d[1], d[2], d[3]),  # ускорения целые — оставляем как есть
            deadline,  # общее время остановки
            stop_event,  # общий флаг досрочной остановки
            stats2,  # список, куда t2 запишет свою статистику
        ),
    )

    # запуск оба потока одновременно
    t1.start()
    t2.start()

    # ожидание завершения обоих потоков короткими шагами по 0.2 сек, чтобы мгновенно поймать Ctrl+C
    try:
        while t1.is_alive() or t2.is_alive():  # пока работает хотя бы один из двух серверов
            t1.join(timeout=0.2)  # ждём t1 не дольше 0.2 сек за шаг
            t2.join(timeout=0.2)  # ждём t2 не дольше 0.2 сек за шаг
    except KeyboardInterrupt:  # если нажал Ctrl+C
        stop_event.set()  # поднимаем флаг остановки для всех потоков
        t1.join()  # ждём, пока server1 допишет очередь и закроет файл
        t2.join()  # ждём, пока server2 допишет очередь и закроет файл

    # печать итоговую сводку в нужном формате
    print(f"server1: received={stats1[0]}, valid={stats1[1]}, saved={stats1[2]}")
    print(f"server2: received={stats2[0]}, valid={stats2[1]}, saved={stats2[2]}")


if __name__ == "__main__": 
    main()
