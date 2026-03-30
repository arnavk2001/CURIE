"""
Message schemas and serialization contracts for CURIE Triangle Mesh System.
Defines strict JSON schema validation for all messages across components.
"""

from datetime import datetime
from typing import Any, Dict, Optional
from pydantic import BaseModel, Field, validator
from enum import Enum
import json


# ============================================================================
# CONTROL PLANE REQUEST/RESPONSE MODELS
# ============================================================================


class RegisterRobotRequest(BaseModel):
    """Robot registration request to cloud service."""
    robot_id: str = Field(..., description="Unique robot identifier")
    heartbeat_interval: int = Field(default=2, description="Heartbeat interval in seconds")

    class Config:
        schema_extra = {
            "example": {
                "robot_id": "robot_001",
                "heartbeat_interval": 2
            }
        }


class RegisterRobotResponse(BaseModel):
    """Cloud service response to robot registration."""
    success: bool
    message: str
    session_id: Optional[str] = None
    error_code: Optional[str] = None


class HeartbeatRequest(BaseModel):
    """Robot heartbeat request."""
    robot_id: str
    session_id: str
    timestamp: float = Field(default_factory=lambda: datetime.utcnow().timestamp())

    class Config:
        schema_extra = {
            "example": {
                "robot_id": "robot_001",
                "session_id": "sess_xyz123",
                "timestamp": 1699564800.123
            }
        }


class HeartbeatResponse(BaseModel):
    """Cloud service response to heartbeat."""
    ack: bool
    remote_timestamp: float


class RobotStatus(BaseModel):
    """Robot status information."""
    robot_id: str
    status: str  # "online", "offline", "connecting"
    last_heartbeat: float
    connected: bool


class ListRobotsResponse(BaseModel):
    """Response listing all connected robots."""
    robots: list[RobotStatus]
    count: int


class ConnectRobotRequest(BaseModel):
    """User request to connect to a robot."""
    robot_id: str
    user_id: Optional[str] = None


class ConnectRobotResponse(BaseModel):
    """Cloud response containing mesh connectivity info."""
    success: bool
    session_id: Optional[str] = None
    robot_zmq_pub_port: Optional[int] = None
    user_zmq_pub_port: Optional[int] = None
    player_zmq_pub_port: Optional[int] = None
    zmq_bind_address: Optional[str] = None
    error_code: Optional[str] = None
    error_message: Optional[str] = None

    class Config:
        schema_extra = {
            "example": {
                "success": True,
                "session_id": "sess_abc123",
                "robot_zmq_pub_port": 5555,
                "user_zmq_pub_port": 5655,
                "player_zmq_pub_port": 5755,
                "zmq_bind_address": "127.0.0.1"
            }
        }


# ============================================================================
# MESSAGE PAYLOAD MODELS (Data Path)
# ============================================================================


class SensorData(BaseModel):
    """Sensor data published by robot."""
    state: float = Field(..., description="Current state value")
    speed: float = Field(default=0.0, description="Current speed")
    heading: float = Field(default=0.0, description="Current heading in degrees")
    timestamp: float = Field(default_factory=lambda: datetime.utcnow().timestamp())

    class Config:
        schema_extra = {
            "example": {
                "state": 25.5,
                "speed": 0.5,
                "heading": 45.0,
                "timestamp": 1699564800.123
            }
        }


class CommandData(BaseModel):
    """Command sent by user to robot."""
    command: str = Field(..., description="Command name: forward, backward, left, right, stop")
    parameters: Optional[Dict[str, Any]] = Field(default_factory=dict, description="Command parameters")
    timestamp: float = Field(default_factory=lambda: datetime.utcnow().timestamp())

    @validator('command')
    def validate_command(cls, v):
        valid_commands = {"forward", "backward", "left", "right", "stop"}
        if v not in valid_commands:
            raise ValueError(f"Invalid command: {v}. Must be one of {valid_commands}")
        return v

    class Config:
        schema_extra = {
            "example": {
                "command": "forward",
                "parameters": {"speed": 0.5},
                "timestamp": 1699564800.123
            }
        }


class ProcessedData(BaseModel):
    """Processed sensor data republished by player."""
    state: float = Field(..., description="Processed state value")
    status: str = Field(default="normal", description="Processing status")
    speed: Optional[float] = None
    heading: Optional[float] = None
    timestamp: float = Field(default_factory=lambda: datetime.utcnow().timestamp())

    class Config:
        schema_extra = {
            "example": {
                "state": 25.5,
                "status": "normal",
                "speed": 0.5,
                "heading": 45.0,
                "timestamp": 1699564800.123
            }
        }


class StatusData(BaseModel):
    """Status update from any entity."""
    source: str = Field(..., description="Entity publishing status: robot, player, user, cloud")
    status_type: str = Field(..., description="Type of status: online, offline, error, info")
    message: str = Field(default="", description="Status message")
    robot_id: Optional[str] = None
    session_id: Optional[str] = None
    timestamp: float = Field(default_factory=lambda: datetime.utcnow().timestamp())

    class Config:
        schema_extra = {
            "example": {
                "source": "robot",
                "status_type": "online",
                "message": "Robot connected",
                "robot_id": "robot_001",
                "timestamp": 1699564800.123
            }
        }


# ============================================================================
# MESSAGE ENVELOPE (Wraps all pub/sub messages)
# ============================================================================


class MessageEnvelope(BaseModel):
    """Universal message envelope for all pub/sub communications."""
    timestamp: float = Field(default_factory=lambda: datetime.utcnow().timestamp())
    source: str = Field(..., description="Entity publishing: robot, player, user, cloud")
    robot_id: str = Field(..., description="Robot identifier")
    message_type: str = Field(..., description="Message type: sensor, command, processed, status")
    payload: Dict[str, Any] = Field(..., description="Message payload")
    session_id: Optional[str] = None
    version: str = Field(default="1.0", description="Message format version")

    class Config:
        schema_extra = {
            "example": {
                "timestamp": 1699564800.123,
                "source": "robot",
                "robot_id": "robot_001",
                "message_type": "sensor",
                "payload": {
                    "state": 25.5,
                    "speed": 0.5,
                    "heading": 45.0,
                    "timestamp": 1699564800.123
                },
                "session_id": "sess_abc123",
                "version": "1.0"
            }
        }

    def to_json(self) -> str:
        """Serialize envelope to JSON."""
        return self.model_dump_json()

    @staticmethod
    def from_json(data: str) -> "MessageEnvelope":
        """Deserialize envelope from JSON."""
        return MessageEnvelope.model_validate_json(data)


# ============================================================================
# SCHEMA VALIDATORS
# ============================================================================


class MessageValidator:
    """Utility for validating messages against schemas."""

    @staticmethod
    def validate_envelope(data: Dict[str, Any]) -> bool:
        """Validate a message envelope."""
        try:
            MessageEnvelope(**data)
            return True
        except Exception as e:
            return False

    @staticmethod
    def validate_sensor_data(data: Dict[str, Any]) -> bool:
        """Validate sensor data payload."""
        try:
            SensorData(**data)
            return True
        except Exception:
            return False

    @staticmethod
    def validate_command_data(data: Dict[str, Any]) -> bool:
        """Validate command data payload."""
        try:
            CommandData(**data)
            return True
        except Exception:
            return False

    @staticmethod
    def validate_processed_data(data: Dict[str, Any]) -> bool:
        """Validate processed data payload."""
        try:
            ProcessedData(**data)
            return True
        except Exception:
            return False

    @staticmethod
    def validate_status_data(data: Dict[str, Any]) -> bool:
        """Validate status data payload."""
        try:
            StatusData(**data)
            return True
        except Exception:
            return False

    @staticmethod
    def parse_message_safe(json_str: str) -> Optional[MessageEnvelope]:
        """
        Safely parse a JSON message.
        Returns None if parsing/validation fails (no exception raised).
        """
        try:
            data = json.loads(json_str)
            return MessageEnvelope(**data)
        except Exception:
            return None
