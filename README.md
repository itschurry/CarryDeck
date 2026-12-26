# ipad-deck

아이패드를 맥용 버튼판으로 쓰는 웹앱입니다. **버튼** 탭에서 맥을 제어하고, **프로젝트** 탭에서 CarryShell 프로젝트를 엽니다. 추가 패키지 없이 macOS의 `/usr/bin/python3`만 사용합니다.

## 설치

```bash
cd ~/workspace/ipad-deck
./install.sh
```

1. 설치가 끝나면 나오는 주소를 아이패드 Safari에서 엽니다.
2. 공유 버튼에서 **홈 화면에 추가**를 누릅니다.
3. **재생/정지** 버튼을 처음 누르면 맥에 손쉬운 사용 권한 창이 뜹니다. 허용한 뒤 다시 누릅니다.

macOS 방화벽이 켜져 있으면 연결 허용 창이 뜰 수 있습니다. 허용해 주세요.

## CarryShell 프로젝트

CarryShell에서 만든 프로젝트가 **프로젝트** 탭에 자동으로 나타납니다. 누르면 CarryShell에서 접속하고, 이미 열려 있으면 그 탭으로 이동합니다. 초록 점은 열려 있다는 표시입니다.

- `deck` 소켓을 지원하는 CarryShell이 필요합니다.
- CarryShell이 꺼져 있으면 마지막 목록을 보여 주고, 누를 때 앱을 켭니다.
- 프로젝트 이름과 접속할 서버만 받아 오며, 비밀번호와 키는 받지 않습니다.

## 버튼 바꾸기

`config.json`을 고치면 5초 안에 아이패드에 반영됩니다. 서버를 다시 켤 필요는 없습니다.

```json
{ "id": "build", "label": "빌드", "icon": "code", "color": "green", "type": "shell",
  "value": ["/bin/zsh", "-lc", "cd ~/workspace/myapp && ./build.sh"], "confirm": true }
```

| type | value | 동작 |
| --- | --- | --- |
| `app` | `"Claude"` | 앱을 엽니다 |
| `url` | `"https://github.com"` | 주소를 엽니다 |
| `key` | `"cmd+shift+p"` | 단축키를 누릅니다(손쉬운 사용 권한 필요) |
| `shell` | `["명령", "인자"]` | 명령을 실행합니다 |
| `output` | `["명령", "인자"]` | 실행 결과를 아이패드에 보여 줍니다 |
| `system` | `mute`, `playpause`, `screenshot`, `lock` | 맥을 제어합니다 |

- `confirm: true`를 넣으면 두 번 눌러야 실행됩니다.
- `newRow: true`를 넣으면 그 버튼부터 새 줄에서 시작합니다.
- `shell`과 `output`은 20초가 지나면 중단됩니다.
- `{server}`는 맨 위의 `server` 값으로 바뀝니다. `~/.ssh/config`의 호스트 이름을 넣으면 됩니다.
- 색: `blue`, `green`, `amber`, `red`, `gray`
- 아이콘: `terminal`, `code`, `globe`, `video`, `at`, `branch`, `star`, `rise`, `chat`, `spark`, `server`, `panes`, `box`, `chip`, `mute`, `play`, `capture`, `lock`, `key`

```bash
./server.py --check    # 설정 파일을 검사합니다
```

## 보안

- 아이패드는 버튼 id만 보냅니다. `config.json`에 없는 명령은 실행되지 않습니다.
- 모든 요청에 토큰이 필요하고, 사설 IP와 Tailscale 대역이 아니면 거절합니다.
- 통신은 HTTP입니다. Tailscale 주소는 Tailscale이 암호화하지만 집 Wi-Fi 주소는 암호화되지 않으므로, Tailscale 주소를 권장합니다.
- 공유기에서 이 포트를 포트포워딩하지 마세요.
- 토큰이 새어 나갔다면 `./uninstall.sh` 후 `./install.sh`를 실행하면 새로 만들어집니다.

## 문제 해결

- 재생/정지 권한은 맥의 **시스템 설정 > 개인정보 보호 및 보안 > 손쉬운 사용**에서 `python3`(또는 `Python`, `osascript`)을 켜면 됩니다.
- 맥을 재부팅하면 로그인한 뒤에 켜집니다.
- `ssh`를 쓰는 `output` 버튼에 `Permission denied`가 나오면 `ssh -o BatchMode=yes gpu-server true`가 비밀번호 없이 되는지 확인하세요.
- 버튼이 느리면 로그에서 `mute: 20ms`처럼 버튼별로 맥에서 걸린 시간을 확인하세요. 이 값이 작은데도 느리면 네트워크 지연입니다.
- 로그: `~/Library/Logs/ipad-deck.log`

## 테스트

```bash
python3 -m unittest discover tests
```
