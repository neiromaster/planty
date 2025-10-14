import time

from utils.config import get_config
from utils.led import LEDManager


def critical_error_blink(message=None):
    """Blinks the LED indefinitely to signal a critical, unrecoverable error."""
    if message:
        print(f"CRITICAL ERROR: {message}")
    print("System halted. Entering error blink loop.")

    led_manager = None
    try:
        cfg = get_config()
        led_cfg = cfg["pins"]["led"]
        led_manager = LEDManager(pin=led_cfg["pin"], active_high=led_cfg["active_high"])
    except (OSError, KeyError) as e:
        print(f"Could not load LED config for error blink, using defaults: {e}")
        led_manager = LEDManager(pin=8, active_high=False)

    while True:
        with led_manager:
            time.sleep(0.2)
        time.sleep(0.2)
