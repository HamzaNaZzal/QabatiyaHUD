"""Start QabatiyaHUD or use its command-line diagnostics and recovery tools."""

import argparse
import json
import sys
from subprocess import TimeoutExpired

from core.hud_engine import configured_engine
from linux.services import GnomeWallpaper, VERSION, Wallpaper, fetch_gallery
from linux.state import UserState, normalize


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--city", help="Override the configured city for this run.")
    parser.add_argument("--online", action="store_true", help="Enable online data for this run.")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--snapshot", action="store_true", help="Print a JSON snapshot and exit.")
    mode.add_argument("--diagnostics", action="store_true", help="Print privacy-safe capability checks.")
    mode.add_argument("--restore-wallpaper", action="store_true", help="Restore the wallpaper if the HUD still owns it.")
    mode.add_argument("--fetch-wallpapers", action="store_true", help="Download the pinned wallpaper collection.")
    mode.add_argument("--version", action="version", version=VERSION)
    args = parser.parse_args()
    try:
        state = UserState()
        if args.fetch_wallpapers:
            fetch_gallery()
            print("The verified wallpaper collection is ready.")
            return 0
        if args.diagnostics:
            from linux.session import diagnostics
            print(json.dumps(diagnostics(), indent=2))
            return 0
        if args.restore_wallpaper:
            from gi.repository import Gio
            from linux.session import shell_capabilities
            background, _ = shell_capabilities(Gio)
            if background is None:
                print("The desktop wallpaper service is unavailable.", file=sys.stderr)
                return 1
            Wallpaper(GnomeWallpaper(background), state.state / "wallpaper.json").recover()
            try:
                settings = state.load()
            except ValueError:
                return 0
            if settings["WallpaperEnabled"]:
                state.save({**settings, "WallpaperEnabled": False})
            return 0

        try:
            options = state.load()
        except ValueError:
            options = normalize({})
            print("Stored settings could not be read. Defaults are active until settings are saved.",
                  file=sys.stderr)
        if args.city is not None:
            options["City"] = args.city
        if args.online:
            options["Online"] = True
        options = normalize(options)
        if args.snapshot:
            print(json.dumps(configured_engine(options).display(options=options), ensure_ascii=False))
            return 0
        from linux.desktop import launch
        return launch(state, options)
    except ImportError:
        print("The desktop requires PyGObject, GTK 3 and WebKitGTK 4.1.", file=sys.stderr)
    except (OSError, RuntimeError, ValueError, KeyError, TypeError, TimeoutExpired):
        print("QabatiyaHUD could not complete the operation. Check its settings or run diagnostics.", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
