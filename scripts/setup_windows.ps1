# One-time setup on Windows. Run from the repo root in PowerShell: .\scripts\setup_windows.ps1
$ErrorActionPreference = "Stop"
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r backend\requirements.txt
if (-not (Test-Path backend\.env)) { Copy-Item .env.example backend\.env }
Push-Location frontend; npm install; Pop-Location
pytest -q
Write-Host "Done. Start backend: .venv\Scripts\Activate.ps1; uvicorn backend.main:app --reload --port 8000"
Write-Host "Start frontend: cd frontend; npm run dev"
