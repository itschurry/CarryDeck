#!/bin/zsh
set -euo pipefail
cd "${0:A:h:h}"
python="${PYTHON:-.venv/bin/python}"
mkdir -p build/mac
"$python" app_version.py > build/mac/VERSION
"$python" -m PyInstaller --noconfirm packaging/CarryDeck.spec
codesign --verify --deep --strict "dist/CarryDeck.app"
ditto -c -k --keepParent "dist/CarryDeck.app" "dist/CarryDeck-macOS-$(uname -m).zip"
./packaging/dmg.sh
