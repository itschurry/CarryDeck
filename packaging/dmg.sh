#!/bin/zsh
set -euo pipefail
cd "${0:A:h:h}"
stage="$(mktemp -d "$PWD/build/dmg.XXXXXXXX")"
trap 'rm -rf "$stage"' EXIT
ditto "dist/iPad Deck.app" "$stage/iPad Deck.app"
codesign --verify --deep --strict "$stage/iPad Deck.app"
ln -s /Applications "$stage/Applications"
dmg="dist/iPad-Deck-macOS-$(uname -m).dmg"
hdiutil create -quiet -ov -volname "iPad Deck" -srcfolder "$stage" -fs HFS+ -format UDZO "$dmg"
hdiutil verify -quiet "$dmg"
