"""
Configuration module for CURIE Triangle Mesh System.
Centralizes constants and configuration management for all services.
"""

import os
from typing import Optional

# ============================================================================
# HEARTBEAT & LIFECYCLE CONFIGURATION
# ============================================================================
HEARTBEAT_INTERVAL: int = int(os.getenv("HEARTBEAT_INTERVAL", "2"))  # seconds
OFFLINE_TIMEOUT: int = int(os.getenv("OFFLINE_TIMEOUT", "6"))  # seconds
HEARTBEAT_TIMEOUT_MULTIPLIER: int = int(os.getenv("HEARTBEAT_TIMEOUT_MULTIPLIER", "3"))
REGISTRATION_RETRY_BASE_SECONDS: float = float(
    os.getenv("REGISTRATION_RETRY_BASE_SECONDS", "1.0")
)
REGISTRATION_RETRY_MAX_SECONDS: float = float(
    os.getenv("REGISTRATION_RETRY_MAX_SECONDS", "8.0")
)
HEARTBEAT_RETRY_BASE_SECONDS: float = float(
    os.getenv("HEARTBEAT_RETRY_BASE_SECONDS", "1.0")
)
HEARTBEAT_RETRY_MAX_SECONDS: float = float(
    os.getenv("HEARTBEAT_RETRY_MAX_SECONDS", "8.0")
)

# ============================================================================
# ZMQ CONFIGURATION
# ============================================================================
ZMQ_BASE_PORT: int = int(os.getenv("ZMQ_BASE_PORT", "5555"))
ZMQ_ROBOT_PUB_PORT_OFFSET: int = 0
ZMQ_USER_PUB_PORT_OFFSET: int = 100
ZMQ_PLAYER_PUB_PORT_OFFSET: int = 200
ZMQ_BIND_ADDRESS: str = os.getenv("ZMQ_BIND_ADDRESS", "127.0.0.1")
ZMQ_RECONNECT_INTERVAL_MS: int = int(os.getenv("ZMQ_RECONNECT_INTERVAL_MS", "100"))
ZMQ_RECONNECT_INTERVAL_MAX_MS: int = int(
    os.getenv("ZMQ_RECONNECT_INTERVAL_MAX_MS", "1000")
)
ZMQ_MAX_RETRIES: int = int(os.getenv("ZMQ_MAX_RETRIES", "5"))

# ============================================================================
# CLOUD SERVICE CONFIGURATION
# ============================================================================
CLOUD_HOST: str = os.getenv("CLOUD_HOST", "127.0.0.1")
CLOUD_PORT: int = int(os.getenv("CLOUD_PORT", "8000"))
CLOUD_API_BASE_URL: str = f"http://{CLOUD_HOST}:{CLOUD_PORT}"
CLOUD_WS_BASE_URL: str = f"ws://{CLOUD_HOST}:{CLOUD_PORT}"

# ============================================================================
# TOPICS
# ============================================================================
def get_sensor_topic(robot_id: str) -> str:
    """Get sensor topic for a robot."""
    return f"robot/{robot_id}/sensor"


def get_command_topic(robot_id: str) -> str:
    """Get command topic for a robot."""
    return f"robot/{robot_id}/command"


def get_processed_topic(robot_id: str) -> str:
    """Get processed data topic for a robot."""
    return f"robot/{robot_id}/processed"


def get_status_topic(robot_id: str) -> str:
    """Get status topic for a robot."""
    return f"robot/{robot_id}/status"


# ============================================================================
# MESSAGE TYPES
# ============================================================================
class MessageType:
    """Message type constants."""
    HEARTBEAT = "heartbeat"
    SENSOR = "sensor"
    COMMAND = "command"
    PROCESSED = "processed"
    STATUS = "status"


# ============================================================================
# ENTITY TYPES
# ============================================================================
class EntityType:
    """Entity type constants."""
    ROBOT = "robot"
    PLAYER = "player"
    USER = "user"
    CLOUD = "cloud"


# ============================================================================
# CONTROL API CONFIGURATION
# ============================================================================
WEBSOCKET_HEARTBEAT_INTERVAL: int = 5  # seconds
