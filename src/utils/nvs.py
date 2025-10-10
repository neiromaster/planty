import esp32


class NVS:
    def __init__(self, namespace):
        self.namespace = namespace
        self.nvs = esp32.NVS(self.namespace)

    def get_i32(self, key, default=0):
        try:
            return self.nvs.get_i32(key)
        except OSError:
            return default

    def set_i32(self, key, value):
        self.nvs.set_i32(key, value)

    def commit(self):
        self.nvs.commit()
