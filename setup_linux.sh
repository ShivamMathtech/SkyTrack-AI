#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip wheel setuptools
if ! python -m pip install -r requirements.txt; then
  echo "Full YOLO install failed; installing fallback mode."
  python -m pip install -r requirements-fallback.txt
fi
echo "Setup complete. Run ./run_linux.sh"
