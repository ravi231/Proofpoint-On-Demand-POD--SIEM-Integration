@echo off
sc query PodLiveStream
echo.
echo --- last 20 lines of service-stdout.log ---
if exist "%~dp0logs\service-stdout.log" powershell -NoProfile -Command "Get-Content '%~dp0logs\service-stdout.log' -Tail 20"
echo.
echo --- last 20 lines of error.log ---
if exist "%~dp0logs\error.log" powershell -NoProfile -Command "Get-Content '%~dp0logs\error.log' -Tail 20"
