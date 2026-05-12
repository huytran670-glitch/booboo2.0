import asyncio
import sqlite3
import logging

logger = logging.getLogger(__name__)

NORMALIZATION = 0.0005  # 0.05% hourly funding → ±1.0


def funding_signal(coin: str, db: sqlite3.Connection) -> float:
    """
    Returns [-1, 1]. High positive funding = crowded longs = bearish (returns negative).
    High negative funding = crowded shorts = bullish (returns positive).
    """
    row = db.execute(
        "SELECT funding FROM funding_rates WHERE coin=? ORDER BY fetched_at DESC LIMIT 1",
        (coin,),
    ).fetchone()
    if not row:
        return 0.0
    return max(-1.0, min(1.0, -row["funding"] / NORMALIZATION))


class FundingFetcher:
    def __init__(self, db: sqlite3.Connection):
        self.db = db

    async def fetch(self) -> None:
        from backend.hyperliquid import fetch_meta_and_ctxs
        universe, ctxs = await fetch_meta_and_ctxs()
        for i, ctx in enumerate(ctxs):
            if i >= len(universe):
                break
            coin = universe[i]["name"]
            rate     = float(ctx.get("funding", 0))
            mark_px  = float(ctx.get("markPx",  0))
            oracle_px = float(ctx.get("oraclePx", 0))
            self.db.execute(
                "INSERT INTO funding_rates (coin, funding, mark_px, oracle_px) VALUES (?, ?, ?, ?)",
                (coin, rate, mark_px, oracle_px),
            )
        self.db.commit()
        # Prune rows older than 48 h to keep DB small
        self.db.execute(
            "DELETE FROM funding_rates WHERE fetched_at < datetime('now', '-48 hours')"
        )
        self.db.commit()

    async def run_loop(self, interval: int = 3600) -> None:
        while True:
            try:
                await self.fetch()
            except Exception:
                logger.exception("FundingFetcher error")
            await asyncio.sleep(interval)
