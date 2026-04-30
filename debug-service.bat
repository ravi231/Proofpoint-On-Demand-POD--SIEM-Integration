@echo off
REM Run the service in DEBUG mode (foreground, prints to console).
REM Great for diagnosing start-up crashes without touching the Service Manager.
setlocal
cd /d "%~dp0"
py service.py debug
endlocal
