import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from backtest.signals.trend_bt import trend_signal_bt
from backtest.signals.liquidity_bt import liquidity_signal_bt
from backtest.signals.macro_bt import macro_signal_bt
from backtest.signals.news_bt import news_signal_bt
from backtest.signals.funding_bt import funding_signal_bt

def _make_candles(closes, highs=None, lows=None):
    candles = []
    for i, c in enumerate(closes):
        candles.append({
            'open': c, 'high': highs[i] if highs else c,
            'low': lows[i] if lows else c, 'close': c, 'volume': 1000
        })
    return candles

# --- trend_bt ---

def test_trend_returns_zero_insufficient_data():
    candles = _make_candles([100.0] * 100)
    assert trend_signal_bt(candles, 99) == 0.0

def test_trend_bullish():
    # Rising price series: ema50 > ema200, price > ema200
    prices = [float(i) for i in range(1, 220)]  # 219 candles, steadily rising
    candles = _make_candles(prices)
    result = trend_signal_bt(candles, 218)
    assert result == 1.0

def test_trend_bearish():
    # Falling price series
    prices = [float(220 - i) for i in range(220)]
    candles = _make_candles(prices)
    result = trend_signal_bt(candles, 219)
    assert result == -1.0

def test_trend_neutral():
    # Flat price series: ema50 == ema200 == price → mixed
    prices = [100.0] * 210
    candles = _make_candles(prices)
    result = trend_signal_bt(candles, 209)
    # flat EMAs: price == ema200 and ema50 == ema200 → neither condition → 0.0
    assert result == 0.0

# --- liquidity_bt ---

def test_liquidity_returns_zero_insufficient_data():
    candles = _make_candles([100.0] * 3)
    assert liquidity_signal_bt(candles, 2) == 0.0

def test_liquidity_bullish_sweep():
    # last candle: low < prior_low AND close > prior_low → bullish sweep
    closes = [100.0] * 20 + [102.0]
    lows    = [98.0]  * 20 + [95.0]   # last low is 95, below prior_low 98
    highs   = [102.0] * 20 + [103.0]
    candles = _make_candles(closes, highs=highs, lows=lows)
    assert liquidity_signal_bt(candles, 20) == 1.0

def test_liquidity_bearish_sweep():
    closes = [100.0] * 20 + [97.0]
    highs   = [102.0] * 20 + [106.0]  # last high is 106, above prior_high 102
    lows    = [98.0]  * 20 + [96.0]
    candles = _make_candles(closes, highs=highs, lows=lows)
    assert liquidity_signal_bt(candles, 20) == -1.0

def test_liquidity_no_sweep():
    closes = [100.0] * 21
    candles = _make_candles(closes)
    assert liquidity_signal_bt(candles, 20) == 0.0

# --- macro_bt ---

def test_macro_returns_zero_insufficient_data():
    candles = _make_candles([100.0] * 5)
    assert macro_signal_bt(candles, 4) == 0.0

def test_macro_bullish():
    closes = [90.0] * 23 + [120.0, 130.0]  # last candles above MA7 and MA30
    candles = _make_candles(closes)
    result = macro_signal_bt(candles, 24)
    assert result == 1.0

def test_macro_bearish():
    closes = [100.0] * 23 + [60.0, 50.0]
    candles = _make_candles(closes)
    result = macro_signal_bt(candles, 24)
    assert result == -1.0

# --- news_bt ---

def test_news_returns_zero_no_data():
    assert news_signal_bt([], 1000000) == 0.0

def test_news_maps_extreme_fear():
    fng = [{'date': '2025-01-01', 'score': -1.0}]
    # timestamp for 2025-01-01T12:00:00Z
    ts = 1735732800000
    result = news_signal_bt(fng, ts)
    assert result == -1.0

def test_news_maps_extreme_greed():
    fng = [{'date': '2025-01-01', 'score': 1.0}]
    ts = 1735732800000
    result = news_signal_bt(fng, ts)
    assert result == 1.0

def test_news_no_matching_date():
    fng = [{'date': '2025-01-01', 'score': 0.5}]
    # timestamp far in the future
    ts = 9999999999000
    result = news_signal_bt(fng, ts)
    assert result == 0.0

# --- funding_bt ---

def test_funding_returns_zero_no_data():
    assert funding_signal_bt([], 1000000) == 0.0

def test_funding_positive_rate_maps_to_negative():
    # Positive funding = crowded longs → bearish signal
    rows = [{'time_ms': 1000, 'rate': 0.0005}]
    result = funding_signal_bt(rows, 2000)
    assert result == -1.0

def test_funding_negative_rate_maps_to_positive():
    rows = [{'time_ms': 1000, 'rate': -0.0005}]
    result = funding_signal_bt(rows, 2000)
    assert result == 1.0

def test_funding_uses_most_recent_before_timestamp():
    rows = [
        {'time_ms': 1000, 'rate': 0.0005},
        {'time_ms': 3000, 'rate': -0.0005},
    ]
    result = funding_signal_bt(rows, 2500)
    # Only the row at 1000 applies (3000 > 2500)
    assert result == -1.0
