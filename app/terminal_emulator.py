from __future__ import annotations

import pyte


def pyte_color_to_qcolor(color, default):
    """Convert a pyte color to a QColor-compatible hex/name string."""
    from PySide6.QtGui import QColor

    if color is None or color == "default":
        return QColor(default)

    # Named basic colors
    named = {
        "black": "#1e1e1e",
        "red": "#cd3131",
        "green": "#0dbc79",
        "brown": "#e5e510",
        "blue": "#2472c8",
        "magenta": "#bc3fbc",
        "cyan": "#11a8cd",
        "white": "#e5e5e5",
        "default": default,
    }
    if isinstance(color, str):
        if color in named:
            return QColor(named[color])
        # bright colors
        bright = {
            "brightblack": "#666666",
            "brightred": "#f14c4c",
            "brightgreen": "#23d18b",
            "brightbrown": "#f5f543",
            "brightblue": "#3b8eea",
            "brightmagenta": "#d670d6",
            "brightcyan": "#29b8db",
            "brightwhite": "#ffffff",
        }
        if color in bright:
            return QColor(bright[color])
        # hex like "ff00aa" or "#ff00aa"
        h = color.lstrip("#")
        if len(h) == 6:
            return QColor("#" + h)
        # 256-color index as string
        if h.isdigit():
            return _xterm_256_to_qcolor(int(h))
        return QColor(default)

    # sometimes pyte gives tuples (r,g,b) or int
    if isinstance(color, (tuple, list)) and len(color) == 3:
        r, g, b = color
        return QColor(int(r), int(g), int(b))
    if isinstance(color, int):
        return _xterm_256_to_qcolor(color)
    return QColor(default)


def _xterm_256_to_qcolor(idx: int):
    from PySide6.QtGui import QColor

    idx = max(0, min(255, int(idx)))
    # basic 16
    base = [
        "#000000", "#cd3131", "#0dbc79", "#e5e510",
        "#2472c8", "#bc3fbc", "#11a8cd", "#e5e5e5",
        "#666666", "#f14c4c", "#23d18b", "#f5f543",
        "#3b8eea", "#d670d6", "#29b8db", "#ffffff",
    ]
    if idx < 16:
        return QColor(base[idx])
    if idx < 232:
        idx -= 16
        r = (idx // 36) % 6
        g = (idx // 6) % 6
        b = idx % 6
        def conv(v):
            return 0 if v == 0 else 55 + v * 40
        return QColor(conv(r), conv(g), conv(b))
    # grayscale
    v = 8 + (idx - 232) * 10
    return QColor(v, v, v)


class TerminalEmulator:
    """pyte-based terminal emulator holding screen state."""

    def __init__(self, cols: int = 120, rows: int = 32):
        self.cols = max(2, cols)
        self.rows = max(2, rows)
        self.screen = pyte.HistoryScreen(self.cols, self.rows, history=5000, ratio=0.5)
        self.stream = pyte.Stream(self.screen)
        self.screen.set_mode(pyte.modes.LNM)

    def feed(self, data: bytes) -> None:
        try:
            text = data.decode("utf-8", errors="replace")
        except Exception:
            text = data.decode("latin1", errors="replace")
        self.stream.feed(text)

    def resize(self, cols: int, rows: int) -> None:
        cols = max(2, cols)
        rows = max(2, rows)
        if cols == self.cols and rows == self.rows:
            return
        self.cols = cols
        self.rows = rows
        self.screen.resize(rows, cols)
