import asyncio
import json
import httpx
import websockets
from typing import Callable, Optional

HL_REST = "https://api.hyperliquid.xyz/info"
HL_WS   = "wss://api.hyperliquid.xyz/ws"


async def fetch_all_mids() -> dict[str, float]:
    """Returns {coin: mid_price} for all Hyperliquid perp pairs."""
    async with httpx.AsyncClient() as client:
        resp = await client.post(HL_REST, json={"type": "allMids"}, timeout=5)
        resp.raise_for_status()
        return {k: float(v) for k, v in resp.json().items()}


async def fetch_meta_and_ctxs() -> tuple[list[dict], list[dict]]:
    """Returns (universe_meta, asset_contexts) from metaAndAssetCtxs."""
    async with httpx.AsyncClient() as client:
        resp = await client.post(HL_REST, json={"type": "metaAndAssetCtxs"}, timeout=15)
        resp.raise_for_status()
        data = resp.json()
    return data[0]["universe"], data[1]


async def fetch_candles(coin: str, interval: str, limit: int) -> list[dict]:
    """Fetch OHLCV candles. interval: '1m','5m','15m','1h','4h','1d'."""
    import time as _time
    interval_ms = {
        "1m": 60_000, "5m": 300_000, "15m": 900_000,
        "1h": 3_600_000, "4h": 14_400_000, "1d": 86_400_000,
    }.get(interval, 86_400_000)
    end_ms   = int(_time.time() * 1000)
    start_ms = end_ms - limit * interval_ms
    async with httpx.AsyncClient() as client:
        resp = await client.post(
            HL_REST,
            json={"type": "candleSnapshot", "req": {
                "coin": coin, "interval": interval,
                "startTime": start_ms, "endTime": end_ms,
            }},
            timeout=15,
        )
        resp.raise_for_status()
    return [
        {
            "time":   c["t"] // 1000,
            "open":   float(c["o"]),
            "high":   float(c["h"]),
            "low":    float(c["l"]),
            "close":  float(c["c"]),
            "volume": float(c["v"]),
        }
        for c in resp.json()
    ]
