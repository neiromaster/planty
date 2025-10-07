import machine

_rtc = machine.RTC()


def get_reset_state():
    """
    Retrieves the reset count and last tick from RTC memory.
    Returns a (reset_count, last_tick) tuple, or None if memory is empty or corrupt.
    """
    rtc_mem = _rtc.memory()
    if not rtc_mem:
        return None

    try:
        parts = rtc_mem.decode().split(",")
        if len(parts) == 2:
            return int(parts[0]), int(parts[1])
    except (ValueError, IndexError):
        pass

    return None


def set_reset_state(count, tick):
    """
    Stores the reset count and last tick in RTC memory.
    """
    _rtc.memory(f"{count},{tick}".encode())


def clear_reset_state():
    """
    Clears the RTC memory used for reset tracking.
    """
    _rtc.memory(b"")
