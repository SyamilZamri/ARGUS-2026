from __future__ import annotations
from datetime import datetime, timezone
from pathlib import Path
import json
import sqlite3
from typing import Any

from argus_core.utils.config import PROJECT_ROOT

DB_PATH = PROJECT_ROOT / 'data' / 'db' / 'argus_core_v4.sqlite'

class MLStore:
    def __init__(self, path: str | Path | None = None):
        self.path = Path(path) if path else DB_PATH
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.init_db()

    def _connect(self):
        con = sqlite3.connect(self.path)
        con.row_factory = sqlite3.Row
        return con

    def init_db(self):
        with self._connect() as con:
            con.execute('''CREATE TABLE IF NOT EXISTS ml_predictions(
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at TEXT NOT NULL,
                symbol TEXT NOT NULL,
                ml_score REAL,
                ml_probability REAL,
                rank_bucket TEXT,
                ml_mode TEXT,
                technical_score REAL,
                fusion_score REAL,
                decision TEXT,
                payload TEXT NOT NULL
            )''')
            con.execute('CREATE INDEX IF NOT EXISTS idx_ml_predictions_symbol_time ON ml_predictions(symbol, created_at)')

    def save_predictions(self, rows: list[dict[str, Any]]) -> int:
        now = datetime.now(timezone.utc).isoformat()
        payloads = []
        for r in rows:
            snap = r.get('snapshot') or {}
            payloads.append((
                now,
                str(snap.get('symbol') or r.get('symbol') or '').upper(),
                r.get('ml_score'),
                r.get('ml_probability'),
                r.get('rank_bucket'),
                r.get('ml_mode'),
                r.get('score'),
                r.get('fusion_score'),
                r.get('decision'),
                json.dumps(r, default=str),
            ))
        with self._connect() as con:
            con.executemany('''INSERT INTO ml_predictions(created_at,symbol,ml_score,ml_probability,rank_bucket,ml_mode,technical_score,fusion_score,decision,payload)
            VALUES (?,?,?,?,?,?,?,?,?,?)''', payloads)
        return len(payloads)

    def latest_predictions(self, limit: int = 100) -> list[dict[str, Any]]:
        with self._connect() as con:
            rows = con.execute('SELECT * FROM ml_predictions ORDER BY id DESC LIMIT ?', (limit,)).fetchall()
            return [dict(r) for r in rows]
