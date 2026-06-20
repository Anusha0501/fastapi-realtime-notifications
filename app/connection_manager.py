import asyncio
import logging
from collections import defaultdict

from fastapi import WebSocket

from app.schemas import Notification

logger = logging.getLogger(__name__)


class ConnectionManager:
    """Tracks active WebSocket connections by user and delivers messages safely."""

    def __init__(self) -> None:
        self._active_connections: dict[str, set[WebSocket]] = defaultdict(set)
        self._lock = asyncio.Lock()

    async def connect(self, user_id: str, websocket: WebSocket) -> None:
        await websocket.accept()
        async with self._lock:
            self._active_connections[user_id].add(websocket)
        logger.info("websocket connected", extra={"user_id": user_id})

    async def disconnect(self, user_id: str, websocket: WebSocket) -> None:
        async with self._lock:
            connections = self._active_connections.get(user_id)
            if not connections:
                return
            connections.discard(websocket)
            if not connections:
                self._active_connections.pop(user_id, None)
        logger.info("websocket disconnected", extra={"user_id": user_id})

    async def send_to_user(self, user_id: str, notification: Notification) -> int:
        """Send a notification to every open socket for the target user."""
        async with self._lock:
            connections = list(self._active_connections.get(user_id, set()))

        delivered = 0
        stale_connections: list[WebSocket] = []
        for websocket in connections:
            try:
                await websocket.send_json(notification.model_dump(mode="json"))
                delivered += 1
            except RuntimeError:
                stale_connections.append(websocket)
                logger.warning("dropping stale websocket", extra={"user_id": user_id})

        for websocket in stale_connections:
            await self.disconnect(user_id, websocket)

        return delivered

    async def broadcast_system_message(self, message: dict[str, str]) -> int:
        """Send a small system message to every connected socket."""
        async with self._lock:
            all_connections = [
                (user_id, websocket)
                for user_id, connections in self._active_connections.items()
                for websocket in connections
            ]

        delivered = 0
        for user_id, websocket in all_connections:
            try:
                await websocket.send_json(message)
                delivered += 1
            except RuntimeError:
                await self.disconnect(user_id, websocket)
        return delivered

    async def active_users(self) -> dict[str, int]:
        async with self._lock:
            return {user_id: len(connections) for user_id, connections in self._active_connections.items()}


manager = ConnectionManager()
