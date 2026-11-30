#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p runtime
# Prevent duplicate desktop instances. Close the terminal chatbot before launching.
exec flock -n runtime/desktop.lock /usr/bin/python3 -m interface.desktop
