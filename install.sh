#!/bin/zsh
# 빌드가 성공해야만 이전 로그인 서비스를 해제합니다. 개인 설정과 토큰은 유지합니다.
set -euo pipefail
cd "${0:A:h}"
app="/Applications/CarryDeck.app"
[[ -w /Applications ]] || app="$HOME/Applications/CarryDeck.app"
mkdir -p "${app:h}"
legacy="${app:h}/iPad Deck.app"
if [[ -d "$legacy" ]] && pgrep -f "^$legacy/Contents/MacOS/iPad Deck" >/dev/null; then
  echo "이전 버전의 창이나 메뉴 막대에서 ‘종료’를 먼저 눌러 주세요." >&2
  exit 1
fi
if [[ -e "$app" ]]; then
  [[ "$(plutil -extract CFBundleIdentifier raw -o - "$app/Contents/Info.plist")" == "com.itschurry.carrydeck.desktop" ]] || {
    echo "같은 이름의 다른 앱이 있습니다: $app" >&2
    exit 1
  }
  if pgrep -f "^$app/Contents/MacOS/CarryDeck" >/dev/null; then
    echo "CarryDeck 창이나 메뉴 막대에서 ‘종료’를 먼저 눌러 주세요." >&2
    exit 1
  fi
fi

[[ -x .venv/bin/python ]] || python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt 'pyinstaller>=6.14,<7' pillow
./packaging/mac.sh
stage="$(mktemp -d "${app:h}/.carrydeck.XXXXXXXX")"
ditto "dist/CarryDeck.app" "$stage/CarryDeck.app"
codesign --verify --deep --strict "$stage/CarryDeck.app"
if [[ -e "$app" ]]; then mv "$app" "$stage/previous.app"; fi
mv "$stage/CarryDeck.app" "$app"
if [[ -e "$stage/previous.app" ]]; then mv "$stage/previous.app" "$HOME/.Trash/CarryDeck-$(date +%s).app"; fi
rmdir "$stage"
if [[ -d "$legacy" && "$(plutil -extract CFBundleIdentifier raw -o - "$legacy/Contents/Info.plist")" == "com.itschurry.ipad-deck.desktop" ]]; then
  mv "$legacy" "$HOME/.Trash/CarryDeck-legacy-$(date +%s).app"
fi

# 이전 로그인 서버와 설정 경로만 이전 식별자를 사용합니다.
label=com.itschurry.ipad-deck
plist="$HOME/Library/LaunchAgents/$label.plist"
state="$HOME/Library/Application Support/ipad-deck"
if [[ -f "$plist" ]]; then
  mkdir -p -m 700 "$state"
  mv "$plist" "$state/$label.plist.$(date +%s).bak"
fi
if launchctl print "gui/$UID/$label" >/dev/null 2>&1; then
  launchctl bootout "gui/$UID/$label"
fi
echo "설치 완료: $app"
