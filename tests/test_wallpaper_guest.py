"""Exercise native wallpaper recovery only on a disposable hosted runner."""
import ctypes as ct
from ctypes import wintypes as wt
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory


def bitmap(path, color):
    width, height = 16, 16
    pixels = bytes(color) * (width * height)
    path.write_bytes(
        struct.pack("<2sIHHI", b"BM", 54 + len(pixels), 0, 0, 54)
        + struct.pack("<IiiHHIIiiII", 40, width, height, 1, 24, 0, len(pixels), 0, 0, 0, 0)
        + pixels
    )


def main():
    if (os.environ.get("GITHUB_ACTIONS"), os.environ.get("RUNNER_ENVIRONMENT")) != ("true", "github-hosted"):
        raise SystemExit("A disposable GitHub-hosted Windows runner is required.")
    resources = (Path(__file__).resolve().parents[1] / "windows/Skins/QabatiyaHUD/@Resources")
    sys.path.insert(0, str(resources / "Scripts"))
    from backdrop import Wallpaper
    from wallpaper_rotation import WALLPAPERS, apply_picture, picture_settings, same_picture

    WALLPAPERS.mkdir(parents=True, exist_ok=True)
    hud = WALLPAPERS / "qabatiya-ci-fixture.bmp"
    with TemporaryDirectory() as temp:
        directory = Path(temp)
        prior = directory / "original picture.bmp"
        manual = directory / "user selection.bmp"
        output = directory / "wallpaper.json"
        backup = directory / "previous-picture.bmp"
        bitmap(prior, (30, 80, 140))
        bitmap(manual, (230, 100, 30))
        bitmap(hud, (180, 160, 90))
        desktop = Wallpaper(resources, lambda _: {}, lambda *_: None)
        recovery = resources / "Scripts/wallpaper_recovery.py"

        def run(action, journal=None):
            args = [sys.executable, "-B", str(recovery), action, str(output)]
            if journal:
                args.append(str(journal))
            subprocess.run(args, check=True)
            desktop.refresh()

        try:
            apply_picture(desktop, prior)
            set_position = desktop.method(10, ct.c_long, wt.UINT)
            if set_position(desktop.com, 0) < 0:
                raise OSError("Could not set fixture to Center.")
            run("capture")
            assert backup.read_bytes() == prior.read_bytes()
            apply_picture(desktop, hud)
            run("restore-owned")
            assert same_picture(desktop, prior) and picture_settings(desktop) == (True, 0)
            apply_picture(desktop, hud)
            prior.unlink()
            run("restore-owned")
            assert same_picture(desktop, backup) and picture_settings(desktop) == (True, 0)
            apply_picture(desktop, manual)
            run("restore-owned")
            assert same_picture(desktop, manual) and picture_settings(desktop) == (True, 4)
            custom = directory / "custom picture.bmp"
            bitmap(custom, (120, 122, 125))
            journal = directory / "wallpaper_state.json"
            journal.write_text(json.dumps({"path": str(custom)}), encoding="utf-8")
            run("restore-owned", journal)
            assert same_picture(desktop, manual), "An unselected image in the same folder was claimed"
            apply_picture(desktop, custom)
            run("restore-owned", journal)
            assert same_picture(desktop, backup) and picture_settings(desktop) == (True, 0)
            print("Native Windows wallpaper recovery: original picture, position, backup, independent choice and custom folder passed.")
        finally:
            desktop.close()
            hud.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
