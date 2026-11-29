@echo off
cd /d "%~dp0"
call Build-EXE.cmd
if errorlevel 1 exit /b 1
where ffmpeg >nul 2>nul || exit /b 1
where ffprobe >nul 2>nul || exit /b 1
for %%F in (ffmpeg.exe ffprobe.exe) do for /f "delims=" %%P in ('where %%F') do copy /y "%%P" "dist\WebMisja-Transcription-Studio\%%F" >nul
set "ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if not exist "%ISCC%" (
 winget install --id JRSoftware.InnoSetup --exact
 if errorlevel 1 exit /b 1
)
if not exist "%ISCC%" exit /b 1
"%ISCC%" installer\Studio.iss
exit /b %ERRORLEVEL%
