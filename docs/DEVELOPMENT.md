# CarryDeck 개발 안내

[처음으로](../README.md) · [사용 안내](GUIDE.md)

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

macOS의 도커에서 빌드합니다. 필요한 도구는 `windows/Dockerfile`에 있으므로 도커(Colima)만 켜면 됩니다. 빌드 도구가 Python 임베디드 런타임과 Windows용 의존성을 다운로드하고 GUI 실행 파일과 함께 패키징합니다. 기본 버튼은 `config.windows.json`에서 가져옵니다.

```bash
colima start
./scripts/build-windows.sh
```

설치 파일은 `dist/CarryDeck-Setup-x64.exe`입니다. 무설치 버전은 `dist/CarryDeck-Windows-x64.zip`을 통째로 압축 해제한 뒤 `CarryDeck.exe`를 실행하세요. 배포 파일에는 별도의 공인 코드 서명이 없습니다. 설치와 동작은 GitHub Releases에 올린 파일로 실제 Windows PC에서 확인합니다.

## 버전과 배포

[최신 설치 파일](https://github.com/itschurry/CarryDeck/releases/latest)은 GitHub Releases에서 받습니다. 앱 창 상단에서 현재 버전을 확인할 수 있습니다.

- 개발은 `develop`에서 합니다. 기능이나 수정 커밋에서는 `VERSION`을 변경하지 않습니다.
- 배포 커밋은 `v0.1.0` 형식의 주석 태그로 표시합니다. 이후 커밋 3개가 추가되면 앱 버전은 `0.1.0+3`입니다. `python app_version.py`로 확인할 수 있습니다. 설치 파일에는 빌드 시점의 버전이 들어가므로 Git이 필요 없습니다.
- `main`은 배포 때만 `develop`까지 fast-forward합니다. 직접 커밋, squash, 병합 커밋은 사용하지 않습니다.

배포할 때는 전체 이력과 태그가 있는 저장소에서 다음 명령을 실행합니다. 아래 예시의 번호는 실제 배포할 버전으로 바꾸세요.

```bash
git switch develop
git pull --ff-only
./scripts/release.sh 0.1.1
```

버전은 `X.Y.Z` 형식으로 입력하고 마지막 배포보다 높은 번호를 지정합니다. 변경 목록을 확인하고 승인하면 스크립트가 테스트를 실행하고 `VERSION`을 올리는 커밋과 주석 태그를 만듭니다. 두 브랜치와 태그는 한 번에 푸시합니다.

푸시한 태그와 현재 커밋이 일치하는지 확인하고 위의 macOS와 Windows 빌드를 다시 실행하세요. 설치 파일과 두 ZIP 파일을 같은 태그의 GitHub Releases에 첨부합니다. 이전 배포 파일을 덮어쓰지 않도록 각 배포에 새 태그를 사용합니다.

자동 업데이트 확인은 GitHub Releases의 최신 정식 릴리스를 조회합니다. 초안과 사전 릴리스는 알리지 않습니다. 다운로드 링크가 유지되도록 배포 파일 이름을 그대로 사용하세요.
