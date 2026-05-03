from __future__ import annotations
from pathlib import Path
from datetime import datetime, timezone
import json, sqlite3
from argus_core.models import ScoredOpportunity
from argus_core.utils.config import PROJECT_ROOT, ensure_dir

class SQLiteStore:
    def __init__(self, db_path: str | Path | None = None):
        self.db_path = Path(db_path) if db_path else PROJECT_ROOT / 'data' / 'db' / 'argus_core_v1.sqlite'
        ensure_dir(self.db_path.parent)
        self._init()

    def _connect(self):
        con = sqlite3.connect(self.db_path)
        con.row_factory = sqlite3.Row
        return con

    def _ensure_column(self, con: sqlite3.Connection, table: str, name: str, ddl: str) -> None:
        cols = {row['name'] for row in con.execute(f'PRAGMA table_info({table})')}
        if name not in cols:
            con.execute(f'ALTER TABLE {table} ADD COLUMN {name} {ddl}')

    def _init(self) -> None:
        with self._connect() as con:
            con.execute("""
            CREATE TABLE IF NOT EXISTS scans (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                scanned_at TEXT NOT NULL,
                source TEXT NOT NULL,
                market TEXT NOT NULL,
                symbol TEXT NOT NULL,
                score REAL NOT NULL,
                decision TEXT NOT NULL,
                risk_level TEXT NOT NULL,
                price REAL,
                payload TEXT NOT NULL
            )
            """)
            con.execute('CREATE INDEX IF NOT EXISTS idx_scans_symbol_time ON scans(symbol, scanned_at)')
            con.execute("""
            CREATE TABLE IF NOT EXISTS signal_journal (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at TEXT NOT NULL,
                symbol TEXT NOT NULL,
                decision TEXT NOT NULL,
                setup_type TEXT,
                entry_price REAL,
                stop_price REAL,
                take_profit REAL,
                score REAL,
                risk_level TEXT,
                position_risk_pct REAL,
                status TEXT DEFAULT 'OPEN',
                notes TEXT,
                payload TEXT NOT NULL
            )
            """)
            # V1.3 migration columns for performance tracking.
            self._ensure_column(con, 'signal_journal', 'current_price', 'REAL')
            self._ensure_column(con, 'signal_journal', 'exit_price', 'REAL')
            self._ensure_column(con, 'signal_journal', 'pnl_pct', 'REAL')
            self._ensure_column(con, 'signal_journal', 'outcome', "TEXT DEFAULT 'TRACKING'")
            self._ensure_column(con, 'signal_journal', 'closed_at', 'TEXT')
            self._ensure_column(con, 'signal_journal', 'updated_at', 'TEXT')
            con.execute('CREATE INDEX IF NOT EXISTS idx_signal_journal_symbol_time ON signal_journal(symbol, created_at)')
            con.execute('CREATE INDEX IF NOT EXISTS idx_signal_journal_status ON signal_journal(status)')

    def save_scan(self, rows: list[ScoredOpportunity], source: str) -> None:
        with self._connect() as con:
            con.executemany("""
            INSERT INTO scans(scanned_at, source, market, symbol, score, decision, risk_level, price, payload)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, [
                (
                    r.scanned_at.isoformat(), source, r.snapshot.market, r.snapshot.symbol,
                    r.score, r.decision, r.risk_level, r.snapshot.price,
                    r.model_dump_json()
                ) for r in rows
            ])

    def latest(self, limit: int = 50) -> list[dict]:
        with self._connect() as con:
            cur = con.execute('SELECT payload FROM scans ORDER BY id DESC LIMIT ?', (limit,))
            return [json.loads(row['payload']) for row in cur.fetchall()]

    def save_journal_signal(self, signal: ScoredOpportunity, notes: str = '') -> int:
        with self._connect() as con:
            cur = con.execute("""
            INSERT INTO signal_journal(
                created_at, symbol, decision, setup_type, entry_price, stop_price, take_profit,
                score, risk_level, position_risk_pct, status, notes, payload, current_price, outcome, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                signal.scanned_at.isoformat(), signal.snapshot.symbol, signal.decision,
                signal.setup_type, signal.snapshot.price, signal.suggested_stop,
                signal.suggested_take_profit, signal.score, signal.risk_level,
                signal.position_risk_pct, 'OPEN', notes, signal.model_dump_json(),
                signal.snapshot.price, 'TRACKING', datetime.now(timezone.utc).isoformat()
            ))
            return int(cur.lastrowid)

    def latest_journal(self, limit: int = 50, status: str | None = None) -> list[dict]:
        with self._connect() as con:
            if status:
                cur = con.execute("""
                SELECT * FROM signal_journal WHERE status = ? ORDER BY id DESC LIMIT ?
                """, (status.upper(), limit))
            else:
                cur = con.execute("""
                SELECT * FROM signal_journal ORDER BY id DESC LIMIT ?
                """, (limit,))
            return [dict(row) for row in cur.fetchall()]

    def update_journal_outcome(self, journal_id: int, current_price: float | None = None,
                               exit_price: float | None = None, status: str | None = None,
                               outcome: str | None = None, notes_append: str = '') -> dict:
        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as con:
            row = con.execute('SELECT * FROM signal_journal WHERE id = ?', (journal_id,)).fetchone()
            if not row:
                raise KeyError(f'Journal id {journal_id} not found')
            rowd = dict(row)
            entry = rowd.get('entry_price')
            final_price = exit_price if exit_price is not None else current_price
            pnl_pct = None
            if entry not in (None, 0) and final_price is not None:
                pnl_pct = ((float(final_price) - float(entry)) / float(entry)) * 100.0
            new_status = (status or rowd.get('status') or 'OPEN').upper()
            new_outcome = outcome or rowd.get('outcome') or 'TRACKING'
            closed_at = rowd.get('closed_at')
            if new_status in {'CLOSED', 'WIN', 'LOSS', 'FLAT'} and not closed_at:
                closed_at = now
                if outcome is None:
                    if pnl_pct is None:
                        new_outcome = 'CLOSED'
                    elif pnl_pct > 0.25:
                        new_outcome = 'WIN'
                    elif pnl_pct < -0.25:
                        new_outcome = 'LOSS'
                    else:
                        new_outcome = 'FLAT'
            notes = rowd.get('notes') or ''
            if notes_append:
                notes = (notes + '\n' if notes else '') + f'[{now}] {notes_append}'
            con.execute("""
                UPDATE signal_journal
                SET current_price = COALESCE(?, current_price),
                    exit_price = COALESCE(?, exit_price),
                    pnl_pct = COALESCE(?, pnl_pct),
                    status = ?, outcome = ?, closed_at = ?, updated_at = ?, notes = ?
                WHERE id = ?
            """, (current_price, exit_price, pnl_pct, new_status, new_outcome, closed_at, now, notes, journal_id))
            return dict(con.execute('SELECT * FROM signal_journal WHERE id = ?', (journal_id,)).fetchone())


    def delete_journal(self, journal_id: int) -> dict:
        with self._connect() as con:
            row = con.execute('SELECT * FROM signal_journal WHERE id = ?', (journal_id,)).fetchone()
            if not row:
                raise KeyError(f'Journal id {journal_id} not found')
            con.execute('DELETE FROM signal_journal WHERE id = ?', (journal_id,))
            return {'status': 'deleted', 'id': journal_id}

    def clear_journal(self) -> dict:
        with self._connect() as con:
            count = con.execute('SELECT COUNT(*) AS c FROM signal_journal').fetchone()['c']
            con.execute('DELETE FROM signal_journal')
            return {'status': 'cleared', 'deleted_count': int(count)}

    def backtest_lite(self, thresholds: list[int] | None = None) -> dict:
        """V1.5 lightweight backtest using closed journal entries.

        This is not a historical candle backtester. It evaluates signals that the user journaled
        and later updated/closed. It is deliberately conservative and honest: no closed journal
        entries means no performance conclusion yet.
        """
        thresholds = thresholds or [50, 55, 60, 65, 70, 75, 80, 85]
        rows = self.latest_journal(limit=10000)
        closed = [r for r in rows if ((r.get('status') or '').upper() in {'CLOSED','WIN','LOSS','FLAT'} or r.get('exit_price') is not None) and r.get('pnl_pct') is not None]
        if not closed:
            return {
                'mode': 'journal_closed_signals',
                'message': 'No closed journal entries yet. Journal signals and close/update them first.',
                'total_closed': 0,
                'thresholds': [],
                'by_setup': {},
                'by_decision': {},
                'best_threshold': None,
            }

        def stats(items: list[dict]) -> dict:
            pnls = [float(x['pnl_pct']) for x in items if x.get('pnl_pct') is not None]
            wins = [p for p in pnls if p > 0]
            losses = [p for p in pnls if p < 0]
            return {
                'count': len(pnls),
                'win_rate_pct': round((len(wins)/len(pnls)*100.0) if pnls else 0.0, 2),
                'avg_pnl_pct': round((sum(pnls)/len(pnls)) if pnls else 0.0, 2),
                'avg_win_pct': round((sum(wins)/len(wins)) if wins else 0.0, 2),
                'avg_loss_pct': round((sum(losses)/len(losses)) if losses else 0.0, 2),
                'expectancy_pct': round((sum(pnls)/len(pnls)) if pnls else 0.0, 2),
            }

        threshold_rows = []
        for t in thresholds:
            subset = [r for r in closed if float(r.get('score') or 0) >= t]
            row = {'score_threshold': t, **stats(subset)}
            threshold_rows.append(row)
        viable = [r for r in threshold_rows if r['count'] >= 3]
        best = max(viable or threshold_rows, key=lambda x: (x['expectancy_pct'], x['win_rate_pct'], x['count'])) if threshold_rows else None

        by_setup: dict[str, list[dict]] = {}
        by_decision: dict[str, list[dict]] = {}
        for r in closed:
            by_setup.setdefault(r.get('setup_type') or 'UNKNOWN', []).append(r)
            by_decision.setdefault(r.get('decision') or 'UNKNOWN', []).append(r)

        return {
            'mode': 'journal_closed_signals',
            'total_closed': len(closed),
            'thresholds': threshold_rows,
            'by_setup': {k: stats(v) for k, v in by_setup.items()},
            'by_decision': {k: stats(v) for k, v in by_decision.items()},
            'best_threshold': best,
            'warning': 'Backtest Lite depends on manually journaled and closed signals. Treat small sample sizes as exploratory only.',
        }

    def performance_summary(self) -> dict:
        rows = self.latest_journal(limit=10000)
        total = len(rows)
        closed = [r for r in rows if (r.get('status') or '').upper() in {'CLOSED', 'WIN', 'LOSS', 'FLAT'} or r.get('exit_price') is not None]
        open_rows = [r for r in rows if r not in closed]
        pnl_values = [float(r['pnl_pct']) for r in closed if r.get('pnl_pct') is not None]
        wins = [p for p in pnl_values if p > 0]
        losses = [p for p in pnl_values if p < 0]
        win_rate = (len(wins) / len(pnl_values) * 100.0) if pnl_values else 0.0
        avg_pnl = (sum(pnl_values) / len(pnl_values)) if pnl_values else 0.0
        avg_win = (sum(wins) / len(wins)) if wins else 0.0
        avg_loss = (sum(losses) / len(losses)) if losses else 0.0
        by_setup = {}
        for r in closed:
            setup = r.get('setup_type') or 'UNKNOWN'
            by_setup.setdefault(setup, {'count': 0, 'wins': 0, 'avg_pnl': 0.0, '_pnls': []})
            by_setup[setup]['count'] += 1
            if r.get('pnl_pct') is not None:
                pnl = float(r['pnl_pct'])
                by_setup[setup]['_pnls'].append(pnl)
                if pnl > 0:
                    by_setup[setup]['wins'] += 1
        for setup, data in by_setup.items():
            pnls = data.pop('_pnls')
            data['avg_pnl'] = sum(pnls) / len(pnls) if pnls else 0.0
            data['win_rate'] = data['wins'] / len(pnls) * 100.0 if pnls else 0.0
        return {
            'total_journaled': total,
            'open_signals': len(open_rows),
            'closed_signals': len(closed),
            'win_rate_pct': round(win_rate, 2),
            'avg_pnl_pct': round(avg_pnl, 2),
            'avg_win_pct': round(avg_win, 2),
            'avg_loss_pct': round(avg_loss, 2),
            'by_setup': by_setup,
        }
