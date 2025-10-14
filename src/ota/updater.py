import machine
from micropython import const

from ota.ota import OTAUpdater
from utils import wifi
from utils.config import get_config
from utils.nvs import NVS

_BOOT_COUNT_TO_FORCE_OTA_ON_REBOOT = const(2)


def run_update_flow():
    """Connects to WiFi and runs the full OTA update process."""
    print("Starting update flow...")
    with wifi.wifi_context() as connected:
        if not connected:
            print("Update flow failed: Could not connect to WiFi.")
            return

        try:
            cfg = get_config()
            ota_cfg = cfg["ota"]
            led_cfg = cfg["pins"]["led"]

            updater = OTAUpdater(
                github_user=ota_cfg["user"],
                github_repo=ota_cfg["repo"],
                led_pin=led_cfg["pin"],
                led_active_high=led_cfg["active_high"],
            )

            print("Checking for updates...")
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
            nvs = NVS("planty")
            # Set reset counter to 2. On next boot, it will be incremented to 3,
            # triggering the update flow again. This creates a retry loop.
            nvs.set_i32("rst_count", _BOOT_COUNT_TO_FORCE_OTA_ON_REBOOT)
            nvs.commit()
            machine.reset()
