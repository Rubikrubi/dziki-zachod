@echo off
setlocal
call "%~dp0START_PYTHON.bat" "generator_poziomow.py"
set "RESULT=%errorlevel%"
if not "%RESULT%"=="0" pause
exit /b %RESULT%
