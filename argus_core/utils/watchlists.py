from __future__ import annotations

import json
from pathlib import Path

from argus_core.utils.config import PROJECT_ROOT, load_yaml, ensure_dir

USER_WATCHLIST_PATH = PROJECT_ROOT / "data" / "watchlists" / "user_watchlists.json"


def _normalise_symbols(symbols: list[str] | str | None) -> list[str]:
    if symbols is None:
        return []
    if isinstance(symbols, str):
        symbols = symbols.split(',')
    out: list[str] = []
    for s in symbols:
        sym = str(s).strip().upper().split(':')[-1]
        if sym and sym not in out:
            out.append(sym)
    return out


def _load_builtin_watchlists() -> dict[str, list[str]]:
    cfg = load_yaml('configs/watchlists.yml') or {}
    raw = cfg.get('watchlists', cfg)
    watchlists: dict[str, list[str]] = {}
    for name, symbols in raw.items():
        if isinstance(symbols, list):
            watchlists[name.strip().lower()] = _normalise_symbols(symbols)
    return watchlists


def _load_user_watchlists() -> dict[str, list[str]]:
    if not USER_WATCHLIST_PATH.exists():
        return {}
    try:
        data = json.loads(USER_WATCHLIST_PATH.read_text(encoding='utf-8'))
    except Exception:
        return {}
    raw = data.get('watchlists', data) if isinstance(data, dict) else {}
    return {str(k).strip().lower(): _normalise_symbols(v) for k, v in raw.items() if isinstance(v, list)}


def _save_user_watchlists(watchlists: dict[str, list[str]]) -> None:
    ensure_dir(USER_WATCHLIST_PATH.parent)
    USER_WATCHLIST_PATH.write_text(json.dumps({'watchlists': watchlists}, indent=2), encoding='utf-8')


def load_watchlists(include_meta: bool = False) -> dict:
    builtins = _load_builtin_watchlists()
    users = _load_user_watchlists()
    merged = {**builtins, **users}
    if include_meta:
        return {
            'built_in': builtins,
            'user': users,
            'merged': merged,
        }
    return merged


def get_watchlist_symbols(name: str | None) -> list[str] | None:
    if not name:
        return None
    key = name.strip().lower()
    watchlists = load_watchlists()
    return watchlists.get(key)


def save_user_watchlist(name: str, symbols: list[str] | str) -> dict:
    key = name.strip().lower().replace(' ', '_')
    if not key:
        raise ValueError('Watchlist name cannot be empty')
    cleaned = _normalise_symbols(symbols)
    if not cleaned:
        raise ValueError('Watchlist must contain at least one symbol')
    users = _load_user_watchlists()
    users[key] = cleaned
    _save_user_watchlists(users)
    return {'name': key, 'symbols': cleaned, 'count': len(cleaned)}


def delete_user_watchlist(name: str) -> dict:
    key = name.strip().lower().replace(' ', '_')
    users = _load_user_watchlists()
    if key not in users:
        raise KeyError(f'User watchlist {key} not found')
    removed = users.pop(key)
    _save_user_watchlists(users)
    return {'deleted': key, 'symbols': removed, 'count': len(removed)}
