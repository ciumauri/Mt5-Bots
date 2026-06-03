#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

export WINEPREFIX="${WINEPREFIX:-$HOME/.wine}"
export WINEDEBUG=-all

SCRIPT="${1:-super_bot/live.py}"
wine64 "C:\\Python310\\python.exe" "$(winepath -w "$(pwd)/${SCRIPT}")"
