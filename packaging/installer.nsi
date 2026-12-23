; The installer. With PARTS, a folder with fetch.py and its list, it is the small one: it brings only Python and the bot
; along and downloads the libraries while it runs. It is also the update: what is there already stays, settings too.
Unicode true
!include MUI2.nsh
!define KEYS "Software\Microsoft\Windows\CurrentVersion\Uninstall"
!define KEY "${KEYS}\${FILE}"
!define BEFORE "$LOCALAPPDATA\Programs\ClashFarmBot"
Name "${NAME} ${VERSION}"
OutFile "${OUT}"
InstallDir "$LOCALAPPDATA\Programs\${FILE}"
RequestExecutionLevel user
SetCompressor /SOLID lzma
!ifdef PARTS
  ShowInstDetails show
!endif
!define MUI_ICON "${SRC}\app\cocfarm\icon.ico"
!define MUI_UNICON "${SRC}\app\cocfarm\icon.ico"
!define MUI_WELCOMEFINISHPAGE_BITMAP "${__FILEDIR__}\side.bmp"
!define MUI_FINISHPAGE_RUN "$INSTDIR\${NAME}.exe"
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "English"

; The shortcuts carry the version in their name, so each version replaces those of the one before.
!macro RemoveShortcuts FOLDER
  Delete "${FOLDER}\${NAME}.lnk"
  Delete "${FOLDER}\${NAME} ?.?*.lnk"
!macroend

!macro CreateShortcuts FOLDER
  !insertmacro RemoveShortcuts "${FOLDER}"
  CreateShortCut "${FOLDER}\${NAME} ${VERSION}.lnk" "$INSTDIR\${NAME}.exe"
!macroend

!macro RemoveFiles
  RMDir /r "$INSTDIR\app"
  RMDir /r "$INSTDIR\Lib"
  RMDir /r "$INSTDIR\DLLs"
  Delete "$INSTDIR\*.dll"
  Delete "$INSTDIR\LICENSE*.txt"
  Delete "$INSTDIR\python313._pth"
  Delete "$INSTDIR\python.exe"
  Delete "$INSTDIR\${NAME}.exe"
!macroend

Section
  ; Up to version 1.6 the app was called Clash Farm Bot. The new one takes over its folder, so that the small installer finds
  ; the libraries in it, and copies its settings and its log at the first start.
  IfFileExists "${BEFORE}\Clash Farm Bot.exe" 0 taken
  ClearErrors
  Delete "${BEFORE}\Clash Farm Bot.exe"                 ; the running program keeps it locked
  IfErrors 0 closed
    MessageBox MB_OK|MB_ICONEXCLAMATION "Close Clash Farm Bot first, then run this installer again."
    Abort
  closed:
  IfFileExists "$INSTDIR\*.*" +2
    Rename "${BEFORE}" "$INSTDIR"
  RMDir /r "${BEFORE}"
  Delete "$SMPROGRAMS\Clash Farm Bot*.lnk"
  Delete "$DESKTOP\Clash Farm Bot*.lnk"
  DeleteRegKey HKCU "${KEYS}\ClashFarmBot"
  taken:

  ; the running program keeps its .exe locked
  ClearErrors
  IfFileExists "$INSTDIR\${NAME}.exe" 0 free
  Delete "$INSTDIR\${NAME}.exe"
  IfErrors 0 free
    MessageBox MB_OK|MB_ICONEXCLAMATION "Close ${NAME} first, then run this installer again."
    Abort
  free:
  !ifdef PARTS
    SetDetailsPrint textonly                            ; the list stays free for how far the download is
    RMDir /r "$INSTDIR\Lib"
    RMDir /r "$INSTDIR\DLLs"
    Delete "$INSTDIR\*.dll"
    SetOutPath "$INSTDIR"
    File /r /x app "${SRC}\*"
    InitPluginsDir
    SetOutPath "$PLUGINSDIR"
    File "${PARTS}\*"
    SetOutPath "$INSTDIR"
    download:
    SetDetailsPrint both
    nsExec::ExecToLog '"$INSTDIR\python.exe" -B "$PLUGINSDIR\fetch.py" "$PLUGINSDIR\parts.json" "$INSTDIR\app"'
    Pop $0
    StrCmp $0 "0" complete
      MessageBox MB_RETRYCANCEL|MB_ICONEXCLAMATION "The other parts of ${NAME} could not be downloaded. Check the connection to the internet, then press Retry. It goes on where it stopped." /SD IDCANCEL IDRETRY download
      Abort "Not installed: the other parts could not be downloaded."
    complete:
    SetDetailsPrint textonly
    RMDir /r "$INSTDIR\app\cocfarm"
    SetOutPath "$INSTDIR\app\cocfarm"
    File /r "${SRC}\app\cocfarm\*"
    SetOutPath "$INSTDIR"                               ; the shortcuts start in this folder
    SetDetailsPrint both
    DetailPrint "${NAME} ${VERSION} is installed."
  !else
    !insertmacro RemoveFiles
    SetOutPath "$INSTDIR"
    File /r "${SRC}\*"
  !endif
  WriteUninstaller "$INSTDIR\Uninstall.exe"
  !insertmacro CreateShortcuts "$SMPROGRAMS"
  !insertmacro CreateShortcuts "$DESKTOP"
  WriteRegStr HKCU "${KEY}" "DisplayName" "${NAME}"
  WriteRegStr HKCU "${KEY}" "DisplayVersion" "${VERSION}"
  WriteRegStr HKCU "${KEY}" "DisplayIcon" "$INSTDIR\${NAME}.exe"
  WriteRegStr HKCU "${KEY}" "UninstallString" '"$INSTDIR\Uninstall.exe"'
SectionEnd

Section Uninstall
  !insertmacro RemoveFiles
  Delete "$INSTDIR\Uninstall.exe"
  RMDir "$INSTDIR"
  !insertmacro RemoveShortcuts "$SMPROGRAMS"
  !insertmacro RemoveShortcuts "$DESKTOP"
  DeleteRegKey HKCU "${KEY}"
SectionEnd
