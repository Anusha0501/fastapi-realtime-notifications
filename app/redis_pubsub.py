import asyncio
import logging

from redis.asyncio import Redis
from redis.exceptions import RedisError

from app.config import Settings
from app.connection_manager import ConnectionManager
from app.schemas import Notification

logger = logging.getLogger(__name__)


class RedisPubSub:
    """Publishes notifications and fans Redis Pub/Sub messages into WebSockets."""

    def __init__(self, settings: Settings, manager: ConnectionManager) -> None:
        self.settings = settings
        self.manager = manager
        self.redis: Redis | None = None
        self._listener_task: asyncio.Task[None] | None = None
        self._stop_event = asyncio.Event()

    async def start(self) -> None:
        self.redis = Redis.from_url(self.settings.redis_url, decode_responses=True)
        await self.redis.ping()
        self._stop_event.clear()
        self._listener_task = asyncio.create_task(self._listen(), name="redis-notification-listener")
        logger.info("redis pubsub started", extra={"channel": self.settings.redis_channel})

    async def stop(self) -> None:
        self._stop_event.set()
        if self._listener_task:
            self._listener_task.cancel()
            try:
                await self._listener_task
            except asyncio.CancelledError:
                pass
        if self.redis:
            await self.redis.aclose()
        logger.info("redis pubsub stopped")

    async def publish(self, notification: Notification) -> None:
        if self.redis is None:
            raise RuntimeError("Redis Pub/Sub is not started")
        await self.redis.publish(
            self.settings.redis_channel,
            notification.model_dump_json(),
        )

    async def _listen(self) -> None:
        if self.redis is None:
            raise RuntimeError("Redis Pub/Sub is not started")

        pubsub = self.redis.pubsub()
        await pubsub.subscribe(self.settings.redis_channel)
        try:
            async for message in pubsub.listen():
                if self._stop_event.is_set():
                    break
                if message.get("type") != "message":
                    continue
                await self._deliver(message["data"])
        except asyncio.CancelledError:
            raise
        except RedisError:
            logger.exception("redis listener failed")
        finally:
            await pubsub.unsubscribe(self.settings.redis_channel)
            await pubsub.aclose()

    async def _deliver(self, raw_message: str) -> None:
        notification = Notification.model_validate_json(raw_message)
        delivered = await self.manager.send_to_user(notification.user_id, notification)
        logger.info(
            "notification delivered",
            extra={"notification_id": notification.id, "user_id": notification.user_id, "connections": delivered},
        )
