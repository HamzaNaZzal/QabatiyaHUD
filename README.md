# QabatiyaHUD

[العربية](README.ar.md)

QabatiyaHUD displays prayer times, dates and weather on your desktop.

## Download

<a href="https://github.com/HamzaNazzal/QabatiyaHUD/releases/download/v0.2.0-beta/QabatiyaHUD-v0.2.0-beta-windows.zip"><img src="assets/download-windows-en.svg" alt="Download for Windows" /></a>
<a href="https://github.com/HamzaNazzal/QabatiyaHUD/releases/download/zorin-v0.1.0-beta.1/qabatiya-hud-zorin-0.1.0-beta.1-all.deb"><img src="assets/download-zorin-en.svg" alt="Download for Zorin OS" /></a>

### 1. Download the file for your computer

- **Windows 10 or 11 (64-bit):** `QabatiyaHUD-v0.2.0-beta-windows.zip`
- **Zorin OS 18 or a compatible Ubuntu 24.04 desktop:** `qabatiya-hud-zorin-0.1.0-beta.1-all.deb`

Use the buttons above. The **Source code** files on GitHub are for developers. Both downloads are beta releases.

### 2. Extract on Windows

In **Downloads**, right-click the Windows ZIP and choose **Extract All**, then **Extract**. On Zorin, leave the downloaded file as it is.

### 3. Install

- **Windows:** In the extracted folder, double-click `Install-Windows.cmd` and follow the prompts. Setup can download and check the software it needs. If Windows asks to approve installing that software, choose **Yes** only if you started setup and trust the download. If a security policy blocks the scripts, ask your device administrator for help.
- **Zorin:** Double-click the downloaded package. If your software installer opens, choose **Install**. It may ask for your password and an internet connection to install required software. If the file opens as an archive or the installer cannot resolve requirements, use the [Zorin guide](https://github.com/HamzaNazzal/QabatiyaHUD/blob/zorin-v0.1.0-beta.1/linux/README.md#install-and-open) or ask for help.

### 4. Open and enjoy

- **Windows:** The widgets appear when Rainmeter loads the HUD. Double-click `Settings-Windows.cmd` in the extracted folder to choose your city and preferences. Keep that folder for settings and removal.
- **Zorin:** Open **QabatiyaHUD** from the app menu. Open **Settings** from the HUD menu to choose your city and preferences. On GNOME Wayland, use **Open another monitor window** and position it using your desktop controls.

![QabatiyaHUD on a Windows desktop](assets/preview.png)

## If something goes wrong

- **The installer is missing:** Check the filename and make sure you extracted the Windows ZIP before opening it.
- **Weather is missing or prayer times differ:** Check your internet connection, city and prayer calculation method. Offline prayer times are estimates.
- **Windows setup stopped midway:** Keep the extracted files. Run `Diagnose-Windows.cmd` for details. Running setup again lets it attempt recovery.

<details>
<summary>Advanced installation, verification and recovery</summary>

- [Windows technical guide](docs/README-Windows.md) · [العربية](docs/README-Windows.ar.md)
- [Zorin beta 1 guide](https://github.com/HamzaNazzal/QabatiyaHUD/blob/zorin-v0.1.0-beta.1/linux/README.md) · [العربية](https://github.com/HamzaNazzal/QabatiyaHUD/blob/zorin-v0.1.0-beta.1/linux/README.ar.md)
- [Windows release notes](RELEASE.md) · [Test report](FINAL_REPORT.md) · [Security](SECURITY.md)

</details>

[MIT license](LICENSE) · [Wallpaper credits](wallpapers/PHOTO-CREDITS.md)
