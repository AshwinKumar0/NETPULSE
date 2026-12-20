Unicode true
!ifdef SIGN
 !uninstfinalize 'pwsh -NoProfile -File "tools/sign.ps1" "%1"' = 0
!endif
!include "MUI2.nsh"
!include "x64.nsh"
!define KEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\NetPulse"
Name "NetPulse 1.5.5"
OutFile "dist\release-155\NetPulse-Setup-1.5.5.exe"
InstallDir "$LOCALAPPDATA\Programs\NetPulse"
RequestExecutionLevel user
SetCompressor zlib
BrandingText "NetPulse  •  Windows x64"
!define MUI_WELCOMEPAGE_TEXT "Install NetPulse for this Windows account. Close NetPulse before continuing. Local check history stays on this PC.$\r$\n$\r$\nRequires Microsoft Edge WebView2. The app may contact monitored sites and network data providers. See Quick start for details."
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_INSTFILES
!define MUI_FINISHPAGE_SHOWREADME "$INSTDIR\Quick start.txt"
!define MUI_FINISHPAGE_SHOWREADME_TEXT "Read Quick start"
!insertmacro MUI_PAGE_FINISH
!define MUI_UNCONFIRMPAGE_TEXT_TOP "Remove NetPulse from this account? Your local reports, preferences and history will remain in the data folder."
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "English"
!define RUNTIME "Software\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}"
!macro CheckClosed
 IfFileExists "$INSTDIR\NetPulse.exe" 0 clear
 System::Call 'kernel32::CreateFileW(w "$INSTDIR\NetPulse.exe", i 0x40000000, i 0, p 0, i 3, i 128, p 0) p.r0'
 ${If} $0 == -1
 MessageBox MB_OK|MB_ICONEXCLAMATION "Close NetPulse and check write access to the installation folder, then retry." /SD IDOK
 SetErrorLevel 32
 Abort
 ${EndIf}
 System::Call 'kernel32::CloseHandle(p r0)'
 clear:
!macroend
Function un.onInit
 !insertmacro CheckClosed
FunctionEnd
Function .onInit
 ${IfNot} ${RunningX64}
 MessageBox MB_OK "NetPulse requires 64-bit Windows." /SD IDOK
 Abort
 ${EndIf}
 SetRegView 32
 ReadRegStr $0 HKLM "${RUNTIME}" "pv"
 ${If} $0 == ""
 ${OrIf} $0 == "0.0.0.0"
 ReadRegStr $0 HKCU "${RUNTIME}" "pv"
 ${EndIf}
 ${If} $0 == ""
 ${OrIf} $0 == "0.0.0.0"
 MessageBox MB_YESNO|MB_ICONEXCLAMATION "Microsoft Edge WebView2 is required. Install the Evergreen Runtime and run Setup again. Open the Microsoft download page?" /SD IDNO IDNO blocked
 ExecShell "open" "https://developer.microsoft.com/microsoft-edge/webview2/"
 blocked:
 SetErrorLevel 1603
 Abort
 ${EndIf}
 !insertmacro CheckClosed
FunctionEnd
Section
 SetOutPath "$INSTDIR"
 SetOverwrite on
 File /r "dist\release-155\NetPulse\*"
 WriteUninstaller "$INSTDIR\Uninstall.exe"
 CreateShortcut "$SMPROGRAMS\NetPulse.lnk" "$INSTDIR\NetPulse.exe"
 WriteRegStr HKCU "${KEY}" "DisplayName" "NetPulse"
 WriteRegStr HKCU "${KEY}" "DisplayVersion" "1.5.5"
 WriteRegStr HKCU "${KEY}" "DisplayIcon" "$INSTDIR\NetPulse.exe"
 WriteRegStr HKCU "${KEY}" "UninstallString" '"$INSTDIR\Uninstall.exe"'
 WriteRegDWORD HKCU "${KEY}" "NoModify" 1
 WriteRegDWORD HKCU "${KEY}" "NoRepair" 1
SectionEnd
Section "Uninstall"
 !include "build\setup-remove.nsh"
 Delete "$SMPROGRAMS\NetPulse.lnk"
 DeleteRegKey HKCU "${KEY}"
 Delete "$INSTDIR\Uninstall.exe"
 RMDir "$INSTDIR"
SectionEnd
