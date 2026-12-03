"""Launch GTK, verify the WebKit view and settings, then close the application."""

import argparse
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from linux.desktop import Desktop, Gio, GLib, Gtk
from linux.state import UserState, normalize


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--screenshot", type=Path, help="Write a local WebKit-only PNG for appearance review.")
    args = parser.parse_args()
    observed = []
    controller = None

    with TemporaryDirectory() as directory:
        root = Path(directory)
        state = UserState(root / "config", root / "state")
        app = Gtk.Application(application_id="io.github.QabatiyaHUD.DisplayTest",
                              flags=Gio.ApplicationFlags.NON_UNIQUE)

        def activate(_app):
            nonlocal controller
            options = normalize({"Widgets": ["year", "verse", "matches", "markets"]})
            controller = Desktop(app, state, options)
            controller.activate()
            if controller.kind == "wayland" and not controller.layer and controller.display.get_n_monitors() > 1:
                controller.new_manual_window()
            GLib.timeout_add(300, check_view)
            GLib.timeout_add_seconds(14, finish, False)

        def finish(success):
            observed.append(success)
            app.quit()
            return GLib.SOURCE_REMOVE

        def screenshot(view, result, _data):
            surface = view.get_snapshot_finish(result)
            surface.write_to_png(str(args.screenshot))
            finish(True)

        def dismiss():
            for dialog in Gtk.Window.list_toplevels():
                if isinstance(dialog, Gtk.Dialog) and dialog.get_visible():
                    dialog.response(Gtk.ResponseType.CANCEL)
                    observed.append("settings opened")
                    return GLib.SOURCE_REMOVE
            return GLib.SOURCE_CONTINUE

        def rendered(view, result, _data):
            if observed:
                return
            value = view.evaluate_javascript_finish(result)
            if not value.to_boolean():
                return
            expected = controller.display.get_n_monitors()
            if (controller.kind == "x11" or controller.layer) and len(controller.windows) != expected:
                finish(False)
                return
            if controller.kind == "wayland" and not controller.layer and expected > 1 and len(controller.windows) != 2:
                finish(False)
                return
            GLib.timeout_add(100, dismiss)
            controller.controls.preferences()
            if args.screenshot:
                from gi.repository import WebKit2
                view.get_snapshot(WebKit2.SnapshotRegion.VISIBLE, WebKit2.SnapshotOptions.NONE,
                                  None, screenshot, None)
            else:
                finish(True)

        def check_view():
            if observed:
                return GLib.SOURCE_REMOVE
            window = controller.parent()
            if window is not None and window.loaded:
                code = """document.querySelectorAll('#prayers li').length === 6
                 && document.querySelectorAll('#forecast li').length === 5
                 && document.querySelectorAll('#optional section').length === 4
                 && document.documentElement.dir === 'rtl'
                 && /[\u0660-\u0669]/.test(document.querySelector('#clock').textContent)"""
                window.view.evaluate_javascript(code, -1, None, None, None, rendered, None)
            return GLib.SOURCE_CONTINUE

        app.connect("activate", activate)
        app.connect("shutdown", lambda _: controller and controller.stop())
        exit_code = app.run([])
    if exit_code or observed != ["settings opened", True]:
        raise SystemExit("Native UI smoke check failed.")
    print("Verified native launch, RTL render, prayer, forecast, optional widgets and the settings dialog.")


if __name__ == "__main__":
    main()
