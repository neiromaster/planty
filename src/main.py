import time

import machine

from utils import state
from utils.config import get_config

if state.is_deepsleep_wakeup:
    print("Main: Woke up from deep sleep. Running main logic...")

    time.sleep(2)
    print("Main: Logic finished.")

else:
    print("Main: Full boot (power-on or reset). Nothing to do.")

cfg = get_config()
print(f"Main: Going to sleep for {cfg.get('deep_sleep_ms', 5000)}ms...")
time.sleep(1)
machine.deepsleep(cfg.get("deep_sleep_ms", 5000))
