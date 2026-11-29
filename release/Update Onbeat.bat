@echo off
title Onbeat update
rem Run a temp copy so the updater can replace the app folder it lives in.
copy /y "%~dp0app\update.ps1" "%TEMP%\onbeat-update.ps1" >nul
powershell -NoProfile -ExecutionPolicy Bypass -File "%TEMP%\onbeat-update.ps1" -Root "%~dp0."
pause
