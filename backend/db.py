# backend/db.py
import sqlite3

def create_schema(db_path: str) -> None:
    conn = sqlite3.connect(db_path)
    try:
        conn.executescript("""
        PRAGMA journal_mode=WAL;

        CREATE TABLE IF NOT EXISTS trades (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            coin            TEXT NOT NULL,
            side            TEXT NOT NULL,
            mode            TEXT NOT NULL DEFAULT 'paper',
            size_usd        REAL NOT NULL,
            entry_price     REAL NOT NULL,
            exit_price      REAL,
            pnl             REAL,
            exit_reason     TEXT,
            opened_at       DATETIME DEFAULT CURRENT_TIMESTAMP,
            closed_at       DATETIME,
            stop_pct        REAL,
            tp1_price       REAL,
            tp2_price       REAL,
            tp1_hit         INTEGER DEFAULT 0,
            tp2_hit         INTEGER DEFAULT 0,
            breakeven_stop  INTEGER DEFAULT 0,
            mfe             REAL DEFAULT 0,
            mae             REAL DEFAULT 0,
            spread_at_entry REAL,
            atr_at_entry    REAL
        );

        CREATE TABLE IF NOT EXISTS coin_signals (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            coin        TEXT NOT NULL,
            composite   REAL,
            decision    TEXT,
            news        REAL,
            macro       REAL,
            trend       REAL DEFAULT 0,
            liquidity   REAL DEFAULT 0,
            funding     REAL,
            created_at  DATETIME DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS kill_switch_state (
            key         TEXT PRIMARY KEY,
            value       TEXT NOT NULL,
            updated_at  DATETIME DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS orchestrator_log (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            event       TEXT NOT NULL,
            coin        TEXT,
            detail      TEXT,
            created_at  DATETIME DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS performance_log (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            balance     REAL,
            open_trades INTEGER,
            total_pnl   REAL,
            recorded_at DATETIME DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS funding_rates (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            coin        TEXT NOT NULL,
            mark_px     REAL,
            oracle_px   REAL,
            funding     REAL,
            fetched_at  DATETIME DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS market_news (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            source      TEXT,
            score       REAL,
            fetched_at  DATETIME DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS macro_snapshots (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            coin        TEXT NOT NULL,
            score       REAL,
            fetched_at  DATETIME DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS config (
            key     TEXT PRIMARY KEY,
            value   TEXT
        );
    """)
    finally:
        conn.close()


def get_conn(db_path: str) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    return conn
