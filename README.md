<p align="center">
  <img src="web/icon.png" width="112" alt="CarryDeck 아이콘">
</p>

<h1 align="center">CarryDeck</h1>

<p align="center">
  <b>휴대폰과 태블릿을 컴퓨터 리모컨으로.</b><br>
  QR 코드를 스캔하고, 화면의 버튼을 눌러 앱을 열거나 단축키를 실행하세요.
</p>

<p align="center">
  <a href="https://github.com/itschurry/CarryDeck/releases/latest"><img src="https://img.shields.io/github/v/release/itschurry/CarryDeck?label=release&amp;color=e76c24" alt="최신 릴리스"></a>
  <img src="https://img.shields.io/badge/desktop-macOS%20%7C%20Windows-2ea889" alt="데스크톱 macOS 및 Windows">
  <img src="https://img.shields.io/badge/remote-mobile%20web-2ea889" alt="모바일 웹 리모컨">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-All%20rights%20reserved-2ea889" alt="라이선스: 모든 권리 보유"></a>
</p>

<p align="center">
  <b>한국어</b> · <a href="README.en.md">English</a>
</p>

<p align="center">
  <a href="#핵심-기능">핵심 기능</a> ·
  <a href="#설치">설치</a> ·
  <a href="#시작하기">시작하기</a> ·
  <a href="#버튼-꾸미기">버튼 꾸미기</a> ·
  <a href="#업데이트">업데이트</a> ·
  <a href="#보안">보안</a> ·
  <a href="#문서">문서</a>
</p>

![앱 실행, 웹사이트, 음소거, 재생과 화면 잠금 버튼이 있는 CarryDeck 태블릿 화면](docs/images/carrydeck.png)

<p align="center"><sub>Mac에 연결한 태블릿의 개발 프로필 예시</sub></p>

<p align="center">
  <a href="https://www.youtube.com/watch?v=2u1-NUer42I">1분 사용 영상</a> ·
  <a href="https://www.youtube.com/shorts/rTLdTO78udo">24초 미리보기</a>
</p>

## 핵심 기능

- **한 번 눌러 실행** — 앱과 웹사이트를 열고, 단축키를 입력하고, 음악을 제어합니다.
- **작업별 버튼판** — 개발, 문서 작업, CAD 등 용도별로 프로필을 만들고 관련 버튼을 폴더로 묶습니다.
- **단축키 프리셋** — CATIA, SolidWorks, FreeCAD, Outlook, Word, Excel에서 자주 쓰는 동작을 한 번에 추가합니다.
- **명령 실행** — 컴퓨터에서 미리 등록한 명령을 실행하고 결과를 모바일 화면에서 확인합니다.
- **열린 창으로 전환** — 이미 열어 둔 앱이나 브라우저 탭을 버튼 한 번으로 앞으로 가져옵니다.

## 설치

컴퓨터에만 CarryDeck을 설치하세요. 휴대폰과 태블릿은 웹 브라우저를 사용합니다.

| 컴퓨터 | 설치 파일 | 설치 방법 |
| --- | --- | --- |
| Windows 10·11 x64 | [Windows용 EXE 받기](https://github.com/itschurry/CarryDeck/releases/latest/download/CarryDeck-Setup-x64.exe) | 실행한 뒤 시작 메뉴에서 CarryDeck을 엽니다. |
| Apple Silicon Mac | [macOS용 DMG 받기](https://github.com/itschurry/CarryDeck/releases/latest/download/CarryDeck-macOS-arm64.dmg) | CarryDeck을 응용 프로그램 폴더로 옮깁니다. |

<details>
<summary><b>ZIP 파일과 설치 참고 사항</b></summary>

- [Windows 무설치 ZIP](https://github.com/itschurry/CarryDeck/releases/latest/download/CarryDeck-Windows-x64.zip)을 모두 풀고 폴더 안의 `CarryDeck.exe`를 실행하세요.
- [macOS 앱 ZIP](https://github.com/itschurry/CarryDeck/releases/latest/download/CarryDeck-macOS-arm64.zip)을 풀면 `CarryDeck.app`이 나옵니다.
- Windows 설치 파일에는 공인 코드 서명이 없으며 macOS 앱은 로컬 서명 빌드입니다. [최신 릴리스](https://github.com/itschurry/CarryDeck/releases/latest)에서 파일별 SHA-256 값을 확인할 수 있습니다.

</details>

## 시작하기

1. **컴퓨터에서 CarryDeck을 엽니다.** 컴퓨터와 모바일 기기를 같은 네트워크에 연결합니다. 컴퓨터는 유선으로 연결해도 됩니다.
2. **QR 코드를 스캔합니다.** 휴대폰이나 태블릿의 카메라로 스캔하고 브라우저에서 엽니다. 여러 주소가 보이면 모바일 기기와 연결된 네트워크를 고르세요.
3. **첫 버튼을 눌러 봅니다.** 예를 들어 음소거 버튼을 누르면 컴퓨터의 소리가 꺼지고, 다시 누르면 켜집니다.
4. **홈 화면에 추가합니다.** 다음부터 바로가기로 열 수 있습니다. 컴퓨터 주소가 바뀌면 QR 코드를 다시 스캔하세요.

창을 닫은 뒤에도 연결하려면 **백그라운드 실행**을 켜세요. 메뉴 막대나 작업 표시줄의 CarryDeck 아이콘에서 창을 다시 열거나 앱을 종료할 수 있습니다.

## 버튼 꾸미기

컴퓨터에서 **버튼 설정**을 열고 원하는 동작을 추가합니다. 저장하면 약 5초 안에 리모컨에 반영됩니다.

| 하고 싶은 일 | 설정 방법 |
| --- | --- |
| 업무용 버튼판 만들기 | **프로필 → 관리 → 새 프로필**에서 이름을 정한 뒤 **프리셋…**에서 단축키 선택 |
| 여러 버튼을 한곳에 모으기 | 같은 프로필의 버튼에 동일한 **폴더** 이름 입력 |
| 열려 있는 앱이나 웹사이트로 돌아가기 | 해당 버튼에서 [이미 열려 있으면 앞으로 가져오기](docs/GUIDE.md#열려-있는-창이나-탭으로-돌아가기) 선택 |
| 화면 잠금 실수 줄이기 | **두 번 눌러서 실행** 활성화 |
| 배치 확인하기 | **전체 미리보기**에서 **세로 화면**을 켜면 세로형 창에 최대 3열로 표시됩니다. 줄어든 버튼 이름은 마우스를 올려 확인하세요. |
| 다른 컴퓨터로 설정 옮기기 | **설정 파일 → 내보내기**로 저장한 JSON 파일 가져오기 |

## 업데이트

앱 창이나 트레이 메뉴의 **업데이트 확인**을 누르면 현재 버전과 최신 배포 버전을 비교합니다. 새 버전이 있으면 **다운로드 페이지 열기**에서 설치 파일을 받고 기존 앱을 종료한 뒤 설치하세요. 버튼과 연결 설정은 유지됩니다.

자동 확인은 시작 후 10초 뒤와 이후 30분마다 실행됩니다. 업데이트 창에서 끌 수 있습니다. **0.1.0 이하**를 쓰고 있다면 [최신 설치 파일](https://github.com/itschurry/CarryDeck/releases/latest)을 한 번 직접 받으세요.

## 보안

- **QR 코드와 연결 링크는 비공개로 보관하세요.** 컴퓨터를 제어할 수 있는 토큰이 들어 있습니다.
- 일반 LAN 연결은 HTTP를 사용합니다. 신뢰하는 네트워크에서만 사용하고 공유기의 `8788` 포트를 외부에 열지 마세요.
- 설정 파일에는 PC에서 실행할 명령이 들어갈 수 있습니다. 가져오기 전에 내용을 확인하세요.
- 업데이트 확인은 GitHub에 공개 릴리스 정보를 요청합니다. 연결 토큰이나 버튼 설정을 보내지 않습니다.

## 문서

| 문서 | 내용 |
| --- | --- |
| [사용 안내](docs/GUIDE.md) | 연결, 운영체제별 동작, 프로필과 백업 |
| [설정 파일](docs/GUIDE.md#설정-파일-위치와-형식) | 설정 경로, 버튼 종류, 단축키와 명령 예시 |
| [개발과 배포](docs/DEVELOPMENT.md) | Python 환경, 테스트, 운영체제별 빌드, 버전 규칙 |

버그와 제안은 [Issues](https://github.com/itschurry/CarryDeck/issues)에 남겨 주세요. 코드 변경은 `develop` 브랜치로 Pull Request를 보내 주세요.

## 라이선스

[모든 권리 보유](LICENSE) © 2026 itschurry

**CarryDeck의 저작권자는 [itschurry](https://github.com/itschurry)입니다.** 개인은 공식 설치 파일이나 ZIP 파일을 수정하지 않고 자신의 컴퓨터에 설치해 사용할 수 있습니다. 그 밖의 사용, 복사, 수정, 배포, 판매에는 itschurry의 사전 서면 허락이 필요합니다. 제3자 라이브러리와 구성 요소에는 각각의 라이선스가 적용됩니다.
