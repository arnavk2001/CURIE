"""Phase 5 user websocket client for real-time robot stream monitoring."""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import time

import websockets

from shared.config import CLOUD_WS_BASE_URL


logging.basicConfig(
    level=logging.INFO,
    format="[%(asctime)s] [UserWS] %(levelname)s: %(message)s",
)


class UserWebSocketClient:
    """Simple websocket subscriber for cloud robot lifecycle events."""

    def __init__(self, robot_id: str | None = None) -> None:
        self.robot_id = robot_id
        self.logger = logging.getLogger(__name__)

    @property
    def url(self) -> str:
        """Build websocket URL for all robots or one robot stream."""
        if self.robot_id:
            return f"{CLOUD_WS_BASE_URL}/ws/robots/{self.robot_id}"
        return f"{CLOUD_WS_BASE_URL}/ws/robots"

    async def run(self, duration_s: int = 10) -> int:
        """Connect and print events until timeout."""
        deadline = time.time() + max(1, duration_s)

        try:
            async with websockets.connect(self.url, open_timeout=5) as ws:
                self.logger.info("Connected to %s", self.url)
                while time.time() < deadline:
                    timeout = max(0.1, deadline - time.time())
                    try:
                        msg = await asyncio.wait_for(ws.recv(), timeout=timeout)
                    except asyncio.TimeoutError:
                        break

                    try:
                        data = json.loads(msg)
                    except json.JSONDecodeError:
                        self.logger.warning("Non-JSON message: %s", msg)
                        continue

                    self.logger.info("event=%s payload=%s", data.get("event"), data)
        except Exception as exc:
            self.logger.error("Websocket client error: %s", exc)
            return 1

        return 0


async def main() -> int:
    """CLI entrypoint for websocket stream listener."""
    parser = argparse.ArgumentParser(description="CURIE User WebSocket Client (Phase 5)")
    parser.add_argument("--robot-id", default=None, help="Optional robot ID for robot-specific stream")
    parser.add_argument("--duration", type=int, default=10, help="Listen duration in seconds")
    args = parser.parse_args()

    client = UserWebSocketClient(robot_id=args.robot_id)
    return await client.run(duration_s=args.duration)


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
