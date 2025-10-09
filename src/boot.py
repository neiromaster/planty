import machine

from utils import boot_manager

machine.freq(80000000)

boot_manager.handle_boot()
