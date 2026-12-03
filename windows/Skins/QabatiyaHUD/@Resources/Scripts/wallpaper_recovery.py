"""Capture and restore a standard Windows picture without changing slideshows."""
import ctypes as ct
from ctypes import wintypes as wt
import json
from pathlib import Path
import shutil
import sys
import winreg

from backdrop import Wallpaper
from wallpaper_rotation import WALLPAPERS, picture_settings, same_picture


def background_type():
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\Windows\CurrentVersion\Explorer\Wallpapers") as key:
            return winreg.QueryValueEx(key, "BackgroundType")[0]
    except FileNotFoundError:
        return None


def main():
    action, output = sys.argv[1:]
    output = Path(output)
    if action == "capture" and not ct.windll.user32.GetSystemMetrics(80):
        output.write_text('{"supported":false}', encoding="utf-8")
        return
    desktop = Wallpaper(Path(__file__).resolve().parents[1], lambda _: {}, lambda *_: None)
    try:
        if not desktop.com:
            if action == "capture":
                output.write_text('{"supported":false}', encoding="utf-8")
                return
            raise OSError("Windows wallpaper service is unavailable.")
        desktop.refresh()
        paths = [path for _, path in desktop.monitors]
        mode, position = picture_settings(desktop)
        if action == "capture":
            supported = (mode and background_type() in (None, 0) and bool(paths)
                         and len(set(paths)) == 1 and bool(paths[0]) and Path(paths[0]).is_file())
            backup = ""
            if supported:
                backup = output.with_name("previous-picture" + Path(paths[0]).suffix)
                shutil.copy2(paths[0], backup)
            output.write_text(json.dumps({"supported": supported, "path": paths[0] if supported else "",
                                         "backup": str(backup), "position": position}), encoding="utf-8")
        elif action == "restore-owned":
            saved = json.loads(output.read_text(encoding="utf-8"))
            if not saved["supported"] or not mode or background_type() not in (None, 0) or not paths or not all(
                path and Path(path).parent.resolve() == WALLPAPERS.resolve() for path in paths
            ):
                return
            target = Path(saved["path"])
            if not target.is_file():
                target = Path(saved.get("backup", ""))
            if not target.is_file():
                raise OSError("The previous wallpaper file is missing; the current desktop was retained.")
            set_picture = desktop.method(3, ct.c_long, wt.LPCWSTR, wt.LPCWSTR)
            set_position = desktop.method(10, ct.c_long, wt.UINT)
            # Keep the HUD-owned picture in place if setting its saved position fails.
            if set_position(desktop.com, saved["position"]) < 0 or set_picture(desktop.com, None, str(target)) < 0:
                raise OSError("Windows rejected the saved wallpaper.")
            desktop.refresh()
            if not same_picture(desktop, target) or picture_settings(desktop) != (True, saved["position"]):
                raise OSError("Windows did not confirm the restored picture and position.")
        else:
            raise ValueError("Unknown wallpaper recovery action.")
    finally:
        desktop.close()


if __name__ == "__main__":
    main()
