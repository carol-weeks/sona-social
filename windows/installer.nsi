; SPDX-License-Identifier: AGPL-3.0-or-later
; Always Talking With Sona for Windows: installs for this user only (no administrator rights needed).
Unicode true
!include "MUI2.nsh"
Name "Always Talking With Sona"
OutFile "${OUT}"
InstallDir "$LOCALAPPDATA\Programs\Always Talking With Sona"
RequestExecutionLevel user
SetCompressor /SOLID lzma
!define UKEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\AlwaysTalkingWithSona"
!define MUI_ICON "${SRC}/resources/app/icon.ico"
!insertmacro MUI_PAGE_LICENSE "${SRC}/LICENSE.txt"
!insertmacro MUI_PAGE_INSTFILES
!define MUI_FINISHPAGE_RUN "$INSTDIR\AlwaysTalkingWithSona.exe"
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "English"
Section
  SetOutPath "$INSTDIR"
  File /r "${SRC}/*"
  WriteUninstaller "$INSTDIR\Uninstall.exe"
  CreateShortcut "$SMPROGRAMS\Always Talking With Sona.lnk" "$INSTDIR\AlwaysTalkingWithSona.exe" "" "$INSTDIR\resources\app\icon.ico"
  CreateShortcut "$DESKTOP\Always Talking With Sona.lnk" "$INSTDIR\AlwaysTalkingWithSona.exe" "" "$INSTDIR\resources\app\icon.ico"
  WriteRegStr HKCU "${UKEY}" "DisplayName" "Always Talking With Sona"
  WriteRegStr HKCU "${UKEY}" "DisplayVersion" "${VERSION}"
  WriteRegStr HKCU "${UKEY}" "UninstallString" '"$INSTDIR\Uninstall.exe"'
SectionEnd
Section "Uninstall"
  Delete "$SMPROGRAMS\Always Talking With Sona.lnk"
  Delete "$DESKTOP\Always Talking With Sona.lnk"
  RMDir /r "$LOCALAPPDATA\Programs\Always Talking With Sona"
  DeleteRegKey HKCU "${UKEY}"
SectionEnd
