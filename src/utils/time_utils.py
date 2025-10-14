import machine


def get_current_date_str():
    """Returns the current RTC date as a YYYY-MM-DD string."""
    r = machine.RTC()
    year, month, day, _, _, _, _, _ = r.datetime()
    return f"{year}-{month}-{day}"
