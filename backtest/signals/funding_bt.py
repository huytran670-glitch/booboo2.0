def funding_signal_bt(funding_rows: list[dict], timestamp_ms: int) -> float:
    if not funding_rows:
        return 0.0
    latest = None
    for row in funding_rows:
        if row['time_ms'] <= timestamp_ms:
            latest = row
        else:
            break
    if latest is None:
        return 0.0
    rate = latest['rate']
    raw  = -rate / 0.0005
    return max(-1.0, min(1.0, raw))
