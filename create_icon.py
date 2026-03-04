"""Generate minimal app icon — two overlapping layers on teal."""
import sys
import os

from PyQt6.QtCore import Qt, QRectF, QPointF
from PyQt6.QtGui import QImage, QPainter, QColor, QBrush, QPen, QLinearGradient
from PyQt6.QtWidgets import QApplication


def create_app_icon(size=512):
    """Full color icon for the .app bundle."""
    app = QApplication.instance() or QApplication(sys.argv)
    img = QImage(size, size, QImage.Format.Format_ARGB32)
    img.fill(Qt.GlobalColor.transparent)

    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    s = size

    grad = QLinearGradient(QPointF(0, 0), QPointF(s, s))
    grad.setColorAt(0.0, QColor("#3A8E6A"))
    grad.setColorAt(1.0, QColor("#2C6E54"))
    p.setBrush(QBrush(grad))
    p.setPen(Qt.PenStyle.NoPen)
    p.drawRoundedRect(QRectF(0, 0, s, s), s * 0.22, s * 0.22)

    m = s * 0.2
    back = QRectF(m + s * 0.04, m + s * 0.04, s - m * 2, s - m * 2)
    p.setBrush(QBrush(QColor(255, 255, 255, 200)))
    p.setPen(QPen(QColor(255, 255, 255, 230), max(1, s * 0.005)))
    p.drawRoundedRect(back, s * 0.04, s * 0.04)

    front = QRectF(m - s * 0.04, m - s * 0.04, s - m * 2, s - m * 2)
    p.setBrush(QBrush(QColor(255, 255, 255, 70)))
    p.setPen(QPen(QColor(255, 255, 255, 150), max(1, s * 0.005)))
    p.drawRoundedRect(front, s * 0.04, s * 0.04)

    p.end()
    return img


def create_tray_icon(size=64):
    """Monochrome (black) tray icon — no background, just the two layers."""
    app = QApplication.instance() or QApplication(sys.argv)
    img = QImage(size, size, QImage.Format.Format_ARGB32)
    img.fill(Qt.GlobalColor.transparent)

    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    s = size
    stroke = max(1.5, s * 0.04)
    r = s * 0.06

    # Back layer — filled light gray, offset down-right
    m = s * 0.12
    back = QRectF(m + s * 0.06, m + s * 0.06, s - m * 2, s - m * 2)
    p.setBrush(QBrush(QColor(0, 0, 0, 60)))
    p.setPen(QPen(QColor(0, 0, 0, 200), stroke))
    p.drawRoundedRect(back, r, r)

    # Front layer — just outline, offset up-left
    front = QRectF(m - s * 0.06, m - s * 0.06, s - m * 2, s - m * 2)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(QPen(QColor(0, 0, 0, 200), stroke))
    p.drawRoundedRect(front, r, r)

    p.end()
    return img


def main():
    # App icon (color)
    create_app_icon(1024).save("icon.png")
    print("Created icon.png")

    iconset = "ScreenPin.iconset"
    os.makedirs(iconset, exist_ok=True)
    for size in [16, 32, 64, 128, 256, 512]:
        create_app_icon(size).save(f"{iconset}/icon_{size}x{size}.png")
        if size <= 512:
            create_app_icon(size * 2).save(f"{iconset}/icon_{size}x{size}@2x.png")
    os.system(f"iconutil -c icns {iconset}")
    print("Created ScreenPin.icns")

    # Tray icon (monochrome)
    create_tray_icon(128).save("tray_icon.png")
    print("Created tray_icon.png")


if __name__ == "__main__":
    main()
