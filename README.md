# ScreenPin

A lightweight screen overlay utility. Captures your screen and pins it as a transparent, click-through overlay — useful for referencing layouts while working in other apps.

Built for games like [Project Rebearth](https://store.steampowered.com/app/2195250/Project_Rebearth/) where the map refreshes after every action, but works with any app.

![icon](icon.png)

## Features

- **Instant screen capture** pinned as an always-on-top overlay
- **Click-through** — interact with apps underneath the overlay
- **Adjustable opacity** so you can see both layers
- **Configurable hotkeys** via the settings dialog
- **System tray app** — runs quietly in your menu bar
- Cross-platform (macOS + Windows)

## Install

Download the latest release from the [Releases](https://github.com/paolordls/screen-pin/releases) page.

### macOS

1. Download and unzip `ScreenPin-mac.zip`
2. Move `ScreenPin.app` to Applications (optional)
3. Launch it — grant **Input Monitoring** permission when prompted
   - If not prompted: System Settings → Privacy & Security → Input Monitoring → add ScreenPin
4. The app appears as a tray icon in your menu bar

### Windows

1. Download `ScreenPin-win.zip`
2. Run `ScreenPin.exe`

## Usage

| Action | Default Hotkey (macOS) | Default Hotkey (Windows) |
|--------|----------------------|--------------------------|
| Toggle overlay | ⌘⌃1 | Ctrl+Win+1 |
| Opacity up | ⌘⌃2 | Ctrl+Win+2 |
| Opacity down | ⌘⌃3 | Ctrl+Win+3 |

Right-click the tray icon for the menu (toggle, opacity, settings, quit).

Hotkeys are fully customizable via **Settings** in the tray menu.

## Build from source

```bash
pip install -r requirements.txt pyinstaller

# macOS
pyinstaller -y --onedir --windowed --name ScreenPin --icon ScreenPin.icns \
    --add-data "icon.png:." --add-data "tray_icon.png:." overlay.py

# Windows
pyinstaller -y --onefile --windowed --name ScreenPin \
    --add-data "icon.png;." --add-data "tray_icon.png;." overlay.py
```

## Requirements (source)

- Python 3.10+
- PyQt6
- mss
- pynput (Windows only)

## License

MIT
