
"""Use one Windows desktop picture and advance it at a shared interval."""
import ctypes as ct
from ctypes import wintypes as wt
import json
import os
from pathlib import Path
import time

from backdrop import Wallpaper, bind, contains

WALLPAPERS = Path(os.environ.get("USERPROFILE") or Path.home()) / "Pictures" / "QabatiyaHUD-Wallpapers"
INTERVAL = 600
SPI_SET_DESKTOP_WALLPAPER = 20
SPIF_UPDATE_INI_AND_BROADCAST = 3
FILL = 4
SLIDESHOW_BIT = 2


def picture_settings(desktop):
    status, position = wt.DWORD(), wt.UINT()
    get_status = desktop.method(17, ct.c_long, ct.POINTER(wt.DWORD))
    get_position = desktop.method(11, ct.c_long, ct.POINTER(wt.UINT))
    if get_status(desktop.com, ct.byref(status)) < 0 or get_position(desktop.com, ct.byref(position)) < 0:
        raise OSError("Could not read Windows wallpaper mode.")
    return not bool(status.value & SLIDESHOW_BIT), position.value


def same_picture(desktop, target):
    def matches(path):
        if not path:
            return False
        if os.path.normcase(path) == os.path.normcase(str(target)):
            return True
        try:
            return os.path.samefile(path, target)
        except OSError:
            return False

    return bool(desktop.monitors) and all(matches(path) for _, path in desktop.monitors)


def broadcast_picture(target):
    user = ct.WinDLL("user32", use_last_error=True)
    set_wallpaper = bind(user, "SystemParametersInfoW", wt.BOOL,
                         wt.UINT, wt.UINT, wt.LPCWSTR, wt.UINT)
    if not set_wallpaper(SPI_SET_DESKTOP_WALLPAPER, 0, str(target), SPIF_UPDATE_INI_AND_BROADCAST):
        raise ct.WinError(ct.get_last_error())


def apply_picture(desktop, target):
    import winreg

    if not desktop.com:
        raise OSError("Windows desktop wallpaper service is unavailable.")
    set_position = desktop.method(10, ct.c_long, wt.UINT)
    set_all = desktop.method(3, ct.c_long, wt.LPCWSTR, wt.LPCWSTR)
    picture_mode, position = picture_settings(desktop)
    if position != FILL and set_position(desktop.com, FILL) < 0:
        raise OSError("Windows could not set Fill mode.")
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Control Panel\Desktop", 0, winreg.KEY_SET_VALUE) as key:
        winreg.SetValueEx(key, "WallpaperStyle", 0, winreg.REG_SZ, "10")
        winreg.SetValueEx(key, "TileWallpaper", 0, winreg.REG_SZ, "0")
    if not picture_mode and set_all(desktop.com, None, str(target)) < 0:
        raise OSError("Windows could not switch the slideshow to a desktop picture.")
    broadcast_picture(target)
    desktop.refresh()
    if picture_settings(desktop) != (True, FILL) or not same_picture(desktop, target):
        if set_all(desktop.com, None, str(target)) < 0:
            raise OSError("Windows could not apply the same wallpaper to every monitor.")
        desktop.refresh()
    if picture_settings(desktop) != (True, FILL) or not same_picture(desktop, target):
        raise OSError("Windows did not confirm a shared Fill picture on all displays.")


def rotate(resources, load_json, save_cache, write_state, advance=False, interval=INTERVAL, folder=""):
    collection = Path(folder).resolve() if folder else WALLPAPERS
    if not collection.is_dir():
        if advance:
            raise OSError("The wallpaper folder is missing.")
        return None
    path = Path(resources) / "State" / "wallpaper_state.json"
    state = load_json(path)
    active = collection / Path(str(state.get("image", ""))).name
    same_folder = state.get("folder") == str(collection) or (not folder and "folder" not in state)
    applied = state.get("applied_at", 0)
    age = time.time() - applied if type(applied) in (int, float) else -1
    if (not advance and same_folder and not state.get("pending") and state.get("interval_seconds") == interval
            and active.is_file() and 0 <= age < interval):
        return active

    images = sorted((image for image in collection.iterdir()
                     if image.is_file() and image.suffix.lower() in (".jpg", ".jpeg", ".png", ".bmp")),
                    key=lambda image: image.name.casefold())
    if not images:
        if advance:
            raise OSError("No wallpaper images are available.")
        return None
    desktop = Wallpaper(Path(resources), load_json, save_cache)
    try:
        previous = active.name.casefold()
        if not same_folder or not active.is_file():
            desktop.refresh()
            current = next((name for rect, name in desktop.monitors if contains(rect, 0, 0)), "")
            previous = Path(current).name.casefold()
        index = next((i for i, image in enumerate(images) if image.name.casefold() == previous), -1)
        target = images[(index + 1) % len(images)]
        state["pending"] = str(target.resolve())
        write_state(path, json.dumps(state, indent=2) + "\n", "utf-8")
        apply_picture(desktop, target)
        record = {"image": target.name, "path": str(target.resolve()), "folder": str(collection),
                  "applied_at": int(time.time()), "interval_seconds": interval}
        write_state(path, json.dumps(record, indent=2) + "\n", "utf-8")
        return target
    finally:
        desktop.close()
