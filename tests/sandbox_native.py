"""Manual-install smoke test for an isolated Windows Sandbox guest only."""
from configparser import ConfigParser
import ctypes as ct
from ctypes import wintypes as wt
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile
import time
import zlib


def main():
    shared = Path(r"C:\QabatiyaTestInputs")
    results = Path(r"C:\QabatiyaTestResults")
    if os.environ.get("USERNAME") != "WDAGUtilityAccount" or not shared.is_dir():
        raise SystemExit("This smoke test must run inside the dedicated Sandbox guest.")
    repo = shared
    settings = Path(os.environ["APPDATA"]) / "Rainmeter"
    skin = Path.home() / "Documents/Rainmeter/Skins/QabatiyaHUD"
    code = skin / "@Resources/Scripts"
    exe = Path(os.environ["ProgramFiles"]) / "Rainmeter/Rainmeter.exe"
    output = results / "native-results.txt"

    def report(text):
        with output.open("a", encoding="utf-8") as target:
            target.write(text + "\n")

    shutil.copytree(repo / "windows/Skins/QabatiyaHUD", skin, dirs_exist_ok=True)
    plugins = settings / "Plugins"
    plugins.mkdir(parents=True, exist_ok=True)
    shutil.copy2(repo / "windows/RainmeterData/Plugins/FrostBehind.dll", plugins)
    ini = ConfigParser(interpolation=None)
    ini.optionxform = str
    ini.read(repo / "windows/RainmeterData/Layouts/QabatiyaHUD_Dual/Rainmeter.ini", encoding="utf-16")
    ini["Rainmeter"]["SkinPath"] = str(skin.parent) + "\\"
    ini["Rainmeter"]["Logging"] = "1"
    user = ct.WinDLL("user32")
    user.SetProcessDpiAwarenessContext(ct.c_void_p(-4))
    width, height = user.GetSystemMetrics(0), user.GetSystemMetrics(1)
    scale = min(1.0, (width-58)/1275, (height-98)/839)
    extras = ("VerseHadith", "YearDots", "Matches", "Markets")
    for side, roles in (("Monitor1", ("TopPill", "ClockWeather", "PrayerGrid", "Forecast5Day")),
                        ("CustomWidgets", extras)):
        y = 18
        for role in roles:
            section = ini["QabatiyaHUD\\" + side + "\\" + role]
            source = (skin / side / role / (role + ".ini")).read_text(encoding="utf-16")
            import re
            w = int(re.search(r"SkinWidth=\((\d+)", source)[1])
            h = int(re.search(r"SkinHeight=\((\d+)", source)[1])
            x = width-24-int(w*scale) if side == "Monitor1" else 24
            section["WindowX"], section["WindowY"] = f"{x}@0", f"{y}@0"
            y += int(h*scale)+10
    for name in ini.sections():
        if name.startswith("QabatiyaHUD\\Monitor2\\"):
            ini[name]["Active"] = "0"
    ini["Rainmeter"]["DisableAutoUpdate"] = "1"
    with (settings / "Rainmeter.ini").open("w", encoding="utf-16") as target:
        ini.write(target, space_around_delimiters=False)
    resources = code.parent
    (resources / "Runtime.inc").write_text("[Variables]\nPythonExe=" + sys.executable + "\n", encoding="utf-16")
    (resources / "Display.inc").write_text(f"[Variables]\nMonitor1Scale={scale}\nMonitor2Scale=1\nCustomScale={scale}\nMonitor1PeriodPoint={16*scale}\nMonitor2PeriodPoint=16\n", encoding="utf-16")
    (resources / "State").mkdir(exist_ok=True)
    (resources / "State/preferences.json").write_text('{"WallpaperEnabled":false}', encoding="utf-8")
    env = dict(os.environ, QABATIYAHUD_OFFLINE="1", QABATIYAHUD_NO_RAINMETER="1")
    completed = subprocess.run([sys.executable, "-B", str(code / "update_hud.py")], env=env, capture_output=True)
    report("Offline engine exit=" + str(completed.returncode) + " " + completed.stdout.decode(errors="replace").strip())
    if completed.returncode:
        report(completed.stderr.decode(errors="replace")[-1500:])
        raise SystemExit(1)
    process = subprocess.Popen([str(exe)], env=env)
    sys.path.insert(0, str(code))
    from backdrop import Desktop
    desktop = Desktop(skin)
    for _ in range(24):
        _, visible = desktop.windows()
        if len(visible) == 8:
            break
        time.sleep(.4)
    report(f"Visible actual Rainmeter widgets: {len(visible)}; guest display {width}x{height}")
    if len(visible) != 8 or process.poll() is not None:
        raise SystemExit("HUD did not fully launch")
    # Verify rectangles from the running windows, then capture the guest wallpaper/skin.
    rectangles = [row[1] for row in visible]
    for i, a in enumerate(rectangles):
        if a.left < 0 or a.right > width or a.top < 0 or a.bottom > height:
            raise SystemExit("Real window off display")
        for b in rectangles[i+1:]:
            if a.left < b.right and b.left < a.right and a.top < b.bottom and b.top < a.bottom:
                raise SystemExit("Overlapping live widgets")
    report("Live guest bounds fit, with zero overlap.")
    time.sleep(2)
    save_desktop(user, results / "single-monitor.png", width, height-52)
    report("Guest desktop screenshot saved.")
    subprocess.run(["tasklist", "/FI", "IMAGENAME eq Rainmeter.exe", "/FO", "CSV", "/NH"],
                   stdout=(results / "native-ram.csv").open("wb"), check=False)
    report("COMPLETE")


def save_desktop(user, out, width, height):
    from backdrop import bind
    gdi = ct.WinDLL("gdi32")
    dc = bind(user, "GetDC", wt.HDC, wt.HWND)(None)
    if not dc:
        raise OSError("Unable to access guest desktop.")
    release = bind(user, "ReleaseDC", ct.c_int, wt.HWND, wt.HDC)
    memory = bind(gdi, "CreateCompatibleDC", wt.HDC, wt.HDC)(dc)
    delete_dc = bind(gdi, "DeleteDC", wt.BOOL, wt.HDC)
    make = bind(gdi, "CreateCompatibleBitmap", wt.HANDLE, wt.HDC, ct.c_int, ct.c_int)
    delete = bind(gdi, "DeleteObject", wt.BOOL, wt.HANDLE)
    select = bind(gdi, "SelectObject", wt.HANDLE, wt.HDC, wt.HANDLE)
    bitmap = make(dc, width, height)
    previous = select(memory, bitmap)
    try:
        blit = bind(gdi, "BitBlt", wt.BOOL, wt.HDC, ct.c_int, ct.c_int, ct.c_int, ct.c_int,
                    wt.HDC, ct.c_int, ct.c_int, wt.DWORD)
        if not blit(memory, 0, 0, width, height, dc, 0, 0, 0x40CC0020):
            raise OSError("Guest pixel capture failed.")
        select(memory, previous)
        header = ct.create_string_buffer(struct.pack("<IiiHHIIiiII", 40, width, -height, 1, 32, 0, 0, 0, 0, 0, 0))
        pixels = ct.create_string_buffer(width*height*4)
        get_bits = bind(gdi, "GetDIBits", ct.c_int, wt.HDC, wt.HANDLE, wt.UINT, wt.UINT,
                        ct.c_void_p, ct.c_void_p, wt.UINT)
        if get_bits(memory, bitmap, 0, height, pixels, header, 0) != height:
            raise OSError("Guest pixel extraction failed.")
        def chunk(name, data):
            return struct.pack(">I", len(data)) + name + data + struct.pack(">I", zlib.crc32(name + data))
        source = pixels.raw
        rows = []
        for j in range(height):
            bgr = source[j*width*4:(j+1)*width*4]
            rgb = bytearray(width*3)
            rgb[0::3], rgb[1::3], rgb[2::3] = bgr[2::4], bgr[1::4], bgr[0::4]
            rows.append(b"\0"+rgb)
        out.write_bytes(b"\x89PNG\r\n\x1a\n" +
                        chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)) +
                        chunk(b"IDAT", zlib.compress(b"".join(rows))) + chunk(b"IEND", b""))
    finally:
        select(memory, previous)
        delete(bitmap)
        delete_dc(memory)
        release(None, dc)


if __name__ == "__main__":
    main()
