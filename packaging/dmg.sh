#!/bin/zsh
set -euo pipefail
cd "${0:A:h:h}"
stage="$(mktemp -d "$PWD/build/dmg.XXXXXXXX")"
trap 'rm -rf "$stage"' EXIT
ditto "dist/CarryDeck.app" "$stage/CarryDeck.app"
codesign --verify --deep --strict "$stage/CarryDeck.app"
ln -s /Applications "$stage/Applications"
dmg="dist/CarryDeck-macOS-$(uname -m).dmg"
hdiutil create -quiet -ov -volname "CarryDeck" -srcfolder "$stage" -fs HFS+ -format UDZO "$dmg"
hdiutil verify -quiet "$dmg"
