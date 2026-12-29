@echo off
setlocal
if "%~1"=="" (
  py -3.9 "%~dp0replace_dyr.py"
) else (
  py -3.9 "%~dp0replace_dyr.py" "%~f1"
)
if errorlevel 1 echo Conversion stopped. Inspect the error above.
pause
