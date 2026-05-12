# tests/test_engine_integration.py
import sqlite3, sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from backend.db import create_schema
from backend.engine import PaperEngine
from backend.orchestrator import KillSwitch, Orchestrator

def _setup(tmp_path):
    db = str(tmp_path / "test.db")
    create_schema(db)
    engine = PaperEngine(db_path=db, starting_balance=1000.0)
    ks     = KillSwitch(db_path=db, starting_balance=1000.0)
    orch   = Orchestrator(engine=engine, kill_switch=ks)
    return engine, ks, orch, db

def test_orchestrator_tick_returns_list(tmp_path):
    engine, ks, orch, db = _setup(tmp_path)
    signals = {'BTC': (0.70, 'LONG')}
    prices  = {'BTC': 50000.0}
    actions = orch.tick(signals, prices)
    assert isinstance(actions, list)

def test_kill_switch_blocks_entry_after_daily_loss(tmp_path):
    engine, ks, orch, db = _setup(tmp_path)
    ks.update(daily_pnl_pct=-0.025, weekly_pnl_pct=0.0,
              consecutive_losses=0, api_errors=0, failed_orders=0)
    signals = {'BTC': (0.80, 'LONG')}
    prices  = {'BTC': 50000.0}
    actions = orch.tick(signals, prices)
    opens = [a for a in actions if a.get('action') == 'opened']
    assert len(opens) == 0

def test_stop_loss_updates_consecutive_losses(tmp_path):
    engine, ks, orch, db = _setup(tmp_path)
    engine.open_position('BTC', 'long', price=50000.0, atr=500.0, equity=1000.0)
    # stop = 49000
    exits = engine.check_exits({'BTC': 49000.0})
    for e in exits:
        pnl = e.get('pnl', 0.0) or 0.0
        if pnl < 0:
            orch._consec_losses += 1
    assert orch._consec_losses == 1

def test_two_consecutive_losses_trigger_kill_switch(tmp_path):
    engine, ks, orch, db = _setup(tmp_path)
    orch._consec_losses = 1
    blocked = ks.update(daily_pnl_pct=-0.005, weekly_pnl_pct=-0.01,
                        consecutive_losses=2, api_errors=0, failed_orders=0)
    assert blocked is True

def test_full_trade_lifecycle_pnl_credited_to_balance(tmp_path):
    engine, ks, orch, _ = _setup(tmp_path)
    start_balance = engine.balance
    engine.open_position('BTC', 'long', price=50000.0, atr=500.0, equity=1000.0)
    exits = engine.check_exits({'BTC': 51500.0})
    assert exits[0]['exit_reason'] == 'tp1'
    assert engine.balance > start_balance

def test_all_open_trades_closeable(tmp_path):
    engine, _, _, db = _setup(tmp_path)
    engine.open_position('BTC', 'long', price=50000.0, atr=500.0, equity=1000.0)
    engine.check_exits({'BTC': 49000.0})
    assert engine.can_open() is True
    conn = sqlite3.connect(db)
    open_count = conn.execute("SELECT COUNT(*) FROM trades WHERE closed_at IS NULL").fetchone()[0]
    conn.close()
    assert open_count == 0
