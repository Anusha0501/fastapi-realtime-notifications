from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import Depends, FastAPI, WebSocket, WebSocketDisconnect, status

from app.config import Settings, get_settings
from app.connection_manager import manager
from app.redis_pubsub import RedisPubSub
from app.schemas import Notification, NotificationCreate


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    pubsub = RedisPubSub(settings=settings, manager=manager)
    app.state.pubsub = pubsub
    await pubsub.start()
    try:
        yield
    finally:
        await pubsub.stop()


app = FastAPI(title=get_settings().app_name, lifespan=lifespan)


def get_pubsub() -> RedisPubSub:
    return app.state.pubsub


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/connections")
async def connections() -> dict[str, dict[str, int]]:
    return {"active_users": await manager.active_users()}


@app.post("/notifications", status_code=status.HTTP_202_ACCEPTED)
async def send_notification(
    payload: NotificationCreate,
    pubsub: RedisPubSub = Depends(get_pubsub),
) -> dict[str, str]:
    notification = Notification.from_create(payload)
    await pubsub.publish(notification)
    return {"status": "queued", "notification_id": notification.id}


@app.websocket("/ws/{user_id}")
async def websocket_endpoint(websocket: WebSocket, user_id: str) -> None:
    await manager.connect(user_id, websocket)
    try:
        while True:
            # Keep the socket open and detect disconnects. Clients may send pings or small acks.
            await websocket.receive_text()
    except WebSocketDisconnect:
        await manager.disconnect(user_id, websocket)
