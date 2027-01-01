; Tavernlight Windows installer (per-user, no admin rights needed).
; Build: makensis -DVERSION=0.1.0 -DSTAGE=<staged app folder> -DPYTHON=<python folder> installer.nsi

Unicode true
!include "MUI2.nsh"
!include "x64.nsh"

!ifndef VERSION
  !define VERSION "0.0.0"
!endif
!ifndef PYTHON
  !error "Pass -DPYTHON=<folder with the Python that goes along>"
!endif
!ifndef STAGE
  !error "Pass -DSTAGE=<folder with the app files>"
!endif

Name "Tavernlight"
OutFile "TavernlightSetup-${VERSION}.exe"
InstallDir "$LOCALAPPDATA\Tavernlight"
RequestExecutionLevel user
SetCompressor /SOLID lzma
BrandingText "Tavernlight ${VERSION}"
VIProductVersion "${VERSION}.0"
VIAddVersionKey "ProductName" "Tavernlight"
VIAddVersionKey "FileDescription" "Tavernlight setup"
VIAddVersionKey "ProductVersion" "${VERSION}"
VIAddVersionKey "FileVersion" "${VERSION}"
VIAddVersionKey "LegalCopyright" "Tavernlight"

!define MUI_ICON "tavernlight.ico"
!define MUI_UNICON "tavernlight.ico"
!define MUI_ABORTWARNING
!define MUI_WELCOMEPAGE_TITLE "Tavernlight ${VERSION}"
!define MUI_WELCOMEPAGE_TEXT "Tavernlight is a solo tabletop adventure with an AI Game Master that runs on your own PC.$\r$\n$\r$\nSetup will install the app and put a gold d20 on your desktop. There is nothing else to install: the game brings its own AI when you first open it. Your saves are kept if you are updating.$\r$\n$\r$\nClick Install to continue."
!define MUI_FINISHPAGE_RUN
!define MUI_FINISHPAGE_RUN_TEXT "Start Tavernlight now"
!define MUI_FINISHPAGE_RUN_FUNCTION StartApp

!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "English"

!define UNINST_KEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\Tavernlight"

Function .onInit
  ${IfNot} ${RunningX64}
    MessageBox MB_ICONSTOP "Tavernlight needs 64-bit Windows."
    Abort
  ${EndIf}
FunctionEnd

Function StartApp
  ExecShell "" "$INSTDIR\venv\Scripts\pythonw.exe" '"$INSTDIR\app\launcher.pyw"' SW_SHOWNORMAL
FunctionEnd

Section "Tavernlight" SecMain
  SetOutPath "$INSTDIR"

  ; Close a running copy so its files can be replaced.
  IfFileExists "$INSTDIR\venv\Scripts\pythonw.exe" 0 +3
    DetailPrint "Closing Tavernlight if it is open..."
    nsExec::Exec '"$INSTDIR\venv\Scripts\python.exe" "$INSTDIR\app\launcher.pyw" --stop'
  Sleep 1500

  ; Fresh app files every time; saves (data) and the venv are kept.
  RMDir /r "$INSTDIR\app"
  SetOutPath "$INSTDIR\app"
  File /r "${STAGE}\*.*"

  ; The game's own Python. An environment that was made with another one goes on with that.
  SetOutPath "$INSTDIR\python"
  File /r "${PYTHON}\*.*"
  SetOutPath "$INSTDIR"

  DetailPrint "Setting the table. This takes a minute or two."
  SetDetailsView show
  nsExec::ExecToLog '"$INSTDIR\python\python.exe" -I -X utf8 -u "$INSTDIR\app\desktop\setup.py" "$INSTDIR"'
  Pop $0
  ${If} $0 != 0
    MessageBox MB_ICONSTOP "Setup did not finish (code $0). What went wrong is in $INSTDIR\data\logs\setup.log. You can run setup again at any time."
    Abort
  ${EndIf}

  ; Shortcuts: pythonw.exe runs the launcher with no console window.
  CreateShortCut "$DESKTOP\Tavernlight.lnk" "$INSTDIR\venv\Scripts\pythonw.exe" '"$INSTDIR\app\launcher.pyw"' "$INSTDIR\app\desktop\tavernlight.ico" 0 SW_SHOWNORMAL "" "Play Tavernlight"
  CreateDirectory "$SMPROGRAMS\Tavernlight"
  CreateShortCut "$SMPROGRAMS\Tavernlight\Tavernlight.lnk" "$INSTDIR\venv\Scripts\pythonw.exe" '"$INSTDIR\app\launcher.pyw"' "$INSTDIR\app\desktop\tavernlight.ico" 0 SW_SHOWNORMAL "" "Play Tavernlight"
  CreateShortCut "$SMPROGRAMS\Tavernlight\Stop Tavernlight.lnk" "$INSTDIR\venv\Scripts\pythonw.exe" '"$INSTDIR\app\launcher.pyw" --stop' "$INSTDIR\app\desktop\tavernlight.ico" 0 SW_SHOWNORMAL "" "Close Tavernlight"
  CreateShortCut "$SMPROGRAMS\Tavernlight\Uninstall Tavernlight.lnk" "$INSTDIR\Uninstall Tavernlight.exe"

  WriteUninstaller "$INSTDIR\Uninstall Tavernlight.exe"
  WriteRegStr HKCU "${UNINST_KEY}" "DisplayName" "Tavernlight"
  WriteRegStr HKCU "${UNINST_KEY}" "DisplayVersion" "${VERSION}"
  WriteRegStr HKCU "${UNINST_KEY}" "Publisher" "Tavernlight"
  WriteRegStr HKCU "${UNINST_KEY}" "DisplayIcon" "$INSTDIR\app\desktop\tavernlight.ico"
  WriteRegStr HKCU "${UNINST_KEY}" "InstallLocation" "$INSTDIR"
  WriteRegStr HKCU "${UNINST_KEY}" "UninstallString" '"$INSTDIR\Uninstall Tavernlight.exe"'
  WriteRegDWORD HKCU "${UNINST_KEY}" "NoModify" 1
  WriteRegDWORD HKCU "${UNINST_KEY}" "NoRepair" 1
SectionEnd

Section "Uninstall"
  nsExec::Exec '"$INSTDIR\venv\Scripts\python.exe" "$INSTDIR\app\launcher.pyw" --stop'
  Sleep 1500
  Delete "$DESKTOP\Tavernlight.lnk"
  RMDir /r "$SMPROGRAMS\Tavernlight"
  RMDir /r "$INSTDIR\app"
  RMDir /r "$INSTDIR\venv"
  RMDir /r "$INSTDIR\python"
  RMDir /r "$INSTDIR\updater"
  RMDir /r "$INSTDIR\storyteller"
  Delete "$INSTDIR\Uninstall Tavernlight.exe"
  DeleteRegKey HKCU "${UNINST_KEY}"
  MessageBox MB_YESNO|MB_ICONQUESTION|MB_DEFBUTTON2 "Also delete your Tavernlight saves and settings?$\r$\n$\r$\n(Your Obsidian vault in Documents is never deleted.)" IDNO keep
    RMDir /r "$INSTDIR\data"
  keep:
  RMDir "$INSTDIR"
SectionEnd
