@echo off
REM Uninstall the Pod-LiveStream Windows service. Run from elevated prompt.

setlocal
cd /d "%~dp0"

sc query PodLiveStream >nul 2>&1
if not %ERRORLEVEL%==0 (
    echo [INFO] Service 'PodLiveStream' is not installed.
    exit /b 0
)

echo [INFO] Stopping PodLiveStream...
net stop PodLiveStream 2>nul

py service.py remove
if errorlevel 1 (
    echo [WARN] pywin32 remove failed — falling back to sc delete.
    sc delete PodLiveStream
)

echo [OK] Service 'PodLiveStream' removed.
endlocal
