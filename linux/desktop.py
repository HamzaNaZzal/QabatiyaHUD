"""GTK windows, desktop integration and the HUD refresh loop."""

from datetime import datetime
import json
from pathlib import Path
from threading import Thread
from time import time
from urllib.parse import unquote, urlparse

import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("WebKit2", "4.1")
from gi.repository import Gdk, GdkPixbuf, Gio, GLib, Gtk, WebKit2

from core.hud_engine import configured_engine
from linux.controls import Controls
from linux.services import GnomeWallpaper, PrayerAlerts, Wallpaper, check_update, gallery_dir, play_wav
from linux.session import IDENTIFIER, battery_power, diagnostics, optional_gi, power_proxy, session_kind, shell_capabilities
from linux.state import normalize

UI = Path(__file__).resolve().parent / "ui" / "index.html"


class HudWindow(Gtk.ApplicationWindow):
    def __init__(self, controller, monitor=None):
        super().__init__(application=controller.app, title="QabatiyaHUD")
        self.controller = controller
        self.monitor = monitor
        self.data = None
        self.loaded = False
        self.layer = bool(controller.layer and monitor)
        if self.layer:
            layer = controller.layer
            layer.init_for_window(self)
            layer.set_layer(self, layer.Layer.BOTTOM)
            layer.set_monitor(self, monitor)
            for edge in (layer.Edge.TOP, layer.Edge.RIGHT):
                layer.set_anchor(self, edge, True)
                layer.set_margin(self, edge, 12)

        self.view = WebKit2.WebView.new_with_context(controller.web)
        opts = self.view.get_settings()
        opts.set_hardware_acceleration_policy(WebKit2.HardwareAccelerationPolicy.NEVER)
        opts.set_enable_developer_extras(False)
        self.view.connect("load-changed", self.load_changed)
        self.view.connect("context-menu", self.context_menu)
        self.view.connect("decide-policy", self.navigation)
        self.connect("key-press-event", self.key_event)
        screen = self.get_screen()
        visual = screen.get_rgba_visual()
        if visual is not None and screen.is_composited():
            self.set_visual(visual)
            self.set_app_paintable(True)
            color = Gdk.RGBA()
            color.parse("rgba(0,0,0,0)")
            self.view.set_background_color(color)
        else:
            color = Gdk.RGBA()
            color.parse("#20242b")
            self.view.set_background_color(color)

        anchored = self.layer or (controller.kind == "x11" and controller.options["AutoLayout"])
        self.set_decorated(not anchored)
        if anchored and controller.kind == "x11":
            self.set_keep_below(True)
        if not anchored:
            header = Gtk.HeaderBar(title="QabatiyaHUD", show_close_button=True)
            button = Gtk.MenuButton()
            button.set_image(Gtk.Image.new_from_icon_name("open-menu-symbolic", Gtk.IconSize.BUTTON))
            button.set_popup(controller.controls.menu())
            self.menu_button = button
            header.pack_end(button)
            self.set_titlebar(header)
        else:
            self.menu_button = None
        self.add(self.view)
        self.view.load_uri(UI.as_uri())
        self.reposition()

    def navigation(self, _view, decision, decision_kind):
        if decision_kind in (WebKit2.PolicyDecisionType.NAVIGATION_ACTION,
                             WebKit2.PolicyDecisionType.NEW_WINDOW_ACTION):
            if decision.get_navigation_action().get_request().get_uri() != UI.as_uri():
                decision.ignore()
                return True
        return False

    def context_menu(self, _view, _menu, event, _hit):
        self.controller.controls.menu().popup_at_pointer(event)
        return True

    def key_event(self, _window, event):
        if event.keyval == Gdk.KEY_Escape:
            self.close()
            return True
        if event.keyval == Gdk.KEY_Menu:
            self.controller.controls.menu().popup_at_pointer(None)
            return True
        return False

    def load_changed(self, _view, event):
        if event == WebKit2.LoadEvent.FINISHED:
            self.loaded = True
            if self.data is not None:
                self.render(self.data)

    def render(self, data):
        self.data = data
        if self.loaded:
            self.view.evaluate_javascript(f"renderHud({json.dumps(data)})", -1)

    def reposition(self):
        scale = self.controller.options["Scale"]
        self.view.set_zoom_level(scale)
        width, height = round(686 * scale), round(790 * scale)
        if self.monitor is not None:
            area = self.monitor.get_workarea()
            width, height = min(width, area.width), min(height, area.height)
            if self.controller.kind == "x11" and self.controller.options["AutoLayout"]:
                self.move(area.x + max(0, area.width - width - 12), area.y + min(12, area.height - height))
        self.set_default_size(width, height)
        if self.get_realized():
            if self.menu_button:
                self.menu_button.set_popup(self.controller.controls.menu())
            self.resize(width, height)


class Desktop:
    def __init__(self, app, state, options):
        self.app, self.state, self.options = app, state, options
        self.display = Gdk.Display.get_default()
        self.kind = session_kind(self.display)
        layer = optional_gi("GtkLayerShell", "0.1") if self.kind == "wayland" else None
        self.layer = layer if layer is not None and layer.is_supported() else None
        self.background, self.interface = shell_capabilities(Gio)
        self.wallpaper = Wallpaper(GnomeWallpaper(self.background), state.state / "wallpaper.json") if self.background else None
        self.power = power_proxy(Gio)
        self.alerts = PrayerAlerts(state.state / "prayers.json", self.notify, self.play)
        self.controls = Controls(self)
        self.web = WebKit2.WebContext.new_ephemeral()
        self.windows = []
        self.engine = None
        self.worker = None
        self.generation = 0
        self.retry_at = 0
        self.latest = None
        self.timer = None
        self.indicator = None
        self.audio = None
        self.tint_key = None
        self.tint = 155
        self.rearranging = False
        self.monitor_signals = [
            self.display.connect(signal, self.displays_changed) for signal in ("monitor-added", "monitor-removed")
        ]

    def parent(self):
        return next((window for window in self.windows if window.get_visible()), None)

    def add_window(self, monitor=None):
        window = HudWindow(self, monitor)
        window.connect("destroy", self.closed)
        self.windows.append(window)
        if self.latest is not None:
            window.render(self.latest)
        window.show_all()

    def activate(self):
        if self.windows:
            for window in self.windows:
                window.show()
                window.present()
            return
        self.rebuild_windows()
        self.attach_indicator()
        self.tick()
        self.timer = GLib.timeout_add_seconds(5, self.tick)

    def rebuild_windows(self):
        old, self.windows = self.windows, []
        self.rearranging = True
        try:
            anchored = self.options["AutoLayout"] and (self.kind == "x11" or self.layer)
            if anchored:
                for number in range(self.display.get_n_monitors()):
                    self.add_window(self.display.get_monitor(number))
            if not self.windows:
                self.add_window()
            for window in old:
                window.destroy()
        finally:
            self.rearranging = False

    def new_manual_window(self):
        if not (self.kind == "x11" or self.layer):
            if len(self.windows) < max(2, self.display.get_n_monitors()):
                self.add_window()

    def displays_changed(self, *_):
        if self.options["AutoLayout"] and (self.kind == "x11" or self.layer):
            self.rebuild_windows()

    def closed(self, window):
        if window in self.windows:
            self.windows.remove(window)
        if not self.windows and not self.rearranging:
            self.app.quit()

    def toggle(self):
        visible = any(window.get_visible() for window in self.windows)
        for window in self.windows:
            if visible:
                window.hide()
            else:
                window.show()
                window.present()

    def attach_indicator(self):
        indicator = optional_gi("AyatanaAppIndicator3", "0.1")
        if indicator:
            if self.indicator is None:
                self.indicator = indicator.Indicator.new(
                    IDENTIFIER, "preferences-system-time-symbolic", indicator.IndicatorCategory.APPLICATION_STATUS,
                )
                self.indicator.set_status(indicator.IndicatorStatus.ACTIVE)
            self.indicator.set_menu(self.controls.menu())
        elif self.kind == "x11":
            if self.indicator is None:
                self.indicator = Gtk.StatusIcon.new_from_icon_name("preferences-system-time-symbolic")
                self.indicator.set_title("QabatiyaHUD")
                self.indicator.connect("activate", lambda *_: self.toggle())
                self.indicator.connect("popup-menu", lambda _icon, *_: self.controls.menu().popup_at_pointer(None))

    def apply_settings(self, values):
        values = normalize(values)
        # Local lookups validate before writing. Online search runs on the refresh worker.
        if not values["Online"]:
            configured_engine(values)
        old = self.options
        self.state.save(values)
        self.options = values
        self.generation += 1
        self.retry_at = 0
        self.engine = None
        if old["WallpaperEnabled"] and not values["WallpaperEnabled"]:
            self.restore_wallpaper(silent=True)
        if old["AutoLayout"] != values["AutoLayout"]:
            self.rebuild_windows()
        else:
            for window in self.windows:
                window.reposition()
        self.attach_indicator()
        self.tick()

    def notify(self, title, body):
        notice = Gio.Notification.new(title)
        notice.set_body(body)
        self.app.send_notification("prayer", notice)

    def play(self, path):
        if self.audio is None or self.audio.poll() is not None:
            self.audio = play_wav(path)

    def limited(self):
        return self.options["GamingMode"] or (self.options["BatterySaving"] and battery_power(self.power))

    def wallpaper_action(self, advance=False):
        if self.wallpaper is None:
            if advance:
                self.controls.message(self.controls.text("unavailable"), error=True)
            return
        try:
            folder = self.options["WallpaperFolder"] or gallery_dir()
            changed = self.wallpaper.tick(folder, self.options["WallpaperSeconds"],
                                          time(), advance=advance)
            if advance and not changed:
                self.controls.message(self.controls.text("failed"), error=True)
        except (OSError, ValueError, GLib.Error):
            if advance:
                self.controls.message(self.controls.text("failed"), error=True)

    def restore_wallpaper(self, silent=False):
        if self.wallpaper is None:
            if not silent:
                self.controls.message(self.controls.text("unavailable"), error=True)
            return
        try:
            self.wallpaper.recover()
            if not silent and self.options["WallpaperEnabled"]:
                self.apply_settings({**self.options, "WallpaperEnabled": False})
        except (OSError, ValueError, GLib.Error):
            if not silent:
                self.controls.message(self.controls.text("failed"), error=True)

    def appearance(self, options, limited):
        if options["Appearance"] == "auto":
            dark = self.interface is not None and self.interface.get_string("color-scheme") == "prefer-dark"
            return ("dark" if dark else "light"), self.tint
        if not limited and self.background and options["Appearance"] == "glass":
            dark = self.interface is not None and self.interface.get_string("color-scheme") == "prefer-dark"
            uri = self.background.get_string("picture-uri-dark" if dark else "picture-uri")
            if uri != self.tint_key:
                self.tint_key = uri
                path = urlparse(uri)
                if path.scheme == "file" and not path.netloc:
                    try:
                        sample = GdkPixbuf.Pixbuf.new_from_file_at_scale(unquote(path.path), 60, 36, False)
                        pixels = sample.get_pixels()
                        rgb = [sum(pixels[y*sample.get_rowstride() + x*sample.get_n_channels() + c]
                                   for y in range(sample.get_height()) for x in range(sample.get_width()//2, sample.get_width()))
                               for c in range(3)]
                        count = sample.get_height() * (sample.get_width() - sample.get_width()//2)
                        self.tint = round(sum(weight * channel for weight, channel in zip((.2126,.7152,.0722), rgb))/count)
                    except GLib.Error:
                        self.tint = 155
        return options["Appearance"], self.tint

    def tick(self):
        if time() < self.retry_at or (self.worker is not None and self.worker.is_alive()):
            return GLib.SOURCE_CONTINUE
        options = self.options.copy()
        generation, engine = self.generation, self.engine
        limited = self.limited()
        if not limited and options["WallpaperEnabled"]:
            self.wallpaper_action()
        options["Appearance"], tint = self.appearance(options, limited)

        def work():
            try:
                current = engine or configured_engine(options, limited=limited)
                when = datetime.now(current.zone)
                snapshot = current.refresh(when, limited=limited)
                values = current.display(when, options=options, limited=limited, data=snapshot)
                values["luminance"] = tint
                GLib.idle_add(self.publish, generation, (engine if limited else current), values, snapshot, when.timestamp())
            except (OSError, ValueError, KeyError, TypeError, IndexError):
                GLib.idle_add(self.publish, generation, engine, {"error": "تعذّر تحديث البيانات."}, {}, 0)

        self.worker = Thread(target=work, daemon=True)
        self.worker.start()
        return GLib.SOURCE_CONTINUE

    def publish(self, generation, engine, data, snapshot, stamp):
        if generation != self.generation:
            return GLib.SOURCE_REMOVE
        self.engine, self.latest = engine, data
        self.retry_at = time() + 30 if "error" in data else 0
        if snapshot:
            try:
                self.alerts.update(snapshot, self.options, stamp)
            except (OSError, GLib.Error):
                pass
        for window in self.windows:
            window.render(data)
        return GLib.SOURCE_REMOVE

    def check_updates(self):
        def work():
            try:
                update = check_update()
                if update:
                    label = self.controls.label("New Zorin build", "إصدار زورين جديد")
                    message = f"{label} {update}\nhttps://github.com/HamzaNazzal/QabatiyaHUD/releases"
                else:
                    message = self.controls.text("latest")
            except (OSError, ValueError, KeyError, TypeError):
                message = self.controls.text("failed")
            GLib.idle_add(self.controls.message, message)
        Thread(target=work, daemon=True).start()

    def show_diagnostics(self):
        self.controls.message(json.dumps(diagnostics(), ensure_ascii=False, indent=2))

    def stop(self):
        if self.timer is not None:
            GLib.source_remove(self.timer)
        for signal in self.monitor_signals:
            self.display.disconnect(signal)
        if self.audio is not None and self.audio.poll() is None:
            self.audio.terminate()
        self.restore_wallpaper(silent=True)


def launch(state, options):
    if not Gtk.init_check()[0]:
        raise RuntimeError("A graphical desktop session is required.")
    app = Gtk.Application(application_id=IDENTIFIER, flags=Gio.ApplicationFlags.FLAGS_NONE)
    controller = None

    def activate(_app):
        nonlocal controller
        if controller is None:
            controller = Desktop(app, state, options)
        controller.activate()

    app.connect("activate", activate)
    app.connect("shutdown", lambda _app: controller and controller.stop())
    return app.run([])
