#!/bin/zsh
# 자동 실행을 끄고 등록 파일과 토큰을 지웁니다. 프로젝트 폴더는 그대로 둡니다.
set -euo pipefail
LABEL="com.itschurry.ipad-deck"
launchctl bootout "gui/$UID/$LABEL" 2>/dev/null || true
rm -f "$HOME/Library/LaunchAgents/$LABEL.plist"
rm -rf "$HOME/Library/Application Support/ipad-deck"
echo "ipad-deck을 제거했습니다."
