"""Read bounded, per-user HUD settings without changing installation defaults."""
import json
from pathlib import Path


def read_preferences(resources):
    default = {"Language": "ar", "WallpaperEnabled": True, "WallpaperSeconds": 600,
               "Method": 0, "Scale": 1.0}
    try:
        with (Path(resources) / "State" / "preferences.json").open(encoding="utf-8-sig") as source:
            data = json.load(source)
    except (OSError, ValueError):
        return default
    if not isinstance(data, dict):
        return default
    validators = {
        "Language": lambda v: v in ("en", "ar"),
        "WallpaperEnabled": lambda v: type(v) is bool,
        "WallpaperSeconds": lambda v: type(v) is int and 120 <= v <= 86400,
        "Method": lambda v: type(v) is int and v in (0, 2, 3, 4, 5, 8, 23),
        "Scale": lambda v: type(v) in (int, float) and .5 <= v <= 1.4,
    }
    for key, valid in validators.items():
        if key in data and valid(data[key]):
            default[key] = data[key]
    return default
