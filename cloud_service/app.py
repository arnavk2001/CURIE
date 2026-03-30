"""
Cloud Service - FastAPI application for CURIE Triangle Mesh System.
Handles robot registration, heartbeat management, and player spawning.
"""

import asyncio
import logging
from contextlib import asynccontextmanager

import fastapi
from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.responses import JSONResponse

from shared.config import (
    HEARTBEAT_INTERVAL,
    OFFLINE_TIMEOUT,
    CLOUD_HOST,
    CLOUD_PORT,
    ZMQ_BASE_PORT,
    ZMQ_BIND_ADDRESS,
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


# ============================================================================
# LIFECYCLE MANAGEMENT
# ============================================================================

async def cleanup_stale_robots():
    """Background task to mark robots as offline if they haven't heartbeated."""
    import time
    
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
    
    import time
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
    import time
    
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
