import pytest
from starlette.websockets import WebSocketDisconnect

from app.core.auth.security import create_access_token


def test_websocket_ping_pong(client, regular_user):
    token = create_access_token(subject=regular_user.id)
    with client.websocket_connect(f"/ws?token={token}") as websocket:
        connected = websocket.receive_json()
        assert connected["event"] == "connected"
        assert connected["user_id"] == str(regular_user.id)

        websocket.send_json({"action": "ping"})
        pong = websocket.receive_json()
        assert pong["event"] == "pong"


def test_websocket_subscribe(client, regular_user):
    token = create_access_token(subject=regular_user.id)
    with client.websocket_connect(f"/ws?token={token}") as websocket:
        websocket.receive_json()
        websocket.send_json({"action": "subscribe"})
        subscribed = websocket.receive_json()
        assert subscribed["event"] == "subscribed"
        assert subscribed["channel"] == "notifications"


def test_websocket_rejects_invalid_token(client):
    with pytest.raises(WebSocketDisconnect) as exc_info:
        with client.websocket_connect("/ws?token=invalid-token"):
            pass
    assert exc_info.value.code == 1008
