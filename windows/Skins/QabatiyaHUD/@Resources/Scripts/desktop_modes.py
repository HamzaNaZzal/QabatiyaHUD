"""Opt-in presentation and power controls, shared by both updater loops."""
import ctypes as ct
import sys


class PowerStatus(ct.Structure):
    _fields_ = [("ac", ct.c_ubyte), ("battery", ct.c_ubyte),
                ("percent", ct.c_ubyte), ("saver", ct.c_ubyte),
                ("remaining", ct.c_uint32), ("full", ct.c_uint32)]


def battery_power():
    if sys.platform != "win32":
        return False
    status = PowerStatus()
    return bool(ct.windll.kernel32.GetSystemPowerStatus(ct.byref(status)) and status.ac == 0
                and status.battery != 255 and not status.battery & 128)


def low_activity(preferences, on_battery=battery_power):
    return preferences["GamingMode"] or (preferences["BatterySaving"] and on_battery())


def effective_appearance(preference):
    if preference != "auto":
        return preference
    if sys.platform != "win32":
        return "glass"
    import winreg

    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize") as key:
            return "light" if winreg.QueryValueEx(key, "AppsUseLightTheme")[0] else "dark"
    except OSError:
        return "glass"
