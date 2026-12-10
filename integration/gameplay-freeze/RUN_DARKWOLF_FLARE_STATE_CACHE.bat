@echo off
setlocal DisableDelayedExpansion
if "%~1"=="" (
    "%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -ExecutionPolicy Bypass -File "%~dp0DarkWolf_Freeze.ps1" -FlareChecks state-cache
) else (
    "%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -ExecutionPolicy Bypass -File "%~dp0DarkWolf_Freeze.ps1" -FlareChecks state-cache -HomePath "%~1"
)
set "DW_EXIT=%errorlevel%"
if not "%DW_EXIT%"=="0" pause
exit /b %DW_EXIT%
