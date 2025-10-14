import time

import machine

from utils.config import get_config
from utils.led import LEDManager
from utils.nvs import NVS


def handle_reset_count():
    """
    Manages and returns the consecutive reset count using NVS.
    This function SHOULD ONLY be called on non-deepsleep boots.

    It increments a counter, saves it, performs a 3-second light sleep,
    and after waking, resets the counter to 0. It returns the count that
    was reached before the reset.

    Returns:
        int: The number of consecutive resets detected, or 0 on error.
    """
    try:
        nvs = NVS("planty")
        count = nvs.get_i32("rst_count")
        count += 1
        print(f"Reset counter is now: {count}")

        nvs.set_i32("rst_count", count)
        nvs.commit()

        print("Entering light sleep for 3 seconds to test stability...")
        try:
            cfg = get_config()
            led_cfg = cfg["pins"]["led"]
            with LEDManager(pin=led_cfg["pin"], active_high=led_cfg["active_high"]):
                time.sleep(0.5)
                machine.lightsleep(3000)
        except (OSError, ValueError, KeyError) as e:
            print(f"Could not load LED config for reset manager: {e}")
            time.sleep(0.5)
            machine.lightsleep(3000)

        print("Woke from light sleep. Resetting counter for next boot.")
        nvs.set_i32("rst_count", 0)
        nvs.commit()

        return count

    except Exception as e:
        print(f"Error in reset_manager: {e}")
        return 0
