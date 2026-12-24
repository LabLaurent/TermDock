from __future__ import annotations

import json
import os
import sys
import tempfile
import urllib.error
import urllib.request
from dataclasses import dataclass
from urllib.parse import urlparse

from .launcher import launch_detached
from .version import __version__, GITHUB_REPO


@dataclass
class UpdateInfo:
    current: str
    latest: str
    url: str
    has_update: bool
    asset_url: str = ""
    asset_name: str = ""
    asset_size: int = 0


class UpdateCancelled(Exception):
    """Raised when the user cancels an update download."""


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


def _pick_windows_asset(assets: list) -> dict | None:
    zips = [a for a in assets if str(a.get("name", "")).lower().endswith(".zip")]
    win = [a for a in zips if "win" in str(a.get("name", "")).lower()]
    candidates = win or zips
    return candidates[0] if candidates else None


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
    asset = _pick_windows_asset(list(data.get("assets") or []))
    has_update = bool(latest) and _parse_version(latest) > _parse_version(__version__)
    return UpdateInfo(
        current=__version__,
        latest=latest.lstrip("v"),
        url=html_url,
        has_update=has_update,
        asset_url=str(asset.get("browser_download_url") or "") if asset else "",
        asset_name=str(asset.get("name") or "") if asset else "",
        asset_size=int(asset.get("size") or 0) if asset else 0,
    )


def download_update(
    info: UpdateInfo,
    on_progress=None,
    dest_dir: str | None = None,
    timeout: float = 60.0,
) -> str:
    """Download the portable ZIP into a temporary directory; return its path."""
    if not info.asset_url:
        raise RuntimeError("Aucun ZIP portable n'est disponible pour cette release.")
    base = dest_dir or os.path.join(tempfile.gettempdir(), "TermDock-updates")
    os.makedirs(base, exist_ok=True)
    name = os.path.basename(urlparse(info.asset_url).path) or f"TermDock-v{info.latest}.zip"
    dest = os.path.join(base, name)
    req = urllib.request.Request(
        info.asset_url,
        headers={"User-Agent": f"TermDock/{__version__}"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp, open(dest, "wb") as out:
        total = int(resp.headers.get("Content-Length") or info.asset_size or 0)
        done = 0
        while True:
            chunk = resp.read(65536)
            if not chunk:
                break
            out.write(chunk)
            done += len(chunk)
            if on_progress is not None and on_progress(done, total) is False:
                raise UpdateCancelled()
    return dest


def _ps_quote(value: str) -> str:
    return "'" + value.replace("'", "''") + "'"


def _make_updater_script(zip_path: str, app_dir: str, log_path: str, pid: int) -> str:
    return f"""$ErrorActionPreference = 'Stop'
$targetDir = {_ps_quote(app_dir)}
$zipPath = {_ps_quote(zip_path)}
$exePath = Join-Path $targetDir 'TermDock.exe'
$logPath = {_ps_quote(log_path)}
$waitPid = {int(pid)}
try {{
    for ($i = 0; $i -lt 60; $i++) {{
        if (-not (Get-Process -Id $waitPid -ErrorAction SilentlyContinue)) {{ break }}
        Start-Sleep -Milliseconds 500
    }}
    Start-Sleep -Milliseconds 800
    # Keep the portable folder name in sync with the installed version
    # (e.g. TermDock-portable-win64-v1.1.2 -> -v1.1.5) when it follows the
    # "-vX.Y.Z" convention. Fall back to updating in place if renaming fails.
    $newName = [System.IO.Path]::GetFileNameWithoutExtension($zipPath)
    $oldName = Split-Path $targetDir -Leaf
    if ($newName -match '-v\\d+\\.\\d+\\.\\d+$' -and $oldName -match '-v\\d+\\.\\d+\\.\\d+$' -and $newName -ne $oldName) {{
        $newDir = Join-Path (Split-Path $targetDir -Parent) $newName
        if (-not (Test-Path -LiteralPath $newDir)) {{
            try {{
                Move-Item -LiteralPath $targetDir -Destination $newDir
                $targetDir = $newDir
                $exePath = Join-Path $targetDir 'TermDock.exe'
            }} catch {{}}
        }}
    }}
    Expand-Archive -LiteralPath $zipPath -DestinationPath $targetDir -Force
}} catch {{
    try {{ Add-Content -LiteralPath $logPath -Value ("[{{0}}] {{1}}" -f (Get-Date), $_.ToString()) }} catch {{}}
}} finally {{
    try {{ Start-Process -FilePath $exePath -WorkingDirectory $targetDir }} catch {{}}
    try {{ Remove-Item -LiteralPath $zipPath -Force -ErrorAction SilentlyContinue }} catch {{}}
    try {{ Remove-Item -LiteralPath $PSCommandPath -Force -ErrorAction SilentlyContinue }} catch {{}}
}}
"""


def install_update(zip_path: str, app_dir: str | None = None, pid: int | None = None) -> str:
    """Schedule ZIP extraction over the portable app dir after TermDock exits.

    Returns the path of the updater script (useful for diagnostics/tests).
    """
    if sys.platform != "win32":
        raise RuntimeError("La mise à jour automatique n'est disponible que sur Windows.")
    if not getattr(sys, "frozen", False):
        raise RuntimeError("La mise à jour automatique s'applique à l'exécutable portable uniquement.")
    target = os.path.abspath(app_dir or os.path.dirname(sys.executable))
    if not os.path.isfile(os.path.join(target, "TermDock.exe")):
        raise RuntimeError(f"Exécutable portable introuvable dans : {target}")
    base = os.path.join(tempfile.gettempdir(), "TermDock-updates")
    os.makedirs(base, exist_ok=True)
    script_path = os.path.join(base, "termdock-update.ps1")
    log_path = os.path.join(base, "update.log")
    with open(script_path, "w", encoding="utf-8") as out:
        out.write(_make_updater_script(zip_path, target, log_path, pid or os.getpid()))
    launch_detached(
        "powershell.exe",
        [
            "-NoProfile",
            "-NonInteractive",
            "-ExecutionPolicy",
            "Bypass",
            "-WindowStyle",
            "Hidden",
            "-File",
            script_path,
        ],
        cwd=base,
    )
    return script_path
