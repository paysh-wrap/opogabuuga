@echo off
REM Double-click to install AnkhReflect for NinjaTrader 8 (no admin needed). Keeps this window open at the end.
setlocal
title AnkhReflect setup
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0Install-AnkhReflect.ps1" %*
set RC=%ERRORLEVEL%
echo.
if "%RC%"=="0" (echo Setup finished: PASS) else (echo Setup finished with exit code %RC%. Read the FAIL line above.)
echo.
pause
exit /b %RC%
