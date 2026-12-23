@echo off
cd /d "%~dp0"
.venv\Scripts\python -m voicebridge %*
if errorlevel 1 pause
