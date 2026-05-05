from __future__ import annotations

import sqlite3
from pathlib import Path

from argus_core.engine.strategy_lab import run_strategy_lab, strategy_catalog


def test_v9_strategy_catalog_has_builtins():
    names = {item["name"] for item in strategy_catalog()}
    assert "ai_momentum" in names
    assert "conservative_quality" in names
    assert "high_risk_growth_watch" in names


def test_v9_empty_data_returns_not_enough_data(tmp_path: Path):
    db = tmp_path / "empty.sqlite"
    result = run_strategy_lab("ai_momentum", db_path=db)
    assert result["status"] == "NOT_ENOUGH_DATA"
    assert result["matched_count"] == 0


def test_v9_rule_filtering_with_mocked_closed_data(tmp_path: Path):
    db = tmp_path / "argus.sqlite"
    with sqlite3.connect(db) as con:
        con.execute(
            """
            CREATE TABLE signal_journal (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at TEXT,
                symbol TEXT,
                decision TEXT,
                setup_type TEXT,
                entry_price REAL,
                stop_price REAL,
                take_profit REAL,
                score REAL,
                risk_level TEXT,
                position_risk_pct REAL,
                status TEXT,
                notes TEXT,
                payload TEXT,
                current_price REAL,
                exit_price REAL,
                pnl_pct REAL,
                outcome TEXT,
                closed_at TEXT,
                updated_at TEXT
            )
            """
        )
        con.execute(
            """
            INSERT INTO signal_journal(
                created_at, symbol, decision, setup_type, entry_price, score,
                risk_level, status, payload, exit_price, pnl_pct, outcome, closed_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "2026-01-01T00:00:00Z",
                "NVDA",
                "BUY_WATCH",
                "MOMENTUM",
                100.0,
                82.0,
                "LOW",
                "CLOSED",
                '{"ml_bucket":"HIGH","catalyst_score":75,"market_regime":"RISK_ON"}',
                106.0,
                6.0,
                "WIN",
                "2026-01-05T00:00:00Z",
            ),
        )
        con.execute(
            """
            INSERT INTO signal_journal(
                created_at, symbol, decision, setup_type, entry_price, score,
                risk_level, status, payload, exit_price, pnl_pct, outcome, closed_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "2026-01-01T00:00:00Z",
                "ABC",
                "WAIT",
                "UNKNOWN",
                10.0,
                35.0,
                "HIGH",
                "CLOSED",
                '{"ml_bucket":"LOW","catalyst_score":20,"market_regime":"RISK_OFF"}',
                9.0,
                -10.0,
                "LOSS",
                "2026-01-05T00:00:00Z",
            ),
        )

    result = run_strategy_lab("ai_momentum", db_path=db)
    assert result["status"] == "OK"
    assert result["sample_count"] == 2
    assert result["matched_count"] == 1
    assert result["metrics"]["win_rate_pct"] == 100.0
    assert result["matches"][0]["symbol"] == "NVDA"
