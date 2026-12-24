from __future__ import annotations

from PySide6.QtCore import QEvent, Qt, QRect, QSize, Signal
from PySide6.QtGui import (
    QClipboard, QColor, QFont, QFontMetrics, QKeyEvent, QMouseEvent, QPainter, QPalette,
)
from PySide6.QtWidgets import QApplication, QMenu, QWidget

from .terminal_emulator import TerminalEmulator, pyte_color_to_qcolor
from .theme import THEMES, get_saved_theme


class TerminalWidget(QWidget):
    data_sent = Signal(bytes)
    pasted = Signal(bytes)
    resized = Signal(int, int)
    tab_pressed = Signal()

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
        self._sel_start: tuple[int, int] | None = None
        self._sel_end: tuple[int, int] | None = None
        self._selecting = False
        self._bracketed_paste = False

    def set_theme(self, name: str) -> None:
        theme = THEMES.get(name, THEMES["dark"])
        self.bg = theme["terminal_bg"]
        self.fg = theme["terminal_fg"]
        self.ansi = theme["ansi"]
        pal = self.palette()
        pal.setColor(QPalette.Base, QColor(self.bg))
        pal.setColor(QPalette.Text, QColor(self.fg))
        pal.setColor(QPalette.Highlight, QColor("#264f78" if name != "light" else "#b6d7fa"))
        pal.setColor(QPalette.HighlightedText, QColor("#ffffff" if name != "light" else "#1f2328"))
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
            self._clear_selection()
            self.resized.emit(cols, rows)
            self.update()

    # ----- feed / scroll ------------------------------------------------
    def feed(self, data: bytes) -> None:
        if b"\x1b[?2004h" in data:
            self._bracketed_paste = True
        elif b"\x1b[?2004l" in data:
            self._bracketed_paste = False
        self.emulator.feed(data)
        if self.at_bottom:
            self.view_offset = 0
        self.update()

    def wheelEvent(self, event) -> None:
        delta = event.angleDelta().y()
        lines = 3 if delta > 0 else -3
        max_offset = len(self.emulator.screen.history.top)
        self.view_offset = max(0, min(max_offset, self.view_offset - lines))
        self.at_bottom = self.view_offset == 0
        self.update()
        event.accept()

    def scroll_to_bottom(self) -> None:
        self.view_offset = 0
        self.at_bottom = True
        self.update()

    # ----- display lines / selection ------------------------------------
    def _display_lines(self) -> list:
        screen = self.emulator.screen
        rows = self.emulator.rows
        hist = list(screen.history.top)
        lines = []
        if self.view_offset:
            start = max(0, len(hist) - self.view_offset)
            lines.extend(hist[start:])
        for y in range(rows):
            lines.append(screen.buffer[y])
        return lines

    def _visible_window(self, total: int) -> int:
        visible = (self.height() // self.char_h) + 1
        return max(0, total - visible)

    def _cell_at(self, pos) -> tuple[int, int]:
        lines = self._display_lines()
        start_line = self._visible_window(len(lines))
        row = max(0, int(pos.y() // self.char_h))
        col = max(0, int(pos.x() // self.char_w))
        line_idx = min(start_line + row, len(lines) - 1)
        col = min(col, max(0, len(lines[line_idx])))
        return (line_idx, col)

    def _selection_range(self):
        if self._sel_start is None or self._sel_end is None:
            return None
        a, b = sorted((self._sel_start, self._sel_end))
        return (a[0], a[1], b[0], b[1])

    def selected_text(self) -> str:
        rng = self._selection_range()
        if rng is None:
            return ""
        l1, c1, l2, c2 = rng
        if (l1, c1) == (l2, c2):
            return ""
        lines = self._display_lines()
        out = []
        for li in range(l1, min(l2, len(lines) - 1) + 1):
            line = lines[li]
            a = c1 if li == l1 else 0
            b = (c2 + 1) if li == l2 else len(line)
            out.append("".join(line[i].data for i in range(a, min(b, len(line)))).rstrip())
        return "\n".join(out).strip("\n")

    def _clear_selection(self) -> None:
        self._sel_start = None
        self._sel_end = None
        self._selecting = False

    def copy_selection(self) -> bool:
        text = self.selected_text()
        if not text:
            return False
        QApplication.clipboard().setText(text, QClipboard.Clipboard)
        return True

    def paste(self) -> None:
        text = QApplication.clipboard().text(QClipboard.Clipboard)
        if not text:
            return
        data = text.replace("\r\n", "\n").encode("utf-8")
        self.pasted.emit(data)
        if self._bracketed_paste:
            data = b"\x1b[200~" + data + b"\x1b[201~"
        self.data_sent.emit(data)
        self.at_bottom = True
        self.view_offset = 0
        self._clear_selection()
        self.update()

    # ----- input --------------------------------------------------------
    def event(self, event: QEvent) -> bool:
        # QWidget::event() handles Tab as focus navigation *before* keyPressEvent.
        # In a terminal, Tab must reach the remote shell for completion.
        if (
            event.type() == QEvent.KeyPress
            and event.key() == Qt.Key_Tab
            and not (event.modifiers() & Qt.ShiftModifier)
        ):
            self.keyPressEvent(event)
            return True
        return super().event(event)

    def keyPressEvent(self, event: QKeyEvent) -> None:
        key = event.key()
        text = event.text()
        mods = event.modifiers()
        ctrl = bool(mods & Qt.ControlModifier)
        alt = bool(mods & Qt.AltModifier)
        shift = bool(mods & Qt.ShiftModifier)

        # Copy / paste shortcuts (Windows + classic terminal conventions)
        if ctrl and key == Qt.Key_C and not shift:
            if self.copy_selection():
                self._clear_selection()
                self.update()
                event.accept()
                return
            # no selection: Ctrl+C sends SIGINT (handled below)
        elif (ctrl and shift and key == Qt.Key_C) or (ctrl and key == Qt.Key_Insert):
            if self.copy_selection():
                self.update()
            event.accept()
            return
        elif (ctrl and key == Qt.Key_V) or (ctrl and shift and key == Qt.Key_V) or (
            shift and key == Qt.Key_Insert
        ):
            self.paste()
            event.accept()
            return

        data: bytes = b""
        if key == Qt.Key_Return or key == Qt.Key_Enter:
            data = b"\r"
        elif key == Qt.Key_Backspace:
            data = b"\x7f"
        elif key == Qt.Key_Tab:
            self.tab_pressed.emit()
            event.accept()
            return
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
            self._clear_selection()
        event.accept()

    def mousePressEvent(self, event: QMouseEvent) -> None:
        self.setFocus()
        button = event.button()
        if button == Qt.LeftButton:
            self._sel_start = self._cell_at(event.position())
            self._sel_end = self._sel_start
            self._selecting = True
            self.update()
        elif button == Qt.MiddleButton:
            self.paste()
        elif button == Qt.RightButton:
            self._show_context_menu(event.globalPosition())
        event.accept()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self._selecting and (event.buttons() & Qt.LeftButton):
            self._sel_end = self._cell_at(event.position())
            self.update()
        event.accept()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if self._selecting and event.button() == Qt.LeftButton:
            self._sel_end = self._cell_at(event.position())
            self._selecting = False
            self.update()
        event.accept()

    def _show_context_menu(self, global_pos) -> None:
        menu = QMenu(self)
        copy_act = menu.addAction("Copier")
        copy_act.setEnabled(bool(self.selected_text()))
        paste_act = menu.addAction("Coller")
        paste_act.setEnabled(bool(QApplication.clipboard().text(QClipboard.Clipboard)))
        chosen = menu.exec(global_pos)
        if chosen == copy_act:
            self.copy_selection()
            self._clear_selection()
            self.update()
        elif chosen == paste_act:
            self.paste()

    # ----- drawing ------------------------------------------------------
    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        bg_color = QColor(self.bg)
        fg_color = QColor(self.fg)
        painter.fillRect(self.rect(), bg_color)
        screen = self.emulator.screen
        rows = self.emulator.rows
        cols = self.emulator.cols

        display_lines = self._display_lines()
        start_line = self._visible_window(len(display_lines))
        lines = display_lines[start_line:]
        rng = self._selection_range()
        pal = self.palette()

        for row, line in enumerate(lines):
            y = row * self.char_h
            line_idx = start_line + row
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
                rect = QRect(col * self.char_w, y, self.char_w, self.char_h)
                if rng and rng[0] <= line_idx <= rng[2]:
                    if (line_idx > rng[0] or col >= rng[1]) and (line_idx < rng[2] or col <= rng[3]):
                        bg = pal.color(QPalette.Highlight)
                        fg = pal.color(QPalette.HighlightedText)
                if char.underscore:
                    painter.setPen(fg)
                    painter.drawLine(col * self.char_w, y + self.char_h - 2,
                                     (col + 1) * self.char_w, y + self.char_h - 2)
                if bg != bg_color:
                    painter.fillRect(rect, bg)
                painter.setPen(fg)
                text = char.data
                if text and text.strip() != "" or text == " ":
                    painter.drawText(rect, Qt.AlignLeft | Qt.AlignVCenter, text)

        # cursor (only when at bottom)
        if self.view_offset == 0 and self.hasFocus() and not rng:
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
