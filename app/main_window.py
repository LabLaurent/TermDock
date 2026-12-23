from __future__ import annotations

import os
import posixpath
import shlex
import stat as stat_mod
import sys
import webbrowser
from urllib.parse import unquote, urlparse

from PySide6.QtCore import Qt, QThread, Signal, QObject, QTimer, QProcess
from PySide6.QtGui import QAction, QCloseEvent, QKeySequence
from PySide6.QtWidgets import (
    QApplication, QComboBox, QDialog, QDialogButtonBox, QFileDialog, QFormLayout,
    QHBoxLayout, QLabel, QLineEdit, QMainWindow, QMessageBox, QPlainTextEdit,
    QPushButton, QSpinBox, QSplitter, QTabBar, QTabWidget, QToolBar, QToolButton,
    QVBoxLayout, QWidget, QDockWidget,
)

from .icons import app_icon
from .ssh_client import SSHSession
from .terminal_widget import TerminalWidget
from .sftp_panel import SftpPanel
from .theme import (
    START_MODES, TAB_MODES, THEMES, apply_theme, get_saved_theme, get_start_mode,
    get_tab_mode, save_start_mode, save_tab_mode, save_theme,
)
from .update import check_for_update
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
        self.show_pass_btn = QPushButton("\N{EYE}")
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

    def __init__(self, params: dict, on_data, on_disconnect):
        super().__init__()
        self.params = params
        self.on_data = on_data
        self.on_disconnect = on_disconnect

    def run(self):
        try:
            session = SSHSession(self.on_data, self.on_disconnect)
            session.connect(
                host=self.params["host"],
                port=int(self.params["port"]),
                username=self.params["username"],
                password=self.params.get("password", ""),
                key_filename=self.params.get("keyfile", ""),
                term=self.params.get("term", "xterm-256color"),
            )
            self.connected.emit(session)
        except Exception as exc:
            self.failed.emit(str(exc))


class SessionTab(QWidget):
    session_disconnected = Signal(object)
    status = Signal(str)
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

        self.terminal = TerminalWidget()
        self.sftp = SftpPanel()
        self.terminal.data_sent.connect(self.send_data)
        self.terminal.tab_pressed.connect(self._handle_tab)
        self.terminal.resized.connect(self.on_terminal_resized)
        self.sftp.status.connect(self.status)
        self.sftp.error.connect(self.error)
        self.data_received.connect(self._on_data_received)
        self.session_lost.connect(self._on_session_lost)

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

        self.terminal.setFocus()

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

        # Delay slightly so the remote shell has applied the cd first (nice for error cases
        # we still attempt; navigate() will show error only if path doesn't exist).
        self._pending_cd = resolved
        QTimer.singleShot(250, lambda p=resolved: self._apply_sftp_cd(p))

    def _apply_sftp_cd(self, path: str) -> None:
        if self.session is None or self.session.sftp is None:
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


class SettingsDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Paramètres")
        self.resize(360, 200)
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

        form = QFormLayout(self)
        form.addRow("Thème :", self.theme_combo)
        form.addRow("Affichage au démarrage :", self.start_combo)
        form.addRow("Complétion TAB :", self.tab_combo)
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


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("TermDock — SSH + SFTP")
        self.setWindowIcon(app_icon())
        self.resize(1280, 760)
        self._settings = {"host": "", "port": 22, "username": "", "password": "", "keyfile": ""}

        self.tabs = QTabWidget()
        self.tabs.setTabsClosable(True)
        self.tabs.tabCloseRequested.connect(self.close_tab)
        self.tabs.currentChanged.connect(self.on_tab_changed)
        self.setCentralWidget(self.tabs)

        tb = QToolBar("Connexion")
        self.addToolBar(tb)
        new_act = QAction("+ Nouvelle connexion", self)
        new_act.triggered.connect(self.new_connection)
        tb.addAction(new_act)
        close_act = QAction("Fermer l'onglet", self)
        close_act.triggered.connect(lambda: self.close_tab(self.tabs.currentIndex()))
        tb.addAction(close_act)
        tb.addSeparator()
        self.status_label = QLabel("Prêt")
        tb.addWidget(self.status_label)

        help_tb = QToolBar("Aide")
        self.addToolBar(help_tb)
        settings_act = QAction("⚙ Paramètres", self)
        settings_act.triggered.connect(self.open_settings)
        help_tb.addAction(settings_act)
        self.fullscreen_act = QAction("⛶ Plein écran", self)
        self.fullscreen_act.setShortcut(QKeySequence.FullScreen)
        self.fullscreen_act.setCheckable(True)
        self.fullscreen_act.triggered.connect(self.toggle_fullscreen)
        help_tb.addAction(self.fullscreen_act)
        update_act = QAction("Vérifier les mises à jour", self)
        update_act.triggered.connect(self.check_updates)
        help_tb.addAction(update_act)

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

        QTimer.singleShot(100, self.new_connection)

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
        tab.error.connect(self.show_error)
        tab.session_disconnected.connect(self.on_session_disconnected)
        idx = self._add_session_tab(tab, title)
        self.tabs.setCurrentIndex(idx)
        tab.start_connect(params)

    def _add_session_tab(self, tab: SessionTab, title: str) -> int:
        idx = self.tabs.addTab(tab, title)
        btn = QToolButton(self.tabs)
        btn.setText("✕")
        btn.setObjectName("tabCloseBtn")
        btn.setToolTip("Fermer cet onglet")
        btn.setFixedSize(20, 20)
        btn.setCursor(Qt.PointingHandCursor)
        btn.clicked.connect(lambda _checked=False, t=tab: self.close_tab(self.tabs.indexOf(t)))
        self.tabs.tabBar().setTabButton(idx, QTabBar.RightSide, btn)
        return idx

    def on_session_disconnected(self, tab: SessionTab):
        idx = self.tabs.indexOf(tab)
        if idx >= 0:
            self.tabs.setTabText(idx, tab.title + " (déconnecté)")

    def on_tab_changed(self, idx):
        w = self.tabs.widget(idx)
        if isinstance(w, SessionTab):
            w.terminal.setFocus()

    def close_tab(self, idx):
        if idx < 0 or idx >= self.tabs.count():
            return
        w = self.tabs.widget(idx)
        self.tabs.removeTab(idx)
        if isinstance(w, SessionTab):
            w.close_session()
            w.deleteLater()

    def show_status(self, text: str):
        self.status_label.setText(text)
        self.log.appendPlainText(text)
        self.statusBar().showMessage(text, 5000)

    def show_error(self, text: str):
        self.status_label.setText(text)
        self.log.appendPlainText("[ERREUR] " + text)
        self.log_dock.show()
        self.statusBar().showMessage(text, 8000)
        QMessageBox.critical(self, "Erreur SSH", text)

    def check_updates(self):
        try:
            info = check_for_update()
        except Exception as exc:
            box = QMessageBox(self)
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
            reply = QMessageBox.question(
                self,
                "Mise \u00e0 jour disponible",
                f"Une nouvelle version est disponible.\n\nVersion actuelle : {info.current}\nDerni\u00e8re version : {info.latest}\n\nOuvrir la page de t\u00e9l\u00e9chargement ?",
                QMessageBox.Yes | QMessageBox.No,
            )
            if reply == QMessageBox.Yes:
                webbrowser.open(info.url)
        else:
            latest = info.latest or info.current
            QMessageBox.information(
                self,
                "Mises \u00e0 jour",
                f"Vous utilisez la derni\u00e8re version.\n\nVersion actuelle : {info.current}\nDerni\u00e8re version : {latest}",
            )

    def apply_start_mode(self):
        mode = get_start_mode()
        if mode == "maximized":
            self.showMaximized()
        elif mode == "fullscreen":
            self.showFullScreen()
        else:
            self.showNormal()
        self.fullscreen_act.setChecked(self.isFullScreen())

    def toggle_fullscreen(self):
        if self.isFullScreen():
            if get_start_mode() == "maximized":
                self.showMaximized()
            else:
                self.showNormal()
        else:
            self.showFullScreen()
        self.fullscreen_act.setChecked(self.isFullScreen())

    def open_settings(self):
        previous_theme = get_saved_theme()
        previous_mode = get_start_mode()
        dlg = SettingsDialog(self)
        if dlg.exec() != QDialog.Accepted:
            return
        theme = dlg.selected_theme()
        mode = dlg.selected_start_mode()
        tab_mode = dlg.selected_tab_mode()
        save_theme(theme)
        save_start_mode(mode)
        save_tab_mode(tab_mode)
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
        program = sys.executable
        if getattr(sys, "frozen", False):
            args = sys.argv[1:]
        else:
            main_py = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "main.py"))
            args = [main_py] + sys.argv[1:]
        self.close()
        QProcess.startDetached(program, args)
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









