def macro_signal_bt(candles_1d: list[dict], current_idx: int) -> float:
    window = candles_1d[:current_idx + 1]
    if len(window) < 7:
        return 0.0
    closes  = [c['close'] for c in window]
    ma7     = sum(closes[-7:]) / min(7, len(closes))
    ma30    = sum(closes[-30:]) / min(30, len(closes)) if len(closes) >= 7 else ma7
    current = closes[-1]
    score   = 0.0
    score  += 0.5 if current > ma7  else -0.5
    score  += 0.5 if current > ma30 else -0.5
    return max(-1.0, min(1.0, score))
