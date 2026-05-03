@echo off
cd /d %~dp0
uvicorn argus_core.api.main:app --reload --port 8000
pause
