from micropython import const

from utils import ntp, state, wifi
from utils.led import led_context
from utils.nvs import NVS
from utils.time_utils import get_current_date_str

_NVS_LAST_SYNC_DATE_KEY = const("last_sync")


def handle_time_sync():
    """Handles NTP time synchronization on cold boot or when the day changes."""
    nvs = NVS("planty")
    should_sync = False

    if not state.is_deepsleep_wakeup:
        print("Cold boot detected. Triggering NTP sync.")
        should_sync = True
    else:
        print("Woke from deep sleep. Checking if day has changed.")
        last_sync_date = nvs.get_str(_NVS_LAST_SYNC_DATE_KEY)
        current_date = get_current_date_str()
        if last_sync_date != current_date:
            print(f"Day changed from {last_sync_date} to {current_date}. Triggering NTP sync.")
            should_sync = True
        else:
            print(f"Day has not changed ({current_date}). Skipping NTP sync.")

    if should_sync:
        with wifi.wifi_context() as connected:
            if connected:
                with led_context():
                    synced = ntp.sync_time()

                if synced:
                    new_date = get_current_date_str()
                    nvs.set_str(_NVS_LAST_SYNC_DATE_KEY, new_date)
                    nvs.commit()
                    print(f"Saved new sync date to NVS: {new_date}")
            else:
                print("Could not connect to WiFi for NTP sync.")
