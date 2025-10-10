import ujson

_config = None


def get_config():
    """
    Returns the configuration dictionary.
    Loads it from config.json on first call.
    """
    global _config
    if _config is None:
        try:
            with open("config.json") as f:
                _config = ujson.load(f)
        except (OSError, ValueError):
            print("Error: config.json not found or corrupt! Please create it.")
            raise
    return _config
