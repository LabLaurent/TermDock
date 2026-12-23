from __future__ import annotations

from PySide6.QtCore import Qt, QRect, QSize, Signal
from PySide6.QtGui import (
    QColor, QFont, QFontMetrics, QKeyEvent, QPainter, QPalette,
)
from PySide6.QtWidgets import QWidget

from .terminal_emulator import TerminalEmulator, pyte_color_to_qcolor
from .theme import THEMES, get_saved_theme


class TerminalWidget(QWidget):
    data_sent = Signal(bytes)
    resized = Signal(int, int)

    def __init__(self, parent=None, cols: int = 120, rows: int = 32):
        super().__init__(parent)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setCursor(Qt.IBeamCursor)
        self.setAutoFillBackground(True)

        self.set_theme(get_saved_theme())

        self.font = QFont("Consolas", 11)
        self.font.setStyleHint(QFont.Monospace)
        self.setFont(self.font)
        self.fm = QFontMetrics(self.font)
        self.char_w = max(1, self.fm.horizontalAdvance("M"))
        self.char_h = max(1, self.fm.height())

        self.emulator = TerminalEmulator(cols, rows)
        self.view_offset = 0  # scrollback offset in lines
        self.at_bottom = True
        self._last_size = (0, 0)

    def set_theme(self, name: str) -> None:
        theme = THEMES.get(name, THEMES["dark"])
        self.bg = theme["terminal_bg"]
        self.fg = theme["terminal_fg"]
        self.ansi = theme["ansi"]
        pal = self.palette()
        pal.setColor(QPalette.Base, QColor(self.bg))
        pal.setColor(QPalette.Text, QColor(self.fg))
        self.setPalette(pal)
        self.update()

    # ----- sizing -------------------------------------------------------
    def sizeHint(self) -> QSize:
        return QSize(self.emulator.cols * self.char_w + 8, self.emulator.rows * self.char_h + 8)

    def resizeEvent(self, event) -> None:
        if event is not None:
            super().resizeEvent(event)
        cols = max(2, (self.width() - 8) // self.char_w)
        rows = max(2, (self.height() - 8) // self.char_h)
        if (cols, rows) != self._last_size:
            self._last_size = (cols, rows)
            self.emulator.resize(cols, rows)
            self.view_offset = 0
            self.resized.emit(cols, rows)
            self.update()

    # ----- feed / scroll ------------------------------------------------
    def feed(self, data: bytes) -> None:
        before_cursor = self.emulator.screen.cursor.y
        self.emulator.feed(data)
        if self.at_bottom:
            self.view_offset = 0
        else:
            # keep visual position stable when output arrives while scrolled up
            pass
        self.update()

    def wheelEvent(self, event) -> None:
        delta = event.angleDelta().y()
        lines = 3 if delta > 0 else -3
        max_offset = len(self.emulator.screen.history.top)
        self.view_offset = max(0, min(max_offset, self.view_offset - lines))
        self.at_bottom = self.view_offset == 0
        event.accept()

    def scroll_to_bottom(self) -> None:
        self.view_offset = 0
        self.at_bottom = True
        self.update()

    # ----- input --------------------------------------------------------
    def keyPressEvent(self, event: QKeyEvent) -> None:
        key = event.key()
        text = event.text()
        mods = event.modifiers()
        ctrl = bool(mods & Qt.ControlModifier)
        alt = bool(mods & Qt.AltModifier)
        shift = bool(mods & Qt.ShiftModifier)

        data: bytes = b""
        if key == Qt.Key_Return or key == Qt.Key_Enter:
            data = b"\r"
        elif key == Qt.Key_Backspace:
            data = b"\x7f"
        elif key == Qt.Key_Tab:
            data = b"\t"
        elif key == Qt.Key_Escape:
            data = b"\x1b"
        elif key == Qt.Key_Up:
            data = b"\x1b[A"
        elif key == Qt.Key_Down:
            data = b"\x1b[B"
        elif key == Qt.Key_Right:
            data = b"\x1b[C"
        elif key == Qt.Key_Left:
            data = b"\x1b[D"
        elif key == Qt.Key_Home:
            data = b"\x1b[H"
        elif key == Qt.Key_End:
            data = b"\x1b[F"
        elif key == Qt.Key_Delete:
            data = b"\x1b[3~"
        elif key == Qt.Key_PageUp:
            data = b"\x1b[5~"
        elif key == Qt.Key_PageDown:
            data = b"\x1b[6~"
        elif key == Qt.Key_F1:
            data = b"\x1bOP"
        elif key == Qt.Key_F2:
            data = b"\x1bOQ"
        elif key == Qt.Key_F3:
            data = b"\x1bOR"
        elif key == Qt.Key_F4:
            data = b"\x1bOS"
        elif ctrl and key >= Qt.Key_A and key <= Qt.Key_Z:
            data = bytes([key - Qt.Key_A + 1])
        elif ctrl and key == Qt.Key_BracketLeft:
            data = b"\x1c"
        elif text:
            data = text.encode("utf-8")
        if data:
            self.data_sent.emit(data)
            self.at_bottom = True
            self.view_offset = 0
        event.accept()

    def mousePressEvent(self, event) -> None:
        self.setFocus()
        super().mousePressEvent(event)

    # ----- drawing ------------------------------------------------------
    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        bg_color = QColor(self.bg)
        fg_color = QColor(self.fg)
        painter.fillRect(self.rect(), bg_color)
        screen = self.emulator.screen
        rows = self.emulator.rows
        cols = self.emulator.cols

        # Build visible lines: history (scrolled) + current screen
        display_lines = []
        hist = list(screen.history.top)
        if self.view_offset:
            start = max(0, len(hist) - self.view_offset)
            for line in hist[start:]:
                display_lines.append(line)
            # when scrolled up, still show current screen below history
            for y in range(rows):
                display_lines.append(screen.buffer[y])
        else:
            for y in range(rows):
                display_lines.append(screen.buffer[y])

        visible = (self.height() // self.char_h) + 1
        start_line = max(0, len(display_lines) - visible)
        lines = display_lines[start_line:start_line + visible]

        for row, line in enumerate(lines):
            y = row * self.char_h
            for col in range(min(cols, len(line))):
                char = line[col]
                fg = pyte_color_to_qcolor(char.fg, self.fg, self.ansi)
                bg = QColor(self.bg)
                if char.bg != "default":
                    bg = pyte_color_to_qcolor(char.bg, self.bg, self.ansi)
                if char.bold and fg == fg_color:
                    fg = QColor(self.ansi.get("brightwhite", "#ffffff"))
                if char.reverse:
                    fg, bg = bg, fg
                if char.underscore:
                    painter.setPen(fg)
                    painter.drawLine(col * self.char_w, y + self.char_h - 2,
                                     (col + 1) * self.char_w, y + self.char_h - 2)
                rect = QRect(col * self.char_w, y, self.char_w, self.char_h)
                if bg != bg_color:
                    painter.fillRect(rect, bg)
                painter.setPen(fg)
                text = char.data
                if text and text.strip() != "" or text == " ":
                    painter.drawText(rect, Qt.AlignLeft | Qt.AlignVCenter, text)

        # cursor (only when at bottom)
        if self.view_offset == 0 and self.hasFocus():
            cy = screen.cursor.y
            cx = screen.cursor.x
            if 0 <= cy < rows and 0 <= cx < cols:
                rect = QRect(cx * self.char_w, cy * self.char_h, self.char_w, self.char_h)
                painter.fillRect(rect, fg_color)
                painter.setPen(bg_color)
                ch = screen.buffer[cy][cx].data
                if ch:
                    painter.drawText(rect, Qt.AlignLeft | Qt.AlignVCenter, ch)
        painter.end()


