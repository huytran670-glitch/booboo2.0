# tests/test_signals_v2.py
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from backend.signals.trend import trend_signal, _ema
from backend.signals.liquidity import liquidity_signal

# --- trend_signal tests ---

def _make_candle(close):
    return {'open': close, 'high': close + 1, 'low': close - 1, 'close': close, 'volume': 100}

def test_trend_uptrend():
    # Rising prices -> ema50 > ema200 and price > ema200
    candles = [_make_candle(100 + i * 0.1) for i in range(210)]
    cache = {}
    score = trend_signal('BTC', cache, candles_1h=candles)
    assert score == 1.0

def test_trend_downtrend():
    # Falling prices
    candles = [_make_candle(200 - i * 0.1) for i in range(210)]
    cache = {}
    score = trend_signal('BTC', cache, candles_1h=candles)
    assert score == -1.0

def test_trend_insufficient_data():
    candles = [_make_candle(100 + i) for i in range(50)]
    cache = {}
    score = trend_signal('BTC', cache, candles_1h=candles)
    assert score == 0.0

def test_trend_uses_cache_when_no_candles():
    cache = {'BTC': 1.0}
    score = trend_signal('BTC', cache)
    assert score == 1.0

def test_trend_cache_miss_returns_zero():
    score = trend_signal('UNKNOWN', {})
    assert score == 0.0

def test_ema_single_period():
    prices = list(range(1, 11))
    ema = _ema([float(p) for p in prices], 10)
    assert isinstance(ema, float)

def test_ema_converges_upward():
    prices = [100.0] * 50 + [200.0] * 50
    ema_early = _ema(prices[:50], 10)
    ema_late  = _ema(prices, 10)
    assert ema_late > ema_early

# --- liquidity_signal tests ---

def _candle(low, high, close):
    return {'open': close, 'high': high, 'low': low, 'close': close, 'volume': 100}

def test_liquidity_bullish_sweep():
    # Last candle: low dips below prior_low, closes above prior_low
    prior = [_candle(95, 105, 100) for _ in range(19)]
    last = _candle(94.0, 102.0, 97.0)  # swept below 95, closed above
    candles = prior + [last]
    cache = {}
    score = liquidity_signal('BTC', cache, candles_5m=candles)
    assert score == 1.0

def test_liquidity_bearish_sweep():
    prior = [_candle(95, 105, 100) for _ in range(19)]
    last = _candle(98.0, 106.0, 103.0)  # swept above 105, closed below
    candles = prior + [last]
    cache = {}
    score = liquidity_signal('BTC', cache, candles_5m=candles)
    assert score == -1.0

def test_liquidity_no_sweep():
    prior = [_candle(95, 105, 100) for _ in range(19)]
    last = _candle(96, 104, 100)
    candles = prior + [last]
    cache = {}
    score = liquidity_signal('BTC', cache, candles_5m=candles)
    assert score == 0.0

def test_liquidity_insufficient_data():
    candles = [_candle(95, 105, 100) for _ in range(4)]
    cache = {}
    score = liquidity_signal('BTC', cache, candles_5m=candles)
    assert score == 0.0

def test_liquidity_uses_cache_when_no_candles():
    cache = {'BTC': -1.0}
    score = liquidity_signal('BTC', cache)
    assert score == -1.0

def test_liquidity_cache_miss_returns_zero():
    score = liquidity_signal('UNKNOWN', {})
    assert score == 0.0

def test_ema_empty_returns_zero():
    assert _ema([], 10) == 0.0

def test_ema_fewer_than_period_returns_mean():
    prices = [10.0, 20.0, 30.0]
    result = _ema(prices, 10)
    assert abs(result - 20.0) < 1e-9
