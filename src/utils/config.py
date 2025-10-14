import ujson

_config = None


def _merge_configs(default, user):
    """Recursively merges the user config into the default config."""
    merged = default.copy()
    if isinstance(merged, dict) and isinstance(user, dict):
        for k, v in user.items():
            if k in merged and isinstance(merged[k], dict):
                merged[k] = _merge_configs(merged[k], v)
            else:
                merged[k] = v
    elif user is not None:
        return user
    return merged


def get_config(config_file="config.json"):
    """
    Returns the configuration dictionary, ensuring it has all default values.
    Loads and merges it from the specified file on the first call.
    """
    global _config
    if _config is None:
        default_config = {
            "deep_sleep_ms": 10000,
            "ota": {"user": "neiromaster", "repo": "planty"},
            "pins": {"led": {"pin": 8, "active_high": False}},
        }

        try:
            with open(config_file) as f:
                user_config = ujson.load(f)
            _config = _merge_configs(default_config, user_config)
        except (OSError, ValueError):
            print(f"Warning: {config_file} not found or corrupt. Using default values for some fields.")
            _config = default_config

    return _config
