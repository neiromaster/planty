import binascii
import gc
import hashlib
import os
import time

import machine
import network
import urequests as requests

# Set CPU frequency
print("[SYS] Setting CPU frequency to 80MHz")
machine.freq(80000000)


# Memory monitoring
def log_memory(label=""):
    free = gc.mem_free()
    alloc = gc.mem_alloc()
    print(f"[MEM] {label} | Free: {free}, Allocated: {alloc}")
    if free < 20000:  # Less than 20KB free
        print("[MEM] Low memory detected, running garbage collection...")
        gc.collect()
        free = gc.mem_free()
        alloc = gc.mem_alloc()
        print(f"[MEM] After GC | Free: {free}, Allocated: {alloc}")


# WiFi connection
def ensure_wifi_connected(ssid, password, max_retries=5):
    log_memory("Pre-WiFi")
    wlan = network.WLAN(network.STA_IF)
    if not wlan.isconnected():
        print(f"[WIFI] Connecting to: {ssid}...")
        wlan.active(True)
        try:
            wlan.config(txpower=12)
        except Exception as e:
            print(f"[WIFI] Could not set txpower: {e}")

        for attempt in range(max_retries):
            try:
                wlan.connect(ssid, password)
                for _ in range(20):
                    if wlan.isconnected():
                        print("[WIFI] Connection successful!")
                        print(f"[WIFI] IP: {wlan.ifconfig()[0]}")
                        log_memory("Post-WiFi")
                        return True
                    time.sleep(0.5)
                print(f"[WIFI] Connection timeout (attempt {attempt + 1}/{max_retries})")
            except Exception as e:
                print(f"[WIFI] Connection error: {e}")

            if attempt < max_retries - 1:
                wait_time = 2**attempt
                print(f"[WIFI] Retrying in {wait_time} seconds...")
                time.sleep(wait_time)

        print("[WIFI] FATAL: Failed to connect after all retries.")
        return False
    print("[WIFI] Already connected.")
    log_memory("Post-WiFi")
    return True


class SafeRequestManager:
    def __init__(self, url, max_retries=3, timeout=10):
        self.url = url
        self.max_retries = max_retries
        self.timeout = timeout
        self.response = None

    def __enter__(self):
        for attempt in range(self.max_retries):
            try:
                log_memory(f"Pre-Request {self.url[:50]}...")
                print(f"[REQ] Attempt {attempt + 1}/{self.max_retries} - GET {self.url}")
                self.response = requests.get(
                    self.url, headers={"User-Agent": "micropython-planty"}, timeout=self.timeout
                )
                if self.response.status_code == 200:
                    print(f"[REQ] Success (Status: 200, Length: {len(self.response.content)} bytes)")
                    return self.response
                print(f"[REQ] HTTP Error: {self.response.status_code}")
                self.response.close()
                self.response = None
            except Exception as e:
                print(f"[REQ] Network error: {e}")
                if self.response:
                    self.response.close()
                self.response = None
                if hasattr(e, "errno") and e.errno == 12:  # ENOMEM
                    print("[MEM] Out of memory during request, running GC...")
                    gc.collect()
            if attempt < self.max_retries - 1:
                wait_time = 2**attempt
                print(f"[REQ] Retrying in {wait_time} seconds...")
                time.sleep(wait_time)
        print(f"[REQ] FATAL: Request failed after {self.max_retries} attempts for {self.url}.")
        return None

    def __exit__(self, exc_type, exc_value, traceback):
        if self.response:
            self.response.close()
        log_memory(f"Post-Request {self.url[:50]}...")
        gc.collect()


class LEDManager:
    def __init__(self, pin):
        self.led = None
        try:
            self.led = machine.Pin(pin, machine.Pin.OUT)
        except Exception as e:
            print(f"Could not initialize LED on pin {pin}: {e}")

    def __enter__(self):
        if self.led:
            self.led.off()  # Set pin LOW to turn ON (active-low)
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        if self.led:
            self.led.on()  # Set pin HIGH to turn OFF (active-low)


def set_dns(dns_ip="8.8.8.8"):
    """Sets a specific DNS server for the STA interface."""
    try:
        wlan = network.WLAN(network.STA_IF)
        if wlan.isconnected():
            current_config = wlan.ifconfig()
            print(f"[NET] Current network config: {current_config}")
            print(f"[NET] Attempting to set DNS server to {dns_ip}")
            # (ip, subnet, gateway, dns)
            new_config = (current_config[0], current_config[1], current_config[2], dns_ip)
            wlan.ifconfig(new_config)
            time.sleep(1)

            new_dns = wlan.ifconfig()[3]
            if new_dns == dns_ip:
                print(f"[NET] DNS Server successfully set to {new_dns}")
                return True
            else:
                print(f"[NET] WARN: Failed to set DNS. Current DNS is {new_dns}. This might cause issues.")
                return False
        else:
            print("[NET] Cannot set DNS, not connected to WiFi.")
            return False
    except Exception as e:
        print(f"[NET] FATAL: Error setting DNS server: {e}")
        return False


# --- User Configuration ---
WIFI_SSID = "YOUR_WIFI_SSID"
WIFI_PASSWORD = "YOUR_WIFI_PASSWORD"

GITHUB_USER = "neiromaster"
GITHUB_REPO = "planty"
# --- End of Configuration ---


TARGET_DIR = "/"
TMP_DIR = "/update"
LOCAL_VERSION_FILE = "version.txt"
_release_assets_cache = None


def download_and_install_libs():
    """Downloads libs.txt from the latest GitHub release and installs libraries using mip."""
    print("\n--- Starting Library Installation ---")
    log_memory("Pre-Libs")

    asset_map = get_latest_release_assets()
    if not asset_map:
        print("[LIBS] Could not get release assets to find libs.txt.")
        return False

    libs_url = asset_map.get("libs.txt")
    if not libs_url:
        print("[LIBS] libs.txt not found in latest release. Assuming no libs to install.")
        return True

    print(f"[LIBS] Found libs.txt at: {libs_url}")
    libs_to_install = []
    with LEDManager(8), SafeRequestManager(libs_url) as response:
        if not response:
            print("[LIBS] Error fetching libs.txt")
            return False
        libs_to_install = [line.strip() for line in response.text.split("\n") if line.strip()]
        print("[LIBS] libs.txt downloaded and parsed.")

    try:
        import mip
    except ImportError:
        print("[LIBS] FATAL: mip is not available on this MicroPython build.")
        return False

    if not libs_to_install:
        print("[LIBS] No libraries to install from remote libs.txt.")
        return True

    print(f"[LIBS] Libraries to install: {libs_to_install}")
    for lib in libs_to_install:
        try:
            log_memory(f"Pre-install {lib}")
            print(f"[MIP] Installing {lib}...")
            mip.install(lib)
            print(f"[MIP] {lib} installed successfully.")
            log_memory(f"Post-install {lib}")
            gc.collect()
        except Exception as e:
            print(f"[MIP] FATAL: Error installing core library '{lib}': {e}")
            return False

    print("--- Library Installation Successful ---")
    return True


# --- Standalone OTA Update Logic ---


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            chunk = f.read(512)
            if not chunk:
                break
            h.update(chunk)
    return binascii.hexlify(h.digest()).decode()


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


def get_latest_release_assets():
    """Fetches a simplified list of assets from the latest GitHub release."""
    global _release_assets_cache
    if _release_assets_cache:
        return _release_assets_cache

    url = f"https://api.github.com/repos/{GITHUB_USER}/{GITHUB_REPO}/releases/latest"
    with LEDManager(8), SafeRequestManager(url) as response:
        if response:
            full_release_data = response.json()
            assets = full_release_data.get("assets", [])
            _release_assets_cache = {asset["name"]: asset["browser_download_url"] for asset in assets}
            print("[GH] Successfully fetched release assets.")
            return _release_assets_cache
    print("[GH] Request to fetch release assets failed.")
    return None


def get_latest_manifest():
    """Gets the manifest file from the latest release assets."""
    print("[OTA] Looking for release manifest...")
    asset_map = get_latest_release_assets()
    if not asset_map:
        print("[OTA] Cannot get release assets, manifest search failed.")
        return None

    manifest_url = asset_map.get("manifest.json")
    if manifest_url:
        with LEDManager(8), SafeRequestManager(manifest_url) as response:
            if response:
                manifest = response.json()
                print("[OTA] Manifest downloaded and parsed.")
                return manifest

    print("[OTA] manifest.json not found or failed to download.")
    return None


def download_file(url, path):
    """Downloads a file using a memory-efficient streaming method."""
    ensure_dirs(path)
    print(f"[OTA] Downloading file to {path}")
    max_retries = 3
    timeout = 10

    with LEDManager(8):  # Keep the LED on during the whole process
        for attempt in range(max_retries):
            response = None
            try:
                log_memory(f"Pre-Download-Chunk {url[:50]}...")
                print(f"[REQ] Attempt {attempt + 1}/{max_retries} - GET {url}")
                response = requests.request(
                    "GET",
                    url,
                    headers={"User-Agent": "micropython-planty"},
                    timeout=timeout,
                    stream=True,
                )
                if response.status_code == 200:
                    print("[REQ] Success (Status: 200). Streaming content...")
                    with open(path, "wb") as f:
                        while True:
                            chunk = response.raw.read(512)
                            if not chunk:
                                break
                            f.write(chunk)
                    log_memory(f"Post-Download-Chunk {url[:50]}...")
                    return True  # Success
                else:
                    print(f"[REQ] HTTP Error: {response.status_code}")

            except Exception as e:
                print(f"[REQ] Network error: {e}")
                if hasattr(e, "errno") and e.errno == 12:  # ENOMEM
                    print("[MEM] Out of memory during request, running GC...")
                    gc.collect()
            finally:
                if response:
                    response.close()

            if attempt < max_retries - 1:
                wait_time = 2**attempt
                print(f"[REQ] Retrying in {wait_time} seconds...")
                time.sleep(wait_time)

    print(f"[OTA] FATAL: Download error for {url} after {max_retries} attempts.")
    return False


def update_from_release():
    gc.collect()
    print("\n--- Starting Firmware Update ---")
    log_memory("Pre-Update")

    manifest = get_latest_manifest()
    asset_map = get_latest_release_assets()

    if not manifest or not asset_map:
        print("[OTA] Manifest not found. Cannot proceed with update.")
        return False

    remote_version = manifest.get("version", "0.0.0")
    print(f"[OTA] Found remote version: {remote_version}")

    print("[OTA] Creating temporary update directory...")
    with contextlib.suppress(OSError):
        os.mkdir(TMP_DIR)

    print("[OTA] Downloading and verifying release files...")
    for fname, meta in manifest["files"].items():
        url = asset_map.get(fname)
        if not url:
            print(f"[OTA] WARNING: Asset {fname} not found in release. Skipping.")
            continue

        tmp_path = TMP_DIR + "/" + fname
        if not download_file(url, tmp_path):
            print(f"[OTA] FATAL: Error downloading {fname}")
            return False

        digest = sha256_file(tmp_path)
        if digest != meta["sha256"]:
            print(f"FATAL: Hash mismatch for {fname}. Expected {meta['sha256']}, got {digest}")
            return False
        print(f"[OTA] File verified: {fname}")
        gc.collect()

    print("[OTA] All files downloaded and verified. Applying update...")
    for fname, meta in manifest["files"].items():
        tmp_path = TMP_DIR + "/" + fname
        final_path = TARGET_DIR + meta["path"]
        print(f"[OTA] Installing {tmp_path} -> {final_path}")
        ensure_dirs(final_path)
        with contextlib.suppress(OSError):
            os.remove(final_path)
        os.rename(tmp_path, final_path)
        gc.collect()

    print("[OTA] Cleaning up temporary directory...")
    with contextlib.suppress(OSError):
        os.rmdir(TMP_DIR)

    print(f"[OTA] Writing new version to {LOCAL_VERSION_FILE}")
    with open(LOCAL_VERSION_FILE, "w") as f:
        f.write(remote_version)

    print(f"--- Firmware Update Successful (Version: {remote_version}) ---")

    # --- Final Cleanup ---
    print("[BOOT] Cleaning up bootstrap files...")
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
log_memory("Initial State")
print("\n--- Starting Initial Firmware Bootstrap ---")

if ensure_wifi_connected(WIFI_SSID, WIFI_PASSWORD):
    set_dns("8.8.8.8")

    log_memory("After WiFi")
    if download_and_install_libs():
        log_memory("After Libs")

        import contextlib

        if update_from_release():
            print("\nBootstrap successful! Rebooting into new firmware in 5 seconds...")
            time.sleep(5)
            machine.reset()
        else:
            print("\n[FATAL] Firmware update failed. Please check logs.")
    else:
        print("\n[FATAL] Library installation failed. Cannot proceed.")
else:
    print("\n[FATAL] Wi-Fi connection failed. Cannot proceed.")

print("\n--- Bootstrap Finished with Errors ---")
