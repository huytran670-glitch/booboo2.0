# backend/trader.py
import asyncio, logging
from backend.hyperliquid import fetch_all_mids
from backend.signals.news      import NewsFetcher, news_signal
from backend.signals.macro     import MacroFetcher, macro_signal
from backend.signals.funding   import FundingFetcher, funding_signal
from backend.signals.trend     import TrendFetcher, trend_signal
from backend.signals.liquidity import LiquidityFetcher, liquidity_signal

log = logging.getLogger(__name__)


class Trader:
    def __init__(self, db, engine, orchestrator, agents: dict):
        self._db          = db
        self._engine      = engine
        self._orch        = orchestrator
        self._agents      = agents          # coin → BoobooAgent
        self._prices:  dict[str, float] = {}
        self._running = False

    async def start(self) -> None:
        coins = list(self._agents.keys())
        self._running = True
        tasks = [
            asyncio.create_task(self._poll_prices()),
            asyncio.create_task(NewsFetcher(self._db).run_loop()),
            asyncio.create_task(MacroFetcher(self._db).run_loop()),
            asyncio.create_task(FundingFetcher(self._db).run_loop()),
            asyncio.create_task(TrendFetcher(coins).start()),
            asyncio.create_task(LiquidityFetcher(coins).start()),
        ]
        try:
            await asyncio.gather(*tasks)
        except asyncio.CancelledError:
            self._running = False
            for t in tasks:
                t.cancel()
            raise

    async def _poll_prices(self) -> None:
        while self._running:
            try:
                mids = await fetch_all_mids()
                self._prices.update(mids)
                signals = {}
                for coin, agent in self._agents.items():
                    composite, decision = agent.compute(self._prices)
                    signals[coin] = (composite, decision)
                    self._record_signal(coin, composite, decision, agent)
                self._orch.tick(signals, self._prices, self._agents)
            except asyncio.CancelledError:
                break
            except Exception as exc:
                log.error("poll_prices error: %s", exc)
            await asyncio.sleep(1)

    def _record_signal(self, coin: str, composite: float, decision: str, agent) -> None:
        try:
            self._db.execute(
                """INSERT INTO coin_signals
                   (coin, composite, decision, news, macro, trend, liquidity, funding)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (coin, composite, decision,
                 news_signal(self._db), macro_signal(self._db, coin),
                 trend_signal(coin), liquidity_signal(coin),
                 funding_signal(coin, self._db)),
            )
            self._db.commit()
        except Exception as exc:
            log.warning("record_signal failed: %s", exc)

    def stop(self) -> None:
        self._running = False

    def get_prices(self) -> dict[str, float]:
        return dict(self._prices)
