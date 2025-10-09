import contextlib
import os
import time

import machine
import ubinascii
import uhashlib
import urequests

GITHUB_USER = "yourname"
GITHUB_REPO = "yourrepo"

TARGET_DIR = "/"
TMP_DIR = "/update"
LOCAL_VERSION_FILE = "version.txt"


def get_local_version():
    try:
        with open(LOCAL_VERSION_FILE) as f:
            return f.read().strip()
    except OSError:
        return "0.0.0"


def save_local_version(version):
    with open(LOCAL_VERSION_FILE, "w") as f:
        f.write(version)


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
        with contextlib.suppress(OSError):
            os.mkdir(cur)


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
    r = urequests.get(url, headers={"User-Agent": "micropython"})
    if r.status_code == 200:
        with open(path, "w") as f:
            f.write(r.text)
        r.close()
        return True
    else:
        print(f"Download error: {r.status_code}")
        r.close()
        return False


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


def update_from_release():
    local_version = get_local_version()
    print(f"Local version: {local_version}")

    result = get_latest_manifest()
    if not result:
        print("Manifest not found")
        return False
    manifest, release_data = result

    remote_version = manifest.get("version", "0.0.0")
    print(f"GitHub version: {remote_version}")

    if remote_version == local_version:
        print("Already up to date")
        return False

    print("Checking for library updates...")
    if not download_and_install_libs():
        print("Library installation failed. Aborting update.")
        return False

    with contextlib.suppress(OSError):
        os.mkdir(TMP_DIR)

    for fname, meta in manifest["files"].items():
        for asset in release_data.get("assets", []):
            if asset["name"] == fname:
                url = asset["browser_download_url"]
                tmp_path = TMP_DIR + "/" + fname
                ensure_dirs(tmp_path)
                if not download_file(url, tmp_path):
                    print(f"Error downloading {fname}")
                    return False
                digest = sha256_file(tmp_path)
                if digest != meta["sha256"]:
                    print(f"Hash mismatch for {fname}")
                    return False
                print(f"File verified: {fname}")

    for fname, _meta in manifest["files"].items():
        tmp_path = TMP_DIR + "/" + fname
        final_path = TARGET_DIR + _meta["path"]
        ensure_dirs(final_path)
        with contextlib.suppress(OSError):
            os.remove(final_path)
        os.rename(tmp_path, final_path)

    with contextlib.suppress(OSError):
        os.rmdir(TMP_DIR)

    save_local_version(remote_version)
    print(f"Update complete to version {remote_version}")
    return True


def check_and_update():
    """Checks for updates and reboots the device if an update is installed."""
    if update_from_release():
        print("Update successful! Rebooting...")
        time.sleep(2)
        machine.reset()
    else:
        print("No update required.")
