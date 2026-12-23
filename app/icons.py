from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtGui import QIcon


def app_icon() -> QIcon:
    """Return the TermDock icon, both from sources and from the portable bundle."""
    root = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
    return QIcon(str(root / "assets" / "termdock.ico"))
