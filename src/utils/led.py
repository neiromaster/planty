import machine


class LEDManager:
    """Manages an active-low LED."""

    def __init__(self, pin):
        self.led = None
        if pin is None:
            return
        try:
            self.led = machine.Pin(pin, machine.Pin.OUT)
            self.led.on()
        except Exception:
            pass

    def __enter__(self):
        if self.led:
            self.led.off()  # Turn ON
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        if self.led:
            self.led.on()  # Turn OFF
