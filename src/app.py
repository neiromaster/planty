import time

import machine
from micropython import const

from ota import updater
from utils import reset_manager, state
from utils.boot_manager import initialize_boot_state
from utils.config import get_config

_OTA_TRIGGER_BOOT_COUNT = const(3)


def run():
    initialize_boot_state()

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

    DEFAULT_DEEP_SLEEP_MS = 10000

    try:
        cfg = get_config()
        sleep_ms = cfg.get("deep_sleep_ms", DEFAULT_DEEP_SLEEP_MS)
    except (OSError, ValueError) as e:
        print(f"Error: Could not load or parse config.json: {e}")
        print("Please ensure config.json exists and is valid.")
        print(f"Defaulting to {DEFAULT_DEEP_SLEEP_MS}ms deep sleep.")
        sleep_ms = DEFAULT_DEEP_SLEEP_MS

    print(f"Main: Going to sleep for {sleep_ms}ms...")
    time.sleep(1)
    machine.deepsleep(sleep_ms)
