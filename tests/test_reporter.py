import sqlite3, sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from backtest.reporter import Reporter
from backtest.schema import create_schema

def _seed_trades(conn):
    trades = [
        ('BTC','long', 1700000000000, 1700003600000, 100.0, 103.0, 50.0, 1.5, 'tp1',  0.02, 103.0, 105.0, 1, 0, 0.5, 0.3, 1.0, 1.0, 0.0, 0.65),
        ('BTC','long', 1700007200000, 1700010800000, 102.0,  99.0, 50.0,-1.5, 'stop_loss',0.02,104.06,106.1,0,0,0.4,0.2,1.0,0.5,-0.1,0.60),
        ('ETH','short',1700000000000, 1700007200000, 200.0, 197.0, 30.0, 0.9, 'tp2',  0.02, 197.0, 195.0, 1, 1, -0.5,0.1,-1.0,0.0,0.1, -0.62),
    ]
    conn.executemany("""
        INSERT INTO bt_trades
        (coin,side,entry_time,exit_time,entry_price,exit_price,size_usd,pnl,
         exit_reason,stop_pct,tp1_price,tp2_price,tp1_hit,tp2_hit,
         news_score,macro_score,trend_score,liq_score,funding_score,composite)
        VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
    """, trades)
    conn.commit()

def test_reporter_generates_html(tmp_path):
    db_path  = str(tmp_path / "test.db")
    out_path = str(tmp_path / "report.html")
    create_schema(db_path)
    conn = sqlite3.connect(db_path)
    _seed_trades(conn)
    conn.close()

    reporter = Reporter(db_path=db_path, output_path=out_path)
    reporter.generate()

    assert os.path.exists(out_path)
    html = open(out_path).read()
    assert '<html' in html
    assert 'Chart.js' in html or 'chart.js' in html.lower()

def test_reporter_includes_summary_stats(tmp_path):
    db_path  = str(tmp_path / "test.db")
    out_path = str(tmp_path / "report.html")
    create_schema(db_path)
    conn = sqlite3.connect(db_path)
    _seed_trades(conn)
    conn.close()

    reporter = Reporter(db_path=db_path, output_path=out_path)
    reporter.generate()

    html = open(out_path).read()
    assert 'BTC' in html
    assert 'ETH' in html
    assert 'stop_loss' in html or 'Stop Loss' in html

def test_reporter_includes_per_coin_table(tmp_path):
    db_path  = str(tmp_path / "test.db")
    out_path = str(tmp_path / "report.html")
    create_schema(db_path)
    conn = sqlite3.connect(db_path)
    _seed_trades(conn)
    conn.close()

    reporter = Reporter(db_path=db_path, output_path=out_path)
    reporter.generate()

    html = open(out_path).read()
    assert 'Win Rate' in html or 'win_rate' in html.lower()
    assert 'BTC' in html
    assert 'ETH' in html

def test_reporter_empty_db(tmp_path):
    db_path  = str(tmp_path / "empty.db")
    out_path = str(tmp_path / "report.html")
    create_schema(db_path)
    # No trades seeded

    reporter = Reporter(db_path=db_path, output_path=out_path)
    reporter.generate()  # must not raise

    assert os.path.exists(out_path)
    html = open(out_path).read()
    assert '<html' in html
