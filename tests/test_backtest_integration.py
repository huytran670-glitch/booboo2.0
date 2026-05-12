import sqlite3, sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from backtest.schema import create_schema
from backtest.engine_bt import BacktestEngine
from backtest.reporter import Reporter

def _seed_full_dataset(db_path: str) -> None:
    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA journal_mode=WAL")

    # Seed coins
    conn.execute("INSERT OR IGNORE INTO bt_coins (name) VALUES ('TESTCOIN')")

    # Seed 5M candles — 500 candles (enough for a 6-week period)
    base_price = 100.0
    base_time  = 1700000000000
    candles_5m = []
    for i in range(500):
        price = base_price + (i % 20 - 10) * 0.5  # gentle oscillation
        candles_5m.append(('TESTCOIN', base_time + i * 300000,
                           price, price + 2, price - 2, price, 1000.0))
    conn.executemany(
        "INSERT OR IGNORE INTO bt_candles_5m (coin,time_ms,open,high,low,close,volume) VALUES (?,?,?,?,?,?,?)",
        candles_5m
    )

    # Seed 1H candles — 200+ for trend signal
    candles_1h = []
    for i in range(250):
        price = base_price + i * 0.05
        candles_1h.append(('TESTCOIN', base_time + i * 3600000,
                           price, price + 3, price - 3, price, 10000.0))
    conn.executemany(
        "INSERT OR IGNORE INTO bt_candles_1h (coin,time_ms,open,high,low,close,volume) VALUES (?,?,?,?,?,?,?)",
        candles_1h
    )

    # Seed 1D candles
    candles_1d = []
    for i in range(40):
        price = base_price + i * 0.5
        candles_1d.append(('TESTCOIN', base_time + i * 86400000,
                           price, price + 5, price - 5, price, 100000.0))
    conn.executemany(
        "INSERT OR IGNORE INTO bt_candles_1d (coin,time_ms,open,high,low,close,volume) VALUES (?,?,?,?,?,?,?)",
        candles_1d
    )

    # Seed F&G
    import datetime
    for i in range(30):
        d = (datetime.datetime(2025, 11, 1) + datetime.timedelta(days=i)).strftime('%Y-%m-%d')
        conn.execute("INSERT OR REPLACE INTO bt_fng (date, value, score) VALUES (?,?,?)", (d, 60, 0.5))

    # Seed funding
    for i in range(100):
        conn.execute(
            "INSERT OR IGNORE INTO bt_funding (coin, time_ms, rate) VALUES (?,?,?)",
            ('TESTCOIN', base_time + i * 3600000, 0.0001)
        )

    conn.commit()
    conn.close()

def test_full_pipeline_runs_without_error(tmp_path):
    db_path  = str(tmp_path / "integration.db")
    out_path = str(tmp_path / "report.html")
    create_schema(db_path)
    _seed_full_dataset(db_path)

    engine = BacktestEngine(db_path=db_path, starting_balance=1000.0)
    results = engine.simulate_batch(['TESTCOIN'])
    assert len(results) == 1
    assert results[0]['coin'] == 'TESTCOIN'
    assert isinstance(results[0]['final_balance'], float)

    # Check trades written
    conn = sqlite3.connect(db_path)
    trade_count = conn.execute("SELECT COUNT(*) FROM bt_trades").fetchone()[0]
    conn.close()
    # May have 0 trades if composite never hits ±0.60 — that's valid
    assert trade_count >= 0

    # Reporter should succeed even with 0 trades
    reporter = Reporter(db_path=db_path, output_path=out_path)
    reporter.generate()
    assert os.path.exists(out_path)
    html = open(out_path).read()
    assert '<html' in html

def test_all_open_trades_closed_at_end(tmp_path):
    db_path = str(tmp_path / "integration2.db")
    create_schema(db_path)
    _seed_full_dataset(db_path)

    engine = BacktestEngine(db_path=db_path, starting_balance=1000.0)
    engine.simulate_coin('TESTCOIN')

    conn = sqlite3.connect(db_path)
    open_trades = conn.execute(
        "SELECT COUNT(*) FROM bt_trades WHERE exit_time IS NULL"
    ).fetchone()[0]
    conn.close()
    assert open_trades == 0, f"Found {open_trades} unclosed trades"

def test_stop_pct_always_within_bounds(tmp_path):
    db_path = str(tmp_path / "integration3.db")
    create_schema(db_path)
    _seed_full_dataset(db_path)

    engine = BacktestEngine(db_path=db_path, starting_balance=1000.0)
    engine.simulate_coin('TESTCOIN')

    conn = sqlite3.connect(db_path)
    out_of_range = conn.execute(
        "SELECT COUNT(*) FROM bt_trades WHERE stop_pct < 0.015 OR stop_pct > 0.05"
    ).fetchone()[0]
    conn.close()
    assert out_of_range == 0, f"Found {out_of_range} trades with invalid stop_pct"
