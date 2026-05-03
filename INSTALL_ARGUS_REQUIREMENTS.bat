@echo off
cd /d %~dp0
where py >nul 2>nul
if %errorlevel%==0 (
    py -3 -m pip install -r requirements.txt
) else (
    python -m pip install -r requirements.txt
)
echo.
echo Done. Now double click START_ARGUS_APP.bat
pause
