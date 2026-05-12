import asyncio
import sqlite3
import logging

logger = logging.getLogger(__name__)

# Known equity tickers on Hyperliquid
EQUITY_TICKERS: frozenset[str] = frozenset({
    "TSLA", "AAPL", "NVDA", "AMZN", "GOOGL", "GOOG", "META", "MSFT",
    "NFLX", "AMD", "INTC", "BABA", "ORCL", "SPY", "QQQ", "COIN",
    "PLTR", "MSTR", "HOOD", "RKLB", "IONQ", "MARA", "RIOT", "HIMS",
    "GME", "AMC", "BBY", "UBER", "LYFT", "SNAP", "SPOT", "PINS",
    "TWLO", "SQ", "PYPL", "SHOP", "MCD", "NKE", "DIS", "BA",
})

# Known commodity tickers on Hyperliquid
COMMODITY_TICKERS: frozenset[str] = frozenset({
    "GOLD", "SILVER", "XAU", "XAG", "WTI", "OIL", "GAS", "NATGAS",
    "WHEAT", "CORN", "SOYB", "COPPER", "PLAT", "PALL",
})

# Proxy asset used to compute macro for each category
_CATEGORY_PROXY = {
    "equity":    "TSLA",   # tech equity proxy
    "commodity": "GOLD",   # commodity proxy
    "crypto":    "BTC",    # crypto proxy
}


def asset_category(coin: str) -> str:
    c = coin.upper()
    if c in EQUITY_TICKERS:
        return "equity"
    if c in COMMODITY_TICKERS:
        return "commodity"
    return "crypto"


def macro_signal(db: sqlite3.Connection, coin: str = "") -> float:
    """Returns [-1, 1]. Uses per-asset-category macro snapshot."""
    category = asset_category(coin) if coin else "crypto"
    row = db.execute(
        "SELECT composite FROM macro_snapshots WHERE btc_signal=? ORDER BY created_at DESC LIMIT 1",
        (category,),
    ).fetchone()
    if row:
        return float(row["composite"])
    # Fall back to most recent snapshot of any category
    row = db.execute(
        "SELECT composite FROM macro_snapshots ORDER BY created_at DESC LIMIT 1"
    ).fetchone()
    return float(row["composite"]) if row else 0.0


class MacroFetcher:
    """Derives macro signal from daily MA for each asset category."""

    def __init__(self, db: sqlite3.Connection):
        self.db = db

    async def _fetch_one(self, proxy_coin: str, category: str) -> None:
        from hyperliquid import fetch_candles
        try:
            candles = await fetch_candles(proxy_coin, "1d", 35)
            if not candles:
                return
            closes  = [c["close"] for c in candles]
            current = closes[-1]
            ma7     = sum(closes[-7:])  / min(7,  len(closes))
            ma30    = sum(closes[-30:]) / min(30, len(closes))

            score = 0.0
            score += 0.5 if current > ma7  else -0.5
            score += 0.5 if current > ma30 else -0.5
            score  = max(-1.0, min(1.0, score))

            self.db.execute(
                "INSERT INTO macro_snapshots (btc_signal, composite) VALUES (?, ?)",
                (category, score),
            )
            self.db.commit()
            logger.debug("Macro [%s] via %s: %.2f", category, proxy_coin, score)
        except Exception:
            logger.exception("MacroFetcher._fetch_one(%s/%s) error", proxy_coin, category)

    async def fetch(self) -> None:
        for category, proxy in _CATEGORY_PROXY.items():
            await self._fetch_one(proxy, category)
        # Keep last 7 days only
        self.db.execute(
            "DELETE FROM macro_snapshots WHERE created_at < datetime('now', '-7 days')"
        )
        self.db.commit()

    async def run_loop(self, interval: int = 3600) -> None:
        while True:
            try:
                await self.fetch()
            except Exception:
                logger.exception("MacroFetcher error")
            await asyncio.sleep(interval)
