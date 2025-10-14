import binascii
import contextlib
import gc
import hashlib
import os
import time

import mip
import urequests as requests

from utils.led import LEDManager


class _SafeRequestContextManager:
    """A context manager for safe, retrying HTTP requests."""

    def __init__(self, url, max_retries=3, timeout=10):
        self.url = url
        self.max_retries = max_retries
        self.timeout = timeout
        self.response = None

    def __enter__(self):
        for attempt in range(self.max_retries):
            try:
                self.response = requests.get(
                    self.url, headers={"User-Agent": "micropython-planty"}, timeout=self.timeout
                )
                if self.response.status_code == 200:
                    return self.response
                self.response.close()
                self.response = None
            except Exception as e:
                if self.response:
                    self.response.close()
                self.response = None
                if hasattr(e, "errno") and e.errno == 12:  # ENOMEM
                    gc.collect()

            if attempt < self.max_retries - 1:
                time.sleep(2**attempt)

        return None

    def __exit__(self, exc_type, exc_value, traceback):
        if self.response:
            self.response.close()
        gc.collect()


class OTAUpdater:
    """A class to handle OTA updates with a more efficient asset cache."""

    def __init__(self, github_user, github_repo, led_pin=None, led_active_high=False):
        self.github_user = github_user
        self.github_repo = github_repo
        self.tmp_dir = "/update"
        self.target_dir = "/"
        self.version_file = "version.txt"
        self._release_assets_cache = None
        self.led_pin = led_pin
        self.led_active_high = led_active_high

    def _safe_request(self, url, **kwargs):
        """Returns a context manager for safe, retrying HTTP requests."""
        return _SafeRequestContextManager(url, **kwargs)

    def _get_latest_release_assets(self):
        """Fetches release assets and caches them as a name:url dictionary."""
        if self._release_assets_cache:
            return self._release_assets_cache

        url = f"https://api.github.com/repos/{self.github_user}/{self.github_repo}/releases/latest"
        with self._safe_request(url) as response:
            if response:
                full_release_data = response.json()
                assets = full_release_data.get("assets", [])
                self._release_assets_cache = {asset["name"]: asset["browser_download_url"] for asset in assets}
                return self._release_assets_cache
        return None

    def _get_latest_manifest(self):
        """Gets the manifest file content using the asset dictionary."""
        asset_map = self._get_latest_release_assets()
        if not asset_map:
            return None

        manifest_url = asset_map.get("manifest.json")
        if not manifest_url:
            return None

        with self._safe_request(manifest_url) as response:
            if response:
                return response.json()
        return None

    def update_libs(self):
        """Downloads and installs libraries from libs.txt in the latest release."""
        print("Checking for library updates from libs.txt...")
        asset_map = self._get_latest_release_assets()
        if not asset_map:
            print("Could not get release assets to find libs.txt.")
            return False

        libs_url = asset_map.get("libs.txt")
        if not libs_url:
            print("libs.txt not found in latest release. Skipping library update.")
            return True

        libs_to_install = []
        with self._safe_request(libs_url) as response:
            if not response:
                print("Error fetching libs.txt")
                return False
            libs_to_install = [line.strip() for line in response.text.split("\n") if line.strip()]

        if not libs_to_install:
            print("No libraries to install from remote libs.txt.")
            return True

        print(f"Libraries to install/update: {libs_to_install}")
        for lib in libs_to_install:
            try:
                print(f"Installing {lib}...")
                mip.install(lib)
                print(f"{lib} installed successfully.")
                gc.collect()
            except Exception as e:
                print(f"Error installing library '{lib}': {e}")
                return False
        return True

    def _download_file(self, url, path):
        self._ensure_dirs(path)
        max_retries = 3
        timeout = 10

        for attempt in range(max_retries):
            response = None
            try:
                response = requests.request(
                    "GET",
                    url,
                    headers={"User-Agent": "micropython-planty"},
                    timeout=timeout,
                    stream=True,
                )
                if response.status_code == 200:
                    with open(path, "wb") as f:
                        while True:
                            chunk = response.raw.read(512)
                            if not chunk:
                                break
                            f.write(chunk)
                    return True

            except Exception as e:
                if hasattr(e, "errno") and e.errno == 12:  # ENOMEM
                    gc.collect()
            finally:
                if response:
                    response.close()

            if attempt < max_retries - 1:
                time.sleep(2**attempt)

        return False

    @staticmethod
    def _sha256_file(path):
        h = hashlib.sha256()
        with open(path, "rb") as f:
            while True:
                chunk = f.read(512)
                if not chunk:
                    break
                h.update(chunk)
        return binascii.hexlify(h.digest()).decode()

    @staticmethod
    def _ensure_dirs(path):
        parts = path.split("/")[:-1]
        cur = ""
        for p in parts:
            if not p:
                continue
            cur = cur + "/" + p
            with contextlib.suppress(OSError):
                os.mkdir(cur)

    def get_local_version(self):
        try:
            with open(self.version_file) as f:
                return f.read().strip()
        except OSError:
            return "0.0.0"

    def check_for_update(self):
        """Checks if a new version is available."""
        local_version = self.get_local_version()
        manifest = self._get_latest_manifest()
        if not manifest:
            return False
        remote_version = manifest.get("version", "0.0.0")
        return remote_version != local_version

    def _file_matches_remote(self, meta):
        """Check if the local file already matches the remote checksum."""
        final_path = self.target_dir + meta["path"]
        try:
            local_digest = self._sha256_file(final_path)
            remote_digest = meta["sha256"]
            if local_digest == remote_digest:
                print(f"File {final_path} already matches remote version, skipping download.")
                return True
        except OSError:
            return False
        return False

    def download_and_install_update(self):
        """Downloads and installs the update. Returns True on success, False on failure."""
        gc.collect()

        if not self.update_libs():
            print("Library update failed. Aborting firmware update.")
            return False

        with LEDManager(pin=self.led_pin, active_high=self.led_active_high):
            manifest = self._get_latest_manifest()
            asset_map = self._get_latest_release_assets()

        if not manifest or not asset_map:
            return False

        remote_version = manifest.get("version", "0.0.0")
        if self.get_local_version() == remote_version:
            return False

        with contextlib.suppress(OSError):
            os.mkdir(self.tmp_dir)

        files_to_download = []
        for fname, meta in manifest["files"].items():
            url = asset_map.get(fname)
            if not url:
                continue

            if not self._file_matches_remote(meta):
                files_to_download.append((fname, meta, url))

        for fname, meta, url in files_to_download:
            tmp_path = self.tmp_dir + "/" + fname
            with LEDManager(pin=self.led_pin, active_high=self.led_active_high):
                if not self._download_file(url, tmp_path):
                    print(f"Failed to download {fname}.")
                    return False

            digest = self._sha256_file(tmp_path)
            if digest != meta["sha256"]:
                print(f"Hash mismatch for {fname}.")
                return False
            gc.collect()

        print("Applying update...")
        for fname, meta, _url in files_to_download:
            tmp_path = self.tmp_dir + "/" + fname
            final_path = self.target_dir + meta["path"]
            self._ensure_dirs(final_path)
            with contextlib.suppress(OSError):
                os.remove(final_path)
            os.rename(tmp_path, final_path)
            gc.collect()

        for fname, meta in manifest["files"].items():
            url = asset_map.get(fname)
            if not url:
                continue

            if not any(fname == f[0] for f in files_to_download):
                final_path = self.target_dir + meta["path"]
                self._ensure_dirs(final_path)

        with contextlib.suppress(OSError):
            os.rmdir(self.tmp_dir)

        with open(self.version_file, "w") as f:
            f.write(remote_version)

        if files_to_download:
            print(f"Updated {len(files_to_download)} files out of {len(manifest['files'])} total files.")
        else:
            print(f"All {len(manifest['files'])} files already up to date.")

        self._cleanup_stale_files(manifest)

        return True

    def _list_mpy_files(self, path):
        """Recursively lists all .mpy files in a given path, excluding specified directories."""
        mpy_files = set()
        excluded_dirs = ["/lib"]
        if path in excluded_dirs:
            return mpy_files
        try:
            for entry in os.listdir(path):
                full_path = path + "/" + entry if path != "/" else "/" + entry
                try:
                    stat_info = os.stat(full_path)
                    is_dir = stat_info[0] & 0x4000
                except OSError:
                    continue
                if is_dir:
                    mpy_files.update(self._list_mpy_files(full_path))
                elif full_path.endswith(".mpy"):
                    mpy_files.add(full_path)
        except OSError:
            pass
        return mpy_files

    def _cleanup_stale_files(self, manifest):
        """
        Removes stale .mpy files from the filesystem that are not present in the manifest.
        """
        print("Cleaning up stale .mpy files...")
        manifest_files = set()
        for _fname, meta in manifest["files"].items():
            manifest_files.add(self.target_dir + meta["path"])
        local_mpy_files = self._list_mpy_files("/")
        stale_files = local_mpy_files - manifest_files
        if stale_files:
            print(f"Found {len(stale_files)} stale .mpy files to remove.")
            for f in stale_files:
                try:
                    print(f"Removing {f}...")
                    os.remove(f)
                except OSError as e:
                    print(f"Failed to remove {f}: {e}")
        else:
            print("No stale .mpy files found.")
