"""Optional screenshot probe for an isolated GitHub-hosted Windows runner."""
import os
from pathlib import Path
import subprocess
import sys
import time

from sandbox_native import save_desktop

if os.environ.get("GITHUB_ACTIONS") != "true" or os.environ.get("RUNNER_ENVIRONMENT") != "github-hosted":
    raise SystemExit("This probe must run on a disposable GitHub-hosted runner.")
exe, skin, output = map(Path, sys.argv[1:])
sys.path.insert(0, str(skin / "@Resources/Scripts"))
from backdrop import Desktop

process = subprocess.Popen([str(exe)], env=dict(os.environ, QABATIYAHUD_OFFLINE="1"))
try:
    desktop = Desktop(skin)
    user = desktop.user
    for _ in range(16):
        windows, visible = desktop.windows()
        if len(visible) >= 8 or process.poll() is not None:
            break
        time.sleep(.35)
    w, h = user.GetSystemMetrics(0), user.GetSystemMetrics(1)
    print(f"Live CI desktop probe: {len(visible)} HUD windows, primary bounds {w}x{h}.")
    if len(visible) >= 8:
        other = [area for _, area, is_hud in windows
                 if not is_hud and area.left < w and area.right > 0 and area.top < h-52 and area.bottom > 0]
        if not other:
            save_desktop(user, output, w, h-52)
            print("Captured actual CI HUD without overlapping application windows.")
        else:
            print("CI screenshot skipped because other windows intersected the crop.")
finally:
    if process.poll() is None:
        subprocess.run([str(exe), "!Quit"], capture_output=True, timeout=8)
        process.wait(timeout=10)
