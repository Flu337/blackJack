@echo off
setlocal EnableExtensions
cd /d "%~dp0"

set "BOOTSTRAP=python"
where python >nul 2>nul
if errorlevel 1 set "BOOTSTRAP=py -3.12"

if not exist ".venv\Scripts\python.exe" (
    echo Creating virtual environment...
    %BOOTSTRAP% -m venv .venv
    if errorlevel 1 goto :error
)

set "PYTHON=.venv\Scripts\python.exe"

echo Installing dependencies...
"%PYTHON%" -m pip install --upgrade pip
if errorlevel 1 goto :error
"%PYTHON%" -m pip install -r requirements.txt
if errorlevel 1 goto :error

echo Running test suite...
"%PYTHON%" -m pytest -q
if errorlevel 1 goto :error

echo Building onefile EXE...
if exist build rmdir /s /q build
if exist dist rmdir /s /q dist
"%PYTHON%" -m PyInstaller --noconfirm --clean --onefile --windowed ^
    --name BlackjackAssistant ^
    --icon assets\app.ico ^
    --version-file installer\version_info.txt ^
    --add-data "assets;assets" ^
    --add-data "i18n;i18n" ^
    --hidden-import mss ^
    --hidden-import cv2 ^
    main.py
if errorlevel 1 goto :error

echo Building onedir distribution...
"%PYTHON%" -m PyInstaller --noconfirm --clean --onedir --windowed ^
    --name BlackjackAssistantOnedir ^
    --icon assets\app.ico ^
    --version-file installer\version_info.txt ^
    --add-data "assets;assets" ^
    --add-data "i18n;i18n" ^
    --hidden-import mss ^
    --hidden-import cv2 ^
    main.py
if errorlevel 1 goto :error

echo.
echo Build complete:
echo   dist\BlackjackAssistant.exe
echo   dist\BlackjackAssistantOnedir\BlackjackAssistantOnedir.exe
exit /b 0

:error
echo.
echo BUILD FAILED.
exit /b 1
