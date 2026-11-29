@echo off
cd /d "%~dp0"
py -3 -m pip install pyinstaller
if errorlevel 1 exit /b 1
py -3 -m PyInstaller --noconfirm --clean --onefile --name WebMisja-Transcription-Studio audio_engine.py
if errorlevel 1 exit /b 1
echo EXE: dist\WebMisja-Transcription-Studio.exe
