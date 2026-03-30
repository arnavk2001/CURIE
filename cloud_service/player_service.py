"""Player service for Phase 4 triangle mesh communication."""

import asyncio
import os
import time
import logging

from shared.config import (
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
    format="[%(asctime)s] [Player] %(levelname)s: %(message)s",
)


class PlayerService:
    """Player entity in the triangle mesh topology."""
    
    def __init__(self):
        """Initialize player service."""
        self.robot_id = os.getenv("ROBOT_ID", "unknown")
        self.player_pub_port = int(os.getenv("PLAYER_PUB_PORT", "5755"))
        self.robot_pub_port = int(os.getenv("ROBOT_PUB_PORT", "5555"))
        self.user_pub_port = int(os.getenv("USER_PUB_PORT", "5655"))
        self.zmq_bind_address = os.getenv("ZMQ_BIND_ADDRESS", "127.0.0.1")
        
        self.logger = logging.getLogger(__name__)

        self.running = False
        self.mesh: ZmqMeshNode | None = None

        self.sensor_topic = get_sensor_topic(self.robot_id)
        self.command_topic = get_command_topic(self.robot_id)
        self.processed_topic = get_processed_topic(self.robot_id)
        self.status_topic = get_status_topic(self.robot_id)

    async def _publish_status(self, status_type: str, message: str) -> None:
        """Publish a status update from player."""
        if self.mesh is None:
            return
        await self.mesh.publish(
            topic=self.status_topic,
            message_type=MessageType.STATUS,
            payload={
                "source": EntityType.PLAYER,
                "status_type": status_type,
                "message": message,
                "robot_id": self.robot_id,
                "timestamp": time.time(),
            },
        )

    async def _receive_loop(self) -> None:
        """Receive mesh messages and republish processed data."""
        assert self.mesh is not None
        while self.running:
            msg = await self.mesh.receive(timeout_ms=400)
            if msg is None:
                continue

            if msg.topic == self.sensor_topic:
                payload = msg.envelope.payload
                state = float(payload.get("state", 0.0))
                status = "normal"
                if state >= 75:
                    status = "high"
                elif state <= 25:
                    status = "low"

                await self.mesh.publish(
                    topic=self.processed_topic,
                    message_type=MessageType.PROCESSED,
                    payload={
                        "state": state,
                        "status": status,
                        "speed": payload.get("speed", 0.0),
                        "heading": payload.get("heading", 0.0),
                        "timestamp": time.time(),
                    },
                )
                self.logger.info("Processed sensor state=%.2f -> %s", state, status)

            elif msg.topic == self.command_topic:
                self.logger.info("Observed command from user: %s", msg.envelope.payload)

    async def _status_loop(self) -> None:
        """Periodic player liveness status publish."""
        while self.running:
            await self._publish_status("online", "player alive")
            await asyncio.sleep(2)
    
    async def start(self) -> None:
        """Start the player service."""
        self.logger.info(
            f"Player service started for robot {self.robot_id} with "
            f"PUB port {self.player_pub_port}"
        )

        self.mesh = ZmqMeshNode(
            node_name=EntityType.PLAYER,
            robot_id=self.robot_id,
            own_pub_port=self.player_pub_port,
            peer_pub_ports=[self.robot_pub_port, self.user_pub_port],
            subscribed_topics=[self.sensor_topic, self.command_topic, self.status_topic],
            bind_address=self.zmq_bind_address,
            session_id=os.getenv("SESSION_ID"),
        )
        await self.mesh.start()

        self.running = True

        await self._publish_status("online", "player started")
        recv_task = asyncio.create_task(self._receive_loop())
        status_task = asyncio.create_task(self._status_loop())

        try:
            await asyncio.gather(recv_task, status_task)
        finally:
            recv_task.cancel()
            status_task.cancel()
    
    async def stop(self) -> None:
        """Stop the player service."""
        self.logger.info("Player service stopping")
        await self._publish_status("offline", "player stopping")
        self.running = False
        if self.mesh is not None:
            await self.mesh.stop()


async def main():
    """Main entrypoint for player service."""
    service = PlayerService()
    
    try:
        await service.start()
    except KeyboardInterrupt:
        await service.stop()
    except Exception as e:
        service.logger.error(f"Fatal error: {e}", exc_info=True)


if __name__ == "__main__":
    asyncio.run(main())
