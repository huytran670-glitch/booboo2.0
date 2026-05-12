# backend/signals/liquidity.py
import asyncio, logging
from backend.hyperliquid import fetch_candles

log = logging.getLogger(__name__)
_liquidity_cache: dict[str, float] = {}


def liquidity_signal(coin: str, cache: dict | None = None, *, candles_5m: list[dict] | None = None) -> float:
    """Return +1.0 / -1.0 / 0.0. Reads cache if no candles provided."""
    if cache is None:
        cache = _liquidity_cache
    if candles_5m is not None:
        score = _compute_from_candles(candles_5m)
        cache[coin] = score
        return score
    return cache.get(coin, 0.0)


def _compute_from_candles(candles_5m: list[dict]) -> float:
    window = candles_5m[-20:] if len(candles_5m) >= 20 else candles_5m
    if len(window) < 5:
        return 0.0
    last  = window[-1]
    prior = window[:-1]
    prior_low  = min(c['low']  for c in prior)
    prior_high = max(c['high'] for c in prior)
    if last['low'] < prior_low and last['close'] > prior_low:
        return 1.0
    if last['high'] > prior_high and last['close'] < prior_high:
        return -1.0
    return 0.0


class LiquidityFetcher:
    def __init__(self, coins: list[str]):
        self._coins = coins
        self._running = False

    async def start(self) -> None:
        self._running = True
        try:
            while self._running:
                await self._refresh()
                await asyncio.sleep(300)
        except asyncio.CancelledError:
            self._running = False
            raise

    def stop(self) -> None:
        self._running = False

    async def _refresh(self) -> None:
        for coin in self._coins:
            try:
                candles = await fetch_candles(coin, '5m', 20)
                if candles:
                    liquidity_signal(coin, candles_5m=candles)
            except Exception as exc:
                log.warning("liquidity fetch failed for %s: %s", coin, exc)
