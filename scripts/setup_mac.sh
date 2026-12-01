#!/usr/bin/env bash
# One-time setup on macOS. Run from anywhere:  bash scripts/setup_mac.sh
set -euo pipefail
cd "$(dirname "$0")/.."

if ! command -v python3 >/dev/null 2>&1; then
  echo "Python 3 is missing. Install it from https://www.python.org/downloads/ (3.11 or newer) and run this again."
  exit 1
fi
python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)' || {
  echo "Python 3.10 or newer is needed. You have: $(python3 --version)"; exit 1; }

python3 -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -r requirements.txt
[ -f .env ] || cp .env.example .env

echo ""
echo "Setup done. Next steps:"
echo "  source .venv/bin/activate"
echo "  python -m pytest          # our tests should pass"
echo "  streamlit run app.py      # opens the app in the browser"
