@echo off
rem hh-snpr: what is still missing in the settings.
title hh-snpr: check
chcp 65001 >nul
cd /d "%~dp0"
".venv\Scripts\python.exe" -X utf8 -m snpr check
echo.
pause
