# tests/test_db.py
import sqlite3, sys, os, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from backend.db import create_schema

def test_schema_creates_all_tables(tmp_path):
    db = str(tmp_path / "test.db")
    create_schema(db)
    conn = sqlite3.connect(db)
    tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
    conn.close()
    expected = {'trades', 'coin_signals', 'kill_switch_state',
                'orchestrator_log', 'performance_log', 'funding_rates',
                'market_news', 'macro_snapshots', 'config'}
    assert expected.issubset(tables), f"Missing tables: {expected - tables}"

def test_trades_has_new_columns(tmp_path):
    db = str(tmp_path / "test.db")
    create_schema(db)
    conn = sqlite3.connect(db)
    cols = {r[1] for r in conn.execute("PRAGMA table_info(trades)").fetchall()}
    conn.close()
    new_cols = {'stop_pct', 'tp1_price', 'tp2_price', 'tp1_hit', 'tp2_hit',
                'breakeven_stop', 'mfe', 'mae', 'spread_at_entry', 'atr_at_entry'}
    assert new_cols.issubset(cols), f"Missing trade columns: {new_cols - cols}"

def test_coin_signals_has_trend_liquidity(tmp_path):
    db = str(tmp_path / "test.db")
    create_schema(db)
    conn = sqlite3.connect(db)
    cols = {r[1] for r in conn.execute("PRAGMA table_info(coin_signals)").fetchall()}
    conn.close()
    assert 'trend' in cols
    assert 'liquidity' in cols
    assert 'momentum' not in cols
    assert 'volume' not in cols

def test_kill_switch_state_table(tmp_path):
    db = str(tmp_path / "test.db")
    create_schema(db)
    conn = sqlite3.connect(db)
    cols = {r[1] for r in conn.execute("PRAGMA table_info(kill_switch_state)").fetchall()}
    conn.close()
    assert {'key', 'value', 'updated_at'}.issubset(cols)

def test_idempotent_schema(tmp_path):
    db = str(tmp_path / "test.db")
    create_schema(db)
    create_schema(db)  # must not raise
