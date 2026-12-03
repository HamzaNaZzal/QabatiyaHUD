# QabatiyaHUD v0.1.0-beta development report

## Completed

- Audited the package entry points, all shipped backend modules, skin wiring, layout configuration, bundled assets, and documentation. The Windows HUD retains the original RTL, typography, and Liquid Glass styling.
- Replaced the setup flow with pinned dependencies, SHA-256 verification, progress, transcripts, a recovery journal, and a per-file ownership ledger. Setup merges QabatiyaHUD sections into Rainmeter instead of replacing unrelated sections.
- Added bilingual setup, removal, and preferences, a full RTL Arabic guide, bilingual issue templates and release notes, a changelog, contributing instructions, and responsible reporting guidance.
- Added playback controls for wallpaper rotation and interval, automatic or selected prayer method, city and language selection, sizing, and optional startup. Standard shared Windows pictures can be backed up and restored. Slideshow, Spotlight, and other unsupported wallpaper configurations are left intact during setup.
- Reworked coordinate calculation to fit the target work areas and avoid overlaps. Only the applicable monitor copies are enabled. Native Rainmeter request writes and a Unicode-path fallback reduce dependence on Lua's narrow filesystem calls.
- Retained the genuine historical desktop preview. Removed a generated year image and the machine-specific glass cache from version control. The bundled calendar and data seeds retain their offline value.

## Bugs and risk reductions

- A failed installation could leave a partially overwritten Rainmeter configuration. The installer now journals before changing owned files and can recover on failure or the next run.
- Reinstallation could overwrite a differently installed FrostBehind binary, duplicate startup or overwrite user preferences. Existing shared plugins are retained, startup locations are checked, and selected preferences and caches are reused.
- Saved coordinates could overlap after a monitor or resolution change. Setup now derives left and right stacks from actual work-area sizes.
- PowerShell converted a null replacement-backup argument into an empty path. The journal now uses an explicit temporary backup path, verified by replacement and recovery tests.
- Missing calendar data and widget settings could abort offline updates. The engine falls back to the mathematical calendar and default widget settings. It bounds JSON responses and rejects non-object caches.
- Installer downloads use exact official URLs and pinned SHA-256. Python is invoked with its no-restart flag. Dependency restart-required exit codes are reported without restarting Windows. The bundled FrostBehind x64 DLL was compared byte-for-byte by SHA-256 with upstream version 1.1.0, and the bundled third-party license notices remain. Unsigned scripts still follow the machine's execution policy.

## Actual and simulated test results

| Check | Evidence |
| --- | --- |
| Host operating system | Windows 11 Pro. The host stayed running and its installed Rainmeter configuration, applications, wallpapers, and boot settings were outside the test scope. |
| Windows Sandbox | Operational and reported Windows 11 Enterprise, build 26100.9711. Package copies were mapped read-only, networking and clipboard sharing were disabled, and results used a dedicated temporary folder. |
| Clean Sandbox automatic installation | Not completed. The guest reported Restricted PowerShell policy. A separate attempt reached the official native Python installer but produced no completion result. No policy or permission prompt was bypassed. |
| Backend tests | Nine tests passed locally. They cover offline generation, Arabic numerals, Hijri and Gregorian dates, Ramadan, countdowns, city and weather fallback, cache isolation, wallpaper timer dispatch, fixtures and market parsers, year artwork, and UTF-16 skin files. |
| Setup simulations | PowerShell verification passed for journal replacement, file recovery, ownership guards, Unicode path fixtures, script parsing, and six display cases including negative virtual coordinates. These are simulated cases. |
| Live provider probes | Aladhan returned a 31-day month, Open-Meteo returned five forecast rows and resolved London, TheSportsDB returned three fixtures for the checked date, and Yahoo Finance returned a gold quote. These are point-in-time checks. |
| Download verification | Official Python and Rainmeter dependency packages matched pinned SHA-256. The wallpaper manifest contains 85 distinct files with SHA-256 values. |
| Preview | Visually verified the existing 1920×1028 primary-display capture. It contains the real HUD, with no open app or taskbar visible. The hosted probe detected eight Rainmeter HUD windows on a 1024×768 virtual primary display. The capture guard withheld the screenshot because other windows intersected the crop. New single-screen and dual-screen captures and a GIF were not obtained. |
| Windows CI | All five jobs passed on [the tested revision](https://github.com/HamzaNaZzal/QabatiyaHUD/actions/runs/47161140234). Python 3.9 and 3.13 passed on both Windows Server runner images. The install runner had Python preinstalled and Rainmeter absent. With Rainmeter's verified installer staged for the offline run, setup installed it, launched the HUD, reinstalled with Arabic selected, recovered from an injected updater failure, and uninstalled while preserving unrelated settings, a sentinel file, and the Rainmeter application. Setup ran from a source path containing an Arabic character and a space. |

## Performance

A read-only sample of the existing, unchanged host Rainmeter process measured 63.1 MiB working set and 0.016 CPU seconds over three seconds. It excludes the sampler subprocess. The revised sampler requests up to 12 grid points rather than 16, with a nominal 1.5-second cycle instead of 1.25 seconds. That reduces nominal point requests per widget from 12.8 to 8 per second before visibility short-circuits. API caches and independent refresh intervals are retained. No comparable before-and-after runtime benchmark was obtained for CPU, RAM, disk, or network. The end-to-end HUD window probe ran on a different Windows image and virtual desktop from the host baseline.

## Remaining checks and release readiness

Keep this version a beta. Confirm clean consumer Windows setup starting without either dependency and exercise the installer and uninstaller in a permitted Sandbox. Verify wallpaper restoration, the Rainmeter profile under an Arabic Windows account, actual DPI changes, physical dual monitors, and Windows 10. Six modeled display cases and one 1024×768 virtual desktop were exercised. Verify city entry, live text and fonts, manual wallpaper changes, and optional widget rendering on an interactive desktop before collecting new screenshots or a GIF. Local runtime and recovery logs can contain profile paths. Review them before sharing.

The beta ZIP includes the launchers, portable settings, fonts, plugin, manifests, and documentation. It does not require Git on the destination PC. The ZIP and checksum are intended for the GitHub beta prerelease. No stable release is planned from this verification round.

## Files changed

- Added `.github/ISSUE_TEMPLATE/bug.md`
- Added `.github/ISSUE_TEMPLATE/feature.md`
- Added `.github/workflows/windows.yml`
- Updated `.gitignore`
- Added `CHANGELOG.md`
- Added `CONTRIBUTING.md`
- Added `FINAL_REPORT.md`
- Added `README.ar.md`
- Updated `README.md`
- Added `RELEASE.md`
- Updated `Restore-Windows.cmd`
- Added `SECURITY.md`
- Added `Settings-Windows.cmd`
- Added `Uninstall-Windows.cmd`
- Added `tests/capture_ci.py`
- Added `tests/sandbox_native.py`
- Added `tests/test_backend.py`
- Added `tests/test_install_guest.ps1`
- Added `tests/test_setup.ps1`
- Removed `windows/Skins/QabatiyaHUD/@Resources/Cache/glass_cache.json`
- Updated `windows/Skins/QabatiyaHUD/@Resources/Scripts/backdrop.py`
- Updated `windows/Skins/QabatiyaHUD/@Resources/Scripts/city_picker.lua`
- Updated `windows/Skins/QabatiyaHUD/@Resources/Scripts/extras.py`
- Updated `windows/Skins/QabatiyaHUD/@Resources/Scripts/live_hud.lua`
- Added `windows/Skins/QabatiyaHUD/@Resources/Scripts/preferences.py`
- Updated `windows/Skins/QabatiyaHUD/@Resources/Scripts/update_hud.py`
- Added `windows/Skins/QabatiyaHUD/@Resources/Scripts/wallpaper_recovery.py`
- Updated `windows/Skins/QabatiyaHUD/@Resources/Scripts/wallpaper_rotation.py`
- Removed `windows/Skins/QabatiyaHUD/@Resources/State/YearDots-365-337.png`
- Updated `windows/Skins/QabatiyaHUD/@Resources/Styles.inc`
- Updated `windows/Skins/QabatiyaHUD/@Resources/Widgets/CityPicker.inc`
- Added `windows/dependencies.json`
- Added `windows/dependency_setup.ps1`
- Added `windows/display_layout.ps1`
- Added `windows/maintenance.ps1`
- Updated `windows/restore_windows.ps1`
- Added `windows/settings_windows.ps1`
- Added `windows/uninstall_windows.ps1`
