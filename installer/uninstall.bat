@echo off
REM SafeMode Agent - Windows Service Uninstaller
REM Run as Administrator

echo ============================================================
echo SafeMode Ransomware Protection - Uninstaller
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

echo [1/3] Stopping SafeMode service...
sc stop SafeMode
if %errorLevel% neq 0 (
    echo     Service not running or already stopped
) else (
    echo     Service stopped: OK
    timeout /t 2 /nobreak >nul
)
echo.

echo [2/3] Removing SafeMode service...
sc delete SafeMode
if %errorLevel% neq 0 (
    echo ERROR: Failed to remove service
    echo Service may not exist
    pause
    exit /b 1
)
echo     Service removed: OK
echo.

echo [3/3] Cleanup options...
echo.
echo NOTE: Honeypot files are still on your Desktop/Documents
echo.
set /p REMOVE_HONEYPOTS="Remove honeypot files? (y/n): "
if /i "%REMOVE_HONEYPOTS%"=="y" (
    echo Removing honeypot files...
    
    del /q "%USERPROFILE%\Desktop\Passwords.txt" 2>nul
    del /q "%USERPROFILE%\Desktop\Financial_Report.xlsx" 2>nul
    del /q "%USERPROFILE%\Desktop\Project_Backup.zip" 2>nul
    del /q "%USERPROFILE%\Documents\Passwords.txt" 2>nul
    del /q "%USERPROFILE%\Documents\Financial_Report.xlsx" 2>nul
    del /q "%USERPROFILE%\Documents\Customers.db" 2>nul
    
    echo     Honeypot files removed: OK
) else (
    echo     Honeypot files kept (manual removal required)
)
echo.

echo ============================================================
echo Uninstallation Complete!
echo ============================================================
echo.
echo SafeMode service has been removed from your system.
echo.
echo To reinstall: Run install.bat as Administrator
echo.
pause
