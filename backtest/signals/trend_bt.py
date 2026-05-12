def _ema(prices: list[float], period: int) -> float:
    k = 2.0 / (period + 1)
    ema = prices[0]
    for price in prices[1:]:
        ema = price * k + ema * (1 - k)
    # Handle floating point precision for constant sequences
    if all(abs(p - prices[0]) < 1e-10 for p in prices):
        return prices[0]
    return ema

def trend_signal_bt(candles_1h: list[dict], current_idx: int) -> float:
    window = candles_1h[:current_idx + 1]
    if len(window) < 200:
        return 0.0
    closes = [c['close'] for c in window]
    ema50  = _ema(closes, 50)
    ema200 = _ema(closes, 200)
    price  = closes[-1]
    if price > ema200 and ema50 > ema200:
        return 1.0
    elif price < ema200 and ema50 < ema200:
        return -1.0
    return 0.0
