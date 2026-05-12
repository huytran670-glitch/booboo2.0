# backend/orchestrator.py
import sqlite3, logging
from backend.config import CONFIG

log = logging.getLogger(__name__)


class KillSwitch:
    def __init__(self, db_path: str, starting_balance: float):
        self.db_path = db_path

    def _conn(self):
        return sqlite3.connect(self.db_path)

    def state(self) -> dict:
        conn = self._conn()
        try:
            rows = {r[0]: r[1] for r in conn.execute(
                "SELECT key, value FROM kill_switch_state"
            ).fetchall()}
        finally:
            conn.close()
        blocked = rows.get('blocked', 'false') == 'true'
        return {
            'blocked': blocked,
            'reason': rows.get('reason', ''),
            'blocked_until': rows.get('blocked_until', ''),
        }

    def update(
        self, *,
        daily_pnl_pct: float,
        weekly_pnl_pct: float,
        consecutive_losses: int,
        api_errors: int,
        failed_orders: int,
    ) -> bool:
        reason = None
        if daily_pnl_pct <= CONFIG['max_daily_loss']:
            reason = f"daily loss {daily_pnl_pct*100:.1f}% exceeds limit"
        elif weekly_pnl_pct <= CONFIG['max_weekly_loss']:
            reason = f"weekly loss {weekly_pnl_pct*100:.1f}% exceeds limit"
        elif consecutive_losses >= CONFIG['stop_after_losses']:
            reason = f"consecutive losses: {consecutive_losses}"
        elif api_errors >= CONFIG['max_api_errors']:
            reason = f"api errors: {api_errors}"
        elif failed_orders >= CONFIG['max_failed_orders']:
            reason = f"failed orders: {failed_orders}"

        if reason:
            self._set('blocked', 'true')
            self._set('reason', reason)
            log.warning("kill switch activated: %s", reason)
            return True
        return False

    def reset(self) -> None:
        conn = self._conn()
        try:
            conn.execute("DELETE FROM kill_switch_state")
            conn.commit()
        finally:
            conn.close()
        log.info("kill switch reset")

    def _set(self, key: str, value: str) -> None:
        conn = self._conn()
        try:
            conn.execute(
                "INSERT OR REPLACE INTO kill_switch_state (key, value, updated_at) VALUES (?, ?, CURRENT_TIMESTAMP)",
                (key, value),
            )
            conn.commit()
        finally:
            conn.close()


class Orchestrator:
    def __init__(self, engine, kill_switch: KillSwitch):
        self.engine = engine
        self.kill_switch = kill_switch
        self._daily_pnl: float = 0.0
        self._weekly_pnl: float = 0.0
        self._consec_losses: int = 0
        self._api_errors: int = 0
        self._failed_orders: int = 0

    def tick(self, signals: dict[str, tuple[float, str]], prices: dict[str, float], agents: dict | None = None) -> list[dict]:
        actions = []

        exits = self.engine.check_exits(prices)
        for e in exits:
            pnl = e.get('pnl', 0.0) or 0.0
            self._daily_pnl  += pnl
            self._weekly_pnl += pnl
            if pnl < 0:
                self._consec_losses += 1
            else:
                self._consec_losses = 0
            actions.append(e)

        self.kill_switch.update(
            daily_pnl_pct=self._daily_pnl / max(self.engine.balance, 1),
            weekly_pnl_pct=self._weekly_pnl / max(self.engine.balance, 1),
            consecutive_losses=self._consec_losses,
            api_errors=self._api_errors,
            failed_orders=self._failed_orders,
        )
        if self.kill_switch.state()['blocked']:
            return actions

        conn = sqlite3.connect(self.engine.db_path)
        conn.row_factory = sqlite3.Row
        try:
            for coin, (composite, decision) in signals.items():
                if not self.engine.can_open():
                    break
                if decision == 'HOLD':
                    continue
                price = prices.get(coin)
                if not price:
                    continue

                # Spread check using mark_px / oracle_px from funding_rates
                spread_at_entry = 0.0
                row = conn.execute(
                    "SELECT mark_px, oracle_px FROM funding_rates WHERE coin=? ORDER BY fetched_at DESC LIMIT 1",
                    (coin,),
                ).fetchone()
                if row and row['oracle_px']:
                    spread_pct = abs(row['mark_px'] - row['oracle_px']) / row['oracle_px']
                    if spread_pct > CONFIG['max_spread_pct']:
                        log.debug("skip %s: spread %.4f > max %.4f", coin, spread_pct, CONFIG['max_spread_pct'])
                        continue
                    spread_at_entry = spread_pct

                side = 'long' if decision == 'LONG' else 'short'
                atr_val = agents[coin].last_atr if (agents and coin in agents) else 0.0
                trade_id = self.engine.open_position(
                    coin, side, price,
                    atr=atr_val,
                    equity=self.engine.balance,
                    spread_at_entry=spread_at_entry,
                )
                if trade_id:
                    actions.append({'action': 'opened', 'coin': coin, 'side': side,
                                    'trade_id': trade_id})
        finally:
            conn.close()

        return actions
