"""
Player process manager.
Handles spawning and lifecycle management of player processes.
"""

import subprocess
import os
import signal
import time
import logging
from typing import Optional, Dict


logger = logging.getLogger(__name__)


class PlayerManager:
    """Manages player subprocess instances."""
    
    # Track all spawned players: robot_id -> (PID, process_object)
    _players: Dict[str, tuple[int, subprocess.Popen]] = {}
    
    @staticmethod
    def spawn_player(
        robot_id: str,
        player_port: int,
        zmq_bind_address: str = "127.0.0.1",
        zmq_base_port: int = 5555
    ) -> tuple[int, subprocess.Popen]:
        """
        Spawn a player process for a given robot.
        
        Args:
            robot_id: Unique robot identifier
            player_port: Port for player's PUB server
            zmq_bind_address: Address to bind ZMQ servers to
            zmq_base_port: Base port for ZMQ servers
            
        Returns:
            (pid, process_object) tuple
            
        Raises:
            RuntimeError: If player spawn fails
        """
        from shared.config import ZMQ_ROBOT_PUB_PORT_OFFSET, ZMQ_USER_PUB_PORT_OFFSET
        
        # Calculate other component ports
        robot_pub_port = zmq_base_port + ZMQ_ROBOT_PUB_PORT_OFFSET
        user_pub_port = zmq_base_port + ZMQ_USER_PUB_PORT_OFFSET
        
        # Prepare environment variables
        env = os.environ.copy()
        env["ROBOT_ID"] = robot_id
        env["PLAYER_PUB_PORT"] = str(player_port)
        env["ROBOT_PUB_PORT"] = str(robot_pub_port)
        env["USER_PUB_PORT"] = str(user_pub_port)
        env["ZMQ_BIND_ADDRESS"] = zmq_bind_address
        
        try:
            # Spawn player as subprocess
            # The player_service.py handles the pub/sub setup
            process = subprocess.Popen(
                ["python", "-m", "cloud_service.player_service"],
                env=env,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                start_new_session=True,  # Create new process group
            )
            
            pid = process.pid
            logger.info(f"Spawned player for {robot_id}: PID={pid}, port={player_port}")
            
            # Track the player
            PlayerManager._players[robot_id] = (pid, process)
            
            return pid, process
            
        except Exception as e:
            logger.error(f"Failed to spawn player for {robot_id}: {e}")
            raise RuntimeError(f"Failed to spawn player process: {e}")
    
    @staticmethod
    def kill_player(robot_id: str) -> bool:
        """
        Kill a player process.
        
        Args:
            robot_id: Unique robot identifier
            
        Returns:
            True if killed, False if not found
        """
        if robot_id not in PlayerManager._players:
            return False
        
        pid, process = PlayerManager._players[robot_id]
        
        try:
            # Send SIGTERM to process group
            os.killpg(os.getpgid(pid), signal.SIGTERM)
            
            # Wait for graceful shutdown
            try:
                process.wait(timeout=5)
                logger.info(f"Terminated player for {robot_id} (PID={pid})")
            except subprocess.TimeoutExpired:
                # Force kill if didn't respond to SIGTERM
                os.killpg(os.getpgid(pid), signal.SIGKILL)
                process.wait()
                logger.warning(f"Force killed player for {robot_id} (PID={pid})")
            
            # Remove tracking
            del PlayerManager._players[robot_id]
            return True
            
        except Exception as e:
            logger.error(f"Error killing player for {robot_id}: {e}")
            # Try to remove tracking anyway
            if robot_id in PlayerManager._players:
                del PlayerManager._players[robot_id]
            return False
    
    @staticmethod
    def is_player_alive(robot_id: str) -> bool:
        """Check if player process is still running."""
        if robot_id not in PlayerManager._players:
            return False
        
        pid, process = PlayerManager._players[robot_id]
        return process.poll() is None
    
    @staticmethod
    def cleanup_all() -> None:
        """Terminate all player processes."""
        robot_ids = list(PlayerManager._players.keys())
        for robot_id in robot_ids:
            PlayerManager.kill_player(robot_id)
        logger.info("Cleaned up all player processes")
