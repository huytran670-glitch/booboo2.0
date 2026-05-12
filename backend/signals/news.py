import asyncio
import math
import sqlite3
import logging
import time
import httpx

logger = logging.getLogger(__name__)

FNG_URL = "https://api.alternative.me/fng/?limit=1&format=json"


def _fng_to_score(value: int) -> float:
    """Convert Fear & Greed 0-100 → [-1, 1]."""
    if value <= 25:
        return -1.0
    if value <= 45:
        return -0.5
    if value <= 55:
        return 0.0
    if value <= 75:
        return 0.5
    return 1.0


def news_signal(db: sqlite3.Connection) -> float:
    """Returns [-1, 1] using exponential decay over last 10 news rows (half-life 6h)."""
    rows = db.execute(
        "SELECT score, strftime('%s', created_at) as ts "
        "FROM market_news ORDER BY created_at DESC LIMIT 10"
    ).fetchall()
    if not rows:
        return 0.0
    now = time.time()
    weighted_sum = 0.0
    weight_total = 0.0
    for row in rows:
        age_hours = (now - float(row["ts"])) / 3600
        weight = 3.0 * math.exp(-age_hours / 6)
        weighted_sum += weight * float(row["score"])
        weight_total += weight
    return max(-1.0, min(1.0, weighted_sum / weight_total)) if weight_total > 0 else 0.0


class NewsFetcher:
    def __init__(self, db: sqlite3.Connection):
        self.db = db

    async def fetch(self) -> None:
        async with httpx.AsyncClient() as client:
            resp = await client.get(FNG_URL, timeout=10)
            resp.raise_for_status()
            data = resp.json()
        entry = data["data"][0]
        value = int(entry["value"])
        label = entry["value_classification"]
        score = _fng_to_score(value)
        self.db.execute(
            "INSERT INTO market_news (sentiment_label, score) VALUES (?, ?)",
            (label, score),
        )
        self.db.commit()
        self.db.execute(
            "DELETE FROM market_news WHERE created_at < datetime('now', '-7 days')"
        )
        self.db.commit()

    async def run_loop(self, interval: int = 900) -> None:
        while True:
            try:
                await self.fetch()
            except Exception:
                logger.exception("NewsFetcher error")
            await asyncio.sleep(interval)
