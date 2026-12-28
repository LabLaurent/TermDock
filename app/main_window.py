from __future__ import annotations

import os
import posixpath
import re
import shlex
import stat as stat_mod
import sys
import webbrowser
from urllib.parse import unquote, urlparse

from PySide6.QtCore import QEvent, QSize, Qt, QThread, Signal, QObject, QTimer
from PySide6.QtGui import QAction, QCloseEvent
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFileDialog,
    QFormLayout, QFrame, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QMainWindow,
    QMessageBox, QPlainTextEdit, QProgressDialog, QPushButton, QSizePolicy, QSpinBox,
    QSplitter, QTabBar, QTabWidget, QTableWidget, QTableWidgetItem,
    QToolButton, QVBoxLayout, QWidget, QDockWidget,
)

from .host_keys import (
    HostKeyDecision, default_known_hosts_path, fetch_remote_key, fingerprint,
    known_hosts_entries, lookup_host_key, remove_host_key, save_host_key,
)
from .icons import app_icon
from .launcher import current_executable_command, launch_detached
from .ssh_client import SSHSession
from .terminal_widget import TerminalWidget
from .sftp_panel import SftpPanel
from .theme import (
    START_MODES, TAB_MODES, THEMES, apply_theme, get_auto_update, get_saved_theme,
    get_start_mode, get_tab_mode, save_auto_update, save_start_mode, save_tab_mode,
    save_theme,
)
from .ui_icons import IconToolButton, icon_button, ui_icon
from .update import UpdateCancelled, UpdateInfo, check_for_update, download_update, install_update
from .version import __version__, GITHUB_REPO


COMMON_COMMANDS = (
    "ls", "cd", "pwd", "cat", "less", "more", "head", "tail", "grep", "find",
    "mkdir", "rmdir", "rm", "cp", "mv", "touch", "chmod", "chown", "ln",
    "tar", "gzip", "gunzip", "zip", "unzip", "ssh", "scp", "sftp", "rsync",
    "curl", "wget", "python3", "python", "git", "vim", "nano", "vi",
    "ps", "top", "htop", "df", "du", "free", "uname", "whoami", "id",
    "echo", "export", "env", "which", "man", "sudo", "systemctl",
    "journalctl", "date", "uptime", "history", "exit", "clear",
)


class ConnectDialog(QDialog):
    def __init__(self, parent=None, settings: dict | None = None):
        super().__init__(parent)
        self.setWindowTitle("Nouvelle connexion SSH")
        s = settings or {}
        self.host = QLineEdit(s.get("host", ""))
        self.port = QSpinBox(); self.port.setRange(1, 65535); self.port.setValue(int(s.get("port", 22)))
        self.user = QLineEdit(s.get("username", ""))
        self.password = QLineEdit(s.get("password", "")); self.password.setEchoMode(QLineEdit.Password)
        self.show_pass_btn = QPushButton()
        self.show_pass_btn.setIcon(ui_icon("eye"))
        self.show_pass_btn.setIconSize(QSize(16, 16))
        self.show_pass_btn.setCheckable(True)
        self.show_pass_btn.setFixedWidth(32)
        self.show_pass_btn.setToolTip("Afficher le mot de passe")
        self.show_pass_btn.setFocusPolicy(Qt.NoFocus)
        self.show_pass_btn.toggled.connect(self._toggle_password_visibility)
        pass_row = QHBoxLayout(); pass_row.setContentsMargins(0, 0, 0, 0)
        pass_row.addWidget(self.password); pass_row.addWidget(self.show_pass_btn)
        pass_wrap = QWidget(); pass_wrap.setLayout(pass_row)

        self.keyfile = QLineEdit(s.get("keyfile", ""))
        self.key_btn = QPushButton("\N{HORIZONTAL ELLIPSIS}"); self.key_btn.setFixedWidth(32)
        self.key_btn.clicked.connect(self.pick_key)
        key_row = QHBoxLayout(); key_row.setContentsMargins(0, 0, 0, 0)
        key_row.addWidget(self.keyfile); key_row.addWidget(self.key_btn)
        key_wrap = QWidget(); key_wrap.setLayout(key_row)
        self.term = QComboBox(); self.term.addItems(["xterm-256color", "xterm", "vt100", "linux", "screen"])

        form = QFormLayout(self)
        form.addRow("H\u00f4te:", self.host)
        form.addRow("Port:", self.port)
        form.addRow("Utilisateur:", self.user)
        form.addRow("Mot de passe:", pass_wrap)
        form.addRow("Cl\u00e9 priv\u00e9e:", key_wrap)
        form.addRow("Type de terminal:", self.term)
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self._on_accept); buttons.rejected.connect(self.reject)
        form.addRow(buttons)
        self.host.setFocus()
        self.resize(440, 260)

    def _on_accept(self):
        if not self.host.text().strip():
            QMessageBox.warning(self, "Connexion", "L'h\u00f4te est requis.")
            return
        if not self.user.text().strip():
            QMessageBox.warning(self, "Connexion", "L'utilisateur est requis.")
            return
        self.accept()

    def pick_key(self):
        path, _ = QFileDialog.getOpenFileName(self, "Cl\u00e9 priv\u00e9e")
        if path:
            self.keyfile.setText(path)

    def _toggle_password_visibility(self, checked: bool) -> None:
        self.password.setEchoMode(QLineEdit.Normal if checked else QLineEdit.Password)
        self.show_pass_btn.setIcon(ui_icon("eye_off" if checked else "eye"))
        self.show_pass_btn.setToolTip("Masquer le mot de passe" if checked else "Afficher le mot de passe")

    def values(self) -> dict:
        return {
            "host": self.host.text().strip(),
            "port": self.port.value(),
            "username": self.user.text().strip(),
            "password": self.password.text(),
            "keyfile": self.keyfile.text().strip(),
            "term": self.term.currentText(),
        }


class ConnectWorker(QObject):
    connected = Signal(object)
    failed = Signal(str)
    host_key_request = Signal(object)

    def __init__(self, params: dict, on_data, on_disconnect):
        super().__init__()
        self.params = params
        self.on_data = on_data
        self.on_disconnect = on_disconnect

    def run(self):
        host = self.params["host"]
        port = int(self.params["port"])
        try:
            remote_key = fetch_remote_key(host, port)
        except Exception as exc:
            self.failed.emit(f"Impossible de vérifier la clé d'hôte de {host}:{port} : {exc}")
            return
        known_key = lookup_host_key(host, port)
        if known_key is None or known_key.asbytes() != remote_key.asbytes():
            req = HostKeyDecision(
                status="new" if known_key is None else "changed",
                host=host,
                port=port,
                key_type=remote_key.get_name(),
                fingerprint=fingerprint(remote_key),
                expected_fingerprint=fingerprint(known_key) if known_key is not None else "",
            )
            self.host_key_request.emit(req)
            if not req.event.wait(600):
                self.failed.emit("Connexion annulée : validation de la clé d'hôte expirée.")
                return
            if not req.accepted:
                self.failed.emit("Connexion annulée : clé d'hôte non approuvée.")
                return
            try:
                save_host_key(host, port, remote_key)
            except Exception as exc:
                self.failed.emit(f"Impossible d'enregistrer la clé d'hôte : {exc}")
                return
        try:
            session = SSHSession(self.on_data, self.on_disconnect)
            session.connect(
                host=host,
                port=port,
                username=self.params["username"],
                password=self.params.get("password", ""),
                key_filename=self.params.get("keyfile", ""),
                term=self.params.get("term", "xterm-256color"),
                host_keys_path=default_known_hosts_path(),
            )
            self.connected.emit(session)
        except Exception as exc:
            self.failed.emit(str(exc))


# Strip ANSI control sequences from remote output before inspecting shell echo.
_ANSI_RE = re.compile(
    r"\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)"  # OSC (title, OSC 7, ...)
    r"|\x1b\[[0-?]*[ -/]*[@-~]"           # CSI (colors, cursor moves, ...)
    r"|\x1b[@-Z\\-_]"                     # two-character ESC sequences
)
# Shell prompt end (e.g. "user@host:/etc# ", "user@host:/etc#cd", "user@host:~$ ").
_PROMPT_RE = re.compile(r"[#$>]\s*")
# Standalone prompt line showing the current directory (e.g. "root@host:/var/lib/3cxpbx#").
_PROMPT_CWD_RE = re.compile(r"^(?:[^\s:]+@)?[^\s:]*:(/[^\s#]*|~[^\s#]*)[#$>]\s*$")


class SessionTab(QWidget):
    session_disconnected = Signal(object)
    host_key_request = Signal(object)
    status = Signal(str)
    sftp_status = Signal(str)
    error = Signal(str)
    data_received = Signal(bytes)
    session_lost = Signal(str)

    def __init__(self, title: str, parent=None):
        super().__init__(parent)
        self.session: SSHSession | None = None
        self.title = title
        self.worker_thread: QThread | None = None
        self._worker: ConnectWorker | None = None
        self._params: dict = {}
        self._input_buffer = ""
        self._home_dir: str | None = None
        self._pending_cd: str | None = None
        self._out_tail = ""
        self._cd_timer = QTimer(self)
        self._cd_timer.setSingleShot(True)
        self._cd_timer.timeout.connect(self._apply_pending_cd)

        self.terminal = TerminalWidget()
        self.sftp = SftpPanel()
        self.terminal.data_sent.connect(self.send_data)
        self.terminal.pasted.connect(self._track_input_for_cd)
        self.terminal.tab_pressed.connect(self._handle_tab)
        self.terminal.resized.connect(self.on_terminal_resized)
        self.sftp.status.connect(self.sftp_status)
        self.sftp.error.connect(self.error)
        self.data_received.connect(self._on_data_received)
        self.session_lost.connect(self._on_session_lost)

        self.sftp.setMinimumWidth(360)
        split = QSplitter(Qt.Horizontal)
        split.addWidget(self.terminal)
        split.addWidget(self.sftp)
        split.setStretchFactor(0, 3)
        split.setStretchFactor(1, 2)
        split.setChildrenCollapsible(False)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(split)
        self.split = split
        self._splitter_initialized = False

        self.terminal.setFocus()

    def showEvent(self, event):
        super().showEvent(event)
        if not self._splitter_initialized and self.split.width() > 0:
            self._splitter_initialized = True
            total = self.split.width()
            # Give the SFTP browser enough room for file names at opening (~42%, min 420 px).
            sftp_w = min(max(420, int(total * 0.42)), max(420, total - 360))
            self.split.setSizes([total - sftp_w, sftp_w])

    def start_connect(self, params: dict):
        self._params = params
        self.status.emit(f"Connexion à {params['username']}@{params['host']}:{params['port']}…")
        thread = QThread(self)
        # Callbacks are invoked from background threads: emit Qt signals for thread safety.
        worker = ConnectWorker(
            params,
            on_data=lambda d: self.data_received.emit(d),
            on_disconnect=lambda m: self.session_lost.emit(m),
        )
        worker.moveToThread(thread)
        thread.started.connect(worker.run)
        worker.connected.connect(self.on_connected)
        worker.failed.connect(self.on_failed)
        worker.host_key_request.connect(self.host_key_request)
        worker.connected.connect(thread.quit)
        worker.failed.connect(thread.quit)
        thread.finished.connect(worker.deleteLater)
        thread.finished.connect(thread.deleteLater)
        thread.finished.connect(lambda: setattr(self, "_worker", None))
        # Keep Python references alive; otherwise the worker can be GC'd before running.
        self.worker_thread = thread
        self._worker = worker
        thread.start()

    def on_connected(self, session: SSHSession):
        self.session = session
        try:
            self.sftp.set_sftp(session.sftp)
            if session.sftp is not None:
                try:
                    self._home_dir = session.sftp.normalize(".")
                except Exception:
                    self._home_dir = None
        except Exception as exc:
            self.error.emit(f"SFTP indisponible: {exc}")
        # sync terminal size with remote pty
        cols = max(2, (self.terminal.width() - 8) // max(1, self.terminal.char_w))
        rows = max(2, (self.terminal.height() - 8) // max(1, self.terminal.char_h))
        self.terminal.emulator.resize(cols, rows)
        try:
            session.resize(cols, rows)
        except Exception:
            pass
        self.status.emit(f"Connecté à {self.title}")
        self.terminal.setFocus()
        self.terminal.update()

    def on_failed(self, message: str):
        self.session = None
        self.sftp.set_sftp(None)
        self.error.emit(f"Échec de la connexion à {self.title}: {message}")
        self.session_disconnected.emit(self)

    def _on_session_lost(self, message: str):
        self.session = None
        self.sftp.set_sftp(None)
        self.status.emit(message)
        self.session_disconnected.emit(self)

    def _on_data_received(self, data: bytes):
        self.terminal.feed(data)
        # Bonus: detect OSC 7 cwd reports (file://host/path) emitted by some shells.
        self._detect_osc7(data)
        # Main sync: parse the shell's echoed command line (works with TAB completion,
        # paste, long commands, etc., regardless of how the input was sent).
        self._detect_echoed_cd(data)

    def _detect_echoed_cd(self, data: bytes) -> None:
        text = _ANSI_RE.sub("", data.decode("utf-8", errors="ignore"))
        self._out_tail += text
        if len(self._out_tail) > 16384:
            self._out_tail = self._out_tail[-8192:]
        while "\n" in self._out_tail:
            line, self._out_tail = self._out_tail.split("\n", 1)
            # A '\r\n' terminates the command; bare '\r' redraws the same line
            # (during TAB completion), so keep only the final redrawn version.
            fragment = line.rstrip("\r").split("\r")[-1].strip()
            matches = list(_PROMPT_RE.finditer(fragment))
            if not matches:
                continue
            cmd = fragment[matches[-1].end():].strip()
            if cmd:
                self._maybe_follow_cd(cmd)
            else:
                # No command after the prompt: the shell is showing its new cwd.
                cwd = _PROMPT_CWD_RE.match(fragment)
                if cwd:
                    self._schedule_sftp_cd(cwd.group(1))
        # The final prompt often arrives without a trailing newline and stays in
        # _out_tail; it also reveals the shell's new directory.
        tail = self._out_tail.rstrip("\r").split("\r")[-1].strip()
        cwd = _PROMPT_CWD_RE.match(tail)
        if cwd:
            self._schedule_sftp_cd(cwd.group(1))

    def _detect_osc7(self, data: bytes) -> None:
        # OSC 7 format: ESC ] 7 ; file://host/path BEL  or ST (ESC \)
        try:
            text = data.decode("utf-8", errors="ignore")
        except Exception:
            return
        marker = "\x1b]7;"
        pos = 0
        while True:
            i = text.find(marker, pos)
            if i < 0:
                return
            start = i + len(marker)
            end_bel = text.find("\x07", start)
            end_st = text.find("\x1b\\", start)
            ends = [e for e in (end_bel, end_st) if e >= 0]
            if not ends:
                return
            end = min(ends)
            payload = text[start:end]
            pos = end + 1
            if payload.startswith("file://"):
                try:
                    path = unquote(urlparse(payload).path)
                except Exception:
                    continue
                if path:
                    self._schedule_sftp_cd(path)

    def send_data(self, data: bytes):
        if self.session:
            self.session.send(data)
        self._track_input_for_cd(data)

    def _track_input_for_cd(self, data: bytes) -> None:
        # Only handle simple typed input; ignore paste/control sequences except Enter/BS.
        if not data:
            return
        # Ignore escape sequences (arrows, function keys, etc.)
        if data.startswith(b"\x1b"):
            return
        try:
            text = data.decode("utf-8", errors="ignore")
        except Exception:
            return
        for ch in text:
            if ch in ("\r", "\n"):
                line = self._input_buffer.strip()
                self._input_buffer = ""
                self._maybe_follow_cd(line)
            elif ch == "\x7f" or ch == "\x08":
                self._input_buffer = self._input_buffer[:-1]
            elif ch == "\x03" or ch == "\x15":  # Ctrl+C / Ctrl+U
                self._input_buffer = ""
            elif ch.isprintable():
                self._input_buffer += ch
            # ignore other control chars

    def _handle_tab(self) -> None:
        if get_tab_mode() == "server" or self.sftp.sftp is None:
            if self.session:
                self.session.send(b"\t")
            return
        self._local_tab_complete()

    def _local_tab_complete(self) -> None:
        """Complete the current word using the SFTP directory + common commands."""
        assert self.session is not None
        line = self._input_buffer
        if not line or line[-1].isspace():
            return
        idx = len(line)
        while idx > 0 and not line[idx - 1].isspace():
            idx -= 1
        word = line[idx:]
        prefix_dir, prefix_name = posixpath.split(word)
        if prefix_dir:
            try:
                base = self.sftp.sftp.normalize(prefix_dir)
            except Exception:
                return
            display_dir = prefix_dir.rstrip("/") + "/"
        else:
            base = self.sftp.path or "."
            display_dir = ""
        try:
            attrs = self.sftp.sftp.listdir_attr(base)
        except Exception:
            return
        candidates: list[tuple[str, str]] = []
        for attr in attrs:
            name = attr.filename
            if name.startswith(prefix_name):
                is_dir = attr.st_mode is not None and stat_mod.S_ISDIR(attr.st_mode)
                candidates.append((display_dir + name + ("/" if is_dir else " "), name))
        if not prefix_dir and idx == 0:
            for cmd in COMMON_COMMANDS:
                if cmd.startswith(prefix_name):
                    candidates.append((cmd + " ", cmd))
        if not candidates:
            return
        if len(candidates) == 1:
            completion = candidates[0][0]
        else:
            common = posixpath.commonprefix([c[1] for c in candidates])
            if len(common) <= len(prefix_name):
                self.status.emit("Complétions : " + ", ".join(sorted(c[1] for c in candidates)))
                return
            completion = display_dir + common
        suffix = completion[len(word):]
        if not suffix:
            return
        self.session.send(b"\b" * len(word) + suffix.encode("utf-8"))
        self._input_buffer = line[:idx] + completion

    def _maybe_follow_cd(self, line: str) -> None:
        if not line:
            return
        # handle common forms: cd /path, cd, cd .., cd ~, cd ~/x, sudo cd ... (rare), "cd /etc"
        # also handle "cd/etc" (missing space) as a convenience.
        cmd = line
        # take first command before ; && || |
        for sep in ("&&", "||", ";", "|"):
            if sep in cmd:
                cmd = cmd.split(sep)[0].strip()
                break
        cmd = cmd.strip()
        if cmd.startswith("cd") and len(cmd) > 2 and not cmd[2].isspace():
            # e.g. cd/etc or cd..
            arg = cmd[2:]
            cmd = "cd " + arg
        try:
            parts = shlex.split(cmd)
        except Exception:
            parts = cmd.split()
        if not parts or parts[0] != "cd":
            return
        if len(parts) == 1:
            target = "~"
        else:
            target = parts[1]
        # ignore "cd -" (would need shell state)
        if target == "-":
            return
        self._schedule_sftp_cd(target)

    def _schedule_sftp_cd(self, target: str) -> None:
        if self.session is None or self.session.sftp is None:
            return
        # Resolve target relative to current SFTP path.
        current = self.sftp.path or "."
        home = self._home_dir or current
        if target == "~" or target == "":
            resolved = home
        elif target.startswith("~/"):
            resolved = posixpath.normpath(posixpath.join(home, target[2:]))
        elif posixpath.isabs(target):
            resolved = posixpath.normpath(target)
        else:
            resolved = posixpath.normpath(posixpath.join(current, target))

        # Delay slightly so the remote shell has applied the cd first, and cancel any
        # earlier pending navigation (e.g. an incomplete command or readline redraw).
        self._pending_cd = resolved
        self._cd_timer.stop()
        self._cd_timer.start(250)

    def _apply_pending_cd(self) -> None:
        path = self._pending_cd
        self._pending_cd = None
        if path is None or self.session is None or self.session.sftp is None:
            return
        try:
            # normalize/validate via SFTP; navigate handles UI refresh
            self.sftp.navigate(path, quiet=True)
        except Exception:
            pass

    def on_terminal_resized(self, cols: int, rows: int):
        if self.session:
            self.session.resize(cols, rows)

    def close_session(self):
        if self.session:
            self.session.close()
            self.session = None
        self.sftp.set_sftp(None)
        if self.worker_thread and self.worker_thread.isRunning():
            self.worker_thread.quit()
            self.worker_thread.wait(2000)


class KnownHostsDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Clés d'hôte connues")
        self.resize(560, 320)
        from PySide6.QtGui import QFont

        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(["Hôte", "Type", "Empreinte"])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        self._refresh()

        remove_btn = QPushButton("Supprimer la sélection")
        remove_btn.clicked.connect(self._remove_selected)
        close_btn = QPushButton("Fermer")
        close_btn.clicked.connect(self.accept)
        row = QHBoxLayout()
        row.addWidget(remove_btn)
        row.addStretch()
        row.addWidget(close_btn)
        layout = QVBoxLayout(self)
        layout.addWidget(self.table)
        layout.addLayout(row)
        self.path_label = QLabel(default_known_hosts_path())
        mono = QFont("Consolas")
        mono.setPointSize(8)
        self.path_label.setFont(mono)
        self.path_label.setStyleSheet("color: #888;")
        layout.addWidget(self.path_label)

    def _refresh(self):
        self.table.setRowCount(0)
        for entry, key_type, fp in known_hosts_entries():
            r = self.table.rowCount()
            self.table.insertRow(r)
            self.table.setItem(r, 0, QTableWidgetItem(entry))
            self.table.setItem(r, 1, QTableWidgetItem(key_type))
            self.table.setItem(r, 2, QTableWidgetItem(fp))

    def _remove_selected(self):
        row = self.table.currentRow()
        if row < 0:
            return
        entry = self.table.item(row, 0).text()
        reply = QMessageBox.question(
            self,
            "Supprimer la clé",
            f"Supprimer la clé enregistrée pour « {entry} » ?\n"
            "La prochaine connexion demandera de la valider à nouveau.",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if reply == QMessageBox.Yes:
            try:
                remove_host_key(entry)
                self._refresh()
            except Exception as exc:
                QMessageBox.critical(self, "Clés d'hôte", f"Suppression impossible : {exc}")


class UpdateCheckWorker(QObject):
    checked = Signal(object, str)

    def run(self):
        try:
            info = check_for_update()
        except Exception as exc:
            self.checked.emit(None, str(exc))
        else:
            self.checked.emit(info, "")


class UpdateDownloadWorker(QObject):
    progress = Signal(int, int)
    succeeded = Signal(str)
    failed = Signal(str)
    cancel_requested = False

    def __init__(self, info: UpdateInfo):
        super().__init__()
        self.info = info

    def run(self):
        def on_progress(done: int, total: int):
            self.progress.emit(done, total)
            return not self.cancel_requested

        try:
            path = download_update(self.info, on_progress=on_progress)
        except UpdateCancelled:
            return
        except Exception as exc:
            self.failed.emit(str(exc))
        else:
            self.succeeded.emit(path)


class WelcomeTab(QWidget):
    """Default tab shown at startup instead of the connection dialog."""

    def __init__(self, on_connect, parent=None):
        super().__init__(parent)
        self.setObjectName("welcomeTab")
        outer = QVBoxLayout(self)
        outer.addStretch()
        row = QHBoxLayout()
        row.addStretch()
        card = QFrame(self)
        card.setObjectName("welcomeCard")
        card.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(36, 28, 36, 28)
        card_layout.setSpacing(12)
        title = QLabel("Bienvenue dans TermDock", card)
        title.setObjectName("welcomeTitle")
        title.setAlignment(Qt.AlignCenter)
        desc = QLabel(
            "Cliquez sur « ＋ » à droite des onglets (ou Ctrl+N) pour ouvrir une session SSH.",
            card,
        )
        desc.setObjectName("welcomeDesc")
        desc.setWordWrap(True)
        desc.setAlignment(Qt.AlignCenter)
        desc.setMinimumHeight(40)
        btn = QPushButton("Nouvelle connexion…", card)
        btn.setFixedWidth(210)
        btn.clicked.connect(on_connect)
        card_layout.addWidget(title)
        card_layout.addWidget(desc)
        card_layout.addSpacing(6)
        card_layout.addWidget(btn, alignment=Qt.AlignCenter)
        row.addWidget(card)
        row.addStretch()
        outer.addLayout(row)
        outer.addStretch()


class SettingsDialog(QDialog):
    def __init__(self, parent=None, on_check_updates=None):
        super().__init__(parent)
        self.setWindowTitle("Paramètres")
        self.resize(400, 290)
        self.theme_combo = QComboBox()
        for key, cfg in THEMES.items():
            self.theme_combo.addItem(cfg["label"], key)
        self.theme_combo.setCurrentIndex(self.theme_combo.findData(get_saved_theme()))

        self.start_combo = QComboBox()
        for key, label in START_MODES.items():
            self.start_combo.addItem(label, key)
        self.start_combo.setCurrentIndex(self.start_combo.findData(get_start_mode()))

        self.tab_combo = QComboBox()
        for key, label in TAB_MODES.items():
            self.tab_combo.addItem(label, key)
        self.tab_combo.setCurrentIndex(self.tab_combo.findData(get_tab_mode()))

        self.auto_update_check = QCheckBox("Vérifier les mises à jour au démarrage")
        self.auto_update_check.setChecked(get_auto_update())

        self.host_keys_btn = QPushButton("Clés d'hôte connues…")
        self.host_keys_btn.clicked.connect(lambda: KnownHostsDialog(self).exec())

        self.update_btn = QPushButton(ui_icon("update"), "Vérifier les mises à jour")
        if on_check_updates is not None:
            self.update_btn.clicked.connect(on_check_updates)

        form = QFormLayout(self)
        form.addRow("Thème :", self.theme_combo)
        form.addRow("Affichage au démarrage :", self.start_combo)
        form.addRow("Complétion TAB :", self.tab_combo)
        form.addRow(self.auto_update_check)
        form.addRow(self.host_keys_btn)
        form.addRow(self.update_btn)
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        form.addRow(buttons)

    def selected_theme(self) -> str:
        return str(self.theme_combo.currentData())

    def selected_start_mode(self) -> str:
        return str(self.start_combo.currentData())

    def selected_tab_mode(self) -> str:
        return str(self.tab_combo.currentData())

    def selected_auto_update(self) -> bool:
        return self.auto_update_check.isChecked()


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("TermDock — SSH + SFTP")
        self.setWindowIcon(app_icon())
        self.resize(1280, 760)
        self._settings = {"host": "", "port": 22, "username": "", "password": "", "keyfile": ""}
        self._tab_close_buttons: dict[QWidget, QToolButton] = {}

        self.tabs = QTabWidget()
        self.tabs.setTabsClosable(True)
        self.tabs.tabCloseRequested.connect(self.close_tab)
        self.tabs.currentChanged.connect(self.on_tab_changed)
        self.tabs.tabBar().setExpanding(False)
        self.tabs.tabBar().installEventFilter(self)
        self.setCentralWidget(self.tabs)
        self.tabs.addTab(WelcomeTab(self.new_connection), "Accueil")
        self.tabs.addTab(QWidget(), "＋")
        self.tabs.setTabToolTip(1, "Nouvelle connexion (Ctrl+N)")
        self.tabs.tabBar().setTabButton(0, QTabBar.RightSide, None)
        self.tabs.tabBar().setTabButton(1, QTabBar.RightSide, None)

        self.settings_btn = icon_button("settings", "Paramètres", self.open_settings, self.tabs)
        self.settings_btn.setObjectName("settingsTabBtn")
        self.settings_btn.setFixedSize(32, 28)
        self.tabs.setCornerWidget(self.settings_btn, Qt.TopRightCorner)

        new_shortcut = QAction("Nouvelle connexion", self)
        new_shortcut.setShortcut("Ctrl+N")
        new_shortcut.triggered.connect(self.new_connection)
        self.addAction(new_shortcut)

        app = QApplication.instance()
        if app is not None:
            app.paletteChanged.connect(self._refresh_icons)

        self.version_label = QLabel(f"v{__version__}")
        self.version_label.setStyleSheet("color: #888; padding-left: 8px; padding-right: 4px;")
        self.version_label.setToolTip(f"Version {__version__}")
        self.statusBar().addPermanentWidget(self.version_label)

        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setMaximumHeight(110)
        dock = QDockWidget("Journal", self)
        dock.setWidget(self.log)
        dock.setAllowedAreas(Qt.BottomDockWidgetArea | Qt.TopDockWidgetArea)
        self.addDockWidget(Qt.BottomDockWidgetArea, dock)
        self.log_dock = dock

        if get_auto_update():
            QTimer.singleShot(100, self._startup_sequence)

    def new_connection(self):
        dlg = ConnectDialog(self, self._settings)
        if dlg.exec() != QDialog.Accepted:
            if self.tabs.count() == 0:
                self.statusBar().showMessage("Aucune connexion.")
            return
        params = dlg.values()
        self._settings.update({k: v for k, v in params.items() if k != "password"})
        # keep password in memory only for convenience during session, not persisted
        self._settings["password"] = params.get("password", "")
        title = f"{params['username']}@{params['host']}"
        tab = SessionTab(title)
        tab.status.connect(self.show_status)
        tab.sftp_status.connect(self.show_sftp_status)
        tab.error.connect(self.show_error)
        tab.session_disconnected.connect(self.on_session_disconnected)
        tab.host_key_request.connect(self.prompt_host_key)
        idx = self._add_session_tab(tab, title)
        self.tabs.setCurrentIndex(idx)
        tab.start_connect(params)

    def eventFilter(self, obj, event: QEvent):
        """Clicking the trailing '+' tab opens the connection dialog without selecting it."""
        if (obj is self.tabs.tabBar()
                and event.type() == QEvent.MouseButtonPress
                and event.button() == Qt.LeftButton):
            idx = self.tabs.tabBar().tabAt(event.position().toPoint())
            if idx == self.tabs.count() - 1:
                QTimer.singleShot(0, self.new_connection)
                return True
        return super().eventFilter(obj, event)

    def _add_session_tab(self, tab: SessionTab, title: str) -> int:
        idx = self.tabs.insertTab(self.tabs.count() - 1, tab, title)
        btn = QToolButton(self.tabs)
        btn.setText("✕")
        btn.setObjectName("tabCloseBtn")
        btn.setToolTip("Fermer cet onglet")
        btn.setFixedSize(20, 20)
        btn.setCursor(Qt.PointingHandCursor)
        btn.clicked.connect(lambda _checked=False, t=tab: self.close_tab(self.tabs.indexOf(t)))
        self._tab_close_buttons[tab] = btn
        self.tabs.tabBar().setTabButton(idx, QTabBar.RightSide, btn)
        self._update_tab_close_buttons()
        return idx

    def _update_tab_close_buttons(self):
        """Highlight the '✕' of the active tab in red (not only on hover)."""
        current = self.tabs.currentIndex()
        for i in range(1, self.tabs.count() - 1):
            btn = self._tab_close_buttons.get(self.tabs.widget(i))
            if btn is None:
                continue
            active = i == current
            if btn.property("active") != active:
                btn.setProperty("active", active)
                btn.style().unpolish(btn)
                btn.style().polish(btn)

    def on_session_disconnected(self, tab: SessionTab):
        idx = self.tabs.indexOf(tab)
        if idx >= 0:
            self.tabs.setTabText(idx, tab.title + " (déconnecté)")

    def on_tab_changed(self, idx):
        self._update_tab_close_buttons()
        w = self.tabs.widget(idx)
        if isinstance(w, SessionTab):
            w.terminal.setFocus()

    def close_tab(self, idx):
        if idx < 1 or idx >= self.tabs.count() - 1:
            return
        w = self.tabs.widget(idx)
        self._tab_close_buttons.pop(w, None)
        self.tabs.removeTab(idx)
        if isinstance(w, SessionTab):
            w.close_session()
            w.deleteLater()
        # Never leave the trailing '+' tab selected after closing a session.
        if self.tabs.currentIndex() >= self.tabs.count() - 1:
            self.tabs.setCurrentIndex(max(0, min(idx, self.tabs.count() - 2)))
        self._update_tab_close_buttons()

    def show_status(self, text: str):
        self.log.appendPlainText(text)
        self.statusBar().showMessage(text, 5000)

    def show_sftp_status(self, text: str):
        """SFTP messages go to the journal and status bar, not the top connection banner."""
        self.log.appendPlainText(text)
        self.statusBar().showMessage(text, 3000)

    def _refresh_icons(self):
        """Re-tint vector icons after a theme/palette change."""
        for i in range(self.tabs.count()):
            tab = self.tabs.widget(i)
            if isinstance(tab, SessionTab):
                tab.sftp.refresh_icons()
                for btn in tab.sftp.findChildren(IconToolButton):
                    btn.refresh_icon()
        dlg = QApplication.activeModalWidget()
        if isinstance(dlg, ConnectDialog):
            dlg.show_pass_btn.setIcon(
                ui_icon("eye_off" if dlg.show_pass_btn.isChecked() else "eye")
            )

    def show_error(self, text: str):
        self.log.appendPlainText("[ERREUR] " + text)
        self.log_dock.show()
        self.statusBar().showMessage(text, 8000)
        QMessageBox.critical(self, "Erreur SSH", text)

    def prompt_host_key(self, req: HostKeyDecision):
        """Called on the GUI thread while ConnectWorker waits for the decision."""
        try:
            if req.status == "new":
                title = "Nouvelle clé d'hôte"
                text = (
                    f"La clé d'hôte de {req.host}:{req.port} n'est pas encore connue.\n\n"
                    f"Type : {req.key_type}\nEmpreinte : {req.fingerprint}\n\n"
                    "Faire confiance et l'enregistrer ?"
                )
                icon = QMessageBox.Question
                yes_text = "Faire confiance"
            else:
                title = "Clé d'hôte modifiée !"
                text = (
                    f"ATTENTION : la clé d'hôte de {req.host}:{req.port} a changé.\n"
                    "Cela peut indiquer une interception (MITM) ou un changement légitime du serveur.\n\n"
                    f"Empreinte enregistrée : {req.expected_fingerprint}\n"
                    f"Nouvelle empreinte    : {req.fingerprint}\n\n"
                    "Remplacer la clé enregistrée et continuer ?"
                )
                icon = QMessageBox.Warning
                yes_text = "Remplacer la clé"
            box = QMessageBox(self)
            box.setIcon(icon)
            box.setWindowTitle(title)
            box.setText(text)
            box.setStandardButtons(QMessageBox.Yes | QMessageBox.No)
            box.setDefaultButton(QMessageBox.No)
            box.button(QMessageBox.Yes).setText(yes_text)
            box.button(QMessageBox.No).setText("Annuler")
            req.accepted = box.exec() == QMessageBox.Yes
        except Exception:
            req.accepted = False
        finally:
            req.event.set()

    def _startup_sequence(self):
        """Check for updates in a worker thread; the Accueil tab is already open."""
        if not get_auto_update():
            return
        thread = QThread(self)
        worker = UpdateCheckWorker()
        worker.moveToThread(thread)
        thread.started.connect(worker.run)
        worker.checked.connect(self._on_startup_update_checked, Qt.QueuedConnection)
        worker.checked.connect(thread.quit, Qt.QueuedConnection)
        thread.finished.connect(worker.deleteLater)
        thread.finished.connect(thread.deleteLater)
        self._check_thread = thread
        self._check_worker = worker
        thread.start()

    def _on_startup_update_checked(self, info: UpdateInfo | None, error: str):
        self._check_thread = None
        self._check_worker = None
        if info is not None and info.has_update:
            choice = self._offer_update(info, automatic=True)
            if choice == "download":
                self._download_update(info)

    def check_updates(self):
        parent = QApplication.activeModalWidget() or self
        try:
            info = check_for_update()
        except Exception as exc:
            box = QMessageBox(parent)
            box.setIcon(QMessageBox.Warning)
            box.setWindowTitle("Mises \u00e0 jour")
            box.setText("Impossible de v\u00e9rifier les mises \u00e0 jour.")
            box.setInformativeText(str(exc))
            open_btn = box.addButton("Ouvrir les releases", QMessageBox.ActionRole)
            box.addButton(QMessageBox.Close)
            box.exec()
            if box.clickedButton() == open_btn:
                webbrowser.open(f"https://github.com/{GITHUB_REPO}/releases")
            return
        if info.has_update:
            choice = self._offer_update(info, automatic=False, parent=parent)
            if choice == "download":
                self._download_update(info)
        else:
            latest = info.latest or info.current
            QMessageBox.information(
                parent,
                "Mises \u00e0 jour",
                f"Vous utilisez la derni\u00e8re version.\n\nVersion actuelle : {info.current}\nDerni\u00e8re version : {latest}",
            )

    def _offer_update(self, info: UpdateInfo, automatic: bool = False, parent=None):
        can_install = bool(getattr(sys, "frozen", False)) and bool(info.asset_url)
        box = QMessageBox(parent or self)
        box.setIcon(QMessageBox.Information)
        box.setWindowTitle("Mise à jour disponible")
        box.setText(
            "Une nouvelle version de TermDock est disponible.\n\n"
            f"Version actuelle : {info.current}\nDernière version : {info.latest}"
        )
        install_btn = None
        if can_install:
            install_btn = box.addButton("Télécharger et installer", QMessageBox.AcceptRole)
        page_btn = box.addButton("Ouvrir la page", QMessageBox.ActionRole)
        box.addButton("Plus tard" if automatic else "Annuler", QMessageBox.RejectRole)
        box.setDefaultButton(install_btn or page_btn)
        box.exec()
        clicked = box.clickedButton()
        if clicked == install_btn:
            return "download"
        if clicked == page_btn:
            webbrowser.open(info.url)
            return "page"
        return "later"

    def _update_progress_value(self, done: int, total: int):
        progress = getattr(self, "_update_progress", None)
        if progress is None:
            return
        if total > 0:
            progress.setMaximum(100)
            progress.setValue(min(100, int(done * 100 / total)))
            label = f"Téléchargement… {done / 1048576:.1f} / {total / 1048576:.1f} Mo"
        else:
            progress.setMaximum(0)
            label = f"Téléchargement… {done / 1048576:.1f} Mo"
        progress.setLabelText(label)

    def _download_update(self, info: UpdateInfo, on_done=None):
        progress = QProgressDialog("Téléchargement de la mise à jour…", "Annuler", 0, 100, self)
        progress.setWindowTitle("Mise à jour")
        progress.setMinimumDuration(0)
        progress.setWindowModality(Qt.ApplicationModal)
        progress.setAutoClose(False)
        progress.show()
        progress.raise_()
        progress.activateWindow()
        thread = QThread(self)
        worker = UpdateDownloadWorker(info)
        worker.moveToThread(thread)
        # All signal connections to GUI slots must be queued: Qt forbids touching
        # widgets from the worker thread (caused "TermDock ne répond pas").
        thread.started.connect(worker.run)
        worker.progress.connect(self._update_progress_value, Qt.QueuedConnection)
        worker.succeeded.connect(self._on_download_succeeded, Qt.QueuedConnection)
        worker.failed.connect(self._on_download_failed, Qt.QueuedConnection)
        worker.succeeded.connect(thread.quit, Qt.QueuedConnection)
        worker.failed.connect(thread.quit, Qt.QueuedConnection)
        thread.finished.connect(self._on_download_thread_finished, Qt.QueuedConnection)
        thread.finished.connect(worker.deleteLater)
        thread.finished.connect(thread.deleteLater)
        progress.canceled.connect(self._on_download_canceled)
        self._update_info = info
        self._update_done_callback = on_done
        self._update_canceled = False
        self._update_succeeded = False
        self._update_thread = thread
        self._update_worker = worker
        self._update_progress = progress
        thread.start()

    def _on_download_canceled(self):
        self._update_canceled = True
        worker = getattr(self, "_update_worker", None)
        if worker is not None:
            worker.cancel_requested = True

    def _on_download_thread_finished(self):
        progress = getattr(self, "_update_progress", None)
        if progress is not None:
            progress.close()
        self._update_thread = None
        self._update_worker = None
        self._update_progress = None
        if self._update_canceled and not self._update_succeeded:
            self._finish_update()

    def _finish_update(self):
        cb = getattr(self, "_update_done_callback", None)
        self._update_done_callback = None
        if cb is not None:
            cb()

    def _on_download_failed(self, message: str):
        progress = getattr(self, "_update_progress", None)
        if progress is not None:
            progress.close()
        QMessageBox.warning(self, "Mise à jour", f"Téléchargement impossible :\n{message}")
        self._finish_update()

    def _on_download_succeeded(self, path: str):
        self._update_succeeded = True
        progress = getattr(self, "_update_progress", None)
        if progress is not None:
            progress.close()
        info = getattr(self, "_update_info", None)
        version = info.latest if info is not None else ""
        # Parent to any active modal (e.g. connection dialog) so the install
        # confirmation is never hidden behind it.
        parent = QApplication.activeModalWidget() or self
        box = QMessageBox(parent)
        box.setIcon(QMessageBox.Information)
        box.setWindowModality(Qt.ApplicationModal)
        box.setWindowTitle("Installer la mise à jour")
        box.setText(
            f"La version {version} est téléchargée.\n\n"
            "Installer et redémarrer TermDock maintenant ?\n"
            "(les sessions SSH en cours seront fermées)"
        )
        box.setStandardButtons(QMessageBox.Yes | QMessageBox.No)
        box.setDefaultButton(QMessageBox.Yes)
        box.button(QMessageBox.Yes).setText("Installer et redémarrer")
        box.button(QMessageBox.No).setText("Plus tard")
        box.raise_()
        box.activateWindow()
        reply = box.exec()
        if reply != QMessageBox.Yes:
            self.show_status(f"Mise à jour téléchargée : {path} (installation reportée).")
            self._finish_update()
            return
        try:
            install_update(path)
        except Exception as exc:
            QMessageBox.critical(self, "Mise à jour", f"Installation impossible :\n{exc}")
            self._finish_update()
            return
        self._update_done_callback = None
        self.close()
        QApplication.quit()

    def apply_start_mode(self):
        mode = get_start_mode()
        if mode == "maximized":
            self.showMaximized()
        else:
            self.showNormal()

    def open_settings(self):
        previous_theme = get_saved_theme()
        previous_mode = get_start_mode()
        dlg = SettingsDialog(self, self.check_updates)
        if dlg.exec() != QDialog.Accepted:
            return
        theme = dlg.selected_theme()
        mode = dlg.selected_start_mode()
        tab_mode = dlg.selected_tab_mode()
        auto_update = dlg.selected_auto_update()
        save_theme(theme)
        save_start_mode(mode)
        save_tab_mode(tab_mode)
        save_auto_update(auto_update)
        apply_theme(QApplication.instance(), theme)
        for i in range(self.tabs.count()):
            w = self.tabs.widget(i)
            if isinstance(w, SessionTab):
                w.terminal.set_theme(theme)
        self.show_status(
            f"Thème : {THEMES[theme]['label']} — Affichage : {START_MODES[mode]} — TAB : {TAB_MODES[tab_mode]}"
        )
        if theme == previous_theme and mode == previous_mode:
            return
        reply = QMessageBox.question(
            self,
            "Redémarrer TermDock",
            "Pour appliquer entièrement ces réglages, TermDock doit redémarrer.\n\nRedémarrer maintenant ?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.Yes,
        )
        if reply == QMessageBox.Yes:
            self.restart_app()
        else:
            self.show_status("Réglages enregistrés : seront appliqués au prochain redémarrage.")

    def restart_app(self):
        program, args, cwd = current_executable_command()
        try:
            launch_detached(program, args, cwd)
        except Exception as exc:
            QMessageBox.critical(self, "Redémarrage", f"Impossible de relancer TermDock :\n{exc}")
            return
        self.close()
        QApplication.quit()

    def closeEvent(self, event: QCloseEvent):
        for i in range(self.tabs.count()):
            w = self.tabs.widget(i)
            if isinstance(w, SessionTab):
                w.close_session()
        event.accept()


def main():
    import sys
    from PySide6.QtGui import QFont
    from PySide6.QtWidgets import QApplication
    app = QApplication(sys.argv)
    app.setApplicationName("TermDock")
    app.setWindowIcon(app_icon())
    apply_theme(app, get_saved_theme())
    font = QFont(app.font())
    if font.pointSize() > 0:
        font.setPointSize(font.pointSize() + 1)
    else:
        font.setPointSize(10)
    app.setFont(font)
    win = MainWindow()
    win.show()
    win.apply_start_mode()
    sys.exit(app.exec())









