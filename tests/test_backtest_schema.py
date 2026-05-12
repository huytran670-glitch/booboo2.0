import sqlite3, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from backtest.schema import create_schema

def test_schema_creates_all_tables(tmp_path):
    db_path = str(tmp_path / "test.db")
    create_schema(db_path)
    conn = sqlite3.connect(db_path)
    tables = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
    conn.close()
    # Filter out sqlite_sequence which is auto-created by SQLite for AUTOINCREMENT
    tables.discard('sqlite_sequence')
    assert tables == {
        'bt_coins', 'bt_candles_5m', 'bt_candles_1h', 'bt_candles_1d',
        'bt_fng', 'bt_funding', 'bt_trades', 'bt_run_meta'
    }

def test_bt_trades_has_required_columns(tmp_path):
    db_path = str(tmp_path / "test.db")
    create_schema(db_path)
    conn = sqlite3.connect(db_path)
    cols = {row[1] for row in conn.execute("PRAGMA table_info(bt_trades)").fetchall()}
    conn.close()
    for col in ['id','coin','side','entry_time','exit_time','entry_price','exit_price',
                'size_usd','pnl','exit_reason','stop_pct','tp1_price','tp2_price',
                'tp1_hit','tp2_hit','news_score','macro_score','trend_score',
                'liq_score','funding_score','composite']:
        assert col in cols, f"Missing column: {col}"
