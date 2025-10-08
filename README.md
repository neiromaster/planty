# Planty - MicroPython Project

This repository contains the source code for the Planty project, a MicroPython-based device.

## Initial Device Setup

To perform a one-time setup of a new, blank MicroPython device, you can use the universal deployment script. This script will ask for your Wi-Fi credentials, and then automatically download and install the latest version of the firmware.

**Requirements:**
- A computer with Python 3 and `pip` installed.
- The MicroPython device connected via USB.
- `mpremote` installed on your computer (`pip install mpremote`).

**One-Liner Command (macOS/Linux):**

```bash
curl -sSL https://raw.githubusercontent.com/neiromaster/planty/main/deploy.py | python
```

**One-Liner Command (Windows PowerShell):**

```powershell
Invoke-RestMethod -Uri https://raw.githubusercontent.com/neiromaster/planty/main/deploy.py | python
```

After running the command, follow the on-screen prompts. The script will configure and flash the device. You can monitor the device's serial output to see the progress of the final installation steps.

## Developer Workflow

If you want to modify the project source code, follow this workflow.

### 1. Clone the Repository

```bash
git clone https://github.com/neiromaster/planty.git
cd planty
```

### 2. Build the Project

All source code is located in the `src/` directory. To prepare the files for deployment, run the build script:

```bash
python build.py
```

This command compiles all `.py` files into more efficient `.mpy` files and places them in the `dist/` directory, along with any other necessary files like `config.json`.

### 3. Deploy to Device

To deploy your build, you can use a tool like `mpremote` to copy the contents of the `dist/` directory to your device.

