"""
Phase 3 Test Suite - Cloud Service, Robot Registration, and Heartbeat Management
Tests: Robot registration, heartbeat, duplicate rejection, stale replacement, player spawning, REST API
"""

import pytest
import asyncio
import time
import json
from unittest.mock import Mock, patch, MagicMock, AsyncMock
from datetime import datetime

from cloud_service.models import (
    CloudState,
    RobotSession,
    RobotLifecycleStatus,
)
from shared.config import (
    HEARTBEAT_INTERVAL,
    OFFLINE_TIMEOUT,
)


# ============================================================================
# CLOUDSTATE & ROBOT SESSION TESTS
# ============================================================================

class TestRobotSession:
    """Test RobotSession model."""
    
    def test_robot_session_creation(self):
        """Test creating a robot session."""
        current_time = time.time()
        session = RobotSession(
            robot_id="robot_001",
            session_id="sess_123",
            registered_at=current_time,
            last_heartbeat=current_time,
            heartbeat_interval=2,
            offline_timeout=6,
        )
        
        assert session.robot_id == "robot_001"
        assert session.session_id == "sess_123"
        assert session.status == RobotLifecycleStatus.CONNECTING
        assert session.is_online()
    
    def test_updates_heartbeat(self):
        """Test updating heartbeat timestamp."""
        current_time = time.time()
        session = RobotSession(
            robot_id="robot_001",
            session_id="sess_123",
            registered_at=current_time,
            last_heartbeat=current_time,
            heartbeat_interval=2,
            offline_timeout=6,
        )
        
        old_heartbeat = session.last_heartbeat
        time.sleep(0.1)
        session.update_heartbeat()
        
        assert session.last_heartbeat > old_heartbeat
    
    def test_detects_stale_session(self):
        """Test detecting stale robot sessions."""
        current_time = time.time()
        stale_time = current_time - 10  # 10 seconds ago
        
        session = RobotSession(
            robot_id="robot_001",
            session_id="sess_123",
            registered_at=stale_time,
            last_heartbeat=stale_time,
            heartbeat_interval=2,
            offline_timeout=6,
        )
        
        assert session.is_stale(current_time)
    
    def test_marks_offline(self):
        """Test marking session as offline."""
        session = RobotSession(
            robot_id="robot_001",
            session_id="sess_123",
            registered_at=time.time(),
            last_heartbeat=time.time(),
            heartbeat_interval=2,
            offline_timeout=6,
        )
        
        assert session.is_online()
        session.mark_offline()
        assert not session.is_online()
        assert session.status == RobotLifecycleStatus.OFFLINE


class TestCloudState:
    """Test CloudState model."""
    
    def test_register_new_robot(self):
        """Test registering a new robot."""
        state = CloudState()
        
        session = state.register_robot(
            robot_id="robot_001",
            heartbeat_interval=2,
            offline_timeout=6,
        )
        
        assert session is not None
        assert session.robot_id == "robot_001"
        assert session.status == RobotLifecycleStatus.ONLINE
        assert "robot_001" in state.active_sessions
    
    def test_rejects_duplicate_healthy_robot(self):
        """Test rejecting duplicate registration of healthy robot."""
        state = CloudState()
        
        # Register first robot
        state.register_robot(
            robot_id="robot_001",
            heartbeat_interval=2,
            offline_timeout=6,
        )
        
        # Try to register duplicate
        with pytest.raises(ValueError) as exc:
            state.register_robot(
                robot_id="robot_001",
                heartbeat_interval=2,
                offline_timeout=6,
            )
        
        assert "duplicate" in str(exc.value).lower()
    
    def test_replaces_stale_robot(self):
        """Test replacing a stale robot session."""
        state = CloudState()
        current_time = time.time()
        
        # Register first robot with old timestamp
        old_session = RobotSession(
            robot_id="robot_001",
            session_id="sess_old",
            registered_at=current_time - 10,
            last_heartbeat=current_time - 10,
            heartbeat_interval=2,
            offline_timeout=6,
        )
        state.active_sessions["robot_001"] = old_session
        
        # Register again - should replace
        new_session = state.register_robot(
            robot_id="robot_001",
            heartbeat_interval=2,
            offline_timeout=6,
        )
        
        assert new_session.session_id != old_session.session_id
        assert new_session.session_id in state.active_sessions["robot_001"].session_id
    
    def test_update_heartbeat(self):
        """Test updating robot heartbeat."""
        state = CloudState()
        
        session = state.register_robot(
            robot_id="robot_001",
            heartbeat_interval=2,
            offline_timeout=6,
        )
        
        old_heartbeat = session.last_heartbeat
        time.sleep(0.1)
        
        updated = state.update_robot_heartbeat("robot_001")
        
        assert updated is not None
        assert updated.last_heartbeat > old_heartbeat
    
    def test_heartbeat_marks_offline_as_online(self):
        """Test that heartbeat can bring offline robot back online."""
        state = CloudState()
        current_time = time.time()
        
        session = RobotSession(
            robot_id="robot_001",
            session_id="sess_123",
            registered_at=current_time - 10,
            last_heartbeat=current_time - 10,
            heartbeat_interval=2,
            offline_timeout=6,
            status=RobotLifecycleStatus.OFFLINE,
        )
        state.active_sessions["robot_001"] = session
        
        assert not session.is_online()
        
        state.update_robot_heartbeat("robot_001")
        
        assert session.is_online()
    
    def test_list_online_robots(self):
        """Test listing online robots."""
        state = CloudState()
        current_time = time.time()
        
        # Register fresh robot
        state.register_robot(
            robot_id="robot_001",
            heartbeat_interval=2,
            offline_timeout=6,
        )
        
        # Register stale robot
        stale_session = RobotSession(
            robot_id="robot_002",
            session_id="sess_stale",
            registered_at=current_time - 10,
            last_heartbeat=current_time - 10,
            heartbeat_interval=2,
            offline_timeout=6,
        )
        state.active_sessions["robot_002"] = stale_session
        
        online = state.list_online_robots()
        
        assert len(online) == 1
        assert "robot_001" in online
        assert "robot_002" not in online
    
    def test_allocate_player_port(self):
        """Test allocating player ports."""
        state = CloudState()
        
        port1 = state.allocate_player_port()
        port2 = state.allocate_player_port()
        
        assert port2 > port1
        assert port2 == port1 + 1
    
    def test_set_player_info(self):
        """Test setting player information."""
        state = CloudState()
        
        session = state.register_robot(
            robot_id="robot_001",
            heartbeat_interval=2,
            offline_timeout=6,
        )
        
        success = state.set_player_info(
            robot_id="robot_001",
            player_pid=12345,
            player_port=5755,
        )
        
        assert success
        assert session.player_pid == 12345
        assert session.player_port == 5755
    
    def test_set_player_info_nonexistent_robot(self):
        """Test setting player info for nonexistent robot."""
        state = CloudState()
        
        success = state.set_player_info(
            robot_id="nonexistent",
            player_pid=12345,
            player_port=5755,
        )
        
        assert not success


# ============================================================================
# ROBOT REGISTRATION FLOW TESTS
# ============================================================================

class TestRobotRegistrationFlow:
    """Test complete robot registration flows."""
    
    def test_first_robot_registration_success(self):
        """Test successful first robot registration."""
        state = CloudState()
        
        session = state.register_robot(
            robot_id="robot_001",
            heartbeat_interval=2,
            offline_timeout=6,
        )
        
        assert session is not None
        assert session.robot_id == "robot_001"
        assert session.status == RobotLifecycleStatus.ONLINE
    
    def test_multiple_robots_registration(self):
        """Test registering multiple different robots."""
        state = CloudState()
        
        session1 = state.register_robot("robot_001", 2, 6)
        session2 = state.register_robot("robot_002", 2, 6)
        session3 = state.register_robot("robot_003", 2, 6)
        
        assert len(state.active_sessions) == 3
        assert "robot_001" in state.active_sessions
        assert "robot_002" in state.active_sessions
        assert "robot_003" in state.active_sessions
    
    def test_duplicate_rejection_with_timeout(self):
        """Test duplicate rejection with custom timeout."""
        state = CloudState()
        
        session1 = state.register_robot(
            robot_id="robot_001",
            heartbeat_interval=2,
            offline_timeout=10,  # Custom 10s timeout
        )
        
        with pytest.raises(ValueError):
            state.register_robot(
                robot_id="robot_001",
                heartbeat_interval=2,
                offline_timeout=10,
            )
    
    def test_stale_to_online_transition(self):
        """Test transition from stale to online."""
        state = CloudState()
        current_time = time.time()
        
        # Create stale session
        stale_session = RobotSession(
            robot_id="robot_001",
            session_id="sess_old",
            registered_at=current_time - 8,
            last_heartbeat=current_time - 8,
            heartbeat_interval=2,
            offline_timeout=6,
        )
        state.active_sessions["robot_001"] = stale_session
        
        # Re-register
        new_session = state.register_robot(
            robot_id="robot_001",
            heartbeat_interval=2,
            offline_timeout=6,
        )
        
        assert new_session.status == RobotLifecycleStatus.ONLINE
        assert stale_session.status == RobotLifecycleStatus.OFFLINE


# ============================================================================
# HEARTBEAT MANAGEMENT TESTS
# ============================================================================

class TestHeartbeatManagement:
    """Test heartbeat receiving and processing."""
    
    def test_heartbeat_updates_timestamp(self):
        """Test that heartbeat updates last_heartbeat."""
        state = CloudState()
        
        session = state.register_robot(
            robot_id="robot_001",
            heartbeat_interval=2,
            offline_timeout=6,
        )
        
        old_time = session.last_heartbeat
        time.sleep(0.1)
        
        state.update_robot_heartbeat("robot_001")
        
        assert session.last_heartbeat > old_time
    
    def test_heartbeat_from_unregistered_robot(self):
        """Test heartbeat from unregistered robot."""
        state = CloudState()
        
        result = state.update_robot_heartbeat("unknown_robot")
        
        assert result is None
    
    def test_consecutive_heartbeats(self):
        """Test sending consecutive heartbeats."""
        state = CloudState()
        
        session = state.register_robot(
            robot_id="robot_001",
            heartbeat_interval=2,
            offline_timeout=6,
        )
        
        initial_time = session.last_heartbeat
        
        for i in range(5):
            time.sleep(0.1)
            state.update_robot_heartbeat("robot_001")
            assert session.last_heartbeat > initial_time
        
        assert session.is_online()
    
    def test_heartbeat_prevents_timeout(self):
        """Test that heartbeats prevent timeout."""
        state = CloudState()
        current_time = time.time()
        
        session = RobotSession(
            robot_id="robot_001",
            session_id="sess_123",
            registered_at=current_time - 1,
            last_heartbeat=current_time - 1,
            heartbeat_interval=2,
            offline_timeout=OFFLINE_TIMEOUT,
        )
        state.active_sessions["robot_001"] = session
        
        # Initially stale
        time.sleep(0.1)
        current_time = time.time()
        assert session.is_stale(current_time + OFFLINE_TIMEOUT + 1)
        
        # After heartbeat, not stale
        state.update_robot_heartbeat("robot_001")
        time.sleep(0.1)
        current_time = time.time()
        assert not session.is_stale(current_time + 1)


# ============================================================================
# PLAYER ALLOCATION TESTS
# ============================================================================

class TestPlayerAllocation:
    """Test player port allocation and process info."""
    
    def test_player_port_allocation_increments(self):
        """Test that player port allocation increments."""
        state = CloudState()
        
        ports = [state.allocate_player_port() for _ in range(5)]
        
        # All ports should be unique and incrementing
        assert len(set(ports)) == 5
        assert ports == sorted(ports)
    
    def test_multiple_robots_different_ports(self):
        """Test different robots get different player ports."""
        state = CloudState()
        
        for i in range(3):
            robot_id = f"robot_{i:03d}"
            state.register_robot(robot_id, 2, 6)
            port = state.allocate_player_port()
            state.set_player_info(robot_id, player_pid=5000 + i, player_port=port)
        
        # Check all robots have different ports
        ports = [s.player_port for s in state.active_sessions.values()]
        assert len(set(ports)) == 3


# ============================================================================
# INTEGRATION TESTS
# ============================================================================

class TestPhase3Integration:
    """Integration tests for Phase 3 functionality."""
    
    def test_main_registration_and_heartbeat_workflow(self):
        """Test main registration and heartbeat workflow."""
        state = CloudState()
        
        # Step 1: Register robot
        session = state.register_robot(
            robot_id="robot_001",
            heartbeat_interval=HEARTBEAT_INTERVAL,
            offline_timeout=OFFLINE_TIMEOUT,
        )
        assert session.is_online()
        
        # Step 2: Allocate player port and spawn
        player_port = state.allocate_player_port()
        state.set_player_info("robot_001", player_pid=5000, player_port=player_port)
        
        # Step 3: List online robots
        online = state.list_online_robots()
        assert "robot_001" in online
        
        # Step 4: Send heartbeats
        for _ in range(3):
            state.update_robot_heartbeat("robot_001")
            time.sleep(0.1)
        
        assert session.is_online()
    
    def test_multiple_robots_independent_lifecycle(self):
        """Test multiple robots have independent lifecycle."""
        state = CloudState()
        current_time = time.time()
        
        # Register robot 1
        s1 = state.register_robot("robot_001", 2, 6)
        
        # Register robot 2 - stale
        s2 = RobotSession(
            robot_id="robot_002",
            session_id="sess_old",
            registered_at=current_time - 10,
            last_heartbeat=current_time - 10,
            heartbeat_interval=2,
            offline_timeout=6,
        )
        state.active_sessions["robot_002"] = s2
        
        # Update robot 1
        state.update_robot_heartbeat("robot_001")
        
        # Robot 1 still online, robot 2 stale
        online = state.list_online_robots()
        assert "robot_001" in online
        assert "robot_002" not in online
    
    def test_robot_lifecycle_complete(self):
        """Test complete robot lifecycle: register -> heartbeat -> offline."""
        state = CloudState()
        
        # Register
        session = state.register_robot("robot_001", 2, 6)
        assert session.is_online()
        
        # Heartbeat keeps alive
        state.update_robot_heartbeat("robot_001")
        assert session.is_online()
        
        # Mark offline
        session.mark_offline()
        assert not session.is_online()
        
        # But heartbeat can bring it back
        state.update_robot_heartbeat("robot_001")
        assert session.is_online()


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
