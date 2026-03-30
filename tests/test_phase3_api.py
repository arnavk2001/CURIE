"""
Phase 3 API Tests - REST API Endpoint Testing
Tests: Registration endpoint, heartbeat endpoint, listing robots, connect endpoint
"""

import pytest
import json
import time
import asyncio
from unittest.mock import patch, MagicMock, AsyncMock

from fastapi.testclient import TestClient
from cloud_service.app import app, cloud_state


@pytest.fixture(autouse=True)
def reset_cloud_state():
    """Reset cloud state before each test."""
    cloud_state.active_sessions.clear()
    cloud_state.next_player_port = 5755
    yield


client = TestClient(app)


# ============================================================================
# HEALTH CHECK TESTS
# ============================================================================

class TestHealthCheck:
    """Test health check endpoint."""
    
    def test_health_check_success(self):
        """Test health check returns healthy status."""
        response = client.get("/health")
        
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"
        assert data["robots"] == 0
    
    def test_health_check_with_robots(self):
        """Test health check shows robot count."""
        cloud_state.register_robot("robot_001", 2, 6)
        cloud_state.register_robot("robot_002", 2, 6)
        
        response = client.get("/health")
        
        assert response.status_code == 200
        data = response.json()
        assert data["robots"] == 2


# ============================================================================
# ROBOT REGISTRATION ENDPOINT TESTS
# ============================================================================

class TestRegistrationEndpoint:
    """Test POST /robots/register endpoint."""
    
    @patch("cloud_service.player_manager.PlayerManager.spawn_player")
    def test_register_new_robot_success(self, mock_spawn):
        """Test successful robot registration."""
        mock_spawn.return_value = (12345, MagicMock())
        
        response = client.post(
            "/robots/register",
            json={
                "robot_id": "robot_001",
                "heartbeat_interval": 2,
            }
        )
        
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert data["session_id"] is not None
        assert "robot_001" in cloud_state.active_sessions
    
    @patch("cloud_service.player_manager.PlayerManager.spawn_player")
    def test_register_duplicate_robot_rejected(self, mock_spawn):
        """Test duplicate robot registration is rejected."""
        mock_spawn.return_value = (12345, MagicMock())
        
        # First registration
        response1 = client.post(
            "/robots/register",
            json={"robot_id": "robot_001", "heartbeat_interval": 2}
        )
        assert response1.status_code == 200
        
        # Duplicate registration
        response2 = client.post(
            "/robots/register",
            json={"robot_id": "robot_001", "heartbeat_interval": 2}
        )
        
        assert response2.status_code == 200
        data = response2.json()
        assert data["success"] is False
        assert "duplicate" in data["message"].lower()
        assert data["error_code"] == "DUPLICATE_HEALTHY_ROBOT"
    
    @patch("cloud_service.player_manager.PlayerManager.spawn_player")
    def test_register_multiple_robots(self, mock_spawn):
        """Test registering multiple different robots."""
        mock_spawn.return_value = (12345, MagicMock())
        
        for i in range(3):
            response = client.post(
                "/robots/register",
                json={
                    "robot_id": f"robot_{i:03d}",
                    "heartbeat_interval": 2,
                }
            )
            
            assert response.status_code == 200
            assert response.json()["success"] is True
        
        assert len(cloud_state.active_sessions) == 3
    
    @patch("cloud_service.player_manager.PlayerManager.spawn_player")
    def test_register_with_custom_heartbeat_interval(self, mock_spawn):
        """Test registration with custom heartbeat interval."""
        mock_spawn.return_value = (12345, MagicMock())
        
        response = client.post(
            "/robots/register",
            json={
                "robot_id": "robot_custom",
                "heartbeat_interval": 5,
            }
        )
        
        assert response.status_code == 200
        session = cloud_state.active_sessions["robot_custom"]
        assert session.heartbeat_interval == 5
    
    @patch("cloud_service.player_manager.PlayerManager.spawn_player")
    def test_register_player_spawn_failure_still_succeeds(self, mock_spawn):
        """Test that registration succeeds even if player spawn fails."""
        mock_spawn.side_effect = RuntimeError("Failed to spawn")
        
        response = client.post(
            "/robots/register",
            json={"robot_id": "robot_001", "heartbeat_interval": 2}
        )
        
        # Registration still succeeds
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert "robot_001" in cloud_state.active_sessions


# ============================================================================
# HEARTBEAT ENDPOINT TESTS
# ============================================================================

class TestHeartbeatEndpoint:
    """Test POST /robots/{robot_id}/heartbeat endpoint."""
    
    @patch("cloud_service.player_manager.PlayerManager.spawn_player")
    def test_heartbeat_from_registered_robot(self, mock_spawn):
        """Test heartbeat from registered robot."""
        mock_spawn.return_value = (12345, MagicMock())
        
        # Register robot
        client.post(
            "/robots/register",
            json={"robot_id": "robot_001", "heartbeat_interval": 2}
        )
        
        # Send heartbeat
        response = client.post(
            "/robots/robot_001/heartbeat",
            json={
                "robot_id": "robot_001",
                "session_id": cloud_state.active_sessions["robot_001"].session_id,
                "timestamp": time.time(),
            }
        )
        
        assert response.status_code == 200
        data = response.json()
        assert data["ack"] is True
    
    def test_heartbeat_from_unregistered_robot(self):
        """Test heartbeat from unregistered robot returns 404."""
        response = client.post(
            "/robots/unknown/heartbeat",
            json={
                "robot_id": "unknown",
                "session_id": "unknown_session",
                "timestamp": time.time(),
            }
        )
        
        assert response.status_code == 404


# ============================================================================
# LIST ROBOTS ENDPOINT TESTS
# ============================================================================

class TestListRobotsEndpoint:
    """Test GET /robots endpoint."""
    
    def test_list_robots_empty(self):
        """Test listing robots when none registered."""
        response = client.get("/robots")
        
        assert response.status_code == 200
        data = response.json()
        assert data["count"] == 0
        assert len(data["robots"]) == 0
    
    @patch("cloud_service.player_manager.PlayerManager.spawn_player")
    def test_list_robots_multiple(self, mock_spawn):
        """Test listing multiple robots."""
        mock_spawn.return_value = (12345, MagicMock())
        
        for i in range(3):
            client.post(
                "/robots/register",
                json={
                    "robot_id": f"robot_{i:03d}",
                    "heartbeat_interval": 2,
                }
            )
        
        response = client.get("/robots")
        
        assert response.status_code == 200
        data = response.json()
        assert data["count"] == 3
        assert len(data["robots"]) == 3
        
        robot_ids = [r["robot_id"] for r in data["robots"]]
        assert "robot_000" in robot_ids
        assert "robot_001" in robot_ids
        assert "robot_002" in robot_ids
    
    @patch("cloud_service.player_manager.PlayerManager.spawn_player")
    def test_list_robots_shows_online_status(self, mock_spawn):
        """Test list robots shows connection status."""
        mock_spawn.return_value = (12345, MagicMock())
        
        client.post(
            "/robots/register",
            json={"robot_id": "robot_001", "heartbeat_interval": 2}
        )
        
        response = client.get("/robots")
        
        data = response.json()
        assert len(data["robots"]) == 1
        robot = data["robots"][0]
        assert robot["robot_id"] == "robot_001"
        assert robot["connected"] is True
        assert robot["status"] == "online"


# ============================================================================
# GET ROBOT STATUS ENDPOINT TESTS
# ============================================================================

class TestGetRobotStatusEndpoint:
    """Test GET /robots/{robot_id} endpoint."""
    
    @patch("cloud_service.player_manager.PlayerManager.spawn_player")
    def test_get_robot_status_success(self, mock_spawn):
        """Test getting status of registered robot."""
        mock_spawn.return_value = (12345, MagicMock())
        
        client.post(
            "/robots/register",
            json={"robot_id": "robot_001", "heartbeat_interval": 2}
        )
        
        response = client.get("/robots/robot_001")
        
        assert response.status_code == 200
        data = response.json()
        assert data["robot_id"] == "robot_001"
        assert data["connected"] is True
        assert data["status"] == "online"
    
    def test_get_robot_status_not_found(self):
        """Test getting status of unregistered robot."""
        response = client.get("/robots/unknown")
        
        assert response.status_code == 404


# ============================================================================
# CONNECT ROBOT ENDPOINT TESTS
# ============================================================================

class TestConnectRobotEndpoint:
    """Test POST /robots/{robot_id}/connect endpoint."""
    
    @patch("cloud_service.player_manager.PlayerManager.spawn_player")
    def test_connect_to_online_robot_success(self, mock_spawn):
        """Test connecting to an online robot."""
        mock_spawn.return_value = (12345, MagicMock())
        
        client.post(
            "/robots/register",
            json={"robot_id": "robot_001", "heartbeat_interval": 2}
        )
        
        response = client.post(
            "/robots/robot_001/connect",
            json={"robot_id": "robot_001", "user_id": "user_001"}
        )
        
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert data["session_id"] is not None
        assert data["robot_zmq_pub_port"] is not None
        assert data["user_zmq_pub_port"] is not None
        assert data["zmq_bind_address"] is not None
    
    def test_connect_to_offline_robot_fails(self):
        """Test connecting to offline/unregistered robot."""
        response = client.post(
            "/robots/offline_robot/connect",
            json={"robot_id": "offline_robot"}
        )
        
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is False
        assert data["error_code"] == "ROBOT_NOT_FOUND"
    
    @patch("cloud_service.player_manager.PlayerManager.spawn_player")
    def test_connect_returns_mesh_config(self, mock_spawn):
        """Test connect endpoint returns complete mesh configuration."""
        mock_spawn.return_value = (12345, MagicMock())
        
        client.post(
            "/robots/register",
            json={"robot_id": "robot_001", "heartbeat_interval": 2}
        )
        
        response = client.post(
            "/robots/robot_001/connect",
            json={"robot_id": "robot_001"}
        )
        
        assert response.status_code == 200
        data = response.json()
        
        # Check all mesh configuration is present
        assert "robot_zmq_pub_port" in data
        assert "user_zmq_pub_port" in data
        assert "player_zmq_pub_port" in data
        assert "zmq_bind_address" in data


# ============================================================================
# INTEGRATION FLOW TESTS
# ============================================================================

class TestAPIIntegrationFlow:
    """Integration tests for complete API flows."""
    
    @patch("cloud_service.player_manager.PlayerManager.spawn_player")
    def test_complete_registration_heartbeat_connect_flow(self, mock_spawn):
        """Test complete flow: register -> heartbeat -> connect."""
        mock_spawn.return_value = (12345, MagicMock())
        
        # Step 1: Register robot
        reg_resp = client.post(
            "/robots/register",
            json={"robot_id": "robot_001", "heartbeat_interval": 2}
        )
        assert reg_resp.json()["success"] is True
        session_id = reg_resp.json()["session_id"]
        
        # Step 2: Send heartbeat
        hb_resp = client.post(
            "/robots/robot_001/heartbeat",
            json={
                "robot_id": "robot_001",
                "session_id": session_id,
                "timestamp": time.time(),
            }
        )
        assert hb_resp.json()["ack"] is True
        
        # Step 3: List robots
        list_resp = client.get("/robots")
        assert list_resp.json()["count"] == 1
        
        # Step 4: Connect user to robot
        connect_resp = client.post(
            "/robots/robot_001/connect",
            json={"robot_id": "robot_001"}
        )
        assert connect_resp.json()["success"] is True
    
    @patch("cloud_service.player_manager.PlayerManager.spawn_player")
    def test_multiple_robots_independent_connections(self, mock_spawn):
        """Test multiple robots can have independent connections."""
        mock_spawn.return_value = (12345, MagicMock())
        
        # Register 3 robots
        for i in range(3):
            client.post(
                "/robots/register",
                json={
                    "robot_id": f"robot_{i:03d}",
                    "heartbeat_interval": 2,
                }
            )
        
        # Connect to each
        for i in range(3):
            conn_resp = client.post(
                f"/robots/robot_{i:03d}/connect",
                json={"robot_id": f"robot_{i:03d}"}
            )
            assert conn_resp.json()["success"] is True


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
