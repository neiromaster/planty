import contextlib

from machine import Pin, Signal

from utils.config import get_config


@contextlib.contextmanager
def led_context(pin=None, active_high=None):
    """A context manager for controlling an LED, with smart config loading."""
    _pin = pin
    _active_high = active_high

    if _pin is None:
        try:
            cfg = get_config()
            led_cfg = cfg["pins"]["led"]
            _pin = led_cfg["pin"]
            _active_high = led_cfg["active_high"]
        except (OSError, KeyError) as e:
            print(f"Could not load LED config, using fallback defaults: {e}")
            _pin = 8
            _active_high = True

    if _active_high is None:
        _active_high = True

    try:
        led_signal = Signal(Pin(_pin, Pin.OUT), invert=not _active_high)
        led_signal.off()
    except Exception as e:
        print(f"led_context: Could not initialize LED on pin {_pin}: {e}")
        yield
        return

    try:
        led_signal.on()
        yield
    finally:
        if led_signal:
            led_signal.off()
