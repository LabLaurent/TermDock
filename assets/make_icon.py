"""Generate assets/termdock.ico (multi-size Windows icon) with PySide6."""
from __future__ import annotations

import struct
from pathlib import Path

from PySide6.QtCore import QBuffer, QIODevice, QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QApplication

SIZES = (16, 24, 32, 48, 64, 128, 256)
OUT = Path(__file__).with_name("termdock.ico")


def render(size: int) -> bytes:
    scale = 4 if size <= 64 else 2
    s = size * scale
    pm = QPixmap(s, s)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing, True)

    pad = s * 0.04
    radius = s * 0.22
    rect = QRectF(pad, pad, s - 2 * pad, s - 2 * pad)

    grad = QLinearGradient(rect.topLeft(), rect.bottomRight())
    grad.setColorAt(0.0, QColor("#16202c"))
    grad.setColorAt(1.0, QColor("#0d1117"))
    p.setBrush(grad)
    p.setPen(QPen(QColor("#38bdf8"), max(1.0, s * 0.025)))
    p.drawRoundedRect(rect, radius, radius)

    # Top "title bar" with three small dots, suggesting a terminal window
    bar_h = s * 0.20
    bar = QRectF(pad + s * 0.025, pad + s * 0.025, s - 2 * pad - s * 0.05, bar_h)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#243244"))
    p.drawRoundedRect(bar, radius * 0.55, radius * 0.55)
    dot_r = s * 0.022
    for i, color in enumerate(("#f87171", "#fbbf24", "#34d399")):
        p.setBrush(QColor(color))
        cx = bar.left() + s * 0.075 + i * s * 0.075
        p.drawEllipse(QPointF(cx, bar.center().y()), dot_r, dot_r)

    # Terminal prompt ">" in cyan + cursor "_" in light grey
    pw = max(1.5, s * 0.055)
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(QColor("#38bdf8"), pw, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    x1, x2 = s * 0.24, s * 0.45
    y1, ym, y2 = s * 0.44, s * 0.62, s * 0.80
    p.drawLine(QPointF(x1, y1), QPointF(x2, ym))
    p.drawLine(QPointF(x2, ym), QPointF(x1, y2))

    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#e6edf3"))
    p.drawRoundedRect(QRectF(s * 0.52, s * 0.74, s * 0.24, pw * 1.15), pw * 0.4, pw * 0.4)

    # Small folder/dock accent on the right
    f = QRectF(s * 0.62, s * 0.40, s * 0.20, s * 0.22)
    p.setBrush(QColor("#f0b429"))
    p.drawRoundedRect(f, s * 0.02, s * 0.02)
    p.setBrush(QColor("#ffd166"))
    p.drawRoundedRect(QRectF(f.left(), f.top() - s * 0.035, f.width() * 0.48, s * 0.055),
                      s * 0.015, s * 0.015)
    p.end()

    out = QBuffer()
    out.open(QIODevice.WriteOnly)
    pm.scaled(size, size, Qt.IgnoreAspectRatio, Qt.SmoothTransformation).save(out, "PNG")
    return bytes(out.data())


def main() -> None:
    app = QApplication.instance() or QApplication([])
    images = [(size, render(size)) for size in SIZES]
    header = struct.pack("<HHH", 0, 1, len(images))
    offset = 6 + 16 * len(images)
    entries = bytearray()
    data = bytearray()
    for size, png in images:
        dim = 0 if size == 256 else size
        entries += struct.pack("<BBBBHHII", dim, dim, 0, 0, 1, 32, len(png), offset)
        data += png
        offset += len(png)
    OUT.write_bytes(header + bytes(entries) + bytes(data))
    print(f"Wrote {OUT} ({OUT.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
