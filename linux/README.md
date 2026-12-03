# QabatiyaHUD for Zorin OS

[العربية](README.ar.md)

QabatiyaHUD is a native GTK desktop HUD with Arabic Liquid Glass cards.
It shows the local clock, Gregorian and Hijri dates, Ramadan progress, prayer
times, Adhan and Iqamah countdowns, and a five-day forecast.

## Install and open

Use Zorin OS 18 or an Ubuntu 24.04 desktop with GTK 3 and WebKitGTK 4.1. Download
the Zorin `.deb` and its checksum from
[GitHub Releases](https://github.com/HamzaNazzal/QabatiyaHUD/releases). In the
download folder, verify and install the named package.

```sh
sha256sum --check qabatiya-hud-zorin-0.1.0-beta.1-all.deb.sha256
sudo apt install ./qabatiya-hud-zorin-0.1.0-beta.1-all.deb
```

Open **QabatiyaHUD** from the app menu or run `qabatiya-hud`. Use the window menu,
right-click on an anchored HUD, or open the tray menu on desktops that show
AppIndicators. The menu provides settings, refresh, next wallpaper, recovery,
update checking and diagnostics. The app launcher also works on desktops
without tray support.

## Desktop and data settings

- **Language and style** selects Arabic or English controls, city, prayer
  calculation method, card scale, theme, and optional start at login. The HUD retains its Arabic layout.
- **Online** opts in to weather, prayer tables, city lookup, and enabled
  optional feeds. Custom city search sends the entered city to Open-Meteo.
  Offline mode uses the local solar calculation and any existing cached data.
- **Optional widgets** offers verse and hadith, year progress, football
  fixtures and markets. Market and sports availability depends on the feeds.
- **Notifications** sends Adhan and Iqamah alerts while the HUD is running.
  Select a local WAV file to play audio at Adhan. Desktop notification and
  sound volume preferences apply.
- **Wallpaper** rotates images from a folder you select and synchronizes
  GNOME’s light and dark backgrounds. Rotation pauses after an external
  wallpaper change. Choose **Next wallpaper** to resume it. Quit the HUD
  or select **Restore previous wallpaper** to recover the saved background.
- **Gaming mode** and **Save power on battery** pause background rotation
  and online refreshes. Prayer calculations, countdowns and alerts continue.
- **Backup** exports portable preferences as JSON and imports them after
  validation. City and local paths stay in the user’s private settings.

X11 and Wayland compositors with layer-shell support use per-monitor placement.
On Zorin’s GNOME Wayland session, use **Open another monitor window** and move it
with the desktop’s window controls. GNOME controls placement and live blur.
Cards use the same RTL ordering, Arabic typography, gold accents and
translucent styling with a compositor-independent glass fallback.

Download the checked wallpaper collection with `qabatiya-hud --fetch-wallpapers`. A blank wallpaper folder uses this collection when rotation is enabled.

## Recovery and removal

Quit QabatiyaHUD before removal. If the app exited unexpectedly during wallpaper
rotation, run its recovery command before uninstalling.

```sh
qabatiya-hud --restore-wallpaper
sudo apt remove qabatiya-hud
```

The package leaves per-user settings and caches under the XDG config, state
and cache directories. To check the active session and feature availability,
run `qabatiya-hud --diagnostics`. The report contains capability flags and
a Python version. **Check for Zorin updates** opens version information only;
installation and updates use the package manager.

## Develop and package

Run commands from the repository root with the same GTK dependencies.

```sh
/usr/bin/python3 -B -m linux.qabatiya_hud
python3 -B -m unittest discover -s tests -v
python3 -B scripts/package_zorin.py --commit HEAD --output dist
```

The build uses only files in the selected commit. Follow the privacy checks in
the repository’s contribution guide before sharing source or packages.
