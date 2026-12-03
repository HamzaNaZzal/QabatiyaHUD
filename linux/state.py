"""Private XDG state, settings transfer and atomic writes."""

import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

from core import hud_engine  # Loads the shared resource modules.
from preferences import DEFAULTS, VALIDATORS

APP = "qabatiya-hud"
AUTOSTART_ENTRY = """[Desktop Entry]
Type=Application
Name=QabatiyaHUD
Name[ar]=واجهة قباطية
Exec=qabatiya-hud
TryExec=qabatiya-hud
Terminal=false
X-QabatiyaHUD-Managed=true
"""
WIDGETS = ("verse", "year", "matches", "markets")
DEFAULT = {
    **DEFAULTS, "WallpaperEnabled": False, "AutoLayout": True, "City": "",
    "Online": False, "AutoStart": False, "Widgets": [], "VerseMode": "daily", "MatchTeams": "",
}


def xdg_root(variable, fallback):
    root = Path(os.environ.get(variable, ""))
    return (root if root.is_absolute() else Path.home() / fallback) / APP


def read(path):
    with Path(path).open("rb") as source:
        data = source.read(65537)
    if len(data) > 65536:
        raise ValueError("Settings exceed 64 KiB.")
    result = json.loads(data)
    if not isinstance(result, dict):
        raise ValueError("Expected a settings object.")
    return result


def write(path, data):
    path = Path(path)
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    temp = None
    try:
        with NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as target:
            temp = Path(target.name)
            json.dump(data, target, ensure_ascii=False, indent=2)
            target.write("\n")
            target.flush()
            os.fsync(target.fileno())
        os.replace(temp, path)
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)


def valid_text(value, limit):
    return isinstance(value, str) and len(value) <= limit and all(ord(c) >= 32 for c in value)


def normalize(values):
    if not isinstance(values, dict):
        raise ValueError("Expected a settings object.")
    validators = {
        **VALIDATORS,
        "City": lambda v: valid_text(v, 100),
        "Online": lambda v: type(v) is bool,
        "AutoStart": lambda v: type(v) is bool,
        "Widgets": lambda v: isinstance(v, list)
        and all(isinstance(item, str) and item in WIDGETS for item in v),
        "VerseMode": lambda v: v in ("daily", "3min"),
        "MatchTeams": lambda v: valid_text(v, 300),
    }
    if any(key not in validators or not validators[key](value) for key, value in values.items()):
        raise ValueError("A setting is invalid.")
    result = {**DEFAULT, **values}
    result["Widgets"] = list(dict.fromkeys(result["Widgets"]))
    return result


class UserState:
    def __init__(self, config=None, state=None):
        self.config = Path(config) if config is not None else xdg_root("XDG_CONFIG_HOME", ".config")
        self.state = Path(state) if state is not None else xdg_root("XDG_STATE_HOME", ".local/state")
        self.settings = self.config / "settings.json"

    def load(self):
        try:
            return normalize(read(self.settings))
        except FileNotFoundError:
            return normalize({})

    def save(self, values):
        values = normalize(values)
        try:
            previous = self.load()["AutoStart"]
        except ValueError:
            previous = False
        if values["AutoStart"] or previous:
            self.configure_autostart(values["AutoStart"])
        write(self.settings, values)

    def configure_autostart(self, enabled):
        path = self.config.parent / "autostart" / "io.github.HamzaNazzal.QabatiyaHUD.desktop"
        if path.is_symlink():
            raise ValueError("The launcher is already managed outside the HUD.")
        if path.exists():
            if path.read_text(encoding="utf-8") != AUTOSTART_ENTRY:
                raise ValueError("The launcher is already managed outside the HUD.")
            if not enabled:
                path.unlink()
        elif enabled:
            path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            with path.open("x", encoding="utf-8") as target:
                target.write(AUTOSTART_ENTRY)

    def export(self, path, values=None):
        # The transfer format deliberately omits the selected city and local file paths.
        portable = {key: value for key, value in (self.load() if values is None else values).items()
                    if key not in ("City", "WallpaperFolder", "AdhanWav")}
        write(path, {"Version": 1, "Preferences": normalize(portable) | {
            "City": "", "WallpaperFolder": "", "AdhanWav": "",
        }})

    def import_file(self, path):
        payload = read(path)
        if set(payload) != {"Version", "Preferences"} or payload["Version"] != 1:
            raise ValueError("Unsupported settings export.")
        return normalize(payload["Preferences"])
