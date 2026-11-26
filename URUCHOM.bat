@echo off
setlocal
call "%~dp0START_PYTHON.bat" "main.py"
set "RESULT=%errorlevel%"
if not "%RESULT%"=="0" pause
exit /b %RESULT%
