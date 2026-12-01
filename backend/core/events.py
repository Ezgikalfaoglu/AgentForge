"""In-process event bus for Server-Sent Events.  Owner: Berfin (core).

Agents never talk to the UI directly. The orchestrator publishes ResearchEvent records here;
the API streams them to the browser (GET /api/research/{id}/events).
"""
from __future__ import annotations

import asyncio
from collections import defaultdict

from ..schemas.events import ResearchEvent


class EventBus:
    def __init__(self) -> None:
        self._subscribers: dict[str, list[asyncio.Queue]] = defaultdict(list)

    def subscribe(self, session_id: str) -> asyncio.Queue:
        q: asyncio.Queue = asyncio.Queue()
        self._subscribers[session_id].append(q)
        return q

    def unsubscribe(self, session_id: str, q: asyncio.Queue) -> None:
        if q in self._subscribers.get(session_id, []):
            self._subscribers[session_id].remove(q)

    def publish(self, event: ResearchEvent) -> None:
        for q in self._subscribers.get(event.session_id, []):
            q.put_nowait(event)


bus = EventBus()
