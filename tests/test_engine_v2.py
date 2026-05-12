# tests/test_engine_v2.py
import sqlite3, sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from backend.db import create_schema
from backend.engine import PaperEngine

def _make_engine(tmp_path):
    db = str(tmp_path / "test.db")
    create_schema(db)
    return PaperEngine(db_path=db, starting_balance=1000.0), db

def test_open_position_returns_trade_id(tmp_path):
    eng, _ = _make_engine(tmp_path)
    trade_id = eng.open_position('BTC', 'long', price=50000.0, atr=500.0, equity=1000.0)
    assert isinstance(trade_id, int)
    assert trade_id > 0

def test_size_usd_formula(tmp_path):
    eng, db = _make_engine(tmp_path)
    # stop_pct = clamp(500/50000*2, 0.015, 0.05) = clamp(0.02, 0.015, 0.05) = 0.02
    # pos_usd = (1000 * 0.005) / 0.02 = 250
    trade_id = eng.open_position('BTC', 'long', price=50000.0, atr=500.0, equity=1000.0)
    conn = sqlite3.connect(db)
    row = conn.execute("SELECT size_usd, stop_pct FROM trades WHERE id=?", (trade_id,)).fetchone()
    conn.close()
    assert abs(row[0] - 250.0) < 0.01
    assert abs(row[1] - 0.02) < 0.0001

def test_stop_pct_clamped_at_min(tmp_path):
    eng, db = _make_engine(tmp_path)
    # atr/price*2 = 10/50000*2 = 0.0004 → clamped to 0.015
    trade_id = eng.open_position('BTC', 'long', price=50000.0, atr=10.0, equity=1000.0)
    conn = sqlite3.connect(db)
    row = conn.execute("SELECT stop_pct FROM trades WHERE id=?", (trade_id,)).fetchone()
    conn.close()
    assert abs(row[0] - 0.015) < 0.0001

def test_stop_pct_clamped_at_max(tmp_path):
    eng, db = _make_engine(tmp_path)
    # atr/price*2 = 2000/10000*2 = 0.4 → clamped to 0.05
    trade_id = eng.open_position('ETH', 'long', price=10000.0, atr=2000.0, equity=1000.0)
    conn = sqlite3.connect(db)
    row = conn.execute("SELECT stop_pct FROM trades WHERE id=?", (trade_id,)).fetchone()
    conn.close()
    assert abs(row[0] - 0.05) < 0.0001

def test_tp1_tp2_prices_stored(tmp_path):
    eng, db = _make_engine(tmp_path)
    trade_id = eng.open_position('BTC', 'long', price=50000.0, atr=500.0, equity=1000.0)
    conn = sqlite3.connect(db)
    row = conn.execute("SELECT tp1_price, tp2_price, stop_pct FROM trades WHERE id=?", (trade_id,)).fetchone()
    conn.close()
    # stop_pct=0.02, stop_dist=50000*0.02=1000, R=1000
    # tp1 = 50000 + 1.5*1000 = 51500
    # tp2 = 50000 + 2.5*1000 = 52500
    assert abs(row[0] - 51500.0) < 0.01
    assert abs(row[1] - 52500.0) < 0.01

def test_cannot_open_two_positions(tmp_path):
    eng, _ = _make_engine(tmp_path)
    eng.open_position('BTC', 'long', price=50000.0, atr=500.0, equity=1000.0)
    result = eng.open_position('ETH', 'long', price=3000.0, atr=30.0, equity=1000.0)
    assert result is None

def test_can_open_returns_true_when_empty(tmp_path):
    eng, _ = _make_engine(tmp_path)
    assert eng.can_open() is True

def test_can_open_returns_false_when_position_open(tmp_path):
    eng, _ = _make_engine(tmp_path)
    eng.open_position('BTC', 'long', price=50000.0, atr=500.0, equity=1000.0)
    assert eng.can_open() is False

def test_stop_loss_exit_long(tmp_path):
    eng, db = _make_engine(tmp_path)
    eng.open_position('BTC', 'long', price=50000.0, atr=500.0, equity=1000.0)
    # stop = 50000 * (1 - 0.02) = 49000
    exits = eng.check_exits({'BTC': 49000.0})
    assert len(exits) == 1
    assert exits[0]['exit_reason'] == 'stop_loss'
    assert exits[0]['pnl'] < 0

def test_tp1_partial_close_long(tmp_path):
    eng, db = _make_engine(tmp_path)
    trade_id = eng.open_position('BTC', 'long', price=50000.0, atr=500.0, equity=1000.0)
    # tp1 = 51500
    exits = eng.check_exits({'BTC': 51500.0})
    assert len(exits) == 1
    assert exits[0]['exit_reason'] == 'tp1'
    # Trade still open after TP1 (partial)
    assert eng.has_open_for_coin('BTC')
    # Verify tp1_hit=1 in DB
    conn = sqlite3.connect(db)
    row = conn.execute("SELECT tp1_hit FROM trades WHERE id=?", (trade_id,)).fetchone()
    conn.close()
    assert row[0] == 1

def test_tp2_partial_close_long(tmp_path):
    eng, db = _make_engine(tmp_path)
    trade_id = eng.open_position('BTC', 'long', price=50000.0, atr=500.0, equity=1000.0)
    eng.check_exits({'BTC': 51500.0})  # hit TP1
    exits = eng.check_exits({'BTC': 52500.0})  # hit TP2
    assert len(exits) == 1
    assert exits[0]['exit_reason'] == 'tp2'
    assert eng.has_open_for_coin('BTC')  # runner still open

def test_stop_loss_exit_short(tmp_path):
    eng, _ = _make_engine(tmp_path)
    eng.open_position('BTC', 'short', price=50000.0, atr=500.0, equity=1000.0)
    # stop for short = 50000 * (1 + 0.02) = 51000
    exits = eng.check_exits({'BTC': 51000.0})
    assert len(exits) == 1
    assert exits[0]['exit_reason'] == 'stop_loss'

def test_no_exit_when_price_within_range(tmp_path):
    eng, _ = _make_engine(tmp_path)
    eng.open_position('BTC', 'long', price=50000.0, atr=500.0, equity=1000.0)
    exits = eng.check_exits({'BTC': 50500.0})
    assert len(exits) == 0

def test_balance_updated_after_stop(tmp_path):
    eng, _ = _make_engine(tmp_path)
    eng.open_position('BTC', 'long', price=50000.0, atr=500.0, equity=1000.0)
    before = eng.balance
    eng.check_exits({'BTC': 49000.0})
    assert eng.balance != before
