import json
import os
import subprocess
import sys
import urllib.error
import urllib.request
from getpass import getpass

JSONDecodeError = ValueError

# --- Configuration ---
CONFIG_FILE = "deploy_config.json"
GITHUB_USER = "neiromaster"
GITHUB_REPO = "planty"
INITIAL_BOOT_SCRIPT_URL = f"https://raw.githubusercontent.com/{GITHUB_USER}/{GITHUB_REPO}/main/initial_boot.py"


def ensure_configs_dir():
    """Creates the configs directory if it doesn't exist."""
    configs_dir = "configs"
    if not os.path.exists(configs_dir):
        os.makedirs(configs_dir)
        print(f"Created '{configs_dir}' directory.")
    return configs_dir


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


def create_device_config():
    """Creates a new device configuration interactively."""
    configs_dir = ensure_configs_dir()

    print("\n--- Device Configuration ---")
    device_name = input("Enter device name: ")

    try:
        deep_sleep_ms = int(input("Enter deep sleep duration in milliseconds (default 10000): ") or "10000")
    except ValueError:
        deep_sleep_ms = 10000
        print(f"Invalid input. Using default value: {deep_sleep_ms}ms")

    try:
        led_pin = int(input("Enter LED pin number (default 8): ") or "8")
    except ValueError:
        led_pin = 8
        print(f"Invalid input. Using default value: {led_pin}")

    led_active_high = input("Enter LED active level ('high' or 'low', default 'low'): ").strip().lower() == "high"

    github_user = input("Enter GitHub user/organization for OTA updates (default neiromaster): ") or "neiromaster"
    github_repo = input("Enter GitHub repository for OTA updates (default planty): ") or "planty"

    if os.path.exists(CONFIG_FILE):
        with open(CONFIG_FILE) as f:
            wifi_config = json.load(f)
        ssid = wifi_config["ssid"]
        password = wifi_config["password"]
        print(f"Using saved WiFi credentials for SSID: {ssid}")
    else:
        print("--- WiFi Configuration ---")
        ssid = input("Enter Wi-Fi SSID: ")
        password = getpass("Enter Wi-Fi Password: ")
        wifi_config = {"ssid": ssid, "password": password}
        with open(CONFIG_FILE, "w") as f:
            json.dump(wifi_config, f, indent=2)
        print(f"WiFi configuration saved to {CONFIG_FILE} for future use.\n")

    device_config = {
        "device_name": device_name,
        "deep_sleep_ms": deep_sleep_ms,
        "ota": {"user": github_user, "repo": github_repo},
        "pins": {"led": {"pin": led_pin, "active_high": led_active_high}},
        "wifi": {"ssid": ssid, "password": password},
    }

    config_filename = os.path.join(configs_dir, f"{device_name}.json")
    with open(config_filename, "w") as f:
        json.dump(device_config, f, indent=2)

    print(f"Configuration saved to {config_filename}")
    return config_filename


def validate_config_file(filepath):
    """Validates that the provided config file exists and is valid JSON with required fields."""
    if not os.path.exists(filepath):
        print(f"Error: Config file '{filepath}' does not exist.", file=sys.stderr)
        sys.exit(1)

    try:
        with open(filepath) as f:
            config = json.load(f)

        if "device_name" not in config:
            print(f"Error: Config file '{filepath}' must contain 'device_name' field.", file=sys.stderr)
            sys.exit(1)

        if "wifi" not in config or "ssid" not in config["wifi"] or "password" not in config["wifi"]:
            print(
                f"Error: Config file '{filepath}' must contain 'wifi' section with 'ssid' and 'password' fields.",
                file=sys.stderr,
            )
            sys.exit(1)

        if "pins" not in config:
            print(f"Warning: Config file '{filepath}' does not contain 'pins' section. Using default values.")

        print(f"Config file '{filepath}' validated successfully")
        return config
    except JSONDecodeError:
        print(f"Error: Config file '{filepath}' is not valid JSON.", file=sys.stderr)
        sys.exit(1)


def deploy_config_to_device(config_path):
    """Deploys the device configuration file to the device as 'config.json'."""
    print(f"6. Deploying device configuration ({config_path}) as config.json to device...")
    run_command(["mpremote", "connect", "auto", "cp", config_path, ":config.json"])
    print("   -> Configuration deployed successfully.")


def prepare_bootstrapper(boot_content, device_config):
    """Replaces placeholders in the bootstrapper script with values from the config."""
    print("2. Preparing bootstrapper script...")

    ssid = device_config["wifi"]["ssid"]
    password = device_config["wifi"]["password"]

    # Safely get LED config with defaults
    led_config = device_config.get("pins", {}).get("led", {})
    led_pin = led_config.get("pin", 8)
    led_active_high = led_config.get("active_high", False)

    replacements = {
        'WIFI_SSID = "YOUR_WIFI_SSID"': f'WIFI_SSID = "{ssid}"',
        'WIFI_PASSWORD = "YOUR_WIFI_PASSWORD"': f'WIFI_PASSWORD = "{password}"',
        "LED_PIN = 8": f"LED_PIN = {led_pin}",
        "LED_ACTIVE_HIGH = False": f"LED_ACTIVE_HIGH = {led_active_high}",
    }

    if "ota" in device_config and "user" in device_config["ota"] and "repo" in device_config["ota"]:
        replacements['GITHUB_USER = "neiromaster"'] = f'GITHUB_USER = "{device_config["ota"]["user"]}"'
        replacements['GITHUB_REPO = "planty"'] = f'GITHUB_REPO = "{device_config["ota"]["repo"]}"'

    for placeholder, value in replacements.items():
        boot_content = boot_content.replace(placeholder, value)

    return boot_content


def main():
    """Main deployment logic."""
    config_path = sys.argv[1] if len(sys.argv) > 1 else create_device_config()

    device_config = validate_config_file(config_path)

    print("1. Downloading bootstrapper script...")
    boot_content = download_bootstrapper()
    boot_content = prepare_bootstrapper(boot_content, device_config)

    temp_boot_file = "temp_boot.py"
    with open(temp_boot_file, "w") as f:
        f.write(boot_content)

    print("3. Deploying to device (auto-detecting port)...")
    try:
        run_command(["mpremote", "connect", "auto", "cp", temp_boot_file, ":main.py"])
        print("   -> Bootstrapper copied successfully.")

        deploy_config_to_device(config_path)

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
