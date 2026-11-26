@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0" || exit /b 1
set "ENTRY=%~1"
set "RUNTIME="
set "PYTHON_FLAGS="
set "LOCAL_PYTHON=.venv-dziki-zachod\Scripts\python.exe"
set "PYGAME_HIDE_SUPPORT_PROMPT=1"

if not exist "%LOCAL_PYTHON%" goto :find_python
"%LOCAL_PYTHON%" -c "raise SystemExit(__import__('sys').version_info < (3, 11))" >nul 2>nul
if errorlevel 1 goto :find_python
set "RUNTIME=%LOCAL_PYTHON%"
goto :check_dependencies

:find_python
py -3 -c "raise SystemExit(__import__('sys').version_info < (3, 11))" >nul 2>nul
if errorlevel 1 goto :try_python
set "RUNTIME=py"
set "PYTHON_FLAGS=-3"
goto :check_dependencies

:try_python
python -c "raise SystemExit(__import__('sys').version_info < (3, 11))" >nul 2>nul
if errorlevel 1 (
    echo Wymagany jest działający Python 3.11 lub nowszy.
    exit /b 1
)
set "RUNTIME=python"

:check_dependencies
"%RUNTIME%" %PYTHON_FLAGS% -c "import pygame; raise SystemExit(not getattr(pygame, 'IS_CE', False) or pygame.version.vernum < (2, 5, 3))" >nul 2>nul
if not errorlevel 1 goto :run
if /i "%RUNTIME%"=="%LOCAL_PYTHON%" goto :install
"%RUNTIME%" %PYTHON_FLAGS% -m venv ".venv-dziki-zachod"
if errorlevel 1 (
    echo Nie udało się utworzyć środowiska Pythona dla gry.
    exit /b 1
)

:install
"%LOCAL_PYTHON%" -m pip install --force-reinstall -r requirements.txt
if errorlevel 1 (
    echo Nie udało się przygotować pygame-ce według requirements.txt.
    exit /b 1
)
"%LOCAL_PYTHON%" -c "import pygame; raise SystemExit(not getattr(pygame, 'IS_CE', False) or pygame.version.vernum < (2, 5, 3))" >nul 2>nul
if errorlevel 1 (
    echo pygame-ce nie uruchamia się w lokalnym środowisku gry.
    exit /b 1
)
set "RUNTIME=%LOCAL_PYTHON%"
set "PYTHON_FLAGS="

:run
"%RUNTIME%" %PYTHON_FLAGS% "%ENTRY%"
exit /b %errorlevel%
