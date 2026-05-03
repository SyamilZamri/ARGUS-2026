@echo off
cd /d %~dp0
where py >nul 2>nul
if %errorlevel%==0 (
    py -3 scripts\argus_app_launcher.py
) else (
    python scripts\argus_app_launcher.py
)
pause
