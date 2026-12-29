@echo off
cd /d "%~dp0"
ifort /nologo /stand:f08 /warn:all /check:all body60.f90 verify60.f90 /exe:verify60.exe
if errorlevel 1 exit /b 1
verify60.exe
if errorlevel 1 exit /b 1
ifort /nologo /stand:f08 /warn:all /check:all body60.f90 verify_init_precision.f90 /exe:verify_init_precision.exe
if errorlevel 1 exit /b 1
verify_init_precision.exe
