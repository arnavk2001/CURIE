"""
Robot SDK - JetBot-style simulator for CURIE.
Provides a simple deterministic robot state model for testing without hardware.
"""

from typing import Dict, Optional
import time


class Robot:
    """
    JetBot-style robot simulator.
    
    Maintains state: speed (0.0-1.0), heading (0-360°), state sensor (0-100).
    Commands are deterministic and reproducible for testing.
    """

    def __init__(self):
        """Initialize robot with default state."""
        # State variables
        self._speed: float = 0.0  # 0.0 (stopped) to 1.0 (full speed)
        self._heading: float = 0.0  # 0-360 degrees, 0=North
        self._state_value: float = 50.0  # Simulated sensor value 0-100
        self._is_running: bool = True
        self._command_history: list = []
        self._last_command_time: float = time.time()

    # ========================================================================
    # Command Methods (the API exposed to robot service)
    # ========================================================================

    def forward(self, speed: float = 0.5) -> None:
        """
        Move robot forward at given speed.
        
        Args:
            speed: Speed value 0.0 to 1.0
            
        Raises:
            ValueError: If speed is out of range
        """
        self._validate_speed(speed)
        self._speed = min(1.0, max(0.0, speed))
        self._log_command("forward", {"speed": speed})

    def backward(self, speed: float = 0.5) -> None:
        """
        Move robot backward at given speed.
        
        Args:
            speed: Speed value 0.0 to 1.0
            
        Raises:
            ValueError: If speed is out of range
        """
        self._validate_speed(speed)
        # Backward is negative speed
        self._speed = -min(1.0, max(0.0, speed))
        self._log_command("backward", {"speed": speed})

    def left(self, angle: float = 45.0) -> None:
        """
        Rotate robot left (counterclockwise) by given angle.
        
        Args:
            angle: Rotation angle in degrees
            
        Raises:
            ValueError: If angle is negative
        """
        if angle < 0:
            raise ValueError(f"Angle must be non-negative, got {angle}")
        # Normalize heading to 0-360 range
        self._heading = (self._heading - angle) % 360.0
        self._log_command("left", {"angle": angle})

    def right(self, angle: float = 45.0) -> None:
        """
        Rotate robot right (clockwise) by given angle.
        
        Args:
            angle: Rotation angle in degrees
            
        Raises:
            ValueError: If angle is negative
        """
        if angle < 0:
            raise ValueError(f"Angle must be non-negative, got {angle}")
        # Normalize heading to 0-360 range
        self._heading = (self._heading + angle) % 360.0
        self._log_command("right", {"angle": angle})

    def stop(self) -> None:
        """Stop all motion (set speed to 0)."""
        self._speed = 0.0
        self._log_command("stop", {})

    def read_state(self) -> Dict[str, float]:
        """
        Read current robot state.
        
        Returns:
            Dictionary with state, speed, heading
        """
        # Simulate state value changing based on speed/heading
        # This makes the sensor reading dynamic and interesting for testing
        self._update_sensor_state()
        return {
            "state": self._state_value,
            "speed": self._speed,
            "heading": self._heading,
        }

    # ========================================================================
    # Internal Methods
    # ========================================================================

    def _validate_speed(self, speed: float) -> None:
        """Validate speed parameter."""
        if not isinstance(speed, (int, float)):
            raise ValueError(f"Speed must be numeric, got {type(speed)}")
        if speed < 0.0 or speed > 1.0:
            raise ValueError(f"Speed must be 0.0-1.0, got {speed}")

    def _update_sensor_state(self) -> None:
        """
        Update sensor state value based on current speed/heading.
        This simulates a sensor that responds to robot motion.
        """
        current_time = time.time()
        time_delta = current_time - self._last_command_time
        
        # Base state influenced by speed and heading
        # Heading contribution: affects state value based on heading angle
        heading_factor = (self._heading / 360.0)  # 0.0 to 1.0
        
        # Speed contribution
        speed_factor = abs(self._speed)  # 0.0 to 1.0
        
        # Target state value (oscillating based on motion)
        target_state = 50.0 + (20.0 * heading_factor) + (10.0 * speed_factor)
        
        # Smooth transition to target state (not instant jumps)
        # This simulates realistic sensor response
        state_diff = target_state - self._state_value
        self._state_value += state_diff * 0.1  # Smooth update factor
        
        # Clamp to 0-100 range
        self._state_value = max(0.0, min(100.0, self._state_value))
        
        self._last_command_time = current_time

    def _log_command(self, command_name: str, params: Dict) -> None:
        """Log command execution for debugging."""
        entry = {
            "command": command_name,
            "params": params,
            "timestamp": time.time(),
            "state_after": {
                "speed": self._speed,
                "heading": self._heading,
                "state": self._state_value,
            }
        }
        self._command_history.append(entry)

    # ========================================================================
    # Debugging/Testing Methods
    # ========================================================================

    def get_command_history(self) -> list:
        """Get history of all commands executed (for testing/debugging)."""
        return self._command_history.copy()

    def clear_history(self) -> None:
        """Clear command history."""
        self._command_history.clear()

    def reset(self) -> None:
        """Reset robot to initial state."""
        self._speed = 0.0
        self._heading = 0.0
        self._state_value = 50.0
        self._command_history.clear()
        self._last_command_time = time.time()

    def get_raw_state(self) -> Dict[str, float]:
        """
        Get raw internal state without sensor simulation update.
        Useful for testing state transitions.
        """
        return {
            "speed": self._speed,
            "heading": self._heading,
            "state": self._state_value,
        }

    def __repr__(self) -> str:
        """String representation of robot state."""
        state = self.read_state()
        return f"Robot(speed={state['speed']:.2f}, heading={state['heading']:.1f}°, state={state['state']:.1f})"
