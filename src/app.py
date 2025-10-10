import time

import machine

from ota import updater
from utils import reset_manager, state
from utils.boot_manager import initialize_boot_state
from utils.config import get_config


def run():
    initialize_boot_state()

    if not state.is_deepsleep_wakeup:
        boot_count = reset_manager.handle_reset_count()
        if boot_count >= 3:
            print(f"Detected {boot_count} consecutive reboots. Triggering OTA update...")
            updater.run_update_flow()

    print("Continuing to main application logic...")

    if state.is_deepsleep_wakeup:
        print("Main: Woke up from deep sleep. Running main logic...")
        time.sleep(2)
        print("Main: Logic finished.")
    else:
        print("Main: Full boot cycle finished. Will now proceed to first deep sleep.")

    try:
        cfg = get_config()
        sleep_ms = cfg.get("deep_sleep_ms", 5000)
        print(f"Main: Going to sleep for {sleep_ms}ms...")
        time.sleep(1)
        machine.deepsleep(sleep_ms)
    except Exception as e:
        print(f"Error getting config or going to sleep: {e}")
        print("Defaulting to 10-second deep sleep.")
        machine.deepsleep(10000)
