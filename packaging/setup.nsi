Unicode true
RequestExecutionLevel user
ManifestSupportedOS all
SetCompressor /SOLID lzma
Name "iPad Deck"
OutFile "../dist/iPad-Deck-Setup-x64.exe"
InstallDir "$LOCALAPPDATA\Programs\iPad Deck"
BrandingText "iPad Deck"
!include "MUI2.nsh"
!include "x64.nsh"
!include "WinVer.nsh"
!define APPKEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\com.itschurry.ipad-deck"
!define MUI_ICON "../build/windows/deck.ico"
!define MUI_UNICON "../build/windows/deck.ico"
!define MUI_WELCOMEPAGE_TITLE "iPad Deck 설치"
!define MUI_WELCOMEPAGE_TEXT "이 컴퓨터에 iPad Deck을 설치하고 시작 메뉴와 바탕 화면에 바로 가기를 만듭니다.$\r$\n$\r$\n설치 후 휴대폰이나 태블릿으로 앱의 QR 코드를 스캔하세요."
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_INSTFILES
!define MUI_FINISHPAGE_RUN "$INSTDIR\iPad Deck.exe"
!define MUI_FINISHPAGE_RUN_TEXT "iPad Deck 실행"
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "Korean"

Function .onInit
  ${IfNot} ${RunningX64}
  ${OrIfNot} ${AtLeastWin10}
    MessageBox MB_ICONSTOP "Windows 10 이상 64비트 환경에서 설치할 수 있습니다."
    Abort
  ${EndIf}
FunctionEnd

!macro RequireClosed
  retry:
  IfFileExists "$INSTDIR\iPad Deck.exe" 0 done
  ClearErrors
  FileOpen $0 "$INSTDIR\iPad Deck.exe" a
  IfErrors busy
  FileClose $0
  Goto done
  busy:
  MessageBox MB_RETRYCANCEL|MB_ICONEXCLAMATION "iPad Deck을 종료한 뒤 다시 시도하세요." IDRETRY retry
  Abort
  done:
!macroend

Section "iPad Deck"
  SetShellVarContext current
  !insertmacro RequireClosed
  SetOutPath "$INSTDIR"
  File /r "../build/windows/iPad Deck/*"
  WriteUninstaller "$INSTDIR\Uninstall.exe"
  CreateShortcut "$SMPROGRAMS\iPad Deck.lnk" "$INSTDIR\iPad Deck.exe"
  CreateShortcut "$DESKTOP\iPad Deck.lnk" "$INSTDIR\iPad Deck.exe"
  WriteRegStr HKCU "${APPKEY}" "DisplayName" "iPad Deck"
  WriteRegStr HKCU "${APPKEY}" "DisplayIcon" "$INSTDIR\iPad Deck.exe"
  WriteRegStr HKCU "${APPKEY}" "InstallLocation" "$INSTDIR"
  WriteRegStr HKCU "${APPKEY}" "UninstallString" '"$INSTDIR\Uninstall.exe"'
  WriteRegDWORD HKCU "${APPKEY}" "NoModify" 1
  WriteRegDWORD HKCU "${APPKEY}" "NoRepair" 1
SectionEnd

Section "Uninstall"
  SetShellVarContext current
  !insertmacro RequireClosed
  Delete "$SMPROGRAMS\iPad Deck.lnk"
  Delete "$DESKTOP\iPad Deck.lnk"
  !include "../build/windows/remove-files.nsh"
  Delete "$INSTDIR\Uninstall.exe"
  RMDir "$INSTDIR"
  DeleteRegKey HKCU "${APPKEY}"
SectionEnd
