@echo off
where py >nul 2>nul || (echo Run Install.cmd first & pause & exit /b 1)
py -3 "%~dp0studio.py" %*
set "RC=%ERRORLEVEL%"
pause
exit /b %RC%
