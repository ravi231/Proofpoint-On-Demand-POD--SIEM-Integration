@echo off
REM Foreground test run — useful for verifying config before installing as a service.
setlocal
cd /d "%~dp0"

if not exist "config.env" (
    echo [ERROR] config.env not found. Copy config.example.env to config.env and fill in your token.
    exit /b 1
)

py -m pod_live_stream
endlocal
