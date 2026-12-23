from __future__ import annotations

import json
import urllib.request
import urllib.error
from dataclasses import dataclass

from .version import __version__, GITHUB_REPO


@dataclass
class UpdateInfo:
    current: str
    latest: str
    url: str
    has_update: bool


def _parse_version(v: str) -> tuple:
    v = v.strip().lstrip("v")
    parts = []
    for p in v.replace("-", ".").split("."):
        try:
            parts.append(int(p))
        except ValueError:
            # keep non-numeric as low-priority string marker
            parts.append(p)
    return tuple(parts)


def check_for_update(repo: str = GITHUB_REPO, timeout: float = 6.0) -> UpdateInfo:
    url = f"https://api.github.com/repos/{repo}/releases/latest"
    req = urllib.request.Request(
        url,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": f"TermDock/{__version__}",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        # GitHub returns 404 for private repos without auth, or when no release exists.
        if exc.code == 404:
            raise RuntimeError(
                "Release introuvable (HTTP 404). "
                "Si le dépôt est privé, la vérification automatique ne peut pas y accéder sans authentification. "
                "Ouvrez la page des releases pour vérifier manuellement."
            ) from exc
        raise
    latest = str(data.get("tag_name") or data.get("name") or "").strip()
    html_url = str(data.get("html_url") or f"https://github.com/{repo}/releases")
    has_update = bool(latest) and _parse_version(latest) > _parse_version(__version__)
    return UpdateInfo(current=__version__, latest=latest.lstrip("v"), url=html_url, has_update=has_update)
