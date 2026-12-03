"""Discover desktop capabilities without changing session settings."""

import os
from shutil import which
import sys

IDENTIFIER = "io.github.HamzaNazzal.QabatiyaHUD"
BACKGROUND = "org.gnome.desktop.background"
INTERFACE = "org.gnome.desktop.interface"


def settings(gio, schema):
    source = gio.SettingsSchemaSource.get_default()
    if source is not None and source.lookup(schema, True) is not None:
        return gio.Settings.new(schema)
    return None


def session_kind(display=None):
    if display is not None:
        kind = display.__gtype__.name
        return {"GdkX11Display": "x11", "GdkWaylandDisplay": "wayland"}.get(kind, "unknown")
    reported = os.environ.get("XDG_SESSION_TYPE")
    if reported in {"wayland", "x11"}:
        return reported
    return "wayland" if os.environ.get("WAYLAND_DISPLAY") else "x11" if os.environ.get("DISPLAY") else "headless"


def optional_gi(namespace, version):
    import gi
    from importlib import import_module
    try:
        gi.require_version(namespace, version)
        return import_module(f"gi.repository.{namespace}")
    except (ValueError, ImportError):
        return None


def shell_capabilities(gio):
    desktop = {item.lower() for item in os.environ.get("XDG_CURRENT_DESKTOP", "").split(":")}
    gnome = bool(desktop & {"gnome", "zorin", "ubuntu"})
    background = settings(gio, BACKGROUND) if gnome else None
    return background, settings(gio, INTERFACE) if gnome else None


def power_proxy(gio):
    from gi.repository import GLib
    try:
        return gio.DBusProxy.new_for_bus_sync(
            gio.BusType.SYSTEM, gio.DBusProxyFlags.DO_NOT_AUTO_START, None,
            "org.freedesktop.UPower", "/org/freedesktop/UPower", "org.freedesktop.UPower", None,
        )
    except GLib.Error:
        return None


def battery_power(proxy):
    value = proxy.get_cached_property("OnBattery") if proxy is not None else None
    return value.get_boolean() if value is not None else False


def diagnostics():
    import gi
    from gi.repository import Gio
    background, _ = shell_capabilities(Gio)
    return {
        "session": session_kind(),
        "python": ".".join(map(str, sys.version_info[:3])),
        "gtk": optional_gi("Gtk", "3.0") is not None,
        "webkit": optional_gi("WebKit2", "4.1") is not None,
        "layerShellAvailable": optional_gi("GtkLayerShell", "0.1") is not None,
        "indicatorAvailable": optional_gi("AyatanaAppIndicator3", "0.1") is not None,
        "wallpaper": background is not None,
        "audio": which("gst-play-1.0") is not None,
    }
