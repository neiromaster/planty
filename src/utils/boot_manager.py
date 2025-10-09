import time

import machine

from utils import rtc_memory, state


def _initialize_boot_state():
    """Determines the device's reset cause and updates the shared state."""
    RESET_CAUSES = {
        machine.PWRON_RESET: "Power-on",
        machine.HARD_RESET: "Hard reset",
        machine.WDT_RESET: "Watchdog timer",
        machine.DEEPSLEEP_RESET: "Deep sleep",
        machine.SOFT_RESET: "Soft reset",
    }
    cause = machine.reset_cause()
    print(f"Wake-up reason: {RESET_CAUSES.get(cause, 'Unknown')} ({cause})")
    state.is_deepsleep_wakeup = cause == machine.DEEPSLEEP_RESET


def _handle_reset_counting():
    """
    Manages reset counting using RTC memory.
    Returns a tuple: (is_first_boot, is_triple_reset)
    """
    RESET_INTERVAL_MS = 3000

    reset_state = rtc_memory.get_reset_state()
    is_first_boot = reset_state is None

    reset_count = 0
    last_tick = 0
    if not is_first_boot:
        reset_count, last_tick = reset_state

    current_tick = time.ticks_ms()

    if time.ticks_diff(current_tick, last_tick) > RESET_INTERVAL_MS:
        reset_count = 1
    else:
        reset_count += 1

    print(f"Reset count: {reset_count}")
    is_triple_reset = reset_count >= 3

    if not is_triple_reset:
        rtc_memory.set_reset_state(reset_count, current_tick)
    else:
        rtc_memory.clear_reset_state()

    return is_first_boot, is_triple_reset


def handle_boot():
    """Manages the boot sequence, handling first boot, triple-reset, and deep sleep wake-ups."""
    _initialize_boot_state()

    if state.is_deepsleep_wakeup:
        print("Waking from deep sleep. Proceeding to main task...")
        return

    print("Power-on or reset detected. Checking for updates or first boot.")
    is_first_boot, is_triple_reset = _handle_reset_counting()

    # Connect to WiFi on the very first boot or on a triple reset
    if is_first_boot or is_triple_reset:
        if is_triple_reset:
            print("Triple reset detected!")
        else:
            print("First boot detected.")

        from utils import wifi

        if wifi.connect():
            from utils import ntp

            ntp.sync_time()

            if is_triple_reset:
                print("Triple reset detected! Checking for updates...")
                try:
                    from utils.config import get_config
                    from utils.ota import OTAUpdater

                    cfg = get_config()
                    ota_cfg = cfg.get("ota", {})
                    pins_cfg = cfg.get("pins", {})

                    updater = OTAUpdater(
                        github_user=ota_cfg.get("user", "neiromaster"),
                        github_repo=ota_cfg.get("repo", "planty"),
                        led_pin=pins_cfg.get("led", 8),
                    )

                    if updater.check_for_update():
                        print("New update found, installing...")
                        if updater.download_and_install_update():
                            print("Update successful! Rebooting...")
                            machine.reset()
                        else:
                            print("Update failed. Continuing with current version.")
                    else:
                        print("No new updates available.")
                except Exception as e:
                    print(f"OTA process failed: {e}")

            print("Disconnecting WiFi...")
            wifi.disconnect()
        else:
            print("Failed to connect to WiFi.")
