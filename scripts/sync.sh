#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."

if [ "$(git branch --show-current)" != "main" ]; then
    echo "Sync requires the main branch."
    exit 1
fi

echo "Checking Noodle changes..."
git status --short
git add -A
git diff --cached --check

if find tests -name "test*.py" -print -quit 2>/dev/null | grep -q .; then
    echo "Running tests..."
    python3 -m unittest discover -s tests
fi

if ! git diff --cached --quiet; then
    git diff --cached --stat
    git commit -m "${1:-Update Noodle}"
fi

echo "Synchronizing with GitHub..."
git push origin main

echo "Noodle synchronized successfully."
