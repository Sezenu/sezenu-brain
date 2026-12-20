@echo off
setlocal
cd /d "%~dp0" || exit /b 1
where py.exe >nul 2>&1
if errorlevel 1 goto python
py -3 -I -c "import sys;sys.exit(sys.version_info < (3,11))" >nul 2>&1
if errorlevel 1 goto python
py -3 -B -X utf8 start.py install
goto finish
:python
python -I -c "import sys;sys.exit(sys.version_info < (3,11))" >nul 2>&1
if errorlevel 1 goto missing
python -B -X utf8 start.py install
goto finish
:missing
echo Python 3.11 or newer is required. See PLATFORMS.md.
pause
exit /b 2
:finish
set "result=%errorlevel%"
pause
exit /b %result%
