#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."

echo "================================"
echo "       Noodle Setup"
echo "================================"

if [ "$EUID" -eq 0 ]; then
    echo "Run setup as a normal user."
    exit 1
fi

echo "Checking system dependencies..."

packages=()

command -v python3 >/dev/null || packages+=(python3)
command -v git >/dev/null || packages+=(git)
command -v curl >/dev/null || packages+=(curl)
command -v bwrap >/dev/null || packages+=(bubblewrap)
command -v prlimit >/dev/null || packages+=(util-linux)

if [ "${#packages[@]}" -gt 0 ]; then
    sudo dnf install -y "${packages[@]}"
fi

if ! command -v ollama >/dev/null; then
    echo "Installing Ollama..."

    installer="$(mktemp)"
    trap 'rm -f "$installer"' EXIT

    curl -fsSL https://ollama.com/install.sh -o "$installer"
    sh "$installer"
fi

export OLLAMA_HOST=127.0.0.1:11434

echo "Checking Ollama service..."

if ! ollama list >/dev/null 2>&1; then
    sudo systemctl enable --now ollama
fi

for attempt in {1..15}; do
    if ollama list >/dev/null 2>&1; then
        break
    fi
    sleep 1
done

ollama list >/dev/null

echo "Checking required AI models..."

while read -r role model expected; do
    [ -n "$model" ] || continue

    installed="$(ollama list | awk -v m="$model" '$1 == m {print $2}')"

    if [ -z "$installed" ]; then
        echo "Downloading $model..."
        ollama pull "$model"
        installed="$(ollama list | awk -v m="$model" '$1 == m {print $2}')"
    fi

    if [ "$installed" != "$expected" ]; then
        echo "Model ID mismatch: $model"
        echo "Expected: $expected"
        echo "Installed: $installed"
        exit 1
    fi

    echo "$role: $model - Ready"

done < models/manifest.tsv

echo "Preparing local storage..."

mkdir -p data runtime logs cache backups sandbox memory_data

echo "================================"
echo "    Noodle setup complete"
echo "================================"

ollama list
