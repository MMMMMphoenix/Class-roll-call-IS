from __future__ import annotations

from collections import defaultdict
from typing import Any

from fastapi import WebSocket


class SessionWebSocketManager:
    """Manages live WebSocket subscribers for classroom attendance projection screens."""

    def __init__(self) -> None:
        self._rooms: dict[str, set[WebSocket]] = defaultdict(set)

    async def connect(self, session_code: str, ws: WebSocket) -> None:
        await ws.accept()
        self._rooms[session_code].add(ws)

    def disconnect(self, session_code: str, ws: WebSocket) -> None:
        if session_code in self._rooms:
            self._rooms[session_code].discard(ws)
            if not self._rooms[session_code]:
                del self._rooms[session_code]

    async def broadcast(self, session_code: str, event: dict[str, Any]) -> None:
        clients = list(self._rooms.get(session_code, set()))
        dead: list[WebSocket] = []
        for ws in clients:
            try:
                await ws.send_json(event)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.disconnect(session_code, ws)


ws_manager = SessionWebSocketManager()
