"""
Cloud Service data models and state management.
Handles robot registration, lifecycle, and player association.
"""

import time
import uuid
from dataclasses import dataclass, field
from enum import Enum
from typing import Dict, Optional


class RobotLifecycleStatus(str, Enum):
    """Robot lifecycle statuses."""
    CONNECTING = "connecting"
    ONLINE = "online"
    OFFLINE = "offline"
    STALE = "stale"


@dataclass
class RobotSession:
    """Represents an active robot connection session."""
    robot_id: str
    session_id: str
    registered_at: float
    last_heartbeat: float
    heartbeat_interval: int
    offline_timeout: int
    status: RobotLifecycleStatus = RobotLifecycleStatus.CONNECTING
    player_pid: Optional[int] = None
    player_port: Optional[int] = None
    metadata: Dict = field(default_factory=dict)

    def update_heartbeat(self) -> None:
        """Update last heartbeat timestamp."""
        self.last_heartbeat = time.time()
        if self.status in (RobotLifecycleStatus.STALE, RobotLifecycleStatus.OFFLINE):
            self.status = RobotLifecycleStatus.ONLINE

    def is_online(self) -> bool:
        """Check if robot is currently online."""
        return self.status in (RobotLifecycleStatus.ONLINE, RobotLifecycleStatus.CONNECTING)

    def is_stale(self, current_time: float) -> bool:
        """Check if robot has not sent heartbeat within timeout."""
        time_since_heartbeat = current_time - self.last_heartbeat
        is_stale = time_since_heartbeat > self.offline_timeout
        return is_stale

    def mark_offline(self) -> None:
        """Mark robot as offline."""
        self.status = RobotLifecycleStatus.OFFLINE


@dataclass
class CloudState:
    """Global cloud service state."""
    active_sessions: Dict[str, RobotSession] = field(default_factory=dict)
    next_player_port: int = 5755  # Starting port for player PUB servers
    
    def register_robot(
        self,
        robot_id: str,
        heartbeat_interval: int,
        offline_timeout: int
    ) -> RobotSession:
        """
        Register or update a robot session.
        - Accept new registrations
        - Reject duplicate healthy robots
        - Replace stale/offline robots
        """
        current_time = time.time()
        
        # Check if robot already exists
        if robot_id in self.active_sessions:
            existing = self.active_sessions[robot_id]
            
            # If existing robot is healthy (online), reject duplicate
            if existing.is_online() and not existing.is_stale(current_time):
                raise ValueError(
                    f"Robot {robot_id} is already registered and healthy. "
                    f"Cannot accept duplicate registration."
                )
            
            # If existing robot is stale or offline, replace it
            if existing.is_stale(current_time) or not existing.is_online():
                # Cleanup old session
                existing.mark_offline()
        
        # Create new session
        session = RobotSession(
            robot_id=robot_id,
            session_id=str(uuid.uuid4()),
            registered_at=current_time,
            last_heartbeat=current_time,
            heartbeat_interval=heartbeat_interval,
            offline_timeout=offline_timeout,
            status=RobotLifecycleStatus.ONLINE,
        )
        
        self.active_sessions[robot_id] = session
        return session
    
    def update_robot_heartbeat(self, robot_id: str) -> Optional[RobotSession]:
        """Update robot heartbeat and return session if valid."""
        if robot_id not in self.active_sessions:
            return None
        
        session = self.active_sessions[robot_id]
        session.update_heartbeat()
        return session
    
    def get_robot_status(self, robot_id: str) -> Optional[RobotSession]:
        """Get robot session status."""
        return self.active_sessions.get(robot_id)
    
    def list_online_robots(self) -> Dict[str, RobotSession]:
        """List all online robots."""
        current_time = time.time()
        online = {}
        
        for robot_id, session in self.active_sessions.items():
            if session.is_online() and not session.is_stale(current_time):
                online[robot_id] = session
            elif session.is_stale(current_time):
                session.status = RobotLifecycleStatus.OFFLINE
        
        return online
    
    def allocate_player_port(self) -> int:
        """Allocate a unique port for a new player PUB server."""
        port = self.next_player_port
        self.next_player_port += 1
        return port
    
    def set_player_info(
        self,
        robot_id: str,
        player_pid: int,
        player_port: int
    ) -> bool:
        """Set player process info for a robot."""
        session = self.active_sessions.get(robot_id)
        if session:
            session.player_pid = player_pid
            session.player_port = player_port
            return True
        return False
