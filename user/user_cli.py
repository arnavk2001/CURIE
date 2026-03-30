"""User CLI for Phase 4 mesh communication and command publishing."""

import argparse
import asyncio
import logging
import time
from typing import Optional

import aiohttp

from shared.config import (
    CLOUD_API_BASE_URL,
    EntityType,
    MessageType,
    get_command_topic,
    get_processed_topic,
    get_sensor_topic,
    get_status_topic,
)
from shared.zmq_mesh import ZmqMeshNode


logging.basicConfig(
    level=logging.INFO,
    format="[%(asctime)s] [UserCLI] %(levelname)s: %(message)s",
)


class UserCLIService:
    """Cloud-connected user client that participates in the mesh."""

    def __init__(self, user_id: str = "user_001") -> None:
        self.user_id = user_id
        self.cloud_url = CLOUD_API_BASE_URL
        self.mesh: Optional[ZmqMeshNode] = None
        self.logger = logging.getLogger(__name__)
        self.running = False

        self.robot_id: Optional[str] = None
        self.command_topic: Optional[str] = None
        self.sensor_topic: Optional[str] = None
        self.processed_topic: Optional[str] = None
        self.status_topic: Optional[str] = None

    async def list_robots(self) -> list[dict]:
        """Get online robots from cloud."""
        async with aiohttp.ClientSession() as session:
            async with session.get(f"{self.cloud_url}/robots", timeout=5) as resp:
                if resp.status != 200:
                    return []
                data = await resp.json()
                return data.get("robots", [])

    async def connect(self, robot_id: str) -> bool:
        """Connect user to a robot and initialize mesh sockets."""
        self.robot_id = robot_id
        self.command_topic = get_command_topic(robot_id)
        self.sensor_topic = get_sensor_topic(robot_id)
        self.processed_topic = get_processed_topic(robot_id)
        self.status_topic = get_status_topic(robot_id)

        payload = {"robot_id": robot_id, "user_id": self.user_id}
        async with aiohttp.ClientSession() as session:
            async with session.post(
                f"{self.cloud_url}/robots/{robot_id}/connect",
                json=payload,
                timeout=5,
            ) as resp:
                if resp.status != 200:
                    self.logger.error("Connect request failed with HTTP %s", resp.status)
                    return False

                data = await resp.json()
                if not data.get("success"):
                    self.logger.error(
                        "Connect rejected: %s",
                        data.get("error_message", "unknown error"),
                    )
                    return False

                user_pub_port = int(data["user_zmq_pub_port"])
                robot_pub_port = int(data["robot_zmq_pub_port"])
                player_pub_port = int(data["player_zmq_pub_port"])
                bind_address = data["zmq_bind_address"]

                self.mesh = ZmqMeshNode(
                    node_name=EntityType.USER,
                    robot_id=robot_id,
                    own_pub_port=user_pub_port,
                    peer_pub_ports=[robot_pub_port, player_pub_port],
                    subscribed_topics=[self.sensor_topic, self.processed_topic, self.status_topic],
                    bind_address=bind_address,
                )
                await self.mesh.start()
                self.logger.info(
                    "Connected to robot %s with mesh ports robot=%s user=%s player=%s",
                    robot_id,
                    robot_pub_port,
                    user_pub_port,
                    player_pub_port,
                )
                return True

    async def send_command(self, command: str, parameters: Optional[dict] = None) -> bool:
        """Publish one command to robot command topic."""
        if self.mesh is None or self.command_topic is None:
            return False

        payload = {
            "command": command,
            "parameters": parameters or {},
            "timestamp": time.time(),
        }
        return await self.mesh.publish(
            topic=self.command_topic,
            message_type=MessageType.COMMAND,
            payload=payload,
        )

    async def _receive_loop(self) -> None:
        """Print data received from subscribed mesh topics."""
        assert self.mesh is not None
        while self.running:
            msg = await self.mesh.receive(timeout_ms=400)
            if msg is None:
                continue
            self.logger.info("recv topic=%s payload=%s", msg.topic, msg.envelope.payload)

    async def _demo_command_loop(self) -> None:
        """Send a small command script for demonstration."""
        commands = [
            ("forward", {"speed": 0.4}),
            ("left", {"angle": 30}),
            ("forward", {"speed": 0.3}),
            ("stop", {}),
        ]
        for cmd, params in commands:
            if not self.running:
                break
            ok = await self.send_command(cmd, params)
            self.logger.info("sent command=%s ok=%s", cmd, ok)
            await asyncio.sleep(1)

    async def run(self, robot_id: Optional[str], duration: int, demo: bool) -> int:
        """Run user CLI session."""
        robots = await self.list_robots()
        if not robots:
            self.logger.error("No online robots available")
            return 1

        selected = robot_id or robots[0]["robot_id"]
        if not await self.connect(selected):
            return 1

        self.running = True
        recv_task = asyncio.create_task(self._receive_loop())
        demo_task = asyncio.create_task(self._demo_command_loop()) if demo else None

        try:
            await asyncio.sleep(duration)
        finally:
            self.running = False
            recv_task.cancel()
            if demo_task is not None:
                demo_task.cancel()
            if self.mesh is not None:
                await self.mesh.stop()

        return 0


async def main() -> int:
    """CLI entrypoint."""
    parser = argparse.ArgumentParser(description="CURIE User CLI (Phase 4)")
    parser.add_argument("--user-id", default="user_001")
    parser.add_argument("--robot-id", default=None)
    parser.add_argument("--duration", type=int, default=8)
    parser.add_argument("--demo", action="store_true")
    args = parser.parse_args()

    service = UserCLIService(user_id=args.user_id)
    return await service.run(robot_id=args.robot_id, duration=args.duration, demo=args.demo)


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
