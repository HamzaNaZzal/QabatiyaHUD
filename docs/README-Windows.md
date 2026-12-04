# QabatiyaHUD for Windows: detailed guide

[Beginner installation page](../README.md) · [العربية](README-Windows.ar.md)

This page contains optional technical instructions. Most users should use the four-step installer in the main README.

## Requirements and automatic setup

QabatiyaHUD targets Windows 10 or 11 x64, Rainmeter x64, and Python 3.9 or newer. The setup package can download pinned Rainmeter and Python installers and checks their SHA-256 values before use. Rainmeter may need administrator approval for system-wide installation. Setup stops if required permissions are unavailable. Do not turn off Windows security or change script policy to continue.

The setup fetches 85 wallpaper images and checks them. With Python and Rainmeter present, the HUD can start offline using its bundled prayer seed and solar estimate. Weather and other online feeds may be unavailable or out of date.

## Installer steps

1. Download `QabatiyaHUD-v0.2.0-beta-windows.zip` from [the Windows release](https://github.com/HamzaNazzal/QabatiyaHUD/releases/tag/v0.2.0-beta).
2. Download the matching `.sha256` file. Run `Get-FileHash .\QabatiyaHUD-v0.2.0-beta-windows.zip -Algorithm SHA256` in PowerShell from the download folder. Compare the hash with the first field of the checksum file. If they differ, discard the ZIP. Extract the verified ZIP.
3. Double-click `Install-Windows.cmd` and follow the bilingual wizard. For a managed existing installation, the wizard preserves widget positions unless you select a layout reset.
4. Open `Settings-Windows.cmd` for preferences or `Tray-Windows.cmd` for tray controls. `Uninstall-Windows.cmd` removes the managed HUD.

The installer uses Windows' normal approval prompts for components that need system access. If an organization or device manager blocks the installation, ask that administrator for help.

## Manual installation

Manual installation is for experienced users. It does not create the installer's ownership record; remove a manual installation manually.

1. Install [Rainmeter x64](https://www.rainmeter.net/) and [Python for Windows](https://www.python.org/downloads/windows/). Start Rainmeter once, then exit it using the tray menu.
2. Copy `windows/Skins/QabatiyaHUD` into `%USERPROFILE%\Documents\Rainmeter\Skins` or your Rainmeter skin directory. If not already installed, copy `FrostBehind.dll` from `windows/RainmeterData/Plugins` to `%APPDATA%\Rainmeter\Plugins`.
3. Copy `windows/RainmeterData/Layouts/QabatiyaHUD_Dual` to `%APPDATA%\Rainmeter\Layouts`. Update `%USERPROFILE%` in the layout INI to the account's actual path, preserving UTF-16 LE with BOM encoding.
4. Set the full Python executable path in `PythonExe` in the installed `@Resources/Runtime.inc`. To fetch wallpapers, run `python wallpapers/fetch_wallpapers.py` from the extracted package.
5. For offline initialization with the current wallpaper, set `WallpaperEnabled` to `false` in `@Resources/State/preferences.json`, then run the installed `@Resources/Scripts/update_hud.py` with `QABATIYAHUD_OFFLINE=1` in its environment.
6. Start Rainmeter. On one monitor, enable Controller, Monitor1, and any desired optional skins. On two monitors, use the named layout in **Manage → Layouts**, then save a layout after adjusting positions. Automated setup calculates positions for you.

## Settings and controls

- Open `Settings-Windows.cmd` for language, city, prayer method, appearance, desktop, reminders, and power preferences.
- Click the weather line to enter a city. Right-click the clock or prayer grid for city presets. Select **تغيير الخلفية الآن** to advance the supported picture background.
- In **Desktop → Arrange now**, choose a display size and recalculate positions. The tray's **Auto-arrange** detects display work-area changes while it is open and arranges the first two displays. Use **Window positioning** to open Rainmeter Manage for manual placement. Close the tray or turn off auto-arrange to keep manual positions when connecting displays.
- Under **Reminders & power**, choose a local WAV file for Adhan audio or enable prayer notifications. Visual notifications require the tray and follow Windows notification preferences.
- **Gaming mode** stays on until disabled. **Save power on battery** activates on battery power. Both pause desktop sampling and automatic wallpaper rotation, use cached optional feeds, and leave the clock, prayers, and weather active.
- The **Desktop** tab accepts a local folder of JPEG, PNG, or BMP images. Wallpaper rotation needs a supported picture backup created by setup. Setup preserves slideshows, Spotlight, and backgrounds that cannot be safely restored. It backs up a standard shared picture before changing it and preserves unrelated Rainmeter settings, skins, and startup shortcuts.
- **Tools** imports and exports preferences as JSON, including configured local file paths. Import previews the values for you to save. Exports omit widget positions, city, caches, and wallpaper backups.
- **Check for updates** contacts GitHub only when requested. It shows a release link when available; you choose when to download and install.
- Optional skins can be toggled in **Rainmeter → Manage → Skins → QabatiyaHUD → CustomWidgets**. Edit `@Resources/Variables.inc` in UTF-16 LE with BOM to change `VerseMode` or set `MatchTeams` to club names or IDs separated by `|`.

## Command-line options

`Restore-Windows.cmd` is intended for scripted or unattended setup. Optional arguments include `-Language ar`, `-Language en`, `-NoStartup`, `-KeepWallpaper`, `-Offline`, `-InstallSkill`, and `-DependencyDirectory <folder>`. Use `-ResetLayout` only when you want setup to reset saved widget positions. For plain-text diagnostic output, run `Diagnose-Windows.cmd -Text`.

These options are optional. `Install-Windows.cmd` is the recommended route for normal installation. Do not change Windows security policy to run the scripts.

## Removal and recovery

Run `Uninstall-Windows.cmd` from the extracted package. It unloads managed HUD sections and restores earlier settings where possible. It leaves shared dependencies, downloaded images, unrelated files, and later edits intact. Reports and backups are stored under `%LOCALAPPDATA%\QabatiyaHUD`.

Interrupted setup records a journal. The next setup or uninstall attempts recovery. A manual installation has no ownership record and must be removed manually.

## Troubleshooting

- **Setup did not complete:** check the log under `%LOCALAPPDATA%\QabatiyaHUD`. Keep the extracted files and run setup again so recovery can finish.
- **A widget is off screen:** run setup again after changing display count or resolution. With one monitor, use Monitor1 only.
- **Wallpaper did not change:** pause wallpaper programs such as Lively. The integration supports a standard picture wallpaper; slideshows and Spotlight are preserved.
- **Prayer times differ:** check the city and calculation method in Settings. The offline solar estimate can differ from the local authority, especially at high latitudes.
- **Weather or sports are missing:** check the city and internet connection. Free data sources may have incomplete coverage.
- **Blur is missing:** use x64 Rainmeter with FrostBehind installed and Windows transparency effects enabled. Blur strength depends on Windows composition settings.

See [security notes](../SECURITY.md), [beta release notes](../RELEASE.md), and the [test report](../FINAL_REPORT.md).
