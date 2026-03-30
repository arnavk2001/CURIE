"""Phase 5 tests: cloud websocket robot lifecycle streams."""

from __future__ import annotations

import time
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from cloud_service.app import app, cloud_state


@pytest.fixture(autouse=True)
def reset_cloud_state():
    """Reset cloud state before each test."""
    cloud_state.active_sessions.clear()
    cloud_state.next_player_port = 5755
    yield


client = TestClient(app)


def _recv_until_event(ws, event_name: str, max_messages: int = 8) -> dict:
    """Read websocket messages until one with matching event name appears."""
    for _ in range(max_messages):
        payload = ws.receive_json()
        if payload.get("event") == event_name:
            return payload
    raise AssertionError(f"Event '{event_name}' was not received")


class TestPhase5WebSocket:
    """Validate Phase 5 websocket functionality."""

    @patch("cloud_service.player_manager.PlayerManager.spawn_player")
    def test_all_robots_stream_receives_registration_event(self, mock_spawn):
        """Global stream gets snapshot and registration events."""
        mock_spawn.return_value = (12345, MagicMock())

        with client.websocket_connect("/ws/robots") as ws:
            snapshot = ws.receive_json()
            assert snapshot["event"] == "snapshot"
            assert isinstance(snapshot["robots"], list)

            response = client.post(
                "/robots/register",
                json={"robot_id": "robot_ws_001", "heartbeat_interval": 2},
            )
            assert response.status_code == 200
            assert response.json()["success"] is True

            registered = _recv_until_event(ws, "robot_registered")
            assert registered["robot_id"] == "robot_ws_001"
            assert registered["robot"]["status"] == "online"

    @patch("cloud_service.player_manager.PlayerManager.spawn_player")
    def test_robot_specific_stream_filters_by_robot_id(self, mock_spawn):
        """Robot-specific stream receives events for target robot."""
        mock_spawn.return_value = (12345, MagicMock())

        with client.websocket_connect("/ws/robots/robot_focus") as ws:
            snapshot = ws.receive_json()
            assert snapshot["event"] == "snapshot"
            assert snapshot["robot_id"] == "robot_focus"
            assert snapshot["exists"] is False

            response = client.post(
                "/robots/register",
                json={"robot_id": "robot_focus", "heartbeat_interval": 2},
            )
            assert response.status_code == 200

            registered = _recv_until_event(ws, "robot_registered")
            assert registered["robot_id"] == "robot_focus"
            assert registered["robot"]["robot_id"] == "robot_focus"

    @patch("cloud_service.player_manager.PlayerManager.spawn_player")
    def test_stream_receives_heartbeat_event(self, mock_spawn):
        """Websocket stream gets heartbeat events after registration."""
        mock_spawn.return_value = (12345, MagicMock())

        reg_resp = client.post(
            "/robots/register",
            json={"robot_id": "robot_ws_hb", "heartbeat_interval": 2},
        )
        assert reg_resp.status_code == 200
        session_id = reg_resp.json()["session_id"]

        with client.websocket_connect("/ws/robots/robot_ws_hb") as ws:
            snapshot = ws.receive_json()
            assert snapshot["event"] == "snapshot"
            assert snapshot["exists"] is True

            hb_resp = client.post(
                "/robots/robot_ws_hb/heartbeat",
                json={
                    "robot_id": "robot_ws_hb",
                    "session_id": session_id,
                    "timestamp": time.time(),
                },
            )
            assert hb_resp.status_code == 200
            assert hb_resp.json()["ack"] is True

            heartbeat = _recv_until_event(ws, "robot_heartbeat")
            assert heartbeat["robot_id"] == "robot_ws_hb"
            assert heartbeat["robot"]["connected"] is True
