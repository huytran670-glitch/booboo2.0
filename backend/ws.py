import asyncio
from typing import Any


class Broadcaster:
    def __init__(self) -> None:
        self._queues: list[asyncio.Queue] = []

    async def connect(self) -> asyncio.Queue:
        q: asyncio.Queue = asyncio.Queue(maxsize=256)
        self._queues.append(q)
        return q

    async def disconnect(self, q: asyncio.Queue) -> None:
        self._queues = [x for x in self._queues if x is not q]

    async def broadcast(self, message: dict[str, Any]) -> None:
        for q in list(self._queues):
            try:
                q.put_nowait(message)
            except asyncio.QueueFull:
                pass  # slow client — drop rather than block


broadcaster = Broadcaster()
