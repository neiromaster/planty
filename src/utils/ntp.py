import ntptime
from machine import RTC


def sync_time():
    """
    Syncs the device's RTC with an NTP server.
    """
    print("Syncing time with NTP server...")
    try:
        # This might take a few seconds
        ntptime.settime()
        # Get the time from the RTC
        r = RTC()
        year, month, day, weekday, hour, minute, second, microsecond = r.datetime()
        print(f"Time synced: {year}-{month:02d}-{day:02d} {hour:02d}:{minute:02d}:{second:02d}")
        return True
    except Exception as e:
        print(f"Failed to sync time: {e}")
        return False
