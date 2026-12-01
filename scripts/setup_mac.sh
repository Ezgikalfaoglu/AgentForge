#!/usr/bin/env bash
# One-time setup on macOS / Linux. Run from the repo root: bash scripts/setup_mac.sh
set -e
python3 -m venv .venv
source .venv/bin/activate
pip install -r backend/requirements.txt
[ -f backend/.env ] || cp .env.example backend/.env
(cd frontend && npm install)
pytest -q
echo "Done. Start backend: source .venv/bin/activate && uvicorn backend.main:app --reload --port 8000"
echo "Start frontend: cd frontend && npm run dev"
