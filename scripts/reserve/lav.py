# lav.py FOLDER HELPER: writes the file to double-click on and the small texts. HELPER is who the owner is told to write to.
import pathlib, sys
D, WHO = pathlib.Path(sys.argv[1]), sys.argv[2]
F = D / "Filer"
F.mkdir(parents=True, exist_ok=True)
CMD = r'''@echo off
setlocal
title Blood Mail
chcp 65001 >nul
set "HER=%~dp0Filer"
set "S=%SystemRoot%\System32"
if not exist "%HER%\skift.py" goto mappe
rem The Python from the shop of Windows writes in another place, so it is passed over.
set "PY="
for /f "delims=" %%p in ('%S%\where.exe python 2^>nul ^| %S%\find.exe /v /i "WindowsApps"') do if not defined PY set "PY=%%p"
if not defined PY for /d %%d in ("%LOCALAPPDATA%\Programs\Python\Python3*" "%ProgramFiles%\Python3*") do if exist "%%~d\python.exe" set "PY=%%~d\python.exe"
if not defined PY goto python
"%PY%" -I -X utf8 "%HER%\skift.py"
if not "%errorlevel%"=="0" goto galt
exit /b 0

:mappe
echo.
echo   Mappen "Filer" mangler. Den skal ligge ved siden af denne fil.
echo   Intet er rettet i Blood Mail.
goto slut

:python
type "%HER%\mangler-python.txt"
goto slut

:galt
type "%HER%\uventet.txt"

:slut
echo.
echo   Tryk en tast for at lukke dette vindue.
pause >nul
exit /b 1
'''


def text(name, s):
    with open(F / name, "w", encoding="utf-8", newline="\r\n") as f: f.write(s.replace("{who}", WHO))


with open(D / "Installer Blood Mail.cmd", "w", encoding="ascii", newline="\r\n") as f: f.write(CMD)
text("hvem.txt", "{who}\n")
text("mangler-python.txt", '''
  Der mangler et hjælpeprogram på denne pc, så jeg kan ikke gå i gang.
  Intet er ændret, og Blood Mail virker, som den plejer.

  Skriv til {who}: "Python mangler".
''')
text("uventet.txt", '''
  Der skete noget uventet, så jeg stoppede. Din post er ikke slettet.

  Dobbeltklik på filen igen. Så ser den efter, hvor langt den nåede,
  og rydder selv op. Hjælper det ikke, så skriv til {who}.
''')
