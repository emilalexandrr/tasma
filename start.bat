@echo off
rem Installs what is needed on first use, then opens Tasma. Requires Python 3.9 or newer.
cd /d "%~dp0"
if exist .venv\ready goto run
set PY=py -3
%PY% --version >nul 2>&1 || set PY=python
%PY% -c "import sys; sys.exit(sys.version_info < (3, 9))" >nul 2>&1
if errorlevel 1 (
  echo Tasma requires Python 3.9 or newer. It is available at https://www.python.org/downloads/
  pause
  exit /b 1
)
echo Installing, first time only, usually under a minute...
%PY% -m venv .venv || exit /b 1
.venv\Scripts\python -m pip install -q --disable-pip-version-check -r requirements.txt || exit /b 1
echo ok> .venv\ready
:run
.venv\Scripts\python run_demo.py %*
