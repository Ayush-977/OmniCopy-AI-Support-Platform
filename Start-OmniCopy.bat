@echo off
setlocal
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" goto install
where py >nul 2>nul
if errorlevel 1 goto python
py -3.12 -m venv .venv
if not errorlevel 1 goto install
:python
python -m venv .venv
if errorlevel 1 goto failed
:install
echo Preparing OmniCopy. The first run downloads Python packages.
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -r requirements-local.txt
if errorlevel 1 goto failed
echo Starting OmniCopy at http://127.0.0.1:8000
".venv\Scripts\python.exe" run_local.py --open
if errorlevel 1 goto failed
exit /b 0
:failed
echo OmniCopy could not start. Check the error above and use Python 3.12.
pause
exit /b 1
