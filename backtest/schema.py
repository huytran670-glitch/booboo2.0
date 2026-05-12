import sqlite3

def create_schema(db_path: str) -> None:
    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS bt_coins (
            name TEXT PRIMARY KEY
        );

        CREATE TABLE IF NOT EXISTS bt_candles_5m (
            coin    TEXT NOT NULL,
            time_ms INTEGER NOT NULL,
            open    REAL, high REAL, low REAL, close REAL, volume REAL,
            PRIMARY KEY (coin, time_ms)
        );

        CREATE TABLE IF NOT EXISTS bt_candles_1h (
            coin    TEXT NOT NULL,
            time_ms INTEGER NOT NULL,
            open    REAL, high REAL, low REAL, close REAL, volume REAL,
            PRIMARY KEY (coin, time_ms)
        );

        CREATE TABLE IF NOT EXISTS bt_candles_1d (
            coin    TEXT NOT NULL,
            time_ms INTEGER NOT NULL,
            open    REAL, high REAL, low REAL, close REAL, volume REAL,
            PRIMARY KEY (coin, time_ms)
        );

        CREATE TABLE IF NOT EXISTS bt_fng (
            date  TEXT PRIMARY KEY,
            value INTEGER,
            score REAL
        );

        CREATE TABLE IF NOT EXISTS bt_funding (
            coin    TEXT NOT NULL,
            time_ms INTEGER NOT NULL,
            rate    REAL NOT NULL,
            PRIMARY KEY (coin, time_ms)
        );

        CREATE TABLE IF NOT EXISTS bt_trades (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            coin          TEXT NOT NULL,
            side          TEXT NOT NULL,
            entry_time    INTEGER NOT NULL,
            exit_time     INTEGER,
            entry_price   REAL NOT NULL,
            exit_price    REAL,
            size_usd      REAL NOT NULL,
            pnl           REAL,
            exit_reason   TEXT,
            stop_pct      REAL,
            tp1_price     REAL,
            tp2_price     REAL,
            tp1_hit       INTEGER DEFAULT 0,
            tp2_hit       INTEGER DEFAULT 0,
            news_score    REAL,
            macro_score   REAL,
            trend_score   REAL,
            liq_score     REAL,
            funding_score REAL,
            composite     REAL
        );

        CREATE TABLE IF NOT EXISTS bt_run_meta (
            key   TEXT PRIMARY KEY,
            value TEXT
        );
    """)
    conn.commit()
    conn.close()
