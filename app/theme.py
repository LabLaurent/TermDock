from __future__ import annotations

from PySide6.QtCore import QSettings
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication

THEMES = {
    "dark": {
        "label": "Sombre",
        "terminal_bg": "#0d1117",
        "terminal_fg": "#c9d1d9",
        "ansi": {
            "black": "#1e1e1e", "red": "#cd3131", "green": "#0dbc79", "brown": "#e5e510",
            "blue": "#2472c8", "magenta": "#bc3fbc", "cyan": "#11a8cd", "white": "#e5e5e5",
            "brightblack": "#666666", "brightred": "#f14c4c", "brightgreen": "#23d18b",
            "brightbrown": "#f5f543", "brightblue": "#3b8eea", "brightmagenta": "#d670d6",
            "brightcyan": "#29b8db", "brightwhite": "#ffffff",
        },
        "palette": {
            QPalette.Window: "#1e2229",
            QPalette.WindowText: "#e6edf3",
            QPalette.Base: "#161b22",
            QPalette.AlternateBase: "#1e2229",
            QPalette.ToolTipBase: "#2b313b",
            QPalette.ToolTipText: "#e6edf3",
            QPalette.Text: "#e6edf3",
            QPalette.Button: "#2b313b",
            QPalette.ButtonText: "#e6edf3",
            QPalette.BrightText: "#ffffff",
            QPalette.Highlight: "#264f78",
            QPalette.HighlightedText: "#ffffff",
            QPalette.Disabled: {
                QPalette.Text: "#7d8590",
                QPalette.ButtonText: "#7d8590",
                QPalette.WindowText: "#7d8590",
            },
        },
        "stylesheet": """
            QWidget { color: #e6edf3; background-color: #1e2229; }
            QToolBar { background: #252b34; border: 0; padding: 3px 8px 3px 10px; spacing: 4px; }
            QToolBar::handle { width: 0px; height: 0px; border: 0; background: transparent; }
            QToolBar QToolButton { padding: 4px 8px; border-radius: 4px; }
            QToolBar QToolButton:hover { background: #36404d; }
            QLabel#topStatus { color: #a9b7c7; padding-left: 4px; }
            QTabWidget::pane { border: 1px solid #3a4452; border-top: 2px solid #4f8cc9; top: -1px; }
            QTabWidget::tab-bar { alignment: left; }
            QTabBar::tab { background: #2b3442; color: #a9b7c7; padding: 7px 16px; margin-right: 2px; border-top-left-radius: 6px; border-top-right-radius: 6px; border: 1px solid #3a4452; border-bottom: none; }
            QTabBar::tab:hover { background: #3a4d63; color: #eef6ff; }
            QTabBar::tab:selected { background: #356a9b; color: #ffffff; font-weight: bold; border: 1px solid #5a9ad6; border-bottom: none; }
            QTabBar::close-button { subcontrol-position: right center; margin-right: 3px; }
            QToolButton#tabCloseBtn { background: transparent; border: 0; border-radius: 4px; color: #9aa4b2; font-size: 11px; }
            QToolButton#tabCloseBtn[active="true"] { color: #ff6b6b; font-weight: bold; }
            QToolButton#tabCloseBtn:hover { background: #c94242; color: #ffffff; }
            QTabBar::tab:last { background: transparent; color: #8ec5ff; font-size: 16px; font-weight: bold; padding: 4px 12px 6px; border: 0; }
            QTabBar::tab:last:hover { background: #356a9b; color: #ffffff; }
            QWidget#welcomeTab, QFrame#welcomeCard { background: #1e2229; }
            QFrame#welcomeCard { border: 1px solid #3a4452; border-radius: 10px; }
            QLabel#welcomeTitle { color: #e6edf3; font-size: 18px; font-weight: bold; }
            QLabel#welcomeDesc { color: #a9b7c7; }
            QPushButton { background: #2b313b; border: 1px solid #3d4754; border-radius: 4px; padding: 4px 10px; }
            QPushButton:hover { background: #36404d; }
            QPushButton:pressed { background: #222830; }
            QLineEdit, QSpinBox, QComboBox, QPlainTextEdit, QTreeWidget { background: #161b22; border: 1px solid #3d4754; border-radius: 4px; padding: 3px; }
            QHeaderView::section { background: #252b34; color: #c9d1d9; border: 0; border-bottom: 1px solid #3d4754; padding: 5px; }
            QDockWidget::title { background: #252b34; }
            QStatusBar { background: #252b34; }
            QMenu { background: #252b34; border: 1px solid #3d4754; }
            QMenu::item { padding: 5px 20px; }
            QMenu::item:selected { background: #36404d; }
        """,
    },
    "light": {
        "label": "Clair",
        "terminal_bg": "#ffffff",
        "terminal_fg": "#1f2328",
        "ansi": {
            "black": "#24292f", "red": "#cf222e", "green": "#1a7f37", "brown": "#9a6700",
            "blue": "#0969da", "magenta": "#8250df", "cyan": "#1b7c83", "white": "#57606a",
            "brightblack": "#6e7781", "brightred": "#d1242f", "brightgreen": "#1a7f37",
            "brightbrown": "#9a6700", "brightblue": "#0969da", "brightmagenta": "#8250df",
            "brightcyan": "#1b7c83", "brightwhite": "#24292f",
        },
        "palette": {
            QPalette.Window: "#f3f4f6",
            QPalette.WindowText: "#1f2328",
            QPalette.Base: "#ffffff",
            QPalette.AlternateBase: "#f6f8fa",
            QPalette.ToolTipBase: "#ffffff",
            QPalette.ToolTipText: "#1f2328",
            QPalette.Text: "#1f2328",
            QPalette.Button: "#ffffff",
            QPalette.ButtonText: "#1f2328",
            QPalette.BrightText: "#ffffff",
            QPalette.Highlight: "#0969da",
            QPalette.HighlightedText: "#ffffff",
            QPalette.Disabled: {
                QPalette.Text: "#8c959f",
                QPalette.ButtonText: "#8c959f",
                QPalette.WindowText: "#8c959f",
            },
        },
        "stylesheet": """
            QWidget { color: #1f2328; background-color: #f3f4f6; }
            QToolBar { background: #eaecef; border: 0; padding: 3px 8px 3px 10px; spacing: 4px; }
            QToolBar::handle { width: 0px; height: 0px; border: 0; background: transparent; }
            QToolBar QToolButton { padding: 4px 8px; border-radius: 4px; }
            QToolBar QToolButton:hover { background: #d8dee4; }
            QLabel#topStatus { color: #57606a; padding-left: 4px; }
            QTabWidget::pane { border: 1px solid #c8d2de; border-top: 2px solid #2e8ecf; top: -1px; }
            QTabWidget::tab-bar { alignment: left; }
            QTabBar::tab { background: #e6ebf1; color: #586371; padding: 7px 16px; margin-right: 2px; border-top-left-radius: 6px; border-top-right-radius: 6px; border: 1px solid #d0d7de; border-bottom: none; }
            QTabBar::tab:hover { background: #dcefff; color: #0b4f7a; }
            QTabBar::tab:selected { background: #2e8ecf; color: #ffffff; font-weight: bold; border: 1px solid #2e8ecf; border-bottom: none; }
            QTabBar::close-button { subcontrol-position: right center; margin-right: 3px; }
            QToolButton#tabCloseBtn { background: transparent; border: 0; border-radius: 4px; color: #57606a; font-size: 11px; }
            QToolButton#tabCloseBtn[active="true"] { color: #cf222e; font-weight: bold; }
            QToolButton#tabCloseBtn:hover { background: #cf222e; color: #ffffff; }
            QTabBar::tab:last { background: transparent; color: #0969da; font-size: 16px; font-weight: bold; padding: 4px 12px 6px; border: 0; }
            QTabBar::tab:last:hover { background: #2e8ecf; color: #ffffff; }
            QWidget#welcomeTab, QFrame#welcomeCard { background: #f3f4f6; }
            QFrame#welcomeCard { border: 1px solid #d0d7de; border-radius: 10px; }
            QLabel#welcomeTitle { color: #1f2328; font-size: 18px; font-weight: bold; }
            QLabel#welcomeDesc { color: #586371; }
            QPushButton { background: #ffffff; border: 1px solid #d0d7de; border-radius: 4px; padding: 4px 10px; }
            QPushButton:hover { background: #f3f4f6; }
            QPushButton:pressed { background: #eaecef; }
            QLineEdit, QSpinBox, QComboBox, QPlainTextEdit, QTreeWidget { background: #ffffff; border: 1px solid #d0d7de; border-radius: 4px; padding: 3px; }
            QHeaderView::section { background: #eaecef; color: #1f2328; border: 0; border-bottom: 1px solid #d0d7de; padding: 5px; }
            QDockWidget::title { background: #eaecef; }
            QStatusBar { background: #eaecef; }
            QMenu { background: #ffffff; border: 1px solid #d0d7de; }
            QMenu::item { padding: 5px 20px; }
            QMenu::item:selected { background: #ddf4ff; }
        """,
    },
}


START_MODES = {
    "window": "Fenêtre",
    "maximized": "Maximisée",
}


def get_saved_theme() -> str:
    value = str(QSettings("TermDock", "TermDock").value("theme", "dark"))
    return value if value in THEMES else "dark"


def save_theme(name: str) -> None:
    if name in THEMES:
        QSettings("TermDock", "TermDock").setValue("theme", name)


TAB_MODES = {
    "server": "Serveur (bash/zsh)",
    "local": "Locale (depuis SFTP)",
}


def get_start_mode() -> str:
    value = str(QSettings("TermDock", "TermDock").value("start_mode", "window"))
    return value if value in START_MODES else "window"


def save_start_mode(mode: str) -> None:
    if mode in START_MODES:
        QSettings("TermDock", "TermDock").setValue("start_mode", mode)


def get_tab_mode() -> str:
    value = str(QSettings("TermDock", "TermDock").value("tab_mode", "server"))
    return value if value in TAB_MODES else "server"


def save_tab_mode(mode: str) -> None:
    if mode in TAB_MODES:
        QSettings("TermDock", "TermDock").setValue("tab_mode", mode)


def get_auto_update() -> bool:
    return bool(QSettings("TermDock", "TermDock").value("auto_update", True, type=bool))


def save_auto_update(enabled: bool) -> None:
    QSettings("TermDock", "TermDock").setValue("auto_update", bool(enabled))


def apply_theme(app: QApplication, name: str) -> None:
    theme = THEMES.get(name, THEMES["dark"])
    app.setStyle("Fusion")
    palette = QPalette()
    for key, value in theme["palette"].items():
        if isinstance(value, dict):
            for group, color in value.items():
                palette.setColor(group, QColor(color))
        else:
            palette.setColor(key, QColor(value))
    app.setPalette(palette)
    # Clear first to force Qt to invalidate cached styles on already-open widgets.
    app.setStyleSheet("")
    app.setStyleSheet(theme["stylesheet"])
