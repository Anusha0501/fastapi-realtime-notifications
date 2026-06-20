import pytest

from app.connection_manager import ConnectionManager
from app.schemas import Notification


class FakeWebSocket:
    def __init__(self) -> None:
        self.accepted = False
        self.messages: list[dict[str, str]] = []

    async def accept(self) -> None:
        self.accepted = True

    async def send_json(self, payload: dict[str, str]) -> None:
        self.messages.append(payload)


@pytest.mark.asyncio
async def test_send_to_user_delivers_to_all_connections() -> None:
    manager = ConnectionManager()
    first_socket = FakeWebSocket()
    second_socket = FakeWebSocket()
    notification = Notification(user_id="user-1", title="Hello", message="World")

    await manager.connect("user-1", first_socket)  # type: ignore[arg-type]
    await manager.connect("user-1", second_socket)  # type: ignore[arg-type]

    delivered = await manager.send_to_user("user-1", notification)

    assert delivered == 2
    assert first_socket.accepted is True
    assert second_socket.accepted is True
    assert first_socket.messages[0]["id"] == notification.id
    assert second_socket.messages[0]["title"] == "Hello"
