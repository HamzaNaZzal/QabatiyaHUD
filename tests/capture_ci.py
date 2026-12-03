"""Check live Rainmeter window placement on an isolated GitHub-hosted Windows runner."""
import os
from pathlib import Path
import subprocess
import sys
import time

if os.environ.get("GITHUB_ACTIONS") != "true" or os.environ.get("RUNNER_ENVIRONMENT") != "github-hosted":
    raise SystemExit("This probe must run on a disposable GitHub-hosted runner.")
exe, skin, package_windows = map(Path, sys.argv[1:])
sys.path.insert(0, str(skin / "@Resources/Scripts"))
from backdrop import Desktop

process = subprocess.Popen([str(exe)], env=dict(os.environ, QABATIYAHUD_OFFLINE="1"))
try:
    desktop = Desktop(skin)
    user = desktop.user
    for _ in range(16):
        _, visible = desktop.windows()
        if len(visible) >= 8 or process.poll() is not None:
            break
        time.sleep(.35)
    w, h = user.GetSystemMetrics(0), user.GetSystemMetrics(1)
    print(f"Live CI desktop probe: {len(visible)} HUD windows, primary bounds {w}x{h}.")
    def pill(widgets):
        return next(((area.left, area.top, area.right) for key, area, _ in widgets
                     if key == "widgetmonitor1toppill"), None)

    previous = pill(visible)
    if previous is None:
        raise RuntimeError("The primary countdown pill did not launch.")
    subprocess.run(["powershell.exe", "-NoProfile", "-File", str(Path(__file__).with_name("test_layout_guest.ps1")),
                    "-WindowsFolder", str(package_windows)], check=True, timeout=25)
    for _ in range(16):
        _, visible = desktop.windows()
        current = pill(visible)
        if current is not None and current != previous:
            print("Live layout test: Rainmeter moved or resized the primary countdown pill.")
            break
        time.sleep(.35)
    else:
        raise RuntimeError("Rainmeter did not reposition the primary countdown pill.")
finally:
    if process.poll() is None:
        subprocess.run([str(exe), "!Quit"], capture_output=True, timeout=8)
        process.wait(timeout=10)
