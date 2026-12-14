@echo off
setlocal EnableExtensions
cd /d "%~dp0"

set "PYTHON=.venv\Scripts\python.exe"
if not exist "%PYTHON%" (
    echo The virtual environment is missing. Run build.bat first.
    goto :error
)

echo Running the standard build first (tests, one-file EXE, one-folder bundle)...
call build.bat
if errorlevel 1 goto :error

set "ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if not exist "%ISCC%" set "ISCC=%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe"
if not exist "%ISCC%" set "ISCC=%ProgramFiles%\Inno Setup 6\ISCC.exe"

if not exist "%ISCC%" (
    echo.
    echo Inno Setup 6 was not found.
    echo Install it with:
    echo   winget install --id JRSoftware.InnoSetup --exact
    echo Then run this script again.
    goto :error
)

if not exist "dist\BlackjackAssistantOnedir\BlackjackAssistantOnedir.exe" (
    echo The PyInstaller one-folder bundle is missing.
    goto :error
)

echo Compiling the Windows installer...
"%ISCC%" /Qp installer\BlackjackAssistant.iss
if errorlevel 1 goto :error

echo Packaging portable one-folder and source archives...
"%PYTHON%" tools\package_release.py
if errorlevel 1 goto :error

echo.
echo Installer build complete:
echo   dist\BlackjackAssistant.exe
echo   dist\BlackjackAssistant-Setup.exe
echo   dist\BlackjackAssistant-Windows-x64.zip
echo   dist\BlackjackAssistant-Source.zip
exit /b 0

:error
echo.
echo INSTALLER BUILD FAILED.
exit /b 1
