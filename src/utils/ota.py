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


def get_latest_manifest():
    url = f"https://api.github.com/repos/{GITHUB_USER}/{GITHUB_REPO}/releases/latest"
    r = urequests.get(url, headers={"User-Agent": "micropython"})
    if r.status_code != 200:
        print(f"Request error: {r.status_code}")
        return None
    data = r.json()
    r.close()

    for asset in data.get("assets", []):
        if asset["name"] == "manifest.json":
            manifest_url = asset["browser_download_url"]
            r2 = urequests.get(manifest_url, headers={"User-Agent": "micropython"})
            if r2.status_code == 200:
                manifest = r2.json()
                r2.close()
                return manifest, data
            r2.close()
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
