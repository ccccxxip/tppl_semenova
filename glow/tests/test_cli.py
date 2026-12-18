import os
import threading
import tty

from main import main


def test_cli_simulation_and_frames(tmp_path, capsys):
    prog = tmp_path / "blink.glow"
    prog.write_text(
        "leds 1;\nset 0 color #FF0000;\non 0;\nwait 500ms;\noff 0;\n",
        encoding="utf-8",
    )
    code = main([str(prog), "--frames"])
    captured = capsys.readouterr()
    assert code == 0
    assert captured.err == ""
    assert "0ms: LED 0 off, color #000000, brightness 100%" in captured.out
    assert "500ms: LED 0 off, color #FF0000, brightness 100%" in captured.out
    assert "Время завершения программы 500 ms." in captured.out
    assert "F" + "FF0000" + "000000" * 7 in captured.out


def test_cli_utf8_bom(tmp_path, capsys):
    prog = tmp_path / "bom.glow"
    prog.write_bytes("\ufeffleds 1;\non 0;\n".encode("utf-8"))
    code = main([str(prog)])
    captured = capsys.readouterr()
    assert code == 0
    assert "0ms: LED 0 on" in captured.out


def test_cli_missing_file_and_invalid_args(tmp_path, capsys):
    missing = tmp_path / "missing.glow"
    assert main([str(missing)]) == 1
    assert str(missing) in capsys.readouterr().err

    for bad_args in ([], ["a.glow", "b.glow"], ["a.glow", "--port"], ["a.glow", "--bad"]):
        assert main(bad_args) == 1
        assert "usage:" in capsys.readouterr().err


def test_cli_error_reporting(tmp_path, capsys):
    prog = tmp_path / "err.glow"

    prog.write_text("leds 2;\n@", encoding="utf-8")
    assert main([str(prog)]) == 1
    assert f"{prog}:2:1: lexical:" in capsys.readouterr().err

    prog.write_text("leds 2;\non 0\noff 0;", encoding="utf-8")
    assert main([str(prog)]) == 1
    assert f"{prog}:3:1: syntax:" in capsys.readouterr().err

    prog.write_text("leds 3;\nset 5 brightness 150%;", encoding="utf-8")
    assert main([str(prog)]) == 1
    err_text = capsys.readouterr().err
    assert "Строка 2: индекс светодиода 5 вне диапазона 0..2" in err_text
    assert "Строка 2: яркость 150% вне диапазона 0-100%" in err_text


def test_cli_device_open_error(tmp_path, capsys):
    prog = tmp_path / "ok.glow"
    prog.write_text("leds 1;\non 0;\n", encoding="utf-8")
    code = main([str(prog), "--port", str(tmp_path / "no_port")])
    captured = capsys.readouterr()
    assert code == 1
    assert "не удалось открыть порт" in captured.err


def test_cli_device_mode_success(tmp_path, capsys, monkeypatch):
    prog = tmp_path / "ok.glow"
    prog.write_text("leds 2;\nset 0 color #FF0000;\non 0;\nwait 10ms;\noff 0;\n", encoding="utf-8")

    master_fd, slave_fd = os.openpty()
    tty.setraw(slave_fd)
    orig_open = os.open
    monkeypatch.setattr(
        "interpreter.device.os.open",
        lambda path, *args, **kwargs: slave_fd if path == "/dev/mock-pty" else orig_open(path, *args, **kwargs),
    )

    received = []
    done = threading.Event()

    def simulator():
        try:
            os.write(master_fd, b"READY\n")
            buf = b""
            while len(received) < 4:
                buf += os.read(master_fd, 256)
                while b"\n" in buf:
                    line, buf = buf.split(b"\n", 1)
                    received.append(line.decode("ascii"))
                    os.write(master_fd, b"OK\n")
            done.wait(timeout=2.0)
        finally:
            os.close(master_fd)

    t = threading.Thread(target=simulator, daemon=True)
    t.start()

    try:
        code = main([str(prog), "--port", "/dev/mock-pty"])
    finally:
        done.set()
        t.join(timeout=2.0)

    captured = capsys.readouterr()
    assert code == 0
    assert captured.err == ""
    assert "Отправлено кадров: 4. Время выполнения: 10 ms." in captured.out
    assert received[2] == "F" + "FF0000" + "000000" * 7
