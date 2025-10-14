import time

import machine
from micropython import const

from ota import updater
from utils import reset_manager, state
from utils.boot_manager import initialize_boot_state
from utils.config import get_config
from utils.led import LEDManager

_OTA_TRIGGER_BOOT_COUNT = const(3)


def _critical_error_blink(led_manager):
    """Blinks the LED indefinitely to signal a critical error."""
    print("CRITICAL: Configuration invalid (missing device_name or wifi.ssid). Entering error blink loop.")
    while True:
        with led_manager:
            time.sleep(0.2)
        time.sleep(0.2)


def run():
    initialize_boot_state()

    cfg = get_config()

    led_cfg = cfg["pins"]["led"]
    led_manager = LEDManager(pin=led_cfg["pin"], active_high=led_cfg["active_high"])

    if not cfg.get("device_name") or not cfg.get("wifi", {}).get("ssid"):
        _critical_error_blink(led_manager)

    if not state.is_deepsleep_wakeup:
        boot_count = reset_manager.handle_reset_count()
        if boot_count >= _OTA_TRIGGER_BOOT_COUNT:
            print(f"Detected {boot_count} consecutive reboots. Triggering OTA update...")
            updater.run_update_flow()

    print("Continuing to main application logic...")

    if state.is_deepsleep_wakeup:
        print("Main: Woke up from deep sleep. Running main logic...")
        time.sleep(2)
        print("Main: Logic finished.")
    else:
        print("Main: Full boot cycle finished. Will now proceed to first deep sleep.")

    sleep_ms = cfg["deep_sleep_ms"]

    print(f"Main: Going to sleep for {sleep_ms}ms...")
    time.sleep(1)
    machine.deepsleep(sleep_ms)
