import logging
from collections import deque
from backend.config import CONFIG
from backend.signals.news     import news_signal
from backend.signals.macro    import macro_signal
from backend.signals.trend    import trend_signal
from backend.signals.liquidity import liquidity_signal
from backend.signals.funding  import funding_signal

log = logging.getLogger(__name__)
PRICE_BUFFER = 2100


class BoobooAgent:
    def __init__(self, coin: str, db=None):
        self.coin = coin
        self._db   = db
        self._prices: deque[float] = deque(maxlen=PRICE_BUFFER)
        self.last_atr: float = 0.0
        self._signal_overrides: dict | None = None  # test-only injection point

    def _update_prices(self, price: float) -> None:
        self._prices.append(price)

    def _compute_atr(self) -> float:
        recent = list(self._prices)[-15:]
        if len(recent) < 2:
            return 0.0
        ranges = [abs(recent[i] - recent[i - 1]) for i in range(1, len(recent))]
        return sum(ranges) / len(ranges)

    def compute(self, prices: dict[str, float]) -> tuple[float, str]:
        price = prices.get(self.coin, 0.0)
        if price:
            self._update_prices(price)
        self.last_atr = self._compute_atr()

        if self._signal_overrides is not None:
            ov = self._signal_overrides
            s_news    = ov.get('news', 0.0)
            s_macro   = ov.get('macro', 0.0)
            s_trend   = ov.get('trend', 0.0)
            s_liq     = ov.get('liquidity', 0.0)
            s_funding = ov.get('funding', 0.0)
        elif self._db is not None:
            s_news    = news_signal(self._db)
            s_macro   = macro_signal(self._db, self.coin)
            s_trend   = trend_signal(self.coin)
            s_liq     = liquidity_signal(self.coin)
            s_funding = funding_signal(self.coin, self._db)
        else:
            s_news = s_macro = s_trend = s_liq = s_funding = 0.0

        composite = (
            s_news    * CONFIG['news_weight'] +
            s_macro   * CONFIG['macro_weight'] +
            s_trend   * CONFIG['trend_weight'] +
            s_liq     * CONFIG['liquidity_weight'] +
            s_funding * CONFIG['funding_weight']
        )

        if composite >= CONFIG['long_threshold']:
            decision = 'LONG'
        elif composite <= CONFIG['short_threshold']:
            decision = 'SHORT'
        else:
            decision = 'HOLD'

        log.debug("%s composite=%.3f decision=%s", self.coin, composite, decision)
        return composite, decision
