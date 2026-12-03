"""Read bounded, per-user HUD settings without changing installation defaults."""
import argparse
import json
from pathlib import Path


DEFAULTS = {
    "Language": "ar", "WallpaperEnabled": True, "WallpaperSeconds": 600,
    "Method": 0, "Scale": 1.0, "WallpaperFolder": "",
    "Appearance": "glass", "GamingMode": False, "BatterySaving": False,
    "AutoLayout": False, "PrayerNotifications": False, "AdhanWav": "",
}


def local_path(value, extension=""):
    return value == "" or (
        isinstance(value, str) and len(value) <= 1024 and Path(value).is_absolute()
        and not value.startswith(("\\\\", "//")) and not any(ord(char) < 32 for char in value)
        and (not extension or Path(value).suffix.lower() == extension)
    )


VALIDATORS = {
    "Language": lambda v: v in ("en", "ar"),
    "WallpaperSeconds": lambda v: type(v) is int and 120 <= v <= 86400,
    "Method": lambda v: type(v) is int and v in (0, 2, 3, 4, 5, 8, 23),
    "Scale": lambda v: type(v) in (int, float) and .5 <= v <= 1.4,
    "Appearance": lambda v: v in ("glass", "auto", "light", "dark"),
    "WallpaperFolder": local_path,
    "AdhanWav": lambda v: local_path(v, ".wav"),
    **{key: lambda v: type(v) is bool for key, value in DEFAULTS.items() if type(value) is bool},
}


def normalize(data, strict=False):
    if not isinstance(data, dict):
        raise ValueError("Expected a settings object.")
    result = DEFAULTS.copy()
    for key, value in data.items():
        if key in VALIDATORS and VALIDATORS[key](value):
            result[key] = value
        elif strict:
            raise ValueError(f"Invalid settings field: {key}")
    return result


def read_object(path):
    with path.open("rb") as source:
        data = source.read(65537)
    if len(data) > 65536:
        raise ValueError("Settings exceed the 64 KiB limit.")
    return json.loads(data.decode("utf-8-sig"))


def read_preferences(resources):
    try:
        return normalize(read_object(Path(resources) / "State" / "preferences.json"))
    except (OSError, ValueError):
        return DEFAULTS.copy()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--read", type=Path)
    mode.add_argument("--validate", type=Path)
    mode.add_argument("--import-file", type=Path)
    args = parser.parse_args()
    try:
        if args.import_file:
            payload = read_object(args.import_file)
            if not isinstance(payload, dict) or set(payload) != {"Version", "Preferences"} or payload["Version"] != 1:
                raise ValueError("Unsupported QabatiyaHUD settings export.")
            result = normalize(payload["Preferences"], strict=True)
        elif args.validate:
            result = normalize(read_object(args.validate), strict=True)
        else:
            result = read_preferences(args.read)
        print(json.dumps(result, ensure_ascii=True))
    except (OSError, ValueError) as error:
        parser.exit(2, f"{error}\n")
