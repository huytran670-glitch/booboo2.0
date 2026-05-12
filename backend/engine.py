# backend/engine.py
import sqlite3, logging
from dataclasses import dataclass, field
from typing import Optional
from backend.config import CONFIG

log = logging.getLogger(__name__)


@dataclass
class _Trade:
    id:            int
    coin:          str
    side:          str
    entry_price:   float
    size_usd:      float
    stop_pct:      float
    tp1_price:     float
    tp2_price:     float
    atr_at_entry:  float
    tp1_hit:       bool = False
    tp2_hit:       bool = False
    breakeven_stop: bool = False
    peak_price:    float = 0.0
    remaining_usd: float = 0.0

    def stop_price(self) -> float:
        if self.side == 'long':
            return self.entry_price * (1 - self.stop_pct)
        return self.entry_price * (1 + self.stop_pct)


class PaperEngine:
    def __init__(self, db_path: str, starting_balance: float = 1000.0):
        self.db_path = db_path
        self.balance = starting_balance
        self._open_trades: dict[str, _Trade] = {}  # coin → trade

    def can_open(self) -> bool:
        return len(self._open_trades) < CONFIG['max_open_positions']

    def has_open_for_coin(self, coin: str) -> bool:
        return coin in self._open_trades

    def open_position(
        self,
        coin: str,
        side: str,
        price: float,
        atr: float,
        equity: float,
        spread_at_entry: float = 0.0,
        mode: str = 'paper',
    ) -> Optional[int]:
        if not self.can_open():
            return None
        if coin in self._open_trades:
            return None

        stop_pct = max(
            CONFIG['min_stop_pct'],
            min(CONFIG['max_stop_pct'], atr / price * CONFIG['atr_stop_mult']),
        )
        size_usd = (equity * CONFIG['risk_per_trade']) / stop_pct
        stop_dist = price * stop_pct

        if side == 'long':
            tp1_price = price + stop_dist * CONFIG['tp1_r']
            tp2_price = price + stop_dist * CONFIG['tp2_r']
        else:
            tp1_price = price - stop_dist * CONFIG['tp1_r']
            tp2_price = price - stop_dist * CONFIG['tp2_r']

        conn = sqlite3.connect(self.db_path)
        try:
            cur = conn.execute(
                """INSERT INTO trades
                   (coin, side, mode, size_usd, entry_price, stop_pct, tp1_price, tp2_price,
                    atr_at_entry, spread_at_entry)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (coin, side, mode, size_usd, price, stop_pct, tp1_price, tp2_price,
                 atr, spread_at_entry),
            )
            trade_id = cur.lastrowid
            conn.commit()
        finally:
            conn.close()

        self._open_trades[coin] = _Trade(
            id=trade_id, coin=coin, side=side,
            entry_price=price, size_usd=size_usd, stop_pct=stop_pct,
            tp1_price=tp1_price, tp2_price=tp2_price, atr_at_entry=atr,
            peak_price=price, remaining_usd=size_usd,
        )
        log.info("opened %s %s @ %.4f size=%.2f stop_pct=%.4f", side, coin, price, size_usd, stop_pct)
        return trade_id

    def check_exits(self, prices: dict[str, float]) -> list[dict]:
        events = []
        for coin, t in list(self._open_trades.items()):
            price = prices.get(coin)
            if price is None:
                continue
            event = self._check_trade(t, price)
            if event:
                events.append(event)
        return events

    def _check_trade(self, t: _Trade, price: float) -> Optional[dict]:
        # stop loss (or breakeven stop)
        stop = t.entry_price if t.breakeven_stop else t.stop_price()
        hit_stop = (t.side == 'long' and price <= stop) or (t.side == 'short' and price >= stop)
        if hit_stop:
            return self._close_trade(t, price, 'stop_loss', t.remaining_usd)

        # TP1
        if not t.tp1_hit:
            hit_tp1 = (t.side == 'long' and price >= t.tp1_price) or \
                      (t.side == 'short' and price <= t.tp1_price)
            if hit_tp1:
                close_usd = t.size_usd * CONFIG['tp1_close_pct']
                t.remaining_usd -= close_usd
                t.tp1_hit = True
                t.breakeven_stop = True
                pnl = self._calc_pnl(t, t.tp1_price, close_usd)
                self.balance += close_usd + pnl
                self._update_db_tp1(t)
                return {'coin': t.coin, 'exit_reason': 'tp1', 'price': t.tp1_price,
                        'pnl': pnl, 'close_usd': close_usd, 'trade_id': t.id}

        # TP2
        if t.tp1_hit and not t.tp2_hit:
            hit_tp2 = (t.side == 'long' and price >= t.tp2_price) or \
                      (t.side == 'short' and price <= t.tp2_price)
            if hit_tp2:
                close_usd = t.size_usd * CONFIG['tp2_close_pct']
                t.remaining_usd -= close_usd
                t.tp2_hit = True
                pnl = self._calc_pnl(t, t.tp2_price, close_usd)
                self.balance += close_usd + pnl
                self._update_db_tp2(t)
                return {'coin': t.coin, 'exit_reason': 'tp2', 'price': t.tp2_price,
                        'pnl': pnl, 'close_usd': close_usd, 'trade_id': t.id}

        # runner trail (after TP2 hit)
        if t.tp1_hit and t.tp2_hit:
            if t.side == 'long':
                t.peak_price = max(t.peak_price, price)
                trail_stop = t.peak_price - t.atr_at_entry * 2
                if price <= trail_stop:
                    return self._close_trade(t, price, 'runner', t.remaining_usd)
            else:
                t.peak_price = min(t.peak_price, price)
                trail_stop = t.peak_price + t.atr_at_entry * 2
                if price >= trail_stop:
                    return self._close_trade(t, price, 'runner', t.remaining_usd)

        return None

    def _close_trade(self, t: _Trade, price: float, reason: str, close_usd: float) -> dict:
        pnl = self._calc_pnl(t, price, close_usd)
        conn = sqlite3.connect(self.db_path)
        try:
            conn.execute(
                "UPDATE trades SET exit_price=?, pnl=?, exit_reason=?, closed_at=CURRENT_TIMESTAMP WHERE id=?",
                (price, pnl, reason, t.id),
            )
            conn.commit()
        finally:
            conn.close()
        # Only mutate in-memory state after DB write succeeds
        self.balance += close_usd + pnl
        del self._open_trades[t.coin]
        log.info("closed %s %s @ %.4f reason=%s pnl=%.2f", t.side, t.coin, price, reason, pnl)
        return {'coin': t.coin, 'exit_reason': reason, 'price': price,
                'pnl': pnl, 'trade_id': t.id}

    def _calc_pnl(self, t: _Trade, exit_price: float, close_usd: float) -> float:
        if t.side == 'long':
            return close_usd * (exit_price - t.entry_price) / t.entry_price
        return close_usd * (t.entry_price - exit_price) / t.entry_price

    def _update_db_tp1(self, t: _Trade) -> None:
        conn = sqlite3.connect(self.db_path)
        try:
            conn.execute("UPDATE trades SET tp1_hit=1, breakeven_stop=1, size_usd=? WHERE id=?",
                         (t.remaining_usd, t.id))
            conn.commit()
        finally:
            conn.close()

    def _update_db_tp2(self, t: _Trade) -> None:
        conn = sqlite3.connect(self.db_path)
        try:
            conn.execute("UPDATE trades SET tp2_hit=1, size_usd=? WHERE id=?",
                         (t.remaining_usd, t.id))
            conn.commit()
        finally:
            conn.close()

    def get_open_trades(self) -> list[dict]:
        return [
            {'id': t.id, 'coin': t.coin, 'side': t.side,
             'entry_price': t.entry_price, 'size_usd': t.size_usd,
             'stop_pct': t.stop_pct, 'tp1_price': t.tp1_price, 'tp2_price': t.tp2_price,
             'tp1_hit': t.tp1_hit, 'tp2_hit': t.tp2_hit}
            for t in self._open_trades.values()
        ]
