from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from pydantic import BaseModel, Field
import html
import re
import time
import xml.etree.ElementTree as ET

import requests


class NewsItem(BaseModel):
    symbol: str
    title: str
    source: str = "unknown"
    url: str | None = None
    published_at: str | None = None
    summary: str | None = None
    raw: dict[str, Any] = Field(default_factory=dict)


class CatalystAnalysis(BaseModel):
    symbol: str
    headline: str
    source: str
    url: str | None = None
    published_at: str | None = None
    sentiment_score: float
    sentiment_label: str
    catalyst_type: str
    impact_score: float
    confidence: float
    reasons: list[str] = Field(default_factory=list)


class SymbolCatalystSummary(BaseModel):
    symbol: str
    item_count: int
    avg_sentiment: float
    catalyst_score: float
    bias: str
    top_catalysts: list[CatalystAnalysis]
    warnings: list[str] = Field(default_factory=list)
    analyzed_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


POSITIVE_WORDS = {
    "beats", "beat", "surge", "surges", "jumps", "rallies", "raises", "upgrade", "upgraded",
    "strong", "growth", "record", "profit", "profits", "bullish", "outperform", "buy", "partnership",
    "launch", "expands", "expansion", "contract", "wins", "demand", "accelerates", "ai", "data center",
    "guidance raised", "revenue growth", "margin expansion", "approval", "approved", "breakthrough",
}
NEGATIVE_WORDS = {
    "misses", "miss", "falls", "drops", "plunges", "cuts", "downgrade", "downgraded", "weak",
    "loss", "losses", "bearish", "underperform", "sell", "lawsuit", "probe", "investigation", "ban",
    "delay", "delays", "warning", "slumps", "tariff", "regulation", "recall", "fraud", "guidance cut",
    "margin pressure", "slowing", "slowdown", "layoffs", "antitrust",
}

CATALYST_PATTERNS: list[tuple[str, list[str], float]] = [
    ("EARNINGS", ["earnings", "eps", "revenue", "quarter", "q1", "q2", "q3", "q4", "guidance"], 18),
    ("ANALYST_RATING", ["upgrade", "downgrade", "price target", "rating", "outperform", "underperform"], 12),
    ("AI_DATA_CENTER", ["ai", "artificial intelligence", "data center", "gpu", "accelerator", "chip", "semiconductor"], 16),
    ("PRODUCT_PARTNERSHIP", ["launch", "partnership", "contract", "deal", "customer", "wins"], 10),
    ("MACRO_POLICY", ["fed", "inflation", "rates", "tariff", "export control", "regulation"], 9),
    ("LEGAL_RISK", ["lawsuit", "probe", "investigation", "antitrust", "fraud"], -14),
    ("MNA", ["acquire", "acquisition", "merger", "takeover", "buyout"], 13),
]


def _clean_text(text: str | None) -> str:
    if not text:
        return ""
    text = html.unescape(text)
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def score_sentiment(text: str) -> tuple[float, str, list[str]]:
    lower = text.lower()
    pos_hits = [w for w in POSITIVE_WORDS if w in lower]
    neg_hits = [w for w in NEGATIVE_WORDS if w in lower]
    raw = (len(pos_hits) * 18.0) - (len(neg_hits) * 20.0)
    # Small boost for very specific growth/catalyst phrases.
    if "raises guidance" in lower or "guidance raised" in lower:
        raw += 20
    if "cuts guidance" in lower or "guidance cut" in lower:
        raw -= 24
    score = max(-100.0, min(100.0, raw))
    if score >= 30:
        label = "POSITIVE"
    elif score <= -30:
        label = "NEGATIVE"
    else:
        label = "NEUTRAL"
    reasons = []
    if pos_hits:
        reasons.append("positive_keywords=" + ",".join(sorted(pos_hits)[:6]))
    if neg_hits:
        reasons.append("negative_keywords=" + ",".join(sorted(neg_hits)[:6]))
    if not reasons:
        reasons.append("no_strong_keyword_signal")
    return round(score, 2), label, reasons


def classify_catalyst(text: str) -> tuple[str, float, list[str]]:
    lower = text.lower()
    matches: list[tuple[str, float, list[str]]] = []
    for ctype, words, base in CATALYST_PATTERNS:
        hits = [w for w in words if w in lower]
        if hits:
            matches.append((ctype, base + min(12, len(hits) * 3), hits))
    if not matches:
        return "GENERAL_NEWS", 4.0, ["general_market_or_company_news"]
    # Prefer highest absolute base/score impact.
    ctype, impact, hits = max(matches, key=lambda x: abs(x[1]))
    return ctype, float(impact), ["catalyst_keywords=" + ",".join(hits[:6])]


def analyze_item(item: NewsItem) -> CatalystAnalysis:
    text = f"{item.title}. {item.summary or ''}"
    sentiment, label, reasons = score_sentiment(text)
    ctype, base_impact, creasons = classify_catalyst(text)
    # Combine catalyst importance and sentiment direction. Negative legal catalysts should stay negative.
    directional = base_impact
    if sentiment < -20 and base_impact > 0:
        directional = -abs(base_impact) * min(1.4, abs(sentiment) / 50.0)
    elif sentiment > 20 and base_impact > 0:
        directional = abs(base_impact) * min(1.5, sentiment / 50.0)
    elif base_impact < 0:
        directional = base_impact * (1.0 + min(0.5, abs(sentiment) / 100.0))
    impact = max(-100.0, min(100.0, directional + sentiment * 0.35))
    conf = 0.45 + min(0.45, (len(reasons) + len(creasons)) * 0.08)
    return CatalystAnalysis(
        symbol=item.symbol.upper(),
        headline=_clean_text(item.title),
        source=item.source,
        url=item.url,
        published_at=item.published_at,
        sentiment_score=round(sentiment, 2),
        sentiment_label=label,
        catalyst_type=ctype,
        impact_score=round(impact, 2),
        confidence=round(conf, 2),
        reasons=reasons + creasons,
    )


class DemoNewsProvider:
    name = "demo"
    templates = [
        ("{s} rallies as AI data center demand accelerates", "MarketWatch"),
        ("Analysts raise price target on {s} after strong revenue growth", "ARGUS Demo Wire"),
        ("{s} faces margin pressure as investors wait for next earnings report", "Reuters Demo"),
        ("{s} expands partnership with enterprise AI customers", "Tech Demo News"),
    ]

    def fetch(self, symbols: list[str], limit_per_symbol: int = 5) -> list[NewsItem]:
        now = datetime.now(timezone.utc).isoformat()
        rows: list[NewsItem] = []
        for sym in symbols:
            for title_tpl, source in self.templates[:limit_per_symbol]:
                rows.append(NewsItem(symbol=sym.upper(), title=title_tpl.format(s=sym.upper()), source=source, published_at=now, url=None))
        return rows


class YahooRSSNewsProvider:
    name = "yahoo_rss"

    def fetch(self, symbols: list[str], limit_per_symbol: int = 5) -> list[NewsItem]:
        rows: list[NewsItem] = []
        headers = {"User-Agent": "Mozilla/5.0 ARGUS/3.0 educational scanner"}
        for sym in symbols:
            url = f"https://feeds.finance.yahoo.com/rss/2.0/headline?s={sym.upper()}&region=US&lang=en-US"
            try:
                resp = requests.get(url, headers=headers, timeout=8)
                resp.raise_for_status()
                root = ET.fromstring(resp.content)
                for item in root.findall(".//item")[:limit_per_symbol]:
                    title = _clean_text(item.findtext("title"))
                    link = _clean_text(item.findtext("link")) or None
                    pub = _clean_text(item.findtext("pubDate")) or None
                    desc = _clean_text(item.findtext("description")) or None
                    if title:
                        source = "Yahoo Finance RSS"
                        rows.append(NewsItem(symbol=sym.upper(), title=title, source=source, url=link, published_at=pub, summary=desc))
                time.sleep(0.15)  # gentle pacing
            except Exception as exc:
                rows.append(NewsItem(symbol=sym.upper(), title=f"NEWS_FETCH_ERROR: {type(exc).__name__}: {exc}", source="ARGUS", published_at=datetime.now(timezone.utc).isoformat(), raw={"error": str(exc)}))
        return rows


def get_news_provider(source: str):
    src = (source or "demo").lower()
    if src in {"yahoo", "yahoo_rss", "rss"}:
        return YahooRSSNewsProvider()
    return DemoNewsProvider()


class CatalystEngine:
    def __init__(self, news_source: str = "demo"):
        self.provider = get_news_provider(news_source)

    def analyze_symbols(self, symbols: list[str], limit_per_symbol: int = 5) -> dict[str, SymbolCatalystSummary]:
        symbols = [s.strip().upper().split(":")[-1] for s in symbols if s and s.strip()]
        items = self.provider.fetch(symbols, limit_per_symbol=limit_per_symbol)
        analyses = [analyze_item(item) for item in items if not item.title.startswith("NEWS_FETCH_ERROR")]
        errors = [item for item in items if item.title.startswith("NEWS_FETCH_ERROR")]
        grouped: dict[str, list[CatalystAnalysis]] = {s: [] for s in symbols}
        for a in analyses:
            grouped.setdefault(a.symbol, []).append(a)
        summaries: dict[str, SymbolCatalystSummary] = {}
        for sym in symbols:
            rows = grouped.get(sym, [])
            warnings: list[str] = []
            err_count = sum(1 for e in errors if e.symbol == sym)
            if err_count:
                warnings.append(f"{err_count} news fetch error(s); switch to demo or retry later")
            if not rows:
                summaries[sym] = SymbolCatalystSummary(symbol=sym, item_count=0, avg_sentiment=0, catalyst_score=0, bias="NO_NEWS", top_catalysts=[], warnings=warnings or ["No news returned"])
                continue
            avg_sent = sum(r.sentiment_score for r in rows) / len(rows)
            # Higher weight to stronger confidence and top-impact catalysts.
            weighted = sum(r.impact_score * r.confidence for r in rows) / max(1e-9, sum(r.confidence for r in rows))
            top = sorted(rows, key=lambda x: abs(x.impact_score), reverse=True)[:5]
            if weighted >= 25:
                bias = "BULLISH_CATALYST"
            elif weighted <= -25:
                bias = "BEARISH_CATALYST"
            elif abs(weighted) >= 10:
                bias = "MIXED_CATALYST"
            else:
                bias = "LOW_IMPACT"
            summaries[sym] = SymbolCatalystSummary(symbol=sym, item_count=len(rows), avg_sentiment=round(avg_sent,2), catalyst_score=round(weighted,2), bias=bias, top_catalysts=top, warnings=warnings)
        return summaries
