# iPad Deck

컴퓨터에서 **iPad Deck**을 열고 휴대폰이나 태블릿을 리모컨으로 사용합니다. 최소화해도 연결은 유지됩니다. 로그인할 때 자동으로 실행되지 않습니다.

## 백그라운드 실행

앱에서 **백그라운드 실행**을 켜면 창을 닫아도 연결이 유지됩니다. 기본값은 꺼짐이며 앱을 다시 열어도 설정이 유지됩니다.

- 창을 다시 열려면 macOS 메뉴 막대 또는 Windows 작업 표시줄 알림 영역의 Deck 아이콘에서 **iPad Deck 열기**를 선택하세요. Windows에서는 아이콘을 한 번 클릭해도 됩니다.
- 서버를 중지하려면 앱 창이나 아이콘 메뉴에서 **종료**를 선택하세요. 업데이트하거나 앱을 제거하기 전에도 먼저 종료하세요.
- 백그라운드 실행을 끄면 창을 닫을 때 서버가 종료되고 기기 연결이 끊어집니다.

## 설치

- **Windows 10/11 x64**에서 `iPad-Deck-Setup-x64.exe`를 실행하세요. 현재 사용자의 시작 메뉴와 바탕 화면에 바로 가기가 만들어집니다. Windows 설정의 설치된 앱에서 제거할 수 있습니다.
- **Apple Silicon Mac**에서 `iPad-Deck-macOS-arm64.dmg`를 열고 `iPad Deck.app`을 Applications 폴더로 끌어 놓으세요. 이전 버전의 로그인 서버가 있는 맥에서는 저장소의 `./install.sh`로 전환하면 자동 실행 설정까지 해제됩니다.

## 처음 연결하기

1. 응용 프로그램 또는 시작 메뉴에서 **iPad Deck**을 엽니다.
2. 컴퓨터와 모바일 기기를 같은 네트워크에 연결합니다. 컴퓨터가 유선으로 연결되어 있어도 같은 공유기를 쓸 수 있습니다. 방화벽에서 묻는 경우 신뢰하는 사설 네트워크에만 연결을 허용하세요.
3. 앱 창의 QR 코드를 카메라로 스캔하고 브라우저에서 엽니다. **링크 복사**로도 같은 주소를 가져올 수 있습니다. 여러 주소가 있다면 모바일 기기에서 접근할 수 있는 네트워크를 선택하세요. Tailscale은 두 기기에서 모두 켜야 합니다.
4. 브라우저의 **홈 화면에 추가**를 사용하면 다음에 바로 열 수 있습니다. 이미 열려 있는 페이지는 앱을 다시 켜면 자동으로 연결을 시도합니다. 컴퓨터의 IP 주소가 바뀌면 새 QR 코드를 스캔하세요.

주소 선택 메뉴는 공유할 링크를 바꿉니다. 서버는 모든 IPv4 인터페이스에서 8787번 포트를 열며, 로컬·사설·Tailscale 대역의 요청만 처리합니다. 버튼과 프로젝트 API에는 토큰도 필요합니다. QR 코드와 링크에는 컴퓨터 제어 권한이 포함되므로 다른 사람에게 공유하지 마세요. 일반 LAN에서는 HTTP를 사용합니다. 신뢰할 수 있는 네트워크에서만 사용하고 공유기에서 포트를 외부로 열지 마세요.

## 운영체제별 동작

- macOS에서는 기존 앱 버튼과 CarryShell 프로젝트를 사용할 수 있습니다. **재생/정지**는 Mac의 ‘지금 재생 중’에 연결된 플레이어를 제어합니다. 먼저 해당 앱이나 브라우저에서 미디어를 한 번 재생하세요.
- 재생/정지는 macOS의 비공개 MediaRemote API를 사용합니다. 이 API가 없는 환경에서는 미디어 키 입력을 사용합니다. 키 입력이나 단축키에 권한이 필요한 경우 시스템 설정 → 개인정보 보호 및 보안 → **시스템 및 앱 보호 기능 오버라이드**(이전 버전은 **손쉬운 사용**)에서 iPad Deck을 확인하세요. 시스템 보호 오버라이드는 Mac 전체를 제어할 수 있는 권한입니다.
- Windows 기본 버튼은 AI 서비스 웹사이트, 파일 탐색기, 명령 프롬프트, 웹사이트와 시스템 제어 기능을 엽니다. 화면 캡처는 Win+Shift+S를 사용합니다. CarryShell 프로젝트 탭은 macOS에서만 표시됩니다.
- 토큰을 바꾸려면 앱을 종료하고 설정 폴더의 `token` 파일을 다른 곳으로 옮긴 뒤 다시 실행하세요. 모든 기기에서 새 QR 코드로 연결해야 합니다.

## CarryShell 프로젝트

CarryShell에서 만든 프로젝트가 **프로젝트** 탭에 자동으로 나타납니다. 누르면 CarryShell에서 접속하고, 이미 열려 있으면 그 탭으로 이동합니다. 초록 점은 열려 있다는 표시입니다.

- `deck` 소켓을 지원하는 CarryShell이 필요합니다.
- CarryShell이 꺼져 있으면 마지막 목록을 보여 주고, 누를 때 앱을 켭니다.
- 프로젝트 이름과 접속할 서버만 받아 오며, 비밀번호와 키는 받지 않습니다.

## 버튼 바꾸기

앱 창에서 **버튼 설정**를 누르고 `config.json`을 수정하세요. 저장 후 약 5초 안에 버튼판에 반영됩니다.

- macOS 설정 파일은 `~/Library/Application Support/ipad-deck/config.json`입니다.
- Windows 설정 파일은 `%LOCALAPPDATA%\ipad-deck\config.json`입니다.
- 앱은 첫 실행 때만 기본 설정을 복사합니다. 앱 업데이트 후에도 개인 설정과 토큰은 유지됩니다.
- 아래 예시는 macOS용입니다. Windows에서는 실행 파일 이름이나 절대 경로와 Windows에서 지원하는 명령을 사용하세요.

```json
{ "id": "build", "label": "빌드", "icon": "code", "color": "green", "type": "shell",
  "value": ["/bin/zsh", "-lc", "cd ~/workspace/myapp && ./build.sh"], "confirm": true }
```

| type | value | 동작 |
| --- | --- | --- |
| `app` | `"Claude"` | 앱을 엽니다 |
| `url` | `"https://github.com"` | 주소를 엽니다 |
| `key` | `"cmd+shift+p"` | 단축키를 누릅니다. Windows에서는 `ctrl`, `alt`, `shift`, `win`을 씁니다 |
| `shell` | `["명령", "인자"]` | 명령을 실행합니다 |
| `output` | `["명령", "인자"]` | 실행 결과를 모바일 기기에 보여 줍니다 |
| `system` | `mute`, `playpause`, `screenshot`, `lock` | 컴퓨터를 제어합니다 |

- `confirm: true`를 넣으면 두 번 눌러야 실행됩니다.
- `newRow: true`를 넣으면 그 버튼부터 새 줄에서 시작합니다.
- `shell`과 `output`은 20초가 지나면 중단됩니다.
- `{server}`는 맨 위의 `server` 값으로 바뀝니다. `~/.ssh/config`의 호스트 이름을 넣으면 됩니다.
- 색: `blue`, `green`, `amber`, `red`, `gray`
- 아이콘: `terminal`, `code`, `globe`, `video`, `at`, `branch`, `star`, `rise`, `chat`, `spark`, `server`, `panes`, `box`, `chip`, `mute`, `play`, `capture`, `lock`, `key`

## 소스에서 실행 및 빌드

Python 3.12를 기준으로 합니다. 배포용 앱을 사용하는 컴퓨터에는 Python을 따로 설치할 필요가 없습니다.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m unittest discover tests
python desktop.py
```

Windows에서는 가상 환경의 `.venv\Scripts\python.exe`를 사용하세요. 개발 중인 앱과 설치한 앱은 설정과 포트를 공유하므로 동시에 실행할 수 없습니다. 테스트는 임시 설정과 별도 포트를 사용합니다.

### macOS

`./install.sh`는 앱을 빌드하고 응용 프로그램 폴더에 설치합니다. 예전 서버의 로그인 항목은 설정 폴더에 백업하고 해제합니다. 기존 버튼 구성을 옮기려면 처음 빌드할 때 저장소의 `config.json`을 확인하세요. `./uninstall.sh`는 설치된 앱만 휴지통으로 옮깁니다.

설치 없이 빌드하려면 가상 환경에 PyInstaller와 Pillow를 설치한 뒤 `./packaging/mac.sh`를 실행하세요. `dist`에 현재 아키텍처용 앱과 DMG, ZIP이 생성됩니다.

### Windows x64

설치 프로그램을 빌드하려면 NSIS 3의 `makensis`가 PATH에 있어야 합니다. macOS에서는 `brew install makensis`로 준비할 수 있습니다. 빌드 도구가 Python 임베디드 런타임과 Windows용 의존성을 다운로드하고 GUI 실행 파일과 함께 패키징합니다. 기본 버튼은 `config.windows.json`에서 가져옵니다.

```bash
python -m pip install ziglang==0.15.2 pillow
python packaging/windows.py
```

설치 파일은 `dist/iPad-Deck-Setup-x64.exe`입니다. 무설치 버전은 `dist/iPad-Deck-Windows-x64.zip`을 통째로 압축 해제한 뒤 `iPad Deck.exe`를 실행하세요. 배포 파일에는 별도의 공인 코드 서명이 없습니다.
