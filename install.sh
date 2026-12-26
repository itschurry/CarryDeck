#!/bin/zsh
# ipad-deck을 로그인할 때 자동으로 켜지게 등록하고, 아이패드 접속 주소를 알려 줍니다.
# 여러 번 실행해도 괜찮습니다.
set -euo pipefail

ROOT="${0:A:h}"
LABEL="com.itschurry.ipad-deck"
PORT="${PORT:-8787}"
PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"
LOG="$HOME/Library/Logs/ipad-deck.log"
PYTHON=/usr/bin/python3

[[ "$(uname)" == Darwin ]] || { echo "macOS에서만 설치할 수 있습니다."; exit 1; }
"$PYTHON" "$ROOT/server.py" --check
TOKEN="$("$PYTHON" "$ROOT/server.py" --print-token)"

mkdir -p "${PLIST:h}" "${LOG:h}"
cat > "$PLIST" <<PLIST_END
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key><string>$LABEL</string>
  <key>ProgramArguments</key>
  <array>
    <string>$PYTHON</string>
    <string>$ROOT/server.py</string>
    <string>--port</string><string>$PORT</string>
  </array>
  <key>EnvironmentVariables</key>
  <dict>
    <key>PATH</key><string>/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin</string>
  </dict>
  <key>RunAtLoad</key><true/>
  <key>KeepAlive</key><true/>
  <key>ProcessType</key><string>Interactive</string>
  <key>StandardErrorPath</key><string>$LOG</string>
</dict>
</plist>
PLIST_END
plutil -lint -s "$PLIST"

launchctl bootout "gui/$UID/$LABEL" 2>/dev/null || true
for i in {1..10}; do
  launchctl print "gui/$UID/$LABEL" >/dev/null 2>&1 || break
  sleep 0.5
done
launchctl bootstrap "gui/$UID" "$PLIST"

ok=""
for i in {1..20}; do
  if curl -fs -o /dev/null "http://127.0.0.1:$PORT/"; then ok=1; break; fi
  sleep 0.5
done
[[ -n "$ok" ]] || { echo "서버가 켜지지 않았습니다. 로그를 확인해 주세요: $LOG"; exit 1; }

TS_BIN="$(command -v tailscale || true)"
for p in /opt/homebrew/bin/tailscale "$HOME/.homebrew/bin/tailscale" /Applications/Tailscale.app/Contents/MacOS/Tailscale; do
  [[ -z "$TS_BIN" && -x "$p" ]] && TS_BIN="$p"
done
TS_IP=""
[[ -n "$TS_BIN" ]] && TS_IP="$("$TS_BIN" ip -4 2>/dev/null | head -1 || true)"
LAN_IP="$(ipconfig getifaddr en0 || ipconfig getifaddr en1 || true)"

echo
echo "설치했습니다. 아이패드 Safari에서 아래 주소를 열어 주세요."
[[ -n "$TS_IP" ]] && echo "  Tailscale: http://$TS_IP:$PORT/#token=$TOKEN"
[[ -n "$LAN_IP" ]] && echo "  집 Wi-Fi:  http://$LAN_IP:$PORT/#token=$TOKEN"
BEST="${TS_IP:-$LAN_IP}"
if [[ -n "$BEST" ]]; then
  printf '%s' "http://$BEST:$PORT/#token=$TOKEN" | pbcopy
  echo
  echo "첫 번째 주소를 클립보드에 복사했습니다. 아이패드에서 바로 붙여넣으셔도 됩니다."
fi
echo "주소에 토큰이 들어 있으니 다른 사람에게 보내지 마세요."
