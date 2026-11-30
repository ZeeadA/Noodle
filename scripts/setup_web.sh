#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p runtime
python3 -m venv runtime/web-venv
runtime/web-venv/bin/python -m pip install -r tools/built_in/web-requirements.txt
runtime/web-venv/bin/python -c 'from ddgs import DDGS; print("Web search dependency ready.")'
