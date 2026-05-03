# ARGUS Core V1 Local Run Guide

## 1. Install

```bash
cd ARGUS_Core_V1
python -m venv .venv
.venv\Scriptsctivate
pip install -r requirements.txt
```

## 2. Run first scan

```bash
python -m argus_core.cli scan --source demo --limit 25 --export
```

## 3. Run API

```bash
uvicorn argus_core.api.main:app --reload --port 8000
```

Then open `/docs` in browser.

## 4. Connect TradingView/tvscreener later

Install the tvscreener package/library in the same environment, then run:

```bash
python -m argus_core.cli scan --source tvscreener --limit 50 --export
```

If it fails, use demo mode first and we will adjust the adapter to the exact tvscreener build.
