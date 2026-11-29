@echo off
cd /d "%~dp0"
py -3.12 -m venv .venv
if errorlevel 1 exit /b 1
.venv\Scripts\python.exe -m pip install -r requirements-asr.txt -r requirements-gui.txt -r requirements-export.txt pyinstaller
if errorlevel 1 exit /b 1
.venv\Scripts\python.exe -m PyInstaller --noconfirm --clean --onedir --collect-all faster_whisper --collect-all ctranslate2 --collect-all av --name WebMisja-Transcription-Studio desktop.py
if errorlevel 1 exit /b 1
echo EXE: dist\WebMisja-Transcription-Studio\WebMisja-Transcription-Studio.exe
