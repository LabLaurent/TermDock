# Build portable Windows exe (PyInstaller)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $root

$py = Join-Path $root ".venv\Scripts\python.exe"
if (-not (Test-Path $py)) { $py = "py" }

& $py -m pip install --upgrade pyinstaller | Write-Host

if (Test-Path "build") { Remove-Item -Recurse -Force "build" }
if (Test-Path "dist") { Remove-Item -Recurse -Force "dist" }

& $py -m PyInstaller --noconfirm --clean --noconsole --onedir --name "TermDock" --icon "assets\termdock.ico" --add-data "assets\termdock.ico;assets" --collect-all pyte main.py

$version = & $py -c "from app.version import __version__; print(__version__)"
$version = $version.Trim()
$zip = Join-Path $root ("dist\\TermDock-portable-win64-v$version.zip")
if (Test-Path $zip) { Remove-Item -Force $zip }
Compress-Archive -Path (Join-Path $root "dist\\TermDock\\*") -DestinationPath $zip -Force
Write-Host "Built: $zip"

