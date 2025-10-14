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

    def get_str(self, key, default=""):
        try:
            buf = bytearray(64)
            length = self.nvs.get_blob(key, buf)
            return buf[:length].decode("utf-8")
        except OSError:
            return default

    def set_str(self, key, value):
        encoded_value = str(value).encode("utf-8")
        self.nvs.set_blob(key, encoded_value)

    def commit(self):
        self.nvs.commit()
