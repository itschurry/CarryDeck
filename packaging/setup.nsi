Unicode true
RequestExecutionLevel user
ManifestSupportedOS all
SetCompressor /SOLID lzma
Name "CarryDeck"
OutFile "../dist/CarryDeck-Setup-x64.exe"
InstallDir "$LOCALAPPDATA\Programs\CarryDeck"
BrandingText "CarryDeck ${VERSION}"
VIProductVersion "${NUMERIC_VERSION}"
VIAddVersionKey "ProductName" "CarryDeck"
VIAddVersionKey "ProductVersion" "${VERSION}"
VIAddVersionKey "FileDescription" "CarryDeck Setup"
VIAddVersionKey "FileVersion" "${VERSION}"
VIAddVersionKey "LegalCopyright" "itschurry"
!include "MUI2.nsh"
!include "x64.nsh"
!include "WinVer.nsh"
!define APPKEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\com.itschurry.carrydeck"
!define OLDKEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\com.itschurry.ipad-deck"
!define OLDDIR "$LOCALAPPDATA\Programs\iPad Deck"
!define MUI_ICON "../build/windows/deck.ico"
!define MUI_UNICON "../build/windows/deck.ico"
!define MUI_WELCOMEPAGE_TITLE "CarryDeck 설치"
!define MUI_WELCOMEPAGE_TEXT "이 컴퓨터에 CarryDeck을 설치하고 시작 메뉴와 바탕 화면에 바로 가기를 만듭니다.$\r$\n$\r$\n설치 후 휴대폰이나 태블릿으로 앱의 QR 코드를 스캔하세요."
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_INSTFILES
!define MUI_FINISHPAGE_RUN "$INSTDIR\CarryDeck.exe"
!define MUI_FINISHPAGE_RUN_TEXT "CarryDeck 실행"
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

!macro RequireClosed TAG EXE
  retry_${TAG}:
  IfFileExists "${EXE}" 0 done_${TAG}
  ClearErrors
  FileOpen $0 "${EXE}" a
  IfErrors busy_${TAG}
  FileClose $0
  Goto done_${TAG}
  busy_${TAG}:
  MessageBox MB_RETRYCANCEL|MB_ICONEXCLAMATION "실행 중인 앱을 종료한 뒤 다시 시도하세요.$\r$\n${EXE}" IDRETRY retry_${TAG}
  Abort
  done_${TAG}:
!macroend

Section "CarryDeck"
  SetShellVarContext current
  !insertmacro RequireClosed current "$INSTDIR\CarryDeck.exe"
  ReadRegStr $1 HKCU "${OLDKEY}" "InstallLocation"
  ${If} $1 == "${OLDDIR}"
    !insertmacro RequireClosed previous "${OLDDIR}\iPad Deck.exe"
  ${EndIf}
  SetOutPath "$INSTDIR"
  File /r "../build/windows/CarryDeck/*"
  WriteUninstaller "$INSTDIR\Uninstall.exe"
  CreateShortcut "$SMPROGRAMS\CarryDeck.lnk" "$INSTDIR\CarryDeck.exe"
  CreateShortcut "$DESKTOP\CarryDeck.lnk" "$INSTDIR\CarryDeck.exe"
  WriteRegStr HKCU "${APPKEY}" "DisplayName" "CarryDeck"
  WriteRegStr HKCU "${APPKEY}" "DisplayVersion" "${VERSION}"
  WriteRegStr HKCU "${APPKEY}" "DisplayIcon" "$INSTDIR\CarryDeck.exe"
  WriteRegStr HKCU "${APPKEY}" "InstallLocation" "$INSTDIR"
  WriteRegStr HKCU "${APPKEY}" "UninstallString" '"$INSTDIR\Uninstall.exe"'
  WriteRegDWORD HKCU "${APPKEY}" "NoModify" 1
  WriteRegDWORD HKCU "${APPKEY}" "NoRepair" 1

  ; Only upgrade the registered per-user installation, leaving portable copies alone.
  ${If} $1 == "${OLDDIR}"
  ${AndIf} ${FileExists} "${OLDDIR}\Uninstall.exe"
    ClearErrors
    ExecWait '"${OLDDIR}\Uninstall.exe" /S _?=${OLDDIR}' $2
    ${IfNot} ${Errors}
    ${AndIf} $2 == 0
      Delete "${OLDDIR}\Uninstall.exe"
      RMDir "${OLDDIR}"
    ${EndIf}
  ${EndIf}
SectionEnd

Section "Uninstall"
  SetShellVarContext current
  !insertmacro RequireClosed current "$INSTDIR\CarryDeck.exe"
  Delete "$SMPROGRAMS\CarryDeck.lnk"
  Delete "$DESKTOP\CarryDeck.lnk"
  !include "../build/windows/remove-files.nsh"
  Delete "$INSTDIR\Uninstall.exe"
  RMDir "$INSTDIR"
  DeleteRegKey HKCU "${APPKEY}"
SectionEnd
