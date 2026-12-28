#!/bin/zsh
set -euo pipefail
cd "${0:A:h:h}"
python="${PYTHON:-.venv/bin/python}"
mkdir -p build
"$python" -m PyInstaller --noconfirm --windowed --name "CarryDeck" \
  --osx-bundle-identifier com.itschurry.carrydeck.desktop \
  --icon "$PWD/web/icon.png" --add-data "$PWD/web:web" \
  --add-data "$PWD/config.json:." --specpath build "$PWD/desktop.py"
codesign --verify --deep --strict "dist/CarryDeck.app"
ditto -c -k --keepParent "dist/CarryDeck.app" "dist/CarryDeck-macOS-$(uname -m).zip"
./packaging/dmg.sh
