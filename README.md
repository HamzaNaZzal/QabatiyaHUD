# QabatiyaHUD

[English](README.md) · [العربية](README.ar.md)

**Choose your system:**

[![Download for Windows](https://img.shields.io/badge/Download-Windows-167C80?style=for-the-badge)](https://github.com/HamzaNazzal/QabatiyaHUD/releases/download/v0.2.0-beta/QabatiyaHUD-v0.2.0-beta-windows.zip) [![Download for Zorin OS](https://img.shields.io/badge/Download-Zorin%20OS-5B4BDB?style=for-the-badge)](https://github.com/HamzaNazzal/QabatiyaHUD/releases/download/zorin-v0.1.0-beta.1/qabatiya-hud-zorin-0.1.0-beta.1-all.deb)

Windows and Zorin OS have separate downloads. Choose the button for your computer. These links download the installer packages directly; they do not download the project source.

![QabatiyaHUD desktop preview](assets/preview.png)

QabatiyaHUD puts prayer times, weather, dates, and other useful information on your desktop. The Windows version uses Rainmeter, a small helper that the installer can set up for you. The Zorin OS version is a native Linux desktop app. Both include Arabic and English settings.

## Install in four easy steps

### 1. ⬇️ Download

- **Windows:** click **Download for Windows**. Save `QabatiyaHUD-v0.2.0-beta-windows.zip`.
- **Zorin OS:** click **Download for Zorin OS**. Save `qabatiya-hud-zorin-0.1.0-beta.1-all.deb`.

Use the matching file name above. Do not choose **Source code** on the Releases page; those downloads are for developers.

### 2. 📂 Extract (Windows only)

Find the downloaded ZIP file, usually in **Downloads**. Right-click it and choose **Extract All**, then choose **Extract**. Zorin uses a `.deb` app package, so there is nothing to extract.

### 3. 🖱️ Install

- **Windows:** open the extracted folder and double-click **`Install-Windows.cmd`**. This is the installer. Follow the on-screen questions. It can download and install the software QabatiyaHUD needs.
- **Zorin OS:** double-click the downloaded `.deb` file, then choose **Install** in the software window. Zorin can fetch the required support software for you.

Your computer may ask you to approve the installation. On Windows, choose **Yes** if you started the QabatiyaHUD installer. On Zorin, enter your computer password when the software app asks. This lets the system install shared software; it is a normal part of installing an app. If you are unsure, ask the person who manages your computer.

### 4. ✨ Enjoy

Open **QabatiyaHUD Settings** from the Start menu on Windows or the app menu on Zorin OS. Choose your language and city. The desktop preview above shows the HUD in use.

## What if something goes wrong?

- **I downloaded the wrong thing:** return here and use the button for your system. The correct Windows file ends in `.zip`; the correct Zorin file ends in `.deb`.
- **I cannot find the download:** open your **Downloads** folder and sort by newest first.
- **Windows asks what to do with the ZIP:** right-click the ZIP and select **Extract All** first. Then open the new folder and double-click `Install-Windows.cmd`.
- **The install asks for approval:** approve only if you opened the QabatiyaHUD file you downloaded from this page. If your computer is managed by someone else, ask them.
- **The app does not open:** restart the computer once and try from the app menu. For more help, see the [Windows guide](docs/README-Windows.md) or the [Zorin OS guide](linux/README.md).

## More about QabatiyaHUD

Prayer times include an offline estimate, Hijri and Gregorian dates, a Ramadan countdown, weather and a five-day forecast. Optional widgets include verse and hadith, year progress, football, and markets. Wallpaper rotation, notifications, audio, and display settings are available where supported by your system.

<details>
<summary>Advanced information and detailed guides</summary>

### Windows

- [Detailed Windows guide](docs/README-Windows.md) — manual installation, Rainmeter and Python requirements, settings, layout, command-line options, removal and recovery.
- [Windows security and installation safety](SECURITY.md) and [beta release notes](RELEASE.md).
- The Windows setup can install pinned Rainmeter and Python versions automatically. Rainmeter system-wide setup can ask for administrator approval. The installer checks downloaded components before using them.
- Optional manual install: first install [Rainmeter x64](https://www.rainmeter.net/) and [Python](https://www.python.org/downloads/windows/), then follow the detailed guide. Most people should use the installer above.
- For checksum verification, command-line options, offline setup, custom dependencies and manual recovery, see the detailed guide. These steps are optional.

### Zorin OS / Linux

- [Detailed Zorin OS guide](linux/README.md) — supported systems, installation and removal, desktop integration, settings, recovery and development.
- [Arabic Zorin OS guide](linux/README.ar.md).
- Open the `.deb` with the Software app to install it. The system package manager handles declared software dependencies. The public Zorin download is a beta; check its release notes for supported versions and known limitations.

### Project and safety

- [Test results](FINAL_REPORT.md) · [Contributing](CONTRIBUTING.md) · [MIT license](LICENSE) · [wallpaper photo credits](wallpapers/PHOTO-CREDITS.md).
- SHA-256 checksum files are attached to releases for anyone who wants to verify a download. Verification steps are in the detailed guides.
- Never disable Windows security or change its script settings to install QabatiyaHUD. If Windows or your organization blocks an install, stop and ask the device administrator.

</details>
