from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
import json
import math
import sqlite3
from typing import Any

from argus_core.utils.config import PROJECT_ROOT

MODEL_PATH = PROJECT_ROOT / 'data' / 'models' / 'argus_v4_logistic_model.json'
DB_V1 = PROJECT_ROOT / 'data' / 'db' / 'argus_core_v1.sqlite'


@dataclass
class MLModelInfo:
    mode: str
    trained_at: str | None
    sample_count: int
    positive_count: int
    metrics: dict[str, Any]
    feature_names: list[str]


def _sigmoid(x: float) -> float:
    x = max(-30.0, min(30.0, x))
    return 1.0 / (1.0 + math.exp(-x))


def extract_features(item: Any) -> dict[str, float]:
    """Extract a stable numeric feature vector from a scored opportunity or dict.

    V4 intentionally keeps this simple and robust. It does not require a trained
    model; if no trained model exists the baseline heuristic is used.
    """
    d = item.model_dump() if hasattr(item, 'model_dump') else dict(item)
    snap = d.get('snapshot') or {}
    comp = d.get('component_scores') or {}
    warnings = d.get('warnings') or []
    reasons = d.get('reasons') or []

    price = float(snap.get('price') or 0)
    rsi = float(snap.get('rsi14') or 50)
    rel_volume = float(snap.get('rel_volume') or 1)
    change_pct = float(snap.get('change_pct') or 0)
    score = float(d.get('score') or 0)
    catalyst_score = float(d.get('catalyst_score') or d.get('v3_catalyst_score') or 0)
    fusion_score = float(d.get('fusion_score') or score)

    return {
        'technical_score': score / 100.0,
        'fusion_score': fusion_score / 100.0,
        'catalyst_score': catalyst_score / 100.0,
        'rsi_norm': max(0.0, min(1.0, rsi / 100.0)),
        'rel_volume_norm': max(0.0, min(2.0, rel_volume) / 2.0),
        'change_pct_norm': max(-1.0, min(1.0, change_pct / 10.0)),
        'risk_high': 1.0 if str(d.get('risk_level','')).upper() == 'HIGH' else 0.0,
        'risk_low': 1.0 if str(d.get('risk_level','')).upper() == 'LOW' else 0.0,
        'warnings_count': min(5, len(warnings)) / 5.0,
        'reasons_count': min(5, len(reasons)) / 5.0,
        'price_log_norm': min(1.0, math.log10(price + 1) / 4.0) if price > 0 else 0.0,
    }


class MLSignalRanker:
    def __init__(self, model_path: str | Path | None = None):
        self.model_path = Path(model_path) if model_path else MODEL_PATH
        self.model = self._load_model()

    @staticmethod
    def feature_names() -> list[str]:
        return [
            'technical_score','fusion_score','catalyst_score','rsi_norm','rel_volume_norm',
            'change_pct_norm','risk_high','risk_low','warnings_count','reasons_count','price_log_norm'
        ]

    def _load_model(self) -> dict[str, Any] | None:
        if not self.model_path.exists():
            return None
        try:
            return json.loads(self.model_path.read_text(encoding='utf-8'))
        except Exception:
            return None

    def model_info(self) -> MLModelInfo:
        if not self.model:
            return MLModelInfo('BASELINE_HEURISTIC', None, 0, 0, {'note':'No trained local model yet.'}, self.feature_names())
        return MLModelInfo(
            mode='LOCAL_LOGISTIC_MODEL',
            trained_at=self.model.get('trained_at'),
            sample_count=int(self.model.get('sample_count') or 0),
            positive_count=int(self.model.get('positive_count') or 0),
            metrics=self.model.get('metrics') or {},
            feature_names=self.model.get('feature_names') or self.feature_names(),
        )

    def baseline_probability(self, features: dict[str, float]) -> float:
        raw = (
            0.38
            + 0.28 * features['technical_score']
            + 0.22 * features['fusion_score']
            + 0.12 * features['catalyst_score']
            + 0.08 * features['rel_volume_norm']
            + 0.05 * features['risk_low']
            - 0.14 * features['risk_high']
            - 0.08 * features['warnings_count']
        )
        return max(0.05, min(0.92, raw))

    def predict_one(self, item: Any) -> dict[str, Any]:
        features = extract_features(item)
        names = self.feature_names()
        if self.model:
            weights = self.model.get('weights') or {}
            intercept = float(self.model.get('intercept') or 0)
            z = intercept + sum(float(weights.get(n, 0.0)) * float(features.get(n, 0.0)) for n in names)
            prob = _sigmoid(z)
            mode = 'LOCAL_LOGISTIC_MODEL'
        else:
            prob = self.baseline_probability(features)
            mode = 'BASELINE_HEURISTIC'
        ml_score = round(prob * 100.0, 2)
        if ml_score >= 72:
            bucket = 'A_SETUP'
        elif ml_score >= 58:
            bucket = 'B_WATCH'
        elif ml_score >= 45:
            bucket = 'C_NEUTRAL'
        else:
            bucket = 'D_AVOID'
        return {
            'ml_probability': round(prob, 4),
            'ml_score': ml_score,
            'rank_bucket': bucket,
            'ml_mode': mode,
            'features': features,
        }

    def rank(self, rows: list[Any]) -> list[dict[str, Any]]:
        ranked = []
        for row in rows:
            d = row.model_dump() if hasattr(row, 'model_dump') else dict(row)
            pred = self.predict_one(d)
            d.update(pred)
            ranked.append(d)
        ranked.sort(key=lambda x: (x.get('ml_score') or 0, x.get('score') or 0), reverse=True)
        return ranked


class MLTrainer:
    """Small no-dependency logistic trainer for closed journal outcomes.

    This is intentionally conservative. It only trains when there are enough
    closed examples and both positive and negative outcomes are present.
    """
    def __init__(self, db_path: str | Path | None = None, model_path: str | Path | None = None):
        self.db_path = Path(db_path) if db_path else DB_V1
        self.model_path = Path(model_path) if model_path else MODEL_PATH
        self.model_path.parent.mkdir(parents=True, exist_ok=True)

    def _load_training_rows(self) -> list[tuple[dict[str,float], int]]:
        if not self.db_path.exists():
            return []
        rows: list[tuple[dict[str,float], int]] = []
        try:
            con = sqlite3.connect(self.db_path)
            con.row_factory = sqlite3.Row
            cur = con.execute("SELECT * FROM journal WHERE status='CLOSED' ORDER BY id DESC LIMIT 1000")
            for r in cur.fetchall():
                d = dict(r)
                pnl = float(d.get('pnl_pct') or d.get('return_pct') or 0)
                payload = {}
                try:
                    payload = json.loads(d.get('payload') or '{}')
                except Exception:
                    payload = {}
                item = payload or {
                    'score': d.get('score') or 50,
                    'risk_level': d.get('risk_level') or 'MEDIUM',
                    'snapshot': {'price': d.get('entry_price') or 0},
                    'warnings': [], 'reasons': []
                }
                rows.append((extract_features(item), 1 if pnl > 0 else 0))
            con.close()
        except Exception:
            return []
        return rows

    def train(self, min_samples: int = 12, epochs: int = 350, lr: float = 0.18) -> dict[str, Any]:
        rows = self._load_training_rows()
        positives = sum(y for _, y in rows)
        negatives = len(rows) - positives
        if len(rows) < min_samples or positives == 0 or negatives == 0:
            return {
                'trained': False,
                'reason': f'Need at least {min_samples} closed journal outcomes with both wins and losses.',
                'sample_count': len(rows),
                'positive_count': positives,
            }
        names = MLSignalRanker.feature_names()
        weights = {n: 0.0 for n in names}
        intercept = 0.0
        for _ in range(epochs):
            grad_w = {n: 0.0 for n in names}
            grad_b = 0.0
            for feats, y in rows:
                z = intercept + sum(weights[n] * feats.get(n, 0.0) for n in names)
                p = _sigmoid(z)
                err = p - y
                grad_b += err
                for n in names:
                    grad_w[n] += err * feats.get(n, 0.0)
            nrows = float(len(rows))
            intercept -= lr * grad_b / nrows
            for n in names:
                weights[n] -= lr * grad_w[n] / nrows
        correct = 0
        for feats, y in rows:
            p = _sigmoid(intercept + sum(weights[n] * feats.get(n, 0.0) for n in names))
            correct += int((p >= 0.5) == bool(y))
        model = {
            'version': '4.0.0',
            'trained_at': datetime.now(timezone.utc).isoformat(),
            'sample_count': len(rows),
            'positive_count': positives,
            'feature_names': names,
            'intercept': intercept,
            'weights': weights,
            'metrics': {'training_accuracy_pct': round(correct / len(rows) * 100.0, 2)},
        }
        self.model_path.write_text(json.dumps(model, indent=2), encoding='utf-8')
        return {'trained': True, 'model': model}
