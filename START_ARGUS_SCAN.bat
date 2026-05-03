@echo off
cd /d %~dp0
python -m argus_core.cli scan --source demo --limit 25 --export
pause
