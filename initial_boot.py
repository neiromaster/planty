import os
import time

import machine
import network
import ubinascii
import uhashlib
import urequests

# --- User Configuration ---
WIFI_SSID = "YOUR_WIFI_SSID"
WIFI_PASSWORD = "YOUR_WIFI_PASSWORD"

GITHUB_USER = "neiromaster"
GITHUB_REPO = "planty"
# --- End of Configuration ---


def connect_wifi(ssid, password, timeout=15):
    """Connects to the specified Wi-Fi network."""
    wlan = network.WLAN(network.STA_IF)
    wlan.active(True)
    if not wlan.isconnected():
        print(f"Connecting to Wi-Fi: {ssid}...")
        wlan.connect(ssid, password)
        start_time = time.ticks_ms()
        while not wlan.isconnected():
            if time.ticks_diff(time.ticks_ms(), start_time) > timeout * 1000:
                print("Wi-Fi connection timed out.")
                return False
            time.sleep(1)
    print(f"Wi-Fi connected. Config: {wlan.ifconfig()}")
    return True


def download_and_install_libs():
    """Downloads libs.txt from the latest GitHub release and installs libraries using mip."""
    release_data = get_latest_release_data()
    if not release_data:
        print("Could not get release data to find libs.txt.")
        return False

    libs_url = None
    for asset in release_data.get("assets", []):
        if asset["name"] == "libs.txt":
            libs_url = asset["browser_download_url"]
            break

    if not libs_url:
        print("libs.txt not found in latest release assets.")
        # This might not be a fatal error if no libs are needed.
        # Depending on requirements, you could return True here.
        return True

    print(f"Downloading libs.txt from {libs_url}")
    try:
        r = urequests.get(libs_url)
        if r.status_code != 200:
            print(f"Error fetching libs.txt: {r.status_code}")
            r.close()
            return False

        libs_to_install = [line.strip() for line in r.text.split("\n") if line.strip()]
        r.close()

    except Exception as e:
        print(f"Could not download or parse libs.txt: {e}")
        return False

    try:
        import mip

    except ImportError:
        print("Error: mip is not available on this MicroPython build.")
        return False

    if not libs_to_install:
        print("No libraries to install from remote libs.txt.")
        return True

    print(f"Libraries to install: {libs_to_install}")

    for lib in libs_to_install:
        try:
            print(f"Installing {lib}...")
            mip.install(lib)
            print(f"{lib} installed successfully.")

        except Exception as e:
            print(f"FATAL: Error installing core library '{lib}': {e}")
            return False

    return True


# --- Standalone OTA Update Logic ---
TARGET_DIR = "/"
TMP_DIR = "/update"
LOCAL_VERSION_FILE = "version.txt"


def sha256_file(path):
    h = uhashlib.sha256()
    with open(path, "rb") as f:
        while True:
            chunk = f.read(512)
            if not chunk:
                break
            h.update(chunk)
    return ubinascii.hexlify(h.digest()).decode()


def ensure_dirs(path):
    parts = path.split("/")[:-1]
    cur = ""
    for p in parts:
        if not p:
            continue
        cur = cur + "/" + p
        try:
            os.mkdir(cur)
        except OSError as e:
            if e.args[0] != 17:  # EEXIST
                raise


_release_data_cache = None


def get_latest_release_data():
    """Fetches latest release data from GitHub, with in-memory caching and retries."""
    global _release_data_cache
    if _release_data_cache:
        return _release_data_cache

    url = f"https://api.github.com/repos/{GITHUB_USER}/{GITHUB_REPO}/releases/latest"
    print(f"Fetching latest release data from: {url}")

    retries = 3
    for i in range(retries):
        try:
            r = urequests.get(url, headers={"User-Agent": "micropython"})
            if r.status_code == 200:
                _release_data_cache = r.json()
                r.close()
                return _release_data_cache

            print(f"Request error: {r.status_code}")
            r.close()

        except Exception as e:
            print(f"Could not fetch release info (attempt {i + 1}/{retries}): {e}")

        if i < retries - 1:
            print("Retrying in 5 seconds...")
            time.sleep(5)

    return None


def get_latest_manifest():
    """Gets the manifest file from the latest release data."""
    release_data = get_latest_release_data()
    if not release_data:
        return None

    for asset in release_data.get("assets", []):
        if asset["name"] == "manifest.json":
            manifest_url = asset["browser_download_url"]
            try:
                r = urequests.get(manifest_url, headers={"User-Agent": "micropython"})
                if r.status_code == 200:
                    manifest = r.json()
                    r.close()

                    return manifest, release_data
                r.close()
            except Exception as e:
                print(f"Could not download manifest: {e}")

    print("Manifest.json not found in latest release.")
    return None


def download_file(url, path):
    ensure_dirs(path)
    print(f"Downloading {url} to {path}")
    r = urequests.get(url, headers={"User-Agent": "micropython"})
    if r.status_code == 200:
        with open(path, "wb") as f:
            f.write(r.content)
        r.close()
        return True
    else:
        print(f"Download error: {r.status_code}")
        r.close()
        return False


def update_from_release():
    print("Fetching latest release from GitHub...")
    result = get_latest_manifest()
    if not result:
        print("Manifest not found. Cannot proceed.")
        return False
    manifest, release_data = result

    remote_version = manifest.get("version", "0.0.0")
    print(f"Found version: {remote_version}")

    import ucontextlib

    with ucontextlib.suppress(OSError):
        os.mkdir(TMP_DIR)

    for fname, meta in manifest["files"].items():
        for asset in release_data.get("assets", []):
            if asset["name"] == fname:
                url = asset["browser_download_url"]
                tmp_path = TMP_DIR + "/" + fname
                if not download_file(url, tmp_path):
                    print(f"FATAL: Error downloading {fname}")
                    return False
                digest = sha256_file(tmp_path)
                if digest != meta["sha256"]:
                    print(f"FATAL: Hash mismatch for {fname}")
                    return False
                print(f"File verified: {fname}")

    print("All files downloaded and verified. Applying update...")
    for fname, _meta in manifest["files"].items():
        tmp_path = TMP_DIR + "/" + fname
        final_path = TARGET_DIR + _meta["path"]
        ensure_dirs(final_path)
        with ucontextlib.suppress(OSError):
            os.remove(final_path)
        os.rename(tmp_path, final_path)

    with ucontextlib.suppress(OSError):
        os.rmdir(TMP_DIR)

    with open(LOCAL_VERSION_FILE, "w") as f:
        f.write(remote_version)

    print(f"Update complete to version {remote_version}")

    # --- Cleanup ---
    print("Cleaning up bootstrap files...")
    try:
        os.remove("main.py")
        print("- main.py removed")
    except OSError:
        pass
    try:
        os.remove("libs.txt")
        print("- libs.txt removed")
    except OSError:
        pass

    return True


# --- Main Execution ---
print("--- Starting Initial Firmware Bootstrap ---")

if connect_wifi(WIFI_SSID, WIFI_PASSWORD):
    if download_and_install_libs():
        if update_from_release():
            print("Bootstrap successful! Rebooting into new firmware...")
            time.sleep(5)
            machine.reset()
        else:
            print("Firmware update failed. Please check logs.")
    else:
        print("Library installation failed. Cannot proceed.")
else:
    print("Wi-Fi connection failed. Cannot proceed.")

print("--- Bootstrap Finished with Errors ---")
