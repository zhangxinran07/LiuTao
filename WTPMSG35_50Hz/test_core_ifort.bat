@echo off
cd /d "%~dp0"
ifort /nologo /stand:f08 /warn:all /check:all body50.f90 verify50.f90 /exe:verify50.exe
if errorlevel 1 exit /b 1
verify50.exe
if errorlevel 1 exit /b 1
ifort /nologo /stand:f08 /warn:all /check:all body50.f90 verify_init_precision.f90 /exe:verify_init_precision.exe
if errorlevel 1 exit /b 1
verify_init_precision.exe
