@echo off
cd /d "%~dp0"
rem Keep downloads and temporary files off the C: drive.
set "PIP_CACHE_DIR=%~dp0.cache\pip"
if not exist "%~dp0.tmp" mkdir "%~dp0.tmp"
set "TEMP=%~dp0.tmp"
set "TMP=%~dp0.tmp"
if not exist .venv python -m venv .venv || goto :fail
.venv\Scripts\python -m pip install -r requirements.txt || goto :fail
if not exist .env copy .env.example .env >nul
echo.
echo Setup finished. Put your Sarvam key in .env, then run run.bat
exit /b 0
:fail
echo Setup failed. See the message above.
exit /b 1
