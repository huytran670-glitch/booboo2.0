# backend/signals/trend.py
import asyncio, logging
from backend.hyperliquid import fetch_candles

log = logging.getLogger(__name__)
_trend_cache: dict[str, float] = {}


def _ema(prices: list[float], period: int) -> float:
    if not prices:
        return 0.0
    if len(prices) < period:
        return sum(prices) / len(prices)
    ema = sum(prices[:period]) / period
    k = 2.0 / (period + 1)
    for p in prices[period:]:
        ema = p * k + ema * (1 - k)
    return ema


def trend_signal(coin: str, cache: dict | None = None, *, candles_1h: list[dict] | None = None) -> float:
    """Return +1.0 / -1.0 / 0.0. Reads cache if no candles provided."""
    if cache is None:
        cache = _trend_cache
    if candles_1h is not None:
        score = _compute_from_candles(candles_1h)
        cache[coin] = score
        return score
    return cache.get(coin, 0.0)


def _compute_from_candles(candles_1h: list[dict]) -> float:
    if len(candles_1h) < 200:
        return 0.0
    closes = [c['close'] for c in candles_1h]
    ema50  = _ema(closes, 50)
    ema200 = _ema(closes, 200)
    price  = closes[-1]
    if price > ema200 and ema50 > ema200:
        return 1.0
    if price < ema200 and ema50 < ema200:
        return -1.0
    return 0.0


class TrendFetcher:
    def __init__(self, coins: list[str]):
        self._coins = coins
        self._running = False

    async def start(self) -> None:
        self._running = True
        try:
            while self._running:
                await self._refresh()
                await asyncio.sleep(3600)
        except asyncio.CancelledError:
            self._running = False
            raise

    def stop(self) -> None:
        self._running = False

    async def _refresh(self) -> None:
        for coin in self._coins:
            try:
                candles = await fetch_candles(coin, '1h', 210)
                if candles:
                    trend_signal(coin, candles_1h=candles)
            except Exception as exc:
                log.warning("trend fetch failed for %s: %s", coin, exc)
