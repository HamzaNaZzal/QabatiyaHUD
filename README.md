# QabatiyaHUD

![QabatiyaHUD Desktop Preview](assets/preview.png)

QabatiyaHUD is an RTL Arabic desktop HUD for Windows and Rainmeter. It places prayer, weather, calendar, and wallpaper controls on your desktop with a clear Liquid Glass style.

## Highlights

- **Prayer and Ramadan.** Live prayer times from Aladhan with an offline astronomical fallback, a next-prayer Adhan and Iqamah countdown pill, Umm al-Qura Hijri and Gregorian dates, and a Ramadan countdown.
- **Weather and cities.** Open-Meteo current conditions and a five-day forecast. Search for cities in Arabic or English, or choose a quick preset. Your city and its data are saved locally.
- **Glass and typography.** Adaptive FrostBehind blur and translucent glass that respond to the background, with IBM Plex Sans Arabic and Eastern Arabic numerals (٠–٩).
- **Synced wallpapers.** Both monitors use the same wallpaper image and switch together every 10 minutes while Rainmeter is running.
- **Optional widgets.** Toggle the VerseHadith, YearDots, Matches, Markets, and Forecast5Day skins in Rainmeter.

## What you need

- **Windows 10 or 11, x64.** Sign in to the Windows account that will use the HUD.
- **Rainmeter x64 and Python 3.9 or newer.** The automated installer uses WinGet to install missing dependencies, including Python 3.12 if needed.
- **Internet access for setup.** The installer fetches 85 ambient wallpapers and checks their SHA-256 hashes. Cached prayer and weather data can still be used offline. Prayer times can also be estimated locally when the cache is unavailable.

```text
windows/
  Skins/QabatiyaHUD/      Rainmeter skins, fonts, and Python scripts
  RainmeterData/         FrostBehind, saved settings, and the dual-monitor layout
  restore_windows.ps1    Automated restore
wallpapers/              Download script, manifest, and photo credits
skill/                   Reusable QabatiyaHUD editing instructions
Restore-Windows.cmd      Double-click launcher
LICENSE                  MIT license for the QabatiyaHUD code
```

## Installation

### Option 1 · One-click automated install

1. Open this repository on GitHub, choose **Code → Download ZIP**, then extract it. A Git clone also works.
2. Double-click **Restore-Windows.cmd**. If SmartScreen appears, verify that you downloaded this checkout from the repository you intended to use. After verifying the source and reviewing the launcher, choose **More info → Run anyway** if Windows offers that choice. On a managed PC, follow its policy or use the manual steps.
3. Wait for Rainmeter to start. Setup restores the dual-monitor layout, clamps saved positions on single-display PCs, sets up the wallpaper rotation, and enables Rainmeter at Windows sign-in. If a download stops, you can rerun the launcher.

To run the same installer from a terminal opened in the repository root:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\windows\restore_windows.ps1
```

### Option 2 · Manual installation

1. Install [Rainmeter x64](https://www.rainmeter.net/) and [Python 3](https://www.python.org/downloads/windows/). Start Rainmeter once to create its settings folder, then use its tray menu to exit before copying settings.
2. Copy **windows/Skins/QabatiyaHUD** into **%USERPROFILE%\Documents\Rainmeter\Skins\\**.
3. Copy **windows/RainmeterData/Plugins/FrostBehind.dll** into **%APPDATA%\Rainmeter\Plugins\\**. Create the Plugins directory if needed.
4. Copy **windows/RainmeterData/Layouts/QabatiyaHUD_Dual** into **%APPDATA%\Rainmeter\Layouts\\**. In the copied layout’s Rainmeter.ini, expand **%USERPROFILE%** to your profile path. Rainmeter expects its INI files to stay UTF-16 LE with BOM. You can keep your existing main Rainmeter.ini.
5. Open PowerShell in the repository root and run the following. Use the command for your installed Python in the first line if yours goes by a different name.

```powershell
$python = python -c 'import sys; print(sys.executable)'
$skin = Join-Path $env:USERPROFILE 'Documents\Rainmeter\Skins\QabatiyaHUD'
Set-Content -LiteralPath (Join-Path $skin '@Resources\Runtime.inc') -Encoding Unicode -Value @('[Variables]', "PythonExe=$python")
& $python .\wallpapers\fetch_wallpapers.py
& $python (Join-Path $skin '@Resources\Scripts\update_hud.py')
```

6. Start Rainmeter and open **Manage → Layouts → QabatiyaHUD_Dual → Load**. On one display, load the **Monitor1** skins and the **Controller** from Manage if you prefer to use the existing desktop layout. The Controller runs the service that updates prayer, weather, and wallpaper data.

## Usage and customization

### Change your city

Click the weather line on the clock, type a city in Arabic or English, and press **Enter**. Add a country after a comma if a name is ambiguous. The clock and prayer grid also offer **Custom skin actions → تغيير المدينة** and presets for Qabatiya, Jenin, Jerusalem, Ramallah, and Nablus. Both displays update together. The selected city is saved in **@Resources/State/location.json**.

### Use synced wallpapers

The Controller checks the timer every 30 seconds and advances the same image on all displays every 10 minutes. Right-click the clock or prayer grid and select **Custom skin actions → تغيير الخلفية الآن** to advance both displays immediately and restart the timer.

### Toggle widgets and edit defaults

Open **Rainmeter → Manage → Skins → QabatiyaHUD → CustomWidgets**. Load or unload **VerseHadith**, **YearDots**, **Matches**, **Markets**, or **Forecast5Day** individually. The dual layout also has one forecast per monitor in the corresponding Monitor1 and Monitor2 folders.

Edit **@Resources/Variables.inc** in a text editor that preserves UTF-16 LE with BOM. Set **MatchTeams** to exact TheSportsDB club names or IDs separated by a pipe character. An empty list shows the available fixtures. Set **VerseMode=Daily** or **VerseMode=3min** for verses and hadith. Refresh Rainmeter after editing. Use **Manage → Skins** to adjust a skin’s position and **Manage → Layouts** to save a layout for your monitor arrangement.

## Troubleshooting

| Problem | What to try |
| --- | --- |
| SmartScreen blocks the launcher | Verify the download source and inspect the launcher. If Windows still blocks it or the PC is managed, use the manual installation or follow the administrator’s policy. |
| Lively Wallpaper covers the synced picture | Pause Lively or another desktop wallpaper app, then select **تغيير الخلفية الآن** in the HUD. |
| A widget is off-screen or the layout has changed | Use **Manage → Layouts** to reload **QabatiyaHUD_Dual** on two displays. After changing display count or orientation, rerun the installer to adapt the stored coordinates. On one display, use Monitor1 only. |
| The wallpaper timer stops | Check that Rainmeter and **QabatiyaHUD → Controller** are running and that **%USERPROFILE%\Pictures\QabatiyaHUD-Wallpapers** contains the downloaded images. |
| Weather or fixtures are missing | Check the connection and selected city. Weather can show its last cached values. Prayer times fall back to an offline estimate. |
| Cards lack blur | Check that Rainmeter is x64, FrostBehind is in its Plugins folder, and Windows transparency effects are enabled. |

## Credits and licenses

QabatiyaHUD code is [MIT licensed](LICENSE). The bundled [FrostBehind plugin](windows/RainmeterData/Plugins/FrostBehind-LICENSE.txt), fonts, and time-zone data retain their own licenses. The [photo credits](wallpapers/PHOTO-CREDITS.md) link to the photographers and original Unsplash pages. Wallpapers are downloaded from a pinned gallery snapshot and are covered by their original terms.
