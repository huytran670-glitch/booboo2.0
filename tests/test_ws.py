import asyncio
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from backend.ws import Broadcaster


def test_broadcaster_delivers_to_all_clients():
    async def run_test():
        b = Broadcaster()
        q1 = await b.connect()
        q2 = await b.connect()
        await b.broadcast({"type": "tick", "coin": "BTC", "price": 65000.0})
        msg1 = q1.get_nowait()
        msg2 = q2.get_nowait()
        assert msg1 == {"type": "tick", "coin": "BTC", "price": 65000.0}
        assert msg2 == msg1

    asyncio.run(run_test())


def test_broadcaster_disconnect_removes_queue():
    async def run_test():
        b = Broadcaster()
        q = await b.connect()
        await b.disconnect(q)
        await b.broadcast({"type": "state", "mode": "paper"})
        assert q.empty()

    asyncio.run(run_test())
