@echo off
rem hh-snpr: first-time setup. Safe to run again: your files are never overwritten.
title hh-snpr: setup
chcp 65001 >nul
cd /d "%~dp0"

set "BASE=py -3"
%BASE% --version >nul 2>&1 || set "BASE=python"
%BASE% -c "import sys; sys.exit(sys.version_info < (3, 11))" >nul 2>&1
if errorlevel 1 (
    echo [!] Нужен Python 3.11 или новее: https://www.python.org/downloads/
    echo     При установке отметьте "Add python.exe to PATH", затем запустите этот файл снова.
    goto end
)

if not exist ".venv\Scripts\python.exe" (
    echo Создаю окружение...
    %BASE% -m venv .venv
)
echo Устанавливаю библиотеки, это займёт пару минут...
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 (
    echo [!] Библиотеки не установились. Проверьте интернет и запустите этот файл снова.
    goto end
)

if not exist data mkdir data
if not exist ".env" copy ".env.example" ".env" >nul
if not exist "profile.md" copy "examples\profile.md" "profile.md" >nul
if not exist "letter_style.md" copy "examples\letter_style.md" "letter_style.md" >nul
if not exist "snpr\config.local.toml" copy "examples\config.local.toml" "snpr\config.local.toml" >nul

echo.
echo Готово. Что осталось заполнить:
echo.
".venv\Scripts\python.exe" -X utf8 -m snpr check

:end
echo.
pause
