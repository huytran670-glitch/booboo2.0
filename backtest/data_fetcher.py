import asyncio, aiohttp, sqlite3, logging, time
from datetime import datetime, timezone
from backtest.schema import create_schema

HL_API = "https://api.hyperliquid.xyz/info"
FNG_API = "https://api.alternative.me/fng/"
BATCH_SIZE = 10
BATCH_DELAY = 0.2
SIX_MONTHS_MS = 180 * 24 * 3600 * 1000

log = logging.getLogger(__name__)

def _fng_to_score(value: int) -> float:
    if value <= 25:
        return -1.0
    elif value <= 45:
        return -0.5
    elif value <= 54:
        return 0.0
    elif value < 75:
        return 0.5
    else:
        return 1.0


class DataFetcher:
    def __init__(self, db_path: str):
        self.db_path = db_path

    def _conn(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.execute("PRAGMA journal_mode=WAL")
        return conn

    async def _fetch_candles(self, session: aiohttp.ClientSession, coin: str, interval: str) -> list[dict]:
        end_ms   = int(time.time() * 1000)
        start_ms = end_ms - SIX_MONTHS_MS
        payload  = {
            "type": "candleSnapshot",
            "req": {"coin": coin, "interval": interval, "startTime": start_ms, "endTime": end_ms}
        }
        try:
            async with session.post(HL_API, json=payload, timeout=aiohttp.ClientTimeout(total=30)) as resp:
                if resp.status != 200:
                    log.warning("candleSnapshot %s %s → %d", coin, interval, resp.status)
                    return []
                data = await resp.json()
                return data if isinstance(data, list) else []
        except Exception as e:
            log.warning("candleSnapshot %s %s failed: %s", coin, interval, e)
            return []

    async def _store_candles(self, coin: str, interval: str, candles: list[dict]) -> None:
        table = {'5m': 'bt_candles_5m', '1h': 'bt_candles_1h', '1d': 'bt_candles_1d'}[interval]
        rows  = [(coin, c['t'], c['o'], c['h'], c['l'], c['c'], c['v']) for c in candles]
        conn  = self._conn()
        conn.executemany(
            f"INSERT OR IGNORE INTO {table} (coin,time_ms,open,high,low,close,volume) VALUES (?,?,?,?,?,?,?)",
            rows
        )
        conn.commit()
        conn.close()

    async def fetch_coins(self, session: aiohttp.ClientSession) -> list[str]:
        payload = {"type": "metaAndAssetCtxs"}
        try:
            async with session.post(HL_API, json=payload, timeout=aiohttp.ClientTimeout(total=30)) as resp:
                data = await resp.json()
            coins = [asset['name'] for asset in data[0]['universe']]
        except Exception as e:
            log.error("Failed to fetch coins: %s", e)
            return []
        conn  = self._conn()
        conn.executemany("INSERT OR IGNORE INTO bt_coins (name) VALUES (?)", [(c,) for c in coins])
        conn.commit()
        conn.close()
        log.info("Fetched %d coins", len(coins))
        return coins

    async def fetch_candles_for_coin(self, session: aiohttp.ClientSession, coin: str) -> None:
        for interval in ('5m', '1h', '1d'):
            candles = await self._fetch_candles(session, coin, interval)
            if candles:
                await self._store_candles(coin, interval, candles)
            log.debug("%s %s → %d candles", coin, interval, len(candles))

    async def _fetch_fng_raw(self, session: aiohttp.ClientSession = None) -> dict:
        url = f"{FNG_API}?limit=180&format=json"
        timeout = aiohttp.ClientTimeout(total=30)
        if session is not None:
            async with session.get(url, timeout=timeout) as resp:
                return await resp.json()
        async with aiohttp.ClientSession() as s:
            async with s.get(url, timeout=timeout) as resp:
                return await resp.json()

    async def fetch_fng(self, session: aiohttp.ClientSession = None) -> None:
        data = await self._fetch_fng_raw(session)
        rows = []
        for entry in data.get('data', []):
            ts    = int(entry['timestamp'])
            value = int(entry['value'])
            date  = datetime.fromtimestamp(ts, tz=timezone.utc).strftime('%Y-%m-%d')
            score = _fng_to_score(value)
            rows.append((date, value, score))
        conn = self._conn()
        conn.executemany("INSERT OR REPLACE INTO bt_fng (date, value, score) VALUES (?,?,?)", rows)
        conn.commit()
        conn.close()
        log.info("Stored %d F&G entries", len(rows))

    async def _store_funding(self, coin: str, funding_data: list[dict]) -> None:
        rows = [(coin, int(r['time']), float(r['fundingRate'])) for r in funding_data]
        conn = self._conn()
        conn.executemany(
            "INSERT OR IGNORE INTO bt_funding (coin, time_ms, rate) VALUES (?,?,?)", rows
        )
        conn.commit()
        conn.close()

    async def fetch_funding_for_coin(self, session: aiohttp.ClientSession, coin: str) -> None:
        end_ms   = int(time.time() * 1000)
        start_ms = end_ms - SIX_MONTHS_MS
        payload  = {"type": "fundingHistory", "coin": coin, "startTime": start_ms}
        try:
            async with session.post(HL_API, json=payload, timeout=aiohttp.ClientTimeout(total=30)) as resp:
                if resp.status != 200:
                    log.warning("fundingHistory %s → %d", coin, resp.status)
                    return
                data = await resp.json()
                if data:
                    await self._store_funding(coin, data)
        except Exception as e:
            log.warning("fundingHistory %s failed: %s", coin, e)

    async def run(self) -> None:
        create_schema(self.db_path)
        async with aiohttp.ClientSession() as session:
            coins = await self.fetch_coins(session)
            await self.fetch_fng(session)

            for i in range(0, len(coins), BATCH_SIZE):
                batch = coins[i:i + BATCH_SIZE]
                await asyncio.gather(*[self.fetch_candles_for_coin(session, c) for c in batch])
                await asyncio.gather(*[self.fetch_funding_for_coin(session, c) for c in batch])
                log.info("Batch %d/%d done", i // BATCH_SIZE + 1, (len(coins) + BATCH_SIZE - 1) // BATCH_SIZE)
                await asyncio.sleep(BATCH_DELAY)

        conn = self._conn()
        count = conn.execute("SELECT COUNT(*) FROM bt_candles_5m").fetchone()[0]
        coins_count = conn.execute("SELECT COUNT(*) FROM bt_coins").fetchone()[0]
        conn.execute("INSERT OR REPLACE INTO bt_run_meta VALUES (?,?)", ('status', 'data_fetched'))
        conn.execute("INSERT OR REPLACE INTO bt_run_meta VALUES (?,?)", ('coin_count', str(coins_count)))
        conn.execute("INSERT OR REPLACE INTO bt_run_meta VALUES (?,?)", ('candle_rows_5m', str(count)))
        conn.commit()
        conn.close()
        log.info("Done. %d coins, %d 5M candle rows.", coins_count, count)


if __name__ == '__main__':
    import logging, sys
    logging.basicConfig(level=logging.INFO)
    db_path = sys.argv[1] if len(sys.argv) > 1 else 'backtest/backtest.db'
    asyncio.run(DataFetcher(db_path).run())
