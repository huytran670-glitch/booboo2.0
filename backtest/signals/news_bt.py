import datetime

def news_signal_bt(fng_rows: list[dict], timestamp_ms: int) -> float:
    if not fng_rows:
        return 0.0
    dt = datetime.datetime.fromtimestamp(timestamp_ms / 1000, tz=datetime.timezone.utc)
    date_str = dt.strftime('%Y-%m-%d')
    for row in fng_rows:
        if row['date'] == date_str:
            return float(row['score'])
    return 0.0
