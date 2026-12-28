from __future__ import annotations

import datetime
import os
import stat as stat_mod
from pathlib import PurePosixPath

import paramiko
from PySide6.QtCore import QFileInfo, Qt, Signal
from PySide6.QtGui import QAction
from PySide6.QtWidgets import (
    QAbstractItemView, QFileDialog, QFileIconProvider, QFrame, QHBoxLayout, QHeaderView,
    QInputDialog, QLabel, QLineEdit, QMessageBox, QTreeWidget, QTreeWidgetItem,
    QVBoxLayout, QWidget,
)

from .ui_icons import icon_button, ui_icon


class SftpPanel(QWidget):
    status = Signal(str)
    error = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.sftp: paramiko.SFTPClient | None = None
        self.path = "."
        self._history: list[str] = []
        self._icons = QFileIconProvider()

        self.path_edit = QLineEdit(".")
        self.path_edit.returnPressed.connect(lambda: self.navigate(self.path_edit.text()))
        self.up_btn = icon_button("parent", "Dossier parent", self.go_parent, self)
        self.refresh_btn = icon_button("refresh", "Actualiser", self.refresh, self)

        top = QHBoxLayout()
        top.setSpacing(4)
        top.addWidget(QLabel("Chemin :"))
        top.addWidget(self.path_edit, 1)
        top.addWidget(self.up_btn)
        top.addWidget(self.refresh_btn)

        self.tree = QTreeWidget()
        self.tree.setColumnCount(4)
        self.tree.setHeaderLabels(["Nom", "Taille", "Type", "Modifié"])
        self.tree.header().setStretchLastSection(False)
        self.tree.header().setSectionResizeMode(0, QHeaderView.Stretch)
        self.tree.header().resizeSection(1, 80)   # Taille
        self.tree.header().resizeSection(2, 90)   # Type
        self.tree.header().resizeSection(3, 120)  # Modifié
        self.tree.setRootIsDecorated(False)
        self.tree.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.tree.setSortingEnabled(True)
        self.tree.sortByColumn(0, Qt.AscendingOrder)
        self.tree.doubleClicked.connect(self.on_double_click)
        self.tree.setContextMenuPolicy(Qt.ActionsContextMenu)

        self.download_action = QAction(ui_icon("download"), "Télécharger", self)
        self.download_action.triggered.connect(self.download_selected)
        self.upload_action = QAction(ui_icon("upload"), "Envoyer un fichier…", self)
        self.upload_action.triggered.connect(self.upload_file)
        self.upload_dir_action = QAction(ui_icon("folder_plus"), "Envoyer un dossier…", self)
        self.upload_dir_action.triggered.connect(self.upload_directory)
        self.rename_action = QAction(ui_icon("rename"), "Renommer…", self)
        self.rename_action.triggered.connect(self.rename_selected)
        self.delete_action = QAction(ui_icon("delete"), "Supprimer", self)
        self.delete_action.triggered.connect(self.delete_selected)
        self.newdir_action = QAction(ui_icon("folder_plus"), "Nouveau dossier…", self)
        self.newdir_action.triggered.connect(self.new_directory)
        self.newfile_action = QAction(ui_icon("file_plus"), "Nouveau fichier…", self)
        self.newfile_action.triggered.connect(self.new_file)

        for a in (
            self.download_action, self.upload_action, self.upload_dir_action,
            self.newfile_action, self.newdir_action, self.rename_action, self.delete_action,
        ):
            self.tree.addAction(a)

        bottom = QHBoxLayout()
        bottom.setSpacing(4)
        self.action_buttons = {}
        for name, icon_name, tooltip, slot in (
            ("download", "download", "Télécharger la sélection", self.download_selected),
            ("upload", "upload", "Envoyer un fichier…", self.upload_file),
            ("new_file", "file_plus", "Nouveau fichier…", self.new_file),
            ("new_dir", "folder_plus", "Nouveau dossier…", self.new_directory),
            ("rename", "rename", "Renommer la sélection…", self.rename_selected),
            ("delete", "delete", "Supprimer la sélection", self.delete_selected),
        ):
            self.action_buttons[name] = icon_button(icon_name, tooltip, slot, self)
            bottom.addWidget(self.action_buttons[name])
            if name in ("upload", "new_dir"):
                sep = QFrame()
                sep.setFrameShape(QFrame.VLine)
                sep.setStyleSheet("color: #666;")
                bottom.addWidget(sep)
        bottom.addStretch()

        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.addLayout(top)
        layout.addWidget(self.tree, 1)
        layout.addLayout(bottom)

    def refresh_icons(self) -> None:
        """Re-tint menu action icons after a theme change."""
        for action, name in (
            (self.download_action, "download"),
            (self.upload_action, "upload"),
            (self.upload_dir_action, "folder_plus"),
            (self.newfile_action, "file_plus"),
            (self.newdir_action, "folder_plus"),
            (self.rename_action, "rename"),
            (self.delete_action, "delete"),
        ):
            action.setIcon(ui_icon(name))

    def set_sftp(self, sftp: paramiko.SFTPClient | None) -> None:
        self.sftp = sftp
        if sftp is None:
            self.tree.clear()
            self.path_edit.setEnabled(False)
        else:
            self.path_edit.setEnabled(True)
            self.path = sftp.normalize(".")
            self.path_edit.setText(self.path)
            self.refresh()

    def navigate(self, path: str, quiet: bool = False) -> None:
        if self.sftp is None:
            return
        try:
            new_path = self.sftp.normalize(path)
            self.sftp.listdir_attr(new_path)
        except Exception as exc:
            message = f"Impossible d'ouvrir « {path} » : {exc}"
            if not quiet:
                self.error.emit(message)
            else:
                self.status.emit("SFTP (synchro cd) : " + message)
            return
        if new_path != self.path:
            self._history.append(self.path)
        self.path = new_path
        self.path_edit.setText(self.path)
        self.refresh()

    def go_parent(self) -> None:
        self.navigate(str(PurePosixPath(self.path).parent))

    def back(self) -> None:
        if self._history and self.sftp is not None:
            self.navigate(self._history.pop())

    def refresh(self) -> None:
        self.tree.clear()
        if self.sftp is None:
            return
        try:
            entries = self.sftp.listdir_attr(self.path)
        except Exception as exc:
            self.error.emit(f"Lecture de {self.path}: {exc}")
            return
        for attr in entries:
            name = attr.filename
            mode = attr.st_mode
            is_dir = mode is not None and stat_mod.S_ISDIR(mode)
            is_link = mode is not None and stat_mod.S_ISLNK(mode)
            if is_dir:
                kind = "Dossier"
                size = ""
            elif is_link:
                kind = "Lien"
                size = self._human_size(attr.st_size or 0)
            else:
                kind = self._file_kind(name)
                size = self._human_size(attr.st_size or 0)
            date = ""
            if attr.st_mtime:
                date = datetime.datetime.fromtimestamp(attr.st_mtime).strftime("%Y-%m-%d %H:%M")
            item = QTreeWidgetItem([name, size, kind, date])
            item.setData(0, Qt.UserRole, name)
            item.setIcon(0, self._icon_for(name, is_dir))
            self.tree.addTopLevelItem(item)
        self.tree.sortItems(0, Qt.AscendingOrder)
        self.status.emit(f"Dossier : {self.path}")

    @staticmethod
    def _human_size(n: int) -> str:
        for unit in ("o", "Ko", "Mo", "Go", "To"):
            if n < 1024:
                return f"{n:.0f} {unit}" if unit == "o" else f"{n:.1f} {unit}"
            n /= 1024
        return f"{n:.1f} Po"

    @staticmethod
    def _file_kind(name: str) -> str:
        ext = PurePosixPath(name).suffix.lower().lstrip(".")
        if not ext:
            return "Fichier"
        kinds = {
            "py": "Python", "pyw": "Python", "js": "JavaScript", "ts": "TypeScript",
            "json": "JSON", "yml": "YAML", "yaml": "YAML", "xml": "XML", "html": "HTML",
            "htm": "HTML", "css": "CSS", "md": "Markdown", "txt": "Texte", "log": "Log",
            "conf": "Config", "cfg": "Config", "ini": "Config", "toml": "TOML",
            "sh": "Script shell", "bash": "Script shell", "ps1": "PowerShell", "bat": "Batch",
            "sql": "SQL", "csv": "CSV",
            "png": "Image", "jpg": "Image", "jpeg": "Image", "gif": "Image", "svg": "Image",
            "webp": "Image", "ico": "Image", "bmp": "Image",
            "pdf": "PDF", "zip": "Archive", "tar": "Archive", "gz": "Archive",
            "7z": "Archive", "rar": "Archive", "xz": "Archive",
            "mp3": "Audio", "wav": "Audio", "ogg": "Audio", "flac": "Audio",
            "mp4": "Vidéo", "mkv": "Vidéo", "avi": "Vidéo", "mov": "Vidéo",
            "exe": "Exécutable", "dll": "Bibliothèque", "so": "Bibliothèque",
            "pem": "Certificat", "crt": "Certificat", "key": "Clé", "pub": "Clé publique",
            "service": "Service", "env": "Config",
        }
        return kinds.get(ext, f"Fichier {ext.upper()}")

    def _icon_for(self, name: str, is_dir: bool):
        if is_dir:
            return self._icons.icon(QFileIconProvider.Folder)
        return self._icons.icon(QFileInfo(name))

    def on_double_click(self, index) -> None:
        item = self.tree.itemFromIndex(index)
        if item is None:
            return
        name = item.data(0, Qt.UserRole)
        if item.text(2) == "Dossier":
            self.navigate(str(PurePosixPath(self.path) / name))
        else:
            self._download(name)

    def selected_names(self) -> list[str]:
        return [i.data(0, Qt.UserRole) for i in self.tree.selectedItems()]

    def download_selected(self) -> None:
        if self.sftp is None:
            return
        names = self.selected_names()
        if not names:
            self.error.emit("Sélectionnez au moins un élément.")
            return
        local_dir = QFileDialog.getExistingDirectory(self, "Dossier de destination")
        if not local_dir:
            return
        for name in names:
            self._download(name, os.path.join(local_dir, name))

    def _download(self, name: str, local_path: str | None = None) -> None:
        if self.sftp is None:
            return
        remote = str(PurePosixPath(self.path) / name)
        if local_path is None:
            local_path, _ = QFileDialog.getSaveFileName(self, "Enregistrer sous", name)
            if not local_path:
                return
        try:
            self.sftp.get(remote, local_path)
            self.status.emit(f"Téléchargé : {name}")
        except Exception as exc:
            self.error.emit(f"Échec du téléchargement de {name} : {exc}")

    def upload_file(self) -> None:
        if self.sftp is None:
            return
        path, _ = QFileDialog.getOpenFileName(self, "Fichier à envoyer")
        if not path:
            return
        self._upload_path(path)

    def upload_directory(self) -> None:
        if self.sftp is None:
            return
        path = QFileDialog.getExistingDirectory(self, "Dossier à envoyer")
        if not path:
            return
        self._upload_path(path)

    def _upload_path(self, local_path: str) -> None:
        assert self.sftp is not None
        name = os.path.basename(local_path.rstrip("\\/"))
        remote = str(PurePosixPath(self.path) / name)
        try:
            if os.path.isdir(local_path):
                self._mkdirs(remote)
                for root, dirs, files in os.walk(local_path):
                    rel = os.path.relpath(root, local_path)
                    target = remote if rel == "." else str(PurePosixPath(remote) / rel.replace("\\", "/"))
                    self._mkdirs(target)
                    for f in files:
                        self.sftp.put(os.path.join(root, f), str(PurePosixPath(target) / f))
            else:
                self.sftp.put(local_path, remote)
            self.status.emit(f"Envoyé : {name}")
            self.refresh()
        except Exception as exc:
            self.error.emit(f"Échec de l'envoi : {exc}")

    def _mkdirs(self, path: str) -> None:
        assert self.sftp is not None
        try:
            self.sftp.stat(path)
            return
        except IOError:
            pass
        parent = str(PurePosixPath(path).parent)
        if parent not in ("/", ".", "") and parent != path:
            self._mkdirs(parent)
        try:
            self.sftp.mkdir(path)
        except IOError:
            pass

    def new_file(self) -> None:
        if self.sftp is None:
            return
        name, ok = QInputDialog.getText(self, "Nouveau fichier", "Nom du fichier :")
        if not ok or not name:
            return
        remote = str(PurePosixPath(self.path) / name)
        try:
            with self.sftp.open(remote, "wx"):
                pass
            self.refresh()
            self.status.emit(f"Fichier créé : {name}")
        except Exception as exc:
            self.error.emit(f"Échec de la création : {exc}")

    def new_directory(self) -> None:
        if self.sftp is None:
            return
        name, ok = QInputDialog.getText(self, "Nouveau dossier", "Nom du dossier :")
        if ok and name:
            try:
                self.sftp.mkdir(str(PurePosixPath(self.path) / name))
                self.refresh()
                self.status.emit(f"Dossier créé : {name}")
            except Exception as exc:
                self.error.emit(f"Échec de la création : {exc}")

    def rename_selected(self) -> None:
        if self.sftp is None:
            return
        names = self.selected_names()
        if len(names) != 1:
            self.error.emit("Sélectionnez un seul élément à renommer.")
            return
        old = names[0]
        new, ok = QInputDialog.getText(self, "Renommer", "Nouveau nom :", text=old)
        if not ok or not new or new == old:
            return
        try:
            self.sftp.rename(
                str(PurePosixPath(self.path) / old),
                str(PurePosixPath(self.path) / new),
            )
            self.refresh()
            self.status.emit(f"Renommé : {old} → {new}")
        except Exception as exc:
            self.error.emit(f"Échec du renommage : {exc}")

    def delete_selected(self) -> None:
        if self.sftp is None:
            return
        names = self.selected_names()
        if not names:
            self.error.emit("Sélectionnez au moins un élément.")
            return
        reply = QMessageBox.question(
            self, "Supprimer",
            f"Supprimer {len(names)} élément(s) sur le serveur ?",
            QMessageBox.Yes | QMessageBox.No,
        )
        if reply != QMessageBox.Yes:
            return
        for name in names:
            remote = str(PurePosixPath(self.path) / name)
            try:
                attr = self.sftp.stat(remote)
                if stat_mod.S_ISDIR(attr.st_mode):
                    self._rmtree(remote)
                else:
                    self.sftp.remove(remote)
                self.status.emit(f"Supprimé : {name}")
            except Exception as exc:
                self.error.emit(f"Échec de la suppression de {name} : {exc}")
        self.refresh()

    def _rmtree(self, path: str) -> None:
        assert self.sftp is not None
        for attr in self.sftp.listdir_attr(path):
            child = str(PurePosixPath(path) / attr.filename)
            if stat_mod.S_ISDIR(attr.st_mode):
                self._rmtree(child)
            else:
                self.sftp.remove(child)
        self.sftp.rmdir(path)
