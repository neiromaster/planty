import machine

from utils import state


def initialize_boot_state():
    """Determines the device's reset cause and updates the shared state."""
    RESET_CAUSES = {
        machine.PWRON_RESET: "Power-on",
        machine.HARD_RESET: "Hard reset",
        machine.WDT_RESET: "Watchdog timer",
        machine.DEEPSLEEP_RESET: "Deep sleep",
        machine.SOFT_RESET: "Soft reset",
    }
    cause = machine.reset_cause()
    print(f"Wake-up reason: {RESET_CAUSES.get(cause, 'Unknown')} ({cause})")
    state.is_deepsleep_wakeup = cause == machine.DEEPSLEEP_RESET
