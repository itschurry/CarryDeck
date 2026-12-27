#!/bin/zsh
set -euo pipefail
cd "${0:A:h:h}"
python="${PYTHON:-.venv/bin/python}"
mkdir -p build
"$python" -m PyInstaller --noconfirm --windowed --name "iPad Deck" \
  --osx-bundle-identifier com.itschurry.ipad-deck.desktop \
  --icon "$PWD/web/icon.png" --add-data "$PWD/web:web" \
  --add-data "$PWD/config.json:." --specpath build "$PWD/desktop.py"
codesign --verify --deep --strict "dist/iPad Deck.app"
ditto -c -k --keepParent "dist/iPad Deck.app" "dist/iPad-Deck-macOS-$(uname -m).zip"
./packaging/dmg.sh
