"""
Shared ZeroMQ mesh transport for CURIE triangle topology.

Each entity owns one PUB socket and one SUB socket that connects to peer PUB sockets.
Messages are sent as: "<topic> <json-envelope>".
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple

import zmq
import zmq.asyncio

from shared.config import MessageType
from shared.config import ZMQ_RECONNECT_INTERVAL_MS, ZMQ_RECONNECT_INTERVAL_MAX_MS
from shared.schemas import MessageEnvelope, MessageValidator


@dataclass
class MeshMessage:
    """Parsed message received from the mesh."""

    topic: str
    envelope: MessageEnvelope


class ZmqMeshNode:
    """A single triangle-mesh node with one PUB and one SUB socket."""

    def __init__(
        self,
        node_name: str,
        robot_id: str,
        own_pub_port: int,
        peer_pub_ports: List[int],
        subscribed_topics: List[str],
        bind_address: str = "127.0.0.1",
        session_id: Optional[str] = None,
    ) -> None:
        self.node_name = node_name
        self.robot_id = robot_id
        self.own_pub_port = own_pub_port
        self.peer_pub_ports = peer_pub_ports
        self.subscribed_topics = subscribed_topics
        self.bind_address = bind_address
        self.session_id = session_id

        self._ctx = zmq.asyncio.Context.instance()
        self._pub: Optional[zmq.asyncio.Socket] = None
        self._sub: Optional[zmq.asyncio.Socket] = None
        self._poller = zmq.asyncio.Poller()
        self._started = False

        self.logger = logging.getLogger(f"mesh.{node_name}.{robot_id}")

    async def start(self) -> None:
        """Start mesh sockets and subscriptions."""
        if self._started:
            return

        pub = self._ctx.socket(zmq.PUB)
        pub.setsockopt(zmq.LINGER, 0)
        pub.bind(f"tcp://{self.bind_address}:{self.own_pub_port}")

        sub = self._ctx.socket(zmq.SUB)
        sub.setsockopt(zmq.LINGER, 0)
        sub.setsockopt(zmq.RECONNECT_IVL, ZMQ_RECONNECT_INTERVAL_MS)
        sub.setsockopt(zmq.RECONNECT_IVL_MAX, ZMQ_RECONNECT_INTERVAL_MAX_MS)
        sub.setsockopt(zmq.TCP_KEEPALIVE, 1)
        for port in self.peer_pub_ports:
            sub.connect(f"tcp://{self.bind_address}:{port}")
        for topic in self.subscribed_topics:
            sub.setsockopt_string(zmq.SUBSCRIBE, topic)

        self._pub = pub
        self._sub = sub
        self._poller.register(self._sub, zmq.POLLIN)
        self._started = True

    async def stop(self) -> None:
        """Stop mesh sockets."""
        if self._sub is not None:
            try:
                self._poller.unregister(self._sub)
            except Exception:
                pass
            self._sub.close(0)
            self._sub = None

        if self._pub is not None:
            self._pub.close(0)
            self._pub = None

        self._started = False

    async def publish(self, topic: str, message_type: str, payload: Dict[str, Any]) -> bool:
        """Validate and publish one envelope on a topic."""
        if not self._started or self._pub is None:
            return False

        if not self._validate_payload(message_type, payload):
            return False

        envelope = MessageEnvelope(
            source=self.node_name,
            robot_id=self.robot_id,
            message_type=message_type,
            payload=payload,
            session_id=self.session_id,
        )
        wire = f"{topic} {envelope.to_json()}"
        await self._pub.send_string(wire)
        return True

    async def receive(self, timeout_ms: int = 100) -> Optional[MeshMessage]:
        """Receive and validate one message from subscribed topics."""
        if not self._started or self._sub is None:
            return None

        events = dict(await self._poller.poll(timeout_ms))
        if self._sub not in events:
            return None

        try:
            raw = await self._sub.recv_string()
            topic, json_payload = raw.split(" ", 1)
        except Exception:
            return None

        envelope = MessageValidator.parse_message_safe(json_payload)
        if envelope is None:
            return None

        return MeshMessage(topic=topic, envelope=envelope)

    @staticmethod
    def _validate_payload(message_type: str, payload: Dict[str, Any]) -> bool:
        """Validate payload against the contract for its message type."""
        if message_type == MessageType.SENSOR:
            return MessageValidator.validate_sensor_data(payload)
        if message_type == MessageType.COMMAND:
            return MessageValidator.validate_command_data(payload)
        if message_type == MessageType.PROCESSED:
            return MessageValidator.validate_processed_data(payload)
        if message_type == MessageType.STATUS:
            return MessageValidator.validate_status_data(payload)
        return False
