"""Capture and restore a standard Windows picture without changing slideshows."""
import ctypes as ct
from ctypes import wintypes as wt
import json
from pathlib import Path
import shutil
import sys
import time

from backdrop import Wallpaper
from wallpaper_rotation import WALLPAPERS, broadcast_picture, picture_settings, same_picture


def background_type():
    import winreg

    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\Windows\CurrentVersion\Explorer\Wallpapers") as key:
            return winreg.QueryValueEx(key, "BackgroundType")[0]
    except FileNotFoundError:
        return None


def owned_picture(desktop, paths, journal):
    if journal:
        if not journal.is_file():
            return False
        data = json.loads(journal.read_text(encoding="utf-8"))
        recorded = [data.get(key) for key in ("path", "pending") if data.get(key)]
        if not data.get("path") and data.get("image"):
            recorded.append(WALLPAPERS / Path(data["image"]).name)
        return any(same_picture(desktop, Path(path)) for path in recorded)
    return all(path and Path(path).parent.resolve() == WALLPAPERS.resolve() for path in paths)


def main():
    action, output, *journal = sys.argv[1:]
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
            state = Path(journal[0]) if journal else None
            if (not saved["supported"] or not mode or background_type() not in (None, 0)
                    or not paths or not owned_picture(desktop, paths, state)):
                return
            target = Path(saved["path"])
            if not target.is_file():
                target = Path(saved.get("backup", ""))
            if not target.is_file():
                raise OSError("The previous wallpaper file is missing; the current desktop was retained.")
            set_position = desktop.method(10, ct.c_long, wt.UINT)
            # Keep the HUD-owned picture in place if setting its saved position fails.
            if set_position(desktop.com, saved["position"]) < 0:
                raise OSError("Windows rejected the saved wallpaper position.")
            broadcast_picture(target.resolve())
            for _ in range(7):
                desktop.refresh()
                picture_matches = same_picture(desktop, target)
                settings = picture_settings(desktop)
                if picture_matches and settings == (True, saved["position"]):
                    return
                time.sleep(0.15)
            raise OSError(f"Windows did not confirm wallpaper recovery: picture match={picture_matches}, "
                          f"mode and position={settings}, expected position={saved['position']}.")
        else:
            raise ValueError("Unknown wallpaper recovery action.")
    finally:
        desktop.close()


if __name__ == "__main__":
    main()
