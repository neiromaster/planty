import ujson

_config = None


def get_config(config_file="config.json"):
    """
    Returns the configuration dictionary.
    Loads it from the specified file on first call.
    """
    global _config
    if _config is None:
        try:
            with open(config_file) as f:
                _config = ujson.load(f)
        except (OSError, ValueError):
            print(f"Error: {config_file} not found or corrupt! Please create it.")
            raise
    return _config
