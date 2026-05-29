"""
SSE (Server-Sent Events) broadcast manager.
Pushes real-time events to connected browser dashboard clients.
"""
import asyncio
import json
from typing import AsyncGenerator

_clients: list[asyncio.Queue] = []


async def push_event(event: dict) -> None:
    """Broadcast an event to all connected SSE clients."""
    dead: list[asyncio.Queue] = []
    for q in _clients:
        try:
            q.put_nowait(event)
        except asyncio.QueueFull:
            dead.append(q)
    for q in dead:
        try:
            _clients.remove(q)
        except ValueError:
            pass


async def subscribe() -> AsyncGenerator[str, None]:
    """Async generator: yields SSE-formatted strings for a single client."""
    queue: asyncio.Queue = asyncio.Queue(maxsize=50)
    _clients.append(queue)
    try:
        while True:
            try:
                event = await asyncio.wait_for(queue.get(), timeout=15.0)
                yield f"data: {json.dumps(event, default=str)}\n\n"
            except asyncio.TimeoutError:
                yield ": keepalive\n\n"
    except asyncio.CancelledError:
        pass
    finally:
        try:
            _clients.remove(queue)
        except ValueError:
            pass
