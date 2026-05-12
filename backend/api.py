# backend/api.py
import logging
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

log = logging.getLogger(__name__)
app = FastAPI(title="Booboo 2.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], allow_methods=["*"], allow_headers=["*"],
)

_state: dict = {}


def init(db, engine, orchestrator) -> None:
    _state['db']   = db
    _state['eng']  = engine
    _state['orch'] = orchestrator


def _require_init():
    if not _state:
        raise HTTPException(status_code=503, detail="Server not initialized")


@app.get("/api/scanner")
def scanner():
    _require_init()
    db = _state['db']
    rows = db.execute("""
        SELECT coin, composite, decision, news, macro, trend, liquidity, funding, created_at
        FROM coin_signals
        WHERE id IN (SELECT MAX(id) FROM coin_signals GROUP BY coin)
        ORDER BY ABS(composite) DESC
    """).fetchall()
    return [dict(r) for r in rows]


@app.get("/api/trades")
def trades():
    _require_init()
    db = _state['db']
    rows = db.execute("""
        SELECT id, coin, side, size_usd, entry_price, exit_price, pnl,
               exit_reason, opened_at, closed_at,
               stop_pct, tp1_price, tp2_price, tp1_hit, tp2_hit
        FROM trades ORDER BY opened_at DESC LIMIT 100
    """).fetchall()
    return [dict(r) for r in rows]


@app.get("/api/portfolio")
def portfolio():
    _require_init()
    eng = _state['eng']
    return {
        'balance':     round(eng.balance, 2),
        'open_trades': eng.get_open_trades(),
    }


@app.get("/kill-switch")
def kill_switch_status():
    _require_init()
    return _state['orch'].kill_switch.state()


@app.post("/kill-switch/reset")
def kill_switch_reset():
    _require_init()
    _state['orch'].kill_switch.reset()
    return {"ok": True}
