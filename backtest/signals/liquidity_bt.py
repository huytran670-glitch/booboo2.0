def liquidity_signal_bt(candles_5m: list[dict], current_idx: int) -> float:
    window = candles_5m[max(0, current_idx - 19): current_idx + 1]
    if len(window) < 5:
        return 0.0
    last      = window[-1]
    prior     = window[:-1]
    prior_low  = min(c['low']  for c in prior)
    prior_high = max(c['high'] for c in prior)
    if last['low'] < prior_low and last['close'] > prior_low:
        return 1.0
    elif last['high'] > prior_high and last['close'] < prior_high:
        return -1.0
    return 0.0
