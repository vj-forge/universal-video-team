@echo off
chcp 65001 >nul
title Install the Universal Video Team
cd /d "%~dp0"
set "PY="
py -3 -c "import sys" >nul 2>nul && set "PY=py -3"
if not defined PY python -c "import sys" >nul 2>nul && set "PY=python"
if not defined PY goto nopython
%PY% -m pip install --user --upgrade -r requirements.txt
if errorlevel 1 goto failed
echo.
%PY% tools\check_setup.py
echo.
echo Open THIS folder in Claude Code and type /setup
pause
exit /b
:nopython
echo Python was not found. Install it from python.org and open this file again.
pause
exit /b 1
:failed
echo Could not install the components. Check the internet and try again.
pause
exit /b 1
