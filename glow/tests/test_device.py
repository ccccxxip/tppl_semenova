import os
import termios
import threading
import tty

import pytest

from interpreter.device import (
    FRAME_LENGTH,
    DeviceError,
    LedState,
    SerialDevice,
    _setup_raw_port,
    calc_channel,
    encode_frame,
)


def test_calc_channel_rounding_up():
    assert calc_channel(0, 100) == 0
    assert calc_channel(255, 0) == 0
    assert calc_channel(255, 100) == 255
    assert calc_channel(255, 50) == 128
    assert calc_channel(100, 50) == 50
    assert calc_channel(1, 1) == 1


def test_encode_frame():
    led = LedState()
    led.set_color("#FF0000")
    led.brightness = 50
    led.is_on = True
    frame = encode_frame([led])
    assert len(frame) == FRAME_LENGTH
    assert frame == "F800000" + "000000" * 7

    with pytest.raises(ValueError):
        encode_frame([LedState() for _ in range(9)])


def _make_pty(monkeypatch):
    master_fd, slave_fd = os.openpty()
    tty.setraw(slave_fd)
    orig_open = os.open
    monkeypatch.setattr(
        "interpreter.device.os.open",
        lambda path, *args, **kwargs: slave_fd if path == "/dev/mock-pty" else orig_open(path, *args, **kwargs),
    )
    return master_fd


def test_serial_device_ok_err_and_unexpected(monkeypatch):
    master_fd = _make_pty(monkeypatch)
    done = threading.Event()

    def simulator():
        try:
            os.write(master_fd, b"READY\n")
            buf = b""
            for reply in (b"READY\nOK\n", b"ERR\n", b"UNKNOWN\n"):
                while b"\n" not in buf:
                    buf += os.read(master_fd, 256)
                _, buf = buf.split(b"\n", 1)
                os.write(master_fd, reply)
            done.wait(timeout=2.0)
        finally:
            os.close(master_fd)

    t = threading.Thread(target=simulator, daemon=True)
    t.start()

    frame = "F" + "FF0000" * 8
    try:
        with SerialDevice("/dev/mock-pty", ready_timeout=0.2, response_timeout=1.0) as dev:
            assert dev.send_frame(frame) == "OK"
            with pytest.raises(DeviceError, match="ERR"):
                dev.send_frame(frame)
            with pytest.raises(DeviceError, match="неожиданный ответ"):
                dev.send_frame(frame)
    finally:
        done.set()
        t.join(timeout=1.0)


def test_serial_device_timeout(monkeypatch):
    master_fd = _make_pty(monkeypatch)
    try:
        with SerialDevice("/dev/mock-pty", ready_timeout=0.0, response_timeout=0.05) as dev:
            with pytest.raises(DeviceError, match="таймаут"):
                dev.send_frame("F" + "000000" * 8)
    finally:
        os.close(master_fd)


def test_serial_device_error_paths(tmp_path, monkeypatch):
    # несуществующий порт
    with pytest.raises(DeviceError, match="не удалось открыть"):
        SerialDevice(str(tmp_path / "missing_port"))

    # не-TTY дескриптор (pipe)
    r_fd, w_fd = os.pipe()
    try:
        _setup_raw_port(r_fd)
    finally:
        os.close(r_fd)
        os.close(w_fd)

    # ошибка termios и ошибка записи в порт
    master_fd = _make_pty(monkeypatch)
    try:
        def bad_tcgetattr(_fd):
            raise termios.error("termios err")

        monkeypatch.setattr("interpreter.device.termios.tcgetattr", bad_tcgetattr)
        with SerialDevice("/dev/mock-pty", ready_timeout=0.0, response_timeout=0.1) as dev:
            def bad_write(_fd, _data):
                raise OSError("write failed")

            monkeypatch.setattr("interpreter.device.os.write", bad_write)
            with pytest.raises(DeviceError, match="ошибка записи"):
                dev.send_frame("F" + "000000" * 8)

        # повторное закрытие и отправка в закрытый порт
        dev.close()
        with pytest.raises(DeviceError, match="порт закрыт"):
            dev.send_frame("F" + "000000" * 8)
    finally:
        os.close(master_fd)


def test_serial_device_eof_and_zero_timeout(tmp_path):
    empty = tmp_path / "empty.bin"
    empty.write_bytes(b"")
    with SerialDevice(str(empty), ready_timeout=0.0, response_timeout=0.1) as dev:
        assert dev._read_line(0.0) is None
        assert dev._read_line(0.1) is None
