@echo off
if not "%COMPUTERNAME%"=="DISPOSABLE" exit /b 1
if exist "%USERPROFILE%\bm4" (set S=old) else (set S=update)
powershell -NoProfile -ExecutionPolicy Bypass -File %~dp0%S%.ps1
