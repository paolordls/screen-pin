"""
ScreenPin — freezes your screen as a click-through overlay
so you can plan multiple builds without waiting for map refreshes.

Configurable hotkeys via Settings (tray menu).

Build:
  pip install pyinstaller
  pyinstaller -y --onedir --windowed --name ScreenPin \
      --icon ScreenPin.icns overlay.py
"""

import json
import os
import sys
import platform

from PyQt6.QtCore import Qt, pyqtSignal, QObject, QRectF
from PyQt6.QtGui import QImage, QPixmap, QPainter, QIcon, QKeySequence
from PyQt6.QtWidgets import (
    QApplication,
    QDialog,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMenu,
    QPushButton,
    QSystemTrayIcon,
    QVBoxLayout,
    QWidget,
)
import mss

IS_MAC = platform.system() == "Darwin"

# ── Config ──────────────────────────────────────────────────────────

DEFAULT_CONFIG = {
    "toggle": {"mods": ["cmd", "ctrl"], "key": "1"},
    "opacity_up": {"mods": ["cmd", "ctrl"], "key": "2"},
    "opacity_down": {"mods": ["cmd", "ctrl"], "key": "3"},
}


def _config_dir():
    if IS_MAC:
        base = os.path.expanduser("~/Library/Application Support")
    else:
        base = os.environ.get("APPDATA", os.path.expanduser("~"))
    d = os.path.join(base, "ScreenPin")
    os.makedirs(d, exist_ok=True)
    return d


def _config_path():
    return os.path.join(_config_dir(), "settings.json")


def load_config():
    path = _config_path()
    if os.path.exists(path):
        try:
            with open(path) as f:
                cfg = json.load(f)
            # Validate structure
            for action in DEFAULT_CONFIG:
                if action not in cfg or "mods" not in cfg[action] or "key" not in cfg[action]:
                    cfg[action] = DEFAULT_CONFIG[action]
            return cfg
        except Exception:
            pass
    return {k: dict(v) for k, v in DEFAULT_CONFIG.items()}


def save_config(config):
    with open(_config_path(), "w") as f:
        json.dump(config, f, indent=2)


def format_hotkey(hk):
    """Format hotkey dict as display string with platform-native symbols."""
    parts = []
    if IS_MAC:
        mac_symbols = {"ctrl": "\u2303", "shift": "\u21E7", "alt": "\u2325", "cmd": "\u2318"}
        for m in hk["mods"]:
            parts.append(mac_symbols.get(m, m))
        parts.append(hk["key"].upper())
        return "".join(parts)
    else:
        win_display = {"ctrl": "Ctrl", "shift": "Shift", "alt": "Alt", "meta": "Win"}
        for m in hk["mods"]:
            parts.append(win_display.get(m, m))
        parts.append(hk["key"].upper())
        return "+".join(parts)


# ── macOS keycode mapping ───────────────────────────────────────────

_MAC_KEYCODE = {
    "0": 29, "1": 18, "2": 19, "3": 20, "4": 21,
    "5": 23, "6": 22, "7": 26, "8": 28, "9": 25,
    "a": 0, "b": 11, "c": 8, "d": 2, "e": 14,
    "f": 3, "g": 5, "h": 4, "i": 34, "j": 38,
    "k": 40, "l": 37, "m": 46, "n": 45, "o": 31,
    "p": 35, "q": 12, "r": 15, "s": 1, "t": 17,
    "u": 32, "v": 9, "w": 13, "x": 7, "y": 16, "z": 6,
    "f1": 122, "f2": 120, "f3": 99, "f4": 118,
    "f5": 96, "f6": 97, "f7": 98, "f8": 100,
    "f9": 101, "f10": 109, "f11": 103, "f12": 111,
    "space": 49, "`": 50, "-": 27, "=": 24,
    "[": 33, "]": 30, "\\": 42, ";": 41,
    "'": 39, ",": 43, ".": 47, "/": 44,
}

_MAC_KEYCODE_REV = {v: k for k, v in _MAC_KEYCODE.items()}


# ── Qt key → string mapping ────────────────────────────────────────

# On macOS, Qt swaps Ctrl and Meta (Ctrl = Cmd, Meta = Ctrl physically)
if IS_MAC:
    _QT_MOD_TO_NAME = {
        Qt.KeyboardModifier.MetaModifier: "ctrl",      # physical Ctrl key
        Qt.KeyboardModifier.ControlModifier: "cmd",     # physical Cmd key
        Qt.KeyboardModifier.ShiftModifier: "shift",
        Qt.KeyboardModifier.AltModifier: "alt",
    }
else:
    _QT_MOD_TO_NAME = {
        Qt.KeyboardModifier.ControlModifier: "ctrl",
        Qt.KeyboardModifier.ShiftModifier: "shift",
        Qt.KeyboardModifier.AltModifier: "alt",
        Qt.KeyboardModifier.MetaModifier: "meta",
    }

_QT_KEY_NAMES = {
    Qt.Key.Key_F1: "f1", Qt.Key.Key_F2: "f2", Qt.Key.Key_F3: "f3",
    Qt.Key.Key_F4: "f4", Qt.Key.Key_F5: "f5", Qt.Key.Key_F6: "f6",
    Qt.Key.Key_F7: "f7", Qt.Key.Key_F8: "f8", Qt.Key.Key_F9: "f9",
    Qt.Key.Key_F10: "f10", Qt.Key.Key_F11: "f11", Qt.Key.Key_F12: "f12",
    Qt.Key.Key_Space: "space",
}


def qt_key_to_str(key):
    if key in _QT_KEY_NAMES:
        return _QT_KEY_NAMES[key]
    s = QKeySequence(key).toString().lower()
    return s if s else None


# ── Settings Dialog ─────────────────────────────────────────────────

class SettingsDialog(QDialog):
    def __init__(self, config, parent=None):
        super().__init__(parent)
        self.setWindowTitle("ScreenPin — Settings")
        self.setMinimumWidth(350)
        self.config = {k: dict(v) for k, v in config.items()}
        self._recording = None
        self._buttons = {}

        layout = QVBoxLayout(self)

        # Header
        header = QLabel("Hotkey Configuration")
        header.setStyleSheet("font-weight: bold; font-size: 14px; margin-bottom: 8px;")
        layout.addWidget(header)

        # Hotkey grid
        grid = QGridLayout()
        grid.setColumnStretch(1, 1)

        actions = [
            ("toggle", "Toggle Overlay"),
            ("opacity_up", "Opacity Up"),
            ("opacity_down", "Opacity Down"),
        ]

        for i, (action, label) in enumerate(actions):
            grid.addWidget(QLabel(label), i, 0)
            btn = QPushButton(format_hotkey(self.config[action]))
            btn.setMinimumWidth(150)
            btn.clicked.connect(lambda _, a=action: self._start_recording(a))
            grid.addWidget(btn, i, 1)
            self._buttons[action] = btn

        layout.addLayout(grid)

        hint = QLabel("Click a button, then press your desired key combo.")
        hint.setStyleSheet("color: gray; font-size: 11px; margin-top: 4px;")
        layout.addWidget(hint)

        # Buttons
        btn_row = QHBoxLayout()
        btn_row.addStretch()
        reset_btn = QPushButton("Reset Defaults")
        reset_btn.clicked.connect(self._reset_defaults)
        btn_row.addWidget(reset_btn)
        save_btn = QPushButton("Save")
        save_btn.setDefault(True)
        save_btn.clicked.connect(self.accept)
        btn_row.addWidget(save_btn)
        cancel_btn = QPushButton("Cancel")
        cancel_btn.clicked.connect(self.reject)
        btn_row.addWidget(cancel_btn)
        layout.addLayout(btn_row)

    def _start_recording(self, action):
        # Reset any previous recording
        if self._recording:
            old = self._recording
            self._buttons[old].setText(format_hotkey(self.config[old]))
        self._recording = action
        self._buttons[action].setText("Press keys...")
        self._buttons[action].setStyleSheet("color: #E85D4A; font-weight: bold;")

    def _reset_defaults(self):
        self.config = {k: dict(v) for k, v in DEFAULT_CONFIG.items()}
        for action, btn in self._buttons.items():
            btn.setText(format_hotkey(self.config[action]))
            btn.setStyleSheet("")
        self._recording = None

    def keyPressEvent(self, event):
        if not self._recording:
            super().keyPressEvent(event)
            return

        key = event.key()
        # Ignore standalone modifier presses
        if key in (Qt.Key.Key_Control, Qt.Key.Key_Shift, Qt.Key.Key_Alt,
                   Qt.Key.Key_Meta, Qt.Key.Key_Super_L, Qt.Key.Key_Super_R):
            return

        mods = []
        m = event.modifiers()
        for qt_mod, name in _QT_MOD_TO_NAME.items():
            if m & qt_mod:
                mods.append(name)

        key_str = qt_key_to_str(key)
        if not key_str:
            return

        hk = {"mods": mods, "key": key_str}
        self.config[self._recording] = hk
        self._buttons[self._recording].setText(format_hotkey(hk))
        self._buttons[self._recording].setStyleSheet("")
        self._recording = None


# ── Overlay Window ──────────────────────────────────────────────────

class Signals(QObject):
    toggle = pyqtSignal()
    opacity_up = pyqtSignal()
    opacity_down = pyqtSignal()


class OverlayWindow(QWidget):
    def __init__(self):
        super().__init__()
        self._opacity = 0.5
        self._active = False
        self._pixmap = None

        flags = (
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.WindowTransparentForInput
        )
        if not IS_MAC:
            flags |= Qt.WindowType.Tool
        self.setWindowFlags(flags)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setWindowOpacity(self._opacity)

    def paintEvent(self, event):
        if self._pixmap:
            p = QPainter(self)
            p.drawPixmap(self.rect(), self._pixmap)
            p.end()

    def toggle_overlay(self):
        if self._active:
            self.hide()
            self._active = False
            print("[overlay] hidden")
        else:
            self._capture_and_show()

    def _capture_and_show(self):
        screen = QApplication.primaryScreen()
        geo = screen.geometry()

        with mss.mss() as sct:
            shot = sct.grab(sct.monitors[1])
            img = QImage(
                shot.rgb, shot.width, shot.height,
                shot.width * 3, QImage.Format.Format_RGB888,
            )
            self._pixmap = QPixmap.fromImage(img)

        self.setGeometry(geo)
        self.show()
        self._active = True
        print(f"[overlay] shown ({geo.width()}x{geo.height()})")

        if IS_MAC:
            self._apply_macos_flags()

    def _apply_macos_flags(self):
        try:
            import objc
            ns_view = objc.objc_object(c_void_p=int(self.winId()))
            ns_window = ns_view.window()
            ns_window.setLevel_(25)
            ns_window.setHidesOnDeactivate_(False)
            ns_window.setCollectionBehavior_(1 << 0)
        except Exception as e:
            print(f"Warning: macOS window flags failed: {e}")

    def change_opacity(self, delta: float):
        self._opacity = max(0.1, min(1.0, round(self._opacity + delta, 1)))
        self.setWindowOpacity(self._opacity)
        print(f"[overlay] opacity: {self._opacity:.0%}")


# ── Hotkey Manager ──────────────────────────────────────────────────

class HotkeyManager:
    def __init__(self, signals):
        self.signals = signals
        self._ref = None  # prevent GC

    def start(self, config):
        self.stop()
        if IS_MAC:
            self._ref = self._start_mac(config)
        else:
            self._ref = self._start_other(config)

    def stop(self):
        if self._ref and IS_MAC:
            try:
                from AppKit import NSEvent
                NSEvent.removeMonitor_(self._ref)
            except Exception:
                pass
        self._ref = None

    def _start_mac(self, config):
        from AppKit import (
            NSEvent, NSKeyDownMask,
            NSControlKeyMask, NSShiftKeyMask,
            NSAlternateKeyMask, NSCommandKeyMask,
        )

        mac_mod_map = {
            "ctrl": NSControlKeyMask,
            "shift": NSShiftKeyMask,
            "alt": NSAlternateKeyMask,
            "cmd": NSCommandKeyMask,
        }

        signal_map = {
            "toggle": self.signals.toggle,
            "opacity_up": self.signals.opacity_up,
            "opacity_down": self.signals.opacity_down,
        }

        # Build lookup: (required_mod_mask, keycode) → signal
        bindings = {}
        for action, hk in config.items():
            keycode = _MAC_KEYCODE.get(hk["key"])
            if keycode is None:
                print(f"Warning: unknown key '{hk['key']}' for {action}")
                continue
            mod_mask = 0
            for m in hk["mods"]:
                mod_mask |= mac_mod_map.get(m, 0)
            bindings[(mod_mask, keycode)] = signal_map[action]

        def handler(event):
            kc = event.keyCode()
            raw_mods = event.modifierFlags()
            # Mask to only the modifier bits we care about
            relevant = (NSControlKeyMask | NSShiftKeyMask
                        | NSAlternateKeyMask | NSCommandKeyMask)
            mods = raw_mods & relevant
            sig = bindings.get((mods, kc))
            if sig:
                sig.emit()

        monitor = NSEvent.addGlobalMonitorForEventsMatchingMask_handler_(
            NSKeyDownMask, handler
        )
        print(f"[hotkeys] macOS monitor active")
        for action, hk in config.items():
            print(f"  {action}: {format_hotkey(hk)}")
        return monitor

    def _start_other(self, config):
        from pynput import keyboard as kb

        signal_map = {
            "toggle": self.signals.toggle,
            "opacity_up": self.signals.opacity_up,
            "opacity_down": self.signals.opacity_down,
        }

        pynput_mod_map = {
            "ctrl": {kb.Key.ctrl_l, kb.Key.ctrl_r},
            "shift": {kb.Key.shift, kb.Key.shift_l, kb.Key.shift_r},
            "alt": {kb.Key.alt_l, kb.Key.alt_r},
        }

        pressed = set()

        def on_press(key):
            pressed.add(key)
            for action, hk in config.items():
                # Check all required modifiers are pressed
                all_mods = True
                for m in hk["mods"]:
                    mod_keys = pynput_mod_map.get(m, set())
                    if not pressed.intersection(mod_keys):
                        all_mods = False
                        break
                if not all_mods:
                    continue
                # Check key
                try:
                    if getattr(key, "char", None) == hk["key"]:
                        signal_map[action].emit()
                except AttributeError:
                    pass

        def on_release(key):
            pressed.discard(key)

        listener = kb.Listener(on_press=on_press, on_release=on_release)
        listener.daemon = True
        listener.start()
        print("[hotkeys] pynput listener active")
        return listener


# ── Main ────────────────────────────────────────────────────────────

def main():
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)

    if IS_MAC:
        try:
            from AppKit import NSApp
            NSApp.setActivationPolicy_(1)
        except Exception:
            pass

    # Load tray icon (monochrome) — handles PyInstaller bundle path
    base_path = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    tray_icon_path = os.path.join(base_path, "tray_icon.png")
    if os.path.exists(tray_icon_path):
        tray_icon = QIcon(tray_icon_path)
    else:
        from PyQt6.QtWidgets import QStyle
        tray_icon = app.style().standardIcon(QStyle.StandardPixmap.SP_DesktopIcon)

    config = load_config()
    window = OverlayWindow()

    signals = Signals()
    signals.toggle.connect(window.toggle_overlay)
    signals.opacity_up.connect(lambda: window.change_opacity(0.1))
    signals.opacity_down.connect(lambda: window.change_opacity(-0.1))

    hotkey_mgr = HotkeyManager(signals)
    hotkey_mgr.start(config)

    def open_settings():
        dlg = SettingsDialog(config)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            config.update(dlg.config)
            save_config(config)
            hotkey_mgr.start(config)
            # Update tray menu labels
            toggle_action.setText(f"Toggle Overlay  ({format_hotkey(config['toggle'])})")
            print("[settings] hotkeys updated and saved")

    # System tray
    tray = QSystemTrayIcon(tray_icon, app)

    menu = QMenu()
    toggle_action = menu.addAction(
        f"Toggle Overlay  ({format_hotkey(config['toggle'])})"
    )
    toggle_action.triggered.connect(window.toggle_overlay)
    menu.addAction("Opacity +").triggered.connect(lambda: window.change_opacity(0.1))
    menu.addAction("Opacity -").triggered.connect(lambda: window.change_opacity(-0.1))
    menu.addSeparator()
    menu.addAction("Settings...").triggered.connect(open_settings)
    menu.addAction("Quit").triggered.connect(app.quit)
    tray.setContextMenu(menu)
    tray.setToolTip("ScreenPin")
    tray.show()

    print("ScreenPin running")
    for action in ("toggle", "opacity_up", "opacity_down"):
        print(f"  {action}: {format_hotkey(config[action])}")
    print("  Right-click tray icon for menu")

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
