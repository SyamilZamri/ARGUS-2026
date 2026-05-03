from __future__ import annotations


def build_trade_plan(symbol: str, entry_price: float, account_size: float = 10000.0, risk_pct: float = 1.0,
                     stop_pct: float = 3.0, target_pct: float = 6.0, notes: str = '') -> dict:
    entry = float(entry_price)
    stop = round(entry * (1 - stop_pct / 100.0), 4)
    target = round(entry * (1 + target_pct / 100.0), 4)
    risk_per_share = max(0.0001, entry - stop)
    reward_per_share = max(0.0, target - entry)
    max_risk_dollars = float(account_size) * (float(risk_pct) / 100.0)
    shares = int(max_risk_dollars // risk_per_share)
    required_capital = shares * entry
    rr_ratio = reward_per_share / risk_per_share if risk_per_share else 0.0
    max_loss = shares * risk_per_share
    potential_reward = shares * reward_per_share
    if shares <= 0:
        grade = 'REJECT'
    elif rr_ratio < 1.5:
        grade = 'BAD_RR'
    elif required_capital > account_size:
        grade = 'TOO_RISKY'
    elif rr_ratio >= 2.0 and max_loss <= max_risk_dollars:
        grade = 'GOOD'
    else:
        grade = 'ACCEPTABLE'
    return {
        'symbol': symbol.upper(), 'entry_price': round(entry,4), 'stop_price': stop, 'take_profit': target,
        'shares': shares, 'risk_per_share': round(risk_per_share,4), 'reward_per_share': round(reward_per_share,4),
        'rr_ratio': round(rr_ratio,2), 'max_loss': round(max_loss,2), 'potential_reward': round(potential_reward,2),
        'required_capital': round(required_capital,2), 'grade': grade, 'status':'PLANNED', 'notes': notes,
        'account_size': account_size, 'risk_pct': risk_pct, 'stop_pct': stop_pct, 'target_pct': target_pct,
        'warning': 'Paper/plan only. No broker execution.'
    }
