@echo off
if not "%COMPUTERNAME%"=="DISPOSABLE" exit /b 1
rem First the disks have to have their letters and rights. When they do not get them in time, nothing is tried.
powershell -NoProfile -ExecutionPolicy Bypass -File %~dp0disks.ps1 -Wait
if not errorlevel 1 powershell -NoProfile -ExecutionPolicy Bypass -File %~dp0guest.ps1
rem The script turns the machine off itself. This is for one that ended in another way.
shutdown /s /f /t 60
