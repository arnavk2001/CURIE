"""Phase 6 tests: reliability and cleanup behavior."""

from __future__ import annotations

import asyncio
import socket

import zmq

from robot.robot_service import RobotService
from shared.config import (
    EntityType,
    ZMQ_RECONNECT_INTERVAL_MS,
    ZMQ_RECONNECT_INTERVAL_MAX_MS,
)
from shared.zmq_mesh import ZmqMeshNode


def _free_port() -> int:
    """Allocate an available local port for tests."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def test_exponential_backoff_delay_growth_and_cap():
    """Backoff delay should double each attempt and cap at max."""
    assert RobotService.calculate_backoff_delay(0, 1.0, 8.0) == 0.0
    assert RobotService.calculate_backoff_delay(1, 1.0, 8.0) == 1.0
    assert RobotService.calculate_backoff_delay(2, 1.0, 8.0) == 2.0
    assert RobotService.calculate_backoff_delay(3, 1.0, 8.0) == 4.0
    assert RobotService.calculate_backoff_delay(4, 1.0, 8.0) == 8.0
    assert RobotService.calculate_backoff_delay(5, 1.0, 8.0) == 8.0


def test_zmq_sub_socket_reconnect_settings_are_applied():
    """Mesh node should apply explicit reconnect interval settings."""

    async def _run() -> None:
        own_port = _free_port()
        peer_port = _free_port()

        node = ZmqMeshNode(
            node_name=EntityType.USER,
            robot_id="robot_reliability",
            own_pub_port=own_port,
            peer_pub_ports=[peer_port],
            subscribed_topics=["robot/robot_reliability/status"],
        )

        await node.start()
        try:
            assert node._sub is not None
            reconnect_ivl = int(node._sub.getsockopt(zmq.RECONNECT_IVL))
            reconnect_ivl_max = int(node._sub.getsockopt(zmq.RECONNECT_IVL_MAX))

            assert reconnect_ivl == ZMQ_RECONNECT_INTERVAL_MS
            assert reconnect_ivl_max == ZMQ_RECONNECT_INTERVAL_MAX_MS
        finally:
            await node.stop()

    asyncio.run(_run())
