#!/bin/zsh
# 개인 설정과 토큰은 보관하고 앱은 휴지통으로 옮깁니다.
set -euo pipefail
for app in "/Applications/CarryDeck.app" "$HOME/Applications/CarryDeck.app"; do
  [[ -d "$app" ]] || continue
  [[ "$(plutil -extract CFBundleIdentifier raw -o - "$app/Contents/Info.plist")" == "com.itschurry.carrydeck.desktop" ]] || continue
  if pgrep -f "^$app/Contents/MacOS/CarryDeck" >/dev/null; then
    echo "CarryDeck 창이나 메뉴 막대에서 ‘종료’를 먼저 눌러 주세요." >&2
    exit 1
  fi
  mv "$app" "$HOME/.Trash/CarryDeck-$(date +%s)-$RANDOM.app"
done
echo "앱을 제거했습니다. 버튼 설정과 접속 토큰은 유지됩니다."
