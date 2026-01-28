@echo off
REM SafeMode Agent - Windows Service Installer
REM Run as Administrator

echo ============================================================
echo SafeMode Ransomware Protection - Installer
echo ============================================================
echo.

REM Check for Administrator privileges
net session >nul 2>&1
if %errorLevel% neq 0 (
    echo ERROR: This script must be run as Administrator!
    echo.
    echo Right-click this file and select "Run as administrator"
    echo.
    pause
    exit /b 1
)

echo [1/5] Checking Python installation...
python --version >nul 2>&1
if %errorLevel% neq 0 (
    echo ERROR: Python not found!
    echo Please install Python 3.11+ from python.org
    echo.
    pause
    exit /b 1
)
echo     Python found: OK
echo.

echo [2/5] Installing dependencies...
cd /d "%~dp0.."
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
if %errorLevel% neq 0 (
    echo ERROR: Failed to install dependencies
    pause
    exit /b 1
)
echo     Dependencies installed: OK
echo.

echo [3/5] Creating Windows Service...

REM Get absolute paths
set AGENT_DIR=%~dp0..
set PYTHON_EXE=%SystemRoot%\py.exe
if not exist "%PYTHON_EXE%" (
    for /f "tokens=*" %%i in ('where python') do set PYTHON_EXE=%%i
)

REM Use pythonw.exe for silent execution
set PYTHONW_EXE=%PYTHON_EXE:python.exe=pythonw.exe%
if not exist "%PYTHONW_EXE%" (
    set PYTHONW_EXE=%PYTHON_EXE%
)

REM Create service with sc.exe
sc create SafeMode binPath= "\"%PYTHONW_EXE%\" \"%AGENT_DIR%\agent.py\"" start= auto DisplayName= "SafeMode Ransomware Protection"
if %errorLevel% neq 0 (
    echo ERROR: Failed to create service
    echo Make sure no existing SafeMode service exists
    echo Run uninstall.bat first if needed
    pause
    exit /b 1
)
echo     Service created: OK
echo.

echo [4/5] Configuring service recovery...
sc failure SafeMode reset= 86400 actions= restart/60000/restart/60000/restart/60000
sc description SafeMode "Detects and stops ransomware attacks using honeypot files before encryption occurs"
echo     Recovery configured: OK
echo.

echo [5/5] Starting service...
sc start SafeMode
if %errorLevel% neq 0 (
    echo WARNING: Service created but failed to start
    echo You may need to start it manually from services.msc
    echo.
    pause
    exit /b 1
)
echo     Service started: OK
echo.

echo ============================================================
echo Installation Complete!
echo ============================================================
echo.
echo SafeMode is now protecting your system:
echo   - Honeypot files deployed to Desktop and Documents
echo   - Monitoring for ransomware activity
echo   - Service runs automatically on startup
echo.
echo To verify status: sc query SafeMode
echo To stop service:   sc stop SafeMode
echo To uninstall:      Run uninstall.bat as Administrator
echo.
echo Check agent.log for activity logs
echo.
pause
