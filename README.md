# QabatiyaHUD

[العربية](README.ar.md) · English

![QabatiyaHUD Desktop Preview](assets/preview.png)

QabatiyaHUD is a Windows Rainmeter dashboard with an Arabic RTL layout, Eastern Arabic numerals, IBM Plex Sans Arabic, and translucent Liquid Glass cards.

## Features

- Aladhan prayer times, an Adhan and Iqamah countdown, an offline solar estimate, Umm al-Qura Hijri and Gregorian dates, and a Ramadan countdown.
- Open-Meteo weather and a five-day outlook. Search for a city in Arabic or English, or use five quick presets.
- FrostBehind glass, a shared wallpaper that advances every ten minutes by default, and layouts for one or two screens.
- Optional VerseHadith, YearDots, Matches, Markets, and Forecast5Day skins.

## Requirements

Windows 10 or 11 x64, Rainmeter x64, and Python 3.9 or newer. Setup can download pinned Python and Rainmeter installers and verifies their SHA-256 checksums. Missing system-wide Rainmeter needs administrator approval. The setup will stop if it does not have the necessary permissions.

Setup fetches 85 wallpapers and verifies each image. An existing Python and Rainmeter installation can run the HUD offline with the bundled prayer seed and solar fallback. Weather and other online feeds may be stale or unavailable.

## Install and use

1. Download the Windows ZIP from [Releases](https://github.com/HamzaNaZzal/QabatiyaHUD/releases). Compare its SHA-256 with the attached checksum, extract it, and open **Install-Windows.cmd** for the bilingual wizard. The command-line **Restore-Windows.cmd** remains available for unattended setup. If Windows policy blocks unsigned scripts, follow the manual setup below or your device administrator's policy.
2. The launcher uses your Windows interface language by default. Run **Restore-Windows.cmd -Language ar** or **Restore-Windows.cmd -Language en** from a terminal to choose explicitly. Use **-NoStartup**, **-KeepWallpaper**, **-Offline**, or **-InstallSkill** as needed. An offline dependency directory can be supplied with **-DependencyDirectory**.
3. Click the weather line to type a city. Right-click the clock or prayer grid for presets, or select **تغيير الخلفية الآن** to advance the supported Picture background.
4. Open **Settings-Windows.cmd** to choose your language, city, prayer method, appearance, and desktop preferences. **Desktop → Arrange now** applies the selected size and recalculates positions. Close the tray or disable auto-arrange to retain manual positions when connecting displays.
5. Press **Check for updates** in Settings to look up releases on GitHub. The check runs only when requested and shows a release link when available. You choose when to download and install.
6. Use **Rainmeter → Manage → Skins → QabatiyaHUD → CustomWidgets** to toggle optional skins. Edit **@Resources/Variables.inc** in UTF-16 LE with BOM to change **VerseMode** or set **MatchTeams** to club names or IDs separated by a pipe.

Open **Tray-Windows.cmd** to use the tray menu. With **Auto-arrange** enabled, the open tray detects changes to display work areas and arranges the first two displays. Use **Window positioning** to open Rainmeter Manage for dragging and manual placement. Managed upgrades keep existing positions unless you run Restore with **-ResetLayout**.

Under **Reminders & power**, choose a local WAV for Adhan audio or enable prayer notifications. Visual notifications require the tray and follow Windows notification preferences. **Gaming mode** stays on until you switch it off. **Save power on battery** activates when Windows reports battery power. Both suspend desktop sampling and automatic wallpaper rotation, and use cached optional feeds while the clock, prayers, and weather stay active.

The **Desktop** tab accepts a local folder of JPEG, PNG, or BMP images. Wallpaper rotation requires a supported picture backup from setup. The **Tools** tab imports or exports preferences as JSON, including any configured local file paths. Import previews the values for you to save. It leaves widget positions, city, caches, and wallpaper backups out of the export. Run **Diagnose-Windows.cmd** for explanations of common problems. Use **-Text** for terminal output.

Setup keeps slideshows, Spotlight, and backgrounds it cannot safely restore. An existing standard shared picture is backed up before switching it. Your unrelated Rainmeter settings, skins, and startup shortcuts are preserved.

### Manual installation

1. Install [Rainmeter x64](https://www.rainmeter.net/) and [Python](https://www.python.org/downloads/windows/). Start Rainmeter once, then exit it using its tray menu.
2. Copy **windows/Skins/QabatiyaHUD** into **%USERPROFILE%\Documents\Rainmeter\Skins** or your custom Rainmeter skin directory. Copy **FrostBehind.dll** from **windows/RainmeterData/Plugins** to **%APPDATA%\Rainmeter\Plugins** if you do not already use it.
3. Copy **windows/RainmeterData/Layouts/QabatiyaHUD_Dual** to **%APPDATA%\Rainmeter\Layouts**. Expand **%USERPROFILE%** in the layout INI using an editor that preserves UTF-16 LE with BOM.
4. Set **PythonExe** in the installed **@Resources/Runtime.inc** to your actual Python executable path. To use the wallpaper collection, run **python wallpapers/fetch_wallpapers.py** in the extracted folder. For offline initialization with your existing wallpaper, set **WallpaperEnabled** to **false** in **@Resources/State/preferences.json** and run the installed **@Resources/Scripts/update_hud.py** with **QABATIYAHUD_OFFLINE=1** in the environment.
5. Start Rainmeter. On one monitor, enable the Controller, Monitor1, and desired custom skins in Manage. On two monitors, the bundled named layout is available in **Manage → Layouts**. Save a new layout after adapting positions to your monitors. Automated setup calculates positions for you.

## Removal and recovery

Run **Uninstall-Windows.cmd** from the extracted package. It unloads managed HUD sections, restores earlier settings where possible, and leaves shared dependencies, downloaded images, unrelated files, and subsequent edits intact. Reports and backups are under **%LOCALAPPDATA%\QabatiyaHUD**. Interrupted setup records a journal, and the next setup or uninstall run attempts recovery. Installations made manually have no ownership record and must be removed manually.

## FAQ and troubleshooting

| Question | What to check |
| --- | --- |
| Setup did not complete | Check the log under **%LOCALAPPDATA%\QabatiyaHUD**. Keep the extracted files available and rerun setup to let recovery finish. |
| A widget is off-screen | Rerun setup after changing screen count or resolution. On one screen, use Monitor1 only. |
| The right wallpaper is covered | Pause wallpaper software such as Lively. If wallpaper integration is enabled, select **تغيير الخلفية الآن**. |
| Why are prayer times different? | Check the city and method in Settings. The offline solar estimate can differ from your local authority, particularly at high latitudes. |
| Why are weather or fixtures missing? | Check your city and internet connection. Provider data and free fixture coverage can be incomplete. |
| Where is the blur? | Use x64 Rainmeter with FrostBehind and Windows transparency effects. The strength depends on Windows composition settings. |

See [beta notes](RELEASE.md), [test results](FINAL_REPORT.md), and [contributing](CONTRIBUTING.md). Code is [MIT licensed](LICENSE). The bundled plugin, fonts, and time-zone data retain their own licenses. See the [wallpaper photo credits](wallpapers/PHOTO-CREDITS.md).
