Unicode true
RequestExecutionLevel user
!include "MUI2.nsh"
!include "x64.nsh"
!include "FileFunc.nsh"

!ifndef APP_VERSION
  !error "APP_VERSION must be defined"
!endif
!if "${APP_ARCH}" == "arm64"
  !define NATIVE_MACHINE 43620
!else if "${APP_ARCH}" == "x64"
  !define NATIVE_MACHINE 34404
!else
  !error "APP_ARCH must be x64 or arm64"
!endif
!ifndef SOURCE_DIR
  !error "SOURCE_DIR must be defined"
!endif
!ifndef OUTPUT_EXE
  !error "OUTPUT_EXE must be defined"
!endif
!ifndef ICON_FILE
  !error "ICON_FILE must be defined"
!endif

!define APP_NAME "Scriptorium Studio"
!define UNINSTALL_KEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\ScriptoriumStudio"

Name "${APP_NAME} ${APP_VERSION}"
OutFile "${OUTPUT_EXE}"
InstallDir "$LOCALAPPDATA\Programs\Scriptorium Studio"
InstallDirRegKey HKCU "${UNINSTALL_KEY}" "InstallLocation"
BrandingText "Scriptorium ${APP_VERSION} Studio"
SetCompressor /SOLID lzma
SetCompressorDictSize 32

Icon "${ICON_FILE}"
UninstallIcon "${ICON_FILE}"
!define MUI_ICON "${ICON_FILE}"
!define MUI_UNICON "${ICON_FILE}"
!define MUI_ABORTWARNING
!define MUI_FINISHPAGE_RUN "$INSTDIR\Scriptorium Studio.exe"
!define MUI_FINISHPAGE_RUN_TEXT "$(LaunchText)"

!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES

!insertmacro MUI_LANGUAGE "English"
!insertmacro MUI_LANGUAGE "SimpChinese"

LangString LaunchText ${LANG_ENGLISH} "Launch Scriptorium Studio"
LangString LaunchText ${LANG_SIMPCHINESE} "启动 Scriptorium Studio"
LangString X64Only ${LANG_ENGLISH} "This installer requires Windows ${APP_ARCH}."
LangString X64Only ${LANG_SIMPCHINESE} "此安装包需要 Windows ${APP_ARCH} 系统。"
LangString VerifyFailed ${LANG_ENGLISH} "Installation self-check failed (exit $0). Please try installing to the default path (%LOCALAPPDATA%\Programs\Scriptorium Studio) or add a Windows Defender exclusion for the folder."
LangString VerifyFailed ${LANG_SIMPCHINESE} "安装自检未通过（退出码 $0）。请尝试安装到默认目录（%LOCALAPPDATA%\Programs\Scriptorium Studio），或将该目录加入 Defender 排除项后重试。"

Function .onInit
  ${GetNativeMachineArchitecture} $1
  ${If} $1 != ${NATIVE_MACHINE}
    MessageBox MB_ICONSTOP "$(X64Only)" /SD IDOK
    SetErrorLevel 43
    Abort
  ${EndIf}
FunctionEnd

Section "Install"
  SetShellVarContext current
  SetOutPath "$INSTDIR"

  ; Proactive ACL guard for custom folders carrying specific AppContainer SIDs.
  nsExec::ExecToLog 'icacls "$INSTDIR" /grant "*S-1-15-2-1:(OI)(CI)(RX)"'

  File /r "${SOURCE_DIR}\*.*"

  ; Re-verify the local loopback host boots cleanly before registering shortcuts.
  ExecWait '"$INSTDIR\Scriptorium Studio.exe" --verify-install' $0
  ${If} $0 != 0
    MessageBox MB_ICONSTOP "$(VerifyFailed)" /SD IDOK
    SetErrorLevel 42
    Abort
  ${EndIf}

  WriteUninstaller "$INSTDIR\Uninstall.exe"
  ${GetParameters} $0
  ${GetOptions} $0 "/SmokeOnly" $1
  ${IfNot} ${Errors}
    Goto installDone
  ${EndIf}

  CreateDirectory "$SMPROGRAMS\${APP_NAME}"
  CreateShortCut "$SMPROGRAMS\${APP_NAME}\${APP_NAME}.lnk" "$INSTDIR\Scriptorium Studio.exe" "" "$INSTDIR\Scriptorium Studio.exe"
  CreateShortCut "$SMPROGRAMS\${APP_NAME}\Uninstall ${APP_NAME}.lnk" "$INSTDIR\Uninstall.exe"
  CreateShortCut "$DESKTOP\${APP_NAME}.lnk" "$INSTDIR\Scriptorium Studio.exe" "" "$INSTDIR\Scriptorium Studio.exe"

  WriteRegStr HKCU "${UNINSTALL_KEY}" "DisplayName" "${APP_NAME}"
  WriteRegStr HKCU "${UNINSTALL_KEY}" "DisplayVersion" "${APP_VERSION}"
  WriteRegStr HKCU "${UNINSTALL_KEY}" "Publisher" "Scriptorium Contributors"
  WriteRegStr HKCU "${UNINSTALL_KEY}" "InstallLocation" "$INSTDIR"
  WriteRegStr HKCU "${UNINSTALL_KEY}" "DisplayIcon" "$INSTDIR\Scriptorium Studio.exe"
  WriteRegStr HKCU "${UNINSTALL_KEY}" "UninstallString" '"$INSTDIR\Uninstall.exe"'
  WriteRegDWORD HKCU "${UNINSTALL_KEY}" "NoModify" 1
  WriteRegDWORD HKCU "${UNINSTALL_KEY}" "NoRepair" 1
  installDone:
SectionEnd

Section "Uninstall"
  SetShellVarContext current
  SetOutPath "$TEMP"
  ${GetParameters} $0
  ${GetOptions} $0 "/SmokeOnly" $1
  ${IfNot} ${Errors}
    Goto removeFiles
  ${EndIf}
  Delete "$DESKTOP\${APP_NAME}.lnk"
  Delete "$SMPROGRAMS\${APP_NAME}\${APP_NAME}.lnk"
  Delete "$SMPROGRAMS\${APP_NAME}\Uninstall ${APP_NAME}.lnk"
  RMDir "$SMPROGRAMS\${APP_NAME}"
  DeleteRegKey HKCU "${UNINSTALL_KEY}"
  removeFiles:
  RMDir /r "$INSTDIR\host"
  RMDir /r "$INSTDIR\bin"
  RMDir /r "$INSTDIR\studio-dist"
  Delete "$INSTDIR\Scriptorium Studio.exe"
  Delete "$INSTDIR\README-QUICKSTART.txt"
  Delete "$INSTDIR\Uninstall.exe"
  RMDir "$INSTDIR"
SectionEnd
