import machine

machine.freq(80000000)

from utils import boot_manager

boot_manager.handle_boot()
