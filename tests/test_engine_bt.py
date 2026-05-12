import sqlite3, sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from backtest.engine_bt import BacktestEngine, _compute_stop_pct, _compute_atr
from backtest.schema import create_schema

def _candle(t, o, h, l, c, v=1000.0):
    return {'time_ms': t, 'open': o, 'high': h, 'low': l, 'close': c, 'volume': v}

def test_compute_stop_pct_clamps_to_min():
    atr = 0.001
    assert _compute_stop_pct(atr, 100.0) == 0.015

def test_compute_stop_pct_clamps_to_max():
    atr = 5.0
    assert _compute_stop_pct(atr, 100.0) == 0.05

def test_compute_stop_pct_midrange():
    atr = 1.0  # raw = 1/100 * 2 = 0.02
    assert _compute_stop_pct(atr, 100.0) == 0.02

def test_compute_atr_needs_14_candles():
    candles = [_candle(i * 300000, 100, 105, 95, 100) for i in range(10)]
    assert _compute_atr(candles, 9) == 0.0

def test_compute_atr_calculates_correctly():
    candles = []
    for i in range(15):
        close = 100.0 if i % 2 == 0 else 102.0
        candles.append(_candle(i * 300000, close, close + 2, close - 2, close))
    atr = _compute_atr(candles, 14)
    assert 1.5 < atr < 2.5

def _make_engine(tmp_path):
    db_path = str(tmp_path / "test.db")
    create_schema(db_path)
    engine = BacktestEngine(db_path=db_path, starting_balance=1000.0)
    return engine, db_path

def test_engine_opens_long_position(tmp_path):
    engine, db_path = _make_engine(tmp_path)
    result = engine._open_position(
        coin='BTC', side='long', price=100.0, atr=1.0,
        entry_time=1000000, composite=0.65,
        scores={'news': 0.5, 'macro': 0.3, 'trend': 1.0, 'liq': 1.0, 'funding': 0.0}
    )
    assert result['side'] == 'long'
    assert result['entry_price'] == 100.0
    assert result['stop_price'] < 100.0
    assert result['tp1_price'] > 100.0
    assert result['tp2_price'] > result['tp1_price']
    assert result['size_usd'] > 0

def test_engine_stop_loss_exits_position(tmp_path):
    engine, db_path = _make_engine(tmp_path)
    trade = engine._open_position(
        coin='BTC', side='long', price=100.0, atr=1.0,
        entry_time=1000000, composite=0.65,
        scores={'news': 0.5, 'macro': 0.3, 'trend': 1.0, 'liq': 1.0, 'funding': 0.0}
    )
    stop_candle = _candle(2000000, 96, 97, 94, 95)
    exit_result = engine._check_exits(trade, stop_candle, engine.balance)
    assert exit_result is not None
    assert exit_result['exit_reason'] == 'stop_loss'
    assert exit_result['pnl'] < 0

def test_engine_tp1_closes_40_percent(tmp_path):
    engine, db_path = _make_engine(tmp_path)
    trade = engine._open_position(
        coin='BTC', side='long', price=100.0, atr=1.0,
        entry_time=1000000, composite=0.65,
        scores={'news': 0.5, 'macro': 0.3, 'trend': 1.0, 'liq': 1.0, 'funding': 0.0}
    )
    tp1_price = trade['tp1_price']
    tp1_candle = _candle(2000000, 100, tp1_price + 1, 99, tp1_price + 0.5)
    exit_result = engine._check_exits(trade, tp1_candle, engine.balance)
    assert exit_result is not None
    assert exit_result['exit_reason'] == 'tp1'
    assert abs(exit_result['size_usd'] - trade['size_usd'] * 0.40) < 0.01
    assert trade['tp1_hit'] is True
    assert trade['stop_price'] == trade['entry_price']  # moved to breakeven

def test_kill_switch_blocks_after_daily_loss(tmp_path):
    engine, db_path = _make_engine(tmp_path)
    engine.daily_pnl = -25.0  # -2.5% of $1000
    assert engine._kill_switch_triggered() is True

def test_kill_switch_blocks_after_2_consecutive_losses(tmp_path):
    engine, db_path = _make_engine(tmp_path)
    engine.consecutive_losses = 2
    assert engine._kill_switch_triggered() is True

def test_kill_switch_resets_on_new_day(tmp_path):
    engine, db_path = _make_engine(tmp_path)
    engine.daily_pnl = -25.0
    engine.current_day = '2025-01-01'
    engine._check_day_reset('2025-01-02')
    assert engine.daily_pnl == 0.0

def test_trades_written_to_db(tmp_path):
    engine, db_path = _make_engine(tmp_path)
    engine.pending_trades = [{
        'coin': 'BTC', 'side': 'long',
        'entry_time': 1000000, 'exit_time': 2000000,
        'entry_price': 100.0, 'exit_price': 105.0,
        'size_usd': 50.0, 'pnl': 2.5, 'exit_reason': 'tp1',
        'stop_pct': 0.02, 'tp1_price': 103.0, 'tp2_price': 105.0,
        'tp1_hit': 1, 'tp2_hit': 0,
        'news_score': 0.5, 'macro_score': 0.3, 'trend_score': 1.0,
        'liq_score': 1.0, 'funding_score': 0.0, 'composite': 0.65
    }]
    engine._flush_trades()
    conn = sqlite3.connect(db_path)
    count = conn.execute("SELECT COUNT(*) FROM bt_trades WHERE coin='BTC'").fetchone()[0]
    conn.close()
    assert count == 1
