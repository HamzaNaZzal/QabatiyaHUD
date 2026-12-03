"""Sample isolated backdrop pixels and publish per-skin Rainmeter colors."""
import ctypes as ct
from ctypes import wintypes as wt
from pathlib import Path
import re
import time

from extras import wallpaper_sample

SHELL_SURFACES = {"Progman", "WorkerW"}


def luminance(red, green, blue):
    return round(.2126*red + .7152*green + .0722*blue)


def contains(rect, x, y):
    return rect.left <= x < rect.right and rect.top <= y < rect.bottom


def grid(rect):
    w, h = rect.right - rect.left, rect.bottom - rect.top
    return [(rect.left + int(w*x), rect.top + int(h*y))
            for y in (.17, .39, .61, .83) for x in (.14, .38, .62, .86)]


def bind(lib, name, result, *args):
    function = getattr(lib, name)
    function.restype = result
    function.argtypes = args
    return function


class Desktop:
    def __init__(self, skin_root):
        self.skin_root = str(skin_root).casefold() + "\\"
        self.user = ct.WinDLL("user32")
        self.dwm = ct.WinDLL("dwmapi")
        self.user.SetProcessDpiAwarenessContext(ct.c_void_p(-4))
        self.callback = ct.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
        self.enum = bind(self.user, "EnumWindows", wt.BOOL, self.callback, wt.LPARAM)
        self.visible = bind(self.user, "IsWindowVisible", wt.BOOL, wt.HWND)
        self.iconic = bind(self.user, "IsIconic", wt.BOOL, wt.HWND)
        self.rect = bind(self.user, "GetWindowRect", wt.BOOL, wt.HWND, ct.POINTER(wt.RECT))
        self.name = bind(self.user, "GetClassNameW", ct.c_int, wt.HWND, wt.LPWSTR, ct.c_int)
        self.title = bind(self.user, "GetWindowTextW", ct.c_int, wt.HWND, wt.LPWSTR, ct.c_int)
        self.dc = bind(self.user, "GetDC", wt.HDC, wt.HWND)
        self.release = bind(self.user, "ReleaseDC", ct.c_int, wt.HWND, wt.HDC)
        self.pixel = bind(ct.WinDLL("gdi32"), "GetPixel", wt.DWORD, wt.HDC, ct.c_int, ct.c_int)
        self.attribute = bind(self.dwm, "DwmGetWindowAttribute", ct.c_long,
                              wt.HWND, wt.DWORD, ct.c_void_p, wt.DWORD)

    def windows(self):
        ordered, widgets = [], []

        @self.callback
        def collect(hwnd, _):
            if not self.visible(hwnd) or self.iconic(hwnd):
                return True
            kind = ct.create_unicode_buffer(100)
            self.name(hwnd, kind, len(kind))
            if kind.value in SHELL_SURFACES:
                return True
            cloaked = wt.DWORD()
            if self.attribute(hwnd, 14, ct.byref(cloaked), ct.sizeof(cloaked)) == 0 and cloaked.value:
                return True
            area = wt.RECT()
            hud = kind.value == "RainmeterMeterWindow"
            if not hud and self.attribute(hwnd, 9, ct.byref(area), ct.sizeof(area)) == 0:
                pass
            elif not self.rect(hwnd, ct.byref(area)):
                return True
            if area.right <= area.left or area.bottom <= area.top:
                return True
            ordered.append((hwnd, area, hud))
            if hud:
                title = ct.create_unicode_buffer(1024)
                self.title(hwnd, title, len(title))
                path = title.value.casefold()
                if path.startswith(self.skin_root):
                    config = path[len(self.skin_root):].rsplit("\\", 1)[0]
                    if config.startswith(("monitor1\\", "monitor2\\", "customwidgets\\")):
                        key = "widget" + re.sub(r"[^a-z0-9]", "", config)
                        zone = "Left" if config.endswith("prayergrid") else "Right" if config.endswith("clockweather") else "Center"
                        widgets.append((key, area, zone))
            return True

        self.enum(collect, 0)
        return ordered, widgets

    def sample(self, wallpaper):
        windows, widgets = self.windows()
        dc = self.dc(None)
        if not dc:
            return {}

        def stack(x, y):
            return (row for row in windows if contains(row[1], x, y))

        def pixel(x, y):
            value = self.pixel(dc, x, y)
            if value == 0xffffffff:
                return None
            return luminance(value & 255, value >> 8 & 255, value >> 16 & 255)

        def app_pixel(x, y):
            layers = stack(x, y)
            top = next(layers, None)
            if top is None:
                return None
            if not top[2]:
                return pixel(x, y)
            underlying = next((row for row in layers if not row[2]), None)
            if underlying is None:
                return None
            # Read an exposed pixel of the same app when a HUD skin covers this point.
            for distance in (24, 56, 112, 220):
                for dx, dy in ((0, -distance), (0, distance), (-distance, 0), (distance, 0)):
                    a, b = x+dx, y+dy
                    if contains(underlying[1], a, b):
                        front = next(stack(a, b), None)
                        if front and front[0] == underlying[0]:
                            value = pixel(a, b)
                            if value is not None:
                                return value
            return None

        try:
            result = {}
            for key, area, zone in widgets:
                values = []
                apps = 0
                for x, y in grid(area):
                    value = app_pixel(x, y)
                    if value is not None:
                        apps += 1
                    else:
                        value = wallpaper.pixel(x, y, zone)
                    values.append(value)
                values.sort()
                # Trim extremes so a few high-contrast elements cannot flip the entire widget.
                trimmed = values[2:-2]
                result[key] = (round(sum(trimmed)/len(trimmed)), apps)
            return result
        finally:
            self.release(None, dc)


class GUID(ct.Structure):
    _fields_ = [("bytes", ct.c_ubyte * 16)]

    def __init__(self, value):
        from uuid import UUID
        super().__init__((ct.c_ubyte * 16).from_buffer_copy(UUID(value).bytes_le))


class Wallpaper:
    """Sample individual wallpaper-file pixels, taking monitor placement into account."""
    def __init__(self, resources, load_json, save_cache):
        self.resources, self.load_json, self.save_cache = resources, load_json, save_cache
        self.shell = ct.WinDLL("ole32")
        self.com = ct.c_void_p()
        self.initialized = self.shell.CoInitializeEx(None, 2) in (0, 1)
        clsid = GUID("C2CF3110-460E-4FC1-B9D0-8A1C0C9CC4BD")
        iid = GUID("B92B56A9-8B55-4E14-9A89-0199BBB6F93B")
        create = bind(self.shell, "CoCreateInstance", ct.c_long, ct.POINTER(GUID), ct.c_void_p,
                      wt.DWORD, ct.POINTER(GUID), ct.POINTER(ct.c_void_p))
        create(ct.byref(clsid), None, 1|4, ct.byref(iid), ct.byref(self.com))
        self.free = bind(self.shell, "CoTaskMemFree", None, ct.c_void_p)

        class Startup(ct.Structure):
            _fields_ = [("version", ct.c_uint), ("callback", ct.c_void_p),
                        ("background", wt.BOOL), ("codecs", wt.BOOL)]

        self.gdi = ct.WinDLL("gdiplus")
        self.token = ct.c_size_t()
        if self.gdi.GdiplusStartup(ct.byref(self.token), ct.byref(Startup(1, None, 0, 0)), None):
            self.close_com()
            raise OSError("GDI+ initialization failed")
        self.open = bind(self.gdi, "GdipCreateBitmapFromFile", ct.c_int, wt.LPCWSTR, ct.POINTER(ct.c_void_p))
        self.width = bind(self.gdi, "GdipGetImageWidth", ct.c_int, ct.c_void_p, ct.POINTER(ct.c_uint))
        self.height = bind(self.gdi, "GdipGetImageHeight", ct.c_int, ct.c_void_p, ct.POINTER(ct.c_uint))
        self.read = bind(self.gdi, "GdipBitmapGetPixel", ct.c_int, ct.c_void_p, ct.c_int, ct.c_int, ct.POINTER(wt.DWORD))
        self.dispose = bind(self.gdi, "GdipDisposeImage", ct.c_int, ct.c_void_p)
        self.images, self.monitors, self.fallback, self.position = {}, [], {}, 4
        self.background = 104

    def method(self, index, result, *args):
        table = ct.cast(self.com, ct.POINTER(ct.POINTER(ct.c_void_p))).contents
        return ct.WINFUNCTYPE(result, ct.c_void_p, *args)(table[index])

    def close_com(self):
        if self.com:
            self.method(2, wt.ULONG)(self.com)
        if self.initialized:
            self.shell.CoUninitialize()

    def close(self):
        for ptr, _, _, _ in self.images.values():
            self.dispose(ptr)
        self.gdi.GdiplusShutdown(self.token)
        self.close_com()

    def refresh(self):
        if not self.com:
            self.fallback = wallpaper_sample(self.resources, self.load_json, self.save_cache)
            return
        get_wallpaper = self.method(4, ct.c_long, wt.LPCWSTR, ct.POINTER(ct.c_void_p))
        get_id = self.method(5, ct.c_long, wt.UINT, ct.POINTER(ct.c_void_p))
        get_count = self.method(6, ct.c_long, ct.POINTER(wt.UINT))
        get_rect = self.method(7, ct.c_long, wt.LPCWSTR, ct.POINTER(wt.RECT))
        get_color = self.method(9, ct.c_long, ct.POINTER(wt.DWORD))
        get_mode = self.method(11, ct.c_long, ct.POINTER(wt.UINT))
        count, mode, color = wt.UINT(), wt.UINT(), wt.DWORD()
        if get_mode(self.com, ct.byref(mode)) == 0:
            self.position = mode.value
        if get_color(self.com, ct.byref(color)) == 0:
            value = color.value
            self.background = luminance(value & 255, value >> 8 & 255, value >> 16 & 255)
        if get_count(self.com, ct.byref(count)) < 0:
            self.fallback = wallpaper_sample(self.resources, self.load_json, self.save_cache)
            return
        monitors, used = [], set()
        for index in range(count.value):
            monitor = ct.c_void_p()
            if get_id(self.com, index, ct.byref(monitor)) < 0 or not monitor:
                continue
            try:
                identity = ct.wstring_at(monitor)
                area, filename = wt.RECT(), ct.c_void_p()
                if get_rect(self.com, identity, ct.byref(area)) < 0:
                    continue
                status = get_wallpaper(self.com, identity, ct.byref(filename))
                try:
                    path = ct.wstring_at(filename) if filename and status >= 0 else ""
                finally:
                    if filename:
                        self.free(filename)
                if path:
                    used.add(path)
                    try:
                        stat = Path(path).stat()
                        signature = (stat.st_size, stat.st_mtime_ns)
                    except OSError:
                        signature = None
                    cached = self.images.get(path)
                    if cached and cached[3] != signature:
                        self.dispose(self.images.pop(path)[0])
                    if signature and path not in self.images:
                        image, width, height = ct.c_void_p(), ct.c_uint(), ct.c_uint()
                        if self.open(path, ct.byref(image)) == 0:
                            self.width(image, ct.byref(width))
                            self.height(image, ct.byref(height))
                            if width.value and height.value:
                                self.images[path] = image, width.value, height.value, signature
                            else:
                                self.dispose(image)
                monitors.append((area, path))
            finally:
                self.free(monitor)
        for path in self.images.keys() - used:
            self.dispose(self.images.pop(path)[0])
        self.monitors = monitors
        if not monitors or any(path and path not in self.images for _, path in monitors):
            self.fallback = wallpaper_sample(self.resources, self.load_json, self.save_cache)

    def pixel(self, x, y, zone):
        for area, path in self.monitors:
            if not contains(area, x, y):
                continue
            if not path:
                return self.background
            if path not in self.images:
                break
            image, w, h, _ = self.images[path]
            if self.position == 5:  # Span across the virtual desktop.
                all_rects = [bounds for bounds, _ in self.monitors]
                area = wt.RECT(min(r.left for r in all_rects), min(r.top for r in all_rects),
                               max(r.right for r in all_rects), max(r.bottom for r in all_rects))
            dw, dh = area.right-area.left, area.bottom-area.top
            px, py = x-area.left, y-area.top
            if self.position in (2, 5):
                ix, iy = int(px*w/dw), int(py*h/dh)
            elif self.position == 1:
                ix, iy = px % w, py % h
            else:
                scale = min(dw/w, dh/h) if self.position == 3 else max(dw/w, dh/h) if self.position == 4 else 1
                ix = int((px-dw/2)/scale + w/2)
                iy = int((py-dh/2)/scale + h/2)
            if not (0 <= ix < w and 0 <= iy < h):
                return self.background
            value = wt.DWORD()
            if self.read(image, ix, iy, ct.byref(value)) == 0:
                rgb = value.value
                return luminance(rgb >> 16 & 255, rgb >> 8 & 255, rgb & 255)
            break
        return self.fallback.get(zone, 104)


def run_sampler(resources, write, load_json, save_cache, palette, once=False):
    resources = Path(resources)
    target = resources / "State" / "live_glass.inc"
    desktop = Desktop(resources.parent)
    wallpaper = Wallpaper(resources, load_json, save_cache)
    previous, blends, last, refresh_at = {}, {}, "", 0.0
    try:
        while True:
            start = time.monotonic()
            if start >= refresh_at:
                wallpaper.refresh()
                refresh_at = start + 4
            samples = desktop.sample(wallpaper)
            previous = {k: previous[k] for k in samples.keys() & previous.keys()}
            blends = {k: blends[k] for k in samples.keys() & blends.keys()}
            lines = ["[Variables]"]
            for key, (raw, apps) in sorted(samples.items()):
                estimate = round(raw*.72 + previous.get(key, raw)*.28)
                previous[key] = estimate
                desired = int(estimate > 155)
                blend = desired*.65 + blends.get(key, desired)*.35
                if abs(blend-desired) < .04:
                    blend = desired
                blends[key] = blend
                colors = palette(estimate, blend)
                colors.update(Luminance=estimate, AppSamples=apps)
                lines.extend(f"{key}{item}={value}" for item, value in colors.items())
            output = "\n".join(lines) + "\n"
            if output != last:
                try:
                    written = write(target, output, "utf-16")
                except OSError as error:
                    if once:
                        raise
                    print(f"Glass snapshot write delayed: {error}", flush=True)
                else:
                    if written is not False:
                        last = output
            if once:
                print(f"Glass: {len(samples)} widget(s), {sum(apps for _, apps in samples.values())} desktop app points")
                return
            time.sleep(max(.1, 1.25 - (time.monotonic() - start)))
    finally:
        wallpaper.close()
