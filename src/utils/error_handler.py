import time

from utils.led import led_context


def critical_error_blink(message=None):
    """Blinks the LED indefinitely to signal a critical, unrecoverable error."""
    if message:
        print(f"CRITICAL ERROR: {message}")
    print("System halted. Entering error blink loop.")

    while True:
        with led_context():
            time.sleep(0.2)
        time.sleep(0.2)
