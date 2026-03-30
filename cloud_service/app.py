"""
Cloud Service - FastAPI application for CURIE Triangle Mesh System.
Handles robot registration, heartbeat management, and player spawning.
"""

import asyncio
import logging
from contextlib import asynccontextmanager
import time

import fastapi
from fastapi import FastAPI, HTTPException, BackgroundTasks, WebSocket, WebSocketDisconnect
from fastapi.responses import JSONResponse

from shared.config import (
    HEARTBEAT_INTERVAL,
    OFFLINE_TIMEOUT,
    CLOUD_HOST,
    CLOUD_PORT,
    ZMQ_BASE_PORT,
    ZMQ_BIND_ADDRESS,
    WEBSOCKET_HEARTBEAT_INTERVAL,
)
from shared.schemas import (
    RegisterRobotRequest,
    RegisterRobotResponse,
    HeartbeatRequest,
    HeartbeatResponse,
    ListRobotsResponse,
    RobotStatus,
    ConnectRobotRequest,
    ConnectRobotResponse,
)
from cloud_service.models import CloudState, RobotLifecycleStatus
from cloud_service.player_manager import PlayerManager


# ============================================================================
# LOGGING CONFIGURATION
# ============================================================================
logging.basicConfig(
    level=logging.INFO,
    format='[%(asctime)s] [%(name)s] %(levelname)s: %(message)s'
)
logger = logging.getLogger(__name__)


# ============================================================================
# GLOBAL STATE
# ============================================================================
cloud_state = CloudState()
_cleanup_task = None


class RobotEventHub:
    """Tracks websocket clients and broadcasts robot lifecycle events."""

    def __init__(self) -> None:
        self._all_connections: set[WebSocket] = set()
        self._robot_connections: dict[str, set[WebSocket]] = {}
        self._lock = asyncio.Lock()

    async def connect(self, websocket: WebSocket, robot_id: str | None = None) -> None:
        """Accept websocket and register for all-robots or one-robot stream."""
        await websocket.accept()
        async with self._lock:
            self._all_connections.add(websocket)
            if robot_id is not None:
                if robot_id not in self._robot_connections:
                    self._robot_connections[robot_id] = set()
                self._robot_connections[robot_id].add(websocket)

    async def disconnect(self, websocket: WebSocket, robot_id: str | None = None) -> None:
        """Remove websocket from tracked sets."""
        async with self._lock:
            self._all_connections.discard(websocket)
            if robot_id is not None and robot_id in self._robot_connections:
                self._robot_connections[robot_id].discard(websocket)
                if not self._robot_connections[robot_id]:
                    del self._robot_connections[robot_id]

    async def broadcast_robot_event(self, robot_id: str, event: dict) -> None:
        """Broadcast event to all-clients and robot-specific clients."""
        async with self._lock:
            targets = set(self._all_connections)
            targets.update(self._robot_connections.get(robot_id, set()))

        stale: list[WebSocket] = []
        for ws in targets:
            try:
                await ws.send_json(event)
            except Exception:
                stale.append(ws)

        if stale:
            async with self._lock:
                for ws in stale:
                    self._all_connections.discard(ws)
                for rid in list(self._robot_connections.keys()):
                    for ws in stale:
                        self._robot_connections[rid].discard(ws)
                    if not self._robot_connections[rid]:
                        del self._robot_connections[rid]


event_hub = RobotEventHub()


def _session_payload(session) -> dict:
    """Build a stable robot status payload for websocket events."""
    return {
        "robot_id": session.robot_id,
        "session_id": session.session_id,
        "status": session.status.value,
        "last_heartbeat": session.last_heartbeat,
        "connected": session.is_online(),
        "player_pid": session.player_pid,
        "player_port": session.player_port,
    }


async def _publish_robot_event(robot_id: str, event_type: str, session=None, extra: dict | None = None) -> None:
    """Publish robot lifecycle event to websocket subscribers."""
    event = {
        "event": event_type,
        "robot_id": robot_id,
        "timestamp": time.time(),
    }
    if session is not None:
        event["robot"] = _session_payload(session)
    if extra:
        event.update(extra)
    await event_hub.broadcast_robot_event(robot_id, event)


# ============================================================================
# LIFECYCLE MANAGEMENT
# ============================================================================

async def cleanup_stale_robots():
    """Background task to mark robots as offline if they haven't heartbeated."""
    while True:
        try:
            await asyncio.sleep(OFFLINE_TIMEOUT)
            current_time = time.time()
            
            for robot_id, session in list(cloud_state.active_sessions.items()):
                if session.is_stale(current_time) and session.is_online():
                    session.mark_offline()
                    logger.warning(
                        f"Robot {robot_id} marked offline (no heartbeat for "
                        f"{OFFLINE_TIMEOUT}s)"
                    )
                    await _publish_robot_event(
                        robot_id,
                        "robot_offline",
                        session=session,
                        extra={"reason": "heartbeat_timeout"},
                    )
        except Exception as e:
            logger.error(f"Error in cleanup task: {e}")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """FastAPI lifespan context manager."""
    global _cleanup_task
    
    # Startup
    logger.info(f"Cloud Service starting on {CLOUD_HOST}:{CLOUD_PORT}")
    _cleanup_task = asyncio.create_task(cleanup_stale_robots())
    
    yield
    
    # Shutdown
    logger.info("Cloud Service shutting down")
    if _cleanup_task:
        _cleanup_task.cancel()
    PlayerManager.cleanup_all()


# ============================================================================
# FASTAPI APP INITIALIZATION
# ============================================================================
app = FastAPI(
    title="CURIE Cloud Service",
    description="Cloud orchestrator for triangle mesh topology",
    version="3.0.0",
    lifespan=lifespan,
)


# ============================================================================
# REST API ENDPOINTS
# ============================================================================

@app.post("/robots/register", response_model=RegisterRobotResponse)
async def register_robot(
    request: RegisterRobotRequest,
    background_tasks: BackgroundTasks
) -> RegisterRobotResponse:
    """
    Register a robot with the cloud service.
    
    Rules:
    - Accept new registrations
    - Reject duplicate healthy robots
    - Replace stale/offline robots
    """
    try:
        session = cloud_state.register_robot(
            robot_id=request.robot_id,
            heartbeat_interval=request.heartbeat_interval,
            offline_timeout=OFFLINE_TIMEOUT,
        )
        
        # Spawn player process in background
        try:
            player_port = cloud_state.allocate_player_port()
            pid, process = PlayerManager.spawn_player(
                robot_id=request.robot_id,
                player_port=player_port,
                zmq_bind_address=ZMQ_BIND_ADDRESS,
                zmq_base_port=ZMQ_BASE_PORT,
            )
            cloud_state.set_player_info(
                robot_id=request.robot_id,
                player_pid=pid,
                player_port=player_port,
            )
            logger.info(f"Robot {request.robot_id} registered with player spawned")
        except Exception as e:
            logger.warning(f"Player spawn failed for {request.robot_id}: {e}")
            # Registration still succeeds, but without player

        await _publish_robot_event(
            request.robot_id,
            "robot_registered",
            session=session,
        )
        
        return RegisterRobotResponse(
            success=True,
            message=f"Robot {request.robot_id} registered successfully",
            session_id=session.session_id,
        )
    
    except ValueError as e:
        logger.warning(f"Registration rejected: {e}")
        return RegisterRobotResponse(
            success=False,
            message=str(e),
            error_code="DUPLICATE_HEALTHY_ROBOT",
        )
    except Exception as e:
        logger.error(f"Registration error: {e}", exc_info=True)
        return RegisterRobotResponse(
            success=False,
            message=str(e),
            error_code="INTERNAL_ERROR",
        )


@app.post("/robots/{robot_id}/heartbeat", response_model=HeartbeatResponse)
async def heartbeat(robot_id: str, request: HeartbeatRequest) -> HeartbeatResponse:
    """
    Receive heartbeat from a robot.
    Updates the robot's last heartbeat timestamp and marks it as online.
    """
    session = cloud_state.update_robot_heartbeat(robot_id)
    
    if not session:
        logger.warning(f"Heartbeat from unregistered robot: {robot_id}")
        raise HTTPException(status_code=404, detail=f"Robot {robot_id} not registered")
    
    await _publish_robot_event(robot_id, "robot_heartbeat", session=session)
    return HeartbeatResponse(
        ack=True,
        remote_timestamp=time.time(),
    )


@app.get("/robots", response_model=ListRobotsResponse)
async def list_robots() -> ListRobotsResponse:
    """List all online robots."""
    online_robots = cloud_state.list_online_robots()
    
    robots = [
        RobotStatus(
            robot_id=robot_id,
            status=session.status.value,
            last_heartbeat=session.last_heartbeat,
            connected=session.is_online(),
        )
        for robot_id, session in online_robots.items()
    ]
    
    return ListRobotsResponse(
        robots=robots,
        count=len(robots),
    )


@app.get("/robots/{robot_id}", response_model=RobotStatus)
async def get_robot_status(robot_id: str) -> RobotStatus:
    """Get status of a specific robot."""
    session = cloud_state.get_robot_status(robot_id)
    
    if not session:
        raise HTTPException(status_code=404, detail=f"Robot {robot_id} not found")
    
    return RobotStatus(
        robot_id=robot_id,
        status=session.status.value,
        last_heartbeat=session.last_heartbeat,
        connected=session.is_online(),
    )


@app.post("/robots/{robot_id}/connect", response_model=ConnectRobotResponse)
async def connect_robot(
    robot_id: str,
    request: ConnectRobotRequest,
) -> ConnectRobotResponse:
    """
    User connects to a robot.
    Returns ZMQ configuration for triangle mesh topology.
    """
    session = cloud_state.get_robot_status(robot_id)
    
    if not session:
        return ConnectRobotResponse(
            success=False,
            error_code="ROBOT_NOT_FOUND",
            error_message=f"Robot {robot_id} not registered",
        )
    
    # Check if robot is online
    if not session.is_online() or session.is_stale(time.time()):
        session.mark_offline()
        return ConnectRobotResponse(
            success=False,
            error_code="ROBOT_OFFLINE",
            error_message=f"Robot {robot_id} is offline",
        )
    
    # Return mesh configuration
    await _publish_robot_event(
        robot_id,
        "robot_connected",
        session=session,
        extra={"user_id": request.user_id},
    )
    return ConnectRobotResponse(
        success=True,
        session_id=session.session_id,
        robot_zmq_pub_port=ZMQ_BASE_PORT,
        user_zmq_pub_port=ZMQ_BASE_PORT + 100,
        player_zmq_pub_port=session.player_port or ZMQ_BASE_PORT + 200,
        zmq_bind_address=ZMQ_BIND_ADDRESS,
    )


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {
        "status": "healthy",
        "robots": len(cloud_state.list_online_robots()),
    }


# ============================================================================
# WEBSOCKET ENDPOINTS (PHASE 5)
# ============================================================================

@app.websocket("/ws/robots")
async def ws_all_robots(websocket: WebSocket):
    """Subscribe to lifecycle events for all robots."""
    await event_hub.connect(websocket)
    try:
        await websocket.send_json(
            {
                "event": "snapshot",
                "timestamp": time.time(),
                "robots": [
                    _session_payload(session)
                    for session in cloud_state.list_online_robots().values()
                ],
            }
        )

        while True:
            await asyncio.sleep(WEBSOCKET_HEARTBEAT_INTERVAL)
            await websocket.send_json(
                {
                    "event": "keepalive",
                    "timestamp": time.time(),
                }
            )
    except (WebSocketDisconnect, RuntimeError):
        pass
    finally:
        await event_hub.disconnect(websocket)


@app.websocket("/ws/robots/{robot_id}")
async def ws_robot_stream(websocket: WebSocket, robot_id: str):
    """Subscribe to lifecycle events for a specific robot."""
    await event_hub.connect(websocket, robot_id=robot_id)
    try:
        session = cloud_state.get_robot_status(robot_id)
        await websocket.send_json(
            {
                "event": "snapshot",
                "robot_id": robot_id,
                "timestamp": time.time(),
                "exists": session is not None,
                "robot": _session_payload(session) if session is not None else None,
            }
        )

        while True:
            await asyncio.sleep(WEBSOCKET_HEARTBEAT_INTERVAL)
            await websocket.send_json(
                {
                    "event": "keepalive",
                    "robot_id": robot_id,
                    "timestamp": time.time(),
                }
            )
    except (WebSocketDisconnect, RuntimeError):
        pass
    finally:
        await event_hub.disconnect(websocket, robot_id=robot_id)


# ============================================================================
# ERROR HANDLERS
# ============================================================================

@app.exception_handler(Exception)
async def general_exception_handler(request, exc):
    """Handle general exceptions."""
    logger.error(f"Unhandled exception: {exc}", exc_info=True)
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error"},
    )


if __name__ == "__main__":
    import uvicorn
    
    uvicorn.run(
        app,
        host=CLOUD_HOST,
        port=CLOUD_PORT,
        log_level="info",
    )
