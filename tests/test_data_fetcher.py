import sqlite3, sys, os, asyncio
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from unittest.mock import patch, AsyncMock
from backtest.data_fetcher import DataFetcher, _fng_to_score
from backtest.schema import create_schema

SAMPLE_CANDLES = [
    {'t': 1700000000000, 'o': 100.0, 'h': 105.0, 'l': 98.0, 'c': 102.0, 'v': 1000.0},
    {'t': 1700000300000, 'o': 102.0, 'h': 106.0, 'l': 101.0, 'c': 104.0, 'v': 1200.0},
]
SAMPLE_FNG = {'data': [
    {'timestamp': '1700000000', 'value': '25', 'value_classification': 'Extreme Fear'},
    {'timestamp': '1699913600', 'value': '75', 'value_classification': 'Extreme Greed'},
]}
SAMPLE_FUNDING = [
    {'time': 1700000000000, 'fundingRate': '0.0001'},
    {'time': 1699996400000, 'fundingRate': '-0.0002'},
]

def test_fetcher_inserts_candles(tmp_path):
    db_path = str(tmp_path / "test.db")
    create_schema(db_path)

    async def run():
        fetcher = DataFetcher(db_path)
        await fetcher._store_candles('BTC', '5m', SAMPLE_CANDLES)

    asyncio.run(run())

    conn = sqlite3.connect(db_path)
    rows = conn.execute("SELECT coin, time_ms FROM bt_candles_5m WHERE coin='BTC'").fetchall()
    conn.close()
    assert len(rows) == 2
    assert rows[0] == ('BTC', 1700000000000)

def test_fetcher_inserts_fng(tmp_path):
    db_path = str(tmp_path / "test.db")
    create_schema(db_path)

    async def run():
        fetcher = DataFetcher(db_path)
        with patch.object(fetcher, '_fetch_fng_raw', new=AsyncMock(return_value=SAMPLE_FNG)):
            await fetcher.fetch_fng()

    asyncio.run(run())

    conn = sqlite3.connect(db_path)
    rows = conn.execute("SELECT date, score FROM bt_fng ORDER BY date").fetchall()
    conn.close()
    assert len(rows) == 2
    # value=25 → fear → score=-1.0
    fear_row = next(r for r in rows if r[1] == -1.0)
    assert fear_row is not None

def test_fetcher_inserts_funding(tmp_path):
    db_path = str(tmp_path / "test.db")
    create_schema(db_path)

    async def run():
        fetcher = DataFetcher(db_path)
        await fetcher._store_funding('BTC', SAMPLE_FUNDING)

    asyncio.run(run())

    conn = sqlite3.connect(db_path)
    rows = conn.execute("SELECT coin, time_ms, rate FROM bt_funding WHERE coin='BTC'").fetchall()
    conn.close()
    assert len(rows) == 2

def test_fng_score_mapping():
    assert _fng_to_score(0)   == -1.0
    assert _fng_to_score(25)  == -1.0
    assert _fng_to_score(50)  ==  0.0
    assert _fng_to_score(75)  ==  1.0
    assert _fng_to_score(100) ==  1.0
