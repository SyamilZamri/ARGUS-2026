from __future__ import annotations

import argparse
import csv
import json
from argus_core.engine.scanner import ArgusScanner
from argus_core.utils.config import ensure_dir
from argus_core.storage.sqlite_store import SQLiteStore
from argus_core.engine.regime import MarketRegimeAnalyzer
from argus_core.engine.outcome_tracker import OutcomeTracker
from argus_core.engine.candle_validator import CandleOutcomeValidator
from argus_core.engine.intraday_validator import IntradayOutcomeValidator


def _print_table(rows, source: str, limit: int) -> None:
    print(f"\nARGUS Core V1 — US Growth Scan [{source}]\n")
    headers = ["Rank", "Symbol", "Price", "Score", "Decision", "Risk", "Reason"]
    data = []
    for i, r in enumerate(rows[:limit], start=1):
        data.append([
            str(i),
            r.snapshot.symbol,
            "" if r.snapshot.price is None else f"{r.snapshot.price:.2f}",
            f"{r.score:.2f}",
            r.decision,
            r.risk_level,
            "; ".join(r.reasons[:2]),
        ])
    widths = [len(h) for h in headers]
    for row in data:
        for idx, cell in enumerate(row):
            widths[idx] = min(max(widths[idx], len(str(cell))), 72 if idx == 6 else 18)

    def fmt(row):
        cells = []
        for idx, cell in enumerate(row):
            text = str(cell)
            if len(text) > widths[idx]:
                text = text[: widths[idx] - 1] + "…"
            cells.append(text.ljust(widths[idx]))
        return " | ".join(cells)

    print(fmt(headers))
    print("-+-".join("-" * w for w in widths))
    for row in data:
        print(fmt(row))
    print()


def scan(args):
    symbols = [s.strip().upper() for s in args.symbols.split(",") if s.strip()] if args.symbols else None
    scanner = ArgusScanner(source=args.source, persist=not args.no_persist)
    rows = scanner.scan_us(limit=args.limit, symbols=symbols, universe=args.universe, use_regime_gate=not args.no_regime_gate)
    _print_table(rows, args.source, args.limit)

    if args.export:
        out_dir = ensure_dir("data/exports")
        data = [r.model_dump(mode="json") for r in rows]
        (out_dir / "argus_us_scan.json").write_text(json.dumps(data, indent=2), encoding="utf-8")
        flat = [{
            "symbol": r.snapshot.symbol,
            "price": r.snapshot.price,
            "sector": r.snapshot.sector,
            "industry": r.snapshot.industry,
            "score": r.score,
            "decision": r.decision,
            "risk_level": r.risk_level,
            "reasons": " | ".join(r.reasons),
            "warnings": " | ".join(r.warnings),
            "suggested_stop": r.suggested_stop,
            "suggested_take_profit": r.suggested_take_profit,
            "position_risk_pct": r.position_risk_pct,
            "setup_type": r.setup_type,
            "market_regime": r.market_regime,
            "decision_gate_reason": r.decision_gate_reason,
        } for r in rows]
        with (out_dir / "argus_us_scan.csv").open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=list(flat[0].keys()) if flat else ["symbol"])
            writer.writeheader()
            writer.writerows(flat)
        print(f"Exported to {out_dir}")



def journal_list(args):
    rows = SQLiteStore().latest_journal(limit=args.limit, status=args.status or None)
    print("\nARGUS Signal Journal\n")
    if not rows:
        print("No journal entries yet.")
        return
    headers = ["ID", "Symbol", "Status", "Decision", "Setup", "Entry", "Exit/Current", "P/L %", "Notes"]
    print(" | ".join(headers))
    print("-" * 120)
    for r in rows:
        px = r.get('exit_price') if r.get('exit_price') is not None else r.get('current_price')
        pnl = "" if r.get('pnl_pct') is None else f"{float(r['pnl_pct']):.2f}"
        notes = (r.get('notes') or '').replace('\n', ' ')[:45]
        print(f"{r.get('id')} | {r.get('symbol')} | {r.get('status')} | {r.get('decision')} | {r.get('setup_type')} | {r.get('entry_price')} | {px} | {pnl} | {notes}")


def journal_update(args):
    row = SQLiteStore().update_journal_outcome(
        journal_id=args.id,
        current_price=args.current_price,
        exit_price=args.exit_price,
        status=args.status,
        notes_append=args.notes,
    )
    print(json.dumps(row, indent=2, default=str))


def performance(args):
    print(json.dumps(SQLiteStore().performance_summary(), indent=2))


def market_regime(args):
    report = MarketRegimeAnalyzer(source=args.source).analyze()
    print(json.dumps(report.model_dump(mode="json"), indent=2))


def backtest_lite(args):
    print(json.dumps(SQLiteStore().backtest_lite(), indent=2))


def outcome_refresh(args):
    report = OutcomeTracker(source=args.source).refresh_open_signals(
        horizon_days=args.horizon_days,
        target_pct=args.target_pct,
        loss_pct=args.loss_pct,
        auto_close=args.auto_close,
    )
    print(json.dumps(report, indent=2))

def candle_validate(args):
    report = CandleOutcomeValidator(source=args.source).validate_open_signals(
        horizon_days=args.horizon_days,
        target_pct=args.target_pct,
        loss_pct=args.loss_pct,
        auto_close=args.auto_close,
        conflict_policy=args.conflict_policy,
    )
    print(json.dumps(report, indent=2))



def intraday_validate(args):
    report = IntradayOutcomeValidator(source=args.source).validate_open_signals(
        horizon_days=args.horizon_days,
        target_pct=args.target_pct,
        loss_pct=args.loss_pct,
        interval=args.interval,
        auto_close=args.auto_close,
        conflict_policy=args.conflict_policy,
    )
    print(json.dumps(report, indent=2))

def main():
    parser = argparse.ArgumentParser(prog="argus", description="ARGUS Core V1 CLI")
    sub = parser.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("scan", help="Run US growth scan")
    p.add_argument("--market", default="us", choices=["us"])
    p.add_argument("--source", default="demo", choices=["demo", "tvscreener", "tradingview", "tv"])
    p.add_argument("--limit", type=int, default=25)
    p.add_argument("--symbols", default="", help="Comma-separated symbols, e.g. NVDA,AMD,PLTR")
    p.add_argument("--universe", default="default_us_growth", help="Watchlist universe: default_us_growth, ai_semiconductor, ai_software, high_growth, megacap_quality. Use empty string with --symbols to override.")
    p.add_argument("--export", action="store_true")
    p.add_argument("--no-persist", action="store_true")
    p.add_argument("--no-regime-gate", action="store_true", help="Disable broad-market regime decision gate")
    p.set_defaults(func=scan)

    j = sub.add_parser("journal", help="List signal journal entries")
    j.add_argument("--limit", type=int, default=50)
    j.add_argument("--status", default="", help="Optional status filter, e.g. OPEN or CLOSED")
    j.set_defaults(func=journal_list)

    ju = sub.add_parser("journal-update", help="Update/close a journal entry")
    ju.add_argument("--id", type=int, required=True)
    ju.add_argument("--current-price", type=float, default=None)
    ju.add_argument("--exit-price", type=float, default=None)
    ju.add_argument("--status", default="CLOSED")
    ju.add_argument("--notes", default="CLI update")
    ju.set_defaults(func=journal_update)

    perf = sub.add_parser("performance", help="Show journal performance summary")
    perf.set_defaults(func=performance)

    mr = sub.add_parser("market-regime", help="Show V1.4 market regime report")
    mr.add_argument("--source", default="demo", choices=["demo", "tvscreener", "tradingview", "tv"])
    mr.set_defaults(func=market_regime)

    bt = sub.add_parser("backtest-lite", help="Run V1.5 journal-based backtest lite")
    bt.set_defaults(func=backtest_lite)


    oc = sub.add_parser("outcome-refresh", help="V1.6 refresh open journal outcomes using latest price")
    oc.add_argument("--source", default="demo", choices=["demo", "tvscreener", "tradingview", "tv"])
    oc.add_argument("--horizon-days", type=int, default=5)
    oc.add_argument("--target-pct", type=float, default=3.0)
    oc.add_argument("--loss-pct", type=float, default=-2.0)
    oc.add_argument("--auto-close", action="store_true")
    oc.set_defaults(func=outcome_refresh)

    cv = sub.add_parser("candle-validate", help="V1.7 validate open journal signals using daily OHLC candles")
    cv.add_argument("--source", default="yfinance", choices=["demo", "yfinance"])
    cv.add_argument("--horizon-days", type=int, default=10)
    cv.add_argument("--target-pct", type=float, default=3.0)
    cv.add_argument("--loss-pct", type=float, default=-2.0)
    cv.add_argument("--conflict-policy", default="conservative", choices=["conservative", "optimistic", "nearest_open"], help="If daily candle hits stop and target on same day")
    cv.add_argument("--auto-close", action="store_true")
    cv.set_defaults(func=candle_validate)



    iv = sub.add_parser("intraday-validate", help="V1.8 validate open journal signals using intraday OHLC candles")
    iv.add_argument("--source", default="yfinance", choices=["demo", "yfinance"])
    iv.add_argument("--interval", default="60m", choices=["15m", "30m", "60m", "90m"])
    iv.add_argument("--horizon-days", type=int, default=10)
    iv.add_argument("--target-pct", type=float, default=3.0)
    iv.add_argument("--loss-pct", type=float, default=-2.0)
    iv.add_argument("--conflict-policy", default="conservative", choices=["conservative", "optimistic", "nearest_open"], help="If an intraday candle hits stop and target in same candle")
    iv.add_argument("--auto-close", action="store_true")
    iv.set_defaults(func=intraday_validate)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
