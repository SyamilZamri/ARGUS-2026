@echo off
title ARGUS V9 Strategy Lab
cd /d "%~dp0"

echo ========================================
echo  ARGUS V9 Strategy Lab
echo ========================================
echo.

if not exist .venv\Scripts\activate.bat (
    echo Virtual environment not found. Creating .venv...
    python -m venv .venv
)

call .venv\Scripts\activate.bat

echo Installing requirements if needed...
pip install -r requirements.txt

echo.
echo Starting ARGUS V9 Strategy Lab...
echo Open: http://127.0.0.1:8000/v9
echo.
start http://127.0.0.1:8000/v9
uvicorn argus_core.api.v9_strategy_lab_api:app --reload --host 127.0.0.1 --port 8000

pause
