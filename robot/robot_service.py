"""Robot service with Phase 4 heartbeat plus ZeroMQ mesh communication."""

import os
import asyncio
import logging
import time
from typing import Optional

import aiohttp
from robot.robot_sdk import Robot
from shared.config import (
    HEARTBEAT_INTERVAL,
    CLOUD_API_BASE_URL,
    REGISTRATION_RETRY_BASE_SECONDS,
    REGISTRATION_RETRY_MAX_SECONDS,
    HEARTBEAT_RETRY_BASE_SECONDS,
    HEARTBEAT_RETRY_MAX_SECONDS,
    EntityType,
    MessageType,
    ZMQ_BASE_PORT,
    ZMQ_USER_PUB_PORT_OFFSET,
    ZMQ_PLAYER_PUB_PORT_OFFSET,
    ZMQ_BIND_ADDRESS,
    get_command_topic,
    get_processed_topic,
    get_sensor_topic,
    get_status_topic,
)
from shared.zmq_mesh import ZmqMeshNode


# ============================================================================
# LOGGING CONFIGURATION
# ============================================================================
def setup_logging(robot_id: str):
    """Setup logging with robot ID."""
    logging.basicConfig(
        level=logging.INFO,
        format=f'[%(asctime)s] [Robot-{robot_id}] %(levelname)s: %(message)s'
    )


# ============================================================================
# ROBOT SERVICE CLASS
# ============================================================================

class RobotService:
    """Robot service for CURIE Triangle Mesh System."""
    
    def __init__(self, robot_id: str):
        """
        Initialize robot service.
        
        Args:
            robot_id: Unique identifier for this robot
        """
        self.robot_id = robot_id
        self.logger = logging.getLogger(__name__)
        
        # Robot instance
        self.robot = Robot()
        
        # Cloud connection state
        self.session_id: Optional[str] = None
        self.registered = False
        self.running = False
        
        # Cloud service URL
        self.cloud_url = CLOUD_API_BASE_URL

        # Mesh state (initialized after connect info is available)
        self.mesh: Optional[ZmqMeshNode] = None
        self.robot_pub_port = ZMQ_BASE_PORT
        self.user_pub_port = ZMQ_BASE_PORT + ZMQ_USER_PUB_PORT_OFFSET
        self.player_pub_port = ZMQ_BASE_PORT + ZMQ_PLAYER_PUB_PORT_OFFSET
        self.bind_address = ZMQ_BIND_ADDRESS

        self.sensor_topic = get_sensor_topic(self.robot_id)
        self.command_topic = get_command_topic(self.robot_id)
        self.processed_topic = get_processed_topic(self.robot_id)
        self.status_topic = get_status_topic(self.robot_id)

    @staticmethod
    def calculate_backoff_delay(attempt: int, base_seconds: float, max_seconds: float) -> float:
        """Compute capped exponential backoff delay for retries."""
        if attempt <= 0:
            return 0.0
        return min(max_seconds, base_seconds * (2 ** (attempt - 1)))

    async def _register_with_backoff(self, max_attempts: int) -> bool:
        """Register robot with exponential backoff between attempts."""
        for attempt in range(1, max_attempts + 1):
            if await self.register_with_cloud():
                return True

            if attempt < max_attempts:
                delay = self.calculate_backoff_delay(
                    attempt,
                    REGISTRATION_RETRY_BASE_SECONDS,
                    REGISTRATION_RETRY_MAX_SECONDS,
                )
                self.logger.info(
                    "Registration attempt %s failed, retrying in %.2fs",
                    attempt,
                    delay,
                )
                await asyncio.sleep(delay)
        return False
    
    async def register_with_cloud(self) -> bool:
        """
        Register this robot with the cloud service.
        
        Returns:
            True if registration successful, False otherwise
        """
        register_url = f"{self.cloud_url}/robots/register"
        payload = {
            "robot_id": self.robot_id,
            "heartbeat_interval": HEARTBEAT_INTERVAL,
        }
        
        try:
            async with aiohttp.ClientSession() as session:
                async with session.post(register_url, json=payload, timeout=aiohttp.ClientTimeout(total=5)) as resp:
                    if resp.status == 200:
                        data = await resp.json()
                        if data.get("success"):
                            self.session_id = data.get("session_id")
                            self.registered = True
                            self.logger.info(
                                f"Registered with cloud service (session_id: {self.session_id})"
                            )
                            return True
                        else:
                            self.logger.error(f"Registration failed: {data.get('message')}")
                            return False
                    else:
                        self.logger.error(f"Registration request failed: HTTP {resp.status}")
                        return False
        except Exception as e:
            self.logger.error(f"Failed to register with cloud: {e}")
            return False
    
    async def send_heartbeat(self) -> bool:
        """
        Send heartbeat to cloud service.
        
        Returns:
            True if heartbeat successful, False otherwise
        """
        if not self.registered or not self.session_id:
            return False
        
        heartbeat_url = f"{self.cloud_url}/robots/{self.robot_id}/heartbeat"
        payload = {
            "robot_id": self.robot_id,
            "session_id": self.session_id,
            "timestamp": time.time(),
        }
        
        try:
            async with aiohttp.ClientSession() as session:
                async with session.post(heartbeat_url, json=payload, timeout=aiohttp.ClientTimeout(total=5)) as resp:
                    if resp.status == 200:
                        return True
                    else:
                        self.logger.warning(f"Heartbeat failed: HTTP {resp.status}")
                        return False
        except Exception as e:
            self.logger.warning(f"Failed to send heartbeat: {e}")
            return False

    async def fetch_mesh_config(self) -> bool:
        """Fetch mesh ports from cloud connect endpoint."""
        connect_url = f"{self.cloud_url}/robots/{self.robot_id}/connect"
        payload = {"robot_id": self.robot_id, "user_id": "robot-bootstrap"}

        try:
            async with aiohttp.ClientSession() as session:
                async with session.post(
                    connect_url,
                    json=payload,
                    timeout=aiohttp.ClientTimeout(total=5),
                ) as resp:
                    if resp.status != 200:
                        self.logger.error("Failed to fetch mesh config: HTTP %s", resp.status)
                        return False
                    data = await resp.json()
                    if not data.get("success"):
                        self.logger.error(
                            "Cloud rejected mesh config request: %s",
                            data.get("error_message", "unknown error"),
                        )
                        return False

                    self.robot_pub_port = int(data.get("robot_zmq_pub_port", self.robot_pub_port))
                    self.user_pub_port = int(data.get("user_zmq_pub_port", self.user_pub_port))
                    self.player_pub_port = int(
                        data.get("player_zmq_pub_port", self.player_pub_port)
                    )
                    self.bind_address = data.get("zmq_bind_address", self.bind_address)
                    self.logger.info(
                        "Mesh config loaded robot=%s user=%s player=%s",
                        self.robot_pub_port,
                        self.user_pub_port,
                        self.player_pub_port,
                    )
                    return True
        except Exception as e:
            self.logger.error(f"Failed to fetch mesh config: {e}")
            return False

    async def setup_mesh(self) -> bool:
        """Initialize robot mesh sockets."""
        self.mesh = ZmqMeshNode(
            node_name=EntityType.ROBOT,
            robot_id=self.robot_id,
            own_pub_port=self.robot_pub_port,
            peer_pub_ports=[self.user_pub_port, self.player_pub_port],
            subscribed_topics=[self.command_topic, self.status_topic, self.processed_topic],
            bind_address=self.bind_address,
            session_id=self.session_id,
        )
        try:
            await self.mesh.start()
            return True
        except Exception as e:
            self.logger.error(f"Failed to setup mesh: {e}")
            return False

    async def _publish_status(self, status_type: str, message: str) -> None:
        """Publish robot status to mesh."""
        if self.mesh is None:
            return
        await self.mesh.publish(
            topic=self.status_topic,
            message_type=MessageType.STATUS,
            payload={
                "source": EntityType.ROBOT,
                "status_type": status_type,
                "message": message,
                "robot_id": self.robot_id,
                "session_id": self.session_id,
                "timestamp": time.time(),
            },
        )

    async def sensor_publish_loop(self) -> None:
        """Publish robot sensor data every second."""
        while self.running:
            if self.mesh is not None:
                state = self.robot.read_state()
                await self.mesh.publish(
                    topic=self.sensor_topic,
                    message_type=MessageType.SENSOR,
                    payload={
                        "state": float(state["state"]),
                        "speed": float(state["speed"]),
                        "heading": float(state["heading"]),
                        "timestamp": time.time(),
                    },
                )
            await asyncio.sleep(1)

    async def command_receive_loop(self) -> None:
        """Receive and apply commands from user topic."""
        while self.running:
            if self.mesh is None:
                await asyncio.sleep(0.1)
                continue

            msg = await self.mesh.receive(timeout_ms=300)
            if msg is None:
                continue
            if msg.topic != self.command_topic:
                continue

            payload = msg.envelope.payload
            await self.apply_command(payload)

    async def apply_command(self, payload: dict) -> None:
        """Apply user command to robot SDK."""
        command = payload.get("command")
        params = payload.get("parameters", {}) or {}

        try:
            if command == "forward":
                self.robot.forward(float(params.get("speed", 0.5)))
            elif command == "backward":
                self.robot.backward(float(params.get("speed", 0.5)))
            elif command == "left":
                self.robot.left(float(params.get("angle", 45.0)))
            elif command == "right":
                self.robot.right(float(params.get("angle", 45.0)))
            elif command == "stop":
                self.robot.stop()
            else:
                raise ValueError(f"Unknown command: {command}")

            self.logger.info("Applied command: %s %s", command, params)
            await self._publish_status("info", f"command applied: {command}")
        except Exception as e:
            self.logger.error("Command failed: %s", e)
            await self._publish_status("error", f"command failed: {command}")
    
    async def heartbeat_loop(self) -> None:
        """
        Send heartbeats at regular intervals.
        Runs until stop is called or connection fails.
        """
        consecutive_failures = 0
        max_failures = 5
        
        while self.running:
            try:
                success = await self.send_heartbeat()
                
                if success:
                    consecutive_failures = 0
                    self.logger.debug("Heartbeat sent successfully")
                    await asyncio.sleep(HEARTBEAT_INTERVAL)
                else:
                    consecutive_failures += 1
                    if consecutive_failures > max_failures:
                        self.logger.error(
                            f"Too many consecutive heartbeat failures ({max_failures}). "
                            "Attempting re-registration."
                        )
                        # Try to re-register with retry backoff.
                        self.registered = False
                        if await self._register_with_backoff(max_attempts=3):
                            consecutive_failures = 0

                    delay = self.calculate_backoff_delay(
                        consecutive_failures,
                        HEARTBEAT_RETRY_BASE_SECONDS,
                        HEARTBEAT_RETRY_MAX_SECONDS,
                    )
                    await asyncio.sleep(max(HEARTBEAT_INTERVAL, delay))
                
            except Exception as e:
                self.logger.error(f"Error in heartbeat loop: {e}")
                await asyncio.sleep(HEARTBEAT_INTERVAL)
    
    async def start(self) -> None:
        """Start robot service."""
        self.logger.info(
            f"Robot service starting (ID: {self.robot_id}, "
            f"Cloud: {self.cloud_url})"
        )
        self.running = True
        
        # Try to register with cloud
        max_registration_attempts = 3
        await self._register_with_backoff(max_registration_attempts)
        
        if not self.registered:
            self.logger.error("Failed to register with cloud service after maximum attempts")
            self.running = False
            return

        if not await self.fetch_mesh_config():
            self.logger.error("Cannot start mesh without cloud connect config")
            self.running = False
            return

        if not await self.setup_mesh():
            self.logger.error("Mesh initialization failed")
            self.running = False
            return

        await self._publish_status("online", "robot started")

        heartbeat_task = asyncio.create_task(self.heartbeat_loop())
        sensor_task = asyncio.create_task(self.sensor_publish_loop())
        command_task = asyncio.create_task(self.command_receive_loop())

        try:
            await asyncio.gather(heartbeat_task, sensor_task, command_task)
        except KeyboardInterrupt:
            self.logger.info("Robot service interrupted")
        finally:
            heartbeat_task.cancel()
            sensor_task.cancel()
            command_task.cancel()
            self.running = False
            await self._publish_status("offline", "robot stopping")
            if self.mesh is not None:
                await self.mesh.stop()
    
    async def stop(self) -> None:
        """Stop robot service."""
        self.logger.info("Robot service stopping")
        self.running = False


async def main():
    """Main entrypoint for robot service."""
    # Get robot ID from environment
    robot_id = os.getenv("ROBOT_ID", "robot_001")
    
    setup_logging(robot_id)
    
    service = RobotService(robot_id)
    
    try:
        await service.start()
    except KeyboardInterrupt:
        await service.stop()
    except Exception as e:
        logging.error(f"Fatal error: {e}", exc_info=True)


if __name__ == "__main__":
    asyncio.run(main())
