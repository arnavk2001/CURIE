"""Phase 4 tests: ZeroMQ triangle mesh data-path behavior."""

from __future__ import annotations

import asyncio
import socket
import time

from shared.config import EntityType, MessageType, get_command_topic, get_processed_topic, get_sensor_topic
from shared.zmq_mesh import ZmqMeshNode


def _free_port() -> int:
    """Allocate an available local port for tests."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


async def _wait_for_topic(node: ZmqMeshNode, topic: str, timeout_s: float = 3.0):
    """Wait for one message on a topic."""
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        msg = await node.receive(timeout_ms=150)
        if msg is not None and msg.topic == topic:
            return msg
        await asyncio.sleep(0.02)
    return None


def test_triangle_message_flow_end_to_end():
    """Robot->Player->User and User->Robot command paths are operational."""

    async def _run():
        robot_port = _free_port()
        user_port = _free_port()
        player_port = _free_port()
        robot_id = "robot_phase4"

        sensor_topic = get_sensor_topic(robot_id)
        command_topic = get_command_topic(robot_id)
        processed_topic = get_processed_topic(robot_id)

        robot = ZmqMeshNode(
            node_name=EntityType.ROBOT,
            robot_id=robot_id,
            own_pub_port=robot_port,
            peer_pub_ports=[user_port, player_port],
            subscribed_topics=[command_topic],
        )
        user = ZmqMeshNode(
            node_name=EntityType.USER,
            robot_id=robot_id,
            own_pub_port=user_port,
            peer_pub_ports=[robot_port, player_port],
            subscribed_topics=[sensor_topic, processed_topic],
        )
        player = ZmqMeshNode(
            node_name=EntityType.PLAYER,
            robot_id=robot_id,
            own_pub_port=player_port,
            peer_pub_ports=[robot_port, user_port],
            subscribed_topics=[sensor_topic, command_topic],
        )

        await robot.start()
        await user.start()
        await player.start()
        await asyncio.sleep(0.25)

        try:
            ok_sensor = await robot.publish(
                topic=sensor_topic,
                message_type=MessageType.SENSOR,
                payload={"state": 25.5, "speed": 0.2, "heading": 10.0, "timestamp": time.time()},
            )
            assert ok_sensor is True

            player_sensor_msg = await _wait_for_topic(player, sensor_topic)
            assert player_sensor_msg is not None
            assert abs(float(player_sensor_msg.envelope.payload["state"]) - 25.5) < 1e-6

            ok_processed = await player.publish(
                topic=processed_topic,
                message_type=MessageType.PROCESSED,
                payload={
                    "state": 25.5,
                    "status": "normal",
                    "speed": 0.2,
                    "heading": 10.0,
                    "timestamp": time.time(),
                },
            )
            assert ok_processed is True

            user_processed_msg = await _wait_for_topic(user, processed_topic)
            assert user_processed_msg is not None
            assert user_processed_msg.envelope.payload["status"] == "normal"

            ok_command = await user.publish(
                topic=command_topic,
                message_type=MessageType.COMMAND,
                payload={"command": "stop", "parameters": {}, "timestamp": time.time()},
            )
            assert ok_command is True

            robot_command_msg = await _wait_for_topic(robot, command_topic)
            assert robot_command_msg is not None
            assert robot_command_msg.envelope.payload["command"] == "stop"
        finally:
            await robot.stop()
            await user.stop()
            await player.stop()

    asyncio.run(_run())


def test_invalid_command_payload_is_rejected():
    """Schema-invalid command should not be published."""

    async def _run():
        user_port = _free_port()
        robot_id = "robot_phase4_invalid"
        command_topic = get_command_topic(robot_id)

        user = ZmqMeshNode(
            node_name=EntityType.USER,
            robot_id=robot_id,
            own_pub_port=user_port,
            peer_pub_ports=[],
            subscribed_topics=[],
        )
        await user.start()
        await asyncio.sleep(0.1)
        try:
            ok = await user.publish(
                topic=command_topic,
                message_type=MessageType.COMMAND,
                payload={"command": "fly", "parameters": {}, "timestamp": time.time()},
            )
            assert ok is False
        finally:
            await user.stop()

    asyncio.run(_run())
