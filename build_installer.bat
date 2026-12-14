@echo off
setlocal EnableExtensions
cd /d "%~dp0"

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

echo.
echo Installer build complete:
echo   dist\BlackjackAssistant.exe
echo   dist\BlackjackAssistant-Setup.exe
exit /b 0

:error
echo.
echo INSTALLER BUILD FAILED.
exit /b 1
