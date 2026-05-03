from __future__ import annotations
from datetime import datetime, timezone
from pathlib import Path
import csv
import json
import sqlite3
from typing import Any

from argus_core.utils.config import PROJECT_ROOT

DB_PATH = PROJECT_ROOT / 'data' / 'db' / 'argus_core_v3.sqlite'

class V3Store:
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
            con.execute('''CREATE TABLE IF NOT EXISTS catalyst_events(
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at TEXT NOT NULL,
                symbol TEXT NOT NULL,
                headline TEXT NOT NULL,
                source TEXT,
                url TEXT,
                published_at TEXT,
                sentiment_score REAL,
                sentiment_label TEXT,
                catalyst_type TEXT,
                impact_score REAL,
                confidence REAL,
                payload TEXT NOT NULL
            )''')
            con.execute('''CREATE TABLE IF NOT EXISTS trade_plans(
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at TEXT NOT NULL,
                symbol TEXT NOT NULL,
                entry_price REAL NOT NULL,
                stop_price REAL NOT NULL,
                take_profit REAL NOT NULL,
                shares INTEGER NOT NULL,
                risk_per_share REAL NOT NULL,
                reward_per_share REAL NOT NULL,
                rr_ratio REAL NOT NULL,
                max_loss REAL NOT NULL,
                potential_reward REAL NOT NULL,
                required_capital REAL NOT NULL,
                grade TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'PLANNED',
                notes TEXT,
                payload TEXT NOT NULL
            )''')
            con.execute('''CREATE TABLE IF NOT EXISTS paper_trades(
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                plan_id INTEGER,
                created_at TEXT NOT NULL,
                closed_at TEXT,
                symbol TEXT NOT NULL,
                entry_price REAL NOT NULL,
                stop_price REAL NOT NULL,
                take_profit REAL NOT NULL,
                shares INTEGER NOT NULL,
                status TEXT NOT NULL DEFAULT 'OPEN',
                exit_price REAL,
                pnl_usd REAL,
                pnl_pct REAL,
                notes TEXT,
                payload TEXT NOT NULL
            )''')
            con.execute('CREATE INDEX IF NOT EXISTS idx_catalyst_symbol_time ON catalyst_events(symbol, created_at)')
            con.execute('CREATE INDEX IF NOT EXISTS idx_trade_plans_symbol_status ON trade_plans(symbol, status)')
            con.execute('CREATE INDEX IF NOT EXISTS idx_paper_trades_symbol_status ON paper_trades(symbol, status)')

    def save_catalysts(self, analyses: list[Any]) -> int:
        now = datetime.now(timezone.utc).isoformat()
        rows = []
        for a in analyses:
            d = a.model_dump() if hasattr(a, 'model_dump') else dict(a)
            rows.append((now, d.get('symbol'), d.get('headline'), d.get('source'), d.get('url'), d.get('published_at'), d.get('sentiment_score'), d.get('sentiment_label'), d.get('catalyst_type'), d.get('impact_score'), d.get('confidence'), json.dumps(d)))
        with self._connect() as con:
            con.executemany('''INSERT INTO catalyst_events(created_at,symbol,headline,source,url,published_at,sentiment_score,sentiment_label,catalyst_type,impact_score,confidence,payload)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?)''', rows)
        return len(rows)

    def latest_catalysts(self, limit: int = 100, symbol: str | None = None) -> list[dict]:
        with self._connect() as con:
            if symbol:
                cur = con.execute('SELECT * FROM catalyst_events WHERE symbol=? ORDER BY id DESC LIMIT ?', (symbol.upper(), limit))
            else:
                cur = con.execute('SELECT * FROM catalyst_events ORDER BY id DESC LIMIT ?', (limit,))
            return [dict(r) for r in cur.fetchall()]

    def create_trade_plan(self, plan: dict) -> int:
        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as con:
            cur = con.execute('''INSERT INTO trade_plans(created_at,symbol,entry_price,stop_price,take_profit,shares,risk_per_share,reward_per_share,rr_ratio,max_loss,potential_reward,required_capital,grade,status,notes,payload)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)''', (
                now, plan['symbol'], plan['entry_price'], plan['stop_price'], plan['take_profit'], plan['shares'], plan['risk_per_share'], plan['reward_per_share'], plan['rr_ratio'], plan['max_loss'], plan['potential_reward'], plan['required_capital'], plan['grade'], plan.get('status','PLANNED'), plan.get('notes',''), json.dumps(plan)
            ))
            return int(cur.lastrowid)

    def list_trade_plans(self, limit: int = 100, status: str | None = None) -> list[dict]:
        with self._connect() as con:
            if status:
                cur = con.execute('SELECT * FROM trade_plans WHERE status=? ORDER BY id DESC LIMIT ?', (status.upper(), limit))
            else:
                cur = con.execute('SELECT * FROM trade_plans ORDER BY id DESC LIMIT ?', (limit,))
            return [dict(r) for r in cur.fetchall()]

    def delete_trade_plan(self, plan_id: int) -> dict:
        with self._connect() as con:
            row = con.execute('SELECT id FROM trade_plans WHERE id=?', (plan_id,)).fetchone()
            if not row:
                raise KeyError('Trade plan not found')
            con.execute('DELETE FROM trade_plans WHERE id=?', (plan_id,))
        return {'status':'deleted','id':plan_id}

    def enter_paper_trade(self, plan_id: int) -> int:
        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as con:
            plan = con.execute('SELECT * FROM trade_plans WHERE id=?', (plan_id,)).fetchone()
            if not plan:
                raise KeyError('Trade plan not found')
            d = dict(plan)
            cur = con.execute('''INSERT INTO paper_trades(plan_id,created_at,symbol,entry_price,stop_price,take_profit,shares,status,payload)
            VALUES (?,?,?,?,?,?,?,?,?)''', (plan_id, now, d['symbol'], d['entry_price'], d['stop_price'], d['take_profit'], d['shares'], 'OPEN', d['payload']))
            con.execute("UPDATE trade_plans SET status='ENTERED' WHERE id=?", (plan_id,))
            return int(cur.lastrowid)

    def list_paper_trades(self, limit: int = 100, status: str | None = None) -> list[dict]:
        with self._connect() as con:
            if status:
                cur = con.execute('SELECT * FROM paper_trades WHERE status=? ORDER BY id DESC LIMIT ?', (status.upper(), limit))
            else:
                cur = con.execute('SELECT * FROM paper_trades ORDER BY id DESC LIMIT ?', (limit,))
            return [dict(r) for r in cur.fetchall()]

    def close_paper_trade(self, trade_id: int, exit_price: float, notes: str = '') -> dict:
        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as con:
            row = con.execute('SELECT * FROM paper_trades WHERE id=?', (trade_id,)).fetchone()
            if not row:
                raise KeyError('Paper trade not found')
            d = dict(row)
            pnl_usd = (float(exit_price) - float(d['entry_price'])) * int(d['shares'])
            pnl_pct = ((float(exit_price) - float(d['entry_price'])) / float(d['entry_price'])) * 100.0 if float(d['entry_price']) else 0
            con.execute('''UPDATE paper_trades SET status='CLOSED', closed_at=?, exit_price=?, pnl_usd=?, pnl_pct=?, notes=? WHERE id=?''', (now, exit_price, pnl_usd, pnl_pct, notes, trade_id))
            return dict(con.execute('SELECT * FROM paper_trades WHERE id=?', (trade_id,)).fetchone())

    def portfolio_summary(self) -> dict:
        trades = self.list_paper_trades(limit=10000)
        closed = [t for t in trades if t.get('status') == 'CLOSED']
        open_trades = [t for t in trades if t.get('status') == 'OPEN']
        realised = sum(float(t.get('pnl_usd') or 0) for t in closed)
        wins = [t for t in closed if float(t.get('pnl_usd') or 0) > 0]
        return {
            'total_trades': len(trades),
            'open_positions': len(open_trades),
            'closed_trades': len(closed),
            'realised_pnl_usd': round(realised, 2),
            'win_rate_pct': round((len(wins)/len(closed)*100.0) if closed else 0.0, 2),
        }

    def export_table_csv(self, table: str) -> str:
        allowed = {'catalyst_events','trade_plans','paper_trades'}
        if table not in allowed:
            raise ValueError('Invalid table')
        out_dir = Path(PROJECT_ROOT) / 'exports'
        out_dir.mkdir(exist_ok=True)
        path = out_dir / f'{table}_{datetime.now().strftime("%Y%m%d_%H%M%S")}.csv'
        with self._connect() as con:
            rows = [dict(r) for r in con.execute(f'SELECT * FROM {table} ORDER BY id DESC').fetchall()]
        if rows:
            with path.open('w', newline='', encoding='utf-8') as f:
                w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
                w.writeheader(); w.writerows(rows)
        else:
            path.write_text('', encoding='utf-8')
        return str(path)
