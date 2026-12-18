import pytest

from interpreter.device import DeviceError
from interpreter.errors import GlowError
from main import run_source


def test_trace_example_from_spec():
    src = """
    leds 1;
    set 0 color #FF0000;
    on 0;
    wait 500ms;
    off 0;
    """
    res = run_source(src)
    assert res.format_trace() == (
        "0ms: LED 0 off, color #000000, brightness 100%\n"
        "0ms: LED 0 off, color #FF0000, brightness 100%\n"
        "0ms: LED 0 on, color #FF0000, brightness 100%\n"
        "500ms: LED 0 off, color #FF0000, brightness 100%\n"
        "Время завершения программы 500 ms."
    )
    assert res.total_time_ms == 500


def test_color_and_brightness_preserved_after_off_and_on():
    # off не стирает цвет и яркость; повторный on включает светодиод с теми же параметрами
    src = """
    leds 2;
    set 0 color #12AB34;
    set 0 brightness 50%;
    on 0;
    wait 100ms;
    off 0;
    wait 200ms;
    on 0;
    """
    res = run_source(src)
    led0 = res.leds[0]
    assert led0.is_on is True
    assert led0.color_hex() == "#12AB34"
    assert led0.brightness == 50
    assert res.frames[-2] == "F" + "000000" * 8
    assert res.frames[-1] == "F" + "09561A" + "000000" * 7


def test_set_does_not_turn_led_on():
    res = run_source("leds 1;\nset 0 color #FF0000;\nset 0 brightness 80%;")
    assert res.leds[0].is_on is False
    assert all(frame == "F" + "000000" * 8 for frame in res.frames)


def test_repeat_zero_and_nested_loops():
    src = """
    leds 2;
    set all color #FF0000;
    repeat 0 {
        on 0;
        wait 1000ms;
    }
    repeat 2 {
        repeat 3 {
            on 1;
            wait 100ms;
            off 1;
            wait 50ms;
        }
    }
    """
    res = run_source(src)
    assert res.leds[0].is_on is False
    assert res.leds[1].is_on is False
    assert res.total_time_ms == 2 * 3 * (100 + 50)
    on_lines = [line for line in res.trace_lines if "LED 1 on" in line]
    assert len(on_lines) == 6


def test_time_accumulation_ms_and_seconds():
    src = """
    leds 8;
    wait 0ms;
    repeat 3 {
        on all;
        wait 250ms;
        off all;
        wait 1s;
    }
    """
    res = run_source(src)
    assert res.total_time_ms == 3 * (250 + 1000)


def test_all_target_applies_at_once():
    src = """
    leds 4;
    set all color #FF0000;
    set all brightness 50%;
    on all;
    wait 250ms;
    off all;
    """
    res = run_source(src)
    # 255 * 50% с округлением вверх = 128 (0x80)
    assert ("F" + "800000" * 4 + "000000" * 4) in res.frames
    assert res.frames[-1] == "F" + "000000" * 8


def test_more_than_8_leds_in_simulation_vs_device():
    src = "leds 10;\non 9;\nwait 10ms;"
    res = run_source(src)
    assert res.leds[9].is_on is True
    assert res.frames == []

    class DummyDevice:
        pass

    with pytest.raises(GlowError) as exc_info:
        run_source(src, device=DummyDevice())
    assert exc_info.value.category == "runtime"


def test_device_mode_real_sleep_and_error_handling():
    sent = []
    sleeps = []

    class FakeDevice:
        def __init__(self, fail_on=None):
            self.fail_on = fail_on

        def send_frame(self, frame: str) -> str:
            sent.append(frame)
            if self.fail_on and len(sent) == self.fail_on:
                raise DeviceError("устройство вернуло ERR")
            return "OK"

    src = "leds 2;\nset 0 color #00FF00;\non 0;\nwait 0ms;\nwait 250ms;\noff 0;"
    res = run_source(src, device=FakeDevice(), sleep_fn=sleeps.append)
    assert res.total_time_ms == 250
    assert sleeps == [0.25]
    assert len(sent) == 4
    assert sent[2] == "F00FF00" + "000000" * 7

    sent.clear()
    with pytest.raises(GlowError) as exc_info:
        run_source(src, device=FakeDevice(fail_on=3), sleep_fn=sleeps.append)
    assert exc_info.value.category == "runtime"
    assert (exc_info.value.line, exc_info.value.col) == (3, 1)
