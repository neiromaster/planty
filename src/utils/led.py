import machine
from machine import Signal


class LEDManager:
    """Manages an LED, abstracting away active-high/low logic."""

    def __init__(self, pin, active_high=False):
        self.led = None
        if pin is None:
            print("LEDManager: No pin specified.")
            return
        try:
            self.led = Signal(machine.Pin(pin, machine.Pin.OUT), invert=not active_high)
            self.led.off()
        except Exception as e:
            print(f"LEDManager: Could not initialize LED on pin {pin}: {e}")

    def __enter__(self):
        if self.led:
            self.led.on()
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        if self.led:
            self.led.off()
