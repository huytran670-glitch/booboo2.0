"""
Booboo 2.0 Backtest — 3-Wave Orchestrator

RUFLO AGENT DISPATCH PLAN
==========================

Wave 1 — 1 agent (data fetcher):
-----------------------------------
Prompt:
  You are implementing the Wave 1 data fetcher for the Booboo 2.0 backtest.
  Working directory: booboo-trader-v2/
  Run: python backtest/data_fetcher.py backtest/backtest.db
  This fetches 6 months of 5M/1H/1D candles for all Hyperliquid perps,
  180 days of F&G history, and funding history. Writes to backtest/backtest.db.
  When done, report: coin count and total 5M candle row count from bt_coins and bt_candles_5m.
  Do NOT proceed to simulation. Just fetch and report.

Wave 2 — 5 parallel agents (simulation):
-------------------------------------------
Coins are split into 5 batches of ~40 each. Each agent runs:
  python backtest/engine_bt.py backtest/backtest.db "BTC,ETH,SOL,..."
  (comma-separated coin list for that batch)

Agent-Sim-1 prompt:
  Run the backtest simulation for your coin batch.
  Working directory: booboo-trader-v2/
  Command: python backtest/engine_bt.py backtest/backtest.db "<BATCH_1_COINS>"
  Each coin starts with $1,000 independently. Write bt_trades rows for your batch.
  When done, report: number of trades written and avg return across your coins.

(Repeat prompt structure for Agent-Sim-2 through Agent-Sim-5 with their coin batches)

Wave 3 — 1 agent (reporter):
-----------------------------------
Prompt:
  Generate the backtest HTML report.
  Working directory: booboo-trader-v2/
  Command: python backtest/reporter.py backtest/backtest.db backtest/report.html
  When done, confirm that backtest/report.html was created and report file size.

==========================
"""

import sqlite3, sys, logging
from backtest.schema import create_schema
from backtest.data_fetcher import DataFetcher
from backtest.engine_bt import BacktestEngine
from backtest.reporter import Reporter
import asyncio

log = logging.getLogger(__name__)

DB_PATH  = 'backtest/backtest.db'
OUT_PATH = 'backtest/report.html'


def get_all_coins(db_path: str) -> list[str]:
    conn  = sqlite3.connect(db_path)
    coins = [r[0] for r in conn.execute("SELECT name FROM bt_coins ORDER BY name").fetchall()]
    conn.close()
    return coins


def split_batches(coins: list[str], n: int) -> list[list[str]]:
    size = (len(coins) + n - 1) // n
    return [coins[i:i + size] for i in range(0, len(coins), size)]


def run_full(db_path=DB_PATH, out_path=OUT_PATH) -> None:
    logging.basicConfig(level=logging.INFO)

    # Wave 1
    log.info("=== Wave 1: Fetching data ===")
    asyncio.run(DataFetcher(db_path).run())

    # Wave 2
    log.info("=== Wave 2: Simulating ===")
    coins   = get_all_coins(db_path)
    batches = split_batches(coins, 5)
    for i, batch in enumerate(batches):
        log.info("Simulating batch %d/%d (%d coins)", i + 1, len(batches), len(batch))
        engine = BacktestEngine(db_path=db_path, starting_balance=1000.0)
        results = engine.simulate_batch(batch)
        avg_ret = sum(r['final_balance'] - 1000.0 for r in results) / len(results) if results else 0
        log.info("Batch %d done. Avg P&L: $%.2f", i + 1, avg_ret)

    # Wave 3
    log.info("=== Wave 3: Generating report ===")
    Reporter(db_path=db_path, output_path=out_path).generate()
    log.info("Done. Open %s in your browser.", out_path)


if __name__ == '__main__':
    db  = sys.argv[1] if len(sys.argv) > 1 else DB_PATH
    out = sys.argv[2] if len(sys.argv) > 2 else OUT_PATH
    run_full(db, out)
