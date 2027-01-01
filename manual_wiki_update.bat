@echo off
rem ==============================================================
rem  Manual local HuijiWiki (sat.huijiwiki.com) updater UI.
rem  Pure ASCII + CRLF only (cmd.exe OEM codepage safe).
rem ==============================================================
setlocal EnableExtensions
chcp 65001 >nul 2>nul
set PYTHONUTF8=1
cd /d "%~dp0"

set "PYEXE="
for %%P in (
  "C:\Users\t2007\.workbuddy\binaries\python\versions\3.13.12\python.exe"
  "C:\Users\t2007\.workbuddy\binaries\python\envs\default\Scripts\python.exe"
  "C:\Python313\python.exe"
  "C:\Python312\python.exe"
) do (
  if not defined PYEXE if exist %%P (
    %%~P -c "import sys" >nul 2>nul && set "PYEXE=%%~P"
  )
)
if not defined PYEXE (
  for %%P in (python.exe) do set "PYEXE=%%~$PATH:P"
)
if not defined PYEXE (
  echo [ERROR] python interpreter not found.
  pause
  exit /b 1
)

echo Using: %PYEXE%
"%PYEXE%" -X utf8 manual_wiki_update.py %*
echo.
if "%~1"=="" pause
endlocal
