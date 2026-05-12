# tests/test_kill_switch.py
import sqlite3, sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from backend.db import create_schema
from backend.orchestrator import KillSwitch

def _make_ks(tmp_path):
    db = str(tmp_path / "test.db")
    create_schema(db)
    return KillSwitch(db_path=db, starting_balance=1000.0), db

def test_kill_switch_initial_state_not_blocked(tmp_path):
    ks, _ = _make_ks(tmp_path)
    state = ks.state()
    assert state['blocked'] is False

def test_kill_switch_blocks_on_daily_loss(tmp_path):
    ks, _ = _make_ks(tmp_path)
    blocked = ks.update(daily_pnl_pct=-0.021, weekly_pnl_pct=0.0,
                        consecutive_losses=0, api_errors=0, failed_orders=0)
    assert blocked is True
    assert 'daily' in ks.state()['reason'].lower()

def test_kill_switch_blocks_on_weekly_loss(tmp_path):
    ks, _ = _make_ks(tmp_path)
    blocked = ks.update(daily_pnl_pct=0.0, weekly_pnl_pct=-0.065,
                        consecutive_losses=0, api_errors=0, failed_orders=0)
    assert blocked is True
    assert 'weekly' in ks.state()['reason'].lower()

def test_kill_switch_blocks_on_consecutive_losses(tmp_path):
    ks, _ = _make_ks(tmp_path)
    blocked = ks.update(daily_pnl_pct=0.0, weekly_pnl_pct=0.0,
                        consecutive_losses=2, api_errors=0, failed_orders=0)
    assert blocked is True
    assert 'consecutive' in ks.state()['reason'].lower()

def test_kill_switch_blocks_on_api_errors(tmp_path):
    ks, _ = _make_ks(tmp_path)
    blocked = ks.update(daily_pnl_pct=0.0, weekly_pnl_pct=0.0,
                        consecutive_losses=0, api_errors=5, failed_orders=0)
    assert blocked is True

def test_kill_switch_blocks_on_failed_orders(tmp_path):
    ks, _ = _make_ks(tmp_path)
    blocked = ks.update(daily_pnl_pct=0.0, weekly_pnl_pct=0.0,
                        consecutive_losses=0, api_errors=0, failed_orders=3)
    assert blocked is True

def test_kill_switch_no_block_under_limits(tmp_path):
    ks, _ = _make_ks(tmp_path)
    blocked = ks.update(daily_pnl_pct=-0.01, weekly_pnl_pct=-0.03,
                        consecutive_losses=1, api_errors=2, failed_orders=1)
    assert blocked is False

def test_kill_switch_reset_clears_state(tmp_path):
    ks, _ = _make_ks(tmp_path)
    ks.update(daily_pnl_pct=-0.03, weekly_pnl_pct=0.0,
              consecutive_losses=0, api_errors=0, failed_orders=0)
    assert ks.state()['blocked'] is True
    ks.reset()
    assert ks.state()['blocked'] is False

def test_kill_switch_persists_across_instances(tmp_path):
    ks, db = _make_ks(tmp_path)
    ks.update(daily_pnl_pct=-0.03, weekly_pnl_pct=0.0,
              consecutive_losses=0, api_errors=0, failed_orders=0)
    ks2 = KillSwitch(db_path=db, starting_balance=1000.0)
    assert ks2.state()['blocked'] is True
