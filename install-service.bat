@echo off
REM Install Pod-LiveStream as a Windows service using pywin32 (no NSSM needed).
REM
REM Prerequisites:
REM   1. Python 3.8+ installed and on PATH          (py --version)
REM   2. Dependencies installed                     (install-deps.bat)
REM   3. config.env present in this folder          (copy config.example.env)
REM
REM Run this script from an ELEVATED (Administrator) PowerShell or cmd.

setlocal
cd /d "%~dp0"

if not exist "config.env" (
    echo [ERROR] config.env not found. Copy config.example.env to config.env and fill in your token.
    exit /b 1
)

if not exist "logs" mkdir "logs"

echo [INFO] Registering PodLiveStream service...
py service.py --startup auto install
if errorlevel 1 (
    echo [ERROR] Service install failed. Did you run install-deps.bat first?
    echo         Also confirm you are running this from an ELEVATED prompt.
    exit /b 1
)

REM Configure Service Recovery — restart on crash, wait 10 seconds.
echo [INFO] Configuring auto-restart on failure...
sc failure PodLiveStream reset= 86400 actions= restart/10000/restart/10000/restart/30000
sc failureflag PodLiveStream 1

echo [OK] Service 'PodLiveStream' installed.
echo [INFO] Start it with:  start-service.bat   (or: net start PodLiveStream)
endlocal
