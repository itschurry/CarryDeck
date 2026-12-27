#!/bin/zsh
# 빌드가 성공해야만 이전 로그인 서비스를 해제합니다. 개인 설정과 토큰은 유지합니다.
set -euo pipefail
cd "${0:A:h}"
app="/Applications/iPad Deck.app"
[[ -w /Applications ]] || app="$HOME/Applications/iPad Deck.app"
mkdir -p "${app:h}"
if [[ -e "$app" ]]; then
  [[ "$(plutil -extract CFBundleIdentifier raw -o - "$app/Contents/Info.plist")" == "com.itschurry.ipad-deck.desktop" ]] || {
    echo "같은 이름의 다른 앱이 있습니다: $app" >&2
    exit 1
  }
  if pgrep -f "^$app/Contents/MacOS/iPad Deck" >/dev/null; then
    echo "iPad Deck 창이나 메뉴 막대에서 ‘종료’를 먼저 눌러 주세요." >&2
    exit 1
  fi
fi

[[ -x .venv/bin/python ]] || python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt 'pyinstaller>=6.14,<7' pillow
./packaging/mac.sh
stage="$(mktemp -d "${app:h}/.deck.XXXXXXXX")"
ditto "dist/iPad Deck.app" "$stage/iPad Deck.app"
codesign --verify --deep --strict "$stage/iPad Deck.app"
if [[ -e "$app" ]]; then mv "$app" "$stage/previous.app"; fi
mv "$stage/iPad Deck.app" "$app"
if [[ -e "$stage/previous.app" ]]; then mv "$stage/previous.app" "$HOME/.Trash/iPad Deck-$(date +%s).app"; fi
rmdir "$stage"

label=com.itschurry.ipad-deck
plist="$HOME/Library/LaunchAgents/$label.plist"
state="$HOME/Library/Application Support/ipad-deck"
mkdir -p -m 700 "$state"
if [[ -f "$plist" ]]; then
  mv "$plist" "$state/$label.plist.$(date +%s).bak"
fi
if launchctl print "gui/$UID/$label" >/dev/null 2>&1; then
  launchctl bootout "gui/$UID/$label"
fi
echo "설치 완료: $app"
