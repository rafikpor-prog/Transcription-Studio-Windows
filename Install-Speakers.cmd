@echo off
cd /d "%~dp0"
py -3.12 -m venv .venv-speakers
if errorlevel 1 exit /b 1
.venv-speakers\Scripts\python.exe -m pip install -r requirements-speakers.txt
if errorlevel 1 exit /b 1
echo Install complete. See STAGE8.md for local model configuration.
