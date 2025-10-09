import json
import os
import subprocess
import sys
import urllib.error
import urllib.request
from getpass import getpass

# --- Configuration ---
CONFIG_FILE = "deploy_config.json"
GITHUB_USER = "neiromaster"
GITHUB_REPO = "planty"
INITIAL_BOOT_SCRIPT_URL = f"https://raw.githubusercontent.com/{GITHUB_USER}/{GITHUB_REPO}/main/initial_boot.py"


def get_config():
    """Loads deployment config, prompting the user if it doesn't exist."""
    if os.path.exists(CONFIG_FILE):
        with open(CONFIG_FILE) as f:
            return json.load(f)

    print("--- First-time deployment setup ---")
    config = {"ssid": input("Enter Wi-Fi SSID: "), "password": getpass("Enter Wi-Fi Password: ")}

    with open(CONFIG_FILE, "w") as f:
        json.dump(config, f, indent=2)
    print(f"Configuration saved to {CONFIG_FILE} for future use.\n")
    return config


def run_command(cmd):
    """Runs a command, prints output, and exits on error."""
    print(f"Executing: {' '.join(cmd)}")
    try:
        subprocess.run(cmd, check=True, capture_output=True, text=True)
    except FileNotFoundError:
        print(
            f"Error: '{cmd[0]}' not found. Make sure mpremote is installed ('pip install mpremote') and in your PATH.",
            file=sys.stderr,
        )
        sys.exit(1)
    except subprocess.CalledProcessError as e:
        print(f"Error executing command:\n{e.stderr}", file=sys.stderr)
        sys.exit(1)


def download_bootstrapper():
    """Downloads the initial_boot.py script from the GitHub repo."""
    print(f"Downloading bootstrapper from {INITIAL_BOOT_SCRIPT_URL}...")
    try:
        with urllib.request.urlopen(INITIAL_BOOT_SCRIPT_URL) as response:
            if response.status != 200:
                raise urllib.error.HTTPError(
                    INITIAL_BOOT_SCRIPT_URL, response.status, "Failed to download", response.headers, None
                )
            return response.read().decode("utf-8")
    except (urllib.error.URLError, urllib.error.HTTPError) as e:
        print(f"Error downloading bootstrapper: {e}", file=sys.stderr)
        sys.exit(1)


def main():
    """Main deployment logic."""
    config = get_config()
    ssid = config["ssid"]
    password = config["password"]

    print("1. Downloading bootstrapper script...")
    boot_content = download_bootstrapper()

    print("2. Preparing bootstrapper script...")
    boot_content = boot_content.replace('WIFI_SSID = "YOUR_WIFI_SSID"', f'WIFI_SSID = "{ssid}"')
    boot_content = boot_content.replace('WIFI_PASSWORD = "YOUR_WIFI_PASSWORD"', f'WIFI_PASSWORD = "{password}"')

    temp_boot_file = "temp_boot.py"
    with open(temp_boot_file, "w") as f:
        f.write(boot_content)

    print("3. Deploying to device (auto-detecting port)...")
    try:
        # Copy bootstrapper
        run_command(["mpremote", "connect", "auto", "cp", temp_boot_file, ":main.py"])
        print("   -> Bootstrapper copied successfully.")

        # Reset device
        print("4. Resetting device to start bootstrap process...")
        run_command(["mpremote", "connect", "auto", "reset"])

        if sys.stdout.isatty():
            print("\n5. Connecting to REPL to monitor progress (exit with Ctrl+X or Ctrl+])...")
            subprocess.run(["mpremote", "connect", "auto", "repl"])
            print("\nExited REPL session. Deployment process initiated.")
        else:
            print("\n5. Skipping interactive REPL session (not in a TTY).")
            print("   Device is resetting. To monitor progress, connect manually:")
            print("   mpremote repl")

    finally:
        if os.path.exists(temp_boot_file):
            os.remove(temp_boot_file)


if __name__ == "__main__":
    main()
