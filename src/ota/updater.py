import machine
from micropython import const

from ota.ota import OTAUpdater
from utils import ntp, wifi
from utils.config import get_config
from utils.nvs import NVS

_BOOT_COUNT_TO_FORCE_OTA_ON_REBOOT = const(2)


def run_update_flow():
    """Connects to WiFi and runs the full OTA update process."""
    print("Starting update flow...")
    if not wifi.connect():
        print("Update flow failed: Could not connect to WiFi.")
        return

    ntp.sync_time()

    try:
        cfg = get_config()
        ota_cfg = cfg.get("ota", {})
        pins_cfg = cfg.get("pins", {})

        updater = OTAUpdater(
            github_user=ota_cfg.get("user", "neiromaster"),
            github_repo=ota_cfg.get("repo", "planty"),
            led_pin=pins_cfg.get("led", 8),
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
    finally:
        print("Disconnecting WiFi...")
        wifi.disconnect()
