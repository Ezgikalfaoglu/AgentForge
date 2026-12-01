# One-time setup on Windows. Run in PowerShell from the repo folder:
#   powershell -ExecutionPolicy Bypass -File scripts\setup_windows.ps1
$ErrorActionPreference = "Stop"
Set-Location (Split-Path $PSScriptRoot -Parent)

$py = Get-Command py -ErrorAction SilentlyContinue
if ($py) { $python = "py"; $pyArgs = @("-3") } else { $python = "python"; $pyArgs = @() }
try { & $python @pyArgs -c "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)" }
catch { Write-Host "Python is missing. Install Python 3.11+ from https://www.python.org/downloads/ and tick Add python.exe to PATH."; exit 1 }
if ($LASTEXITCODE -ne 0) { Write-Host "Python 3.10 or newer is needed."; exit 1 }

& $python @pyArgs -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
if (-not (Test-Path .env)) { Copy-Item .env.example .env }

Write-Host ""
Write-Host "Setup done. Next steps:"
Write-Host "  .\.venv\Scripts\Activate.ps1"
Write-Host "  python -m pytest          # our tests should pass"
Write-Host "  streamlit run app.py      # opens the app in the browser"
