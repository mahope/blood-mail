@echo off
if not "%COMPUTERNAME%"=="DISPOSABLE" exit /b 1
if exist "%USERPROFILE%\bm4" (set S=old) else (set S=update)
if exist %~dp0large.txt set S=large
if exist %~dp0lost.txt set S=lost
rem First the disks have to have their letters and rights. When they do not get them in time, nothing is tried.
powershell -NoProfile -ExecutionPolicy Bypass -File %~dp0disks.ps1 -Wait
if not errorlevel 1 powershell -NoProfile -ExecutionPolicy Bypass -File %~dp0%S%.ps1
rem The scripts turn the machine off themselves. This is for one that ended in another way.
shutdown /s /f /t 60
