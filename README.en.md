<p align="center">
  <img src="web/icon.png" width="112" alt="CarryDeck icon">
</p>

<h1 align="center">CarryDeck</h1>

<p align="center">
  <b>Turn your phone or tablet into a remote for your computer.</b><br>
  Scan a QR code, then tap a button to open an app or run a shortcut.
</p>

<p align="center">
  <a href="https://github.com/itschurry/CarryDeck/releases/latest"><img src="https://img.shields.io/github/v/release/itschurry/CarryDeck?label=release&amp;color=e76c24" alt="Latest release"></a>
  <img src="https://img.shields.io/badge/desktop-macOS%20%7C%20Windows-2ea889" alt="Desktop for macOS and Windows">
  <img src="https://img.shields.io/badge/remote-mobile%20web-2ea889" alt="Mobile web remote">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-All%20rights%20reserved-2ea889" alt="License: All rights reserved"></a>
</p>

<p align="center">
  <a href="README.md">한국어</a> · <b>English</b>
</p>

<p align="center">
  <a href="#features">Features</a> ·
  <a href="#install">Install</a> ·
  <a href="#get-started">Get started</a> ·
  <a href="#customize">Customize</a> ·
  <a href="#updates">Updates</a> ·
  <a href="#security">Security</a> ·
  <a href="#documentation">Documentation</a>
</p>

![Tablet showing shortcuts for apps, websites, media controls and screen locking](docs/images/carrydeck.png)

<p align="center"><sub>Example development profile on a tablet connected to a Mac. The app interface is in Korean.</sub></p>

<p align="center">
  <a href="https://www.youtube.com/watch?v=2u1-NUer42I">One-minute walkthrough</a> ·
  <a href="https://www.youtube.com/shorts/rTLdTO78udo">24-second preview</a>
</p>

## Features

- **One-tap controls** — Launch apps and websites, send keyboard shortcuts and control media.
- **Profiles and folders** — Switch between layouts for coding, office work and CAD. Group related buttons in folders.
- **Shortcut presets** — Add commands for CATIA, SolidWorks, FreeCAD, Outlook, Word and Excel.
- **Command output** — Run commands you set up on the computer and view the results on your phone.
- **Switch to an open window** — Bring an existing app window or browser tab to the front with one tap.

## Install

Install CarryDeck on your computer. The remote runs in your mobile browser.

| Computer | Installer | Instructions |
| --- | --- | --- |
| Windows 10 or 11, x64 | [Download EXE](https://github.com/itschurry/CarryDeck/releases/latest/download/CarryDeck-Setup-x64.exe) | Run the installer, then open CarryDeck from the Start menu. |
| Apple Silicon Mac | [Download DMG](https://github.com/itschurry/CarryDeck/releases/latest/download/CarryDeck-macOS-arm64.dmg) | Drag CarryDeck into Applications. |

<details>
<summary><b>ZIP downloads and signing</b></summary>

- Extract the entire [portable Windows ZIP](https://github.com/itschurry/CarryDeck/releases/latest/download/CarryDeck-Windows-x64.zip) and run `CarryDeck.exe`.
- Extract the [macOS ZIP](https://github.com/itschurry/CarryDeck/releases/latest/download/CarryDeck-macOS-arm64.zip) to get `CarryDeck.app`.
- The Windows installer is unsigned. The Mac app is ad hoc signed. See the [latest release](https://github.com/itschurry/CarryDeck/releases/latest) for SHA-256 checksums.

</details>

## Get started

1. **Open CarryDeck** on your computer. Connect both devices to the same trusted network. The computer can use Ethernet.
2. **Scan the QR code** with your mobile camera and open the link. If the computer has several network addresses, select one your phone can reach.
3. **Try the mute button** (음소거). Tap it again to turn sound back on.
4. **Add the page to your home screen.** If your computer's IP address changes, scan the QR code again.

Enable **백그라운드 실행** to keep the remote connected after closing the window. Use the menu bar or system tray icon to reopen the window or quit.

## Customize

Open **버튼 설정** on the computer. Saved changes appear on the remote within about five seconds.

| Goal | Action |
| --- | --- |
| Create a work layout | Choose **프로필 → 관리 → 새 프로필** and add shortcuts under **프리셋…**. |
| Group buttons | Enter the same folder name in **폴더** for each button in a profile. |
| Switch to an open app or tab | Enable **이미 열려 있으면 앞으로 가져오기** for an app, website or default browser button. If no match is found, CarryDeck opens the target as usual. |
| Prevent accidental presses | Enable **두 번 눌러서 실행** to require a second tap. |
| Check the layout | In **전체 미리보기**, turn on **세로 화면** for a portrait window with up to three columns. Hover over a shortened button name to see it in full. |
| Move your setup | Use **설정 파일 → 내보내기** and import the JSON file on the other computer. |

## Updates

Select **업데이트 확인** in the desktop window or tray menu to compare your version with the latest release. If an update is available, choose **다운로드 페이지 열기**, download the installer and quit CarryDeck before installing. Buttons and pairing settings are preserved.

Automatic checks run ten seconds after launch and every 30 minutes thereafter. Turn them off in the update dialog. If you use 0.1.0 or earlier, [download the latest installer](https://github.com/itschurry/CarryDeck/releases/latest) manually once.

## Security

- Keep the QR code and connection link private. Both contain a token that grants control over your computer.
- Local connections use HTTP. Use trusted networks and keep port `8788` closed to the internet.
- Review imported configurations. They may contain commands that run on your computer.
- Update checks request public release information from GitHub. They do not send pairing tokens or button settings.

## Documentation

The [user guide](docs/GUIDE.md), [configuration reference](docs/GUIDE.md#설정-파일-위치와-형식) and [build instructions](docs/DEVELOPMENT.md) are in Korean.

Report bugs and suggestions in [Issues](https://github.com/itschurry/CarryDeck/issues). Open pull requests against `develop`.

## License

[All rights reserved](LICENSE) © 2026 itschurry

**[itschurry](https://github.com/itschurry) owns the copyright in CarryDeck.** Individuals may install and use unmodified official installers and ZIP files on their own computers. Any other use, copying, modification, distribution, or sale requires prior written permission from itschurry. Third-party libraries and components are covered by their own licenses.
