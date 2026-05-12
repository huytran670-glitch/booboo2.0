import sqlite3, logging
from datetime import datetime, timezone
from backtest.schema import create_schema
from backtest.signals.trend_bt     import trend_signal_bt
from backtest.signals.liquidity_bt import liquidity_signal_bt
from backtest.signals.macro_bt     import macro_signal_bt
from backtest.signals.news_bt      import news_signal_bt
from backtest.signals.funding_bt   import funding_signal_bt

log = logging.getLogger(__name__)

LONG_THRESHOLD    =  0.60
SHORT_THRESHOLD   = -0.60
RISK_PER_TRADE    =  0.005
MIN_STOP_PCT      =  0.015
MAX_STOP_PCT      =  0.05
ATR_STOP_MULT     =  2.0
TP1_R             =  1.5
TP1_CLOSE_PCT     =  0.40
TP2_R             =  2.5
TP2_CLOSE_PCT     =  0.30
MAX_DAILY_LOSS    = -0.02
MAX_WEEKLY_LOSS   = -0.06
STOP_AFTER_LOSSES =  2


def _compute_stop_pct(atr: float, price: float) -> float:
    if price <= 0:
        return MIN_STOP_PCT
    raw = (atr / price) * ATR_STOP_MULT
    return max(MIN_STOP_PCT, min(MAX_STOP_PCT, raw))


def _compute_atr(candles_5m: list[dict], current_idx: int) -> float:
    if current_idx < 14:
        return 0.0
    window = candles_5m[current_idx - 14: current_idx]
    ranges = [abs(window[i]['close'] - window[i - 1]['close']) for i in range(1, len(window))]
    return sum(ranges) / len(ranges) if ranges else 0.0


def _last_index_before(candles: list[dict], timestamp_ms: int) -> int:
    idx = -1
    for i, c in enumerate(candles):
        if c['time_ms'] <= timestamp_ms:
            idx = i
        else:
            break
    return idx


class BacktestEngine:
    def __init__(self, db_path: str, starting_balance: float = 1000.0):
        self.db_path            = db_path
        self.starting_balance   = starting_balance
        self.balance            = starting_balance
        self.daily_pnl          = 0.0
        self.weekly_pnl         = 0.0
        self.consecutive_losses = 0
        self.current_day        = None
        self.current_week       = None
        self.pending_trades     = []

    def _conn(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.execute("PRAGMA journal_mode=WAL")
        return conn

    def _load_candles(self, coin: str, table: str) -> list[dict]:
        conn = self._conn()
        rows = conn.execute(
            f"SELECT time_ms, open, high, low, close, volume FROM {table} WHERE coin=? ORDER BY time_ms",
            (coin,)
        ).fetchall()
        conn.close()
        return [{'time_ms': r[0], 'open': r[1], 'high': r[2], 'low': r[3], 'close': r[4], 'volume': r[5]} for r in rows]

    def _load_fng(self) -> list[dict]:
        conn = self._conn()
        rows = conn.execute("SELECT date, score FROM bt_fng ORDER BY date").fetchall()
        conn.close()
        return [{'date': r[0], 'score': r[1]} for r in rows]

    def _load_funding(self, coin: str) -> list[dict]:
        conn = self._conn()
        rows = conn.execute(
            "SELECT time_ms, rate FROM bt_funding WHERE coin=? ORDER BY time_ms", (coin,)
        ).fetchall()
        conn.close()
        return [{'time_ms': r[0], 'rate': r[1]} for r in rows]

    def _open_position(self, coin, side, price, atr, entry_time, composite, scores) -> dict:
        stop_pct = _compute_stop_pct(atr, price)
        risk_usd = self.balance * RISK_PER_TRADE
        size_usd = risk_usd / stop_pct if stop_pct > 0 else 0.0

        if side == 'long':
            stop_price = price * (1 - stop_pct)
            tp1_price  = price * (1 + stop_pct * TP1_R)
            tp2_price  = price * (1 + stop_pct * TP2_R)
        else:
            stop_price = price * (1 + stop_pct)
            tp1_price  = price * (1 - stop_pct * TP1_R)
            tp2_price  = price * (1 - stop_pct * TP2_R)

        return {
            'coin': coin, 'side': side,
            'entry_time': entry_time, 'exit_time': None,
            'entry_price': price, 'exit_price': None,
            'size_usd': size_usd, 'pnl': None, 'exit_reason': None,
            'stop_price': stop_price, 'stop_pct': stop_pct,
            'tp1_price': tp1_price, 'tp2_price': tp2_price,
            'tp1_hit': False, 'tp2_hit': False,
            'peak_price': price,
            'remaining_size': size_usd,
            'composite': composite,
            'news_score': scores['news'], 'macro_score': scores['macro'],
            'trend_score': scores['trend'], 'liq_score': scores['liq'],
            'funding_score': scores['funding'],
        }

    def _check_exits(self, trade: dict, candle: dict, balance: float) -> dict | None:
        high  = candle['high']
        low   = candle['low']
        side  = trade['side']
        size  = trade['remaining_size']
        entry = trade['entry_price']
        stop  = trade['stop_price']
        tp1   = trade['tp1_price']
        tp2   = trade['tp2_price']

        if side == 'long':
            trade['peak_price'] = max(trade['peak_price'], high)
        else:
            trade['peak_price'] = min(trade['peak_price'], low)

        def _pnl(exit_price, sz):
            if side == 'long':
                return sz * (exit_price - entry) / entry
            else:
                return sz * (entry - exit_price) / entry

        # Stop loss
        if (side == 'long' and low <= stop) or (side == 'short' and high >= stop):
            pnl = _pnl(stop, size)
            trade['exit_time']   = candle['time_ms']
            trade['exit_price']  = stop
            trade['exit_reason'] = 'stop_loss'
            trade['pnl']         = pnl
            return trade

        # TP1
        if not trade['tp1_hit']:
            if (side == 'long' and high >= tp1) or (side == 'short' and low <= tp1):
                partial_size = size * TP1_CLOSE_PCT
                pnl          = _pnl(tp1, partial_size)
                self.balance        += pnl
                self.daily_pnl      += pnl
                self.weekly_pnl     += pnl
                trade['remaining_size'] -= partial_size
                trade['tp1_hit']     = True
                trade['stop_price']  = entry  # move to breakeven
                self.pending_trades.append({
                    **trade, 'size_usd': partial_size, 'pnl': pnl,
                    'exit_reason': 'tp1', 'exit_time': candle['time_ms'],
                    'exit_price': tp1, 'tp1_hit': 1, 'tp2_hit': 0,
                })
                return {'exit_reason': 'tp1', 'size_usd': partial_size, 'pnl': pnl}

        # TP2
        if trade['tp1_hit'] and not trade['tp2_hit']:
            if (side == 'long' and high >= tp2) or (side == 'short' and low <= tp2):
                partial_size = size * (TP2_CLOSE_PCT / (1 - TP1_CLOSE_PCT))
                pnl          = _pnl(tp2, partial_size)
                self.balance        += pnl
                self.daily_pnl      += pnl
                self.weekly_pnl     += pnl
                trade['remaining_size'] -= partial_size
                trade['tp2_hit'] = True
                self.pending_trades.append({
                    **trade, 'size_usd': partial_size, 'pnl': pnl,
                    'exit_reason': 'tp2', 'exit_time': candle['time_ms'],
                    'exit_price': tp2, 'tp1_hit': 1, 'tp2_hit': 1,
                })
                return {'exit_reason': 'tp2', 'size_usd': partial_size, 'pnl': pnl}

        # Runner trailing
        if trade['tp1_hit'] and trade['tp2_hit']:
            atr   = trade.get('atr_at_entry', trade['entry_price'] * trade['stop_pct'] / ATR_STOP_MULT)
            trail = atr * ATR_STOP_MULT
            if side == 'long':
                runner_stop = trade['peak_price'] - trail
                if low <= runner_stop:
                    pnl = _pnl(runner_stop, trade['remaining_size'])
                    trade['exit_time']   = candle['time_ms']
                    trade['exit_price']  = runner_stop
                    trade['exit_reason'] = 'runner'
                    trade['pnl']         = pnl
                    return trade
            else:
                runner_stop = trade['peak_price'] + trail
                if high >= runner_stop:
                    pnl = _pnl(runner_stop, trade['remaining_size'])
                    trade['exit_time']   = candle['time_ms']
                    trade['exit_price']  = runner_stop
                    trade['exit_reason'] = 'runner'
                    trade['pnl']         = pnl
                    return trade

        return None

    def _kill_switch_triggered(self) -> bool:
        if self.daily_pnl / self.starting_balance <= MAX_DAILY_LOSS:
            return True
        if self.weekly_pnl / self.starting_balance <= MAX_WEEKLY_LOSS:
            return True
        if self.consecutive_losses >= STOP_AFTER_LOSSES:
            return True
        return False

    def _check_day_reset(self, date_str: str) -> None:
        if self.current_day != date_str:
            self.daily_pnl   = 0.0
            self.current_day = date_str
        week = date_str[:7]
        if self.current_week != week:
            self.weekly_pnl   = 0.0
            self.current_week = week

    def _flush_trades(self) -> None:
        if not self.pending_trades:
            return
        conn = self._conn()
        conn.executemany("""
            INSERT INTO bt_trades
            (coin,side,entry_time,exit_time,entry_price,exit_price,size_usd,pnl,
             exit_reason,stop_pct,tp1_price,tp2_price,tp1_hit,tp2_hit,
             news_score,macro_score,trend_score,liq_score,funding_score,composite)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
        """, [
            (
                t['coin'], t['side'], t['entry_time'], t['exit_time'],
                t['entry_price'], t.get('exit_price'), t['size_usd'], t.get('pnl'),
                t.get('exit_reason'), t['stop_pct'], t['tp1_price'], t['tp2_price'],
                int(t['tp1_hit']), int(t['tp2_hit']),
                t['news_score'], t['macro_score'], t['trend_score'],
                t['liq_score'], t['funding_score'], t['composite']
            )
            for t in self.pending_trades
        ])
        conn.commit()
        conn.close()
        self.pending_trades.clear()

    def simulate_coin(self, coin: str) -> dict:
        self.balance            = self.starting_balance
        self.daily_pnl          = 0.0
        self.weekly_pnl         = 0.0
        self.consecutive_losses = 0
        self.current_day        = None
        self.current_week       = None
        self.pending_trades     = []

        candles_5m   = self._load_candles(coin, 'bt_candles_5m')
        candles_1h   = self._load_candles(coin, 'bt_candles_1h')
        candles_1d   = self._load_candles(coin, 'bt_candles_1d')
        fng_rows     = self._load_fng()
        funding_rows = self._load_funding(coin)

        if not candles_5m:
            log.warning("%s: no 5M candles, skipping", coin)
            return {'coin': coin, 'trades': 0, 'final_balance': self.balance}

        open_trade = None

        for i, candle in enumerate(candles_5m):
            ts    = candle['time_ms']
            price = candle['close']
            dt    = datetime.fromtimestamp(ts / 1000, tz=timezone.utc)
            self._check_day_reset(dt.strftime('%Y-%m-%d'))

            h1_idx = _last_index_before(candles_1h, ts)
            d1_idx = _last_index_before(candles_1d, ts)
            atr    = _compute_atr(candles_5m, i)

            trend   = trend_signal_bt(candles_1h, h1_idx)   if h1_idx >= 0 else 0.0
            liq     = liquidity_signal_bt(candles_5m, i)
            macro   = macro_signal_bt(candles_1d, d1_idx)   if d1_idx >= 0 else 0.0
            news    = news_signal_bt(fng_rows, ts)
            funding = funding_signal_bt(funding_rows, ts)

            composite = (
                news * 0.30 + macro * 0.25 + trend * 0.20 + liq * 0.15 + funding * 0.10
            )

            if open_trade is not None:
                exit_result = self._check_exits(open_trade, candle, self.balance)
                if exit_result and exit_result.get('exit_reason') not in ('tp1', 'tp2'):
                    pnl = exit_result.get('pnl', 0.0)
                    self.balance        += pnl
                    self.daily_pnl      += pnl
                    self.weekly_pnl     += pnl
                    if pnl < 0:
                        self.consecutive_losses += 1
                    else:
                        self.consecutive_losses = 0
                    open_trade['pnl']         = pnl
                    open_trade['exit_time']   = exit_result.get('exit_time', ts)
                    open_trade['exit_price']  = exit_result.get('exit_price', price)
                    open_trade['exit_reason'] = exit_result.get('exit_reason', 'unknown')
                    self.pending_trades.append(open_trade)
                    open_trade = None

            if self._kill_switch_triggered():
                continue

            if open_trade is None:
                scores = {'news': news, 'macro': macro, 'trend': trend, 'liq': liq, 'funding': funding}
                if composite >= LONG_THRESHOLD:
                    open_trade = self._open_position(coin, 'long', price, atr, ts, composite, scores)
                    open_trade['atr_at_entry'] = atr
                elif composite <= SHORT_THRESHOLD:
                    open_trade = self._open_position(coin, 'short', price, atr, ts, composite, scores)
                    open_trade['atr_at_entry'] = atr

        if open_trade is not None and candles_5m:
            last  = candles_5m[-1]
            price = last['close']
            entry = open_trade['entry_price']
            size  = open_trade['remaining_size']
            if open_trade['side'] == 'long':
                pnl = size * (price - entry) / entry
            else:
                pnl = size * (entry - price) / entry
            self.balance += pnl
            open_trade['pnl']         = pnl
            open_trade['exit_time']   = last['time_ms']
            open_trade['exit_price']  = price
            open_trade['exit_reason'] = 'end_of_data'
            self.pending_trades.append(open_trade)

        trade_count = len(self.pending_trades)
        self._flush_trades()
        log.info("%s done: %d trades, final balance $%.2f", coin, trade_count, self.balance)
        return {'coin': coin, 'trades': trade_count, 'final_balance': self.balance}

    def simulate_batch(self, coins: list[str]) -> list[dict]:
        results = []
        for coin in coins:
            try:
                result = self.simulate_coin(coin)
                results.append(result)
            except Exception as e:
                log.error("Error simulating %s: %s", coin, e)
                results.append({'coin': coin, 'trades': 0, 'final_balance': self.starting_balance, 'error': str(e)})
        return results


if __name__ == '__main__':
    import logging, sys, json, sqlite3
    logging.basicConfig(level=logging.INFO)
    db_path   = sys.argv[1] if len(sys.argv) > 1 else 'backtest/backtest.db'
    coins_arg = sys.argv[2] if len(sys.argv) > 2 else None

    conn      = sqlite3.connect(db_path)
    all_coins = [r[0] for r in conn.execute("SELECT name FROM bt_coins ORDER BY name").fetchall()]
    conn.close()

    batch   = [c.strip() for c in coins_arg.split(',')] if coins_arg else all_coins
    engine  = BacktestEngine(db_path=db_path, starting_balance=1000.0)
    results = engine.simulate_batch(batch)
    print(json.dumps(results, indent=2))
