import contextlib
import time

import network

from utils.config import get_config


def connect(timeout=10):
    cfg = get_config()["wifi"]
    ssid = cfg["ssid"]
    password = cfg["password"]

    wlan = network.WLAN(network.STA_IF)
    wlan.active(True)
    try:
        wlan.config(txpower=12)
    except Exception as e:
        print(f"Could not set txpower: {e}")
    if not wlan.isconnected():
        print("Connecting to Wi-Fi...")
        wlan.connect(ssid, password)
        for _ in range(timeout * 2):
            if wlan.isconnected():
                break
            time.sleep(0.5)
    if wlan.isconnected():
        print(f"Wi-Fi connected. Config: {wlan.ifconfig()}")
        return True
    else:
        print("Failed to connect to Wi-Fi.")
        return False


def disconnect():
    wlan = network.WLAN(network.STA_IF)
    if wlan.isconnected():
        wlan.disconnect()
    wlan.active(False)
    print("Wi-Fi disconnected")


@contextlib.contextmanager
def wifi_context():
    """A context manager for ensuring WiFi is connected and safely disconnected."""
    was_connected = network.WLAN(network.STA_IF).isconnected()
    connection_successful = was_connected

    if not was_connected:
        try:
            connection_successful = connect()
            yield connection_successful
        finally:
            if connection_successful:
                disconnect()
    else:
        yield True
